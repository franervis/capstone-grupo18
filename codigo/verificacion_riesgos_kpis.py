"""Regresiones del paso 2: λ diario, semillas, clasificación y reanudación."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pandas as pd

from codigo import evaluacion_riesgos_kpis as ek
from codigo import horizonte_rodante, modelo_comun
from codigo.verificacion import _insumos_chicos


class PruebasPaso2(unittest.TestCase):
    def test_lambda_llega_a_ambos_modelos_incluso_control_cero(self):
        for lam in (0, 2_000_000):
            with patch.object(ek.metodologia_zonas, "preparar_resolvedor", return_value="calendario") as c:
                with patch.object(modelo_comun, "resolver_modelo_cantidades", return_value="despachos") as d:
                    r = ek.resolvedores("insumos", "zonas", lam)
                    self.assertEqual(r["resolver_cantidades"]("esc", "estado", "cal", "ins"), "despachos")
                    c.assert_called_once_with("insumos", "zonas", lam=lam)
                    d.assert_called_once_with("esc", "estado", "cal", "ins", lam=lam)

    def test_cuantiles_y_empates_sin_fabricar_clases(self):
        t, q = ek.clasificar(pd.DataFrame({"fill_rate_red": np.arange(100)/100}))
        self.assertEqual(q["conteos"], {"neutro": 60, "desfavorable": 20, "favorable": 20})
        t, q = ek.clasificar(pd.DataFrame({"fill_rate_red": [1.]*104}))
        self.assertEqual(set(t.clase), {"neutro"})
        t, q = ek.clasificar(pd.DataFrame({"fill_rate_red": [.5]*25 + [.8]*50 + [1.]*25}))
        self.assertEqual(q["conteos"]["desfavorable"], 25)
        self.assertEqual(q["conteos"]["favorable"], 25)
        with self.assertRaises(ValueError):
            ek.clasificar(pd.DataFrame({"fill_rate_red": [np.nan]}))

    def test_realizaciones_nuevas_reproducibles_y_semillas_separadas(self):
        ins = _insumos_chicos(["Instituto Traumatológico", "Hospital Calvo Mackenna"])
        a, b = ek.generar_realizaciones(ins), ek.generar_realizaciones(ins)
        self.assertEqual(len(a), 2)
        for replica in a:
            self.assertEqual(len(a[replica]), 52)
            for i, (x, y) in enumerate(zip(a[replica], b[replica])):
                np.testing.assert_array_equal(x.demanda, y.demanda)
                np.testing.assert_array_equal(x.oferta, y.oferta)
                self.assertEqual(x.indice, i)
                self.assertEqual(x.fecha_lunes, pd.Timestamp("2024-01-01") + pd.Timedelta(weeks=i))
        self.assertFalse(np.array_equal(a[0][0].demanda, a[1][0].demanda))
        ss = [x for r in ek.semillas() for x in r.values()]
        self.assertEqual(len(ss), len(set(ss)))

    def test_reanudar_preserva_edades_y_realidad(self):
        ins = _insumos_chicos(["Instituto Traumatológico", "Hospital Calvo Mackenna"])
        semanas = ek.generar_realizaciones(ins)
        manifest = {"semillas": ek.semillas()}
        with tempfile.TemporaryDirectory() as tmp:
            a, b = Path(tmp)/"a", Path(tmp)/"b"
            a.mkdir(); b.mkdir()
            with patch.object(horizonte_rodante, "preparar_insumos", return_value=ins):
                with patch.object(ek, "preparar_experimento", return_value=(semanas, manifest)):
                    ek.correr(a, 0, "caso_base", 3)
                    ek.correr(b, 0, "caso_base", 1)
                    ek.correr(b, 0, "caso_base", 3)
            entero = pd.read_csv(ek.ruta(a, 0, "caso_base"))
            reanudado = pd.read_csv(ek.ruta(b, 0, "caso_base"))
            columnas = [c for c in entero if c not in ("tiempo_s", "calendario_tiempo_s", "calendario_trabajo", "calendario_gap")]
            pd.testing.assert_frame_equal(entero[columnas], reanudado[columnas])
            reanudado.loc[1, "lambda_equidad"] = 20
            with self.assertRaises(ValueError):
                ek.validar_avance(reanudado, semanas[0], 0, "caso_base")

    def test_manifiesto_rechaza_semillas_o_entradas_alteradas(self):
        ins = horizonte_rodante.preparar_insumos()
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            ek.preparar_experimento(p, ins)
            ek.preparar_experimento(p, ins)
            with patch.object(ek.cfg, "SEMILLA_RIESGOS_KPIS", 11):
                with self.assertRaises(ValueError):
                    ek.preparar_experimento(p, ins)
            t = pd.read_csv(p/"realizaciones.csv")
            t.loc[0, "oferta"] += 1
            t.to_csv(p/"realizaciones.csv", index=False)
            with self.assertRaises(ValueError):
                ek.preparar_experimento(p, ins)


if __name__ == "__main__":
    unittest.main()
