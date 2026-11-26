"""Simulación y análisis de riesgos de la metodología del informe §5.5.4.

Ejecutar desde la raíz: python -m codigo.evaluacion_riesgos
Cada política vive referencia/favorable/neutro/desfavorable con pronósticos
sin recalibrar, 30 escenarios y semanas encadenadas. Guarda cada semana de
forma atómica y valida la configuración antes de reanudar. No sobrescribe
las corridas oficiales anteriores. Ver analisis_riesgos/README.md.
"""

import argparse
import dataclasses
import functools
import hashlib
import json
import math
import multiprocessing
import os
import sys
import time
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor, as_completed

import gurobipy as gp
import numpy as np
import pandas as pd

from codigo import caso_base_agnostico, configuracion as cfg, evaluacion_historica, kpis
from codigo import horizonte_rodante, metodologia_zonas, modelo_comun, simulacion

RAIZ = Path(__file__).resolve().parents[1]
ESCENARIOS = ("referencia", "favorable", "neutro", "desfavorable")
POLITICAS = ("caso_base", "metodologia")
KPIS_RESUMEN = (
    "costo_operacional", "costo_transporte", "costo_holding_banco", "costo_holding_hospitales",
    "costo_shortage", "costo_wastage", "deficit_terminal", "fill_rate_red", "unidades_faltantes",
    "unidades_vencidas", "oferta_no_admitida", "tasa_oferta_no_admitida", "km", "visitas", "tiempo_s",
)


def _sha(ruta):
    return hashlib.sha256(Path(ruta).read_bytes()).hexdigest()


def _json_atomico(ruta, valor):
    temporal = ruta.with_suffix(ruta.suffix + ".tmp")
    temporal.write_text(json.dumps(valor, ensure_ascii=False, indent=2) + "\n")
    os.replace(temporal, ruta)


def _csv_atomico(ruta, tabla):
    temporal = ruta.with_suffix(ruta.suffix + ".tmp")
    tabla.to_csv(temporal, index=False)
    os.replace(temporal, ruta)


def cargar_experimento(conjunto):
    if conjunto == "simulado":
        from codigo.correr_anio_simulado import cargar_anio
        insumos = horizonte_rodante.preparar_insumos()
        semanas = cargar_anio(insumos)
    else:
        insumos = evaluacion_historica.preparar_insumos()  # ajuste 2022–2023
        semanas = evaluacion_historica.semanas_historicas(insumos)
    if len(semanas) != 52 or any((b.fecha_lunes - a.fecha_lunes).days != 7
                                for a, b in zip(semanas, semanas[1:])):
        raise ValueError("Se necesitan las 52 semanas consecutivas completas.")
    return insumos, semanas


def preparar_manifiesto(carpeta, conjunto, insumos, semanas):
    """Rechaza reanudar con código, datos, fechas, semilla o parámetros distintos."""
    archivos = sorted((RAIZ / "datos").glob("*.csv"))
    archivos += [RAIZ / "resultados/semanas_simuladas_consecutivas_2024.csv"]
    archivos += [RAIZ / "codigo" / nombre for nombre in (
        "configuracion.py", "metodologia_zonas.py", "evaluacion_riesgos.py", "modelo_comun.py",
        "generacion_columnas.py", "heuristica_b.py", "simulacion.py", "horizonte_rodante.py",
        "kpis.py", "caso_base.py", "caso_base_agnostico.py", "evaluacion_historica.py",
        "distribuciones.py", "escenarios.py", "cargador_datos.py", "correr_anio_simulado.py",
    )]
    manifest = {
        "version": 1, "conjunto": conjunto, "semilla": cfg.SEMILLA_RIESGOS,
        "n_escenarios": cfg.N_ESCENARIOS_DEFAULT, "lambda": cfg.LAMBDA_EQUIDAD,
        "procesos": cfg.PROCESOS_RIESGOS,
        "pronosticos": "originales sin recalibrar; solo la oferta del día se observa",
        "entornos": {"referencia": {"demanda": 1, "oferta": 1, "ruido": 0}, **cfg.ESCENARIOS_CONSTRUIDOS},
        "parametros": insumos.parametros, "hospitales": list(insumos.hospitales["nombre"]),
        "fechas": [s.fecha_lunes.date().isoformat() for s in semanas],
        "gurobi": list(gp.gurobi.version()), "numpy": np.__version__, "pandas": pd.__version__,
        "archivos_sha256": {str(p.relative_to(RAIZ)): _sha(p) for p in archivos},
    }
    ruta = carpeta / "manifiesto.json"
    if ruta.exists():
        if json.loads(ruta.read_text()) != manifest:
            raise ValueError("La configuración/código/datos cambiaron. Use otra --salida para no mezclar corridas.")
    else:
        if list(carpeta.glob("*/*.csv")):
            raise ValueError("Hay resultados sin manifiesto; use otra carpeta de salida.")
        _json_atomico(ruta, manifest)
    return manifest


