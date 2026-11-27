# Sensibilidad de parámetros

Paso 3 y "Sensibilidad de parámetros" de [`PLAN_ENTREGA_FINAL.md`](../PLAN_ENTREGA_FINAL.md). Mide cómo cambian los KPIs, a lo largo del año, al mover un parámetro a la vez, con la metodología y con el caso base. El script es `parametros.py`; `inventario.py` es un atajo para el inventario.

| Parámetro | Qué mueve (`datos/parametros.csv`) | Valores | Estado |
|---|---|---|---|
| `inventario` | Inventario inicial y mínimo del domingo (`inventario_inicial_*_factor`) | 0%, 5%, **10%**, 15%, 20% | Corrido (abajo) |
| `pi` | Costo por unidad faltante π (`costo_shortage`) | 1.150, **2.300**, 4.600, 11.500 | Corrido (abajo) |
| `km` | Costo por km (`costo_km`) | 323, **645**, 968, 1.290 | Corrido (abajo) |
| `vida_util` | Días que se puede usar una unidad (`shelf_life`) | 4, **5**, 6 | Corrido (abajo) |
| `flota` | Número de vehículos de 143 (`datos/flota.csv`) | 4, **5**, 6, 7 | Corrido (abajo) |
| `almacenamiento` | Costos de almacenamiento en banco y hospitales (`costo_holding_banco`, `costo_holding_hospital`), con un mismo factor | ×0,5, **×1**, ×1,5, ×2 (225 / 340, **450 / 680**, 675 / 1.020, 900 / 1.360) | Corrido (abajo); ×0,5 con 47 de 52 semanas |

En negrita, el valor actual. El diseño es el mismo para todos (ver "Diseño"). Todos los parámetros se cambian **solo en memoria**.

## π, costo por km y almacenamiento

**Cómo correrlo** (desde la raíz, enchufado y con la tapa abierta; ~1 h por valor la metodología, minutos el caso base):

```bash
caffeinate -i .venv/bin/python -m analisis_sensibilidad.parametros pi        # los 4 valores de π
caffeinate -i .venv/bin/python -m analisis_sensibilidad.parametros km        # los 4 valores del costo por km
caffeinate -i .venv/bin/python -m analisis_sensibilidad.parametros almacenamiento   # los 4 factores del almacenamiento
.venv/bin/python -m analisis_sensibilidad.parametros pi --valores 4600       # un valor
.venv/bin/python -m analisis_sensibilidad.parametros km --solo-resumen       # rehace tablas y gráfico
```

**Todas las corridas de un parámetro tienen que hacerse en el mismo computador**, incluido el valor actual: con la tolerancia del 1% y otra versión de Gurobi los resultados no se reproducen exactamente (como pasó con λ).

- **En el Mac de Florencia** el valor actual de π y del costo por km es la misma corrida que el inventario al 10% (`resultados/referencia/metodologia_10.csv`, mismo diseño). Basta con correr los otros 3 valores; por ejemplo, `--valores 1150 4600 11500`. Lo mismo vale para el almacenamiento con factor ×1 (`--valores 0.5 1.5 2`).
- **En otro computador** hay que correr los 4 valores (la opción por defecto).
- Si no existe el archivo propio del valor actual, el resumen usa el del paso 3 y lo indica en la columna `origen`.

**Qué hay que saber para leerlo:**

- **Costo a precio actual.** Si π sube, el costo sube aunque la operación sea la misma, solo porque cada faltante se valoriza más caro. Para separar las dos cosas, el resumen agrega `costo_a_precio_actual`: la operación de cada corrida valorizada con el valor actual del parámetro (y `costo_a_precio_actual_vs_actual`, el cambio porcentual). El gráfico usa ese costo. En el almacenamiento, el valor es un factor sobre los dos costos; como el costo de almacenamiento es lineal en el factor, a precio actual es ese costo dividido por el factor.
- **El caso base no cambia de operación** (control comprobado): no decide mirando π ni el costo por km. Con todos los valores tiene exactamente los mismos faltantes, km, visitas y oferta no admitida, y su costo a precio actual es idéntico. Solo cambia cómo se valoriza su costo. Lo mismo con los 4 factores del almacenamiento (corrida del 2026-11-16): mismos faltantes, km, visitas y oferta no admitida, y el mismo costo a precio actual. La metodología, en cambio, sí se adapta (en una prueba de la semana 0: con π = 11.500 baja los faltantes de 102 a 47; con 1.290 por km baja los km de 1.274 a 1.131).
- **π también castiga no cumplir el mínimo del domingo,** así que al subirlo el modelo se aferra más a ese mínimo. **λ queda fijo** en 2.000.000, así que al subir π la equidad pesa relativamente menos.
- **Las zonas y las rutas no cambian con el costo por km:** las zonas están guardadas y las rutas de Held–Karp son las más cortas. Cambian cuántas veces se visita cada hospital y cuánto se lleva.

