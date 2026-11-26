"""Paso 2: dos años nuevos; 104 semanas clasificadas por el servicio obtenido.

python -m codigo.evaluacion_riesgos_kpis --semanas 1  # piloto reanudable
python -m codigo.evaluacion_riesgos_kpis               # completa las trayectorias
python -m codigo.evaluacion_riesgos_kpis --solo-resumen
"""

import argparse
import dataclasses
import functools
import hashlib
import json
import multiprocessing
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

import gurobipy as gp
import numpy as np
import pandas as pd

from codigo import configuracion as cfg
from codigo import caso_base_agnostico, evaluacion_riesgos as er
from codigo import horizonte_rodante, metodologia_zonas, modelo_comun, simulacion

RAIZ = Path(__file__).resolve().parents[1]
POLITICAS = ("caso_base", "metodologia", "control_lambda0")


def trabajos():
    return ([(r, "caso_base") for r in range(cfg.REPLICAS_RIESGOS_KPIS)]
            + [(r, "metodologia") for r in range(cfg.REPLICAS_RIESGOS_KPIS)]
            + [(r, "control_lambda0") for r in cfg.REPLICAS_CONTROL_RIESGOS_KPIS])


def ruta(carpeta, replica, politica):
    return Path(carpeta) / f"replica_{replica}" / f"{politica}.csv"


def semillas():
    """Ramas independientes para la realidad y el pronóstico de cada réplica."""
    ramas = np.random.SeedSequence(cfg.SEMILLA_RIESGOS_KPIS).spawn(cfg.REPLICAS_RIESGOS_KPIS)
    return [dict(zip(("realidad", "modelo"),
                     [int(s.generate_state(1)[0]) for s in rama.spawn(2)])) for rama in ramas]


def generar_realizaciones(insumos):
    resultado = {}
    for replica, semilla in enumerate(semillas()):
        rng = np.random.default_rng(semilla["realidad"])
        semanas = []
        for w, fecha in enumerate(pd.date_range("2024-01-01", periods=cfg.SEMANAS_RIESGOS_KPIS, freq="7D")):
            semana = simulacion.generar_semanas_reales(fecha, 1, insumos, rng)[0]
            semana.indice = w
            semanas.append(semana)
        resultado[replica] = semanas
    return resultado


def tabla_realizaciones(realizaciones, nombres):
    filas = []
    for replica, semanas in realizaciones.items():
        for s in semanas:
            for dia, oferta in enumerate(s.oferta):
                filas.append({"replica": replica, "semana": s.indice,
                              "fecha_lunes": s.fecha_lunes.date().isoformat(), "dia": dia,
                              "oferta": int(oferta),
                              **{n: int(d) for n, d in zip(nombres, s.demanda[dia])}})
    return pd.DataFrame(filas)