def comprobar_licencia():
    """Detecta la licencia limitada antes de construir un modelo grande."""
    with gp.Env(empty=True) as env:
        env.setParam("OutputFlag", 0)
        env.start()
        with gp.Model(env=env) as modelo:
            modelo.addVars(2001)
            modelo.optimize()


def semanas_entorno(semanas, escenario):
    return evaluacion_historica.escenario_construido(
        semanas, "real" if escenario == "referencia" else escenario, cfg.SEMILLA_ESCENARIOS,
    )


def validar_avance(tabla, semanas):
    """El archivo debe ser un prefijo completo de la misma realidad, sin duplicados."""
    if len(tabla) > len(semanas):
        raise ValueError("El avance tiene más semanas que el experimento.")
    for fila, semana in zip(tabla.to_dict("records"), semanas):
        if (int(fila["semana"]) != semana.indice
                or pd.Timestamp(fila["fecha_lunes"]) != semana.fecha_lunes
                or int(fila["oferta_total"]) != int(semana.oferta.sum())
                or any(int(fila[f"demanda_h{i:02d}"]) != int(d)
                       for i, d in enumerate(semana.demanda.sum(axis=0)))):
            raise ValueError("El avance no coincide con las semanas/realizaciones del experimento.")


def _estado(fila):
    return modelo_comun.EstadoSistema(
        dia=0, inventario_banco=np.array(json.loads(fila["estado_final_banco"]), dtype=int),
        inventario_hospitales=np.array(json.loads(fila["estado_final_hospitales"]), dtype=int),
    )


def correr(carpeta, politica, escenario, semanas, insumos, resolver=None, limite=52, terminar=None):
    ruta = carpeta / escenario / f"{politica}.csv"
    ruta.parent.mkdir(parents=True, exist_ok=True)
    tabla = pd.read_csv(ruta) if ruta.exists() else pd.DataFrame()
    validar_avance(tabla, semanas)
    filas = tabla.to_dict("records")
    estado = _estado(filas[-1]) if filas else horizonte_rodante.estado_inicial_semana(insumos)
    # λ va en el calendario y en las cantidades (§16), como en evaluacion_riesgos_kpis.
    # Antes del 2026-11-17 sólo iba en el calendario: las cantidades corrían con λ = 0.
    lam = 0 if politica == "caso_base" else getattr(resolver, "lam", 0)
    resolvedores = (caso_base_agnostico.politica() if politica == "caso_base"
                   else {"resolver_calendario": resolver,
                         "resolver_cantidades": functools.partial(modelo_comun.resolver_modelo_cantidades, lam=lam)})
    n = 1 if politica == "caso_base" else cfg.N_ESCENARIOS_DEFAULT
    for semana in semanas[len(filas):limite]:
        if terminar is not None and time.monotonic() >= terminar:
            break
        inicial = dataclasses.replace(estado, dia=0)
        inicio = time.monotonic()
        resumen, _, registros = simulacion.simular_semana(
            semana, insumos, n, simulacion.generador_modelo_semana(cfg.SEMILLA_RIESGOS, semana.indice),
            estado_inicial=inicial, **resolvedores,
        )
        estado = registros[-1]["estado_final"]
        fila = {**resumen, "semana": semana.indice, "fecha_lunes": semana.fecha_lunes.date().isoformat(),
                "politica": politica, "escenario": escenario, "lambda_equidad": lam,
                "tiempo_s": time.monotonic() - inicio,
                "inventario_inicial_banco": int(inicial.inventario_banco.sum()),
                "inventario_inicial_hospitales": int(inicial.inventario_hospitales.sum()),
                "inventario_final_banco": int(estado.inventario_banco.sum()),
                "inventario_final_hospitales": int(estado.inventario_hospitales.sum()),
                "estado_final_banco": json.dumps(estado.inventario_banco.tolist()),
                "estado_final_hospitales": json.dumps(estado.inventario_hospitales.tolist())}
        filas.append(fila)
        _csv_atomico(ruta, pd.DataFrame(filas))
        print(f"{politica:11s} {escenario:12s} semana {semana.indice:02d}: "
              f"costo {fila['costo_operacional']:,.0f}; servicio {fila['fill_rate_red']:.1%}; "
              f"{fila['tiempo_s']:.1f} s", flush=True)
    return pd.DataFrame(filas)


