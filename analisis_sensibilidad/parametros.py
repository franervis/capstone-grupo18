"""Sensibilidad de parámetros (PLAN_ENTREGA_FINAL.md, paso 3 y "Sensibilidad de parámetros").

Mueve un parámetro a la vez y corre el año simulado con la metodología y el
caso base. Parámetros disponibles:

- inventario: inventario inicial y mínimo del domingo, juntos y con el mismo
  porcentaje en banco y hospitales (`inventario_inicial_*_factor`).
  Valores: 0%, 5%, 10% (actual), 15% y 20%.
- pi: costo por unidad faltante π (`costo_shortage`). También castiga no cumplir
  el mínimo del domingo. Valores: 1.150, 2.300 (actual), 4.600 y 11.500.
- km: costo por km recorrido (`costo_km`). Valores: 323, 645 (actual), 968 y 1.290.
- vida_util: días que una unidad se puede usar (`shelf_life`): con L, se usa con
  edad 0 a L-1 y se bota al cumplir L. Valores: 4, 5 (actual) y 6 (las otras dos
  interpretaciones de "5 días" prometidas en el Informe 2).
- flota: número de vehículos de 143 unidades. Valores: 4, 5 (actual), 6 y 7. La
  flota se cambia con `horizonte_rodante.con_flota` y las zonas de la
  metodología se arman con `zonas.generar_zonas` para cada K (con K = 5 se usan
  las oficiales, que son las mismas). El caso base arma sus propias zonas y su β
  desde la flota, así que también reacciona a K. El modelo no tiene costo fijo
  por vehículo: el resumen agrega el ahorro operacional anual por vehículo
  adicional, para compararlo con lo que cuesta un vehículo.
- almacenamiento: costos por unidad que pasa la noche en el banco y en los
  hospitales (`costo_holding_banco` y `costo_holding_hospital`), multiplicados
  por un mismo factor. Valores: ×0,5, ×1 (actual), ×1,5 y ×2.

El parámetro se cambia sólo en memoria: `datos/parametros.csv` no se toca (de él
dependen los resultados publicados y las huellas del análisis de riesgos).

Diseño
------
El mismo del análisis de riesgos (`codigo/evaluacion_riesgos.py`): año simulado,
52 semanas encadenadas, entorno de referencia, misma semilla por semana, 30
escenarios para la metodología (1 para el caso base) y las mismas zonas
(`analisis_riesgos/resultados/simulado/zonas.json`). Todas las corridas ven la
misma oferta y demanda, así que la comparación entre valores es pareada.

- Metodología: zonas + Held–Karp con λ = cfg.LAMBDA_EQUIDAD (2.000.000) en el
  calendario y en las cantidades. Las zonas y las rutas no cambian con el costo
  por km (las rutas de Held–Karp son las más cortas).
- Caso base: la política agnóstica (`caso_base_agnostico.politica()`). Es una regla
  fija: no decide mirando π ni el costo por km; sólo cambia cómo se valoriza su costo.

Comparar el costo entre valores de π o del costo por km mezcla dos cosas: que la
operación cambia y que el mismo resultado se valoriza a otro precio. Por eso el
resumen agrega `costo_a_precio_actual`: la operación de cada corrida valorizada
con el valor actual del parámetro. Esa columna muestra sólo el cambio de operación.

Uso, desde la raíz del repo (con el computador enchufado y la tapa abierta):

    caffeinate -i .venv/bin/python -m analisis_sensibilidad.parametros pi
    caffeinate -i .venv/bin/python -m analisis_sensibilidad.parametros km --valores 323 968 1290
    .venv/bin/python -m analisis_sensibilidad.parametros pi --politicas caso_base   # minutos
    .venv/bin/python -m analisis_sensibilidad.parametros km --valores 645 --semanas 1   # prueba corta
    .venv/bin/python -m analisis_sensibilidad.parametros pi --solo-resumen
    caffeinate -i .venv/bin/python -m analisis_sensibilidad.parametros vida_util --valores 4 6

Guarda cada semana apenas termina; si se corta, se relanza y sigue donde quedó.

Valor actual en otro computador: todas las corridas de un parámetro tienen que
hacerse en el mismo equipo (con la tolerancia del 1% y otra versión de Gurobi
los resultados no se reproducen exactamente). En el Mac donde se corrió el
paso 3, el valor actual de π, del costo por km y de la vida útil es la misma corrida que el
inventario al 10% (`resultados/referencia/metodologia_10.csv`). Si no existe el
archivo propio del valor actual, el resumen usa ese y lo marca en la columna
`origen`. En cualquier otro computador hay que correr el valor actual.
"""

