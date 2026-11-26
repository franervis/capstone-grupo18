# Transición del caso base a la metodología

Cuánto demora implementar la propuesta y en estabilizarse, y cuándo conviene partir.
(José Ignacio, 2026-11-24. Corre con `transicion.py`; las tablas y gráficos salen de `resumen.py`.)

## Respuesta corta

| Pregunta | Respuesta | De dónde sale |
|---|---|---|
| ¿Cuánto demora en estabilizarse la operación? | **1 a 2 semanas** por cambio en el primer semestre. En la segunda semana el costo medio ya difiere menos de 0,2% del régimen y el servicio, menos de 0,1 puntos. | Medido (72 cambios simulados) |
| ¿Cuánto demora la implementación completa? | **Unos 6 a 7 meses** desde la decisión: 5 semanas de preparación, 8 de marcha blanca y 16 de puesta en marcha (piloto, tres zonas, red completa y estabilización). Son 24 semanas desde el inicio de la marcha blanca. | Estabilización y piloto medidos; preparación **supuesta** |
| ¿Cuándo partir? | Marcha blanca el **lunes 4 de enero de 2027**, piloto el **lunes 1 de marzo de 2027**, red completa el **lunes 24 de mayo de 2027**. | Medido, más la preparación supuesta |
| ¿Último plazo? | Piloto a más tardar el **lunes 15 de marzo de 2027**: así la estabilización termina antes del 5 de julio. | Medido |
| ¿Se puede volver atrás? | Sí: el caso base recupera su operación normal en **1 semana**. | Medido (153 reversas) |
| ¿Cuánto cuesta atrasarse? | **Cerca de 0,5 a 0,6 millones por semana** de ahorro que no se obtiene. | Medido (8 años simulados) |

Lo que más pesa no es el inventario, que se acomoda solo, sino **que se cumpla el plan**: si se
cumple el 50% de las visitas según lo planificado, se obtiene el 44% del ahorro y el peor hospital queda
**peor que con el caso base** (74,3% contra 77,0%). Con 80% se obtiene el 78% del ahorro.

Los montos están en las mismas unidades de costo que el resto del proyecto.

## Qué se corrió

Todo usa las réplicas 5, 6 y 7 (`analisis_replicas/`), con las mismas realizaciones de oferta y demanda
y las mismas semillas. Ninguna semana quedó fuera de tolerancia, y las 72 semanas de control reproducen
exactamente las corridas guardadas.

| Experimento | Qué mide | Tamaño |
|---|---|---|
| `directo` | Cambio de golpe: el caso base opera hasta el domingo y el lunes parte la metodología, desde el inventario que dejó el caso base. Se compara con la metodología que viene operando desde enero. | 24 lunes × 3 años, hasta 4 semanas cada uno |
| `zonas` | Piloto: unas zonas con metodología y el resto con el caso base. | 7 combinaciones × 3 años × 52 semanas, cada una también con el caso base en ambas partes |
| `adopcion` | Cada visita se cumple según el plan con probabilidad 80% o 50%; si no, se repone con la regla del caso base. | 2 niveles × 3 años × 52 semanas |
| `reversa` | Vuelta atrás: el caso base parte desde el inventario de la metodología. | 51 lunes × 3 años, 4 semanas cada uno |

Para las tablas por mes se usan los 8 años simulados (réplicas 0 a 7) y, para la holgura de oferta, los datos
reales de 2022 a 2024.

## 1. Cuánto demora en estabilizarse

Diferencia entre la red recién cambiada y la metodología en régimen, en la misma semana:

| Semana después del cambio | Costo, media (5% a 95%), ene–jun | Servicio, media, ene–jun | Costo, media (5% a 95%), jul–nov | Servicio, media, jul–nov |
|---:|---:|---:|---:|---:|
| 1 | −1,1% (−3,3 a 1,8) | −0,28 pts | −0,7% (−4,5 a 3,2) | −0,18 pts |
| 2 | 0,0% (−0,8 a 0,8) | +0,03 | +0,4% (−0,9 a 2,2) | −0,02 |
| 3 | 0,0% (−0,8 a 0,7) | +0,02 | 0,0% (−2,0 a 2,0) | +0,01 |
| 4 | 0,0% (−0,4 a 0,6) | +0,01 | 0,0% (−1,8 a 1,8) | −0,06 |

