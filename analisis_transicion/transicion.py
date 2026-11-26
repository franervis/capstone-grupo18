"""Transición del caso base a la metodología: cuánto demora en estabilizarse y cuándo partir.

Usa las réplicas 5, 6 y 7 (`analisis_replicas/`), con las mismas realizaciones y
semillas, y cuatro experimentos:

    directo   cambio de golpe: la red opera con el caso base hasta el domingo de la
              semana w-1 y el lunes de la semana w parte la metodología, desde el
              inventario que dejó el caso base. Se siguen hasta 4 semanas y se
              comparan con la metodología que viene operando desde enero.
    zonas     piloto: las zonas de S operan con la metodología y el resto con el caso
              base, todo el año. La oferta diaria y la capacidad del banco se reparten
              con una cuota fija, proporcional a la demanda media histórica.
    adopcion  la metodología fija el calendario, pero cada hospital-visita se cumple
              con probabilidad a; si no, se le despacha con la regla del caso base.
    reversa   vuelta atrás: el caso base parte desde el inventario de la metodología.

Uso, desde la raíz del repo (cada archivo se guarda por trabajo y se retoma):

    python3 -m analisis_transicion.transicion directo --procesos 2
    python3 -m analisis_transicion.transicion zonas --procesos 2
    python3 -m analisis_transicion.transicion adopcion --procesos 2
    python3 -m analisis_transicion.transicion reversa
"""

import argparse
import dataclasses
import functools
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

import numpy as np
import pandas as pd

from analisis_replicas import replicas as rp
from codigo import caso_base, caso_base_agnostico, horizonte_rodante, modelo_comun, simulacion
from codigo import configuracion as cfg
from codigo import evaluacion_riesgos as er
from codigo import evaluacion_riesgos_kpis as ek
from codigo.modelo_comun import DecisionesDia, EstadoSistema

CARPETA = Path(__file__).resolve().parent / "resultados"
REPLICAS = (5, 6, 7)
INICIOS = tuple(range(1, 49, 2))   # 24 lunes de partida por réplica
SEGUIMIENTO = 4                    # semanas que se siguen tras el cambio
ADOPCION = (0.5, 0.8)
ZONAS = json.loads(rp.ZONAS.read_text())


def tabla(replica, politica):
    return pd.read_csv(rp.CARPETA / f"replica_{replica}" / f"{politica}.csv")


def estado_inicio(t, w, insumos):
    """Estado del lunes de la semana w en una trayectoria guardada."""
    return horizonte_rodante.estado_inicial_semana(insumos) if w == 0 else er._estado(t.iloc[w - 1])


def correr_semana(semana, insumos, estado, replica, resolvedores, n=cfg.N_ESCENARIOS_DEFAULT):
    """Una semana encadenada. Devuelve (fila, estado final, filas diarias)."""
    inicio = time.monotonic()
    inicial = dataclasses.replace(estado, dia=0)
    resumen, _, registros = simulacion.simular_semana(
        semana, insumos, n, simulacion.generador_modelo_semana(rp.semilla(replica)["modelo"], semana.indice),
        estado_inicial=inicial, **resolvedores)
    final = registros[-1]["estado_final"]
    fila = {**resumen, "replica": replica, "semana": semana.indice,
            "fecha_lunes": semana.fecha_lunes.date().isoformat(),
            "inventario_inicial_banco": int(inicial.inventario_banco.sum()),
            "inventario_inicial_hospitales": int(inicial.inventario_hospitales.sum()),
            "inventario_final_banco": int(final.inventario_banco.sum()),
            "inventario_final_hospitales": int(final.inventario_hospitales.sum()),
            "estado_final_banco": json.dumps(final.inventario_banco.tolist()),
            "estado_final_hospitales": json.dumps(final.inventario_hospitales.tolist()),
            "tiempo_s": time.monotonic() - inicio}
    dias = [{"replica": replica, "semana": semana.indice, "dia": d, "oferta": r["oferta"], "admitida": r["admitida"],
             "despachada": r["despachada"], "demanda": int(semana.demanda[d].sum()), "faltante": int(r["faltante"].sum()),
             "noche_banco": r["noche_banco"], "noche_hospitales": int(r["noche_hospitales"].sum()),
             "vencidas": int(r["vencidas_banco"] + r["vencidas_hospitales"].sum())} for d, r in enumerate(registros)]
    return fila, final, dias


