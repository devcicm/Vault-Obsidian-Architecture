# Glosario de conceptos del baúl (VOA)

<!-- propiedad: CARLOS IVAN CM · revisión: manual · revisado: 2026-12-02 -->

> **Para qué sirve:** fija, uno a uno, cada concepto con el que se piensa el baúl
> y el mecanismo concreto del repositorio que lo materializa. Si un concepto no
> tiene mecanismo, o tiene dos, aparece en la sección «Brechas».
>
> **Cómo se lee:** cada fila es una relación *concepto ↔ mecanismo*, uno a uno
> (*peer-to-peer*). Los marcadores siguen la voz del estándar:
> **Observado** (medido en el código el 2026-12-02), **Propuesta** (no decidido).
> Este documento se escribe a mano: no es derivado y ninguna puerta lo regenera.

## 1. La idea en una frase

El **baúl** (VOA, *Vault Obsidian Architecture*) es una **memoria**: la suma de
todos sus **recuerdos**. Cada recuerdo es una **nota** con **tipo**, **dueño**,
**origen**, **estado** e **historia**, que **pertenece** a un proyecto y una
sección, se **relaciona** con otras por un **grafo**, y solo entra o cambia
cumpliendo un **contrato** vigilado por **normas**, **reglas**, **guards** y **hooks**.
Todo lo que pasa queda **trazado** y es **observable**.

## 2. Conceptos y su mecanismo

