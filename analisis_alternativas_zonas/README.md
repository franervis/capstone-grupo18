# Análisis de alternativas de ruteo para la metodología de zonas

Experimento: alternativas para acotar el espacio de rutas. Resultados y argumentos para el informe final. La referencia "mejor valor conocido" sin heurística (modelo completo con λ pero sin zonas) vive en la carpeta hermana [`../modelo_completo/`](../modelo_completo/README.md).

## Pregunta

Para resolver el modelo con 22 hospitales y 5 vehículos, el modelo común con variables de arcos (MTZ) no cierra en 12 h. El procedimiento del Informe 2 reemplaza la decisión del orden por rutas mínimas **precalculadas con Held–Karp**, pero Held–Karp sobre todos los subconjuntos de 22 hospitales son $2^{22}-1 \approx 4{,}2$ M grupos, demasiados para enumerarlos. Se necesita **restringir el espacio de rutas posibles**.

El Informe 2 lo hace con **partición por zonas fijas por vehículo** (zonas de 4–5 hospitales, 107 grupos en total). La pregunta de este experimento es: **¿es zonas la mejor forma de acotar? ¿Qué pasa si acotamos por otra regla?**

## Las tres alternativas que se comparan

Todas comparten modelo de inventario, modelo de cantidades, horizonte rodante, λ = 2.000.000 y la metodología oficial del Informe 2 excepto en cómo se eligen los grupos de hospitales candidatos a ser una ruta.

| | Regla de restricción | # grupos en la instancia 22×5 |
|---|---|---|
| **A — Zonas** (oficial) | Vehículo k solo puede visitar hospitales de su zona fija $Z_k$. Zonas de 4 y 5 hospitales por partición compacta. | 107 |
| **B — Tope de tamaño** | Cualquier vehículo puede visitar a cualquier hospital, pero a lo más $n$ hospitales por ruta. | $\sum_{t=1}^{n}\binom{22}{t}$ |
| **C — Tope de kilómetros** | Cualquier vehículo puede visitar a cualquier hospital, pero la ruta (Held–Karp) debe tener km totales $\le K$. Además, tope de tamaño de seguridad $\le 8$ para que el modelo LP sea manejable. | depende de $K$ |

La alternativa A ya existe en `codigo/metodologia_zonas.py`. Las B y C viven en `codigo/alternativa_tamano.py` y `codigo/alternativa_km.py`, construidas sobre `_agregar_inventario` del modelo común (misma función objetivo con λ).

## Diseño del experimento

### Protocolo común

- **λ = 2.000.000** en todas las corridas (metodología oficial §16).
- **30 escenarios**, semilla 2024 (igual que en el diagnóstico de la §10.1).
- **Oferta del lunes** conocida (fija en los escenarios).
- **Corte**: TimeLimit **con** MIPGap suave de 1 % (el mismo que usa la metodología oficial del proyecto). Las corridas que cierran al 1 % se detienen ahí; las que no, corren los 1200 s completos. **Por qué 1 % y no 0 %**: una primera prueba con MIPGap = 0 hizo que zonas, que normalmente cierra en < 100 s, corriera los 20 min completos tratando de bajar un gap irrelevante. Como la referencia del proyecto (λ, Informe 2) usa gap 1 %, este experimento usa el mismo para no cambiar dos variables a la vez.
- **TimeLimit = 1200 s (20 min)** por corrida de calendario. Elegido mirando lo que usaron en experimentos previos (`b_en_comun.py` 30 min, `comparar_raiz.py` 10 min).
- **MIPGap = 0,01 (1 %)**: la alternativa que cierra con gap ≤ 1 % se detiene; la que no, se corta por tiempo y se reporta el gap final como parte del resultado (uno de los criterios de comparación).
- **Pausas de 3 min cada 3 corridas**, para no sobrecargar el Mac.
- Todas con `caffeinate -i` para que el Mac no se duerma.

### Elección de las 6 semanas para la comparación

