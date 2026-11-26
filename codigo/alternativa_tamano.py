"""Alternativa B evaluada en `analisis_alternativas_zonas/README.md`.

Modelo sin la decisión del orden PERO con tope de tamaño por grupo: cada
vehículo visita a lo más `n_max` hospitales por día. Los grupos considerados
son TODOS los subconjuntos de hospitales de tamaño 1..n_max (sin dividir en
zonas), con el mejor orden precalculado por Held–Karp.

A 22 hospitales con n_max=5: C(22,1)+...+C(22,5) = 22+231+1540+7315+26334 =
35.442 grupos, manejable. A diferencia de `metodologia_zonas.py`, cualquier
vehículo puede visitar cualquier hospital, pero nunca más de n_max por día.

Promueve `entrega_pasada/feedback_presentacion/scripts/sin_orden_tamano.py` agregando λ
(metodología §16): la penalización max-min por el peor hospital se agrega
pasando `lam` a `_agregar_inventario`, igual que hace `metodologia_zonas`.
"""
import itertools
import gurobipy as gp
from gurobipy import GRB

from codigo import configuracion as cfg
from codigo import modelo_comun, generacion_columnas
from codigo.modelo_comun import SolucionCalendario


def preparar_resolvedor(insumos, n_max=5, lam=None):
    """Devuelve un resolvedor de calendario con el tope de tamaño fijo.

    Precalcula los grupos y sus rutas una sola vez; la fábrica se puede
    inyectar directamente en el ciclo del horizonte rodante, igual que
    `metodologia_zonas.preparar_resolvedor`.

    `lam` default toma `cfg.LAMBDA_EQUIDAD` (λ oficial de la §16). Pasar
    `lam=0` reproduce la variante sin equidad.
    """
    if lam is None:
        lam = cfg.LAMBDA_EQUIDAD
    hospitales = list(range(len(insumos.hospitales)))
    delta = modelo_comun.matriz_distancias(insumos)
    grupos, ordenes, km_por_grupo = _enumerar_grupos(hospitales, delta, n_max)

    def resolver(escenarios, estado_inicial, insumos_):
        return resolver_alternativa_tamano(
            escenarios, estado_inicial, insumos_, n_max,
            grupos=grupos, ordenes=ordenes, km_por_grupo=km_por_grupo, lam=lam,
        )

    resolver.n_max = n_max
    resolver.lam = lam
    resolver.n_grupos = len(grupos)
    return resolver


def _enumerar_grupos(hospitales, delta, n_max):
    """Devuelve (grupos, ordenes, km_por_grupo) para todos los subconjuntos de
    tamaño 1..n_max, con el mejor orden calculado por Held–Karp."""
    grupos, ordenes, km_por_grupo = [], [], []
    for tam in range(1, n_max + 1):
        for combo in itertools.combinations(hospitales, tam):
            lista = list(combo)
            resultado = generacion_columnas.held_karp(delta, lista)
            orden, km = resultado[tuple(sorted(combo))]
            grupos.append(combo)
            ordenes.append(orden)
            km_por_grupo.append(km)
    return grupos, ordenes, km_por_grupo


def resolver_alternativa_tamano(escenarios, estado_inicial, insumos, n_max=5,
                                 grupos=None, ordenes=None, km_por_grupo=None, lam=0):
    """Resuelve el modelo sin orden con tope de tamaño por ruta.

    Recibe:
        escenarios, estado_inicial, insumos: los habituales.
        n_max: tope de hospitales por ruta.
        grupos, ordenes, km_por_grupo: precalculados si se dispone de ellos; si
            se dejan en None, se recalculan.
        lam: peso de la penalización max-min (§16). Default 0.
    """
    n_h = len(insumos.hospitales)
    hospitales = list(range(n_h))
    vehiculos = list(insumos.flota["vehiculo"])
    dias = range(escenarios.dias)
    alfa = insumos.parametros["costo_km"]

    if grupos is None:
        delta = modelo_comun.matriz_distancias(insumos)
        grupos, ordenes, km_por_grupo = _enumerar_grupos(hospitales, delta, n_max)
    pertenece = {(i, r): (i in grupos[r]) for i in hospitales for r in range(len(grupos))}

    modelo = gp.Model("alternativa_tamano")
    modelo_comun._configurar(modelo, cfg.TIEMPO_LIMITE_CALENDARIO_S)

    y = modelo.addVars(hospitales, vehiculos, dias, vtype=GRB.BINARY, name="y")
    w = modelo.addVars(vehiculos, dias, vtype=GRB.BINARY, name="w")
    for k in vehiculos:
        for t in dias:
            for i in hospitales:
                modelo.addConstr(y[i, k, t] <= w[k, t])

    z = modelo.addVars(range(len(grupos)), vehiculos, dias, vtype=GRB.BINARY, name="z")
    for k in vehiculos:
        for t in dias:
            modelo.addConstr(
                gp.quicksum(z[r, k, t] for r in range(len(grupos))) == w[k, t],
                name=f"un_grupo[{k},{t}]",
            )
            for i in hospitales:
                modelo.addConstr(
                    y[i, k, t] == gp.quicksum(z[r, k, t] for r in range(len(grupos)) if pertenece[i, r]),
                    name=f"calza[{i},{k},{t}]",
                )

    costo_inventario, _ = modelo_comun._agregar_inventario(
        modelo, escenarios, estado_inicial, insumos,
        visita=lambda i, k, t: y[i, k, t], hoy_comun=False, lam=lam,
    )
    transporte = alfa * gp.quicksum(
        km_por_grupo[r] * z[r, k, t]
        for r in range(len(grupos)) for k in vehiculos for t in dias
    )
    modelo.setObjective(transporte + costo_inventario, GRB.MINIMIZE)
    info = modelo_comun._resolver(modelo)

    hoy = estado_inicial.dia
    visitas, rutas, km = set(), {}, 0.0
    for k in vehiculos:
        for t in dias:
            if w[k, t].X < 0.5:
                continue
            r = next(r for r in range(len(grupos)) if z[r, k, t].X > 0.5)
            visitas |= {(hoy + t, i, k) for i in grupos[r]}
            rutas[hoy + t, k] = list(ordenes[r])
            km += km_por_grupo[r]
    solucion = SolucionCalendario(visitas=visitas, rutas=rutas, distancia_km=km, info_resolucion=info)
    modelo.dispose()
    return solucion