| Concepto | Definición en el baúl | Mecanismo que lo materializa (Observado) |
|---|---|---|
| **Baúl** | El contenedor gobernado: una carpeta de Markdown + JSON/JSONL + Git | Raíz `VAULT_ROOT`; secciones `00_System` … `19_Audits` declaradas en `vault/kernel/registry.py` |
| **Memoria** | La suma de todos los recuerdos del baúl, consultable en conjunto (`superseded_by: manifiesto §Memoria y recuerdo`, ADR-0013) | `vault_search` (BM25), `vault_context_pack`, `vault/meta_toolkit/estandar/evaluacion_memoria.py` (laboratorio, fuera de la wheel; ADR-0012) |
| **Recuerdo** | Una unidad de memoria: una nota con frontmatter (`superseded_by: manifiesto §Memoria y recuerdo`, ADR-0013) | Un `.md` escrito por `vault_write` / `vault_append` (write path único) |
| **Nodo** | Un recuerdo visto como vértice del grafo | Cada nota; `vault/grafo/` la indexa |
| **Relación (grafo)** | Arista dirigida entre dos nodos | Wiki-links `[[...]]` del cuerpo, `superseded_by:` y `relations:` tipadas (`depends_on`, `implements`, `validates`, `decided_by`; [ADR-0009](adr/0009-relaciones-tipadas.md)) en frontmatter; `vault/grafo/aristas.py`; las tipadas las lee `vault_graph_merge` |
| **Tipo** | Qué clase de recuerdo es (ADR, Pattern, Requirement…) | Campo `type`; `SCHEMA_POR_TIPO` en `vault/kernel/registry.py` |
| **Clasificación** | Ubicación del tipo dentro de una taxonomía | Sección (carpeta) + `tags` (`00_System/tag-registry.json`) + clase documental de la sección |
| **Catálogo** | Lista canónica y única de algo que se puede elegir | `tools-catalog.json`, `ERROR_CATALOG` (`vault/kernel/errores.py`), catálogo de normas (`vault_norms_catalog`), `tag-registry.json` |
| **Esquema** | Forma que debe tener un recuerdo de un tipo | `SCHEMA_POR_TIPO` (`prometido` / `escribe`), `scripts/vault_ontology.json` |
| **Contrato** | Promesa verificable entre una tool y quien la usa | Envelope `{ok, error_code, recovery, nextActions}`; `00_System/tool-contracts.json`; `docs/CONTRATO-*.md` |
| **Norma** | Regla nombrada, con porqué, severidad y enforcement | Paquetes `normas/<código>/` (AP, CN, PAT, SP) con `norma.py`, `porque.md`, `guard.py`, `heal.py` y test |
| **Regla** | Condición concreta que una norma hace cumplir | La función a la que apunta `guard.py`; reglas de frontmatter extensibles del vault (`docs/FORK.md`) |
| **Guard** | Código que comprueba una regla y bloquea o informa | `normas/*/guard.py`, `vault/kernel/safety.py` (anti-poison, CIA), puertas de `vault_gate` |
| **Hook** | Punto de enganche que ejecuta un guard en un momento del ciclo | Registro único `PUNTOS_DE_GANCHO` (`vault/kernel/ganchos.py`): `pre-escritura` (`atomic_write_text`), `pre-borrado` (`vault_delete`) y `pre-commit` (`.githooks/pre-commit`); hook del vault en `docs/FORK.md` |
| **Decisión** | Elección registrada con responsable humano | ADR (`03_Decisions`, `docs/adr/`), skill `vault-decision`, AP-64 (`responsable` ≠ `agent`) |
| **Origen** | De dónde vino un recuerdo (fuente externa, sesión, ingesta) | Campo `origin` (`session`, `ingest`, `onboard`, `migration`, `manual`) en el vocabulario `ORIGENES`; `completar_identidad` escribe `session` en los `*_save` de dominio y `vault_write` en ADR y Session ([ADR-0007](adr/0007-bloque-de-identidad-comun.md) y su adenda); `vault_ingest` escribe `ingest` (con `source`) y `vault_onboard` escribe `onboard`. Desde P1b (2026-12-02) `vault_migrate_docs` escribe `migration`, y el ERD, `vault_code_module` y el reporte de curación escriben `session` vía `Frontmatter.identidad`. `manual` aún no lo escribe ninguna tool |
| **Dueño** | Persona que responde por un recuerdo | Campo `owner` en los `*_save` de dominio que pasan por `completar_identidad` (por defecto, el `responsable` de `00_System/reglas.json` o el hueco `sin-asignar`); AP-64 lee `owner` como alias de `Responsable:` ([ADR-0007](adr/0007-bloque-de-identidad-comun.md)). También lo escriben `vault_write` (ADR con `sin-asignar`, Session con el responsable), `vault_ingest` y `vault_onboard`; B1 está en 0 |
| **Propiedad** | Qué contexto del código es dueño de cada operación | Contextos acotados de `docs/ARQUITECTURA.md`; puertos del kernel (`vault/kernel/puertos.py`); AP-57 (una sola implementación) |
| **Pertenencia** | A qué proyecto y sección pertenece un recuerdo | Campo `project` + carpeta de sección |
| **Estado** | Situación actual de un recuerdo en su ciclo de vida | Dos ejes declarados ([ADR-0008](adr/0008-un-solo-campo-de-estado.md)): `status` (vocabulario `STATUS_VOCAB`, 12 valores; transiciones en `regimen_de_estado`) y el `*_state` de dominio de `DOMAIN_STATUS_VOCABS`. `incoherencias_de_estado` avisa si no concuerdan |
| **Historia** | Lo que un recuerdo fue antes: sus versiones | Git + cadena `supersedes` / `superseded_by` (no-derogación) + instantáneas `vault/durabilidad/snapshot.py` |
| **Historial** | El registro cronológico de operaciones sobre el baúl | Fuente: `00_System/.change-log.jsonl` (una fila por operación: `action`, `path`, `reason`, `agent`, `timestamp`), escrita vía puerto `BitacoraCambios` (`vault/autoria/bitacora.py`) y, desde BUG-041, por `escribir_nota_de_dominio`. `00_System/change-log.md` es su vista legible, derivada. Es un **registro de operaciones** (§3.8). Antes decía solo `change-log.md` y `.flags.jsonl`; el `.md` no es la fuente |
| **Trazabilidad** | Poder ir de un efecto a su causa y autor | `agent` en frontmatter, `round_id` de `vault_ronda`, marcas `@vault` en código (`vault_code_tag`), `TRACEABILITY_MATRIX` (`scripts/vault_fundamentals.py`) |
| **Cadena** | Secuencia causal y cronológica de hechos, efectos y eslabones faltantes (`→` efecto ocurrido; `✗` eslabón que faltó) que une registros de un mismo caso | Sección `### Cadena`, `hilo` (`h-AAAAMMDD-tema`), `vinculos` (`causado_por`, `corrige`, `repite`), `trace_id`/`span_id` y `superseded_by` |
| **Observabilidad** | Ver desde fuera la salud del baúl sin leer cada nota | `02_Observability`, `vault_metricas`, `quality-index.json`, `vault_audit`, puertas de `vault_gate` |
| **Transparencia** | Que se vea lo que pasa en el baúl, sin nada en silencio: qué se **sabe** (conocimiento), qué se **hizo** (operaciones) y qué **datos** se tocaron, se omitieron o se ocultaron, y por qué. Va más allá de la observabilidad (la salud vista desde fuera) y de la trazabilidad (ir del efecto a la causa): cada respuesta explica cómo llegó a lo que devuelve y qué no pudo comprobar (RDD-23, [ADR-0019](adr/0019-transparencia.md)) | Conocimiento: marcadores epistémicos (Observado, Inferencia, Propuesta, Decisión, Sin verificar) y `origin`. Operaciones: `00_System/.change-log.jsonl`, `vault_says`, `resuelta_por`, `resolved_from` y `vigente_en` en `vault_read`. Datos: `incomplete`/`skipped` en `vault_search`, `frontmatter_error`, `poison_warning`, `PERMISSION_DENIED` que nombra el nivel CIA, `unreadable_notes`. Guard: `vault_silencio` (un `except` que omite deja rastro o declara `# silencio: limpieza\|default`) |
| **Dirección de memoria** | Dónde vive un recuerdo, de lo general a lo particular: zona › estante › nota › sección › rango. Es la etiqueta de ubicación de 5S/Seiton («un lugar para cada cosa»): como un artículo en un rack, se dice en qué área, rack, nivel y hueco está. Una consulta devuelve direcciones, no solo notas, y se lee únicamente esa zona; se navega hacia atrás por referencias y hacia delante por el grafo (RDD-22, [ADR-0018](adr/0018-direccion-de-memoria.md)) | Derivada, no guardada: ruta de sección + subcarpetas + encabezados. `vault/kernel/direccion.py`; `vault_search --direcciones`, `vault_read --path "nota.md#Encabezado"`, resolución por `move-log.json` y `superseded_by`, `vault_subgraph --seeds` acepta direcciones |
| **Tópico** (tema, ámbito) | De qué **trata** un recuerdo de conocimiento: su asunto. Es independiente de su tipo (`category`: concepto, api, glosario…), de su pertenencia (`project`) y de su ubicación (sección). Un mismo tópico reúne conocimiento de varios proyectos y tipos; una nota puede tratar más de uno (RDD-24, [ADR-0020](adr/0020-topico-del-conocimiento.md), aceptado B) | **Implementado (2026-12-03):** campo `topic:` (lista) en el frontmatter, escrito por `vault_knowledge_save --topic` y `vault_write --topic`; vocabulario en la faceta `topic` de `canonical_tags` (`domain` como alias leído); fuera del vocabulario avisa en `topic_warning`. `vault_search --topic` y `vault_context_pack --topic` filtran; `vault_tags` deriva `99_Index/topic-index.md` y propone tópicos en seco (`--propose-topics`). B14 cerrada |

