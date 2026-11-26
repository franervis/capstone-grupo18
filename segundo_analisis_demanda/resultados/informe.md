# Análisis de riesgos con λ = 2.000.000

Estado: **COMPLETO**.

Se generaron dos trayectorias nuevas de 52 semanas, con las distribuciones vigentes del proyecto y semillas separadas para realidad y pronósticos. Cada política hereda cantidades y edades entre semanas. Solo el primer lunes de cada trayectoria parte del 10% de las capacidades. Se conservan zonas, rutas Held–Karp, 30 escenarios internos y tolerancia del 1%. λ se aplica al calendario y a los siete modelos diarios de cantidades. No se modificaron oferta y demanda en ±10%.

## Clasificación después de simular

Se clasificaron las 104 semanas por el fill rate de red de la metodología: P20 = 96,45% y P80 = 98,74%. Desfavorables: 21; neutras: 62; favorables: 21. Los empates conservan la misma etiqueta. Las clases son relativas al desempeño de esta muestra; no son niveles clínicos ni sucesos con probabilidad anual del 20%.

El caso base recibe las mismas realizaciones y conserva las etiquetas de la metodología. La comparación global utiliza todas las semanas. La comparación por clases está condicionada al servicio de la metodología y describe cómo se comporta el caso base en esas mismas semanas.

## Costo y servicio

El costo operacional excluye las penalizaciones terminal y matemática de equidad. El servicio semanal medio promedia 104 porcentajes; el servicio acumulado pondera por demanda.

| Clase | Semanas | Costo base | Costo metodología | Ahorro | Servicio base | Servicio metodología |
|---|---:|---:|---:|---:|---:|---:|
| Total | 104 | 2.720.448 | 2.160.623 | 20,58% | 92,15% | 97,65% |
| Desfavorable | 21 | 2.767.204 | 2.182.097 | 21,14% | 91,12% | 95,24% |
| Neutro | 62 | 2.735.034 | 2.150.026 | 21,39% | 92,13% | 97,98% |
| Favorable | 21 | 2.630.626 | 2.170.436 | 17,49% | 93,23% | 99,08% |

La metodología tiene menor costo en 104 semanas, mayor servicio en 104 e inferior servicio en 0. Las diferencias son pareadas por trayectoria y semana.

En el conjunto completo, la metodología reduce el costo medio en 20,58% respecto del caso base; la diferencia de servicio es +5,50 puntos porcentuales. El servicio acumulado por demanda es 97,64% frente a 92,13%. El peor hospital de la metodología es Hospital Calvo Mackenna, con 94,37%; esta medida complementa el promedio de red.

Los meses con menor servicio medio son septiembre: 96,05%; julio: 96,84%; noviembre: 97,05%. Entre septiembre y noviembre se concentran 13 de las 21 semanas clasificadas como desfavorables. Las clases se asignan por el resultado de cada semana, conservando la variación dentro de un mismo mes; los meses agrupan según la fecha del lunes.

![Evolución semanal](evolucion_costo_servicio.png)

![Clases por servicio y relación con el costo](clasificacion_servicio_costo.png)

## Equidad y cola desfavorable

| Política y grupo | Peor hospital | Servicio peor | Promedio 3 peores | Brecha | SJM | SJM sin atención |
|---|---|---:|---:|---:|---:|---:|
| Caso base, total | Hospital Calvo Mackenna | 75,73% | 81,27% | 24,27 pp | 98,91% | 0 |
| Caso base, desfavorable | Hospital Calvo Mackenna | 70,49% | 78,57% | 29,51 pp | 99,22% | 0 |
| Metodología con λ, total | Hospital Calvo Mackenna | 94,37% | 96,00% | 4,72 pp | 98,75% | 0 |
| Metodología con λ, desfavorable | Hospital Calvo Mackenna | 87,61% | 91,82% | 10,65 pp | 98,26% | 0 |

En Hospital Calvo Mackenna, la metodología registra 25 semanas bajo 90%, 4 bajo 80% y una racha máxima de 3 semanas consecutivas bajo 90%. La mejora agregada coexiste con déficits locales, que el promedio de red puede ocultar.

Los umbrales 80%, 90% y 95% son descriptivos. El detalle por hospital incluye semanas bajo cada umbral y rachas, cortadas al cambiar de trayectoria y ante semanas no incluidas en el grupo. La medida del peor hospital se calcula con demanda y faltantes acumulados del grupo, y puede corresponder a hospitales distintos según el grupo.

| Grupo y política | Costo P95 | Costo medio peor 10% | Servicio P05 | Faltantes medios | Vencidos medios | Oferta no admitida |
|---|---:|---:|---:|---:|---:|---:|
| total, Caso base | 2.993.584 | 3.007.039 | 89,83% | 359 | 0 | 20,05% |
| desfavorable, Caso base | 3.054.195 | 3.084.476 | 89,08% | 409 | 0 | 7,45% |
| total, Metodología con λ | 2.352.767 | 2.385.399 | 94,58% | 108 | 0 | 15,23% |
| desfavorable, Metodología con λ | 2.461.749 | 2.493.385 | 93,84% | 219 | 0 | 3,53% |

