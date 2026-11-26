# Equidad: penalización por el peor hospital

Prueba una modificación de la metodología (zonas fijas + rutas Held–Karp + cantidades en horizonte rodante, §5.5.4) para corregir el problema de equidad que encontró el [análisis de riesgos](../analisis_riesgos/analisis_para_informe.md): en el entorno desfavorable, San José de Maipo queda con 53,8% de su demanda atendida y 12 semanas sin atención, mientras el caso base lo mantiene en 93,2%.

## Por qué pasa

El costo de faltante π (2.300 UM/unidad) es igual en todos los hospitales. Cuando la oferta no alcanza, al modelo le da lo mismo dónde queda el faltante, así que lo deja donde llevar sangre cuesta más. Pasar por San José de Maipo agrega unos 50 km a la ruta de su zona (~33.000 UM por visita).

## Cambio al modelo

A la función objetivo del calendario semanal y del modelo diario de cantidades se le suma

$$\lambda \cdot \frac{1}{S}\sum_s F_s, \qquad F_s \ge \frac{\sum_t z_{its}}{7\,\bar d_i} \quad \forall i$$

donde $z_{its}$ es el faltante del hospital $i$ el día $t$ en el escenario $s$ y $\bar d_i$ su demanda media diaria. $F_s$ es la tasa de faltante del peor hospital en el escenario $s$. Con $\lambda = 0$ se recupera exactamente la metodología actual.

- **Se normaliza por la demanda semanal media** (un dato fijo) y no por la demanda del escenario. Así la medida es la misma en el calendario (7 días) y en el modelo de cantidades (que ve solo los días que quedan), y no se dispara cuando a un hospital chico le queda poca demanda el domingo.
- **Escala de λ:** una unidad más de faltante en el peor hospital cuesta además $\lambda / (7\bar d_i)$. Para San José de Maipo (79 unidades/semana): λ = 100.000 → +0,55 π; λ = 250.000 → +1,4 π; λ = 500.000 → +2,8 π; λ = 2.000.000 → +11 π.

## Diseño

El mismo del análisis de riesgos, en el **entorno desfavorable** (demanda ×1,10, oferta ×0,90, pronósticos sin recalibrar): las mismas 52 semanas encadenadas de 2024, las mismas realizaciones, la misma semilla por semana, 30 escenarios y las mismas zonas (`analisis_riesgos/resultados/simulado/zonas.json`).

**λ = 0 se volvió a correr en este equipo.** Con la tolerancia del 1% y otra versión de Gurobi (13 contra 12), la corrida de Elisa no se reproduce exactamente, aunque el año queda casi igual (costo 2.591.157 contra 2.591.089; San José de Maipo 56,4% contra 53,8%). Así, todas las λ se comparan en el mismo equipo. El caso base se toma de su corrida, porque no usa Gurobi.

## Resultados

Año completo (52 semanas), entorno desfavorable. `resultados/resumen.csv`:

| | Caso base | λ = 0 (actual) | λ = 50.000 | λ = 100.000 | λ = 250.000 | λ = 500.000 | λ = 1.000.000 | λ = 2.000.000 | λ = 3.000.000 | λ = 5.000.000 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Costo operacional medio semanal | 3.247.005 | 2.591.157 | 2.596.023 | 2.606.436 | 2.613.329 | 2.616.728 | 2.620.727 | 2.619.196 | 2.619.097 | 2.618.794 |
| Costo frente a λ = 0 | — | — | +0,2% | +0,6% | +0,9% | +1,0% | +1,1% | +1,1% | +1,1% | +1,1% |
| Servicio de la red | 85,6% | 88,1% | 88,2% | 88,3% | 88,3% | 88,4% | 88,6% | 88,9% | 89,1% | 89,3% |
| San José de Maipo | 93,2% | **56,4%** | 72,0% | 81,2% | 86,4% | 89,3% | 91,6% | **93,0%** | 93,5% | 94,6% |
| Semanas sin atención en SJM | 0 | **11** | 3 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Semanas de SJM bajo 90% | 10 | 48 | 41 | 37 | 33 | 23 | 18 | 10 | 8 | 5 |
| Peor hospital | Calvo Mackenna 69,9% | SJM 56,4% | SJM 72,0% | SJM 81,2% | Calvo Mackenna 82,5% | Calvo Mackenna 83,4% | Calvo Mackenna 84,5% | Calvo Mackenna 86,3% | San Juan de Dios 86,8% | San Juan de Dios 86,7% |
| Brecha mejor − peor hospital | 30,1 pp | 35,7 pp | 20,0 pp | 10,6 pp | 8,9 pp | 7,7 pp | 7,1 pp | **6,7 pp** | 6,7 pp | 7,9 pp |
| Km por semana | 1.498 | 1.181 | 1.206 | 1.225 | 1.234 | 1.250 | 1.260 | 1.266 | 1.272 | 1.278 |

