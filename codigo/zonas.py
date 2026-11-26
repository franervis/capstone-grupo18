"""Generación de zonas por vehículo, escalable (METODOLOGIA.md §6).

Reemplaza a `heuristica_b.particion_compacta` como paso de zonas de la
metodología oficial. Mantiene su objetivo (zonas compactas: mínima suma de
distancias viales entre los pares de hospitales de una misma zona) y su banda
de demanda (±10%), pero lo resuelve en tres pasos que escalan con el número de
hospitales y de vehículos:

1. P-mediana capacitada (MIP): elige un hospital "centro" por zona y asigna
   cada hospital a un centro, minimizando la distancia al centro, con la
   demanda de cada zona dentro de la banda. Su relajación lineal es ajustada,
   así que resuelve en segundos hasta ~100 hospitales.
2. Búsqueda local sobre el objetivo de pares: mover un hospital a otra zona o
   intercambiar dos, mientras baje el objetivo y se respete la banda.
3. Refinamiento exacto: el MIP de pares (el de `particion_compacta`) partiendo
   de la solución del paso 2, con límite de tiempo. En redes chicas entrega el
   óptimo con certificado; en grandes nunca empeora la solución del paso 2.

Carga objetivo de cada vehículo: T_k = D · θ_k / Σ_l θ_l (D = demanda media
total). Cada vehículo recibe demanda en proporción a su capacidad; con la flota
homogénea es el promedio D / K de `particion_compacta`. En la red real (22
hospitales, 5 vehículos) da las mismas zonas oficiales.

Uso:

    from codigo import zonas
    resultado = zonas.generar_zonas(insumos)
    resultado.zonas        # lista de listas; zonas[k] = hospitales i del k-ésimo vehículo
    resultado.describir()  # carga y uso por vehículo
"""

from dataclasses import dataclass, field

import gurobipy as gp
import numpy as np
import pandas as pd
from gurobipy import GRB

from codigo import configuracion as cfg
from codigo import heuristica_b

# Tolerancia de la banda de demanda (la misma de `particion_compacta`).
TOLERANCIA = heuristica_b.TOLERANCIA_DEMANDA_ZONAS
# Si la banda es infactible (p. ej. un hospital solo supera (1 + tol)·T_k), se
# multiplica la tolerancia por este factor hasta MAX_AMPLIACIONES veces; después
# se quita el tope superior.
FACTOR_AMPLIACION = 1.5
MAX_AMPLIACIONES = 4
# Límites de tiempo (segundos) del paso 1 y del paso 3.
TIEMPO_LIMITE_PMEDIANA_S = 60
TIEMPO_LIMITE_REFINAMIENTO_S = 60

_calculadas = {}


@dataclass
class ResultadoZonas:
    zonas: list                 # zonas[k]: hospitales i del vehículo k (vacía si queda ocioso)
    objetivo: float             # suma de δ_ij entre pares de una misma zona
    metodo: str                 # paso que dio la solución final
    gap_refinamiento: float     # gap del paso 3 al terminar (nan si no se corrió)
    tolerancia: float           # tolerancia usada (puede ser mayor que la pedida)
    avisos: list = field(default_factory=list)
    tabla: pd.DataFrame = None  # diagnóstico por vehículo

    def describir(self):
        return self.tabla


# ---------------------------------------------------------------------------
# Datos
# ---------------------------------------------------------------------------


def _datos(insumos):
    delta = heuristica_b._distancia_simetrica(insumos)
    demanda = heuristica_b._demanda_media(insumos)
    capacidades = insumos.flota["capacidad"].to_numpy(dtype=float)
    return delta, demanda, capacidades


def _objetivo(zonas, delta):
    return float(sum(delta[np.ix_(z, z)].sum() / 2 for z in zonas if z))


def _bandas(objetivos, tol):
    tope = np.inf if tol is None else 1 + tol
    piso = 0.0 if tol is None else max(0.0, 1 - tol)
    return piso * objetivos, tope * objetivos


