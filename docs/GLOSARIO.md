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
| **Memoria** | La suma de todos los recuerdos del baúl, consultable en conjunto | `vault_search` (BM25), `vault_context_pack`, `vault/consulta/evaluacion_memoria.py` |
| **Recuerdo** | Una unidad de memoria: una nota con frontmatter | Un `.md` escrito por `vault_write` / `vault_append` (write path único) |
| **Nodo** | Un recuerdo visto como vértice del grafo | Cada nota; `vault/grafo/` la indexa |
| **Relación (grafo)** | Arista dirigida entre dos nodos | Wiki-links `[[...]]` del cuerpo y `superseded_by:` en frontmatter; `vault/grafo/aristas.py`, `vault_graph_inspect` |
| **Tipo** | Qué clase de recuerdo es (ADR, Pattern, Requirement…) | Campo `type`; `SCHEMA_POR_TIPO` en `vault/kernel/registry.py` |
| **Clasificación** | Ubicación del tipo dentro de una taxonomía | Sección (carpeta) + `tags` (`00_System/tag-registry.json`) + clase documental de la sección |
| **Catálogo** | Lista canónica y única de algo que se puede elegir | `tools-catalog.json`, `ERROR_CATALOG` (`vault/kernel/errores.py`), catálogo de normas (`vault_norms_catalog`), `tag-registry.json` |
| **Esquema** | Forma que debe tener un recuerdo de un tipo | `SCHEMA_POR_TIPO` (`prometido` / `escribe`), `vault-ontology.json` |
| **Contrato** | Promesa verificable entre una tool y quien la usa | Envelope `{ok, error_code, recovery, nextActions}`; `00_System/tool-contracts.json`; `docs/CONTRATO-*.md` |
| **Norma** | Regla nombrada, con porqué, severidad y enforcement | Paquetes `normas/<código>/` (AP, CN, PAT, SP) con `norma.py`, `porque.md`, `guard.py`, `heal.py` y test |
| **Regla** | Condición concreta que una norma hace cumplir | La función a la que apunta `guard.py`; reglas de frontmatter extensibles del vault (`docs/FORK.md`) |
| **Guard** | Código que comprueba una regla y bloquea o informa | `normas/*/guard.py`, `vault/kernel/safety.py` (anti-poison, CIA), puertas de `vault_gate` |
| **Hook** | Punto de enganche que ejecuta un guard en un momento del ciclo | `.githooks/pre-commit` (deriva de derivados), hook del vault documentado en `docs/FORK.md` |
| **Decisión** | Elección registrada con responsable humano | ADR (`03_Decisions`, `docs/adr/`), skill `vault-decision`, AP-64 (`responsable` ≠ `agent`) |
| **Origen** | De dónde vino un recuerdo (fuente externa, sesión, ingesta) | `vault_ingest` (con `source`), `source_path` en el code-map; no hay campo común a todos los tipos (ver brechas) |
| **Dueño** | Persona que responde por un recuerdo | `owner` (NCR, Risk), `responsable` (ADR, AP-64); el resto de tipos no lo declara (ver brechas) |
| **Propiedad** | Qué contexto del código es dueño de cada operación | Contextos acotados de `docs/ARQUITECTURA.md`; puertos del kernel (`vault/kernel/puertos.py`); AP-57 (una sola implementación) |
| **Pertenencia** | A qué proyecto y sección pertenece un recuerdo | Campo `project` + carpeta de sección |
| **Estado** | Situación actual de un recuerdo en su ciclo de vida | Campo `status` (vocabulario `STATUS_VOCAB`, 12 valores) y sus transiciones (`regimen_de_estado`) |
| **Historia** | Lo que un recuerdo fue antes: sus versiones | Git + cadena `supersedes` / `superseded_by` (no-derogación) + instantáneas `vault/durabilidad/snapshot.py` |
| **Historial** | El registro cronológico de operaciones sobre el baúl | `00_System/change-log.md` vía puerto `BitacoraCambios` (`vault/autoria/bitacora.py`); `.flags.jsonl` para banderas |
| **Trazabilidad** | Poder ir de un efecto a su causa y autor | `agent` en frontmatter, `round_id` de `vault_ronda`, marcas `@vault` en código (`vault_code_tag`), `TRACEABILITY_MATRIX` (`scripts/vault_fundamentals.py`) |
| **Observabilidad** | Ver desde fuera la salud del baúl sin leer cada nota | `02_Observability`, `vault_metricas`, `quality-index.json`, `vault_audit`, puertas de `vault_gate` |