**Archivos del almacenamiento:** `resultados/referencia/almacenamiento/` (una fila por semana; el factor va en `factor_almacenamiento`), `resultados/resumen_almacenamiento_referencia.csv`, `resultados/semanal_almacenamiento_referencia.csv` y `resultados/evolucion_almacenamiento_referencia.png`.

## Resultados de π

**Estado:** caso base y metodología corridos (Florencia, 2026-11-16; Mac de 8 núcleos, gurobipy 13.0.3; log en `corrida_pi.log`). π = 2.300 es la corrida del paso 3 (`resultados/referencia/metodologia_10.csv`, mismo diseño y mismo computador). En los 3 valores nuevos, los 52 calendarios y los modelos de cantidades de las 52 semanas cumplieron la tolerancia del 1%. Tiempo medio por semana: 56 s con 1.150, ~270 s con 4.600 y ~255 s con 11.500 (con π alto Gurobi tarda más en cerrar la brecha; algunas semanas pasaron de 15 minutos).

Año simulado, entorno de referencia, promedio semanal. `resultados/resumen_pi_referencia.csv`:

| | 1.150 | 2.300 (actual) | 4.600 | 11.500 |
|---|---:|---:|---:|---:|
| **Metodología:** costo operacional | 1.879.181 | 2.165.097 | 2.549.952 | 3.027.537 |
| Costo a precio actual (π = 2.300) | 2.063.646 | 2.165.097 | 2.400.938 | 2.636.714 |
| Costo a precio actual frente al actual | −4,7% | — | +10,9% | +21,8% |
| Almacenamiento (banco + hospitales) | 869.419 | 1.112.179 | 1.467.646 | 1.755.605 |
| Transporte | 825.297 | 801.528 | 784.252 | 783.376 |
| Unidades faltantes por semana | 160,4 | 109,3 | 64,8 | 42,5 |
| Servicio de la red | 96,5% | 97,6% | 98,6% | 99,1% |
| San José de Maipo | 98,1% | 98,7% | 99,3% | 99,5% |
| Peor hospital (Calvo Mackenna) | 93,9% | 95,1% | 96,5% | 97,4% |
| Brecha (red − peor hospital, puntos) | 4,6 | 4,0 | 3,0 | 2,3 |
| Inventario medio al cierre del domingo | 291 | 354 | 422 | 479 |
| **Caso base:** costo operacional | 2.326.495 | 2.751.906 | 3.602.729 | 6.155.198 |
| Servicio de la red | 91,9% | 91,9% | 91,9% | 91,9% |
| **Metodología frente al caso base:** costo | −19,2% | −21,3% | −29,2% | −50,8% |
| Servicio (puntos) | +4,6 | +5,7 | +6,7 | +7,2 |

**Lectura:**
- **La metodología se adapta a π y el caso base no.** Al subir π, la metodología guarda más inventario en los hospitales (almacenamiento ×2 entre 1.150 y 11.500) para faltar menos: los faltantes bajan de 160 a 42 unidades por semana y el servicio sube de 96,5% a 99,1%. El caso base hace exactamente lo mismo con todos los valores; solo se valoriza más caro.
- **La ventaja frente al caso base crece con π:** de −19% (π = 1.150) a −51% (π = 11.500) en costo, y de +4,6 a +7,2 puntos de servicio. Con cualquier valor la metodología es más barata y atiende más.
- **La equidad mejora al subir π** aunque λ queda fijo: el peor hospital (siempre Calvo Mackenna) sube de 93,9% a 97,4% y la brecha con la red baja de 4,6 a 2,3 puntos. Responde la pregunta del profesor (comentario 5).
- **El servicio tiene rendimientos decrecientes:** duplicar π (2.300 → 4.600) sube el servicio 1,0 punto y cuesta +10,9% a precio actual; quintuplicarlo (11.500) sube 1,5 puntos y cuesta +21,8%. Bajarlo a la mitad ahorra 4,7% y pierde 1,1 puntos.
- **Por qué con π = 1.150 el costo a precio actual sale menor que con 2.300:** la comparación deja fuera dos cosas que el modelo con π = 2.300 sí considera: el mínimo del domingo (con 1.150 queda un déficit de 128 unidades contra 89) y el término de equidad λ. Si se suma el déficit del domingo valorizado a 2.300, las dos corridas quedan a −0,4%, dentro de la tolerancia del 1%. O sea, no es que 2.300 decida "mal", sino que la operación semanal no muestra todo lo que el modelo está cuidando.
- **El transporte casi no se mueve** (−5% entre 1.150 y 11.500, de 149 a 145 visitas por semana): la metodología responde a π sobre todo con cantidades, no con más viajes.
- **En el gráfico,** la diferencia de la metodología frente a π = 2.300 se mantiene todo el año y se agranda en las semanas de poca oferta (≈ 30 a 47); las líneas del caso base son cero (la operación no cambia).