# ---------------------------------------------------------------------------
# Paso 1: p-mediana capacitada
# ---------------------------------------------------------------------------


def _p_mediana(delta, demanda, objetivos, tol, limite):
    """Devuelve zonas (una por vehículo, en el orden de `objetivos`) o None si
    la banda es infactible."""
    n, K = len(demanda), len(objetivos)
    piso, tope = _bandas(objetivos, tol)
    homogenea = np.allclose(objetivos, objetivos[0])

    m = gp.Model("zonas_p_mediana")
    m.Params.OutputFlag = 1 if cfg.MOSTRAR_LOG_GUROBI else 0
    m.Params.TimeLimit = limite
    H = range(n)
    x = m.addVars(H, H, vtype=GRB.BINARY, name="x")  # x[i, j]: i en la zona del centro j
    y = m.addVars(H, vtype=GRB.BINARY, name="y")     # y[j]: j es centro
    m.addConstr(y.sum() == K)
    for i in H:
        m.addConstr(x.sum(i, "*") == 1)
        for j in H:
            m.addConstr(x[i, j] <= y[j])
    carga = {j: gp.quicksum(demanda[i] * x[i, j] for i in H) for j in H}
    if homogenea:
        for j in H:
            m.addConstr(carga[j] >= piso[0] * y[j])
            if np.isfinite(tope[0]):
                m.addConstr(carga[j] <= tope[0] * y[j])
    else:
        # u[j, k]: la zona del centro j es del vehículo k.
        u = m.addVars(H, range(K), vtype=GRB.BINARY, name="u")
        for k in range(K):
            m.addConstr(u.sum("*", k) == 1)
        for j in H:
            m.addConstr(u.sum(j, "*") == y[j])
            m.addConstr(carga[j] >= gp.quicksum(piso[k] * u[j, k] for k in range(K)))
            if np.all(np.isfinite(tope)):
                m.addConstr(carga[j] <= gp.quicksum(tope[k] * u[j, k] for k in range(K)))
    m.setObjective(gp.quicksum(delta[i, j] * x[i, j] for i in H for j in H), GRB.MINIMIZE)
    m.optimize()
    if m.SolCount == 0:
        m.dispose()
        return None
    centros = [j for j in H if y[j].X > 0.5]
    por_centro = {j: [i for i in H if x[i, j].X > 0.5] for j in centros}
    if homogenea:
        zonas = list(por_centro.values())
    else:
        zonas = [None] * K
        for j in centros:
            zonas[next(k for k in range(K) if u[j, k].X > 0.5)] = por_centro[j]
    m.dispose()
    return zonas


# ---------------------------------------------------------------------------
# Paso 2: búsqueda local sobre el objetivo de pares
# ---------------------------------------------------------------------------


def _busqueda_local(zonas, delta, demanda, objetivos, tol):
    """Mueve e intercambia hospitales entre zonas mientras baje la suma de
    distancias de pares y todas las zonas sigan dentro de su banda."""
    n, K = len(demanda), len(zonas)
    piso, tope = _bandas(objetivos, tol)
    asig = np.empty(n, dtype=int)
    for k, z in enumerate(zonas):
        asig[z] = k
    carga = np.array([demanda[z].sum() for z in zonas])
    # S[i, k] = Σ_{j en zona k} δ_ij
    S = np.stack([delta[:, asig == k].sum(axis=1) for k in range(K)], axis=1)
    eps = 1e-9

    def mover(i, b):
        a = asig[i]
        S[:, a] -= delta[:, i]
        S[:, b] += delta[:, i]
        carga[a] -= demanda[i]
        carga[b] += demanda[i]
        asig[i] = b

    mejora = True
    while mejora:
        mejora = False
        for i in range(n):
            a = asig[i]
            for b in range(K):
                if b == a or carga[a] - demanda[i] < piso[a] - eps or carga[b] + demanda[i] > tope[b] + eps:
                    continue
                if S[i, b] - S[i, a] < -eps:
                    mover(i, b)
                    mejora = True
                    break
        for i in range(n):
            for j in range(i + 1, n):
                a, b = asig[i], asig[j]
                if a == b:
                    continue
                ca = carga[a] - demanda[i] + demanda[j]
                cb = carga[b] - demanda[j] + demanda[i]
                if not (piso[a] - eps <= ca <= tope[a] + eps and piso[b] - eps <= cb <= tope[b] + eps):
                    continue
                cambio = (S[i, b] - delta[i, j]) - S[i, a] + (S[j, a] - delta[i, j]) - S[j, b]
                if cambio < -eps:
                    mover(i, b)
                    mover(j, a)
                    mejora = True
    return [sorted(int(i) for i in np.flatnonzero(asig == k)) for k in range(K)]


