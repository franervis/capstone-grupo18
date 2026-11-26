# Comparación del caso base con referencias históricas

Evaluación adicional para la entrega final, realizada el 25 de noviembre de
2026. Compara el caso base agnóstico con dos referencias que usan demanda
histórica, sobre **las mismas 104 semanas del segundo análisis de riesgos**.
La metodología con λ = 2.000.000 se toma de sus resultados guardados: no se
vuelve a optimizar ni se altera la definición del caso base oficial.

## Resultados para el informe

| Política | Costo operacional semanal medio (M UM) | Fill rate semanal medio | Peor hospital, fill rate acumulado |
|---|---:|---:|---|
| Caso base agnóstico | 2,720 | 92,15 % | 75,73 % (Calvo Mackenna) |
| P95 histórico, mismas zonas y rutas del agnóstico | 2,562 | 97,72 % | 90,07 % (Lucio Córdova) |
| Variante histórica original, con zonas por demanda | 2,813 | 98,42 % | 97,17 % (Félix Bulnes) |
| Metodología con λ = 2.000.000 | 2,161 | 97,65 % | 94,37 % (Calvo Mackenna) |

El costo operacional suma transporte, almacenamiento, faltantes y
vencimientos, sin incorporar las penalizaciones matemáticas terminal y de
equidad. El fill rate de la red es el promedio de los 104 indicadores
semanales. El peor hospital se identifica sumando demanda y faltantes de
cada hospital sobre las 104 semanas; no es el promedio de los mínimos
semanales ni de los mínimos de cada réplica.

**Hallazgos:**

- Sustituir únicamente los niveles estructurales por el P95 histórico,
  manteniendo las zonas y rutas del agnóstico, reduce el costo un **5,84 %**
  y eleva el servicio **5,57 puntos porcentuales**. El agnóstico no es la
  mejor política simple disponible.
- Frente a esa referencia informada, la metodología reduce el costo un
  **15,65 %**, con fill rate medio de **97,65 % frente a 97,72 %**. No se
  establece equivalencia ni superioridad en servicio: son medias observadas.
  El peor hospital tiene fill rate acumulado de 94,37 % frente a 90,07 %.
- La variante histórica original logra mayor servicio, incluso para su
  peor hospital, pero cuesta más. La metodología reduce el costo un 23,18 %
  frente a ella y presenta menor servicio agregado. No domina a todas las
  referencias en todos los indicadores.

Estos resultados permiten conservar el agnóstico como referencia sin
información histórica y añadir una comparación más exigente. La ventaja de
costo de la metodología persiste, pero la afirmación de mejora simultánea
en costo y servicio debe limitarse al comparador que efectivamente la cumple.

## Diseño

Se usan las realizaciones diarias congeladas en
[`segundo_analisis_demanda/resultados/realizaciones.csv`](../segundo_analisis_demanda/resultados/realizaciones.csv):
dos trayectorias de 52 semanas, inventario inicial del 10 % de las capacidades
y conservación del inventario y sus edades entre semanas. Cada política
mantiene su propio estado, con idénticas condiciones iniciales y realizaciones.

| Referencia | Zonas y rutas | Niveles objetivo | Admisión |
|---|---|---|---|
| Agnóstico | Cercanía y equilibrio por capacidad; vecino más cercano | Fracción de capacidad η = 715/2.544 | Ajustada a pedidos y colchón del Centro |
| P95, mismas zonas | Exactamente las del agnóstico | P95 empírico por hospital, redondeado hacia arriba y limitado por su capacidad | Misma regla ajustada |
| Histórica original | Barrido angular equilibrado por demanda media; vecino más cercano | Mismo P95 empírico | Misma regla ajustada |

Las tres referencias usan recortes proporcionales y FIFO, conocen la oferta
del día antes de decidir y reciben la demanda después de despachar. El P95
ya formaba parte de las variantes del proyecto: no se seleccionó buscando
el mejor resultado sobre estas 104 semanas. La variante de mismas zonas
modifica únicamente los niveles de reposición. La histórica original
también cambia la partición, por lo que su diferencia completa no puede
atribuirse solo a los niveles.

Se utiliza la historia 2022–2024 disponible en los insumos del experimento
simulado final, que también utiliza la metodología para sus ajustes. **No
es una nueva validación fuera de muestra con observaciones reales no usadas
en el desarrollo.** Es una comparación retrospectiva adicional. Las semanas
están encadenadas dentro de cada trayectoria: hay dos trayectorias, no 104
réplicas independientes. No se reportan pruebas de significancia ni
intervalos que traten las semanas como independientes.

## Implementación y comprobaciones

`analisis.py` reutiliza `codigo/caso_base_agnostico.py`, las reglas históricas
de `codigo/caso_base.py` y el mismo simulador y KPIs del experimento final.
Las políticas de referencia ignoran los escenarios de pronóstico, por lo
que se generan solo uno por resolución para reducir trabajo; las entradas
realizadas y la información disponible para decidir son las mismas.

Antes de guardar resultados se comprueba:

- integridad de los datos mediante los hashes del manifiesto original;
- cobertura de los 728 registros diarios, sin duplicados;
- alineación de semanas, fechas y demanda entre referencias y metodología;
- λ = 2.000.000 en la trayectoria guardada de la metodología;
- reproducción del agnóstico publicado en costo, fill rate, kilómetros,
  faltantes e inventarios iniciales y finales, sin diferencias numéricas
  dentro de una tolerancia absoluta de 1e-8.

El auditor independiente `auditar.py` reconstruye los indicadores y la
tabla a partir de los CSV, verifica las cuentas de costo y coteja las fuentes
con su procedencia. No repite las simulaciones ni ejecuta Gurobi.

## Archivos

| Archivo | Contenido |
|---|---|
| `analisis.py` | Reproducción de las tres referencias y comparación con la metodología guardada |
| `auditar.py` | Comprobación independiente de los resultados guardados |
| `resultados/semanas.csv` | 312 filas: tres referencias × dos trayectorias × 52 semanas |
| `resultados/resumen_replicas.csv` | Indicadores de cada política en cada trayectoria |
| `resultados/resumen.csv` | Tabla global de 104 semanas y diferencias porcentuales |
| `resultados/procedencia.json` | Huellas de las entradas y del código, versiones y alcance |

En `resumen.csv`, `promedio_peor_hospital_replicas` es la media de los dos
mínimos anuales y se distingue de `peor_hospital_acumulado`, que es el valor
utilizado en la tabla del informe. El nombre del hospital correspondiente
está en `nombre_peor_hospital_acumulado`. El fill rate acumulado de la red
tampoco se confunde con el promedio semanal.

## Reproducir

Desde la raíz del repositorio y con las dependencias del proyecto instaladas:

```bash
.venv/bin/python -m comparacion_caso_base.auditar
.venv/bin/python -m comparacion_caso_base.analisis
```

La segunda instrucción regenera solo los resultados de esta carpeta. Para
comprobar una nueva ejecución sin sobrescribirlos:

```bash
.venv/bin/python -m comparacion_caso_base.analisis --salida /tmp/comparacion-caso-base-prueba
```

Se puede indicar otra raíz con `--repo /ruta/al/capstone`. Las bibliotecas
son las del proyecto; `gurobipy` debe estar instalado por los imports comunes,
pero estas tres políticas no resuelven modelos de optimización. El tiempo
medido por semana puede variar entre ejecuciones y no es un indicador de
desempeño de la política.