**Alcance:** igual que el inventario: una trayectoria anual en el entorno de referencia, una realización por valor, diferencias descriptivas.

**Archivos:** `resultados/referencia/pi/` y `resultados/referencia/km/` (una fila por semana; el valor del parámetro va en `valor_pi` o `valor_costo_km`), `resultados/resumen_pi_referencia.csv`, `resultados/resumen_km_referencia.csv`, `resultados/semanal_*` y `resultados/evolucion_pi_referencia.png`, `resultados/evolucion_km_referencia.png`.

## Resultados del costo por km

**Estado:** caso base y metodología corridos (José Ignacio, 2026-11-16; Mac M5 de 10 núcleos, gurobipy 12.0.3; log en `corrida_km.log`). Como es otro computador, se corrieron los 4 valores, incluido el actual (645), y las comparaciones son entre corridas de este mismo equipo. **Control:** la corrida con 645 da un costo de 2.165.247 por semana, a 0,01% de la del paso 3 en el Mac de Florencia (2.165.097), y un servicio de 97,61% contra 97,61%. En los 4 valores, los 52 calendarios y los modelos de cantidades de las 52 semanas cumplieron la tolerancia del 1%. Las 4 corrieron en paralelo; el tiempo medio por semana sube con el costo por km: 71 s (323), 232 s (645), 407 s (968) y 554 s (1.290), con semanas de hasta 15 a 25 minutos en la época de poca oferta.

Año simulado, entorno de referencia, promedio semanal. `resultados/resumen_km_referencia.csv`:

| | 323 | 645 (actual) | 968 | 1.290 |
|---|---:|---:|---:|---:|
| **Metodología:** costo operacional | 1.752.464 | 2.165.247 | 2.545.370 | 2.912.534 |
| Costo frente al actual | −19,1% | — | +17,6% | +34,5% |
| Costo a precio actual (645 por km) | 2.175.014 | 2.165.247 | 2.169.636 | 2.179.088 |
| Costo a precio actual frente al actual | +0,5% | — | +0,2% | +0,6% |
| Transporte | 423.863 | 804.425 | 1.126.039 | 1.466.892 |
| Participación del transporte en el costo | 24% | 37% | 44% | 50% |
| Km por semana | 1.312 | 1.247 | 1.163 | 1.137 |
| Visitas por semana | 149,9 | 147,3 | 143,5 | 141,7 |
| Almacenamiento (banco + hospitales) | 1.080.953 | 1.110.183 | 1.152.202 | 1.171.473 |
| Unidades faltantes por semana | 107,7 | 109,0 | 116,1 | 119,2 |
| Servicio de la red | 97,6% | 97,6% | 97,5% | 97,4% |
| San José de Maipo | 98,5% | 98,9% | 98,3% | 98,2% |
| Peor hospital (Calvo Mackenna) | 95,0% | 95,0% | 94,9% | 94,9% |
| **Caso base:** costo operacional | 2.269.618 | 2.751.906 | 3.235.692 | 3.717.981 |
| Costo frente al actual | −17,5% | — | +17,6% | +35,1% |
| Servicio de la red | 91,9% | 91,9% | 91,9% | 91,9% |
| **Metodología frente al caso base:** costo | −22,8% | −21,3% | −21,3% | −21,7% |
| Servicio (puntos) | +5,8 | +5,7 | +5,6 | +5,5 |

