# RDD del baúl — Requisito de Desarrollo de Dominio (VOA)

<!-- propiedad: CARLOS IVAN CM · revisión: manual · revisado: 2026-12-02 -->

> **Estado:** borrador para revisión del responsable (2026-12-02). No es una
> decisión: cada requisito que cambie un esquema pasa antes por un ADR con
> `Responsable:` (AP-64).
>
> **Vocabulario:** todos los términos en **negrita** están definidos uno a uno
> en el [Glosario del baúl](GLOSARIO.md).

## 1. Qué es VOA

**Vault Obsidian Architecture (VOA)** es un estándar abierto y un toolkit para
dar a agentes LLM —y a las personas que trabajan con ellos— una **memoria**
persistente, gobernada y auditable, hecha solo de **Markdown plano, JSON/JSONL y
Git**. No usa base de datos, ni embeddings, ni servicios externos: Python stdlib
+ PyYAML y Node nativo.

El **baúl** es una carpeta de notas (**recuerdos**) con frontmatter. Un agente no
escribe en ella a mano: todo pasa por un **write path único** (`vault_write`,
`vault_append`) que valida **contrato**, **esquema** y **normas** antes de tocar
disco. Lo que entra queda **trazado** (quién, en qué ronda, por qué) y lo que se
reemplaza no se borra: se marca `superseded_by` (no-derogación).

Se expone por tres superficies: **CLI** (`vault`), **servidor MCP** con roles
(`lector` < `ejecutor` < `operador`) y **wheel** instalable.

## 2. Características y habilidades (Observado)

| Característica | Qué hace |
|---|---|
| Write path único | Toda escritura valida frontmatter, esquema por tipo, anti-poison y secretos |
| Búsqueda sin embeddings | BM25 sobre Markdown (`vault_search`) y contexto acotado por tokens (`vault_context_pack`) |
| Grafo de conocimiento | Wiki-links, backlinks, huérfanos, `superseded_by` (`vault_graph_inspect`) |
| Gobierno por normas | 106 normas empaquetadas (83 AP, 5 CN, 11 PAT, 7 SP), cada una con guard, heal, porqué y test |
| Puertas de calidad | `vault_gate` con carriles `dev` / `merge` / `release` |
| Durabilidad | Instantáneas, cuarentena, restauración, locks y escritura atómica |
| Seguridad | Anti-SSRF en ingesta, escaneo de secretos, triada CIA, sensibilidad máxima en el contexto |
| RBAC por MCP | Perfiles de token y `VAULT_MCP_ROL` |
| Rondas y banderas | `vault_ronda` abre/cierra trabajo; `.flags.jsonl` registra señales `FLAG-NNN` |
| 131 tools | Catalogadas en `mcp/nodejs/tools-catalog.json` |

**Habilidades (skills de agente, 16):** sesión y rondas, recordar contexto,
ingesta de fuentes, redacción de notas, decisiones (ADR), curación de banderas,
revisión de código, sanación de un vault ajeno, onboarding desde cero,
orquestación durable, mejora continua de errores, backup, mover notas, SDD,
diagnóstico MCP y auditoría del toolkit.

## 3. Beneficios y ventajas

- **Memoria que sobrevive a la sesión:** el agente no empieza ciego cada vez.
- **Legible por humanos y diffable:** todo es texto; Git es la base de datos.
- **Auditable:** cada cambio tiene autor, ronda, motivo y diff.
- **Sin dependencias pesadas:** corre en cualquier máquina con Python y Node; sin coste de infraestructura.
- **Gobernado:** las reglas no son documentación, son código con test.
- **Portable entre agentes:** CLI y MCP sirven a Claude, Codex u otros.
- **No destructivo:** nada se borra; se sustituye con historia.

## 4. Desventajas y debilidades

- **Complejidad alta para empezar:** 106 normas, 131 tools y más de 730 ficheros de test (cifra al día en §10); la curva de entrada es empinada.
- **Lento en verificaciones completas:** la puerta estricta y la suite entera tardan decenas de minutos.
- **Búsqueda léxica:** BM25 no entiende sinónimos; sin embeddings, la recuperación depende del vocabulario.
- **Escala limitada por diseño:** ficheros planos y locks de proceso; no apto para miles de escritores concurrentes.
- **Conceptos de dominio incompletos:** dueño, origen, relación tipada y estado no son uniformes entre tipos (ver brechas B1–B13 del glosario).
- **Deriva documental:** muchos documentos son derivados y exigen `vault_fix_all` tras cada cambio.
- **Dependencia de un solo mantenedor** como responsable de decisiones.

