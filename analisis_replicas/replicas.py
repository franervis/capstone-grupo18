"""Réplicas adicionales del año simulado (paso futuro 5 del Informe 2).

El Informe 2 prometió réplicas con distintas semillas, para separar la
variabilidad entre semanas de la incertidumbre entre años. El paso 2 (Elisa,
`codigo/evaluacion_riesgos_kpis.py`, `segundo_analisis_demanda/`) corrió 2 años
(réplicas 0 y 1). Este script agrega réplicas 2, 3, ... con exactamente el mismo
diseño, una por vez:

- Misma semilla maestra (`cfg.SEMILLA_RIESGOS_KPIS`): la réplica r usa la rama r
  de `SeedSequence(semilla).spawn(...)`, que para r = 0 y 1 coincide con las de
  Elisa (se comprueba al correr). Cada réplica tiene una rama para la realidad
  (oferta y demanda del año) y otra para los escenarios internos del modelo.
- 52 semanas encadenadas desde el 2024-01-01, partiendo del 10% de las capacidades.
- Metodología con λ = cfg.LAMBDA_EQUIDAD en el calendario y en las cantidades,
  30 escenarios internos, tolerancia del 1% y las mismas zonas
  (`analisis_riesgos/resultados/simulado/zonas.json`). Caso base agnóstico.

Uso, desde la raíz del repo (enchufado y con la tapa abierta):

    caffeinate -i .venv/bin/python -m analisis_replicas.replicas 2              # réplica 2 (~3 a 5 h)
    .venv/bin/python -m analisis_replicas.replicas 2 --semanas 1                # prueba corta
    .venv/bin/python -m analisis_replicas.replicas --solo-resumen               # tabla con todas

Guarda cada semana apenas termina; si se corta, se relanza y sigue donde quedó.
El resumen junta las réplicas 0 y 1 de Elisa con las nuevas.
"""

import argparse
import dataclasses
import json
import sys
import time
from pathlib import Path

import gurobipy as gp
import numpy as np
import pandas as pd

from codigo import caso_base_agnostico, horizonte_rodante, simulacion
from codigo import configuracion as cfg
from codigo import evaluacion_riesgos as er
from codigo import evaluacion_riesgos_kpis as ek

RAIZ = Path(__file__).resolve().parents[1]
CARPETA = Path(__file__).resolve().parent / "resultados"
CARPETA_ELISA = cfg.CARPETA_RIESGOS_KPIS
ZONAS = RAIZ / "analisis_riesgos" / "resultados" / "simulado" / "zonas.json"
POLITICAS = ("caso_base", "metodologia")
ARCHIVOS_CODIGO = ("configuracion.py", "metodologia_zonas.py", "modelo_comun.py", "generacion_columnas.py",
                   "simulacion.py", "horizonte_rodante.py", "kpis.py", "caso_base.py", "caso_base_agnostico.py",
                   "distribuciones.py", "escenarios.py", "cargador_datos.py", "evaluacion_riesgos_kpis.py")


def semilla(replica):
    """Semillas de la réplica r: rama r de la semilla maestra del paso 2."""
    rama = np.random.SeedSequence(cfg.SEMILLA_RIESGOS_KPIS).spawn(replica + 1)[replica]
    return dict(zip(("realidad", "modelo"), [int(s.generate_state(1)[0]) for s in rama.spawn(2)]))


def semanas_replica(insumos, replica):
    """Las 52 semanas de la réplica, con el mismo procedimiento que el paso 2."""
    rng = np.random.default_rng(semilla(replica)["realidad"])
    semanas = []
    for w, fecha in enumerate(pd.date_range("2024-01-01", periods=cfg.SEMANAS_RIESGOS_KPIS, freq="7D")):
        semana = simulacion.generar_semanas_reales(fecha, 1, insumos, rng)[0]
        semana.indice = w
        semanas.append(semana)
    return semanas


