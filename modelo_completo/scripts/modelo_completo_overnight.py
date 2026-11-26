"""Corre el MODELO DE CALENDARIO COMPLETO (con variables de arcos MTZ, sin
ninguna restricción extra: ni zonas, ni tope de tamaño, ni tope de km) sobre
una semana dada, con λ = 2.000.000 integrado. TimeLimit configurable,
MIPGap = 0 (no corta por gap). Guarda el resultado en un JSON.

Sirve de referencia "mejor valor conocido" para comparar contra las 3
alternativas del Paso 4. Gurobi casi seguro no cierra en el tiempo dado
(en el diagnóstico original sin λ quedó con gap 14,83 % en 12 h).

Uso:
    python modelo_completo/scripts/modelo_completo_overnight.py \
        --semana 243 --tiempo_s 28800  # 8 h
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
    p.add_argument("--semana", type=int, default=243)
    p.add_argument("--tiempo_s", type=float, default=28800.0, help="TimeLimit en segundos (default 8 h)")
    p.add_argument("--gap", type=float, default=0.0, help="MIPGap para corte (default 0: no corta por gap)")
    p.add_argument("--lam", type=float, default=None)
    p.add_argument("--n_escenarios", type=int, default=30)
    p.add_argument("--salida", type=str, default=str(RAIZ / "modelo_completo/resultados/modelo_completo_overnight.json"))
    args = p.parse_args()

    from codigo import configuracion as cfg
    cfg.TIEMPO_LIMITE_CALENDARIO_S = args.tiempo_s
    cfg.GAP_MIP = args.gap

    from codigo import modelo_comun, simulacion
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

    lam = cfg.LAMBDA_EQUIDAD if args.lam is None else args.lam

    print(f"[modelo_completo] semana {args.semana} ({semana.fecha_lunes.date()}), λ={lam:,.0f}, TL={args.tiempo_s:.0f}s ({args.tiempo_s/3600:.1f} h), MIPGap={args.gap}", flush=True)
    print("Resolviendo calendario completo con variables de arcos MTZ, sin zonas, sin topes...", flush=True)

    inicio = time.time()
    calendario = modelo_comun.resolver_modelo_calendario(esc, est, ins, lam=lam)
    tiempo = time.time() - inicio
    r = calendario.info_resolucion

    fila = {
        "etiqueta": "modelo_completo",
        "semana": args.semana,
        "fecha_lunes": str(semana.fecha_lunes.date()),
        "lam": lam,
        "n_escenarios": args.n_escenarios,
        "time_limit_s": args.tiempo_s,
        "time_limit_h": args.tiempo_s / 3600,
        "mip_gap_corte": args.gap,
        "tiempo_total_s": tiempo,
        "tiempo_total_h": tiempo / 3600,
        "tiempo_gurobi_s": r["tiempo_s"],
        "optimo": r["optimo"],
        "valor_objetivo": r["valor_objetivo"],
        "cota": r["cota"],
        "gap_final": r["gap"],
        "trabajo_gurobi": r["trabajo"],
        "visitas": len(calendario.visitas),
        "km": calendario.distancia_km,
    }
    print(json.dumps(fila, indent=1, default=str), flush=True)

    salida = pathlib.Path(args.salida)
    salida.parent.mkdir(parents=True, exist_ok=True)
    datos = json.loads(salida.read_text()) if salida.exists() else {}
    datos[f"semana_{args.semana}_{int(args.tiempo_s)}s"] = fila
    salida.write_text(json.dumps(datos, indent=1, default=str))
    print(f"[modelo_completo] guardado en {salida}", flush=True)


if __name__ == "__main__":
    main()