**Lectura:**
- **Con λ = 100.000, el costo sube 0,6%, San José de Maipo pasa de 56% a 81% y desaparecen sus semanas sin atención.** La brecha entre hospitales baja de 36 a 11 puntos.
- **Con λ = 2.000.000, San José de Maipo queda al nivel del caso base (93%), con 1,1% más de costo.** La metodología sigue siendo 19% más barata que el caso base y ahora también tiene mejor peor hospital (86,3% contra 69,9%) y menor brecha (6,7 contra 30,1 puntos).
- **No se traslada el problema a otro hospital:** el peor hospital, sea cual sea, mejora con cada λ.
- **El costo extra viene del transporte y del inventario en hospitales**, y se compensa en parte con menos faltantes: con λ = 2.000.000, el transporte sube 54.700 UM/semana y el almacenamiento en hospitales 68.300, mientras el costo de faltantes baja 91.200. Hay 40 faltantes menos por semana (558 contra 598).
- **Con λ = 50.000 la mejora es parcial** (agregado el 2026-11-13): el costo sube solo 0,2% y San José de Maipo pasa de 56% a 72%, pero todavía tiene 3 semanas sin atención y sigue siendo el peor hospital. Para eliminar las semanas sin atención hace falta llegar a λ = 100.000.
- **λ = 250.000 queda en el punto medio** (agregado el 2026-11-13): el costo sube 0,9%, San José de Maipo llega a 86,4% (33 semanas bajo 90%) y deja de ser el peor hospital; la brecha baja a 8,9 puntos. Frente a λ = 0, el transporte sube 34.100 UM/semana y el almacenamiento en hospitales 15.300, y el costo de faltantes baja 26.400 (12 faltantes menos por semana).
- **Con λ = 3.000.000 ya no hay mejora apreciable** (agregado el 2026-11-14): frente a λ = 2.000.000, el costo queda igual (+1,1% frente a λ = 0; la diferencia es de 0,004%, dentro de la tolerancia del 1%), San José de Maipo sube de 93,0% a 93,5% y la brecha se mantiene en 6,7 puntos. El peor hospital pasa a ser San Juan de Dios (86,8%). Sobre 2.000.000, la curva ya es plana.
- **Con λ = 5.000.000 tampoco hay mejora en equidad** (agregado el 2026-11-14): el costo queda igual (+1,1% frente a λ = 0) y San José de Maipo sube a 94,6% (5 semanas bajo 90%), pero el peor hospital sigue en San Juan de Dios (86,7%) y la brecha sube de 6,7 a 7,9 puntos. Confirma que sobre λ = 2.000.000 la curva es plana.
- **Los rendimientos son decrecientes:** casi toda la mejora de equidad se logra con λ = 100.000 a 500.000. De 500.000 a 2.000.000, el costo sube 0,1% y la brecha baja solo 1 punto. Con λ = 1.000.000 el costo quedó incluso 0,06% sobre el de λ = 2.000.000: esa diferencia es menor que la tolerancia del 1% de Gurobi y es ruido de una sola trayectoria, no un efecto de λ.

**Control:** en las λ corridas en este equipo (0, 100.000, 500.000, 1.000.000 y 2.000.000), los 52 calendarios y los modelos de cantidades de las 52 semanas cumplieron la tolerancia del 1%. El tiempo medio por semana sube de 390 s (λ = 0) a ~570 s (λ ≥ 500.000), con cuatro corridas en paralelo en 4 núcleos. λ = 1.000.000 se corrió después, sola (~130 s por semana).

**λ = 50.000 se corrió en otro equipo** (Florencia, 2026-11-13; Mac de 8 núcleos, sola, gurobipy 13.0.3). Los 52 calendarios (gap entre 0,76% y 1,00%) y los modelos de cantidades de las 52 semanas cumplieron la tolerancia del 1%; tardó ~50 s por semana. Como λ = 0 no se volvió a correr en este equipo, la comparación con las otras λ es razonable pero no exacta: con la tolerancia del 1% y otro equipo, Gurobi puede elegir calendarios distintos de costo parecido. Las diferencias chicas (por ejemplo, el +0,2% de costo) hay que leerlas con ese cuidado.

