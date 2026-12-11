# Vault Scripts

Scripts Python del estándar **Vault Obsidian Architecture** (versión vigente: `vault_version.CURRENT_VERSION`). Implementan las 132 tools activas del vault como ejecutables CLI independientes + módulo de observabilidad + MCP server monolith.

- **176 archivos Python** — 132 tools activas (125 con script + 2 JS-native backup/restore base64) + tools internas + meta/spec + bibliotecas; las 8 archivadas viven aparte en `_archived/`. Cuáles están disponibles, cuáles tienen ejemplo verificado y cuáles no deben usarse: [`../docs/DISPONIBILIDAD-DE-TOOLS.md`](../docs/DISPONIBILIDAD-DE-TOOLS.md)
- **AP-36 (v38.1, reforzado en v39)** — contención e idempotencia: todo side-effect (backups, traces, locks, stubs) vive DENTRO del vault; rutas derivadas de `get_vault_root()`, nunca de `__file__` ni CWD. `vault_norms.py --audit` lo verifica hasta **2 niveles** por encima del vault (el punto ciego del patrón `parent.parent.parent`) y reporta si la raíz se detectó por suposición
- **Contrato de tools (v39)** — `tool-spec.json` vive en **`<vault>/00_System/`**, resuelto por `vault_io.tool_spec_path()`. `resolve_tool_spec()` mantiene `scripts/tool-spec.json` como fallback de solo lectura para vaults no migrados
- **`VAULT_STRICT_ROOT` (v39)** — si la detección de raíz tendría que caer a la raíz del repo, lanza `RuntimeError` en vez de adivinar. Inspecciona la rama que resolvió con `vault_io.vault_root_origin()` / `vault_root_is_confident()`
- **Saneamiento de índices (v38.1)** — `vault_section_index.py --heal [--root]` regenera índices con formato legacy `[[stem|alias]]` o ausentes; el auto-index post-write se auto-cura si un agente escribe `index.md` a mano
- **MCP Server:** `../mcp/nodejs/vault-mcp-server.mjs` — monolito Node.js que expone 101 de las 132 tools activas via MCP Protocol (las otras 31 se ejecutan por CLI o en el checkout) (JSON-RPC 2.0) con transporte dual stdio + SSE/HTTP. Catálogo canónico generado desde `vault_mcp_catalog.py --sync`
- **Python 3.10+** requerido — una dependencia obligatoria, PyYAML (declarada en `pyproject.toml`)
- **VAULT_ROOT** auto-detectado por `vault_io.py` — soporta layouts consumer-repo (`scripts/` + `vault-foo/`) y scripts-inside-vault; requiere marcador de CONTENIDO (01_Projects/02_Observability/03_Decisions/.obsidian), no solo 00_System/99_Index (evita el ciclo auto-reforzado de detección); override runtime con `set_vault_root()`/env `VAULT_ROOT`
- **Timeout automático** — todas las tools terminan en ≤60s (configurable via `VAULT_TOOL_TIMEOUT` env var)
- **JSON siempre** — cualquier error devuelve `{"ok": false, "error_code": "...", "recovery": {...}}`
- **Frontmatter v29+** — todas las notas generadas incluyen `cia_integrity`, `cia_availability`, `cia_sensitivity`, `agent`
- **Content gate estricto** — vault_write rechaza notas con <3 líneas reales y <10 palabras reales (AP-11 fuerte)
- **nextActions prescriptivo** — vault_audit devuelve un bloque `nextActions` con comandos copy-paste para mantener 100/100
- **Scaffolds auto-creados** — `vault_init` crea primers en secciones vacías para que el vault arranque en 100/100
- **Escrituras atómicas** — notas y JSON críticos usan `atomic_write_text`/`atomic_write_json` de `vault_io.py`
- **Convención de nomenclatura** — usa sufijos explícitos para eliminar ambigüedad: `-runtime`, `-config`, `-client`, `-db`, `-server`, `-service`, `-concept`, `-api`, `-framework`, `-pattern`, `-runbook`. Ej: `redis-runtime` (infra) vs `redis-client` (dependency) vs `redis-config` (config)

---

## Índice por grupo