![Estabilización](graficos/estabilizacion.png)

- La primera semana es la única con una diferencia sistemática: los hospitales parten con menos inventario
  (unas 120 unidades en la red, contra unas 280 de la metodología de enero a junio), y se atiende algo menos.
- **Ni siquiera esa semana es peor que hoy:** en los 72 cambios y en todas las semanas seguidas, la red cuesta
  menos y atiende más que el caso base (en la semana 1, al menos 0,5 puntos más; de enero a junio, al menos 3,8).
- **Criterio de estabilización:** quedar a ±1% del costo y ±0,5 puntos de servicio del régimen, y seguir ahí hasta
  la semana 4. De enero a junio lo cumplen 33 de 39 cambios en la semana 1 o 2, 38 de 39 dentro de las cuatro
  semanas. De julio a noviembre, solo 13 de 33 en la semana 1 o 2, y 12 de 33 no lo cumplen en cuatro semanas.
- En el segundo semestre la diferencia **media** también se anula en la semana 2–3; lo que no baja es la dispersión.
  Puede deberse a la escasez, que hace que una pequeña diferencia de inventario se note más, y en parte a que cada
  semana se resuelve con 1% de tolerancia. No se separaron ambos efectos.

**Por eso se reservan 4 semanas** tras pasar a la red completa: es el doble de lo que se vio en la mayoría de los casos
del primer semestre. Estos tiempos suponen que el plan se cumple; el aprendizaje de las personas está en el punto 3.

## 2. Cuándo partir

| Mes | Días con oferta < demanda (real 2022–2024) | Holgura de oferta (real) | Ahorro por semana (miles) | Servicio caso base → metodología | Peor semana con metodología |
|---|---:|---:|---:|---:|---:|
| ene | 10% | +20% | 578 | 92,1 → 98,1% | 93,9% |
| feb | 1% | +29% | 595 | 91,9 → 98,2% | 96,4% |
| **mar** | **0%** | **+35%** | **566** | **92,2 → 98,0%** | **95,9%** |
| **abr** | **2%** | **+36%** | **593** | **92,0 → 98,0%** | **96,1%** |
| **may** | **5%** | **+25%** | **588** | **92,1 → 98,2%** | **96,6%** |
| **jun** | **6%** | **+23%** | **524** | **92,6 → 98,2%** | **95,7%** |
| jul | 28% | +9% | 573 | 91,9 → 97,3% | 92,9% |
| ago | 32% | +4% | 500 | 92,2 → 97,1% | 93,2% |
| sep | 51% | −2% | 485 | 92,0 → 96,4% | 91,1% |
| oct | 54% | −2% | 512 | 91,8 → 95,9% | 90,9% |
| nov | 50% | +2% | 496 | 92,3 → 97,3% | 94,4% |
| dic | 33% | +8% | 520 | 92,5 → 98,1% | 95,6% |

![Cuándo partir](graficos/cuando_partir.png)

El patrón se repite los tres años: de febrero a junio, a lo más 10% de los días de cada mes están en déficit, y de
septiembre a noviembre, entre 45% y 61% (`tablas/deficit_por_anio.csv`).

**El ahorro no decide el mes, porque es parecido todo el año (485 a 595 mil por semana). Decide el riesgo:**

1. **Hay sangre para armar el inventario.** De enero a junio la metodología sube el inventario de los hospitales en unas
   160 unidades. En marzo y abril sobra 35% de oferta y casi no hay días en déficit.
2. **Se estabiliza antes y con menos ruido** (punto 1).
3. **Perdona más los errores del comienzo.** Con 50% de cumplimiento se logra entre 49% y 58% del ahorro de enero a
   junio, y solo 23% en septiembre (punto 3).
4. **La red llega estable a la escasez**, que empieza en julio, en vez de aprender durante ella.

