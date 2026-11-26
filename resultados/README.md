# Resultados

Corridas a escala completa, guardadas para comparar heurísticas. Cada archivo `.json` es el resumen de `simulacion.simular_semana`. Contiene:

- costos por componente y costo total real;
- km, faltantes y vencidas;
- las rutas;
- la información de Gurobi del calendario y de cada día del modelo de cantidades.

## Conjunto de semanas simuladas para comparar heurísticas

**El conjunto que se usa es `semanas_simuladas_2024_5xmes.csv`: 5 semanas por cada mes del año, 60 en total.** Todas las heurísticas deben correr sobre este archivo. Se carga con `simulacion.cargar_semanas` y se corre con `simulacion.simular_semanas` (ejemplo en `METODOLOGIA.md` §13).

- Son las primeras 5 semanas de cada mes de `semanas_simuladas_2024.csv`, que tiene 30 por mes (360 en total, semilla 2024). El archivo grande queda por si después se quieren más semanas por mes.
- Hay una fila por semana y día, con la oferta y la demanda de cada hospital.
- Las semanas mantienen su número del archivo grande: enero es 0–4, febrero 30–34, …, diciembre 330–334. Todas parten el primer lunes del mes.

Oferta y demanda diaria promedio por mes en el archivo grande (30 semanas por mes):

| Mes | Oferta | Demanda | Días con oferta < demanda |
|---|---:|---:|---:|
| Enero | 780.8 | 652.0 | 10.0% |
| Febrero | 836.5 | 652.5 | 2.4% |
| Marzo | 860.3 | 646.8 | 0.5% |
| Abril | 888.3 | 648.2 | 0.5% |
| Mayo | 811.5 | 649.9 | 4.8% |
| Junio | 789.9 | 650.4 | 9.0% |
| Julio | 713.0 | 652.6 | 28.1% |
| Agosto | 665.7 | 651.0 | 41.9% |
| Septiembre | 642.9 | 651.3 | 51.0% |
| Octubre | 641.2 | 654.6 | 57.1% |
| Noviembre | 668.1 | 652.2 | 42.9% |
| Diciembre | 700.4 | 654.5 | 30.0% |

En promedio, el déficit se da en el ~23% de los días, prácticamente igual al 22,8% histórico del Informe 1.

## Año simulado encadenado: conjunto con que se comparan las políticas (desde 2026-10-07)

**Decisión del grupo (2026-10-07):** las políticas se comparan en **52 semanas simuladas consecutivas de 2024** (lunes 1 de enero a domingo 29 de diciembre), **encadenadas**: cada lunes parte con el inventario real que dejó el domingo anterior, con sus edades. Solo la primera semana parte con el 10% de cada capacidad. Las corridas anteriores (60 semanas independientes y 52 semanas históricas de 2024) se conservan como registro.

**Por qué:** con semanas independientes, cada lunes aparece un inventario nuevo del 10% en el banco y en cada hospital. Eso no pasa en la realidad y, en los meses de poca oferta, maquilla la escasez: San José de Maipo, por ejemplo, tiene 53–57% de fill rate en septiembre–noviembre con semanas independientes y 35–49% con semanas encadenadas. Además, encadenar permite ver si vencen unidades que sobran de una semana a otra.

**Las semanas** están en `semanas_simuladas_consecutivas_2024.csv`, con el mismo formato que los otros conjuntos (una fila por semana y día). Se sortearon una sola vez con `simulacion.generar_semanas_reales` y la semilla 2024: la oferta de cada día sale de la Normal del mes de su lunes y la demanda, de la distribución de cada hospital (Tabla A.3), ajustadas con 2022–2024 (`horizonte_rodante.preparar_insumos`). **No son las semanas históricas de 2024**, que usa `correr_encadenado`. Los meses tienen 4 o 5 semanas.

**Cómo correr una política** (guarda cada semana y, si se corta, al volver a correr el mismo comando sigue desde la siguiente):

```bash
python -m codigo.correr_anio_simulado caso_base   # caso base oficial (agnóstico), segundos
python -m codigo.correr_anio_simulado a           # heurística A, ~20 min
python -m codigo.correr_anio_simulado b           # heurística B (zonas compactas), ~5 h
```

Usa la función oficial `simulacion.simular_semanas_encadenadas`, 30 escenarios del modelo (1 en el caso base) y semilla 2024. Cada política deja cuatro archivos: `<política>_anio_simulado_2024.csv` (una fila por semana, con la oferta no admitida y el inventario final por edad), `<política>_anio_simulado_dias_2024.csv` (una fila por día, con el inventario al cierre por edad), `<política>_kpis_resumen_anio_simulado_2024.csv` (KPIs por mes y para el año, con intervalo del 95%) y `<política>_kpis_hospitales_anio_simulado_2024.csv`.

### Heurística B (zonas compactas) y caso base oficial en el año simulado

- **B:** corrida por Sebastián el 2026-10-06/07, en Gurobi 13.0.3, ~6 min por semana. Todos los modelos diarios llegaron al óptimo (`cantidades_optimas = True` en las 52 semanas), y el calendario también salvo en una semana (ver la nota abajo). La corrida se hizo con una versión previa del script; se verificó que `correr_anio_simulado` reproduce exactamente su primera semana (las 84 columnas de la semana y los 7 días).
- **Caso base oficial** (`caso_base_agnostico.politica()`, β = 28,1%): corrido el 2026-10-07 con `correr_anio_simulado caso_base`, en segundos.

**KPIs del año** (promedio por semana, las 52 semanas con igual peso; entre corchetes, IC 95%):

| KPI | Heurística B | Caso base oficial |
|---|---|---|
| Costo operacional | **2.090.778** [2.062.031; 2.119.526] | 2.751.906 [2.699.610; 2.804.202] |
| Costo total (con penalización terminal) | **2.292.709** | 3.105.451 |
| Fill rate de la red | **96,3%** [95,9%; 96,7%] | 91,9% [91,5%; 92,3%] |
| Unidades faltantes por semana | **170** [153; 187] | 370 [349; 391] |
| Unidades vencidas en el año | 0 | 0 |
| Oferta no admitida en el año | 48.197 de 276.450 (17,4%) | 58.689 (21,2%) |
| Déficit terminal (unidades) | 88 | 154 |
| km por semana | 1.183 | 1.498 |
| Visitas por semana | 146 | 154 |
| Utilización de la flota | 88% | 84% |
| Participación transporte / holding / shortage | 37% / 45% / 19% | 35% / 34% / 31% |

**Comparación semana a semana** (B menos caso base, IC 95% de la diferencia pareada): costo operacional −661.128 [−711.145; −611.110], costo total −812.742 [−867.147; −758.337] y faltantes −200 [−218; −182] por semana. **La B es más barata y tiene menos faltantes en las 52 semanas.**

**Equidad:**
- **B:** el peor fill rate del año es el de **San José de Maipo, 75,5%** (1.007 faltantes de 4.108). Le siguen Instituto Traumatológico (92,3%), Calvo Mackenna (92,7%) y Sótero del Río (94,6%). El mejor, 98,5%.
- **Caso base:** el peor es Calvo Mackenna (76,9%), seguido de Exequiel González Cortés (82,9%) y Roberto del Río (83,1%). San José de Maipo queda en 98,4%.

**Por mes** (fill rate de la red y de San José de Maipo; oferta no admitida como % de la oferta):

