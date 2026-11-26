"""Prueba de escalabilidad del armado de zonas: el MIP original de la
heurística B (`heuristica_b.particion_compacta`) y el generador escalable que
lo reemplaza (`zonas.generar_zonas`: p-mediana + búsqueda local + refinamiento).

Mide cuánto tarda el MIP de las zonas y qué gap alcanza cuando crece el
número de hospitales. Llama a la función del proyecto tal cual (no la copia ni
la modifica): sólo le pasa instancias sintéticas y, durante la resolución,
envuelve `gurobipy.Model` para leer el tiempo, el gap, la cota y la evolución
de la búsqueda.

Instancias sintéticas, parecidas a la red real:
- Ubicación: cada hospital nuevo se ubica en torno a un hospital real elegido
  al azar, desplazado al azar (normal, σ = 2 km por eje). Se conserva la
  forma de la red: un centro denso y una periferia dispersa.
- Distancia vial: distancia en línea recta × 1,19 (la mediana de la razón
  entre la distancia vial y la distancia en línea recta en los datos reales;
  p10 = 1,06, p90 = 1,32).
- Demanda media diaria: se sortea con reemplazo de las 22 demandas medias
  reales (7 a 48 unidades/día).
- Flota homogénea de vehículos de 143 unidades. Número de vehículos (=
  zonas): ceil(demanda total / 130,2), donde 130,2 = 651,1 / 5 es la
  demanda por vehículo de la red real. Así la flota queda igual de exigida
  que en la red real y el tope de la banda de ±10% no pasa de 143.

Uso, desde la raíz del repo:

    caffeinate -i python analisis_escalabilidad/escalabilidad_zonas.py
    python analisis_escalabilidad/escalabilidad_zonas.py --grafico   # sólo tabla y gráfico
    caffeinate -i python analisis_escalabilidad/escalabilidad_zonas.py --nuevo   # generar_zonas
    python analisis_escalabilidad/escalabilidad_zonas.py --comparar  # tabla original vs nuevo

Guarda cada instancia apenas termina; si se corta, se vuelve a lanzar y sigue
donde quedó.
"""

import argparse
import math
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import gurobipy as gp
import numpy as np
import pandas as pd
from gurobipy import GRB

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

from codigo import heuristica_b, zonas  # noqa: E402
from codigo.horizonte_rodante import preparar_insumos  # noqa: E402

CARPETA = Path(__file__).resolve().parent
SALIDA = CARPETA / "resultados" / "instancias.csv"
TRAZAS = CARPETA / "resultados" / "trazas.csv"
RESUMEN = CARPETA / "resumen_escalabilidad.csv"
GRAFICO = CARPETA / "escalabilidad_zonas.png"
SALIDA_NUEVO = CARPETA / "resultados" / "instancias_generar_zonas.csv"
COMPARACION = CARPETA / "comparacion_generadores.csv"

TAMANOS = [10, 15, 20, 25, 30, 40, 60, 80]
SEMILLAS = [0, 1, 2, 3, 4]
TAMANOS_NUEVO = TAMANOS + [120, 200]
FACTOR_VIAL = 1.19
DESVIO_UBICACION_KM = 2.0
CAPACIDAD_VEHICULO = 143
DEMANDA_POR_VEHICULO_REAL = 651.1 / 5
INTERVALO_TRAZA_S = 2.0


# ---------------------------------------------------------------------------
# Instancias
# ---------------------------------------------------------------------------


class _Media:
    """Imita `DistribucionDemanda`: `particion_compacta` sólo usa `.distribucion.mean()`."""

    def __init__(self, media):
        self.distribucion = SimpleNamespace(mean=lambda: media)


def _haversine_km(lat, lon):
    lat, lon = np.radians(lat), np.radians(lon)
    a = (np.sin((lat[:, None] - lat) / 2) ** 2
         + np.cos(lat[:, None]) * np.cos(lat) * np.sin((lon[:, None] - lon) / 2) ** 2)
    return 2 * 6371 * np.arcsin(np.sqrt(a))


