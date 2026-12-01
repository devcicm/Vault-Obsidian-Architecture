# Gaps — Brechas Detectadas

> Lista priorizada de brechas detectadas durante la generación del SDD.
> Esta lista se actualiza con cada ejecución de la skill.
> Última actualización: 2026-06-28

---

## ES

### Generado: 2026-06-28T01:44:41.000Z

### Drift detectado

- **Versión del vault:** v36.0
- **Normas faltantes:** 0
- **Warnings:** 0

### Estado de FASE 0 (completada)

Los 7 fixes críticos fueron aplicados en esta sesión:

- ✅ A2/A3: AP-24, AP-25 registrados en NORM_CATALOG
- ✅ A1: Versión triple sincronizada en v36.0
- ✅ C1/C2: Trace files unificados en `00_System/`
- ✅ B1: atomic_write_text limpia temp file en error
- ✅ F1/F2: CI workflow + 132 tests passing
- ✅ I1/I5: Secret scanning integrado en atomic_write_text
- ✅ D1: Migration path v34 → v35 → v36 documentado

### Hallazgos pendientes (85+ documentados)

#### Críticos — siguientes fases

| ID | Descripción | Esfuerzo |
|---|---|---|
| D2 | ~~Hotfix path undocumented~~ — **saldada; 2026-11-30** (`docs/HOTFIX.md`) | Bajo |
| D3 | ~~`vault_init --clean` no hace backup antes de wipe~~ — **saldada; verificado 2026-11-30** (`--clean --confirm` mueve a cuarentena verificada, `scripts/vault_init.py:26`) | Bajo |
| G1 | ~~No guidance para concurrent users (multi-user)~~ — **documentada; 2026-11-30** (`docs/CONCURRENCIA.md`; varias máquinas sigue sin verificar) | Medio |
| G2 | No fork-and-modify scenario guidance | Medio |
| H1 | ~~No `vault_undo` tool (recovery desde `.history/`)~~ — **saldada; verificado 2026-11-30** (`scripts/vault_undo.py`) | Medio |
| H2 | `--dry-run` solo en 12 de 94 scripts | Medio |
| J1 | No plugin/extension system — **ADR-0005 propuesto, 2026-11-30** (extensiones declarativas; sin código hasta aprobarlo) | Alto |
| J3 | NORM_CATALOG no es extensible externamente | Alto |
| K3 | ~~25+ implementaciones duplicadas de `slugify()`~~ — **saldada en v41.25** (CN-05: 15 sombras borradas, un dueño) | Medio |
| K4 | ~~`utcnow()` duplicado en 15+ scripts~~ — **saldada en v41.25** (CN-05: 9 sombras borradas, un dueño) | Bajo |

#### Medios — backlog

| ID | Descripción |
|---|---|
| D4 | ~~Version detection por folder heuristic es frágil~~ — **saldada; verificado 2026-11-30** (lee el fichero de versión; residual: `v20` por defecto si no existe, `scripts/vault_standard_upgrade.py:1004`) |
| D5 | ~~No hay forma de descubrir upgrades disponibles sin probar~~ — **saldada; verificado 2026-11-30** (`vault_standard_upgrade --check`) |
| D7 | No consumer-side schema version vs spec version |
| E1 | Bilingual section descriptions (mix ES/EN) |
| E2 | Folder numbering vs spec docs discrepancy |
| G3 | Git merge conflicts en vault files unresolved |
| G4 | ~~`vault-backups/` sin rotation policy~~ — **saldada; 2026-11-30** (`vault_backup --keep N [--apply]`, `vault/durabilidad/snapshot.py`) |
| H3 | ~~No `--quiet` flag~~ — **saldada; 2026-11-30** (`--quiet` en todas las tools vía `wrap_main`, `scripts/vault_errors.py`) |
| H4 | ~~Error messages often non-actionable~~ — **saldada; verificado 2026-11-30** (194 códigos en `ERROR_CATALOG`, todos con `recovery.hint`) |
| H6 | ~~Missing common commands (vault_delete, vault_rename, etc.)~~ — **saldada; verificado 2026-11-30** (`scripts/vault_delete.py`, `scripts/vault_move.py`) |
| J4 | SUBFOLDERS registry hardcoded |
| J5 | Tool group assignment is hardcoded |

#### Bajos — nice-to-have

| ID | Descripción |
|---|---|
| D6 | ~~Migrations dict has duplicate keys~~ — **saldada; verificado 2026-11-30** (21 claves únicas en `scripts/vault_standard_upgrade.py:98`) |
| D8 | ~~`vault_init --target` bypasses MIGRATIONS dict~~ — **saldada; verificado 2026-11-30** (delega en `vault_standard_upgrade --init`, `scripts/vault_init.py:322`) |
| E3 | ~~vault_init y vault-hub dicen 17 folders, crean 18~~ — **saldada; verificado 2026-11-30** (la puerta `conteos` vigila el número de secciones) |
| E4 | ~~Subfolder naming inconsistent~~ — **saldada; verificado 2026-11-30** (las 66 subcarpetas de `SUBFOLDERS` usan minúsculas con guion) |
| E5 | ~~tools_count inconsistente (69/61/53)~~ — **saldada; verificado 2026-11-30** (la puerta `conteos`, `vault_doc_counts`, comprueba 65 cifras) |
| E6 | ~~vault_init README "85 archivos" (actual 95+)~~ — **saldada; verificado 2026-11-30** (la cifra ya no aparece en los README) |
| G5 | No concept of "remote vault" |
| G6 | ~~vault_init --clean no backup before wipe~~ — **saldada; verificado 2026-11-30** (duplicado de D3) |
| H7 | ~~Onboarding ~10 commands~~ — **saldada; verificado 2026-11-30** (Quick Start: `pip install -e .`, `vault init`, `vault mcp-path`) |
| H8 | No vault_lint pre-commit hook |
| H9 | ~~Token-counter syntax errors silently absorbed~~ — **saldada; verificado 2026-11-30** (emite `SERVICE_UNAVAILABLE`, `vault/consulta/token_counter.py:85-90`) |
| H10 | ~~No JSON schema validation~~ — **saldada; verificado 2026-11-30** (puerta `esquemas`, `scripts/vault_gate.py:382`) |
| I2-I9 | Resto de issues de seguridad |
| J2 | Override pattern undocumented |
| J6 | ~~vault_mcp.py is meta-tool but undocumented~~ — **saldada; verificado 2026-11-30** (`scripts/README.md:2599`) |
| J7 | No extension points for frontmatter validators |
| K1-K10 | Code quality issues |

