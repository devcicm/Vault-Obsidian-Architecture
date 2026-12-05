<!-- propiedad: CARLOS IVAN CM · revisión: manual · revisado: 2026-11-29 -->

# Inventario de procesos y ciclos de vida

> **Qué es:** el inventario de los **procesos con etapas** del toolkit (pipelines, bucles, máquinas de estado): qué etapas declara cada uno, qué las ejecuta y si el ciclo **cierra** de punta a punta. Cada proceso lleva un veredicto: completo, parcial, corto, incompleto o roto.
>
> **Qué no es:** el inventario por característica ([Inventario de características](INVENTARIO-DE-CARACTERISTICAS.md)), por tool ([Disponibilidad de tools](DISPONIBILIDAD-DE-TOOLS.md)) ni el plano de orquestación ([Modo agéntico de orquestación](MODO-AGENTICO-ORQUESTACION.md)). Si un dato de aquí discrepa de esos registros, mandan los registros.
>
> **Medido el 2026-11-29** sobre `collaboration-agent` (working tree), leyendo el código de cada etapa y cruzando cada `vault_<tool> --flag` citado en `agent/skills/*/SKILL.md` y `docs/MODO-AGENTICO-*.md` contra los argumentos reales de `scripts/`. El método está en la [sección 4](#4-cómo-se-midió).

## 1. Veredictos

| Veredicto | Significa |
|---|---|
| ✅ **Completo** | Todas las etapas existen, están cableadas en orden y el ciclo cierra (deja estado final y rastro). |
| 🟡 **Parcial** | Las etapas existen, pero alguna es manual o el protocolo que las ordena no llama a una de ellas. |
| 🟠 **Incompleto** | El ciclo corre, pero una etapa intermedia falla en silencio o no deja el estado que la siguiente espera. |
| ✂️ **Corto** | El ciclo termina antes de su última etapa declarada: no se cierra solo. |
| 🔴 **Roto / sin cablear** | La etapa está implementada, pero ningún flujo de producción la llama. |

## 2. Resumen

| # | Proceso | Etapas | Entrada | Veredicto | Profundidad |
|---|---|---|---|---|---|
| P-01 | Escritura de nota (write path) | 9 | `vault_write` | ✅ | código leído |
| P-02 | Ronda de trabajo | 3 | `vault_ronda --abrir/--cerrar` | ✅ | código + skill (cerrado 2026-12-04) |
| P-03 | Bandera `FLAG-NNN` (`SP-05`) | 4 estados | `vault_ronda --flag`, `vault_propagate --resolve-flag` | ✅ | código leído |
| P-04 | Curación batch (`SP-05`) | 5 | `vault_propagate --curate-plan/--curate-apply` | ✅ | trabajado en esta rama (PR-01, PR-04) |
| P-05 | Ingesta de fuentes | 4 | `vault_ingest` | ✅ | revisión ligera |
| P-06 | Cuarentena | 3 | `vault_quarantine --add/--list/--restore` | ✅ | revisión ligera |
| P-07 | Requisito XP | máquina de estados | `vault_requirement_save` | ✅ | revisión ligera |
| P-08 | Bug | máquina de estados | `vault_bug_save` | ✅ | revisión ligera |
| P-09 | Onboarding greenfield/brownfield | 7 fases | `vault_onboard` | ✅ | trabajado en esta rama |
| P-10 | Sanación de vault ajeno | 12 fases | `vault_sanacion` | ✅ | trabajado en esta rama (PR-05) |
| P-11 | Mejora continua por errores | 5 etapas | skill `vault-mejora-continua` | ✅ | trabajado en esta rama (PR-07) |
| P-12 | Orquestación durable (5 pilares) | 5 pilares | `vault.kernel.ciclo_ejecucion` | 🟡 | código + llamadores |
| P-13 | Regeneración de derivados | 12 pasos (DAG) | `vault_fix_all` | ✅ | código leído |
| P-14 | Backup y restauración | 4 | `vault_backup`, `vault_restore` | ✅ | revisión ligera |
| P-15 | Carriles `dev` / `merge` / `release` | 3 carriles | `vault_gate --nivel`, `vault_release` | ✅ | revisión ligera |
| P-16 | Alta, registro, política y migración de baúl | 4 | `vault_init` | ✅ | trabajado en esta rama (S-01, S-08) |
| P-17 | Recordar antes de escribir | 2 | `vault_context_pack` | ✅ | revisión ligera |
| P-18 | Supersesión de ADR | 2 | `vault_supersede` | ✅ | revisión ligera |

**Cuentas:** 17 ✅ (P-02 incluido, cerrado el 2026-12-04; P-04, P-09, P-10, P-11 y P-16 cerrados en la rama anterior) · 1 🟡 · 0 🟠 · 0 ✂️ · 0 🔴, sobre 18 procesos. P-12 pasó de 🔴 a 🟡 al cablear `SagaPreSha`.

"Revisión ligera" quiere decir que se comprobó que las etapas y sus argumentos existen, no que se auditara cada rama de error. Un ✅ con revisión ligera es el punto de partida para la próxima pasada, no un certificado.

## 3. Ficha por proceso

### P-01 · Escritura de nota — ✅

**Etapas** (`scripts/vault_write.py`): secretos (`guarda_secretos`) → anti-poison (`scan_poison` sobre título y cuerpo) → forma (frontmatter, vocabulario de estado, enlaces, Mermaid) → candado de proyecto (`fuera_de_sesion`, AP-63) → `file_lock` → `atomic_write_text` → índice de búsqueda dentro del lock → índice de sección → `round_id` de la ronda abierta (D-07).

**Cierre:** cada fallo sale por `emit_error` con su código (`IMMUTABLE_NOTE`, `FRONTMATTER_PARSE_ERROR`…); un estado de ronda ilegible no se lee como "sin ronda" (AP-51).

### P-02 · Ronda de trabajo — ✅

**Etapas:** `vault_ronda --abrir` acuña el `round_id` → `vault_write` lo estampa en cada nota mientras siga abierta → `vault_ronda --cerrar --resumen`.

**Cierre (2026-12-04, PLAN-CURE S3.1):** la skill [`vault-sesion`](../agent/skills/vault-sesion/SKILL.md) llama hoy a `vault_ronda --abrir --agente --objetivo` al inicio (línea 49) y a `vault_ronda --cerrar --resumen` al cierre (línea 58, «solo si se abrió ronda»). Añadido en el commit `faca0f30` (auditoría de skills SD-1..SD-10, hallazgos BuilderX); verificado hoy: 4 menciones de `vault_ronda` en la skill. Un agente que la sigue al pie de la letra trabaja con `round_id` en sus notas.

### P-03 · Bandera `FLAG-NNN` — ✅

**Estados** (`vault/kernel/banderas.py`): `open` → `triaged` → `applied` | `dismissed`, con transiciones legales declaradas y log append-only en `00_System/.flags.jsonl`. Cada transición tiene productor: `vault_ronda --flag` la abre, `vault_propagate --resolve-flag --flag-status` la mueve a mano y `--curate-apply` la marca `applied`.

### P-04 · Curación batch — ✅ (cerrado en esta rama: PR-01, PR-04)

**Etapas** (`vault/ciclo_de_vida/curacion.py::aplicar_curacion`): candidatas `open`/`triaged` → `SagaPreSha.begin()` → re-verificación anti-poison → `bitacora.anexar` a la nota objetivo → `actualizar_estado_bandera(..., "applied")` → informe en `19_Audits/curation/` → `bitacora.anotar` en el change-log.

**Qué se cerró** (antes, tres huecos encontrados leyendo el código; ahora reproducidos y cubiertos en `tests/test_curacion_saga_y_estado.py`, que falla contra el código anterior):

1. **La transición de estado se comprueba.** Si `actualizar_estado_bandera` falla después de anexar, se restauran los bytes previos de la nota. La bandera va a `skipped` y a `degraded[]` (`step: flag_status`) y queda `open`, así que un reintento la aplica una sola vez, sin duplicar el bloque.
2. **Un fallo del change-log** va a `degraded[]` (`step: change_log`) en vez de dejar solo `change_log: None` (AP-51). De paso apareció un cuarto hueco, ya cerrado: el sobre leía una clave `entry` que el puerto no devuelve, así que `change_log` salía `None` también cuando la fila sí se escribía. Ahora lleva `{id, action}`.
3. **Un lote cortado a mitad se compensa entero.** Con git, `SagaPreSha.compensate()` restaura lo cambiado frente al `HEAD` previo y aparta lo creado. Sin git, se restauran los bytes previos de cada nota y se avisa en `degraded[]` (`step: saga_pre_sha`). La cola `.flags.jsonl` se restaura siempre aparte. La compensación se anota en el change-log después de correr, para que la propia Saga no la deshaga. El sobre sale `ok: false`, `FILE_WRITE_ERROR`, con `compensation` y `applied_before_failure`.

**Límite conocido:** cuando se deshace el anexo de una bandera suelta, el índice de búsqueda puede seguir viéndolo hasta un `vault_reindex`. El aviso viaja en el `hint` de la entrada `degraded`.

### P-05 · Ingesta de fuentes — ✅

**Etapas** (`scripts/vault_ingest.py`): pre-vuelo anti-poison (no desactivable; sale `POISON_DETECTED`) → lectura de la fuente (`--file`, `--text`, `--stdin` o `--url` con `--allow-network` y anti-SSRF) → troceo en páginas (`--max-notes`, `--max-chars`) → escritura por el write path (P-01).

**Nota:** una fuente envenenada se **rechaza**; no pasa a cuarentena. Llevarla a cuarentena es un paso manual aparte (P-06). Es una decisión de diseño, no un hueco.

### P-06 · Cuarentena — ✅

`vault_quarantine --add --reason --category` → `--list` → `--restore`. No hay purga, y es coherente con la no-derogación.

### P-07 · Requisito XP — ✅

`vault_requirement_save` valida cada cambio de estado contra `STATUS_TRANSITIONS`. Una transición ilegal sale `illegal_status_transition` sin escribir nada. Los estados cerrados solo se alcanzan recorriendo los intermedios.

### P-08 · Bug — ✅

`vault_bug_save` crea o actualiza por título (`--status`, `--phase`, `--severity`, `--root-cause`, `--fix`, `--verified-by`) y valida el estado contra el vocabulario del dominio (`INVALID_STATUS`).

### P-09 · Onboarding — ✅

Las 7 fases en modo greenfield o brownfield, y la conexión con la sanación, se cerraron en esta rama. Ver [Modo agéntico de onboarding](MODO-AGENTICO-ONBOARDING.md).

### P-10 · Sanación — ✅

**Etapas** (`vault/ciclo_de_vida/sanacion.py::FASES`): de la 1 (copia) a la 12 (re-audit). Diez fases se miden con contadores reales; la tool no escribe, a propósito.

**Hueco:** la fase 12, "re-audit y contraste contra la baseline", **no contrasta nada**. Siempre sale `applies` con el texto "vuelve a correr esta tool y contrasta fase a fase". La tool no acepta una baseline (no tiene `--baseline` ni guarda el sobre anterior), así que el ciclo termina en la fase 11 y el contraste queda a mano. La fase 1 (copia) también sale siempre `applies`, pero eso sí está justificado: ninguna medida puede confirmar una copia.

**Cerrado (PR-05):** `vault_sanacion --baseline <sobre.json>` contrasta fase a fase (`avance`/`regresion`/`igual`/`sin_medida`; en la fase 2, notas perdidas o nuevas) y la fase 12 sale `clean` o `applies` con `baseline_deltas`. Test: `tests/test_sanacion_baseline.py`.

### P-11 · Mejora continua — ✅

**Etapas** (skill [`vault-mejora-continua`](../agent/skills/vault-mejora-continua/SKILL.md)): 1 captura (`vault_log_error`) → 2 clasificación por familia `F1..F13` → 3 escalamiento al segundo incidente → 4 verificación → 5 cierre `DN-01..DN-10`.

**Hueco:** las etapas 2 y 3 no tienen soporte de herramienta. `vault_bug_save` no tiene campo de familia, y ninguna tool cuenta recurrencias por familia, así que la regla ">= 2 → test + guard" depende de que el agente busque a mano.

**Cerrado (PR-07):** `vault_bug_save --family F1..F13` (vocabulario `familia_de_error`, la familia previa se conserva al re-guardar) devuelve `family_recurrence` con el número de defectos distintos de esa familia y `escalate: true` a partir de 2. Test: `tests/test_bug_save_familia.py`.

### P-12 · Orquestación durable — 🟡 parcial

**Pilares** (`vault/kernel/ciclo_ejecucion.py`, AP-82/AP-83): `GestorDispose` (RAII), `SagaPreSha` (P1), `CheckpointLog` (P2), `LeaseHeartbeat` (P4) e `instalar_cierre_ordenado` (cierre ante `SIGTERM`/`SIGINT`).

**Hueco:** las primitivas están implementadas y probadas, pero solo `GestorDispose` (`scripts/vault_fix_all.py`) y, desde PR-01, `SagaPreSha` (`aplicar_curacion`) tienen llamador de producción. Las demás solo las llaman los tests:

| Primitiva | Qué dice proteger ([orquestación §5](MODO-AGENTICO-ORQUESTACION.md)) | Llamadores de producción |
|---|---|---|
| `SagaPreSha` | `vault_propagate --curate-apply`, lotes multi-nota | 1 ✅ (`aplicar_curacion`, PR-01) |
| `CheckpointLog` | `vault_ronda`, `vault_onboard`, `vault_sanacion` | 0 |
| `LeaseHeartbeat` | locks de `vault_lock`, subprocesos de `aislamiento.py` | 0 |
| `instalar_cierre_ordenado` | servidor MCP, operaciones compuestas | 0 (con test desde P-12) |
| `GestorDispose` | `vault_fix_all` | 1 ✅ |

Sigue siendo el caso más grave del inventario: el documento de orquestación describe protecciones (P2, P4, cierre ordenado) que el runtime aún no aplica.

**Decisión (2026-11-29):** no se cablean a ciegas. La tabla de §5 de la orquestación dice "primitiva lista, sin cablear" para cada una, y `tests/test_orquestacion_promesa_honesta.py` ata esa frase a que no haya llamador de producción (en los dos sentidos). Ese test también cubre `instalar_cierre_ordenado`, que no tenía ninguno. El proceso sigue 🟡 hasta que una ronda real necesite reanudar.

### P-13 · Regeneración de derivados — ✅

`vault_fix_all` ordena sus 12 `PASOS` con `graphlib.TopologicalSorter` sobre `DEPENDENCIAS_PASOS` (detecta ciclos) y libera recursos con `GestorDispose`. `--step N` corre un solo paso.

### P-14 · Backup y restauración — ✅

`vault_backup --label` → `--verify` → `vault_restore --backup_name --confirm true`, que aborta ante un snapshot de seguridad incompleto (commit `dc3acf53`). La skill [`vault-backup`](../agent/skills/vault-backup/SKILL.md) ensaya la restauración sobre una copia.

### P-15 · Carriles — ✅

`vault_gate --nivel rapida` para `dev`, `vault_gate --strict` más la suite en serie para `merge`, y `release` en CI (`.github/workflows/release.yml`) con `vault_release`. Ver [Carriles](CARRILES.md).

### P-16 · Alta, registro, política y migración de baúl — ✅

`vault_init` crea el baúl → `--name`/`--register` lo escribe en `<VAULT_MASTER>/registry.json` → `--access-policy` gobierna el acceso cruzado (fail-closed) → `--migrate-to [--execute]` lo mueve con verificación SHA-256 sin borrar el origen. Cerrado en esta rama (S-01, S-08 del [Inventario de características](INVENTARIO-DE-CARACTERISTICAS.md)).

### P-17 · Recordar antes de escribir — ✅

La skill [`vault-recordar`](../agent/skills/vault-recordar/SKILL.md) ensambla contexto acotado con `vault_context_pack --query` (y `--max-sensitivity`, PAT-7) antes de cualquier escritura.

### P-18 · Supersesión de ADR — ✅

`vault_supersede` es un alias de `vault.autoria.supersede` (ADR-0002) y está expuesto en el catálogo MCP. La skill [`vault-decision`](../agent/skills/vault-decision/SKILL.md) exige responsable humano (AP-64).

## 4. Cómo se midió

1. Se localizaron los procesos con etapas declaradas: `FASES`/`PASOS` en el código, los apartados `Steps` y `Etapas` de cada `SKILL.md`, y los documentos de modo agéntico.
2. Se cruzó cada `vault_<tool> --flag` citado en skills y docs de modo agéntico contra los argumentos de `scripts/<tool>.py` y de los módulos `vault.*` que importa. **Resultado: 0 referencias rotas.** Los tres avisos que salieron eran falsos positivos (`vault_root`, `vault_root_origin` y `vault_lock` son campos o nombres de concepto, y `--backup_name` existe).
3. Para cada primitiva de etapa se buscaron llamadores fuera de `tests/` con `grep -rln <Simbolo> scripts vault mcp`.
4. Las etapas marcadas "código leído" se recorrieron en el código, hasta el punto en que una falla deja de propagarse.

## 5. Seguimiento

| ID | Proceso | Qué falta | Estado |
|---|---|---|---|
| PR-01 | P-12 | Cablear `SagaPreSha` en `aplicar_curacion` | cerrado en esta rama |
| PR-02 | P-12 | Cablear `CheckpointLog` en onboard, sanación y ronda (o rebajar la promesa del doc de orquestación) | promesa rebajada y vigilada por test; cableado pendiente |
| PR-03 | P-12 | Cablear `LeaseHeartbeat` en `bloqueo.py` e `instalar_cierre_ordenado` en operaciones compuestas | promesa rebajada y vigilada por test; cableado pendiente |
| PR-04 | P-04 | Comprobar el `ok` de `actualizar_estado_bandera` y el del change-log; llevar los fallos a `degraded[]` | cerrado en esta rama |
| PR-05 | P-10 | `vault_sanacion --baseline` para cerrar la fase 12 | cerrado en esta rama |
| PR-06 | P-02 | `vault_ronda --abrir/--cerrar` en la skill `vault-sesion` | abierto |
| PR-07 | P-11 | Familia `F1..F13` en `vault_bug_save` y conteo de recurrencia | cerrado en esta rama |