def instancia_sintetica(real, n, semilla):
    """Insumos mínimos para `particion_compacta` con n hospitales sintéticos."""
    rng = np.random.default_rng(semilla * 1000 + n)
    hosp_real = real.hospitales
    demanda_real = heuristica_b._demanda_media(real)
    origen = rng.integers(0, len(hosp_real), n)
    km_lat = 111.0
    km_lon = 111.0 * math.cos(math.radians(hosp_real["lat"].mean()))
    lat = hosp_real["lat"].to_numpy()[origen] + rng.normal(0, DESVIO_UBICACION_KM, n) / km_lat
    lon = hosp_real["lon"].to_numpy()[origen] + rng.normal(0, DESVIO_UBICACION_KM, n) / km_lon
    demanda = rng.choice(demanda_real, n, replace=True)

    banco = real.nombre_banco
    nombres = [f"H{i:03d}" for i in range(n)]
    lat_banco, lon_banco = -33.43, -70.62
    todos_lat = np.concatenate([[lat_banco], lat])
    todos_lon = np.concatenate([[lon_banco], lon])
    distancias = pd.DataFrame(_haversine_km(todos_lat, todos_lon) * FACTOR_VIAL,
                              index=[banco] + nombres, columns=[banco] + nombres)
    n_vehiculos = math.ceil(demanda.sum() / DEMANDA_POR_VEHICULO_REAL)
    return SimpleNamespace(
        hospitales=pd.DataFrame({"nombre": nombres, "lat": lat, "lon": lon}),
        nombre_banco=banco,
        distancias=distancias,
        distribuciones_demanda={nom: _Media(d) for nom, d in zip(nombres, demanda)},
        flota=pd.DataFrame({"vehiculo": range(n_vehiculos), "capacidad": CAPACIDAD_VEHICULO}),
    )


# ---------------------------------------------------------------------------
# Medición
# ---------------------------------------------------------------------------


def medir(insumos):
    """Corre `heuristica_b.particion_compacta(insumos)` y devuelve (fila, traza).

    Reemplaza `gp.Model` mientras dura la llamada por una subclase que guarda
    el modelo y registra, cada INTERVALO_TRAZA_S, la mejor solución y la cota.
    """
    capturado = {}
    traza = []
    original = gp.Model

    class ModeloMedido(original):
        def optimize(self, callback=None):
            capturado["modelo"] = self
            ultimo = [-math.inf]

            def registrar(modelo, donde):
                if donde == GRB.Callback.MIP:
                    t = modelo.cbGet(GRB.Callback.RUNTIME)
                    if t - ultimo[0] >= INTERVALO_TRAZA_S:
                        ultimo[0] = t
                        traza.append((t, modelo.cbGet(GRB.Callback.MIP_OBJBST),
                                      modelo.cbGet(GRB.Callback.MIP_OBJBND)))
                elif donde == GRB.Callback.MIPSOL:
                    traza.append((modelo.cbGet(GRB.Callback.RUNTIME),
                                  modelo.cbGet(GRB.Callback.MIPSOL_OBJBST),
                                  modelo.cbGet(GRB.Callback.MIPSOL_OBJBND)))

            return super().optimize(registrar)

    heuristica_b._zonas_calculadas.clear()
    gp.Model = ModeloMedido
    inicio = time.perf_counter()
    error = ""
    try:
        heuristica_b.particion_compacta(insumos)
    except RuntimeError as e:
        error = str(e)
    finally:
        gp.Model = original
    total = time.perf_counter() - inicio

    m = capturado["modelo"]
    tiene_sol = m.SolCount > 0
    estados = {GRB.OPTIMAL: "optimo", GRB.TIME_LIMIT: "limite_tiempo", GRB.INFEASIBLE: "infactible"}
    fila = {
        "estado": estados.get(m.Status, str(m.Status)),
        "tiempo_mip_s": round(m.Runtime, 2),
        "tiempo_total_s": round(total, 2),
        "gap": round(m.MIPGap, 4) if tiene_sol else np.nan,
        "objetivo": round(m.ObjVal, 2) if tiene_sol else np.nan,
        "cota": round(m.ObjBound, 2) if m.Status != GRB.INFEASIBLE else np.nan,
        "nodos": int(m.NodeCount),
        "variables": m.NumVars,
        "binarias": m.NumBinVars,
        "restricciones": m.NumConstrs,
        "error": error,
    }
    return fila, traza


def correr(tamanos, semillas, incluir_real=True):
    SALIDA.parent.mkdir(parents=True, exist_ok=True)
    hechas = pd.read_csv(SALIDA) if SALIDA.exists() else pd.DataFrame(columns=["instancia", "n", "semilla"])
    listas = set(zip(hechas["instancia"], hechas["n"], hechas["semilla"].astype(str)))
    real = preparar_insumos()

    pendientes = []
    if incluir_real:
        pendientes.append(("real", len(real.hospitales), "-", lambda: real))
    for n in tamanos:
        for s in semillas:
            pendientes.append(("sintetica", n, str(s), lambda n=n, s=s: instancia_sintetica(real, n, s)))

    print(f"Límite de tiempo del MIP de zonas: {heuristica_b.TIEMPO_LIMITE_ZONAS_S} s "
          f"(el del proyecto); tolerancia ±{heuristica_b.TOLERANCIA_DEMANDA_ZONAS:.0%}.", flush=True)
    for tipo, n, semilla, crear in pendientes:
        if (tipo, n, semilla) in listas:
            continue
        insumos = crear()
        fila, traza = medir(insumos)
        fila = {"instancia": tipo, "n": n, "semilla": semilla, "zonas": len(insumos.flota),
                "demanda_total": round(heuristica_b._demanda_media(insumos).sum(), 1), **fila}
        pd.DataFrame([fila]).to_csv(SALIDA, mode="a", header=not SALIDA.exists(), index=False)
        pd.DataFrame([{"instancia": tipo, "n": n, "semilla": semilla,
                       "tiempo_s": round(t, 2), "mejor": b, "cota": c} for t, b, c in traza]
                     ).to_csv(TRAZAS, mode="a", header=not TRAZAS.exists(), index=False)
        gap = "" if pd.isna(fila["gap"]) else f"gap {fila['gap']:.1%}"
        print(f"{tipo:9s} n={n:3d} K={fila['zonas']:2d} semilla={semilla}  {fila['tiempo_mip_s']:7.1f} s  "
              f"{fila['estado']:13s} {gap}  ({fila['variables']} var, {fila['restricciones']} restr)", flush=True)