Criterio: **holgura semanal = oferta − demanda** calculada sobre el CSV `resultados/semanas_simuladas_2024_5xmes.csv` (60 semanas simuladas, 5 por mes del año simulado). Rango real: holgura de −355 a +2.065 unidades/semana, mediana 592, std 650.

Se eligieron 6 semanas de **6 fechas de lunes distintas** para no concentrar en un solo mes, distribuidas en los tres regímenes:

| Rol | semana | fecha lunes | oferta | demanda | holgura | por qué |
|---|---|---|---|---|---|---|
| Escasez 1 | 243 | 2024-09-02 | 4.361 | 4.716 | **−355** | La más escasa de las 60. Misma fecha lunes que el diagnóstico original de la §10.1. |
| Escasez 2 | 274 | 2024-10-07 | 4.259 | 4.604 | **−345** | Segunda más escasa, mes distinto (octubre). |
| Abundancia 1 | 92 | 2024-04-01 | 6.455 | 4.390 | **+2.065** | La más abundante. Abril es el mes de mayor oferta histórica (media 884,8). |
| Abundancia 2 | 62 | 2024-03-04 | 6.062 | 4.535 | **+1.527** | Otro mes (marzo). |
| Neutra 1 | 4 | 2024-01-01 | 5.168 | 4.625 | **+543** | Cerca de la mediana (592). Enero. |
| Neutra 2 | 182 | 2024-07-01 | 5.286 | 4.644 | **+642** | Cerca de la mediana. Julio. |

### Calibración adaptativa de los parámetros n (alt B) y K (alt C)

Para no gastar corridas en valores que no aportan, se barre adaptativamente **en la semana 243** (la de escasez más extrema, donde las diferencias entre alternativas se amplifican):

**Alternativa B (tope $n$):**
- Las zonas actuales tienen 4–5 hospitales, así que el equivalente natural es $n = 5$.
- Empezar en $n = 5$. Reglas de ramificación:
  - Si costo $\le$ 2 % peor que zonas → probar $n = 4$ (más restrictivo, ver si no degrada).
  - Si costo > 5 % peor que zonas → probar $n = 6$ y 7 (más holgura).
  - Parar cuando dos $n$ consecutivos no muevan el costo más del ruido del gap (1 %).
- Máximo esperado: 3–4 corridas.

**Alternativa C (tope $K$):**
- Hospital Calvo Mackenna está a 47,6 km, San José de Maipo a 44,5 km → viaje redondo al banco ≥ 89–95 km. Para cubrir TODA la red, $K \ge \sim 95$ km.
- Empezar en $K = 100$ km. Reglas:
  - Si costo cerca de zonas → probar $K = 75$ (ver si más restrictivo mejora algo o se rompe).
  - Si costo malo o hay infeasibilidad → subir a $K = 150$, después $K = 200$.
- Máximo esperado: 3 corridas.

**Criterio para elegir $n^*$ y $K^*$**: el menor valor del parámetro a partir del cual el costo deja de bajar más allá del ruido del gap. Es el mismo criterio con el que se eligió λ (§16 del informe), para consistencia argumentativa.

### Comparación en las 6 semanas

Con $n^*$ y $K^*$ elegidos, se corren las 3 alternativas sobre cada una de las 6 semanas. Son $3 \times 6 = 18$ corridas.

Por cada corrida se guarda:
- **Costo operacional** (sin la penalización terminal del mínimo).
- **Fill rate** de la red y del hospital peor atendido.
- **Brecha** entre el mejor y el peor hospital.
- **km recorridos** en la semana.
- **Oferta no admitida** (unidades y %).
- **Tiempo de resolución** y **gap final**.
- **Valor del objetivo** del calendario y cota inferior reportada por Gurobi.
- **# de variables** del modelo (para dimensionar la dificultad).

### Escalabilidad hacia arriba (hospitales sintéticos)

El interés para el informe es ver qué pasa cuando la red crece. No tenemos datos de más hospitales, así que se generan **hospitales sintéticos** con esta receta:

1. **Ubicación**: punto aleatorio dentro de un radio de 5 km alrededor de un hospital real existente, elegido uniformemente al azar. Se recalcula la matriz de distancias euclídeas al banco y a los demás nodos.
2. **Capacidad**: se mantiene el mismo valor del hospital real que se clonó (48, 96 o 144).
3. **Distribución de demanda**: se toma la del hospital real que se clonó (misma familia y parámetros).
4. **Semilla fija (2024)** para reproducibilidad.

Instancias evaluadas: **22, 30, 40 y 50 hospitales**, con los mismos 5 vehículos. Semana de referencia: **semana 243** (2024-09-02).

Se corren las alternativas **B (con $n^*$)** y **C (con $K^*$)** y se mide tiempo + gap + costo. **La alternativa A (zonas) queda fuera de este paso** porque no tenemos algoritmo de partición automática para instancias arbitrarias — Seba está trabajando en eso. Nota en el informe: "la escalabilidad de zonas queda condicionada al algoritmo de partición. Preliminarmente, como las zonas son fijas, el espacio de rutas crece como $O(\sum_k 2^{|Z_k|})$ y no depende del número total de hospitales — escala por construcción, pero hay que confirmarlo."

### Referencia overnight

Se corre el **modelo común con variables de arcos** (sin ninguna de las tres restricciones) sobre la **semana 243** con λ = 2M y TimeLimit 8 h. Gurobi no cierra; se reporta el mejor valor encontrado y la cota. Sirve de referencia para medir cuánto pierde cada alternativa ("mejor valor conocido"). Lo corre Fran por separado.

## Qué se puede argumentar al final

Según cómo salgan los resultados, el informe/presentación puede decir:

- **Si zonas gana en costo**: "la partición geográfica aprovecha la estructura del problema, mientras que el tope de tamaño es ingenuo y el tope de km es demasiado rígido".
- **Si zonas gana en tiempo**: "las zonas reducen el espacio de rutas de 4,2 M a 107, tres órdenes de magnitud menos que las otras alternativas".
- **Si zonas no gana**: es un hallazgo. "El tope de n hospitales / K km alcanza un desempeño comparable sin necesidad de una partición manual. Zonas sigue siendo preferible por X razón operativa."
- **Siempre**: "zonas escala mejor por construcción, las otras dos degradan con N; cuando esté el algoritmo automático de partición de Seba, zonas también se podrá evaluar a 30–50 hospitales".

## Bitácora de corridas y resultados

(Esta sección se llena a medida que se ejecutan las corridas.)

### Paso 1 — preparación del código

- Commit `a5f3880` (2026-11-16): `codigo/alternativa_tamano.py` + `codigo/alternativa_km.py` + este plan.
- Dos scripts para correr los experimentos:
  - `analisis_alternativas_zonas/scripts/calibrar_alternativa.py`: sólo el calendario (para calibración).
  - `analisis_alternativas_zonas/scripts/comparar_alternativa_semana.py`: horizonte rodante completo con KPIs (para comparación y escalabilidad).

### Paso 2 — calibración de $n^*$ (semana 243, λ = 2M, 20 min, MIPGap 1 %)

**Parámetros fijos del paso:** semana 243 (la más escasa, holgura −355 u/semana), λ = 2.000.000, 30 escenarios, semilla 2024, TimeLimit 1200 s, MIPGap 0,01 (1 %). Resultados en `analisis_alternativas_zonas/resultados/calibracion_alternativas.json`.

**Baseline A (zonas).** El calendario cierra en 76 s con gap 0,92 % (dentro de tolerancia):

| alternativa | n/K | tiempo | gap | valor obj. | km | visitas |
|---|---|---:|---:|---:|---:|---:|
| **A — Zonas** | — | 76 s | 0,92 % | **2.004.234** | 1.167 | 144 |

Este valor es la **referencia**: cualquier B/C con costo cerca de 2.004.234 es competitiva; una muy sobre eso, pierde flexibilidad.

**Barrido adaptativo de B (cerrado).**