## 3. Vocabulario ampliado (por familias)

Palabras que el repo ya usa a diario (la cifra es cuántas veces aparece en
`vault/`, `scripts/`, `normas/`, `agent/`, `docs/`, `mcp/nodejs` y el manifiesto,
medido el 2026-12-02) y que completan los 24 conceptos de la sección 2.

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
| **Confidencialidad** | Solo lo ve quien debe | Triada CIA (`vault/kernel/safety.py`); `--max-sensitivity` (PAT-7) | 11 |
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
| **Cuarentena** | Aislar un recuerdo dudoso sin perderlo | `vault_quarantine`, `vault/durabilidad/cuarentena.py` | 431 |
| **Bandera** | Señal de algo por revisar (`FLAG-NNN`) | `.flags.jsonl` (`vault/kernel/banderas.py`, SP-05) | 272 |
| **Contradicción** | Dos recuerdos que afirman cosas opuestas | `vault_propagate --mark-contradicts` (PAT-7) | 178 |
| **Huérfano** | Recuerdo sin relaciones en el grafo | `vault_graph_inspect` | 442 |
| **Enlace roto** | Relación que apunta a un nodo inexistente | `vault_graph_inspect`, auditoría de enlaces | 146 |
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
| **Retención / olvido** | Cuánto se guarda y cuándo se archiva | Retención de cuarentena y de privacidad; `history_compact` | 1246 |

### 3.5 Gobierno y verificación

| Concepto | Definición en el baúl | Mecanismo (Observado) | Usos |
|---|---|---|---|
| **Puerta** | Control que debe pasar antes de cerrar | `vault_gate`; [PUERTAS.md](PUERTAS.md) | 988 |
| **Carril** | Nivel de exigencia: `dev`, `merge`, `release` | [CARRILES.md](CARRILES.md) | 172 |
| **Baseline** | Deuda admitida que solo puede encoger | `scripts/*-baseline.json`, `vault/kernel/baseline.py` | 1427 |
| **Deuda** | Lo que se sabe roto y está anotado | Baselines; deuda viva de [BLUEPRINT.md](BLUEPRINT.md) | 1179 |
| **Hallazgo** | Defecto encontrado con evidencia | Sanación, revisión de código (`vault_code_review`), auditorías | 819 |
| **Evidencia** | Prueba que sostiene una afirmación | Marcador **Observado**; evidencia en sanación y evaluación de memoria | 634 |
| **Excepción declarada** | Regla eximida con motivo escrito | `scripts/excepcion-declarada-baseline.json` | 6 |
| **Aprobación** | Visto bueno humano, distinto de la autoría | `Responsable:` del ADR (AP-64) | 108 |
| **No-derogación** | Nada se borra: se sustituye con historia | `superseded_by` en tools, normas y notas | 241 |
| **Fuente única** | Cada dato vive en un solo sitio | `vault/gobernanza/fuente_unica.py` | 58 |
| **Derivado** | Generado desde una fuente; no se edita a mano | `vault_fix_all`; docs derivados de `vault_arch`, `vault_blueprint`… | 837 |
| **Métrica** | Número que resume la salud de algo | `vault_metricas`, `quality-index.json` | 526 |
| **Familia de error** | Grupo de errores con la misma causa raíz | Familias `F1..F13` (skill `vault-mejora-continua`) | 248 |