### Revisión del 2026-11-30 (L7 del plan rsc-harness)

Se contrastó cada pendiente con el repositorio.

- **Saldados (Observado):** 12, tachados arriba con su evidencia.
- **Siguen abiertos (Observado):**
  - H3: ninguna tool tiene `--quiet`. Saldada el mismo día (ver tabla).
  - G4: `vault_backup` no tiene rotación ni retención. Saldada el mismo día (ver tabla).
  - D2: ningún documento describe un camino de hotfix. Saldada el mismo día (ver tabla).
  - J1: no existe sistema de plugins. Sigue abierta.
- **Sin verificar:** el resto. O la descripción es demasiado vaga para medirla
  con evidencia (I2-I9, K1-K10), o exige leer el diseño y no basta un grep
  (G1, G2, G3, H2, H4, H7, H8, J2, J3, J4, J5, J7, D4, D7, D8, E1, E2, E4).
  Medidos en la revisión 2, más abajo.

Detalle en [la auditoría del plan](../auditorias/2026-11-30-plan-ideas-rsc-harness.md), sección 8.2.

### Revisión 2 del 2026-11-30

Se midieron los pendientes que la revisión anterior dejó sin verificar.

- **Saldados (Observado):** H4, D4, D8, E4 y H7, tachados arriba con su evidencia.
- **Documentado (Observado):** G1, en `docs/CONCURRENCIA.md`. Lo que no se ha medido, varias máquinas sobre una carpeta sincronizada, queda como Sin verificar en ese documento.
- **Propuesto (Decisión pendiente):** J1, junto con J2, J3, J5 y J7, en [ADR-0005](../adr/0005-extensiones-declarativas.md). No se escribe código hasta que el responsable lo apruebe.
- **Siguen abiertos (Observado):**
  - H2: 53 de las 106 tools que escriben no tienen ensayo (`--dry-run`, `--apply`, `--confirm`, `--check` o `--plan`).
  - G2: no hay guía para un fork que se modifica.
  - G3: ninguna tool ni puerta detecta marcadores de conflicto de git en una nota. `docs/CONCURRENCIA.md` da la comprobación manual.
  - H8: `.githooks/pre-commit` sirve al repositorio, no a un vault consumidor.
  - J4: `SUBFOLDERS` es fijo en `vault/kernel/registry.py`, aunque `vault_folder_registry` ya registra carpetas propias (parcial).
  - E2: la norma AP-09 dice `06_Runbooks/` en su descripción y prevención, y la sección es `08_Runbooks`. Su señal habla del título y de `how-to`, y el guard mira el nombre del fichero y `playbook`. La corrección toca `normas/AP-09/norma.py`, y con ella cambia el derivado `docs/sdd/04-antipatterns.md`, que solo se regenera con `vault_sdd_init.py`. Queda pendiente de esa regeneración.
  - G5: no hay concepto de vault remoto.
- **Parcial (Observado):** E1. Las descripciones de secciones están en español; una de subcarpeta mezcla idiomas (`02_Observability/slos`).
- **Sin verificar:** D7. Solo `vault/kernel/acceso_baules.py` usa `schema_version`; no se midió si eso cubre la versión del esquema en el consumidor.

### Acciones manuales requeridas

1. Revisar y completar los schemas canónicos en [06-documentation-methodology.md](./06-documentation-methodology.md).
2. Revisar y aprobar los state machines en [01-state-machines.md](./01-state-machines.md).
3. Validar la reference matrix en [05-reference-matrix.md](./05-reference-matrix.md).
4. Cerrar los hallazgos críticos arriba listados en próximas sesiones.
5. Ejecutar `vault_sdd_init.py --bilingual --force` cuando se hagan cambios para regenerar.

### Métricas de la sesión 2026-06-28

- Tests passing: 147 (132 nuevos en esta sesión + 15 originales)
- Drift status: PASS
- Versión sincronizada: v36.0
- Archivos SDD generados: 14
- Líneas totales: ~1290

---

## EN

### Generated: 2026-06-28T01:44:41.000Z

### Detected drift

(See ES section above.)

### PHASE 0 status (completed)

The 7 critical fixes were applied in this session.

(See list above in ES section.)

### Pending findings (85+ documented)

(See tables above in ES section.)

### Required manual actions

(See list above in ES section.)

### Session metrics 2026-06-28

(See metrics above in ES section.)