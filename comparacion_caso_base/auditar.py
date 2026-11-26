"""Audita CSV y fuentes sin repetir simulaciones ni importar el optimizador."""
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd


def main():
    folder = Path(__file__).resolve().parent
    root = folder.parent
    out = folder / "resultados"
    provenance = json.loads((out / "procedencia.json").read_text())
    for name, sha in provenance["fuentes_sha256"].items():
        assert hashlib.sha256((root / name).read_bytes()).hexdigest() == sha, name
    for name, sha in provenance["codigo_sha256"].items():
        assert hashlib.sha256((root / name).read_bytes()).hexdigest() == sha, name
    assert hashlib.sha256((folder / "analisis.py").read_bytes()).hexdigest() == provenance["script_sha256"]
    source = root / provenance["fuente"]
    actual = pd.read_csv(source / "realizaciones.csv")
    manifest = json.loads((source / "manifiesto.json").read_text())
    hospitals = manifest["hospitales"]
    rows = pd.read_csv(out / "semanas.csv")
    saved = pd.read_csv(out / "resumen.csv").set_index("politica")
    by_year = pd.read_csv(out / "resumen_replicas.csv").set_index(["politica", "replica"])
    assert len(rows) == 312 and not rows.duplicated(["politica", "replica", "semana"]).any()
    assert set(rows.politica) == {"agnostico", "p95_mismas_zonas", "p95_historico_completo"}
    all_policies = {p: d for p, d in rows.groupby("politica", sort=False)}
    method = pd.concat([pd.read_csv(source / f"replica_{r}/metodologia.csv").assign(replica=r)
                        for r in [0, 1]], ignore_index=True)
    all_policies["metodologia_lambda2000000"] = method
    components = ["costo_transporte", "costo_holding_banco", "costo_holding_hospitales", "costo_shortage", "costo_wastage"]
    for policy, data in all_policies.items():
        assert len(data) == 104
        demand_cols = [f"demanda_h{i:02d}" for i in range(22)]
        missing_cols = [f"faltante_h{i:02d}" for i in range(22)]
        np.testing.assert_allclose(data[demand_cols].sum(axis=1), data.demanda_total)
        np.testing.assert_allclose(data[missing_cols].sum(axis=1), data.unidades_faltantes)
        np.testing.assert_allclose(data[components].sum(axis=1), data.costo_operacional, rtol=0, atol=1e-7)
        np.testing.assert_allclose(1-data.unidades_faltantes/data.demanda_total, data.fill_rate_red, rtol=0, atol=1e-12)
        for replica, year in data.groupby("replica"):
            assert year.semana.tolist() == list(range(52))
            dates = pd.to_datetime(year.fecha_lunes)
            assert dates.diff().dropna().eq(pd.Timedelta(days=7)).all()
            inputs = actual.loc[actual.replica == replica].groupby("semana")[hospitals].sum()
            np.testing.assert_array_equal(inputs.to_numpy(), year[demand_cols].to_numpy())
            s = by_year.loc[(policy, replica)]
            np.testing.assert_allclose([s.costo_operacional, s.fill_rate_semanal],
                                       [year.costo_operacional.mean(), year.fill_rate_red.mean()], rtol=0, atol=1e-8)
            if policy == "agnostico":
                original = pd.read_csv(source / f"replica_{replica}/caso_base.csv")
                for col in ["costo_operacional", "fill_rate_red", "km", "unidades_faltantes", "inventario_final_banco", "inventario_final_hospitales"]:
                    np.testing.assert_allclose(year[col], original[col], rtol=0, atol=1e-8)
        s = saved.loc[policy]
        np.testing.assert_allclose([s.costo_operacional, s.fill_rate_semanal, s.fill_rate_acumulado],
                                   [data.costo_operacional.mean(), data.fill_rate_red.mean(),
                                    1-data.unidades_faltantes.sum()/data.demanda_total.sum()], rtol=0, atol=1e-8)
        # Reconstrucción independiente a partir de las columnas por hospital.
        rates = 1-data[missing_cols].sum().to_numpy()/data[demand_cols].sum().to_numpy()
        np.testing.assert_allclose(s.peor_hospital_acumulado, rates.min(), rtol=0, atol=1e-12)
        assert s.nombre_peor_hospital_acumulado == hospitals[int(rates.argmin())]
        assert s.semanas == 104
    for policy, s in saved.iterrows():
        ag = saved.loc["agnostico"]
        met = saved.loc["metodologia_lambda2000000"]
        np.testing.assert_allclose([s.cambio_costo_vs_agnostico_pct, s.cambio_fill_rate_vs_agnostico_pp,
                                    s.cambio_costo_metodologia_vs_politica_pct],
                                   [100*(s.costo_operacional/ag.costo_operacional-1),
                                    100*(s.fill_rate_semanal-ag.fill_rate_semanal),
                                    100*(met.costo_operacional/s.costo_operacional-1)], rtol=0, atol=1e-10)
    print("OK: fuentes y código verificados; 312 semanas de referencias y 104 de metodología, con entradas comunes.")
    print("OK: reproducción del agnóstico, costos, fill rate, resúmenes y peor hospital acumulado consistentes.")


if __name__ == "__main__":
    main()