import argparse
import dataclasses
import json
import multiprocessing
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

import pandas as pd

from codigo import caso_base_agnostico, horizonte_rodante, metodologia_zonas, modelo_comun, simulacion, zonas as generador_zonas
from codigo import configuracion as cfg
from codigo import evaluacion_riesgos as er

RAIZ = Path(__file__).resolve().parents[1]
CARPETA = Path(__file__).resolve().parent / "resultados"
ZONAS = RAIZ / "analisis_riesgos" / "resultados" / "simulado" / "zonas.json"
POLITICAS = ("metodologia", "caso_base")
ENTORNO = "referencia"
NOMBRES = {"metodologia": "Metodología (λ = 2.000.000)", "caso_base": "Caso base"}


@dataclasses.dataclass(frozen=True)
class Parametro:
    claves: tuple          # nombres en insumos.parametros
    valores: tuple         # valores por defecto
    actual: float          # valor vigente (referencia de comparación)
    titulo: str            # para gráficos y tablas
    carpeta: str           # subcarpeta de resultados/<entorno>/ ("" = la del paso 3)
    sufijo: str            # sufijo de resumen_/semanal_/evolucion_
    etiqueta: callable     # valor -> texto del nombre de archivo
    leyenda: callable      # valor -> texto de la leyenda
    columna: str = "factor"     # columna con el valor del parámetro en los CSV
    columna_costo: str = None   # componente de costo que depende del parámetro
    columna_cantidad: str = None  # cantidad física que lo multiplica
    multiplica: bool = False      # True: el valor es un factor sobre los valores actuales de las claves


def _miles(v):
    return f"{v:,.0f}".replace(",", ".")


PARAMETROS = {
    "inventario": Parametro(
        claves=("inventario_inicial_banco_factor", "inventario_inicial_hospital_factor"),
        valores=(0.0, 0.05, 0.10, 0.15, 0.20), actual=0.10,
        titulo="inventario inicial y final", carpeta="", sufijo="",
        etiqueta=lambda v: f"{round(100 * v):02d}", leyenda=lambda v: f"{round(100 * v)}%"),
    "pi": Parametro(
        claves=("costo_shortage",), valores=(1150, 2300, 4600, 11500), actual=2300,
        titulo="costo de faltante π", carpeta="pi", sufijo="pi_",
        etiqueta=lambda v: f"{int(v)}", leyenda=lambda v: f"π = {_miles(v)}", columna="valor_pi",
        columna_costo="costo_shortage", columna_cantidad="unidades_faltantes"),
    "km": Parametro(
        claves=("costo_km",), valores=(323, 645, 968, 1290), actual=645,
        titulo="costo por km", carpeta="km", sufijo="km_",
        etiqueta=lambda v: f"{int(v)}", leyenda=lambda v: f"{_miles(v)} por km", columna="valor_costo_km",
        columna_costo="costo_transporte", columna_cantidad="km"),
    # No es un precio, así que no hay costo a precio actual: se compara el costo directo.
    "vida_util": Parametro(
        claves=("shelf_life",), valores=(4, 5, 6), actual=5,
        titulo="vida útil", carpeta="vida_util", sufijo="vida_util_",
        etiqueta=lambda v: f"{int(v)}", leyenda=lambda v: f"{int(v)} días", columna="valor_vida_util"),
    "flota": Parametro(
        claves=(), valores=(4, 5, 6, 7), actual=5,
        titulo="tamaño de la flota", carpeta="flota", sufijo="flota_",
        etiqueta=lambda v: f"{int(v)}", leyenda=lambda v: f"{int(v)} vehículos", columna="vehiculos"),
    "almacenamiento": Parametro(
        claves=("costo_holding_banco", "costo_holding_hospital"), valores=(0.5, 1.0, 1.5, 2.0), actual=1.0,
        titulo="costo de almacenamiento", carpeta="almacenamiento", sufijo="almacenamiento_",
        etiqueta=lambda v: f"{round(100 * v):03d}", leyenda=lambda v: f"×{v:g}".replace(".", ","),
        columna="factor_almacenamiento", columna_costo="costo_holding", multiplica=True),
}
CAPACIDAD_VEHICULO = 143