| Mes | Semanas | Red B | Red caso base | San José de Maipo B | San José de Maipo caso base | No admitida B | No admitida caso base |
|---|---:|---:|---:|---:|---:|---:|---:|
| Enero | 5 | 96,6% | 91,1% | 93,2% | 97,7% | 18,5% | 23,5% |
| Febrero | 4 | 97,4% | 92,2% | 89,7% | 97,6% | 29,8% | 33,8% |
| Marzo | 4 | 96,7% | 92,5% | 88,2% | 98,8% | 27,9% | 31,1% |
| Abril | 5 | 96,5% | 91,1% | 89,9% | 98,2% | 28,5% | 32,3% |
| Mayo | 4 | 96,6% | 91,8% | 88,8% | 98,4% | 22,9% | 26,8% |
| Junio | 4 | 96,8% | 91,7% | 95,8% | 99,3% | 23,3% | 27,4% |
| Julio | 5 | 96,1% | 92,0% | 82,5% | 98,5% | 13,0% | 16,6% |
| Agosto | 4 | 97,1% | 93,5% | 64,3% | 100,0% | 9,2% | 12,2% |
| Septiembre | 5 | 94,8% | 92,6% | **35,3%** | 98,0% | 3,9% | 6,2% |
| Octubre | 4 | 94,6% | 90,6% | **39,6%** | 96,9% | 2,1% | 5,8% |
| Noviembre | 4 | 95,2% | 91,2% | **48,9%** | 98,7% | 6,5% | 11,2% |
| Diciembre | 4 | 97,1% | 92,5% | 92,6% | 99,0% | 10,0% | 13,9% |

**Lectura:**
- **No vence ninguna unidad en el año, ni con la B ni con el caso base, aun con las semanas encadenadas.** El inventario rota en menos de un día: la B admite casi exactamente lo que despacha cada día y guarda solo el mínimo terminal. Algunas unidades llegan a edad 4 (como máximo 6 unidades, en 10 de los 364 días), pero se consumen antes de vencer. La pérdida aparece como **oferta no admitida** (17–21% de la oferta del año), que hoy no tiene costo (ver `METODOLOGIA.md` §15.9).
- **La B le gana al caso base en costo y en servicio de la red**, en todas las semanas.
- **Pero la B concentra el déficit en San José de Maipo en los meses de poca oferta:** de septiembre a noviembre queda entre 35% y 49%, con semanas casi sin atención (0% la del 2 de septiembre). El caso base, que visita todos los hospitales todos los días por regla, lo mantiene sobre 96% todo el año. Es el problema de equidad de `PENDIENTES.md`, y con semanas encadenadas es más grave de lo que mostraban las semanas independientes.

> ⚠️ **Semana del 15 de enero (semana 2) de la B:** se resolvió mientras el computador estaba suspendido, así que el calendario se cortó por tiempo (6 h de reloj, con un trabajo de Gurobi de solo ~1% de ese tiempo). Quedó con un gap de **1,02%**, prácticamente igual al umbral del 1% con que se detienen las demás semanas (la peor quedó en 0,9994%), y sus modelos diarios sí llegaron al óptimo. Su calidad es equivalente a la de las demás, así que no se repitió el año.

### Heurística A en el año simulado y comparación de las tres políticas

- **A:** corrida por José Ignacio el 2026-10-07 con `correr_anio_simulado a`, en Gurobi 12.0.3 (licencia académica), 18 s por semana (entre 17 y 22 s), unos 15 minutos en total. **Control:** el calendario y todos los modelos diarios llegaron al óptimo en las 52 semanas (`calendario_optimo` y `cantidades_optimas` = True).
- La comparación se arma con `python -m codigo.comparacion_anio_simulado` (segundos, sin correr modelos), que verifica que las tres políticas vivieron las mismas 52 semanas con la misma demanda y guarda `comparacion_anio_simulado_kpis.csv`, `..._pareada.csv`, `..._hospitales.csv` y `..._meses.csv`.

**KPIs del año** (promedio por semana, las 52 semanas con igual peso; entre corchetes, IC 95%):

| KPI | Caso base oficial | Heurística A | Heurística B |
|---|---|---|---|
| Costo operacional | 2.751.906 [2.699.610; 2.804.202] | 4.493.344 [4.467.016; 4.519.672] | **2.090.778** [2.062.031; 2.119.526] |
| Costo total (con penalización terminal) | 3.105.451 | 4.696.770 | **2.292.709** |
| · Transporte | 966.075 | 3.274.052 | **762.759** |
| · Holding del banco | 350.758 | 80.446 | **76.292** |
| · Holding de los hospitales | **584.251** | 799.994 | 861.390 |
| · Shortage | 850.823 | **338.852** | 390.337 |
| · Wastage | 0 | 0 | 0 |
| · Penalización terminal | 353.545 | 203.426 | **201.931** |
| Fill rate de la red | 91,9% [91,5%; 92,3%] | **96,8%** [96,5%; 97,1%] | 96,3% [95,9%; 96,7%] |
| Unidades faltantes por semana | 370 | **147** | 170 |
| Unidades vencidas en el año | 0 | 0 | 0 |
| Oferta no admitida en el año | 58.689 (21,2%) | **47.023 (17,0%)** | 48.197 (17,4%) |
| Déficit terminal (unidades) | 154 | 88 | **88** |
| km por semana | 1.498 | 5.076 | **1.183** |
| Visitas por semana | 154 | 770 | **146** |
| Utilización de la flota | 84% | **88%** | 88% |
| Participación transporte / holding / shortage | 35% / 34% / 31% | 73% / 20% / 8% | 37% / 45% / 19% |
| Peor hospital | Calvo Mackenna (76,9%) | **Traumatológico (92,4%)** | San José de Maipo (75,5%) |
| Brecha entre hospitales | 23,1 pts | **5,9 pts** | 23,0 pts |
| Tiempo por semana | 0,1 s | 18 s | ~6–13 min |

**Comparación semana a semana** (diferencia pareada [IC 95%]; entre paréntesis, semanas en que gana la primera política):

| | A − caso base | B − caso base | B − A |
|---|---|---|---|
| Costo operacional | +1.741.438 [+1.694.114; +1.788.763] (0/52) | **−661.128** [−711.145; −611.110] (**52/52**) | **−2.402.566** [−2.416.496; −2.388.636] (**52/52**) |
| · Transporte | +2.307.978 (0/52) | −203.315 (52/52) | −2.511.293 (52/52) |
| · Holding de los hospitales | +215.743 (2/52) | +277.139 (0/52) | +61.396 (3/52) |
| · Shortage | −511.971 (52/52) | −460.487 (52/52) | +51.485 (9/52) |
| Fill rate de la red | **+4,9 pts** [+4,5; +5,2] (52/52) | **+4,4 pts** [+4,0; +4,8] (52/52) | −0,5 pts [−0,6; −0,3] (9/52) |
| Unidades faltantes por semana | −223 (52/52) | −200 (52/52) | +22 (9/52) |

**Fill rate por hospital** (de menor a mayor en el caso base):