**Lectura:**
- **La conclusión principal no depende del costo por km:** con la mitad o el doble del valor actual, la metodología cuesta entre 21% y 23% menos que el caso base y atiende 5,5 a 5,8 puntos más de demanda.
- **El costo por km sí mueve el costo total, casi en proporción al peso del transporte:** duplicarlo sube el costo de la metodología 34,5% (el del caso base, 35,1%); bajarlo a la mitad lo reduce 19,1%. Es el parámetro con más efecto directo sobre el costo, porque el transporte es ~37% del costo de la metodología.
- **La metodología se adapta, pero poco, y casi sin perder servicio.** Con el km más caro recorre menos (de 1.312 a 1.137 km por semana, −13%) y visita menos (150 a 142 visitas), llevando más por visita: el almacenamiento en hospitales sube ~9% y los faltantes, de 108 a 119 por semana. El servicio de la red solo baja de 97,6% a 97,4%, y San José de Maipo y el peor hospital quedan en 98% y 95% con todos los valores.
- **El caso base no se adapta** (control): con todos los valores hace exactamente las mismas 154 visitas y 1.498 km; solo se valoriza más caro. Por eso, al subir el km, su costo sube algo más que el de la metodología.
- **El valor actual es el que mejor opera a su propio precio,** como debe ser: valorizadas a 645 por km, las otras tres corridas quedan entre 0,2% y 0,6% más caras. Son diferencias menores que la tolerancia del 1%, o sea que la operación óptima cambia poco dentro de este rango: la solución es robusta al costo por km.
- **La equidad no cambia:** λ queda fijo y el transporte encarecido no lleva al modelo a sacrificar a San José de Maipo (98,2% a 98,9%), a diferencia de lo que pasaba sin λ.
- **En el gráfico,** la diferencia semanal de la metodología a precio actual oscila en torno a cero (±50.000 UM, ruido de la tolerancia), sin tendencia en el año; el servicio baja un poco más en algunas semanas de poca oferta (≈ 29 a 40). Las líneas del caso base son cero.

**Alcance:** igual que los otros parámetros: una trayectoria anual en el entorno de referencia, una realización por valor, diferencias descriptivas. Estas corridas son de otro computador que las de π e inventario, así que se comparan entre sí y no con las de esos parámetros.

## Resultados del almacenamiento

**Estado:** caso base y metodología corridos (2026-11-16 al 25; Windows, i7-1255U, Gurobi 10.0.3), los 4 factores en el mismo computador. Con ×1 el costo es 2.166.290 por semana, a 0,06% del paso 3. **El ×0,5 de la metodología tiene 47 de 52 semanas (0 a 46)**; se completa con `--valores 0.5` (sigue desde la semana 47). Con ×1, ×1,5 y ×2 los 52 calendarios cumplieron la tolerancia del 1%; con ×0,5, 37 de 47 (las otras 10 quedaron con gap de 1,0% a 4,4% por el límite de 1 h).

Promedio semanal, `resultados/resumen_almacenamiento_referencia.csv`:

| | ×0,5* | ×1 (actual) | ×1,5 | ×2 |
|---|---:|---:|---:|---:|
| **Metodología:** costo operacional | 1.670.100 | 2.166.290 | 2.496.403 | 2.762.287 |
| Inventario medio al cierre del domingo | 431 | 352 | 304 | 272 |
| Unidades faltantes por semana | 69,2 | 110,4 | 155,4 | 202,3 |
| Servicio de la red | 98,5% | 97,6% | 96,6% | 95,6% |
| Peor hospital (Calvo Mackenna) | 96,1% | 95,1% | 93,7% | 92,3% |
| **Caso base:** servicio de la red | 91,9% | 91,9% | 91,9% | 91,9% |
| **Metodología frente al caso base:** costo | −27,0% | −21,3% | −22,5% | −25,1% |
| Servicio (puntos) | +6,6 | +5,7 | +4,7 | +3,7 |

\* Semanas 0 a 46, comparado con el caso base en las mismas semanas. En los factores completos, el promedio de esas 47 semanas difiere menos de 0,1% en costo del de las 52.

**Lectura:** la metodología le gana al caso base con todos los factores. Ajusta cuánto guarda según el precio: con almacenamiento más caro guarda menos y acepta más faltantes (efecto inverso al de π). El caso base no cambia de operación; solo se valoriza más caro.

## Vida útil

Prometida en el Informe 2 (pág. 15): correr las otras interpretaciones de "5 días". Con vida útil L, una unidad entra con edad 0, se usa con edad 0 a L−1 y se bota al cumplir L.

- **6 días:** la interpretación "0 a 5" (un día más de uso).
- **4 días:** la lectura de "1 a 5" que cambia algo: la unidad llega con un día ya gastado. Si "1 a 5" solo renumera las edades, es el mismo modelo que hoy.