**λ = 250.000 también se corrió en otro equipo** (José Ignacio, 2026-11-13; Mac M5 de 10 núcleos, sola, gurobipy 12.0.3), con el mismo script y procedimiento. Los 52 calendarios y los modelos de cantidades de las 52 semanas cumplieron la tolerancia del 1%; tardó ~71 s por semana. Como λ = 0 no se volvió a correr en este equipo, vale la misma advertencia que para λ = 50.000. Aun así, sus resultados quedan entre los de 100.000 y 500.000 en todos los indicadores, que es lo esperable.

**λ = 3.000.000 se corrió en el mismo equipo que λ = 50.000** (Florencia, 2026-11-14; gurobipy 13.0.3). Los 52 calendarios (gap entre 0,65% y 1,00%) y los modelos de cantidades de las 52 semanas cumplieron la tolerancia del 1%; tardó ~67 s por semana. Vale la misma advertencia: que su costo quede apenas bajo el de λ = 2.000.000 se explica por la tolerancia y el cambio de equipo, no porque una λ mayor abarate la operación.

**λ = 5.000.000 se corrió en otro equipo** (Pedro, 2026-11-14; Windows, sola, gurobipy 10.0.3). Los 52 calendarios (gap entre 0,55% y 1,00%) y los modelos de cantidades de las 52 semanas cumplieron la tolerancia del 1%; tardó ~256 s por semana. La corrida se cortó dos veces por falta de memoria y se reanudó en las semanas 17 y 34; como cada semana parte del estado guardado y tiene su propia semilla, eso no cambia los resultados. Vale la misma advertencia que para λ = 50.000: λ = 0 no se volvió a correr en este equipo.

**Alcance:** es una trayectoria anual en un solo entorno (el desfavorable), con una realización por λ. Las diferencias son descriptivas, no intervalos de confianza. Falta confirmar el resultado en el entorno de referencia.

## Comparación con un fill rate mínimo por hospital

La alternativa natural al max-min es exigir una meta de servicio por hospital. Como restricción dura es infactible en el entorno desfavorable (la oferta no alcanza la demanda en 30 de las 52 semanas), así que se usa la versión blanda (`fill_rate_minimo.py`):

$$\mu \cdot \frac{1}{S}\sum_s\sum_i h_{is}, \qquad h_{is} \ge \sum_t z_{its} - (1-\beta)\sum_t D_{its}, \quad h_{is} \ge 0$$

- **β = 80%.** La meta tiene que quedar por debajo del servicio que la red puede lograr. Si la oferta no alcanza para que todos lleguen a β, todos los hospitales quedan bajo su meta y la penalización se vuelve un simple aumento de π, sin efecto de equidad, justo en las semanas de escasez. Con 80%, la oferta alcanza para la meta en 48 de las 52 semanas (con 85%, en 39; con 90%, en 31). Es además uno de los umbrales del análisis de riesgos.
- **μ = π y μ = 10π por unidad bajo la meta.** μ = π duplica el costo del faltante bajo la meta y ya supera el costo por unidad de ir a San José de Maipo (~1.100 UM). μ = 10π hace la meta casi dura. Corresponden aproximadamente a los extremos de λ: para San José de Maipo, λ = 100.000 equivale a +0,55π por unidad y λ = 2.000.000 a +11π.

Mismo montaje y mismo control λ = 0. `resultados/comparacion.csv`:

| | λ = 0 | Max-min λ = 100.000 | Fill rate ≥ 80%, μ = π | Max-min λ = 2.000.000 | Fill rate ≥ 80%, μ = 10π |
|---|---:|---:|---:|---:|---:|
| Costo frente a λ = 0 | — | +0,6% | +0,6% | +1,1% | +1,1% |
| Servicio de la red | 88,1% | 88,3% | 88,2% | **88,9%** | 88,2% |
| San José de Maipo | 56,4% | **81,2%** | 78,6% | **93,0%** | 81,7% |
| SJM desde el 2 de septiembre | 21,4% | 68,6% | 70,0% | **89,5%** | 76,1% |
| Semanas de SJM bajo 90% | 48 | 37 | 46 | **10** | 40 |
| Peor hospital | 56,4% | **81,2%** | 78,6% | **86,3%** | 81,7% |
| Brecha mejor − peor | 35,7 pp | **10,6 pp** | 12,4 pp | **6,7 pp** | 8,3 pp |
| Faltantes por semana | 598 | 589 | 593 | **558** | 591 |