def preparar_experimento(carpeta, insumos):
    """Congela código, datos, semillas, partición y las 728 realizaciones diarias."""
    carpeta = Path(carpeta)
    carpeta.mkdir(parents=True, exist_ok=True)
    realizaciones = generar_realizaciones(insumos)
    nombres = list(insumos.hospitales.nombre)
    tabla = tabla_realizaciones(realizaciones, nombres)
    entrada = carpeta / "realizaciones.csv"
    if entrada.exists():
        if not pd.read_csv(entrada).equals(tabla):
            raise ValueError("Las realizaciones guardadas cambiaron; use otra carpeta.")
    else:
        er._csv_atomico(entrada, tabla)
    archivo_zonas = RAIZ / "analisis_riesgos/resultados/simulado/zonas.json"
    zonas = json.loads(archivo_zonas.read_text())
    metodologia_zonas.validar_zonas(zonas, len(nombres), len(insumos.flota))
    archivos = sorted((RAIZ / "datos").glob("*.csv")) + sorted((RAIZ / "codigo").glob("*.py"))
    archivos.append(archivo_zonas)
    manifest = {
        "version": 1, "develop_origen": "377f82a41272ca1a04f777b004df75701a36840b",
        "replicas": cfg.REPLICAS_RIESGOS_KPIS, "semanas_por_replica": cfg.SEMANAS_RIESGOS_KPIS,
        "semilla_maestra": cfg.SEMILLA_RIESGOS_KPIS, "semillas": semillas(),
        "n_escenarios_internos": cfg.N_ESCENARIOS_DEFAULT, "lambda": cfg.LAMBDA_EQUIDAD,
        "replicas_control": list(cfg.REPLICAS_CONTROL_RIESGOS_KPIS),
        "clasificacion": {"kpi": "fill_rate_red", "politica": "metodologia",
                          "cola": cfg.COLA_CLASIFICACION_RIESGOS, "cuantil": "linear",
                          "empates": "inclusivos; si P20=P80, igualdad neutra"},
        "parametros": insumos.parametros, "hospitales": nombres, "zonas": zonas,
        "gurobi": list(gp.gurobi.version()), "numpy": np.__version__, "pandas": pd.__version__,
        "realizaciones_sha256": er._sha(entrada),
        "archivos_sha256": {str(p.relative_to(RAIZ)): er._sha(p) for p in archivos},
    }
    path = carpeta / "manifiesto.json"
    if path.exists():
        if json.loads(path.read_text()) != manifest:
            raise ValueError("Cambió el código/datos/configuración. Use otra --salida.")
    else:
        if list(carpeta.glob("replica_*/*.csv")):
            raise ValueError("Hay corridas sin manifiesto.")
        er._json_atomico(path, manifest)
        er._json_atomico(carpeta / "zonas.json", zonas)
    return realizaciones, manifest


def resolvedores(insumos, zonas, lam):
    """λ explícito e idéntico en calendario y en TODOS los modelos diarios."""
    return {"resolver_calendario": metodologia_zonas.preparar_resolvedor(insumos, zonas, lam=lam),
            "resolver_cantidades": functools.partial(modelo_comun.resolver_modelo_cantidades, lam=lam)}


def validar_avance(tabla, semanas, replica, politica):
    er.validar_avance(tabla, semanas)
    if len(tabla):
        lam = cfg.LAMBDA_EQUIDAD if politica == "metodologia" else 0
        if (list(tabla.semana) != list(range(len(tabla)))
                or not (tabla.replica == replica).all() or not (tabla.politica == politica).all()
                or not (tabla.lambda_equidad == lam).all()):
            raise ValueError("Identidad de trayectoria o λ incompatible.")
        if politica != "caso_base" and not (tabla.calendario_optimo & tabla.cantidades_optimas).all():
            raise ValueError("Hay una semana fuera de tolerancia: revisar y rehacer su sufijo.")


