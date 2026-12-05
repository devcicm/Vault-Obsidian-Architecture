<!-- propiedad: CARLOS IVAN CM · revisión: manual · revisado: 2026-12-05 -->
# Fuentes únicas de verdad

> Volver a [AGENTS.md](../../AGENTS.md). Si necesitas un dato de estos, léelo
> del registro — no lo redefinas ni lo copies.

| Dato | Fuente |
|---|---|
| Normas AP/PAT/SP/CN y su enforcement | `vault_norms_catalog` (dueño `vault/kernel/normativa/norms_catalog.py` desde 2026-10-31; antes `vault/kernel/norms_catalog.py`, desde 2026-10-16) — **hoja del núcleo desde v40.27**. Importa de aquí si solo necesitas el dato; `vault_norms` sigue reexportándolo, pero entrar por la fachada arrastra el motor y sus once dependencias |
| Dirección de cada frontera entre contextos | `vault_arch.PRESUPUESTO_DE_CRUCES` (un par nuevo bloquea la puerta) |
| Vocabulario de `status` (12 valores) | `vault_norms.STATUS_VOCAB` |
| Clase de documento de cada sección (Diátaxis + `registro` + `indice`) | `vault_registry.SECTION_DOCUMENTACION`; el SDD `06-documentation-methodology.md` la publica derivada |
| Ejes de trazabilidad y versionado por clase de documento, y su correlación con el `status` | `vault_registry.EJES_DOCUMENTACION` + `MODOS_DE_VERSION` + `modo_de_version`; el régimen de cada estado lo deriva `vault_registry.regimen_de_estado` de `vault_norms_catalog.STATUS_TRANSITIONS`. El SDD 06 los publica derivados, con la correlación versión → contrato de `vault_contrato_nota.HISTORIA` |
| Fundamentos F1–F8 y dimensiones DQ | `scripts/vault_fundamentals_catalog.py` — hoja del núcleo desde v40.28 (AP-62); `vault_fundamentals` lo reexporta, pero entrar por ahí arrastra el verificador |
| Tríada CIA, FAIR, V's del Big Data, cobertura ISO | `vault_fundamentals_catalog.FRAMEWORK_REGISTRIES` |
| Matriz de trazabilidad concepto → métrica → tool | `vault_fundamentals.TRACEABILITY_MATRIX` — no está en el catálogo hoja ni en `FRAMEWORK_REGISTRIES` |
| Versión vigente del estándar (en código) | `vault_version.CURRENT_VERSION` — hoja del núcleo desde v40.28. El banner, la tabla de versiones, el badge y `pyproject.toml` son documentación y los vigila `tests/test_version_coherence.py` (`vault_doc_counts` vigila cifras, no la versión) |
| Criterio «esto es documentación del estándar, no una nota» y tabla de penalizaciones | `vault_audit_catalog` — hoja del núcleo desde v40.28 |
| Gramática de Mermaid (tipos y validadores) | `vault_mermaid_reglas` — hoja del núcleo desde v40.28; `vault_mermaid_check` es el que recorre el vault aplicándola |
| Causa de un fallo del **dominio** (vocabulario cerrado; cuántas entradas lo dice `CAUSAS`) | `vault/kernel/fallos.py` — `CAUSAS` + `FalloDeDominio`. Hoja del núcleo: sin un solo import fuera de `typing`. El dominio nombra qué pasó; **no** construye el envelope ni conoce `ERROR_CATALOG` |
| Traducción causa del dominio → código del catálogo | `vault.kernel.errores.MAPA_DE_FALLOS` + `traducir_fallo` (núcleo desde v40.34, para que el código instalado no copie la tabla); `vault_errors` la reexporta y `emit_fallo` la emite con traza. Un solo sitio: repartirla entre adaptadores es AP-57 cometido al cumplir AP-52 |
| Catálogo de tools expuesto por MCP | `scripts/vault_mcp_catalog.py` → `mcp/nodejs/tools-catalog.json` |
| Raíz del vault en runtime | `vault_io.get_vault_root()` / `set_vault_root()` |
| Cómo se detectó esa raíz (confianza) | `vault_io.vault_root_origin()` / `vault_root_is_confident()` |
| Contrato de tools (`tool-spec.json`) | `vault_io.tool_spec_path()` → `<vault>/00_System/`; `resolve_tool_spec()` con fallback legacy |
| Decisiones de arquitectura de este repo (ADR) | `docs/adr/NNNN-*.md`. Un comentario del código que cita un ADR apunta a uno que existe (AP-72, `vault_doc_sync --check`); un ADR aceptado se sustituye con uno nuevo, no se reescribe, y lo ya editado tras aceptarse lo declara `tests/test_propiedad_docs.py` con su motivo |
| Clase Diátaxis de cada documento de `docs/` y la que falta | `vault_registry.DOCS_DEL_REPO` + `HUECOS_DOCS_DEL_REPO`; `docs/README.md` publica el hueco |
