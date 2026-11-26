"""Tablas y gráficos del análisis de transición, a partir de `resultados/` (no corre Gurobi).

Uso, desde la raíz del repo: python3 -m analisis_transicion.resumen
Deja en `analisis_transicion/tablas/` un CSV por tabla de README.md y en `graficos/` las figuras.
"""

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats

from analisis_replicas import replicas as rp
from analisis_transicion import transicion as tr
from codigo import cargador_datos

AQUI = Path(__file__).resolve().parent
TABLAS, GRAFICOS = AQUI / "tablas", AQUI / "graficos"
MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]
FR, COSTO = "fill_rate_red", "costo_operacional"
COL_H = [f"h{i:02d}" for i in range(22)]
AZUL, NARANJA, GRIS = "#2a78d6", "#eb6834", "#898781"


def mes(serie):
    return pd.to_datetime(serie).dt.month


def guardar(nombre, t, dec=4):
    TABLAS.mkdir(exist_ok=True)
    t.round(dec).to_csv(TABLAS / f"{nombre}.csv", index=False)
    print(f"\n== {nombre}\n{t.round(dec).to_string(index=False)}")


def fr(t):
    """Fill rate como unidades atendidas sobre demandadas del conjunto de filas."""
    return 1 - t.unidades_faltantes.sum() / t.demanda_total.sum()


def peor_hospital(t):
    d = np.array([t[f"demanda_{h}"].sum() for h in COL_H if f"demanda_{h}" in t])
    f = np.array([t[f"faltante_{h}"].sum() for h in COL_H if f"demanda_{h}" in t])
    return float((1 - f[d > 0] / d[d > 0]).min())  # d = 0: columna que no existe en esa subred


def mensual():
    """Qué se gana y con cuánta holgura se parte, por mes (8 años simulados y oferta real)."""
    partes = {p: pd.concat([pd.read_csv((rp.CARPETA_ELISA if r < 2 else rp.CARPETA) / f"replica_{r}" / f"{p}.csv") for r in range(8)]) for p in ("caso_base", "metodologia")}
    of = cargador_datos.cargar_oferta_historica()
    of = of.set_index("fecha").oferta
    dem = cargador_datos.cargar_demanda_historica().groupby("fecha").demanda.sum()
    real = pd.DataFrame({"o": of.astype(float), "d": dem.astype(float)}).dropna()
    real["deficit"] = real.o < real.d
    guardar("deficit_por_anio", real.deficit.groupby([real.index.month, real.index.year]).mean().unstack().rename_axis("mes").reset_index())
    filas = []
    for m in range(1, 13):
        b, n = (partes[p][mes(partes[p].fecha_lunes) == m] for p in ("caso_base", "metodologia"))
        x = real[real.index.month == m]
        filas.append({"mes": MESES[m - 1], "ahorro_semanal_mil": (b[COSTO].mean() - n[COSTO].mean()) / 1e3,
                      "servicio_base": fr(b), "servicio_met": fr(n), "peor_semana_met": n[FR].min(),
                      "inv_hosp_base": b.inventario_final_hospitales.mean(), "inv_hosp_met": n.inventario_final_hospitales.mean(),
                      "holgura_real": x.o.sum() / x.d.sum() - 1, "dias_deficit_real": (x.o < x.d).mean()})
    t = pd.DataFrame(filas)
    guardar("mensual", t)
    return t