def guardar(nombre, filas, dias=None):
    CARPETA.mkdir(parents=True, exist_ok=True)
    if dias is not None:
        er._csv_atomico(CARPETA / f"{nombre}_dias.csv", pd.DataFrame(dias))
    er._csv_atomico(CARPETA / f"{nombre}.csv", pd.DataFrame(filas))


# --- directo ---------------------------------------------------------------

def trabajo_directo(replica, w):
    """Metodología desde el estado del caso base en el lunes w, y el control: la misma
    semana w desde el estado de la metodología (repite la corrida guardada, con detalle diario)."""
    nombre = f"directo/r{replica}_w{w:02d}"
    if (CARPETA / f"{nombre}.csv").exists():
        return nombre + " (ya estaba)"
    (CARPETA / "directo").mkdir(parents=True, exist_ok=True)
    insumos = horizonte_rodante.preparar_insumos()
    semanas = rp.semanas_replica(insumos, replica)
    ref, base = tabla(replica, "metodologia"), tabla(replica, "caso_base")
    res = ek.resolvedores(insumos, ZONAS, cfg.LAMBDA_EQUIDAD)
    filas, dias = [], []
    f, _, d = correr_semana(semanas[w], insumos, estado_inicio(ref, w, insumos), replica, res)
    filas.append({**f, "trayectoria": "control", "inicio": w})
    dias += [{**x, "trayectoria": "control", "inicio": w} for x in d]
    estado = estado_inicio(base, w, insumos)
    for s in range(w, min(w + SEGUIMIENTO, len(semanas))):
        f, estado, d = correr_semana(semanas[s], insumos, estado, replica, res)
        filas.append({**f, "trayectoria": "cambio", "inicio": w})
        dias += [{**x, "trayectoria": "cambio", "inicio": w} for x in d]
        if (f["estado_final_banco"] == ref.estado_final_banco[s]
                and f["estado_final_hospitales"] == ref.estado_final_hospitales[s]):
            break  # mismo inventario por edad y hospital: de aquí en adelante es idéntica
    guardar(nombre, filas, dias)
    return nombre


# --- zonas -----------------------------------------------------------------

class OfertaCuota:
    """Distribución de la oferta que le toca a una subred (cuota fija)."""

    def __init__(self, original, cuota):
        self.original, self.cuota = original, cuota

    def sample(self, *args, **kwargs):
        return np.floor(self.original.sample(*args, **kwargs) * self.cuota + 0.5).astype(int)


def demanda_media(insumos):
    return insumos.demanda_historica.groupby("hospital").demanda.mean() if "hospital" in insumos.demanda_historica \
        else insumos.demanda_historica[list(insumos.hospitales.nombre)].mean()


def subred(insumos, hospitales, vehiculos, cuota):
    """Insumos de una subred: sus hospitales, sus vehículos y su cuota del banco."""
    nombres = [insumos.hospitales.nombre[i] for i in hospitales]
    return dataclasses.replace(
        insumos, hospitales=insumos.hospitales.iloc[hospitales].reset_index(drop=True),
        flota=insumos.flota.iloc[vehiculos].reset_index(drop=True),
        capacidad_banco=int(round(cuota * insumos.capacidad_banco)),
        distribuciones_demanda={n: insumos.distribuciones_demanda[n] for n in nombres},
        distribuciones_oferta={m: OfertaCuota(d, cuota) for m, d in insumos.distribuciones_oferta.items()})