```bash
caffeinate -i .venv/bin/python -m analisis_sensibilidad.parametros vida_util --valores 4 6   # en el Mac de Florencia
caffeinate -i .venv/bin/python -m analisis_sensibilidad.parametros vida_util                 # en otro computador (los 3)
```

**Qué hay que saber para leerlo:**

- **No hay costo a precio actual:** la vida útil no es un precio, así que se compara el costo directo.
- **Hoy casi no hay vencimientos** (0,02 unidades por semana en la metodología, 0 en el caso base): rechazar oferta no cuesta nada y el modelo prefiere no admitir antes que dejar vencer. El efecto se espera en la **oferta no admitida** y en los faltantes. El resumen agrega `edad_media_final`, la edad media del inventario al cierre del domingo (hoy ~1 día: el inventario rota rápido).
- **El caso base no decide mirando la vida útil** (sus niveles son fijos), pero puede botar más unidades con 4 días.

### Resultados de vida útil

**Estado:** caso base y metodología corridos (Florencia, 2026-11-16; Mac de 8 núcleos, gurobipy 13.0.3; log en `corrida_vida_util.log`). 5 días es la corrida del paso 3 (mismo diseño y computador). Con 4 y 6 días, los 52 calendarios y los modelos de cantidades cumplieron la tolerancia del 1%. Tiempo medio por semana: 80 s con 4 días y 128 s con 6.

Año simulado, entorno de referencia, promedio semanal. `resultados/resumen_vida_util_referencia.csv`:

| | 4 días | 5 días (actual) | 6 días |
|---|---:|---:|---:|
| **Metodología:** costo operacional | 2.165.488 | 2.165.097 | 2.170.022 |
| Costo frente al actual | +0,02% | — | +0,2% |
| Unidades vencidas por semana | 0,98 | 0,02 | 0 |
| Oferta no admitida | 16,3% | 16,3% | 16,3% |
| Unidades faltantes por semana | 111,3 | 109,3 | 109,4 |
| Servicio de la red | 97,6% | 97,6% | 97,6% |
| San José de Maipo | 98,5% | 98,7% | 98,6% |
| Peor hospital (Calvo Mackenna) | 95,0% | 95,1% | 95,0% |
| Edad media al cierre del domingo (días) | 1,08 | 1,08 | 1,08 |
| **Caso base:** costo operacional | 2.751.906 | 2.751.906 | 2.751.906 |
| Servicio de la red | 91,9% | 91,9% | 91,9% |

**Lectura:**
- **La vida útil entre 4 y 6 días no cambia los resultados.** Las diferencias de la metodología (costo ±0,2%, servicio ±0,05 puntos) están dentro de la tolerancia del 1% de Gurobi; en el gráfico, las líneas oscilan alrededor de cero sin tendencia (±60.000 UM y ±0,5 puntos en semanas sueltas).
- **El caso base es idéntico con los tres valores:** no le vence ninguna unidad ni con 4 días.
- **Por qué:** el producto rota rápido. El inventario del domingo tiene en promedio ~1 día de edad (también con cualquier inventario y cualquier π), muy lejos de los 4 días. Además, rechazar oferta no cuesta nada, así que el modelo no admite lo que no alcanza a usar. Con 4 días, lo único que aparece es ~1 unidad vencida por semana (1.400 UM).
- **Para el informe:** el supuesto de cómo se cuenta la vida útil ("0 a 4", "1 a 5" o "0 a 5") no condiciona las conclusiones. Si se quisiera ver dónde empieza a pesar, habría que probar 2 o 3 días, que ya no corresponden a ninguna interpretación de "5 días".

**Archivos:** `resultados/referencia/vida_util/` (el valor va en `valor_vida_util`), `resultados/resumen_vida_util_referencia.csv`, `resultados/semanal_vida_util_referencia.csv` y `resultados/evolucion_vida_util_referencia.png`.

## Tamaño de la flota

**Qué se mueve:** el número de vehículos, todos de 143 unidades (4, **5**, 6 y 7). La flota se cambia en memoria con `horizonte_rodante.con_flota`, sin tocar `datos/flota.csv`. El resto del diseño es el de la sección "Diseño": año simulado, 52 semanas encadenadas, entorno de referencia, misma semilla por semana, 30 escenarios, λ = 2.000.000 e inventario al 10%.