| Hospital | Caso base | A | B |
|---|---:|---:|---:|
| Calvo Mackenna | 76,9% | 92,9% | 92,7% |
| Exequiel González Cortés | 82,9% | 97,1% | 96,8% |
| Roberto del Río | 83,1% | 96,9% | 97,1% |
| Sótero del Río | 87,4% | 94,9% | 94,6% |
| Traumatológico | 87,6% | 92,4% | 92,3% |
| San Juan de Dios | 89,4% | 96,5% | 96,7% |
| Padre Hurtado | 91,9% | 97,6% | 97,5% |
| Psiquiátrico | 92,1% | 97,6% | 97,7% |
| San Borja Arriarán | 93,8% | 97,1% | 97,2% |
| San José | 95,6% | 97,6% | 97,6% |
| Neurocirugía | 96,6% | 97,6% | 97,8% |
| Del Salvador | 97,5% | 98,0% | 98,2% |
| Ex Posta Central | 97,7% | 97,6% | 97,7% |
| Parroquial San Bernardo | 97,7% | 97,9% | 96,2% |
| **San José de Maipo** | 98,4% | 97,6% | **75,5%** |
| Félix Bulnes | 98,5% | 96,9% | 97,1% |
| El Pino | 99,2% | 97,9% | 97,4% |
| Barros Luco | 99,3% | 97,7% | 97,5% |
| Lucio Córdova | 99,8% | 97,6% | 97,5% |
| Luis Tisné | 100,0% | 98,3% | 97,3% |
| Geriatría | 100,0% | 98,0% | 98,5% |
| Nacional del Cáncer | 100,0% | 98,0% | 98,2% |

**Por mes** (fill rate de la red y de San José de Maipo con la A; oferta no admitida de la A como % de la oferta; costo operacional de las tres):

| Mes | Semanas | Red A | San José de Maipo A | No admitida A | Costo caso base | Costo A | Costo B |
|---|---:|---:|---:|---:|---:|---:|---:|
| Enero | 5 | 96,7% | 97,7% | 18,5% | 2,89 M | 4,54 M | 2,11 M |
| Febrero | 4 | 97,5% | 96,7% | 29,6% | 2,78 M | 4,49 M | 2,05 M |
| Marzo | 4 | 97,1% | 97,9% | 27,7% | 2,70 M | 4,47 M | 2,06 M |
| Abril | 5 | 96,8% | 97,5% | 28,2% | 2,86 M | 4,45 M | 2,02 M |
| Mayo | 4 | 96,9% | 97,5% | 22,7% | 2,79 M | 4,49 M | 2,07 M |
| Junio | 4 | 96,9% | 99,0% | 23,2% | 2,81 M | 4,55 M | 2,11 M |
| Julio | 5 | 96,9% | 98,2% | 12,3% | 2,72 M | 4,49 M | 2,10 M |
| Agosto | 4 | 97,9% | 98,7% | 8,8% | 2,59 M | 4,52 M | 2,12 M |
| Septiembre | 5 | 95,8% | 96,5% | 2,7% | 2,55 M | 4,45 M | 2,10 M |
| Octubre | 4 | 95,5% | 96,3% | 1,7% | 2,81 M | 4,47 M | 2,15 M |
| Noviembre | 4 | 96,4% | 97,1% | 5,2% | 2,83 M | 4,56 M | 2,17 M |
| Diciembre | 4 | 97,3% | 98,7% | 9,7% | 2,69 M | 4,46 M | 2,04 M |

**Lectura:**
- **La B es la más barata, en todas las semanas:** 661 mil menos por semana que el caso base (−24%) y 2,4 M menos que la A. Además atiende 4,4 puntos más que el caso base.
- **La A es la que mejor atiende y la más pareja**: 96,8% de fill rate, peor hospital en 92,4% y brecha de 5,9 puntos. Pero es la más cara: su transporte (3,27 M, el 73% de su costo) se come lo que ahorra en shortage frente al caso base.
- **Las dos heurísticas corrigen el problema del caso base con los hospitales de alto consumo**: Calvo Mackenna sube de 77% a ~93%, y Exequiel González Cortés y Roberto del Río, de ~83% a ~97%. Es el valor de usar información de la demanda.
- **El punto débil de la B es San José de Maipo (75,5%):** es el único hospital donde la B queda claramente peor que el caso base (98,4%) y que la A (97,6%). La A, que visita todos los hospitales todos los días, lo mantiene sobre 96% en todos los meses, incluso de septiembre a noviembre. Eso confirma que el problema de la B viene de qué días decide visitarlo, no de falta de oferta.
- **Ninguna de las tres vence unidades en el año**, y todas rechazan oferta: 17% la A y la B, 21% el caso base.
- Los resultados coinciden con los de las 52 semanas reales de 2024 encadenadas (caso base 2,68 M y 92,5%; A 4,49 M y 97,2%).

## Heurística A sobre las 60 semanas

Corrida el 2026-10-04/05 con capacidad del banco 1200, 30 escenarios, semilla 2024, límites por defecto (1 h el calendario, 10 min por día, gap del 1%) y **KPIs activos**. Tardó unos 22 s por semana, y el paso de inventario llegó al óptimo en todas.

**Archivos:**
- `heuristica_a_semanas_2024_5xmes.csv`: una fila por semana, con costos, KPIs y demanda y faltante de cada hospital.
- `heuristica_a_kpis_resumen_2024_5xmes.csv`: KPIs por mes y para el año (promedio, desviación, p5, p95), según `kpis.resumir_semanas`.
- `heuristica_a_kpis_hospitales_2024_5xmes.csv`: fill rate de cada hospital sobre las 60 semanas, según `kpis.kpis_hospitales`.

**KPIs del año** (promedio por semana; entre paréntesis, p5 y p95 entre semanas):

| KPI | Valor |
|---|---|
| Costo operacional (sin penalización terminal) | 4.467.984 (4.325.801 – 4.756.631) |
| Fill rate de la red | 96,8% (94,6% – 98,5%) |
| Unidades faltantes | 148 (67 – 250) |
| Unidades vencidas | 0 |
| Déficit terminal (unidades) | 104 (26 – 226) |
| Participación del transporte en el costo | 73% |
| Participación del holding | 19% |
| Participación del shortage | 8% |
| km por unidad despachada | 1,17 |
| Utilización de la flota | 87% |

**Equidad:**
- El peor fill rate es el de **Hospital Calvo Mackenna**, con 92,4%. Le siguen Instituto Traumatológico (92,6%) y Hospital Sótero del Río (93,6%), que son los 3 hospitales de alta variabilidad.
- El mejor fill rate es 98,5%, así que la brecha entre el mejor y el peor es de 6,1 puntos.

**Fill rate por mes:**

| Mes | Fill rate |
|---|---:|
| Enero | 97,3% |
| Febrero | 97,4% |
| Marzo | 97,3% |
| Abril | 97,4% |
| Mayo | 97,0% |
| Junio | 97,2% |
| Julio | 97,5% |
| Agosto | 96,3% |
| Septiembre | 95,4% |
| Octubre | 95,7% |
| Noviembre | 97,2% |
| Diciembre | 95,9% |

**Lectura:**
- El transporte es idéntico en todas las semanas (5.076 km, 770 visitas): la A siempre visita los 22 hospitales con los 5 vehículos todos los días, porque el paso de inventario no paga por visitar. Es el 73% del costo operacional.
- Los meses de baja oferta (agosto a octubre, y diciembre) tienen menos fill rate.
- Los hospitales con peor servicio son los 3 de alta variabilidad identificados en el Informe 1.

> ⚠️ **Lección de esta corrida:** en un primer intento, el Mac se suspendió por batería baja a mitad de diciembre. Gurobi mide el tiempo con el reloj, así que al despertar cortó un modelo diario por límite de tiempo, y una semana quedó con 570 faltantes de más. Se repitieron esas semanas con el Mac enchufado y dieron idéntico a una corrida previa. Desde ahora, cada semana trae la columna `cantidades_optimas`: si es False, algún modelo diario se cortó y esa semana hay que repetirla. Además, trae `calendario_tiempo_s` y `calendario_trabajo` (unidades de trabajo de Gurobi, que no dependen del reloj). Como referencia, 12 h reales de calendario en el Mac de Fran son ~58.000 unidades de trabajo; si el trabajo es mucho menor de lo esperado para el tiempo, el computador se suspendió. Para las corridas largas: **Mac enchufado y con la tapa abierta.**