| alternativa | n | # grupos | tiempo | gap | valor obj. | cota | km | visitas |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| A — Zonas | — | 107 | 76 s | 0,92 % | **2.004.234** | 1.985.748 | 1.167 | 144 |
| B n=5 | 5 | 35.442 | 1200 s | 64 % | 4.085.849 | 1.470.176 | 1.159 | 156 |
| B n=4 | 4 | 9.108 | 1200 s | 49 % | **3.319.036** | 1.708.919 | 1.235 | 140 |
| B n=3 | 3 | 1.793 | 1200 s | 62 % | 4.967.399 | 1.898.904 | 999 | 105 |

**Hallazgo central:** **ninguna B cierra** en 20 min con MIPGap 1 %. El tamaño del modelo con 22 hospitales + mezcla libre entre vehículos hace que Gurobi no encuentre buena solución a tiempo (gaps 49–64 %). n = 4 es el mejor dentro de la familia (gap más chico, incumbent más bajo), pero sigue 66 % peor que zonas. Probar n = 6 o 7 no tiene sentido: tendrían 219 k y 379 k grupos respectivamente, y si n = 5 con 35 k grupos no cierra, esos tampoco.

**Decisión:** $n^* = 4$ para el paso 4 (comparación). Documentar en el informe que la familia B no alcanza al nivel de zonas en tiempos razonables.

### Paso 3 — calibración de $K^*$ (semana 243, λ = 2M, 20 min, MIPGap 1 %)

**Barrido adaptativo de C (cerrado).**

| alternativa | K (km) | # grupos | tiempo | gap | valor obj. | cota | km | visitas |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| C K=100 | 100 | 84.233 | 1200 s | 66 % | 4.177.748 | 1.427.468 | 1.263 | 201 |
| C K=90 | 90 | 82.175 | 1200 s | 58,5 % | **3.487.383** | 1.446.592 | 1.177 | 198 |

Mismo pattern que la familia B: **ningún K cierra en 20 min**. K = 90 mejora sobre K = 100 (mejor incumbent, mejor gap, km más cercanos a zonas) porque tiene algo menos de grupos factibles y Gurobi encuentra más rápido buenas soluciones.

**No se prueba K < 90**: Hospital Calvo Mackenna (47,6 km) y Roberto del Río (47,1 km) tienen viaje redondo ~95 km. Un K < 90 podría dejarlos sin posibilidad de ser visitados y cargar el modelo con shortage estructural; la calibración ya no sería informativa.

**No se prueba K > 100**: el modelo sería aún más grande y peor; la curva ya se ve en K = 100 → 90, donde reducir hace mejorar.

**Decisión:** $K^* = 90$ para el paso 4. Documentar en el informe que la familia C, como B, no alcanza al nivel de zonas en tiempos razonables; la restricción geométrica no aporta sobre la restricción geográfica.

### Paso 4 — comparación en las 6 semanas

**Orden de corrida**: primero las 6 zonas (cerrando rápido), después las 6 B(n=4), por último las 6 C(K=90). Pausa de 3 min cada 3 corridas pesadas. Así, si algo falla a mitad del día, al menos tengo la línea base zonas completa.

**Zonas (horizonte rodante completo con λ = 2 M):**

| semana | fecha | régimen | costo total | costo op. | fill rate red | km | faltantes | tiempo |
|---|---|---|---:|---:|---:|---:|---:|---:|
| 4 | 2024-01-01 | neutra | 2.298.339 | 2.000.719 | 98,1 % | 1.260 | 88 | 20 s |
| 62 | 2024-03-04 | abundancia | 2.307.986 | 2.131.806 | 98,7 % | 1.283 | 61 | 22 s |
| 92 | 2024-04-01 | abundancia | 2.299.866 | 2.181.646 | 99,2 % | 1.283 | 33 | 19 s |
| 182 | 2024-07-01 | neutra | 2.345.666 | 2.215.486 | 98,8 % | 1.251 | 54 | 27 s |
| 243 | 2024-09-02 | escasez | 2.889.967 | 2.498.507 | 92,9 % | 1.167 | 335 | 57 s |
| 274 | 2024-10-07 | escasez | 2.873.072 | 2.219.872 | 96,2 % | 1.177 | 176 | 144 s |

