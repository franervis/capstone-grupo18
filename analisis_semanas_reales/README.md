# Procedimiento propuesto en las 52 semanas reales de 2024

Paso pendiente del plan: hasta ahora el año real de 2024 solo se había corrido con la heurística A (`resultados/heuristica_a_encadenado_2024.csv`). Aquí se corre la **metodología final** (zonas + Held–Karp + horizonte rodante, λ = 2.000.000 en calendario y cantidades) y el **caso base agnóstico** sobre las 52 semanas reales de 2024, con los insumos ajustados en 2022–23.

## Cómo se corrió

```bash
caffeinate -i .venv/bin/python -u -m codigo.evaluacion_riesgos --conjunto historico --escenarios referencia --salida analisis_semanas_reales/resultados
```

- Solo el entorno `referencia` (la realidad de 2024 tal cual). El `informe_resultados.md` generado dice "PARCIAL" porque no se corrieron los entornos favorable, neutro y desfavorable; para este paso no hacen falta, y sus gráficos `servicio_hospitales_{favorable,neutro,desfavorable}.png` quedan vacíos.
- Mismas zonas que el año simulado (`analisis_riesgos/resultados/simulado/zonas.json`), 30 escenarios internos, tolerancia del 1%.
- Corrido en el computador de Florencia (2026-11-16/17). Caso base en segundos; metodología ~1,4 h (30 s a 6 min por semana).
- **Las 52 semanas de la metodología quedaron dentro de tolerancia** (`calendario_optimo` y `cantidades_optimas` verdaderos en todas; gap máximo 0,9998%).

## Resultados (costo por semana)

| | Caso base | Metodología | Diferencia |
|---|---:|---:|---:|
| Costo operacional medio | 2.680.779 | 2.169.716 | **−19,1%** |
| Costo anual | 139,4 M | 112,8 M | −26,6 M |
| Servicio de la red | 92,5% | 98,0% | **+5,5 puntos** |
| Peor semana de la red | 89,5% | 91,7% | |
| Peor hospital (año) | Calvo Mackenna, 78,4% | Sótero del Río, 95,4% | |
| Brecha entre hospitales | 21,6 puntos | 4,1 puntos | |
| San José de Maipo | 99,1% | 99,5% | |
| Semanas con algún hospital bajo 80% | 40 | 0 | |
| Semanas con algún hospital bajo 90% | 52 | 21 | |
| Unidades vencidas | 0 | 0 | |

- **La metodología gana en las 52 semanas**, en costo y en servicio (`comparacion_pareada.csv`).
- Es coherente con el año simulado del paso 2 (réplicas 0 y 1 de Elisa: ahorro de 20,9% y 20,3%, ventaja de +5,4 y +5,6 puntos). En el año real el ahorro es algo menor (19,1%) y la ventaja en servicio parecida (+5,5).
- El ahorro viene sobre todo de faltantes (783.725 → 211.954 por semana) y holding del banco (349.174 → 61.079); la metodología gasta más en holding de hospitales (581.805 → 1.094.565) porque deja stock repartido.
- El tramo más difícil es entre el 30 de septiembre y el 11 de noviembre (semanas 39 a 45): ahí están cinco de las seis peores semanas de la metodología (91,7% a 95,7%).

## Archivos

| Archivo | Qué contiene |
|---|---|
| `corrida.log` | Log de la corrida (sin las líneas de licencia de Gurobi). |
| `resultados/historico/referencia/{caso_base,metodologia}.csv` | Una fila por semana. |
| `resultados/historico/resumen_escenarios.csv` | KPIs anuales por política. |
| `resultados/historico/comparacion_pareada.csv` | Diferencia semana a semana metodología − caso base. |
| `resultados/historico/riesgos_hospitales.csv`, `evolucion_hospitales.csv` | Servicio por hospital. |
| `resultados/historico/resumen_mensual.csv`, `evolucion_costo_servicio.png`, `servicio_hospitales_referencia.png` | Evolución en el año. |
| `resultados/historico/informe_resultados.md` | Informe automático del script. |
| `resultados/historico/manifiesto.json`, `estado_ultima_ejecucion.json`, `zonas.json` | Parámetros, hashes y zonas usadas. |