## 5. Fortalezas

- Disciplina de **no-derogación** y baselines que solo encogen.
- **Contratos de error** con `recovery` y `nextActions`: el agente sabe qué hacer cuando falla.
- Arquitectura por **6 capas** con fronteras medidas (`vault_arch`), sin cruces ocultos.
- **Seguridad por defecto** (anti-poison, secretos, SSRF, RBAC).

## 6. Aportes a un entorno productivo y laboral

| Entorno | Aporte |
|---|---|
| Equipo de desarrollo | Decisiones (ADR) con responsable, patrones y requisitos consultables por el agente antes de editar código |
| Operación / soporte | Runbooks, incidentes, SLO y NCR con estado e historia; el agente recuerda lo que pasó |
| Calidad y cumplimiento | Trazabilidad ISO-like (NCR, riesgos, auditorías) sobre Git, sin herramienta adicional |
| Conocimiento | Onboarding y sanación convierten proyectos o vaults existentes en memoria gobernada |
| Gestión | Métricas e índice de calidad visibles sin leer cada nota |

## 7. Requisitos de dominio

Formato: **RDD-n** — enunciado · concepto(s) · criterio de aceptación verificable.
Prioridad: **M** (debe), **S** (debería), **C** (podría).

### 7.1 Identidad del recuerdo

| ID | Prio | Requisito | Conceptos | Aceptación |
|---|---|---|---|---|
| RDD-1 | M | Todo recuerdo declara `type`, `status`, `project`, `agent`, `created` | tipo, estado, pertenencia, trazabilidad | `prometido_sin_escritor()` vacío para esos campos en todos los tipos |
| RDD-2 | M | Todo recuerdo declara un **dueño** humano en un único campo `owner`; `responsable` del ADR se lee como alias | dueño, propiedad | Test: cada tipo escribe `owner`; AP-64 acepta ambos nombres |
| RDD-3 | S | Todo recuerdo declara su **origen** (`origin`: `session`, `ingest:<url>`, `onboard`, `manual`) | origen, trazabilidad | `vault_ingest` y `vault_onboard` lo escriben; test por escritor |
| RDD-4 | M | La **memoria** es la suma de recuerdos vigentes: lo `superseded_by` no cuenta salvo pedido explícito | memoria, historia | `vault_context_pack` excluye sustituidos por defecto (ya `history_excluded`) |
| RDD-19 | M | Todo recuerdo tiene un **identificador** estable (`id`) que no cambia al re-guardarlo ni al moverlo de ubicación; la ruta es ubicación, no identidad (añadido el 2026-12-02) | identificador, ubicación | Test: mover un bug de `open/` a `root-causes/` y a `fixed/` conserva `id`, `bug_id` y `createdAt` y no deja copias |

### 7.2 Estado e historia

| ID | Prio | Requisito | Conceptos | Aceptación |
|---|---|---|---|---|
| RDD-5 | M | Un solo campo de **estado** (`status`) con vocabulario y transiciones por tipo | estado, esquema | Los `*_state` se leen como alias y se marcan `superseded_by` en el esquema |
| RDD-6 | M | Cambiar el cuerpo de un recuerdo en estado cerrado produce una nota nueva, no una reescritura | historia, decisión | `cambio_de_cuerpo_exige_nota_nueva` cubierto por test por tipo |
| RDD-7 | M | Toda operación de escritura deja una fila en el **historial** (`change-log`) con agente, ronda y motivo | historial, trazabilidad | Test: escritura sin fila → error |

### 7.3 Relaciones y grafo

| ID | Prio | Requisito | Conceptos | Aceptación |
|---|---|---|---|---|
| RDD-8 | S | El frontmatter admite **relaciones tipadas** (`depends_on`, `implements`, `verifies`, `decided_by`) | relación, nodo, grafo | `vault_graph_inspect` las lista y detecta destinos inexistentes |
| RDD-9 | S | Cada relación es **uno a uno** entre dos nodos (peer-to-peer); una relación a muchos se expresa como varias aristas | relación | Esquema de `relations` valida listas de destinos simples |
| RDD-10 | C | Un requisito enlaza al test que lo verifica y a la decisión que lo originó | trazabilidad, decisión | Matriz requisito → test → ADR sin huecos para requisitos `M` |

### 7.4 Catálogo, clasificación y tipo

