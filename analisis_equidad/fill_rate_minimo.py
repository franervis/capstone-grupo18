"""Equidad, alternativa: fill rate mínimo por hospital como restricción blanda.

Se compara con la penalización por el peor hospital (`peor_hospital.py`) en
el mismo montaje: entorno desfavorable, 52 semanas encadenadas, mismas
realizaciones, semillas y zonas, y el mismo control λ = 0.

Cambio al modelo
----------------
A la función objetivo del calendario semanal y del modelo diario de cantidades
se le suma

    μ · (1/S) · Σ_s Σ_i h_is,     h_is ≥ Σ_t z_its − (1 − β) · Σ_t D_its,   h_is ≥ 0

h_is son las unidades que le faltan al hospital i en el escenario s por
encima de lo que permite la meta β de fill rate. Es la versión blanda de
"fill rate del hospital i ≥ β": la dura es infactible en el entorno
desfavorable, donde la oferta no alcanza la demanda en 30 de las 52 semanas.

Parámetros
----------
β = 80%. Debe quedar por debajo del servicio que la red puede lograr en una
semana: si la oferta no alcanza para que todos lleguen a β, todos los
hospitales quedan sobre su holgura, Σ_i h_is = Σ_i z_is − constante, y la
penalización se vuelve un simple aumento de π, sin efecto de equidad,
justo en las semanas de escasez. En el entorno desfavorable (corrida λ = 0):

    β     semanas con oferta < β · demanda    semanas con servicio de red < β
    80%            4 / 52                              5 / 52
    85%           13 / 52                             15 / 52
    90%           21 / 52                             25 / 52

Con 80% la meta es alcanzable para todos a la vez en 48 de las 52 semanas.
Es además uno de los umbrales descriptivos del análisis de riesgos (80/90/95%).

μ = π (2.300) y μ = 10 π (23.000) por unidad bajo la meta:
- μ = π duplica el costo del faltante bajo la meta. Supera el costo por
  unidad de ir a San José de Maipo (~33.000 UM por visita, ~1.100 UM por
  unidad si lleva ~30), así que atender a un hospital bajo la meta conviene.
- μ = 10 π hace la meta casi dura: sólo se incumple cuando no hay cómo.
Corresponden aproximadamente a las λ del max-min: para San José de Maipo,
λ = 100.000 equivale a +0,55 π por unidad y λ = 2.000.000 a +11 π.

Uso, desde la raíz del repo (con la tapa abierta):

    caffeinate -i python3 -m analisis_equidad.fill_rate_minimo
    python3 -m analisis_equidad.fill_rate_minimo --semanas 1     # prueba corta
    python3 -m analisis_equidad.fill_rate_minimo --solo-resumen
"""

import argparse
import contextlib
import json
import multiprocessing
import sys
from concurrent.futures import ProcessPoolExecutor, as_completed

import gurobipy as gp

from codigo import evaluacion_riesgos as er
from codigo import metodologia_zonas, modelo_comun

BETA = 0.80
PI = 2300
MUS = (PI, 10 * PI)
LAMBDAS_COMPARACION = (0, 100_000, 500_000, 2_000_000)

_AGREGAR_INVENTARIO_ORIGINAL = modelo_comun._agregar_inventario


def _envoltura_fill_rate(mu, beta):
    """`_agregar_inventario` + holguras h_is y costo μ·(1/S)·Σ h_is."""

    def agregar(modelo, escenarios, estado, insumos, visita, hoy_comun, inicio_por_escenario=None, lam=0):
        costo, variables_hoy = _AGREGAR_INVENTARIO_ORIGINAL(
            modelo, escenarios, estado, insumos, visita, hoy_comun, inicio_por_escenario, lam=lam)
        modelo.update()
        D = modelo_comun._demanda_por_hospital(escenarios, insumos)
        S, T, n_h = escenarios.n_escenarios, escenarios.dias, len(insumos.hospitales)
        h = modelo.addVars(n_h, S, lb=0, name="bajo_meta")
        for s in range(S):
            for i in range(n_h):
                faltante = gp.quicksum(modelo.getVarByName(f"z[{i},{t},{s}]") for t in range(T))
                permitido = (1 - beta) * float(D[s, :, i].sum())
                modelo.addConstr(h[i, s] >= faltante - permitido, name=f"fill_rate_min[{i},{s}]")
        return costo + (mu / S) * h.sum(), variables_hoy

    return agregar


@contextlib.contextmanager
def _con_fill_rate(mu, beta):
    modelo_comun._agregar_inventario = _envoltura_fill_rate(mu, beta)
    try:
        yield
    finally:
        modelo_comun._agregar_inventario = _AGREGAR_INVENTARIO_ORIGINAL


def resolvedores(insumos, zonas, mu, beta):
    calendario_base = metodologia_zonas.preparar_resolvedor(insumos, zonas, lam=0)

    def resolver_calendario(escenarios, estado, insumos_):
        with _con_fill_rate(mu, beta):
            return calendario_base(escenarios, estado, insumos_)

    def resolver_cantidades(escenarios, estado, calendario, insumos_):
        with _con_fill_rate(mu, beta):
            return modelo_comun.resolver_modelo_cantidades(escenarios, estado, calendario, insumos_)

    return {"resolver_calendario": resolver_calendario, "resolver_cantidades": resolver_cantidades}


def _ruta(entorno, mu, beta):
    return ph.CARPETA / entorno / f"fill_rate_{round(100 * beta)}_mu_{mu}.csv"


def _nombre(mu, beta):
    return f"FR≥{beta:.0%}, μ={mu / PI:g}π"


def correr(entorno, mu, beta, limite):
    insumos, _ = er.cargar_experimento("simulado")
    zonas = json.loads((ph.RIESGOS / "zonas.json").read_text())
    ph.correr_variante(entorno, resolvedores(insumos, zonas, mu, beta), _ruta(entorno, mu, beta),
                       {"beta": beta, "mu": mu}, f"{_nombre(mu, beta):>16s}", limite)


def main(argumentos=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--mus", type=float, nargs="+", default=list(MUS))
    p.add_argument("--beta", type=float, default=BETA)
    p.add_argument("--entornos", choices=er.ESCENARIOS, nargs="+", default=list(ph.ENTORNOS))
    p.add_argument("--semanas", type=int, default=52)
    p.add_argument("--procesos", type=int, default=2)
    p.add_argument("--solo-resumen", action="store_true")
    args = p.parse_args(argumentos)
    mus = [int(m) for m in args.mus]
    if not args.solo_resumen:
        er.comprobar_licencia()
        trabajos = [(e, mu) for e in args.entornos for mu in mus]
        if args.procesos > 1 and len(trabajos) > 1:
            with ProcessPoolExecutor(max_workers=args.procesos,
                                     mp_context=multiprocessing.get_context("spawn")) as pool:
                futuros = [pool.submit(correr, e, mu, args.beta, args.semanas) for e, mu in trabajos]
                for fut in as_completed(futuros):
                    fut.result()
        else:
            for e, mu in trabajos:
                correr(e, mu, args.beta, args.semanas)
    ph.resumir(args.entornos, LAMBDAS_COMPARACION,
               extra=lambda e: [(_nombre(mu, args.beta), _ruta(e, mu, args.beta)) for mu in mus],
               archivo="comparacion")


if __name__ == "__main__":
    sys.exit(main())
