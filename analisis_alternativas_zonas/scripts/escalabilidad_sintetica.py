"""Mide escalabilidad de las alternativas de ruteo (`tamano`, `km`) en
instancias con **más hospitales que la real** (22), generados sintéticamente.

Receta para los hospitales sintéticos (plan §Escalabilidad):

1. Ubicación: a cada sintético se le asigna un hospital real "padre" al azar
   y su lat/lon se sortea dentro de un radio de 5 km (uniforme en lat/lon
   convertida a km).
2. Capacidad: se clona la del padre.
3. Distribución de demanda: se clona la del padre (reusamos el objeto; el
   modelo solo lee sus parámetros).
4. Distancias:
   - Entre los 22 reales: no se tocan (se usan las de `datos/distancias.csv`).
   - Entre cualquiera sintético y cualquier otro nodo (banco, real o
     sintético): se calcula con la fórmula de haversine sobre lat/lon.

Esto permite preservar la geografía real para los 22 hospitales originales y
ampliar la instancia sin cambiar la base. Se documenta el supuesto en el
informe.

Uso:
    python analisis_alternativas_zonas/scripts/escalabilidad_sintetica.py \
        --alternativa <tamano|km> --valor <n o K> --n_hospitales <N> \
        --semana 243 --tiempo_s 1200 --gap 0.01
"""
import argparse
import copy
import json
import math
import pathlib
import sys
import time

import numpy as np
import pandas as pd

CARPETA = pathlib.Path(__file__).resolve().parent
RAIZ = CARPETA.parents[1]
sys.path.insert(0, str(RAIZ))

RADIO_PERTURBACION_KM = 5.0
RADIO_TIERRA_KM = 6371.0


def _haversine(lat1, lon1, lat2, lon2):
    phi1 = math.radians(lat1); phi2 = math.radians(lat2)
    dphi = math.radians(lat2 - lat1); dlam = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlam / 2) ** 2
    return 2 * RADIO_TIERRA_KM * math.asin(math.sqrt(a))