## 3. Vocabulario ampliado (por familias)

Palabras que el repo ya usa a diario (la cifra es cuántas veces aparece en
`vault/`, `scripts/`, `normas/`, `agent/`, `docs/`, `mcp/nodejs` y el manifiesto,
medido el 2026-12-02) y que completan los 26 conceptos de la sección 2.

### 3.1 Trabajo y tiempo

| Concepto | Definición en el baúl | Mecanismo (Observado) | Usos |
|---|---|---|---|
| **Sesión** | Periodo de trabajo de un agente con el baúl | Nota de tipo Session; `vault/kernel/protocolo_de_sesion.py`; skill `vault-sesion` | 488 |
| **Ronda** | Unidad de trabajo que se abre y se cierra con traza | `vault_ronda` (`round_id`) | 369 |
| **Ciclo de vida** | Recorrido de un recuerdo de borrador a archivado | Transiciones de `status` (`regimen_de_estado`); contexto `vault/ciclo_de_vida/` | 297 |
| **Vigencia** | Si un recuerdo sigue valiendo hoy | `vault/kernel/vigencia.py`; lo `superseded_by` deja de estar vigente | 262 |
| **Frescura** | Cuánto hace que se comprobó un recuerdo | Frescura de índices y secciones (`vault/indices/seccion.py`), `vault_context_pack` | 348 |
| **Versión** | Identidad de un estado publicado del estándar | `vault/kernel/version.py`; versión de la wheel | 2212 |

### 3.2 Seguridad y confianza

| Concepto | Definición en el baúl | Mecanismo (Observado) | Usos |
|---|---|---|---|
| **Integridad** | El recuerdo no se corrompe ni cambia sin traza | Escritura atómica, huella (`vault/kernel/huella.py`), triada CIA en `safety.py` | 406 |
| **Confidencialidad** | Solo lo ve quien debe | Campo `cia_sensitivity` (ADR-0014); triada CIA (`vault/kernel/safety.py`); `--max-sensitivity` de `vault_context_pack` | 11 |
| **Disponibilidad** | El baúl responde cuando se le pide | Triada CIA; presupuestos de tiempo (`presupuesto_de_vault`) | 222 |
| **Sensibilidad** | Nivel de secreto de un recuerdo | Campo `sensitivity`; filtro de `vault_context_pack` | 321 |
| **Envenenamiento** | Entrada que intenta manipular al agente | Anti-poison de `vault/kernel/safety.py`; pre-vuelo de `vault_ingest` | 282 |
| **Secreto** | Dato que nunca debe entrar al baúl | `vault/gobernanza/secret_scan.py` | 450 |
| **Rol / perfil** | Qué puede hacer cada quien | Perfiles MCP `lector` < `ejecutor` < `operador`, `VAULT_MCP_ROL` (SP-04) | 461 |
| **Privacidad** | Trato de datos personales | `vault_privacy_save` (notas de privacidad con retención) | 140 |

### 3.3 Salud y cuidado del baúl

| Concepto | Definición en el baúl | Mecanismo (Observado) | Usos |
|---|---|---|---|
| **Sanación** | Reparar un baúl sin borrar nada | `vault_sanacion`, `vault/ciclo_de_vida/sanacion.py`, skill de 12 fases | 1046 |
| **Curación** | Consolidar banderas y contradicciones | `vault_propagate --curate-plan/--curate-apply`, `vault/ciclo_de_vida/curacion.py` | 230 |
| **Cuarentena** | Aislar un recuerdo dudoso sin perderlo | `vault_quarantine`, `vault/durabilidad/cuarentena.py`; carpeta `20_Quarantine/` con su `.quarantine-ledger.json` (sección sensible por defecto) | 431 |
| **Bandera** | Señal de algo por revisar (`FLAG-NNN`) | `.flags.jsonl` (`vault/kernel/banderas.py`, SP-05) | 272 |
| **Candidato a automatizar (RSC-6)** | Procedimiento repetido a mano tres veces sobre un mismo destino | Bandera `procedimiento` (`TIPOS_BANDERA`); con 3 o más sin contar las `dismissed`, `vault_propagate --curate-plan` lo lista en `automation_candidates` | 16 |
| **Contradicción** | Dos recuerdos que afirman cosas opuestas | `vault_propagate --mark-contradicts` (PAT-7) | 178 |
| **Huérfano** | Recuerdo sin relaciones en el grafo | `vault_graph` (`orphans`) | 442 |
| **Enlace roto** | Relación que apunta a un nodo inexistente | `vault_graph` (`brokenLinks`, AP-14), auditoría de enlaces | 146 |
| **Deriva** | Un derivado o entorno ya no coincide con su fuente | `vault_drift_detect`; hook `pre-commit` (`vault_fix_all --staged`) | 395 |

### 3.4 Durabilidad

