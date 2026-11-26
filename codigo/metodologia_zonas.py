"""Procedimiento del informe §5.5.4: zonas fijas y rutas Held–Karp.

Promueve el modelo ya verificado en entrega_pasada/feedback_presentacion/scripts/sin_orden_zonas.py.
Conserva la formulación y el modelo común de inventario. La fábrica calcula
las zonas y las tablas una sola vez y reutiliza ambos durante la evaluación.
"""

import gurobipy as gp
from gurobipy import GRB

from codigo import configuracion as cfg
from codigo import modelo_comun, generacion_columnas, zonas as generador_zonas
from codigo.modelo_comun import SolucionCalendario


def validar_zonas(zonas, hospitales, vehiculos):
    """Una zona por vehículo, que entre todas particionan los hospitales. Una
    zona vacía es un vehículo ocioso (pasa si hay más vehículos que hospitales)."""
    miembros = [i for zona in zonas for i in zona]
    if len(zonas) != vehiculos or sorted(miembros) != list(range(hospitales)):
        raise ValueError("Las zonas deben particionar todos los hospitales, una zona por vehículo.")


def preparar_resolvedor(insumos, zonas=None, lam=None):
    """Devuelve un resolvedor de calendario con zonas y tablas precalculadas.

    `zonas` permite reproducir una partición guardada, sin volver a resolverla.
    La simulación recibe esta función con su interfaz habitual de tres argumentos.

    `lam` es el peso de la penalización max-min por el peor hospital (§16).
    Por defecto (None) usa `cfg.LAMBDA_EQUIDAD`, que es la metodología oficial
    de la §16. Pasar `lam=0` para reproducir la metodología sin equidad.
    """
    if lam is None:
        lam = cfg.LAMBDA_EQUIDAD
    zonas = generador_zonas.generar_zonas(insumos).zonas if zonas is None else zonas
    validar_zonas(zonas, len(insumos.hospitales), len(insumos.flota))
    zonas = tuple(tuple(z) for z in zonas)
    tablas = [generacion_columnas.costos_rutas(insumos, list(z)) for z in zonas]

    def resolver(escenarios, estado_inicial, insumos_):
        return resolver_sin_orden_zonas(escenarios, estado_inicial, insumos_, zonas, tablas, lam=lam)

    resolver.zonas = zonas
    resolver.lam = lam
    return resolver


def resolver_sin_orden_zonas(escenarios, estado_inicial, insumos, zonas, tablas=None, lam=0):
    """Resuelve el modelo sin orden con zonas fijas por vehículo.

    Recibe:
        escenarios, estado_inicial, insumos: los habituales.
        zonas: lista de listas; `zonas[j]` son los hospitales i del vehículo j
            (como las devuelve `zonas.generar_zonas`; una zona vacía es un
            vehículo ocioso).
        lam: peso de la penalización max-min (§16). Default 0 (sin equidad).
    """
    n_h = len(insumos.hospitales)
    hospitales = list(range(n_h))
    vehiculos = list(insumos.flota["vehiculo"])
    validar_zonas(zonas, n_h, len(vehiculos))
    dias = range(escenarios.dias)
    alfa = insumos.parametros["costo_km"]

    # Grupos por vehículo: subconjuntos no vacíos de su zona, con su mejor orden (Held-Karp).
    tabla_por_vehiculo = tablas if tablas is not None else [
        generacion_columnas.costos_rutas(insumos, zona) for zona in zonas
    ]
    grupos_por_vehiculo = [list(t.keys()) for t in tabla_por_vehiculo]

    modelo = gp.Model("sin_orden_zonas")
    modelo_comun._configurar(modelo, cfg.TIEMPO_LIMITE_CALENDARIO_S)

    y = modelo.addVars(hospitales, vehiculos, dias, vtype=GRB.BINARY, name="y")
    w = modelo.addVars(vehiculos, dias, vtype=GRB.BINARY, name="w")
    for k_idx, k in enumerate(vehiculos):
        for t in dias:
            for i in hospitales:
                modelo.addConstr(y[i, k, t] <= w[k, t])
                if i not in zonas[k_idx]:
                    # Fuera de su zona, el vehículo no visita.
                    modelo.addConstr(y[i, k, t] == 0, name=f"fuera_zona[{i},{k},{t}]")

    # z[r, k, t] solo para grupos r de la zona del vehículo k.
    z = {}
    for k_idx, k in enumerate(vehiculos):
        for r_idx in range(len(grupos_por_vehiculo[k_idx])):
            for t in dias:
                z[r_idx, k, t] = modelo.addVar(vtype=GRB.BINARY, name=f"z[{r_idx},{k},{t}]")
        for t in dias:
            modelo.addConstr(gp.quicksum(z[r_idx, k, t] for r_idx in range(len(grupos_por_vehiculo[k_idx]))) == w[k, t],
                             name=f"un_grupo[{k},{t}]")
            for i in zonas[k_idx]:
                modelo.addConstr(y[i, k, t] == gp.quicksum(z[r_idx, k, t]
                                                           for r_idx in range(len(grupos_por_vehiculo[k_idx]))
                                                           if i in grupos_por_vehiculo[k_idx][r_idx]),
                                 name=f"calza[{i},{k},{t}]")

    costo_inventario, _ = modelo_comun._agregar_inventario(
        modelo, escenarios, estado_inicial, insumos,
        visita=lambda i, k, t: y[i, k, t], hoy_comun=False, lam=lam,
    )
    transporte = alfa * gp.quicksum(
        tabla_por_vehiculo[k_idx][grupos_por_vehiculo[k_idx][r_idx]]["km"] * z[r_idx, k, t]
        for k_idx, k in enumerate(vehiculos)
        for r_idx in range(len(grupos_por_vehiculo[k_idx]))
        for t in dias
    )
    modelo.setObjective(transporte + costo_inventario, GRB.MINIMIZE)
    info = modelo_comun._resolver(modelo)

    hoy = estado_inicial.dia
    visitas, rutas, km = set(), {}, 0.0
    for k_idx, k in enumerate(vehiculos):
        for t in dias:
            if w[k, t].X < 0.5:
                continue
            r_idx = next(r for r in range(len(grupos_por_vehiculo[k_idx])) if z[r, k, t].X > 0.5)
            grupo = grupos_por_vehiculo[k_idx][r_idx]
            visitas |= {(hoy + t, i, k) for i in grupo}
            rutas[hoy + t, k] = list(tabla_por_vehiculo[k_idx][grupo]["orden"])
            km += tabla_por_vehiculo[k_idx][grupo]["km"]
    solucion = SolucionCalendario(visitas=visitas, rutas=rutas, distancia_km=km, info_resolucion=info)
    modelo.dispose()
    return solucion
