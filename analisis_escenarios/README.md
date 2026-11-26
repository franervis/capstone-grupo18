# Prueba de estabilidad del número de escenarios

Justifica los **30 escenarios** que usan los modelos en cada resolución (`N_ESCENARIOS_DEFAULT` en `codigo/configuracion.py`). Sigue el criterio de estabilidad de Kaut y Wallace (2003): un número de escenarios alcanza cuando el resultado deja de depender de qué escenarios se sortearon.

> Kaut, M., & Wallace, S. W. (2003). *Evaluation of scenario-generation methods for stochastic programming* (Stochastic Programming E-Print Series, 14-2003). Humboldt-Universität zu Berlin. https://doi.org/10.18452/8296 (texto completo gratis).

## Qué se hizo

- **Semanas:** dos del año simulado (`resultados/semanas_simuladas_consecutivas_2024.csv`):
  - la semana 0 (1 de enero), una semana normal;
  - la semana 37 (16 de septiembre), la de mayor escasez del año (348 unidades más de demanda que de oferta).
- **Inventario inicial:** las dos parten con el inventario inicial estándar (10% de la capacidad, edad 0). No se usa el que tenía la B ese lunes porque `resultados/heuristica_b_compacta_anio_simulado_2024.csv` guarda el detalle por hospital solo de la última semana.
- **Calendarios:** el de la heurística B, con 5, 10, 20, 30 y 50 escenarios, y 5 sorteos distintos (semillas) para cada número. Son 50 calendarios.
- **Dos medidas por calendario:**
  1. **Dentro de la muestra:** el costo que estima el propio modelo (valor objetivo).
  2. **Fuera de la muestra:** el costo total simulado, promedio de 8 semanas simuladas. Esas semanas son las mismas para todos los calendarios (números aleatorios comunes), y el modelo de cantidades diario usa siempre 30 escenarios, como en la política. Así, lo único que cambia es el número de escenarios del calendario.
- **Variación entre sorteos:** la desviación estándar del costo entre los 5 sorteos, como % del promedio.

## Resultados

`resumen_estabilidad.csv`:

| Escenarios | Variación del costo estimado, semana normal | Variación del costo estimado, escasez | Variación del costo simulado, semana normal | Variación del costo simulado, escasez | Tiempo del calendario |
|---:|---:|---:|---:|---:|---:|
| 5 | 3,8% | 4,1% | 0,46% | 0,33% | 12–16 s |
| 10 | 1,5% | 4,5% | 0,38% | 0,64% | 17–28 s |
| 20 | 1,9% | 2,9% | 0,24% | 0,19% | 44–49 s |
| **30** | **1,3%** | **1,5%** | **0,05%** | **0,25%** | **70–75 s** |
| 50 | 1,3% | 1,4% | 0,06% | 0,15% | 146–153 s |

**Lectura:**
- **Con 30 escenarios, el costo estimado varía menos de 1,6% entre sorteos**, frente a cerca de 4% con 5 o 10.
- **Usar 50 no reduce esa variación**, que ya está cerca de la tolerancia de Gurobi (gap de 1%).
- **El costo simulado con 30 queda a menos de 0,2% del de 50** (0,04% en la semana normal y 0,11% en la de escasez), así que más escenarios no mejoran las decisiones.
- **Pasar de 30 a 50 escenarios duplica el tiempo** de resolución.

**Ojo con los niveles:** el costo estimado (~1,45 M en la semana normal) es menor que el simulado (~2,18 M). Es esperable, porque en el modelo de calendario cada escenario conoce toda su semana al decidir las cantidades, así que el modelo es optimista. Por eso se compara la variación entre sorteos y no los niveles.

**Alcance:** son 2 semanas, 5 sorteos y 8 semanas simuladas por calendario, con el calendario de la heurística B y no el modelo completo, que a escala real no se resuelve. Alcanza para justificar el número de escenarios, pero no es una demostración general.

## Archivos

| Archivo | Qué contiene |
|---|---|
| `estabilidad_escenarios.py` | El script de la prueba. No modifica el código del proyecto. |
| `estabilidad_escenarios.png` | El gráfico para el anexo del informe: variación del costo estimado, variación del costo simulado y tiempo, según el número de escenarios. |
| `resumen_estabilidad.csv` | La tabla de arriba, con todos los decimales. |
| `resultados/dentro_muestra.csv` | Una fila por calendario (semana, número de escenarios, semilla): valor objetivo, gap, km, visitas y tiempos. |
| `resultados/fuera_muestra.csv` | Una fila por calendario y semana simulada: costo operacional, costo total y fill rate. |
| `corrida_semana0.log`, `corrida.log` | Logs de la corrida (2026-10-16), sin las líneas de licencia de Gurobi. La primera se cortó al pasar a la semana 37, por el problema del inventario inicial descrito arriba; la segunda siguió desde ahí. |

## Cómo reproducirla

Desde la raíz del repo, con el computador enchufado (~40 min en un Mac con Apple Silicon):

```bash
caffeinate -i python analisis_escenarios/estabilidad_escenarios.py
```

Guarda cada calendario apenas termina; si se corta, se vuelve a lanzar el mismo comando y sigue donde quedó. Para rehacer solo la tabla y el gráfico con lo que ya corrió:

```bash
python analisis_escenarios/estabilidad_escenarios.py --grafico
```

Las semanas, los números de escenarios, las semillas y las semanas simuladas se cambian con `--semanas`, `--tamanos`, `--semillas` y `--realizaciones`.