Comparación de la fecha de partida del piloto, con las mismas etapas (`tablas/inicio.csv` trae todos los lunes de 2027):

| Piloto | Red completa | Fin de la estabilización | Días en déficit durante la transición | Ahorro acumulado en 2027 (millones) |
|---|---|---|---:|---:|
| 2027-02-01 | 2027-04-26 | 2027-05-24 | 2% | 21,4 |
| **2027-03-01** | **2027-05-24** | **2027-06-21** | **3%** | **19,1** |
| 2027-03-15 | 2027-06-07 | 2027-07-05 | 5% | 17,9 |
| 2027-05-03 | 2027-07-26 | 2027-08-23 | 17% | 14,0 |
| 2027-07-05 | 2027-09-27 | 2027-10-25 | 41% | 9,2 |
| 2027-09-06 | 2027-11-29 | 2027-12-27 | 47% | 4,7 |

- **Por qué el 1 de marzo.** Es el primer lunes que deja 8 semanas completas de medición previa (desde el 4 de enero) y
  no exige capacitar a los hospitales en vacaciones. La transición entera queda en los meses de mayor holgura y
  sobran dos semanas para imprevistos antes de julio.
- **Si la preparación está lista antes, el 1 de febrero es mejor:** daría unos 2,3 millones más en 2027. A cambio,
  la medición previa baja a 4 semanas (el piloto sigue mostrando la mejora en 93% a 94% de los casos) y la
  capacitación cae en enero.
- **Por qué un lunes.** El calendario de rutas se fija cada lunes por 7 días. El día de la semana casi no cambia la
  oferta (déficit el 25% de los lunes contra cerca de 22% los otros días).
- **Si se atrasa más allá de marzo, no conviene esperar un año.** Cambiar en cualquier mes sigue siendo mejor que el
  caso base si el plan se cumple. Lo que se recomienda es no ampliar a más zonas entre julio y noviembre con menos
  de 80% de cumplimiento medido.

## 3. Lo que de verdad demora: que se cumpla el plan

**Cumplimiento** es qué tan seguido la operación hace lo que la herramienta dice. Todos los demás resultados suponen que se
le hace caso siempre, y al comienzo eso puede no pasar. Ejemplo (números inventados): el plan dice llevar 30 unidades a un
hospital. El encargado puede **cumplir** y llevar 30, o **volver a la costumbre** y reponer hasta el nivel de siempre (la regla
del caso base), digamos 12. Con 80% de cumplimiento, cada visita se hace según el plan con probabilidad 80%, y si no, a la
antigua. **El camión va igual, el mismo día y con la misma ruta: lo que cambia es cuánta sangre deja.**

| Año completo (3 réplicas) | Caso base | 50% de cumplimiento | 80% | 100% (metodología) |
|---|---:|---:|---:|---:|
| Costo semanal (millones) | 2,713 | 2,478 | 2,299 | 2,179 |
| Parte del ahorro que se logra | 0% | 44% | 78% | 100% |
| Servicio de la red | 92,2% | 93,5% | 95,7% | 97,5% |
| Parte de la mejora de servicio | 0% | 25% | 66% | 100% |
| Peor hospital | 77,0% | **74,3%** | 89,0% | 95,5% |

**Cómo se lee "44% del ahorro":** con el plan completo se ahorran 0,534 millones por semana (2,713 − 2,179); con 50% se ahorran
0,235 (2,713 − 2,478), y 0,235 / 0,534 = 44%.

![Cumplimiento](graficos/adopcion.png)

- **Cumplir a medias ayuda a la red, pero con 50% el peor hospital queda peor que hoy.** La explicación más probable es que
  se mezclan dos reglas que no calzan: se visita con el calendario nuevo, pero se deja la cantidad pensada para el
  calendario antiguo, que puede no alcanzar hasta la próxima visita. No se comprobó hospital por hospital.
- **La época importa.** Con 50%, el peor hospital queda mejor que hoy solo de enero a abril. Del ahorro se logra 53% en
  marzo y 23% en septiembre. Con 80%, el peor hospital queda mejor que hoy los doce meses.
