# Dependencia espacial de la demanda hospitalaria

Se analizaron los 1.096 días de 2022–2024 de los 22 hospitales y sus 231 pares.
**No se detectó dependencia espacial global de las variaciones diarias con las
especificaciones evaluadas. Esto no demuestra independencia estadística.**
El estudio es exploratorio, retrospectivo y utiliza las ubicaciones registradas
en el repositorio. No modifica las distribuciones ni los modelos operacionales.

## Resultados principales

Las dos pruebas principales usan demanda ajustada por efectos de año, mes y
día de la semana, con coeficientes propios de cada hospital. Se aplicaron
49.999 permutaciones de las etiquetas de los hospitales y corrección de Holm
para estos dos contrastes, con nivel familiar de 5 %.

| Prueba | Estadístico | p bilateral | p con Holm | Interpretación |
|---|---:|---:|---:|---|
| Mantel: distancia geodésica y disimilitud de las series | 0,0755 | 0,2567 | 0,3234 | No se detecta asociación global entre cercanía y variación conjunta |
| Moran agregado de las variaciones diarias, vecindad simétrica de 4 vecinos | −0,0528 | 0,1617 | 0,3234 | No se detecta asociación espacial global entre vecinos |

En el segundo contraste, el valor esperado por permutación es −1/21 ≈
−0,0476, **no cero**. Por ello, el signo negativo del estadístico observado no
es suficiente para afirmar dispersión espacial.

La correlación de Pearson ajustada media entre pares es 0,0017, con rango
de −0,0864 a 0,1133. El percentil 95 del valor absoluto es 0,0606. La media
es −0,0024 en los 60 pares vecinos y 0,0032 en los 171 no vecinos. Estos son
resúmenes descriptivos, no pruebas individuales de independencia por par.

Las 12 especificaciones de sensibilidad tampoco rechazan al 5 %, con o sin
corrección dentro de su familia. Incluyen las series originales, correlaciones
temporales de Spearman, distancias viales y vecindades de 3 y 5 vecinos.

![Relación entre distancia y correlación, y referencia por permutación](resultados/dependencia_espacial.png)

## Diferencias de nivel y dependencia de las variaciones

Como diagnóstico exploratorio separado, se aplicó Moran a la media histórica
y al coeficiente de variación de cada hospital, con la misma vecindad de 4
vecinos y corrección de Holm para estos dos contrastes:

| Variable | Moran I | p bilateral | p con Holm |
|---|---:|---:|---:|
| Demanda media diaria | −0,2622 | 0,0168 | 0,0335 |
| Coeficiente de variación | −0,1861 | 0,0819 | 0,0819 |

La señal de asociación negativa en las medias indica que hospitales vecinos
tienden a presentar niveles de demanda distintos, bajo esta definición de
vecindad y referencia por permutación. No significa que sus demandas se muevan
juntas ni que existan grupos de demanda sincronizada. Puede relacionarse con
la combinación de establecimientos de diferente tamaño o especialidad, pero
este análisis no identifica esa causa. La señal tiene carácter exploratorio:
la corrección se realiza en la familia de niveles y no en una familia única
con todos los diagnósticos del estudio.

![Ubicación, demanda media y variabilidad de los hospitales](resultados/mapa_hospitales.png)

## Método

1. Se reparan únicamente los nombres con tildes mal codificadas, siguiendo la
   convención del cargador del proyecto. Las fechas se leen como mes/día/año.
   Se verifican 22 series completas y alineadas, sin duplicados, faltantes ni
   demandas negativas. El Centro no se trata como un hospital con demanda.
2. Para cada hospital se estima por mínimos cuadrados una regresión con
   intercepto y efectos categóricos aditivos de año, mes y día de la semana
   (20 coeficientes). El análisis principal utiliza los residuos. No se ajusta
   una tendencia espacial ni se eliminan días extremos. Las series originales
   se conservan como sensibilidad para comprobar que el ajuste no determine
   por sí solo la conclusión.