### 3.6 Entrada, salida y forma

| Concepto | Definición en el baúl | Mecanismo (Observado) | Usos |
|---|---|---|---|
| **Ingesta** | Traer una fuente externa al baúl | `vault_ingest` (anti-SSRF) | 288 |
| **Contexto (pack)** | Recuerdos elegidos para una tarea | `vault_context_pack` | 218 |
| **Presupuesto** | Límite de tokens o de tiempo | `vault/kernel/presupuesto_contexto.py`, `presupuesto_de_vault()` | 419 |
| **Envelope** | Respuesta estándar de toda tool | `{ok, error_code, recovery, nextActions}` (`vault/kernel/errores.py`) | 807 |
| **Forma documental** | Molde de nota: decisión, informe, referencia… | `vault_write --shape`, `vault/kernel/redaccion.py` (`shape_review`) | 22 |
| **Marcador epistémico** | Observado, Inferencia, Propuesta, Decisión, Sin verificar | Skill `vault-redaccion` | 134 |
| **Plantilla** | Esqueleto de un tipo de nota | Plantillas de los escritores `vault_*_save` | 255 |
| **Ontología** | Mapa formal de tipos y relaciones | `vault-ontology.json` | 100 |
| **Etiqueta** | Marca libre para clasificar | `tags` + `00_System/tag-registry.json` | 1556 |
| **Índice** | Atajo para encontrar recuerdos rápido | `vault/indices/` (BM25, índices de sección) | 3562 |

### 3.7 Personas y arquitectura

| Concepto | Definición en el baúl | Mecanismo (Observado) | Usos |
|---|---|---|---|
| **Agente** | Quien lee o escribe: un LLM o una persona | Campo `agent`; `VAULT_AGENT` | 971 |
| **Identidad** | Quién es cada agente o recuerdo, sin ambigüedad | `agent`, ruta de la nota, `round_id` | 528 |
| **Firma** | Marca de quién hizo o aprobó algo | `agent` + `Responsable:`; marcas `@vault` en código | 362 |
| **Preferencia** | Regla del usuario que el agente respeta | `vault_preferences` (`--adapters`) | 449 |
| **Voz** | Lo que el baúl le dice al agente tras cada acción | `vault_voice`, `vault/autoria/voz.py` | 219 |
| **Puerto / adaptador** | Enchufe entre contextos sin cruzar fronteras | `vault/kernel/puertos.py`, `vault/kernel/adaptadores.py` | 514 |
| **Contexto acotado** | Zona del código con un solo dueño | [ARQUITECTURA.md](ARQUITECTURA.md) (`vault_arch`) | 56 |
| **Alcance** | Hasta dónde llega una regla o tarea | Alcance de normas y de `vault_test_scope` | 331 |
| **Conflicto** | Dos escrituras que chocan | `vault/kernel/conflictos_git.py`; `vault merge --dry-run` | 279 |
| **Custodia** | Quién guarda y responde por algo | Naturaleza de custodia (`vault/meta_toolkit/naturalezas.py`) | 22 |
| **Consenso** | Acuerdo entre varios agentes o personas | — (ver brecha B12) | 0 |
| **RACI** | Quién hace, aprueba, es consultado y es informado | — (ver brecha B12) | 0 |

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

