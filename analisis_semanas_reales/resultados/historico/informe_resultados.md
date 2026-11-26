# Simulación y análisis de riesgos

Estado: PARCIAL. Faltan años completos: favorable/caso_base, favorable/metodologia, neutro/caso_base, neutro/metodologia, desfavorable/caso_base, desfavorable/metodologia.

## Diseño de la evaluación

Se compara el caso base agnóstico con el procedimiento de zonas fijas y rutas mínimas Held–Karp (§5.5.4 del informe). Cada entorno tiene su propio año encadenado: solo la primera semana comienza con inventario del 10%; las demás heredan cantidades y edades del domingo. Ambas políticas reciben idénticas realizaciones por entorno.

Referencia conserva la realidad original. Favorable multiplica demanda por 0,90 y oferta por 1,10; desfavorable usa 1,10 y 0,90; neutro agrega ruido uniforme ±1%. Se redondea al entero más cercano. Los pronósticos y zonas conservan el ajuste original; solo la oferta del día se conoce antes de decidir. Los entornos son pruebas de sensibilidad simétricas, sin probabilidades ni calibración clínica.

## Resultados observados

Costo en unidades monetarias por semana. Servicio = fracción de demanda atendida. Las filas parciales no deben compararse con años completos.

| Entorno | Política | Semanas | Costo semanal | Servicio semanal medio | Servicio acumulado | Peor hospital | Servicio peor hospital |
|---|---|---:|---:|---:|---:|---|---:|
| referencia | caso_base | 52 | 2,680,779 | 92.5% | 92.5% | Hospital Calvo Mackenna | 78.4% |
| referencia | metodologia | 52 | 2,169,716 | 98.0% | 98.0% | Hospital Sótero del Río | 95.4% |

## Comparación dentro de cada entorno

- referencia: ahorro medio 511,063 por semana (19.1%); diferencia de servicio +5.47 puntos porcentuales.

## Cambio frente al entorno de referencia


## Riesgos y límites de interpretación

Los umbrales 80%, 90% y 95% son KPIs descriptivos. No son restricciones, niveles clínicamente aceptables ni criterios de aprobación. riesgos_hospitales.csv reporta semanas bajo cada umbral, racha máxima y semanas sin atención. Las semanas sin demanda se excluyen del denominador y cortan las rachas.

El costo P95, el servicio P05 y el costo medio del peor 10% describen la cola observada entre semanas. No estiman la probabilidad de un desastre ni equivalen a intervalos de confianza. Hay una trayectoria anual por entorno y semanas dependientes por inventario y estacionalidad; no se usan intervalos t con 52 observaciones supuestamente independientes. Para inferencia entre años hacen falta réplicas anuales independientes.

Los pronósticos sin recalibrar prueban resistencia a errores persistentes de nivel. Esta evaluación no mide el resultado de adaptar las distribuciones al nuevo entorno. La penalización terminal se excluye del costo operacional y el déficit se reporta por separado. Las cantidades y calendarios se controlan con la tolerancia Gurobi del 1%, que no certifica el óptimo del problema sin zonas.

No se infiere desempeño de la metodología a partir de resultados del caso base. Las filas faltantes deben ejecutarse antes de concluir robustez comparativa.
