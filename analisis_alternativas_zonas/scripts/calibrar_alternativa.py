"""Corre el MODELO DE CALENDARIO (sin horizonte rodante) de una alternativa de
ruteo sobre una semana dada, con λ y TimeLimit configurables, y guarda el
resultado en un JSON acumulativo.

Uso:
    python analisis_alternativas_zonas/scripts/calibrar_alternativa.py \
        --alternativa <zonas|tamano|km> --valor <n o K> --semana <indice>

Para zonas, `--valor` se ignora (la partición es única). Para tamano, es n.
Para km, es K en km.

TimeLimit y MIPGap se fijan desde las flags `--tiempo_s` (default 1200) y
`--gap` (default 0, sin corte por gap).
"""
import argparse
import json
import pathlib
import sys
import time

CARPETA = pathlib.Path(__file__).resolve().parent
RAIZ = CARPETA.parents[1]
sys.path.insert(0, str(RAIZ))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--alternativa", choices=["zonas", "tamano", "km"], required=True)
    p.add_argument("--valor", type=float, default=None, help="n (tamano) o K (km); ignorado para zonas")
    p.add_argument("--semana", type=int, default=243, help="indice de semana en semanas_simuladas_2024_5xmes.csv")
    p.add_argument("--tiempo_s", type=float, default=1200.0)
    p.add_argument("--gap", type=float, default=0.0)
    p.add_argument("--lam", type=float, default=None, help="default = cfg.LAMBDA_EQUIDAD")
    p.add_argument("--n_escenarios", type=int, default=30)
    p.add_argument("--salida", type=str, default=str(RAIZ / "analisis_alternativas_zonas/resultados/calibracion_alternativas.json"))
    args = p.parse_args()

    from codigo import configuracion as cfg
    cfg.TIEMPO_LIMITE_CALENDARIO_S = args.tiempo_s
    cfg.GAP_MIP = args.gap

    from codigo import simulacion
    from codigo.horizonte_rodante import preparar_insumos, estado_inicial_semana
    from codigo.escenarios import generar_escenarios

    ins = preparar_insumos()
    semanas_csv = str(RAIZ / "resultados/semanas_simuladas_2024_5xmes.csv")
    semanas = simulacion.cargar_semanas(semanas_csv, ins)
    semana = next(s for s in semanas if s.indice == args.semana)
    rng = simulacion.generador_modelo_semana(2024, semana.indice)
    esc = generar_escenarios(
        7, semana.fecha_lunes.month, ins.distribuciones_demanda, args.n_escenarios,
        distribuciones_oferta=ins.distribuciones_oferta,
        oferta_hoy=int(semana.oferta[0]), rng=rng,
    )
    est = estado_inicial_semana(ins)

    # Elegir el resolvedor
    lam = cfg.LAMBDA_EQUIDAD if args.lam is None else args.lam
    if args.alternativa == "zonas":
        from codigo import metodologia_zonas
        resolver = metodologia_zonas.preparar_resolvedor(ins, lam=lam)
        etiqueta = "zonas"
        valor_fmt = "—"
        n_grupos = sum(len(t) for t in [metodologia_zonas.generacion_columnas.costos_rutas(ins, list(z)) for z in resolver.zonas])
    elif args.alternativa == "tamano":
        if args.valor is None:
            raise SystemExit("--valor es obligatorio para tamano (n)")
        from codigo import alternativa_tamano
        n_max = int(args.valor)
        resolver = alternativa_tamano.preparar_resolvedor(ins, n_max=n_max, lam=lam)
        etiqueta = f"tamano_n{n_max}"
        valor_fmt = n_max
        n_grupos = resolver.n_grupos
    else:  # km
        if args.valor is None:
            raise SystemExit("--valor es obligatorio para km (K)")
        from codigo import alternativa_km
        km_max = float(args.valor)
        resolver = alternativa_km.preparar_resolvedor(ins, km_max=km_max, lam=lam)
        etiqueta = f"km_K{int(km_max)}"
        valor_fmt = km_max
        n_grupos = resolver.n_grupos

    print(f"[{etiqueta}] semana {args.semana} ({semana.fecha_lunes.date()}), λ={lam:,.0f}, {n_grupos:,} grupos, TL={args.tiempo_s:.0f}s", flush=True)
    inicio = time.time()
    sol = resolver(esc, est, ins)
    tiempo = time.time() - inicio
    r = sol.info_resolucion
    fila = {
        "etiqueta": etiqueta,
        "alternativa": args.alternativa,
        "valor": valor_fmt,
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
        "trabajo_gurobi": r["trabajo"],
        "visitas": len(sol.visitas),
        "km": sol.distancia_km,
    }
    print(json.dumps(fila, indent=1, default=str), flush=True)

    salida = pathlib.Path(args.salida)
    salida.parent.mkdir(parents=True, exist_ok=True)
    datos = json.loads(salida.read_text()) if salida.exists() else {}
    datos[f"{etiqueta}_semana{args.semana}"] = fila
    salida.write_text(json.dumps(datos, indent=1, default=str))
    print(f"[{etiqueta}] guardado en {salida}", flush=True)


if __name__ == "__main__":
    main()