| Concepto | Definición en el baúl | Mecanismo (Observado) | Usos |
|---|---|---|---|
| **Instantánea** | Copia congelada del baúl en un momento | `vault/durabilidad/snapshot.py`; skill `vault-backup` | 715 |
| **Recuperación** | Volver a un estado sano tras un fallo | `vault_restore` (`vault/durabilidad/restauracion.py`); campo `recovery` del envelope | 483 |
| **Atomicidad** | Una escritura ocurre entera o no ocurre | Escritura atómica del kernel (`vault/kernel/escritura.py`) | 726 |
| **Lock** | Turno exclusivo para escribir | `vault/kernel/bloqueo.py` | 599 |
| **Idempotencia** | Repetir una operación no cambia el resultado | Snapshot, restauración y producto (`vault/durabilidad/`, `vault/ciclo_de_vida/producto.py`) | 194 |
| **Saga / compensación** | Deshacer pasos ya hechos si uno falla | `vault/kernel/ciclo_ejecucion.py`; curación y restauración | 108 |
| **Retención / olvido** | Cuánto se guarda y cuándo se archiva | Retención de cuarentena y de privacidad; `vault_history_compact` | 1246 |

### 3.5 Gobierno y verificación

| Concepto | Definición en el baúl | Mecanismo (Observado) | Usos |
|---|---|---|---|
| **Puerta** | Control que debe pasar antes de cerrar | `vault_gate`; [PUERTAS.md](PUERTAS.md) | 988 |
| **Carril** | Nivel de exigencia: `dev`, `merge`, `release` | [CARRILES.md](CARRILES.md) | 172 |
| **Baseline** | Deuda admitida que solo puede encoger | `scripts/*-baseline.json`, `vault/kernel/baseline.py` | 1427 |
| **Deuda** | Lo que se sabe roto y está anotado | Baselines; deuda viva de [BLUEPRINT.md](BLUEPRINT.md) | 1179 |
| **Hallazgo** | Defecto encontrado con evidencia | Sanación, revisión de código (`vault_code_review`), auditorías | 819 |
| **Evidencia** | Prueba que sostiene una afirmación | Marcador **Observado**; evidencia en sanación y evaluación de memoria | 634 |
| **Excepción declarada** | Regla eximida con motivo escrito | En una nota, el campo `exceptions:` con `norma`, `motivo` y `owner` humano (`vault/kernel/normativa/excepciones.py`, [ADR-0010](adr/0010-subtipo-y-gobierno-del-ciclo.md)) | 6 |
| **Aprobación** | Visto bueno humano, distinto de la autoría | `Responsable:` del ADR (AP-64) | 108 |
| **No-derogación** | Nada se borra: se sustituye con historia | `superseded_by` en tools, normas y notas | 241 |
| **Fuente única** | Cada dato vive en un solo sitio | `vault/gobernanza/fuente_unica.py` | 58 |
| **Derivado** | Generado desde una fuente; no se edita a mano | `vault_fix_all`; docs derivados de `vault_arch`, `vault_blueprint`… | 837 |
| **Métrica** | Número que resume la salud de algo, con dirección de mejora y objetivo fechado | `vault_metricas` ([METRICAS.md](METRICAS.md), derivado), `quality-index.json`; contadores de brecha en `registry.medir_brechas()` | 526 |
| **Familia de error** | Grupo de errores con la misma causa raíz | Familias `F1..F13` (skill `vault-mejora-continua`); ranking y fichas en [lecciones por familia](auditorias/2026-11-29-lecciones-por-familia.md) | 248 |
| **Promesa al consumidor** | Lo que se garantiza a quien instala (versión, plataforma, dependencia, red) | `vault_produccion.PREGUNTAS`; [Guía de producción](GUIA-DE-PRODUCCION.md) (derivada). Una promesa sin ejecutor se declara `descubierta` con motivo | — |
| **Saldo de lo prometido** | Cómo se resuelve un campo que el esquema promete y nadie escribe | `PROMETIDO_SALDADO` en `vault/kernel/registry.py` con cuatro formas: `escrito_despues`, `superseded_by`, `sin_fuente` y `si_se_da` (se escribe solo si quien llama da el dato, como `coverage`) | — |
| **Veredicto de proceso** | Si un proceso con etapas cierra de punta a punta | Completo, parcial, incompleto, corto o roto; [Inventario de procesos](INVENTARIO-DE-PROCESOS.md) | — |
| **Hallazgo de gobierno** | Lo que el estándar declara y el vault del usuario no hace cumplir | `G-01..G-12` en la [Auditoría de gobierno](AUDITORIA-DE-GOBIERNO.md), todos cerrados | — |
| **Registro canónico** | El único sitio que fija una cifra o una lista | [Mapa de conteos y registros](MAPA-CONTEOS-Y-REGISTROS.md): dueño, comando que regenera y tests que fijan la cifra | — |
| **Comprobar antes de corregir** | Medir la premisa antes de cambiar el sistema; si es falsa, se corrige el observador | Lección del 2026-12-02: las premisas de ADR-0008 y de B8 resultaron falsas y se cerraron con catálogo y guard en vez de campos duplicados | — |

### 3.6 Entrada, salida y forma

