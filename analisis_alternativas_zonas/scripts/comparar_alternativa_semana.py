"""Corre el HORIZONTE RODANTE completo (calendario + cantidades diarias)
de una alternativa de ruteo sobre una semana dada, con λ y TimeLimit
configurables, y guarda el resumen (KPIs) en un JSON acumulativo.

Diferencia con `calibrar_alternativa.py`:
- Aquél corre sólo el calendario (para calibración rápida de n o K).
- Éste corre la simulación semanal completa, con el modelo de cantidades
  diario y los KPIs reales (fill rate, oferta no admitida, etc.).

Uso:
    python analisis_alternativas_zonas/scripts/comparar_alternativa_semana.py \
        --alternativa <zonas|tamano|km> --valor <n o K> --semana <indice>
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
    p.add_argument("--valor", type=float, default=None)
    p.add_argument("--semana", type=int, required=True)
    p.add_argument("--tiempo_s", type=float, default=1200.0)
    p.add_argument("--gap", type=float, default=0.0)
    p.add_argument("--lam", type=float, default=None)
    p.add_argument("--n_escenarios", type=int, default=30)
    p.add_argument("--salida", type=str, default=str(RAIZ / "analisis_alternativas_zonas/resultados/comparacion_alternativas.json"))
    args = p.parse_args()

    from codigo import configuracion as cfg
    cfg.TIEMPO_LIMITE_CALENDARIO_S = args.tiempo_s
    cfg.TIEMPO_LIMITE_CANTIDADES_S = args.tiempo_s  # mismo tope por si falla el diario
    cfg.GAP_MIP = args.gap

    from codigo import simulacion, modelo_comun

    ins = simulacion.preparar_insumos() if hasattr(simulacion, "preparar_insumos") else None
    if ins is None:
        from codigo.horizonte_rodante import preparar_insumos
        ins = preparar_insumos()

    semanas_csv = str(RAIZ / "resultados/semanas_simuladas_2024_5xmes.csv")
    semanas = simulacion.cargar_semanas(semanas_csv, ins)
    semana = next(s for s in semanas if s.indice == args.semana)

    lam = cfg.LAMBDA_EQUIDAD if args.lam is None else args.lam

    if args.alternativa == "zonas":
        from codigo import metodologia_zonas
        resolver_cal = metodologia_zonas.preparar_resolvedor(ins, lam=lam)
        etiqueta = "zonas"
        valor_fmt = "—"
        n_grupos = sum(len(t) for t in [metodologia_zonas.generacion_columnas.costos_rutas(ins, list(z)) for z in resolver_cal.zonas])
    elif args.alternativa == "tamano":
        if args.valor is None:
            raise SystemExit("--valor es obligatorio para tamano (n)")
        from codigo import alternativa_tamano
        n_max = int(args.valor)
        resolver_cal = alternativa_tamano.preparar_resolvedor(ins, n_max=n_max, lam=lam)
        etiqueta = f"tamano_n{n_max}"
        valor_fmt = n_max
        n_grupos = resolver_cal.n_grupos
    else:
        if args.valor is None:
            raise SystemExit("--valor es obligatorio para km (K)")
        from codigo import alternativa_km
        km_max = float(args.valor)
        resolver_cal = alternativa_km.preparar_resolvedor(ins, km_max=km_max, lam=lam)
        etiqueta = f"km_K{int(km_max)}"
        valor_fmt = km_max
        n_grupos = resolver_cal.n_grupos

    def resolver_cantidades(escenarios, estado, cal, insumos_):
        return modelo_comun.resolver_modelo_cantidades(escenarios, estado, cal, insumos_, lam=lam)

    rng = simulacion.generador_modelo_semana(2024, semana.indice)
    print(f"[{etiqueta}] semana {args.semana} ({semana.fecha_lunes.date()}), λ={lam:,.0f}, {n_grupos:,} grupos, TL={args.tiempo_s:.0f}s", flush=True)
    inicio = time.time()
    resumen, calendario, _registros = simulacion.simular_semana(
        semana, ins, n_escenarios=args.n_escenarios, rng=rng,
        resolver_calendario=resolver_cal,
        resolver_cantidades=resolver_cantidades,
    )
    tiempo = time.time() - inicio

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
        "tiempo_total_s": tiempo,
        # KPIs/resumen de la simulación: solo los campos escalares relevantes
        **{k: (float(v) if isinstance(v, (int, float)) else str(v))
           for k, v in resumen.items() if not isinstance(v, (list, dict))
           and k not in ("fecha_lunes",)},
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
