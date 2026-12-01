---
name: vault-curate
description: "Trigger: curar banderas, consolidate flags, knowledge factory batch curation, SP-05, PAT-7 contradictions. Orchestrates the closed-loop Knowledge Factory (SPEC-04, SP-05): inspects open FLAG-NNN signals from vault_ronda, previews dry-run curation plans, applies approved updates through the governed write path via vault_propagate, and declares bilateral PAT-7 contradictions without overwriting bodies."
allowed-tools: Bash(vault *) Bash(python *) Read Glob Grep
argument-hint: "--curate-plan | --curate-apply [--flag-ids FLAG-NNN ...] [--accept-plan PLAN_ID] | --mark-contradicts PATH_A --other-note PATH_B"
entry-point: none
version: "1.2"
---

# vault-curate (v1.2)

> **v1.2 (2026-11-30):** `--curate-plan` publica `plan_id` y `--curate-apply --accept-plan <plan_id>` solo aplica si el plan sigue siendo el revisado (si no, `PLAN_CHANGED` y no escribe; RSC-1). Nuevo tipo de bandera `procedimiento`: tres registros del mismo procedimiento sobre un mismo destino aparecen en `automation_candidates` del plan (RSC-6). La v1.1 queda archivada en `SKILL-v1.1.md`.

> **v1.1 (2026-11-30):** documents how an executor raises a flag and the envelope it
> returns, so the curator can cite the `flag_id` without listing the queue again.
> v1.0 is archived in `SKILL-v1.0.md`.

Orquesta el circuito cerrado de la **Fábrica de Conocimiento (`SPEC-04`, `SP-05`)**
sobre Markdown plano, JSONL y Git — sin bases de datos, sin embeddings y sin
añadir herramientas nuevas al catálogo (Opción A):

1. Los agentes **ejecutores** (`VAULT_MCP_ROL=ejecutor`) levantan señales no bloqueantes (`FLAG-NNN`) en `00_System/.flags.jsonl` mediante `vault_ronda --flag`, sin permiso de escritura sobre el conocimiento canónico.
2. El agente **curador** (`operador`) revisa en lote con `vault_propagate --curate-plan` (`dry-run`), aplica por el puerto `BitacoraCambios` con `--curate-apply`, estampa `source_flags`/`trace_ref`, emite acta en `19_Audits/curation/` y anota `curated` en `.change-log.jsonl` (`AP-74`).
3. Cuando dos fuentes discrepan, se declara desacuerdo bilateral con `--mark-contradicts` (`PAT-7`) en lugar de aplicar *last-write-wins*.

## Hard rules

- **Separación de privilegios (`SP-05`):** nunca ejecutes `--curate-apply`, `--resolve-flag` ni `--mark-contradicts` bajo perfil `ejecutor`; estas operaciones requieren perfil `operador`.
- **Plan primero (`dry-run`):** inspecciona siempre `--curate-plan` y sus `conflict_warnings` antes de ejecutar `--curate-apply`.
- **Solo lo triado se aplica (M-P2-5):** `--curate-apply` ignora las banderas `open` y las devuelve en `skipped` como «pendiente de triage»; tríalas antes con `vault_propagate --resolve-flag FLAG-NNN --flag-status triaged`. El `proposed_fix` se anexa neutralizado (una línea, sin encabezados ni enlaces vivos) y un anexo fallido solo omite su bandera.
- **Anti-poison obligatorio:** cualquier bandera, nota de resolución o motivo con patrones de inyección es rechazado con `POISON_DETECTED`.
- **No-sobrescritura (`PAT-7`):** ante propuestas contradictorias sobre la misma nota, marca `contradicts:` bilateral en vez de pisar el cuerpo.

## Prerequisites

- `VAULT_ROOT` apuntando al vault y `VAULT_AGENT` identificando al curador.
- Perfil MCP `operador` para mutaciones (`ejecutor` solo puede consultar `--flags` y levantar `--flag`).