| ID | Prio | Requisito | Conceptos | Aceptación |
|---|---|---|---|---|
| RDD-11 | M | Tipos, estados, etiquetas, errores y tools viven cada uno en **un solo catálogo** | catálogo, clasificación | Puerta `fuente_unica` sin duplicados |
| RDD-12 | S | El subtipo se expresa con un campo común (`subtype`) en vez de `ncr_type`, `risk_type`, `slo_type` | tipo, clasificación | Alias leídos; escritores emiten `subtype` |
| RDD-13 | M | Lo que un esquema promete, un escritor lo emite (o deja de prometerse) | esquema, contrato | `prometido_sin_escritor()` vacío. **Cumplido 2026-12-02** ([ADR-0006](adr/0006-saldar-lo-prometido-sin-escritor.md)) |

### 7.5 Normas, reglas, guards y hooks

| ID | Prio | Requisito | Conceptos | Aceptación |
|---|---|---|---|---|
| RDD-14 | M | Toda norma tiene al menos una regla con guard ejecutable y test que falla y pasa | norma, regla, guard | `vault_blueprint` sin normas sin cobertura |
| RDD-15 | S | Los **hooks** del ciclo (pre-escritura, pre-borrado, pre-commit) se declaran en un registro único | hook, catálogo | Registro con los tres puntos y su guard |
| RDD-16 | M | Un cambio de norma o esquema requiere **decisión** (ADR) con responsable distinto del agente | decisión, dueño | AP-64 sobre el repo y sobre el vault |

### 7.6 Observabilidad

| ID | Prio | Requisito | Conceptos | Aceptación |
|---|---|---|---|---|
| RDD-17 | S | La salud del baúl (huérfanos, sin dueño, sin origen, prometidos sin escritor) se publica como métrica | observabilidad | `vault_metricas` expone los cuatro contadores |
| RDD-18 | C | Cada brecha del glosario tiene un contador que solo encoge | observabilidad, norma | Baseline por brecha B1–B13. **Cumplido 2026-12-02:** `registry.medir_brechas()` y `TECHO_DE_BRECHAS` en `tests/test_schema_por_tipo.py` |

## 8. Fuera de alcance

- Base de datos, embeddings o servicios externos (contradice la promesa de producto).
- Borrar recuerdos o normas (no-derogación).
- Cambiar esquemas sin ADR.

## 9. Siguiente paso propuesto

1. El responsable revisa y prioriza este RDD.
2. Un ADR por bloque (7.1 identidad, 7.2 estado, 7.3 relaciones).
3. Implementación por carril `dev`, con test por requisito, empezando por RDD-13
   (saldar `prometido_sin_escritor`), que es el más barato y desbloquea RDD-1.

## 10. Revisión del 2026-12-02

**Cifras (Observado):** 106 normas (83 AP, 5 CN, 11 PAT, 7 SP), 131 tools en
`mcp/nodejs/tools-catalog.json`, 17 skills y 734 ficheros `tests/test_*.py`
(recuento del contraste del 2026-12-02; una versión anterior de este párrafo
decía 16 y 728). El borrador situaba el catálogo en la raíz; se corrigió arriba.

**Avance de §9:**

| Paso | Estado | Dónde |
|---|---|---|
| RDD-13 | Cumplido y ratificado | [ADR-0006](adr/0006-saldar-lo-prometido-sin-escritor.md) |
| RDD-18 | Cumplido: un contador por brecha con techo que solo encoge | `vault/kernel/registry.py` (`medir_brechas`) |
| 7.1 identidad (RDD-1 a RDD-4) | ADR aceptado; ver §11 | [ADR-0007](adr/0007-bloque-de-identidad-comun.md) |
| 7.2 estado (RDD-5) | ADR aceptado con la opción D; ver §11 | [ADR-0008](adr/0008-un-solo-campo-de-estado.md) |
| 7.3 relaciones (RDD-8 a RDD-10) | ADR aceptado; ver §11 | [ADR-0009](adr/0009-relaciones-tipadas.md) |
| RDD-12 y RDD-15 | ADR aceptado en parte; ver §11 | [ADR-0010](adr/0010-subtipo-y-gobierno-del-ciclo.md) |

**Brechas medidas** al abrir la revisión (`medir_brechas()`, 2026-12-02): B1 = 8, B3 = 10, B4 = 2,
B5 = 10, B6 = 5, B7 = 0 (cerrada), B8 = 5. B2 y B9–B13 no se pueden contar
sobre el esquema; su motivo está en `BRECHAS_SIN_MEDIDA`. Las cifras tras los
ADR están en §11.

