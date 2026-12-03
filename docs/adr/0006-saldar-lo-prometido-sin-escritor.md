# ADR-0006: saldar lo prometido sin escritor (RDD-13)

- **Estado:** aceptado (2026-12-02). Ratificado por el responsable con «procede con todo».
- **Fecha:** 2026-12-02
- **Decisión:** cada campo que el SDD promete a un tipo y que su escritor no emite se salda con una de tres formas declaradas en `PROMETIDO_SALDADO`. La promesa no se borra.
- **Alcance:** RDD-13 y la brecha B7 del [glosario](../GLOSARIO.md). Bloque 7.4 del [RDD](../RDD.md).
- **Responsable:** CARLOS IVAN CM, mantenedor del estándar (`AP-64`). Pidió el 2026-12-02 «un ADR por bloque a partir de RDD-13» y cerrar los huecos B1–B13. La forma de saldo de cada campo la propuso el agente; el responsable la ratificó el 2026-12-02 («procede con todo»).
- **Origen:** revisión del RDD del 2026-12-02.

## Contexto

`prometido_sin_escritor()` listaba siete campos (Observado, 2026-12-02):

| Tipo | Campo | Qué pasaba |
|---|---|---|
| Pattern | `lifecycle_state` | el escritor escribe `pattern_state` |
| Test | `coverage` | ninguna tool mide cobertura |
| Runbook | `last_run` | `vault_runbook_log` sube `executions` pero no guardaba la fecha |
| ADR | `date` | `createdAt` ya guarda el instante |
| Session | `date` | idem |
| Session | `duration` | ninguna tool mide cuánto dura una sesión |
| SLO | `sli_type` | el escritor escribe `slo_type` |

## Opciones evaluadas

- **A. Dejar de prometer:** borrar los campos de `prometido`. Rompe la no-derogación: el SDD dejaría de decir lo que exigía.
- **B. Inventar valores:** que cada escritor emita algo. Escribe datos sin fuente (AP-45).
- **C. Saldar con motivo:** cada campo declara cómo se cumple o por qué no puede cumplirse.

## Decisión

Se adopta **C**. `vault/kernel/registry.py` declara `PROMETIDO_SALDADO` con tres formas:

- `escrito_despues`: lo escribe otra tool más tarde. `last_run` lo escribe ahora `vault_runbook_log` al registrar cada ejecución, en UTC con `Z` (AP-13).
- `superseded_by`: el concepto ya se escribe con otro nombre. `lifecycle_state` → `pattern_state`, `date` → `createdAt` (ADR y Session), `sli_type` → `slo_type`.
- `sin_fuente`: ninguna tool tiene el dato. `coverage` (Test) y `duration` (Session) quedan como hueco nombrado.

`prometido_sin_escritor()` excluye lo saldado y queda vacío para todos los tipos. El SDD publica una columna «Saldado (ADR-0006)».

## Consecuencias

- **Positivas:** RDD-13 se cumple. El SDD dice quién escribe cada campo prometido o por qué nadie lo hace.
- **Negativas:** `coverage` y `duration` siguen sin escribirse. Cerrarlos exige una tool que mida el dato, no un ADR.
- **Tests:** `tests/test_schema_por_tipo.py` (saldo completo y techos por brecha) y `tests/test_runbook_log_lock.py` (`last_run`).

## Adenda (2026-12-02): cuarta forma `si_se_da`

`coverage` (Test) deja de ser `sin_fuente`. `vault_test_save --coverage` escribe el porcentaje cuando quien llama lo mide (un informe de cobertura); la tool no lo mide y sin dato no escribe el campo. Para nombrarlo se añade la forma `si_se_da` a `PROMETIDO_SALDADO`. Aprobado por el responsable con «procede con todo»; la forma la propuso el agente.

`duration` (Session) sigue `sin_fuente`: la sesión la escribe `vault_write`, cuyo cambio de identidad para ADR y Session quedó fuera de ADR-0007 por el riesgo de AP-64, y ninguna tool mide cuánto dura una sesión. `vault_ronda` mide rondas, no sesiones.

## Adenda (2026-12-02): `duration` pasa a `si_se_da`

La adenda anterior sostenía que «`vault_ronda` mide rondas, no sesiones». El contraste del plan de cierre la refutó: `vault_ronda --cerrar` es el escritor de la Session de la ronda (la escribe por `vault_write`) y la ronda ya guarda `opened_at` al abrirse. Al cerrar, la tool toma un solo instante para el cuerpo y para `duration`, y escribe los minutos transcurridos como `"N min"`, la forma de `vault_runbook_log --duration`. Una Session escrita con `vault_write` a secas sigue sin el campo, porque nadie le da el dato: de ahí `si_se_da` y no `escrito_despues`. `date` sigue `superseded_by: createdAt` y no se escribe.

Con esta adenda, `PROMETIDO_SALDADO` tiene cuatro formas, no tres. Test: `tests/test_vault_ronda.py` (casos de `duracion`). Propuesto por el agente dentro de «procede con todo» ([plan de cierre](../PLAN-DE-CIERRE.md) P3).