def directo():
    """Semana k tras el cambio: diferencia con la metodología en régimen y con el caso base."""
    filas, control = [], []
    for r in tr.REPLICAS:
        ref, base = tr.tabla(r, "metodologia"), tr.tabla(r, "caso_base")
        for w in tr.INICIOS:
            t = pd.read_csv(tr.CARPETA / f"directo/r{r}_w{w:02d}.csv")
            c = t[t.trayectoria == "control"].iloc[0]
            control.append({"dif_costo": c[COSTO] - ref[COSTO][w], "dif_estado": c.estado_final_hospitales != ref.estado_final_hospitales[w]})
            x = t[t.trayectoria == "cambio"].reset_index(drop=True)
            coincide = len(x) < min(tr.SEGUIMIENTO, 52 - w)
            for k in range(min(tr.SEGUIMIENTO, 52 - w)):
                a = x.iloc[k] if k < len(x) else ref.iloc[w + k]  # tras coincidir es idéntica
                s = ref.iloc[w + k]
                ha = np.array(json.loads(a.estado_final_hospitales)).sum(1)
                hs = np.array(json.loads(s.estado_final_hospitales)).sum(1)
                filas.append({"replica": r, "inicio": w, "k": k + 1, "mes": pd.Timestamp(ref.fecha_lunes[w]).month,
                              "dcosto_pct": 100 * (a[COSTO] / s[COSTO] - 1), "dserv": 100 * (a[FR] - s[FR]),
                              "serv": a[FR], "serv_base": base[FR][w + k],
                              "vs_base_costo": 100 * (a[COSTO] / base[COSTO][w + k] - 1),
                              "dserv_base": 100 * (a[FR] - base[FR][w + k]),
                              "identico": a.estado_final_hospitales == s.estado_final_hospitales and a.estado_final_banco == s.estado_final_banco,
                              "dif_inv": np.abs(ha - hs).sum() / max(hs.sum(), 1), "dif_inv_total": ha.sum() - hs.sum(),
                              "tol": (k >= len(x)) or bool(a.calendario_optimo and a.cantidades_optimas), "coincide": coincide})
    d, c = pd.DataFrame(filas), pd.DataFrame(control)
    print("control distinto de lo guardado:", (c.dif_costo.abs() > 1e-6).sum(), c.dif_estado.sum(), "de", len(c), "| fuera de tolerancia:", (~d.tol).sum())
    g = d.groupby("k").agg(n=("k", "size"), dcosto_med=("dcosto_pct", "mean"), dcosto_min=("dcosto_pct", "min"), dcosto_max=("dcosto_pct", "max"),
                           dserv_med=("dserv", "mean"), dserv_min=("dserv", "min"), dserv_max=("dserv", "max"),
                           identico=("identico", "mean"), dif_inv=("dif_inv", "mean"), mejor_costo_base=("vs_base_costo", lambda x: (x < 0).mean()),
                           mejor_serv_base=("dserv_base", lambda x: (x > 0).mean())).reset_index()
    guardar("directo_por_semana", g)
    for nombre, campos in (("directo_por_mes", "mes"),):
        p = d.pivot_table(index=campos, columns="k", values=["dcosto_pct", "dserv", "identico", "dif_inv_total"], aggfunc="mean")
        p.columns = [f"{a}_{b}" for a, b in p.columns]
        p = p.reset_index()
        p["mes"] = [MESES[m - 1] for m in p.mes]
        s1 = d[d.k == 1].groupby("mes")
        p["serv_sem1"], p["serv_sem1_min"] = s1.serv.mean().to_numpy(), s1.serv.min().to_numpy()
        p["n"] = s1.size().to_numpy()
        # semanas hasta quedar dentro de ±1% de costo y ±0,5 puntos (y permanecer)
        e = d.assign(ok=(d.dcosto_pct.abs() <= 1) & (d.dserv.abs() <= .5)).groupby(["mes", "replica", "inicio"])
        est = e.apply(lambda x: next((k for k in range(1, len(x) + 1) if x.sort_values("k").ok.iloc[k - 1:].all()), 99), include_groups=False)
        p["est_media"] = est[est < 99].groupby("mes").mean().to_numpy()
        p["est_max"] = est[est < 99].groupby("mes").max().to_numpy()
        p["no_estabiliza"] = (est == 99).groupby("mes").sum().to_numpy()
        guardar(nombre, p, 3)
    print("estabilización global:", est.value_counts().sort_index().to_dict())
    est = est.rename("est").reset_index()
    est["tramo"] = np.where(est.mes <= 6, "ene-jun", "jul-nov")
    guardar("estabilizacion", pd.crosstab(est.tramo, est.est.replace(99, 5).map(lambda k: f"semana_{k}" if k < 5 else "no_en_4")).reset_index())
    t = d.assign(tramo=np.where(d.mes <= 6, "ene-jun", "jul-nov")).groupby(["tramo", "k"])
    guardar("directo_por_tramo", t.agg(n=("k", "size"), dcosto=("dcosto_pct", "mean"), dcosto_p5=("dcosto_pct", lambda x: x.quantile(.05)), dcosto_p95=("dcosto_pct", lambda x: x.quantile(.95)),
                                       dserv=("dserv", "mean"), dserv_p5=("dserv", lambda x: x.quantile(.05)), dserv_min=("dserv", "min"), identico=("identico", "mean"),
                                       dserv_base_min=("dserv_base", "min")).reset_index())
    guardar("directo_detalle", d.drop(columns="coincide"))
    return d


def red_zonas(r, z, p):
    t = pd.read_csv(tr.CARPETA / f"zonas/r{r}_z{z}_{p}.csv")
    return t, t[t.grupo == "piloto"].sort_values("semana").reset_index(drop=True), t[t.grupo == "resto"].sort_values("semana").reset_index(drop=True)


