"""Dependencia espacial de la demanda: diagnóstico exploratorio reproducible.

No altera datos, distribuciones ni modelos de optimización. Solo NumPy/pandas
para el cálculo; matplotlib, importado al final, para las figuras.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import platform

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SEED = 20261124


def reparar(texto):
    try:
        return texto.encode("latin1").decode("utf8")
    except (UnicodeEncodeError, UnicodeDecodeError):
        return texto


def cargar():
    demanda = pd.read_csv(ROOT / "datos/demanda_historica.csv", encoding="utf-8-sig")
    hospitales = pd.read_csv(ROOT / "datos/hospitales.csv", encoding="utf-8-sig")
    demanda["hospital"] = demanda.hospital.map(reparar)
    hospitales["nombre"] = hospitales.nombre.map(reparar)
    demanda["fecha"] = pd.to_datetime(demanda.fecha, format="%m/%d/%Y")
    hospitales = hospitales.loc[hospitales.tipo == "Hospital"].reset_index(drop=True)
    assert len(hospitales) == 22 and hospitales.nombre.is_unique
    assert not demanda.duplicated(["fecha", "hospital"]).any()
    assert set(demanda.hospital) == set(hospitales.nombre)
    tabla = demanda.pivot(index="fecha", columns="hospital", values="demanda")
    tabla = tabla.reindex(columns=hospitales.nombre).sort_index()
    assert tabla.shape == (1096, 22) and not tabla.isna().any().any()
    assert tabla.index.equals(pd.date_range("2022-01-01", "2024-12-31"))
    assert np.isfinite(tabla.to_numpy()).all() and (tabla.to_numpy() >= 0).all()
    assert np.isfinite(hospitales[["lat", "lon"]].to_numpy()).all()
    vial = pd.read_csv(ROOT / "datos/distancias.csv", index_col=0, encoding="utf-8-sig")
    vial.index = vial.index.map(reparar)
    vial.columns = vial.columns.map(reparar)
    vial = vial.loc[hospitales.nombre, hospitales.nombre].to_numpy(float)
    assert np.allclose(np.diag(vial), 0) and (vial >= 0).all()
    # Distancia simétrica para comparar pares no dirigidos, aun si hay sentidos viales.
    vial = (vial + vial.T) / 2
    return tabla, hospitales, vial


def haversine(latlon):
    lat, lon = np.radians(np.asarray(latlon, float)).T
    a = (np.sin((lat[:, None] - lat) / 2) ** 2
         + np.cos(lat[:, None]) * np.cos(lat) * np.sin((lon[:, None] - lon) / 2) ** 2)
    return 6371.0088 * 2 * np.arcsin(np.sqrt(np.clip(a, 0, 1)))


def residuos_calendario(tabla):
    fechas = tabla.index
    factores = pd.DataFrame({"anio": fechas.year, "mes": fechas.month,
                             "dia_semana": fechas.dayofweek}).astype("category")
    dummies = pd.get_dummies(factores, drop_first=True, dtype=float).to_numpy()
    design = np.column_stack([np.ones(len(tabla)), dummies])
    y = tabla.to_numpy(float)
    beta = np.linalg.lstsq(design, y, rcond=None)[0]
    return y - design @ beta, int(np.linalg.matrix_rank(design))


def estandarizar(x):
    sd = x.std(axis=0, ddof=1)
    if np.any(sd == 0):
        raise ValueError("Una serie no tiene variación")
    return (x - x.mean(axis=0)) / sd


def pesos_knn(distancia, k):
    d = distancia.copy()
    np.fill_diagonal(d, np.inf)
    vecinos = np.argsort(d, axis=1, kind="stable")[:, :k]
    w = np.zeros(d.shape)
    w[np.arange(len(d))[:, None], vecinos] = 1
    # Vecindad simétrica: basta con que i seleccione a j o j seleccione a i.
    return np.maximum(w, w.T)


def ranks_matrix(x):
    n = len(x)
    a, b = np.triu_indices(n, 1)
    values = pd.Series(x[a, b]).rank(method="average").to_numpy()
    values -= values.mean()
    values /= np.linalg.norm(values)
    r = np.zeros_like(x, dtype=float)
    r[a, b] = r[b, a] = values
    return r


def mantel(distancia, correlacion, perms):
    """Spearman(distancia, 1-r): positivo = más similitud en pares cercanos."""
    n = len(distancia)
    a, b = np.triu_indices(n, 1)
    x = ranks_matrix(distancia)[a, b]
    y = ranks_matrix(1 - correlacion)
    observed = float(x @ y[a, b])
    sims = np.empty(len(perms))
    for start in range(0, len(perms), 1000):
        p = perms[start:start + 1000]
        sims[start:start + len(p)] = y[p[:, a], p[:, b]] @ x
    return observed, sims


def moran_panel(x, w, perms):
    """Moran agregado, ponderado por dispersión diaria, con etiquetas conjuntas.

    Primero estandariza temporalmente cada hospital y luego centra cada día
    entre hospitales. No trata los días como réplicas espaciales independientes.
    """
    z = estandarizar(x)
    z -= z.mean(axis=1, keepdims=True)
    gram = z.T @ z
    factor = len(w) / (w.sum() * np.trace(gram))
    observed = float(factor * np.sum(w * gram))
    sims = np.empty(len(perms))
    for start in range(0, len(perms), 500):
        p = perms[start:start + 500]
        gp = gram[p[:, :, None], p[:, None, :]]
        sims[start:start + len(p)] = factor * np.einsum("bij,ij->b", gp, w)
    return observed, sims


def moran_estatico(x, w, perms):
    x = np.asarray(x) - np.mean(x)
    factor = len(x) / (w.sum() * (x @ x))
    observed = float(factor * (x @ w @ x))
    xp = x[perms]
    sims = factor * np.einsum("bi,ij,bj->b", xp, w, xp)
    return observed, sims


def pval(observed, sims):
    # Bilateral de colas iguales: evita suponer simetría de la distribución nula.
    lower = (1 + np.count_nonzero(sims <= observed + 1e-14)) / (len(sims) + 1)
    upper = (1 + np.count_nonzero(sims >= observed - 1e-14)) / (len(sims) + 1)
    return min(1.0, 2 * min(lower, upper)), lower, upper


def holm(ps):
    ps = np.asarray(ps)
    order = np.argsort(ps)
    result = np.empty(len(ps))
    result[order] = np.minimum(1, np.maximum.accumulate((len(ps) - np.arange(len(ps))) * ps[order]))
    return result


def calcular(tabla, hospitales, vial, replicas):
    y = tabla.to_numpy(float)
    resid, rango = residuos_calendario(tabla)
    geo = haversine(hospitales[["lat", "lon"]].to_numpy())
    assert np.allclose(geo, geo.T) and np.allclose(np.diag(geo), 0)
    assert np.min(geo[np.triu_indices(22, 1)]) > 0
    rng = np.random.default_rng(SEED)
    perms = np.array([rng.permutation(22) for _ in range(replicas)])
    rows, distributions = [], {}

    def add(nombre, familia, metodo, datos, distancia, k, result):
        obs, sims = result
        p, lower, upper = pval(obs, sims)
        rows.append(dict(prueba=nombre, familia=familia, metodo=metodo, datos=datos,
                         distancia=distancia, k=k, estadistico=obs, p_bilateral=p,
                         p_cola_inferior=lower, p_cola_superior=upper,
                         media_nula=float(sims.mean()), sd_nula=float(sims.std(ddof=1)),
                         permutaciones=replicas))
        distributions[nombre] = sims

    # Especificación fijada antes de examinar resultados: dos contrastes principales.
    for etiqueta, x in [("ajustada", resid), ("original", y)]:
        pearson = np.corrcoef(x, rowvar=False)
        spearman = np.corrcoef(pd.DataFrame(x).rank().to_numpy(), rowvar=False)
        for dnom, d in [("geodesica", geo), ("vial", vial)]:
            for cnom, c in [("pearson", pearson), ("spearman", spearman)]:
                principal = etiqueta == "ajustada" and dnom == "geodesica" and cnom == "pearson"
                add(f"mantel_{etiqueta}_{dnom}_{cnom}", "principal" if principal else "sensibilidad",
                    "Mantel Spearman", etiqueta, dnom, None, mantel(d, c, perms))
        for k in [3, 4, 5]:
            principal = etiqueta == "ajustada" and k == 4
            add(f"moran_{etiqueta}_k{k}", "principal" if principal else "sensibilidad",
                "Moran panel", etiqueta, "geodesica", k, moran_panel(x, pesos_knn(geo, k), perms))

    for name, values in [("media", y.mean(axis=0)), ("cv", y.std(axis=0, ddof=1) / y.mean(axis=0))]:
        add(f"moran_niveles_{name}", "niveles", "Moran estático", name, "geodesica", 4,
            moran_estatico(values, pesos_knn(geo, 4), perms))
    tests = pd.DataFrame(rows)
    tests["p_holm_familia"] = tests.groupby("familia")["p_bilateral"].transform(lambda s: holm(s.to_numpy()))
    tests["rechaza_5pct"] = tests.p_holm_familia < .05

    a, b = np.triu_indices(22, 1)
    corr_raw = np.corrcoef(y, rowvar=False)
    corr_res = np.corrcoef(resid, rowvar=False)
    w4 = pesos_knn(geo, 4)
    pairs = pd.DataFrame({"hospital_i": hospitales.nombre.to_numpy()[a],
                          "hospital_j": hospitales.nombre.to_numpy()[b],
                          "distancia_geodesica_km": geo[a, b], "distancia_vial_km": vial[a, b],
                          "correlacion_original": corr_raw[a, b], "correlacion_ajustada": corr_res[a, b],
                          "vecinos_k4": w4[a, b].astype(bool)})
    hosp = hospitales[["nombre", "lat", "lon", "tamano"]].copy()
    hosp.insert(0, "id_mapa", np.arange(1, 23))
    hosp["media_diaria"] = y.mean(axis=0)
    hosp["desviacion_diaria"] = y.std(axis=0, ddof=1)
    hosp["cv"] = hosp.desviacion_diaria / hosp.media_diaria
    summary = {"dias": len(tabla), "hospitales": 22, "pares": len(pairs),
               "fecha_inicio": str(tabla.index.min().date()), "fecha_fin": str(tabla.index.max().date()),
               "regresores_calendario": rango, "semilla": SEED, "permutaciones": replicas,
               "correlacion_original_media": float(corr_raw[a, b].mean()),
               "correlacion_ajustada_media": float(corr_res[a, b].mean()),
               "correlacion_ajustada_min": float(corr_res[a, b].min()),
               "correlacion_ajustada_max": float(corr_res[a, b].max()),
               "correlacion_ajustada_abs_p95": float(np.quantile(np.abs(corr_res[a, b]), .95)),
               "correlacion_vecinos_media": float(pairs.loc[pairs.vecinos_k4, "correlacion_ajustada"].mean()),
               "correlacion_no_vecinos_media": float(pairs.loc[~pairs.vecinos_k4, "correlacion_ajustada"].mean()),
               "pares_vecinos": int(pairs.vecinos_k4.sum()),
               "ratio_varianza_red_suma_marginales": float(y.sum(axis=1).var(ddof=1) / y.var(axis=0, ddof=1).sum()),
               "ratio_varianza_red_suma_marginales_ajustada": float(resid.sum(axis=1).var(ddof=1) / resid.var(axis=0, ddof=1).sum())}
    return tests, pairs, hosp, summary, distributions


def graficos(out, tests, pairs, hosp, distributions):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 11, "axes.spines.top": False,
                         "axes.spines.right": False, "savefig.dpi": 180})
    red = "#c51d2b"
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.8), constrained_layout=True)
    ax = axes[0]
    ax.scatter(pairs.distancia_geodesica_km, pairs.correlacion_ajustada, s=22, alpha=.65, c=red)
    ax.axhline(0, color="#666666", lw=.8)
    ax.set(xlabel="Distancia geodésica entre hospitales (km)", ylabel="Correlación de las variaciones diarias",
           title="¿Los hospitales cercanos varían juntos?")
    # Promedios por intervalos solo descriptivos, sin IC de pares independientes.
    groups = pd.qcut(pairs.distancia_geodesica_km, 5)
    means = pairs.groupby(groups, observed=True)[["distancia_geodesica_km", "correlacion_ajustada"]].mean()
    ax.plot(means.iloc[:, 0], means.iloc[:, 1], "o-", c="#161616", lw=1.5, label="Promedios por quintil de distancia")
    ax.legend(fontsize=8, loc="lower right")
    ax = axes[1]
    name = "mantel_ajustada_geodesica_pearson"
    t = tests.set_index("prueba").loc[name]
    ax.hist(distributions[name], bins=45, color="#d7d7d7", edgecolor="white")
    ax.axvline(t.estadistico, color=red, lw=2, label=f"Observado: {t.estadistico:.3f}")
    ax.set(xlabel="Estadístico de Mantel (Spearman)", ylabel="Permutaciones",
           title=f"Referencia por permutación\np bilateral = {t.p_bilateral:.4f}")
    ax.legend(fontsize=9)
    fig.suptitle("Dependencia espacial de la demanda · 22 hospitales · 2022–2024", fontsize=14, weight="bold")
    fig.savefig(out / "dependencia_espacial.png")
    plt.close(fig)

    fig, (ax, labels) = plt.subplots(1, 2, figsize=(12, 7.7), gridspec_kw={"width_ratios": [1.1, 1]}, constrained_layout=True)
    sc = ax.scatter(hosp.lon, hosp.lat, s=35 + hosp.media_diaria * 2, c=hosp.cv, cmap="Reds", edgecolors="#333333", lw=.5)
    # Separación explícita de etiquetas en los complejos hospitalarios cercanos.
    offsets = {1: (-24, 30), 2: (32, 16), 3: (-25, -25), 22: (35, 38),
               7: (-15, 0), 8: (18, 9),
               9: (30, 50), 11: (48, 24), 12: (-40, 5), 13: (50, -10),
               14: (-45, 0), 15: (-30, -16), 16: (30, 12)}
    for row in hosp.itertuples():
        offset = offsets.get(row.id_mapa, (7, 7))
        ax.annotate(str(row.id_mapa), (row.lon, row.lat), xytext=offset, textcoords="offset points",
                    fontsize=8, bbox=dict(boxstyle="round,pad=.15", fc="white", ec="none", alpha=.85),
                    arrowprops=dict(arrowstyle="-", color="#777777", lw=.5))
    ax.set(xlabel="Longitud", ylabel="Latitud", title="Ubicaciones registradas",
           ylim=(hosp.lat.min() - .015, hosp.lat.max() + .045),
           xlim=(hosp.lon.min() - .025, hosp.lon.max() + .025))
    ax.set_aspect(1 / np.cos(np.deg2rad(hosp.lat.mean())))
    fig.colorbar(sc, ax=ax, shrink=.65, label="Coeficiente de variación de la demanda")
    labels.axis("off")
    labels.text(0, 1, "Tamaño del punto: demanda media diaria\nNumeración de establecimientos\n\n" +
                "\n".join(f"{r.id_mapa:2}. {r.nombre}" for r in hosp.itertuples()), va="top", fontsize=10, linespacing=1.55)
    fig.suptitle("Distribución espacial y heterogeneidad de la demanda", fontsize=15, weight="bold")
    fig.savefig(out / "mapa_hospitales.png")
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--replicas", type=int, default=49999)
    parser.add_argument("--salida", type=Path, default=Path(__file__).parent / "resultados")
    args = parser.parse_args()
    if args.replicas < 999:
        parser.error("Utilice al menos 999 permutaciones")
    tabla, hospitales, vial = cargar()
    tests, pairs, hosp, summary, distributions = calcular(tabla, hospitales, vial, args.replicas)
    args.salida.mkdir(parents=True, exist_ok=True)
    for name, frame in [("pruebas", tests), ("pares_hospitales", pairs), ("hospitales", hosp)]:
        frame.to_csv(args.salida / f"{name}.csv", index=False)
    for nombre in ["demanda_historica.csv", "hospitales.csv", "distancias.csv"]:
        summary.setdefault("sha256_fuentes", {})[nombre] = hashlib.sha256((ROOT / "datos" / nombre).read_bytes()).hexdigest()
    summary["versiones"] = {"python": platform.python_version(), "numpy": np.__version__, "pandas": pd.__version__}
    (args.salida / "resumen.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n")
    graficos(args.salida, tests, pairs, hosp, distributions)
    print(tests[["prueba", "familia", "estadistico", "p_bilateral", "p_holm_familia", "rechaza_5pct"]].to_string(index=False))
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