- **Métrica nueva para el piloto: % de visitas en que se dejó lo planificado.** Meta: 80% para pasar de etapa y 90% en
  régimen. Son propuestas: 80% es el nivel simulado donde el peor hospital mejora siempre, y 90% no se simuló.

El 50% y el 80% son escenarios elegidos por nosotros: no predicen cuánto se va a cumplir. Tampoco hay datos para estimar cuánto
se demora en llegar ahí, y por eso el plan avanza por metas y no solo por fechas.

## 4. Por qué por etapas y por qué partir por la zona 0

Costo y servicio de **toda la red**, según las zonas que ya operan con la metodología (media de 3 años):

| Zonas con metodología | Costo semanal (millones) | Servicio de la red | Servicio en esas zonas (caso base → metodología) |
|---|---:|---:|---:|
| ninguna | 2,713 | 92,2% | |
| **0** | **2,608** | **93,6%** | **91,1 → 98,4%** |
| 1 | 2,680 | 93,2% | 92,8 → 97,9% |
| 2 (San José de Maipo) | 2,634 | 92,9% | 93,0 → 97,9% |
| 3 | 2,811 | 93,1% | 93,6 → 98,4% |
| 4 | 2,664 | 93,7% | 90,4 → 97,7% |
| 0 y 2 | 2,511 | 94,2% | 92,1 → 98,1% |
| **0, 2 y 4** | **2,412** | **95,7%** | **91,5 → 97,7%** |
| **las 5** | **2,179** | **97,5%** | |

![Etapas](graficos/etapas.png)

Las zonas son: **0** San José, Roberto del Río, Cáncer y Psiquiátrico; **1** San Juan de Dios, Traumatológico, Félix
Bulnes y San Borja; **2** El Pino, Sótero del Río, Padre Hurtado y San José de Maipo; **3** Tisné, Barros Luco, Exequiel
González Cortés, Lucio Córdova y Parroquial de San Bernardo; **4** Posta Central, Salvador, Calvo Mackenna,
Neurocirugía y Geriatría.

- **Zona 0 primero:** la mayor baja de costo como piloto único (−3,9% de la red), y es donde más rápido se puede
  demostrar la mejora (tabla de abajo). Al sacarla, el resto casi no cambia su costo (la cuota de oferta por sí sola lo mueve 0,1%).
- **Zona 2 después:** tiene la logística más difícil, y con la metodología su red baja los recorridos (de 1.543 a 1.333 km por semana).
- **Zona 4 después:** es la que tiene peor servicio hoy (90,4%).
- **No partir por la zona 3:** con solo esa zona, la red cuesta **más** que hoy (2,81 contra 2,71). Al sacarla, el caso
  base arma peores rutas con los hospitales que quedan.

**Cuántas semanas de piloto.** Probabilidad de que el piloto muestre la mejora (prueba de Welch de una cola al 5%,
con 8 semanas previas; el servicio se mide como diferencia con el resto de la red):

| Zona | Servicio: 4 sem | 6 sem | 8 sem | Costo: 4 sem | 6 sem | 8 sem |
|---|---:|---:|---:|---:|---:|---:|
| **0** | 92% | **98%** | 99% | 96% | **99%** | 100% |
| 1 | 90% | 93% | 96% | 46% | 58% | 62% |
| 2 | 66% | 76% | 80% | 96% | 99% | 100% |
| 3 | 80% | 90% | 90% | 98% | 100% | 100% |
| 4 | 96% | 99% | 100% | 69% | 74% | 79% |

La zona 0 es la única que supera 95% en ambas métricas con **6 semanas**. Un piloto de tres meses no hace falta para esa zona.

## 5. Plan con fechas