| Concepto | Definición en el baúl | Mecanismo (Observado) | Usos |
|---|---|---|---|
| **Ingesta** | Traer una fuente externa al baúl | `vault_ingest` (anti-SSRF) | 288 |
| **Contexto (pack)** | Recuerdos elegidos para una tarea; es el **contexto de tarea** de §3.8 | `vault_context_pack` | 218 |
| **Presupuesto** | Límite de tokens o de tiempo | `vault/kernel/presupuesto_contexto.py`, `presupuesto_de_vault()` | 419 |
| **Envelope** | Respuesta estándar de toda tool | `{ok, error_code, recovery, nextActions}` (`vault/kernel/errores.py`) | 807 |
| **Forma documental** | Molde de nota: decisión, informe, referencia… | `vault_write --shape`, `vault/kernel/redaccion.py` (`shape_review`) | 22 |
| **Marcador epistémico** | Observado, Inferencia, Propuesta, Decisión, Sin verificar | Skill `vault-redaccion` | 134 |
| **Plantilla** | Esqueleto de un tipo de nota | Plantillas de los escritores `vault_*_save` | 255 |
| **Ontología** | Mapa formal de tipos y relaciones | `scripts/vault_ontology.json` | 100 |
| **Etiqueta** | Marca libre para clasificar | `tags` + `00_System/tag-registry.json` | 1556 |
| **Índice** | Atajo para encontrar recuerdos rápido | `vault/indices/` (BM25, índices de sección) | 3562 |

### 3.7 Personas y arquitectura

| Concepto | Definición en el baúl | Mecanismo (Observado) | Usos |
|---|---|---|---|
| **Agente** | Quien lee o escribe: un LLM o una persona | Campo `agent`; `VAULT_AGENT` | 971 |
| **Identidad** | Quién es cada agente o recuerdo, sin ambigüedad | Del agente: `agent`, `round_id`. Del recuerdo: su **identificador** `id` (§3.8). La ruta es **ubicación**, no identidad: cambia al mover la nota de fase. Antes decía «ruta de la nota» | 528 |
| **Firma** | Marca de quién hizo o aprobó algo | `agent` + `Responsable:`; marcas `@vault` en código | 362 |
| **Preferencia** | Regla del usuario que el agente respeta | `vault_preferences` (`--adapters`) | 449 |
| **Voz** | Lo que el baúl le dice al agente tras cada acción | `vault_voice`, `vault/autoria/voz.py` | 219 |
| **Puerto / adaptador** | Enchufe entre contextos sin cruzar fronteras | `vault/kernel/puertos.py`, `vault/kernel/adaptadores.py` | 514 |
| **Contexto acotado** | Zona del código con un solo dueño (sentido de arquitectura; ver «Contexto» en §3.8) | [ARQUITECTURA.md](ARQUITECTURA.md) (`vault_arch`) | 56 |
| **Alcance** | Hasta dónde llega una regla o tarea | Alcance de normas y de `vault_test_scope` | 331 |
| **Conflicto** | Dos escrituras que chocan | `vault/kernel/conflictos_git.py`; `vault merge --dry-run` | 279 |
| **Custodia** | Quién guarda y responde por algo | Del recuerdo: `owner`; del vault: clave opcional `custodio` de `00_System/reglas.json` (ADR-0014). En el meta-toolkit, naturaleza de custodia (`vault/meta_toolkit/naturalezas.py`) | 22 |
| **Consenso** | Acuerdo entre varios agentes o personas | Fuera de alcance por ADR-0015: ningún escenario del RDD lo pide | 0 |
| **RACI** | Quién hace, aprueba, es consultado y es informado | `RACI_POR_TIPO` en `vault/kernel/registry.py` (ADR-0015) | 0 |

### 3.8 Datos, ubicación y consulta (añadido el 2026-12-02)

El responsable pidió analizar estos términos el 2026-12-02 y autorizó cerrarlos
con «Procede en concluir pendiente». El análisis está en las notas
`ubicacion-identificacion-y-formas-normales-en-notas-markdown` y
`auditoria-de-deuda-vibe-coding-y-glosario-2026-12-02` (`19_Audits` del
vault-dev-codex). Las definiciones son decisión; los mecanismos, Observado.