## Heurística A en las 52 semanas reales de 2024, encadenadas

Corrida el 2026-10-06 con `python -m codigo.correr_encadenado a --escenario real` en el Mac de José Ignacio (Gurobi 12.0.3, licencia académica), con capacidad del banco 1200, 30 escenarios, semilla 2024, límites por defecto (1 h el calendario, 10 min por día, gap del 1%), **KPIs activos** y las distribuciones ajustadas **solo con 2022–2023**. Las 52 semanas son las reales de 2024 (del 1 de enero al 29 de diciembre) y están **encadenadas**: cada lunes parte con el inventario real que dejó el domingo anterior (`METODOLOGIA.md` §15.4). Tardó 18 s por semana (entre 17 y 19 s), unos 15 minutos en total. **Control:** el calendario llegó al óptimo en las 52 semanas y las 52 tienen `cantidades_optimas = True`, así que ningún modelo diario se cortó por tiempo. Vivió exactamente la misma demanda, semana a semana, que el caso base agnóstico.

**Archivos:**
- `heuristica_a_encadenado_2024.csv`: una fila por semana, con costos, KPIs, columnas de control, demanda y faltante de cada hospital, e inventario inicial y final de cada semana.
- `heuristica_a_kpis_resumen_encadenado_2024.csv`: KPIs por mes y para el año (promedio, desviación, p5, p95 e intervalo del 95%), según `correr_encadenado.resumir`. El año pondera las 52 semanas por igual.
- `heuristica_a_kpis_hospitales_encadenado_2024.csv`: fill rate de cada hospital sobre las 52 semanas, según `kpis.kpis_hospitales`.

**KPIs del año** (promedio por semana [intervalo del 95%]; entre paréntesis, p5 y p95 entre semanas):

| KPI | Valor |
|---|---|
| Costo operacional (sin penalización terminal) | 4.489.367 [4.460.965; 4.517.770] (4.357.035 – 4.649.378) |
| Costo total (con penalización terminal) | 4.691.714 |
| Fill rate de la red | 97,2% [96,8; 97,6] (93,8% – 98,6%) |
| Unidades faltantes | 129 [110; 148] (60 – 284) |
| Unidades vencidas | 0 |
| Déficit terminal (unidades) | 88 [66; 110] (18 – 266) |
| Participación del transporte en el costo | 73% |
| Participación del holding | 20% |
| Participación del shortage | 7% |
| km por semana | 5.076 (770 visitas) |
| km por unidad despachada | 1,15 |
| Utilización de la flota | 88% |

**Equidad:**
- El peor fill rate es el de **Instituto Traumatológico**, con 92,8%. Le siguen Hospital Sótero del Río (93,1%) y Hospital Calvo Mackenna (93,9%), los 3 de alta variabilidad.
- El mejor fill rate es 98,6%, así que la brecha entre el mejor y el peor es de 5,8 puntos.

**Fill rate por mes** (mes del lunes de cada semana):

| Mes | Semanas | Fill rate |
|---|---:|---:|
| Enero | 5 | 97,5% |
| Febrero | 4 | 97,6% |
| Marzo | 4 | 97,2% |
| Abril | 5 | 97,7% |
| Mayo | 4 | 97,0% |
| Junio | 4 | 97,9% |
| Julio | 5 | 98,1% |
| Agosto | 4 | 98,2% |
| Septiembre | 5 | 96,2% |
| Octubre | 4 | 94,9% |
| Noviembre | 4 | 96,0% |
| Diciembre | 4 | 97,5% |

**Comparación con el caso base agnóstico en las mismas 52 semanas** (diferencia semana a semana, A − caso base [intervalo del 95%]; entre paréntesis, semanas en que la A es mejor):

| KPI | Heurística A | Caso base agnóstico | A − caso base |
|---|---:|---:|---|
| Costo operacional | 4,49 M | 2,68 M | +1,81 M [+1,77; +1,85] (0/52) |
| · Transporte | 3,27 M | 0,97 M | +2,31 M (0/52) |
| · Holding del banco | 0,09 M | 0,35 M | −0,26 M (52/52) |
| · Holding de los hospitales | 0,83 M | 0,58 M | +0,25 M (3/52) |
| · Shortage | 0,30 M | 0,78 M | −0,49 M (51/52) |
| Fill rate de la red | 97,2% | 92,5% | +4,7 pts [+4,3; +5,0] (51/52) |
| Peor hospital | 92,8% (Traumatológico) | 78,4% (Calvo Mackenna) | +14,4 pts |
| km por semana | 5.076 | 1.498 | +3.578 |

**Lectura:**
- Igual que en las 60 semanas simuladas, el transporte es idéntico en todas las semanas (5.076 km, 770 visitas) y es el 73% del costo operacional: la A visita los 22 hospitales con los 5 vehículos todos los días, porque el paso de inventario no paga por visitar.
- **Frente al caso base agnóstico, la A atiende mucho mejor** (97,2% contra 92,5%, en 51 de 52 semanas) y corrige la desigualdad: su peor hospital queda en 92,8% contra 78,4%. Sin contar el transporte, la A gasta ~0,50 M menos por semana en inventario (holding + shortage). **Pero el transporte extra (+2,31 M) se come ese ahorro**, y la A cuesta 1,81 M más que el caso base en todas las semanas.
- Los meses de baja oferta (septiembre a noviembre) tienen menos fill rate, como en las 60 semanas.
- Los resultados en las 52 semanas reales son muy parecidos a los de las 60 semanas simuladas (costo operacional 4.489.367 contra 4.467.984; fill rate 97,2% contra 96,8%).

## Heurística B sobre las 60 semanas — intento 1: zonas angulares (reemplazado)

> ⚠️ **Reemplazado por el intento 2** (sección siguiente). Estas zonas tenían un defecto de diseño: la partición angular agrupó a San José de Maipo con hospitales a más de 40 km, y por eso la B casi no lo atendía. Se conserva para dejar registro del proceso. Se reproduce con `heuristica_b.resolver_modelo_calendario_angular`.

Variante B1 (zonas rígidas, entonces `heuristica_b.resolver_modelo_calendario`). Corrida el 2026-10-04/05 con capacidad del banco 1200, 30 escenarios, semilla 2024, límites por defecto (1 h el calendario, 10 min por día, gap del 1%) y **KPIs activos**, en Gurobi 13.0.3 (Mac de Sebastián). Tardó unos 5 min por semana (entre 2 y 12 min), y el calendario llegó al óptimo (gap ≤ 1%) en las 60.

**Archivos:**
- `heuristica_b_semanas_2024_5xmes.csv`: una fila por semana, con costos, KPIs y demanda y faltante de cada hospital.
- `heuristica_b_kpis_resumen_2024_5xmes.csv`: KPIs por mes y para el año (promedio, desviación, p5, p95), según `kpis.resumir_semanas`.
- `heuristica_b_kpis_hospitales_2024_5xmes.csv`: fill rate de cada hospital sobre las 60 semanas, según `kpis.kpis_hospitales`.

**KPIs del año** (promedio por semana; entre paréntesis, p5 y p95 entre semanas):

| KPI | Valor |
|---|---|
| Costo operacional (sin penalización terminal) | 2.182.228 (2.057.736 – 2.412.688) |
| Fill rate de la red | 95,0% (92,7% – 96,6%) |
| Unidades faltantes | 230 (152 – 335) |
| Unidades vencidas | 0 |
| Déficit terminal (unidades) | 104 (45 – 190) |
| Participación del transporte en el costo | 36% |
| Participación del holding | 40% |
| Participación del shortage | 24% |
| km por unidad despachada | 0,29 |
| Utilización de la flota | 85% |

