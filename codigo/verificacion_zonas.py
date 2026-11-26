"""Verificación del generador de zonas escalable (`codigo/zonas.py`).

Corre con:  python3 -m unittest codigo.verificacion_zonas -v
"""

import dataclasses
import json
import unittest
from pathlib import Path

import numpy as np

from codigo import heuristica_b, metodologia_zonas, zonas
from codigo.horizonte_rodante import con_flota as _con_flota, preparar_insumos

ZONAS_OFICIALES = Path(__file__).resolve().parents[1] / "analisis_riesgos/resultados/simulado/zonas.json"


def _es_particion(zs, n):
    return sorted(i for z in zs for i in z) == list(range(n))


class PruebasZonas(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.real = preparar_insumos()
        cls.n = len(cls.real.hospitales)
        cls.demanda = heuristica_b._demanda_media(cls.real)

    def test_red_real_reproduce_zonas_oficiales(self):
        r = zonas.generar_zonas(self.real)
        oficiales = json.loads(ZONAS_OFICIALES.read_text())
        self.assertEqual(sorted(map(sorted, r.zonas)), sorted(map(sorted, oficiales)))
        # Las oficiales ya salen del paso 2; el refinamiento de 60 s no alcanza
        # a certificarlas (el MIP de pares tarda ~100 s en cerrar la cota).
        self.assertEqual(r.metodo.split(" (")[0], "p-mediana + búsqueda local")
        self.assertAlmostEqual(r.objetivo, 287.06, places=1)

    def test_sin_refinamiento_tambien_reproduce_las_oficiales(self):
        r = zonas.generar_zonas(self.real, refinar=False)
        oficiales = json.loads(ZONAS_OFICIALES.read_text())
        self.assertEqual(sorted(map(sorted, r.zonas)), sorted(map(sorted, oficiales)))

    def test_distintos_tamanos_de_flota(self):
        for K in (3, 4, 6, 7, 8):
            r = zonas.generar_zonas(_con_flota(self.real, [143] * K), refinar=False)
            self.assertEqual(len(r.zonas), K)
            self.assertTrue(_es_particion(r.zonas, self.n))
            cargas = np.array([self.demanda[z].sum() for z in r.zonas])
            promedio = self.demanda.sum() / K
            self.assertTrue(np.all(cargas >= 0.9 * promedio - 1e-6) and np.all(cargas <= 1.1 * promedio + 1e-6), K)
            # Con K = 3 o 4 la flota no alcanza y se avisa.
            self.assertEqual(any("supera la capacidad" in a for a in r.avisos), K <= 4)

    def test_flota_heterogenea_reparte_en_proporcion_a_la_capacidad(self):
        capacidades = [200, 143, 143, 143, 86]
        r = zonas.generar_zonas(_con_flota(self.real, capacidades), refinar=False)
        self.assertTrue(_es_particion(r.zonas, self.n))
        objetivos = self.demanda.sum() * np.array(capacidades) / sum(capacidades)
        cargas = np.array([self.demanda[z].sum() for z in r.zonas])
        tol = r.tolerancia
        self.assertTrue(np.all(cargas >= (1 - tol) * objetivos - 1e-6))
        self.assertTrue(np.all(cargas <= (1 + tol) * objetivos + 1e-6))
        self.assertGreater(cargas[0], cargas[4])

    def test_banda_infactible_se_amplia_con_aviso(self):
        # Con 15 vehículos el promedio por zona (~43) es menor que el hospital
        # más grande (~48) más la banda; la de ±10% es infactible.
        r = zonas.generar_zonas(_con_flota(self.real, [143] * 15), refinar=False)
        self.assertTrue(_es_particion(r.zonas, self.n))
        self.assertTrue(r.tolerancia is None or r.tolerancia > zonas.TOLERANCIA)
        self.assertTrue(any("infactible" in a for a in r.avisos))

    def test_mas_vehiculos_que_hospitales(self):
        sub = [0, 1, 2]
        ins = dataclasses.replace(self.real, hospitales=self.real.hospitales.iloc[sub].reset_index(drop=True))
        r = zonas.generar_zonas(_con_flota(ins, [143] * 5), refinar=False)
        self.assertEqual(len(r.zonas), 5)
        self.assertEqual(sum(1 for z in r.zonas if not z), 2)
        self.assertTrue(_es_particion(r.zonas, 3))
        metodologia_zonas.validar_zonas(r.zonas, 3, 5)  # una zona vacía es un vehículo ocioso

    def test_resolvedor_usa_el_generador_por_defecto(self):
        resolver = metodologia_zonas.preparar_resolvedor(self.real)  # reutiliza la caché del primer test
        oficiales = json.loads(ZONAS_OFICIALES.read_text())
        self.assertEqual(sorted(map(sorted, resolver.zonas)), sorted(map(sorted, oficiales)))


if __name__ == "__main__":
    unittest.main()