3. Las distancias principales se calculan por Haversine, con radio terrestre
   de 6.371,0088 km, a partir de las coordenadas disponibles. Como sensibilidad
   se usa la matriz vial del proyecto, simetrizada mediante el promedio de
   ambos sentidos. No se verificaron las coordenadas en una fuente externa.
4. **Mantel:** se calcula Pearson entre las series temporales de cada par.
   Se convierte esa correlación r en disimilitud 1−r y se calcula Spearman
   entre las 231 disimilitudes y distancias geodésicas. Un estadístico positivo
   significa mayor disimilitud a mayor distancia. La sensibilidad cambia
   Pearson temporal por Spearman temporal. No se utilizan los valores p de
   una regresión ordinaria sobre los 231 pares, que no son independientes.
5. **Moran de panel:** se estandariza cada hospital por su media y desviación
   temporal y se centra cada día entre hospitales. Con Z como matriz de esos
   valores y W como vecindad binaria simétrica, se calcula
   `I = (22 / sum(W)) × sum(W * (Z.T @ Z)) / sum(Z**2)`.
   Es el promedio de los Moran diarios ponderado por su dispersión espacial,
   no una prueba de Moran convencional aplicada a una sola media hospitalaria.
   La vecindad une i con j si alguno selecciona al otro entre sus cuatro
   hospitales más cercanos. No se normaliza W por filas. La estandarización
   evita confundir tamaño o escala de variabilidad con sincronización. El
   centrado diario hace que este contraste evalúe patrones locales relativos
   a la red y no un shock uniforme sobre todos los hospitales.
6. Cada permutación reasigna **series completas** a las ubicaciones, usando
   la misma reasignación para todos los días. Conserva la secuencia temporal
   y la dependencia contemporánea de las series. No permuta días ni pares
   individualmente y no interpreta 1.096 × 22 como sitios independientes.
   Los valores p bilaterales se calculan como dos veces la menor cola
   empírica, con corrección `(1 + conteo)/(1 + B)`, truncados en 1. Esta
   convención de colas iguales puede diferir de programas que usan valor
   absoluto o una sola cola. Semilla: 20261124.
7. Se distinguen tres familias de pruebas: dos contrastes principales de
   variaciones diarias, doce sensibilidades y dos diagnósticos de niveles.
   Se informa el p sin ajustar y el p con Holm dentro de cada familia.
   Las especificaciones y familias se establecieron en el script antes de
   examinar la salida de la corrida.