def _correr_metodologia(carpeta, escenario, semanas, insumos, zonas, limite, terminar):
    """Un entorno independiente por proceso, con su propia sesión de Gurobi."""
    resolver = metodologia_zonas.preparar_resolvedor(insumos, zonas, lam=cfg.LAMBDA_EQUIDAD)
    correr(carpeta, "metodologia", escenario, semanas, insumos, resolver, limite, terminar)


def racha_maxima(valores):
    mayor = actual = 0
    for v in valores:
        actual = actual + 1 if v else 0
        mayor = max(mayor, actual)
    return mayor


def costo_cola(valores, masa=cfg.COLA_COSTO_RIESGOS):
    """Media del peor `masa` empírico, ponderando la observación de frontera."""
    x = np.sort(np.asarray(valores, dtype=float))[::-1]
    if len(x) == 0 or not 0 < masa <= 1:
        raise ValueError("La cola requiere datos y una masa en (0, 1].")
    cantidad = len(x) * masa
    enteros = int(math.floor(cantidad))
    resto = cantidad - enteros
    return float((x[:enteros].sum() + (resto * x[enteros] if resto > 0 else 0)) / cantidad)


def resumir_tabla(tabla, insumos):
    """Estadísticos descriptivos; las semanas encadenadas no son réplicas iid."""
    if tabla.empty:
        return {}, pd.DataFrame(), pd.DataFrame()
    t = tabla.sort_values("semana")
    hospitales, temporal = [], []
    for i, nombre in enumerate(insumos.hospitales["nombre"]):
        demanda, faltante = t[f"demanda_h{i:02d}"], t[f"faltante_h{i:02d}"]
        fr = 1 - faltante / demanda.replace(0, np.nan)
        validos = fr.notna()
        fila = {"hospital": nombre, "demanda": int(demanda.sum()), "faltante": int(faltante.sum()),
                "fill_rate": 1 - faltante.sum() / demanda.sum() if demanda.sum() else np.nan,
                "peor_fill_rate_semanal": fr.min(), "semanas_con_demanda": int(validos.sum()),
                "semanas_sin_atencion": int(((faltante == demanda) & (demanda > 0)).sum())}
        for umbral in cfg.UMBRALES_SERVICIO_RIESGOS:
            etiqueta = int(round(umbral * 100))
            bajo = (fr < umbral) & validos
            fila[f"semanas_bajo_{etiqueta}"] = int(bajo.sum())
            fila[f"racha_bajo_{etiqueta}"] = racha_maxima(bajo)
        hospitales.append(fila)
        temporal.extend({"semana": int(s), "fecha_lunes": f, "hospital": nombre,
                         "demanda": int(d), "faltante": int(z), "fill_rate": float(r)}
                        for s, f, d, z, r in zip(t.semana, t.fecha_lunes, demanda, faltante, fr))
    h = pd.DataFrame(hospitales)
    peor = h.dropna(subset=["fill_rate"]).sort_values("fill_rate").iloc[0]
    resumen = {"semanas": len(t), "completo": len(t) == 52,
               **{c: float(t[c].mean()) for c in KPIS_RESUMEN if c in t},
               "demanda_anual_observada": int(t.demanda_total.sum()),
               "oferta_anual_observada": int(t.oferta_total.sum()),
               "semanas_oferta_menor_que_demanda": int((t.oferta_total < t.demanda_total).sum()),
               "fill_rate_red_acumulado": 1 - t.unidades_faltantes.sum() / t.demanda_total.sum(),
               "costo_anual_observado": float(t.costo_operacional.sum()),
               "costo_p95_semanal": float(t.costo_operacional.quantile(.95)),
               "costo_medio_peor_10pct": costo_cola(t.costo_operacional),
               "fill_rate_p05_semanal": float(t.fill_rate_red.quantile(.05)),
               "fill_rate_minimo_semanal_red": float(t.fill_rate_red.min()),
               "hospital_peor_atendido": peor.hospital, "fill_rate_peor_hospital": peor.fill_rate,
               "brecha_hospitales": float(h.fill_rate.max() - peor.fill_rate),
               "tasa_oferta_no_admitida_acumulada": float(t.oferta_no_admitida.sum() / t.oferta_total.sum()),
               "calendarios_en_tolerancia": int(t.calendario_optimo.sum()),
               "semanas_cantidades_en_tolerancia": int(t.cantidades_optimas.sum())}
    tmp = pd.DataFrame(temporal)
    for u in cfg.UMBRALES_SERVICIO_RIESGOS:
        resumen[f"semanas_algun_hospital_bajo_{round(100*u)}"] = int(
            tmp.assign(bajo=tmp.fill_rate < u).groupby("semana").bajo.any().sum())
    return resumen, h, tmp