| # | Concepto | Brecha | Evidencia |
|---|---|---|---|
| B1 | Dueño | Solo NCR y Risk escriben `owner`; ADR usa `responsable` y no figura en su `escribe`. Pattern, Requirement, Test, Runbook, Incident, SLO y Session no tienen dueño. `agent` es autoría, no propiedad | `SCHEMA_POR_TIPO`, `vault/kernel/registry.py` |
| B2 | Dueño | Dos nombres para el mismo concepto (`owner` / `responsable`) | idem; AP-64 |
| B3 | Origen | Ningún tipo declara un campo de origen común; el origen de una ingesta se pierde al reescribir la nota | `SCHEMA_POR_TIPO` |
| B4 | Pertenencia | ADR y Session no escriben `project` | idem |
| B5 | Relación | Ningún esquema declara relaciones tipadas (`depends_on`, `implements`, `verifies`…); el grafo solo conoce wiki-links sin tipo y `superseded_by` | idem; `vault/grafo/aristas.py` |
| B6 | Estado | Estado duplicado: `status` convive con `pattern_state`, `runbook_state`, `incident_state`, `ncr_state`, `risk_state` | idem |
| B7 | Esquema/contrato | **Cerrada el 2026-12-02** ([ADR-0006](adr/0006-saldar-lo-prometido-sin-escritor.md)): cada campo queda saldado con motivo. Antes, campos prometidos que ningún escritor emitía: Pattern `lifecycle_state`, Test `coverage`, Runbook `last_run`, ADR `date`, Session `date` y `duration`, SLO `sli_type` (se escribe `slo_type`) | `prometido_sin_escritor()` |
| B8 | Tipo/clasificación | Subtipos con nombres dispares (`ncr_type`, `risk_type`, `slo_type`) en vez de un campo común | idem |
| B9 | Memoria/recuerdo | El repo habla de «memoria documental» pero no define la unidad «recuerdo» ni la relación memoria = Σ recuerdos | manifiesto, línea 1 y 11 |
| B10 | Hook | Solo existe un hook Git (`pre-commit`); no hay hook de lectura ni de borrado declarado como tal | `.githooks/` |
| B11 | Confidencialidad / custodia | Se nombran poco (11 y 22 usos) y no tienen campo propio: la confidencialidad depende de `sensitivity` y la custodia solo existe como naturaleza del meta-toolkit, no en el recuerdo | conteo de vocabulario; `SCHEMA_POR_TIPO` |
| B12 | Consenso / RACI | No hay modelo de quién hace, aprueba, es consultado o informado, ni de acuerdo entre varios agentes; solo existe el par `agent` (hace) / `Responsable:` (aprueba) | 0 usos en el repo |
| B13 | Excepción declarada | Las exenciones viven en un baseline del repo, pero un vault no tiene forma de declarar en una nota que una regla no le aplica y por qué | `scripts/excepcion-declarada-baseline.json` |

## 6. Propuesta de cierre (no decidida)

Cada brecha se cierra con un ADR antes de tocar esquemas (los esquemas son
contrato público y cambiar uno es `COMPATIBLE_EVOLUTION`, no refactor):

1. **Bloque de identidad común a todo tipo:** `type`, `owner`, `origin`,
   `project`, `status`, `created`, `agent` (B1–B4, B9).
2. **Un solo campo de estado:** `status` con vocabulario por tipo; los `*_state`
   pasan a alias leídos y anotados `superseded_by` (B6).
3. **Relaciones tipadas opcionales** en frontmatter (`relations: {depends_on: [...]}`),
   que el grafo lea además de los wiki-links (B5).
4. **Saldar `prometido_sin_escritor`:** o el escritor emite el campo o el
   esquema deja de prometerlo (B7, B8).

Cada bloque tiene ya su ADR: [ADR-0006](adr/0006-saldar-lo-prometido-sin-escritor.md) (implementado), [ADR-0007](adr/0007-bloque-de-identidad-comun.md), [ADR-0008](adr/0008-un-solo-campo-de-estado.md), [ADR-0009](adr/0009-relaciones-tipadas.md) y [ADR-0010](adr/0010-subtipo-y-gobierno-del-ciclo.md) (propuestos). Los contadores por brecha los publica `registry.medir_brechas()` (RDD-18).

El requisito de dominio que ordena estas propuestas vive en
[RDD del baúl](RDD.md).