El contraste de Mantel sigue la lógica de permutación de etiquetas de
[scikit-bio](https://scikit.bio/docs/dev/generated/skbio.stats.distance.mantel.html).
La definición de Moran y su referencia por aleatorización se apoyan en
[PySAL/esda](https://pysal.org/esda/stable/user-guide/global_morans_i.html).
La agregación temporal descrita arriba está implementada explícitamente en
este estudio y no se presenta como una función estándar de esas bibliotecas.

## Implicancias y límites

- El resultado respalda mantener provisionalmente el muestreo independiente
  entre hospitales como una simplificación frente a **estos patrones
  espaciales globales**. No valida toda la distribución conjunta ni demuestra
  que el supuesto carezca de consecuencias operacionales.
- La ausencia de rechazo no equivale a una prueba de equivalencia. Solo hay
  22 ubicaciones. Pueden existir relaciones no lineales, asociaciones de
  pares concretos, desfases temporales, patrones espaciales no monótonos o
  dependencia en los extremos que estos estadísticos no detecten.
- La referencia por permutación supone intercambiabilidad de las series
  estandarizadas entre ubicaciones bajo la hipótesis nula. Los hospitales
  no son una muestra aleatoria de sitios y pueden diferir en especialidad,
  área de cobertura y comportamiento de colas. Por eso la inferencia se
  interpreta como diagnóstico exploratorio, no como identificación causal.
- Las coordenadas hospitalarias no son las áreas de residencia de sus
  pacientes. Proximidad entre establecimientos es una aproximación a la
  proximidad geográfica relevante para su demanda.
- Este estudio no prueba independencia entre oferta y demanda, ni entre días.
  La oferta del Centro no es otro punto de demanda en el contraste espacial.
- La varianza histórica de la demanda total es 1,0723 veces la suma de las
  varianzas marginales (1,0582 tras ajustar el calendario). Es una diferencia
  descriptiva: incluso correlaciones pequeñas pueden acumularse en la red.
  No se estimó un intervalo de confianza para ese cociente y no se atribuye
  necesariamente a proximidad espacial.
- Para determinar el efecto sobre faltantes o inventario haría falta una
  sensibilidad operacional con escenarios de dependencia o remuestreo
  conjunto de días. Este estudio no requiere repetir esa simulación y no
  cambia los resultados de riesgos previamente entregados.

## Texto para incorporar al informe

Se evaluó la dependencia espacial de la demanda utilizando los registros
diarios de 2022–2024 de los 22 hospitales y sus coordenadas. Para distinguir
las diferencias de tamaño de las variaciones conjuntas, se analizaron las
correlaciones entre series ajustadas por efectos de año, mes y día de la
semana. El contraste de Mantel entre distancia geodésica y disimilitud de las
series no detectó una asociación espacial global (estadístico de Spearman
= 0,0755; p ajustado por Holm = 0,3234). Tampoco se rechazó la referencia de
aleatoriedad espacial con un índice de Moran agregado de las variaciones
diarias y una vecindad simétrica de cuatro hospitales cercanos (I = −0,0528;
p ajustado = 0,3234). Ambos contrastes utilizaron 49.999 permutaciones de
etiquetas de hospitales, conservando completas sus series temporales. Las
especificaciones alternativas con distancias viales, correlaciones de
Spearman y otras vecindades mantuvieron la conclusión de ausencia de rechazo.
Estos resultados respaldan provisionalmente la independencia entre hospitales
como una simplificación del modelo frente a los patrones espaciales evaluados,
pero no la demuestran ni descartan dependencia en eventos extremos. En un
diagnóstico separado se observó una señal exploratoria de asociación espacial
negativa en los niveles medios de demanda, que indica heterogeneidad entre
hospitales próximos y no sincronización de sus variaciones diarias.

Este párrafo puede incorporarse al final de la subsección **Demanda**, antes
de **Oferta**. En **Cómo los datos condicionan el modelo**, conviene remitir a
estos resultados y mantener explícitas las limitaciones del supuesto de
independencia, en lugar de afirmar que las correlaciones bajas lo demuestran.

## Archivos y reproducción

- `resultados/pruebas.csv`: todos los estadísticos, colas, valores p y familias.
- `resultados/pares_hospitales.csv`: las 231 distancias y correlaciones.
- `resultados/hospitales.csv`: coordenadas y resúmenes por hospital.
- `resultados/resumen.json`: resultados descriptivos, versiones y hashes de
  los tres archivos originales, que permanecen intactos.
- `resultados/dependencia_espacial.png` y `resultados/mapa_hospitales.png`:
  figuras del diagnóstico.

Desde la raíz del repositorio:

```bash
MPLCONFIGDIR=/tmp/capstone-mpl .venv/bin/python -m analisis_espacial.analisis
.venv/bin/python -m unittest analisis_espacial.test_analisis -v
```

Requiere NumPy, pandas y matplotlib. SciPy se utiliza únicamente en una
comprobación independiente del cálculo de Spearman en los tests.
Para una corrida de comprobación sin sobrescribir los resultados:

```bash
MPLCONFIGDIR=/tmp/capstone-mpl .venv/bin/python -m analisis_espacial.analisis --replicas 999 --salida /tmp/espacial-prueba
```

Se verificaron las distancias con un caso conocido, la permutación de sitios
contra Spearman calculado independientemente, Moran contra su fórmula diaria,
la invariancia a cambios de unidad y nivel y la detección de una dependencia
espacial sintética. Los cinco tests pasaron. Ejecución: 24 de noviembre de 2026.
