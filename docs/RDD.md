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

- **Complejidad alta para empezar:** 106 normas, 131 tools y 728 ficheros de test; la curva de entrada es empinada.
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
`mcp/nodejs/tools-catalog.json`, 16 skills y 728 ficheros `tests/test_*.py`. El
borrador decía 734 ficheros de test y situaba el catálogo en la raíz; se
corrigió arriba.

**Avance de §9:**

| Paso | Estado | Dónde |
|---|---|---|
| RDD-13 | Cumplido; pendiente de ratificar la forma de saldo | [ADR-0006](adr/0006-saldar-lo-prometido-sin-escritor.md) |
| RDD-18 | Cumplido: un contador por brecha con techo que solo encoge | `vault/kernel/registry.py` (`medir_brechas`) |
| 7.1 identidad (RDD-1 a RDD-4) | ADR propuesto | [ADR-0007](adr/0007-bloque-de-identidad-comun.md) |
| 7.2 estado (RDD-5) | ADR propuesto | [ADR-0008](adr/0008-un-solo-campo-de-estado.md) |
| 7.3 relaciones (RDD-8 a RDD-10) | ADR propuesto | [ADR-0009](adr/0009-relaciones-tipadas.md) |
| RDD-12 y RDD-15 | ADR propuesto | [ADR-0010](adr/0010-subtipo-y-gobierno-del-ciclo.md) |

**Brechas medidas** (`medir_brechas()`, 2026-12-02): B1 = 8, B3 = 10, B4 = 2,
B5 = 10, B6 = 5, B7 = 0 (cerrada), B8 = 5. B2 y B9–B13 no se pueden contar
sobre el esquema; su motivo está en `BRECHAS_SIN_MEDIDA`.

**Decisión pendiente del responsable:** aprobar o rechazar ADR-0007 a ADR-0010.
Ninguno cambia un esquema hasta entonces.
