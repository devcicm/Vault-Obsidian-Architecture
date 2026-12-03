# Roadmap -- Hoja de Ruta

> Hallazgos pendientes priorizados. Severity-based.
> Pending findings prioritized. Severity-based.

---

## ES

Total de hallazgos documentados en auditoría 2026-06-28: 85+

### Críticos (en curso)

- ✅ A2/A3: AP-24, AP-25 registrados en NORM_CATALOG
- ✅ A1: Versión triple sincronizada en v36.0
- ✅ B1: atomic_write_text temp leak fixed
- ✅ C1/C2: Trace files unificados en 00_System/
- ✅ F1/F2: CI + 132 tests passing
- ✅ I1/I5: Secret scanning integrado en atomic_write_text

### Pendientes (próximas fases)

| ID | Severidad | Descripción |
|---|---|---|
| D2 | HIGH | ~~Hotfix path undocumented~~ -- saldada; 2026-11-30 (`docs/HOTFIX.md`) |
| D3 | HIGH | ~~vault_init --clean no backup before wipe~~ -- saldada; verificado 2026-11-30 (cuarentena verificada, `scripts/vault_init.py:26`) |
| D4 | MEDIUM | Version detection by folder heuristic is fragile |
| G1 | HIGH | No guidance for concurrent users |
| G2 | HIGH | No fork-and-modify scenario guidance |
| H1 | HIGH | ~~No vault_undo tool~~ -- saldada; verificado 2026-11-30 (`scripts/vault_undo.py`) |
| H2 | HIGH | --dry-run only on 12 of 94 scripts |
| H6 | MEDIUM | ~~Missing common commands (vault_delete, vault_rename, etc.)~~ -- saldada; verificado 2026-11-30 (`vault_delete`, `vault_move`) |
| J1 | HIGH | ~~No plugin/extension system~~ -- saldada; 2026-12-02 (ADR-0005, extensiones declarativas) |
| J3 | HIGH | ~~NORM_CATALOG not externally extendable~~ -- saldada; 2026-12-02 (`00_System/extensiones/normas.yaml`) |
| K3 | HIGH | ~~Two slugify implementations (25+ duplicates)~~ -- SALDADA en v41.25 (CN-05: 15 sombras borradas, un dueño) |
| K4 | HIGH | ~~utcnow duplicated in 15+ scripts~~ -- SALDADA en v41.25 (CN-05: 9 sombras borradas, un dueño) |

---

## EN

Total findings documented in audit 2026-06-28: 85+

### Critical (in progress)

(See list above in ES section.)

### Pending (next phases)

(See table above in ES section.)
