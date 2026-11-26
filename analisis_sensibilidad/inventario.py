"""Sensibilidad al inventario inicial y final (PLAN_ENTREGA_FINAL.md, paso 3).

Atajo de `analisis_sensibilidad.parametros inventario`, que tiene el detalle del
diseño. Mueve juntos el inventario inicial y el mínimo del domingo (0%, 5%, 10%,
15% y 20% de la capacidad, banco y hospitales con el mismo porcentaje).

Uso, desde la raíz del repo:

    caffeinate -i .venv/bin/python -m analisis_sensibilidad.inventario                 # todo (~5 h)
    .venv/bin/python -m analisis_sensibilidad.inventario --politicas caso_base          # sólo caso base
    .venv/bin/python -m analisis_sensibilidad.inventario --factores 0.1 --semanas 1     # prueba corta
    .venv/bin/python -m analisis_sensibilidad.inventario --solo-resumen                 # rehace tablas y gráfico
"""

import sys

from analisis_sensibilidad import parametros


def main(argumentos=None):
    return parametros.main(argumentos, parametro="inventario")


if __name__ == "__main__":
    sys.exit(main())
