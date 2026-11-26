"""Compara la implementación de la diapo 16 con la recomendada (README, punto 6). No corre Gurobi.

Uso, desde la raíz del repo, después de `resumen`: python3 -m analisis_transicion.comparacion
"""

import numpy as np
import pandas as pd
from scipy import stats

from analisis_transicion import resumen as rs
from analisis_transicion import transicion as tr
from codigo import horizonte_rodante


def hospitales():
    """Servicio por hospital hoy y con la metodología (réplicas 5, 6 y 7)."""
    nombres = horizonte_rodante.preparar_insumos().hospitales.nombre
    zona = {i: j for j, l in enumerate(tr.ZONAS) for i in l}

    def servicio(politica):
        t = pd.concat([tr.tabla(r, politica) for r in tr.REPLICAS])
        return [1 - t[f"faltante_{h}"].sum() / t[f"demanda_{h}"].sum() for h in rs.COL_H]
    t = pd.DataFrame({"hospital": nombres, "zona": [zona[i] for i in range(22)],
                      "caso_base": servicio("caso_base"), "metodologia": servicio("metodologia")})
    rs.guardar("hospitales", t.sort_values("caso_base"))


def detecta(z, previas, n, inicios, nula=False):
    """% de ventanas en que la prueba de Welch detecta la mejora (servicio, costo). nula: nada cambia."""
    salida = []
    for c, s in ((rs.FR, 1), (rs.COSTO, -1)):
        hit = []
        for r in tr.REPLICAS:
            a, b = (rs.red_zonas(r, z, p)[1:] for p in ("caso_base", "caso_base" if nula else "metodologia"))
            a, b = ((u[c] - v[c] if c == rs.FR else u[c]).to_numpy() for u, v in (a, b))
            hit += [stats.ttest_ind(s * b[w:w + n], s * a[w - previas:w], equal_var=False, alternative="greater").pvalue < .05
                    for w in inicios if w >= previas and w + n <= 52]
        salida.append(np.mean(hit))
    return *salida, len(hit)


def deteccion():
    meses = rs.mes(tr.tabla(5, "caso_base").fecha_lunes)
    filas = []
    for z in "02":
        for previas in (4, 8):
            for n in (6, 13):
                epocas = {"feb-abr": [w for w in range(52) if meses[w] in (2, 3, 4)],
                          "incluye septiembre": [w for w in range(53 - n) if (meses[w:w + n] == 9).sum() >= (3 if n == 6 else 4)]}
                for e, w in epocas.items():
                    s, c, k = detecta(z, previas, n, w)
                    fs, fc, _ = detecta(z, previas, n, w, nula=True)
                    filas.append({"zona": z, "semanas_previas": previas, "semanas_piloto": n, "epoca": e, "ventanas": k,
                                  "servicio": s, "costo": c, "falsa_servicio": fs, "falsa_costo": fc})
    rs.guardar("deteccion", pd.DataFrame(filas), 2)


def ahorro():
    """Ahorro acumulado en 2027 de cada forma de implementar (cumplimiento completo)."""
    ah = pd.read_csv(rs.TABLAS / "mensual.csv").ahorro_semanal_mil.tolist()
    z = pd.read_csv(rs.TABLAS / "zonas.csv", dtype={"zonas": str}).set_index(["zonas", "piloto"]).costo_red
    base, total = z["ninguna", "caso_base"], z["ninguna", "caso_base"] - z["01234", "metodologia"]
    f = {k: (base - z[k, "metodologia"]) / total for k in ("0", "2", "024")}

    def plan(inicio, etapas):
        parte = [f[k] for n, k in etapas for _ in range(n)]
        return sum(ah[l.month - 1] * (parte[i] if i < len(parte) else 1)
                   for i, l in enumerate(pd.date_range(inicio, "2027-12-27", freq="W-MON"))) / 1e3
    casos = [("recomendado: zona 0 (7), 0-2-4 (5), red", "2027-03-01", [(7, "0"), (5, "024")]),
             ("igual, pero partiendo por la zona 2", "2027-03-01", [(7, "2"), (5, "024")]),
             ("zona 0, 13 semanas, red", "2027-03-01", [(13, "0")]),
             ("diapo 16 en marzo: zona 2, 13 semanas, red", "2027-03-01", [(13, "2")]),
             ("diapo 16 con septiembre: zona 2, 13 semanas, red", "2027-07-05", [(13, "2")]),
             ("red completa de golpe", "2027-03-01", [])]
    rs.guardar("comparacion_ahorro", pd.DataFrame([{"forma": n, "piloto": i, "ahorro_2027_mill": plan(i, e)} for n, i, e in casos]), 1)


if __name__ == "__main__":
    hospitales()
    deteccion()
    ahorro()