| Concepto | Definición en el baúl | Mecanismo (Observado) |
|---|---|---|
| **Archivo** | El fichero en disco; un `.md` es una nota, un `.json`/`.jsonl` es estado o registro | El sistema de ficheros bajo `VAULT_ROOT`; escritura atómica por fichero (`vault/kernel/escritura.py`) |
| **Nota** | Un archivo `.md` con frontmatter; es el soporte de un **recuerdo** | Ver «Recuerdo» (§2) |
| **Identificador** | Lo que nombra a un recuerdo sin ambigüedad. Hay dos claves: la **estable** (`id`, UUID, nunca cambia) y la **de negocio** (`bug_id`, `adr_id`, `req_id`…, legible y única en su tipo). El slug y la ruta no son identificadores | `id` y `createdAt` los fija el primer guardado; re-guardar o mover de fase los conserva (`tests/test_identidad_estable_al_reguardar.py`, RDD-19) |
| **Ubicación** | Dónde vive un recuerdo: sección (carpeta) y, si el tipo lo declara, subcarpeta por fase. Se deriva del tipo y la fase; mover no cambia la identidad | `vault/kernel/registry.py` (secciones); `vault_bug_save` mueve la nota entre `open/`, `root-causes/` y `fixed/` con `os.replace` |
| **Agrupación** | Reunir recuerdos por algo que comparten. Solo por campos declarados (`type`, `project`, `status`, `tags`) o por relaciones del grafo, nunca por texto repetido | Índices de sección, `tags` + `tag-registry.json`, `relations:` ([ADR-0009](adr/0009-relaciones-tipadas.md)) |
| **Consulta** | Pedir recuerdos al baúl por un criterio. Toda consulta lee la fuente o un índice derivado de ella | `vault_search` (BM25), `vault_read`, `vault_context_pack`, índices de `vault/indices/` |
| **Registro** (homónimo) | Tres sentidos distintos: **registro único** (la lista en código que declara algo una sola vez: `PUNTOS_DE_GANCHO`, `SCHEMA_POR_TIPO`); **registro canónico** (el sitio que fija una cifra, §3.5); **registro de operaciones** (fila siguiente) | — |
| **Registro de operaciones** | Fichero de solo añadir: cada fila es una operación con clave, fecha, agente y acción. Nunca se reescribe una fila | `00_System/.change-log.jsonl` (historial), `.flags.jsonl` (banderas), `.review-ledger.jsonl` (revisiones), `.checkpoints.jsonl` (efímero, `ciclo_ejecucion.py`), `.tool-trace.json`, `move-log.json`, `*.patches.jsonl` de `.history/` (`vault/kernel/historia.py`) y `.quarantine-ledger.json` (`vault/durabilidad/cuarentena.py`) |
| **Transacción** | Una operación con varios efectos que ocurre entera o no ocurre. En el baúl solo la escritura de **un** fichero es atómica; entre ficheros (nota, índice, búsqueda, historial) no hay transacción: si un paso falla, se compensa (Saga) o se avisa | Atomicidad por fichero (`vault/kernel/escritura.py`); Saga y `Dispose` en `vault/kernel/ciclo_ejecucion.py`; el historial que falla no tumba la escritura y lo dice (`change_log_error`, BUG-041) |
| **Conocimiento** | Lo que el baúl sabe y se puede reutilizar: los recuerdos **vigentes y enlazados**. Memoria es la suma de recuerdos; conocimiento es su parte vigente | `vault_knowledge_save`; RDD-4 (lo `superseded_by` no cuenta); grafo de `vault/grafo/` |
| **Contexto** (homónimo) | Tres sentidos: **contexto de tarea** (recorte del conocimiento elegido para una tarea, §3.6); **ventana de contexto** (límite de tokens del modelo, ligado a Presupuesto); **contexto acotado** (zona del código con un solo dueño, §3.7). El estado durable que `estado_del_vault` llama «memoria» (p. ej. `reglas.json`) no es un recuerdo | `vault_context_pack`; `vault/kernel/presupuesto_contexto.py`; [ARQUITECTURA.md](ARQUITECTURA.md) |
| **Formas normales** | Las tres primeras formas normales leídas sobre notas: **1FN** — cada campo del frontmatter tiene un valor de un tipo, las listas solo en campos declarados lista, y hay una clave (`id`). **2FN** — lo que describe a otra entidad se enlaza, no se copia (el proyecto vive en `01_Projects/<p>/`). **3FN** — no se guarda lo que se calcula de otro campo; la carpeta por fase es una dependencia transitiva declarada. La desnormalización solo se permite en derivados que regenera `vault_fix_all` | Guía de diseño; sin guard todavía. Desvío Observado: `vault_bug_save` copia `project` y `severity` en `tags` (3FN) |

## 4. Cómo encajan (vista de grafo)

```
            Baúl (VOA)
                │ contiene
                ▼
   Memoria = Σ recuerdos ──consulta──► context_pack / search
                │
                ▼
   Recuerdo (nodo) ──relación──► Recuerdo (nodo)
      │  tipo ─► esquema ─► contrato
      │  dueño · origen · pertenencia
      │  estado ─► transiciones
      │  historia (supersedes) · historial (change-log)
      ▼
   write path único ◄── guard ◄── regla ◄── norma (catálogo)
                     ◄── hook (pre-commit / vault)
      │
      ▼
   trazabilidad (agent, round_id) · observabilidad (métricas, gate)
   decisión (ADR + responsable) gobierna cambios de norma y esquema
```

## 5. Brechas: lo que hoy no sigue estos conceptos (Observado)

La columna «Brecha» describe lo medido al abrirla y no se reescribe
(no-derogación). El estado de hoy está en la columna «Estado» y la cifra la da
`registry.medir_brechas()`, con techo en `TECHO_DE_BRECHAS`
(`tests/test_schema_por_tipo.py`), que solo encoge.