# ---------------------------------------------------------------------------
# Paso 3: refinamiento con el MIP de pares
# ---------------------------------------------------------------------------


def _refinar(zonas, delta, demanda, objetivos, tol, limite):
    """MIP de `particion_compacta` (generalizado a cargas objetivo por
    vehículo) con `zonas` como solución inicial. Devuelve (zonas, gap)."""
    n, K = len(demanda), len(zonas)
    piso, tope = _bandas(objetivos, tol)
    homogenea = np.allclose(objetivos, objetivos[0])
    if homogenea:
        # Ordenar las zonas por su menor hospital vuelve la solución inicial
        # compatible con la ruptura de simetría x_iz = 0 si z > i.
        inicial = sorted(zonas, key=min)
    else:
        inicial = zonas

    m = gp.Model("zonas_refinamiento")
    m.Params.OutputFlag = 1 if cfg.MOSTRAR_LOG_GUROBI else 0
    m.Params.TimeLimit = limite
    m.Params.MIPGap = 0
    H, Z = range(n), range(K)
    pares = [(i, j) for i in H for j in H if i < j]
    x = m.addVars(H, Z, vtype=GRB.BINARY, name="x")
    s = m.addVars(pares, lb=0, name="s")
    for i in H:
        m.addConstr(x.sum(i, "*") == 1)
        if homogenea:
            for z in Z:
                if z > i:
                    x[i, z].UB = 0
    for (i, j) in pares:
        for z in Z:
            m.addConstr(s[i, j] >= x[i, z] + x[j, z] - 1)
    for z in Z:
        carga = gp.quicksum(demanda[i] * x[i, z] for i in H)
        m.addConstr(carga >= piso[z])
        if np.isfinite(tope[z]):
            m.addConstr(carga <= tope[z])
    m.setObjective(gp.quicksum(delta[i, j] * s[i, j] for (i, j) in pares), GRB.MINIMIZE)
    for z, zona in enumerate(inicial):
        for i in H:
            x[i, z].Start = 1.0 if i in zona else 0.0
    m.optimize()
    gap = m.MIPGap if m.SolCount else np.nan
    if m.SolCount == 0:
        m.dispose()
        return zonas, gap
    # Con flota heterogénea la zona z es del vehículo z; con homogénea el orden da igual.
    refinadas = [[i for i in H if x[i, z].X > 0.5] for z in Z]
    m.dispose()
    return refinadas, gap


# ---------------------------------------------------------------------------
# Función principal
# ---------------------------------------------------------------------------