**Lectura:**
- **Con el mismo costo, el max-min logra más equidad.** Al +1,1%, el max-min deja a San José de Maipo en 93,0% y al peor hospital en 86,3%; el fill rate mínimo, en 81,7%. Al +0,6%, el max-min también queda mejor en peor hospital y brecha.
- **El fill rate mínimo cumple lo que promete, pero promete menos.** Con μ = 10π, ningún hospital queda bajo 80% en el año, pero no empuja a nadie por encima de la meta: San José de Maipo queda 40 semanas bajo 90%, contra 10 con el max-min.
- **El max-min además reduce más los faltantes de la red** (558 contra 591 por semana), así que también mejora el servicio total, no solo lo redistribuye.
- **El max-min tiene un parámetro (λ) y no necesita una meta.** El fill rate mínimo necesita dos (β y μ), y β no puede ser cualquiera: sobre ~85%, en el entorno desfavorable, deja de funcionar como instrumento de equidad.

Por eso se elige el max-min.

## Elección de λ (2026-11-14)

**Se fija λ = 2.000.000** para el modelo final. Se compararon las 9 λ en el entorno desfavorable (52 semanas), con los datos de `resultados/desfavorable/lambda_<λ>.csv`. Los fill rate son anuales (faltantes del año sobre demanda del año).

| λ | Costo frente a λ = 0 | Peor hospital | Promedio 3 peores | Brecha | SJM | SJM desde el 2 de septiembre | Faltantes por semana | Hospitales que bajan > 1 pp frente a λ = 0 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | — | 56,4% | 73,3% | 35,7 pp | 56,4% | 21,4% | 598 | 0 |
| 50.000 | +0,2% | 72,0% | 78,6% | 20,0 pp | 72,0% | 47,4% | 591 | 0 |
| 100.000 | +0,6% | 81,2% | 81,7% | 10,6 pp | 81,2% | 68,6% | 589 | 0 |
| 250.000 | +0,9% | 82,5% | 83,5% | 8,9 pp | 86,4% | 80,3% | 587 | 0 |
| 500.000 | +1,0% | 83,4% | 84,7% | 7,7 pp | 89,3% | 84,0% | 581 | 7 |
| 1.000.000 | +1,1% | 84,5% | 86,4% | 7,1 pp | 91,6% | 88,0% | 572 | 10 |
| **2.000.000** | **+1,1%** | **86,3%** | **86,9%** | **6,7 pp** | **93,0%** | **89,5%** | **558** | **10** |
| 3.000.000 | +1,1% | 86,8% | 87,2% | 6,7 pp | 93,5% | 89,7% | 549 | 9 |
| 5.000.000 | +1,1% | 86,7% | 87,3% | 7,9 pp | 94,6% | 90,9% | 536 | 8 |

**Criterio:** el menor λ a partir del cual el peor hospital y la brecha dejan de mejorar más allá del ruido de resolución. Es el indicador que el max-min busca mejorar; el costo no sirve para elegir entre las λ altas (punto 1).

1. **Sobre λ = 500.000 el costo no distingue entre λ.** La diferencia de costo semana a semana entre 500.000, 1.000.000, 2.000.000, 3.000.000 y 5.000.000 es de ±0,1%, con un margen (±2 errores estándar) de ±0,3% a ±0,5%, y menor que la tolerancia del 1% de Gurobi.
2. **El peor hospital y la brecha se estancan en 2.000.000.** El peor hospital pasa de 86,3% a 86,8% y 86,7% con 3.000.000 y 5.000.000, dentro del ruido. La brecha es mínima en 2.000.000 y 3.000.000 (6,7 pp) y sube con 5.000.000 (7,9 pp).
3. **Con λ mayores se corrige de más.** Desde 2.000.000, San José de Maipo pasa a ser el hospital mejor atendido de la red; con 5.000.000 llega a 94,6%, mientras San Juan de Dios, San Borja Arriarán, del Salvador y Ex Posta Central bajan a 87–89%. λ ya no levanta al peor hospital: solo traslada servicio hacia San José de Maipo.
4. **Iguala al caso base en San José de Maipo** (93,0% contra 93,2%; 10 semanas bajo 90% en los dos), con un peor hospital mejor (86,3% contra 69,9%) y 19% menos de costo.
5. **Es la comparación más confiable:** λ = 2.000.000 se corrió en el mismo equipo que λ = 0. Las de 3.000.000 y 5.000.000 vienen de otros equipos.