def correr_nuevo(tamanos, semillas, incluir_real=True):
    """Corre `zonas.generar_zonas` (con su configuración por defecto) en las
    mismas instancias y guarda una fila por instancia en SALIDA_NUEVO."""
    SALIDA_NUEVO.parent.mkdir(parents=True, exist_ok=True)
    hechas = (pd.read_csv(SALIDA_NUEVO) if SALIDA_NUEVO.exists()
              else pd.DataFrame(columns=["instancia", "n", "semilla"]))
    listas = set(zip(hechas["instancia"], hechas["n"], hechas["semilla"].astype(str)))
    real = preparar_insumos()
    pendientes = [("real", len(real.hospitales), "-", lambda: real)] if incluir_real else []
    for n in tamanos:
        for s in semillas:
            pendientes.append(("sintetica", n, str(s), lambda n=n, s=s: instancia_sintetica(real, n, s)))
    for tipo, n, semilla, crear in pendientes:
        if (tipo, n, semilla) in listas:
            continue
        insumos = crear()
        zonas._calculadas.clear()
        inicio = time.perf_counter()
        r = zonas.generar_zonas(insumos)
        fila = {"instancia": tipo, "n": n, "semilla": semilla, "zonas": len(insumos.flota),
                "tiempo_s": round(time.perf_counter() - inicio, 2), "objetivo": round(r.objetivo, 2),
                "metodo": r.metodo, "gap_refinamiento": round(r.gap_refinamiento, 4),
                "tolerancia": r.tolerancia, "avisos": " | ".join(r.avisos)}
        pd.DataFrame([fila]).to_csv(SALIDA_NUEVO, mode="a", header=not SALIDA_NUEVO.exists(), index=False)
        print(f"{tipo:9s} n={n:3d} K={fila['zonas']:2d} semilla={semilla}  {fila['tiempo_s']:7.1f} s  "
              f"obj {fila['objetivo']:9.2f}  {r.metodo}", flush=True)


def comparar():
    """Tabla por tamaño: tiempo y objetivo del generador nuevo contra el MIP
    original (diferencia % del objetivo; negativo = el nuevo arma zonas mejores)."""
    viejo = pd.read_csv(SALIDA)[["instancia", "n", "semilla", "objetivo", "tiempo_mip_s", "estado"]]
    nuevo = pd.read_csv(SALIDA_NUEVO)
    for df in (viejo, nuevo):
        df["semilla"] = df["semilla"].astype(str)
    df = nuevo.merge(viejo, on=["instancia", "n", "semilla"], how="left", suffixes=("_nuevo", "_original"))
    df["dif_pct"] = 100 * (df["objetivo_nuevo"] - df["objetivo_original"]) / df["objetivo_original"]
    tabla = df.groupby(["instancia", "n"]).agg(
        zonas=("zonas", "median"),
        tiempo_nuevo_mediana_s=("tiempo_s", "median"),
        tiempo_nuevo_max_s=("tiempo_s", "max"),
        tiempo_original_mediana_s=("tiempo_mip_s", "median"),
        original_optimas=("estado", lambda e: int((e == "optimo").sum())),
        dif_mediana_pct=("dif_pct", "median"),
        dif_min_pct=("dif_pct", "min"),
        dif_max_pct=("dif_pct", "max"),
    ).round(2).reset_index()
    tabla.to_csv(COMPARACION, index=False)
    print(tabla.to_string(index=False))
    return tabla


# ---------------------------------------------------------------------------
# Resumen y gráfico
# ---------------------------------------------------------------------------