def trabajo_zonas(replica, S, politica_piloto="metodologia"):
    """Zonas S con `politica_piloto` y el resto con el caso base, 52 semanas.
    Con politica_piloto="caso_base" mide solo el efecto de la cuota."""
    etiqueta = "".join(map(str, S))
    nombre = f"zonas/r{replica}_z{etiqueta}_{politica_piloto}"
    if (CARPETA / f"{nombre}.csv").exists():
        return nombre + " (ya estaba)"
    (CARPETA / "zonas").mkdir(parents=True, exist_ok=True)
    insumos = horizonte_rodante.preparar_insumos()
    semanas = rp.semanas_replica(insumos, replica)
    piloto = sorted(i for j in S for i in ZONAS[j])
    resto = [i for i in range(len(insumos.hospitales)) if i not in piloto]
    media = demanda_media(insumos).reindex(insumos.hospitales.nombre).to_numpy()
    cuota = float(media[piloto].sum() / media.sum())
    beta = caso_base_agnostico.valor_beta(insumos)
    ins = {"piloto": subred(insumos, piloto, list(S), cuota),
           "resto": subred(insumos, resto, [k for k in range(len(ZONAS)) if k not in S], 1 - cuota)}
    miembros = {"piloto": piloto, "resto": resto}
    zonas_piloto = [[piloto.index(i) for i in ZONAS[j]] for j in S]
    res = {"resto": caso_base_agnostico.politica(beta),
           "piloto": (ek.resolvedores(ins["piloto"], zonas_piloto, cfg.LAMBDA_EQUIDAD)
                      if politica_piloto == "metodologia" else caso_base_agnostico.politica(beta))}
    filas = []
    for grupo in ("piloto", "resto"):
        estado = horizonte_rodante.estado_inicial_semana(ins[grupo])
        n = cfg.N_ESCENARIOS_DEFAULT if (grupo == "piloto" and politica_piloto == "metodologia") else 1
        for s in semanas:
            # Cuota entera por día: el piloto recibe el redondeo y el resto lo que queda.
            parte = np.floor(s.oferta * cuota + 0.5).astype(int)
            oferta = parte if grupo == "piloto" else s.oferta - parte
            sub = simulacion.SemanaReal(s.fecha_lunes, oferta, s.demanda[:, miembros[grupo]], s.indice)
            f, estado, _ = correr_semana(sub, ins[grupo], estado, replica, res[grupo], n)
            filas.append({**f, "grupo": grupo, "zonas": etiqueta, "piloto": politica_piloto, "cuota": cuota})
    guardar(nombre, filas)
    return nombre


# --- adopcion --------------------------------------------------------------

def cantidades_con_adopcion(a, rng, insumos_red):
    """Cada visita del día se cumple según el plan con probabilidad a; si no, al hospital se le
    repone hasta el nivel del caso base (β·C). Lo que no cabe en el vehículo o no hay en el banco se recorta."""
    plan = functools.partial(modelo_comun.resolver_modelo_cantidades, lam=cfg.LAMBDA_EQUIDAD)
    nivel = caso_base_agnostico.niveles(insumos_red)

    def resolver(escenarios, estado, calendario, insumos):
        dec = plan(escenarios, estado, calendario, insumos)
        theta = dict(zip(insumos.flota.vehiculo, insumos.flota.capacidad))
        visitas = sorted((i, k) for t, i, k in calendario.visitas if t == estado.dia)
        falla = {i for i, _ in visitas if rng.random() >= a}
        envio = {}
        for i, k in visitas:
            planificado = sum(u for (h, kk, _), u in dec.despachos.items() if (h, kk) == (i, k))
            envio[i, k] = (max(0, int(nivel[i] - estado.inventario_hospitales[i].sum())) if i in falla else int(planificado))
        pares = []
        for k in sorted({k for _, k in envio}):
            hs = [h for h, kk in envio if kk == k]
            pares += list(zip([(h, k) for h in hs], caso_base.recortar([envio[h, k] for h in hs], theta[k])))
        banco = estado.inventario_banco.astype(int).copy()
        banco[0] += dec.oferta_admitida
        unidades = caso_base.recortar([int(u) for _, u in pares], int(banco.sum()))
        despachos = {}
        for ((i, k), _), pendiente in zip(pares, unidades):
            for e in range(len(banco) - 1, -1, -1):
                tomar = int(min(pendiente, banco[e]))
                if tomar > 0:
                    despachos[i, k, e] = tomar
                    banco[e] -= tomar
                    pendiente -= tomar
        return DecisionesDia(oferta_admitida=dec.oferta_admitida, despachos=despachos, info_resolucion=dec.info_resolucion)
    return resolver