def correr(carpeta, replica, politica, limite=52, terminar=None):
    insumos = horizonte_rodante.preparar_insumos()
    semanas, manifest = preparar_experimento(carpeta, insumos)
    semanas = semanas[replica]
    path = ruta(carpeta, replica, politica)
    path.parent.mkdir(exist_ok=True)
    tabla = pd.read_csv(path) if path.exists() else pd.DataFrame()
    validar_avance(tabla, semanas, replica, politica)
    if len(tabla) >= limite:
        return
    lam = cfg.LAMBDA_EQUIDAD if politica == "metodologia" else 0
    res = caso_base_agnostico.politica() if politica == "caso_base" else resolvedores(insumos, manifest["zonas"], lam)
    n = 1 if politica == "caso_base" else cfg.N_ESCENARIOS_DEFAULT
    filas = tabla.to_dict("records")
    estado = er._estado(filas[-1]) if filas else horizonte_rodante.estado_inicial_semana(insumos)
    for semana in semanas[len(filas):limite]:
        if terminar is not None and time.time() >= terminar:
            return
        inicial = dataclasses.replace(estado, dia=0)
        inicio = time.monotonic()
        resumen, _, registros = simulacion.simular_semana(
            semana, insumos, n,
            simulacion.generador_modelo_semana(manifest["semillas"][replica]["modelo"], semana.indice),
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
        er._csv_atomico(path, pd.DataFrame(filas))
        f = filas[-1]
        print(f"{politica:16s} réplica {replica} semana {semana.indice:02d}: "
              f"costo {f['costo_operacional']:,.0f}; servicio {f['fill_rate_red']:.2%}; "
              f"{f['tiempo_s']:.0f}s; calidad {f['calendario_optimo']}/{f['cantidades_optimas']}", flush=True)
        if politica != "caso_base" and not (f["calendario_optimo"] and f["cantidades_optimas"]):
            raise RuntimeError(f"Resolución fuera de tolerancia en {path}, semana {semana.indice}")


def clasificar(tabla, cola=cfg.COLA_CLASIFICACION_RIESGOS):
    """Etiqueta SOLO después de completar la muestra; no fuerza romper empates."""
    t = tabla.copy()
    if not 0 < cola < .5 or t.empty or not np.isfinite(t.fill_rate_red).all():
        raise ValueError("La clasificación necesita servicios finitos y una cola entre 0 y 0,5.")
    q20, q80 = t.fill_rate_red.quantile([cola, 1-cola], interpolation="linear")
    t["clase"] = "neutro"
    if q20 < q80:
        t.loc[t.fill_rate_red <= q20, "clase"] = "desfavorable"
        t.loc[t.fill_rate_red >= q80, "clase"] = "favorable"
    else:
        t.loc[t.fill_rate_red < q20, "clase"] = "desfavorable"
        t.loc[t.fill_rate_red > q80, "clase"] = "favorable"
    return t, {"p20": float(q20), "p80": float(q80), "conteos": t.clase.value_counts().to_dict()}


def cargar_corridas(carpeta):
    tablas = []
    for replica, politica in trabajos():
        path = ruta(carpeta, replica, politica)
        if path.exists():
            tablas.append(pd.read_csv(path))
    return pd.concat(tablas, ignore_index=True) if tablas else pd.DataFrame()


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--salida", type=Path, default=cfg.CARPETA_RIESGOS_KPIS)
    p.add_argument("--semanas", type=int, default=cfg.SEMANAS_RIESGOS_KPIS)
    p.add_argument("--horas", type=float, default=None, help="presupuesto de reloj; termina la semana iniciada")
    p.add_argument("--solo-resumen", action="store_true")
    args = p.parse_args(argv)
    if not 1 <= args.semanas <= cfg.SEMANAS_RIESGOS_KPIS:
        p.error("--semanas debe estar entre 1 y 52")
    insumos = horizonte_rodante.preparar_insumos()
    preparar_experimento(args.salida, insumos)
    if not args.solo_resumen:
        er.comprobar_licencia()
        terminar = time.time() + 3600*args.horas if args.horas is not None else None
        for replica, politica in trabajos():
            if politica == "caso_base":
                correr(args.salida, replica, politica, cfg.SEMANAS_RIESGOS_KPIS, terminar)
        pesados = [(r, q) for r, q in trabajos() if q != "caso_base"]
        with ProcessPoolExecutor(max_workers=cfg.PROCESOS_RIESGOS_KPIS,
                                 mp_context=multiprocessing.get_context("spawn")) as pool:
            futuros = [pool.submit(correr, args.salida, r, q, args.semanas, terminar) for r, q in pesados]
            for futuro in as_completed(futuros):
                futuro.result()
    # El informe es lectura: se puede mejorar sin alterar las trayectorias congeladas.
    from segundo_analisis_demanda.resumir import generar_resumen
    generar_resumen(args.salida)
    return 0


if __name__ == "__main__":
    sys.exit(main())