**Decisión del responsable (2026-12-02):** «procede con todo». ADR-0006 a
ADR-0011 quedan aceptados; las respuestas de detalle las propuso el agente y
constan en cada ADR. ADR-0012 queda propuesto. (Actualización 2026-12-02: el responsable aceptó ADR-0012 con A2 + B2.) ADR-0013 (B9), ADR-0014 (B11) y ADR-0015 (B12) quedan propuestos, pendientes del responsable. (Actualización 2026-12-02: el responsable los aceptó con las opciones propuestas: A, A + C y A. B9 y B11 se cierran por texto y por lectura; B12 pasa a contador con techo 0.)

## 11. Seguimiento por requisito (2026-12-02)

Los enunciados de §7 no se reescriben (no-derogación). Donde la decisión
tomada se aparta del enunciado, la columna «Nota» dice cómo y por qué.

**Brechas tras los ADR** (`medir_brechas()`, al día el 2026-12-02): B1 = 0, B3 = 0,
B4 = 0 (D8, adenda 2 de ADR-0007), B5 = 8, B6 = 0, B7 = 0, B8 = 0. B13 cerrada en
`vault_audit` y `vault_norms_scan`. `TECHO_DE_BRECHAS` (`vault/kernel/registry.py`,
importado por `tests/test_schema_por_tipo.py`) fija esas cifras como techo.