**Equidad:**
- El peor fill rate es el de **Hospital San José de Maipo**, con **6,3%**: en el año tuvo 4.499 faltantes sobre una demanda de 4.799, así que en la práctica la B casi no lo atiende. Le siguen Hospital Calvo Mackenna (92,6%), Instituto Traumatológico (92,7%) y Hospital Sótero del Río (93,7%).
- El mejor fill rate es 98,5%, así que la brecha entre el mejor y el peor es de 92,2 puntos.

**Fill rate por mes:**

| Mes | Fill rate |
|---|---:|
| Enero | 95,3% |
| Febrero | 95,2% |
| Marzo | 95,4% |
| Abril | 95,5% |
| Mayo | 95,4% |
| Junio | 95,3% |
| Julio | 95,7% |
| Agosto | 94,6% |
| Septiembre | 93,6% |
| Octubre | 94,0% |
| Noviembre | 95,4% |
| Diciembre | 94,5% |

**Lectura:**
- **Frente a la A, la B cuesta la mitad, pero atiende peor.** Su costo operacional es 2,18 M contra 4,47 M, y es menor en las 60 semanas. La razón es el transporte: recorre ~1.220 km y hace ~144 visitas por semana, contra 5.076 km y 770 visitas de la A. A cambio, tiene más faltantes en las 60 semanas (230 contra 148 por semana) y un fill rate menor (95,0% contra 96,8%).
- **El abandono de San José de Maipo explica buena parte de la diferencia de fill rate:** son unos 75 faltantes por semana. Explicación probable, por confirmar: es el hospital más lejano (44,5 km del banco) y el vehículo de su zona anda cerca del 92% de su capacidad media. Lo que no se le lleva a ese hospital igual le faltaría a otro de la zona, y como el costo de shortage es el mismo en todos los hospitales, al modelo le conviene sacrificar al que más km cuesta. Es un problema de equidad que la función objetivo no castiga; vale la pena revisar si el modelo común hace lo mismo.
- Como en la A, los meses de baja oferta (agosto a octubre, y diciembre) tienen menos fill rate, y los otros 3 hospitales con peor servicio son los de alta variabilidad.

> ⚠️ Esta corrida se hizo **antes** de que se agregaran las columnas `cantidades_optimas`, `calendario_tiempo_s` y `calendario_trabajo`, así que no se puede verificar con ellas que ningún modelo diario se haya cortado por tiempo. Ninguna semana tardó más de 12 min en total, y la peor semana en faltantes (la 243, con 470) también es la peor para la A (383), así que no hay señales de un corte. Además, la B corrió en Gurobi 13 y la A en Gurobi 12.

## Heurística B sobre las 60 semanas — intento 2: zonas compactas (vigente)

**Qué cambió y por qué.** Al revisar el abandono de San José de Maipo del intento 1, se vio que el problema estaba en las zonas, no en el modelo:

1. **Diagnóstico.** La partición angular cortaba la lista de hospitales ordenada por ángulo alrededor del banco, sin mirar la distancia. Como entre −12° y 145° no hay hospitales, una zona abarcó casi 180°: San José de Maipo (−38°, a 44,5 km) quedó con Del Salvador, San José y Roberto del Río, a más de 40 km. Su vecino real, Sótero del Río (27,9 km), estaba en otra zona.
2. **Corrección.** Nuevas zonas compactas (`heuristica_b.particion_compacta`, `METODOLOGIA.md` §6): un MIP minimiza la distancia entre los hospitales de cada zona, con la demanda de cada zona dentro de ±10% del promedio. San José de Maipo queda con Sótero del Río, El Pino y Padre Hurtado, y las rutas que recorren cada zona completa bajan de 271 a 216 km (−20%).
3. **Prueba en 12 semanas** (2026-10-05, `prueba_b_compacta_12semanas.csv`): la primera semana de cada mes. San José de Maipo subió de 6,4% a 76,9% de fill rate en esas mismas semanas, así que se corrieron las 60.
4. **Corrida completa** (esta sección): reutiliza esas 12 semanas, porque cada semana tiene su propio generador aleatorio y correrla de nuevo da lo mismo, y agrega las 48 restantes.

**Zonas** (una por vehículo):

| Vehículo | Hospitales | Demanda media/día | Uso del vehículo |
|---:|---|---:|---:|
| 0 | San José, Roberto del Río, Nacional del Cáncer, Psiquiátrico | 126,9 | 89% |
| 1 | San Juan de Dios, Traumatológico, Félix Bulnes, San Borja Arriarán | 136,7 | 96% |
| 2 | El Pino, Sótero del Río, Padre Hurtado, San José de Maipo | 122,9 | 86% |
| 3 | Ex Posta Central, Del Salvador, Calvo Mackenna, Neurocirugía, Geriatría | 137,7 | 96% |
| 4 | Luis Tisné, Barros Luco, Exequiel González Cortés, Lucio Córdova, Parroquial San Bernardo | 126,9 | 89% |

Variante B1 (zonas rígidas, `heuristica_b.resolver_modelo_calendario`). Corrida el 2026-10-05/06 con capacidad del banco 1200, 30 escenarios, semilla 2024, límites por defecto (1 h el calendario, 10 min por día, gap del 1%) y **KPIs activos**, en Gurobi 13.0.3 (Mac de Sebastián), con `simular_semanas` semana a semana. Tardó 5,5 min por semana en promedio (entre 3 y 12 min). **Control:** el calendario llegó al óptimo (gap ≤ 1%) en las 60 semanas, y las 60 tienen `cantidades_optimas = True`, así que ningún modelo diario se cortó por tiempo.

**Archivos:**
- `heuristica_b_compacta_semanas_2024_5xmes.csv`: una fila por semana, con costos, KPIs, columnas de control y demanda y faltante de cada hospital.
- `heuristica_b_compacta_kpis_resumen_2024_5xmes.csv`: KPIs por mes y para el año (promedio, desviación, p5, p95), según `kpis.resumir_semanas`.
- `heuristica_b_compacta_kpis_hospitales_2024_5xmes.csv`: fill rate de cada hospital sobre las 60 semanas, según `kpis.kpis_hospitales`.
- `prueba_b_compacta_12semanas.csv`: la prueba previa en 12 semanas (incluida en la corrida completa).

**KPIs del año** (promedio por semana; entre paréntesis, p5 y p95 entre semanas; a la derecha, el intento 1):

| KPI | Intento 2: zonas compactas | Intento 1: zonas angulares |
|---|---|---|
| Costo operacional (sin penalización terminal) | **2.080.234** (1.930.397 – 2.298.145) | 2.182.228 |
| Costo total (con penalización terminal) | **2.312.128** | 2.421.045 |
| Fill rate de la red | **96,3%** (93,9% – 98,2%) | 95,0% |
| Unidades faltantes | **170** (80 – 286) | 230 |
| Unidades vencidas | 0 | 0 |
| Déficit terminal (unidades) | 101 (35 – 182) | 104 |
| Participación del transporte en el costo | 37% | 36% |
| Participación del holding | 44% | 40% |
| Participación del shortage | 19% | 24% |
| km por semana | 1.186 (1.102 – 1.231) | 1.221 |
| km por unidad despachada | 0,27 | 0,29 |
| Utilización de la flota | 87% | 85% |

