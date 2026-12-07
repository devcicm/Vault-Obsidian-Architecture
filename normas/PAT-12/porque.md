# PAT-12 - Forma documental con presupuesto

## Por qué existe

El texto normativo —descripción, señal, prevención— está en `norma.py` y no se
repite aquí.

Nace del plan de redacción del estándar (PLAN-CURE, fases 1-2 del
2026-12-05/06): las notas que un agente escribe no tenían molde verificable —
cada informe inventaba su estructura y el lector no podía saber si le faltaba
algo. Las formas documentales (auditoría, informe, decisión, minuta...) dan el
molde; el presupuesto da la escala: cuántas líneas y palabras sostiene cada
forma en este corpus, no en teoría.

## La decisión que lo define: informativo, no bloqueante

El primer intento fue un guard duro en `vault_write --shape`: bajo el mínimo
de la forma, `CONTENT_TOO_SHORT`. La CI lo ejecutó y rechazó un informe
legítimo — nueve líneas con todas las secciones correctas contra un mínimo
p25 de quince. La lección quedó registrada: **calibrar el mínimo con
percentiles de notas reales y bloquear es castigar la variedad legítima del
corpus**. El guard se retiró y el veredicto pasó a ser informativo
(`shape_review` con estado `bajo`/`en_rango`/`alto`): quien escribe decide si
completa secciones o elige una forma más corta. Es la misma frontera que
PAT-9 dibuja al revés: el esquema generado lo escribe una tool y su máximo es
duro; la nota documental la escribe un agente y el presupuesto informa.

## La calibración

Los presupuestos (min/nominal/max de líneas y palabras por forma) se
calibraron con percentiles del corpus de notas reales de los vaults
consumidores (418 notas): **p50 como nominal, p75-p90 como techo**. La
evidencia y el método viven en `audits/redaccion/calibracion-2026-12-07/`; el
dato canónico vive en `vault/kernel/redaccion.py` y ninguna tool lo duplica.

## Las caras

- **El veredicto informativo**: `scripts/vault_write.py::vault_write`, que
  compone `shape_review` cuando la nota declara `document_shape`.
- **El dueño del presupuesto**: `vault/kernel/redaccion.py::evaluar_forma`.
- **El diagnóstico sin penalización**:
  `scripts/vault_audit.py::_detect_redaccion_y_citas`.
- **Tests**: `tests/test_write_shape_presupuesto.py`,
  `tests/test_redaccion_presupuestos.py`, `normas/PAT-12/test_pat12_norma.py`.