def zonas():
    filas = []
    for z in ("0", "1", "2", "3", "4", "02", "024"):
        for p in ("caso_base", "metodologia"):
            ts = [red_zonas(r, z, p) for r in tr.REPLICAS]
            t, a, b = (pd.concat([x[i] for x in ts]) for i in range(3))
            met = a[a.piloto == "metodologia"]
            # costo de la red y su fill rate por semana
            filas.append({"zonas": z, "piloto": p, "costo_red": t[COSTO].sum() / 156, "serv_red": fr(t),
                          "serv_piloto": fr(a), "costo_piloto": a[COSTO].mean(), "serv_resto": fr(b), "costo_resto": b[COSTO].mean(),
                          "peor_red": min(peor_hospital(a), peor_hospital(b)), "km_red": t.km.sum() / 156,
                          "cuota": a.cuota.iloc[0], "dem_piloto": a.demanda_total.mean(),
                          "fuera_tol": int((~met.calendario_optimo.astype(bool)).sum() + (~met.cantidades_optimas.astype(bool)).sum())})
    t = pd.DataFrame(filas)
    for nom in ("caso_base", "metodologia"):
        x = pd.concat([tr.tabla(r, nom) for r in tr.REPLICAS])
        t = pd.concat([t, pd.DataFrame([{"zonas": "ninguna" if nom == "caso_base" else "01234", "piloto": nom, "costo_red": x[COSTO].mean(),
                                         "serv_red": fr(x), "peor_red": peor_hospital(x), "km_red": x.km.mean()}])], ignore_index=True)
    guardar("zonas", t)
    return t


def potencia():
    """Probabilidad de que un piloto de n semanas muestre la mejora (Welch, una cola, 5%)."""
    filas = []
    for z in "01234":
        for c, s in ((FR, 1), (COSTO, -1)):
            for pre in (4, 8):
                fila = {"zona": z, "metrica": c, "semanas_previas": pre}
                for n in (2, 3, 4, 6, 8, 12):
                    hit = []
                    for r in tr.REPLICAS:
                        (_, b0, b1), (_, m0, m1) = red_zonas(r, z, "caso_base"), red_zonas(r, z, "metodologia")
                        # servicio: diferencia con el resto de la red; costo: el de la zona
                        a, b = (u[c] - v[c] if c == FR else u[c] for u, v in ((b0, b1), (m0, m1)))
                        a, b = a.to_numpy(), b.to_numpy()
                        hit += [stats.ttest_ind(s * b[w:w + n], s * a[w - pre:w], equal_var=False, alternative="greater").pvalue < .05
                                for w in range(pre, 53 - n)]
                    fila[f"n{n}"] = np.mean(hit)
                filas.append(fila)
    guardar("potencia", pd.DataFrame(filas), 2)


def adopcion():
    filas = []
    base = {r: (tr.tabla(r, "caso_base"), tr.tabla(r, "metodologia")) for r in tr.REPLICAS}
    for m in [0] + list(range(1, 13)):
        f = {"mes": "año" if m == 0 else MESES[m - 1]}
        for et, sel in (("base", lambda r: base[r][0]), ("a50", lambda r: pd.read_csv(tr.CARPETA / f"adopcion/r{r}_a50.csv")),
                        ("a80", lambda r: pd.read_csv(tr.CARPETA / f"adopcion/r{r}_a80.csv")), ("met", lambda r: base[r][1])):
            t = pd.concat([sel(r) for r in tr.REPLICAS])
            if m == 0 and et.startswith("a"):
                print(et, len(t), "filas; fuera de tolerancia", int((~t.calendario_optimo.astype(bool)).sum() + (~t.cantidades_optimas.astype(bool)).sum()))
            t = t if m == 0 else t[mes(t.fecha_lunes) == m]
            f |= {f"costo_{et}": t[COSTO].mean() / 1e6, f"serv_{et}": fr(t), f"peor_{et}": peor_hospital(t), f"venc_{et}": t.unidades_vencidas.mean()}
        for et in ("a50", "a80"):
            f[f"ahorro_{et}"] = (f["costo_base"] - f[f"costo_{et}"]) / (f["costo_base"] - f["costo_met"])
            f[f"mejora_serv_{et}"] = (f[f"serv_{et}"] - f["serv_base"]) / (f["serv_met"] - f["serv_base"])
        filas.append(f)
    guardar("adopcion", pd.DataFrame(filas))