| Etapa | Desde | Hasta | Qué se hace | Se apoya en |
|---|---|---|---|---|
| 0. Preparación (5 sem) | lun 2026-11-30 | dom 2027-01-03 | Aprobación, datos diarios de oferta, demanda e inventario, instalación de la herramienta, acuerdo de métricas | **Supuesto** |
| 1. Marcha blanca (8 sem) | lun 2027-01-04 | dom 2027-02-28 | La herramienta propone y la operación sigue igual. Se mide la situación actual y se capacita a la zona 0 | Semanas previas de la prueba (punto 4) |
| 2. Piloto, zona 0 (6 + 1 sem) | lun 2027-03-01 | dom 2027-04-18 | 6 semanas de piloto y 1 para decidir, sin detenerlo | Punto 4 |
| 3. Zonas 0, 2 y 4 (4 + 1 sem) | lun 2027-04-19 | dom 2027-05-23 | Se suman San José de Maipo y Calvo Mackenna | Puntos 1 y 4 |
| 4. Red completa (4 sem) | lun 2027-05-24 | dom 2027-06-20 | Las 5 zonas y estabilización | Punto 1 |
| 5. Régimen | lun 2027-06-21 | | Revisión mensual, con atención de julio a noviembre | Punto 2 |

Viernes Santo (26 de marzo) y los feriados del 21 de mayo y del 21 de junio caen en las etapas 2, 3 y 5. Los datos no
tienen un efecto de feriados estudiado: conviene registrarlos aparte al evaluar.

**Costo de ir por etapas:** entre el 1 de marzo y el 23 de mayo se obtienen unos 2,5 millones de ahorro, y con un cambio de
golpe se obtendrían unos 7,0. Ir por etapas cuesta entonces **unos 4,5 millones**, que es lo que se paga por probar con una
zona antes de mover 22 hospitales, capacitar por partes y tener un grupo de control.

### Metas para pasar de etapa

Las metas quedan por debajo de lo que logra la metodología en la peor ventana simulada (enero a junio) y, en servicio, por
encima de la mejor del caso base. El costo se compara con la operación que se habría tenido en las mismas semanas; en la
práctica se estima con la marcha blanca.

| Al terminar | Servicio de las zonas | Costo de las zonas | Además | Lo simulado (peor ventana de metodología / mejor de caso base) |
|---|---:|---:|---|---|
| Piloto (6 sem) | ≥ 97% | ≤ −10% | Visitas según plan ≥ 80%; ningún hospital de la zona peor que en la marcha blanca; sin alza de vencimientos | 98,2% y −16,1% / 93,2% |
| Zonas 0, 2 y 4 (4 sem) | ≥ 96,5% | ≤ −15% | Lo mismo, más servicio de San José de Maipo | 97,1% y −21,1% / 93,0% |
| Red completa (4 sem) | ≥ 96,5% | ≤ −12% | Visitas según plan ≥ 90%; peor hospital ≥ 90% | 96,6% y −15,2% / 93,3% |

Con 80% de cumplimiento, la red completa logra 96,0% de servicio en promedio (94,5% a 97,3% según la ventana), así que
la meta de 96,5% también ayuda a detectar si el plan no se está cumpliendo. El piso de 90% del peor hospital es una propuesta.

### Si no se cumple

- **Falla una meta:** la etapa se mantiene 2 semanas más y se revisa primero el cumplimiento. Hay exactamente 2 semanas de
  holgura antes de julio.
- **No alcanza a entrar la red completa antes de julio:** se queda con las zonas que ya pasaron. Con 0, 2 y 4 ya se obtiene
  el 56% del ahorro. Se amplía en el segundo semestre solo con 80% o más de cumplimiento.
- **Una zona queda peor que en la marcha blanca dos semanas seguidas:** se vuelve al caso base. En las 153 reversas, la
  primera semana difiere en promedio 0,02% de costo y 0,03 puntos de servicio del caso base de siempre (a lo más 2,2% y
  0,9 puntos), y desde la segunda son prácticamente iguales.

## 6. Por qué cambiamos la propuesta de la presentación

En la diapo 16 propusimos una marcha blanca de 4 semanas, un piloto de unos tres meses en la zona de San José de Maipo (la 2)
que incluyera septiembre, y después las 5 zonas. Esa propuesta se hizo **antes** de simular la transición. No es que no
funcione: la zona 2 también mejora. Al medirla, resulta **más lenta, menos concluyente y más expuesta** que la recomendada.

### Cómo se decidió

