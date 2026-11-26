"""Equidad: penalización por el peor hospital (max-min) en la metodología de
zonas fijas + Held–Karp (§5.5.4), evaluada sobre las realizaciones del
análisis de riesgos (`analisis_riesgos/`).

Cambio al modelo
----------------
A la función objetivo de los dos modelos (calendario semanal y cantidades
diarias) se le suma

    λ · (1/S) · Σ_s F_s,      F_s ≥ Σ_t z_its / (7 · d̄_i)   para todo hospital i

donde z_its es el faltante del hospital i el día t en el escenario s y d̄_i su
demanda media diaria. F_s es la mayor fracción de la demanda semanal media que
queda sin atender en algún hospital: la tasa de faltante del peor hospital.
Con λ = 0 se recupera exactamente la metodología actual.

Se normaliza por la demanda semanal MEDIA (dato fijo) y no por la demanda del
escenario: así la medida es la misma en el calendario (7 días) y en el modelo
de cantidades (que ve sólo los días que quedan de la semana), y no explota
cuando a un hospital chico le queda poca demanda el domingo.

Escala de λ: un faltante de una unidad en el peor hospital cuesta además
λ / (7 · d̄_i). Para San José de Maipo (d̄ = 11,3; 79 unidades/semana):
λ = 1e5 → +1.266 UM/unidad (0,55 π), λ = 5e5 → +6.330 (2,8 π),
λ = 2e6 → +25.300 (11 π). Pasar por San José de Maipo agrega ~50 km
(~33.000 UM) por visita, ~1.100 UM por unidad si lleva ~30.

Implementación
--------------
El término λ está integrado en el código central: `modelo_comun._agregar_inventario`
acepta el kwarg `lam` y `metodologia_zonas.preparar_resolvedor(insumos, zonas, lam=lam)`
lo propaga al calendario y a las cantidades. Este script sólo elige el valor de
λ y pasa la metodología oficial a la simulación.

Mismo diseño que el análisis de riesgos: mismas 52 semanas encadenadas,
mismas realizaciones por entorno, misma semilla por semana, 30 escenarios,
mismas zonas (`analisis_riesgos/resultados/simulado/zonas.json`).

λ = 0 se vuelve a correr en este equipo en vez de tomar la corrida de Elisa:
con la tolerancia del 1% y otra versión de Gurobi (12 contra 13), la semana 0
ya da un calendario distinto (costo 2.437.379 contra 2.441.766, mismo
faltante en San José de Maipo). Así todas las λ se comparan en el mismo
equipo. El caso base sí se toma de su corrida (no usa Gurobi).

Uso, desde la raíz del repo (con la tapa abierta):

    caffeinate -i python3 -m analisis_equidad.peor_hospital                 # corre y resume
    python3 -m analisis_equidad.peor_hospital --semanas 1 --lambdas 0       # control: reproduce la semana 0
    python3 -m analisis_equidad.peor_hospital --solo-resumen

Guarda cada semana apenas termina; si se corta, se relanza y sigue.
"""

import argparse
import dataclasses
import json
import multiprocessing
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

import numpy as np
import pandas as pd

from codigo import configuracion as cfg
from codigo import evaluacion_riesgos as er
from codigo import horizonte_rodante, metodologia_zonas, modelo_comun, simulacion

RAIZ = Path(__file__).resolve().parents[1]
CARPETA = Path(__file__).resolve().parent / "resultados"
RIESGOS = RAIZ / "analisis_riesgos" / "resultados" / "simulado"
LAMBDAS = (0, 50_000, 100_000, 250_000, 500_000, 1_000_000, 2_000_000, 3_000_000)
ENTORNOS = ("desfavorable",)


# ---------------------------------------------------------------------------
# Modelo: penalización por el peor hospital
# ---------------------------------------------------------------------------


def resolvedores(insumos, zonas, lam):
    """resolver_calendario y resolver_cantidades con la penalización λ."""
    calendario = metodologia_zonas.preparar_resolvedor(insumos, zonas, lam=lam)

    def resolver_cantidades(escenarios, estado, cal, insumos_):
        return modelo_comun.resolver_modelo_cantidades(escenarios, estado, cal, insumos_, lam=lam)

    return {"resolver_calendario": calendario, "resolver_cantidades": resolver_cantidades}


# ---------------------------------------------------------------------------
# Corrida (misma lógica que evaluacion_riesgos.correr)
# ---------------------------------------------------------------------------


def _ruta(entorno, lam):
    return CARPETA / entorno / f"lambda_{lam}.csv"


def correr(entorno, lam, limite):
    insumos, _ = er.cargar_experimento("simulado")
    zonas = json.loads((RIESGOS / "zonas.json").read_text())
    correr_variante(entorno, resolvedores(insumos, zonas, lam), _ruta(entorno, lam),
                    {"lambda": lam}, f"λ={lam:>9,}", limite)