**Equidad:**
- El peor fill rate sigue siendo el de **Hospital San José de Maipo**, pero sube de 6,3% a **76,7%** (1.117 faltantes sobre una demanda de 4.799). Le siguen Hospital Calvo Mackenna (92,1%), Instituto Traumatológico (92,5%) y Hospital Sótero del Río (93,5%), los 3 de alta variabilidad.
- El mejor fill rate es 98,5%, así que la brecha entre el mejor y el peor baja de 92,2 a 21,8 puntos.

**Fill rate por mes** (red y San José de Maipo):

| Mes | Red | San José de Maipo |
|---|---:|---:|
| Enero | 97,0% | 87,1% |
| Febrero | 96,9% | 84,0% |
| Marzo | 96,9% | 87,7% |
| Abril | 96,8% | 88,2% |
| Mayo | 96,7% | 87,6% |
| Junio | 96,8% | 87,9% |
| Julio | 97,0% | 82,6% |
| Agosto | 95,5% | 63,5% |
| Septiembre | 94,6% | 53,5% |
| Octubre | 95,2% | 54,6% |
| Noviembre | 96,4% | 56,6% |
| Diciembre | 95,7% | 87,6% |

**Comparación semana a semana** (diferencia media por semana, intento 2 menos la otra política; entre corchetes, IC 95% de la diferencia pareada):

| Contra | Costo operacional | Faltantes | Semanas en que la B es más barata | Fill rate de la otra |
|---|---|---|---:|---:|
| B, intento 1 (zonas angulares) | −101.994 [−111.206; −92.782] | −60 [−64; −55] | 60 de 60 | 95,0% |
| Heurística A | −2.387.750 [−2.398.280; −2.377.220] | +22 [+17; +27] | 60 de 60 | 96,8% |
| Caso base `critico_ajustada` (el de menor costo) | −537.332 [−563.708; −510.955] | −18 [−27; −9] | 60 de 60 | 95,9% |
| Caso base `P95_todo` (propuesta escrita) | −1.632.354 [−1.785.256; −1.479.451] | +116 [+104; +127] | 60 de 60 | 98,8% |
| Caso base `P95_ajustada` | −768.911 [−810.895; −726.927] | +113 [+103; +124] | 60 de 60 | 98,8% |

**Lectura:**
- **Las zonas eran el problema principal.** Con zonas compactas, la B mejora en todo frente al intento 1, en las 60 semanas: cuesta ~102.000 menos por semana, tiene 60 faltantes menos y recorre menos km.
- **Es la política más barata evaluada hasta ahora.** Cuesta menos que la A y que todas las variantes del caso base, en las 60 semanas. Frente al caso base de menor costo (`critico_ajustada`), ahorra ~537.000 por semana (−21%) y además tiene menos faltantes.
- **En servicio queda en el medio.** Su fill rate (96,3%) supera al del caso base de menor costo (95,9%) y queda cerca del de la A (96,8%), pero bajo el de las variantes P90–P99 del caso base (98,0–99,2%), que cuestan bastante más.
- **San José de Maipo sigue siendo el punto débil, sobre todo con poca oferta.** Entre enero y julio, y en diciembre, queda entre 83% y 88%; de agosto a noviembre cae a 54–64%. Cuando escasea la oferta, el modelo sacrifica primero al hospital más caro de visitar, porque el shortage cuesta lo mismo en todos. Esa parte sí viene de la función objetivo (ver "equidad" en `PENDIENTES.md`).

> ℹ️ **La propuesta original del caso base usa las mismas zonas defectuosas del intento 1.** `caso_base.zonas` arma un barrido angular (`METODOLOGIA.md` §15.A.1) y da exactamente la misma partición que `heuristica_b.particion_angular`, con San José de Maipo junto a San José y Roberto del Río. No le quita servicio, porque visita todos los hospitales todos los días, pero sí le infla los km. **Actualización (2026-10-06):** ya no hay que corregirlo. El caso base oficial es el agnóstico (`METODOLOGIA.md` §15, `codigo/caso_base_agnostico.py`), que arma sus zonas por cercanía y deja a San José de Maipo con Lucio Córdova, Exequiel González Cortés, Padre Hurtado y Sótero del Río. `caso_base.zonas` queda solo como registro de las variantes anteriores (Anexo 15.A).

## Heurística C, semana 0 — intento 1: calendario por bloques (descartado)

> ⚠️ **Descartado** (ver el intento 2, en la sección siguiente). Los bloques del calendario no convergen en tiempos razonables, así que la C no puede ser una heurística independiente de esta forma. Se conserva para dejar registro del proceso. Se reproduce con `heuristica_c.resolver_modelo_calendario_bloques` y `heuristica_c.resolver_modelo_cantidades`.

**Qué es.** Una C completa, que resuelve su propio calendario y sus cantidades (`METODOLOGIA.md` §6):
- **Calendario por bloques:** el lunes se resuelve primero lunes a jueves y después viernes a domingo (`BLOQUES_CALENDARIO_C = (4, 3)`). Cada bloque es el modelo de calendario del modelo común (ruteo completo + inventario). En cada escenario, el segundo bloque parte del inventario que dejó el primero.
- **Cantidades con ventana de 3 días** (`VENTANA_CANTIDADES_C = 3`), como en el intento 2.

Corrida el 2026-10-05 sobre la semana 0 (2024-01-01) con capacidad del banco 1200, 30 escenarios, semilla 2024, 10 min por día y gap del 1%, en Gurobi 10.0.3 (computador de Pedro, Windows). Se probaron dos límites por bloque de calendario: 1 h (el valor por defecto) y 15 min.

**Archivos:**
- `heuristica_c_intento1_3600s_2024-01-01.csv`: la semana con 1 h por bloque.
- `heuristica_c_intento1_900s_2024-01-01.csv`: la semana con 15 min por bloque.

**Resultados** (la A y la B, de sus corridas de 60 semanas, semana 0):

| Semana 0 | C, 1 h por bloque | C, 15 min por bloque | A | B (zonas compactas) |
|---|---:|---:|---:|---:|
| Tiempo total | 7.212 s | 1.812 s | 20 s | 253 s |
| Gap del calendario | 31,9% y 26,8% | 85,0% y 82,9% | ~0% | 1,0% |
| Costo operacional | 2.399.472 | 6.945.776 | 4.554.112 | 2.123.659 |
| Costo total | 2.562.772 | 7.388.296 | 4.693.492 | 2.286.039 |
| Faltantes | 183 | 2.515 | 130 | 135 |
| Fill rate | 95,9% | 43,8% | 97,1% | 97,0% |
| Vencidas | 0 | 0 | 0 | 0 |
| km | 1.239 | 279 | 5.076 | 1.200 |
| Visitas | 193 | 39 | 770 | 146 |

Los tiempos de la A y la B son de otros computadores (Gurobi 12 y 13 en Mac). En el de Pedro, la A y la B tardaron entre 1,6 y 5 veces más en la misma semana.

**Lectura:**
- **Los bloques no convergen.** Con 1 h por bloque, el calendario queda con gaps de 27–32% y la semana tarda 2 h. Con 15 min por bloque, Gurobi se queda con un calendario de solo 39 visitas y el fill rate cae a 43,8%. El resultado depende del límite de tiempo.
- **Ni con 1 h le gana a la B:** cuesta un 12% más y tiene más faltantes (183 contra 135).
- **El problema difícil es el ruteo, no el horizonte.** Un bloque de 4 días sigue teniendo el ruteo completo (22 hospitales y 5 vehículos). La A tarda segundos porque saca el ruteo de la optimización, y la B minutos porque lo achica con zonas. Acortar los días no basta.