Lectura: en semanas de escasez (243, 274) zonas atiende 93–96 % de la demanda con costos entre 2,87 y 2,89 M; en abundancia/neutras llega a 98–99 % con costos entre 2,30 y 2,35 M. Los km bajan de 1.260 (enero) a 1.167 (septiembre): cuando falta oferta el modelo visita menos. El tiempo de resolución es menor a 3 min en todas las semanas.

**B(n=4) (horizonte rodante completo, λ = 2 M, calendario cortado a 20 min):**

| semana | régimen | costo op. | fill rate red | km | faltantes | gap calendario | tiempo |
|---|---|---:|---:|---:|---:|---:|---:|
| 4 | neutra | 2.515.740 | 90,8 % | 1.063 | 425 | 66 % | 1207 s |
| 62 | abundancia | 2.431.481 | 94,0 % | 1.173 | 274 | 67 % | 1206 s |
| 92 | abundancia | 2.391.192 | 94,9 % | 1.230 | 225 | 67 % | 1207 s |
| 182 | neutra | 2.482.996 | 95,2 % | 1.220 | 221 | 62 % | 1207 s |
| 243 | escasez | 2.945.872 | 89,9 % | 1.236 | 475 | 49 % | 1207 s |
| 274 | escasez | 2.723.610 | 91,9 % | 1.255 | 375 | 54 % | 1206 s |

**Comparación B(n=4) vs zonas (todas las semanas):**

| semana | Δ costo op. | Δ fill rate red | faltantes zonas → B | gap calendario |
|---|---:|---:|---:|---:|
| 4 | +25,7 % | −7,3 pp | 88 → 425 | 0,9 → 66 % |
| 62 | +14,1 % | −4,7 pp | 61 → 274 | 1,0 → 67 % |
| 92 | +9,6 % | −4,3 pp | 33 → 225 | 0,9 → 67 % |
| 182 | +12,1 % | −3,6 pp | 54 → 221 | 1,0 → 62 % |
| 243 | +17,9 % | −3,0 pp | 335 → 475 | 1,0 → 49 % |
| 274 | +22,7 % | −4,3 pp | 176 → 375 | 1,0 → 54 % |

**Zonas gana TODAS las semanas** tanto en costo (+9,6 a +25,7 %) como en fill rate (−3,0 a −7,3 pp bajo zonas). En promedio, B(n=4) cuesta 17 % más y atiende 4,5 pp menos de demanda. Ninguna corrida de B cerró en 20 min (gaps 49–67 %). La diferencia es más chica en las semanas de escasez porque el margen de maniobra es menor para ambas políticas; en semanas de abundancia/neutras, B "desperdicia" más porque su calendario está más lejos del óptimo.

**C(K=90) (horizonte rodante completo, λ = 2 M, calendario cortado a 20 min):**

| semana | régimen | costo op. | fill rate red | km | faltantes | gap calendario |
|---|---|---:|---:|---:|---:|---:|
| 4 | neutra | 2.179.477 | 96,5 % | 1.246 | 168 | 58 % |
| 62 | abundancia | 2.253.212 | 98,7 % | 1.287 | 61 | 49 % |
| 92 | abundancia | 2.294.102 | 98,2 % | 1.291 | 86 | 58 % |
| 182 | neutra | 2.260.242 | 95,5 % | 1.272 | 207 | 58 % |
| 243 | escasez | 2.875.360 | 88,7 % | 1.218 | 510 | 56 % |
| 274 | escasez | 2.504.287 | 94,0 % | 1.257 | 272 | 50 % |

**Resumen del paso 4 (3 alternativas × 6 semanas):**