## Levantar una bandera (perfil `ejecutor`)

```bash
vault run vault_ronda --flag --kind gap --target-note 07_Knowledge/nota.md --observed "Evidencia observada con comando y resultado" --proposed-fix "Ajuste propuesto para el curador"
```

- `--kind` acepta solo `gap`, `stale`, `schema_drift`, `format_feedback` y `procedimiento` (`TIPOS_BANDERA` en `vault/kernel/banderas.py`). `procedimiento` registra un paso que el ejecutor repitió a mano; `--observed` describe el paso con las mismas palabras cada vez, porque el plan agrupa por destino y por ese texto (sin distinguir mayúsculas ni espacios).
- El envelope es `{"ok": true, "tool": "vault_ronda", "action": "flag", "flag": {...}, "queue_path": "00_System/.flags.jsonl", "corrupt_lines_skipped": N}`. El identificador está en `flag.flag_id` (`FLAG-NNN`), no en la raíz del envelope; `flag` trae además `kind`, `status: "open"`, `target_note`, `observed`, `proposed_fix`, `round_id`, `agent` y las fechas.
- Si otra escritura tiene tomada la cola, la respuesta es `ok: false` con `NOTE_LOCKED`: reintenta, no reescribas el JSONL a mano.

## Steps

```bash
# 1. Consultar banderas abiertas levantadas por ejecutores
vault run vault_ronda --flags --status open

# 2. Planificar el lote de curación en modo solo lectura (dry-run)
vault run vault_propagate --curate-plan
#    El sobre trae `plan_id` y `automation_candidates` (procedimientos repetidos >=3 veces).

# 3. Triar y aplicar banderas aprobadas por el write path gobernado (SP-05)
vault run vault_propagate --resolve-flag FLAG-001 --flag-status triaged
vault run vault_propagate --curate-plan   # repetir tras triar: el plan cambió
vault run vault_propagate --curate-apply --flag-ids FLAG-001 --accept-plan <plan_id>

# 4. Descartar o triar una bandera con motivo trazable
vault run vault_propagate --resolve-flag FLAG-002 --flag-status dismissed --resolution-note "Ya reflejado en ADR"

# 5. Declarar desacuerdo bilateral sin last-write-wins (PAT-7)
vault run vault_propagate --mark-contradicts 07_Knowledge/nota-a.md --other-note 07_Knowledge/nota-b.md --reason "Criterios divergentes"

# 6. Verificar salud y refrescar índices tras la curación
vault run vault_reindex --graph
vault run vault_audit
```

## Decision gates

| Situation | Action |
|---|---|
| `--curate-apply --accept-plan` responde `PLAN_CHANGED` | El vault cambió desde el ensayo: repite `--curate-plan`, revisa el plan nuevo y acepta su `plan_id`; no reintentes con el viejo |
| `--curate-plan` trae `automation_candidates` | El procedimiento se hizo a mano 3 veces o más: propone una tool o un guard (ciclo de `vault-mejora-continua`) en vez de aplicar otra vez el mismo paso |
| `--curate-plan` reporta `conflict_warnings` | No apliques a ciegas; inspecciona ambas banderas y usa `--mark-contradicts` (`PAT-7`) si persiste desacuerdo |
| Una bandera carece de `target_note` o `proposed_fix` | Triarla con `--resolve-flag ... --flag-status triaged` hasta definir destino canónico |
| `POISON_DETECTED` al aplicar o resolver | Detener el lote, registrar el hallazgo y descartar la bandera envenenada |
| `vault_audit` baja tras el lote | Corregir enlaces/metadatos antes de cerrar la sesión |

## Output contract

Reportar: esta skill y versión (`v1.1`), las banderas inspeccionadas/aplicadas/omitidas,
el acta generada en `19_Audits/curation/`, los conflictos `PAT-7` declarados y la salud
final reportada por `vault_audit`.