**Además baja los faltantes de la red** (598 a 558 por semana): el modelo lleva más inventario a los hospitales y rechaza menos oferta (370 a 331 unidades por semana). La equidad no solo redistribuye el servicio.

**Lo que paga el resto de la red:** con λ = 2.000.000, 10 hospitales quedan entre 1 y 2,4 puntos bajo su servicio con λ = 0. El que más baja es del Salvador (91,3% a 88,9%).

**Alternativa considerada: λ = 1.000.000.** Es donde San José de Maipo (91,6%) alcanza al mejor de los otros hospitales (Geriatría, 91,7%) sin pasarlo, pero deja el peor hospital en 84,5% y no cuesta menos que 2.000.000.

**Escala:** con λ = 2.000.000, una unidad más de faltante en San José de Maipo, cuando es el peor hospital del escenario, cuesta unas 11 veces π adicionales (sección "Cambio al modelo"). El peso es alto, pero solo actúa sobre el peor hospital de cada escenario.

**Alcance:** vale lo mismo que para los resultados: una trayectoria anual en un solo entorno y λ corridas en distintos equipos. Falta confirmar en el entorno de referencia que λ = 2.000.000 no sube el costo cuando no hay escasez; eso queda en el análisis de riesgos con el λ elegido (`PLAN_ENTREGA_FINAL.md`, paso 2).

## Archivos

| Archivo | Qué contiene |
|---|---|
| `peor_hospital.py` | El script. No modifica el código del proyecto: durante cada resolución envuelve `modelo_comun._agregar_inventario` para agregar $F_s$ y su penalización (cambiar `modelo_comun.py` alteraría las huellas SHA256 del manifiesto del análisis de riesgos). |
| `resultados/resumen.csv` | La tabla de arriba, con todos los decimales y columnas extra (desviación del fill rate entre hospitales, costo de faltantes y de transporte). |
| `resultados/hospitales.csv` | Servicio, semanas bajo 80/90/95%, rachas y semanas sin atención de cada hospital, para cada política. |
| `resultados/desfavorable/lambda_<λ>.csv` | Una fila por semana: KPIs, demanda y faltante por hospital, control de resolución y estado final por edad. |
| `corrida.log` | Log de la corrida (2026-11-12 y 13), sin las líneas de licencia de Gurobi. |
| `corrida_lambda_1000000.log` | Log de la corrida de λ = 1.000.000 (2026-11-13). |
| `fill_rate_minimo.py` | La alternativa de fill rate mínimo blando. Usa el mismo montaje y las funciones de `peor_hospital.py`. |
| `resultados/comparacion.csv`, `resultados/hospitales_comparacion.csv` | Caso base, las λ 0, 100.000, 500.000 y 2.000.000 y los dos μ en una sola tabla, y el detalle por hospital. |
| `resultados/desfavorable/fill_rate_80_mu_<μ>.csv` | Una fila por semana de cada corrida de fill rate mínimo. |
| `corrida_fill_rate.log` | Log de la corrida de fill rate mínimo (2026-11-13). |
| `corrida_lambda_50000.log` | Log de la corrida de λ = 50.000 (2026-11-13), sin las líneas de licencia de Gurobi. |
| `corrida_lambda_250000.log` | Log de la corrida de λ = 250.000 (2026-11-13), sin las líneas de licencia de Gurobi. |
| `corrida_lambda_3000000.log` | Log de la corrida de λ = 3.000.000 (2026-11-14), sin las líneas de licencia de Gurobi. |
| `corrida_lambda_5000000.log` | Log de la corrida de λ = 5.000.000 (2026-11-13 y 14, en tres tramos), sin las líneas de licencia de Gurobi. |

## Cómo reproducirla

Desde la raíz del repo, con el computador enchufado y la tapa abierta (~8 h en un Mac de 4 núcleos):

```bash
caffeinate -i python3 -m analisis_equidad.peor_hospital
```

Guarda cada semana apenas termina; si se corta, se vuelve a lanzar y sigue donde quedó. Otras opciones:

```bash
python3 -m analisis_equidad.peor_hospital --solo-resumen                    # rehace resumen.csv y hospitales.csv
python3 -m analisis_equidad.peor_hospital --lambdas 0 1000000 --entornos referencia
caffeinate -i python3 -m analisis_equidad.fill_rate_minimo                 # alternativa (~5 h)
python3 -m analisis_equidad.fill_rate_minimo --solo-resumen                 # rehace comparacion.csv
```