def reversa():
    t = pd.read_csv(tr.CARPETA / "reversa.csv")
    filas = []
    for r in tr.REPLICAS:
        b = tr.tabla(r, "caso_base").set_index("semana") if "semana" in tr.tabla(r, "caso_base") else tr.tabla(r, "caso_base")
        x = t[t.replica == r]
        s = b.loc[x.semana]
        filas.append(pd.DataFrame({"k": x.semana - x.inicio + 1, "dcosto": 100 * (x[COSTO].to_numpy() / s[COSTO].to_numpy() - 1),
                                   "dserv": 100 * (x[FR].to_numpy() - s[FR].to_numpy()),
                                   "identico": x.estado_final_hospitales.to_numpy() == s.estado_final_hospitales.to_numpy()}))
    guardar("reversa", pd.concat(filas).groupby("k").agg(["mean", "min", "max"]).pipe(
        lambda g: g.set_axis([f"{a}_{b}" for a, b in g.columns], axis=1)).reset_index(), 3)



def umbrales():
    """Qué se ve en una ventana de 4 o 6 semanas (ene–jun) según lo que pase, para fijar las metas de cada etapa."""
    filas = []

    def ventanas(et, n, serie):
        s, c = [], []
        for t, b in serie:
            for w in range(0, 27 - n):
                x, y = t.iloc[w:w + n], b.iloc[w:w + n]
                s.append(fr(x))
                c.append(100 * (x[COSTO].sum() / y[COSTO].sum() - 1))
        filas.append({"caso": et, "semanas": n, "serv_min": min(s), "serv_p5": np.quantile(s, .05), "serv_med": np.mean(s), "serv_max": max(s),
                      "costo_med": np.mean(c), "costo_p95": np.quantile(c, .95), "costo_max": max(c)})

    for z, n in (("0", 6), ("02", 4), ("024", 4)):
        for p in ("caso_base", "metodologia"):
            ventanas(f"piloto {z} {p}", n, [(red_zonas(r, z, p)[1], red_zonas(r, z, "caso_base")[1]) for r in tr.REPLICAS])
    for et, sel in (("caso base", lambda r: tr.tabla(r, "caso_base")), ("a50", lambda r: pd.read_csv(tr.CARPETA / f"adopcion/r{r}_a50.csv")),
                    ("a80", lambda r: pd.read_csv(tr.CARPETA / f"adopcion/r{r}_a80.csv")), ("metodologia", lambda r: tr.tabla(r, "metodologia"))):
        ventanas(f"red {et}", 4, [(sel(r), tr.tabla(r, "caso_base")) for r in tr.REPLICAS])
    guardar("umbrales", pd.DataFrame(filas))


PILOTO, DOS = 7, 5   # semanas: 6 de piloto + 1 de decisión; 4 de tres zonas + 1 de decisión


def inicio(m, z):
    """Compara cada lunes de 2027 como partida del piloto (mismas etapas, sin detenerlas)."""
    costo = {k: z[(z.zonas == k) & (z.piloto == "metodologia")].costo_red.iloc[0] for k in ("0", "024", "01234")}
    base = z[z.zonas == "ninguna"].costo_red.iloc[0]
    parte = {k: (base - c) / (base - costo["01234"]) for k, c in costo.items()}
    print("parte del ahorro por etapa:", parte, base - costo["01234"])
    ah, dd, hg = (dict(zip(range(1, 13), m[c])) for c in ("ahorro_semanal_mil", "dias_deficit_real", "holgura_real"))
    filas = []
    for l in pd.date_range("2027-01-04", "2027-12-27", freq="W-MON"):
        red = l + pd.Timedelta(weeks=PILOTO + DOS)
        fin = red + pd.Timedelta(weeks=4)
        v = pd.date_range(l, fin - pd.Timedelta(days=1))
        sem = [l + pd.Timedelta(weeks=k) for k in range(PILOTO + DOS + 4)]
        gan = [ah[x.month] * (parte["0"] if k < PILOTO else parte["024"] if k < PILOTO + DOS else 1) for k, x in enumerate(sem)]
        filas.append({"lunes_piloto": l.date(), "red_completa": red.date(), "fin_estabilizacion": fin.date(),
                      "dias_deficit": np.mean([dd[x.month] for x in v]), "dias_deficit_red": np.mean([dd[x.month] for x in pd.date_range(red, fin - pd.Timedelta(days=1))]),
                      "holgura": np.mean([hg[x.month] for x in v]), "semanas_jul_dic": sum(x.month >= 7 for x in sem),
                      "ahorro_16_sem_mill": sum(gan) / 1e3,
                      "ahorro_2027_mill": (sum(g for g, x in zip(gan, sem) if x.year == 2027)
                                           + sum(ah[x.month] for x in pd.date_range(fin, "2027-12-27", freq="W-MON"))) / 1e3})
    t = pd.DataFrame(filas)
    guardar("inicio", t, 3)
    return t