## Heurística C, semana 0 — intento 2: ventana de 3 días sobre el calendario de la B (no se evalúa más)

**Qué es.** La C como la define `METODOLOGIA.md` §6: el calendario se fija el lunes y lo que se acorta es la ventana del modelo de cantidades. Cada día, el modelo mira hoy y los 2 días siguientes (sin pasar del domingo) en vez de mirar hasta el domingo, y el mínimo terminal se exige al cierre de esa ventana. El calendario es el de la B con zonas compactas (`heuristica_b.resolver_modelo_calendario`), así que **la comparación es B contra B + C, con el mismo calendario**.

Corrida el 2026-10-06 sobre la semana 0 (2024-01-01) con capacidad del banco 1200, 30 escenarios, semilla 2024 y límites por defecto (1 h el calendario, 10 min por día, gap del 1%), en Gurobi 10.0.3 (computador de Pedro, Windows). **Solo se corrió la semana 0**: la C se descartó y no se evalúa más (ver la conclusión al final de esta sección). **Control:** en el mismo computador, la B sola dio exactamente lo mismo que su corrida de 60 semanas en esa semana, y las dos corridas (B y B + C) usaron el mismo calendario (mismas visitas). El calendario llegó al óptimo (gap 1,0%) y `cantidades_optimas = True`.

**Archivos:**
- `heuristica_c_intento2_2024-01-01.csv`: la semana con B + C. La B sola es la semana 0 de `heuristica_b_compacta_semanas_2024_5xmes.csv`.

**Resultados:**

| Semana 0 | B | B + C | Diferencia |
|---|---:|---:|---:|
| Transporte | 773.839 | 773.839 | 0 |
| Holding del banco | 54.000 | 54.450 | +450 |
| Holding de los hospitales | 985.320 | 1.121.320 | +136.000 |
| Shortage | 310.500 | 230.000 | −80.500 |
| Wastage | 0 | 0 | 0 |
| Penalización terminal | 162.380 | 160.080 | −2.300 |
| **Costo operacional** | 2.123.659 | 2.179.609 | **+2,6%** |
| **Costo total** | 2.286.039 | 2.339.689 | **+2,3%** |
| Faltantes | 135 | 100 | −35 |
| Fill rate | 97,0% | 97,8% | +0,8 pts |
| Vencidas | 0 | 0 | 0 |
| km | 1.200 | 1.200 | 0 |

**Lectura:**
- **No acelera nada:** las cantidades ya se resolvían en menos de 1 s por día, y el calendario es el mismo de la B. Lo que muestra la C es el efecto de mirar 3 días hacia adelante en vez de 7.
- **El mínimo al cierre de cada ventana actúa como un stock de seguridad a mitad de semana:** el modelo despacha más a los hospitales (+40 unidades), paga más holding y tiene menos faltantes. De los 15 hospitales con faltantes, mejoran 12 (por ejemplo, Calvo Mackenna baja de 19 a 4), 2 quedan igual y 1 empeora.
- **No ver más allá de la ventana perjudica a los hospitales que se visitan poco.** San José de Maipo se visita solo el lunes y el jueves. El jueves, la B (que ve hasta el domingo) le despacha 35 unidades y la C (que ve hasta el sábado) 29; sus faltantes suben de 9 a 13, concentrados el domingo. Es el único hospital que empeora. Es el mismo mecanismo que revisa la prueba 6 de `verificacion_heuristica_c.py` (75 unidades en vez de 80 y 5 faltantes el jueves), y afecta justo al hospital del punto de equidad abierto en `PENDIENTES.md`.
- **Cuidado:** es una sola semana, de enero, con oferta alta. No sirve para concluir si B + C es mejor o peor que la B.

**Conclusión sobre la C (2026-10-06): se descarta como heurística.**
- Ya se sabía que el ruteo hace pesado el modelo común (sin él, el inventario se resuelve en menos de 1 s; ver "Semana del 2024-09-02"). La C lo corroboró desde otro ángulo: acortar el horizonte manteniendo el ruteo completo no converge (intento 1).
- Tal como está escrita (intento 2), acorta las cantidades, que no necesitan heurística: se resuelven al óptimo (gap ≤ 1%) en menos de 1 s por día. La reducción de faltantes de la semana 0 viene del mínimo al cierre de cada ventana, no de mirar menos días.
- No se evalúa más. El código y sus pruebas quedan como registro (ver "Resuelto" en `PENDIENTES.md`).

## Semana del 2024-09-02 (2026-10-03/04)

> ⚠️ **Estos resultados se corrieron con capacidad del banco = 1000**, antes de la decisión de usar 1200 (ver `PENDIENTES.md`, "Resuelto"). Sirven como primera referencia, pero no son directamente comparables con corridas nuevas.

**Configuración común a todas las corridas**, para que la comparación sea justa:

| Parámetro | Valor |
|---|---|
| Hospitales y vehículos | 22 hospitales, 5 vehículos |
| Escenarios por resolución | 30 |
| Semilla | 2024 (misma semana real y mismos escenarios) |
| Límite del calendario | 12 horas |
| Límite de cada día de cantidades | 10 minutos |
| Gap | 1% |
| Gurobi | 12.0.3, en el Mac de Fran |

**Resultados:**

| | Modelo común (`linea_base_2024-09-02.json`) | Heurística A (`heuristica_a_2024-09-02.json`) |
|---|---|---|
| Tiempo total | 12 horas | 19 segundos |
| Calendario | No llegó al óptimo (gap 14,8%) | Paso de inventario óptimo en 0,6 s |
| Visitas en la semana | 164 | 770 (todos los hospitales, todos los vehículos, todos los días) |
| km | 1.015 | 5.076 |
| Costo de transporte | 654.494 | 3.274.052 |
| Holding del banco | 54.450 | 54.900 |
| Holding de los hospitales | 962.880 | 837.760 |
| Shortage (unidades faltantes) | 418.600 (182) | 372.600 (162) |
| Wastage (unidades vencidas) | 0 (0) | 0 (0) |
| Penalización terminal (déficit) | 249.780 (108,6) | 310.040 (134,8) |
| **Costo total real** | **2.340.204** | **4.849.352** |

**Lectura:**

1. **Las rutas son lo que hace pesado el modelo común.** Sin ellas, el inventario completo se resuelve al óptimo en menos de 1 segundo.
2. **En su forma actual, la heurística A duplica el costo total.** Como el paso de inventario no paga por visitar, visita todo todos los días y recorre 5 veces más km.
3. **En el inventario, la A queda algo mejor:** menos faltantes y menos holding en hospitales.

Si se ajusta la A y cómo hacerlo queda por conversar (ver `PENDIENTES.md`).

**Cuidado:** es una sola semana. Para sacar conclusiones hay que correr más semanas.

## Cómo reproducir

Desde la raíz del repo, con el entorno activado:

```python
from codigo import configuracion as cfg
cfg.TIEMPO_LIMITE_CALENDARIO_S = 12 * 3600
from codigo import heuristica_a
from codigo.horizonte_rodante import preparar_insumos
from codigo.simulacion import generadores, generar_semanas_reales, simular_semana

ins = preparar_insumos()
rng_real, rng_modelo = generadores(2024)
semana = generar_semanas_reales("2024-09-02", 1, ins, rng_real)[0]

# Modelo común:
resumen, calendario, registros = simular_semana(semana, ins, n_escenarios=30, rng=rng_modelo)
# Heurística A (volver a crear rng_real y rng_modelo con generadores(2024) antes de correrla):
# simular_semana(semana, ins, n_escenarios=30, rng=rng_modelo,
#                resolver_calendario=heuristica_a.resolver_modelo_calendario)
```