| # | Concepto | Brecha | Evidencia | Estado (2026-12-02) |
|---|---|---|---|---|
| B1 | Dueño | Solo NCR y Risk escriben `owner`; ADR usa `responsable` y no figura en su `escribe`. Pattern, Requirement, Test, Runbook, Incident, SLO y Session no tienen dueño. `agent` es autoría, no propiedad | `SCHEMA_POR_TIPO`, `vault/kernel/registry.py` | 8 → **0**: ADR y Session los completa `vault_write` ([ADR-0007](adr/0007-bloque-de-identidad-comun.md), adenda) |
| B2 | Dueño | Dos nombres para el mismo concepto (`owner` / `responsable`) | idem; AP-64 | **Cerrada:** AP-64 lee `owner` como alias |
| B3 | Origen | Ningún tipo declara un campo de origen común; el origen de una ingesta se pierde al reescribir la nota | `SCHEMA_POR_TIPO` | 10 → **0** (`origin: session` en ADR y Session desde `vault_write`) |
| B4 | Pertenencia | ADR y Session no escriben `project` | idem | **0** (cerrada por D8, 2026-12-02): `vault_write --project` validado o derivado del único proyecto registrado ([ADR-0007](adr/0007-bloque-de-identidad-comun.md), adenda 2) |
| B5 | Relación | Ningún esquema declara relaciones tipadas (`depends_on`, `implements`, `verifies`…); el grafo solo conoce wiki-links sin tipo y `superseded_by` | idem; `vault/grafo/aristas.py` | 10 → 6 → **0** (2026-12-03). El campo `relations:` existe y el grafo lo lee ([ADR-0009](adr/0009-relaciones-tipadas.md)). Lo emiten los diez tipos: requirement, test, pattern y runbook (desde el 2026-12-02), y desde el 2026-12-03 `--decided_by` en incident, SLO, NCR y risk (un re-guardado sin él conserva la previa), y en `vault_write`, `--depends_on` (ADR) y `--decided_by` (Session). Escribe solo lo que quien llama da: no se rellena ninguna relación. La clave se llama `validates`, no `verifies` |
| B6 | Estado | Estado duplicado: `status` convive con `pattern_state`, `runbook_state`, `incident_state`, `ncr_state`, `risk_state` | idem | **Redefinida y en 0:** cuenta los `*_state` sin eje declarado en `DOMAIN_STATUS_VOCABS`. Los dos ejes son deliberados ([ADR-0008](adr/0008-un-solo-campo-de-estado.md)) |
| B7 | Esquema/contrato | Campos prometidos que ningún escritor emitía: Pattern `lifecycle_state`, Test `coverage`, Runbook `last_run`, ADR `date`, Session `date` y `duration`, SLO `sli_type` (se escribe `slo_type`) | `prometido_sin_escritor()` | **Cerrada** ([ADR-0006](adr/0006-saldar-lo-prometido-sin-escritor.md)). `coverage` lo escribe `vault_test_save --coverage` (forma `si_se_da`); `duration` es `si_se_da`: lo escribe `vault_ronda --cerrar`, que mide desde `opened_at` |
| B8 | Tipo/clasificación | Subtipos con nombres dispares (`ncr_type`, `risk_type`, `slo_type`) en vez de un campo común | idem | **0:** el catálogo `CAMPO_DE_SUBTIPO` y `subtipo_de(fm)` los leen como uno; no se añadió un campo duplicado |
| B9 | Memoria/recuerdo | El repo habla de «memoria documental» pero no define la unidad «recuerdo» ni la relación memoria = Σ recuerdos | manifiesto, línea 1 y 11 | **Cerrada por texto:** [ADR-0013](adr/0013-memoria-y-recuerdo-en-el-manifiesto.md) aceptado; el manifiesto define recuerdo y memoria en §Memoria y recuerdo |
| B10 | Hook | Solo existe un hook Git (`pre-commit`); no hay hook de lectura ni de borrado declarado como tal | `.githooks/` | **Cerrada por registro:** `PUNTOS_DE_GANCHO` declara los tres puntos y sus guards |
| B11 | Confidencialidad / custodia | Se nombran poco (11 y 22 usos) y no tienen campo propio: la confidencialidad depende de `sensitivity` y la custodia solo existe como naturaleza del meta-toolkit, no en el recuerdo | conteo de vocabulario; `SCHEMA_POR_TIPO` | **Cerrada por lectura:** [ADR-0014](adr/0014-custodia-y-confidencialidad.md) aceptado (A + C): `cia_sensitivity` es la confidencialidad, `owner` el custodio del recuerdo y `custodio` en `reglas.json` el del vault |
| B12 | Consenso / RACI | No hay modelo de quién hace, aprueba, es consultado o informado, ni de acuerdo entre varios agentes; solo existe el par `agent` (hace) / `Responsable:` (aprueba) | 0 usos en el repo | **Cerrada, con contador:** [ADR-0015](adr/0015-raci-por-tipo-de-nota.md) aceptado (A): `RACI_POR_TIPO`; B12 cuenta tipos sin fila completa, techo 0 |
| B13 | Excepción declarada | Un vault no tiene forma de declarar en una nota que una regla no le aplica y por qué | Ninguna en el repo: `excepcion-declarada-baseline.json` es de AP-61 (bloques `except` de Python), no de `exceptions:` | **Cerrada:** `exceptions:` se valida con aviso; `vault_audit` descuenta AP-16/26/27/29/30 (en `issues.exempted`) y `vault_norms_scan` saca la norma de `applicable_norms` y la publica en `exempted`. AP-14 no se exime |
| B14 | Tópico | Ningún esquema declara de qué trata un recuerdo de conocimiento. El tema solo existe como faceta `domain` de las etiquetas canónicas; en la nota no se distingue de las demás `tags`, ninguna consulta filtra por él y `vault_tags` (rebuild) borra `canonical_tags` al reescribir el registro | `vault/autoria/conocimiento.py` (frontmatter de 07_Knowledge); `scripts/vault_tags.py` (`vault_tags_rebuild`); `scripts/vault_init.py` (siembra) | **Cerrada (2026-12-03):** [ADR-0020](adr/0020-topico-del-conocimiento.md) aceptado (B) |

## 6. Cierre de las brechas (decidido el 2026-12-02)

Cada brecha se cerró o se cierra con un ADR antes de tocar esquemas (los
esquemas son contrato público y cambiar uno es `COMPATIBLE_EVOLUTION`, no
refactor). El responsable aprobó el bloque con «procede con todo» el
2026-12-02; las respuestas de detalle las propuso el agente y constan en cada ADR.

