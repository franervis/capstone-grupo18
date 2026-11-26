"""Pruebas de conservación de la metodología y del análisis de riesgos.

python -m codigo.verificacion_riesgos
Las instancias de optimización son chicas y admiten la licencia limitada.
"""

import dataclasses
from io import StringIO
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pandas as pd

from codigo import configuracion as cfg, heuristica_b, modelo_comun
from codigo import evaluacion_riesgos as riesgos, metodologia_zonas
from codigo.escenarios import Escenarios
from codigo.horizonte_rodante import estado_inicial_semana
from codigo.simulacion import SemanaReal
from codigo.verificacion import _insumos_chicos


class PruebasRiesgos(unittest.TestCase):
    def test_transformacion_misma_realidad_sin_modificar_original(self):
        s = SemanaReal(pd.Timestamp('2024-01-01'), np.array([100, 90]),
                       np.array([[10, 20], [30, 40]]), 0)
        referencia = riesgos.semanas_entorno([s], 'referencia')[0]
        favorable = riesgos.semanas_entorno([s], 'favorable')[0]
        desfavorable = riesgos.semanas_entorno([s], 'desfavorable')[0]
        np.testing.assert_array_equal(favorable.oferta, [110, 99])
        np.testing.assert_array_equal(favorable.demanda, [[9, 18], [27, 36]])
        np.testing.assert_array_equal(desfavorable.oferta, [90, 81])
        np.testing.assert_array_equal(s.oferta, [100, 90])
        np.testing.assert_array_equal(s.demanda, referencia.demanda)
        a, b = (riesgos.semanas_entorno([s], 'neutro')[0] for _ in range(2))
        np.testing.assert_array_equal(a.demanda, b.demanda)

    def test_cola_empirica_pondera_frontera(self):
        self.assertAlmostEqual(riesgos.costo_cola([1, 2, 3, 4, 10], .3), (10 + .5 * 4) / 1.5)
        self.assertEqual(riesgos.costo_cola([1, 2, 3], 1), 2)
        self.assertEqual(riesgos.costo_cola([7], .1), 7)
        self.assertEqual(riesgos.racha_maxima([True, True, False, True, True, True]), 3)

    def test_riesgos_hospital_sin_demanda_y_ponderacion(self):
        ins = type('Insumos', (), {'hospitales': pd.DataFrame({'nombre': ['A', 'B']})})()
        t = pd.DataFrame({
            'semana': [0, 1, 2, 3], 'fecha_lunes': ['2024-01-01', '2024-01-08', '2024-01-15', '2024-01-22'],
            'demanda_h00': [10, 0, 20, 10], 'faltante_h00': [10, 0, 10, 0],
            'demanda_h01': [20, 10, 10, 10], 'faltante_h01': [0, 0, 0, 0],
            'costo_operacional': [100, 200, 300, 400], 'unidades_faltantes': [10, 0, 10, 0],
            'demanda_total': [30, 10, 30, 20], 'fill_rate_red': [2/3, 1, 2/3, 1],
            'oferta_total': [100]*4, 'oferta_no_admitida': [10]*4,
            'calendario_optimo': [True]*4, 'cantidades_optimas': [True]*4,
        })
        r, h, temporal = riesgos.resumir_tabla(t, ins)
        a = h.set_index('hospital').loc['A']
        self.assertEqual(a.semanas_con_demanda, 3)
        self.assertEqual(a.semanas_sin_atencion, 1)
        self.assertEqual(a.semanas_bajo_80, 2)
        self.assertEqual(a.racha_bajo_80, 1)  # cero demanda corta la racha
        self.assertAlmostEqual(a.fill_rate, .5)
        self.assertAlmostEqual(r['fill_rate_red_acumulado'], 1 - 20/90)
        self.assertTrue(pd.isna(temporal[(temporal.hospital == 'A') & (temporal.semana == 1)].fill_rate.iloc[0]))

    def test_avance_rechaza_realidad_o_orden_distintos(self):
        semanas = [SemanaReal(pd.Timestamp('2024-01-01'), np.array([100]), np.array([[10, 20]]), 0)]
        t = pd.DataFrame([{'semana': 0, 'fecha_lunes': '2024-01-01', 'oferta_total': 100,
                           'demanda_h00': 10, 'demanda_h01': 20}])
        riesgos.validar_avance(t, semanas)
        t.loc[0, 'demanda_h01'] = 21
        with self.assertRaises(ValueError):
            riesgos.validar_avance(t, semanas)
        t.loc[0, 'demanda_h01'] = 20
        t.loc[0, 'semana'] = 1
        with self.assertRaises(ValueError):
            riesgos.validar_avance(t, semanas)

    def test_comparacion_pareada_rechaza_anio_distinto_o_parcial(self):
        t = pd.DataFrame({'semana': range(52), 'fecha_lunes': pd.date_range('2024-01-01', periods=52, freq='7D').astype(str),
                          'oferta_total': [100]*52, 'demanda_h00': [90]*52,
                          'costo_operacional': [1000.]*52, 'fill_rate_red': [.9]*52,
                          'unidades_faltantes': [9]*52, 'oferta_no_admitida': [10]*52, 'km': [20.]*52})
        m = t.copy()
        m['costo_operacional'] = 900.
        p = riesgos.comparar_pareadas(t, m).set_index('kpi')
        self.assertEqual(p.loc['costo_operacional', 'semanas_mejora'], 52)
        self.assertEqual(p.loc['fill_rate_red', 'semanas_empate'], 52)
        m.loc[1, 'demanda_h00'] = 91
        with self.assertRaises(ValueError):
            riesgos.comparar_pareadas(t, m)
        with self.assertRaises(ValueError):
            riesgos.comparar_pareadas(t.iloc[:2], t.iloc[:2])

    def test_zonas_particion_y_reformulacion_conserva_optimo(self):
        nombres = ['Instituto Traumatológico', 'Hospital Calvo Mackenna']
        ins = _insumos_chicos(nombres)
        ins = dataclasses.replace(ins, parametros={**ins.parametros, 'horizonte': 2})
        esc = Escenarios(oferta=np.array([[100, 100]]), demanda=np.array([[[10, 15], [8, 20]]]),
                         hospitales=list(ins.hospitales.nombre), mes=1)
        estado = estado_inicial_semana(ins)
        zonas = [[0, 1]]
        with patch.object(cfg, 'GAP_MIP', 0):
            arcos = heuristica_b.resolver_calendario_zonas(esc, estado, ins, zonas)
            resolver = metodologia_zonas.preparar_resolvedor(ins, zonas, lam=0)
            grupos = resolver(esc, estado, ins)
        self.assertAlmostEqual(arcos.info_resolucion['valor_objetivo'], grupos.info_resolucion['valor_objetivo'], places=4)
        self.assertTrue(grupos.info_resolucion['optimo'])
        self.assertEqual(resolver.zonas, ((0, 1),))
        with self.assertRaises(ValueError):
            metodologia_zonas.validar_zonas([[0, 0]], 2, 1)
        with self.assertRaises(ValueError):
            metodologia_zonas.validar_zonas([[0]], 1, 2)
        # Una zona vacía es un vehículo ocioso (codigo/zonas.py, más vehículos que hospitales).
        metodologia_zonas.validar_zonas([[0], []], 1, 2)
        ins2 = dataclasses.replace(_insumos_chicos(nombres, n_vehiculos=2), parametros=ins.parametros)
        with patch.object(cfg, 'GAP_MIP', 0):
            ocioso = metodologia_zonas.preparar_resolvedor(ins2, [[0, 1], []], lam=0)(esc, estado, ins2)
        self.assertAlmostEqual(ocioso.info_resolucion['valor_objetivo'], grupos.info_resolucion['valor_objetivo'], places=4)
        self.assertTrue(all(k == 0 for (_, k) in ocioso.rutas))

    def test_reanudacion_equivale_a_correr_encadenado(self):
        ins = _insumos_chicos(['Instituto Traumatológico', 'Hospital Calvo Mackenna'])
        # Caso base sin optimización: la prueba comprueba edades, estados y RNG al reanudar.
        semanas = [SemanaReal(pd.Timestamp('2024-01-01') + pd.Timedelta(weeks=i),
                              np.array([100]*7), np.array([[10, 15]]*7), i) for i in range(3)]
        with tempfile.TemporaryDirectory() as tmp:
            a, b = Path(tmp) / 'completo', Path(tmp) / 'reanudado'
            entero = riesgos.correr(a, 'caso_base', 'referencia', semanas, ins, limite=3)
            riesgos.correr(b, 'caso_base', 'referencia', semanas, ins, limite=1)
            reanudado = riesgos.correr(b, 'caso_base', 'referencia', semanas, ins, limite=3)
            entero = pd.read_csv(StringIO(entero.to_csv(index=False)))
            columnas = [c for c in entero if c not in ('tiempo_s', 'calendario_tiempo_s', 'calendario_trabajo', 'calendario_gap')]
            pd.testing.assert_frame_equal(entero[columnas], reanudado[columnas], check_dtype=False)

    def test_manifiesto_impide_mezclar_parametros(self):
        ins = _insumos_chicos(['Instituto Traumatológico', 'Hospital Calvo Mackenna'])
        semanas = [SemanaReal(pd.Timestamp('2024-01-01'), np.ones(7), np.ones((7, 2)), 0)]
        with tempfile.TemporaryDirectory() as tmp:
            carpeta = Path(tmp)
            riesgos.preparar_manifiesto(carpeta, 'simulado', ins, semanas)
            riesgos.preparar_manifiesto(carpeta, 'simulado', ins, semanas)
            with patch.object(cfg, 'SEMILLA_RIESGOS', 9):
                with self.assertRaises(ValueError):
                    riesgos.preparar_manifiesto(carpeta, 'simulado', ins, semanas)


if __name__ == '__main__':
    unittest.main()