Cada decisión se tomó con un criterio, en este orden:

| Decisión | Criterio | Qué se eligió |
|---|---|---|
| 1. ¿De golpe o por etapas? | Poder detenerse antes de mover 22 hospitales, porque el cumplimiento real no se conoce (punto 3) | Por etapas, aunque cuesta unos 4,5 millones |
| 2. ¿Qué zona primero? | Demostrar la mejora con certeza, sin empeorar el resto de la red | Zona 0 |
| 3. ¿Cuánto dura el piloto? | Lo mínimo que detecta la mejora al menos 95% de las veces en costo **y** en servicio | 6 semanas, con 8 de medición previa |
| 4. ¿Cuándo? | Que toda la transición caiga con holgura de sangre y la red llegue estable a julio | Desde el 1 de marzo |
| 5. ¿Cuándo se avanza? | Metas fijadas antes de empezar (punto 5) | Por metas, con vuelta atrás |

### Qué razón tenía cada parte de la propuesta anterior y qué mostraron los datos

**1. "Partir por San José de Maipo, porque es el hospital más difícil".** Es el más difícil para la *metodología* (por la distancia),
pero **no es donde hoy falta servicio**: con el caso base ya recibe 98,9% de lo que pide y con la metodología sigue en 98,9%, así
que en ese hospital el piloto no tendría mejora que mostrar. Los peores hoy son Calvo Mackenna (77,0%, zona 4), Roberto del Río
(84,0%, zona 0) y Exequiel González Cortés (84,5%, zona 3). Dentro de la zona 2 lo que mejora es Sótero del Río (87,6% a 96,3%) y
Padre Hurtado (91,6% a 97,5%). La zona 2 sube 4,9 puntos de servicio; la 0, 7,3.

**2. "Tres meses, para tener evidencia suficiente".** Más tiempo no arregla una comparación poco sensible. Probabilidad de
detectar la mejora (Welch, una cola, 5%):

| Diseño | Servicio | Costo |
|---|---:|---:|
| **Diapo 16:** zona 2, 4 semanas previas, 13 de piloto con septiembre | **39%** | 100% |
| Lo mismo con 8 semanas previas | 82% | 100% |
| Zona 2, 8 previas, 6 de piloto, feb–abr | 93% | 100% |
| **Recomendado:** zona 0, 8 previas, 6 de piloto, feb–abr | **100%** | **100%** |

Con el diseño de la diapo 16, en 6 de cada 10 casos el piloto **no demostraría** la mejora de servicio aunque exista. Lo que más
pesa es medir pocas semanas antes: con 4, la situación de partida queda mal estimada. Son 30 o 33 ventanas por diseño,
traslapadas de 3 años, así que sirven para ordenar los diseños, no como probabilidad exacta.

**3. "Que incluya septiembre, para probarlo en lo más difícil".** El argumento es válido, pero junta dos cosas que conviene
separar: *aprender a operar* y *resistir la escasez*.
- En septiembre el 51% de los días falta oferta: si algo sale mal, no se sabría si fue la herramienta, la gente o la escasez.
- Los errores cuestan más: con 50% de cumplimiento se logra 23% del ahorro en septiembre y 53% en marzo, y el peor hospital queda
  peor que hoy.
- El piloto tendría que partir hacia julio, o sea, esperar cuatro meses más.

Con el plan recomendado **septiembre igual se prueba**, pero con la red completa y la operación ya aprendida.

### Cuánto cuesta cada diferencia

Ahorro acumulado en 2027 (millones), con cumplimiento completo:

| Forma de implementar | Piloto | Ahorro 2027 | Diferencia |
|---|---|---:|---:|
| **Recomendada** | 1 de marzo | **19,1** | |
| Igual, pero partiendo por la zona 2 | 1 de marzo | 18,9 | −0,2 |
| Zona 0, 13 semanas, y después las 5 zonas | 1 de marzo | 17,5 | −1,6 |
| Diapo 16 adelantada a marzo (sin septiembre) | 1 de marzo | 17,1 | −1,9 |
| **Diapo 16, con septiembre** | 5 de julio | **7,6** | **−11,5** |