| Bloque | ADR | Estado |
|---|---|---|
| Saldar `prometido_sin_escritor` (B7) | [ADR-0006](adr/0006-saldar-lo-prometido-sin-escritor.md) | Aceptado e implementado |
| Identidad común (B1–B4) | [ADR-0007](adr/0007-bloque-de-identidad-comun.md) | Aceptado; implementado en los `*_save` y en `vault_write` para ADR y Session (`project` por D8, adenda 2) |
| Estado (B6) | [ADR-0008](adr/0008-un-solo-campo-de-estado.md) | Aceptado con la opción D (dos ejes y guard) |
| Relaciones tipadas (B5) | [ADR-0009](adr/0009-relaciones-tipadas.md) | Aceptado; lector, validación y escritor en los diez tipos |
| Subtipo, hooks y excepciones (B8, B10, B13) | [ADR-0010](adr/0010-subtipo-y-gobierno-del-ciclo.md) | Aceptado en parte; B12 fuera |
| Dueño de `reglas.json` | [ADR-0011](adr/0011-reglas-json-es-del-responsable.md) | Aceptado |
| Afirmaciones y banco de indagar | [ADR-0012](adr/0012-afirmaciones-y-banco-de-indagar.md) | Aceptado (A2 + B2) |
| Memoria y recuerdo en el manifiesto (B9) | [ADR-0013](adr/0013-memoria-y-recuerdo-en-el-manifiesto.md) | Aceptado (A) |
| Custodia y confidencialidad (B11) | [ADR-0014](adr/0014-custodia-y-confidencialidad.md) | Aceptado (A + C) |
| RACI por tipo de nota (B12) | [ADR-0015](adr/0015-raci-por-tipo-de-nota.md) | Aceptado (A) |
| Veredicto medido por proceso (RDD-20) | [ADR-0016](adr/0016-veredicto-medido-por-proceso.md) | Aceptado (B) |
| `created` como alias de `createdAt` (RDD-1) | [ADR-0017](adr/0017-created-como-alias-de-createdat.md) | Aceptado (B) |
| Dirección de memoria (RDD-22) | [ADR-0018](adr/0018-direccion-de-memoria.md) | Aceptado (D) |
| Transparencia (RDD-23) | [ADR-0019](adr/0019-transparencia.md) | Aceptado (C) |
| Tópico del conocimiento (RDD-24, B14) | [ADR-0020](adr/0020-topico-del-conocimiento.md) | Aceptado (B) |

El requisito de dominio que ordena estas propuestas vive en
[RDD del baúl](RDD.md).

## 7. Documentos de directrices y métricas que este glosario usa

Estos documentos ya existían y fijan directrices o métricas con sus propios
términos. El glosario los enlaza; no los copia.

| Documento | Qué fija | Naturaleza |
|---|---|---|
| [METRICAS.md](METRICAS.md) | Métricas de desarrollo y de producto con dirección de mejora, objetivo fechado y cadencia | Derivado de `vault_metricas` |
| [GUIA-DE-PRODUCCION.md](GUIA-DE-PRODUCCION.md) | Promesas al consumidor y quién las ejerce | Derivado de `vault_produccion` |
| [PUERTAS.md](PUERTAS.md) · [CARRILES.md](CARRILES.md) | Qué se corre antes de cerrar y cuándo | Derivados de `vault_gate` |
| [MAPA-CONTEOS-Y-REGISTROS.md](MAPA-CONTEOS-Y-REGISTROS.md) | Dónde vive cada cifra y qué test la fija | Manual |
| [INVENTARIO-DE-PROCESOS.md](INVENTARIO-DE-PROCESOS.md) | Veredicto de cierre de cada proceso con etapas | Manual, medido el 2026-11-29 |
| [AUDITORIA-DE-GOBIERNO.md](AUDITORIA-DE-GOBIERNO.md) | Hallazgos `G-01..G-12` entre lo declarado y lo cumplido | Manual, todos cerrados |
| [Lecciones por familia](auditorias/2026-11-29-lecciones-por-familia.md) | Familias de error `F1..F13`, ranking y umbral de escalamiento | Manual |
| [PLAN-DE-CIERRE.md](PLAN-DE-CIERRE.md) | Solución, test, carril y dependencias de cada pendiente del RDD | Manual, propuesto el 2026-12-02 |
| [Constitución arquitectónica](architecture/CONSTITUCION-ARQUITECTONICA.md) | Principios de capas y dependencias | Manual, ratificada el 2026-10-28 |
| [Catálogo de quality gates](../audits/fase2/catalogo-qg.yaml) · [Política de certificación](../audits/fase2/POLITICA-CERTIFICACION-PRODUCTO.md) | Puertas de decisión `QG-NN` y cómo se certifica el producto | Manual, ratificada el 2026-10-30 |
| [Pirámide de validación](../audits/architecture/PIRAMIDE-VALIDACION.md) | Niveles L0–L3 por tiempo por caso | Derivado de `piramide_validacion.py` sobre un JUnit real |
| [Contrato de context-pack](CONTRATO-CONTEXT-PACK.md) · [Contrato de descubrimiento](CONTRATO-DESCUBRIMIENTO.md) | Presupuesto de contexto; descubrimiento de tools por MCP | Manual |
| [HOTFIX.md](HOTFIX.md) · [RELEASE-EVIDENCE.md](RELEASE-EVIDENCE.md) · [CONCURRENCIA.md](CONCURRENCIA.md) · [FORK.md](FORK.md) | Corrección de una versión publicada, evidencia de release, varios agentes, extensión sin fork | Manual |
| `scripts/*-baseline.json` | Deuda aceptada por puerta; solo encoge (puerta `baselines_no_crecen`) | Datos que escribe cada puerta |