def comparar_pareadas(base, metodo):
    """Solo compara años completos con idénticas realizaciones por hospital."""
    b = base.sort_values("semana").reset_index(drop=True)
    m = metodo.sort_values("semana").reset_index(drop=True)
    columnas = ["semana", "fecha_lunes", "oferta_total"] + [c for c in b if c.startswith("demanda_h")]
    if len(b) != 52 or len(m) != 52 or not b[columnas].equals(m[columnas]):
        raise ValueError("La comparación requiere los mismos 52 períodos y realizaciones completas.")
    filas = []
    for c, mayor_mejor in (("costo_operacional", False), ("fill_rate_red", True),
                           ("unidades_faltantes", False), ("oferta_no_admitida", False), ("km", False)):
        d = m[c] - b[c]
        filas.append({"kpi": c, "diferencia_media_metodologia_menos_base": float(d.mean()),
                      "diferencia_p05": float(d.quantile(.05)), "diferencia_p95": float(d.quantile(.95)),
                      "semanas_mejora": int(((d > 1e-9) if mayor_mejor else (d < -1e-9)).sum()),
                      "semanas_empate": int((d.abs() <= 1e-9).sum()),
                      "semanas_empeora": int(((d < -1e-9) if mayor_mejor else (d > 1e-9)).sum())})
    return pd.DataFrame(filas)


def generar_resumen(carpeta, insumos, graficos=True):
    tablas, resumenes, hospitales, temporal, pares, meses = {}, [], [], [], [], []
    for escenario in ESCENARIOS:
        for politica in POLITICAS:
            ruta = carpeta / escenario / f"{politica}.csv"
            if not ruta.exists():
                continue
            t = pd.read_csv(ruta)
            if t.empty:
                continue
            tablas[escenario, politica] = t
            resumen, h, tmp = resumir_tabla(t, insumos)
            resumenes.append({"escenario": escenario, "politica": politica, **resumen})
            hospitales.append(h.assign(escenario=escenario, politica=politica))
            temporal.append(tmp.assign(escenario=escenario, politica=politica))
            for mes, grupo in t.assign(mes=pd.to_datetime(t.fecha_lunes).dt.month).groupby("mes"):
                meses.append({"escenario": escenario, "politica": politica, "mes": int(mes),
                              "semanas": len(grupo), "costo_operacional": float(grupo.costo_operacional.mean()),
                              "fill_rate_red": float(grupo.fill_rate_red.mean()),
                              "fill_rate_red_acumulado": 1 - grupo.unidades_faltantes.sum() / grupo.demanda_total.sum(),
                              "faltantes_totales": int(grupo.unidades_faltantes.sum()),
                              "oferta_no_admitida_total": int(grupo.oferta_no_admitida.sum())})
        if all((escenario, p) in tablas and len(tablas[escenario, p]) == 52 for p in POLITICAS):
            pares.append(comparar_pareadas(tablas[escenario, "caso_base"], tablas[escenario, "metodologia"])
                         .assign(escenario=escenario))
    if not resumenes:
        return
    r = pd.DataFrame(resumenes)
    h, tmp = pd.concat(hospitales, ignore_index=True), pd.concat(temporal, ignore_index=True)
    _csv_atomico(carpeta / "resumen_escenarios.csv", r)
    _csv_atomico(carpeta / "riesgos_hospitales.csv", h)
    _csv_atomico(carpeta / "evolucion_hospitales.csv", tmp)
    _csv_atomico(carpeta / "resumen_mensual.csv", pd.DataFrame(meses))
    _csv_atomico(carpeta / "comparacion_pareada.csv", pd.concat(pares, ignore_index=True) if pares else pd.DataFrame(
        columns=["escenario", "kpi", "diferencia_media_metodologia_menos_base", "semanas_mejora"]))
    cambios = []
    for politica in POLITICAS:
        referencia = tablas.get(("referencia", politica))
        if referencia is None or len(referencia) != 52:
            continue
        for escenario in ESCENARIOS[1:]:
            t = tablas.get((escenario, politica))
            if t is None or len(t) != 52:
                continue
            cambios.append({"escenario": escenario, "politica": politica,
                            "cambio_costo_semanal": float(t.costo_operacional.mean() - referencia.costo_operacional.mean()),
                            "cambio_costo_relativo": float(t.costo_operacional.mean() / referencia.costo_operacional.mean() - 1),
                            "cambio_servicio_puntos_porcentuales": float(100 * (t.fill_rate_red.mean() - referencia.fill_rate_red.mean())),
                            "cambio_faltantes_semanales": float(t.unidades_faltantes.mean() - referencia.unidades_faltantes.mean())})
    _csv_atomico(carpeta / "cambios_contra_referencia.csv", pd.DataFrame(cambios))
    escribir_informe(carpeta, r, tablas)
    if graficos:
        dibujar(carpeta, tablas, tmp)