def correr_variante(entorno, resolv, ruta, columnas, etiqueta, limite):
    """52 semanas encadenadas de una variante, guardando cada semana (reanudable)."""
    insumos, semanas = er.cargar_experimento("simulado")
    semanas = er.semanas_entorno(semanas, entorno)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    tabla = pd.read_csv(ruta) if ruta.exists() else pd.DataFrame()
    er.validar_avance(tabla, semanas)
    filas = tabla.to_dict("records")
    estado = er._estado(filas[-1]) if filas else horizonte_rodante.estado_inicial_semana(insumos)
    for semana in semanas[len(filas):limite]:
        inicial = dataclasses.replace(estado, dia=0)
        inicio = time.monotonic()
        resumen, _, registros = simulacion.simular_semana(
            semana, insumos, cfg.N_ESCENARIOS_DEFAULT,
            simulacion.generador_modelo_semana(cfg.SEMILLA_RIESGOS, semana.indice),
            estado_inicial=inicial, **resolv,
        )
        estado = registros[-1]["estado_final"]
        filas.append({**resumen, "semana": semana.indice, "fecha_lunes": semana.fecha_lunes.date().isoformat(),
                      **columnas, "escenario": entorno, "tiempo_s": time.monotonic() - inicio,
                      "estado_final_banco": json.dumps(estado.inventario_banco.tolist()),
                      "estado_final_hospitales": json.dumps(estado.inventario_hospitales.tolist())})
        er._csv_atomico(ruta, pd.DataFrame(filas))
        f = filas[-1]
        print(f"{etiqueta} {entorno:12s} semana {semana.indice:02d}: costo {f['costo_operacional']:,.0f}; "
              f"servicio {f['fill_rate_red']:.1%}; SJM {1 - f['faltante_h20'] / max(f['demanda_h20'], 1):.0%}; "
              f"{f['tiempo_s']:.0f} s", flush=True)


# ---------------------------------------------------------------------------
# Resumen
# ---------------------------------------------------------------------------


def resumir(entornos, lambdas, extra=None, archivo="resumen"):
    """Resume caso base, las λ y, opcionalmente, otras corridas.

    extra: función entorno -> lista de (nombre, ruta) que se agregan al final.
    """
    insumos, _ = er.cargar_experimento("simulado")
    filas, hospitales = [], []
    for entorno in entornos:
        corridas = [("caso_base", RIESGOS / entorno / "caso_base.csv")]
        corridas += [(f"λ={lam:,}", _ruta(entorno, lam)) for lam in sorted(lambdas)]
        corridas += extra(entorno) if extra else []
        base = None
        for nombre, ruta in corridas:
            if not ruta.exists():
                continue
            t = pd.read_csv(ruta)
            r, h, _ = er.resumir_tabla(t, insumos)
            sjm = h[h.hospital.str.contains("Maipo")].iloc[0]
            fila = {"entorno": entorno, "politica": nombre, "semanas": r["semanas"],
                    "costo_operacional": r["costo_operacional"], "fill_rate_red": r["fill_rate_red_acumulado"],
                    "peor_hospital": r["hospital_peor_atendido"], "fill_rate_peor": r["fill_rate_peor_hospital"],
                    "brecha": r["brecha_hospitales"], "desv_fill_rate": float(h.fill_rate.std(ddof=0)),
                    "fill_rate_sjm": sjm.fill_rate, "semanas_sin_atencion_sjm": int(sjm.semanas_sin_atencion),
                    "semanas_bajo_90_sjm": int(sjm.semanas_bajo_90), "km": r["km"],
                    "costo_shortage": r["costo_shortage"], "costo_transporte": r["costo_transporte"],
                    "calendarios_en_tolerancia": r["calendarios_en_tolerancia"]}
            if nombre == "λ=0":
                base = fila
            if base is not None and nombre != "caso_base" and fila["semanas"] == base["semanas"]:
                fila["costo_vs_lambda0"] = fila["costo_operacional"] / base["costo_operacional"] - 1
            filas.append(fila)
            hospitales.append(h.assign(entorno=entorno, politica=nombre))
    if not filas:
        print("Sin resultados todavía.")
        return
    CARPETA.mkdir(parents=True, exist_ok=True)
    resumen = pd.DataFrame(filas)
    resumen.to_csv(CARPETA / f"{archivo}.csv", index=False)
    pd.concat(hospitales).to_csv(CARPETA / f"hospitales_{archivo}.csv" if archivo != "resumen"
                                 else CARPETA / "hospitales.csv", index=False)
    with pd.option_context("display.width", 200, "display.max_columns", 30):
        print(resumen.round(4).to_string(index=False))


def main(argumentos=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--lambdas", type=int, nargs="+", default=list(LAMBDAS))
    p.add_argument("--entornos", choices=er.ESCENARIOS, nargs="+", default=list(ENTORNOS))
    p.add_argument("--semanas", type=int, default=52)
    p.add_argument("--procesos", type=int, default=4)
    p.add_argument("--solo-resumen", action="store_true")
    args = p.parse_args(argumentos)
    if not args.solo_resumen:
        er.comprobar_licencia()
        trabajos = [(e, lam) for e in args.entornos for lam in args.lambdas]
        if args.procesos > 1 and len(trabajos) > 1:
            with ProcessPoolExecutor(max_workers=args.procesos,
                                     mp_context=multiprocessing.get_context("spawn")) as pool:
                futuros = {pool.submit(correr, e, lam, args.semanas): (e, lam) for e, lam in trabajos}
                for fut in as_completed(futuros):
                    fut.result()
        else:
            for e, lam in trabajos:
                correr(e, lam, args.semanas)
    resumir(args.entornos, args.lambdas)


if __name__ == "__main__":
    sys.exit(main())