![San José de Maipo](san_jose_de_maipo.png)

## Control del efecto de λ en el entorno sin perturbaciones

En la primera trayectoria se vuelve a correr λ = 0, en el mismo equipo, con las mismas realizaciones y sorteos internos. Este control se calcula sobre el año completo, independientemente de las clases obtenidas con λ = 2.000.000.

| Período | Semanas | Costo λ = 0 | Costo λ elegido | Cambio costo | Cambio servicio |
|---|---:|---:|---:|---:|---:|
| Año completo | 52 | 2.077.785 | 2.147.791 | 3,37% | +1,30 pp |
| Oferta semanal ≥ demanda | 40 | 2.069.921 | 2.160.768 | 4,39% | +1,28 pp |

En esta trayectoria de control, incorporar λ cambia el servicio del peor hospital de 76,41% a 93,65% y el de San José de Maipo de 76,41% a 98,99%. El cambio observado de costo es 3,37%. Se observa un costo adicional por incorporar la equidad incluso en el conjunto sin perturbaciones. La comparación usa realizaciones y pronósticos comunes, con una única trayectoria de control.

En el detalle hospitalario, 0 hospitales reducen su servicio acumulado en más de un punto porcentual al incorporar λ. Este conteo descriptivo permite revisar cómo se redistribuye el servicio; el archivo `control_lambda_hospitales.csv` conserva los cambios de los 22 hospitales.

Descomposición del costo medio semanal del control (UM):

| Componente | λ = 0 | λ elegido | Diferencia |
|---|---:|---:|---:|
| Transporte | 766.248 | 805.163 | 38.915 |
| Almacenamiento en banco | 70.607 | 60.464 | -10.142 |
| Almacenamiento en hospitales | 835.733 | 1.014.037 | 178.304 |
| Faltantes | 405.198 | 268.127 | -137.071 |
| Vencimientos | 0 | 0 | 0 |
| Total operacional | 2.077.785 | 2.147.791 | 70.006 |

La selección oferta ≥ demanda usa un dato exógeno semanal. Esa holgura agregada puede coexistir con escasez diaria, hospitalaria o restricciones de capacidad. Las diferencias pequeñas deben leerse junto con la tolerancia y los calendarios alternativos; un gap del 1% del objetivo no es un margen de equivalencia del costo operacional observado.

## Sensibilidad del criterio y alcance

Una clasificación secundaria por costo operacional cambia la etiqueta de 52 de las 104 semanas. Se conserva el servicio como criterio principal predefinido. Las dos clasificaciones miden dimensiones distintas; no se combinaron mediante ponderadores elegidos después de observar resultados.

Hay dos trayectorias anuales independientes, con 104 observaciones semanales dependientes por inventario y estacionalidad. Los percentiles y colas describen esta muestra. No se presentan intervalos t con 104 semanas supuestamente iid ni estimaciones precisas del riesgo entre años a partir de solo dos réplicas. El diseño conserva las familias ajustadas con 2022–2024, sin incorporar la mezcla pendiente para Traumatológico.

La variación evaluada es la que generan esas distribuciones, con los supuestos vigentes de independencia entre días y hospitales. No se vuelven a ajustar distribuciones con los resultados ni se interpreta la clasificación relativa como una evaluación de todos los choques posibles. Los porcentajes del experimento anterior ±10% pertenecen a otro diseño; el control pareado con λ = 0 de esta evaluación es la comparación para atribuir los cambios a la política con equidad.

Se ejecutaron 104 semanas de la metodología con λ, 104 del caso base y 52 del control λ = 0. La completitud y tolerancia se verifican antes de clasificar. El manifiesto, las realizaciones diarias y los estados por edad permiten reproducir y reanudar la evaluación.

## Esfuerzo y calidad de resolución

Se completaron 156 calendarios y 1.092 modelos diarios de cantidades con la tolerancia configurada del 1%. El caso base no resuelve modelos de Gurobi. Los controles se refieren a la formulación con zonas fijas y al objetivo que incluye λ; no certifican un margen del 1% del costo operacional observado ni del problema sin zonas.

| Política | Semanas | Tiempo medio (s) | P95 (s) | Máximo (s) | Suma de tiempos (h) |
|---|---:|---:|---:|---:|---:|
| Caso base | 104 | 0 | 0 | 0 | 0,00 |
| Control sin λ | 52 | 124 | 239 | 362 | 1,79 |
| Metodología con λ | 104 | 365 | 959 | 1.535 | 10,53 |

Los tiempos abarcan el calendario y las siete resoluciones diarias de cada semana. Se ejecutaron hasta dos procesos simultáneos; el control puede ejecutarse solo al terminar las trayectorias principales. Las sumas pueden superponerse y no equivalen al tiempo total de reloj ni a un benchmark aislado entre políticas. La prueba de estabilidad que motivó 30 escenarios internos precede a la integración de λ; mantener ese número conserva el diseño del grupo, y su estabilidad con equidad requiere una comprobación adicional para una conclusión general.
