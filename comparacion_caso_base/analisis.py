"""Contrasta referencias sin optimización en las 104 realizaciones finales.

Reproduce primero el caso base publicado. No modifica su definición ni las
corridas existentes. Usa la historia 2022–2024 del experimento simulado,
no constituye validación fuera de muestra con datos nuevos.
"""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import sys
import numpy as np
import pandas as pd


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--salida", type=Path, default=Path(__file__).resolve().parent / "resultados")
    args = parser.parse_args()
    root = args.repo.resolve()
    sys.path.insert(0, str(root))
    from codigo import caso_base, caso_base_agnostico as ag, horizonte_rodante as hr, simulacion, kpis
    from codigo import configuracion as cfg
    assert cfg.FUENTE_NIVEL_CASO_BASE == "historico"
    ins = hr.preparar_insumos()
    source = root / "segundo_analisis_demanda/resultados"
    manifest = json.loads((source / "manifiesto.json").read_text())
    actual = pd.read_csv(source / "realizaciones.csv")
    assert sorted(actual.replica.unique()) == [0, 1]
    assert not actual.duplicated(["replica", "semana", "dia"]).any()
    assert len(actual) == 728
    for p, expected in manifest["archivos_sha256"].items():
        if p.startswith("datos/"):
            assert hashlib.sha256((root/p).read_bytes()).hexdigest() == expected, p
    nombres = list(ins.hospitales.nombre)
    assert nombres == manifest["hospitales"]
    salida = args.salida.resolve()
    salida.mkdir(parents=True, exist_ok=True)
    all_rows, results = [], []

    for replica, daily in actual.groupby("replica", sort=True):
        assert sorted(daily.semana.unique()) == list(range(52))
        weeks = []
        for week, d in daily.groupby("semana", sort=True):
            d = d.sort_values("dia")
            assert d.dia.tolist() == list(range(7))
            weeks.append(simulacion.SemanaReal(pd.Timestamp(d.fecha_lunes.iloc[0]),
                         d.oferta.to_numpy(int), d[nombres].to_numpy(int), indice=int(week)))
        seed = manifest["semillas"][int(replica)]["modelo"]
        official = pd.read_csv(source / f"replica_{replica}/caso_base.csv")
        method = pd.read_csv(source / f"replica_{replica}/metodologia.csv")
        assert official.semana.tolist() == method.semana.tolist() == list(range(52))
        np.testing.assert_array_equal(official.fecha_lunes, method.fecha_lunes)
        np.testing.assert_array_equal(official.demanda_total, method.demanda_total)
        assert (method.lambda_equidad == 2_000_000).all()
        # La variante intermedia modifica solo niveles: mismas zonas y rutas
        # del caso agnóstico, pero reposición al P95 histórico por hospital.
        hist = caso_base.politica(.95, "ajustada")
        policies = {
            "agnostico": ag.politica(),
            "p95_mismas_zonas": {"resolver_calendario": ag.resolver_modelo_calendario,
                                 "resolver_cantidades": hist["resolver_cantidades"]},
            "p95_historico_completo": hist,
        }
        for name, policy in policies.items():
            d = simulacion.simular_semanas_encadenadas(weeks, ins, 1, seed, **policy)
            assert len(d) == 52
            np.testing.assert_array_equal(d.fecha_lunes.to_numpy(dtype="datetime64[ns]"),
                                          pd.to_datetime(official.fecha_lunes).to_numpy())
            np.testing.assert_array_equal(d.demanda_total, official.demanda_total)
            if name == "agnostico":
                for col in ["costo_operacional", "fill_rate_red", "km", "unidades_faltantes",
                            "inventario_inicial_banco", "inventario_inicial_hospitales",
                            "inventario_final_banco", "inventario_final_hospitales"]:
                    np.testing.assert_allclose(d[col], official[col], rtol=0, atol=1e-8, err_msg=col)
            d.insert(0, "politica", name)
            d.insert(0, "replica", int(replica))
            all_rows.append(d)
            results.append(resumen(d, replica, name, ins, kpis))
            print(f"Réplica {replica}, {name}: {d.costo_operacional.mean():.0f} UM; fill rate {d.fill_rate_red.mean()*100:.2f}%", flush=True)
        results.append(resumen(method, replica, "metodologia_lambda2000000", ins, kpis))

    rows = pd.concat(all_rows, ignore_index=True)
    summary = pd.DataFrame(results)
    global_summary = summary.groupby("politica", sort=False).mean(numeric_only=True).drop(columns="replica")
    global_summary.rename(columns={"peor_hospital": "promedio_peor_hospital_replicas"}, inplace=True)
    global_summary["semanas"] = 104
    baseline = global_summary.loc["agnostico"]
    global_summary["cambio_costo_vs_agnostico_pct"] = 100*(global_summary.costo_operacional / baseline.costo_operacional - 1)
    global_summary["cambio_fill_rate_vs_agnostico_pp"] = 100*(global_summary.fill_rate_semanal - baseline.fill_rate_semanal)
    for name, d in rows.groupby("politica"):
        global_summary.loc[name, "fill_rate_acumulado"] = 1 - d.unidades_faltantes.sum() / d.demanda_total.sum()
        h = kpis.kpis_hospitales(d.reset_index(drop=True), ins)
        worst = h.loc[h.fill_rate.idxmin()]
        global_summary.loc[name, "peor_hospital_acumulado"] = worst.fill_rate
        global_summary.loc[name, "nombre_peor_hospital_acumulado"] = worst.hospital
    method_all = pd.concat([pd.read_csv(source / f"replica_{r}/metodologia.csv")
                            for r in sorted(actual.replica.unique())], ignore_index=True)
    h = kpis.kpis_hospitales(method_all, ins)
    global_summary.loc["metodologia_lambda2000000", "fill_rate_acumulado"] = 1 - method_all.unidades_faltantes.sum() / method_all.demanda_total.sum()
    worst = h.loc[h.fill_rate.idxmin()]
    global_summary.loc["metodologia_lambda2000000", "peor_hospital_acumulado"] = worst.fill_rate
    global_summary.loc["metodologia_lambda2000000", "nombre_peor_hospital_acumulado"] = worst.hospital
    global_summary["cambio_costo_metodologia_vs_politica_pct"] = 100*(
        global_summary.loc["metodologia_lambda2000000", "costo_operacional"] / global_summary.costo_operacional - 1)
    rows.to_csv(salida / "semanas.csv", index=False)
    summary.to_csv(salida / "resumen_replicas.csv", index=False)
    global_summary.to_csv(salida / "resumen.csv")
    fuentes = [source / 'realizaciones.csv', source / 'manifiesto.json']
    fuentes += [source / f"replica_{r}/{p}.csv" for r in [0, 1] for p in ['caso_base', 'metodologia']]
    provenance = {"fuente": str(source.relative_to(root)), "fecha_analisis": "2026-11-25",
                  "realizaciones_sha256": hashlib.sha256((source/'realizaciones.csv').read_bytes()).hexdigest(),
                  "fuentes_sha256": {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest() for p in fuentes},
                  "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                  "codigo_sha256": {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted((root/'codigo').glob('*.py'))},
                  "versiones": {"python": platform.python_version(), "numpy": np.__version__, "pandas": pd.__version__},
                  "historia": "2022–2024; misma historia que el experimento simulado final", "replicas": 2,
                  "semanas": 104, "sin_optimizacion_nueva": True,
                  "agnostico_reproducido_exactamente": True,
                  "limites": "Sensibilidad retrospectiva adicional. No selección de percentiles ni contraste confirmatorio. No modifica caso oficial. Dos trayectorias; semanas dependientes."}
    (salida/'procedencia.json').write_text(json.dumps(provenance, ensure_ascii=False, indent=2)+'\n')
    print(global_summary.to_string())


def resumen(d, replica, name, ins, kpis):
    hospitales = kpis.kpis_hospitales(d.reset_index(drop=True), ins)
    return dict(replica=int(replica), politica=name, semanas=len(d),
                costo_operacional=float(d.costo_operacional.mean()),
                fill_rate_semanal=float(d.fill_rate_red.mean()),
                fill_rate_acumulado=float(1-d.unidades_faltantes.sum()/d.demanda_total.sum()),
                peor_hospital=float(hospitales.fill_rate.min()),
                faltantes_semanales=float(d.unidades_faltantes.mean()), km_semanales=float(d.km.mean()),
                inventario_final_banco=float(d.inventario_final_banco.mean()),
                inventario_final_hospitales=float(d.inventario_final_hospitales.mean()))


if __name__ == '__main__':
    main()