def _valor(nombre, v):
    """Los costos y la vida útil son enteros; el inventario es una fracción; la flota, un número de vehículos."""
    # El almacenamiento (`multiplica`) es un factor, también fraccionario.
    return float(v) if nombre == "inventario" or PARAMETROS[nombre].multiplica else int(round(v))


# ---------------------------------------------------------------------------
# Insumos, políticas y rutas
# ---------------------------------------------------------------------------


def con_valor(insumos, nombre, valor):
    """Copia de los insumos con el parámetro en `valor` (sólo en memoria)."""
    if nombre == "flota":
        return horizonte_rodante.con_flota(insumos, [CAPACIDAD_VEHICULO] * int(valor))
    # Si el parámetro `multiplica` (almacenamiento), `valor` es un factor sobre el valor actual de cada clave.
    p = PARAMETROS[nombre]
    nuevos = {c: int(round(insumos.parametros[c] * valor)) if p.multiplica else valor for c in p.claves}
    return dataclasses.replace(insumos, parametros={**insumos.parametros, **nuevos})


def zonas_para(nombre, insumos, valor, entorno=ENTORNO):
    """Zonas de la metodología. Para la flota se arman con `zonas.generar_zonas`
    y se guardan en resultados/<entorno>/flota/zonas_<K>.json (si ya existen, se
    reutilizan, para que reanudar dé lo mismo). Con K = 5 se usan las oficiales."""
    oficiales = json.loads(ZONAS.read_text())
    if nombre != "flota" or int(valor) == len(oficiales):
        return oficiales
    archivo = CARPETA / entorno / PARAMETROS[nombre].carpeta / f"zonas_{int(valor)}.json"
    if archivo.exists():
        return json.loads(archivo.read_text())
    resultado = generador_zonas.generar_zonas(insumos)
    archivo.parent.mkdir(parents=True, exist_ok=True)
    archivo.write_text(json.dumps(resultado.zonas))
    print(f"Zonas para {int(valor)} vehículos ({resultado.metodo}):\n{resultado.describir().to_string()}", flush=True)
    return resultado.zonas


def resolvedores(politica, insumos, zonas):
    if politica == "caso_base":
        return caso_base_agnostico.politica()
    lam = cfg.LAMBDA_EQUIDAD
    calendario = metodologia_zonas.preparar_resolvedor(insumos, zonas, lam=lam)

    def cantidades(escenarios, estado, cal, insumos_):
        return modelo_comun.resolver_modelo_cantidades(escenarios, estado, cal, insumos_, lam=lam)

    return {"resolver_calendario": calendario, "resolver_cantidades": cantidades}


def ruta(nombre, entorno, politica, valor):
    p = PARAMETROS[nombre]
    return CARPETA / entorno / p.carpeta / f"{politica}_{p.etiqueta(valor)}.csv"


def ruta_resultado(nombre, entorno, politica, valor):
    """(ruta, origen). Para el valor actual de π, km o vida útil sin corrida propia, usa la
    corrida del inventario al 10% (mismo diseño), si existe."""
    propia = ruta(nombre, entorno, politica, valor)
    if propia.exists() or nombre == "inventario" or valor != PARAMETROS[nombre].actual:
        return propia, "propia"
    paso3 = ruta("inventario", entorno, politica, PARAMETROS["inventario"].actual)
    return (paso3, "paso 3 (inventario al 10%)") if paso3.exists() else (propia, "propia")


# ---------------------------------------------------------------------------
# Corrida (misma lógica que evaluacion_riesgos.correr)
# ---------------------------------------------------------------------------