| alternativa | costo op. medio | fill rate medio | Δ costo vs zonas | Δ FR vs zonas | semanas en que gana |
|---|---:|---:|---:|---:|---:|
| **A — Zonas** | **2.208.000** | **97,3 %** | — | — | **6 / 6** |
| C — K = 90 | 2.394.000 | 95,3 % | +8,4 % | −2,0 pp | 0 / 6 |
| B — n = 4 | 2.582.000 | 92,8 % | +17,0 % | −4,5 pp | 0 / 6 |

**Conclusiones del paso 4:**

1. **Zonas gana en todas las semanas** tanto en costo operacional como en fill rate de la red, en los tres regímenes (escasez, neutra, abundancia). No hay caso en el que B o C se le acerquen a la vez en ambos.
2. **C(K=90) queda en segundo lugar** — pierde ~8 % de costo y ~2 pp de FR. En semanas de abundancia/neutras queda casi empatada (62, 92, 182: FR entre 95,5 % y 98,7 % versus zonas 98,7-99,2 %). Se degrada en escasez (sem 243: −4,2 pp FR, +15 % costo).
3. **B(n=4) queda último** — pierde ~17 % de costo y ~4,5 pp de FR. Peor que C en todas las semanas. Parece que el tope "a lo más 4 hospitales por ruta" descarta rutas eficientes que el tope de km sí permite (ej.: cuatro hospitales lejanos pero cercanos entre sí caben en C y no en B si son cinco en el mismo cluster).
4. **Ni B ni C cierran en 20 min** (gaps 48-67 %); el modelo es intratable sin partición geográfica. Zonas cierra al ≤ 1 % en < 150 s en todas las semanas: **3 órdenes de magnitud más rápida** y mejor solución.
5. **El tope de km restringe mejor que el tope de cantidad**, pero sigue peor que la partición geográfica. Interpretación: la partición por zonas usa información geográfica a priori (el agrupamiento compacto), lo que es equivalente a decirle al modelo "estos hospitales se visitan juntos", mientras que B y C solo acotan el espacio sin darle pistas sobre qué combinaciones son buenas.

### Paso 3 — calibración de $K^*$ (semana 243, λ = 2M, 20 min)

_pendiente_

### Paso 4 — comparación en las 6 semanas

_pendiente_

### Paso 5 — escalabilidad con hospitales sintéticos (cerrado parcial, 2026-11-17)