| ID | Estado | Dónde | Nota |
|---|---|---|---|
| RDD-1 | Cumplido (2026-12-03) | `completar_identidad` ([ADR-0007](adr/0007-bloque-de-identidad-comun.md)); `ALIAS_DE_CAMPO` y `valor_de_campo` ([ADR-0017](adr/0017-created-como-alias-de-createdat.md)) | Los `*_save` escriben el bloque; ADR y Session (`vault_write`) escriben `owner`, `origin` y `project` (D8). El nombre: `createdAt` es el canónico que se escribe y `created` su alias de lectura, sin migración (ADR-0017 B; `test_rdd1_created_es_alias_de_createdat_y_todo_tipo_lo_escribe`). Antes: «Sigue parcial por el nombre: el campo es `createdAt`, no `created`» |
| RDD-2 | Cumplido | AP-64 (`falta_de_responsable`) | El alias está hecho y `owner` toma el `responsable` de `reglas.json` o el hueco `sin-asignar`. ADR y Session lo escriben vía `vault_write` (`owner_por_defecto`); B1 = 0 en `medir_brechas()`. Antes: «Faltan ADR y Session» |
| RDD-3 | Cumplido | idem | Vocabulario cerrado (`ORIGENES` en el registro, validado en `--meta`): `session`, `ingest`, `onboard`, `migration`, `manual`. Los `*_save` escriben `session`, `vault_ingest` escribe `ingest` en sus dos frontmatters (de9592a5, `tests/test_ingest_identidad.py`) y `vault_onboard` escribe `onboard` (`tests/test_adr0007_identidad.py`). Antes: «`vault_ingest` y `vault_onboard` todavía no escriben `origin`» |
| RDD-4 | Cumplido | `vault_context_pack` (`history_excluded`) | Sin cambios |
| RDD-5 | Cumplido por otro camino | [ADR-0008](adr/0008-un-solo-campo-de-estado.md) | Se comprobó la premisa y era falsa: `status` y `*_state` son dos ejes distintos. Se declararon los dos y un guard avisa si no concuerdan (`incoherencias_de_estado`) |
| RDD-6 | Cumplido por tests existentes | `cambio_de_cuerpo_exige_nota_nueva` | `test_torti_documentacion.py` (nota cerrada → `IMMUTABLE_NOTE`) y `test_flujo_supersede.py`; rige solo con `sustitucion` en `reglas.json` ([plan](PLAN-DE-CIERRE.md) P7) |
| RDD-7 | Parcial | `BitacoraCambios`; `escribir_nota_de_dominio` (BUG-041) | Medido el 2026-12-02: los escritores de dominio no dejaban fila. Desde ecab60f0 los 18 que pasan por `escribir_nota_de_dominio` dejan una fila `created` o `updated` y ninguna al re-guardar lo mismo (`tests/test_historial_de_escritores_de_dominio.py`). Sigue parcial por dos motivos: la fila guarda agente y motivo, pero no la **ronda** (el `round_id` va en la nota, no en la fila), y quedan escritores sin pasar por ese camino ([plan](PLAN-DE-CIERRE.md) P1b). Un historial que falla no bloquea la escritura: avisa con `change_log_error`. Antes: «No se midió en esta revisión» |
| RDD-8 | Parcial | [ADR-0009](adr/0009-relaciones-tipadas.md), `vault_graph_merge._relaciones_tipadas` | El grafo lee `relations:` y avisa de destinos inexistentes. La clave es `validates`, no `verifies`. Lo emiten `vault_requirement_save` y `vault_test_save`; los otros ocho tipos no (B5 = 8) |
| RDD-9 | Cumplido | `vault/kernel/normativa/relaciones.py` | Cada destino es un nombre simple |
| RDD-10 | Parcial (2026-12-02) | `vault_metricas --trazabilidad VAULT`; `tests/test_matriz_de_trazabilidad.py` | La matriz existe y lista los huecos. En vault-dev-codex da 0 de 8 requisitos con test y 7 tests sin requisito: las notas son anteriores a `relations:`. Se cumple cuando los requisitos `M` no tengan huecos. **Re-medido el 2026-12-03:** no se re-guarda con relaciones porque no hay de dónde sacarlas. Los 7 tests son inventarios de todo el repo (unit, e2e, performance, security…) y no nombran ningún SPEC. Ningún requisito cita el ADR del que nace. Escribir `validates`/`decided_by` sin esa evidencia sería rellenar (glosario, B5). Lo que falta lo decide el responsable: qué test valida cada SPEC y qué ADR lo originó |
| RDD-11 | **Parcial (2026-12-02)**: la evidencia declarada mide otra cosa. La puerta `fuente_unica` mide AP-05 sobre datos tipados en notas (0 conflictos, baseline 0), no la unicidad de catálogos. La unicidad de catálogos la sostienen tests por familia (`test_estados_de_control_fuente_unica.py`, `test_slug_acotado.py`) | puerta `fuente_unica` y tests por familia | Falta una medida que cubra todos los catálogos |
| RDD-12 | Cumplido por otro camino | `CAMPO_DE_SUBTIPO`, `subtipo_de(fm)` | No se añadió `subtype`: el catálogo lee los nombres que ya existen como uno solo y B8 cuenta los que falten |
| RDD-13 | Cumplido y ratificado | `PROMETIDO_SALDADO` | Hay una cuarta forma de saldo, `si_se_da`: `coverage` se escribe solo si quien llama lo mide (`vault_test_save --coverage`). `duration` pasó a `si_se_da`: lo escribe `vault_ronda --cerrar`, que mide desde `opened_at` ([plan](PLAN-DE-CIERRE.md) P3) |
| RDD-14 | **Cumplido (2026-12-02)**: 106 de 106 normas con test. AP-06, AP-23, AP-66 y CN-05, antes cubiertas solo por puerta, tienen caso que dispara y caso que no en `tests/test_normas_cubiertas_solo_por_puerta.py` | `vault_blueprint.cobertura_de_normas` | — |
| RDD-15 | Cumplido | `PUNTOS_DE_GANCHO` (`vault/kernel/ganchos.py`) | Tres puntos con su fichero, función y guards, verificados por `ast` en el test |
| RDD-16 | Cumplido | AP-64; [ADR-0011](adr/0011-reglas-json-es-del-responsable.md) | `reglas.json` lo edita solo el responsable |
| RDD-17 | Cumplido | `vault_metricas` (`brecha_B1`, `brecha_B3`, `brecha_B7`, `identidad_escrita`, `huerfanos`) | Sin dueño, sin origen y prometido sin escritor se calculan desde el registro, y `identidad_escrita` los mide sobre lo escrito (FLAG-006). **Cerrado 2026-12-02:** `huerfanos` es observada: `vault_metricas --registrar-huerfanos VAULT` corre `vault_graph_inspect` sobre un vault en disco (primera observación: 0 en vault-dev-codex). Antes: «Huérfanos queda abierto: `vault_metricas` mide el repo, no un vault en disco» |
| RDD-18 | Cumplido | `medir_brechas()`, `TECHO_DE_BRECHAS` | B2, B9–B11 y B13 no tienen contador numérico; su motivo está en `BRECHAS_SIN_MEDIDA`. B12 cuenta tipos sin RACI (ADR-0015), techo 0 |
| RDD-19 | Cumplido | `vault_bug_save` (conserva `id` al mover); `tests/test_identidad_estable_al_reguardar.py` | Medido el 2026-12-02 en el tipo que se mueve de carpeta (bug). Los demás tipos no cambian de ubicación tras crearse. Definiciones en [GLOSARIO.md](GLOSARIO.md) §3.8 |