def comprobar_continuidad(insumos):
    """Las réplicas 0 y 1 generadas aquí tienen que ser las mismas que las de Elisa."""
    manifest = json.loads((CARPETA_ELISA / "manifiesto.json").read_text())
    if manifest["semillas"] != [semilla(r) for r in range(len(manifest["semillas"]))]:
        raise ValueError("Las semillas no coinciden con las del paso 2.")
    guardadas = pd.read_csv(CARPETA_ELISA / "realizaciones.csv")
    nombres = list(insumos.hospitales.nombre)
    nuevas = ek.tabla_realizaciones({0: semanas_replica(insumos, 0)}, nombres)
    if not guardadas[guardadas.replica == 0].reset_index(drop=True).equals(nuevas):
        raise ValueError("Las realizaciones de la réplica 0 no coinciden con las del paso 2.")


def preparar(replica, insumos, semanas):
    """Congela semillas, realizaciones, código y zonas de la réplica."""
    carpeta = CARPETA / f"replica_{replica}"
    carpeta.mkdir(parents=True, exist_ok=True)
    tabla = ek.tabla_realizaciones({replica: semanas}, list(insumos.hospitales.nombre))
    entrada = carpeta / "realizaciones.csv"
    if entrada.exists():
        if not pd.read_csv(entrada).equals(tabla):
            raise ValueError("Las realizaciones guardadas cambiaron.")
    else:
        er._csv_atomico(entrada, tabla)
    zonas = json.loads(ZONAS.read_text())
    archivos = sorted((RAIZ / "datos").glob("*.csv")) + [RAIZ / "codigo" / a for a in ARCHIVOS_CODIGO] + [ZONAS]
    manifest = {
        "replica": replica, "semilla_maestra": cfg.SEMILLA_RIESGOS_KPIS, "semillas": semilla(replica),
        "semanas": cfg.SEMANAS_RIESGOS_KPIS, "n_escenarios_internos": cfg.N_ESCENARIOS_DEFAULT,
        "lambda": cfg.LAMBDA_EQUIDAD, "parametros": insumos.parametros, "zonas": zonas,
        "gurobi": list(gp.gurobi.version()), "realizaciones_sha256": er._sha(entrada),
        "archivos_sha256": {str(p.relative_to(RAIZ)): er._sha(p) for p in archivos},
    }
    ruta = carpeta / "manifiesto.json"
    if ruta.exists():
        if json.loads(ruta.read_text()) != manifest:
            raise ValueError(f"Cambió el código, los datos o la configuración de la réplica {replica}.")
    else:
        er._json_atomico(ruta, manifest)
    return carpeta, manifest


def correr(replica, politica, limite=52):
    insumos = horizonte_rodante.preparar_insumos()
    semanas = semanas_replica(insumos, replica)
    carpeta, manifest = preparar(replica, insumos, semanas)
    archivo = carpeta / f"{politica}.csv"
    tabla = pd.read_csv(archivo) if archivo.exists() else pd.DataFrame()
    ek.validar_avance(tabla, semanas, replica, politica)
    lam = cfg.LAMBDA_EQUIDAD if politica == "metodologia" else 0
    res = (caso_base_agnostico.politica() if politica == "caso_base"
           else ek.resolvedores(insumos, manifest["zonas"], lam))
    n = 1 if politica == "caso_base" else cfg.N_ESCENARIOS_DEFAULT
    filas = tabla.to_dict("records")
    estado = er._estado(filas[-1]) if filas else horizonte_rodante.estado_inicial_semana(insumos)
    for semana in semanas[len(filas):limite]:
        inicial = dataclasses.replace(estado, dia=0)
        inicio = time.monotonic()
        resumen, _, registros = simulacion.simular_semana(
            semana, insumos, n, simulacion.generador_modelo_semana(manifest["semillas"]["modelo"], semana.indice),
            estado_inicial=inicial, **res,
        )
        estado = registros[-1]["estado_final"]
        filas.append({**resumen, "replica": replica, "semana": semana.indice,
                      "fecha_lunes": semana.fecha_lunes.date().isoformat(), "politica": politica,
                      "lambda_equidad": lam, "tiempo_s": time.monotonic() - inicio,
                      "inventario_inicial_banco": int(inicial.inventario_banco.sum()),
                      "inventario_inicial_hospitales": int(inicial.inventario_hospitales.sum()),
                      "inventario_final_banco": int(estado.inventario_banco.sum()),
                      "inventario_final_hospitales": int(estado.inventario_hospitales.sum()),
                      "estado_final_banco": json.dumps(estado.inventario_banco.tolist()),
                      "estado_final_hospitales": json.dumps(estado.inventario_hospitales.tolist())})
        er._csv_atomico(archivo, pd.DataFrame(filas))
        f = filas[-1]
        print(f"{politica:11s} réplica {replica} semana {semana.indice:02d}: costo {f['costo_operacional']:,.0f}; "
              f"servicio {f['fill_rate_red']:.1%}; {f['tiempo_s']:.0f} s; "
              f"calidad {f['calendario_optimo']}/{f['cantidades_optimas']}", flush=True)
        if politica != "caso_base" and not (f["calendario_optimo"] and f["cantidades_optimas"]):
            raise RuntimeError(f"Semana {semana.indice} fuera de tolerancia en {archivo}")