def correr(nombre, politica, valor, entorno=ENTORNO, limite=52):
    base, semanas = er.cargar_experimento("simulado")
    semanas = er.semanas_entorno(semanas, entorno)
    insumos = con_valor(base, nombre, valor)
    zonas = zonas_para(nombre, insumos, valor, entorno) if politica == "metodologia" else None
    resolv = resolvedores(politica, insumos, zonas)
    n = 1 if politica == "caso_base" else cfg.N_ESCENARIOS_DEFAULT
    p = PARAMETROS[nombre]

    archivo = ruta(nombre, entorno, politica, valor)
    archivo.parent.mkdir(parents=True, exist_ok=True)
    tabla = pd.read_csv(archivo) if archivo.exists() else pd.DataFrame()
    er.validar_avance(tabla, semanas)
    filas = tabla.to_dict("records")
    estado = er._estado(filas[-1]) if filas else horizonte_rodante.estado_inicial_semana(insumos)
    columna = p.columna
    for semana in semanas[len(filas):limite]:
        inicial = dataclasses.replace(estado, dia=0)
        inicio = time.monotonic()
        resumen, _, registros = simulacion.simular_semana(
            semana, insumos, n, simulacion.generador_modelo_semana(cfg.SEMILLA_RIESGOS, semana.indice),
            estado_inicial=inicial, **resolv,
        )
        estado = registros[-1]["estado_final"]
        filas.append({**resumen, "semana": semana.indice, "fecha_lunes": semana.fecha_lunes.date().isoformat(),
                      "politica": politica, columna: valor, "escenario": entorno,
                      "tiempo_s": time.monotonic() - inicio,
                      "inventario_inicial_banco": int(inicial.inventario_banco.sum()),
                      "inventario_inicial_hospitales": int(inicial.inventario_hospitales.sum()),
                      "inventario_final_banco": int(estado.inventario_banco.sum()),
                      "inventario_final_hospitales": int(estado.inventario_hospitales.sum()),
                      "estado_final_banco": json.dumps(estado.inventario_banco.tolist()),
                      "estado_final_hospitales": json.dumps(estado.inventario_hospitales.tolist())})
        er._csv_atomico(archivo, pd.DataFrame(filas))
        f = filas[-1]
        print(f"{politica:11s} {p.leyenda(valor):>16s} semana {semana.indice:02d}: "
              f"costo {f['costo_operacional']:,.0f}; servicio {f['fill_rate_red']:.1%}; {f['tiempo_s']:.0f} s",
              flush=True)


# ---------------------------------------------------------------------------
# Resumen y gráfico
# ---------------------------------------------------------------------------


def _edad_media(t):
    """Edad media (días) del inventario al cierre del domingo, banco y hospitales, en el año."""
    unidades = edad = 0
    for banco, hospitales in zip(t.estado_final_banco, t.estado_final_hospitales):
        for fila in [json.loads(banco)] + json.loads(hospitales):
            unidades += sum(fila)
            edad += sum(a * u for a, u in enumerate(fila))
    return edad / unidades if unidades else float("nan")


def a_precio_actual(p, valor, costo, componente, cantidad=None):
    """Costo de la corrida con el parámetro en su valor actual: sólo cambia el
    componente que depende de él. Con un factor (`multiplica`), el componente es
    lineal en el factor; si no, es el precio actual por la cantidad física."""
    if p.multiplica:
        return costo - componente + componente * p.actual / valor
    return costo - componente + p.actual * cantidad