| Grupo | Scripts |
|---|---|
| [Grupo 1 — Core](#grupo-1--core) | vault_write, vault_read, vault_search, vault_list, vault_append, vault_diff, vault_merge, vault_move |
| [Grupo 2 — Observabilidad](#grupo-2--observabilidad) | vault_log_error |
| [Grupo 3 — Patrones](#grupo-3--patrones) | vault_pattern_save, vault_pattern_list |
| [Grupo 4 — Diagramas](#grupo-4--diagramas) | vault_diagram_save, vault_relation_add, vault_mermaid_check, vault_diagram_export |
| [Grupo 5 — Conocimiento](#grupo-5--conocimiento) | vault_knowledge_save, vault_knowledge_get |
| [Grupo 6 — Salud del Vault](#grupo-6--salud-del-vault) | vault_fuente_unica, vault_audit, vault_gobernanza, vault_validate, vault_graph, vault_graph_merge, vault_graph_inspect, vault_infografia |
| [Grupo 7 — Runbooks](#grupo-7--runbooks) | vault_runbook_save, vault_runbook_log |
| [Grupo 8 — Infraestructura](#grupo-8--infraestructura) | vault_infra_save, vault_infra_map, vault_env_save, vault_env_matrix |
| [Grupo 9 — Migración](#grupo-9--migración) | vault_migrate_docs, vault_migrate_rollback |
| [Grupo 10 — Línea de Tiempo](#grupo-10--línea-de-tiempo) | vault_timeline |
| [Grupo 11 — Vista del Proyecto](#grupo-11--vista-del-proyecto) | vault_project_status, vault_project_overview, vault_project |
| [Grupo 12 — Código](#grupo-12--código) | vault_code_module, vault_code_relation, vault_code_map, vault_code_query, vault_code_sync, vault_code_review, vault_code_tag |
| [Grupo 13 — Backups](#grupo-13--backups) | vault_backup, vault_backup_list, vault_restore, vault_backup_base64, vault_restore_base64 |
| [Grupo 14 — Seguridad](#grupo-14--seguridad) | vault_security_scan |
| [Grupo 15 — Índices](#grupo-15--índices) | vault_section_index, vault_master_index, vault_reindex |
| [Grupo 16 — Bibliografía](#grupo-16--bibliografía) | vault_bibliography_save |
| [Grupo 17 — Drift Detection](#grupo-17--drift-detection) | vault_drift_detect |
| [Grupo 18 — Flujos](#grupo-18--flujos) | vault_flow_save |
| [Grupo 19 — Requerimientos](#grupo-19--requerimientos) | vault_requirement_save |
| [Grupo 20 — Tests](#grupo-20--tests) | vault_test_save, vault_qa_save, vault_quality_dashboard |
| [Grupo 21 — IA Governance](#grupo-21--ia-governance) | vault_ai_decision |
| [Grupo 22 — Versionado](#grupo-22--versionado) | vault_standard_upgrade, vault_undo, vault_history_compact |
| [Grupo 23 — Change Log](#grupo-23--change-log) | vault_change_log, vault_delete |
| [Grupo 24 — Data Quality](#grupo-24--data-quality) | vault_quality_check, vault_fundamentals |
| [Grupo 25 — Propagación](#grupo-25--propagación) | vault_impact, vault_propagate |
| [Grupo 26 — Tokens](#grupo-26--tokens) | vault_tokens, vault_token_counter, vault_token_service |
| [Grupo 27 — Session Delta y Tags](#grupo-27--session-delta-y-tags) | vault_delta, vault_ronda, vault_tags |
| [Grupo 28 — Producción/SRE](#grupo-28--producciónsre) | vault_incident_save, vault_slo_save |
| [Grupo 29 — Release](#grupo-29--release) | vault_release_save |
| [Grupo 30 — Riesgos/Calidad](#grupo-30--riesgoscalidad) | vault_risk_save, vault_privacy_save, vault_ncr_save |
| [Grupo 31 — Bootstrap](#grupo-31--bootstrap) | vault_init, vault_onboard |
| [Grupo 32 — Gestión de Carpetas](#grupo-32--gestión-de-carpetas) | vault_folder_registry, vault_section |
| [Grupo 33 — Corrección Automática](#grupo-33--corrección-automática) | vault_fix_brackets, vault_graph_fix, vault_frontmatter_heal, vault_frontmatter_completar, vault_supersede |
| [Grupo 34 — Memoria de Contexto](#grupo-34--memoria-de-contexto) | vault_preferences, vault_model_profile, vault_query_parse, vault_subgraph, vault_context_pack, vault_ingest, vault_arquitectura_en |
| [Grupo 35 — Normas](#grupo-35--normas) | vault_norms, vault_arch, vault_blame_audit, vault_changelog_check, vault_error_contract, vault_foreign_check, vault_gate, vault_doc_counts, vault_doc_sync, vault_doc_staleness, vault_noop_audit, vault_smoke, vault_toolkit_audit, vault_voice, vault_servicio, vault_blueprint, vault_norms_coherence, vault_criterios, vault_ciclos, vault_clones, vault_kernel, vault_excepcion_declarada, vault_silencio, vault_recursos, vault_procesos_git, vault_tests_higiene, vault_produccion, vault_esquema, vault_metricas, vault_fix_all |
| [Grupo 36 — Defectos y Cuarentena](#grupo-36--defectos-y-cuarentena) | vault_bug_save, vault_quarantine |
| [Grupo 37 — Skills](#grupo-37--skills) | vault_sdd_init, vault_sanacion |
| [Observabilidad de Tools](#observabilidad-de-tools) | vault_errors |
| [Utilidades internas](#utilidades-internas) | vault_index, vault_dataset, vault_io, vault_link_safety |
| [Deprecadas](#deprecadas) | vault_create, vault_migrate, vault_reorganize, vault_tools, vault_render |
| [Meta / Build](#meta--build) | vault_manifest, vault_compact_contracts, vault_test_runner, vault_spec_memory |

---

## Grupo 1 — Core

### `vault_write.py`
Crea o actualiza una nota con frontmatter YAML correcto. Versiona en `.history/` antes de sobreescribir. Actualiza `search-index.json` y regenera el section index automáticamente. Guards AP-20 (bullets vacíos) y AP-21 (wiki-links con ruta).

Si la nota se guardó pero falla el refresco del índice de búsqueda, el resultado incluye `index_warning` con la recomendación de ejecutar `vault_reindex`; la advertencia no implica que se haya revertido la nota.

**Actualizar el frontmatter no vuelve a medir el cuerpo (P6, 2026-12-08).** Sin
`--content` la tool conserva el cuerpo de la nota que ya existe; el gate de
AP-11 no vuelve a exigir tres líneas reales y diez palabras de ese cuerpo,
porque la operación no lo toca. Antes, una nota de dos líneas reales —un H1 y
un párrafo— no podía ni recibir tags: el gate rechazaba el re-guardado con
`content_too_short` (medido en la curación de `rea`, donde cinco notas de
concepto hubo que enriquecerlas solo para poderles poner tags). El gate sigue
valiendo donde vale: al crear una nota o al cambiar su cuerpo.

**«Contenido real» tiene un dueño (P10, 2026-12-08).** El gate y la medida de
profundidad de AP-79 usan las mismas dos funciones del núcleo,
`vault.kernel.contenido.lineas_reales` y `palabras_reales`. Los umbrales
difieren y a propósito —esta puerta bloquea la nota que no dice nada, AP-79
informa del nivel de la que ya existe—; lo que no puede ser es que las dos
medidas diverjan sobre qué es contenido (AP-57).

```bash
python vault_write.py --folder "01_Projects/mi-api" --title "Status" --content "# Status\n\nActivo"
python vault_write.py --adr --folder "03_Decisions" --title "Serializar escrituras" --tags "arch,backend" --content @file:adr.md
python vault_write.py --folder "07_Knowledge" --title "Glosario" --content "..." --meta-file meta.json
```

| Parámetro | Requerido | Descripción |
|---|---|---|
| `--folder` | sí | Ruta relativa al vault root |
| `--title` | sí | Título de la nota |
| `--content` | sí | Contenido Markdown. Usar `@file:ruta` para leer de archivo |
| `--tags` | no | Lista de etiquetas |
| `--meta` | no | JSON adicional para frontmatter |
| `--meta-file` | no | Ruta a JSON con frontmatter adicional (evita problemas de quoting en PowerShell) |
| `--adr` | no | Escribe un ADR en `03_Decisions`: siguiente `adr-NNN` libre, `status: draft` (`meta_adr()`), y rechaza con `VALIDATION_FAILED` el cuerpo sin Contexto/Decisión/Consecuencias, con la plantilla en la pista (AP-07). Pedir otro `status` es `CONFLICTING_ARGS`: quien redacta no aprueba (AP-64) |

**CN-01 — el nombre sale del slug canónico (v40.35).** El fichero se deriva del título con
`slugify_strict`, el mismo que usa el resto del toolkit: «Mapa de Código — ANS (v2)» es
`mapa-de-codigo-ans-v2.md`. Hasta v40.34 `vault_write` conservaba acentos y puntuación
(`mapa-de-código-—-ans-(v2).md`). Una nota ya escrita con ese nombre, o con otras
mayúsculas, **se actualiza en su sitio** con su nombre y su `id`; el nombre nuevo solo se
estrena cuando no existe ninguna. Un título sin letras ni dígitos (`!!!`) conserva el nombre
del criterio anterior en vez de quedarse vacío.

**AP-07 y AP-64 — cerrar una decisión exige su porqué y su responsable (2026-11-17).**
El dueño de la escritura (`vault_io.atomic_write_text`, y con él todo escritor) rechaza
con `VALIDATION_FAILED` la escritura que deja un ADR de `03_Decisions/` en un estado
cerrado o terminal sin Contexto/Decisión/Consecuencias —la plantilla va en
`recovery.hint`— o que lo cierra sin `responsable:` (o con su propio agente como
responsable). Un borrador y una nota que no es ADR no se tocan; una nota que ya existía
no se bloquea hasta que se reescribe su cuerpo o se cierra, y cambiar solo su
frontmatter (`vault_supersede`) sigue abierto. Una actualización que no menciona
`responsable` lo conserva.

**AP-41 — el ciclo de vida se verifica al escribir.** Al actualizar una nota
existente, `vault_write` lee su frontmatter y comprueba la transición de `status`
contra `vault_norms.STATUS_TRANSITIONS`. Una transición que no está en la máquina
se rechaza con `illegal_status_transition` y el mensaje enumera los destinos
válidos; si el salto era el correcto, lo que hay que corregir es la máquina, no la
nota. Consecuencias de la misma lectura: una escritura que **no** menciona
`status` conserva el estado previo (antes caía a `draft`), y el `id` y el
`createdAt` de la nota sobreviven a la actualización — el `id` que devuelve la
tool es el que está en el archivo.

```bash
# rechazado: desde 'draft' no se puede ir directo a 'verified'
python vault_write.py --folder "07_Knowledge" --title "N" --content "..." --meta '{"status":"verified"}'
# {"ok": false, "error_code": "illegal_status_transition", "from_status": "draft",
#  "to_status": "verified", "allowed": ["archived", "in-progress", "reviewed"]}
```

Las transiciones **ya ocurridas** no las ve el guard: las reporta
`python vault_norms.py --audit` recorriendo `.history/`.

#### Contexto acotado: Autoría (v40.0)

Los 38 módulos que escriben notas —`vault_write`, `vault_move`, `vault_read`, los 17
`*_save` y sus vecinos— forman el contexto **Autoría**, el último de los nueve en
migrarse al dominio. Al llegar aquí los otros ocho estaban a cero y Autoría concentraba
**los 31 vínculos congelados que quedaban: el 100% de la deuda de AP-49**.

La causa se ve en el diff, y no es un descuido puntual: veinticinco módulos derivaban
`SECCION_DIR = VAULT_ROOT / "0X_Loquesea"` en tiempo de import, cada uno copiado del
fichero de al lado al crearlo. `set_vault_root()` existía desde hacía versiones y no
podía reapuntar a ninguno — la costura de inyección estaba ahí y no servía.

Por eso `RepositorioAutoria` **no enumera secciones**: se piden por nombre a `seccion()`,
que valida contra `vault_registry.ORDERED_SECTIONS` y falla ruidosamente ante un nombre
desconocido. Veintidós constantes copiadas veinticinco veces eran veintidós ocasiones de
que un typo creara una carpeta huérfana en el vault del usuario sin que nada lo notara.

Cuatro rutas que Autoría lee y actualiza pero **no define** se piden a su dueño: el
índice de búsqueda, el de hashes y el registro de etiquetas a `RepositorioIndices`; el
grafo a `RepositorioGrafo`. `vault_change_log` pide la bitácora a `RepositorioGobernanza`,
que es quien la declara y de donde la leen `vault_fundamentals` y `vault_quality_check`.

Con esta fase `vault_arch --check` mide **0 vínculos congelados**, frente a los 82 en 62
módulos del arranque. Es la primera vez que la inyección de dependencias del estándar es
real en todo el dominio, y el test `test_no_queda_un_solo_vinculo_congelado_en_el_repo`
lo vuelve irreversible: cualquier módulo nuevo que derive su ruta al importarse lo rompe.

---

### `vault_read.py`
Lee una nota del vault por ruta relativa o por título.

```bash
python vault_read.py --path "01_Projects/mi-api/status.md"
```

---

### `vault_search.py`
Búsqueda full-text en `search-index.json` con score ponderado.

```bash
python vault_search.py --query "circuit breaker"
python vault_search.py --query "deploy" --tag proyecto/mi-api
python vault_search.py --query "error" --folder "02_Observability"
python vault_search.py --query "quetzal migratorio" --ranking bm25
```

**`--ranking bm25`** (2026-11-16, LLM Wiki de Karpathy) puntúa la **nota entera**
con Okapi BM25 de la stdlib, sobre las estadísticas de términos que
`vault_reindex` guarda en cada fila de `search-index.json` (`terms`, `length`;
dueño `vault/indices/bm25.py`, el mismo tokenizador para el índice y la
consulta). `pesos` —título×4, tags y el extracto de 200 caracteres— sigue siendo
el **por defecto**, y no por preferencia: medido con la función de recuerdo del
banco (`tests/banco_agente.recuerdo_preexistente`, título → paquete), BM25
regresó. Copia de `pos/vault-pos` (27 candidatas, muestra 25): `recall_pack`
1.0 → 0.96 y `acierto_primera` 1.0 → 0.88. Copia de `vault dev codex` (234,
muestra 25): 0.96 → 0.96 y 0.92 → 0.92. Copia de `vault-sandbox` (2): acierto
1.0 → 0.5. Ninguno es un vault ajeno al estándar —no hay uno en la máquina de
medida—, así que la cifra de la regla 7 está pendiente. Un índice escrito antes de
las estadísticas cae a `pesos` y lo dice en `warnings` (con `vault_reindex` como
salida); el envelope publica siempre `ranking`, el que se usó.

---

### `vault_list.py`
Lista notas de una carpeta del vault.

```bash
python vault_list.py
python vault_list.py --folder "01_Projects"
python vault_list.py --folder "02_Observability/errors"
```

---

### `vault_append.py`
Agrega contenido al final de una nota existente (modo append-only). Útil para changelogs y session logs.

```bash
python vault_append.py --path "01_Projects/mi-api/changelog.md" --content "## v1.2\n\nFix deploy"
python vault_append.py --path "04_Sessions/2026-05-09.md" --content "Completado ADR-003" --section "## Tasks"
```

---

### `vault_diff.py`
Muestra el historial de versiones de una nota comparando versiones en `.history/`.

```bash
python vault_diff.py --path "01_Projects/mi-api/overview.md"
python vault_diff.py --path "01_Projects/mi-api/overview.md" --version "2"
```

---

### `vault_merge.py`
Detecta y resuelve duplicados entre vaults o dentro del mismo vault. `--action dedup` agrupa por stem y conserva la más reciente; `--action dedup-pare` fusiona exactamente dos notas nombradas con `--pare A B [--keep A|B]`: une tags y `relations:`, añade las secciones que faltan y borra el perdedor reescribiendo sus enlaces al ganador. Si una sección existe en ambas con contenido distinto, aborta con el informe salvo `--force`, que conserva la del ganador y adjunta la del perdedor en `## Aportes de <nota>`.

```bash
python vault_merge.py --action detect
python vault_merge.py --source "/path/to/other-vault" --action merge --conflict skip
python vault_merge.py --action dedup   # hacer vault_backup primero

# Fusionar dos notas nombradas y borrar la perdedora sin dejar enlaces rotos
python vault_merge.py --action dedup-pare --pare 07_Knowledge/a.md 07_Knowledge/b.md
python vault_merge.py --action dedup-pare --pare 07_Knowledge/a.md 07_Knowledge/b.md --keep B
python vault_merge.py --action dedup-pare --pare 07_Knowledge/a.md 07_Knowledge/b.md --force
```

---

### `vault_move.py`
Reubica una nota o una carpeta entera y **arrastra las referencias**: reescribe los wiki-links que apuntaban al origen, regenera `search-index.json` y `graph.json`, y anota el movimiento en el change log (fila `moved` con `moved_at`, el instante del movimiento), que es su **único registro**: `00_System/move-log.json` ya no se escribe (bigo-inmutabilidad, 2026-11-19); el de un vault anterior queda congelado y `vault_graph` y `vault_audit` lo siguen leyendo, antes que las filas del log. Mover un `.md` a mano rompe el grafo en silencio; esta tool es la forma soportada de hacerlo.

```bash
python vault_move.py --from "01_Projects/old/note.md" --to "03_Decisions/note.md"
python vault_move.py --folder "01_Projects/old" --to-folder "01_Projects/new"
python vault_move.py --from "01_Projects/foo.md" --to "03_Decisions/foo.md" --dry-run
python vault_move.py --from "01_Projects/foo.md" --title "Foo, la decisión"
python vault_move.py --from "01_Projects/foo.md" --to "03_Decisions/foo.md" --title "Foo, la decisión"
python vault_move.py --impact --from "01_Projects/foo.md" --to "03_Decisions/foo.md"
python vault_move.py --from "03_Decisions/foo.md" --to "07_Knowledge/foo.md" --type concept
python vault_move.py --upgrade-skeleton-titles --dry-run
python vault_move.py --upgrade-skeleton-titles
```

`--impact` responde "¿a cuántas notas afecta esto?" sin tocar nada; `--dry-run` simula el movimiento completo.
`--title` (con `--from`, y `--to` opcional) retitula por el dueño del bloque: cambia
`title:` y, si coincide, el H1; refresca `updatedAt`, grafo e índice de búsqueda, y deja
fila `curated` en el change-log. Sin `--to` la nota no se mueve: solo cambia de título.
`--upgrade-skeleton-titles` migra las notas que quedaron con el título viejo
`"<project> - Esqueleto de <Sección>"` al nombre estable `"<project> - Esqueleto - <Folder>"`:
cada nota pasa por el mismo dueño del título, y las de 0 bytes se nombran en
`notes_empty` sin reescribirse.

Mover a otra sección es reclasificar, y se juzga con el mismo criterio que `vault_write`
(CN-02): el destino tiene que ser una sección del vault —del estándar o propia y activa;
una propia retirada solo admite reordenar lo que ya tiene— y el `type` de la nota tiene
que poder vivir allí. Si no puede, el movimiento se rechaza con `INVALID_INPUT` y la pista
enumera los tipos de la sección destino; `--type` (solo con `--from`/`--to`) fija el nuevo
`type`, refresca `updatedAt` si la nota lo tiene y la respuesta lo publica en
`reclassified`. `--folder` no reclasifica: comprueba todas las notas antes de mover
ninguna y, si alguna no encaja, no mueve nada.

---

Contesta en prosa; `--json` devuelve el envelope de la tool. La CLI de producto (`vault run`) y el servidor MCP se lo piden solos: el criterio es del catálogo, `json_flag`.

## Grupo 2 — Observabilidad

### `vault_log_error.py`
Registra errores, antipatrones, vulnerabilidades, métricas, alertas y SLOs en `02_Observability/`.

```bash
python vault_log_error.py --type error --title "SSH Timeout" --description "..." --severity high
python vault_log_error.py --type antipattern --title "N+1 Query" --description "..." --severity medium --project mi-api
python vault_log_error.py --type vulnerability --title "API Key Exposed" --severity critical
python vault_log_error.py --type metric --title "Response Time P99" --description "..." --severity info \
  --meta '{"service":"api","value":"245ms","unit":"ms","objective":"200ms"}'
python vault_log_error.py --type slo --title "API Availability" --description "..." --severity info \
  --meta '{"sli":"requests < 500","objective":99.9,"window":"30d"}'
```

| `--type` | Carpeta destino |
|---|---|
| `error` | `02_Observability/errors/` |
| `antipattern` | `02_Observability/antipatterns/` |
| `vulnerability` | `02_Observability/vulnerabilities/` |
| `metric` | `02_Observability/metrics/` |
| `alert` | `02_Observability/alerts/` |
| `slo` | `02_Observability/slos/` |

---

## Grupo 3 — Patrones

### `vault_pattern_save.py`
Documenta un patrón de diseño, arquitectura, código o integración en `05_Patterns/`, o escanea un repositorio (interno o externo) para registrar los patrones detectados con evidencia (`--scan-path`).

```bash
python vault_pattern_save.py --project mi-api --name "Circuit Breaker" --type code \
  --status planificado --description "Fallos en cascada" --notes "Solución y implementación"
python vault_pattern_save.py --project mi-api --scan-path /ruta/al/repo
python vault_pattern_save.py --rebuild-index
```

El estado del patrón (`--status`) se guarda en `pattern_state` y sus transiciones las valida la máquina de estados del propio patrón; volver a guardar el mismo estado no es una transición, y lo que un guardado no repite (`--description`, `--files`, `--related`, `--notes`) se conserva de la nota. La nota lleva `tags` (proyecto, tipo y `pattern`, más los que ya tuviera). `--scan-path` detecta patrones en código Python (AST) y multi-lenguaje y los persiste con archivo, línea y símbolo (opcionalmente filtrados con `--category`). `--rebuild-index` reconstruye `05_Patterns/index.json` desde las notas que declaran `pattern_state` y lista en `skipped` las que no reconoce; es la recuperación que publica `vault_pattern_list` cuando falta el índice.

| `--type` | Carpeta |
|---|---|
| `design` | `05_Patterns/design/` |
| `architecture` | `05_Patterns/architecture/` |
| `code` | `05_Patterns/code/` |
| `integration` | `05_Patterns/integration/` |

---

### `vault_pattern_list.py`
Lista todos los patrones documentados, publica el catálogo canónico categorizado y ordenado (`--catalog`) o detecta patrones en solo lectura en un repositorio interno o externo (`--scan-path`), cruzándolos contra `05_Patterns/index.json`.

```bash
python vault_pattern_list.py --project mi-api
python vault_pattern_list.py --type architecture
python vault_pattern_list.py --catalog
python vault_pattern_list.py --scan-path /ruta/al/repo --category estructurales
```

---

## Grupo 4 — Diagramas

### `vault_diagram_save.py`
Guarda diagramas Mermaid, ASCII o PlantUML en `06_Diagrams/`.

```bash
python vault_diagram_save.py --project mi-api --title "Auth Flow" --diagram_type mermaid \
  --category sequence --content "sequenceDiagram\n  Client->>Server: POST /login"
```

| `--category` | Carpeta |
|---|---|
| `entity` | `06_Diagrams/entity/` |
| `component` | `06_Diagrams/component/` |
| `sequence` | `06_Diagrams/sequence/` |
| `dependency` | `06_Diagrams/dependency/` |
| `flow` | `06_Diagrams/flow/` |

---

### `vault_relation_add.py`
Agrega una relación entre entidades y auto-regenera el ERD Mermaid en `06_Diagrams/entity/`.

```bash
python vault_relation_add.py --project mi-api --from "User" --to "Order" \
  --relation_type has_many --cardinality "1:N"
python vault_relation_add.py --project mi-api --from "ServiceA" --to "ServiceB" \
  --relation_type calls
```

| `--relation_type` | Símbolo Mermaid |
|---|---|
| `has_one`, `has_many`, `belongs_to`, `many_to_many` | ERD |
| `implements`, `extends`, `depends_on`, `uses`, `calls`, `owns`, `aggregates` | Graph TD |

---

### `vault_mermaid_check.py`
Valida la sintaxis de los bloques Mermaid del vault antes de que Obsidian los renderice rotos. `--fix` sana los bloques que el compilador rechaza: el heal de AP-25 (guard en `vault_diagram_save`, audit aquí).

Cuando el oráculo está instalado, la sintaxis la valida el **compilador real de Mermaid** (`mermaid.parse` sobre jsdom, via `mcp/nodejs/mmd_validate.mjs`), que caza errores que el parser heurístico deja pasar (labels con paréntesis sin comillas, saltos `\n` literales, `<br/>(...)` antes del `]`) y refuta los falsos positivos de llaves/corchetes; las reglas semánticas del dominio (`undefined_class/entity/state`) siguen siendo del estándar. Sin oráculo degrada al heurístico **declarando la cobertura** en el envelope (`oraculo.disponible: false` + `motivo`). El oráculo requiere Node y `npm install --no-save mermaid@11.4.1 jsdom@25.0.1` junto a `mmd_validate.mjs` (versiones fijadas; el envelope publica `parser_version` y `version_drift`) (o un pack externo en `VOAS_MERMAID_ORACLE`).

La sanación también exige el compilador: cada bloque roto recibe composiciones de sanadores mecánicos (`saltos_literales`, `edge_label_especial`, `er_etiqueta`, `label_especial`, `corchete_abierto`) y **solo se escribe la propuesta que el compilador aprueba** — un bloque con varios defectos exige la composición, porque la propuesta parcial sigue parseando mal. Lo no salvable queda declarado intacto con el error activo. El escaneo de secretos se conserva (`guarda_secretos` en guardas); el saneado de `atomic_write_text` se omite a propósito: mutaría los bytes que el compilador aprobó. `--dry-run` propone y reporta sin escribir.

```bash
python vault_mermaid_check.py
python vault_mermaid_check.py --path "06_Diagrams/foo.md"
python vault_mermaid_check.py --project "mi-api"
python vault_mermaid_check.py --fix --dry-run   # la propuesta, sin escribir
python vault_mermaid_check.py --fix             # sanea y re-diagnostica
python vault_mermaid_check.py --fix --json
```

---

Contesta en prosa; `--json` devuelve el envelope de la tool. La CLI de producto (`vault run`) y el servidor MCP se lo piden solos: el criterio es del catálogo, `json_flag`.

### `vault_diagram_export.py`
Exporta diagramas con opciones de visualización persistidas (zoom, pan, dirección, nodos resaltados u ocultos). Sirve para sacar una vista concreta de un diagrama grande sin editar el original.

```bash
python vault_diagram_export.py --path "06_Diagrams/foo.md"
python vault_diagram_export.py --path "06_Diagrams/foo.md" --zoom 2.0 --pan_x 100
python vault_diagram_export.py --path "06_Diagrams/foo.md" --highlight "A,B" --hide "C"
python vault_diagram_export.py --project "mi-api" --filter flowchart --output "export/"
python vault_diagram_export.py --config --zoom 1.5 --fit   # guarda configuración global
```

---

Contesta en prosa; `--json` devuelve el envelope de la tool. La CLI de producto (`vault run`) y el servidor MCP se lo piden solos: el criterio es del catálogo, `json_flag`.

## Grupo 5 — Conocimiento

### `vault_knowledge_save.py`
Documenta conocimiento de dominio en `07_Knowledge/` con categoría explícita.

```bash
python vault_knowledge_save.py --project mi-api --title "Stripe Webhooks" --category api \
  --content "# Stripe Webhooks\n\n..."
python vault_knowledge_save.py --project mi-api --title "CQRS" --category concept --content "..."
```

| `--category` | Carpeta |
|---|---|
| `glossary` | `07_Knowledge/glossary/` |
| `api` | `07_Knowledge/apis/` |
| `concept` | `07_Knowledge/concepts/` |
| `business-rule` | `07_Knowledge/business-rules/` |
| `config` | `07_Knowledge/configs/` |
| `dependency` | `07_Knowledge/dependencies/` |
| `framework` | `07_Knowledge/frameworks/` |

---

### `vault_knowledge_get.py`
Busca notas de conocimiento con score ponderado. Auto-lee el contenido si hay exactamente 1 resultado con score ≥ 60.

```bash
python vault_knowledge_get.py --query "Stripe API"
python vault_knowledge_get.py --query "CQRS" --category concept
python vault_knowledge_get.py --query "postgres" --project mi-api
```

---

## Grupo 6 — Salud del Vault

### `vault_audit.py`
Audita la salud del vault: notas vacías, orphans, broken links, notas stale, AP-17 (títulos similares), AP-18 (contenido duplicado cross-folder). Retorna health score 0–100.

```bash
python vault_audit.py
python vault_audit.py --project mi-api
```

**`conceptsWithoutPage` (AP-71, 2026-11-16).** El lint de la LLM Wiki de
Karpathy: los términos —nombres propios de dos o más palabras y siglas, con la
regla de entidades de `vault_ingest`, dueño `vault/kernel/normativa/conceptos.py`—
que mencionan `UMBRAL_CONCEPTO` notas o más (3) y que ningún fichero ni `aliases:`
resuelve, ni literal ni como slug; un `title:` no resuelve (AP-44). Sin
penalización. Los cinco más citados entran en `nextActions` (categoría
`concept_without_page`, con el `vault_write` que crea la página), después de la
hoja de ruta por carpetas, así que no la esconden.

**`archivedSourcesModified`, `ingestsWithoutLog`, `closedDecisionsRewritten`
(AP-73, AP-74, AP-75; 2026-11-17).** Tres listas de trabajo en solo lectura y sin
peso en el `healthIndex`, cada una con `norm`, `checked` y lo que encontró:
la fuente archivada cuyo cuerpo ya no tiene la huella `sha256_cuerpo` registrada al
archivarla (`modified`; sin huella, `unverifiable`); la nota ingerida cuyo
`ingest_pass` no nombra ninguna fila `ingested` del change log (`missing`; sin
pasada, el recuento `unverifiable`); y el ADR cerrado cuyo cuerpo cambió después de su
primera versión cerrada en `.history/` (`rewritten`; sin versiones, `unverifiable`).
Lo que no se puede verificar no se da por limpio.

**`aiDecisionsWithoutPartyAssessment`, `aiRisksReviewOverdue` (AP-78, AP-76;
2026-11-18).** Dos listas de trabajo de gobierno de IA, en solo lectura y sin peso: la
decisión de `16_AI_Governance/` de impacto `critical`/`high` que ya dice a quién afecta
(`impact_assessment: completa`) pero cuyo `evaluacion_por_afectado` no es `completa`
(`missing`; ISO/IEC 42005), y el riesgo `risk_type: ai` no cerrado cuya revisión venció
según `estado_de_revision` (`overdue`, con `owner` y `vence_en`; sin `revisado_en`,
`without_review`; fecha ilegible, `unreadable`; ISO/IEC 23894).

**`notesDepth`, `issues.notesWithoutLead` (AP-79, 2026-11-19).** La nota escalonada,
medida con el criterio del núcleo (`vault.kernel.contenido.profundidad_de_nota`, el
mismo con el que la componen los generadores): una entrada autosuficiente —al menos
`LEAD_MIN_ORACIONES` (2) oraciones y `LEAD_MIN_PALABRAS` (20) palabras reales entre el
H1 y el primer encabezado— y debajo `## Contexto`, `## Detalle` y `## Fuentes`.
`notesDepth` publica `checked`, el `criterion`, el recuento por `nivel` (`byLevel`: 0 sin
entrada, 1 solo entrada, 2 con Contexto o Detalle, 3 además Fuentes), `medianLeadWords`,
`articlesWithoutLead`, `recordsWithoutLeadOrLink` y el desglose `byType` (por `type:` del
frontmatter o, sin él, el de su sección). `issues.notesWithoutLead` lista la nota de
artículo sin entrada (`kind: article`) y el registro de evento —sección de clase
`registro`— sin entrada ni ningún wikilink (`kind: record`); `stats.notesWithoutLead`, su
recuento. Quedan fuera andamios, plantillas, `00_System/` y fuentes archivadas (AP-73).
Sin penalización: `healthScore` y `healthIndex` no se mueven. Las cinco primeras
(`MAX_ACCIONES_DE_PROFUNDIDAD`; artículos antes que registros, las más delgadas primero)
entran en `nextActions` con la categoría `note_without_lead` y el `vault_write` que
reescribe esa misma nota: primero la entrada, después las capas cuando haya algo que
decir en ellas, nunca relleno.

**`issues.emptyFiles` (AP-11; 2026-12-08).** Un `.md` de 0 bytes no es una nota: no tiene frontmatter ni cuerpo. El audit lo publica en `issues.emptyFiles` (`path`, `bytes`, `norm_code: AP-11`) y lo resta de las notas auditadas —no se le piden tags, type, status ni contrato—, con una penalización de **5 puntos por fichero, tope 20**, en la familia `contenido` (`empty_files`). No se excluye del índice de enlaces: si su nombre compite con una nota real, AP-21 sigue reportando el enlace ambiguo, que es lo que ve el lector. La remediación es eliminar el residuo o escribirlo con `vault_write`; cuarentenarlo lo convierte en nota. Medido en la curación de `rea`.

**La fila `linted`.** Solo la corrida que puede escribir en el vault —`--refresh-dq`,
la que refresca `quality-index.json`— deja una fila `linted` en la bitácora de
cambios, por el puerto `bitacora_cambios`; el envelope trae `change_log` o
`change_log_error`. `vault_audit` sin esa opción sigue siendo de solo lectura.

**`--procesos-iso` (ISO/IEC/IEEE 12207, ISO/IEC 33020, ISO/IEC 20000-1, ISO/IEC/IEEE 90003; 2026-11-18).**
Informe en solo lectura de los registros de `vault/kernel/normativa/procesos_iso.py`:
cada proceso de 12207 §6 con la tool que registra su evidencia o declarado `fuera`
con su motivo; las cláusulas de 20000-1 §8 y las de ISO 9001 aplicadas al software
(90003) con su ejecutor o su `hueco`; y el nivel de capacidad 0-5 (ISO/IEC 33020,
sucesora de 15504/SPICE) por proceso, leído de los registros de evaluación de
`19_Audits/` que declaran `process_capability:`. Gana el más reciente por
`assessed_at`; uno inválido sale en `evaluaciones_invalidas` y no aporta nada. La
evaluación la hacen evaluadores competentes: el vault guarda su conclusión. No se
combina con `--project`, `--path` ni `--refresh-dq` (`CONFLICTING_ARGS`).

```bash
python vault_write.py --folder 19_Audits/runs --title "Evaluación de capacidad 2026" \
  --agent qa --tags evaluacion --content @file:evaluacion.md \
  --meta '{"process_capability": {"6.4.3": 2, "6.4.9": 3}, "assessment_method": "ISO/IEC 33020:2019", "assessor": "QA lead", "assessed_at": "2026-11-01"}'
python vault_audit.py --procesos-iso
```

**El score sale del registro `PENALIZACIONES`, no de una fórmula escrita aquí.** Esta sección decía `100 - (vacías×2) - (sin_fm×3) - (broken_links×2) - (stale×1)` — cuatro términos de los veintidós que hay. Los pesos y los topes viven en el registro, agrupados por familia; copiarlos a la documentación es AP-05, y resumirlos mal es lo que ya pasó.

**`healthScore` satura.** Parte de 100 y resta las penalizaciones del catálogo canónico: con dos o tres familias mal puede quedar en 0 y dejar de distinguir un vault regular de uno perdido. Conserva su fórmula y se anota `superseded_by: healthIndex`; los resultados históricos no se recalculan.

La ausencia de `id` exigido por el contrato de nota se publica en `issues.missingId` y resta **3 puntos por nota, hasta 15**, dentro de metadatos (`missing_id`). Reutiliza el detector contractual: los índices derivados y el material ajeno a las secciones no cuentan como notas; un frontmatter ilegible se informa como tal, sin adivinar campos. Esta señal también participa en la normalización de `healthIndex` y `healthProfile`.

**`healthIndex` y `healthProfile` son la lectura que sí discrimina.** Seis familias —estructura, conectividad, metadatos, grafo, contenido, ciclo de vida— cada una normalizada contra su propio tope derivado del catálogo. `healthIndex` es su media **simple**: ponderarla por tope dejaría que la familia con más penalizaciones decidiera el número. Solo llega a 0 si todas las familias tocan fondo.

```jsonc
"healthScore": 0,          // satura: no dice nada más
"healthIndex": 60,
"healthProfile": {
  "conectividad": { "health": 27, "penalty": 51, "cap": 70, "saturated": false },
  "estructura":   { "health": 100, "penalty": 0, "cap": 30, "saturated": false }
  // …
},
"penalties": [ { "id": "orphans", "penalty": 26, "cap": 30, "norm_code": null } ]
```

`saturated` es la información que el número agregado destruía: dice qué familia ya tocó fondo, y por tanto dónde seguir empeorando ya no se nota.

| healthIndex | Estado |
|---|---|
| 90–100 | Excelente |
| 70–89 | Bien |
| 50–69 | Necesita atención |
| < 50 | Crítico |

---

### `vault_validate.py`
Valida frontmatter YAML, campos requeridos y estructura de carpetas nota a nota.

```bash
python vault_validate.py
python vault_validate.py --check frontmatter
python vault_validate.py --check structure
python vault_validate.py --check indexes
python vault_validate.py --check frontmatter --contrato v30
python vault_validate.py --check cumplimiento --folder 07_Knowledge
```

**Qué contrato cumple cada nota (`--check cumplimiento`).** Un informe, no una validación: no reprueba y no cambia `ok`. Por cada nota da las versiones cuyo contrato cumple (`cumple`), la más alta (`version_mas_alta`) y lo que le falta para el vigente (`falta_para_vigente`); el resumen cuenta notas por versión y campos que faltan. Se publica la lista y no un umbral porque el cumplimiento no es monótono: medido en dos vaults ajenos, una nota con `id` y `title` y nada más cumple de v25 a v36 y no cumple ni v18 ni v37. El juez de cada versión es el mismo de `--contrato`, así que lo que el informe da por cumplido, `--contrato vNN` lo aprueba.

---

### `vault_graph.py`
Genera `99_Index/graph.json` con nodos (notas), aristas (wiki-links), orphans y broken links.

```bash
python vault_graph.py
python vault_graph.py --typed
```

Desde v40.0 las once tools del contexto **Grafo** resuelven sus rutas al usarlas, no al importarse: `99_Index/graph.json`, `graph-enriched.json`, `11_Code/.code-index.json`, el registro de etiquetas de código y los diagramas de entidad se declaran una sola vez en `vault/grafo/repositorio.py`. Antes eran dieciocho constantes congeladas repartidas entre once módulos, y solo once ubicaciones distintas: `GRAPH_FILE` se calculaba en tres ficheros y `CODE_DIR` en cinco (AP-05 + AP-49). El efecto visible es que `set_vault_root()` ya alcanza a estas tools.

En el mismo paso se corrigió que `vault_graph` devolviera `savedTo: "99_Index\graph.json"` en Windows mientras `vault_graph_merge` ya devolvía la forma POSIX — la misma ruta con dos formas dentro del mismo contexto, y la de Windows no la resuelve quien lee el envelope desde otra plataforma.

**Identidad por nombre (AP-17).** Un enlace se resuelve con el dueño, `vault_lib.resolver_wikilink`: nombre de fichero, sufijo de ruta y `aliases:`, nunca `title:`. Si dos notas responden al mismo destino —`[[overview]]` con `01_Projects/overview.md` y `07_Knowledge/overview.md`—, el grafo no crea la arista: publica el enlace en `ambiguousLinks` con todos los `candidates`, y la carpeta en el enlace es lo que lo desambigua. Hasta ahora ganaba la nota que el recorrido del disco devolviera antes. Las notas cuyo nombre colapsa a la misma `clave_de_nombre` (`Mi Proyecto.md` / `mi-proyecto.md`) salen en `nameCollisions`. Un enlace ambiguo no se cuenta como roto, porque su destino existe: lo que sobra es una nota.

**Una arista es una relación, no una aparición.** Cada arista sale una vez por `(from, type, to)`, con `id` estable (`from|type|to`) y `occurrences` = cuántas veces se escribió el enlace. `totalEdges` cuenta relaciones: antes, tres `[[cache]]` en una nota eran tres aristas iguales. La identidad la declara `vault/grafo/aristas.py` (`consolidar_aristas`), compartida con `vault_graph_merge`. No se llama `weight` porque `vault_subgraph` ya usa ese nombre para el peso del predicado.

**Un solo escaneo.** `vault_graph` y `vault_graph_merge` leen las notas con `vault_escaneo_grafo.escanear_wikilinks`: el frontmatter con `parse_frontmatter` y los enlaces con el resolvedor de Obsidian; cada uno solo proyecta su esquema (`type: "wiki-link"` aquí, `predicate: "wiki_link"` en el enriquecido). Hasta ahora `title:` y `tags:` se leían con un regex por líneas que dejaba vacías las etiquetas en lista de bloque, sin comillas o de una nota CRLF: contrastado contra `/vcloud`, 86 de 145 notas salían sin etiquetas y 9 sin su título.

**Un solo enumerador.** Los dos productores enumeran con `vault.kernel.enumeracion.notas_en_disco`, el mismo que usa `vault_subgraph` para declarar el desfase. Hasta ahora descartaban las notas con un tramo oculto mirando la ruta **absoluta**: un vault colgado de `~/.claude/` —donde vive `vault-standard`— salía con cero nodos y sin error (AP-44).

**El ratio de AP-31 cuenta relaciones, no notas borradas (2026-12-08).** El
numerador de `typed_edges` son las aristas cuyo predicado está en la ontología
(`scripts/vault_ontology.json`); `wiki_link` queda fuera porque es
navegación, no semántica. Antes contaba cualquier predicado que no fuera
`wiki_link`, y eso incluía `deleted_node`: en el vault `rea` recién onboardeado
`typed_edges` era 1 con `predicate_counts: {"wiki_link": 568}` —el único
«tipado» era una nota que ya no existía— y el ratio publicaba 0,002 como si
el grafo tuviera una relación (medido en la curación de `rea`).

**Nota a nota en cada escritura.** `vault_io.atomic_write_text` pone la nota escrita en `graph.json` (gancho `_auto_grafo`, AP-47): una nota de `vault_write`, `vault_ingest` o cualquier `*_save` existe para `vault_subgraph` sin reconstruir. Solo se lee la nota escrita; los nodos guardan `aliases` y `links`, y con eso la resolución se repite en memoria para el vault entero, así que una nota nueva arregla los enlaces rotos de otras y una homónima vuelve ambiguo un enlace que antes resolvía (AP-17). La reconstrucción y el refresco ensamblan con el mismo `vault.grafo.refresco.ensamblar_grafo`, y un test exige que dejen el mismo grafo. No crea un `graph.json` que no existe, y uno anterior sin `aliases` en sus nodos no se toca: devuelve `graph_without_aliases` con la pista de reconstruir. A mano: `refrescar_nota_en_grafo(ruta)`.

---

### `vault_graph_merge.py`
Unifica en un solo grafo los tres tipos de relación que el vault mantiene por separado: wiki-links, relaciones de entidad y relaciones de código. Genera `99_Index/graph-enriched.json` con predicados semánticos resueltos contra `vault_ontology.json`.

Detecta tres anti-patrones de grafo: **AP-31** (grafo sin tipar), **AP-34** (relaciones tipadas huérfanas) y **AP-35** (silos de relación).

```bash
python vault_graph_merge.py
python vault_graph_merge.py --project "ans"
python vault_graph_merge.py --predicate-filter depends_on,implements,calls
```

**Lo parecido es una sugerencia, no una arista (AP-17).** Un wikilink se resuelve con el mismo dueño que `vault_graph` (`vault_lib.resolver_wikilink`); el extremo de una relación de entidad o de código, por `clave_de_nombre` sobre el nombre de fichero y los `aliases:` de las notas, y solo si responde **una** nota. Hasta ahora fijaban un extremo tres vías que el vault no respalda: el `title:` (que Obsidian no mira), la última nota con el mismo stem normalizado y `SequenceMatcher ≥ 0.75`. Ahora ninguna crea arista: cada caso sale en `suggestions` con `criterion` (`name_key`, `title`, `ambiguous`, `similar`) y `candidates`, y los enlaces con dos notas posibles en `ambiguousLinks`. Se confirma con la carpeta en el enlace, un alias o renombrando. Contrastado contra `/vcloud`: `containers/ct105.md` y `services/ct105.md` hacían que `[[ct105]]` apuntara a la última leída —32 enlaces—, y 14 enlaces relativos o con ancla que salían rotos ahora resuelven.

**Aristas únicas.** Las aristas se consolidan por `(from, predicate, to)` con `vault/grafo/aristas.consolidar_aristas`, por fuente y después en conjunto: cada una lleva `id` y `occurrences`, y si dos declaraciones de la misma relación difieren en un atributo (`label`, `cardinality`…) lo distinto se conserva en `variants` en vez de quedarse con la primera.

**Un predicado desconocido se informa, no se corrige (AP-32).** Si el `relationType`/`type` no está en la ontología ni en `predicate_synonyms`, la arista conserva el que escribió el autor con `predicate_known: false`, y `unknownPredicates` lo publica con `source`, `suggestion` (el predicado válido más parecido, que no se aplica) y `occurrences`. Hasta ahora se sustituía en silencio por el parecido y la lista no se emitía.

---

### `vault_graph_inspect.py`
Inspector de grafo + detector de casi-duplicados + comprobador de sintaxis de wiki-links. Es la vista de diagnóstico previa a `vault_graph_fix`: dice qué está roto y por qué, sin escribir nada.

```bash
python vault_graph_inspect.py --root vault-sandbox
python vault_graph_inspect.py --md                  # informe legible en vez de JSON
python vault_graph_inspect.py --threshold 0.9       # umbral Jaccard de casi-duplicados
python vault_graph_inspect.py --no-templates        # excluye plantillas del near-dup
python vault_graph_inspect.py --include-migrated    # incluye 10_Migrated/ (excluida por defecto)
```

---

Contesta en prosa; `--json` devuelve el envelope de la tool. La CLI de producto (`vault run`) y el servidor MCP se lo piden solos: el criterio es del catálogo, `json_flag`.

### `vault_gobernanza.py`

Valida contenido contra las normas de gobernanza del MCP: secret scan (`AP-08`), content gate, brackets y Mermaid. Diseñada como puerta de entrada del MCP — llamada antes de que un agente escriba contenido en el vault.

```bash
python vault/gobernanza/tool.py --content "texto a validar"
python vault/gobernanza/tool.py --content "texto" --folder "02_Projects/mi-api"
python vault/gobernanza/tool.py --content "texto" --trace
```

No modifica ningún fichero. `--vault-root` se resuelve por autodetección.

---

## Grupo 33 — Corrección Automática

Tool companion de `vault_audit`. Detecta y arregla automáticamente las pathologies de corchetes en wiki-links (`AP-22` empty `[[]]`, `AP-24` nested/inverted/imbalance) que el audit reporta en `issues.malformedWikilinks[]`. El auto-fix es seguro: solo toca las patologías reversibles y deja backup atómico en `VAULT_ROOT/vault-backups/.vault-fix-backup-YYYYMMDD-HHMMSS/` antes de modificar nada (hasta v41.4 iba en la raíz y el audit lo contaba como CN-02).

### `vault_fix_brackets.py`

Detecta y (opcionalmente) corrige brackets malformados en wiki-links.

```bash
# Dry-run: detecta y reporta qué arreglaría (default)
python vault_fix_brackets.py

# Aplica los auto-fixes seguros (con backup automático)
python vault_fix_brackets.py --apply

# Solo audita una nota o carpeta específica
python vault_fix_brackets.py --path "02_Observability/errors/foo.md"

# Solo corrige un tipo de pathology
python vault_fix_brackets.py --only empty --apply
python vault_fix_brackets.py --only nested --apply

# Incluye el sandbox de tests en el escaneo (default: excluido)
python vault_fix_brackets.py --include-sandbox
```

**Kinds detectados:**

| Kind | Norm | Auto-fixable | Qué hace |
|---|---|---|---|
| `empty` | AP-22 | ✅ | `[[]]` / `[[ ]]` → eliminado |
| `nested_open` | AP-24 | ✅ | `[[[[` → `[[` (colapsa anidados) |
| `nested_close` | AP-24 | ✅ | `]]]]` → `]]` (colapsa anidados) |
| `inverted` | AP-24 | ❌ | `]]…[[` orden invertido, requiere revisión manual |
| `unclosed_open` | AP-24 | ❌ | `[[` sin cerrar al EOF, requiere revisión manual |
| `inverted_resolvable` | AP-24 | ✅ | Stray closes que se resuelven al colapsar nested |
| `unclosed_open_resolvable` | AP-24 | ✅ | Opens sin cerrar que se resuelven al colapsar nested |

**Exclusiones automáticas:**
- `vault-obsidian-architecture.md` (el spec documenta la sintaxis `[[...]]`)
- `scripts/` (los tools contienen regex examples con brackets legítimos)
- `*.bak` (backups de upgrades)
- `vault-sandbox/` (test fixtures, requiere `--include-sandbox`)
- `.vault-fix-backup-*` (backups propios del fix)

**Garantías de seguridad:**
- Solo modifica notas dentro de `VAULT_ROOT` (path traversal bloqueado por `vault_io.assert_within_vault`)
- Backup atómico en `vault-backups/.vault-fix-backup-YYYYMMDD-HHMMSS/` antes de cada escritura
- Solo aplica cambios a notas marcadas como `auto_fixable: true` en el dry-run
- El kind `imbalance_*` NUNCA se auto-arregla — siempre requiere revisión manual

**Relación con `vault_audit`:** el bloque `nextActions` del audit ahora incluye `command: "python scripts/vault_fix_brackets.py --apply --path \"<path>\""` para cada nota auto-fixeable, y `command: "Revisar <path>..."` para las que requieren revisión manual. El fix-tool y el audit comparten los mismos patrones de detección (`RE_EMPTY`, `RE_NESTED_*`, stack-based walk).

---

### `vault_graph_fix.py`
Repara wiki-links rotos. Clasifica cada enlace por confianza (`exact_candidate`, `points_to_migrated`, `partial_match`, `no_match`) y aplica solo lo que corresponde al modo elegido. Por defecto es **dry-run**.

```bash
python vault_graph_fix.py --root vault-sandbox --classify        # clasifica, no escribe
python vault_graph_fix.py --root vault-sandbox                   # dry-run del fix
python vault_graph_fix.py --root vault-sandbox --auto-fix-safe --apply
python vault_graph_fix.py --auto-apply-partial 0.75 --apply      # parciales de alta confianza
python vault_graph_fix.py --wizard                               # resuelve parciales a mano
python vault_graph_fix.py --stubs --apply                        # crea stubs para los no_match
```

`--auto-fix-safe` resuelve sin preguntar únicamente lo inequívoco. Los `partial_match` por debajo del umbral se **saltan y se registran**, nunca se adivinan: un enlace mal reparado es peor que uno roto, porque deja de reportarse.

Una nota cuyo frontmatter ya no parseaba antes de tocarla no aborta el arreglo de las demás: se salta, sin escribirse, y sale en `apply_result.skipped_unreadable` y en el log de `00_System/.graph-fixes/` con `cause: frontmatter_ilegible` (AP-46). Repararla es de `vault_frontmatter_heal`. Con `--apply` clasificado las escrituras van en `vault_io.escrituras_en_lote()` (AP-47): sección, búsqueda y grafo se regeneran una vez al cerrar, no por nota.

Contesta en prosa; `--json` devuelve el envelope de la tool. La CLI de producto (`vault run`) y el servidor MCP se lo piden solos: el criterio es del catálogo, `json_flag`.

### `vault_frontmatter_heal.py`
Repara el frontmatter que **existe y no parsea** (AP-56). No es AP-28 —la nota sin bloque— sino la que abre `---`, se ve correcta al abrirla y para `yaml.safe_load` no tiene ni id ni tags ni estado. Por defecto es **dry-run**.

```bash
python vault_frontmatter_heal.py                  # mide, no escribe
python vault_frontmatter_heal.py --apply          # repara
python vault_frontmatter_heal.py --check --strict # exit 1 si queda algo ilegible
```

Dos causas, las dos mecánicas: **escalar sin escapar** (`title: Overview: demo` no es un mapeo) y **delimitador sin cerrar** (el bloque nunca cierra y el parser revienta cientos de líneas más abajo, dentro de un bloque de código — el mensaje de YAML señala dónde explotó, no dónde está el fallo).

Todo lo demás se reporta y **no se toca**: completar un YAML truncado inventa dato, que es peor que el hueco. Y una reparación se acepta solo si después `yaml.safe_load` devuelve un mapa y ninguna clave que ya se leía cambia de valor — el criterio del consumidor, no el propio (AP-44).

No acepta `--root` (regla 1): el destino sale de la autodetección o de `VAULT_ROOT`.

### `vault_frontmatter_completar.py`
Pone los campos del **contrato de nota** que faltan (AP-12, AP-16, AP-26, AP-27, AP-28, AP-29, AP-30): los requeridos de la clase de la nota según `vault_contrato_nota` y los recomendados que el escritor pone siempre (`type`, `status`). Una nota sin bloque recibe uno entero. Por defecto es **dry-run**.

```bash
python vault_frontmatter_completar.py                                  # qué pondría, sin escribir
python vault_frontmatter_completar.py --apply                          # escribe
python vault_frontmatter_completar.py --path 07_Knowledge/x.md --apply # una sola nota
python vault_frontmatter_completar.py --apply --agent claude           # agent explícito
```

Cada valor sale en el envelope con su `origin` —`uuid4`, `primer_h1`, `nombre_de_fichero`, `updatedAt`, `mtime`, `CIA_TRIAD.default`, `--agent`, `VAULT_AGENT`, `seccion`, `por_defecto`—, porque un campo completado no lo escribió quien hizo la nota y hay que poder distinguirlo al revisar. Los valores por defecto son los de `vault_write`, leídos de sus dueños (`POR_DEFECTO` del contrato y `cia_por_defecto()`), no copiados.

Lo que **no toca**: ningún valor que ya está —ni para corregirlo—, un bloque que no parsea (es de `vault_frontmatter_heal`, y sale en `skipped` con esa pista), los artefactos derivados, las instantáneas y lo que no está en una sección del vault. No escribe si la nota cambió entre leerla y escribirla (AP-54). Tras `--apply`, la nota la aprueba `vault_validate`: ese es el criterio, no el de la tool.

La escritura va por `atomic_write_text`, que deja la nota en LF y sin BOM. En una nota CRLF o con BOM el diff es el fichero entero; cada entrada lo declara en `encoding_normalized` (`["bom", "crlf"]`) para que no se descubra en el commit. Medido sobre una copia del sandbox: 26 notas inválidas → 0, y una segunda pasada escribe 0. Con `--apply` las escrituras van en `vault_io.escrituras_en_lote()` (AP-47): cada sección se regenera una vez al cerrar, no por nota.

No acepta `--root` (regla 1).

### `vault_supersede.py`
Anota `superseded_by:` en una nota que **ya existe** sin tocar su cuerpo. Es el paso que el procedimiento de sanación prescribe para un título repetido (AP-17): la sustituida no se borra, declara cuál manda. Por defecto es **dry-run**.

```bash
python vault_supersede.py --path 10_Migrated/GUIA.md --by guia                 # qué escribiría
python vault_supersede.py --path 10_Migrated/GUIA.md --by "[[guia]]" --apply   # escribe
python vault_supersede.py --path 10_Migrated/GUIA.md --by 07_Knowledge/guia --apply --replace
```

Cuál de las dos manda **no lo decide la tool**: lo dice `--by`. La tool comprueba que esa decisión se lea después igual que la leen `vault_audit` y `vault_context_pack`, con el mismo dueño (`vault_lib.resolver_sustitucion`): `--by` se resuelve como un wikilink, por nombre de fichero y `aliases:`, nunca por `title:` (AP-44). Un `--by` roto sale `NOTE_NOT_FOUND`; uno ambiguo, `INVALID_VALUE` con los `candidates` y la pista de escribirlo con la carpeta. Rechaza también la nota a sí misma y el ciclo (la canónica ya declara que la sustituye esta).

Una `superseded_by` distinta ya escrita es una decisión tomada y no se pisa sin `--replace`; la misma no se reescribe (`already: true`, `written: false`). El valor escrito es el enlace más corto que resuelve a una sola nota. La propia nota sustituida no cuenta como candidata: `--by guia` desde `10_Migrated/GUIA.md` resuelve a `07_Knowledge/guia.md` aunque los dos nombres coincidan sin mayúsculas. Tras `--apply`, `vault_audit` cuenta el par en `canonicalShadowResolved` en vez de en la deuda AP-17, y `vault_context_pack` deja de dar a la sustituida como candidata.

No escribe si la nota cambió entre leerla y escribirla (AP-54). La escritura va por `atomic_write_text` (LF sin BOM); una nota CRLF o con BOM lo declara en `encoding_normalized`. No acepta `--root` (regla 1).

---

### `vault_fuente_unica.py`

**El mismo dato con valores distintos en varias notas (AP-05).** Puerta 16.

```bash
python vault_fuente_unica.py --check                 # los conflictos que hay
python vault_fuente_unica.py --report                # legible: qué valor dice cada nota
python vault_fuente_unica.py --check --strict        # exit 1 si hay conflictos nuevos (puerta 16)
python vault_fuente_unica.py --freeze                # baseline; solo puede encoger
python vault_fuente_unica.py --check --root <ajeno>  # contraste de la regla 7, solo lectura
```

**Desacuerdo declarado (PAT-7, 2026-11-16).** Si una de las notas en conflicto
declara `contradicts: ["[[otra-nota]]"]` —el predicado de la ontología, inverso
`contradicted_by`—, el conflicto deja de ser deuda: sale en
`declared_disagreements` y no en `conflicts` ni en `new_conflicts`. Declararlo en
cualquiera de las dos basta. Cada par de valores distintos tiene que estar cubierto
por una declaración: una tercera nota que discrepa sin declararlo mantiene el
conflicto abierto.

**Por qué llegó en v40.15 y no en v19.** AP-05 es `critical` desde v19 y fue la última norma sin detector, declarada así en `cobertura_descubierta` en vez de escondida en una lista vacía. El motivo escrito era cierto: decidir qué es «el mismo dato» sin embeddings es un problema de diseño abierto.

Lo es **en general**. La observación que lo desbloquea es que no hay que resolverlo en general para medir lo que hace daño. Un dato **tipado** —IP, URL, puerto, semver— no se reconoce por parecido: se compara por igualdad. Y su identidad no hay que adivinarla, porque está escrita al lado en forma de clave. `host_ip: 10.10.10.45` en una nota y `host_ip: 10.10.10.50` en otra del mismo ámbito es AP-05 sin semántica de por medio.

| Qué se compara | Cómo se decide la identidad | Ámbito |
|---|---|---|
| `ipv4`, `url`, `puerto`, `semver` | la clave escrita al lado, en `clave: valor` | `project:` del frontmatter, o la carpeta de primer nivel |

**Lo que NO ve, dicho antes de que nadie se apoye en ello.** La divergencia **en prosa** («el servidor está en el .20») no lleva su clave escrita. Los valores **sin tipo** —un `status:`, un `owner:`— divergen entre notas legítimamente, y medirlos sería el ruido que hace que un guard deje de leerse. El **sinónimo** (`ip:` frente a `direccion_ip:`) es la misma cosa para una persona y dos claves distintas aquí; reconocerlo pedía justo los embeddings que el estándar no tiene. **Verde no prueba que el vault tenga una sola fuente de verdad**: prueba que no hay divergencia de la clase que se puede decidir sin interpretar.

**Las `CLAVES_DE_LA_NOTA` no son una exención.** Que dos notas tengan `version: 1.0.0` y `version: 2.0.0` no es que el dato diverja: es que son dos notas distintas. Sin esa lista la medida marca el frontmatter entero de cualquier vault y nace inservible.

**Lo que encontró en el contraste de la regla 7** —y no era reproducible en `vault-sandbox/`, que lo genera este repo—: dos conflictos reales en `/ans`, ambos en `09_Infrastructure/servers/`. `host_ip` valía `10.10.10.45` en `proxmox-01.md` y `10.10.10.50` en `proxmox-new.md`; `pve_version`, `9.1.1` en la primera y `8.4.16` en la segunda. Es exactamente el daño que la norma describe: un agente que lea la nota equivocada se conecta al host que no es. `/vcloud`, el vault de control, salió en cero.

Excluye instantáneas, documentación del estándar y bloques de código preguntando a sus dueños canónicos (AP-57) — un `ip: 10.9.9.9` dentro de un fence es un ejemplo, no una afirmación, y contarlo habría sido cometer AP-57 en la tool escrita para cumplirlo.

### `vault_infografia.py`

Infografía HTML del estado del vault en una sola página: indicadores (notas, tocadas en 30 días, calidad de datos, enlaces rotos, huérfanas, bugs abiertos, banderas abiertas), notas por sección, tipos, estados, proyectos, las notas más enlazadas, sensibilidad CIA, etiquetas y actividad por mes. Escribe `02_Observability/infografia.html` (o `infografia-<proyecto>.html` con `--project`).

```bash
python vault_infografia.py
python vault_infografia.py --project mi-api
python vault_infografia.py --max-sensitivity public   # nombra solo títulos públicos
python vault_infografia.py --json                     # solo los datos, sin escribir
```

**Autónoma por promesa de producto.** El HTML lleva el CSS dentro y no carga nada de la red ni ejecuta JavaScript: se abre con doble clic y se puede adjuntar o versionar como cualquier otro fichero del vault. Sigue el tema claro u oscuro del sistema.

**Solo lee lo que el vault ya publica.** Las notas (frontmatter), `99_Index/graph.json`, `00_System/quality-index.json` y `00_System/.flags.jsonl`. No ejecuta otras tools: una fuente ausente se nombra en la página y en `nextActions` (`vault_graph`, `vault_quality_check`), no se recalcula a escondidas ni se inventa.

**CIA.** Una nota por encima de `--max-sensitivity` (default `internal`) cuenta en los agregados, pero su título no sale en la página: aparece como «(nota reservada)». Todo texto que viene de una nota se escapa antes de dibujarse.

**Idempotente (C3).** Si lo único que cambia es el sello de generación, el fichero no se reescribe (`written: false`).

---

## Grupo 7 — Runbooks

### `vault_runbook_save.py`
Documenta un runbook operacional en `08_Runbooks/`.

```bash
python vault_runbook_save.py --project mi-api --title "Deploy a Producción" --category deploy \
  --trigger "Release etiquetada en main" \
  --steps '[{"step":"Construir la imagen","command":"docker build -t mi-api ."},{"step":"Desplegar","command":"kubectl apply -f k8s/"}]' \
  --estimated_time "15 min"
```

`--steps` es un array JSON de objetos con `step` y, opcionales, `command` y `note`.
Hasta v41.3 este ejemplo usaba `--content`, que la tool no acepta (`allow_abbrev=False`): fallaba con `INVALID_ARGS`, y `vault_doc_sync` no lo veía porque el comando estaba partido con `\`.

| `--category` | Carpeta |
|---|---|
| `deploy` | `08_Runbooks/deploy/` |
| `debug` | `08_Runbooks/debug/` |
| `setup` | `08_Runbooks/setup/` |
| `rollback` | `08_Runbooks/rollback/` |
| `maintenance` | `08_Runbooks/maintenance/` |
| `pipeline` | `08_Runbooks/pipeline/` |
| `incident` | `08_Runbooks/incident/` |

**`--bia` (ISO 22301:2019 §8.2.2, opcional).** El runbook que recupera una función
crítica lleva su análisis de impacto: un objeto JSON con `critical_function`
(obligatoria), `impact`, `rto`, `rpo` y `mtpd`, con duraciones `<n><min|m|h|d|w>`.
El RTO no puede superar el MTPD. Se escribe como `bia_*` + `iso_bcm` en el
frontmatter y una tabla en el cuerpo; sin `--bia`, la nota sale igual que antes.
Un BIA inválido sale `INVALID_VALUE` y no escribe nada. Aprobar el plan de
continuidad sigue siendo de la organización.

```bash
python vault_runbook_save.py --project mi-api --title "Restaurar checkout" --category incident \
  --trigger "Checkout caído" --steps '[{"step":"Restaurar la base"}]' \
  --bia '{"critical_function":"checkout","impact":"ventas perdidas","rto":"4h","rpo":"15min","mtpd":"1d"}'
```

---

### `vault_runbook_log.py`
Registra la ejecución de un runbook (quién lo ejecutó, cuándo, resultado).

```bash
python vault_runbook_log.py --path "08_Runbooks/deploy/mi-api-deploy.md" \
  --outcome success --notes "Deploy v1.4.2 sin incidentes"
```

---

## Grupo 8 — Infraestructura

### `vault_infra_save.py`
Documenta un componente de infraestructura en `09_Infrastructure/`.

```bash
python vault_infra_save.py --project mi-api --name "server-01" --type server \
  --description "Servidor principal" --config '{"ip":"192.168.1.10","os":"Debian 12"}' \
  --location homelab
python vault_infra_save.py --project mi-api --name "postgres" --type database \
  --description "Base de datos principal" --config '{"ip":"192.168.1.30","port":5432}' \
  --connections '[{"to":"server-01","protocol":"TCP","port":5432}]'
```

La IP, el puerto y el resto de datos del componente van en `--config` (objeto JSON); el
entorno no es un flag de esta tool —lo documenta `vault_env_save`—.
Hasta v41.3 este ejemplo usaba `--ip`, `--port` y `--environment`, que la tool no acepta (`allow_abbrev=False`): fallaba con `INVALID_ARGS`, y `vault_doc_sync` no lo veía porque el comando estaba partido con `\`.

| `--type` | Carpeta |
|---|---|
| `server` | `09_Infrastructure/servers/` |
| `service` | `09_Infrastructure/services/` |
| `database` | `09_Infrastructure/databases/` |
| `network` | `09_Infrastructure/network/` |
| `container` | `09_Infrastructure/containers/` |
| `pipeline` | `09_Infrastructure/pipelines/` |
| `secret` | `09_Infrastructure/secrets/` |

---

### `vault_infra_map.py`
Genera el mapa de infraestructura Mermaid en `09_Infrastructure/infra-map.md` desde `.infra-index.json`.

```bash
python vault_infra_map.py --project mi-api
```

---

### `vault_env_save.py`
Documenta variables de entorno por ambiente en `01_Projects/{project}/envs.md`. Nunca guarda valores reales.

```bash
python vault_env_save.py --project mi-api --environment production \
  --vars '[{"name":"DATABASE_URL","description":"Conexión a PostgreSQL","required":true,"sensitive":true,"provider":"k8s-secret"}]'
```

Hasta v41.3 este ejemplo usaba `--variables` en vez de `--vars`, que la tool no acepta (`allow_abbrev=False`): fallaba con `INVALID_ARGS`, y `vault_doc_sync` no lo veía porque el comando estaba partido con `\`.

---

### `vault_env_matrix.py`
Documenta la matriz de entornos de un proyecto (ISO 20000-1 / ISO 12207): qué servicios, feature flags, variables y procedimientos de deploy/rollback aplican en cada entorno. Genera `09_Infrastructure/{project}/matrix.md`.

Entornos: `dev`, `staging`, `prod`, `dr`, `perf`.

```bash
python vault_env_matrix.py --project my-api --env prod \
  --services '["api","postgres","redis"]' \
  --features '{"payments":true,"beta_ui":false}' \
  --env_vars '["DATABASE_URL","STRIPE_SECRET_KEY","JWT_SECRET"]' \
  --runtime "Node.js 20 LTS" --region "us-east-1"
```

`--env_vars` documenta **nombres**, nunca valores: un valor real ahí lo trata el escáner de secretos como incidente.

---

## Grupo 9 — Migración

### `vault_migrate_docs.py`
Migra documentación externa al vault en 3 fases: staging → clasificación → distribución.

```bash
# Dry-run — ver plan sin ejecutar
python vault_migrate_docs.py --source_path "../docs" --project mi-api --dry_run true

# Ejecutar migración
python vault_migrate_docs.py --source_path "../docs" --project mi-api --dry_run false
```

**Qué garantiza (v41.26).** El proyecto de origen se **lee**: ni un byte cambia
(la migración nunca escribe fuera del vault). Las copias quedan **todas dentro
de `10_Migrated/`** (`direct/`, `indirect/`, `excluded/`); la sección que
detecta el clasificador es una **sugerencia** del informe, y decidir dónde vive
cada documento es de quien migra. Y **no se pisa lo que ya existe**: si la copia
está, se deja como estaba, su versión anterior queda en `.history/` y el
conflicto se declara en el informe (`## Conflictos (NO se sobrescribió nada)`).
Las rutas que la migración escribe en el vault (enlaces del informe y de los
stubs) son POSIX en cualquier sistema, y el origen de cada documento
(`migratedFrom`, `**Origen:**`) se guarda como `<carpeta de origen>/<ruta
dentro de ella>`, nunca como ruta absoluta de la máquina que migró.

---

### `vault_migrate_rollback.py`
Revierte una migración usando el reporte generado.

```bash
python vault_migrate_rollback.py \
  --report_path "10_Migrated/_report-mi-api-2026-05-09.md" \
  --confirm true
```

El informe solo se borra cuando la reversión es completa: si alguna entrada no aparece (`notFound`) o falla al borrarse (`errors`), el informe se conserva y `reportKeptBecause` dice por qué. Las rutas no se adivinan.

---

## Grupo 10 — Línea de Tiempo

### `vault_timeline.py`
Genera una vista cronológica de eventos del proyecto en `04_Sessions/`.

```bash
python vault_timeline.py --project mi-api
python vault_timeline.py --project mi-api --from "2026-05-01" --to "2026-05-09"
```

---

## Grupo 11 — Vista del Proyecto

### `vault_project_status.py`
Actualiza el estado actual del proyecto en `01_Projects/{project}/status.md`.

```bash
python vault_project_status.py --project mi-api --status en_produccion \
  --summary "Deploy v1.4 completado; pendiente review de seguridad"
```

`--status` acepta `en_desarrollo`, `en_revision`, `bloqueado`, `completado`, `archivado` y
`en_produccion`; `--files` lista los ficheros modificados.
Hasta v41.3 este ejemplo usaba `--blockers` y `--status active`, que la tool no acepta (`allow_abbrev=False`): fallaba con `INVALID_ARGS`, y `vault_doc_sync` no lo veía porque el comando estaba partido con `\`.

---

### `vault_project_overview.py`
Genera o actualiza `01_Projects/{project}/overview.md` con stack, dependencias y decisiones.

```bash
python vault_project_overview.py --project mi-api \
  --description "API REST de pagos" --runtime "Python 3.12" \
  --extra_sections '{"Stack":"FastAPI, PostgreSQL"}'
```

Hasta v41.3 este ejemplo usaba `--stack`, que la tool no acepta (`allow_abbrev=False`): fallaba con `INVALID_ARGS`, y `vault_doc_sync` no lo veía porque el comando estaba partido con `\`.

---

### `vault_project.py`
Registro de proyectos (AP-63). El nombre de un proyecto es identidad: resuelve a **un** slug o la tool falla con `PROJECT_NOT_FOUND` (con `sugerencias`) o `PROJECT_AMBIGUOUS` (con `candidatos`). La carpeta `01_Projects/<slug>/` registra el slug; la ficha opcional `01_Projects/<slug>/project.md` aporta `title`, `aliases` y `status`. No es `index.md`: ese nombre está reservado y lo regenera `vault_section_index`.

La ruta local del repositorio **no va en ninguna nota**: es de cada máquina y vive en `00_System/.local/project-paths.json`, que lleva su propio `.gitignore`. Lo portable sí va a la ficha, bajo `repo:` —`remote`, `default_branch`, `synced_commit`, `synced_at`—: `--link` anota remoto y rama, `vault_drift_detect --mode snapshot` y `vault_code_sync` (con trazabilidad limpia) anotan el commit, y `--sync-status` cuenta los commits que el repo lleva por delante del vault (P4). **Proyecto por sesión (P5):** con `VAULT_PROJECT=<slug|alias>` y `VAULT_PROJECT_LOCK=1`, la fábrica `proyecto_registrado` —por la que pasa el `--project` de toda tool— rechaza con `PROJECT_LOCKED` cualquier otro proyecto antes de que la tool escriba; el candado sin `VAULT_PROJECT` rechaza todos. Las tools que reciben ruta y no `--project` —`vault_write`, `vault_append`, `vault_move` (origen y destino; `--impact` solo lee) y `vault_delete`— aplican el mismo candado al segundo segmento de la ruta (`<carpeta>/<slug>/…`). `vault mcp-path --project` emite esa configuración con el slug ya resuelto. `00_System/project-registry.json` es un derivado que regenera `--rebuild`. `--audit` es de solo lectura: lista las notas cuyo `project:` no resuelve (fantasmas) y las claves no canónicas (`proyecto:`, `PROJECT:`), sin contar la copia del manifiesto. `--heal` (P6) repara lo mecánico de ese audit —clave no canónica y valor que resuelve por alias o variante— al slug del registro; es dry-run salvo `--apply`, que deja la versión anterior en `.history/` (la lista `vault_undo --list`). Los fantasmas y los conflictos se listan y no se tocan. `--audit` lista además en `projects_without_card` los proyectos registrados por su carpeta que ya no tienen ficha: se restaura con `--add` o se da de baja con `--remove`.

**Deshacer.** `--unlink <slug>` quita de esta máquina la ruta del repo (y la del vault declarada) que puso `--link`; con `--path` solo desenlaza si es la ruta enlazada (`INVALID_PATH` si no). La ficha conserva `repo:`, que es portable. `--remove <slug>` da de baja el proyecto: borra su carpeta de `01_Projects/` —solo sus `index.md` derivados—, sus rutas locales y su fila de `project-registry.json`. **Nunca borra notas**: se niega con `INVALID_INPUT` y la lista `owned_notes` mientras quede alguna del proyecto, la ficha incluida (se borra con `vault_delete`, que deja su fila SP-01 y la copia en `.history/`) o cualquier nota cuyo `project:` le pertenezca.

```bash
python vault_project.py --add ans --title "ANS" --alias ans-api
python vault_project.py --resolve "ANS API"          # → ans, project_resolved_from: alias
python vault_project.py --link ans --path ../ans     # → 00_System/.local/ + repo: en la ficha
python vault_project.py --unlink ans                 # → unlinked: true; la ficha conserva repo:
python vault_project.py --remove ans                 # → INVALID_INPUT + owned_notes mientras le queden notas
python vault_project.py --sync-status ans            # → in_sync | behind (pending_commits) | never_synced
vault mcp-path --root <vault> --project ans           # → env con VAULT_PROJECT=ans + VAULT_PROJECT_LOCK=1
python vault_project.py --audit
python vault_project.py --heal                     # dry-run: qué canonizaría
python vault_project.py --heal --apply             # escribe, con copia en .history/
python vault_project.py --rebuild
```

---

## Grupo 12 — Código

### `vault_code_module.py`
Documenta un archivo de código en `11_Code/{project}/` (IEEE 1016 compliant). Genera classDiagram Mermaid automáticamente si se pasan `--classes`. Guard AP-17: consulta `.code-index.json` antes de crear; si `file_path` ya tiene entrada canónica, actualiza esa nota en lugar de crear un duplicado con slug diferente.

```bash
# Básico
python vault_code_module.py --project mi-api --file_path "src/server.py" \
  --description "Entry point del servidor" --language python

# Con exports (acepta JSON array o lista comma-separated)
python vault_code_module.py --project mi-api --file_path "src/auth.py" \
  --description "Auth service" --exports "login,logout,verify_token"

# Con métodos (IEEE 1016 Operations viewpoint)
python vault_code_module.py --project mi-api --file_path "src/auth.py" \
  --description "Auth service" --iso_type service \
  --methods '[{"name":"login","signature":"(str,str)->bool","description":"Autentica usuario"}]'

# Con clases (auto-genera classDiagram Mermaid)
python vault_code_module.py --project mi-api --file_path "src/models.py" \
  --description "Modelos de datos" \
  --classes '[{"name":"User","description":"Entidad usuario","extends":"BaseModel"}]'

# Escanear directorio completo
python vault_code_module.py --project mi-api --scan-path "src/"
```

| Parámetro | Descripción |
|---|---|
| `--project` | Slug del proyecto (requerido) |
| `--file_path` | Ruta real del archivo fuente (identificador canónico) |
| `--description` | Propósito del archivo (1-3 líneas) |
| `--language` | Lenguaje de programación |
| `--iso_type` | `module \| component \| service \| library \| script` |
| `--exports` | JSON array o lista comma-separada de símbolos exportados |
| `--imports` | JSON array de módulos importados |
| `--methods` | JSON array IEEE 1016: `[{name, signature, description, params, returns, raises}]` |
| `--classes` | JSON array IEEE 1016: `[{name, description, extends, properties, methods}]` |
| `--constants` | JSON array: `[{name, value, type, description}]` |
| `--exceptions` | JSON array: `[{name, raised_when}]` |
| `--quality` | JSON array ISO 25010: `[{attribute, rating(1-5), notes}]` |
| `--scan-path` | Directorio a escanear recursivamente |

---

### `vault_code_relation.py`
Registra una relación entre archivos de código y regenera `code-map.md`.

```bash
python vault_code_relation.py --project mi-api \
  --from_file "src/server.py" --to_file "src/core/models.py" \
  --relation_type imports --cardinality "1:1"
```

| `--relation_type` | |
|---|---|
| `imports`, `calls`, `uses`, `extends`, `implements`, `re-exports`, `depends_on` | |

**El mapa es una nota del vault, y cumple su contrato (P2, 2026-12-08).** Antes
`vault_code_relation` escribía `code-map.md` con cuatro campos (`title`,
`project`, `type`, `updatedAt`) y el audit lo contaba con seis bloqueos
(`missing_id`, `missing_created`, `missing_status`, `missing_agent`,
`missing_cia`, `missing_tags`): la tool escribía una nota y esa nota era
deudora. Ahora el bloque base lo pone su dueño en el núcleo (AP-57) y
regenerar el mapa lo edita, no crea otra nota: su `id` y su `createdAt` se
conservan y sus `tags` no se pierden.

---

### `vault_code_map.py`
Regenera `11_Code/{project}/code-map.md` desde `.code-index.json`.

```bash
python vault_code_map.py --project mi-api
```

---

### `vault_code_query.py`
Consulta el índice de código con filtros: por módulo, símbolo, lenguaje, relaciones. Retorna JSON sin leer los .md directamente.

```bash
python vault_code_query.py --project mi-api --method "login"
python vault_code_query.py --project mi-api --class "AuthService"
python vault_code_query.py --project mi-api --file "src/auth.py"
python vault_code_query.py --project mi-api --deps "src/server.py"
```

---

### `vault_code_sync.py`
Audita la trazabilidad bidireccional código ↔ vault: que cada nota con `source_file` apunte a un archivo que existe, y que ese archivo lleve su tag `@vault:`. Actualiza `11_Code/{project}/index.json`.

Estados por nota: `complete`, `missing_tag`, `missing_file`, `no_source_ref`, `orphan_vault`.

```bash
python vault_code_sync.py --project my-api
python vault_code_sync.py --project my-api --report      # salida legible
python vault_code_sync.py --scan-dir src/                # refs huérfanas en el código
python vault_code_sync.py --project my-api --fix --dry-run
python vault_code_sync.py --project my-api --fix         # inyecta @vault: donde falta
python vault_code_sync.py --project my-api --rdd         # incluye matriz RDD (REQ <-> métodos <-> tests)
```

---

### `vault_code_review.py`
Revisión determinista de PR, diff git o archivos fuente guiada por las notas vivas del vault.

Resuelve etiquetas `@vault:` a nivel de archivo y de símbolo/método (incluidos códigos cortos como `REQ-042`, `QA-003`, `FLOW-007` y anclas `#sección`), trae al revisor humano o IA las reglas de negocio vigentes sin saturar el código, cruza símbolos tocados contra `PAT-10` y la matriz RDD (`14_Requirements/` ↔ métodos ↔ `15_Tests/`), audita seguridad e higiene (`AP-51`) acotadas a líneas reales del diff, calcula impacto en el vault y genera opcionalmente un visor web HTML autocontenido con etiquetas `@vault:` clicables (`19_Audits/previews/`) o acta en `19_Audits/code-review/`.

```bash
python vault_code_review.py --project my-api
python vault_code_review.py --path . --base main --head HEAD --report
python vault_code_review.py --path . --staged --run-linters --strict
python vault_code_review.py --path . --files src/fiscal.py --html-preview
```

---

### `vault_code_tag.py`
Aplica etiquetas al **código fuente**, no a las notas: `@vault:` para apuntar desde un archivo, **namespace**, **clase** o **método** (`--symbol`) a la nota o ID corto que lo documenta (`REQ-042#redondeo`), y `@norm` para vincular con una norma del estándar o etiqueta propia. Es el extremo del lado del código de la trazabilidad que `vault_code_sync` y `vault_code_review` auditan; con `--resolve` y `--html-preview` devuelve las reglas vivas del vault y un visor web HTML clicable offline.

```bash
python vault_code_tag.py --define cr-0989 --name "Cola de prioridad" --description "FIFO con pesos"
python vault_code_tag.py --apply cr-0989 --file "src/services/colas.cs"
python vault_code_tag.py --apply AP-22 --file "scripts/vault_write.py"
python vault_code_tag.py --link-vault "11_Code/my-api/colas" --file "src/services/colas.cs"
python vault_code_tag.py --link-vault "REQ-042#redondeo" --file "src/Facturacion.cs" --symbol "Facturacion.Impuestos"
python vault_code_tag.py --link-vault "REQ-042#redondeo" --file "src/Facturacion.cs" --symbol "CalcularIva"
python vault_code_tag.py --resolve --file "src/Facturacion.cs" --html-preview
python vault_code_tag.py --scan --file "src/services/colas.cs"
python vault_code_tag.py --list --prefix cr
```

---

## Grupo 13 — Backups

### `vault_backup.py`
Crea un snapshot completo del vault en `vault-backups/`.

```bash
python vault_backup.py
python vault_backup.py --label "pre-migration"
python vault_backup.py --label "antes-de-refactor-auth"
python vault_backup.py --verify vault-2026-08-06-101500-pre-migration
python vault_backup.py --keep 5            # ensayo: qué backups se borrarían
python vault_backup.py --keep 5 --apply    # borra los más antiguos y conserva 5
```

- **Rotación (G4, 2026-11-30).** `--keep N` conserva los N backups más recientes del registro y sin `--apply` solo lista los que borraría (`would_remove`). Un directorio que no está en el registro no se toca. `--apply` sin `--keep` es error de uso; `--keep` con `--verify` o `--label` da `CONFLICTING_ARGS`.
- **`--quiet` (H3, 2026-11-30).** Lo acepta cualquier tool, porque lo procesa `wrap_main` (`scripts/vault_errors.py`): con salida 0 no imprime nada; un fallo se imprime siempre (AP-37). No cambia el catálogo MCP.

Dos campos nuevos en v40.0, **aditivos**: ninguno de los anteriores cambia de nombre ni de significado.

- **`files_copied`** — el indicador de trabajo real (AP-37). `created`/`updated`/`written` salen de `vault_io.write_report()`, que solo ve lo que pasa por `atomic_write_text`; el snapshot se copia con `shutil`, así que un backup de 196 ficheros reportaba `written: 1`. Los viejos siguen significando lo mismo —cuántos ficheros escribió el kernel—; éste dice cuántos se copiaron.
- **`merkle_algo`** — la versión de la regla del hash, sellada en el manifiesto. `algo 2` excluye `00_System/.tool-trace.json` y `.voice-counter`, que cualquier ejecución reescribe y que hacían que dos copias de un vault intacto dieran raíz distinta: la medida arrastraba la huella de quien mide (AP-44). `--verify` usa **el algoritmo que diga el manifiesto**, no el vigente; un manifiesto sin sello es `algo 1` por definición, así que los backups anteriores se siguen comprobando con su regla y siguen dando íntegros.

---

### `vault_backup_list.py`
Lista todos los backups registrados en `.backup-registry.json`.

```bash
python vault_backup_list.py
```

---

### `vault_restore.py`
Restaura el vault desde un backup específico.

```bash
python vault_restore.py --backup_name "vault-2026-05-09-143022-pre-migration" --confirm true
```

**No trunca (v41.26).** Antes de sustituir el contenido, el estado actual se
copia en un snapshot `…-antes-de-restaurar`, y el envelope lo publica
(`safety_snapshot`): lo que había hecho desde el backup se puede recuperar.
Sin `--confirm true` se niega (`CONFIRMACION_REQUERIDA`).

Desde v40.0 el fichero es un **adaptador de transporte**: qué se borra, qué nunca se borra
(`vault-backups/`, `vault-sandbox/`) y de dónde se lee el snapshot viven en
`vault/durabilidad/restauracion.py`, con la raíz inyectada en vez de derivada al importar
(AP-49). El argv y el envelope no cambian; `files_restored` es el indicador de trabajo
(AP-37), junto al `noteCount` que ya declaraba. La ubicación legacy de backups —hermana del
repo, anterior a v38.1— se sigue consultando **solo para leer**, y se resuelve en el
adaptador porque es un detalle de despliegue, no una regla del dominio: por eso el error de
«no encontrado» enumera las dos rutas buscadas.

---

Las dos tools siguientes son las únicas **JS-native** del catálogo (sin entry point Python): viven en el servidor MCP y se invocan solo desde ahí. Están pensadas para mover un vault entre máquinas cuando no hay disco compartido ni remoto git. No sustituyen a `vault_backup`: no llevan manifiesto Merkle ni versionado incremental.

### `vault_backup_base64`
Serializa el vault entero a un `.b64zip.json` transportable por un canal de solo texto.

---

### `vault_restore_base64`
Restaura un `.b64zip.json` en un directorio nuevo. Nunca escribe sobre un vault existente.

---

## Grupo 14 — Seguridad

### `vault_security_scan.py`
Escanea archivos de código con las reglas de `vault_security_rules` (OWASP/CWE; cuántas y en qué categorías lo imprime `--help`, no esta línea). Guarda hallazgos en `02_Observability/vulnerabilities/`.

`filesScanned` cuenta los ficheros escaneados y `filesWithFindings` los que tuvieron hallazgos. Solo se escanean extensiones de código (`SCAN_EXTS`), no notas `.md`: una ruta sin ninguna devuelve `riskLevel: "SIN_DATOS"` en vez de afirmar un riesgo que nadie midió.

Un `--path` relativo se busca primero bajo la raíz del vault y, si allí no existe, desde el directorio donde se ejecuta: `--path "src/"` desde el repo escanea su código.

```bash
python vault_security_scan.py --path "src/" --project mi-api
python vault_security_scan.py --path "src/" --project mi-api --categories "secrets,injection"
python vault_security_scan.py --path "src/" --project mi-api --save_findings false
```

| `--categories` | Descripción |
|---|---|
| `secrets` | API keys, tokens, passwords hardcodeados |
| `injection` | SQL injection, command injection |
| `xss` | Cross-site scripting |
| `auth` | Problemas de autenticación |
| `crypto` | Algoritmos débiles |
| `all` (default) | Todas las categorías |

---

## Grupo 15 — Índices

### `vault_section_index.py`
Genera `{folder}/index.md` con lista de notas de una sección. Se llama automáticamente desde `vault_write`. Genera links como `[[nombre-nota]]` (sin path — AP-21 safe).

```bash
python vault_section_index.py --folder "01_Projects"
python vault_section_index.py --folder "02_Observability" --no-subdirs
```

---

### `vault_master_index.py`
Genera `99_Index/index.md` con tabla resumen de todas las secciones del vault.

```bash
python vault_master_index.py
```

---

### `vault_reindex.py`

`--check-indices` es una comprobación de solo lectura, separada del gate estricto
y obligatoria para el cierre de esta corrección; no añade una puerta al gate.
Detecta rutas rotas, índices ilegibles, identidades inválidas y requisitos omitidos.
La ausencia de `.requirements-index.json` solo falla cuando existen requisitos.
Recorre y lee las notas de requisitos en cada ejecución: el costo depende del
volumen y del almacenamiento. No reconstruye índices, no escribe trazas ni avanza
el contador de voz. Este resultado no certifica el grafo ni la frescura del índice
de búsqueda, que tienen verificaciones independientes.
Reconstruye `search-index.json` desde cero. Herramienta de recuperación para índices vacíos o corruptos.

```bash
python vault_reindex.py
python vault_reindex.py --dry-run             # ver qué se indexaría sin escribir
python vault_reindex.py --graph               # también reconstruye graph.json
python vault_reindex.py --check               # solo verifica estado del índice
python vault_reindex.py --check-indices       # verifica índices de dominio y requisitos
```

> Usar `--check` al inicio de cada sesión para verificar que el índice está operativo.

Desde v40.0 las cuatro tools de este grupo son **adaptadores de transporte** del
contexto Índices (`vault/indices/`): argv y envelope intactos, pero la resolución
de rutas y el criterio de «qué es una nota indexable» viven en el dominio y
reciben la raíz en vez de derivarla al importar (AP-49). Ocho constantes
congeladas desaparecieron con la migración.

Dos consecuencias que se notan:

- **`--check` y la reconstrucción comparten enumerador** (`vault/indices/enumeracion.py`).
  No es una limpieza estética: si el check midiera con criterio propio, reportaría
  un desfase que el reindexado no cierra nunca y la puerta quedaría roja para
  siempre (AP-44).
- **Un vault colgado de un directorio con punto ya se indexa.** El filtro de
  tramos ocultos miraba la ruta *absoluta*, así que un vault en `~/.claude/`
  se reconstruía entero como vacío, sin error. Ahora el criterio es relativo al
  vault: se mide el vault, no la máquina que lo aloja.

---

## Grupo 16 — Bibliografía

### `vault_bibliography_save.py`
Registra fuentes externas consultadas por el agente en `12_Bibliography/`.

```bash
python vault_bibliography_save.py \
  --title "Dining Philosophers Problem" \
  --url "https://en.wikipedia.org/wiki/Dining_philosophers_problem" \
  --summary "Problema clásico de concurrencia." \
  --source_type web --agent claude --tags "concurrency,deadlock"
```

| `--source_type` | Carpeta |
|---|---|
| `web` | `12_Bibliography/web/` |
| `paper` | `12_Bibliography/papers/` |
| `docs` | `12_Bibliography/docs/` |
| `api` | `12_Bibliography/apis/` |
| `book` | `12_Bibliography/books/` |

---

## Grupo 17 — Drift Detection

### `vault_drift_detect.py`
Detecta qué archivos del proyecto fueron modificados en la sesión y cuáles no tienen documentación en el vault. Soporta repos git y directorios sin git.

```bash
# Inicio de sesión — guardar baseline
python vault_drift_detect.py --path "." --project mi-api --mode snapshot

# Ver cambios sin análisis de vault
python vault_drift_detect.py --path "." --project mi-api --mode status

# Fin de sesión — reporte completo con cobertura
python vault_drift_detect.py --path "." --project mi-api --mode report

# Con el repo enlazado (vault_project --link), --path sobra
python vault_drift_detect.py --project mi-api --mode snapshot
```

Sobre git, el snapshot anota `repo.synced_commit` en la ficha del proyecto: es el punto hasta el que el vault documenta el código, el que lee `vault_project --sync-status`. Sin `--path` y sin repo enlazado sale `MISSING_REQUIRED_ARG` con la pista del `--link`.

| Modo | Cuándo usar |
|---|---|
| `snapshot` | Primer comando al iniciar sesión |
| `status` | Ver cambios en cualquier momento |
| `report` | Último comando antes de cerrar sesión |
| `vigencia` | Notas que no acompañaron al cambio de su código (AP-08), solo lectura y solo git |
| `antiguedad` | Notas del proyecto cuya revisión venció (`revisado_en` + cadencia), solo lectura; no exige `--path` |

`--mode vigencia` (v41.3) compara el `updatedAt` de cada nota del proyecto con el último commit que tocó los ficheros que la nota declara en `files:`, y lista en `desfasadas` las que quedaron por detrás. Una revisión que confirmó la nota sin cambiar el texto se anota en `revisado_en:` (contrato v41) y cuenta como acompañar al cambio. La relación nota → código la declara la nota; no se adivina por el nombre. `sin_files` cuenta las notas que no declaran su código y `sin_historia` las que declaran ficheros que git no conoce. `codigo_inexistente` (AP-01) nombra las que declaran un fichero que no está en el disco del repo; si no resuelve ninguno, la `pista` sugiere revisar `--path`. Las notas con `superseded_by:` o en estado `deprecated`, `obsolete`, `archived`, `stub` o `template` no se juzgan. Sin git sale `GIT_UNAVAILABLE`.

```bash
python vault_drift_detect.py --project mi-api --mode vigencia
```

`--mode antiguedad` (Torti Code, fase 4) lista en `vencidas` las notas cuyo `revisado_en` más su cadencia ya pasó: la que la nota declara en `cadencia_dias`, o `--cadencia-dias` (por defecto `CADENCIA_DE_NOTA_POR_DEFECTO`). La aritmética es la de las normas, `vault_norms_catalog.estado_de_revision`: un solo dueño. Una nota sin `revisado_en` no se juzga y se cuenta en `sin_fecha`; una fecha ilegible o futura sale en `ilegibles`. Con `--project`, solo las notas de ese proyecto. Vencer no es fallar: es la lista de trabajo de la revisión, y el envelope lo dice con `norm: AP-76`.

```bash
python vault_drift_detect.py --project "mi-proyecto" --mode antiguedad --cadencia-dias 90
```

`--mode conservacion` (ISO 15489, AP-77) lista en `pendientes` los registros cuyo plazo de conservación venció sin disposición. El calendario es `vault_registry.conservacion_de`: por clase de documento de la sección (`CONSERVACION_POR_CLASE`, con excepciones en `CONSERVACION_POR_SECCION`), un plazo en días o `permanente` y una disposición entre `conservar`, `revisar` y `archivar`. La edad corre desde la última actividad —la más reciente de `revisado_en`, `updatedAt` y `createdAt`— con la misma aritmética (`estado_de_revision`). Un registro `permanente` cuenta en `conservados`; uno en `status: archived`, en `dispuestos`; sin fecha, en `sin_fecha`; en una sección sin clase, en `sin_calendario`. Es una lista de trabajo: `ok` no cae y la tool nunca borra ni mueve un registro; revisar es poner `revisado_en`, archivar es pasar el `status` a `archived`, y lo decide una persona.

```bash
python vault_drift_detect.py --project "mi-proyecto" --mode conservacion
```

---

## Grupo 18 — Flujos

### `vault_flow_save.py`
Documenta flujos de trabajo, pipelines y ciclos de vida en `13_Flows/`.

```bash
python vault_flow_save.py --project mi-api --name "Flujo de Pago" \
  --type workflow --steps "Validar tarjeta" "Cobrar" "Confirmar"
python vault_flow_save.py --project mi-api --name "CI/CD Pipeline" \
  --type pipeline --steps "Build" "Test" "Deploy"
```

| `--flow_type` | Carpeta |
|---|---|
| `workflow` | `13_Flows/workflows/` |
| `pipeline` | `13_Flows/pipelines/` |
| `lifecycle` | `13_Flows/lifecycles/` |
| `dataflow` | `13_Flows/dataflows/` |

---

## Grupo 19 — Requerimientos

### `vault_requirement_save.py`
Documenta requerimientos funcionales y no funcionales en `14_Requirements/` (ISO 29148).

Las transiciones nuevas conservan identidad `{project}/REQ-NNN`, ID de evento,
estado anterior/nuevo, fecha, agente y motivo en el changelog existente. El
`events[]` del índice es una proyección de ese registro, no otra autoridad.
Si la nota se escribió pero el historial falló, el resultado declara trabajo
parcial y conserva una identidad de reintento: repetir la misma solicitud no
duplica el evento. No se permite avanzar a otro estado mientras esté pendiente.

La API `vault_requirement_save.reconstruir_indice_requisitos()` reconstruye la
proyección con el historial completo, no con los últimos 20 eventos. Un guardado
con índice ausente intenta esa recuperación antes de reservar otro identificador.
Las filas antiguas sin identidad estructurada se informan como historial
incompleto; no se interpretan motivos en texto libre ni se inventan transiciones.
Esta recuperación explícita escribe el índice; `--list` y `--check-indices` no
la ejecutan. El comando `vault_reindex --graph` tampoco la sustituye.

```bash
python vault_requirement_save.py --project mi-api --title "REQ-001 Auth" \
  --type functional --priority must-have \
  --description "El sistema debe autenticar usuarios via JWT con expiración de 24h." \
  --acceptance_criteria '["Un token caducado devuelve 401"]'

python vault_requirement_save.py --project mi-api --title "REQ-NF-001 Latencia" \
  --type non-functional --priority should-have \
  --description "El endpoint /api/payments debe responder en < 200ms en P99."
```

| `--type` | Descripción |
|---|---|
| `functional` | Comportamiento del sistema |
| `non-functional` | Calidad, rendimiento, seguridad |
| `constraint` | Restricciones técnicas o de negocio |
| `assumption` | Supuestos de los que depende el requerimiento |

`--priority` es MoSCoW: `must-have`, `should-have`, `nice-to-have`, `wont-have`.

`--list` (D-05) enumera los requisitos del índice sin escribir nada; `--project <slug>` filtra por proyecto y con `--list` no se exigen los demás argumentos.
Hasta v41.3 este ejemplo usaba `--content`, `--priority high`/`medium` y `--type non_functional`, que la tool no acepta (`allow_abbrev=False`): fallaba con `INVALID_ARGS`, y `vault_doc_sync` no lo veía porque el comando estaba partido con `\`.

`--req-id REQ-NNN` (D-06) actualiza ese requisito aunque cambie el título: la identidad es el id, no el slug del título, y un id inexistente falla en vez de crear. El correlativo es monótono (`counters` en `.requirements-index.json`): podar una entrada no hace que su id se reutilice.

`--quality_characteristics` (ISO/IEC 25010:2023) y `--quality_in_use` (ISO/IEC 25019:2023) son opcionales: lista separada por comas de características (`security`) o `característica.subcaracterística` (`security.confidentiality`), validada contra `vault/kernel/normativa/calidad_iso.py`. Los nombres de 2011 (`usability`, `portability`, `maturity`) y la redacción en español (`usabilidad`, `portabilidad`, `efectividad`) se aceptan y se guardan con el nombre 2023. Un término desconocido falla con `INVALID_VALUE` sin escribir; sin las opciones la nota sale igual que antes. La cobertura por característica la da `vault_quality_check --iso-quality`.

```bash
python vault_requirement_save.py --project mi-api --title "REQ-NF-002 Cifrado en reposo" \
  --type non-functional --priority must-have \
  --description "Los datos personales se cifran en reposo con AES-256." \
  --quality_characteristics security.confidentiality --quality_in_use freedom_from_risk
```

---

## Grupo 20 — Tests

### `vault_test_save.py`
Documenta casos de test en `15_Tests/` (ISO 29119).

**El vocabulario lo resuelve el dueño, como en `vault_write` (P8, 2026-12-08).**
Esta tool escribía el tag `not_run` y `vault_write` escribía `not-run` para lo
mismo: dos vocabularios en el mismo vault. Medido en la curación de `rea`, donde
el conflicto lo tuvo que cancelar `vault_tags --rename` a mano. Ahora
`vault_test_save`, `vault_runbook_save`, `vault_bug_save` y `vault_qa_save`
resuelven sus tags —los que reciben y los que derivan del dominio— con el
mismo dueño de AP-39 antes de escribir.

```bash
python vault_test_save.py --project mi-api --title "TC-001 Login exitoso" \
  --test_type unit --status pass \
  --description "Login con credenciales válidas" \
  --preconditions "Usuario registrado" --expected_result "200 + JWT"

python vault_test_save.py --project mi-api --title "TC-E2E-001 Flujo de pago" \
  --test_type e2e --status not_run --description "Pago completo con tarjeta de prueba" \
  --steps '[{"step":1,"action":"POST /checkout","expected":"201"}]'
```

`--status` sale del vocabulario `test_result`: `not_run`, `pass`, `fail`, `blocked`, `skip`.
Hasta v41.3 este ejemplo usaba `--content` y `--status passed`/`pending`, que la tool no acepta (`allow_abbrev=False`): fallaba con `INVALID_ARGS`, y `vault_doc_sync` no lo veía porque el comando estaba partido con `\`.

| `--test_type` | Carpeta |
|---|---|
| `unit` | `15_Tests/unit/` |
| `integration` | `15_Tests/integration/` |
| `e2e` | `15_Tests/e2e/` |
| `performance` | `15_Tests/performance/` |
| `security` | `15_Tests/security/` |
| `acceptance` | `15_Tests/acceptance/` |

Opcionales (ISO/IEC/IEEE 29119 y SQuaRE), validados contra `vault/kernel/normativa/calidad_iso.py` y escritos solo si se dan:

| Opción | Vocabulario |
|---|---|
| `--test_level` | 29119-1: `component`, `integration`, `system`, `system_integration`, `acceptance` (`unit` → `component`) |
| `--test_kinds` | 29119-1, tipos de prueba: `functional`, `performance`, `security`, `usability`, `reliability`, … (se llama así porque `--test_type` ya es la carpeta) |
| `--techniques` | 29119-4: `equivalence_partitioning`, `boundary_value_analysis`, `decision_table_testing`, `state_transition_testing`, `scenario_testing` (caso de uso), `statement_testing`, `branch_testing`, `error_guessing`, `exploratory_testing`, … |
| `--quality_characteristics` | ISO/IEC 25010:2023, como en `vault_requirement_save` |
| `--quality_in_use` | ISO/IEC 25019:2023, como en `vault_requirement_save` |

Una nota sin `test_level` se lee por su carpeta (`unit` → `component`, `e2e` → `system`, `performance` → tipo `performance`). El recuento por nivel, tipo y técnica lo da `vault_quality_check --iso-quality`.

```bash
python vault_test_save.py --project mi-api --title "TC-002 Limites del importe" \
  --test_type unit --status pass --description "Importes en el borde del rango" \
  --techniques "equivalence_partitioning,boundary_value_analysis" --related_requirement REQ-001
```

### `vault_qa_save.py`
Registra planes de test, métricas, reportes y estrategias QA en `21_QA/` (ISO 9001, ISO 29119, ISO 25010).

```bash
python vault_qa_save.py --project mi-api --title "Q1 2026 Test Plan" \
  --type test-plan --status draft \
  --description "Alcance: API de pagos; criterios de salida en la sección de calidad"

python vault_qa_save.py --project mi-api --title "QA Metrics Q1" \
  --type qa-metrics --status review \
  --description "Cobertura y defectos del primer trimestre" --coverage-target 80
```

`--status`: `draft`, `review`, `approved`, `published`, `archived`.
Hasta v41.3 este ejemplo usaba `--qa_type` en vez de `--type`, `--content` y `--status reviewed`, que la tool no acepta (`allow_abbrev=False`): fallaba con `INVALID_ARGS`, y `vault_doc_sync` no lo veía porque el comando estaba partido con `\`.

| `--type` | Descripción |
|---|---|
| `test-plan` | Plan de pruebas |
| `qa-metrics` | Métricas de calidad |
| `qa-report` | Reporte de calidad |
| `qa-strategy` | Estrategia y política QA |
| `coverage-report` | Reporte de cobertura |

### `vault_quality_dashboard.py`
Genera dashboard de calidad operacional en `02_Observability/qa/` combinando quality-index, tag-registry, qa-index y tests-index.

```bash
python vault_quality_dashboard.py
python vault_quality_dashboard.py --check
```

---

## Grupo 21 — IA Governance

### `vault_ai_decision.py`
Registra decisiones tomadas por agentes IA en `16_AI_Governance/decisions/` (ISO 42001), y a
quién afectan las de impacto alto (ISO 42005, AP-65).

```bash
python vault_ai_decision.py --project mi-api \
  --title "Usar GPT-4 para clasificación de tickets" \
  --decision_type algorithm \
  --description "Seleccionar GPT-4 sobre modelos locales por precisión" \
  --rationale "Benchmark interno: 94% vs 81% accuracy" \
  --impact_level high \
  --affected '["equipo de soporte - revisa la cola con otra prioridad"]'
```

| Parámetro | Descripción |
|---|---|
| `--project` | Proyecto registrado (obligatorio) |
| `--title` | Título de la decisión (obligatorio) |
| `--decision_type` | `architectural \| security \| data-model \| algorithm \| configuration \| process` (obligatorio) |
| `--description` | Qué se decidió (obligatorio) |
| `--rationale` | Por qué se tomó la decisión (obligatorio) |
| `--alternatives` | Array JSON de alternativas consideradas |
| `--risks` | Array JSON de riesgos identificados |
| `--impact_level` | `low \| medium \| high \| critical` (por defecto `medium`) |
| `--affected` | Array JSON de a quién afecta. Sin él, `high` y `critical` quedan con `impact_assessment: pendiente` |
| `--assessment` | Array JSON con la evaluación completa de ISO/IEC 42005, un objeto por afectado: `{"affected", "likelihood", "impact", "mitigation"}`, con probabilidad e impacto enteros 1–5 en las escalas de `vault_risk_save`. Una entrada mal formada se rechaza sin escribir (`INVALID_LIKELIHOOD`, `INVALID_IMPACT`, `INVALID_VALUE`). Escribe la tabla en «Evaluacion de Impacto» y `evaluacion_por_afectado: completa`, o `parcial` si un afectado de `--affected` no tiene entrada (lo nombra `hint`). Sin la opción, la nota no cambia (AP-78) |
| `--reversible` / `--no-reversible` | Si se puede revertir (por defecto sí) |
| `--human_approved` | Flag: una persona la revisó y aprobó; la nota nace `approved` en vez de `draft` |
| `--related_code` | Ficheros relacionados, separados por comas |
| `--tags` | Tags adicionales |

Hasta v41.3 este ejemplo usaba `--decision`, `--agent` y `--risk`, que la tool no acepta
(`allow_abbrev=False`): el ejemplo fallaba con `INVALID_ARGS`.

---

## Grupo 22 — Versionado

### `vault_standard_upgrade.py`
Detecta la versión del estándar aplicada al vault y aplica migraciones pendientes (nuevas carpetas, actualizaciones de identity). Lee/escribe `00_System/standard-version.json`.

```bash
# Ver qué migraciones están pendientes (sin aplicar)
python vault_standard_upgrade.py --check

# Migrar desde v20 hasta v25
python vault_standard_upgrade.py --from v20 --to v25

# Aplicar todas las pendientes
python vault_standard_upgrade.py --to latest

# Migrar los títulos de esqueleto ya escritos al nombre estable con el folder
python vault_standard_upgrade.py --upgrade-notes --dry-run
python vault_standard_upgrade.py --upgrade-notes
```

`--upgrade-notes` retitula solo las notas con `title: "<project> - Esqueleto de <Sección>"` al nombre estable `"<project> - Esqueleto - <Folder>"`, usando el dueño del título (`vault_move.retitle_note`): fila `curated` en el change-log y sin tocar enlaces. Las notas de 0 bytes se listan en `notes_empty` y no se reescriben; con `--dry-run` o `--check` informa sin escribir.

**Migraciones disponibles:** v21, v22, v23, v24, v25

> Ejecutar `--check` al instalar el estándar en un vault existente para detectar brechas.

### `vault_undo.py`
Recupera notas desde `.history/`. Lista versiones disponibles y restaura sin sobreescribir la nota actual (por defecto crea una copia `-restored-`). Con `--force` sobreescribe y escribe change-log (SP-01).

**Dos alcances (v41.26).** Por **nota** (`--list`/`--restore`, el de siempre) y por
**operación** (`--commits`/`--to`, el nuevo): cada operación que escribe deja un
commit en el repo del vault, y `--to <sha>` devuelve el vault a como estaba
antes de ella. El deshacer de vault **no usa verbos destructivos de git**: lee el
commit (`git archive`) y aplica el contenido por el write path, versionando cada
nota antes; lo que sobra se declara, y solo se borra con `--force` (por la vía de
`vault_delete`, con su motivo y su registro).

```bash
# Listar versiones disponibles
python vault_undo.py --list "01_Projects/ans/status.md"

# Restaurar la más reciente como nuevo archivo
python vault_undo.py --restore "01_Projects/ans/status.md"

# Restaurar version específica
python vault_undo.py --restore "01_Projects/ans/status.md" \
  --version "01_Projects__ans__status-2026-07-15T09-00-00.md"

# Sobrecribir la nota actual (SP-01: genera change-log)
python vault_undo.py --restore "01_Projects/ans/status.md" --force

# Las operaciones del vault (una por commit) y volver a una
python vault_undo.py --commits
python vault_undo.py --to 3f2a9c1 --dry-run      # ver el commit y su historia
python vault_undo.py --to 3f2a9c1 --force          # volver: lo que sobra, fuera

# Simular sin escribir
python vault_undo.py --restore "01_Projects/ans/status.md" --dry-run
```

| Parámetro | Descripción |
|---|---|
| `--list` | Listar versiones disponibles para esta nota |
| `--restore` | Restaurar una versión desde `.history/` |
| `--commits` | Listar las operaciones del vault (los commits) |
| `--to` | Volver el vault al estado de un commit |
| `--version` | Filename exacto en `.history/` (default: la más reciente) |
| `--force` | Sobrescribir la nota actual / borrar lo que sobra del commit |
| `--limite` | Cuántas operaciones listar con `--commits` (default: 20) |
| `--dry-run` | Solo reportar lo que haría, sin escribir |
| `--agent` | Nombre del agente para change-log (default: `claude`) |

### `vault_history_compact.py`
Rota el contenido de `.history/`: mantiene las N versiones más recientes por nota y borra las demás. Default N=10 (como documenta v39).

```bash
# Ver qué se borraría (dry-run, default)
python vault_history_compact.py

# Aplicar el pruning
python vault_history_compact.py --apply

# Mantener solo 5 versiones por nota
python vault_history_compact.py --apply --keep 5

# Solo compactar una nota específica
python vault_history_compact.py --apply --note "01_Projects/ans/status.md"
```

| Parámetro | Descripción |
|---|---|
| `--keep` | Número de versiones a mantener por nota (default: 10) |
| `--note` | Solo procesar esta nota específica |
| `--apply` | Aplicar el pruning (sin esto solo dry-run) |

---

## Grupo 23 — Change Log

### `vault_change_log.py`
Registra el ciclo de vida de las notas: creadas, actualizadas, eliminadas, movidas. Escribe en `00_System/change-log.md` y `00_System/.change-log.jsonl`.

**Append-only (bigo-inmutabilidad).** Cada entrada es **una línea** JSON que se anexa
a `00_System/.change-log.jsonl` bajo el mismo `file_lock`, y una fila más en la tabla de
`change-log.md`: anotar cuesta la entrada, no la historia (antes cada anotación leía,
ampliaba y reescribía todo `.change-log.json` y todo el `.md` — O(h) por escritura,
O(h²) en la vida del vault). Un vault anterior conserva su `.change-log.json` (un array
JSON): se **lee**, antes que las líneas, y **no se reescribe nunca**; nada se migra. El
único lector de los dos formatos es `RepositorioGobernanza.leer_bitacora_cambios()` —
`vault_fundamentals`, `vault_quality_check`, `vault_impact --since`, AP-74, SP-01,
`vault_spec_memory` y el replay de requisitos leen por él, y un test estático
(`tests/test_log_append_only.py`) prueba que ningún otro código abre los ficheros.
Los campos de cada entrada no cambian; `log_json` del envelope nombra el fichero
escrito (`00_System/.change-log.jsonl`).

- **Línea rota.** Un corte entre el primer byte y el salto de línea deja una línea
  que no se lee: se omite, nunca se fusiona con la siguiente, y `--query` la nombra
  en `torn_lines` (números de línea) y `torn_log`. El siguiente anexo empieza en una
  línea nueva; los bytes rotos quedan en disco para inspeccionarlos.
- **Lo que sigue leyendo la historia.** Un evento de requisito (`transition` con
  identidad) busca su id para no anotarse dos veces, y el primer anexo de un vault que
  solo tiene el array lo valida una vez: un `.change-log.json` ilegible sigue siendo
  `DATA_FILE_CORRUPT` y no se empieza el fichero nuevo (AP-51). La fila del `.md`
  sigue refrescando su huella en `search-index.json` y su nodo del grafo, que releen
  la nota entera: es lectura, no reescritura, y es el coste que queda.
- **Comillas tipográficas.** El saneo se aplica a los valores antes de serializar la
  línea: sanear el JSON ya serializado convertía `“` en `"` y dejaba el array ilegible
  para la siguiente anotación.
- **Nace con el vault** (2026-11-19). `vault_init` escribe su estado inicial con
  `vault_change_log --init` (`sembrar_bitacora()`) antes del primer reindex: la cabecera de `change-log.md` y un
  `.change-log.jsonl` vacío, sin ninguna entrada. El primer índice ya cuenta el log y
  la primera operación anotada es un anexo, así que `vault_reindex --check` sigue en
  `index_ok` (antes esa operación creaba el `.md` y el índice quedaba en
  `index_stale`). Un vault que ya tiene log, en cualquiera de los dos formatos, no se
  toca. En un vault con repo, el log viaja desde el primer commit.
- **Único registro de los movimientos.** La fila `moved` que deja `vault_move` lleva
  `moved_at` (el instante del movimiento, con la precisión de `move-log.json`, que ya
  no se escribe). `RepositorioGobernanza.leer_movimientos()` da el historial de
  movimientos: el `move-log.json` congelado primero y después las filas con
  `moved_at`; las filas `moved` anteriores no lo llevan porque su movimiento ya está
  en ese fichero, y una fila anotada a mano con `--action moved` tampoco cuenta como
  movimiento del grafo.

Acciones válidas (`VALID_ACTIONS`): `created`, `updated`, `deleted`, `moved`,
`transition` y, desde 2026-11-16, `ingested` (una pasada de ingesta) y `linted`
(una pasada de lint sobre el vault): las dos operaciones del log de la LLM Wiki de
Karpathy que no son el ciclo de vida de una sola nota. Las escriben
`vault_ingest --commit` y `vault_audit --refresh-dq` por el puerto del kernel
`bitacora_cambios` (productor `vault.autoria.bitacora`, compuesto por
`vault.runtime`), porque desde consulta y gobernanza importar esta tool sería un
cruce de contexto.

**REGLA DE GOBERNANZA:** antes de eliminar cualquier nota del vault, llamar obligatoriamente:
```bash
python vault_change_log.py --action deleted --path <ruta> --reason <motivo>
```

```bash
# Registrar creación
python vault_change_log.py --action created \
  --path "01_Projects/mi-api/status.md" --reason "Sprint tracking inicial" --agent claude

# Registrar eliminación (REQUERIDO antes de borrar)
python vault_change_log.py --action deleted \
  --path "07_Knowledge/old-note.md" --reason "Duplicado de glossary/jwt.md"

# Registrar movimiento
python vault_change_log.py --action moved \
  --path "10_Migrated/draft.md" --new_path "07_Knowledge/jwt.md" --reason "Promovida"

# Consultar últimas 20 entradas
python vault_change_log.py --query --last 20

# Estado inicial del log, solo lo que falta (lo ejecuta vault_init); no anota nada
python vault_change_log.py --init

# Consultar por proyecto
python vault_change_log.py --query --project "mi-api" --last 10

# Consultar solo eliminaciones
python vault_change_log.py --query --action deleted
```

| Parámetro | Descripción |
|---|---|
| `--action` | `created \| updated \| deleted \| moved` |
| `--path` | Ruta relativa al vault de la nota afectada |
| `--reason` | Por qué se hizo el cambio (requerido). Alias: `--summary` |
| `--new_path` | Nueva ruta (requerido para `moved`) |
| `--agent` | Nombre del agente (default: `claude`) |
| `--query` | Modo consulta |
| `--last` | Número de entradas a retornar (default: 20) |

### `vault_delete.py`
Elimina notas con SP-01: si no existe entrada de change-log para la nota, la crea ANTES de borrar. Por defecto elimina la nota (`vault_undo --restore` la devuelve desde `.history/`); `--trash-only` la retiene por el dueño de la cuarentena en `20_Quarantine/unclassified/`, con origen y razón en el ledger, y el sobre trae `recoverable.restore` con el `vault_quarantine --restore` que la devuelve a su sitio. `--force` omite la entrada de change-log. Los índices siguen a la nota: la búsqueda pierde la ruta vieja y gana la nueva, y `vault_reindex --check` queda limpio. El resultado `graph_index` informa el refresco del grafo o su degradación; si este falla, la operación sobre la nota ya ocurrió y se recomienda `vault_reindex --graph`.

```bash
# Eliminación normal (crea change-log si no existe, luego elimina)
python vault_delete.py --path "07_Knowledge/old-note.md" \
  --reason "Duplicate of glossary/jwt.md"

# Solo mover a cuarentena (no elimina)
python vault_delete.py --path "07_Knowledge/old-note.md" \
  --reason "Needs review" --trash-only

# Simular sin escribir nada
python vault_delete.py --path "07_Knowledge/old-note.md" \
  --reason "Test" --dry-run

# Forzar sin change-log (uso interno)
python vault_delete.py --path "07_Knowledge/old-note.md" \
  --reason "Recovery" --force

# Fusionar sin dejar enlaces rotos: reapuntar al destino y borrar
python vault_delete.py --path "07_Knowledge/duplicada.md" \
  --reason "Fusionada en la canónica" \
  --rewrite-links --to "07_Knowledge/canonica.md"

# Borrar desenlazando: el enlace se sustituye por su texto visible
python vault_delete.py --path "07_Knowledge/old-note.md" \
  --reason "Outdated" --rewrite-links
```

| Parámetro | Descripción |
|---|---|
| `--path` | Ruta relativa al vault de la nota a eliminar |
| `--reason` | Motivo de eliminación (SP-01, requerido) |
| `--trash-only` | Retener en `20_Quarantine/unclassified/` (ledger de `vault_quarantine`) en vez de eliminar |
| `--dry-run` | Simular sin escribir nada |
| `--force` | Omitir creación de change-log (uso interno) |
| `--refuse-if-linked` | No borrar si otras notas la enlazan (evita enlaces rotos) |
| `--rewrite-links` | Antes de borrar, reescribir los enlaces entrantes: con `--to` apuntan al destino; sin `--to` se sustituyen por su texto visible. Los ambiguos no se tocan y salen en `rewrite_ambiguous` |
| `--to` | Con `--rewrite-links`: nota `.md` existente a la que apuntar los enlaces |
| `--agent` | Nombre del agente (default: `claude`) |

---

## Grupo 27 — Session Delta y Tags

### `vault_delta.py`
Detección de cambios entre sesiones via SHA-256 de contenido. Compara hashes actuales contra `99_Index/hash-index.json`, luego expande el conjunto cambiado via BFS sobre el grafo inverso de backlinks para encontrar notas transitivamente obsoletas.

```bash
python vault_delta.py --snapshot              # guardar baseline al inicio de sesión
python vault_delta.py                         # detectar cambios + actualizar hash-index
python vault_delta.py --dry-run               # detectar sin actualizar
python vault_delta.py --project mi-api        # acotar a un proyecto
python vault_delta.py --min-risk high         # solo stale_deps de riesgo high/critical
```

**Output:**
```json
{
  "ok": true,
  "changed": ["07_Knowledge/concepts/sqlite-schema.md"],
  "added": [],
  "deleted": [],
  "stale_deps": [{"path": "...", "distance": 1, "cia_integrity": "high", "stale_risk": 1.5, "via": "..."}],
  "summary": "1 modificada(s) · 2 dependencia(s) potencialmente obsoleta(s)"
}
```

### `vault_ronda.py`
La ronda de trabajo de un agente (D-07). `--abrir` acuña un `round_id` con la forma `r<AAAAMMDD>-<6 hex>` —el patrón lo declara el contrato de nota— y lo deja en `00_System/ronda-activa.json`; mientras sigue abierta, `vault_write` lo estampa en cada nota que escribe. `--cerrar` escribe `04_Sessions/` con la nota de sesión —por `vault_write`, el write path único— que enlaza las notas que llevan ese `round_id`, y quita la ronda activa.

```bash
python vault_ronda.py --activa                                            # la ronda abierta, si la hay
python vault_ronda.py --abrir --agente claude --objetivo "sanar 10_Migrated"
python vault_ronda.py --cerrar --resumen "tres notas canónicas y dos supersedidas"
```

La ronda la abre **el agente**, vía MCP; nadie la abre por él, y sin `--abrir` `vault_write` escribe igual que antes. Con otra abierta, `--abrir` devuelve `ROUND_ALREADY_ACTIVE` y no la pisa; sin ninguna, `--cerrar` devuelve `ROUND_NOT_ACTIVE`. Un `ronda-activa.json` ilegible es `DATA_FILE_CORRUPT` en las dos tools: leerlo como «no hay ronda» escribiría notas sin su `round_id` sin que nadie lo notara (AP-51). Sucede a la archivada `vault_session` en la parte de la ronda; la observabilidad del cambio sigue siendo de `vault_delta`.

### `vault_tags.py`
Registro canónico de tags. Construye y mantiene `00_System/tag-registry.json` escaneando todos los frontmatter. Detecta tags huérfanos, near-duplicados y notas sin tags. Genera `99_Index/tag-index.md` con backlinks por tag.

**El audit mide las notas, no el registro (P4, 2026-12-08).** `--audit` leía
`00_System/tag-registry.json` y publicaba sus cifras. El registro es un
artefacto derivado (AP-47): en el vault `rea` estaba en otro formato y la
audit decía «0 tags · 0 huerfanos · 0 near-dupes · 0 notas sin tag» con
**salud 100/100**, mientras `vault_audit` contaba las seis notas sin tags del
mismo vault. Dos tools, dos medidas del mismo hecho (AP-57), y una que
reportaba verde por no haber mirado (AP-44). Ahora `--audit` escanea las
notas con el parser real (`tags_de_frontmatter`), igual que `vault_audit`, y
publica además `registry_stale` y `registry_drift` cuando el registro no
describe el disco: el desfase es un estado a reconciliar, no un hecho del
vault.

```bash
python vault_tags.py                          # rebuildar registry + tag-index.md
python vault_tags.py --audit                  # reporte de salud de tags
python vault_tags.py --suggest "01_Projects/mi-api/overview.md"
python vault_tags.py --rename "api-rest" "rest-api"
python vault_tags.py --ledger                 # bitácora de vocabulario (AP-39)
python vault_tags.py --backfill-ledger        # heal AP-39: anotar lo ya en uso
python vault_tags.py --dry-run
```

**AP-39 — bitácora de vocabulario.** `vault_write` resuelve los tags contra el
registro **antes** de escribir (`apply_vocabulary`): colapsa lo que es la misma
palabra —acentos, mayúsculas, separadores, plural— y admite el término nuevo tal
cual. Una vez la nota está en disco, `record_new_tags` lo anota en
`19_Audits/vocabulary/tag-ledger.json`, append-only, con quién lo introdujo,
cuándo y en qué nota. `--backfill-ledger` retro-anota el vocabulario de un vault
anterior a la norma, usando el `agent` de la nota donde cada término aparece por
primera vez.

**Output `--ledger`:**
```json
{
  "ok": true,
  "introduced_total": 23,
  "canonical_total": 54,
  "by_agent": {"claude": 19, "unknown": 4},
  "entries": [
    {"tag": "kubernetes", "raw": "Kubernetes", "first_note": "07_Knowledge/k8s.md",
     "introduced_by": "claude", "introduced_at": "2026-07-29T09:10:38.000Z", "rule": "new"}
  ]
}
```

**Output `--audit`:**
```json
{
  "ok": true,
  "health_score": 87,
  "total_tags": 14,
  "orphaned_tags": ["unused-tag"],
  "near_duplicate_pairs": [{"tag_a": "sqlite", "tag_b": "sqlite3", "score": 0.85}],
  "singleton_tags": ["rare-tag"],
  "untagged_notes": ["01_Projects/mi-api/status.md"]
}
```

---

## Observabilidad de Tools

### `vault_errors.py`
Módulo de observabilidad centralizado. Todas las tools lo importan. No es un tool de usuario — es la capa de seguridad del runtime.

**Funciones principales:**
- `wrap_main(fn, tool_name)` — envuelve `main()` con timeout (60s) y catch de excepciones no manejadas. Emite JSON estructurado en lugar de traceback.
- `emit_error(tool, code, message)` — construye error estructurado y lo registra en `00_System/.tool-trace.json`.
- `emit_fallo(tool, fallo)` — traduce un `FalloDeDominio` (ver abajo) al envelope de la tool. **Es el único sitio donde el vocabulario del dominio se convierte en contrato de salida.**
- `query_trace(tool, severity, category, last)` — para agentes que necesitan diagnóstico de fallos.

**Timeout:** configurable via `VAULT_TOOL_TIMEOUT` env var (segundos). Default: 60.

**Quién escribe el envelope (v40.29).** El código de `vault/` es dominio y no
importa este módulo: si lo importara, sabría qué es un `recovery.action` y
dejaría de ser dominio. En su lugar levanta un `FalloDeDominio`
(`vault/kernel/fallos.py`) que nombra la **causa** —una clave de `CAUSAS`, más
los datos que solo el dominio conoce— y el **adaptador de `scripts/` la traduce
en la frontera**:

```python
from vault.kernel.fallos import FalloDeDominio
from vault_errors import emit_fallo

def vault_backup_verify(backup_name, root=None):
    try:
        return ServicioSnapshot(construir(root)).verificar(backup_name)
    except FalloDeDominio as e:
        return emit_fallo("vault_backup", e)
```

La tabla causa → código es `MAPA_DE_FALLOS`, y vive en un solo sitio —desde
v40.34 en `vault.kernel.errores`, para que el código instalado traduzca sin
importar `scripts/`; aquí se reexporta—: repartirla
entre los adaptadores sería AP-57 cometido al cumplir AP-52. Una causa nueva se
declara en `CAUSAS` **y** en `MAPA_DE_FALLOS` — un test comprueba las dos
direcciones, porque una causa sin traducción saldría al consumidor como fallo
opaco y una traducción sin causa es una entrada muerta.

```bash
# Consultar últimas 10 entradas del trace log
python vault_errors.py query --last 10

# Filtrar por tool y severidad
python vault_errors.py query --tool vault_write --severity error

# Ver catálogo de errores
python vault_errors.py catalog

# Ver un error específico con su recovery hint
python vault_errors.py catalog --code AP21_PATH_WIKILINKS
```

**Estructura de error retornado:**
```json
{
  "ok": false,
  "tool": "vault_write",
  "error_code": "AP21_PATH_WIKILINKS",
  "category": "governance",
  "severity": "error",
  "message": "AP-21: wiki-links con ruta detectados.",
  "recovery": {
    "action": "fix_input",
    "hint": "Reemplazar [[carpeta/nota]] por [[nota]].",
    "docs": "vault-obsidian-architecture.md §AP-21"
  },
  "timestamp": "2026-05-09T00:00:00Z"
}
```

**Categorías de error:** `infrastructure`, `validation`, `governance`, `io`, `dependency`, `not_found`

---

## Grupo 24 — Data Quality

### `vault_quality_check.py`
Evalúa 9 dimensiones de calidad (integrity, consistency, completeness, accuracy, validity, timeliness, authenticity, non_repudiation, uniqueness) por nota y genera `00_System/quality-index.json`. Respeta umbrales CIA: notas `cia_integrity: critical/high` tienen límite de 15 días vs 30 días.

```bash
python vault_quality_check.py                     # score completo del vault
python vault_quality_check.py --min-score 0.7    # falla si score < 0.7
python vault_quality_check.py --path 01_Projects/mi-api
```

`--iso-quality` es una vista de solo lectura sobre lo que requisitos y pruebas declaran del software que documentan: por cada característica de ISO/IEC 25010:2023 y 25019:2023, los requisitos que la declaran, las pruebas que los cubren (por `related_requirement` o por declararla) y los requisitos sin prueba (`coverage`, la medida de ISO/IEC 25023); los registros de cada paso de evaluación de ISO/IEC 25040; y las pruebas por nivel, tipo y técnica de ISO/IEC/IEEE 29119. Lista en `invalid_declarations` los términos escritos a mano fuera del modelo. No escribe nada.

```bash
python vault_quality_check.py --iso-quality
```

### `vault_fundamentals.py`
Registro canónico de los 8 Fundamentos de Datos (F1–F8): INTEGRIDAD, CONSISTENCIA, COMPLETITUD, EXACTITUD, VALIDEZ, ACTUALIDAD, AUTENTICIDAD, NO_REPUDIO. Cada tool está mapeada a uno o más fundamentos.

Desde v39 es además la **fuente única del Marco de Datos y Gobernanza**: `CIA_TRIAD` (3), `FUNDAMENTALS` (8), `FAIR_PRINCIPLES` (4), `BIGDATA_VS` (6), `ISO_COVERAGE` (31) y `TRACEABILITY_MATRIX` (20 filas). La sección homónima del manifiesto se deriva de aquí y `vault_norms.py --check-framework` falla si divergen.

```bash
python vault_fundamentals.py                      # lista F1–F8 con tools mapeadas
python vault_fundamentals.py --list               # detalle de cada fundamento
python vault_fundamentals.py --framework          # exporta 00_System/data-framework.{json,md}
python vault_fundamentals.py --matrix             # matriz concepto → métrica → umbral → tool → enforcement
```

---

## Grupo 25 — Propagación

### `vault_impact.py`
Analiza el impacto de un cambio sobre el grafo de wiki-links usando BFS. Devuelve lista de notas afectadas por nivel de distancia.

```bash
python vault_impact.py --changed "01_Projects/api/overview.md"
python vault_impact.py --changed "overview.md" --max-hops 3
```

### `vault_propagate.py`
Propaga el impacto: marca notas afectadas como stale, las encola para revisión, o actualiza sus timestamps. Estrategias: `conservative` (solo directas), `aggressive` (todo el subgrafo).

```bash
python vault_propagate.py --changed "overview.md" --strategy conservative --action notify,queue
python vault_propagate.py --changed "overview.md" --strategy aggressive --action mark_stale
```

---

## Grupo 26 — Tokens

### `vault_tokens.py`
Cuenta tokens de notas usando la cadena: `anthropic` → `tiktoken` → heurística regex. Útil para estimar context window antes de inyectar notas al agente.

### `vault_token_counter.py`
Contador interactivo de tokens para un archivo o string dado.

Ciclo de vida de un flujo (`begin` → `event` → `end` → `report`) contra el
servicio local; escribe en `00_System/token-usage/`:
- Con el servicio caído, `report` lee el flujo ya persistido (`source: "persisted"`);
  si nunca se persistió, y para `end`, responde `SERVICE_UNAVAILABLE`, cuya
  recuperación es `start-service`.
- Un flujo terminado rechaza eventos (`INVALID_STATUS`) hasta reabrirlo con
  `begin --flow-id <id>`.
- `stop-service` sin servicio es idempotente (`alreadyStopped: true`), como
  `start-service` con `alreadyRunning`.
- `self-test` devuelve `written` y `path` del flujo de prueba que deja.

### `vault_token_service.py`
Servicio HTTP local de conteo de tokens por flujo, sobre `127.0.0.1:8765`. Usado internamente por `wrap_main` cuando `VAULT_COUNT_TOKENS=1`.

**Funciones principales:**
- `estimate_tokens(text)` — estimación sin dependencias externas.
- `start_flow(payload)` / `add_event(payload)` / `end_flow(payload)` — ciclo de vida de un flujo de documentación, con totales acumulados.
- `get_flow(flow_id)` / `service_status()` — consulta del estado.

**Nota de contrato.** Sus respuestas de error salen por `self._send(status, ...)`
y **no** por `emit_error`: ahí el contrato es el código de estado HTTP, no el
catálogo de errores del vault. Está declarado como exención en
`vault_error_contract.EXENCIONES` por ese motivo, no por deuda.

```bash
# No tiene subcomandos: arranca el servidor y se queda sirviendo.
python vault_token_service.py --host 127.0.0.1 --port 8765
```

---

## Grupo 28 — Producción/SRE

### `vault_incident_save.py`
Registra incidentes y post-mortems (ISO 20000-1 / ISO 22301) en `02_Observability/incidents/`. Severidades `P1`–`P4`; el ciclo de estado va de `detected` a `closed` pasando por `post-mortem`.

```bash
python vault_incident_save.py --project my-api --title "API down" --severity P1

python vault_incident_save.py --project my-api \
  --title "DB latency spike" --severity P2 --status resolved \
  --detected_at "2026-06-01T14:30:00Z" --resolved_at "2026-06-01T16:45:00Z" \
  --impact "Checkout degradado 40% usuarios" \
  --root_cause "Index faltante tras migración" \
  --timeline '[{"time":"14:30","event":"Alert fired","who":"PagerDuty"}]' \
  --rto 30 --rpo 5
```

---

### `vault_slo_save.py`
Define SLOs de producción (ISO 20000-1 / ISO 25010) en `02_Observability/slos/`. Tipos: `availability`, `latency`, `error_rate`, `throughput`, `durability`, `freshness`, `saturation`.

```bash
python vault_slo_save.py --project my-api --service checkout \
  --slo_type availability --target 99.9 --window 30d

python vault_slo_save.py --project my-api --service api-gateway \
  --slo_type latency --target 200 --unit ms --percentile p95 \
  --window 7d --alert_threshold 300
```

---

## Grupo 29 — Release

### `vault_release_save.py`
Documenta releases de producción (ISO 20000-1 / ISO 12207) en `01_Projects/{project}/releases/`. Tipos `major|minor|patch|hotfix|rollback`; estados `planned|in_progress|deployed|rolled_back|cancelled`.

```bash
python vault_release_save.py --project my-api --version v1.2.0 --type minor \
  --changes '["feat: endpoint /health","fix: timeout checkout"]' \
  --deploy_steps '["npm run build","docker push","kubectl rollout"]' \
  --rollback_steps '["kubectl rollout undo"]' \
  --smoke_tests '["GET /health 200","GET /api/v1/products 200"]'
```

`rollback_steps` no es opcional en la práctica: una release sin vuelta atrás documentada es una release sin plan de contingencia.

La release es el registro del cambio (ISO/IEC 20000-1 §8.5.1): `--change_class`
(`standard|normal|emergency`) y `--change_approver` son opcionales y, si se dan,
salen en el frontmatter, en la tabla de estado y en el envelope. Sin ellos la
nota no cambia.

```bash
python vault_release_save.py --project my-api --version v1.2.1 --type hotfix \
  --change_class emergency --change_approver "CAB semanal"
```

---

## Grupo 30 — Riesgos/Calidad

### `vault_risk_save.py`
Registra riesgos (ISO 31000:2018 / ISO/IEC 27005:2022) en `01_Projects/{project}/risks/`. El nivel se calcula como `likelihood × impact`, ambos en escala 1–5.

| Producto | Nivel |
|---|---|
| 1–5 | Low |
| 6–12 | Medium |
| 13–19 | High |
| 20–25 | Critical |

```bash
python vault_risk_save.py --project my-api \
  --title "SQL injection en búsqueda" \
  --risk_type security --likelihood 3 --impact 5 \
  --treatment mitigate \
  --controls '["Parametrized queries","Input validation","WAF"]'
```

**Riesgos de IA (ISO/IEC 23894).** `--risk_type ai` registra un riesgo de un sistema de
IA —sesgo, deriva, salida no fiable, uso indebido— con su ciclo completo en la nota:
amenaza y vulnerabilidad (identificar), probabilidad × impacto (evaluar), tratamiento y
controles (tratar) y el historial de revisiones (revisar). Un riesgo `ai` lleva siempre
`revisado_en` y `cadencia_dias` (90 días salvo `--review_every_days`), el mismo contrato
de revisión que lee AP-76; cualquier otro tipo lo lleva solo si se pasa
`--review_every_days`, y sin él la nota se escribe como antes. Volver a guardar el riesgo
es revisarlo: `revisado_en` pasa a hoy y el historial conserva sus filas y añade una
«Riesgo revisado» con la nueva evaluación. El envelope trae `review` (`revisado_en`,
`cadencia_dias`, `vence_en`). `vault_audit` publica las revisiones vencidas en
`aiRisksReviewOverdue`.

```bash
python vault_risk_save.py --project my-api \
  --title "Deriva del modelo de clasificación" \
  --risk_type ai --likelihood 3 --impact 4 \
  --treatment mitigate --review_every_days 60
```

---

### `vault_privacy_save.py`
Inventario de tratamiento de datos PII (ISO 27701 / GDPR) en `02_Observability/privacy/`. `--purpose` y `--legal_basis` son obligatorios: un tratamiento sin finalidad ni base legal declaradas no es documentable, es un hallazgo.

```bash
python vault_privacy_save.py --project my-api \
  --title "Registro de usuarios" \
  --purpose "Autenticación y gestión de cuenta" \
  --legal_basis contract \
  --pii_categories '["name","email","phone"]' \
  --retention_period "24 meses tras baja" \
  --dpia_required false
```

---

### `vault_ncr_save.py`
Registra no conformidades y acciones correctivas (ISO 9001:2015 §10.2) en `02_Observability/ncr/`.

```bash
python vault_ncr_save.py --project my-api \
  --title "API no valida input en /search" \
  --ncr_type process --severity major \
  --detected_by code_review \
  --root_cause "Falta validación en la capa de entrada" \
  --corrective_actions '["Schema validation","Test de regresión"]' \
  --target_date 2026-08-15 --owner "equipo-api"
```

---

## Grupo 31 — Bootstrap

### `vault_init.py`
Levanta un vault vacío en un comando: crea las carpetas estándar, aplica las migraciones hasta la versión objetivo, indexa todo, genera las notas hub/commands y reporta el health score.

```bash
python vault_init.py                    # versión por defecto
python vault_init.py --target v39.0     # versión concreta del estándar
python vault_init.py --no-audit         # omite el vault_audit final
python vault_init.py --name mi-vault    # crea el vault en VAULT_MASTER (~/.vault-master/mi-vault)
python vault_init.py --list             # lista vaults de la casa y externos en registry.json
python vault_init.py --sections-preset minimo --extra-sections 22_Redes:referencia  # selector opt-in de carpetas
python vault_init.py --only-sections 03_Decisions,07_Knowledge                      # solo secciones elegidas (+ núcleo obligatorio)
```

`--clean` **borra todo el contenido del vault actual** antes de inicializar (salvo `.locks`). No se ejecuta sin haber mirado antes qué hay en el destino.

El change log nace con el vault (paso `change_log` del sobre, con `created`): la cabecera de `00_System/change-log.md` y un `00_System/.change-log.jsonl` vacío, escritos por su dueño (`vault_change_log --init`) antes del primer reindex. Solo se escribe lo que falta: a un vault que tiene un solo formato se le agrega el que no tiene, y ningún byte existente cambia. `--init` no se combina con las opciones de alta ni de consulta (sale con código 2).

### `vault_onboard.py`
Puebla un vault recién inicializado desde un **proyecto de código que nunca tuvo uno**. Lee el repo —estructura, manifiestos de dependencias, README, tests, scripts— y reconstruye su historia con git: detecta ramas snap/archive, contrasta la fecha del primer commit alcanzable contra la real y separa fases por tags en vez de por huecos en el calendario.

```bash
python vault_onboard.py --project mi-api --path ../mi-api
python vault_onboard.py --project mi-api --path ../mi-api --dry-run
python vault_onboard.py --project mi-api --path ../mi-api --skip 05 13
python vault_onboard.py --project mi-api --path ../mi-api --max-commits 5000
```

**Lee el proyecto, escribe solo en el vault.** El repo de origen no se toca.

**Deja el proyecto registrado y enlazado.** Además del overview, crea la ficha `01_Projects/<slug>/project.md` y enlaza `--path` como repositorio local con las mismas funciones que `vault_project --add` y `--link`; el envelope lo publica en `project_link`. Así `vault_drift_detect --project <slug> --mode snapshot` funciona sin más pasos. Con `--dry-run` solo dice lo que haría (`would_register`, `would_link`); con `--skip 01` no registra ni enlaza. Un registro rechazado (un alias que ya es de otro proyecto) no deshace el onboard: va a `project_link` y a `warnings`.

Si el proyecto ya tenía documentación suelta, el orden es `vault_migrate_docs` **antes** que `vault_onboard`, para que el onboard no vuelva a escribir lo que ya estaba escrito.

Tres cosas que no hace, y son la parte que importa:

- **No escribe una nota sin evidencia detrás** (AP-45). Un módulo no merece nota por existir ni un commit por haber ocurrido. Lo que se queda fuera se reporta en `skipped_no_evidence`: un hueco nombrado se puede llenar, uno tapado con `_Pendiente_` ya no.
- **No se cree su propia salida** (AP-44). Relee cada nota del disco y valida el frontmatter con `yaml.safe_load`; los diagramas pasan por `vault_mermaid_check` y el que no valide no se escribe.
- **No puebla `18_Bugs`, `19_Audits` ni `20_Quarantine`.** Son secciones dirigidas por eventos: llenarlas al arrancar sería inventar bugs que no han pasado. La salida lo declara en `sections_left_empty_by_design` para que su vacío se lea como estado correcto y no como trabajo pendiente.

**`--esqueleto` cubre las secciones que quedarían sin ninguna nota**, y es opt-in: sin el flag, lo de arriba manda igual que siempre. Sobre un proyecto pobre, el gate AP-45 puede dejar media docena de secciones sin una sola nota y la sensación de que «el onboarding no genera nada». Con `--esqueleto`, cada sección que acabaría vacía recibe **una** nota esqueleto que declara, con el criterio del registro y no con boilerplate: para qué existe la sección (`section_description`), lo que el escaneo sí midió del proyecto (lenguaje, módulos, fases, modo), qué herramienta la puebla (`tool_hint`) y para cuándo se espera el enriquecimiento. La nota nace `stub` con `document_shape: esquema`, `confidence: media` y `expand_by` — no finge cobertura: el hueco declarado es información, y `vault_audit` la reporta mientras siga sin enriquecer. `00_System`, `99_Index` y `14_Requirements` no reciben esqueleto aunque estén vacías: los dos primeros tienen dueños (`vault_init` y `vault_reindex`) y la tercera exige contrato de requisito en cada nota de la sección — un placeholder sin contrato rompía el censo y dejaba `vault_requirement_save` en `INDEX_STALE`. El envelope lo declara en `esqueleto.pendientes_por_dueno`. Segunda corrida: los esqueletos ya cuentan como contenido, así que no se reescriben ni se duplican. Verificado en `tests/test_onboard_esqueleto.py`.

```bash
python vault_onboard.py --project mi-api --path ../mi-api --esqueleto
```

**Poblarlo todo pasa por `vault_io.escrituras_en_lote()`** (AP-47): el onboard es el escritor masivo del catálogo — una sola corrida puede traer 26, 54 o más notas — y sin lote cada una regeneraba índice de sección, grafo y escaneo de secretos por su cuenta. Medido sobre un proyecto demo con git: la primera corrida baja de ~13 s a ~8 s; el resultado en disco es el de escribir nota a nota.

**Y una corrida que no escribe no reindexa** (v41.20). El perfil del 2026-10-23 mostró que la segunda pasada sobre el mismo proyecto pagaba **4,4 s** para reconstruir 59 veces índices de sección y 50 veces el inventario de nombres del vault entero, y dejaba todo como estaba. Dos cambios: si `created + merged == 0` no hay nada que indexar, y el envelope lo declara en `indexes_skipped` — una lista vacía sin motivo es indistinguible de un fallo; y la pasada que sí escribe ya no regenera los índices dos veces — lo hace `vault_reindex` una sola vez, que es quien reconstruye todas las secciones y el maestro antes de la búsqueda. Medido: **primera pasada 8,4 s → 4,2 s; segunda 4,4 s → 1,1 s** (`skip_path_escritura_s`, objetivo ≤ 2 s). La idempotencia del merge — segunda corrida todo `skipped` y los bytes idénticos — la afirman `test_segunda_corrida_no_reescribe_nada` y `test_sin_escrituras_no_se_reindexa_y_se_dice` desde una corrida real.

`--max-commits` acota la ventana de historia. Cuando se alcanza, la salida lo dice en `warnings`: el tope es un parámetro de la invocación, no un hecho del proyecto, y confundirlos convierte «500 commits» en un dato falso.

**Presupuesto de tiempo.** El onboarding escanea un proyecto externo y escribe decenas de notas, así que usa el presupuesto de las tools de vault entero (`presupuesto_de_vault()` = `max(VAULT_TOOL_TIMEOUT, 3600)`), no el timeout genérico. La prueba real con ~10.400 ficheros murió con 600 s y terminó con 3600. El `--dry-run` estima la escritura y avisa si no cabe en ese presupuesto; `--max-modules` reduce el plan. No se descubre el límite matando una corrida a mitad de escritura.

**Los tests no son módulos.** Un fichero de test fuera de un directorio de tests (`.test.ts`, `.spec.ts`, `test_*.py`, `*_test.py`) se clasifica con `clasificar_test` (C-03) y no consume cupos de `--max-modules`; el envelope lo declara en `module_scan.test_files_excluded`, `test_files_excluded_count` y `test_dirs_skipped`. Antes, `AdbDeviceAnalysisService.test.ts` entraba como `service` y desplazaba al módulo real. La convención Java `*Test.java` no está cubierta por `clasificar_test`; si aparece, se registra como hallazgo de C-03.

Criterio de aceptación, verificado en `tests/test_vault_onboard.py` contra un repo con git real: **un vault recién onboardeado no necesita sanación**. Cero deuda de metadatos, cero violaciones de norma, Mermaid limpio.

---

## Grupo 32 — Gestión de Carpetas

### `vault_folder_registry.py`
Registro de carpetas fuera de las estándar. Mantiene `00_System/custom-folders.json` para que una carpeta creada a mano no quede invisible para los índices, el audit y el grafo.

```bash
python vault_folder_registry.py --scan          # detecta carpetas nuevas
python vault_folder_registry.py --list
python vault_folder_registry.py --add "11_Code/tests"
python vault_folder_registry.py --remove "11_Code/tests"
python vault_folder_registry.py --cleanup       # quita del registro las que ya no existen
```

Las secciones canónicas salen de `vault_registry`, nunca de una lista propia: la
copia literal que vivía aquí se quedó en 13 mientras el estándar ya tenía 22, y
las carpetas personalizadas de las nueve restantes eran invisibles sin que nada
fallara (AP-05 dentro del propio toolkit). La detección (`--scan`) recorre
subcarpetas **de forma recursiva a cualquier profundidad**, aplicando siempre
el filtro de prefijos ignorados (`.` y `_`) y omitiendo symlinks en todos los
niveles.

Desde v40.0 las rutas del registro salen del contexto Índices, y con la migración
se corrigió que `--scan` grabase `11_Code\tests` en Windows mientras `--add` y
`--remove` reciben `11_Code/tests`: una carpeta detectada automáticamente no se
podía quitar por su nombre, y el fichero no era portable entre plataformas.

Contesta en prosa; `--json` devuelve el envelope de la tool. La CLI de producto (`vault run`) y el servidor MCP se lo piden solos: el criterio es del catálogo, `json_flag`.

### `vault_section.py`
Secciones **propias** de un vault: carpetas de raíz `NN_Nombre` que el estándar no
tiene y que el vault declara en `00_System/secciones.json`. No es lo mismo que
`vault_folder_registry`, que registra subcarpetas *dentro* de una sección: esta
declara secciones nuevas en la raíz.

```bash
python vault_section.py --list      # propias, estándar activas/deshabilitadas, presets y carpetas sin sección
python vault_section.py --add 22_Scripts --documentacion referencia --description "Scripts de despliegue"
python vault_section.py --add 23_Clientes --documentacion explicacion --tipos cliente,contrato
python vault_section.py --add 24_Redes --documentacion referencia --subfolders switches/core/vlans,firewalls --sync
python vault_section.py --retire 22_Scripts --superseded-by 23_Automatizacion
python vault_section.py --disable 12_Bibliography   # deshabilita sección estándar sin borrar notas existentes
python vault_section.py --enable 12_Bibliography    # reactiva sección estándar deshabilitada o propia retirada
```

`--subfolders` crea subcarpetas anidadas (rechazando `..` y prefijos `.`/`_`) y
las registra en `folder-registry`; `--sync` regenera en el mismo paso el índice
de la sección (`index.md`), el índice maestro (`99_Index/index.md`),
`search-index.json` y `graph.json` para que nodos, aristas y búsquedas reflejen
la nueva estructura de inmediato.

Hasta v41.1 una carpeta de raíz fuera del registro solo podía ser CN-02. Medido
en un vault ajeno: `/ans` guarda `scripts/` en la raíz y sus `.md` salían como
notas sin sección. Ahora el vault puede declararla; lo que no declara sigue
siendo CN-02, y `--list` lo publica en `folders_without_section`.

`--tipos` declara los tipos de nota de la sección, como `SECTION_TYPES` hace con
las del estándar: el primero es el `type` que `vault_write` escribe cuando la nota
no lo trae. Una sección sin `tipos` admite notas, pero cada una tiene que traer su
`type` por `--meta`; si no, `vault_write` la rechaza con `INVALID_INPUT` en vez de
dejar una nota que el contrato de contenido reprueba.

El número va del primero que el estándar no usa al anterior a `99_Index`, y el
rango se deriva del registro (`vault_registry.NUMEROS_PROPIOS`), no se escribe.
`--documentacion` es la clase de documento de la sección, con el vocabulario de
`vault_registry.DOCUMENTACION_CLASES`. La lectura y la validación son de
`vault_registry`; esta tool solo escribe, y no repite ninguna de las dos reglas.

`--retire` no mueve ni borra nada: la sección pasa a `retirada`, sus notas
siguen siendo de sección y `--superseded-by` dice adónde va lo nuevo. Un
`secciones.json` ilegible devuelve `DATA_FILE_CORRUPT` y no se reescribe:
hacerlo desde una lista vacía borraría lo que el vault ya había declarado.

---

Contesta en prosa; `--json` devuelve el envelope de la tool. La CLI de producto (`vault run`) y el servidor MCP se lo piden solos: el criterio es del catálogo, `json_flag`.

## Grupo 34 — Memoria de Contexto

Eje **consulta → contexto**. El resto del catálogo cubre el eje contrario
(escritura → gobernanza): sabe qué se decidió, qué se aprendió y qué pasó, pero
devolver *"lo que hay que saber para responder esto, en N tokens"* quedaba en
manos del agente, sin criterio ni traza.

Sin base de datos, sin embeddings y sin servicio externo: reglas léxicas sobre
los vocabularios que ya existen en el repo, más el grafo de wiki-links.

### `vault_preferences.py`
Preferencias del usuario como **contexto estable**: cómo quiere trabajar, qué no
debe tocarse. Viven en `17_Preferences/{workflow,style,tooling,constraints,domain}`,
separadas de `07_Knowledge` porque su ciclo de vida es distinto — una preferencia
se **revoca**, no se corrige. Fuerza normativa `must | should | may` (estilo RFC
2119) para que el agente distinga una restricción dura de una inclinación.

Revocar marca `status: revoked` con motivo y **no borra la nota**: sin ella se
pierde la explicación de por qué el agente se comportaba distinto antes.

```bash
python vault_preferences.py --set --category constraints \
    --title "No mover tools entre repos" \
    --statement "No propagar scripts a otros repos salvo petición explícita" \
    --strength must --agent mi-agente
python vault_preferences.py --list --strength must
python vault_preferences.py --context          # bloque listo para inyectar
python vault_preferences.py --adapters ./proyecto # archivos de entrega, sin sobrescribir
python vault_preferences.py --revoke "17_Preferences/style/tabs.md" --reason "migró a prettier"
```

`--adapters DIR` genera instrucciones para clientes, no permisos: el backend
aplica las restricciones en sus puntos de mutación. No sobrescribe archivos
existentes salvo que se indique `--force` expresamente. Si no se pueden leer
las reglas declaradas, no genera ni sobrescribe adaptadores y devuelve error.

Desde 2026-11-16 (capa de esquema de la LLM Wiki de Karpathy) el adaptador
publica, **derivado de los registros**: el mapa de carpetas
(`vault_registry.SECTION_DOCUMENTACION`: carpeta, clase de documento y motivo),
la regla de nombres CN-01 tal como la dice el catálogo de normas y los pasos del
protocolo de sesión (`vault.kernel.protocolo_de_sesion.PROTOCOLO_DE_SESION`, con
su `cuando` si un paso no aplica a toda sesión). Tiene un
presupuesto de `LINEAS_MAXIMAS_ADAPTER` (120) líneas: lo que se recorta es el
bloque de preferencias, que es lo que crece con el vault, y la línea de corte dice
dónde leer el resto (`--context`). Desde 2026-11-17 el presupuesto es un guard
(PAT-9): si algún adaptador pasaría de `LINEAS_MAXIMAS_ADAPTER` líneas aun con las
preferencias recortadas, no se escribe ninguno y el envelope es `VALIDATION_FAILED`.

### `vault_model_profile.py`
Perfil de modelo LLM para **contexto adaptativo**: budget dinámico según el modelo
que conecta. Auto-detecta desde `VAULT_MODEL_PROFILE` (propagada por el servidor MCP)
y expone el budget correcto para que `vault_context_pack` se ajuste sin perder
contexto. Floor de 2000 tokens si no hay perfil.

```bash
python vault_model_profile.py --list
python vault_model_profile.py --set claude
python vault_model_profile.py --auto "claude-desktop"   # auto-detecta
python vault_model_profile.py --budget                  # solo el budget (consumo interno)
```

### `vault_query_parse.py`
Lenguaje natural → consulta estructurada: términos, frases, tags, semillas,
secciones, `status`, intención, profundidad y ventana temporal. **Determinista**:
misma frase, misma consulta, siempre. Cuando no está seguro no adivina — baja
`confidence` y deja el término a la búsqueda léxica.

```bash
python vault_query_parse.py "qué decidimos la semana pasada sobre MCP" --explain
python vault_query_parse.py "errores de ayer en [[mcp-protocol]]" --plan-only
```

### `vault_subgraph.py`
Subgrafo de **K semillas y N saltos**. A diferencia de `vault_impact` (solo hacia
atrás, pregunta fija), expande en la dirección que se le pida, pondera cada
arista por su predicado (un `wiki_link` explícito informa más que una
co-ocurrencia de tags) y decae la relevancia 0.6 por salto.

```bash
python vault_subgraph.py --seeds "03_Decisions/adr-001.md" --hops 2
python vault_subgraph.py --seeds a.md b.md --hops 3 --section 07_Knowledge
python vault_subgraph.py --seeds mcp-protocol --format mermaid
```

**Qué cuesta una consulta (v40.7).** El recorrido es un BFS **sin conjunto de
visitados**: reencola un nodo cada vez que lo alcanza por un camino mejor, que es
lo que permite quedarse con la ruta más fuerte y no con la primera en un grafo con
ciclos —o sea, en cualquier vault real. Termina porque la relevancia decae: si
`peso * HOP_DECAY <= 1`, dar la vuelta a un ciclo nunca mejora lo ya visto. Ese
invariante estaba solo en la cabeza de quien escribió el bucle; ahora
`_check_hop_decay_invariant()` lo comprueba al importar y falla si un peso lo
rompe. Medido en un grafo de 60 nodos, contando encolados a 4/8/12 saltos: con
peso 1.6 (×0.6 = 0.96) el recorrido se queda plano en 59; con 1.7 (= 1.02) pasa a
125/365/605 y sigue creciendo. Subir un peso a 1.2 parece calibración y es un
cuelgue.

Con el invariante en pie, una consulta cuesta **O(V+E), independientemente de
`--hops`**. Y conviene leer bien qué acota `--max-nodes`: acota **la salida, no el
trabajo**. Medido sobre 500 nodos con grado 4 y con grado 8, a 2–6 saltos el BFS
encola 499 (= V−1) y devuelve 10. Bajar `--max-nodes` no abarata la consulta.

Se intentó arreglarlo con un mejor-primero (Dijkstra multiplicativo), que sí
permitiría parar en cuanto hubiera `max_nodes` nodos finalizados. **No es
equivalente, y se revirtió.** El motivo: aquí un nodo se expande cada vez que se
alcanza por un camino de más relevancia, y esas expansiones ocurren a
profundidades distintas —la más superficial conserva presupuesto de saltos y llega
donde la profunda ya no—. Un Dijkstra expande cada nodo una sola vez y pierde el
resto. Comparado envelope a envelope sobre 3.600 casos aleatorios (25 grafos × 3
densidades × 4 saltos × 4 topes × 3 filtros), cambiaban nodos y aristas; el
testigo fue una arista presente en un recorrido y ausente en el otro. Cambiar el
coste aquí es cambiar el envelope publicado, y eso no entra de refilón en un
arreglo de rendimiento.

`tests/test_bigo_grafo_y_recursion.py` fija las tres cosas —el invariante, el
coste real, y la expansión múltiple que hace inviable el atajo— para que un cambio
futuro no las desmienta en silencio.

Desde v40.0 el contexto **Consulta** resuelve sus rutas al usarlas: `17_Preferences/`, `00_System/token-usage/` y `.tool-tokens.json` se declaran una sola vez en `vault/consulta/repositorio.py`. Lo que **no** está ahí es el grafo — `99_Index/graph.json` lo escribe el contexto Grafo y `vault_subgraph` lo recibe de `RepositorioGrafo`, porque dos sitios decidiendo dónde vive el grafo es AP-05.

Ese cableado entre contextos ahora lo **ve** el guard: `vault_arch --check` reporta `vault_subgraph -> vault/grafo` como cruce declarado. Antes solo miraba los imports dentro de `vault/`, así que un adaptador podía cablear el dominio de otro contexto sin que saltara nada — el mismo punto ciego por el que se coló AP-48.

El caso más caro de AP-49 apareció aquí y no era una constante: `vault_compact_contracts` hacía `SYSTEM_DIR = _resolve_output_dir()`. Una llamada a función parece resolución tardía, el guard no la contaba, y se evaluaba igual al importar.

### `vault_context_pack.py`
Pregunta → contexto empaquetado bajo presupuesto de tokens. Encadena
`vault_query_parse` → `vault_search` → `vault_subgraph` → rerank → Top-K.

El rerank combina léxico (0.45), grafo (0.30), frescura (0.15, vida media 90d) y
CIA (0.10), con penalización para `deprecated`/`superseded`. Dos garantías:
el presupuesto **recorta notas enteras** —media nota es peor que ninguna, porque
el agente la cita como si estuviera completa— y las preferencias `must` entran
siempre primero.

```bash
python vault_context_pack.py "qué decidimos sobre el transporte MCP"
python vault_context_pack.py "errores del proyecto ans" --budget 2000
python vault_context_pack.py "auth" --format markdown --no-preferences
python vault_context_pack.py "auth" --incluir-historico
```

**Solo verdad vigente por defecto (2026-11-18).** La historia no se borra, pero
tampoco compite: antes de puntuar, salen de las candidatas las notas con
`superseded_by:`, las de un `status` que el rerank ya trataba como no vigente
(`deprecated`, `obsolete`, `archived` y los heredados `superseded`/`revoked`),
las fuentes archivadas de `10_Migrated/fuentes/` (AP-73) y lo retenido en
`20_Quarantine/`. Así no gastan trabajo de ranking ni presupuesto: medido con
`audits/rendimiento/banco_contexto.py`, con 1 000 notas históricas relevantes el
rerank puntuaba 45 candidatas y la mitad de lo incluido era historia. Una nota
sustituida apunta a su sucesora (resuelta por `vault_lib.resolver_sustitucion`,
siguiendo la cadena): si la sucesora es vigente entra como candidata heredando
la señal léxica y de grafo de la que sustituye, y lleva `supersedes`. El
envelope trae `history_excluded` (`total`, `by_reason`, los punteros
`superseded_by` con su `successor` —`null` si no resuelve a una vigente— y una
pista); el campo no aparece si no se dejó nada fuera, así que un vault sin
historia recibe el mismo paquete que antes. `--incluir-historico` devuelve el
paquete anterior (compiten, penalizadas), y una pregunta que nombra un estado
histórico («deprecated», «revocado») se trata igual: pide historia.

**Los dos lados de un desacuerdo (PAT-7).** Si una nota seleccionada está unida
a otra por `contradicts:` (declarado en cualquiera de las dos), la otra entra
justo detrás con la misma puntuación y `via: {"contradicts": <la que la trajo>}`,
y las dos llevan `disagrees_with`. No cuenta contra el top-k; el presupuesto de
tokens sigue mandando.

### `vault_ingest.py`
Ingesta gobernada de conversaciones, ficheros y URLs, con extracción determinista
de entidades (wikilinks, tags, rutas, siglas, nombres propios).

Es la vía por la que un vault se envenena, así que el **pre-vuelo anti-poison
(`cli.safety`) no es opcional ni desactivable**: si encuentra algo bloqueante no
se escribe nada. Además es **dry-run por defecto**, nunca sobrescribe una nota
existente, y lo ingerido entra con `status: draft` y `cia_integrity: low` hasta
que alguien lo revise. La red está apagada salvo `--allow-network` explícito.

**El tope de tamaño es el mismo por las cuatro puertas** (`--max-chars`, por
defecto 5.000.000). Hasta v40.7 había tres topes distintos y uno inexistente:
`--text` estaba limitado a 200.000 caracteres por `safety.MAX_ARG_LENGTH` sobre
argv, `--url` a 5.000.000 escritos a mano en la llamada de red, y `--file` y
`--stdin` no tenían ninguno — es decir, las dos puertas cómodas eran las
descontroladas. El rechazo (`SOURCE_TOO_LARGE`) ocurre además **sin leer entero**
lo que se rechaza: se lee `tope + 1` y se decide.

```bash
python vault_ingest.py --file notas-reunion.md --section 07_Knowledge   # propuesta
python vault_ingest.py --file notas-reunion.md --section 07_Knowledge --commit
cat conversacion.txt | python vault_ingest.py --stdin --section 04_Sessions
python vault_ingest.py --file volcado.md --section 07_Knowledge --max-chars 200000
python vault_ingest.py --file notas-reunion.md --section 07_Knowledge --archivar-fuente --commit
python vault_ingest.py --text "<respuesta>" --section 07_Knowledge --desde-pack pack.json --commit
```

**La LLM Wiki de Karpathy en la ingesta (2026-11-16).**

- **`--archivar-fuente`** (capa cruda): guarda la fuente **literal** en
  `10_Migrated/fuentes/<nombre>-<sha8>.md` —con frontmatter de procedencia,
  `type: migrated`, `status: archived`— y cada nota derivada lleva
  `source: "[[10_Migrated/fuentes/...]]"`. El nombre sale del contenido, así que
  archivar dos veces la misma fuente no la reescribe. Solo texto: un binario o un
  `--file` que no sea `.md`/`.markdown`/`.txt` se rechaza con `INVALID_INPUT`
  (AP-15). **No declara inmutable `10_Migrated`**: eso es del dueño
  (`00_System/inmutable.json`). El envelope trae `archived_source`.
- **Páginas afectadas** (`affected_pages`): cada entidad que resuelve a **una**
  nota existente (nombre de fichero o `aliases:`, literal o slug) recibe una
  propuesta de anexo en `## Menciones` que apunta a las notas derivadas. En
  dry-run es propuesta (con el `vault_append` que la aplica); con `--commit` se
  **aplica** por el puerto del kernel `bitacora_cambios`, cuyo dueño es
  `vault_append` (añade bajo el cerrojo de la nota, nunca la reescribe, y deja su
  propia fila `updated`). Cada fila dice `applied`; `affected_pages_applied` es
  `true` solo si se aplicaron todas. Un nombre ambiguo no propone nada.
- **Bitácora**: un `--commit` que escribió algo deja **una** fila `ingested` en la
  bitácora de cambios, por el mismo puerto. El envelope trae `change_log`
  (`{id, action}`) o, si nadie atiende el puerto, `change_log_error` con el motivo:
  las notas se escriben igual. Desde 2026-11-17 la fila nombra la pasada
  (`pasada <id>`) y cada nota la lleva en `ingest_pass`; el envelope la devuelve
  también en `ingest_pass` (AP-74).
- **Fuente archivada inmutable (AP-73, 2026-11-17)**: la fuente lleva
  `sha256_cuerpo`, la huella del cuerpo tal como se guarda, y el dueño de la escritura
  rechaza reescribirla con `IMMUTABLE_NOTE`; otra versión se ingiere como fuente nueva.
- **`--desde-pack <pack.json>`** (guardar respuestas): el texto (`--text`,
  `--file` o `--stdin`) es la respuesta a la consulta del envelope de
  `vault_context_pack`, y se guarda como **un** borrador `Síntesis: <consulta>`
  cuyo `related:` son las notas que el paquete incluyó y que existen en el vault,
  citadas en `## Notas del paquete`. Un paquete sin ninguna nota del vault es
  `INVALID_INPUT`. Es el paso «Para recordar» del protocolo de sesión, y el envelope
  declara `pattern: PAT-8`.


### `vault_arquitectura_en.py`

La arquitectura de un proyecto vista en una fecha o versión, como el modo «ver el pasado» de un mapa: qué notas de arquitectura regían, su texto **de entonces** y los `files:` que declaraban; o, entre dos puntos, qué entró, qué salió (con el motivo) y qué se reescribió, en orden.

```bash
python vault_arquitectura_en.py --fecha 2026-05-03
python vault_arquitectura_en.py --version v1.5 --project demo
python vault_arquitectura_en.py --desde v1.0 --hasta v1.5 --project demo
python vault_arquitectura_en.py --intereses --project demo
```

Lee solo lo que el vault deja escrito, sin base de datos ni git. El texto en la fecha D es la primera versión de `.history/` guardada después de D, o el fichero actual; la fecha de esa versión sale de su **nombre**, nunca del mtime, que una copia del vault reescribe entera. Una nota rige si existía (`createdAt`, o `vigente_desde:` en modo versión, que manda) y no estaba retirada: un status que desciende de `deprecated` en `STATUS_TRANSITIONS`, o una sustituta (`superseded_by`, resuelta como wikilink) que ya existía. El régimen del status separa `propuesta` de `vigente`. La fecha de una versión sale de su nota de release —un frontmatter con `version` y `deploy_at`—. Qué cuenta como arquitectura se publica en `criterio`. Lo que no se puede decidir sale en `indeterminadas` con su motivo, y un frontmatter roto en `ilegibles`: no se adivina. No escribe notas y no acepta `--root`; un error, como en toda tool, deja su entrada en `00_System/.tool-trace.json`.

`--intereses` (ISO/IEC/IEEE 42010) mide los ADR no retirados contra el registro de `vault.kernel.contenido` (`INTERESES_DE_ARQUITECTURA`, `PUNTOS_DE_VISTA`, donde cada punto de vista enmarca unos intereses): `adrs_sin_intereses`, `intereses_sin_adr`, `puntos_de_vista_usados`, `adrs_sin_punto_de_vista`, `fuera_del_punto_de_vista` (un interés que su punto de vista no enmarca) y `fuera_de_vocabulario` (valores escritos a mano). Un ADR los declara con `vault_write --adr --meta '{"concerns": ["seguridad"], "viewpoint": "datos"}'`; un valor fuera del registro se rechaza con `INVALID_INPUT` en `03_Decisions/`. Es una lista de trabajo: `ok` no cae. No se combina con `--fecha`, `--version` ni el rango (`CONFLICTING_ARGS`).

---

## Utilidades internas

Scripts de I/O, encoding y utilidades internas. No forman parte de los grupos del estándar.

| Script | Descripción |
|---|---|
| `vault_io.py` | Primitivas atómicas: `atomic_write_text`, `atomic_write_json`, `file_lock`, `assert_within_vault` |
| `vault_encoding.py` | Normalización Unicode (NFC/NFD), sanitización de quotes/dashes/invisibles, detección BOM |
| `vault_regex.py` | Patrones regex para wiki-links, bracket detection, path-anchored validation |
| `vault_index.py` | Actualiza `search-index.json` — llamado internamente por `vault_write` |
| `vault_dataset.py` | Extrae keywords con TF-IDF para búsqueda avanzada |
| `vault_link_safety.py` | Valida wiki-links antes de guardar (AP-21) |
| `vault_errors.py` | Manejo de errores estructurado: wrap_main, emit_error, query_trace |
| `vault_errors_catalog.py` | Catálogo de códigos de error |
| `vault_errors_trace.py` | Trace logging + token counting |

---

## Archivadas (`_archived/`)

Scripts movidos a `_archived/`. No se usan en nuevos proyectos.

| Script | Motivo | Reemplazado por |
|---|---|---|
| `vault_create.py` | Deprecado (v21) | `vault_write` |
| `vault_migrate.py` | Deprecado (v25) | `vault_migrate_docs` |
| `vault_reorganize.py` | Deprecado (v25) | `vault_migrate_docs` |
| `vault_tools.py` | Deprecado (v22) | Scripts individuales por grupo |
| `vault_render.py` | Deprecado (v22) | `vault_diagram_save` |
| `vault.py` | Huérfano — CLI entry point temprano | Herramientas individuales |
| `vault_help.py` | Huérfano — sin referencias | Catálogo MCP |
| `vault_session.py` | Huérfano — sin referencias | `vault_session` (MCP) |

---

## Meta / Build

Tooling interno para generación y validación del estándar. No forman parte de la superficie de tools.

| Script | Descripción |
|---|---|
| `vault_manifest.py` | Genera `00_System/tools-manifest.json` con metadata de las tools |
| `vault_compact_contracts.py` | Genera `00_System/tool-contracts.md` compacto desde el spec |
| `vault_test_runner.py` | Suite de smoke tests, contract tests y error taxonomy tests |
| `vault_spec_memory.py` | Genera `00_System/spec-memory.json` — contratos + trazabilidad F1–F8 + estado DQ |
| `vault_sdd_init.py` | Inicializa documentación SDD (spec-driven documentation) |
| `vault_mcp_catalog.py` | Catálogo canónico de tools en Python — fuente de verdad. `--sync` exporta a JSON; `--check-contracts` verifica catálogo ↔ `tool-spec.json`; `--check-params` verifica catálogo ↔ `argparse` real (AP-40) |
| `vault_mcp.py` | Orquestador MCP en Python (alternativa al monolito Node.js) |
| `vault_mcp_context.py` | Generación de contexto MCP para agentes |

### Contexto acotado: Meta-toolkit (v40.0)

Los 13 módulos de este grupo —más `vault_smoke`, `vault_spec_*`, `vault_doc_counts`,
`vault_doc_sync`, `vault_noop_audit` y `vault_arch`— forman el contexto **Meta-toolkit**,
el único cuya frontera es una **prohibición** en vez de una interfaz. Al migrarlo se
saldaron 3 vínculos congelados (AP-49): 34 → 31.

**El enunciado que nadie comprobaba era falso.** `prohibe` decía «no escribir en un
vault» y ningún guard lo leía: solo se renderizaba en el plano. Medido, `vault_manifest`
escribe `00_System/tools-manifest.json` y `vault_spec_memory` escribe
`00_System/spec-memory.json` — y llevaban años haciéndolo. No es un abuso: son artefactos
derivados del propio estándar, y viven en el vault porque ahí es donde los consume un
agente. Lo que estaba mal era el enunciado, y un enunciado que el código incumple desde
el primer día es una norma con enforcement `manual` — lo que la regla 5 prohíbe.

La frontera precisa, y ya ejecutable en `vault_arch --check` (`forbidden_writes`):

- **Sí** artefactos derivados del estándar en `00_System/`.
- **Sí** vaults desechables para medirse: `vault_smoke` y `vault_test_runner` levantan
  un vault entero en un temporal y lo borran. Sin esa excepción la puerta se habría
  desactivado el primer día, que es como mueren los guards que solo saben decir que no.
- **No** notas ni datos del usuario en ninguna sección de contenido. Eso es lo que falla.

El guard busca por AST una llamada de escritura (`write_text`, `mkdir`, `atomic_write_*`…)
con el literal de una sección de contenido en su árbol de argumentos, y exime el destino
cuyo nombre traza —un salto— hasta `mkdtemp`/`TemporaryDirectory`. Por AST y no por texto
porque `vault_doc_counts` y el propio `vault_arch` **nombran** secciones en docstrings sin
escribir en ellas: un grep las delataría todas en falso (AP-44). Es puerta dura sin
baseline: se midió cero al declararla, y una lista de excepciones vacía solo invita a
estrenarla.

**Rutas ajenas.** `vault_spec_memory` derivaba por su cuenta `quality-index.json`,
`propagation-queue.json`, la bitácora de cambios y `standard-version.json`, que **lee** pero
no escribe. Con eso `quality-index.json` llegaba a calcularse en cuatro módulos de tres
contextos: AP-05 multiplicado, y el día que se moviera solo se habrían enterado los que
lo escriben. Ahora se piden a `RepositorioGobernanza` y `RepositorioCicloDeVida`, y los
dos cruces están declarados en el baseline.

---

## Protocolo de sesión recomendado

```bash
# ── INICIO DE SESIÓN ──────────────────────────────────────────────
python vault_standard_upgrade.py --check           # 0. verificar versión del estándar
python vault_reindex.py --check                    # 1. verificar índice
python vault_validate.py --check structure         # 2. verificar estructura
python vault_audit.py                              # 3. baseline de salud
python vault_drift_detect.py --path "." --project {slug} --mode snapshot  # 4. baseline de cambios

# ── DURANTE LA SESIÓN ─────────────────────────────────────────────
# Toda escritura vía vault_write (nunca editar .md directamente)
# Antes de eliminar notas: vault_change_log --action deleted --path X --reason Y

 # ── CIERRE DE SESIÓN ──────────────────────────────────────────────
python vault_drift_detect.py --path "." --project {slug} --mode report  # 5. cobertura
python vault_reindex.py --graph                    # 6. reconstruir índice + grafo
python vault_graph.py --typed                      # 7. enriquecer grafo con predicates semánticos (PAT-6)
python vault_audit.py                              # 8. healthScore ≥ baseline
```

---

---

## MCP Server Monolith (v39)

El vault expone sus herramientas como un **servidor MCP** que las IAs consumen directamente sin registro en harness.

**Archivo:** `../mcp/nodejs/vault-mcp-server.mjs` (~1650 líneas, cero dependencias npm)  
**Plan:** `../mcp/PLAN.md` — documento de evidencia con 8 fases de implementación
**Catálogo:** `../mcp/nodejs/tools-catalog.json` — generado desde `vault_mcp_catalog.py --sync` (132 tools)

Los parámetros que el catálogo publica **se derivan del `argparse` de cada script**,
no se escriben a mano: el servidor compone `--<param>` literal, así que un param
que la CLI no acepta es una tool que falla siempre (AP-40). `--check-params`
audita el JSON generado contra el `argparse` real y `--sync` lo repara.

```bash
python vault_mcp_catalog.py --check-params    # AP-40: params publicados vs argparse
python vault_mcp_catalog.py --sync            # heal
```

La CLI directa de `vault_mcp_catalog.py` aplica `VAULT_TOOL_TIMEOUT` en un
proceso separado. Conserva los bytes y códigos de salida del catálogo; no exige
un vault existente ni agrega voz o trazas a las invocaciones normales. Al vencer
el plazo, termina y recoge el proceso antes de emitir `TOOL_TIMEOUT` con traza.
Un `--sync` iniciado antes del corte puede haber escrito: revisar su destino
antes de reintentar. Hay un costo adicional de arranque y buffering de salida.
Las llamadas Python importadas directamente al catálogo conservan su ejecución
síncrona; el supervisor de esta CLI es independiente de `wrap_main`.

### Aislamiento del wrapper de herramientas

`vault_errors.wrap_main(fn, tool_name, timeout=...)` ejecuta funciones nombradas
e importables en un proceso separado. Se conservan argv, entorno, cwd, stdin y
la raíz resuelta del vault; no se comparten globals, monkeypatches, closures ni
mutaciones de memoria con el proceso padre. Lambdas, funciones locales y
callbacks sin un módulo importable se rechazan con `INVALID_INPUT`, sin ejecutar
el callback ni volver al antiguo hilo con timeout.

El presupuesto incluye el arranque del proceso. Antes de admitir el callback,
Windows lo incorpora a un Job Object. En Linux, un supervisor separado activa
la adopción de procesos huérfanos (`PR_SET_CHILD_SUBREAPER`), comprueba procfs y
pidfds y luego admite el worker. Para cancelar, congela los descendientes antes
de recorrerlos, los señala mediante pidfds y recoge los procesos adoptados:
cambiar de sesión con `setsid()` no evita esta contención.
Si no se puede establecer el aislamiento, la llamada falla sin fallback. Un
timeout o interrupción detiene el worker y sus descendientes contenidos antes
de devolver el error. Una ejecución exitosa conserva el trabajo asíncrono
intencional (propagación, refresco de calidad y servicio de tokens).

Esto es control de ciclo de vida de código confiable, **no un sandbox de
seguridad**. Linux requiere procfs accesible, pidfds y permiso para señalar los
procesos propios; otros sistemas POSIX aún no tienen un adaptador verificado y
se rechazan sin fallback. Si falta una capacidad, falla el supervisor o no se
puede comprobar la limpieza, el resultado declara aislamiento no verificado,
no un timeout que afirme falsamente haber detenido todo. La limpieza tiene su
propio plazo acotado después del presupuesto de ejecución. La terminación no revierte escrituras previas
ni garantiza limpiar temporales o locks de una operación interrumpida. Revisar
el estado antes de reintentar; `reintentar: false` no promete una transacción.
El arranque y transporte de resultados agregan costo por llamada.

### Modos de uso

```bash
# Modo stdio (cliente MCP lanza como proceso hijo)
node mcp/nodejs/vault-mcp-server.mjs

# Modo servicio (IAs se conectan directamente a la URL)
VAULT_MCP_TOKEN=<secreto> node mcp/nodejs/vault-mcp-server.mjs --port 3000
# → http://localhost:3000/sse con 'Authorization: Bearer <secreto>' (SP-04)
# Sin VAULT_MCP_TOKEN se genera un token por arranque y se imprime por stderr.
# Se rechaza toda petición con cabecera Origin o con un Host que no sea 127.0.0.1/localhost.

# Perfiles por token (A-13): `lector` solo ve y llama a las tools sin side effects
# (`perfil_minimo` de tools-catalog.json, derivado de `side_effects`); `operador`, a todas.
# VAULT_MCP_TOKEN se suma como `operador`. Un perfil que la pasarela no conoce no arranca,
# y cada sesión se habla con el token que la abrió (otro token → 403).
VAULT_MCP_TOKENS=lector:<t1>,operador:<t2> node mcp/nodejs/vault-mcp-server.mjs --port 3000

# Perfil de agente: tools/list y tools/call se limitan a las tools del protocolo
# de sesión (vault.kernel.protocolo_de_sesion → tools-catalog.json "perfiles").
# Sin la variable, el catálogo expuesto entero; un perfil desconocido no arranca.
VAULT_MCP_PERFIL=agente node mcp/nodejs/vault-mcp-server.mjs
```

### Capas del monolito

| Capa | Descripción |
|------|-------------|
| MCP Protocol | JSON-RPC 2.0 nativo (initialize, tools/list, tools/call, resources) |
| Tool Registry | 76 tools con inputSchema completo (catálogo canónico via tools-catalog.json) |
| JS-native backend | 10 tools rápidas en JS: vault_read, vault_list, vault_search, vault_graph, vault_graph_inspect, vault_tokens, vault_token_counter, vault_fundamentals, vault_backup_base64, vault_restore_base64 |
| Python backend | ~66 tools via `spawn("python", ["scripts/v_*.py", ...])` |
| Guard Chain | 10 validadores pre-escritura: secret scan, content gate, bracket balance, empty links, path-anchored, table brackets, referenced notes, Mermaid, tag completeness, agent completeness |
| Multi-tenant | 13 vaults auto-descubiertos, sesiones por vault via SSE/HTTP |
| Traceability | Log inmutable de mutaciones con UUID + timestamp + agent + diff |
| Observability | Health checks + DQ 9 dimensiones |

### Nuevos validadores (no existían en las tools Python)

1. **Table Bracket Validator:** detecta `[[` o `]]` incompletos en celdas de tablas markdown
2. **Referenced Notes Validator:** bloquea writes con wikilinks a notas inexistentes o stubs (diferente a ghost links: es bloqueante, no advisory)
3. **Note Has Content Validator:** verifica que una nota referenciada tiene contenido real (≥3 líneas, ≥10 palabras)

---

## Grupo 35 — Normas

### `vault_norms.py`

Registro canónico de las 107 normas del estándar (AP-XX anti-patrones, PAT-X patrones, SP-XX protocolo de sesión, CN-XX convenciones) y su enforcement. Fuente única de `STATUS_VOCAB` (12 valores).

**Desde v40.26 son tres ficheros y una sola tool.** Eran 5.158 líneas que hacían de catálogo, de motor y de fachada a la vez, con el 60% del fichero ocupado por una constante. Ahora `vault_norms_catalog.py` tiene los datos —`NORM_CATALOG` y el vocabulario de estado, sin leer el vault, sin escribir nada y sin importar ninguna tool—, `vault_norms_engine.py` tiene el motor de `--audit`, el drift del marco y el heal de AP-46, y este módulo se queda con la fachada de datos, la CLI y la **reexportación** de todo lo que el repo consumía antes. Esa reexportación es el punto: la superficie externa real son siete símbolos y los tests usan cinco privados más, así que reexportarlos hace que **ningún llamador se toque** y el diff se lea como movimiento puro. Recortar de paso la superficie que usan los tests habría mezclado dos cambios y hecho imposible saber cuál rompió qué.

Lo que el corte obligó a decir en voz alta, y no era gratis: `vault_vocabulario` declaraba `derivado_de="vault_norms:STATUS_VOCAB"`, y de esa declaración sale la exención de AP-49 — al mudarse el dato, seguir apuntando a la fachada habría dejado al fichero que de verdad declara el vocabulario contado como copia de sí mismo, así que ahora nombra al catálogo. Y `vault_norms_coherence` daba diecisiete afirmaciones por «sin traza» porque el código que nombra cada norma había cambiado de fichero: ahora **deriva** los módulos hermanos de los imports de la propia fachada, en vez de llevar el reparto escrito a mano, que habría envejecido a la siguiente partición (AP-47).

Lo que **no** cambió, y se verificó de las dos formas antes y después del commit: `crossings_total` sigue en 62 y `off_port_total` en 12. Las catorce entradas de `arch-baseline.json` cuyo origen pasó a llamarse `vault_norms_engine` se migraron **por sustitución explícita con el mapeo escrito**, no con `--freeze`: congelar de nuevo habría dado el mismo número por un camino que no distingue «este cruce cambió de módulo» de «este cruce es nuevo». Por eso el puerto `vault_norms:vault_norms_audit` se declaró en el commit **anterior** al corte — la baseline se indexa por la cadena `origen -> destino`, y hacer las dos cosas a la vez habría hecho ilegible cuál movió la cifra.

```bash
python vault_norms.py                             # catálogo completo
python vault_norms.py --show AP-36                # detalle de una norma
python vault_norms.py --audit --root vault-sandbox  # audita el vault contra las normas con guard/audit
python vault_norms.py --audit --strict            # igual, pero exit 1 si hay violaciones (gate de CI)
python vault_norms.py --check-framework           # guard anti-drift: el manifiesto documenta todos
                                                  # los ids del Marco de Datos (CIA-*, F1–F8, FAIR-*,
                                                  # V1–V6, ISO-*). Falla si registro y doc divergen.
python vault_norms.py --heal-ap46                 # informe en seco del frontmatter roto reparable
python vault_norms.py --heal-ap46 --apply-heal    # lo repara, con copia en <vault>/.history/ap46-heal/
```

`--check-framework` se ejecuta contra `vault-obsidian-architecture.md` (raíz del repo del estándar) o contra `--spec <ruta>`. Es deliberadamente independiente de `--audit`: los vaults consumidores no contienen el manifiesto y no deben fallar por ello.

#### `--heal-ap46` — reparar el frontmatter que dejaron los writers viejos

AP-46 prohíbe escribir frontmatter a mano, pero el guard llegó después que el material. `--heal-ap46` repara lo ya escrito, **en seco por defecto**: sin `--apply-heal` no toca un solo byte. La asimetría es deliberada — esta tool se ejecuta sobre vaults reales cuyo contenido no generó este repo, y reparar material ajeno sin que su dueño lo pida es justo lo que la regla 7 dice que no se hace. Con `--apply-heal`, cada nota se copia a `<vault>/.history/ap46-heal/<sello>/<ruta>` antes de reescribirse (AP-36: el side-effect vive dentro del vault).

Repara **dos clases y ninguna más**, las dos medidas sobre un vault ajeno al estándar:

| Clase | Rotura | Reparación |
|---|---|---|
| `escalar_sin_escapar` | `title: ADR-001: Adopción de MCP` — el segundo `:` abre un mapa donde había un escalar | reescapa con `yaml_scalar()`, solo las claves que el parser real no devuelve intactas |
| `bloque_sin_cerrar` | el `---` de apertura nunca cierra, así que el bloque entero se lee como cuerpo | cierra en el último renglón con forma de frontmatter |

Todo lo demás va a `skipped` con su motivo: el heal no adivina. Y **el cuerpo nunca se toca** — una propuesta que mueva un solo carácter por debajo del primer encabezado se descarta antes de escribirse.

La clase **no se deduce, se prueba**. Deducirla mirando si hay un `\n---` más abajo parecía obvio y clasificaba mal tres de las cuatro notas rotas del vault real, porque llevan una regla horizontal en el cuerpo: un bloque sin cerrar se leía como bloque cerrado que no parsea, y recibía la reparación equivocada. Ahora se construyen las dos propuestas y gana la que `yaml.safe_load` acepte. Es AP-44 aplicada dentro del propio heal: el criterio es el resultado que ve el consumidor, no la corazonada del detector.

Desde v40.0 el contexto **Gobernanza** —`vault_norms`, `vault_audit`, `vault_fundamentals`, `vault_quality_check`, `vault_drift_detect`, `vault_security_scan`, `vault_validate`, `vault_mermaid_check`— resuelve sus rutas al usarlas, declaradas una sola vez en `vault/gobernanza/repositorio.py`. Es el contexto con más acoplamiento entrante del estándar (veintisiete módulos de siete contextos importan `vault_norms`), así que era también el que más lejos propagaba una raíz mal congelada.

Siete vínculos los contaba el guard de AP-49; **ocho más no**, porque derivaban de los primeros sin nombrar `VAULT_ROOT` —`QUALITY_INDEX = SYSTEM_DIR / "quality-index.json"`— y se evaluaban en el mismo import, igual de inertes. Dos de esas ubicaciones se calculaban por duplicado: `quality-index.json` en `vault_audit` y en `vault_quality_check`, `.change-log.json` en `vault_fundamentals` y en `vault_quality_check`. Eso es AP-05 escondido dentro de AP-49, y ahora hay un test que lo fija.

La sustitución tuvo que hacerse **por AST y no por texto**: `vault_norms` cita `VAULT_ROOT` dentro de la descripción de AP-36 y de AP-49, y un reemplazo ciego habría reescrito el enunciado de las normas dejándolas ininteligibles sin que ningún guard se enterara. `test_gobernanza_dominio.py` comprueba que el texto del catálogo sigue nombrando `VAULT_ROOT` y no `_raiz()`.

### `vault_changelog_check.py`
El changelog del manifiesto, contrastado contra git. Cada entrada publica el commit
que introdujo su versión —`### v40.6 — 2026-08-07 \`git: bf8ba6d\``— y ese par
hash/fecha se escribía a mano sin que nada lo verificase.

Al medirlo por primera vez: **55 entradas, 31 con hash real, los 31 existen** —ninguno
inventado— **y 5 fechas contradecían al commit que citaban**. Cuatro por un día; la de
v39.0 por once, y esa entrada arrastra además un commit de fijado que corrigió el hash
(`13bf9ca -> 00731c6`) sin tocar la fecha. Las cinco se corrigieron, que es lo que el
propio preámbulo del changelog autoriza: la no-derogación prohíbe reescribir la
historia, no prohíbe que diga la verdad.

Comprueba cinco cosas: que el hash exista y sea un commit, que la fecha coincida con
la de **autoría** del commit (`%as`, no `%cs` — un rebase reescribe la segunda y
estrenaría divergencias falsas), que ninguna versión ya cerrada siga publicando
`git: pending`, que el orden sea decreciente, y que el registro de aprobaciones
ligue cada versión que nombra al commit que el changelog selló. El guard del
`pending` existía suelto en la suite y solo cubría lo primero; además avisaba tarde,
porque la excepción se deriva de `CURRENT_VERSION` y no salta hasta la versión
siguiente.

`--list` publica autoría y aprobación **por separado** (v41.24): `commit_author` es
la procedencia que git ya tenía (`%an`), y la aprobación viene del registro canónico
de aprobaciones — `approval_status` (`acreditada` / `declarada` / `denegada` /
`desconocida`), `approval_evidence` y `approved_by`. Un commit sin aprobación acreditada
no aparece aprobado, aunque lo firmara el titular: autoría y aprobación son conceptos
distintos, y la ausencia de evidencia se declara (`desconocida`), no se rellena con la
figura del autor. Nadie acredita versiones históricas retrospectivamente.

`--fijar-hash` resuelve el huevo y la gallina que originó todo esto: la entrada debe
citar el hash del commit que la contiene, y ese hash no existe hasta que el commit
está hecho. La salida era un ritual de dos commits —ocho veces en las últimas veinte
entradas del historial— cuyo segundo paso dependía de acordarse. Ahora es un comando,
que además toma la fecha del commit en vez de conservar la escrita a mano.

No commitea. Escribe el manifiesto y devuelve el mensaje de commit sugerido: una tool
de gobernanza que tocase el historial por su cuenta sería otra cosa distinta de un
guard.

```bash
python vault_changelog_check.py --check --strict     # la puerta `changelog`
python vault_changelog_check.py --list               # entradas + autoría y aprobación por separado
python vault_changelog_check.py --fijar-hash --dry-run
python vault_changelog_check.py --freeze             # solo para lo que no se pueda corregir
```

Un manifiesto en el que no reconoce ni una entrada devuelve `PARSE_FAILED`, no un
informe sin problemas. La distinción no es teórica: contrastado contra cinco copias
archivadas del manifiesto en un vault ajeno (regla 7), tres se leen enteras y dos
—migradas, sin la sección— caen por ese camino. Un guard que contara problemas y
nada más habría dicho «ok» sobre un fichero que no supo leer.

### `vault_doc_counts.py`

Guard anti-drift de **cifras escritas a mano** en la documentación. Cada número que describe el estándar (cuántas tools activas hay, cuántas normas, cuántas secciones) es una mentira futura: se escribe una vez, deja de ser cierto en el commit siguiente y nadie lo nota. Esta tool invierte la relación — la cifra vive en el registro canónico y el documento se comprueba contra él.

Hechos vigilados: `tools_active`, `groups`, `norms_total`, `norms_ap`, `sections`, `scripts`, `tests`. Documentos vigilados: `README.md`, `AGENTS.md`, `docs/SKILLS.md`, `scripts/README.md`, `vault-obsidian-architecture.md`.

```bash
python vault_doc_counts.py --list             # valores vivos derivados del registro
python vault_doc_counts.py --check            # reporta cada cifra que diverge
python vault_doc_counts.py --check --strict   # exit 1 si algo miente (gate de CI)
python vault_doc_counts.py --fix              # reescribe solo el número, no la frase
python vault_doc_counts.py --check --no-slow  # omite el conteo de tests (lanza pytest)
```

**El changelog y la tabla de versiones quedan fuera del escaneo.** "76 tools" dentro de la entrada de v37 es historia correcta, no drift; reescribirla sería derogar el registro histórico. Los patrones son deliberadamente específicos por el mismo motivo: `"N normas"` a secas también casa con "las 14 normas manuales eliminadas", que es otro hecho. Un patrón laxo produce falsos positivos y el guard acaba desactivado — que es como mueren los guards.

Fuera de esas secciones también hay historia: un censo hecho en una versión concreta («41 de las 120 tools del catálogo no se han ejecutado») casa con el patrón de tools activas, y `--fix` lo reescribió con cada tool nueva hasta que el censo dejó de decir lo que se midió. Una línea así lleva `<!-- cifra histórica: <motivo> -->`: exime solo esa línea, sin motivo no exime, y el envelope la publica en `historic_exempt` para que eximir no sea una forma callada de apagar el guard. <!-- cifra histórica: el censo de 14dbb55 (2026-10-05) se hizo con 120 tools activas; este párrafo lo cita como ejemplo y --fix lo reescribió hasta v41.26 -->

La cifra que cita el propio motivo del marcador es metadato y no cuenta como afirmación: hasta B-06 la línea salía dos veces en `historic_exempt`. Y una fila de tabla con fecha ISO es el registro de un momento: si su cifra no cuadra, `--fix` no la reescribe y la devuelve en `refused`, mientras `--check` la sigue contando como discrepancia con `dated_row: true`. Quien lee la fila decide si lleva marcador o se corrige a mano (B-02).

### `vault_doc_sync.py`

Guard anti-drift de **nombres**. `vault_doc_counts` vigila las cifras; esta vigila que la referencia de tools no se quede atrás del catálogo. Comprueba que toda tool tenga su sección `###`, que toda clave de `GROUPS` tenga su `## Grupo N`, y que el índice tenga exactamente una fila por sección con el ancla resuelta.

El síntoma que la originó, medido en v39: diecinueve tools sin sección propia en este mismo archivo, un índice con 30 filas para 37 grupos, y la fila "Grupo 34 — Gestión de Carpetas" apuntando a un ancla inexistente (la sección 34 real es Memoria de Contexto). Un enlace roto dentro del propio documento, estable durante versiones enteras, porque nada lo comprobaba.

```bash
python vault_doc_sync.py --check
python vault_doc_sync.py --check --strict   # exit 1 si el README se quedó atrás (gate de CI)
python vault_doc_sync.py --fix              # regenera la tabla de índice desde GROUPS
```

Desde v40.4 comprueba además una sexta cosa: que **todo comando `python scripts/X.py --flag` que la documentación publica exista y acepte esos flags**. Llegó tarde y con factura. `AGENTS.md` publicaba, en su sección de comandos habituales, `vault_audit.py --root vault-sandbox` y `vault_quality_check.py --root vault-sandbox --min-score 0.7`: ninguna de las dos acepta `--root`, así que el comando que un agente copia para medir la salud del vault moría en `unrecognized arguments`. Lo contradecía la regla 1 del propio fichero —solo cuatro tools aceptan `--root`, el destino se fuerza con `VAULT_ROOT`— y duró versiones porque el manifiesto, el catálogo y los conteos tienen guard, y los comandos de la documentación no. Que el invisible fuese justo el de la salud es lo caro: nadie mide el vault a mano para descubrir que la herramienta de medirlo no arranca.

La comprobación es **estática** —los flags declarados en `add_argument`— y no ejecuta nada: varios de los comandos documentados escriben en el vault. Un parser construido donde el regex no llega daría un falso positivo, no un falso negativo; el guard se equivoca hacia el lado que se nota. El contraste lo pone `tests/test_comandos_publicados.py`, que sí ejecuta los dos comandos de salud tal y como están escritos en `AGENTS.md`, leídos del documento y no copiados.

El encabezado de cada grupo usa la **clave literal de `GROUPS`**, no un título propio. Es deliberado: llegaron a convivir tres vocabularios de grupo (la etiqueta `group` de cada tool, la clave de `GROUPS` y el título del README) y ninguno fallaba al divergir. `--fix` regenera el índice pero **no escribe prosa**: una tool nueva sin sección se reporta, no se inventa.

### `vault_doc_staleness.py`
Guard anti-drift de **artefactos derivados**: verifica que los JSON generados por las tools del catálogo existen, contienen JSON válido y no están huérfanos. Complemento de `vault_doc_counts` (cifras) y `vault_doc_sync` (nombres).

```bash
python vault_doc_staleness.py --check      # informe sin exit code
python vault_doc_staleness.py --check --strict  # exit 1 si falta alguno
python vault_doc_staleness.py --regenerar  # ejecuta el productor de lo que falte
```

**Artefactos verificados:** `data-framework.json`, `norm-registry.json`, `data-fundamentals.json`, `tool-contracts.json`, `quality-index.json`, `tag-registry.json`, `standard-version.json`.

El registro `ARTIFACTS` asocia cada artefacto a su productor, y de él salen el informe, la pista `fix` y `--regenerar`. `standard-version.json` no tiene productor: lo escribe `vault_init` al crear el vault, y rehacerlo es una migración, así que `--regenerar` lo reporta en `without_producer` en vez de inventarlo. La carpeta se resuelve con `vault_io.get_vault_root()` al usarse (AP-49); hasta ahora estaba congelada en `vault-sandbox/` desde `__file__`.

En un checkout limpio la puerta solo es verde si el sandbox existe cuando corre: la sesión de pytest que hace el bootstrap también lo limpia al terminar. Por eso la CI hace el bootstrap (`tests/sandbox_fixture.py --bootstrap`) antes de la suite, y la suite ya no se adueña del runtime.

| Parámetro | Descripción |
|---|---|
| `--check` | Modo comprobación (informe sin exit code) |
| `--strict` | Exit 1 si falta o está corrupto algún artefacto |
| `--regenerar` | Ejecuta el productor de cada artefacto ausente o inválido; `ok` sale del re-check |

---

### `vault_fix_all.py`

**Regenera todos los artefactos derivados del registro en el orden correcto.** Los registros canónicos viven en Python; los JSON y documentos que se derivan de ellos se regeneran con comandos sueltos, y el orden importa: `vault_arch --sync-env` depende de `vault_entorno`, `vault_blueprint --blueprint` lee las baselines que `--freeze-fields` acaba de escribir, y `vault_doc_counts --fix` cuenta los tools del catálogo que `--sync` regenera. Un paso en orden equivocado deja derivados stale y una puerta en rojo que no se explica sola.

Es **infraestructura de mantenimiento, no una puerta**: no mide nada, solo orquesta. Cierra el loop de drift que hacía que los derivados quedaran atrás tras cada cambio.

```bash
python vault_fix_all.py            # regenera todo
python vault_fix_all.py --dry-run  # muestra el plan sin ejecutar
python vault_fix_all.py --step N   # ejecuta solo el paso N de PASOS
python vault_fix_all.py --staged   # solo los pasos con insumos en el staging (pre-commit)
```

El orden es el de `PASOS` y se lee ahí, no aquí: copiarlo es lo que dejó esta línea en «siete pasos» cuando ya eran más (AP-47). `tools_catalog` va primero porque todo lo que cuenta tools lee su JSON, `field_compat` congela la baseline que `blueprint` publica y `caras_de_norma` va al final. Un paso que falla no detiene los siguientes: el reporte lista cuáles fallaron para que se vean todos de una vez.

**`--staged` (v41.26).** Cada paso declara sus `insumos` (prefijos de ruta; `None` es siempre) y sus `salidas`. Con `--staged` se omite el paso que no tiene ningún insumo en el staging, y lo que un paso escribe cuenta como cambiado para los siguientes. Lo omitido sale en `omitted`. Es lo que corre el pre-commit: medido el 2026-10-31, los pasos completos costaban ~32 s por commit y la mitad de los commits no tocan código. Omitir no certifica nada: las puertas `rapida` del carril `dev` comprueban cada derivado. Sin git, corre todo y lo dice con `staged: false`.

---

### `vault_arch.py`

**El plano técnico del estándar.** Los 37 grupos de este README son una taxonomía para *encontrar* una tool; no son fronteras. `vault_arch` declara las que sí lo son: **nueve contextos acotados** y un shared kernel, cada uno con su lenguaje ubicuo, sus puertos publicados y lo que no cruza.

Siguiendo la regla 3 de `AGENTS.md`, el plano no es un documento: es el registro `CONTEXTS` con guard. `docs/ARQUITECTURA.md` se **deriva** de él y un test falla si el fichero publicado se queda atrás (AP-47 aplicado al propio plano).

```bash
python vault_arch.py --check --strict     # exit 1 si se cruzó una frontera nueva
python vault_arch.py --map vault_backup   # -> durabilidad
python vault_arch.py --blueprint          # regenera docs/ARQUITECTURA.md
python vault_arch.py --freeze             # recongela scripts/arch-baseline.json
```

Vigila dos deudas distintas. **Fronteras cruzadas:** un módulo que importa el módulo de otro contexto en vez de su puerto. **AP-49 — vínculo resuelto en tiempo de import:** una asignación de nivel de módulo que deriva de `VAULT_ROOT`, que deja inerte la costura `set_vault_root()` y obliga a `cli/runner.py` a aislar cada tool en un subproceso.

El grafo se reconstruye **por AST en cada ejecución**, incluidos los imports diferidos dentro de funciones: un `import vault_norms` escondido en un `try:` cruza la frontera igual que uno de cabecera. Ambas deudas arrancan congeladas y **solo pueden encoger** — un guard que exigiera cero el primer día fallaría el primer día y se desactivaría. Lo que sí es puerta dura desde el principio es que **todo módulo en disco pertenezca a un contexto**: clasificar cuesta una línea, y un módulo que ningún registro reclama no lo echa en falta nadie.

Se mide `scripts/` **y `vault/`**. Nació mirando solo el primero, con lo que el paquete que existe para imponer fronteras era el único que podía cruzarlas sin que saltara nada — pasaba por el guard de AP-49 y por ninguno más. En `vault/` la pertenencia la declara el directorio (`vault/<contexto>/`, sin registro paralelo: AP-05) y los imports relativos se resuelven a mano, porque `from ..gobernanza.x import y` cruza exactamente igual que `import vault_norms`.

#### El presupuesto de cruces (v40.27): la baseline dice cuánto, esto dice hacia dónde

`arch-baseline.json` se niega a crecer, y aun así los cruces subieron de **48 a 62 en veintiséis versiones** sin que ninguna puerta se pusiera roja. No estaba rota: ampliarla costaba teclear `--freeze`, y nadie tuvo que contestar nunca si el cruce nuevo **debía existir**.

Al preguntarlo con datos, veinte de los sesenta y dos no eran cruces. Veinticuatro iban a `vault_norms`, y veintiuno de sus veinticuatro importadores solo pedían `status_frontmatter_lines`, `compute_norm_refs` o `NORM_CATALOG` — leer una tabla constante, contado como frontera de negocio. Hasta v40.26 no se podía ver, porque el catálogo compartía fichero con el motor que lo audita. Partido, quedó con **fan-out cero**, la forma exacta de `vault_registry`: se mudó al núcleo, `compute_norm_refs` con él, y los importadores pasaron a pedirle el dato al dueño en vez de a una fachada que arrastra el motor entero. **62 → 42, cero nuevos, `off_port_total` intacto en 12.**

`PRESUPUESTO_DE_CRUCES` es lo que impide que vuelva a subir. Presupuesta el **par de contextos**, no el sitio: «Autoría depende de Gobernanza» se decide una vez, y que la ejerzan dos módulos o quince es consecuencia. Cada par declara `objetivo`:

| `objetivo` | Qué significa | Campo obligatorio |
|---|---|---|
| `permanente` | Es arquitectura. Se revisa para comprobar que el motivo **sigue siendo cierto**, no para eliminarlo | — |
| `a_eliminar` | Deuda con plazo | `fecha_limite` |
| `en_estudio` | Sospecha sin verificar de que podría no ser un cruce | `hipotesis` |

Un **par nuevo bloquea la puerta**, y sin baseline: los 21 pares se declararon al estrenar el registro, así que una baseline solo serviría para admitir el 22 sin decidir nada — el trámite que esto sustituye. La fecha vencida, en cambio, es informativa, igual que en `PRESUPUESTO_DE_GANCHOS`: un guard que se pone rojo por el calendario falla en un repo que nadie tocó, y lo primero que enseña es a mover la fecha.

`en_estudio` no es un cajón, y su primera entrada apunta al siguiente frente: **once de los cuarenta y cuatro sitios restantes van a `indices`**, siempre porque quien escribe tiene que reindexar. Queda sin verificar a propósito — `vault_tags` lleva el ledger de AP-39 y `vault_reindex` escribe, así que fan-out cero no lo tienen y el movimiento del catálogo no se les aplica tal cual.

Los nueve sitios que son `vault/<contexto>/repositorio.py` se declaran `permanente` y **se siguen contando**: cablear es el oficio de un adaptador, pero dejar de contarlo convertiría la capa de DI en un punto ciego, y esconder cableado es como se coló AP-48.

Hay **una** excepción al límite 2, declarada por nombre en `RAIZ_COMPOSICION` y no escondida en el guard: `vault/kernel/adaptadores.py`, que cablea el `VaultContext` y por tanto tiene que conocer a todos. Lo que compra es que ese conocimiento viva en un fichero en vez de repartirse por el dominio; lo que cuesta es que ese fichero hay que leerlo entero al revisarlo.

---

### `vault_noop_audit.py`

**AP-37 — no-op silencioso.** Detecta tools con side effects declarados que no exponen ningún **indicador de trabajo**: un campo cuyo valor distinga "hice N cosas" de "no hice nada". `ok: true` a secas es una afirmación no falsable.

El síntoma que originó la norma: `vault_standard_upgrade --to latest` devolvía `{"ok": true}` habiendo aplicado cero migraciones, y el bug sobrevivió versiones enteras porque su respuesta era indistinguible de un éxito real.

```bash
python vault_noop_audit.py --check            # estado de la deuda AP-37
python vault_noop_audit.py --check --strict   # exit 1 si la deuda CRECIÓ (gate de CI)
python vault_noop_audit.py --freeze           # recongela scripts/noop-baseline.json
python vault_noop_audit.py --ejecutado        # ejecuta el ejemplo de cada tool y contrasta árbol y envelope
```

**Baseline, no guard duro.** Casi todas las tools con side effects nacieron sin indicador; un guard que falla en decenas de sitios se desactiva el primer día. El conteo vivo lo da `--check`, no este README. La baseline congela la deuda conocida y solo puede **encoger**: toda tool nueva nace conforme, y la que se corrige sale de la lista y ya no puede volver a entrar. Tras saldar deuda hay que ejecutar `--freeze` para que el gate no la readmita.

---

### `vault_blame_audit.py`

**AP-51 — la tool culpa al dato de su propio fallo.** Detecta handlers amplios (`except Exception`, `except` desnudo) cuya única salida es un vacío indistinguible de un resultado legítimo: `return []`, `return {}`, `return None`, `pass`, `continue`.

El síntoma vino de ejecutar contra un vault **ajeno al estándar** (regla 7): tres tools declaraban inválidas notas que Obsidian leía sin problema. Las notas estaban bien; el criterio que las medía, no. AP-44 cubre la mitad de arriba —verificar con el criterio del consumidor—; esta cubre la de abajo, que es cómo un fallo propio acaba pareciendo un dato malo:

```python
try:
    fm = read_frontmatter(p) or {}
except Exception:
    return []          # <- el llamante lee "esta nota no tiene aliases"
```

El informe que agregue ese `[]` dirá que N notas carecen de aliases, y no será cierto: es que no se pudieron leer. **No es lo mismo "no hay" que "no pude mirar".**

```bash
python vault_blame_audit.py --check            # estado de la deuda AP-51
python vault_blame_audit.py --check --strict   # exit 1 si la deuda CRECIÓ (gate de CI)
python vault_blame_audit.py --freeze           # recongela scripts/blame-baseline.json
```

**Capturar amplio no infringe; capturar amplio y callarse, sí.** Devolver `ok: false` con el error es correcto: el llamante recibe la mala noticia y decide. Capturar `FileNotFoundError` tampoco infringe — es un criterio, el autor sabe qué tolera y por qué.

**Baseline, no guard duro,** por la misma razón que AP-37: la primera medición encontró deuda en decenas de módulos, y un guard que falla ahí se desactiva el primer día. El conteo vivo lo da `--check`, no este README. La clave de la baseline es el **sitio** y no un contador por módulo, porque una baseline por conteo se "salda" arreglando un sitio y estrenando otro — que es justo la regresión que este audit existe para ver.

Desde v40.6 ese sitio se identifica por **firma** (`módulo::función::hash del código normalizado`) y no por `módulo:línea`. El índice por línea convertía cualquier desplazamiento en deuda nueva: insertar diez líneas de comentario encima reportaba cuatro sitios nuevos y cuatro resueltos, y saldar deuda exigía verificar tres condiciones a mano antes de cada `--freeze`. Falló tres veces en una semana. El hash sale de `ast.unparse`, así que comentarios, sangrado y posición desaparecen antes de hashearse: mover un handler ya no lo reporta, cambiar su cuerpo sí. Ver `AGENTS.md §Trabajar con las baselines`.

**Se mide por AST, no por texto,** y no es un detalle de implementación: un detector que buscara la cadena `except Exception` contaría los que están en comentarios y no distinguiría un handler que devuelve `[]` de uno que devuelve `ok: false`, que es toda la distinción que la norma sostiene. La primera versión del detector lo aprendió a su costa: midió 101 sitios porque clasificaba `except yaml.YAMLError` como captura amplia —son `ast.Attribute`, no `ast.Name`, y caían en la rama del `except` desnudo—, contando como infracción justo las capturas más precisas del repo. Quince falsos positivos, y el error era el de AP-44 cometido dentro del guard.

---

### `vault_error_contract.py`

**AP-52 — el error se emite fuera del contrato del catálogo.**

```bash
python vault_error_contract.py --check           # sitios fuera de contrato
python vault_error_contract.py --check --strict  # exit 1 si la deuda CRECIÓ
python vault_error_contract.py --freeze          # recongela tras saldar deuda
```

Salió de la caracterización maliciosa: invocar las 94 tools de forma malformada y mirar **cómo** fallan, no si fallan. El grueso estaba limpio —92/92 rechazan un flag desconocido, 45/45 de las que declaran `required_args` rechazan la invocación vacía— y el hallazgo estaba en la forma del envelope cuando fallaba bien:

```bash
$ python vault_merge.py
{"ok": false, "error": "action='merge' requires --source"}
```

La frase es correcta; el contrato, no. `emit_error` construye el envelope desde `ERROR_CATALOG` con `error_code`, `category`, `severity`, `recovery` y `timestamp`; el escrito a mano no trae ninguno de los cinco. Y el consumidor no lee la frase: **decide por el código**. El servidor MCP y `cli/` miran `error_code` y `recovery.action` para decidir si reintentan, abortan o piden permiso. Sin ellos, un fallo con recuperación conocida llega opaco, y lo único que le queda al agente es adivinar — o parsear el mensaje con un regex, atando su lógica a una cadena que nadie considera contrato.

Es AP-05 sobre el contrato de error, y AP-51 vista desde el otro lado: allí el fallo se disfrazaba de dato; aquí llega honestamente como fallo, pero desnudo de todo lo que lo hace accionable.

**Baseline: 158 sitios en 58 módulos al empezar, y solo puede encoger.** Misma razón que AP-37 —que empezó en 55 y llegó a 0— y que AP-51: un guard que falla en 158 sitios se desactiva el primer día.

**Deuda saldada en v40.6: la baseline está en cero**, y a partir de aquí el guard es duro — cualquier envelope de error nuevo construido a mano rompe la puerta. Los 110 sitios que quedaban tras las rondas anteriores cayeron en tres familias, y ninguna necesitó inventar nada: valor fuera de un vocabulario cerrado (`INVALID_VALUE`), JSON malformado en un argumento de la CLI (`ARG_JSON_INVALID`) y recurso que no existe (`FILE_NOT_FOUND`, `FOLDER_NOT_FOUND`, `NOTE_NOT_FOUND`, `INDEX_NOT_FOUND`). Los tres códigos nuevos existen porque forzar los que ya había daba un `recovery` equivocado: `JSON_PARSE_ERROR` recomienda `vault_reindex`, que no arregla un JSON que se escribió mal en la línea de comandos.

**Lo que no se convirtió, se declaró.** `EXENCIONES` lista los sitios que **tienen la forma** de un envelope de error de tool sin serlo: las filas del informe de `vault_smoke.run_one` —el dato que la tool produce cuando funciona, no su fallo— y los cuerpos de respuesta de `TokenHandler`, donde el contrato es el código de estado HTTP. Convertirlos habría roto al consumidor en nombre de cumplir la norma, que es peor que la deuda.

La exención se declara por `módulo::función` con motivo escrito, nunca por módulo entero. Eximir `vault_smoke` completo era más cómodo y se habría llevado por delante `vault_smoke.freeze`, cuyo `{"ok": False, …}` sí es el fallo de la tool. Hay tests que fijan las tres cosas: que ese sitio no esté exento, que cada exención siga apuntando a una función que existe —una exención muerta es una puerta abierta que nadie vigila— y que ninguna se declare sin motivo.

Donde el envelope llevaba claves útiles junto al error (`categories`, `fixes`, `suggestion`, `hint`, `path`, `detail`, `results`) se conservan **fuera** de `emit_error`, para no romper a quien ya las leía. Lo que cambia para el consumidor es que ahora hay `error_code` por donde decidir; lo que era `error: "invalid_folder"` —un código inventado en el sitio— pasa a `error_code: "INVALID_FOLDER"` del catálogo, con su `detail` intacto.

**Mide forma, no flujo.** Un `dict` con `ok: False` y pinta de envelope que no lleva `error_code`. No sigue el valor hasta stdout: eso exige análisis de flujo, y uno a medias produce falsos negativos silenciosos, que es peor que un falso positivo visible. La consecuencia se declara en vez de esconderse — algunos sitios contados son envelopes internos que nunca se imprimen. Están en la baseline, no bloquean, y quien salde su módulo los verá y decidirá.

---

### `vault_foreign_check.py`

**La regla 7, ejecutable.** Contrasta las medidas del estándar contra un vault **ajeno**, en solo lectura.

```bash
python vault_foreign_check.py --root "D:/vaults/notas"                    # el contraste
python vault_foreign_check.py --root "D:/vaults/notas" --report inf.json  # informe fuera del vault
python vault_foreign_check.py --self-test                                 # verifica sus negativas
```

**Es la única tool del estándar sin destino por defecto, y es deliberado.** Todas las demás autodetectan el vault y acaban en `vault-sandbox/`. Ésta no puede: `vault-sandbox/` lo genera este repo y comparte los supuestos de las medidas, así que un contraste contra él devuelve verde precisamente en el caso que existe para detectar. Sin `--root` falla diciendo qué le falta, y rechaza **cualquier** raíz dentro del repositorio.

**Solo lectura, sin excepciones.** Ni backups, ni índices, ni traces: el destino puede ser el vault de trabajo de alguien, y una tool de diagnóstico que modifica lo que diagnostica no es una tool de diagnóstico. El informe sale por stdout o al fichero de `--report`, que se rechaza si cae dentro del vault medido.

**Mide con el criterio del consumidor (AP-44):** el frontmatter con `yaml.safe_load`; los wikilinks por nombre de fichero y `aliases:`, nunca por `title:`, que Obsidian no mira; el texto probado contra cuatro encodings antes de declarar nada ilegible. Y todo recuento separa el cero medido del cero por fallo de lectura (AP-51) — un vault ajeno es justo donde esa distinción se cobra, porque la mayoría de los "defectos" que un estándar cree ver en material de fuera son su propio criterio fallando.

**No emite veredicto de salud, a propósito.** Un `score` invitaría a comparar vaults; lo que mide es si *nuestras* medidas sobreviven a material que no generamos. Una anomalía alta es antes sospechosa del criterio que del dato.

**El primer contraste real ya pagó la tool.** 317 notas de un vault consumidor: una con frontmatter que YAML no parsea. La causa no estaba en el vault sino en cómo el estándar escribe el título — siete sitios componían `title:` concatenando texto fuera de las comillas, y bastaba un `:` en un nombre de proyecto para romper el bloque entero (`vault_project_overview` lo rompía siempre: su título es literalmente `Overview: <proyecto>`). `vault-sandbox/` no podía exhibirlo, porque ninguno de sus nombres lleva `:`.

**El truncado es presentación, y hasta v40.24 se había colado en el dato.** `wikilinks_unresolved_sample` corta a veinte para que stdout siga cabiendo en una terminal, y `--report` escribía a fichero ese **mismo dict recortado**, donde no hay ninguna razón para cortar nada. Con 221 enlaces sin resolver en un vault ajeno real, eso significaba que al dueño no se le podía entregar la lista que necesita para arreglarlos — que es la única acción que el hallazgo desbloquea, porque repararlos no es decisión del estándar. Desde v40.25 el fichero lleva `wikilinks_unresolved_all` entera, stdout sigue con la muestra, y la muestra **dice cuántos quedaron fuera y dónde están**: una lista recortada en silencio se lee como la lista completa.

`--self-test` verifica las cuatro negativas sin necesitar un vault ajeno, y **no sustituye al contraste**: lo dice en su propio `hint`. La regla 7 solo se cumple ejecutando contra material de fuera.

---

### `vault_gate.py`

**La puerta única.** Corre todas las puertas de cierre y agrega el veredicto en un solo envelope.

```bash
python vault_gate.py            # corre todas
python vault_gate.py --strict   # exit 1 si alguna falla (gate de CI)
python vault_gate.py --list     # qué mide cada puerta y cómo se arregla
python vault_gate.py --check-doc  # el checklist de AGENTS.md vs. el registro
python vault_gate.py --fix-doc    # regenera el checklist y docs/PUERTAS.md
```

El problema que resuelve no es de comodidad. Las puertas estaban repartidas en un checklist de prosa, y una lista en prosa falla de tres maneras que ya se cobraron su precio aquí: **nadie sabe cuántas son** —se decía "las siete" mientras el checklist tenía ocho ítems y la práctica corría seis—; **añadir una puerta no la pone en circulación**, porque un guard que nadie añade al checklist no corre, que es AP-42 aplicado a las propias puertas; y **correrlas a mano las corre a medias**, porque el comando que se saltea siempre es el más lento.

**La lista canónica vive en el registro `PUERTAS`, no en el doc,** y `--check-doc` verifica que el checklist de `AGENTS.md` las cite todas. El orden es el del estándar —registro canónico primero, doc después, guard que falla si divergen—; al revés sería AP-50 estrenada en la misma versión que la declara. Si una puerta falta en el checklist, se añade al checklist: el registro manda.

**Desde v40.16 el checklist no se escribe, se genera.** Cada puerta llevaba en `AGENTS.md` su propio párrafo a mano —dieciséis descripciones de lo que `mide` y `fix` ya decían—, que es una segunda fuente de verdad (AP-05) y envejece en la dirección cómoda: el registro cambia y la prosa se queda. Ahora el bloque vive entre marcas, lo escribe `--fix-doc` y `--check-doc` compara literalmente; comprobar solo que el nombre del script aparezca dejaba pasar justo esa deriva. El **porqué** de cada puerta vive en el docstring de su tool, y desde v41.11 `docs/PUERTAS.md` lo publica derivado de ahí: resumen y primer párrafo del docstring —el del dueño si el script es un alias (ADR-0002)— y las normas que cita, enlazadas a su `porque.md`. El mismo `--fix-doc` lo regenera y `--check-doc` falla (`reasons_drift`) si se edita a mano: el porqué se corrige en el docstring.

**No reimplementa nada y no baja el enforcement de ninguna norma** (regla 5). Cada puerta corre como subproceso con su propio exit code y su propio envelope, y esta tool solo agrega. Mirar los datos por su cuenta la convertiría en una segunda fuente de verdad sobre el estado del repo (AP-05) y la haría medir con su criterio en vez del de la puerta (AP-44).

**No sustituye a `pytest`.** La suite es lenta y estas son rápidas: correrlas antes ahorra el ciclo largo cuando algo evidente está roto, pero verde aquí no es verde allí, y el envelope lo dice en su propio `hint` para que no haya que acordarse.

El campo `fix` de cada puerta distingue lo que se arregla solo —un artefacto derivado que solo hay que regenerar— de lo que exige decisión. Es lo que se lee cuando algo se pone en rojo a las once de la noche.

---

### `vault_smoke.py`

**AP-42 — tool publicada sin haberse ejecutado nunca.** `--help` demuestra que el `argparse` se construye. No demuestra que el módulo importe sus dependencias, ni que el ejemplo documentado sea aceptado por la CLI, ni que la salida sea el JSON que el contrato promete.

Ejecuta el `example` del catálogo de cada tool contra una **copia desechable** del vault de pruebas y exige tres cosas, deliberadamente pocas: que termine, que su salida sea JSON y que ese JSON tenga `ok`.

```bash
python vault_smoke.py --check              # barrido completo sobre el catálogo
python vault_smoke.py --check --strict     # exit 1 si la deuda CRECIÓ (gate de CI)
python vault_smoke.py --tool vault_write   # una sola tool
python vault_smoke.py --freeze             # recongela scripts/smoke-baseline.json
```

**Un `ok: false` bien formado aprueba.** El ejemplo apunta a rutas que el sandbox no tiene, y rechazarlas educadamente *es* el contrato. Lo que se persigue es el fallo mudo: el traceback, el stdout vacío, el cuelgue.

**La primera medición encontró 41 de 87 tools fallando** — 36 porque el ejemplo documentado usaba flags que la propia CLI rechazaba, que es AP-40 trasladado a la superficie de documentación, y el resto por contrato de salida o por comillas sin cerrar en el `example`. Todas quedaron corregidas, así que la baseline nació en **0** y la norma es un guard duro desde el primer día, sin deuda que readmitir.

Las tools sin invocación posible (un servicio HTTP que por diseño no retorna) se declaran en `SIN_SMOKE` **con su motivo**. Una exención silenciosa sería el mismo fallo que la norma persigue.

---

### `vault_toolkit_audit.py`

**El paso que sigue al smoke.** AP‑42 mide que la herramienta corre una vez; esta tool mide que el ejemplo documentado **ejercita la función declarada**, ejecutando **todas** las líneas `python` del `example` —incluida la de escritura, que el smoke no corre— contra copia desechable del vault de pruebas:

| Cheque | Qué mide | De quién es el criterio |
|---|---|---|
| C0 superficie | el ejemplo se parte como argv; las tools sin script propio (runtime node, servicio) salen declaradas, no silenciosas | `vault_smoke.invocations` |
| C1 cobertura | una tool que declara side effects y cuyo ejemplo entero es de solo lectura (`--list`, `--check`, `--dry-run`…) | propio |
| C2 ejecución | envelope con `ok`, contraste con `declared_returns`, y el exit code: `ok: true` con exit ≠ 0 | `vault_smoke._contrato_de` / AP‑37 |
| C3 idempotencia | dos corridas **sobre la misma copia**: si la tool declara `unchanged` y la segunda reescribe | `vault.kernel.ledger._NO_ES_TRABAJO` |
| C4 paridad CLI↔MCP | delegada: `check_params`/`check_sync` repartidos por tool (AP‑57, sin copiar el criterio) | `vault_mcp_catalog` |
| C5 degradación | sin su `VOAS_*`: debe explicar ('ok:false' con motivo), no reventar | propio, patrón declarado |

```bash
python vault_toolkit_audit.py --tools vault_voice      # un caso puntual
python vault_toolkit_audit.py --grupo 35               # una ola
python vault_toolkit_audit.py --todo                   # el barrido completo
python vault_toolkit_audit.py --check --strict         # el gate de cierre (exit 1 con deuda nueva)
python vault_toolkit_audit.py --freeze                 # recongela la baseline tras las rondas de fixes
python vault_toolkit_audit.py --doc                    # regenera docs/auditorias/auditoria-toolkit.md
```

Del veredicto solo `DEFECTO` entra en `scripts/toolkit-audit-baseline.json`, que **solo puede encoger**: crecer exige `--freeze --admitir-nuevos` y el envelope lista lo admitido. Las exenciones (`NO-VERIFICABLE`) se declaran con su motivo; el informe es derivado —`--doc` desde `scripts/toolkit-audit-last.json`— y `--doc` falla si el last‑run es más viejo que el registro (AP‑47). Ese last‑run es la foto del último barrido completo: una corrida con `--tools` o `--grupo` que no cubre el catálogo escribe en `scripts/toolkit-audit-last-parcial.json` (ignorado por git), y `--doc --parcial` publica desde ahí. El alcance por defecto está acotado porque cada línea paga una copia del sandbox: el barrido entero se pide con `--todo`, y ese precio lo paga quien decide.

---

### `vault_voice.py`

**AP-43 — norma sin refuerzo en el punto de uso.** El catálogo de normas está completo, versionado y con guards, y aun así el agente que documenta el vault no lo tiene delante mientras trabaja: se entera de que una norma existe cuando la incumple, y solo si es una de las que previenen en vez de una de las que se limitan a detectar en un audit que puede no correrse nunca.

`vault_errors.wrap_main` —el único punto por el que ya pasa la salida de todas las tools— añade a cada resultado un bloque **`vault_says`** derivado de `NORM_CATALOG` y del estado real de esa llamada:

```json
"vault_says": {
  "moment": "wrote",
  "message": "Acabas de cambiar lo que soy. 4 notas en disco, y eso queda en mi historial. Recuerda AP-14 — Wiki-links rotos o vacíos: ...",
  "focus": "AP-14",
  "norms": ["AP-11 — ...", "AP-41 — ...", "..."],
  "next": "python scripts/vault_norms.py --audit"
}
```

Tres momentos, y el vault habla de lo que acaba de pasar, no de una regla abstracta:

| `moment` | Cuándo | Qué refuerza |
|---|---|---|
| `blocked` | una norma frenó la llamada | esa norma exacta, y que el rechazo *es* la norma funcionando |
| `wrote` | hubo escrituras (ledger AP-37) | cuántas notas cambiaron y qué mirar después |
| `read` | no cambió nada | una norma de la tool, rotando, con su señal de incumplimiento |

El foco **rota** entre las normas que gobiernan esa tool: repetir siempre la misma la vuelve invisible a la segunda semana.

```bash
python vault_voice.py --tool vault_write   # las 17 normas que gobiernan la escritura
python vault_voice.py --coverage           # normas que NINGUNA tool pronuncia
```

`VAULT_VOICE=0` silencia el bloque; `VAULT_VOICE=verbose` añade descripción, señal y prevención de cada norma. Un fallo de la voz nunca puede romper una tool: se traga y la tool responde igual.

**Por qué vive en `wrap_main` y no en cada tool.** Una capa de refuerzo que hubiera que invocar tool por tool sería exactamente el registro-que-nadie-consume que esta norma existe para evitar — el fallo característico de este repo. `--coverage` cierra el círculo por el otro lado: una norma sin `tools_enforcing` ni `tools_detecting` no se pronuncia jamás, y el audit la nombra.

---

### `vault_servicio.py`

**El pilar.** Este repo tenía diez registros canónicos —`CONTEXTS`, `NORM_CATALOG`, `FUNDAMENTALS`, `GROUPS`, `VOCABULARIOS`, `PUERTAS`, `STATUS_VOCAB`, `LIFECYCLE_REGISTRY`, el `tool-spec.json` y la tabla de entorno— y ninguno decía **para qué**. Se podía responder «esta tool, ¿en qué contexto vive?» y «esta norma, ¿qué severidad tiene?», pero no «esta tool, ¿a qué servicio sirve?». Sin esa respuesta una tool nueva no tiene contra qué justificarse, y el catálogo crece por acumulación.

Dos registros: `SERVICIO` —memoria documental persistente, auditable y gobernada para agentes LLM, sin base de datos, sin embeddings y sin servicio externo— y `CAPACIDADES`, que dice qué grupos del catálogo lo realizan. De aquí salen las capas 1 y 2 del plano de `vault_blueprint`.

```bash
python vault_servicio.py --list            # servicio, restricciones y capacidades
python vault_servicio.py --trace           # una fila por tool: grupo → capacidad → servicio
python vault_servicio.py --check --strict
python vault_servicio.py --doc                # regenera docs/GOBIERNO.md (el mapa de la gobernanza)  # la trazabilidad, sin eslabón roto
```

**Trazabilidad exigida, que es lo que lo hace registro y no prosa:** todo grupo pertenece a exactamente una capacidad, ninguna capacidad reclama un grupo inexistente, ningún grupo está en dos, toda capacidad tiene al menos una tool viva y toda capacidad sirve a un servicio declarado. **Sin baseline**: se mide cero al declararla porque los 37 grupos se clasifican en la misma tanda, y una baseline aquí permitiría añadir un grupo sin decidir a qué sirve — justo el vacío que la tool cierra. Los `group_id` salen de `mapa_de_grupos()`; no hay una numeración propia.

**Por qué son tres capacidades y no dos.** `AGENTS.md` declara dos ejes —*escritura → gobernanza* (grupos 1–33) y *consulta → contexto* (Grupo 34)—, y al clasificar los 37 grupos contra esa prosa aparecieron dos desajustes que no se pueden tapar sin mentir en el registro:

| Desajuste | Qué se midió |
|---|---|
| Grupo 35 (Normas, 14 tools) | Gobierna **el estándar**, no el vault de nadie: `vault_gate`, `vault_doc_sync`, `vault_arch`, `vault_changelog_check` y los tres audits con baseline no tocan una nota. Es una tercera capacidad, `gobernanza_del_estandar`, que existía desde la primera puerta y no tenía nombre |
| Grupo 26 (Tokens) | Cae en el rango 1–33 del primer eje, pero sus tres tools viven en el contexto `consulta` y existen para que el paquete de contexto quepa en la ventana. El rango es cronológico, no clasificatorio |

Forzar esas 17 tools al eje que no sirven habría sido el mismo fallo que la tool existe para evitar. El registro manda y la prosa se corrige.

**La wheel de producto sale de aquí (v40.34).** La capacidad `gobernanza_del_estandar` mide este repo: sin sus baselines, su manifiesto y su `git`, en la instalación de un tercero no tiene sobre qué actuar, y hasta v40.34 viajaba entera en la wheel. Ahora se queda fuera, y la lista no se escribe a mano:

```bash
python vault_servicio.py --wheel-sync      # regenera empaquetado/fuera-de-la-wheel.json desde CAPACIDADES
```

El hook `empaquetado/construir.py` (declarado en `[tool.setuptools.cmdclass]`) lee ese JSON con solo stdlib —el build aislado no tiene PyYAML ni este repo en `sys.path`— y omite esos módulos de `vault_toolkit._impl`. `--check` añade la invariante 11: el volcado coincide con la derivación, y ningún módulo que sí viaja importa uno excluido salvo dentro de un `try` que capture `ImportError` (una degradación declarada, como `vault_norms_engine` con `vault_smoke`). `tests/clean_install_gate.py` lo comprueba en la wheel real.

---

### `vault_blueprint.py`

**El plano de construcción.** Once registros canónicos —`SERVICIO`, `CAPACIDADES`, `CONTEXTS`, `NORM_CATALOG`, `FUNDAMENTALS`, `GROUPS`/`TOOLS_CATALOG`, `VOCABULARIOS`, `PUERTAS`, `STATUS_VOCAB`, `LIFECYCLE_REGISTRY` y el `tool-spec.json`— repartidos en diez módulos, y nada que los atara. Se podía responder cualquier pregunta *dentro* de un registro y ninguna que cruzara dos: «esta tool, ¿a qué servicio sirve?», «esta norma, ¿qué puerta la hace cumplir y qué test la muerde?».

```bash
python vault_blueprint.py --blueprint       # regenera docs/BLUEPRINT.md
python vault_blueprint.py --check --strict  # el plano vs. los registros (puerta 13)
python vault_blueprint.py --layers          # las 7 capas en JSON, sin escribir nada
python vault_blueprint.py --freeze          # congela la deuda de la capa 4
```

| Capa | Deriva de | Guard |
|---|---|---|
| 1 Servicio de negocio | `vault_servicio.SERVICIO` | — |
| 2 Capacidades → grupos | `CAPACIDADES` + `mapa_de_grupos()` | grupo huérfano = fallo |
| 3 Contextos → puertos | `vault_arch.CONTEXTS` | reusa `puertos_rotos()` |
| 4 Normas → puertas → tests | `NORM_CATALOG` + `PUERTAS` + `tests/` | **baseline que solo encoge** |
| 5 Tools → grupos → contrato | `TOOLS_CATALOG` + `tool-spec.json` | reusa `check_contracts()` |
| 6 Trazabilidad tool→capacidad→servicio | las anteriores | eslabón roto = fallo |
| 7 Deuda viva | `DEUDA_DECLARADA` + las baselines | informativa |

**El papelito manda porque lo escribe el código.** `docs/BLUEPRINT.md` es derivado y `--check` falla si diverge del registro: editarlo a mano no cambia nada y además rompe la puerta. Es la única forma de tener a la vez «fuente de verdad única en un documento» y la regla 3 —registro primero, doc después—, cuya nota advierte que documentar sin código ejecutable «es el fallo histórico que el estándar ya cometió una vez». Ni la deuda declarada se escapa: vive en el registro `DEUDA_DECLARADA` del módulo, porque una lista de deuda tecleada en un documento derivado se queda quieta el día que la deuda se salda, y entonces el plano miente en la dirección cómoda.

**Por qué solo la capa 4 tiene baseline.** Las otras seis se midieron en cero el día que se declararon: sus datos ya existían y solo faltaba atarlos. La capa 4 no — al cruzar `NORM_CATALOG` con `PUERTAS` y con `tests/` por primera vez aparecieron **16 normas sin puerta ni test**. Exigir cero el primer día habría hecho nacer la puerta en rojo, y una puerta en rojo se desactiva. `--freeze` se niega a congelar deuda sin precedente (`DEBT_WOULD_GROW`) salvo con `--admitir-nuevos`, que además la lista en el envelope.

**No reimplementa ningún guard.** Los puertos rotos los dice `vault_arch.puertos_rotos()`, los contratos `vault_mcp_catalog.check_contracts()` y la trazabilidad `vault_servicio.check()`. Un plano que midiera por su cuenta sería una segunda fuente de verdad sobre el repo (AP-05) midiendo con criterio propio (AP-44) — y `docs/ARQUITECTURA.md` no se absorbe: son dos documentos con dos sujetos, y fundirlos habría hecho uno solo que nadie regenera.

---

### `vault_norms_coherence.py`

**El catálogo de normas se certificaba a sí mismo (AP-55).** `NORM_CATALOG` declara, norma a norma, qué tools la hacen cumplir y cuáles la detectan. Los dos campos se escriben a mano y nada los cruzaba con lo que las tools hacen. Lo caro no era la lista: el guard que existía para detectar normas mudas —`vault_voice.coverage()`, el guard de AP-43— comprueba que una norma tenga `tools_enforcing` o `tools_detecting` **leyendo `tools_enforcing` y `tools_detecting`**. Verifica el catálogo contra el catálogo, así que daba verde sobre 47 afirmaciones que ningún módulo respalda y era estructuralmente incapaz de verlas. AP-44 cometido dentro del guard, por tercera vez en tres sitios distintos.

```bash
python vault_norms_coherence.py --check           # las cinco medidas
python vault_norms_coherence.py --check --strict  # exit 1 si algo falla (puerta 14)
python vault_norms_coherence.py --freeze          # recongela la baseline de C2
python vault_norms_coherence.py --disparos        # R5: qué normas toca revisar y por qué
```

| Medida | Qué cruza | Estado al declararla |
|---|---|---|
| C1 enforcer resoluble | `tools_*` ↔ `mapa_de_grupos()` y `scripts/` | 54 valores corregidos → 0 |
| C2 la afirmación tiene traza | `tools_*` ↔ el código del módulo | 47, **baseline que solo encoge** |
| C3 enforcement ↔ campos | `enforcement` ↔ `tools_*` no vacíos | 0 |
| C4 severidad ↔ penalización | `severity` ↔ `vault_audit.PENALIZACIONES` | 1 (AP-22) → 0 |
| C5 distinción recíproca | `distinguido_de` ↔ `distinguido_de` | 0 |

**La traza no demuestra enforcement, y no se presenta como si lo hiciera.** `vault_write` podría rechazar AP-12 sin escribir nunca la cadena `"AP-12"`. Lo que C2 demuestra es lo contrario, que es lo verificable: si el código no nombra la norma en ninguna parte, nadie puede seguir la afirmación hasta el sitio que la cumple. Un guard que prometiera medir enforcement real sería justo la afirmación no falsable que AP-37 persigue. Las 47 se saldan de dos formas honestas —que el código nombre la norma donde la aplica, o que el catálogo retire la cobertura que no tiene—; ampliar la baseline es la tercera y no lo es.

**Lo que destapó C4.** AP-22 se declaraba `critical` mientras `vault_audit` la penalizaba con 2 puntos por unidad y tope 5, frente a los 5 y tope 15 de AP-24, que el catálogo llamaba `high`. Seis versiones con los dos registros invertidos. Manda el que se ejecuta (regla 3): AP-22 pasa a `medium`. El criterio se estrechó dos veces al medirlo — primero a la misma `familia` del healthIndex, después a exigir la inversión en **las dos** medidas del peso, porque AP-14 (`critical`, 2/unidad, tope 20) invierte una y no la otra y eso es una ponderación deliberada, no una contradicción.

**Lo que C5 no hace, dicho en voz alta.** No descubre por su cuenta qué dos normas se solapan. Tres borradores lo intentaron y los tres devolvían decenas de pares de `vault_audit` y `vault_write` consigo mismos: son los orquestadores y acumulan todas las normas del informe porque lo arman entero, no porque duden entre dos. C5 verifica la distinción **una vez que alguien la declara**, y exige que sea recíproca: si solo la declara A, quien llegue leyendo B no ve la diferencia. Los borradores quedan en el módulo sin llamar, como registro de lo intentado.

**Siete enforcers no son tools, y se admiten.** `vault_io.atomic_write_text` y `vault_io.assert_within_vault` son los helpers donde AP-46 y AP-36 se cumplen de verdad; `vault_errors` es donde vive el contrato de AP-43; `vault_mcp_catalog` es meta-toolkit que el catálogo MCP no se expone a sí mismo. Se verifican —módulo en `scripts/`, símbolo definido allí— y se publican aparte en `non_catalog_enforcers`. Obligarles a nombrar una tool solo conseguiría una afirmación que resuelve y es falsa.

**`--disparos`: qué normas toca revisar (R5).** El registro de gestión de R4 (`vault_norms_catalog.gestion_de_normas`) dice cuándo se revisó cada norma; esto dice cuáles toca revisar ya. Dos disparos, decidibles sin interpretar: la cadencia vencida (`cadencia`) y un fichero de una tool que sostiene la norma —la aplica, la detecta, la sigue o la sana (`tools_healing`)— cambiado en git después de `revisado_en` (`codigo`). El segundo no dice que la norma sea falsa: dice que nadie la ha vuelto a leer contra ese código. Una tool cuya fecha no se puede medir sale en `codigo_sin_medir` en vez de contar como «sin cambios» (AP-60). Disparar no es fallar: ninguna puerta mira esta lista, y se salda revisando la norma y poniendo la fecha del día en su `norma.py`.

### `vault_criterios.py`

**Un criterio con dueño, reimplementado en la medida (AP-57).** v40.12 arregló cuatro defectos de `vault_foreign_check` en una sola tanda, y los cuatro tenían la misma forma: **el registro canónico existía y la tool no lo consultaba**. Instantáneas congeladas contadas como notas; documentación del estándar contada como enlaces rotos; wikilinks dentro de un fence contados como enlaces; destinos con carpeta resueltos por basename. La regla 4 pide norma, no cuatro parches.

```bash
python vault_criterios.py --check                    # las copias que hay
python vault_criterios.py --check --strict           # exit 1 si hay copias nuevas (puerta 15)
python vault_criterios.py --freeze                   # baseline; solo puede encoger
python vault_criterios.py --freeze --admitir-nuevos  # congela deuda nueva, y la lista
```

| Criterio | Dueño | Cómo se consulta |
|---|---|---|
| qué es una instantánea congelada | `vault_io` | `is_snapshot_path` |
| qué es documentación del estándar | `vault_audit` | `es_documentacion_del_estandar` |
| qué es código y no un enlace | `vault_lib` | `strip_code_blocks` |

**No es AP-50.** AP-50 mira datos duplicados —vocabularios, defaults de entorno, patrones regex—: dos copias que divergen se ven al compararlas, porque hay algo que leer. Un criterio vive enterrado en un `if`, no hay dato que comparar, y la divergencia solo aparece por el resultado equivocado. El defecto de resolución por basename ponía la medida **verde** justo donde Obsidian pinta el enlace roto — 13 de 16 en el vault de control.

**Lo que encontró el primer día.** `vault_graph_fix` llevaba su propio `skip_set` de instantáneas, ya divergido de `vault_io.SNAPSHOT_DIRS`. Esa tool **escribe**: la divergencia no inflaba un número, reparaba dentro de una instantánea congelada, que es precisamente dejar de serlo.

**El límite, dicho antes de que nadie se apoye en él.** La detección es sintáctica: mira si un módulo que clasifica notas —los que escriben el literal `"*.md"`— reescribe la constante distintiva del dueño sin importar su símbolo. No hay forma general de decidir si dos funciones calculan lo mismo, así que un módulo puede reimplementar un criterio sin repetir ninguna constante y esta tool no lo verá. **Verde no significa que no haya copias**: significa que no hay copias de la forma que sabemos reconocer. Es lo que da un linter, y es preferible a no mirar.

La precondición del `"*.md"` no es cosmética: sin ella el detector marcaba a `vault_restore` por nombrar `vault-backups` —restaurar de ahí *es* su trabajo— y a `vault_norms` por nombrar el manifiesto, que edita. Un guard con ruido deja de leerse.

**Dos criterios con dueño que NO están en el registro, y por qué.** v40.14 promovió a `vault_lib` la resolución de un wikilink (`resolver_destino_wikilink`) y el índice de destinos que resuelven (`indice_de_destinos`). Registrarlos exigía darles señales, y las suyas serían `"|"`, `"#"` y `"aliases"` — que media docena de módulos escribe por motivos legítimos. El intento se hizo: **10 hallazgos nuevos, todos falsos.** Una señal que no distingue no es una señal, y congelarlos en la baseline habría sido comprar el verde con ruido, que es justo lo que la precondición del `"*.md"` existe para evitar. Tienen dueño y sus consumidores lo importan; lo que no tienen es forma sintáctica de vigilarlo. El límite está escrito en el docstring y fijado por un test, porque declararlo es más honesto que fingir una señal.

### `vault_ciclos.py`

**El ciclo que se esquiva metiendo el import dentro de una función (AP-58).** Este repo declaraba **cero ciclos de importación**, y era verdad: leyendo solo los `import` de nivel de módulo, no hay ninguno. El cero estaba fabricado por **92 imports diferidos repartidos en 40 módulos** — el rompe-ciclos manual, aplicado tantas veces que dejó de ser una excepción y pasó a ser la arquitectura, sin que nadie lo decidiera.

```bash
python vault_ciclos.py --check                    # componentes y aristas diferidas
python vault_ciclos.py --check --strict           # exit 1 si hay un ciclo diferido nuevo (puerta 17)
python vault_ciclos.py --freeze                   # baseline; solo puede encoger
python vault_ciclos.py --freeze --admitir-nuevos  # congela deuda nueva, y la lista
```

**Lo que aparece al contar esas aristas** (medido en v40.17):

| Medida | Solo nivel de módulo | Contando las diferidas |
|---|---|---|
| componentes fuertemente conexos | 0 | 2 |
| el mayor | — | **14 módulos**, el núcleo entero |

Ese componente de 14 es lo que hacía que `vault_errors_trace` —un escritor de trazas de bajo nivel— importase `vault_io` entero para tres símbolos, y lo que obliga a `cli/runner.py` a aislar cada tool en un subproceso para que dos raíces no se contaminen. El daño no es el arranque: es que **la dirección de la dependencia deja de ser una decisión revisable**, porque un ciclo escondido no se discute en revisión — no aparece en ninguna medida.

**Solo 30 de las 92 son deuda, y esa resta es el diseño.** Un import se difiere también por coste de arranque, por dependencia opcional o porque solo hace falta en una rama rara. Deuda es el que **esquiva un ciclo**: aquel cuyo destino puede volver al origen siguiendo el grafo completo. Los otros 62 se publican como `deferred_benign` sin congelarse. Congelar las 92 daba un número mayor y una señal peor: una baseline llena de aristas benignas es una baseline que nadie revisa, y el día que entre una importante no se distinguirá del ruido.

**Cómo se salda.** Invirtiendo la dependencia — el módulo de bajo nivel deja de pedirle el módulo entero al de alto y recibe lo que necesita. El corte de v40.17 lo hizo una vez: `vault_raiz`, `vault_fs` y `vault_ledger` salieron de `vault_io` como hojas, `vault_errors_trace` pasó a pedir el mecanismo (`escritura_atomica` con `guarda_secretos`) en vez de la política entera, y el componente bajó de 15 a 14. **Subir el import a nivel de módulo no lo arregla**: solo hace que Python lo denuncie al arrancar.

**El límite, dicho antes de que nadie se apoye en el verde.** Mide el grafo **estático** de módulos de `scripts/`. No ve `importlib`, ni un import construido con una cadena, ni el acoplamiento que pasa por el sistema de ficheros o por una variable global compartida. Dos módulos pueden estar perfectamente atados sin que ningún `import` lo diga, y esta tool los verá sueltos. Verde significa que no crecieron los ciclos que sabemos ver.

### `vault_clones.py`

**Un cuerpo, un dueño (CN-05).** El repo se audita a sí mismo y publica lo que encuentra; lo que no tenía guard era lo más fácil de colar: **un cuerpo copiado**. Medido el 2026-10-28 sobre `scripts/`, `vault/` y `cli/`: 39 nombres de función definidos en más de un módulo —19 de ellos `slugify`, con 15 sombras puras que delegaban en el dueño sin decirlo— y un par de definiciones byte a byte idénticas en `vault/kernel/proyectos.py`, donde la segunda tapaba a la primera sin que nada lo dijera.

```bash
python vault_clones.py --check                    # sombras y clones, medidos por AST
python vault_clones.py --check --strict           # exit 1 si aparece un cuerpo duplicado nuevo (puerta 27)
python vault_clones.py --freeze                   # baseline; solo puede encoger
python vault_clones.py --freeze --admitir-nuevos  # congela deuda nueva, y la lista
```

**Dos reglas, porque son dos cosas distintas.** La **sombra** es un nombre definido dos veces en el mismo módulo, o una definición que tapa un nombre importado: siempre es deuda, porque en Python la última gana y nadie lee el fichero entero para saber cuál. El **clon** es una función de un módulo cuyo cuerpo —una vez normalizado con `ast.unparse` y sin el docstring— es idéntico al de otro módulo. La comparación es estructural, no textual: los comentarios y el sangrado se caen, y lo que queda es lo que Python ejecuta.

**Las dos exenciones, y por qué existen.** Una función cuyo docstring dice `superseded_by:` se conserva por no-derogación, y su cuerpo puede coincidir con el de otra sin que eso sea un defecto. Y una función de nivel de módulo cuyo nombre se reimporta después en un `try: ... except ImportError:` es un **respaldo declarado** —el puente de la casa, como los tres de `vault_lib`—, no un clon: hay un test que verifica que las dos copias dan lo mismo. Las dos se **publican** en el envelope con su categoría; una exención silenciosa es un agujero con nombre bonito.

**Los que no se pueden fusionar se declaran.** Un duplicado que cruza una frontera de contexto —el `_imports_scripts` de la CLI y el del meta-toolkit— o que exigiría un módulo para un solo uso —el `_run` del instalador y su gemelo desinstalador— entra en `scripts/clones-baseline.json` **con su motivo escrito**, y la cuenta solo puede bajar. Un sitio congelado sin motivo hace fallar la puerta: una excepción sin dueño no es una excepción.

**El límite, dicho antes de que nadie se apoye en el verde.** Mide el **AST estático** de `scripts/`, `vault/` y `cli/`. No ve el código generado en runtime, ni las copias que viven en otro lenguaje, ni un cuerpo armado con `exec`. Verde significa que no apareció un cuerpo duplicado nuevo entre los que se leen por AST; no significa que el repo no tenga duplicados.

### `vault_recursos.py`

**El consumidor paga el fan-out del productor (AP-62).** Un módulo importa a otro **solo para leer un recurso** —una tabla constante, una función pura— y con el import se lleva todas las dependencias del productor. Cuando los dos están en contextos distintos, la arquitectura anota un cruce de frontera de negocio donde lo único que pasó fue **leer un dato**.

```bash
python vault_recursos.py --check                    # clasifica cada arista del grafo
python vault_recursos.py --ranking                  # productores, por cruces que colapsan
python vault_recursos.py --check --strict           # exit 1 si aparece un arrastre nuevo (puerta 20)
python vault_recursos.py --freeze                   # baseline; solo puede encoger
```

**Esta tool existe porque el hallazgo que la motiva no se buscó: se tropezó con él.** En v40.27 se midió que veinticuatro de los sesenta y dos cruces del repo iban a `vault_norms` y que **veintiuno de sus veinticuatro importadores solo querían datos**, entrando por una fachada que reexporta el motor de auditoría y sus once dependencias. Mudado el catálogo a una hoja del núcleo, los cruces pasaron de **62 a 42** sin perder una capacidad. La pregunta que quedó —«cuántas veces más pasa esto»— no se contesta a ojo con 136 módulos, y contestarla a ojo una vez tampoco sirve: el patrón se rehace con cada import nuevo.

**Las cuatro condiciones que hacen deuda a una arista `A -> B`:**

| | Condición | Por qué |
|---|---|---|
| 1 | B no está en el núcleo | Leer del núcleo es gratis por definición: para eso está declarado |
| 2 | B tiene fan-out mayor que cero | Un productor que ya es hoja no le cuesta nada a nadie |
| 3 | Todo lo que A le pide a B es recurso | Si A pide una sola cosa del motor, el import está justificado |
| 4 | A y B están en contextos distintos | Ese es el daño: el cruce que no corresponde a ninguna decisión de negocio |

Las que cumplen 1–3 y no la 4 se publican como `arrastre_intracontexto` sin congelarse. No son deuda mientras los dos módulos compartan contexto — pero el día que uno se mueva lo serán, y ese dato vale más publicado que reconstruido a posteriori.

**Cómo se salda.** Dándole al recurso **un dueño con forma de hoja**: partir el productor en catálogo y motor, mudar el catálogo al núcleo si de verdad tiene fan-out cero, y repuntar a los consumidores al dueño. Lo que enseñó v40.27 y conviene repetir: **partir el fichero por sí solo no movió una sola cifra**. La arquitectura no cambió hasta que los importadores dejaron de entrar por la fachada. Y la corrección que **no** vale es copiar el recurso al consumidor — eso cambia un AP-62 por un AP-57.

**El límite, y una trampa que esta tool ya pisó.** Mide `from X import y` y no `import X`, porque quien importa el módulo entero no declara qué usa. Decide la pureza por AST **a punto fijo**: un símbolo se contagia de acoplado si nombra a otro que ya lo está. La primera versión no iteraba y solo miraba referencias directas a los nombres importados — con ese criterio `vault_tags_backfill_ledger` salía «pura», siendo una función que recorre el vault entero a través de un helper local. Medir así es certificarse a uno mismo (AP-44) en la tool que nace precisamente para detectar que el consumidor no ve lo que paga. Aun con el punto fijo, una función que dependa de un global mutable del módulo pasará por pura, y las clases se dan por acopladas sin mirarlas.

### `vault_procesos_git.py`

**El git que ejecuta el toolkit, sin dueño (AP-68).** El toolkit lanza `git` —para contrastar el historial contra la verdad, que es lo que exige AP-53— y hasta v41.19 lo lanzaba **quien escribiera cada línea, con el criterio de esa línea**. Un `subprocess.run(["git", ...])` con un verbo mutador no activaba ninguna puerta: el riesgo no era que lo hubiera, era que nadie decidía qué podía haberlo.

```bash
python vault_procesos_git.py --check                    # lista los sitios fuera del dueño
python vault_procesos_git.py --check --strict           # exit 1 si hay alguno (puerta 20)
python vault_procesos_git.py --contrato                 # qué verbos se admiten y por qué
```

`--contrato` es la otra mitad de la norma: una lista cerrada sin publicar es indistinguible de un capricho, así que la tool dice qué se puede pedir y el motivo escrito de cada mutador autorizado.

**La auditoría que le dio nombre.** La pregunta era «¿ejecuta alguna tool git sin supervisión, o pasa comandos no autorizados, o sin idempotencia, o reescribiendo el git?». El veredicto fue que no —y que ese "no" no valía, porque no había nada detrás—:

| | | |
|---|---|---|
| **24 sitios** | levantaban git sin dueño | doce lecturas reales y un mutador |
| **1 mutador** | `vault_init`: `init -b main`, `add -A`, `commit` | sobre un vault recién creado; `vault_init` rechaza un vault existente no vacío, no configura `user.name` y nunca hace `push` |
| **0** | `shell=True`, `--force`, `reflog apply`, `config` que escriba | en todo el repo |
| **0** | tools de git en el catálogo MCP | el servidor lanza el script del catálogo con sus flags declarados, nunca git |

Todo correcto, y todo **solo en la inspección de quien miró**. Al día siguiente un `git clean -fdx` habría entrado sin que nada se pusiera rojo: la única defensa era acordarse de mirar el verbo —el criterio reimplementado por persona y distribuido por cada línea, que es AP-57 aplicado al repo contra sí mismo.

**Dónde vive el criterio.** `vault/kernel/procesos_git.py`, una hoja del núcleo (importa solo `ast`, `re`, `subprocess` y la otra hoja de su paquete). Él decide:

- **que el verbo exista** —`VERBOS_LECTURA` (14 verbos puros), o `VERBOS_AMBIGUOS` (`branch`, `tag`, `config`, `stash`, `reflog`) cuyo uso se juzga por argumento: `branch -a` lee y `branch -D` destruye; `tag -l` lista y `tag v1` crea; `config --get` lee y `config k v` escribe— o `MUTADORES_AUTORIZADOS`, que hoy son `init`, `add` y `commit` **con el motivo escrito al lado**;
- **que el argv sea lista** —sin shell, sin interpolación—;
- **que la ref venga validada** —`asegurar_hash()` deja morir un valor que empieza por `--` nacido en un fichero: la inyección de opción muere antes del argv, y `vault_changelog_check`, `vault_metricas` y `vault_drift_detect` la aplican sobre los hashes que leen del changelog, de METRICAS y del snapshot.

**Un verbo nuevo no se autoriza en la puerta: se autoriza en el código.** Añadir un mutador a `MUTADORES_AUTORIZADOS` es un diff que dice qué muta, dónde y por qué — esa es la revisión que la norma no daba. La puerta mide la cobertura del dueño: si alguien mete un `subprocess.run(["git", ...])` por la puerta de atrás, `sitios_git_fuera_del_dueno()` lo publica por AST (literal, concatenado o por variable) y el rojo es inmediato.

**Lo que la puerta no ve, declarado.** Los `tests/` quedan fuera del alcance **y por qué**: un test necesita git crudo para fabricar el repositorio con el que va a medir, y medir una tool con su propio ejecutor sería certificarla a sí mismo (AP-44); los tests tampoco viajan en la wheel, donde no hay repo al que tocar. Tampoco ve un argv armado con `" ".join(...)` ni un binario que lance git por su cuenta — pero el runtime no depende del análisis estático: **aunque un sitio se escondiera del AST, su llamada seguiría sin poder ejecutarse sin pasar por el dueño.** Por eso la puerta es cobertura y el dueño es garantía.

### `vault_tests_higiene.py`

**El test que construye a mano lo que ya tiene apoyo (AP-69).** La suite creció escribiendo cada módulo de test como si fuera el primero: su `sys.path.insert`, su `_run` de subproceso, su frontmatter pegado con `+ "\n"`. Ninguna copia es un fallo; el agregado hace que acelerar la suite —pasar las tools puras a proceso, fijar un timeout, cambiar el entorno del hijo— exija tocar cientos de ficheros en vez de uno.

```bash
python vault_tests_higiene.py --check                   # sitios por clase, peores módulos y nuevos
python vault_tests_higiene.py --check --strict          # exit 1 si hay sitios nuevos (puerta de nivel rapida)
python vault_tests_higiene.py --freeze                  # recongela; solo encoge
python vault_tests_higiene.py --freeze --admitir-nuevos # congela deuda nueva y la lista
```

**Lo que mide, y su sustituto.** Recorre por AST `tests/test_*.py`; cada clase de `CLASES` publica qué se ve, qué se usa en su lugar y por qué:

| Clase | Se ve | En su lugar |
|---|---|---|
| `ruta_a_mano` | `sys.path.insert`/`append` | nada: el conftest pone `scripts/`; `from apoyo import ROOT, SCRIPTS` |
| `lanzador_privado` | función que lanza `subprocess` con `sys.executable` | `apoyo.correr_tool(nombre, *args, vault=, env=)` |
| `concatenacion` | texto con salto de línea pegado con `+` | `textwrap.dedent` o `apoyo.nota(frontmatter, cuerpo)` |
| `buffer_a_mano` | `+=` sobre una cadena | una lista y `"\n".join(...)` |
| `captura_a_mano` | asignar `sys.stdout`/`sys.stderr`, `redirect_stdout` | la fixture `capsys` |
| `espera_fija` | `time.sleep` | esperar a la condición con plazo, o inyectar el reloj |

**El apoyo.** `tests/apoyo.py` decide una vez el entorno del hijo (utf-8, `VAULT_AGENT=pytest` y, con `vault=`, `VAULT_ROOT` + `VAULT_STRICT_ROOT=1`), la codificación (`errors="replace"`) y el timeout; `Corrida.envelope` lee el JSON desde la primera `{` y, si no llega, falla enseñando la cola del stderr. `nota()` serializa el frontmatter con `yaml.safe_dump`, el mismo criterio con el que el vault lo lee (AP-44).

**La baseline** (`scripts/tests-higiene-baseline.json`) se indexa por firma de sitio —mover un sitio o comentarlo no lo reporta como nuevo— y nace con toda la deuda medida el día de la norma, congelada con `--admitir-nuevos` y un objetivo con plazo. Cada módulo que se migra al apoyo la encoge.

**Lo que la puerta no ve, declarado.** Un lanzador que no pase `sys.executable` (el binario `vault`, `node`) y un texto armado con `join` o f-strings encadenados. `tests/apoyo.py` y el conftest no se miden: son el sitio de ese código. `normas/*/test_*.py` tampoco: corren con `pytest normas/` sin el conftest de `tests/` y su path es necesario. Y verde no dice que la suite sea rápida —eso lo mide `perfil_suite`, por módulo—.

### `vault_produccion.py`

**¿Puede usar esto otra persona, y con qué fiabilidad?** Las demás puertas miden **el repo contra sí mismo**: que el catálogo no diverja del JSON, que la baseline no crezca, que el plano no envejezca. Todas correctas, y todas ciegas a lo mismo — en esa sala **no está el consumidor**. Esta tool registra cada promesa que se le hace a quien instala esto, junto a **quién la ejerce de verdad**, y falla cuando una promesa marcada como cubierta se queda sin ejecutor.

```bash
python vault_produccion.py --check                  # cada promesa contra su ejecutor
python vault_produccion.py --check --strict         # exit 1 si una promesa perdió el suyo (puerta 21)
python vault_produccion.py --guia                   # regenera docs/GUIA-DE-PRODUCCION.md
python vault_produccion.py --check-doc              # falla si la guía diverge del registro
```

**Existe porque la pregunta se midió en vez de contestarse.** Con v40.30 recién cerrada y las veinte puertas en verde, la pregunta *«¿ya puede usarlo otra persona, con resultados fiables?»* destapó un defecto en menos de diez minutos: `pyproject.toml` prometía **Python >=3.9** y la CI ejecutaba **solo 3.11**. Seis sitios rompían en 3.9, y no al llamarse sino al **importar** —`ast.AST | None` en una anotación se evalúa al definir la función—, dos de ellos en `vault_grafo_import` y `vault_norms_catalog`, que importa medio repo. Quien instalara en 3.9 o 3.10 no habría arrancado nada. Nada de eso estaba roto *aquí*, y ese es exactamente el punto.

**El patrón, que es el mismo de toda la tanda v40.30:**

```
alcance declarado  >  alcance ejercido   ⇒   el hueco devuelve CERO,
                                             y un cero se lee como limpio.
```

`cli/` declarado en `ARBOLES_MEDIDOS` sin contexto que lo clasificara. `vault/` fuera del grafo de ciclos. El servidor MCP inventariando un disco que fuera del repo no es el suyo. `>=3.9` sin nadie que ejecutase 3.9. Cada una devolvía un cero tranquilizador.

**Qué comprueba exactamente, y qué no.** Comprueba que el ejecutor **exista** —un fichero, una versión en la matriz de CI, un comando—, no que **pase**: eso es trabajo de la CI y de la suite, y existir era la condición que faltaba y que nadie miraba. Una promesa `descubierta` **con el motivo escrito** no rompe la puerta; declarar un hueco no puede salir más caro que callarlo. Lo que la rompe es una promesa marcada como cubierta cuyo ejecutor ya no está: una mentira comprobable.

**El límite.** Verde significa que toda promesa **listada** tiene quien la ejerza, no que la lista esté completa. Una promesa que nadie escribió en `PREGUNTAS` sigue sin medirse, y esta tool no puede leer lo que prometiste en un README que no conoce. El registro se amplía cuando alguien tropieza — que es como nació.

`docs/GUIA-DE-PRODUCCION.md` es **derivado**: sale de `PREGUNTAS` y se regenera con `--guia`. Lo que se escriba a mano allí se pierde.

### `vault_esquema.py`

**El contrato de una nota, publicado para quien no importa Python.** Los campos que una nota debe llevar —y desde qué versión— los declara `vault_contrato_nota`, y `vault_validate` los lee de ahí. Esta tool los serializa como **un JSON Schema 2020-12 por versión mayor**, todos al lado en `schemas/`: un vault que se quedó en v28 se valida contra lo que v28 exigía, no contra lo de hoy.

```bash
python vault_esquema.py --check --strict   # exit 1 si schemas/ diverge del contrato (puerta `esquemas`)
python vault_esquema.py --sync             # regenera schemas/ y su README
python vault_esquema.py --version v37      # imprime el esquema de una versión
```

**Restringe solo lo que el validador restringía.** Un esquema más estricto que `vault_validate` reprobaría notas que la tool aprueba, y dejaría de ser el contrato para ser una opinión (AP-44). Por eso `id` o `tags` no llevan `type` —el validador solo mira que estén— y los valores CIA se aceptan en cualquier caja, porque el validador compara en minúsculas. Lo que el escritor pone de forma habitual va como anotación `x-vault-*`.

**Lo que no cubre, dicho.** Antes de v21 no hay migración registrada y no se publica esquema; de v21 a v24 no había validador y el esquema lo declara con `x-vault-validador: false`. La clase de una nota —contenido, `00_System/`, artefacto derivado— sale de su ruta, que no está en el frontmatter: el esquema trae una definición por clase en `$defs` y elegirla es de quien valida.

`schemas/` es **derivado**: lo escrito a mano allí se pierde en el siguiente `--sync`.

### `vault_metricas.py`

**Métricas de desarrollo y de producto, con objetivo y con histórico.** Las baselines miden la deuda; nada medía el proceso ni el producto. Cuánto tarda la suite, cuántos fallos destapa cada ronda, cuántas tools fallan el smoke, si el agente del banco completa sus tareas: esas cifras se leían en un log de `%TEMP%` y se perdían. Sin histórico no hay tendencia, y sin tendencia «va mejor» es una opinión.

```bash
python vault_metricas.py --check --strict              # puerta `metricas`
python vault_metricas.py --doc                         # regenera docs/METRICAS.md
python vault_metricas.py --registrar-suite ronda.log --commit abc1234
python vault_metricas.py --registrar-smoke smoke.json  # salida de vault_smoke
python vault_metricas.py --registrar-banco banco.json  # informe de tests/banco_agente.py
python vault_metricas.py --registrar suite_fallos --valor 0 --fuente "ronda r39"
```

**Registro y observación son cosas distintas.** `METRICAS` declara qué mide cada una, de dónde sale, en qué sentido mejora y su objetivo: valor, fecha límite, cadencia y dueño. El plazo se valida con `vault_baseline.validar_plazo`, el mismo contrato que las baselines. Si una métrica no lleva objetivo, lo dice en `sin_objetivo_porque`. Las **calculadas** (deuda pendiente, baselines vencidas, commits y días entre versiones, promesas sin ejecutor) se derivan del repo en cada ejecución y no se guardan. Las **observadas** (suite, smoke, banco) se guardan en `scripts/metricas-observaciones.json` con el commit sobre el que se midieron y la fecha de ese commit.

**El histórico solo crece.** La puerta falla si una observación nombra un commit que git no conoce, o si una que estaba en HEAD desaparece. Un log de pytest sin línea de resumen no se registra como cero fallos: se rechaza.

**Lo que no pone la puerta en rojo.** `vencido` (pasó la fecha sin cumplir) y `desactualizada` (la última observación es más vieja que la cadencia) salen en `alertas`. Si la puerta se pusiera roja solo porque pasó un día, lo cómodo sería no fechar los compromisos.

Los objetivos iniciales son «no empeorar» respecto a lo medido el día del alta. Subirlos o bajarlos es decisión de quien firma como dueño. `docs/METRICAS.md` es **derivado** y no publica estados, porque dependen del día.

### `vault_kernel.py`

**El núcleo se declara y nadie lo mide (AP-59).** `vault_arch.CONTEXTS['kernel']['modulos']` es una **lista de quince nombres escrita a mano**. Dice cuál es el núcleo de este repo, y hasta v40.20 ninguna puerta la contrastaba contra nada. La pertenencia al core no era un hecho: era una costumbre heredada de quien escribió la lista.

```bash
python vault_kernel.py --check                     # las tres invariantes y los umbrales derivados
python vault_kernel.py --check --strict            # exit 1 si aparece un hallazgo nuevo (puerta 18)
python vault_kernel.py --trace vault_context_pack  # si toco esto, ¿qué se cae?
python vault_kernel.py --freeze                    # baseline; solo puede encoger
python vault_kernel.py --aviso-indice              # ¿el commit en curso cruza K3? avisa, nunca falla
```

**K3 no ve el commit que se está haciendo, y eso se avisa en vez de medirse (v41.3).** El churn sale de `git log`, así que la puerta que corre antes de commitear no cuenta el commit en curso: el que cruza el umbral pasa en verde y el siguiente hereda el rojo. Contar el índice dentro de la medida haría que la misma cifra cambiase según se ejecute antes o después de commitear, y la CI mide después. La cifra canónica sigue siendo la de `git log`; `--aviso-indice` lee lo stageado con el mismo criterio de comportamiento y el pre-commit lo imprime como aviso, sin bloquear.

**Lo caro no es equivocarse de lista: es que todo lo que se apoya en ella hereda el error en silencio.** Un módulo declarado núcleo sin serlo queda eximido por `vault_arch` de reglas que sí debería cumplir, y sale verde. Uno que lo es sin estar declarado propaga cada cambio hacia arriba sin que nadie lo trate como un cambio de núcleo. En ambos casos el verde es correcto **respecto a un mapa equivocado**, que es la peor clase de verde.

**Las tres invariantes, y de dónde sale cada una:**

| | Qué afirma | De dónde sale |
|---|---|---|
| **K1** | el núcleo no depende del dominio | **delegada** en `vault_arch.dependencias_del_kernel()` |
| **K2** | fan-in alto, fan-out bajo | `vault_grafo_import`, el dueño único del grafo |
| **K3** | el núcleo se mueve menos que lo que sostiene | churn de git contra la mediana del dominio |

**K1 no se reimplementa, y eso es la mitad del diseño.** Una tool que mide la pureza del núcleo con su propio criterio se certifica a sí misma: sería AP-44 cometido exactamente donde existe para detectarlo. `vault_kernel` no parsea un solo `import` —un test falla si el módulo llega a importar `ast`— y no vuelve a decidir K1: consume lo que `vault_arch` ya medía bien y publica el resultado junto al conteo de `GANCHOS_DEL_KERNEL`. K1 **es bloqueante y no baselinable**: si el núcleo pasa a depender del dominio, dejó de ser núcleo, y una baseline que se lo tragase convertiría la frontera en una sugerencia.

**Los umbrales se derivan del escalón, no se escriben.** La distribución de fan-in del repo tiene un corte limpio (113, 83, 60 ‖ 27, 26, 20, …) y la de fan-out del kernel también (11 ‖ 5, 4, 2, …). El umbral es el valor por encima de la **mayor caída relativa**, y se publica en el envelope con su ratio en cada ejecución. Un literal aquí sería AP-47 dentro de AP-59. Consecuencia asumida: el umbral puede oscilar al crecer el repo, y por eso lo que se congela es la **pertenencia** —qué módulo incumple qué invariante— y nunca el umbral.

**Con la lista bien elegida, aparecieron tres.** Al medir para v40.20 se comprobó que los cuatro de cabecera eran los correctos y que K1 ya estaba verde. Y aun así: `vault_log_error` está declarado núcleo con **fan-in 0** —ningún consumidor—, `vault_io` tiene **fan-out 11** y 30 commits, y `vault_errors` 14, sobre una mediana de dominio de 9. Ninguno estaba roto. Ninguno se había visto, porque nadie miraba. La norma no exige un núcleo perfecto: exige que la distancia entre lo declarado y lo medido **se publique en vez de suponerse cero**.

**`--trace` responde la pregunta que antes no se podía formular.** Camino más corto de cualquier módulo hasta el núcleo, con profundidad y con las fugas del camino — los puntos por los que un cambio de arriba vuelve a bajar:

```
vault_context_pack → vault_errors ⊥   profundidad 1 · fugas: vault_errors
```

**Sin historia de git el churn sale `desconocido`, nunca `0`.** En CI es el caso normal, no el raro: `actions/checkout@v4` clona a profundidad 1, y un cero fabricado daría K3 verde para todo el mundo — verde respecto a una historia que no se llegó a leer, que es AP-51. La distinción tiene test propio en las dos direcciones: un módulo que existe y nunca se tocó cuenta 0; uno cuya historia no se pudo leer cuenta `desconocido`.

**Dos límites, dichos antes de que nadie se apoye en el verde.** Mide el grafo **estático** de imports y hereda todas sus cegueras (`importlib`, un import por cadena, el acoplamiento por fichero o por variable global). Y mide **forma, no propósito**: un módulo puede tener fan-in altísimo sin ser núcleo de nada, solo un cajón de utilidades que todo el mundo toca. Verde significa que la lista declarada no contradice a la forma que el grafo deja ver.

**Un gancho sin presupuesto declarado bloquea desde v40.24.** `GANCHOS_DEL_KERNEL` es la vía de escape declarada del núcleo, y hasta v40.23 solo podía crecer: `gancho_sin_presupuesto` salía en `informativos` porque el mecanismo al que apuntaba —`objetivo` y pendiente publicada— no existía todavía, y bloquear sin él solo habría enseñado a ampliar baselines. Ese mecanismo lo trajo `vault_baseline`, así que ahora cada gancho declara en `PRESUPUESTO_DE_GANCHOS` su objetivo (`permanente` o `a_eliminar` con fecha límite), su dueño y su cadencia de revisión, y un gancho **séptimo** sin esa declaración —o con ella a medias— falla la puerta. Los dos registros se mantienen separados a propósito: el motivo en prosa de `GANCHOS_DEL_KERNEL` lo consumen tres tests y el plano. El **vencimiento** de la revisión no bloquea: sale como `gancho_por_revisar`, y se deriva de `revisado + cadencia_dias` en vez de escribirse (AP-05).

---

### `vault_excepcion_declarada.py`

**El guard cae con el dato que vino a medir (AP-61).** `RecursionError` **no hereda de `yaml.YAMLError`**. El parser de PyYAML es recursivo y el frontmatter es dato externo, así que `x: [[[[[…` —doce caracteres de escribir— desborda la pila **dentro** de `safe_load`, por encima de cualquier `except yaml.YAMLError`. El `try` parece contener el fallo y no lo contiene.

```bash
python vault_excepcion_declarada.py --check                    # sitios y riesgos medidos
python vault_excepcion_declarada.py --check --strict           # exit 1 si aparece uno nuevo (puerta 19)
python vault_excepcion_declarada.py --freeze                   # baseline; nace vacía y solo encoge
python vault_excepcion_declarada.py --freeze --admitir-nuevos  # congela deuda nueva, y la lista
```

**Lo caro es la asimetría de alcance.** El dato defectuoso es de una nota; la caída es del barrido entero. `vault_lib.parse_frontmatter` contuvo esto en su día, lo dejó escrito y lo fijó con un test de profundidades — y los otros **doce sitios** que habían copiado el mismo `try` no se enteraron de la corrección. Entre ellos, `vault_foreign_check`: la tool de la regla 7, la única que corre contra material que este repo no generó, que es justo donde el dato hostil aparece.

**Cómo se salda, y por qué no basta con ampliar la tupla.** Delegando en el dueño que ya lo contuvo. Solo cuando la firma de retorno lo impide —`vault_validate` devuelve el motivo del rechazo y el dueño devuelve `{}` sin decir por qué— se nombra la excepción y se cita al dueño en un comentario. Añadir `RecursionError` en trece sitios sin dueño sería AP-57 cometido al arreglar AP-61: la corrección volvería a envejecer copia por copia. En v40.23 los doce se corrigieron en vez de congelarse, así que la baseline nace vacía.

**El registro `RIESGOS` es la superficie de crecimiento.** Cada fila es un par librería→excepción con la llamada que lo dispara. Un par nuevo es una fila, no una tool nueva.

**El límite, dicho antes de que nadie se apoye en el verde.** Solo ve la llamada de riesgo escrita **a la vista** en el cuerpo del `try`. Un `safe_load` detrás de un helper queda fuera, y esa es la forma correcta de escribirlo: la tool mide mejor el código que peor está escrito. Tampoco valida que la contención sea correcta, solo que la excepción esté nombrada.

### `vault_silencio.py`

**Nada se omite sin un campo que lo diga (RDD-23, ADR-0019).** Un `except` cuyo cuerpo solo hace `pass`, `continue`, `break` o un `return` vacío deja fuera algo sin avisar. El barrido de 2026-12-03 contó 308 y seis eran opacos de verdad: `vault_move --impact` contaba de menos los enlaces entrantes al saltar una nota ilegible.

```bash
python vault_silencio.py --check                    # sitios silenciosos sin motivo declarado
python vault_silencio.py --check --strict           # exit 1 si aparece uno nuevo (puerta rápida)
python vault_silencio.py --freeze                   # baseline; solo encoge
python vault_silencio.py --freeze --admitir-nuevos  # congela deuda nueva, y la lista
```

**Dos salidas para un `except` nuevo.** Que deje rastro en el sobre (`unreadable_notes`, `skipped`, `incomplete`, `<norma>_warning` o un aviso en `warnings`) o que declare en su línea `# silencio: limpieza` (el fallo no toca el resultado) o `# silencio: default` (la ausencia es el valor esperado). Un motivo fuera de esos dos se reporta en `unknown_reasons` y no exime.

**El límite.** No prueba que el motivo declarado sea cierto: un `# silencio: default` sobre un opaco real se ve en revisión. Solo ve la forma común del hueco (cuerpo vacío); un `except` que asigna un valor por defecto y sigue queda fuera. Mide `scripts/` y `vault/` sin `meta_toolkit`; la baseline nació con 364 sitios.

---

## Grupo 36 — Defectos y Cuarentena

Las dos secciones que este grupo alimenta no salen de un diseño a priori: salen de medir 17 vaults reales en producción. Los agentes ya estaban escribiendo estas cosas; al no existir sección, las repartían entre `02_Observability`, `07_Knowledge` y carpetas inventadas sobre la marcha (`docs/`, `scripts/`, `certificates/`). **Una nota sin sitio no desaparece: aparece en cualquier sitio.**

### `vault_bug_save.py`

**El ciclo del defecto, entero y enlazado (`18_Bugs/`).** Un error es un *evento observado* —esto falló, aquí está el stack trace, y para eso está `02_Observability/errors`. Un bug es un *defecto que se persigue hasta cerrarlo*.

Sin sección propia, el ciclo se repartía en tres notas sin nada que las uniera: el síntoma en `02_Observability/errors`, la causa raíz en `07_Knowledge`, la corrección en `03_Decisions`. El juicio de que "este defecto lo causó aquella decisión" vivía en la cabeza de quien lo vio y se perdía al cerrar la sesión.

```bash
python vault_bug_save.py --project mi-api --title "Token numérico coercionado" \
    --symptom "El literal 0.5 llega al CSS como '0.5px' y el layout salta" \
    --status open --severity high --agent claude

python vault_bug_save.py --project mi-api --title "Coerción de unidades CSS" \
    --phase root-cause --symptom "..." --causes token-numeric-coercion --agent claude
```

- **`--phase` determina la subcarpeta** (`open/`, `root-causes/`, `fixed/`), así que el estado no puede mentir sobre dónde vive la nota: una nota `fixed` en `open/` es imposible por construcción.
- **`--causes` / `--caused-by` son aristas tipadas**, no un `related` genérico. Es la diferencia entre "estas dos notas se mencionan" y "esta explica aquella" — y solo la segunda permite navegar hacia atrás desde el síntoma hasta el origen.
- **Síntoma obligatorio**: un bug sin síntoma observable no es reproducible y no se puede cerrar.
- `cia_integrity: high` mientras el defecto siga abierto: un bug vivo compromete la integridad de lo que el vault documenta.

### `vault_quarantine.py`

**Retener sin borrar (`20_Quarantine/`).** Existe porque **la alternativa a retener no es limpiar: es borrar**. Una nota sin sección determinable, o que disparó el pre-vuelo anti-poisoning, o que puede ser duplicado de otra, tiene que salir del camino sin desaparecer. Sin un sitio donde ponerla, la única salida operativa es `rm` — y eso contradice la política de no-derogación del estándar.

```bash
python vault_quarantine.py --add "07_Knowledge/rara.md" \
    --reason "Sin frontmatter y origen desconocido" --category unclassified --agent claude

python vault_quarantine.py --list --category suspicious
python vault_quarantine.py --restore "20_Quarantine/unclassified/rara.md" --agent claude
```

Tres propiedades que la hacen segura:

- **La nota se mueve, no se copia.** Dos copias de una nota dudosa es peor que una: la que queda fuera se sigue leyendo como contexto válido.
- **El origen se guarda dos veces** — en el frontmatter de la nota y en el ledger append-only. Si el ledger se corrompe, la nota sigue sabiendo de dónde salió; una cuarentena de la que no se sale es una papelera con otro nombre.
- **La razón es obligatoria**, y restaurar sobre un origen ocupado falla en vez de sobrescribir.

Retener y devolver mueven también los índices, con los dueños de `vault_move`: la fila de búsqueda de la ruta vieja sale y entra la nueva, los índices de dominio y el grafo pasan a la ruta nueva y se rehacen los índices de las dos secciones (`indexes` en el sobre). Antes la búsqueda devolvía la ruta que la nota había dejado. `vault_delete --trash-only` pasa por aquí, así que `--list` y `--restore` la ven.

`status` no se toca al retener: el estado de la nota no cambió por estar en cuarentena, y sobrescribirlo destruiría el dato que quizá haga falta para clasificarla.

Desde v40.0 las tres propiedades son invariantes del contexto Durabilidad
(`vault/durabilidad/cuarentena.py`) y no código repetido en la tool. El parser de frontmatter
se **inyecta**: el dominio no sabe si detrás hay un regex o PyYAML, y eso es lo que permite
probar las reglas sin disco. El adaptador conserva argv, envelope y los caminos de error tal
cual estaban.

---

## Grupo 37 — Skills

Una **skill** es una capacidad que un agente descubre e invoca por nombre, sin que nadie se la explique: vive en `agent/skills/<nombre>/SKILL.md` y su entry point es un script de este directorio. Es la puerta por la que un agente entra al estándar.

Estaba fuera del catálogo. Cuatro versiones con la skill documentada en `docs/SKILLS.md`, con tests de contrato propios, y sin una sola entrada ni en `tools-catalog.json` ni en `00_System/tool-spec.json` — así que la capa MCP no la veía y `--check-contracts` no podía echarla en falta: la puerta verifica catálogo → contrato, y lo que no está en ninguno de los dos no lo echa en falta nadie. Es AP-42 —capacidad publicada sin contrato ejecutable— sobre el punto de entrada de los agentes.

### `vault_sdd_init.py`

**Genera la documentación SDD del vault: 14 documentos bilingües en `docs/sdd/`.** Principios, máquinas de estado, guía para autores de tools, guía para consumidores, catálogo de antipatrones, matriz de referencia, metodología, métricas y roadmap.

```bash
python vault_sdd_init.py --bilingual
python vault_sdd_init.py --check                  # puerta AP-47
python vault_sdd_init.py --bilingual --force
python vault_sdd_init.py --bilingual --regenerate-gaps   # pisa gaps.md a sabiendas
python vault_sdd_init.py --vault-root /ruta/al/vault --bilingual
```

- **`--check` es la puerta que faltaba.** El documento se genera derivando el rango de antipatrones de `NORM_CATALOG`, así que el fichero recién escrito nunca miente; lo que envejece es el de la ejecución anterior, que se commiteó y se quedó quieto mientras el registro crecía por debajo. Medido: `04-antipatterns.md` anunciaba `AP-01..AP-35` y el índice `AP-01..AP-25` con el registro en `AP-01..AP-47`. Un mes, tres releases, seis puertas en verde. Es AP-47 —artefacto derivado desfasado— aplicado a la documentación del propio estándar.
- **`gaps.md` se preserva sin inspecciones.** De los 14, ese es el único declarado *manual fill*: una vez existe, ninguna ejecución lo pisa — ni el ciclo normal ni `--force`, que levanta la idempotencia de lo generado, no el permiso para pisar lo escrito a mano. Lo sustituyó una heurística («sin el título `# Gaps` o con menos de 200 caracteres se regenera») que destruía notas manuales cortas con `ok: true` — reproducido el 2026-11-09, hallazgo 3.2 de la re-auditoría del vault; antes, un `--force` para refrescar el rango se llevó por delante 85 hallazgos redactados a mano. Regenerarlo exige `--regenerate-gaps`, explícito.
- **Contención (AP-36):** toda escritura ocurre bajo `<vault-root>/docs/sdd/`. La skill es read-only sobre el resto del vault.

### `vault_sanacion.py`

**El plan de sanación de un vault preexistente, medido.** Devuelve las 12 fases de [`docs/MODO-AGENTICO-SANACION.md`](../docs/MODO-AGENTICO-SANACION.md) con un veredicto por fase —`applies`, `clean` o `unknown`— y la evidencia que lo sostiene.

```bash
python vault_sanacion.py
VAULT_ROOT=/ruta/al/vault-ajeno python vault_sanacion.py    # donde de verdad sirve
python vault_sanacion.py --phase 8
python vault_sanacion.py --strict                            # exit 1 si algo aplica
```

- **No escribe. Nunca.** Es la regla 2 del modo agéntico —el subagente propone, no escribe— aplicada a la tool que propone. Cada fase nombra la tool del estándar que sí escribe, con su guard y su entrada en `.change-log.jsonl`. Una tool de diagnóstico con permiso de escritura es un segundo autor sin norma que lo gobierne.
- **`unknown` no es `clean`.** Una fase que no se pudo medir es una fase que sigues debiendo, y sale como tal en `phases_unknown`. El primer intento leía `issues.*` esperando cifras cuando son listas de hallazgos: siete fases quedaron en `unknown` sin que nada fallara, que es precisamente por qué `unknown` tiene que ser visible y no colapsarse a "no hay deuda".
- **El orden es el contrato**, no una preferencia de presentación: reubicar (7) después de arreglar enlaces (8) vuelve a romper cada enlace que acabas de reparar. Saber qué fases puedes saltarte es lo que hace que el orden sea seguro de seguir.
- **La fase 1 siempre aplica.** Ninguna medida puede confirmar que copiaste el vault antes de tocarlo, y dar la copia por hecha es el único fallo de este modo que no tiene vuelta atrás.
- **El criterio de encoding descarta la tipografía deliberada.** `vault_encoding.detect_issues` marca em-dash y comillas tipográficas, que en un vault bien escrito son texto correcto: contarlos daba 106 notas «afectadas» de 111, y una fase que siempre aplica es una fase que nadie lee. La fase 5 es mojibake y caracteres rotos, no normalización tipográfica.

Contrastada contra un vault ajeno al estándar (regla 7), en solo lectura: 232 notas, 199 violaciones de norma, 146 enlaces rotos, 4 secciones sin carpeta, `index_stale` con 311 en disco y 290 indexadas — y la fase 9 limpia. Que discrimine entre fases es la única prueba de que mide algo.

Desde v40.0 el contexto **Ciclo de vida** —`vault_init`, `vault_onboard`, `vault_standard_upgrade`, `vault_sanacion`, `vault_migrate_docs`, `vault_migrate_rollback`, `vault_propagate`, `vault_sdd_init`— resuelve sus rutas al usarlas, declaradas en `vault/ciclo_de_vida/repositorio.py`. Es el único contexto que corre **contra vaults ajenos por diseño**, y ahí congelar la raíz no produce un fallo ruidoso sino un informe verosímil del vault equivocado.

Que es exactamente lo que pasó: `vault_sanacion._medir_audit` reasignaba `vault_audit.VAULT_ROOT` para apuntar el audit al vault pedido. Al migrar Gobernanza esa constante dejó de existir, la asignación siguió siendo Python legal y dejó de hacer nada — las fases 2, 4 y 12 habrían medido el vault detectado, sin excepción que lo delatara. Ahora se apunta la raíz del proceso y **se devuelve en un `finally`**: read-only significa también no dejar rastro en el proceso de quien llama.

`propagation-queue.json` **no** se declara aquí: la escribe también `vault_audit`, es de Gobernanza, y `vault_propagate` la recibe de `RepositorioGobernanza`. Dos sitios decidiendo dónde vive un fichero es AP-05, y el cruce está declarado en la baseline de `vault_arch` para que se vea.

Referencia completa de la capa de skills —instalación, ciclo de vida, cómo añadir una— en [`docs/SKILLS.md`](../docs/SKILLS.md).

---

## Requisitos

- Python 3.10+
- Sin dependencias externas obligatorias (solo stdlib: `pathlib`, `json`, `hashlib`, `subprocess`, `uuid`, `datetime`, `threading`, `queue`)
- `nltk` opcional — solo para `vault_dataset.py` modo nlp (fallback a diccionario si no está instalado)
- Acceso de escritura al directorio vault

## VAULT_ROOT

Por defecto: `Path(__file__).parent.parent` — asume que `scripts/` está **dentro** del vault.

Si `scripts/` está **fuera** del vault (repo con vault como subdirectorio):
```python
# En cada script, cambiar:
VAULT_ROOT = Path(__file__).resolve().parent.parent / "vault-{nombre}"
```

## Variables de entorno

| Variable | Default | Descripción |
|---|---|---|
| `VAULT_TOOL_TIMEOUT` | `60` | Segundos máximos de ejecución por tool antes de timeout |
