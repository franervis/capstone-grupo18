"""Alternativa C evaluada en `analisis_alternativas_zonas/README.md`.

Modelo sin la decisión del orden con tope de **kilómetros** por ruta: cada
ruta puede visitar cualquier combinación de hospitales mientras su recorrido
(Held–Karp sobre el grupo) no supere `km_max`. A diferencia del tope de
tamaño, el filtro depende de la geografía: un vehículo puede visitar 6
hospitales cercanos si caben en km_max, pero no 3 muy lejanos.

Se mantiene un tope de tamaño de **seguridad** `n_max=6` para que la
enumeración y el modelo LP sean manejables a escala 22×5. En la práctica,
km_max limita el tamaño efectivo mucho antes que n_max.

Promueve la idea del experimento §5.5.4 del Informe 2 agregando λ (§16): la
penalización max-min por el peor hospital se agrega pasando `lam` a
`_agregar_inventario`.
"""
import itertools
import gurobipy as gp
from gurobipy import GRB

from codigo import configuracion as cfg
from codigo import modelo_comun, generacion_columnas
from codigo.modelo_comun import SolucionCalendario


def preparar_resolvedor(insumos, km_max, n_max=6, lam=None):
    """Devuelve un resolvedor de calendario con el tope de kilómetros fijo.

    Precalcula los grupos y sus rutas una sola vez.

    Recibe:
        insumos: los habituales.
        km_max: distancia máxima de una ruta (ida + vuelta al banco).
        n_max: tope de tamaño de seguridad (default 6, por el tamaño del LP).
        lam: peso de la penalización max-min (§16). Default `cfg.LAMBDA_EQUIDAD`.
    """
    if lam is None:
        lam = cfg.LAMBDA_EQUIDAD
    hospitales = list(range(len(insumos.hospitales)))
    delta = modelo_comun.matriz_distancias(insumos)
    grupos, ordenes, km_por_grupo = _enumerar_grupos(hospitales, delta, km_max, n_max)
    if not grupos:
        raise ValueError(f"km_max={km_max} dejó 0 grupos factibles (ningún hospital alcanzable); subí km_max.")

    def resolver(escenarios, estado_inicial, insumos_):
        return resolver_alternativa_km(
            escenarios, estado_inicial, insumos_, km_max, n_max,
            grupos=grupos, ordenes=ordenes, km_por_grupo=km_por_grupo, lam=lam,
        )

    resolver.km_max = km_max
    resolver.n_max = n_max
    resolver.lam = lam
    resolver.n_grupos = len(grupos)
    return resolver


def _enumerar_grupos(hospitales, delta, km_max, n_max):
    """Devuelve (grupos, ordenes, km_por_grupo) para todos los subconjuntos de
    tamaño 1..n_max cuya ruta Held–Karp cabe en km_max."""
    grupos, ordenes, km_por_grupo = [], [], []
    for tam in range(1, n_max + 1):
        for combo in itertools.combinations(hospitales, tam):
            lista = list(combo)
            resultado = generacion_columnas.held_karp(delta, lista)
            orden, km = resultado[tuple(sorted(combo))]
            if km <= km_max:
                grupos.append(combo)
                ordenes.append(orden)
                km_por_grupo.append(km)
    return grupos, ordenes, km_por_grupo


def resolver_alternativa_km(escenarios, estado_inicial, insumos, km_max, n_max=6,
                             grupos=None, ordenes=None, km_por_grupo=None, lam=0):
    """Resuelve el modelo sin orden con tope de km por ruta.

    Recibe:
        escenarios, estado_inicial, insumos: los habituales.
        km_max: distancia máxima de una ruta.
        n_max: tope de tamaño de seguridad (default 6).
        grupos, ordenes, km_por_grupo: precalculados si se dispone; si None, se
            recalculan.
        lam: peso de la penalización max-min (§16). Default 0.
    """
    n_h = len(insumos.hospitales)
    hospitales = list(range(n_h))
    vehiculos = list(insumos.flota["vehiculo"])
    dias = range(escenarios.dias)
    alfa = insumos.parametros["costo_km"]

    if grupos is None:
        delta = modelo_comun.matriz_distancias(insumos)
        grupos, ordenes, km_por_grupo = _enumerar_grupos(hospitales, delta, km_max, n_max)
    if not grupos:
        raise ValueError(f"km_max={km_max} dejó 0 grupos factibles.")
    pertenece = {(i, r): (i in grupos[r]) for i in hospitales for r in range(len(grupos))}

    modelo = gp.Model("alternativa_km")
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
