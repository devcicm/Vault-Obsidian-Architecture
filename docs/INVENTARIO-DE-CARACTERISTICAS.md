<!-- propiedad: CARLOS IVAN CM · revisión: manual · revisado: 2026-12-04 -->

# Inventario de características del baúl

> **Qué es:** el inventario por **característica** (onboarding, generación de baúles, seccionado de carpetas…) de lo que el toolkit implementa, por dónde se entra, qué módulo lo hace y qué lo cablea (CLI, MCP, skill, tests, docs). Cierra con una tabla de **seguimiento** de lo que está implementado y no está cableado, o lo está a medias.
>
> **Qué no es:** el inventario por tool ([Disponibilidad de tools](DISPONIBILIDAD-DE-TOOLS.md), derivado), por capa ([Mapa de capas](architecture/MAPA-CAPAS.md)) ni el de cifras fijadas ([Mapa de conteos y registros](MAPA-CONTEOS-Y-REGISTROS.md)). Si una cifra de aquí discrepa de esos registros, mandan los registros.
>
> **Medido el 2026-11-29** sobre `collaboration-agent` (working tree), desde `mcp/nodejs/tools-catalog.json` (grupo, `exposed_via_mcp`, `perfil_minimo`), los imports `vault.*` de cada `scripts/<tool>.py`, las menciones en `agent/skills/*/SKILL.md` y en `tests/test_*.py`. El método está en la [sección 4](#4-cómo-se-midió-y-cómo-repetirlo).

## 1. Resumen

| # | Característica | Tools | MCP | Tests¹ | Skill | Estado |
|---|---|---:|---:|---:|---|---|
| 1 | [Generación e instalación de baúles](#11-generación-e-instalación-de-baúles) | 1 + CLI producto | 1 | 72 | onboard, sanación | ✅ |
| 2 | [Seccionado de carpetas](#12-seccionado-de-carpetas) | 3 | 3 | 43 | sesión | ✅ |
| 3 | [Onboarding greenfield / brownfield](#13-onboarding-greenfield--brownfield) | 1 | 1 | 31 | `vault-onboard` | ✅ |
| 4 | [Sanación de vault ajeno](#14-sanación-de-vault-ajeno) | 1 | 1 | 8 | `vault-sanacion` | ✅ |
| 5 | [Write path único y CRUD de notas](#15-write-path-único-y-crud-de-notas) | 9 | 9 | 238 | 7 skills | ✅ |
| 6 | [Notas tipadas por dominio](#16-notas-tipadas-por-dominio) | 25 | 25 | 91 | 2 skills | ✅ |
| 7 | [Vista del proyecto](#17-vista-del-proyecto) | 4 | 4 | 56 | 2 skills | ✅ |
| 8 | [Código ↔ vault](#18-código--vault) | 7 | 7 | 30 | `vault-code-review` | ✅ |
| 9 | [Grafo y enlaces](#19-grafo-y-enlaces) | 6 | 6 | 70 | — | 🟡 sin skill |
| 10 | [Índices, búsqueda y vocabulario](#110-índices-búsqueda-y-vocabulario) | 3 (+ `vault_search`) | 3 | 67 | 4 skills | ✅ |
| 11 | [Consulta y contexto acotado](#111-consulta-y-contexto-acotado) | 6 | 6 | 81 | `vault-recordar` | 🟡 banco de evaluación sin cablear |
| 12 | [Ingesta de fuentes externas](#112-ingesta-de-fuentes-externas) | 1 | 1 | 24 | `vault-ingest` | ✅ |
| 13 | [Seguridad y acceso cruzado](#113-seguridad-y-acceso-cruzado) | 1 + guards | 1 | 12 | — | 🟡 sin skill (S-04); consulta cruzada Python sin entrada (S-09) |
| 14 | [Auditoría, calidad y deriva](#114-auditoría-calidad-y-deriva) | 9 | 9 | 176 | 8 skills | ✅ |
| 15 | [Corrección automática](#115-corrección-automática) | 4 (+ `vault_graph_fix`) | 4 | 29 | `vault-decision` | ✅ |
| 16 | [Durabilidad: backup, restore, cuarentena, undo](#116-durabilidad-backup-restore-cuarentena-undo) | 8 | 8 | 53 | `vault-backup` | ✅ |
| 17 | [Versionado del estándar y migración](#117-versionado-del-estándar-y-migración) | 3 | 3 | 38 | 2 skills | ✅ |
| 18 | [Sesión, rondas, banderas y curación](#118-sesión-rondas-banderas-y-curación) | 5 | 5 | 45 | `vault-sesion`, `vault-curate` | ✅ |
| 19 | [Tokens y presupuesto](#119-tokens-y-presupuesto) | 3 | 2 | 15 | — | 🟡 sin skill |
| 20 | [Skills y SDD](#120-skills-y-sdd) | 1 | 1 | 13 | `vault-sdd-init` | ✅ |
| 21 | [Transporte: CLI de producto, CLI consolidada y MCP](#121-transporte-cli-de-producto-cli-consolidada-y-mcp) | — | 101 expuestas | — | `vault-mcp-diagnose` | ✅ |
| 22 | [Meta-gobernanza del estándar](#122-meta-gobernanza-del-estándar) | 30 | 0 (fuera de la wheel) | 209 | 3 skills | ✅ |

¹ **Tests** = ficheros `tests/test_*.py` que nombran alguna tool de la característica. Es una medida de **mención**, no de cobertura: sirve para ver huecos (cifras de 1–3), no para afirmar que algo está probado.

Las 22 características reparten las **132 tools activas**: 102 de runtime (filas 1–20; 100 por CLI y 2 solo por MCP) y 30 de mantenimiento (fila 22). Ninguna tool del catálogo queda fuera.

Leyenda: ✅ entrada + implementación + MCP/CLI + tests + skill o doc · 🟡 funciona, pero algo implementado no tiene llamador o falta una pieza del cableado · 🔴 implementado sin ninguna entrada de producción.

## 2. Fichas por característica

Cada ficha: **entrada** (tool, comando, skill), **implementación** (módulos de `vault/` que la hacen), **cableado** (cómo llega al usuario) y **notas**.

### 1.1 Generación e instalación de baúles

- **Entrada:** `vault init <ruta>` ([product_cli.py](../vault/product_cli.py), `cmd_init`) · tool `vault_init` (MCP, perfil `operador`) · instalador `python -m vault.install` / `vault.uninstall`.
- **Implementación:** [ciclo_de_vida/producto.py](../vault/ciclo_de_vida/producto.py) (`inicializar_runtime`, `diagnosticar_runtime`, `estado_runtime`, semilla [runtime-seed.json](../vault/ciclo_de_vida/runtime-seed.json)) → `scripts/vault_init.py` como *bootstrap*; [kernel/raiz.py](../vault/kernel/raiz.py) (dónde está el vault, `escritura_admitida`); [kernel/vault_home.py](../vault/kernel/vault_home.py) (la casa de los vaults, `listar_vaults_de_la_casa`); [kernel/acceso_baules.py](../vault/kernel/acceso_baules.py) (registro maestro y política de acceso).
- **Cableado:** `vault init` y `vault doctor` / `vault status` llaman a `producto`; `vault_init --list` lee el ecosistema (`listar_ecosistema_baules`, `master_home`); `vault_init --name` y `vault_init --register` **escriben** el registro maestro (`registrar_baul_maestro` → `<VAULT_MASTER>/registry.json`, envelope `registry`; un conflicto de identidad va a `degraded[]` sin tumbar el init).
- **Migración verificada:** `vault_init --migrate-to DEST` planifica (ficheros, bytes, HEAD git); con `--execute` copia, verifica SHA-256 fichero a fichero y paridad de HEAD, y actualiza `registry.json` con `previous_path`. El origen no se borra nunca.
- **Notas:** el escritor del registro maestro se cableó el 2026-11-29 ([S-01](#3-seguimiento), [test_init_registro_maestro.py](../tests/test_init_registro_maestro.py)). `vault init` de la CLI de producto (runtime) no registra: es otro concepto.

### 1.2 Seccionado de carpetas

- **Entrada:** `vault_section` (listar, añadir, retirar, deshabilitar, habilitar secciones propias) · `vault_folder_registry` (carpetas que el vault tiene y el estándar no nombra) · `vault_section_index`.
- **Implementación:** fuente única en [kernel/registry.py](../vault/kernel/registry.py) (`SECTIONS`, `ORDERED_SECTIONS`: **23 secciones**, `00_System` … `21_QA` + `99_Index`); [indices/registro_de_secciones.py](../vault/indices/registro_de_secciones.py); [indices/carpetas.py](../vault/indices/carpetas.py) (`ServicioCarpetas`); [indices/seccion.py](../vault/indices/seccion.py) y [indices/reconstruccion.py](../vault/indices/reconstruccion.py) para el `index.md` de cada sección.
- **Cableado:** las tres tools por MCP; `vault_write` deriva el `type` de la carpeta (`tipo_por_carpeta`) y regenera el índice de sección.
- **Notas:** la lista de secciones fijada en tests está en [Mapa de conteos](MAPA-CONTEOS-Y-REGISTROS.md) (fila «Sección estándar del vault»).

### 1.3 Onboarding greenfield / brownfield

- **Entrada:** `vault_onboard --project N --path REPO [--mode auto|greenfield|brownfield] [--deep-ast] [--post-check]` · skill [vault-onboard](../agent/skills/vault-onboard/SKILL.md) · guía [MODO-AGENTICO-ONBOARDING](MODO-AGENTICO-ONBOARDING.md).
- **Implementación:** [scripts/vault_onboard.py](../scripts/vault_onboard.py) (arqueología git de solo lectura vía `kernel/procesos_git`, mapa de módulos, ADR retroactivos, infra y entorno, `_resolver_modo`, `_checklist_greenfield`, `_checklist_brownfield`, `_plan_de_sanacion_compacto`); `kernel/features_y_flujos`, `kernel/patrones_diseno`, `kernel/proyectos`.
- **Cableado:** envelope con `mode_resolution`, `greenfield_checklist` / `brownfield_checklist`, `sanacion_plan` (plan medido si el vault ya tenía notas del proyecto), `degraded[]`, `skipped_no_evidence[]`.
- **Notas:** conectado a sanación el 2026-11-29.

### 1.4 Sanación de vault ajeno

- **Entrada:** `vault_sanacion` (MCP, `lector`, read-only) · skill [vault-sanacion](../agent/skills/vault-sanacion/SKILL.md) · guía [MODO-AGENTICO-SANACION](MODO-AGENTICO-SANACION.md).
- **Implementación:** [ciclo_de_vida/sanacion.py](../vault/ciclo_de_vida/sanacion.py) (`FASES`: 12 fases; `plan_de_sanacion` mide audit, normas, índice y secciones ausentes, con veredicto `applies` / `clean` / `unknown`).
- **Cableado:** tool propia y, desde el onboard brownfield, `sanacion_plan`.
- **Notas:** 8 ficheros de test la nombran; es la más delgada de las características agénticas.

### 1.5 Write path único y CRUD de notas

- **Entrada:** `vault_write`, `vault_read`, `vault_search`, `vault_list`, `vault_append`, `vault_diff`, `vault_merge`, `vault_move`, `vault_delete`.
- **Implementación:** [autoria/repositorio.py](../vault/autoria/repositorio.py) + `autoria/append`, `listar`, `merge`, `ronda`; IO atómico, locks y frontmatter en `kernel/` (`escritura`, `bloqueo`, `frontmatter_escritura`); guards AP-20/21/22 en el catálogo.
- **Cableado:** las 9 por MCP; `vault_write` versiona en `.history/`, actualiza `search-index.json` y el índice de sección.

### 1.6 Notas tipadas por dominio

- **Entrada (25):** patrones (`vault_pattern_save/list`), diagramas (`vault_diagram_save/export`), conocimiento (`vault_knowledge_save/get`), runbooks (`vault_runbook_save/log`), infraestructura (`vault_infra_save/map`, `vault_env_save/matrix`), bibliografía, flujos, requisitos, tests y QA, decisiones de IA, incidentes y SLO, release, riesgos/privacidad/NCR, bugs.
- **Implementación:** `autoria/frontmatter`, `autoria/repositorio`, `autoria/conocimiento`, `autoria/patrones_diseno`, `autoria/runbook_log`, `grafo/env_matrix`.
- **Notas:** `vault_knowledge_get` (2 tests) y `vault_env_matrix` (3) son las de menos evidencia → [S-05](#3-seguimiento). Los módulos `autoria/knowledge_get.py` y `autoria/knowledge_save.py` no tienen importador de producción → [S-06](#3-seguimiento).

### 1.7 Vista del proyecto

- **Entrada:** `vault_project`, `vault_project_overview`, `vault_project_status`, `vault_timeline`.
- **Implementación:** `autoria/project_status`, `autoria/proyectos`, `kernel/proyectos`.
- **Notas:** `vault_timeline` solo aparece en 2 ficheros de test → [S-05](#3-seguimiento).

### 1.8 Código ↔ vault

- **Entrada:** `vault_code_module`, `vault_code_relation`, `vault_code_map`, `vault_code_query`, `vault_code_sync`, `vault_code_review`, `vault_code_tag` · skill [vault-code-review](../agent/skills/vault-code-review/SKILL.md).
- **Implementación:** [grafo/enlace_codigo.py](../vault/grafo/enlace_codigo.py), `grafo/repositorio`, `kernel/code_review`, `kernel/trazabilidad_codigo`.
- **Notas:** `vault_code_review` tiene skill pero solo 3 ficheros de test.

### 1.9 Grafo y enlaces

- **Entrada:** `vault_graph`, `vault_graph_merge`, `vault_graph_inspect`, `vault_graph_fix`, `vault_impact`, `vault_relation_add`.
- **Implementación:** `grafo/analisis`, `aristas`, `refresco`, `lectura`, `graph_fix`, `graph_inspect`, `link_safety`.
- **Notas:** 70 ficheros de test, pero **ninguna skill** la cita como entrada propia; la usan sanación (fase 8) y auditoría → [S-04](#3-seguimiento).

### 1.10 Índices, búsqueda y vocabulario

- **Entrada:** `vault_reindex`, `vault_master_index`, `vault_tags` (+ `vault_search`, en la fila 5).
- **Implementación:** [indices/bm25.py](../vault/indices/bm25.py), `indices/maestro`, `reconstruccion`, `coherencia`, `enumeracion`, `vocabulario`; composición en [runtime.py](../vault/runtime.py) (`componer_indices`, `comprobar_coherencia_indices`).
- **Notas:** `vault_master_index` aparece en 3 ficheros de test.

### 1.11 Consulta y contexto acotado

- **Entrada:** `vault_context_pack` (`--max-sensitivity`, PAT-7), `vault_subgraph`, `vault_query_parse`, `vault_preferences` (`--adapters`), `vault_model_profile`, `vault_arquitectura_en` · skill [vault-recordar](../agent/skills/vault-recordar/SKILL.md) · [Contrato del context pack](CONTRATO-CONTEXT-PACK.md).
- **Implementación:** `consulta/repositorio`, `query_parse`, `subgraph`, `safety`; `kernel/presupuesto_contexto`, `kernel/vigencia`; `ciclo_de_vida/arquitectura_en`.
- **Notas:** [meta_toolkit/estandar/evaluacion_memoria.py](../vault/meta_toolkit/estandar/evaluacion_memoria.py) (antes en `consulta/`; 412 líneas: recall@k, MRR, calibración de pesos, banco CRUD) **no tiene tool ni CLI**, solo un test → [S-02](#3-seguimiento). `vault_model_profile` aparece en 1 solo fichero de test → [S-05](#3-seguimiento).

### 1.12 Ingesta de fuentes externas

- **Entrada:** `vault_ingest` · skill [vault-ingest](../agent/skills/vault-ingest/SKILL.md).
- **Implementación:** paquete `vault/consulta` + `runtime`; anti-SSRF y pre-vuelo anti-poison en `kernel/safety`.

### 1.13 Seguridad y acceso cruzado

- **Entrada:** `vault_security_scan` · guards transversales en `vault_write` y en el preflight MCP.
- **Implementación:** [kernel/safety.py](../vault/kernel/safety.py) (anti-poison + CIA), [gobernanza/secret_scan.py](../vault/gobernanza/secret_scan.py), `gobernanza/security_rules`, [gobernanza/mcp_gobernanza.py](../vault/gobernanza/mcp_gobernanza.py) (`GobernanzaMCP`, expuesto por [gobernanza/tool.py](../vault/gobernanza/tool.py)), [kernel/acceso_baules.py](../vault/kernel/acceso_baules.py) (`evaluar_acceso_cruzado`, fail-closed, con paridad JS en `vault-mcp-server.mjs`).
- **Notas:** sin skill propia → [S-04](#3-seguimiento). Las funciones de **política de acceso** (`crear_plantilla_politica_acceso`, `validar_politica_acceso`, `escribir_politica_acceso`) → entran por `vault_init --access-policy show|init|validate|grant|revoke` desde el 2026-11-29 ([S-08](#3-seguimiento)); `consultar_notas_autorizadas` sigue sin entrada Python → [S-09](#3-seguimiento). `vault.gobernanza.tool` solo se invoca desde la comprobación del instalador y `python -m` → [S-07](#3-seguimiento).

### 1.14 Auditoría, calidad y deriva

- **Entrada:** `vault_audit`, `vault_validate`, `vault_gobernanza`, `vault_fuente_unica`, `vault_quality_check`, `vault_fundamentals`, `vault_mermaid_check`, `vault_quality_dashboard`, `vault_drift_detect`, `vault_infografia`.
- **Implementación:** [gobernanza/auditoria_runtime.py](../vault/gobernanza/auditoria_runtime.py), `gobernanza/repositorio`, `fuente_unica`, `controles`, `insights`; `kernel/audit_catalog`, `kernel/normativa/`.
- **Notas:** `vault_quality_dashboard` aparece en 3 ficheros de test.

### 1.15 Corrección automática

- **Entrada:** `vault_fix_brackets`, `vault_frontmatter_heal`, `vault_frontmatter_completar`, `vault_supersede` (+ `vault_graph_fix`, en la fila 9).
- **Implementación:** `autoria/fix_brackets`, `frontmatter_heal`, `frontmatter_completar`, `supersede`.

### 1.16 Durabilidad: backup, restore, cuarentena, undo

- **Entrada:** `vault_backup`, `vault_backup_list`, `vault_restore`, `vault_backup_base64` y `vault_restore_base64` (**solo MCP**, JS nativo), `vault_quarantine`, `vault_undo`, `vault_history_compact` · skill [vault-backup](../agent/skills/vault-backup/SKILL.md).
- **Implementación:** `durabilidad/snapshot`, `restauracion`, `cuarentena`, `modelo`, `repositorio`; `ciclo_de_vida/history_compact`.
- **Notas:** `vault_history_compact` aparece en 3 ficheros de test.

### 1.17 Versionado del estándar y migración

- **Entrada:** `vault_standard_upgrade`, `vault_migrate_docs`, `vault_migrate_rollback`.
- **Implementación:** `ciclo_de_vida/repositorio`; versión en `kernel/version.py` (`CURRENT_VERSION`).
- **Notas:** un upgrade que falla a medias devuelve `UPGRADE_INCOMPLETE` y el reintento es idempotente (A-4, 2026-11-29).

### 1.18 Sesión, rondas, banderas y curación

- **Entrada:** `vault_ronda` (`--flag`, perfil `ejecutor`), `vault_delta`, `vault_propagate` (`--curate-plan`, `--curate-apply`, `--mark-contradicts`), `vault_change_log`, `vault_log_error` · skills [vault-sesion](../agent/skills/vault-sesion/SKILL.md), [vault-curate](../agent/skills/vault-curate/SKILL.md), [vault-mejora-continua](../agent/skills/vault-mejora-continua/SKILL.md).
- **Implementación:** `autoria/ronda`, `autoria/banderas` + `kernel/banderas` (`.flags.jsonl`, SP-05), `autoria/bitacora`, [ciclo_de_vida/curacion.py](../vault/ciclo_de_vida/curacion.py) (puerto `BitacoraCambios`), `kernel/protocolo_de_sesion`.

### 1.19 Tokens y presupuesto

- **Entrada:** `vault_tokens`, `vault_token_counter` (MCP); `vault_token_service` (CLI, **no expuesta en MCP**).
- **Implementación:** `consulta/token_counter`, `consulta/repositorio`.
- **Notas:** sin skill → [S-04](#3-seguimiento). `vault_tokens` aparece en 3 ficheros de test.

### 1.20 Skills y SDD

- **Entrada:** `vault_sdd_init` · 15 skills en [agent/skills/](../agent/skills/) (catálogo en [SKILLS.md](SKILLS.md)).
- **Implementación:** `ciclo_de_vida/repositorio`.

### 1.21 Transporte: CLI de producto, CLI consolidada y MCP

- **CLI de producto (`vault`):** [product_cli.py](../vault/product_cli.py): `tools list|show`, `run`, `init`, `doctor`, `status`, `mcp-path`; ejecución en el mismo intérprete por [ejecutor.py](../vault/ejecutor.py).
- **CLI consolidada (checkout):** [cli/vault_cli.py](../cli/vault_cli.py): `groups`, `find`, `show`, `doctor`, `run`, `plan`, `batch`, `scan` ([cli/COMMANDS.md](../cli/COMMANDS.md)).
- **MCP:** [mcp/nodejs/vault-mcp-server.mjs](../mcp/nodejs/vault-mcp-server.mjs): **101 tools expuestas**, perfiles `lector` < `ejecutor` < `operador` (`VAULT_MCP_ROL`), perfiles de token, 2 tools JS nativas.
- **Composición:** [runtime.py](../vault/runtime.py) es la raíz de composición (quién se ofrece a quién al arrancar una tool).

### 1.22 Meta-gobernanza del estándar

- **Entrada (30, solo checkout, fuera de la wheel):** `vault_gate`, `vault_arch`, `vault_blueprint`, `vault_servicio`, `vault_fix_all`, `vault_norms`, `vault_norms_coherence`, `vault_doc_sync`, `vault_doc_counts`, `vault_doc_staleness`, `vault_toolkit_audit`, `vault_smoke`, `vault_criterios`, `vault_produccion`, `vault_metricas`, `vault_changelog_check`, `vault_error_contract`, `vault_foreign_check`, `vault_noop_audit`, `vault_blame_audit`, `vault_ciclos`, `vault_clones`, `vault_esquema`, `vault_excepcion_declarada`, `vault_kernel`, `vault_procesos_git`, `vault_recursos`, `vault_tests_higiene`, `vault_voice`, `vault_silencio`.
- **Implementación:** [vault/meta_toolkit/](../vault/meta_toolkit/) (`capacidades`, `naturalezas`, `catalogo_producto`, `estandar/carriles`, `estandar/firma_sitio`, `protocolo_de_sesion`).
- **Notas:** [meta_toolkit/estandar/corredor_suite.py](../vault/meta_toolkit/estandar/corredor_suite.py) (plan de workers por hardware) solo tiene llamador en tests → [S-03](#3-seguimiento). `vault_clones`, `vault_doc_staleness`, `vault_esquema` y `vault_procesos_git` aparecen en 1 fichero de test cada una.

## 3. Seguimiento

Lo implementado que no llega al usuario, o le llega a medias. Cada fila se cierra con evidencia (commit, test o tool) y se marca `cerrado`, sin borrarla (no-derogación).

| ID | Característica | Hallazgo | Evidencia (2026-11-29) | Siguiente paso | Estado |
|---|---|---|---|---|---|
| S-01 | Generación de baúles | El registro maestro estaba implementado, pero solo se leía | `registrar_baul_maestro` tenía 0 llamadores de producción. **Cierre 2026-11-29:** `vault_init --name` registra siempre (`origin: master`); `--register` registra un vault en ruta propia (`origin: external`), opt-in porque escribe en la casa del usuario; idempotente; conflicto → `degraded[]`. Fijado por `tests/test_init_registro_maestro.py` (4 tests) | — | cerrado |
| S-08 | Seguridad · Generación de baúles | La política de acceso entre baúles y la migración verificada estaban implementadas, pero sin entrada | **Cierre 2026-11-29:** `vault_init --access-policy show\|init\|validate\|grant\|revoke` (solo la política del vault propio; toda escritura validada antes de disco; `init` no pisa; un grant a sí mismo, comodín o con escritura se rechaza) y `vault_init --migrate-to DEST [--execute]` (`verificar_migracion_baul`). Fijado por `tests/test_init_politica_y_migracion.py` (4 tests) | — | cerrado |
| S-09 | Seguridad | `consultar_notas_autorizadas` (búsqueda cruzada filtrada por política) sin entrada Python | `vault_search` tiene backend JS nativo en el MCP (`jsNativeSearch`), y las sesiones cruzadas del MCP ya aplican `access-policy.json` en JS: añadir el parámetro solo al script partiría el contrato por camino de acceso (AP-48) | Decidir si la consulta cruzada por CLI merece entrada (con paridad JS) o si el camino MCP basta; en el segundo caso, documentar `consultar_notas_autorizadas` como motor de referencia de la paridad | abierto |
| S-02 | Consulta y contexto | Banco de evaluación de memoria sin entrada | `vault/consulta/evaluacion_memoria.py`, 412 líneas, 1 test, 0 importadores de producción | Cablearlo como subcomando de una tool de consulta existente o declararlo herramienta de laboratorio | cerrado como decisión: ADR-0012 B2 (2026-12-02), herramienta de laboratorio en `vault/meta_toolkit/estandar/`, fuera de la wheel |
| S-03 | Meta-gobernanza | Plan de workers por hardware sin llamador | `vault/meta_toolkit/estandar/corredor_suite.py`, 162 líneas, solo `tests/test_corredor_suite_hardware.py` | Conectarlo a `vault_test_scope` / `perfil_suite` o anotarlo `superseded_by:` | abierto |
| S-04 | Grafo · Seguridad · Tokens | Características sin skill que guíe al agente | Ninguna `SKILL.md` las cita como entrada propia | Valorar si alguna merece skill o si basta una sección en una skill existente (`vault-toolkit-audit`, `vault-recordar`) | abierto |
| S-05 | Varias | Tools de runtime con 1–3 ficheros de test que las nombran | `vault_model_profile` 1 · `vault_knowledge_get` 2 · `vault_timeline` 2 · `vault_code_review`, `vault_env_matrix`, `vault_history_compact`, `vault_master_index`, `vault_quality_dashboard`, `vault_tokens` 3 | Un test de contrato acotado por tool, sin batería larga | abierto |
| S-06 | Notas tipadas | Módulos `autoria/knowledge_get.py` y `autoria/knowledge_save.py` sin importador de producción | Las tools usan `autoria/conocimiento`; los dos módulos aparecen en 2 tests | Verificar si son shims de compatibilidad; si lo son, declararlo en su docstring | abierto |
| S-07 | Seguridad | Preflight `GobernanzaMCP` expuesto por `python -m vault.gobernanza.tool` | Solo lo invocan la comprobación de `vault/install.py` y la línea de comandos; 0 tests nombran `mcp_gobernanza` | Confirmar si el servidor MCP lo usa (o su equivalente JS) y fijarlo con un test | abierto |
| S-11 | Inventario (columna Tests) | La columna «Tests» de la tabla del §1 mide menciones de la tool en `tests/test_*.py` y quedó detrás del disco: el recuento del 2026-12-04 con la definición de §4 difiere en varias filas (p. ej. fila 2: 43 publicado frente a 196 recalculado; fila 22: 209 frente a 222) | Recuento completo aplicado el 2026-12-04 (PLAN-CURE S3.1), guardado en el run de teseo (`inventario-computado.json`) | Recalcular la columna al cerrar cada release o convertirla en derivada (el propio §4 lo apunta) | abierto |

## 4. Cómo se midió y cómo repetirlo

1. **Tools → característica:** `tools-catalog.json` (`group`, `exposed_via_mcp`, `perfil_minimo`, `status`); cada tool asignada a una sola fila, y la suma comprobada contra las 130 activas.
2. **Implementación:** imports `from vault.<contexto>.<módulo>` en `scripts/<tool>.py`, sin contar `vault.kernel` (es transversal a todas).
3. **Cableado sin llamador:** por cada módulo de `vault/`, ficheros de `scripts/`, `vault/` y `cli/` que lo importan, contando los imports relativos; un módulo con 0 importadores de producción es candidato al seguimiento, y se verifica a mano antes de anotarlo (los alias de 14 líneas de `kernel/` y `meta_toolkit/` son compatibilidad, no hallazgos).
4. **Tests y skills:** búsqueda del nombre de la tool como palabra en `tests/test_*.py` y en `agent/skills/*/SKILL.md`.

Al añadir una característica o cerrar una fila de seguimiento, actualiza este documento y su fecha `revisado:`. Si el inventario empieza a derivar de los registros, el paso natural es convertirlo en derivado (generado por una tool de meta-gobernanza) en vez de mantenerlo a mano.