- **Zonas de la metodología:** se arman para cada K con `codigo/zonas.generar_zonas` (`METODOLOGIA.md` §6) y se guardan en `resultados/referencia/flota/zonas_<K>.json`. Con K = 5 se usan las oficiales, que son las mismas que da el generador.
- **Caso base:** arma sus propias zonas por camión y su β es la capacidad de la flota dividida por la capacidad de los hospitales, así que también reacciona a K (rellena más con más vehículos).
- **El modelo no tiene costo fijo por vehículo.** El resumen agrega `ahorro_anual_vs_actual` (52 semanas) y `ahorro_anual_por_vehiculo`, para compararlos con lo que cuesta un vehículo.
- Todo se corrió en el Mac de Sebastián (4 núcleos), incluido K = 5, el 2026-11-16 y 17. La metodología tardó entre ~80 s y ~770 s por semana, más con K = 4 y en las semanas de fin de año; ~15 h en total.

```bash
caffeinate -i python3 -m analisis_sensibilidad.parametros flota            # los 4 valores
python3 -m analisis_sensibilidad.parametros flota --solo-resumen           # rehace tablas y gráfico
```

### Resultados (52 semanas, promedio por semana)

**Metodología (λ = 2.000.000)**

| Vehículos | Costo operacional | vs. 5 | Servicio red | San José de Maipo | Peor hospital (Calvo Mackenna) | Faltantes | km |
|---|---|---|---|---|---|---|---|
| 4 | 2.449.183 | +13,0% | 87,5% | 90,8% | 81,5% | 572 | 1.109 |
| **5** | **2.166.947** | — | 97,6% | 98,7% | 95,0% | 110 | 1.247 |
| 6 | 2.194.452 | +1,3% | 98,0% | 98,8% | 95,8% | 90 | 1.268 |
| 7 | 2.294.413 | +5,9% | 98,1% | 98,9% | 95,9% | 89 | 1.398 |

**Caso base**

| Vehículos | Costo operacional | vs. 5 | Servicio red | Peor hospital (Calvo Mackenna) |
|---|---|---|---|---|
| 4 | 3.529.040 | +28,2% | 81,4% | 65,4% |
| **5** | 2.751.906 | — | 91,9% | 76,9% |
| 6 | 2.813.523 | +2,2% | 96,4% | 84,8% |
| 7 | 3.169.749 | +15,2% | 98,4% | 90,1% |

**Diferencias pareadas semana a semana frente a 5 vehículos (metodología)**

| Vehículos | Costo por semana | IC95% | Semanas más barato que 5 | Servicio |
|---|---|---|---|---|
| 4 | +282.236 | [+223.134, +341.339] | 6 de 52 | −10,1 puntos (peor las 52 semanas) |
| 6 | +27.506 | [+11.137, +43.874] | 12 de 52 | +0,4 puntos (mejor en 42) |
| 7 | +127.466 | [+109.584, +145.348] | 2 de 52 | +0,5 puntos (mejor en 41) |

Las 52 semanas de los cuatro K tienen el calendario dentro de la tolerancia del 1%.

**Lectura:**

- **Con la metodología, 5 vehículos es el mejor tamaño en costo.** Bajar a 4 deteriora fuerte el servicio y subir a 6 o 7 no se paga, ni siquiera sin contar el costo de los vehículos.
- **4 vehículos no alcanzan:** la flota queda en 572 unidades por día contra ~651 de demanda media, y las zonas al 106–120% de la capacidad de su vehículo. El servicio cae ~10 puntos todas las semanas y el costo sube 13%, porque los faltantes se multiplican por cinco.
- **6 y 7 vehículos casi no mejoran el servicio y cuestan más,** aunque el modelo no cobra por tener un vehículo. Con zonas fijas, más vehículos significa zonas más chicas y más viajes separados desde el banco (con 7, ~150 km más por semana), y con más capacidad se despacha más y sube el holding. El extra en el año es de 1,4 M con 6 y 6,6 M con 7, sin el costo de los vehículos. Los ~90 faltantes que quedan con 6 y 7 no los causa la flota.
- **El caso base reacciona mucho más a la flota** (de 92% a 98% de servicio entre 5 y 7), porque su β crece con la capacidad, pero paga mucho más holding.
- **Con la misma flota, la metodología es más barata y da mejor servicio que el caso base en todos los K.**
- **Matiz:** el resultado depende de las zonas fijas, que impiden que un vehículo extra ayude a otras zonas.

**Archivos:** `resultados/referencia/flota/` (un CSV por política y K, con el número de vehículos en `vehiculos`, y las zonas de cada K), `resultados/resumen_flota_referencia.csv`, `resultados/semanal_flota_referencia.csv`, `resultados/evolucion_flota_referencia.png` y el log `corrida_flota.log`.