def augmentar_insumos(insumos, n_extra, semilla=2024):
    """Devuelve un Insumos con `n_extra` hospitales sintéticos agregados.

    No modifica el objeto original.
    """
    if n_extra <= 0:
        return insumos
    rng = np.random.default_rng(semilla)
    reales = insumos.hospitales.reset_index(drop=True)
    # ~1 grado lat = 111 km; en lon al sur de Chile ~93 km. Usamos aproximación lineal.
    delta_lat_grados = RADIO_PERTURBACION_KM / 111.0
    lat_media = reales["lat"].mean()
    delta_lon_grados = RADIO_PERTURBACION_KM / (111.0 * math.cos(math.radians(lat_media)))

    sinteticos = []
    for s in range(n_extra):
        padre_idx = int(rng.integers(0, len(reales)))
        padre = reales.iloc[padre_idx]
        dlat = float(rng.uniform(-delta_lat_grados, delta_lat_grados))
        dlon = float(rng.uniform(-delta_lon_grados, delta_lon_grados))
        sinteticos.append({
            "nombre": f"Sintético {s + 1} ({padre['nombre']})",
            "lat": float(padre["lat"]) + dlat,
            "lon": float(padre["lon"]) + dlon,
            "tamano": padre["tamano"],
            "capacidad_maxima": int(padre["capacidad_maxima"]),
            "_padre": str(padre["nombre"]),
        })

    nuevos_df = pd.DataFrame([{k: v for k, v in s.items() if not k.startswith("_")} for s in sinteticos])
    hospitales_ampliada = pd.concat([reales, nuevos_df], ignore_index=True)

    # Distancias ampliadas: parte de insumos.distancias y agrega filas/columnas.
    nombres_viejos = list(insumos.distancias.index)
    nombres_nuevos = [s["nombre"] for s in sinteticos]
    todos = nombres_viejos + nombres_nuevos
    n_total = len(todos)
    distancias = pd.DataFrame(np.zeros((n_total, n_total)), index=todos, columns=todos)
    distancias.loc[nombres_viejos, nombres_viejos] = insumos.distancias.values

    # Lat/lon por nombre: para reales viene de hospitales, para banco usamos la primera fila del
    # archivo hospitales.csv original (tipo=Banco). Como no tenemos acceso directo acá, calculamos
    # haversine entre sintético y banco usando el padre: suponemos banco en (lat_media_real, lon_media_real).
    # Es una aproximación razonable para el experimento de escalabilidad.
    lat_banco = reales["lat"].mean()
    lon_banco = reales["lon"].mean()
    coords = {}
    for _, row in reales.iterrows():
        coords[row["nombre"]] = (float(row["lat"]), float(row["lon"]))
    for s in sinteticos:
        coords[s["nombre"]] = (s["lat"], s["lon"])
    coords[insumos.nombre_banco] = (lat_banco, lon_banco)

    for n_nuevo in nombres_nuevos:
        for n_otro in todos:
            if n_otro == n_nuevo:
                continue
            la, lo = coords[n_nuevo]
            lb, lo2 = coords[n_otro]
            d = _haversine(la, lo, lb, lo2)
            distancias.loc[n_nuevo, n_otro] = d
            distancias.loc[n_otro, n_nuevo] = d

    # Distribuciones de demanda: clona la del padre
    distribuciones_demanda = dict(insumos.distribuciones_demanda)
    for s in sinteticos:
        distribuciones_demanda[s["nombre"]] = insumos.distribuciones_demanda[s["_padre"]]

    ampliado = copy.copy(insumos)
    ampliado.hospitales = hospitales_ampliada
    ampliado.distancias = distancias
    ampliado.distribuciones_demanda = distribuciones_demanda
    return ampliado


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--alternativa", choices=["zonas", "tamano", "km"], required=True)
    p.add_argument("--valor", type=float, default=None,
                   help="n (tamano) o K (km); ignorado para zonas")
    p.add_argument("--n_hospitales", type=int, required=True, help="Total de hospitales (reales + sintéticos). Mínimo 22.")
    p.add_argument("--semana", type=int, default=243)
    p.add_argument("--tiempo_s", type=float, default=1200.0)
    p.add_argument("--gap", type=float, default=0.01)
    p.add_argument("--lam", type=float, default=None)
    p.add_argument("--n_escenarios", type=int, default=30)
    p.add_argument("--semilla_sintetica", type=int, default=2024)
    p.add_argument("--salida", type=str, default=str(RAIZ / "analisis_alternativas_zonas/resultados/escalabilidad_sintetica.json"))
    args = p.parse_args()

    from codigo import configuracion as cfg
    cfg.TIEMPO_LIMITE_CALENDARIO_S = args.tiempo_s
    cfg.GAP_MIP = args.gap

    from codigo import simulacion
    from codigo.horizonte_rodante import preparar_insumos, estado_inicial_semana
    from codigo.escenarios import generar_escenarios

    ins_base = preparar_insumos()
    if args.n_hospitales < len(ins_base.hospitales):
        raise SystemExit(f"--n_hospitales debe ser >= {len(ins_base.hospitales)} (la instancia real).")
    n_extra = args.n_hospitales - len(ins_base.hospitales)
    ins = augmentar_insumos(ins_base, n_extra, semilla=args.semilla_sintetica)

    semanas_csv = str(RAIZ / "resultados/semanas_simuladas_2024_5xmes.csv")
    semanas = simulacion.cargar_semanas(semanas_csv, ins_base)  # se cargan con nombres reales; completamos la demanda de los sintéticos abajo
    semana = next(s for s in semanas if s.indice == args.semana)

    # Extender la demanda de la semana a los hospitales sintéticos clonando la del padre.
    if n_extra > 0:
        # semana.demanda es array (dias, hospitales_reales); agregamos n_extra columnas sampleadas de la
        # distribución del padre con la MISMA realización que un dia del padre (no es exactamente igual,
        # porque cada hospital tiene su propia realización real). Simplificamos: sampleamos nueva demanda
        # usando el rng semilla_sintetica, independiente para cada sintético.
        rng = np.random.default_rng(args.semilla_sintetica + args.semana)
        nombres_reales = list(ins_base.hospitales["nombre"])
        extra = []
        for h in range(len(ins_base.hospitales), args.n_hospitales):
            nombre = ins.hospitales.iloc[h]["nombre"]
            # Buscar el nombre del padre en la distribucion_demanda: usamos el mismo objeto
            # y muestreamos 7 días de demanda independientes.
            dist = ins.distribuciones_demanda[nombre]
            muestras = dist.distribucion.rvs(size=7, random_state=rng)
            extra.append(muestras)
        # Armar array (dias, n_hospitales_total)
        demanda_ampliada = np.hstack([semana.demanda, np.array(extra).T])
        # Semana es una dataclass; reconstruimos con la demanda ampliada.
        import dataclasses
        semana = dataclasses.replace(semana, demanda=demanda_ampliada)

    rng = simulacion.generador_modelo_semana(2024, semana.indice)
    esc = generar_escenarios(
        7, semana.fecha_lunes.month, ins.distribuciones_demanda, args.n_escenarios,
        distribuciones_oferta=ins.distribuciones_oferta,
        oferta_hoy=int(semana.oferta[0]), rng=rng,
    )
    est = estado_inicial_semana(ins)

    lam = cfg.LAMBDA_EQUIDAD if args.lam is None else args.lam

    if args.alternativa == "zonas":
        from codigo import metodologia_zonas, zonas as modulo_zonas, generacion_columnas
        # Mantenemos los 5 vehículos reales. generar_zonas devuelve una zona por vehículo activo.
        resultado = modulo_zonas.generar_zonas(ins)
        resolver = metodologia_zonas.preparar_resolvedor(ins, zonas=resultado.zonas, lam=lam)
        etiqueta = f"zonas_N{args.n_hospitales}"
        # n_grupos para zonas: suma de 2^|Z_k| − 1 sobre las zonas no vacías.
        n_grupos = sum(len(generacion_columnas.costos_rutas(ins, list(z))) for z in resultado.zonas if z)
    elif args.alternativa == "tamano":
        if args.valor is None:
            raise SystemExit("--valor es obligatorio para tamano")
        from codigo import alternativa_tamano
        n_max = int(args.valor)
        resolver = alternativa_tamano.preparar_resolvedor(ins, n_max=n_max, lam=lam)
        etiqueta = f"tamano_n{n_max}_N{args.n_hospitales}"
    else:
        if args.valor is None:
            raise SystemExit("--valor es obligatorio para km")
        from codigo import alternativa_km
        km_max = float(args.valor)
        resolver = alternativa_km.preparar_resolvedor(ins, km_max=km_max, lam=lam)
        etiqueta = f"km_K{int(km_max)}_N{args.n_hospitales}"

    if args.alternativa != "zonas":
        n_grupos = resolver.n_grupos
    print(f"[{etiqueta}] semana {args.semana}, N={args.n_hospitales}, λ={lam:,.0f}, {n_grupos:,} grupos, TL={args.tiempo_s:.0f}s", flush=True)
    inicio = time.time()
    sol = resolver(esc, est, ins)
    tiempo = time.time() - inicio
    r = sol.info_resolucion
    fila = {
        "etiqueta": etiqueta,
        "alternativa": args.alternativa,
        "valor": args.valor,
        "n_hospitales": args.n_hospitales,
        "n_extra": n_extra,
        "semana": args.semana,
        "fecha_lunes": str(semana.fecha_lunes.date()),
        "lam": lam,
        "n_escenarios": args.n_escenarios,
        "n_grupos": n_grupos,
        "time_limit_s": args.tiempo_s,
        "mip_gap_corte": args.gap,
        "tiempo_total_s": tiempo,
        "tiempo_gurobi_s": r["tiempo_s"],
        "optimo": r["optimo"],
        "valor_objetivo": r["valor_objetivo"],
        "cota": r["cota"],
        "gap_final": r["gap"],
        "visitas": len(sol.visitas),
        "km": sol.distancia_km,
    }
    print(json.dumps(fila, indent=1, default=str), flush=True)

    salida = pathlib.Path(args.salida)
    salida.parent.mkdir(parents=True, exist_ok=True)
    datos = json.loads(salida.read_text()) if salida.exists() else {}
    datos[etiqueta] = fila
    salida.write_text(json.dumps(datos, indent=1, default=str))
    print(f"[{etiqueta}] guardado en {salida}", flush=True)


if __name__ == "__main__":
    main()