def escribir_informe(carpeta, resumen, tablas):
    completas = {(e, p) for e, p in tablas if len(tablas[e, p]) == 52}
    faltan = [f"{e}/{p}" for e in ESCENARIOS for p in POLITICAS if (e, p) not in completas]
    lineas = ["# Simulación y análisis de riesgos", "",
              "Estado: " + ("COMPLETO: 8 años/política de 52 semanas." if not faltan else
                             "PARCIAL. Faltan años completos: " + ", ".join(faltan) + "."), "",
              "## Diseño de la evaluación", "",
              "Se compara el caso base agnóstico con el procedimiento de zonas fijas y rutas mínimas "
              "Held–Karp (§5.5.4 del informe). Cada entorno tiene su propio año encadenado: "
              "solo la primera semana comienza con inventario del 10%; las demás heredan cantidades "
              "y edades del domingo. Ambas políticas reciben idénticas realizaciones por entorno.", "",
              "Referencia conserva la realidad original. Favorable multiplica demanda por 0,90 y oferta "
              "por 1,10; desfavorable usa 1,10 y 0,90; neutro agrega ruido uniforme ±1%. "
              "Se redondea al entero más cercano. Los pronósticos y zonas conservan el ajuste original; "
              "solo la oferta del día se conoce antes de decidir. Los entornos son pruebas de "
              "sensibilidad simétricas, sin probabilidades ni calibración clínica.", "",
              "## Resultados observados", "",
              "Costo en unidades monetarias por semana. Servicio = fracción de demanda atendida. "
              "Las filas parciales no deben compararse con años completos.", "",
              "| Entorno | Política | Semanas | Costo semanal | Servicio semanal medio | Servicio acumulado | Peor hospital | Servicio peor hospital |", 
              "|---|---|---:|---:|---:|---:|---|---:|"]
    for f in resumen.to_dict("records"):
        lineas.append(f"| {f['escenario']} | {f['politica']} | {f['semanas']} | {f['costo_operacional']:,.0f} | "
                      f"{f['fill_rate_red']:.1%} | {f['fill_rate_red_acumulado']:.1%} | "
                      f"{f['hospital_peor_atendido']} | {f['fill_rate_peor_hospital']:.1%} |")
    lineas += ["", "## Comparación dentro de cada entorno", ""]
    for escenario in ESCENARIOS:
        if not all((escenario, p) in completas for p in POLITICAS):
            continue
        b, m = (tablas[escenario, p] for p in POLITICAS)
        ahorro = b.costo_operacional.mean() - m.costo_operacional.mean()
        servicio = 100 * (m.fill_rate_red.mean() - b.fill_rate_red.mean())
        lineas.append(f"- {escenario}: ahorro medio {ahorro:,.0f} por semana "
                      f"({ahorro / b.costo_operacional.mean():.1%}); diferencia de servicio "
                      f"{servicio:+.2f} puntos porcentuales.")
    lineas += ["", "## Cambio frente al entorno de referencia", ""]
    for politica in POLITICAS:
        ref = tablas.get(("referencia", politica))
        if ref is None or len(ref) != 52:
            continue
        for escenario in ("favorable", "desfavorable"):
            t = tablas.get((escenario, politica))
            if t is None or len(t) != 52:
                continue
            cambio = t.costo_operacional.mean() / ref.costo_operacional.mean() - 1
            fr = 100 * (t.fill_rate_red.mean() - ref.fill_rate_red.mean())
            lineas.append(f"- {politica}, {escenario}: costo semanal {cambio:+.1%}; "
                          f"servicio semanal medio {fr:+.2f} puntos porcentuales frente a referencia.")
    lineas += ["", "## Riesgos y límites de interpretación", "",
               "Los umbrales 80%, 90% y 95% son KPIs descriptivos. No son restricciones, "
               "niveles clínicamente aceptables ni criterios de aprobación. riesgos_hospitales.csv "
               "reporta semanas bajo cada umbral, racha máxima y semanas sin atención. Las semanas "
               "sin demanda se excluyen del denominador y cortan las rachas.", "",
               "El costo P95, el servicio P05 y el costo medio del peor 10% describen la cola "
               "observada entre semanas. No estiman la probabilidad de un desastre ni equivalen "
               "a intervalos de confianza. Hay una trayectoria anual por entorno y semanas "
               "dependientes por inventario y estacionalidad; no se usan intervalos t con 52 "
               "observaciones supuestamente independientes. Para inferencia entre años hacen "
               "falta réplicas anuales independientes.", "",
               "Los pronósticos sin recalibrar prueban resistencia a errores persistentes de nivel. "
               "Esta evaluación no mide el resultado de adaptar las distribuciones al nuevo entorno. "
               "La penalización terminal se excluye del costo operacional y el déficit se reporta "
               "por separado. Las cantidades y calendarios se controlan con la tolerancia Gurobi "
               "del 1%, que no certifica el óptimo del problema sin zonas.", "",
               "No se infiere desempeño de la metodología a partir de resultados del caso base. "
               "Las filas faltantes deben ejecutarse antes de concluir robustez comparativa.", ""]
    (carpeta / "informe_resultados.md").write_text("\n".join(lineas))