def resumir(nombre, entorno=ENTORNO, valores=None, politicas=POLITICAS):
    p = PARAMETROS[nombre]
    valores = sorted(valores or p.valores)
    base, _ = er.cargar_experimento("simulado")
    filas, tablas = [], {}
    for politica in politicas:
        for valor in valores:
            archivo, origen = ruta_resultado(nombre, entorno, politica, valor)
            if not archivo.exists():
                continue
            t = pd.read_csv(archivo).sort_values("semana")
            tablas[politica, valor] = t
            r, h, _ = er.resumir_tabla(t, con_valor(base, nombre, valor))
            sjm = h[h.hospital.str.contains("Maipo")].iloc[0]
            fila = {
                "entorno": entorno, "politica": politica, p.columna: valor,
                "semanas": r["semanas"], "origen": origen,
                "costo_operacional": r["costo_operacional"],
                "costo_holding": t.costo_holding.mean(),
                "costo_holding_banco": t.costo_holding_banco.mean(),
                "costo_holding_hospitales": t.costo_holding_hospitales.mean(),
                "costo_shortage": t.costo_shortage.mean(), "costo_transporte": t.costo_transporte.mean(),
                "costo_wastage": t.costo_wastage.mean(),
                "fill_rate_red": r["fill_rate_red_acumulado"], "fill_rate_sjm": sjm.fill_rate,
                "unidades_faltantes": t.unidades_faltantes.mean(), "km": t.km.mean(), "visitas": t.visitas.mean(),
                "unidades_vencidas": t.unidades_vencidas.mean(), "wastage_rate": t.wastage_rate.mean(),
                "oferta_no_admitida": t.oferta_no_admitida.mean(),
                "tasa_oferta_no_admitida": r["tasa_oferta_no_admitida_acumulada"],
                "deficit_terminal": t.deficit_terminal.mean(),
                "penalizacion_terminal": t.penalizacion_terminal.mean(),
                "inventario_final_medio": (t.inventario_final_banco + t.inventario_final_hospitales).mean(),
                "edad_media_final": _edad_media(t),
                "peor_hospital": r["hospital_peor_atendido"], "fill_rate_peor": r["fill_rate_peor_hospital"],
                "brecha": r["brecha_hospitales"],
                "calendarios_en_tolerancia": r["calendarios_en_tolerancia"],
                "cantidades_en_tolerancia": r["semanas_cantidades_en_tolerancia"],
            }
            if p.columna_costo:
                fila["costo_a_precio_actual"] = a_precio_actual(
                    p, valor, fila["costo_operacional"], fila[p.columna_costo], fila.get(p.columna_cantidad))
            filas.append(fila)
    if not filas:
        print("Sin resultados todavía.")
        return
    resumen = pd.DataFrame(filas)
    clave = p.columna
    for politica in politicas:
        ref = resumen[(resumen.politica == politica) & (resumen[clave] == p.actual)]
        if len(ref):
            m = resumen.politica == politica
            resumen.loc[m, "costo_vs_actual"] = resumen.loc[m, "costo_operacional"] / ref.costo_operacional.iloc[0] - 1
            if p.columna_costo:
                resumen.loc[m, "costo_a_precio_actual_vs_actual"] = (
                    resumen.loc[m, "costo_a_precio_actual"] / ref.costo_operacional.iloc[0] - 1)
            if nombre == "flota":
                # Ahorro operacional en el año (52 semanas) por cada vehículo sobre o bajo 5.
                dif = resumen.loc[m, clave] - p.actual
                ahorro = 52 * (ref.costo_operacional.iloc[0] - resumen.loc[m, "costo_operacional"])
                resumen.loc[m, "ahorro_anual_vs_actual"] = ahorro
                resumen.loc[m, "ahorro_anual_por_vehiculo"] = (ahorro / dif).where(dif != 0)
    CARPETA.mkdir(parents=True, exist_ok=True)
    resumen.to_csv(CARPETA / f"resumen_{p.sufijo}{entorno}.csv", index=False)
    semanal = pd.concat(t.assign(**{clave: v}) for (_, v), t in tablas.items())[
        ["politica", clave, "semana", "fecha_lunes", "costo_operacional", "fill_rate_red", "costo_holding",
         "costo_shortage", "costo_transporte", "unidades_faltantes", "km", "unidades_vencidas",
         "oferta_no_admitida", "deficit_terminal"]]
    semanal.to_csv(CARPETA / f"semanal_{p.sufijo}{entorno}.csv", index=False)
    with pd.option_context("display.width", 250, "display.max_columns", 50):
        print(resumen.drop(columns=["entorno"]).round(4).to_string(index=False))
    dibujar(nombre, tablas, entorno)


# Rampa secuencial azul (un tono, claro -> oscuro): los valores son un orden.
RAMPA = ("#86b6ef", "#5598e7", "#2a78d6", "#1c5cab", "#104281")