def generar_zonas(insumos, tolerancia=TOLERANCIA, refinar=True,
                  limite_pmediana=TIEMPO_LIMITE_PMEDIANA_S,
                  limite_refinamiento=TIEMPO_LIMITE_REFINAMIENTO_S):
    """Zonas compactas por vehículo para cualquier red y flota.

    Recibe: insumos (usa hospitales, distancias, distribuciones_demanda,
        nombre_banco y flota con su columna "capacidad"); tolerancia de la
        banda de demanda; si correr el refinamiento exacto (paso 3) y los
        límites de tiempo de los pasos 1 y 3.
    Devuelve: ResultadoZonas. `zonas[k]` son los hospitales del k-ésimo
        vehículo de `insumos.flota`; si hay más vehículos que hospitales, los
        que sobran reciben una zona vacía.
    """
    delta, demanda, capacidades = _datos(insumos)
    n, K_flota = len(demanda), len(capacidades)
    clave = (tuple(insumos.hospitales["nombre"]), tuple(np.round(demanda, 6)),
             tuple(capacidades), round(float(delta.sum()), 6), tolerancia, refinar)
    if clave in _calculadas:
        return _calculadas[clave]

    avisos = []
    # Más vehículos que hospitales: se usan los n de mayor capacidad.
    activos = sorted(range(K_flota), key=lambda k: -capacidades[k])[:min(K_flota, n)]
    activos.sort()
    if len(activos) < K_flota:
        avisos.append(f"Hay {K_flota} vehículos y {n} hospitales: {K_flota - n} vehículos quedan sin zona.")
    cap = capacidades[activos]
    objetivos = demanda.sum() * cap / cap.sum()

    tol, zonas = tolerancia, None
    for intento in range(MAX_AMPLIACIONES + 2):
        zonas = _p_mediana(delta, demanda, objetivos, tol, limite_pmediana)
        if zonas is not None:
            break
        if intento < MAX_AMPLIACIONES:
            tol = tol * FACTOR_AMPLIACION
        elif tol is not None:
            tol = None
        else:
            raise RuntimeError("No se encontraron zonas ni sin tope de demanda.")
    if tol != tolerancia:
        avisos.append(f"La banda de ±{tolerancia:.0%} era infactible; se usó "
                      + ("una sin tope superior." if tol is None else f"±{tol:.0%}."))

    zonas = _busqueda_local(zonas, delta, demanda, objetivos, tol)
    metodo, gap = "p-mediana + búsqueda local", np.nan
    if refinar:
        refinadas, gap = _refinar(zonas, delta, demanda, objetivos, tol, limite_refinamiento)
        if _objetivo(refinadas, delta) < _objetivo(zonas, delta) - 1e-6:
            zonas, metodo = refinadas, "refinamiento exacto"
        if gap == 0:
            metodo += " (óptimo certificado)"

    por_vehiculo = [[] for _ in range(K_flota)]
    for k, zona in zip(activos, zonas):
        por_vehiculo[k] = sorted(zona)

    cargas = np.array([demanda[z].sum() for z in por_vehiculo])
    sobre = [k for k in range(K_flota) if cargas[k] > capacidades[k] + 1e-9]
    if sobre:
        avisos.append(f"La demanda media de {len(sobre)} zona(s) supera la capacidad de su vehículo "
                      f"(vehículos {sobre}); la flota no alcanza a cubrir la demanda media.")
    nombres = list(insumos.hospitales["nombre"])
    tabla = pd.DataFrame({
        "vehiculo": list(insumos.flota["vehiculo"]) if "vehiculo" in insumos.flota else list(range(K_flota)),
        "hospitales": [", ".join(nombres[i] for i in z) for z in por_vehiculo],
        "n_hospitales": [len(z) for z in por_vehiculo],
        "demanda_media": cargas.round(1),
        "capacidad": capacidades,
        "uso_medio": (cargas / capacidades).round(2),
    }).set_index("vehiculo")

    resultado = ResultadoZonas(zonas=por_vehiculo, objetivo=round(_objetivo(por_vehiculo, delta), 4),
                               metodo=metodo, gap_refinamiento=gap, tolerancia=tol,
                               avisos=avisos, tabla=tabla)
    for aviso in avisos:
        print(f"Aviso (zonas): {aviso}")
    _calculadas[clave] = resultado
    return resultado