def dibujar(carpeta, tablas, temporal):
    # Backend y caché locales, sin requerir una sesión gráfica ni escribir fuera del proyecto.
    os.environ.setdefault("MPLCONFIGDIR", str(carpeta / ".matplotlib"))
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.colors import Normalize
    colores = {"caso_base": "#687787", "metodologia": "#007f86"}
    fig, ejes = plt.subplots(4, 2, figsize=(13, 12), sharex=True)
    for fila, escenario in enumerate(ESCENARIOS):
        for politica in POLITICAS:
            t = tablas.get((escenario, politica))
            if t is None:
                continue
            x = pd.to_datetime(t.fecha_lunes)
            ejes[fila, 0].plot(x, t.costo_operacional / 1e6, label=politica, color=colores[politica])
            ejes[fila, 1].plot(x, 100 * t.fill_rate_red, label=politica, color=colores[politica])
        ejes[fila, 0].set_ylabel(f"{escenario}\nCosto semanal (millones)")
        ejes[fila, 1].set_ylabel("Demanda atendida (%)")
        ejes[fila, 1].set_ylim(0, 101)
        for ax in ejes[fila]:
            ax.grid(alpha=.2)
            if ax.lines:
                ax.legend(fontsize=8)
            else:
                ax.text(.5, .5, "Sin corridas", transform=ax.transAxes, ha="center")
            if (escenario, "metodologia") not in tablas:
                ax.text(.98, .03, "Metodología pendiente", transform=ax.transAxes,
                        ha="right", fontsize=8, color="#555555")
    fig.suptitle("Evolución semanal por entorno · resultados disponibles")
    fig.autofmt_xdate()
    fig.tight_layout()
    fig.savefig(carpeta / "evolucion_costo_servicio.png", dpi=160)
    plt.close(fig)
    for escenario in ESCENARIOS:
        fig, ejes = plt.subplots(1, 2, figsize=(15, 8), sharey=True)
        im = None
        for ax, politica in zip(ejes, POLITICAS):
            t = temporal[(temporal.escenario == escenario) & (temporal.politica == politica)]
            ax.set_title(politica)
            if t.empty:
                ax.text(.5, .5, "Pendiente de ejecución", transform=ax.transAxes, ha="center")
                ax.set_xticks([])
                continue
            matriz = t.pivot(index="hospital", columns="semana", values="fill_rate").sort_index()
            im = ax.imshow(matriz.to_numpy() * 100, aspect="auto", cmap="RdYlGn", norm=Normalize(0, 100))
            ax.set_yticks(range(len(matriz)), matriz.index, fontsize=8)
            ax.set_xticks(range(0, len(matriz.columns), 8), matriz.columns[::8])
            ax.set_xlabel("Semana (0 = 1 de enero)")
        fig.suptitle(f"Servicio por hospital y semana · {escenario}")
        fig.subplots_adjust(left=.22, right=.88, bottom=.08, top=.9, wspace=.1)
        if im is not None:
            barra = fig.add_axes([.91, .16, .015, .65])
            fig.colorbar(im, cax=barra, label="Demanda semanal atendida (%)")
        fig.savefig(carpeta / f"servicio_hospitales_{escenario}.png", dpi=160)
        plt.close(fig)


