# Réplicas adicionales del año simulado

Paso futuro 5 del Informe 2 (pág. 27): "se incorporarán réplicas con distintas semillas", para separar la variabilidad entre semanas de la incertidumbre entre años. El paso 2 (Elisa, `segundo_analisis_demanda/`) corrió 2 años (réplicas 0 y 1). Este script agrega más años, **uno por vez**, con exactamente el mismo diseño.

## Diseño

- **Misma semilla maestra** que el paso 2 (`cfg.SEMILLA_RIESGOS_KPIS`). La réplica r usa la rama r: cada número de réplica es siempre el mismo año, en cualquier computador. Antes de correr, el script comprueba que sus réplicas 0 y 1 son idénticas a las de Elisa.
- 52 semanas encadenadas desde el 2024-01-01, partiendo del 10% de las capacidades.
- **Metodología** con λ = 2.000.000 en el calendario y en las cantidades, 30 escenarios internos, tolerancia del 1% y las mismas zonas (`analisis_riesgos/resultados/simulado/zonas.json`). **Caso base** agnóstico.
- Si una semana de la metodología queda fuera de tolerancia, el script se detiene.

## Cómo correrlo

Desde la raíz del repo, enchufado y con la tapa abierta:

```bash
caffeinate -i .venv/bin/python -m analisis_replicas.replicas 5      # réplica 5: caso base (segundos) y metodología (~1,3 a 5 h)
.venv/bin/python -m analisis_replicas.replicas 5 --semanas 1       # prueba corta
.venv/bin/python -m analisis_replicas.replicas --solo-resumen      # rehace la tabla con todas las réplicas completas
```

Guarda cada semana apenas termina; si se corta, se vuelve a lanzar con el mismo número y sigue donde quedó.

**Reglas para correr en varios computadores:**

- **Cada réplica la corre una sola persona** (dos personas con el mismo número repetirían el mismo año). Reparto:
  - **Florencia:** réplicas 2, 3 y 4.
  - **José Ignacio:** réplicas 5, 6 y 7.
- **Las dos políticas de una réplica, en el mismo computador** (el script las corre juntas). Réplicas distintas sí pueden ser de computadores distintos: cada una es un año distinto y la comparación es dentro de cada año.
- Al terminar una réplica: correr `--solo-resumen` y subir `resultados/replica_<r>/` y los dos resúmenes. Subir solo réplicas completas (52 semanas).

## Archivos

| Archivo | Qué contiene |
|---|---|
| `replicas.py` | El script. |
| `resultados/replica_<r>/` | `caso_base.csv` y `metodologia.csv` (una fila por semana, mismas columnas que el paso 2), `realizaciones.csv` (oferta y demanda diaria del año) y `manifiesto.json` (semillas, código y parámetros). |
| `resultados/resumen_replicas.csv` | Una fila por réplica completa, incluidas la 0 y la 1 de Elisa: costo y servicio de cada política, peor hospital, San José de Maipo, ahorro y ventaja en servicio. |
| `resultados/variacion_entre_replicas.csv` | Media, desviación estándar, mínimo y máximo entre réplicas. |

## Estado

| Réplica | Quién | Estado |
|---|---|---|
| 0 y 1 | Elisa (paso 2) | Corridas: ahorro de 20,9% y 20,3%; ventaja en servicio de +5,4 y +5,6 puntos. |
| 2 | Florencia | Corrida (2026-11-17, 1,3 h; 52 semanas en tolerancia): ahorro de 18,5%; ventaja en servicio de +5,3 puntos; peor hospital 94,4% vs 76,1%. |
| 3 | Florencia | Corrida (2026-11-17, 1,3 h; 52 semanas en tolerancia): ahorro de 21,0%; ventaja en servicio de +5,8 puntos; peor hospital 93,5% vs 74,1%. |
| 4 | Florencia | Corrida (2026-11-17, 1,4 h; 52 semanas en tolerancia): ahorro de 20,5%; ventaja en servicio de +5,5 puntos; peor hospital 94,1% vs 75,5%. |
| 5 | José Ignacio | Corrida (2026-11-17, 1,0 h; 52 semanas en tolerancia): ahorro de 19,2%; ventaja en servicio de +5,4 puntos; peor hospital 95,5% vs 76,8%. |
| 6 | José Ignacio | Corrida (2026-11-17, 1,1 h; 52 semanas en tolerancia): ahorro de 19,8%; ventaja en servicio de +5,2 puntos; peor hospital 94,6% vs 76,8%. |
| 7 | José Ignacio | Corrida (2026-11-17, 1,2 h; 52 semanas en tolerancia): ahorro de 20,0%; ventaja en servicio de +5,4 puntos; peor hospital 96,5% vs 77,4%. |

**Con 5 réplicas (0 a 4):** ahorro medio de 20,2% (rango 18,5% a 21,0%; desviación 1,0 punto) y ventaja en servicio de +5,5 puntos (5,3 a 5,8). Peor hospital: 94,2% con la metodología vs 75,4% con el caso base. La diferencia entre años es chica comparada con el efecto.

**Con 8 réplicas (0 a 7):** ahorro medio de 20,0% (rango 18,5% a 21,0%; desviación 0,8 puntos) y ventaja en servicio de +5,4 puntos (5,2 a 5,8). Peor hospital: 94,7% con la metodología vs 76,0% con el caso base. La diferencia entre años sigue siendo chica comparada con el efecto.