def resumir():
    """Una fila por réplica completa (las de Elisa y las nuevas) y la variación entre réplicas."""
    insumos = horizonte_rodante.preparar_insumos()
    carpetas = {r: CARPETA_ELISA / f"replica_{r}" for r in range(cfg.REPLICAS_RIESGOS_KPIS)}
    carpetas.update({int(c.name.split("_")[1]): c for c in sorted(CARPETA.glob("replica_*"))})
    filas = []
    for replica, carpeta in sorted(carpetas.items()):
        tablas = {p: carpeta / f"{p}.csv" for p in POLITICAS}
        if not all(t.exists() for t in tablas.values()):
            continue
        tablas = {p: pd.read_csv(t) for p, t in tablas.items()}
        if any(len(t) < cfg.SEMANAS_RIESGOS_KPIS for t in tablas.values()):
            continue
        fila = {"replica": replica, "origen": "paso 2 (Elisa)" if carpeta.parent == CARPETA_ELISA else "nueva"}
        for p, t in tablas.items():
            r, h, _ = er.resumir_tabla(t, insumos)
            sjm = h[h.hospital.str.contains("Maipo")].iloc[0]
            fila.update({f"costo_{p}": r["costo_operacional"], f"servicio_{p}": r["fill_rate_red_acumulado"],
                         f"peor_{p}": r["fill_rate_peor_hospital"], f"sjm_{p}": sjm.fill_rate})
        met = tablas["metodologia"]
        fila["metodologia_en_tolerancia"] = int((met.calendario_optimo & met.cantidades_optimas).sum())
        fila["ahorro"] = 1 - fila["costo_metodologia"] / fila["costo_caso_base"]
        fila["ventaja_servicio_puntos"] = 100 * (fila["servicio_metodologia"] - fila["servicio_caso_base"])
        filas.append(fila)
    if not filas:
        print("Sin réplicas completas.")
        return
    resumen = pd.DataFrame(filas)
    CARPETA.mkdir(parents=True, exist_ok=True)
    resumen.to_csv(CARPETA / "resumen_replicas.csv", index=False)
    columnas = ["costo_caso_base", "costo_metodologia", "ahorro", "servicio_caso_base", "servicio_metodologia",
                "ventaja_servicio_puntos", "peor_metodologia", "peor_caso_base", "sjm_metodologia"]
    variacion = resumen[columnas].agg(["mean", "std", "min", "max"]).T
    variacion.insert(0, "replicas", len(resumen))
    variacion.to_csv(CARPETA / "variacion_entre_replicas.csv")
    with pd.option_context("display.width", 250, "display.max_columns", 40):
        print(resumen.round(4).to_string(index=False))
        print(variacion.round(4).to_string())


def main(argumentos=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("replica", type=int, nargs="?", help="índice de la réplica (2 en adelante)")
    p.add_argument("--semanas", type=int, default=cfg.SEMANAS_RIESGOS_KPIS)
    p.add_argument("--solo-resumen", action="store_true")
    args = p.parse_args(argumentos)
    if not args.solo_resumen:
        if args.replica is None or args.replica < cfg.REPLICAS_RIESGOS_KPIS:
            p.error(f"Indique una réplica nueva (≥ {cfg.REPLICAS_RIESGOS_KPIS}); las anteriores son del paso 2.")
        comprobar_continuidad(horizonte_rodante.preparar_insumos())
        er.comprobar_licencia()
        for politica in POLITICAS:
            correr(args.replica, politica, args.semanas)
    resumir()
    return 0


if __name__ == "__main__":
    sys.exit(main())