def main(argumentos=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--conjunto", choices=("simulado", "historico"), default="simulado")
    parser.add_argument("--politicas", choices=POLITICAS, nargs="+", default=list(POLITICAS))
    parser.add_argument("--escenarios", choices=ESCENARIOS, nargs="+", default=list(ESCENARIOS))
    parser.add_argument("--salida", type=Path, default=cfg.RUTA_RESULTADOS_RIESGOS)
    parser.add_argument("--semanas", type=int, default=52, help="prefijo del año para prueba; reanudable hasta 52")
    parser.add_argument("--minutos", type=float, help="dejar de iniciar semanas nuevas pasado este tiempo")
    parser.add_argument("--solo-resumen", action="store_true")
    parser.add_argument("--sin-graficos", action="store_true")
    args = parser.parse_args(argumentos)
    if not 1 <= args.semanas <= 52 or (args.minutos is not None and args.minutos <= 0):
        parser.error("Use 1–52 semanas y un límite de minutos positivo.")
    insumos, semanas = cargar_experimento(args.conjunto)
    carpeta = args.salida.resolve() / args.conjunto
    carpeta.mkdir(parents=True, exist_ok=True)
    preparar_manifiesto(carpeta, args.conjunto, insumos, semanas)
    terminar = time.monotonic() + 60 * args.minutos if args.minutos is not None else None
    errores = []
    if not args.solo_resumen:
        for politica in args.politicas:
            if terminar is not None and time.monotonic() >= terminar:
                break
            resolver = None
            if politica == "metodologia":
                try:
                    comprobar_licencia()
                    ruta_zonas = carpeta / "zonas.json"
                    zonas = json.loads(ruta_zonas.read_text()) if ruta_zonas.exists() else None
                    resolver = metodologia_zonas.preparar_resolvedor(insumos, zonas, lam=cfg.LAMBDA_EQUIDAD)
                    if not ruta_zonas.exists():
                        _json_atomico(ruta_zonas, resolver.zonas)
                except gp.GurobiError as e:
                    errores.append(f"Metodología pendiente: Gurobi {e.errno}: {e}")
                    continue
                if cfg.PROCESOS_RIESGOS > 1 and len(args.escenarios) > 1:
                    with ProcessPoolExecutor(max_workers=cfg.PROCESOS_RIESGOS,
                                             mp_context=multiprocessing.get_context("spawn")) as pool:
                        trabajos = {
                            pool.submit(_correr_metodologia, carpeta, escenario,
                                        semanas_entorno(semanas, escenario), insumos, resolver.zonas,
                                        args.semanas, terminar): escenario for escenario in args.escenarios
                        }
                        for trabajo in as_completed(trabajos):
                            try:
                                trabajo.result()
                            except Exception as e:
                                errores.append(f"Metodología/{trabajos[trabajo]} pendiente: {type(e).__name__}: {e}")
                    continue
            for escenario in args.escenarios:
                correr(carpeta, politica, escenario, semanas_entorno(semanas, escenario), insumos,
                       resolver, args.semanas, terminar)
    generar_resumen(carpeta, insumos, not args.sin_graficos)
    estado = {"errores": errores, "nota": "La completitud de cada año se indica en resumen_escenarios.csv."}
    _json_atomico(carpeta / "estado_ultima_ejecucion.json", estado)
    for error in errores:
        print(error, file=sys.stderr)
    print(f"Resultados y reporte: {carpeta}", flush=True)
    return 2 if errores else 0


if __name__ == "__main__":
    sys.exit(main())
