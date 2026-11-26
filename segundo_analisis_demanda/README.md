# Segundo análisis de riesgos: λ y clasificación por resultados

Carpeta `segundo_analisis_demanda` solicitada por Elisa. Contiene el análisis
de riesgos del paso 2, conservando intacta la evaluación anterior.

Paso 2 de `PLAN_ENTREGA_FINAL.md`. Preparado desde `origin/develop` en
`377f82a` (2026-11-15). Sustituye las perturbaciones ±10% para esta entrega;
los resultados anteriores se conservan en `analisis_riesgos/`.

Estado: **COMPLETO Y AUDITADO** (2026-11-16): 104 semanas con λ, 104 del caso
base y 52 de control sin λ. Los [resultados para el informe](resultados/informe.md)
incluyen tablas, figuras y conclusiones; el [estado guardado](resultados/estado.json)
registra las cinco trayectorias completas. La corrida tomó aproximadamente
7 horas y 3 minutos con hasta dos procesos simultáneos.

- Frente al caso base: costo medio −20,58%; servicio semanal medio 97,65%
  contra 92,15%. Menor costo y mayor servicio en las 104 semanas.
- Clasificación por P20/P80: 21 desfavorables, 62 neutras y 21 favorables.
  Los cortes de servicio observados son 96,45% y 98,74%.
- Control de λ en la primera trayectoria: costo +3,37% (70.006 UM/semana)
  y San José de Maipo de 76,41% a 98,99%. Se observa costo adicional por equidad
  en este conjunto sin perturbaciones; no se confirma ausencia de aumento.
- Riesgo local: Calvo Mackenna queda en 94,37% acumulado, con 25 semanas
  bajo 90% y cuatro bajo 80%; esos umbrales son descriptivos.

Las semanas son dependientes dentro de cada trayectoria; los percentiles y
las comparaciones por clases describen esta muestra y no son probabilidades
de fallo anual ni 104 réplicas independientes.

## Diseño fijado antes de la corrida

| Decisión | Protocolo |
|---|---|
| Unidad clasificada | Una semana de operación |
| Tamaño | 104 semanas: dos trayectorias nuevas de 52 semanas |
| Dependencia | Inventario y edades encadenados dentro de cada trayectoria |
| Inicio | 10% de capacidad, edad 0, solo el primer lunes de cada trayectoria |
| Política oficial | Zonas compactas guardadas, Held–Karp y cantidades; λ = 2.000.000 en ambos modelos |
| Comparador | Caso base agnóstico, sobre las mismas 104 realizaciones |
| Control de λ | λ = 0 en las 52 semanas de la primera trayectoria; mismo equipo y escenarios internos |
| Clasificación principal | Fill rate semanal de la red de la metodología oficial |
| Cortes | ≤ P20 desfavorable; ≥ P80 favorable; resto neutro |
| Etiquetas compartidas | Cada semana conserva la misma clase al comparar políticas |
| Escenarios internos | 30 por resolución, sin cambiar la justificación de estabilidad |
| Familias y parámetros | Los vigentes en develop: demanda A.3 y oferta Normal mensual |
| Semillas | Maestra 20261115; ramas separadas por trayectoria y por realidad/pronóstico |

La unidad semanal coincide con el calendario de visitas. Dos recorridos del
calendario de 2024 incluyen todas las estaciones sin ejecutar 100 años.
La decisión de encadenar inventarios sigue `METODOLOGIA.md` §13: reiniciar
cada lunes introducía inventario nuevo y disimulaba la escasez. **Son 104
observaciones semanales y dos trayectorias independientes, no 104 réplicas
independientes.** Se presentan resultados descriptivos, sin intervalos t que
traten las semanas como iid ni probabilidades de fallo anual.

Se genera una muestra nueva, sin multiplicadores de oferta o demanda. La
Normal de oferta corresponde al mes del lunes durante toda la semana, como
en el código vigente. Realidad y pronósticos utilizan generadores distintos;
la oferta se revela antes de decidir y la demanda después de despachar.

## Por qué el servicio y esos cortes

El fill rate mide la demanda atendida. Un costo bajo puede coexistir con
faltantes o con oferta rechazada sin costo; por eso el costo, por sí solo,
no define una semana favorable para la operación. Se reportan también costo
operacional, peor hospital, tres peores, brecha, San José de Maipo, semanas
sin atención, faltantes, vencimientos, oferta no admitida e inventarios.

P20/P80 son cortes exploratorios, fijados antes de observar los resultados;
no son metas clínicas ni garantizan que un grupo sea aceptable. Se calculan
globalmente sobre las 104 semanas, con interpolación lineal. Los empates se
mantienen juntos aunque las colas no tengan exactamente 20%; si P20=P80,
las observaciones iguales al corte quedan neutras. No se fuerzan diferencias
entre semanas idénticas. Se documenta además una clasificación secundaria
por costo operacional, sin reemplazar el criterio principal después de ver datos.

Las clases describen el desempeño de la **metodología con λ**. Al comparar
con el caso base se conservan los mismos IDs y etiquetas, sin reclasificar
cada política por separado. Esa comparación por clases es condicional al
KPI de la metodología; la evaluación global y las diferencias pareadas sobre
todas las semanas son la comparación principal entre políticas.

## Control del costo de λ y precaución de implementación