def trabajo_adopcion(replica, a):
    nombre = f"adopcion/r{replica}_a{round(100 * a)}"
    (CARPETA / "adopcion").mkdir(parents=True, exist_ok=True)
    archivo = CARPETA / f"{nombre}.csv"
    insumos = horizonte_rodante.preparar_insumos()
    semanas = rp.semanas_replica(insumos, replica)
    filas = pd.read_csv(archivo).to_dict("records") if archivo.exists() else []
    estado = er._estado(filas[-1]) if filas else horizonte_rodante.estado_inicial_semana(insumos)
    calendario = ek.resolvedores(insumos, ZONAS, cfg.LAMBDA_EQUIDAD)["resolver_calendario"]
    for s in semanas[len(filas):]:
        rng = np.random.default_rng([replica, s.indice, round(100 * a)])
        res = {"resolver_calendario": calendario, "resolver_cantidades": cantidades_con_adopcion(a, rng, insumos)}
        f, estado, _ = correr_semana(s, insumos, estado, replica, res)
        filas.append({**f, "adopcion": a})
        guardar(nombre, filas)
    return nombre


# --- reversa ---------------------------------------------------------------

def reversa():
    """Caso base desde el estado de la metodología: 4 semanas desde cada lunes de 1 a 51."""
    insumos = horizonte_rodante.preparar_insumos()
    filas = []
    for r in REPLICAS:
        semanas, met = rp.semanas_replica(insumos, r), tabla(r, "metodologia")
        for w in range(1, 52):
            estado = estado_inicio(met, w, insumos)
            for s in range(w, min(w + SEGUIMIENTO, 52)):
                f, estado, _ = correr_semana(semanas[s], insumos, estado, r, caso_base_agnostico.politica(), 1)
                filas.append({**f, "inicio": w})
    guardar("reversa", filas)


def lanzar(funcion, trabajos, procesos):
    with ProcessPoolExecutor(procesos) as ex:
        futuros = [ex.submit(funcion, *t) for t in trabajos]
        for n, f in enumerate(as_completed(futuros), 1):
            print(f"[{n}/{len(trabajos)}] {time.strftime('%H:%M')} {f.result()}", flush=True)


def main(argumentos=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("experimento", choices=("directo", "zonas", "adopcion", "reversa"))
    p.add_argument("--procesos", type=int, default=1)
    p.add_argument("--limite", type=int, help="solo los primeros N trabajos (prueba)")
    p.add_argument("--conjuntos", nargs="*", default=["0", "1", "2", "3", "4"],
                   help="zonas con metodología, p. ej. 2 24 para la zona 2 y las zonas 2 y 4")
    a = p.parse_args(argumentos)
    if a.experimento == "reversa":
        reversa()
        return 0
    if a.experimento == "directo":
        # Ordenados por réplica al final: si se corta, cada réplica cubre todo el año.
        fn, t = trabajo_directo, [(r, w) for r in REPLICAS for w in INICIOS]
    elif a.experimento == "zonas":
        S = [tuple(sorted(int(c) for c in x)) for x in a.conjuntos]
        fn, t = trabajo_zonas, [(r, s, q) for s in S for q in ("caso_base", "metodologia") for r in REPLICAS]
    else:
        fn, t = trabajo_adopcion, [(r, x) for r in REPLICAS for x in ADOPCION]
    lanzar(fn, t[:a.limite], a.procesos)
    return 0


if __name__ == "__main__":
    sys.exit(main())