def resumir():
    df = pd.read_csv(SALIDA)
    sint = df[df["instancia"] == "sintetica"]
    resumen = sint.groupby("n").agg(
        zonas=("zonas", "median"),
        instancias=("semilla", "count"),
        optimas=("estado", lambda e: int((e == "optimo").sum())),
        infactibles=("estado", lambda e: int((e == "infactible").sum())),
        tiempo_mediana_s=("tiempo_mip_s", "median"),
        tiempo_max_s=("tiempo_mip_s", "max"),
        gap_mediana=("gap", "median"),
        gap_max=("gap", "max"),
        variables=("variables", "median"),
        restricciones=("restricciones", "median"),
    ).reset_index()
    resumen.to_csv(RESUMEN, index=False)
    print(resumen.to_string(index=False))
    print()
    print(df[df["instancia"] == "real"].to_string(index=False))
    return df, resumen


def graficar(df):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    sint = df[df["instancia"] == "sintetica"]
    real = df[df["instancia"] == "real"]
    limite = heuristica_b.TIEMPO_LIMITE_ZONAS_S
    fig, ejes = plt.subplots(1, 3, figsize=(15, 4.2))

    ax = ejes[0]
    ok = sint["estado"] == "optimo"
    ax.scatter(sint.loc[ok, "n"], sint.loc[ok, "tiempo_mip_s"], color="#2a6fb0", label="óptimo", zorder=3)
    ax.scatter(sint.loc[~ok, "n"], sint.loc[~ok, "tiempo_mip_s"], color="#c0392b", marker="x",
               label="cortado por tiempo", zorder=3)
    ax.plot(sint.groupby("n")["tiempo_mip_s"].median(), color="#555", lw=1)
    if len(real):
        ax.scatter(real["n"], real["tiempo_mip_s"], marker="*", s=180, color="#e6a100",
                   edgecolor="k", label="red real", zorder=4)
    ax.axhline(limite, ls="--", color="#999", lw=1)
    ax.text(ax.get_xlim()[0], limite * 1.08, f" límite {limite} s", color="#777", fontsize=8)
    ax.set_yscale("log")
    ax.set_xlabel("hospitales")
    ax.set_ylabel("tiempo del MIP de zonas (s, escala log)")
    ax.set_title("Tiempo de resolución")
    ax.legend(fontsize=8)

    ax = ejes[1]
    ax.scatter(sint["n"], 100 * sint["gap"], color="#2a6fb0", alpha=0.7)
    ax.plot(100 * sint.groupby("n")["gap"].median(), color="#555", lw=1)
    ax.set_xlabel("hospitales")
    ax.set_ylabel("gap al terminar (%)")
    ax.set_ylim(-3, 103)
    ax.set_title(f"Gap al óptimo (límite {limite} s)")

    ax = ejes[2]
    tr = pd.read_csv(TRAZAS)
    tr = tr[(tr["instancia"] == "sintetica") & (tr["semilla"].astype(str) == "0")]
    colores = plt.cm.viridis(np.linspace(0, 0.9, tr["n"].nunique()))
    for color, (n, g) in zip(colores, tr.groupby("n")):
        g = g[np.isfinite(g["mejor"]) & (g["mejor"] < 1e30)].sort_values("tiempo_s")
        if g.empty:
            continue
        gap = 100 * (g["mejor"] - g["cota"]).clip(lower=0) / g["mejor"].abs().clip(lower=1e-9)
        ax.plot(g["tiempo_s"].clip(lower=0.1), gap, color=color, label=f"n={n}")
    ax.set_xscale("log")
    ax.set_xlabel("tiempo (s, escala log)")
    ax.set_ylabel("gap (%)")
    ax.set_ylim(-3, 103)
    ax.set_title("Evolución del gap (semilla 0)")
    ax.legend(fontsize=7, ncol=2)

    fig.tight_layout()
    fig.savefig(GRAFICO, dpi=150)
    print(f"Gráfico: {GRAFICO.relative_to(RAIZ)}")


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--tamanos", type=int, nargs="+", default=TAMANOS)
    p.add_argument("--semillas", type=int, nargs="+", default=SEMILLAS)
    p.add_argument("--sin-real", action="store_true", help="no correr la red real")
    p.add_argument("--grafico", action="store_true", help="sólo rehacer tabla y gráfico")
    p.add_argument("--nuevo", action="store_true", help="correr zonas.generar_zonas y comparar")
    p.add_argument("--comparar", action="store_true", help="sólo rehacer la comparación")
    args = p.parse_args()
    if args.nuevo or args.comparar:
        if args.nuevo:
            tamanos = args.tamanos if args.tamanos != TAMANOS else TAMANOS_NUEVO
            correr_nuevo(tamanos, args.semillas, incluir_real=not args.sin_real)
        comparar()
        return
    if not args.grafico:
        correr(args.tamanos, args.semillas, incluir_real=not args.sin_real)
    df, _ = resumir()
    graficar(df)


if __name__ == "__main__":
    main()
