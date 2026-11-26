"""Comprobaciones del protocolo espacial con casos conocidos y cálculo directo."""
import unittest
import numpy as np
from scipy.stats import spearmanr

from analisis_espacial.analisis import (
    cargar, calcular, haversine, holm, mantel, moran_panel,
    pesos_knn, residuos_calendario,
)


class PruebasEspaciales(unittest.TestCase):
    def test_haversine_distancia_conocida(self):
        d = haversine([[0, 0], [0, 1]])
        self.assertAlmostEqual(d[0, 1], 111.195080, places=5)
        np.testing.assert_allclose(d, d.T)

    def test_mantel_permutaciones_sitios_no_pares(self):
        rng = np.random.default_rng(40)
        x = rng.normal(size=(40, 6))
        corr = np.corrcoef(x, rowvar=False)
        d = haversine(rng.uniform(-30, 30, (6, 2)))
        perms = np.array([rng.permutation(6) for _ in range(17)])
        obs, sims = mantel(d, corr, perms)
        a, b = np.triu_indices(6, 1)
        self.assertAlmostEqual(obs, spearmanr(d[a, b], (1 - corr)[a, b]).statistic)
        for p, sim in zip(perms, sims):
            self.assertAlmostEqual(sim, spearmanr(d[a, b], (1 - corr)[p[a], p[b]]).statistic)

    def test_moran_panel_calculo_diario_directo(self):
        rng = np.random.default_rng(8)
        x = rng.normal(size=(30, 6))
        w = pesos_knn(haversine(rng.uniform(-30, 30, (6, 2))), 2)
        perms = np.array([np.arange(6), rng.permutation(6)])
        obs, sims = moran_panel(x, w, perms)
        z = (x - x.mean(axis=0)) / x.std(axis=0, ddof=1)
        z -= z.mean(axis=1, keepdims=True)
        for p, sim in zip(perms, sims):
            zp = z[:, p]
            direct = (6 / w.sum()) * sum(row @ w @ row for row in zp) / np.sum(zp ** 2)
            self.assertAlmostEqual(sim, direct)
        self.assertAlmostEqual(obs, sims[0])
        # Moran no debe cambiar por unidades ni diferencias constantes de nivel.
        shifted = x * np.arange(1, 7) + np.arange(10, 16)
        alt, _ = moran_panel(shifted, w, perms)
        self.assertAlmostEqual(obs, alt)

    def test_detecta_dependencia_espacial_sintetica(self):
        rng = np.random.default_rng(902)
        n = 12
        coords = np.column_stack([np.zeros(n), np.arange(n)])
        d = haversine(coords)
        # Dos grupos contiguos, shocks compartidos dentro de cada grupo.
        shocks = rng.normal(size=(1000, 2))
        x = shocks[:, np.arange(n) // 6] + rng.normal(scale=.2, size=(1000, n))
        perms = np.array([rng.permutation(n) for _ in range(1999)])
        obs, sims = mantel(d, np.corrcoef(x, rowvar=False), perms)
        self.assertGreater(obs, .5)
        self.assertLess((1 + np.count_nonzero(sims >= obs)) / 2000, .01)

    def test_holm_y_calendario(self):
        np.testing.assert_allclose(holm([.01, .04, .03]), [.03, .06, .06])
        tabla, _, _ = cargar()
        resid, rango = residuos_calendario(tabla)
        self.assertEqual(rango, 20)  # Intercepto + 2 años + 11 meses + 6 días.
        np.testing.assert_allclose(resid.mean(axis=0), 0, atol=1e-10)
        for k in [3, 4, 5]:
            d = haversine(np.arange(44).reshape(22, 2))
            w = pesos_knn(d, k)
            self.assertTrue((w == w.T).all())
            self.assertTrue((np.diag(w) == 0).all())
            self.assertTrue((w.sum(axis=1) >= k).all())


if __name__ == "__main__":
    unittest.main()