λ = 0 se vuelve a correr en la primera trayectoria, en el mismo equipo y
con las mismas realizaciones y sorteos internos. Esto responde al pendiente
de confirmar el efecto económico del λ en el entorno sin perturbaciones.
Se informa el año completo y, adicionalmente, las semanas con oferta total
≥ demanda total. Esta holgura agregada no garantiza ausencia de escasez diaria,
local o por restricciones de capacidad. Las semanas «neutras» por percentil
no sustituyen este control.

Se reutiliza el patrón verificado de `analisis_equidad.peor_hospital.resolvedores`:
pasar λ **explícitamente** al calendario y a las cantidades. El ejecutable
antiguo `codigo.evaluacion_riesgos` solo inyecta el calendario; el resolvedor
diario por defecto tiene `lam=0`. Lanzarlo sin adaptación produciría una
política distinta de la acordada, aunque el calendario ya use el λ oficial.

El costo operacional reportado suma transporte, almacenamiento, faltantes y
vencimientos. La penalización terminal y la penalización matemática de equidad
no se suman a ese KPI; λ afecta las decisiones. El déficit terminal se informa
por separado, como en el análisis anterior.

## Tiempo y ejecución

Presupuesto comunicado por Elisa: una noche, unas 12–16 horas. Se empieza con
un piloto de una semana por trayectoria/política optimizada y se reanuda sin
descartar sus resultados. La corrida completa requiere 156 resoluciones
semanales con optimización: 104 con λ y 52 de control, más el caso base rápido.
Los 390–570 s/semana citados en el plan se midieron con cuatro corridas
concurrentes; no son una predicción exacta de este computador. Se usarán dos
procesos y se actualizará la estimación con el piloto.

```bash
LC_ALL=C .venv/bin/python -m codigo.evaluacion_riesgos_kpis --semanas 1
LC_ALL=C .venv/bin/python -m codigo.evaluacion_riesgos_kpis
LC_ALL=C .venv/bin/python -m codigo.evaluacion_riesgos_kpis --solo-resumen
.venv/bin/python -m codigo.verificacion_riesgos_kpis
.venv/bin/python -m segundo_analisis_demanda.test_resumen
.venv/bin/python -m segundo_analisis_demanda.auditar
# Para una corrida prolongada con recuperación de suspensiones:
LC_ALL=C .venv/bin/python -m segundo_analisis_demanda.supervisar
```

Si el directorio ya contiene las 52 semanas, `--semanas 1` reutiliza el avance;
para repetir un piloto nuevo hay que elegir otra carpeta con `--salida`.

Se guarda cada semana atómicamente con estados por edad. El manifiesto fija
datos, código, versiones, semillas y zonas; rechaza cambios al reanudar.
El piloto y los prefijos se marcan **PARCIAL** y no generan clasificaciones
definitivas. No se seleccionan ni descartan semanas por su resultado.

## Resultados y verificación

| Archivo dentro de `resultados/` | Contenido |
|---|---|
| `informe.md` | Análisis listo para incorporar al informe, con figuras y límites de interpretación |
| `replica_0/`, `replica_1/` | Trayectorias semanales, λ aplicado, costos, servicio y estados por edad |
| `realizaciones.csv`, `manifiesto.json`, `zonas.json` | Realidad común congelada, fuentes, semillas, versiones y partición |
| `clasificacion.csv`, `cortes.json` | Clasificación por el servicio de las 104 semanas con λ |
| `resumen_clases.csv`, `hospitales_clases.csv` | Costo, servicio, equidad y colas por grupo y política |
| `pareadas_semanas.csv`, `comparacion_clases.csv` | Diferencias pareadas sobre las mismas realizaciones y etiquetas |
| `resumen_mensual.csv`, `clases_por_mes.csv` | Evolución temporal y concentración de las clases |
| `control_lambda_*.csv` | Control económico, cambios en los 22 hospitales y componentes del costo |
| `clasificacion_alternativa_costo.csv` | Clasificación secundaria por costo, conservando el criterio principal |
| `esfuerzo_computacional.csv`, `supervision.jsonl` | Tiempos por política y registro de ejecución |
| `procedencia_resumen.json` | Huellas del resumidor y de las trayectorias usadas |
| `auditoria_final.txt` | Resultado de la auditoría independiente de trayectorias y clasificación |

Pasaron 61 comprobaciones: modelo común (17), riesgos anterior (8), nuevo
protocolo (5), resumen/supervisión (6), caso base (22) y KPIs (3). La auditoría
final verifica las 260 filas, los percentiles, los IDs y etiquetas compartidas,
los pares y los resúmenes por hospital. Los 156 calendarios y las 1.092
resoluciones diarias optimizadas cumplieron la tolerancia configurada.

## Fuentes revisadas

- `PLAN_ENTREGA_FINAL.md`: paso 1, verificación de Flori y paso 2.
- `METODOLOGIA.md` §§11, 13, 14 y 16: información disponible, inventario y KPIs.
- `analisis_equidad/README.md` y `peor_hospital.py`: elección de λ y paso explícito a ambos modelos.
- `analisis_escenarios/README.md`: los 30 escenarios internos son distintos de las 104 realizaciones de evaluación.
- `analisis_demanda/README.md`: se mantiene A.3; la mezcla de Traumatológico sigue pendiente.
- [Glasserman y Yao (1992)](https://business.columbia.edu/sites/default/files-efs/pubfiles/4261/glasserman_yao_guidelines.pdf): números aleatorios comunes para comparar sistemas bajo entradas compartidas.

La carpeta se creó para este trabajo; no existía en las referencias remotas
revisadas del repositorio `franervis/capstone`.
