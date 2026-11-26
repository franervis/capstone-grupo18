# Modelo completo (con λ, sin zonas)

Corrida del **modelo común de calendario** con variables de arcos MTZ (sin zonas, sin tope de tamaño, sin tope de km), con la penalización max-min por el peor hospital (§16 del informe) integrada.

Sirve como **referencia "mejor valor conocido"** para medir cuánto se pierde con la metodología de zonas y con las alternativas probadas en [`../analisis_alternativas_zonas/`](../analisis_alternativas_zonas/README.md).

## Archivos

- `scripts/modelo_completo_overnight.py` — wrapper CLI sobre `codigo/modelo_comun.resolver_modelo_calendario`. Fija λ = `cfg.LAMBDA_EQUIDAD` por default, TimeLimit configurable, MIPGap = 0 (no corta por gap).
- `resultados/modelo_completo_overnight.json` — resultados acumulados por semana y TimeLimit.

## Uso

```bash
caffeinate -i .venv/bin/python modelo_completo/scripts/modelo_completo_overnight.py \
    --semana 243 --tiempo_s 28800  # 8 h
```

## Resultado hasta ahora (2026-11-16 → 17)

Semana 243, λ = 2.000.000, TimeLimit 8 h (Gurobi reportó Runtime 11,24 h, se pasó pero sin errores):

| | valor obj. | cota inferior | gap final | tiempo | km |
|---|---:|---:|---:|---:|---:|
| Modelo completo | **2.401.864** | 1.544.917 | 35,7 % | 40.467 s | 1.316 |
| Zonas (referencia) | 2.004.234 | 1.985.748 | 0,92 % | 76 s | 1.167 |

**Interpretación**: toda solución de zonas es factible en el modelo completo (restricción más chica), por lo que el verdadero óptimo del modelo completo es ≤ 2.004.234. En 11,2 h Gurobi no logra igualar ese valor con la formulación de arcos. Zonas pierde entre 0 % y 23 % respecto del óptimo teórico del modelo completo, pero es **500× más rápida** y entrega una solución 16 % mejor que el incumbent del modelo completo. Detalle en el [README del análisis de alternativas](../analisis_alternativas_zonas/README.md#paso-6--referencia-del-modelo-completo-overnight-2026-11-16).