def dibujar(nombre, tablas, entorno):
    """Diferencia semana a semana frente al valor actual, una línea por valor.

    Se grafica la diferencia y no el valor, porque la estacionalidad mueve el
    costo semanal mucho más que el parámetro. Para π y el costo por km, el costo
    se valoriza al precio actual, para ver sólo el cambio de operación.
    """
    os.environ.setdefault("MPLCONFIGDIR", str(CARPETA / ".matplotlib"))
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    p = PARAMETROS[nombre]
    politicas = [q for q in POLITICAS if (q, p.actual) in tablas]
    if not politicas:
        return
    valores = sorted({v for _, v in tablas})
    color = {v: RAMPA[min(i, len(RAMPA) - 1)] for i, v in enumerate(valores)}

    def costo(t, valor):
        if not p.columna_costo:
            return t.costo_operacional
        return a_precio_actual(p, valor, t.costo_operacional, t[p.columna_costo],
                               t[p.columna_cantidad] if p.columna_cantidad else None)

    fig, ejes = plt.subplots(len(politicas), 2, figsize=(13, 4.2 * len(politicas)), sharex=True, squeeze=False)
    for fila, politica in enumerate(politicas):
        ref = tablas[politica, p.actual].set_index("semana")
        for valor in valores:
            t = tablas.get((politica, valor))
            if t is None:
                continue
            t = t.set_index("semana")
            comun = t.index.intersection(ref.index)
            actual = valor == p.actual
            kw = dict(color=color[valor], lw=1.2 if actual else 2, ls="--" if actual else "-",
                      label=p.leyenda(valor) + (" (actual)" if actual else ""))
            # Redondeo para no graficar ruido de punto flotante (~1e-13) como si fuera diferencia.
            ejes[fila, 0].plot(comun, ((costo(t, valor)[comun] - costo(ref, p.actual)[comun]) / 1e3).round(3), **kw)
            ejes[fila, 1].plot(comun, 100 * (t.fill_rate_red[comun] - ref.fill_rate_red[comun]), **kw)
        precio = " a precio actual" if p.columna_costo else ""
        ejes[fila, 0].set_ylabel(f"{NOMBRES[politica]}\nCosto{precio} frente al actual (miles UM)")
        ejes[fila, 1].set_ylabel("Servicio frente al actual (puntos)")
        for ax in ejes[fila]:
            ax.axhline(0, color="#9a9a9a", lw=.8)
            ax.grid(alpha=.2)
            for lado in ("top", "right"):
                ax.spines[lado].set_visible(False)
        ejes[fila, 1].legend(title=p.titulo.capitalize(), fontsize=8, title_fontsize=8, frameon=False)
    for ax in ejes[-1]:
        ax.set_xlabel("Semana del año simulado")
    fig.suptitle(f"Sensibilidad: {p.titulo} · entorno {entorno}")
    fig.tight_layout()
    fig.savefig(CARPETA / f"evolucion_{p.sufijo}{entorno}.png", dpi=160)
    plt.close(fig)


# ---------------------------------------------------------------------------


def main(argumentos=None, parametro=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    if parametro is None:
        p.add_argument("parametro", choices=sorted(PARAMETROS))
    p.add_argument("--valores", "--factores", dest="valores", type=float, nargs="+", default=None,
                   help="valores a correr (por defecto, los del plan)")
    p.add_argument("--politicas", choices=POLITICAS, nargs="+", default=list(POLITICAS))
    p.add_argument("--entorno", choices=er.ESCENARIOS, default=ENTORNO)
    p.add_argument("--semanas", type=int, default=52)
    p.add_argument("--procesos", type=int, default=1)
    p.add_argument("--solo-resumen", action="store_true")
    args = p.parse_args(argumentos)
    nombre = parametro or args.parametro
    valores = [_valor(nombre, v) for v in (args.valores or PARAMETROS[nombre].valores)]
    if not args.solo_resumen:
        trabajos = [(pol, v) for pol in args.politicas for v in valores]
        if "metodologia" in args.politicas:
            er.comprobar_licencia()
        if args.procesos > 1 and len(trabajos) > 1:
            with ProcessPoolExecutor(max_workers=args.procesos,
                                     mp_context=multiprocessing.get_context("spawn")) as pool:
                futuros = [pool.submit(correr, nombre, pol, v, args.entorno, args.semanas) for pol, v in trabajos]
                for fut in as_completed(futuros):
                    fut.result()
        else:
            for pol, v in trabajos:
                correr(nombre, pol, v, args.entorno, args.semanas)
    # El resumen incluye siempre el valor actual (y, si existen, los demás valores del plan).
    resumir(nombre, args.entorno, sorted(set(valores) | set(PARAMETROS[nombre].valores)), args.politicas)


if __name__ == "__main__":
    sys.exit(main())
