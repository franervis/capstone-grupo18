"""Evita conclusiones parciales, pares incompatibles y rachas ficticias."""

import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

import pandas as pd

from codigo import evaluacion_riesgos_kpis as ek
from segundo_analisis_demanda import resumir as r
from segundo_analisis_demanda import supervisar as s


class PruebasResumen(unittest.TestCase):
    def test_una_etiqueta_compartida_sin_reclasificar_base(self):
        t = pd.DataFrame({"replica": [0, 0, 0, 0], "semana": [0, 1, 0, 1],
                          "politica": ["caso_base"]*2+["metodologia"]*2,
                          "fill_rate_red": [.99, .01, .5, .9]})
        e = pd.DataFrame({"replica": [0, 0], "semana": [0, 1], "clase": ["desfavorable", "favorable"]})
        salida = r.etiquetar_pares(t, e)
        self.assertEqual(list(salida[salida.politica == "caso_base"].clase), ["desfavorable", "favorable"])
        with self.assertRaises(ValueError):
            r.etiquetar_pares(t, e.iloc[:1])

    def test_rachas_cortadas_por_replica_y_por_huecos(self):
        ins = SimpleNamespace(hospitales=pd.DataFrame({"nombre": ["A"]}))
        t = pd.DataFrame({"replica": [0, 0, 1, 1], "semana": [0, 1, 0, 1],
                          "demanda_h00": [10]*4, "faltante_h00": [5]*4})
        self.assertEqual(r.hospitales(t, ins).racha_bajo_90.iloc[0], 2)
        t.loc[1, "semana"] = 2
        t.loc[3, "semana"] = 2
        self.assertEqual(r.hospitales(t, ins).racha_bajo_90.iloc[0], 1)

    def test_pares_rechazan_realidades_distintas(self):
        b = pd.DataFrame({"replica": [0], "semana": [0], "fecha_lunes": ["2024-01-01"],
                          "oferta_total": [100], "demanda_total": [90], "demanda_h00": [90],
                          "costo_operacional": [100.], "fill_rate_red": [.9], "unidades_faltantes": [9],
                          "oferta_no_admitida": [5], "km": [10.]})
        m = b.copy();m["costo_operacional"] = 80
        self.assertEqual(r.comparar(b, m).costo_operacional_diferencia.iloc[0], -20)
        m["demanda_h00"] = 91
        with self.assertRaises(ValueError):
            r.comparar(b, m)

    def test_resultados_parciales_no_crean_etiquetas(self):
        with tempfile.TemporaryDirectory() as tmp:
            carpeta = Path(tmp)
            path = ek.ruta(carpeta, 0, "metodologia")
            path.parent.mkdir()
            pd.DataFrame({"calendario_optimo": [True], "cantidades_optimas": [True]}).to_csv(path, index=False)
            r.generar_resumen(carpeta)
            self.assertFalse((carpeta/"clasificacion.csv").exists())
            self.assertIn("PARCIAL", (carpeta/"informe.md").read_text())

    def test_distingue_suspension_de_limite_real(self):
        with tempfile.TemporaryDirectory() as tmp:
            carpeta = Path(tmp)
            path = ek.ruta(carpeta, 0, "metodologia")
            path.parent.mkdir()
            t = pd.DataFrame({"calendario_optimo": [False], "cantidades_optimas": [True],
                              "calendario_tiempo_s": [400.], "tiempo_s": [100.]})
            t.to_csv(path, index=False)
            self.assertTrue(s.invalidas(carpeta)[0]["interrupcion_reloj"])
            t["tiempo_s"] = 410.
            t.to_csv(path, index=False)
            self.assertFalse(s.invalidas(carpeta)[0]["interrupcion_reloj"])

    def test_recuperacion_conserva_prefijo_y_respalda_sufijo(self):
        with tempfile.TemporaryDirectory() as tmp:
            carpeta = Path(tmp)
            path = ek.ruta(carpeta, 0, "metodologia")
            path.parent.mkdir()
            t = pd.DataFrame({"semana": [0, 1, 2], "estado_final_banco": ["[0,1]", "[0,2]", "[0,3]"]})
            t.to_csv(path, index=False)
            copia = Path(s.reparar(carpeta, [{"replica": 0, "politica": "metodologia", "indice": 1}]))
            try:
                self.assertEqual(len(pd.read_csv(copia/"r0_metodologia.csv")), 3)
                self.assertEqual(pd.read_csv(path).estado_final_banco.iloc[0], "[0,1]")
                self.assertEqual(len(pd.read_csv(path)), 1)
            finally:
                import shutil
                shutil.rmtree(copia)


if __name__ == "__main__":
    unittest.main()