def etiqueta(ax, titulo, y):
    ax.set_title(titulo, loc="left", fontsize=11, color="#0b0b0b")
    ax.set_ylabel(y, color="#52514e")
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.grid(axis="y", color="#e1e0d9", lw=.7)
    ax.set_axisbelow(True)


def graficar(m, d, z, ini):
    GRAFICOS.mkdir(exist_ok=True)

    def fin(f, n):
        f.tight_layout()
        f.savefig(GRAFICOS / f"{n}.png", dpi=160)
        plt.close(f)

    f, ax = plt.subplots(figsize=(8, 3.6))
    b = ax.bar(m.mes, 100 * m.dias_deficit_real, color=AZUL, width=.65)
    ax.bar_label(b, fmt="%.0f", color="#52514e", fontsize=9, padding=2)
    # de 2027-03-01 (piloto) a 2027-06-20 (fin de la estabilización)
    ax.axvspan(1.5, 5.15, color=NARANJA, alpha=.15, lw=0, zorder=0)
    ax.text(3.3, 52, "piloto, tres zonas, red\ncompleta y estabilización", ha="center", va="top", fontsize=9, color="#52514e")
    etiqueta(ax, "La transición cabe en los meses en que casi nunca falta sangre", "% de días con oferta < demanda")
    f.supxlabel("Oferta y demanda reales, 2022–2024.", x=.01, ha="left", fontsize=8, color="#898781")
    fin(f, "cuando_partir")

    f, ejes = plt.subplots(1, 2, figsize=(9, 3.6))
    g = d.groupby("k")
    for ax, c, y, t in ((ejes[0], "dcosto_pct", "% respecto del régimen", "Costo"), (ejes[1], "dserv", "puntos respecto del régimen", "Servicio")):
        ax.fill_between([1, 2, 3, 4], g[c].quantile(.05), g[c].quantile(.95), color=AZUL, alpha=.18, lw=0, label="5% a 95% de los casos")
        ax.plot([1, 2, 3, 4], g[c].mean(), color=AZUL, lw=2, marker="o", ms=7, label="media")
        ax.axhline(0, color=GRIS, lw=1)
        ax.set_xticks([1, 2, 3, 4])
        ax.set_xlabel("semana después del cambio", color="#52514e")
        etiqueta(ax, t, y)
    ejes[0].legend(frameon=False, fontsize=8)
    fin(f, "estabilizacion")

    f, ax = plt.subplots(figsize=(8, 3.6))
    orden = [("ninguna", "caso base"), ("0", "zona 0"), ("02", "zonas 0 y 2"), ("024", "zonas 0, 2 y 4"), ("01234", "las 5 zonas")]
    v = [z[(z.zonas == k) & (z.piloto == ("caso_base" if k == "ninguna" else "metodologia"))].iloc[0] for k, _ in orden]
    b = ax.bar([n for _, n in orden], [x.costo_red / 1e6 for x in v], color=AZUL, width=.6)
    ax.bar_label(b, [f"{x.costo_red / 1e6:.2f}\nfill rate {100 * x.serv_red:.1f}%" for x in v], fontsize=9, color="#52514e", padding=2)
    ax.set_ylim(0, 3.3)
    etiqueta(ax, "Cada etapa baja el costo y sube el servicio de toda la red", "millones por semana")
    fin(f, "etapas")

    a = pd.read_csv(TABLAS / "adopcion.csv").query("mes != 'año'")
    f, ax = plt.subplots(figsize=(8, 3.6))
    for c, col, n in (("ahorro_a80", AZUL, "se cumple 80%"), ("ahorro_a50", NARANJA, "se cumple 50%")):
        ax.plot(a.mes, 100 * a[c], color=col, lw=2, marker="o", ms=6, label=n)
        ax.annotate(n, (11, 100 * a[c].iloc[-1]), xytext=(8, 0), textcoords="offset points", va="center", fontsize=9, color="#52514e")
    ax.set_ylim(0, 100)
    ax.set_xlim(-.4, 13.3)
    ax.legend(frameon=False, fontsize=8, loc="lower left", ncol=2)
    etiqueta(ax, "Cumplir el plan a medias cuesta más en el segundo semestre", "% del ahorro que se logra")
    fin(f, "adopcion")


if __name__ == "__main__":
    m, d = mensual(), directo()
    z = zonas()
    adopcion()
    reversa()
    potencia()
    umbrales()
    graficar(m, d, z, inicio(m, z))