# Inventario inicial y final

## Qué se mueve

Un mismo porcentaje de la capacidad define dos cosas (`inventario_inicial_banco_factor` e `inventario_inicial_hospital_factor`, hoy 10%):

- **Inventario inicial:** con cuánto parte el primer lunes (`modelo_comun.inventario_inicial`). Con horizonte rodante pesa solo en la semana 1; desde la semana 2 cada semana hereda el inventario real del domingo anterior.
- **Mínimo del domingo:** cuánto tiene que quedar al cierre de cada semana (`modelo_comun.minimos_terminales`). Se exige todas las semanas; si no se cumple, se paga π por unidad que falta.

Se mueven juntos (inicial = final) y con el mismo porcentaje en el banco y en los hospitales. El factor se cambia **solo en memoria**: `datos/parametros.csv` no se toca, porque de él dependen los resultados publicados y las huellas del análisis de riesgos.

## Diseño

| | |
|---|---|
| Porcentajes | 0%, 5%, 10% (actual), 15% y 20% |
| Horizonte | Año simulado, 52 semanas encadenadas |
| Entorno | Referencia (oferta y demanda sin mover) |
| Políticas | Metodología (zonas + Held–Karp, λ = 2.000.000 en calendario y cantidades) y caso base |
| Resto | Igual que el análisis de riesgos: mismas realizaciones, misma semilla por semana, 30 escenarios (1 en el caso base), mismas zonas (`analisis_riesgos/resultados/simulado/zonas.json`) |

Todas las corridas ven la misma oferta y demanda, así que la comparación entre porcentajes es pareada.

## Cómo correrlo

Desde la raíz del repo, con el computador enchufado y la tapa abierta:

```bash
caffeinate -i .venv/bin/python -m analisis_sensibilidad.inventario
```

Corre las 10 combinaciones (5 porcentajes × 2 políticas) y al final arma las tablas y el gráfico. El caso base tarda ~40 s por porcentaje; la metodología, ~1 h por porcentaje (~50 a 70 s por semana en un Mac de 8 núcleos), o sea ~5 h en total. Guarda cada semana apenas termina: si se corta, se vuelve a lanzar y sigue donde quedó.

Otras opciones (equivalen a `python -m analisis_sensibilidad.parametros inventario ...`):

```bash
.venv/bin/python -m analisis_sensibilidad.inventario --politicas caso_base            # solo caso base
.venv/bin/python -m analisis_sensibilidad.inventario --factores 0.25 0.30             # agregar porcentajes
.venv/bin/python -m analisis_sensibilidad.inventario --procesos 2                     # en paralelo
.venv/bin/python -m analisis_sensibilidad.inventario --solo-resumen                   # rehace tablas y gráfico
```

El resumen incluye siempre los 5 porcentajes del plan; si se agregan otros con `--factores`, se suman a esos.

## Archivos

| Archivo | Qué contiene |
|---|---|
| `parametros.py` | El script (inventario, π, costo por km, vida útil y flota). |
| `inventario.py` | Atajo de `parametros.py inventario`. |
| `corrida_metodologia.log` | Log de la corrida (2026-11-15 y 16), sin las líneas de licencia de Gurobi. |
| `corrida_vida_util.log` | Log de la metodología y el caso base con vida útil de 4 y 6 días (2026-11-16), sin las líneas de licencia de Gurobi. |
| `corrida_pi.log` | Log de la metodología con π = 1.150, 4.600 y 11.500 (2026-11-16), sin las líneas de licencia de Gurobi. |
| `resultados/referencia/<política>_<porcentaje>.csv` | Una fila por semana: KPIs, desglose de costos, demanda y faltante por hospital, inventario inicial y final, y estado final por edad. |
| `resultados/resumen_referencia.csv` | Una fila por política y porcentaje: costo operacional y su desglose (almacenamiento en banco y hospitales, faltantes, transporte, vencimientos), servicio de la red y de San José de Maipo, unidades vencidas, oferta no admitida, déficit y penalización del domingo, peor hospital y control de resolución. `costo_vs_actual` es el costo frente al 10% de la misma política. |
| `resultados/semanal_referencia.csv` | Los KPIs principales semana a semana, para todas las corridas juntas. |
| `resultados/evolucion_referencia.png` | Diferencia semana a semana frente al 10%, en costo y servicio, una línea por porcentaje. |