**Lección de método:** comprobar antes de corregir. Las premisas de RDD-5 y
RDD-12 eran falsas. En los dos casos bastaron un catálogo y un guard, sin
añadir campos duplicados.

**Plan de cierre:** cada pendiente de esta tabla tiene solución, test y carril en
[PLAN-DE-CIERRE.md](PLAN-DE-CIERRE.md). Allí consta también que `duration` sí tiene
fuente (`vault_ronda`), lo que corrige la nota de RDD-13.

## 12. Directrices y métricas que existían fuera de este RDD (Observado)

Se buscó en `docs/` y `docs/auditorias/` qué documentos fijan directrices o
métricas sin que este RDD ni el glosario los citaran. El RDD nombraba
`vault_metricas` y las brechas, pero no los documentos donde ya viven las
reglas de medida.

| Documento | Qué fija | Relación con el RDD |
|---|---|---|
| [METRICAS.md](METRICAS.md) | 26 métricas (13 de desarrollo, 13 de producto; cinco miden las brechas B1, B3, B4, B5 y B7 desde el registro `identidad_escrita` mide los dorados y `huerfanos` un vault en disco), cada una con dirección de mejora, objetivo fechado y cadencia | RDD-17 apunta aquí; publica sus cuatro contadores |
| [GUIA-DE-PRODUCCION.md](GUIA-DE-PRODUCCION.md) | Promesas al consumidor y quién las ejerce; métrica `promesas_descubiertas` | Directriz de producto que el RDD no recoge |
| [PUERTAS.md](PUERTAS.md) · [CARRILES.md](CARRILES.md) | Qué se verifica, cuándo y con qué presupuesto de tiempo | Recoge las «puertas de calidad» de §2 |
| [MAPA-CONTEOS-Y-REGISTROS.md](MAPA-CONTEOS-Y-REGISTROS.md) | El registro canónico de cada cifra y el test que la fija | Sostiene RDD-11 (fuente única) |
| [INVENTARIO-DE-PROCESOS.md](INVENTARIO-DE-PROCESOS.md) | Veredicto de cierre de cada proceso con etapas | Sin requisito equivalente |
| [AUDITORIA-DE-GOBIERNO.md](AUDITORIA-DE-GOBIERNO.md) | `G-01..G-12`, todos cerrados | Antecedente de RDD-5 a RDD-7 |
| [Lecciones por familia](auditorias/2026-11-29-lecciones-por-familia.md) | Familias `F1..F13` y umbral de escalamiento `>= 2` | RDD-21 lo mide |
| RSC-6 (`vault/kernel/banderas.py`) | Un procedimiento repetido a mano tres veces sobre un destino (bandera `procedimiento`, sin contar las `dismissed`) pasa a `automation_candidates` en `vault_propagate --curate-plan` | Sin requisito equivalente; directriz del ciclo de curación (`SP-05`) |
| [Constitución arquitectónica](architecture/CONSTITUCION-ARQUITECTONICA.md) | Principios de capas y dependencias, ratificados el 2026-10-28 (DEC-01) | Marco de RDD-11 y de las puertas `arquitectura` y `kernel` |
| [Catálogo de quality gates](../audits/fase2/catalogo-qg.yaml) · [Política de certificación](../audits/fase2/POLITICA-CERTIFICACION-PRODUCTO.md) | Puertas de decisión `QG-NN` sobre las puertas técnicas; certificación en runtime limpio y sandbox canónico (ratificada el 2026-10-30) | Sin requisito equivalente |
| [Pirámide de validación](../audits/architecture/PIRAMIDE-VALIDACION.md) | Niveles L0–L3 por mediana de tiempo por caso, medidos sobre un JUnit real | Sostiene los carriles `dev` y `merge` |
| [Contrato de context-pack](CONTRATO-CONTEXT-PACK.md) · [Contrato de descubrimiento](CONTRATO-DESCUBRIMIENTO.md) | Presupuesto de contexto y descubrimiento de tools por MCP | Sin requisito equivalente |
| [HOTFIX.md](HOTFIX.md) · [RELEASE-EVIDENCE.md](RELEASE-EVIDENCE.md) | Camino de corrección de una versión publicada y evidencia ligada al candidato | Sin requisito equivalente |
| [CONCURRENCIA.md](CONCURRENCIA.md) · [FORK.md](FORK.md) | Varios agentes sobre un vault; extender antes que hacer un fork | Sin requisito equivalente |
| `scripts/*-baseline.json` (18) | Deuda aceptada por puerta, que solo puede encoger | La puerta `baselines_no_crecen` lo vigila; RDD-18 |