**Casi toda la diferencia es por esperar a julio**, y una parte menor por los tres meses. En plata, la zona casi da lo mismo:
la zona 0 se elige porque demuestra mejor la mejora, no por el ahorro.

### Lo que se mantiene, y lo que se pierde

- **Se mantienen** las ideas centrales: marcha blanca, una zona primero, las otras como control, ampliar solo si resulta, y las
  cuatro métricas.
- **Se pierde** la prueba difícil al comienzo: la zona 0 en marzo es un caso favorable, y un buen piloto ahí no garantiza San José
  de Maipo ni septiembre. Se cubre con una segunda etapa que incluye la zona 2 y la 4, y con revisión mensual de julio a noviembre.
- **Cuándo sería mejor la propuesta anterior:** si al Centro le importara más ver la herramienta en su peor momento que ahorrar antes
  o demostrar la mejora de servicio. Aun así convendrían 8 semanas previas en vez de 4.

### Cómo decirlo en el informe

> En la presentación propusimos un piloto de tres meses en la zona de San José de Maipo que incluyera septiembre. Al simular la
> transición revisamos esa propuesta por tres razones: San José de Maipo ya tiene un servicio de 98,9%, por lo que no mostraría la mejora;
> con cuatro semanas de medición previa, el piloto detectaría la mejora de servicio solo en 39% de los casos; y esperar a septiembre
> expone el aprendizaje a la época de mayor escasez y posterga unos 11,5 millones de ahorro. Por eso recomendamos partir el 1 de marzo
> por la zona 0, con ocho semanas de medición previa y seis de piloto, e incorporar la zona de San José de Maipo en la segunda etapa.

## 7. Límites

- **El caso base es una aproximación.** La regla agnóstica representa la operación actual; la marcha blanca tiene que
  confirmarlo con datos reales antes de usar sus números como línea de base.
- **La preparación, la capacitación y el ritmo de aprendizaje no se midieron.** Las 5 semanas son un supuesto.
- **El cumplimiento parcial es simple:** fallas independientes entre visitas, sin mejorar con el tiempo y con el calendario
  siempre respetado. En la práctica podrían concentrarse en un hospital.
- **En los pilotos, la oferta y la capacidad del banco se reparten con una cuota fija** según la demanda media. Es una
  forma de tener dos políticas a la vez; en la práctica compartirían el banco.
- **Son 3 años simulados** para los experimentos. Las ventanas de la potencia y de las metas se traslapan, así que
  valen menos que su número.
- **No hay costos de implementación** (horas, licencias, capacitación): no hay datos, así que el ahorro no está neto de ellos.
- **El ahorro por fecha** usa los promedios mensuales de los 8 años y, en las etapas, la parte del ahorro anual que logra
  cada combinación de zonas. Supone cumplimiento completo.
- **El cambio de golpe se simuló hasta la semana 47** (partidas de enero a noviembre); no hay partidas en diciembre.

## Cómo reproducir

Las tablas y los gráficos, en menos de un minuto y sin Gurobi:

```bash
PYTHONPATH=. python3 -m analisis_transicion.resumen
```

```bash
PYTHONPATH=. python3 -m analisis_transicion.comparacion
```

Las corridas (varias horas; se retoman si se cortan) necesitan Gurobi:

```bash
PYTHONPATH=. python3 -m analisis_transicion.transicion directo --procesos 2
```

```bash
PYTHONPATH=. python3 -m analisis_transicion.transicion zonas --procesos 2
```

```bash
PYTHONPATH=. python3 -m analisis_transicion.transicion zonas --conjuntos 02 024 --procesos 2
```

```bash
PYTHONPATH=. python3 -m analisis_transicion.transicion adopcion --procesos 2
```

```bash
PYTHONPATH=. python3 -m analisis_transicion.transicion reversa
```

- `resultados/`: salidas semanales (y diarias en `directo/*_dias.csv`).
- `tablas/`: un CSV por tabla de este documento.
- `graficos/`: las cuatro figuras.
- `corrida_*.log`: avance de cada corrida.