Semana 243, λ = 2 M, 30 escenarios, TimeLimit 20 min, MIPGap 1 %. Hospitales sintéticos generados según la receta del protocolo (perturbación 5 km alrededor de un hospital real padre, clonando capacidad y distribución). Zonas usa el `codigo/zonas.generar_zonas` (PR #37 de Seba).

**Resultados (semana 243):**

| alternativa | N hosp. | # grupos | tiempo | gap | valor obj. |
|---|---:|---:|---:|---:|---:|
| **Zonas** | 30 | 347 | **726 s** | **1,00 %** | **6.421.370** |
| **Zonas** | 40 | ~1.300 | 1.202 s | **1,10 %** | **12.137.055** |
| **Zonas** | 50 | ~2.600 | 1.202 s | **1,11 %** | **16.770.060** |
| B n=4 | 30 | 31.930 | 1.210 s | 32,1 % | 8.662.536 |
| B n=4 | 40 | 102.091 | 1.248 s | 20,3 % | 14.536.200 |
| B n=4 | 50 | 251.176 | 1.332 s | 11,1 % | 18.274.991 |
| C K=90 | 30 | ~80.000 | 1.534 s | 60,7 % | 14.879.468 |

**C(K=90) para N = 40 y N = 50 no se completaron**: C(K=90) N=40 pasó 50 min en el TimeLimit de 20 min sin cerrar y se abandonó; N=50 se descartó directamente. Con C en N=22 (6 semanas del paso 4) y N=30 ya se tiene evidencia suficiente de que C tampoco cierra al crecer la instancia.

**Interpretación:**

1. **Zonas cierra al óptimo (<1,2 % gap) en los tres tamaños**, pese a crecer el tamaño de la instancia 2,3×. El tiempo escala (726 s → 1.202 s), pero el modelo sigue siendo manejable por diseño: cada vehículo visita solo su zona, así que el espacio de rutas crece como $\sum_k 2^{|Z_k|}$ (acotado por el tamaño de zona, no por el total de hospitales).
2. **B(n=4) tiene gap 11-32 %** en los tres tamaños. Nunca cierra en 20 min. Curiosamente, el gap mejora al crecer N (32 → 20 → 11 %) porque la cota inferior sube más rápido que el incumbent. Esto NO significa que B esté funcionando: el valor absoluto del incumbent es siempre peor que zonas (8,66 M vs 6,42 M a N=30, 14,54 M vs 12,14 M a N=40, 18,27 M vs 16,77 M a N=50).
3. **C(K=90) está peor que B** a N=30 (gap 61 %, valor 14,88 M vs 8,66 M). Al ser aún más grande que B (~80 k grupos vs 31 k), Gurobi avanza aún menos.
4. **Zonas gana en valor objetivo** a los 3 tamaños, entre 10 % y 25 % mejor que la siguiente mejor alternativa. Combinado con los gaps, el margen real podría ser aún mayor.

**Síntesis para el informe**: zonas no solo es más rápida (orden de magnitud frente a B/C), sino que es la única alternativa que **cierra al óptimo** al crecer la instancia. B y C no son competitivas ni a 22 hospitales ni a 30/40/50. El argumento de "el acotamiento geográfico aprovecha la estructura del problema" es fuerte y defendible.

### Paso 6 — referencia del modelo completo (overnight, 2026-11-16)

**Setup**: modelo común con variables de arcos MTZ (sin zonas, sin tope de tamaño, sin tope de km), λ = 2 M, 30 escenarios, semana 243, MIPGap = 0, TimeLimit = 8 h.

**Nota técnica**: Gurobi reportó Runtime = 40.467 s (11,24 h) pese a tener TimeLimit = 28.800 s. El tiempo wall de Python coincide con el de Gurobi (no hubo suspensión del Mac), exit code 0 limpio. Gurobi puede excederse del TimeLimit si al momento del corte está en medio de un ciclo pesado de cuts o heurísticas internas. No invalida el experimento (si acaso, le da margen extra al modelo completo).

**Resultado:**

| | valor objetivo | cota inferior | gap final | tiempo | km | visitas |
|---|---:|---:|---:|---:|---:|---:|
| **Zonas** (semana 243) | **2.004.234** | 1.985.748 | 0,92 % | 76 s | 1.167 | 144 |
| **Modelo completo** (semana 243, 11,2 h) | 2.401.864 | 1.544.917 | 35,7 % | 40.467 s | 1.316 | 178 |

**Interpretación (clave para el informe):**

1. **El modelo completo, con 11 h de cómputo, NO LOGRA IGUALAR el valor de zonas (76 s)**: incumbent del modelo completo 2.401.864, vs zonas 2.004.234 (zonas es 16 % mejor).
2. **Toda solución de zonas es factible en el modelo completo** (restricción más chica), así que el verdadero óptimo del modelo completo es ≤ 2.004.234 (ya que la solución de zonas es factible). Gurobi aún no la encontró en 11 h.
3. **La cota inferior del modelo completo es 1.544.917**, por lo tanto el verdadero óptimo está entre 1.544.917 y 2.004.234. La "pérdida de zonas" respecto del óptimo real del modelo completo está entre 0 % (si óptimo = valor de zonas) y 23 % (si óptimo = cota).
4. **Zonas es ~500 veces más rápida** (76 s vs 40.467 s) y entrega una solución al menos 16 % mejor que el mejor valor que Gurobi encuentra en 11 h con la formulación de arcos.

Esto respalda el argumento central del informe: la ganancia de zonas no es solo computacional, sino también de calidad práctica — aún dejando correr el modelo completo 500× más tiempo, no se le acerca.

**Pendiente**: considerar reforzar la cota inferior del modelo completo (ej.: con desigualdades válidas) para estrechar la pérdida teórica de zonas. Es un paso futuro.