**Cómo leer el gráfico:** se grafica la diferencia frente al 10% y no el valor, porque la estacionalidad mueve el costo semanal mucho más que el inventario. El 10% es la línea cero. Si las otras líneas se juntan con el cero después de unas semanas, el efecto del inventario inicial se diluye; si se quedan separadas todo el año, la diferencia viene del mínimo del domingo.

## Estado

- **Caso base y metodología: corridos** (Florencia, 2026-11-15 y 16; Mac de 8 núcleos, gurobipy 13.0.3; log en `corrida_metodologia.log`).
- **Control del caso base:** con el 10% reproduce exactamente la corrida de referencia del análisis de riesgos (`analisis_riesgos/resultados/simulado/referencia/caso_base.csv`) en todos los KPIs, como corresponde porque no usa Gurobi.
- **Control de la metodología:** en los 5 porcentajes, los 52 calendarios y los modelos de cantidades de las 52 semanas cumplieron la tolerancia del 1%. El tiempo medio por semana sube con el porcentaje: 24 s (0%), 65 s (5%), 93 s (10%), 111 s (15%) y ~90 s (20%).

## Resultados

Año simulado, entorno de referencia, promedio semanal. `resultados/resumen_referencia.csv`:

| | 0% | 5% | 10% (actual) | 15% | 20% |
|---|---:|---:|---:|---:|---:|
| **Metodología:** costo operacional | 2.034.599 | 2.089.186 | 2.165.097 | 2.253.938 | 2.336.257 |
| Costo frente al 10% | −6,0% | −3,5% | — | +4,1% | +7,9% |
| Almacenamiento en hospitales | 889.702 | 961.180 | 1.049.828 | 1.120.562 | 1.172.503 |
| Costo de faltantes | 309.306 | 274.408 | 251.363 | 236.060 | 229.823 |
| Servicio de la red | 97,1% | 97,4% | 97,6% | 97,8% | 97,8% |
| San José de Maipo | 98,2% | 98,5% | 98,7% | 98,7% | 98,6% |
| Peor hospital (Calvo Mackenna) | 94,5% | 94,6% | 95,1% | 95,3% | 95,5% |
| **Caso base:** costo operacional | 2.438.263 | 2.582.906 | 2.751.906 | 2.929.927 | 3.114.674 |
| Costo frente al 10% | −11,4% | −6,1% | — | +6,5% | +13,2% |
| Servicio de la red | 91,4% | 91,7% | 91,9% | 92,0% | 92,0% |
| **Metodología frente al caso base:** costo | −16,6% | −19,1% | −21,3% | −23,1% | −25,0% |
| Servicio (puntos) | +5,7 | +5,6 | +5,7 | +5,8 | +5,8 |

**Lectura:**
- **La conclusión principal no depende del supuesto:** con cualquier porcentaje, la metodología cuesta entre 17% y 25% menos que el caso base y atiende ~5,7 puntos más de demanda. La ventaja crece con el porcentaje, porque el caso base guarda el mínimo en el banco toda la semana.
- **El costo sí depende del porcentaje:** cada 5 puntos mueven el costo de la metodología ~3,5% a 4% y el del caso base ~6%. Es sobre todo almacenamiento: más mínimo el domingo es más inventario que se paga. En la metodología, una parte se compensa con menos faltantes.
- **El servicio casi no cambia:** en la metodología va de 97,1% (0%) a 97,8% (20%); en el caso base, de 91,4% a 92,0%. San José de Maipo queda entre 98% y 99% con todos los porcentajes.
- **El efecto del inventario inicial no se ve; lo que pesa es el mínimo del domingo.** En el gráfico, las líneas no se juntan con la del 10% después de las primeras semanas: se quedan separadas todo el año. En la metodología, las primeras 4 semanas se alejan del 10% un poco más que el resto (por ejemplo, −149.000 contra −129.000 UM con 0%), pero la mayor parte de la diferencia se mantiene. Solo se acercan en las semanas de poca oferta (≈ 35 a 45), cuando todas las corridas quedan con poco inventario.
- **Sin mínimo (0%), el modelo sigue dejando inventario:** la metodología cierra el domingo con ~181 unidades en promedio (353 con el 10%), porque le conviene para la semana siguiente.

**Alcance:** es una trayectoria anual en un entorno (referencia), con una realización por porcentaje. Las diferencias son descriptivas. Con la tolerancia del 1%, las diferencias semanales chicas pueden venir de que Gurobi eligió calendarios distintos de costo parecido.