**Requisitos propuestos** (Propuesta: no decididos; cada uno necesita un ADR):

| ID | Prio | Requisito | Aceptación |
|---|---|---|---|
| RDD-19 | S | `vault_metricas` publica las brechas de `medir_brechas()` como métricas calculadas, con techo y dirección «baja» | `vault_metricas --check` incluye B1, B3, B4 y B5, y METRICAS.md las lista. Salda RDD-17 |
| RDD-20 | C | Cada proceso con etapas tiene un veredicto medido y un test de cierre | Ningún proceso `roto` en el inventario de procesos sin entrada de deuda. **Cubierto (2026-12-03):** [ADR-0016](adr/0016-veredicto-medido-por-proceso.md) aceptado (B); los 18 procesos declaran `PROCESOS = ("P-NN",)` en su test de cierre y `tests/test_cierre_por_proceso.py` falla si falta uno |
| RDD-21 | C | Una familia de error que llega a dos casos tiene guard y test (ya lo exige la skill `vault-mejora-continua`, etapa 3) | El ranking de lecciones sin familias `>= 2` «sin guard». **Medido el 2026-12-02** en vault-dev-codex (27 bugs con `family:`): cinco familias llegan a dos casos o más. F1 (3), F2 (2), F4 (10) y F12 (2) tienen guard de familia (puertas de la wheel, AP-51/AP-52, AP-47 con `tests/test_paridad_de_modos.py`, AP-44). **F10 (6 casos) no lo tiene**: DN-01 es una casilla del cierre de sesión, no un guard ejecutable. Además, 5 de los 27 bugs no citan un test en `verified_by`. **Cubierto (2026-12-03, FLAG-011):** F10 tiene guard: `tests/test_regresion_por_bug.py` falla si un `BUG-NNN` citado en un commit no lo nombra ningún test, y `vault_bug_save` avisa (`regression_warning`) de un `fixed` sin `verified_by`. El único hueco que midió, BUG-044, ya tiene test |
| RDD-22 | S | Toda consulta puede devolver la **dirección de memoria** de lo que encuentra (zona › estante › nota › sección › rango) y leer solo esa sección; una dirección vieja se resuelve por la cadena de movimientos y `superseded_by` | `vault_search --direcciones` da la sección mejor puntuada con su dirección; `vault_read --path "nota.md#Encabezado"` devuelve solo esa sección; una ruta movida se resuelve con `resuelta_por`. Sin embeddings ni índice nuevo. **Parcial (2026-12-03):** [ADR-0018](adr/0018-direccion-de-memoria.md) aceptado (D) |
| RDD-23 | S | **Transparencia**: el baúl no hace nada en silencio. Toda respuesta dice qué conocimiento devuelve y con qué certeza, qué operación hizo (o resolvió por su cuenta) y qué datos tocó, omitió u ocultó, y por qué | Ninguna tool resuelve, omite ni oculta sin un campo que lo diga: una ruta resuelta trae `resolved_from`/`resuelta_por`, una nota sustituida `vigente_en`, una búsqueda incompleta `incomplete` y `skipped`, una nota oculta por CIA un `PERMISSION_DENIED` con su nivel. **Propuesto (2026-12-03):** pedido por el responsable («transparencia de lo que pasa, conocimientos, operaciones, datos»). Los campos citados ya existen. **Medido (2026-12-03):** un barrido AST de los 128 scripts del catálogo y de `vault/` (sin `meta_toolkit`) cuenta 308 `except` que solo hacen `pass`, `continue` o `return` vacío, en 111 módulos y 58 tools: 118 omiten un elemento dentro de un bucle y 190 caen a un valor por defecto. Es una cota superior: en la muestra revisada a mano (21, tools Core y Memoria de Contexto) unos 6 son opacidad real y la mayoría son limpieza o defaults legítimos. Opacos confirmados y **corregidos (2026-12-03)**, cada uno con su campo: `vault_context_pack` (`_censo` saltaba notas ilegibles; ahora un aviso en `warnings`), `vault_move --impact` y `vault_delete` (`notas_que_enlazan` saltaba una nota ilegible y contaba de menos los enlaces entrantes; ahora `unreadable_notes`), `vault_ingest` (`_notas_del_paquete` saltaba citas fuera de la raíz o inexistentes y `_indice_del_vault` notas ilegibles; ahora `pack_notes_dropped` y `unreadable_notes`), `vault_write` (sin el validador Mermaid omitía AP-25; ahora `ap25_warning`) y `vault_search --direcciones` (ahora `secciones_error`). Los fija `tests/test_transparencia.py`. Falta revisar el resto (Normas y Salud del Vault concentran 89). El contrato lo fija [ADR-0019](adr/0019-transparencia.md), aceptado en su opción C (2026-12-03): vocabulario común de omisión y el guard `vault_silencio --check --strict` en la puerta rápida, con línea base de 364 sitios que solo encoge. **Encogida (2026-12-03) a 312:** el lote 1 (núcleo: `vault_io`, `vault_errors`, `bloqueo`, `errors_trace`, `proyectos`, `aislamiento_linux`, `trazabilidad_codigo`) declaró 50 silencios legítimos y corrigió 2 opacos: `construir_matriz_rdd` saltaba fuentes y notas ilegibles; ahora `unreadable_sources` y `unreadable_notes`. Sigue opaco `errors_trace.query_trace`, que devuelve `[]` con el log corrupto. **Lote 2 (2026-12-03), 312 → 267:** auditoría y deriva (`vault_audit`, `auditoria_runtime`, `vault_drift_detect`, `vault_quality_check`, `vault_criterios`, `vault_changelog_check`) declararon 44 silencios legítimos; `vault_drift_detect` con git caído devolvía «sin cambios» y ahora marca `incomplete` e `incomplete_reason`. Quedan opacos de auditoría que saltan notas ilegibles sin contarlas (`auditoria_runtime`, `vault_drift_detect --vigencia`) **Lote 3 (2026-12-03), 267 → 225:** grafo y arquitectura (`vault_arch`, `vault_grafo_import`, `vault_graph`, `vault_graph_merge`, `vault_lib`, `graph_fix`, `graph_inspect`) declararon 41 silencios legítimos; `vault_graph` dejaba fuera del grafo, sin decirlo, las notas que no podía leer y ahora las nombra en `unreadable_notes`. Quedan opacos del grafo en `graph_merge`, `graph_fix` y `graph_inspect`. **Lote 4 (2026-12-03), 225 → 175:** paquete `vault/` y `cli/` (repositorios, núcleo, índices, durabilidad, instalación) declararon 49 silencios legítimos; el índice de sección dejaba fuera, sin decirlo, las notas que no podía leer y `vault_section_index` ahora las nombra en `unreadable_notes`. Quedan opacos: `NotaPrevia.leer`, la cola de propagación corrupta de `curacion`, el registro de etiquetas de `vocabulario`, líneas JSONL corruptas de `ciclo_ejecucion` y `registro_de_revision`, `code_review` (impacto transitivo) y `features_y_flujos`. **Lote 5 (2026-12-03), 175 → 123:** el meta-toolkit (baselines, blueprint, catálogo MCP, normas, producción, smoke, spec) declaró 51 silencios legítimos; la matriz de trazabilidad de `vault_metricas` dejaba fuera las notas ilegibles y ahora las nombra en `unreadable_notes`. Quedan opacos: `vault_doc_counts` (un hecho cuyo valor falla se salta), `vault_fuente_unica` (ficheros ilegibles) y `vault_spec_data` (`except Exception` al leer una fuente). |
| RDD-24 | S | **Tópico**: todo recuerdo de conocimiento puede declarar de qué trata (uno o más tópicos), aparte de su tipo, su proyecto y su sección, y el baúl puede consultarlo y agruparlo por tópico | Una nota de `07_Knowledge` escrita con `--topic` lleva `topic:` en su frontmatter; `vault_search --topic` y `vault_context_pack --topic` devuelven solo esas notas; un tópico fuera del vocabulario se escribe con un aviso, no se rechaza (AP-39); `vault_tags` (rebuild) conserva `canonical_tags`. **Cumplido (2026-12-03):** pedido por el responsable («tópico en tema ámbito en conocimiento»); [ADR-0020](adr/0020-topico-del-conocimiento.md) aceptado (B). Lo fija `tests/test_topico_conocimiento.py`. Brecha B14 del [glosario](GLOSARIO.md) cerrada |