## Caso base sobre las 60 semanas (`caso_base_semanas_2024_5xmes.csv`)

Corrido el 2026-10-04 con `python -m codigo.caso_base` (unos 7 segundos en total, semilla 2024); la variante `escenarios` se agregó el 2026-10-06. Hay una fila por variante y semana: 9 variantes × 60 semanas. La columna `variante` dice el percentil (`P90`, `P95`, `P99` o `critico`, el fractil crítico ≈ P77) y la regla de admisión (`todo` o `ajustada`). La propuesta del grupo es `P95_todo`. Las reglas están en `METODOLOGIA.md` §15.

Año completo, promedio por semana (12 meses ponderados por igual):

| Variante | Costo operacional | Costo total | Faltantes | Fill rate |
|---|---:|---:|---:|---:|
| P90_todo | 3.669.557 | 3.931.857 | 88 | 98,1% |
| **P95_todo (propuesta)** | **3.712.588** | **3.931.149** | **54** | **98,8%** |
| P99_todo | 3.908.229 | 4.079.786 | 38 | 99,2% |
| critico_todo | 3.764.090 | 4.103.033 | 181 | 96,1% |
| P90_ajustada | 2.695.425 | 3.011.522 | 93 | 98,0% |
| P95_ajustada | 2.849.145 | 3.114.212 | 56 | 98,8% |
| P99_ajustada | 3.173.975 | 3.382.470 | 39 | 99,1% |
| critico_ajustada | 2.617.566 | 3.008.037 | 187 | 95,9% |
| escenarios (§15.A.3, 30 escenarios) | 2.407.108 | 2.826.659 | 192 | 95,8% |
| *Heurística A* | *4.467.985* | *4.706.464* | *148* | *96,8%* |
| *Heurística B, intento 1 (zonas angulares)* | *2.182.228* | *2.421.045* | *230* | *95,0%* |
| *Heurística B, intento 2 (zonas compactas, vigente)* | *2.080.234* | *2.312.128* | *170* | *96,3%* |

El costo operacional no incluye la penalización terminal (KPI de `METODOLOGIA.md` §14.3); el costo total sí. Todas las variantes recorren 1.933 km por semana (la A, 5.076). La lectura y la propuesta de decisión están en `METODOLOGIA.md` §15.A.2.

## Caso base en las semanas reales de 2024 (`caso_base_historico_2024.csv`, `caso_base_intervalos.csv`)

Corrido el 2026-10-06 con `python -m codigo.evaluacion_historica` (unos 6 segundos). La política se ajustó **solo con 2022–2023** y se probó con las **52 semanas reales de 2024**, reveladas un día a la vez. Detalle y lectura en `METODOLOGIA.md` §15.A.4.

- `caso_base_historico_2024.csv`: una fila por variante y semana real (9 × 52), con los mismos KPIs que las semanas simuladas, más la holgura de la semana (oferta − demanda) y su escenario (favorable, neutro o desfavorable, por tercios de holgura).
- `caso_base_intervalos.csv`: promedio e intervalo del 95% de cada KPI, por conjunto (`historico_2024` o `simulado_60`), variante y escenario (`todas`, `favorable`, `neutro`, `desfavorable`).

Costo operacional en las semanas reales de 2024 (promedio [intervalo del 95%]):

| Variante | Todas | Favorable | Neutro | Desfavorable |
|---|---|---|---|---|
| escenarios | 2,36 M [2,33; 2,40] | 2,30 M [2,27; 2,34] | 2,36 M [2,31; 2,41] | 2,43 M [2,36; 2,49] |
| P95_ajustada | 2,86 M [2,82; 2,90] | 2,95 M [2,91; 2,99] | 2,90 M [2,85; 2,95] | 2,74 M [2,67; 2,80] |
| P95_todo (propuesta) | 3,74 M [3,59; 3,90] | 4,23 M [4,16; 4,29] | 3,98 M [3,89; 4,08] | 3,06 M [2,90; 3,21] |

## Caso base en semanas encadenadas (`caso_base_encadenado_2024.csv`)

Generado el 2026-10-06 con `python -m codigo.correr_encadenado caso_base` (6 segundos). Son las 52 semanas reales de 2024 **encadenadas**: cada lunes parte con el inventario que dejó el domingo anterior. Tiene una fila por variante y semana (9 × 52), con el inventario inicial y final de cada semana. Caso base principal: `P95_ajustada`. Detalle en `METODOLOGIA.md` §15.A.5.

`heuristica_a_encadenado_2024.csv` tiene la primera semana de la A encadenada (se cortó a propósito); `correr_encadenado a` sigue desde la semana siguiente.

## Comparación del caso base con las heurísticas (`comparacion_*.csv`)

Generado el 2026-10-06 con `python -m codigo.comparacion_politicas` (1 segundo, sin correr modelos), sobre las 60 semanas simuladas, que todas las políticas vivieron igual. Detalle y lectura en `METODOLOGIA.md` §15.7.

- `comparacion_politicas.csv`: promedio e intervalo del 95% de cada KPI, por política y escenario (todas, favorable, neutro y desfavorable).
- `comparacion_pareada.csv`: para cada par heurística – caso base, la diferencia semana a semana (heurística − caso base) con su intervalo del 95%, en cuántas semanas gana la heurística y si la diferencia es significativa (el intervalo no contiene el 0).
- `comparacion_equidad.csv`: fill rate mínimo y máximo, brecha y fill rate de San José de Maipo, por política y escenario.

Resumen: la B con zonas compactas cuesta menos que todas las variantes del caso base en las 60 semanas (0,33 M menos por semana que el caso base con escenarios), pero atiende menos que los casos base P95 y deja a San José de Maipo en 76,7% (61,3% en las semanas desfavorables). La A cuesta más que todas.

## Caso base OFICIAL: agnóstico (`caso_base_agnostico_*.csv`)

Generado el 2026-10-06 con `python -m codigo.caso_base_agnostico` (unos 4 segundos). La política solo usa distancias y capacidades; detalle en `METODOLOGIA.md` §15.

- `caso_base_agnostico_escenarios_2024.csv`: una fila por escenario (real, favorable, neutro y desfavorable), β (25%, 28,1% y 35%) y semana real de 2024 encadenada: 4 × 3 × 52.
- `caso_base_agnostico_intervalos.csv`: promedio e intervalo del 95% de cada KPI por escenario y β.
- `caso_base_agnostico_hospitales.csv`: fill rate y nivel objetivo de cada hospital, por escenario y β.
- `caso_base_agnostico_semanas_2024_5xmes.csv`: las 60 semanas simuladas (independientes) por β, para comparar con las heurísticas.

| Escenario (β = 28,1%) | Costo operacional [IC 95%] | Fill rate [IC 95%] | Peor hospital |
|---|---|---|---|
| Real 2024 | 2,68 M [2,64; 2,72] | 92,5% [92,2; 92,9] | 78,4% (Calvo Mackenna) |
| Favorable (demanda −10%, oferta +10%) | 2,53 M [2,51; 2,56] | 95,7% [95,4; 96,0] | 83,5% |
| Neutro (±1%) | 2,68 M [2,64; 2,72] | 92,5% [92,2; 92,9] | 78,3% |
| Desfavorable (demanda +10%, oferta −10%) | 3,17 M [3,09; 3,25] | 86,4% [85,3; 87,5] | 71,6% |

Las heurísticas en estos escenarios se guardan como `heuristica_<a|b_compacta>_encadenado[_<escenario>]_2024.csv` (`python -m codigo.correr_encadenado`).
