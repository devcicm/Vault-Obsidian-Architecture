# Vault Obsidian Architecture — Agente LLM con Memoria Documental

**Autor:** CARLOS IVAN CM  
**Versión:** v41.29 - 2026-12-07  
**Aplicable a:** Cualquier agente LLM con acceso a sistema de archivos (Node.js, Python, Go, Rust)

---

## Qué es este estándar

**Vault Obsidian Architecture** es un estándar abierto para dotar a agentes LLM de **memoria documental persistente**: una carpeta de Markdown con frontmatter YAML, wiki-links y un conjunto de tools que la mantienen sana, indexada y auditable entre sesiones.

**El problema que resuelve.** La memoria de un agente es efímera. Cada sesión empieza desde cero aunque el proyecto lleve meses: se repiten errores ya cometidos, las decisiones técnicas no tienen trazabilidad y el conocimiento operativo se pierde. Este estándar convierte ese conocimiento en un activo persistente, versionado y verificable — sin base de datos, sin embeddings y sin servicio externo.

**Qué garantiza.** No es "guardar notas". Es un activo de datos con garantías declaradas y medidas por herramienta:

| | |
|---|---|
| **Tríada CIA** | confidencialidad, integridad y disponibilidad como campos que **cambian el comportamiento** de las tools, no como etiquetas |
| **8 Fundamentos de Datos (F1–F8)** | integridad, consistencia, completitud, exactitud, validez, oportunidad, autenticidad y no repudio — verificables nota a nota |
| **9 dimensiones de Data Quality** | score 0.0–1.0 por nota, umbral 0.7, consumido por el health score del vault |
| **Principios FAIR** | localizable, accesible, interoperable y reutilizable por diseño |
| **V's del Big Data** | volumen, velocidad, variedad, veracidad, valor y variabilidad, cada una atada a una métrica real |
| **Gobernanza y auditabilidad** | catálogo de normas con enforcement automático, cadena de procedencia completa y trazabilidad código↔documento |
| **Alineación normativa** | 31 normas ISO/IEC registradas en `vault_fundamentals_catalog` (entre ellas ISO/IEC 25000/25010/25012/25019/25023/25040/25051, 42001/42005, 27001/27005/27701, 29148, 29119-1..5, 20000-1, 12207, 15289, 15489, 23081, 23894, 33000, 42010, 90003 · ISO 22301, 31000, 9001, 8601) · OWASP Top 10 2021, OWASP API Security 2023 |

Todo lo anterior está declarado, medido y forzado en **[Marco de Datos y Gobernanza](#marco-de-datos-y-gobernanza)**, con su matriz de trazabilidad concepto → métrica → tool → norma.

**Qué NO es.** No es un producto ni un plugin de Obsidian — el agente no necesita Obsidian instalado. No es un sistema de gestión documental para humanos. No es un reemplazo de git, de la wiki del equipo ni de una base de datos: es la capa de memoria que un agente consulta y escribe con reglas.

**Cómo se consume.** Como paquete instalable con CLI (`pip install` → `vault init`, `vault run <tool>`, `vault doctor`), como scripts Python invocados desde un checkout, o directamente vía **MCP** (`mcp/nodejs/vault-mcp-server.mjs`) para que cualquier IA compatible use las tools sin configuración manual.

**Política de no-derogación.** Este documento no se mutila: ninguna tool, norma o sección se elimina al evolucionar el estándar. Lo reemplazado se marca `superseded_by:` y conserva su contrato — ver [Política de no-derogación](#política-de-no-derogación).

### Memoria y recuerdo

Un **recuerdo** es la unidad de memoria del estándar: una nota Markdown con frontmatter YAML que declara al menos `type`, `status`, `project`, `agent`, `owner`, `origin` y `createdAt` (ADR-0007), escrita por el write path único (`vault_write` / `vault_append` y los `*_save`).

La **memoria** de un agente es la suma de los recuerdos de su vault, más el grafo de enlaces entre ellos y los índices derivados que los hacen consultables (`vault_search`, `vault_context_pack`). Los índices se reconstruyen; los recuerdos no.

«Nota» y «recuerdo» designan el mismo fichero: «nota» es su forma en disco, «recuerdo» su papel en la memoria. (ADR-0013, aceptado el 2026-12-02.)

---

> **v39.2 (2026-08-05):** Tres defectos que solo un proyecto ajeno podía enseñar.
> - **Un solo slug.** Había 22 implementaciones repartidas por `scripts/`, en dos
>   familias divergentes: unas dejaban los acentos en el nombre de fichero, otras
>   los borraban. «Características principales» acababa en
>   `caracter-sticas-principales.md`, y el wikilink heredaba el destrozo. Ahora se
>   translitera, y una sola función lo hace.
> - **`vault_migrate_docs` escribía siete líneas.** Cortaba el documento por
>   `split("
", 8)`: frontmatter sin cerrar y cuerpo perdido. Además componía el
>   destino bajo `10_Migrated/` cuando ya venía relativo a la raíz, y escribía con
>   `write_text` — **saltándose el escaneo de secretos**.
> - **AP-17 confundía un contrato con su implementación.** `IRateLimitService` y
>   `RateLimitService` daban ~0.98 de similitud siempre, porque comparar en
>   minúsculas borra la `I`. Ocho pares falsos en el primer proyecto .NET.

---

> **v39.4 (2026-08-05):** La capa por la que un agente descubre el estándar, con contrato ejecutable.
> - **Grupo 37 — Skills.** Una skill se descubre por convención de ruta, y descubrirse
>   por ruta no es estar publicada: `vault-sdd-init` llevaba cuatro versiones con
>   definición, documentación y tests propios, y sin entrada en el catálogo ni en el
>   tool-spec. AP-42 sobre la puerta de entrada de los agentes.
> - **Puerta de vigencia del SDD (`--check`).** El documento generado deriva el rango
>   de antipatrones del registro, así que el recién escrito nunca miente; el de la
>   ejecución anterior sí. Medido: `AP-01..AP-35` en el cuerpo y `AP-01..AP-25` en el
>   índice con el registro en `AP-01..AP-47`.
> - **`--force` no pisa `gaps.md`.** Levanta la idempotencia de lo generado, no el
>   permiso para pisar lo escrito a mano — 85 hallazgos manuales perdidos antes de
>   que la excepción estuviera escrita en el código y no solo en la doc.
> - **`vault_sanacion`**: el plan de las 12 fases medido contra el vault que tienes
>   delante, con `unknown` distinto de `clean` y sin escribir nada.
>
> **v39.3 (2026-08-05):** El camino de ejecución, comprobado por donde se ejecuta.
> - **El runner MCP** —único punto por el que un agente real toca el estándar— no
>   tenía un solo test. Cuatro defectos: el hijo heredaba la consola de Windows y
>   cualquier `→` mataba la tool; un `exit != 0` descartaba el envelope justo cuando
>   las puertas `--strict` lo devuelven completo; el timeout estaba fijo y las tools
>   largas del propio repo eran inalcanzables; y `--file src/foo.ts` resolvía contra
>   `scripts/`, no contra el directorio del usuario.
> - **Una sola verdad para «cuál es el vault»**: 89 módulos congelaban `VAULT_ROOT`
>   en el import, así que `set_vault_root()` cambiaba la respuesta pública y no
>   cambiaba nada de lo que las tools usan para leer y escribir.
> - **Contención en el write path**: 12 escrituras en crudo migradas —el escaneo de
>   secretos, el saneado de encoding y el temp+replace viven ahí—, el escáner deja
>   de fallar abierto en silencio, y la tool que busca secretos deja de persistirlos
>   en claro.
> - **AP-46 — frontmatter a mano**: 26 tools montan el bloque concatenando líneas y
>   ninguna releía el resultado. Se valida la salida, no se reescriben las 26.
> - **AP-47 — el índice dejó de reflejar el disco**: `vault_reindex --check` medía
>   `len(notes) > 0`, así que un índice con una entrada sobre trescientas notas
>   pasaba. El desfase es esperable —consistencia eventual, sin base de datos, y eso
>   es normativo—; que no se midiera, no.
> - **ACID, nombrado**: el estándar ya daba **A** (temp+`os.replace`) e **I**
>   (`file_lock`) sin llamarlas así. La **C** se cierra con AP-47, la **D** pasa a ser
>   una decisión declarada con palanca (`VAULT_FSYNC=1`), y `degraded[]` deja de
>   contar como sano lo que no se pudo leer.
>
> **v39.1 (2026-08-05):** Poblar un vault desde un proyecto que no tiene ninguno.
> - **`vault_onboard` publicada** (Grupo 31 — Bootstrap): estaba documentada en este
>   manifiesto y **no se había ejecutado nunca** — AP-42 literal dentro del repo que
>   define la norma. La primera ejecución real contra un repositorio ajeno devolvió
>   nueve defectos; el peor, que sus 54 notas nacían **todas** en `missingType`.
> - **AP-45 — cobertura sin evidencia**: una nota que existe para llenar la sección,
>   no para afirmar algo. Es más cara que el hueco, porque el hueco se ve.
> - **`docs/MODO-AGENTICO-ONBOARDING.md`**: contraparte del modo de sanación. Donde
>   allí la regla es *nada se borra*, aquí es **nada se inventa**.
> - **Registro único de secciones**: `vault_graph`, `vault_delta` y `vault_graph_merge`
>   tenían 18 de 22 congeladas, así que `17_Preferences`, `18_Bugs`, `19_Audits` y
>   `20_Quarantine` no existían en `graph.json`.
>
> **v39.0 (2026-07-25):** Marco de Datos y Gobernanza explícito.
> - **Nueva sección `## Marco de Datos y Gobernanza`**: Tríada CIA como pilar declarado,
>   los 8 Fundamentos con sus campos y tools, las 9 dimensiones DQ con umbrales,
>   **Principios FAIR** y **las V's del Big Data** (ambos nuevos en el estándar),
>   estados y ciclo de vida, los tres planos de versionado, cadena de trazabilidad,
>   gobernanza, cobertura ISO unificada y **matriz de trazabilidad** de 20 filas.
> - **Registros canónicos ejecutables** en `vault_fundamentals.py`: `CIA_TRIAD`,
>   `FAIR_PRINCIPLES`, `BIGDATA_VS`, `ISO_COVERAGE`, `TRACEABILITY_MATRIX`.
>   Nuevos `--framework` (genera `00_System/data-framework.json` + `.md`) y `--matrix`.
> - **Guard anti-drift**: `vault_norms --check-framework` falla si el manifiesto y el
>   registro se desincronizan. Documentar sin ejecutar deja de ser posible.
> - **Política de no-derogación** declarada: el manifiesto no se mutila por reemplazo.
> - **Changelog consolidado**: entradas faltantes de v34/v35/v36/v38.0/v38.1 añadidas,
>   v27 reubicada, hashes `pending` fijados, ruta de ejemplo corregida.
>
> **v38.1 (2026-07-12):** Contención, idempotencia y enforcement total.
> - **AP-36 nueva** (critical, guard+audit): toda operación escribe SOLO dentro del
>   vault root, es idempotente y deja artefactos rastreables. Backups movidos a
>   `VAULT_ROOT/vault-backups/` (antes escribían fuera del repo); `.bak` de moves a
>   `00_System/.trash/`; stubs de graph-fix a `02_Observability/maintenance/stubs/`.
> - **Enforcement `manual` eliminado**: las 14 normas manuales pasaron a guard/audit.
>   Nuevo `vault_norms.py --audit [--root]` cubre AP-06/07/09/10/15/19/36, CN-02/03, SP-01.
> - **STATUS_VOCAB unificado** (12 valores): resuelve la contradicción CN-03 (7 valores)
>   vs ciclo de vida del spec (`draft→…→obsolete`). Fuente única: `vault_norms.STATUS_VOCAB`.
> - **Índices sin alias**: tablas de índice usan `| [[stem]] | Título | Tipo | Actualizado |`
>   — nunca `[[stem|alias]]` en celdas (confundía agentes, generaba notas en blanco).
>   Saneamiento automático: generador (durante) + self-heal al escribir index.md a mano +
>   `vault_section_index --heal` (retroactivo) + detección en `--audit`.
> - **Vault-root lazy**: `vault_io.set_vault_root()/get_vault_root()` — traces, tokens,
>   locks e índices siguen al `--root` objetivo, no al detectado en import.
>
> **v38.0 (2026-07-11):** Robustez de frontmatter — `vault_lib.parse_frontmatter`
> coacciona valores `datetime`/`date` (auto-parseados por PyYAML) a strings ISO en el
> límite de lectura. Elimina los crashes `datetime not subscriptable` / `not JSON
> serializable` de `vault_audit`/`vault_reindex` sobre vaults escritos por tooling
> anterior — sin migración de datos. Cubierto por `tests/test_vault_frontmatter_dates.py`.

---

## Por qué existe este documento

Los agentes LLM tienen un problema estructural: **su memoria es efímera**. Cada sesión empieza desde cero aunque el proyecto lleve meses en desarrollo. Esto genera:

- El agente repite errores ya cometidos
- No conoce el estado del proyecto sin que se lo expliquen
- Las decisiones técnicas no tienen trazabilidad
- Los patrones implementados se desconocen en sesiones futuras
- La infraestructura (servidores, bases de datos, proxies) debe re-describirse cada vez
- El conocimiento de dominio y las reglas de negocio se pierden
- Los procedimientos operacionales no se acumulan

El **Vault Obsidian** resuelve esto como patrón técnico puro:

> Vault = carpeta de conocimiento en Markdown + YAML frontmatter + wiki-links + búsqueda + versionado + reglas de acceso vía tools

El agente no necesita Obsidian instalado. Necesita el patrón y las tools.

---

## Principios de diseño

### 1. Markdown + Frontmatter YAML como formato universal
Legible por humanos, indexable por máquinas, compatible con git, abre en cualquier editor. El frontmatter YAML permite filtrado estructurado sin base de datos.

### 2. Wiki-links `[[nota]]` para relaciones
Construyen un grafo de conocimiento navegable. El agente conecta proyectos, decisiones, patrones e infraestructura sin base de datos de grafos.

### 3. Versionado automático con `.history/`
Cada `vault_write` sobre una nota existente copia la versión anterior a `.history/{ruta__plana}-{YYYY-MM-DDTHH-mm-ss}.md` (separadores de directorio reemplazados por `__`). Permite `vault_diff` sin git.

### 4. Separación por responsabilidad en carpetas numeradas
El prefijo numérico garantiza orden consistente en cualquier explorador y establece precedencia clara de la información.

### 5. Tools como única interfaz (harness pattern)
El agente **nunca** usa `fs.writeFile` directamente para documentación. Solo usa las vault tools. Esto garantiza: frontmatter correcto, versionado, índice actualizado, trazabilidad.

### 6. Auto-context injection
Al inicio de cada turno, `buildMessages()` ejecuta `getVaultAutoContext()` que busca en el índice las notas más relevantes al input del usuario y las inyecta en el system prompt. El vault se convierte en **RAG sin infraestructura de embeddings**.

### 7. Auto-generación de diagramas
`vault_relation_add` regenera el ERD Mermaid del proyecto automáticamente. `vault_infra_save` regenera el mapa de red. El agente solo describe las relaciones; los diagramas se mantienen solos.

### 8. Ciclo de vida de patrones
Los patrones tienen estado evolutivo: `planificado → en_progreso → implementado | deprecado | refactoring`. Cada transición queda registrada con timestamp, permitiendo reconstruir la historia arquitectónica.

---

## Marco de Datos y Gobernanza

> **Fuente única:** los registros de esta sección viven en `scripts/vault_fundamentals.py`
> (`CIA_TRIAD`, `FUNDAMENTALS`, `FAIR_PRINCIPLES`, `BIGDATA_VS`, `ISO_COVERAGE`,
> `TRACEABILITY_MATRIX`). Se exportan con `vault_fundamentals --framework` a
> `00_System/data-framework.json` + `.md`, y `vault_norms --check-framework` **falla**
> si este documento y el registro se desincronizan en cualquiera de las dos direcciones.
> Ninguna tabla de aquí se mantiene a mano (AP-02, AP-05).

Un vault no es "notas en markdown". Es un **activo de datos** con garantías declaradas y medibles. Esta sección declara cuáles son, qué las mide y qué las hace cumplir. Cada fila apunta a un número que una tool ya produce hoy — no hay afirmaciones aspiracionales (AP-04).

---

### La Tríada CIA — el pilar fundamental

Todo lo demás se apoya aquí. Los tres ejes son campos opcionales de frontmatter que, cuando están presentes, **cambian el comportamiento de las tools** — no son etiquetas decorativas.

| ID | Eje | Campo frontmatter | Valores | Efecto medible |
|---|---|---|---|---|
| **CIA-C** | Confidencialidad | `cia_sensitivity` | `public` · `internal` · `restricted` | `restricted` activa revisión en `vault_security_scan`. En `02_Observability/envs`, `sensitive: true` impide volcar el valor del secreto — solo se documenta proveedor y referencia. |
| **CIA-I** | Integridad | `cia_integrity` | `critical` · `high` · `medium` · `low` | `critical\|high` endurece el umbral de actualidad de **30d a 15d** y penaliza **5 pts** (vs 1 pt) en el health score. Pondera `stale_risk` en `vault_impact` y selecciona la estrategia `critical-path` en `vault_propagate`. |
| **CIA-A** | Disponibilidad | `cia_availability` | `high` · `medium` · `low` | Respaldado por `.history/` en cada escritura, backups con manifiesto Merkle en `VAULT_ROOT/vault-backups/` (AP-36) y rollback quirúrgico de migración (AP-10). |

**Por qué es el pilar:** un agente LLM que consume el vault toma decisiones a partir de él. Si el dato no es íntegro, la decisión es incorrecta; si no está disponible, la sesión empieza ciega; si no es confidencial, se filtra un secreto al grafo. Las tres fallas son de impacto distinto pero de la misma clase — pérdida de confianza en la memoria documental.

---

### Los 8 Fundamentos de Datos (F1–F8)

Registro canónico en `vault_fundamentals.FUNDAMENTALS`. Cada fundamento se mapea a una dimensión de Data Quality verificable por nota, con los campos de frontmatter que comprueba y las tools que lo implementan.

| ID | Fundamento | Dimensión DQ | Verifica | Campos | Tools |
|---|---|---|---|---|---|
| **F1** | INTEGRIDAD | `integrity` | Frontmatter parseable, campos estructurales presentes, delimitadores `---` sin corromper | `id`, `title`, `createdAt` | 16 |
| **F2** | CONSISTENCIA | `consistency` | Todo `[[wiki-link]]` resuelve, `type` coincide con la carpeta, índices JSON sincronizados | `type` | 22 |
| **F3** | COMPLETITUD | `completeness` | `updatedAt` presente, ≥3 líneas de contenido real, ≥1 tag en notas de contenido | `updatedAt`, `tags`, `status`, `type` | 21 |
| **F4** | EXACTITUD | `accuracy` | La nota está en la sección que su `type` exige | `type`, `path` | 7 |
| **F5** | VALIDEZ | `validity` | Valores dentro del vocabulario permitido (`status`, `type`, ejes CIA) | `status`, `type`, `cia_*` | 5 |
| **F6** | ACTUALIDAD / OPORTUNIDAD | `timeliness` | `updatedAt` dentro del umbral, salvo `evergreen: true`; umbral endurecido por CIA-I | `updatedAt`, `evergreen`, `cia_integrity` | 11 |
| **F7** | AUTENTICIDAD | `authenticity` | Consta qué agente escribió la nota | `agent` | 14 |
| **F8** | NO REPUDIO | `non_repudiation` | La operación dejó rastro en el change-log: `vault_write` anota cada alta y cada cambio, y nada se borra en silencio (SP-01) | — | 11 |

**Consulta:** `vault_fundamentals --list` · `vault_fundamentals --check <ruta>` (pass/fail por fundamento) · `vault_fundamentals --coverage` (matriz tool × fundamento).

---

### Las 9 dimensiones de Data Quality

`vault_quality_check` puntúa **cada nota** en las 8 dimensiones de F1–F8 más una suplementaria:

| Dimensión | Origen | Qué penaliza |
|---|---|---|
| `integrity`, `consistency`, `completeness`, `accuracy`, `validity`, `timeliness`, `authenticity`, `non_repudiation` | F1–F8 | ver tabla anterior |
| **`uniqueness`** | suplementaria (DQ-9) | duplicación canonical-shadow (AP-17) y duplicación entre carpetas (AP-18) |

- **Escala:** 0.0–1.0 por dimensión. **Global** = media no ponderada de las 9.
- **Umbral:** 0.7. Las notas por debajo se reportan en `notes_below_threshold`.
- **Artefacto:** `00_System/quality-index.json`.
- **Consumidor:** `vault_audit` expone el bloque `dqHealth` con estados `fresh | stale | update_in_progress | unavailable`.

---

### Principios FAIR

Findable, Accessible, Interoperable, Reusable. El vault los cumple por diseño, no por añadido — esta tabla nombra el mecanismo concreto de cada uno.

| ID | Principio | Mecanismo en el vault | Métrica |
|---|---|---|---|
| **FAIR-F** | **Findable** (localizable) | Campo `id` obligatorio (F1), `search-index.json` con scoring `título×4 + coincidencias`, índices de sección auto-generados e índice maestro en `99_Index/` | cobertura de `id` · notas huérfanas |
| **FAIR-A** | **Accessible** (accesible) | Markdown plano + YAML sobre el sistema de archivos. Abre en cualquier editor, versiona en git, se lee **sin Obsidian y sin las tools**. Las tools son conveniencia de escritura, no requisito de lectura | cero dependencias de lectura |
| **FAIR-I** | **Interoperable** | Frontmatter YAML con vocabulario canónico (`type`, `status` vía `STATUS_VOCAB`, `tags`), `[[wiki-links]]` como aristas, Mermaid para diagramas, `graph.json` como grafo explícito, MCP como protocolo de consumo | broken links = 0 · coherencia `type`↔carpeta |
| **FAIR-R** | **Reusable** | Cadena de procedencia PAT-5 (`agent`, `createdAt`, `updatedAt`, `norm_refs`), historial completo en `.history/`, change-log append-only y LICENSE del repositorio | cobertura de `agent` (F7) · entradas de change-log (F8) |

---

### Las V's del Big Data

El vault no maneja petabytes, pero sí las mismas tensiones a su escala. Cada V está atada a una métrica que una tool ya emite.

| ID | V | Qué mide | Métrica / Artefacto | Control que la contiene |
|---|---|---|---|---|
| **V1** | **Volumen** | cuánto conocimiento acumula sin degradar la navegación | total de notas y tamaño del grafo · `graph.json` | AP-23 (techo de complejidad por nota) + índices por sección |
| **V2** | **Velocidad** | a qué ritmo cambia el conocimiento entre sesiones | cambios por sesión · `.change-log.jsonl`, session-delta | SP-03 (snapshot antes de operación masiva) + `vault_impact` |
| **V3** | **Variedad** | cuántas naturalezas de conocimiento conviven bajo un esquema | 23 secciones canónicas × vocabulario `type` · `vault_registry.SECTIONS` | CN-02 (destinos restringidos) + F4 (exactitud) |
| **V4** | **Veracidad** | cuánto se puede confiar en lo que el vault afirma — **la V que más importa a un agente LLM** | `overall_dq_score` 0.0–1.0, umbral 0.7 · `quality-index.json` | AP-01 (alucinación), AP-04 (aspiracional), AP-11 (skeleton) + content gate |
| **V5** | **Valor** | cuánto del conocimiento se convierte en decisión útil | health score 0–100 · `vault_audit.nextActions` | el audit emite la lista ejecutable de comandos para recuperar 100/100 |
| **V6** | **Variabilidad** | cuánto deriva el significado de la nota respecto al código real | drift doc↔código · tags `@vault:` | AP-08 (versiones obsoletas) + trazabilidad bidireccional |

---

### Estados y ciclo de vida

El vocabulario de `status` es **fuente única** en `vault_norms.STATUS_VOCAB` (12 valores) — resuelve la contradicción histórica entre CN-03 y el ciclo de vida del spec. La lista canónica y su enforcement se documentan en [CN-03](#cn-03--standard-status-vocabulary--vocabulario-canónico-de-metastatus); aquí solo se declara el flujo (AP-05: no se duplica la lista).

```mermaid
stateDiagram-v2
    state stub
    state draft
    state planned
    state in_progress
    state implemented
    state verified
    state deprecated
    state refactoring
    state obsolete
    [*] --> stub: vault_graph_fix --stubs
    stub --> draft: primer contenido real (>=3 lineas)
    [*] --> draft: vault_write (content gate)
    draft --> planned: se decide construirlo
    planned --> in_progress: comienza la implementacion
    in_progress --> implemented: entregado
    implemented --> verified: validado en campo
    verified --> deprecated: sustituido
    implemented --> refactoring: se rehace
    refactoring --> implemented
    deprecated --> obsolete: sin uso
    obsolete --> [*]: SP-01 change_log obligatorio
```

**Regla de transición:** ninguna nota salta de `stub` a `verified`. Cada transición la provoca una tool y queda registrada con timestamp — la historia del estado es reconstruible con `vault_timeline`.

---

### Versionado — cuatro planos independientes

Confundirlos es una fuente clásica de error. Son cuatro relojes distintos:

| Plano | Qué versiona | Artefacto | Tool | Formato |
|---|---|---|---|---|
| **Estándar** | las reglas y el contrato de tools | `00_System/standard-version.json` | `vault_version`, `vault_standard_upgrade` | `vN.M` |
| **Nota** | el contenido de un documento | `.history/{ruta__plana}-{timestamp}.md` | `vault_write` (automático), `vault_diff` | timestamp ISO 8601 |
| **Backup** | el estado completo del vault | manifiesto con raíz Merkle | `vault_backup`, `vault_backup_list`, `vault_restore` | timestamp + hash |
| **Operación** | lo que hizo cada operación, incluidas las que tocan varias notas | `.git/` del vault, un commit por operación | `vault_undo --commits`, `vault_undo --to` | commit con tool y agente |

**Por qué el cuarto plano (v41.26).** Los tres primeros no cubren una operación
que toca varias notas: `.history/` es por nota, el backup es de todo el vault y
el change-log es el registro, no el contenido. El repo que nace con cada vault
—la casa y, desde v41.26, también una ruta personalizada— sí: `wrap_main`
versiona al cerrar cada operación que escribió algo, con un mensaje que nombra
la tool y el agente, y `vault_undo --to <commit>` devuelve el vault a como
estaba. El deshacer **no usa verbos destructivos de git**: el commit se lee
(`git archive`) y el contenido se aplica por el write path, versionando cada
nota antes; lo que sobra se declara y solo se borra con `--force` (AP-68
prohíbe `checkout`/`reset`/`clean` a las tools).

**Criterio de versión del estándar:** se incrementa cuando **cambia el comportamiento** — una norma nueva, un contrato de tool modificado, un guard añadido. Un cambio que solo reescribe texto no merece versión. El formato es siempre `vN.M`, sin excepciones.

---

### Trazabilidad y Auditabilidad

Todo nodo del vault es rastreable hasta su origen. La cadena completa:

```
código fuente (@vault: tag)
   └─> nota del vault
         ├─ agent:            ← quién la escribió           (F7 Autenticidad)
         ├─ createdAt/updatedAt ← cuándo                     (F6 Actualidad, ISO 8601)
         ├─ norm_refs:        ← bajo qué normas             (gobernanza)
         ├─ .history/         ← todas sus versiones previas (CIA-A)
         ├─ .git/             ← una entrada por operación    (deshacer de vault)
         ├─ .change-log.jsonl  ← qué se creó/movió/borró     (F8 No repudio, SP-01)
         ├─ .tool-trace.json  ← qué tool tocó qué y cuándo  (auditabilidad)
         └─ vault-backups/    ← manifiesto Merkle verificable
```

**Garantía operativa:** nada se borra en silencio. SP-01 exige entrada en el change-log **antes** de eliminar, y AP-36 garantiza que toda operación deje su artefacto **dentro** del vault root y sea idempotente.

---

### Gobernanza

| Eje | Mecanismo | Ubicación |
|---|---|---|
| **Normas del estándar** | catálogo AP-XX / PAT-X / SP-XX / CN-XX con niveles `guard`, `audit`, `guard+audit`, `recommended` — **cero `manual`** desde v38.1 | `vault_norms`, `00_System/norm-registry.json` |
| **Decisiones de IA** | registro de decisiones asistidas por IA con responsable y alcance | `16_AI_Governance/` |
| **Riesgos** | score `likelihood × impact`, nivel y tratamiento | `02_Observability/risks/` |
| **Privacidad** | registro de tratamiento con detección automática de DPIA | `09_Infrastructure/privacy/` |
| **No conformidades** | NCR con ID auto-generado, 5-Whys y verificación de eficacia | `02_Observability/quality/` |
| **Decisiones técnicas** | ADR con contexto, opciones evaluadas y consecuencias | `03_Decisions/` |
| **Directivas de proyecto** | `DA-{N}` (arquitectura) y `DS-{N}` (seguridad) que extienden las reglas base | `00_System/rules.md` |

**Principio de gobernanza:** una norma sin enforcement automático es una intención, no una regla. Toda norma nueva nace con su guard o su check de audit el mismo día.

**Gestión de cada norma.** Una norma con guard que nadie revisa envejece igual que una sin él: el guard sigue en verde midiendo lo que la norma decía cuando se escribió. Cada norma declara en su `norma.py` cuándo se revisó (`revisado_en`, una fecha). Quién responde de ella (`responsable`) y cada cuántos días toca volver a mirarla (`cadencia_dias`) se derivan: de `vault_norms_catalog.RESPONSABLE_POR_DEFECTO` y de `CADENCIA_POR_ENFORCEMENT`, más corta para las que tienen guard o audit que para las `recommended`, porque un detector desfasado da verde falso. Un paquete solo los escribe si se aparta de lo derivado. `vault_norms --check-framework` falla si el registro no se puede leer (fecha ausente, ilegible o futura, o una norma sin cadencia); una norma vencida sale en `alertas` y en la métrica `normas_vencidas`, sin poner la puerta en rojo, porque vencer es trabajo pendiente y no una contradicción. Revisar es leer la norma contra el código que la sostiene y poner la fecha del día, cambie o no lo demás. La carga inicial es la fecha del último commit que tocó cada `norma.py`, medida con git: cuándo se empaquetó, no una revisión de contenido. Qué normas toca revisar ya lo lista `vault_norms_coherence --disparos`: las de cadencia vencida y aquellas cuyo código de sostén —las tools que la aplican, detectan, siguen o sanan— cambió en git después de su `revisado_en`. Es una lista de trabajo, no una puerta.

---

### Cobertura de normas ISO

Referencia única y con formato canónico de cita. Las citas locales en cada grupo de tools se mantienen; esta tabla las consolida.

**Alineación, no certificación.** Una certificación la emite un tercero sobre una organización; un toolkit no puede tenerla ni darla. Cada fila dice qué cláusula aplica y con qué tool, y el registro (`vault_fundamentals_catalog.ISO_COVERAGE`) declara su `cobertura`: `clausula` si las tools ejercen la cláusula citada, `parcial` si solo una parte, con el `hueco` escrito. `vault_norms --check-framework` falla si una tool citada deja de existir o si una cobertura parcial calla su hueco: una ISO sin ejecutor se lee como cumplimiento y no la ejerce nadie.

| ID | Norma | Cláusula / alcance | Implementado por | Tools | Cobertura |
|---|---|---|---|---|---|
| **ISO-25010** | ISO/IEC 25010:2023 | Modelo de calidad de producto | `quality_characteristics` en requisitos y pruebas (2023, alias 2011), cobertura por característica, scoring de notas y no conformidades | `vault_quality_check`, `vault_ncr_save`, `vault_requirement_save`, `vault_test_save` | parcial |
| **ISO-25000** | ISO/IEC 25000:2014 | División SQuaRE: modelo, medición, requisitos y evaluación | `calidad_iso.py` y `vault_quality_check --iso-quality` | `vault_quality_check`, `vault_requirement_save`, `vault_test_save` | parcial |
| **ISO-25019** | ISO/IEC 25019:2023 | Características de calidad en uso | `quality_in_use` en requisitos y pruebas, cobertura por característica | `vault_requirement_save`, `vault_test_save`, `vault_quality_check` | parcial |
| **ISO-25012** | ISO/IEC 25012:2008 | Calidad del dato de las notas del vault | 15 características mapeadas a F1–F8, CIA y FAIR | `vault_quality_check`, `vault_fundamentals` | parcial |
| **ISO-25023** | ISO/IEC 25023:2016 | Medida de cobertura de la especificación de calidad | `coverage` por característica y `requirement_coverage_ratio` | `vault_quality_check` | parcial |
| **ISO-25040** | ISO/IEC 25040:2024 | Proceso de evaluación en cinco pasos | cada paso con su registro y su recuento | `vault_requirement_save`, `vault_test_save`, `vault_quality_check`, `vault_ncr_save` | parcial |
| **ISO-42001** | ISO/IEC 42001:2023 | Gobernanza de decisiones asistidas por IA | `16_AI_Governance/`; registro de riesgos de IA con revisión periódica | `vault_ai_decision`, `vault_risk_save`, `vault_audit` | parcial |
| **ISO-29148** | ISO/IEC/IEEE 29148:2018 | Especificación y trazabilidad de requerimientos | `14_Requirements/` | `vault_requirement_save` | clausula |
| **ISO-29119** | ISO/IEC/IEEE 29119-3:2021 | Documentación de pruebas | `15_Tests/` enlazado a requerimientos | `vault_test_save`, `vault_test_runner` | clausula |
| **ISO-29119-1** | ISO/IEC/IEEE 29119-1:2022 | Niveles y tipos de prueba | `--test_level`, `--test_kinds` validados | `vault_test_save`, `vault_quality_check` | clausula |
| **ISO-29119-2** | ISO/IEC/IEEE 29119-2:2021 | Procesos dinámicos de prueba y su seguimiento | cada proceso con la tool que lo registra | `vault_test_save`, `vault_test_runner`, `vault_env_matrix`, `vault_bug_save`, `vault_quality_check` | parcial |
| **ISO-29119-4** | ISO/IEC/IEEE 29119-4:2021 | Técnica de diseño por caso de prueba | `--techniques` validado, recuento por técnica y familia | `vault_test_save`, `vault_quality_check` | parcial |
| **ISO-29119-5** | ISO/IEC/IEEE 29119-5:2024 | Pruebas dirigidas por palabras clave | solo la tabla de contratos del propio toolkit | `vault_test_runner` | parcial |
| **ISO-20000** | ISO/IEC 20000-1:2018 | Incidentes, niveles de servicio, cambios (§8.5.1) y capacidad (§8.4.3) | `02_Observability/incidents/`, SLOs (`throughput`, `saturation`), release con `--change_class` | `vault_incident_save`, `vault_slo_save`, `vault_release_save` | parcial |
| **ISO-22301** | ISO 22301:2019 | Continuidad y recuperación; análisis de impacto (§8.2.2) | backups Merkle, restore verificable, runbooks con su BIA (`--bia`) | `vault_backup`, `vault_restore`, `vault_runbook_save` | parcial |
| **ISO-12207** | ISO/IEC/IEEE 12207:2017 | §6 Procesos del ciclo de vida, cada uno con su registro o declarado fuera | `procesos_iso.PROCESOS_12207`, `vault_audit --procesos-iso` | `vault_release_save`, `vault_env_matrix`, `vault_audit` | parcial |
| **ISO-31000** | ISO 31000:2018 | Identificación, evaluación y tratamiento de riesgos | `02_Observability/risks/` | `vault_risk_save` | clausula |
| **ISO-27001** | ISO/IEC 27001:2022 | Controles de seguridad de la información | escaneo de secretos, `cia_sensitivity`, directivas `DS-` | `vault_security_scan`, `vault_env_save` | parcial |
| **ISO-27005** | ISO/IEC 27005:2022 | Riesgo de seguridad de la información | asignación automática de CIA por tipo e impacto | `vault_risk_save` | clausula |
| **ISO-27701** | ISO/IEC 27701:2019 | Tratamiento de datos personales (GDPR Art. 30 y 35) | `09_Infrastructure/privacy/` con DPIA automática | `vault_privacy_save` | parcial |
| **ISO-9001** | ISO 9001:2015 | §9.2 Auditoría interna · §10.2 No conformidad y acción correctiva | NCR con 5-Whys y verificación de eficacia | `vault_ncr_save`, `vault_audit` | clausula |
| **ISO-8601** | ISO 8601 | Formato de marcas temporales | todo timestamp es UTC `YYYY-MM-DDTHH:mm:ss.sssZ` (AP-13) | `vault_write`, `vault_validate`, `vault_lib` | clausula |
| **ISO-15489** | ISO 15489-1:2016 | Autenticidad, integridad y disposición sin destrucción de los registros | no-derogación con `superseded_by:`, `.history/`, `responsable` (AP-64); calendario de conservación por clase con disposición sin destrucción (AP-77) | `vault_supersede`, `vault_norms`, `vault_arquitectura_en`, `vault_drift_detect` | parcial |
| **ISO-23081** | ISO 23081-1:2017 | Metadatos del registro | contrato de nota versionado publicado como JSON Schema | `vault_contrato_nota`, `vault_esquema` | clausula |
| **ISO-42010** | ISO/IEC/IEEE 42010:2022 | Decisiones de arquitectura y su razonamiento | ADR con AP-07 y AP-64; arquitectura en una fecha o versión; `concerns:` y `viewpoint:` contra su registro (`--intereses`) | `vault_norms`, `vault_arquitectura_en`, `vault_write` | parcial |
| **ISO-15289** | ISO/IEC/IEEE 15289:2019 | Tipo y contenido de cada ítem de información | `SECTION_DOCUMENTACION` con ejes de trazabilidad y versión | `vault_registry`, `vault_contrato_nota` | clausula |
| **ISO-25051** | ISO/IEC 25051:2014 | Afirmaciones verificables de la documentación de producto | cada promesa al consumidor con su ejecutor | `vault_produccion` | parcial |
| **ISO-23894** | ISO/IEC 23894:2023 | Identificación, evaluación, tratamiento y revisión de riesgos de IA; entrada no confiable en la memoria del agente | `risk_type: ai` con `revisado_en` + `cadencia_dias`; `aiRisksReviewOverdue`; pre-vuelo anti-poison no desactivable | `vault_ingest`, `vault_risk_save`, `vault_audit` | parcial |
| **ISO-42005** | ISO/IEC 42005:2025 | A quién afecta una decisión de IA de impacto alto y, por afectado, probabilidad, severidad y mitigación | `--affected` + `impact_assessment`; `--assessment` + `evaluacion_por_afectado`; AP-65, AP-78 | `vault_ai_decision`, `vault_norms`, `vault_audit` | clausula |
| **ISO-33000** | ISO/IEC 33020:2019 (serie ISO/IEC 33000, antes ISO/IEC 15504 SPICE) | Nivel de capacidad 0-5 por proceso de 12207 | `process_capability:` en `19_Audits/runs`, validado por `vault_audit --procesos-iso` | `vault_write`, `vault_audit` | parcial |
| **ISO-90003** | ISO/IEC/IEEE 90003:2018 | ISO 9001 aplicada al software, cláusula a cláusula | `procesos_iso.CLAUSULAS_90003` con ejecutor o hueco | `vault_requirement_save`, `vault_release_save`, `vault_ncr_save`, `vault_quality_check`, `vault_audit` | parcial |
| **OWASP-T10** | OWASP Top 10 2021 | Las 10 vulnerabilidades más críticas de aplicaciones web | escaneo con mapeo A01–A10, hallazgos con CWE | `vault_security_scan` | — |
| **OWASP-API** | OWASP API Security 2023 | Las 10 vulnerabilidades más críticas de APIs | hallazgos con API-specific CWE, campos `owasp_category` + `cwe_id` | `vault_security_scan`, `vault_log_error` | — |

---

### Matriz de trazabilidad: concepto → métrica → tool → norma

La vista de una pantalla que hace verificable todo lo anterior. Generada por `vault_fundamentals --matrix`.

| Concepto | Métrica | Umbral | Tool | Artefacto | Enforcement |
|---|---|---|---|---|---|
| Confidencialidad (CIA-C) | hallazgos de secretos expuestos | 0 | `vault_security_scan` | `02_Observability/security/` | guard+audit |
| Integridad (CIA-I / F1) | `dq.integrity` | 0.0–1.0, ≥0.7 | `vault_quality_check` | `00_System/quality-index.json` | audit |
| Disponibilidad (CIA-A) | backups con manifiesto Merkle verificable | ≥1 reciente | `vault_backup` | `vault-backups/` | guard (AP-36) |
| Consistencia (F2) | wiki-links rotos | 0 | `vault_audit` | `99_Index/graph.json` | guard+audit |
| Completitud (F3) | líneas reales de contenido | ≥3 | `vault_write` | content gate | guard |
| Exactitud (F4) | coincidencia `type` ↔ carpeta | 100% | `vault_validate` | `vault_registry.SECTIONS` | audit (CN-02) |
| Validez (F5) | `status` dentro de `STATUS_VOCAB` | 12 valores | `vault_norms --audit` | `vault_norms.STATUS_VOCAB` | audit (CN-03) |
| Oportunidad / Actualidad (F6) | antigüedad de `updatedAt` | 30d · 15d si CIA `critical\|high` | `vault_audit` | bloque `stale` | audit |
| Autenticidad (F7) | cobertura del campo `agent` | 100% | `vault_quality_check` | frontmatter `agent:` | audit (AP-16) |
| No repudio (F8) | entradas en change-log | 1 por nota | `vault_change_log` | `00_System/.change-log.jsonl` | audit (SP-01) |
| Unicidad (DQ-9) | duplicados canonical-shadow | 0 | `vault_merge --action detect` | `quality-index.json` | audit (AP-17/18) |
| Localizable (FAIR-F) | notas huérfanas | 0 | `vault_audit` | `99_Index/index.md` | audit |
| Interoperable (FAIR-I) | errores de sintaxis de wiki-link | 0 | `vault_graph_inspect` | `graph.json` | guard (AP-22/24) |
| Reutilizable (FAIR-R) | cadena de procedencia completa | `agent` + timestamps | `vault_diff` | `.history/` | audit (PAT-5) |
| Veracidad (V4) | `overall_dq_score` | ≥0.7 | `vault_quality_check` | `vault_audit.dqHealth` | audit |
| Valor (V5) | health score | 0–100, objetivo 100 | `vault_audit` | `vault_audit.nextActions` | audit |
| Variabilidad (V6) | drift doc ↔ código | 0 | `vault_drift_detect` | tags `@vault:` | audit (AP-08) |
| Contención (AP-36) | escrituras fuera del vault root | 0 | `vault_norms --audit` | `vault_io.get_vault_root()` | guard+audit |
| Gobernanza de IA | decisiones de IA registradas | 1 por decisión | `vault_ai_decision` | `16_AI_Governance/` | recommended |
| Auditabilidad | operaciones con traza | 100% | `vault_errors_trace` | `00_System/.tool-trace.json` | automático |

> Los ejes `FAIR-A`, `V1`, `V2`, `V3` y `V5` no tienen fila de guard propia porque son **propiedades emergentes** del diseño (formato plano, estructura numerada, change-log) — se miden, pero no hay nada que forzar: no se pueden violar sin abandonar el estándar entero.

---

### Política de no-derogación

> **El manifiesto es la representación pública del estándar.** No se mutila.

Ninguna tool, grupo, norma, sección ni entrada de changelog se elimina de este documento. Cuando algo se reemplaza:

1. Se **conserva** su contrato y su descripción original.
2. Se marca con `superseded_by:` apuntando a lo que lo sustituye, y con la versión en que ocurrió.
3. Se explica **por qué** cambió — la razón es tan valiosa como el reemplazo.

**Motivo:** los vaults de la flota corren versiones distintas del estándar. Un contrato borrado del documento deja huérfano a todo consumidor que aún lo usa, y convierte el manifiesto en una foto del presente en lugar de la historia del estándar. Borrar también destruye la trazabilidad que F8 (no repudio) exige del propio documento que la define.

Lo único que se corrige sin conservar es el **error factual**: un hash equivocado, una ruta que no existe, un conteo desactualizado.

---

## Estructura del Vault

**Convención de nombre:** el directorio raíz del vault debe llamarse `vault-{nombre}` donde `{nombre}` es el slug del proyecto o contexto (ej: `vault-mi-proyecto`, `vault-ans`, `vault-homelab`). Este prefijo permite identificar vaults a simple vista en cualquier explorador de archivos y distinguirlos del directorio de backups hermano.

> **Regla para el agente:** al crear un vault nuevo, SIEMPRE usar el prefijo `vault-` en el nombre del directorio. Nunca crear el vault en un directorio sin este prefijo.

```
vault-{nombre}/          ← raíz del vault (SIEMPRE con prefijo vault-)
├── 00_System/
├── identity.md              — quién es el agente, capacidades, propósito
├── rules.md                 — reglas de comportamiento y límites
├── tool-contracts.md        — qué tools existen, comando para ejecutarlas, output que devuelven
└── backups/
    └── {tipo}-{YYYY-MM-DD}-{slug}.md  — registro de backup ejecutado (vault, db, archivos)

01_Projects/
│   └── {slug}/
│       ├── overview.md       — descripción ejecutiva, stack técnico
│       ├── architecture.md   — arquitectura técnica detallada
│       ├── status.md         — estado actual, blockers (auto-actualizado por vault_project_status)
│       ├── directives.md     — estándares, convenciones, restricciones del proyecto
│       ├── changelog.md      — historial append-only (auto-actualizado)
│       ├── decisions.md      — ADRs específicos del proyecto
│       └── envs.md           — variables de entorno por ambiente (dev/staging/prod): nombre, propósito, sensible, dónde se configura — nunca los valores reales
│
├── 02_Observability/
│   ├── errors/
│   │   └── {YYYY-MM-DD}-{slug}.md   — error, stack trace, contexto, solución
│   ├── antipatterns/
│   │   └── {slug}.md                — antipatrón, por qué es problemático, alternativa
│   ├── vulnerabilities/
│   │   ├── security-scan-{proyecto}-{fecha}.md  — reporte consolidado de vault_security_scan
│   │   └── {ruleId}-{slug}-{fecha}.md           — hallazgo individual (crítico/alto) con mitigación
│   ├── waf/
│   │   └── {proyecto}-{slug}.md     — regla de firewall activada, bypass detectado, contexto de la amenaza
│   ├── metrics/
│   │   └── {proyecto}-{slug}.md     — SLI/KPI: qué se mide, servicio, valor objetivo, unidad, herramienta de recolección
│   ├── alerts/
│   │   └── {proyecto}-{slug}.md     — regla de alerta: condición, umbral, canal de notificación, link al runbook de respuesta
│   └── slos/
│       └── {proyecto}-{slug}.md     — SLO: indicador medido (SLI), objetivo (%), ventana de tiempo, política de burn rate
│
├── 03_Decisions/
│   └── {YYYY-MM-DD}-{slug}.md       — ADR: contexto, opciones evaluadas, decisión, consecuencias
│
├── 04_Sessions/
│   └── {YYYY-MM-DD}.md              — log acumulativo diario (auto-gestionado por el harness)
│
├── 05_Patterns/
│   ├── design/
│   │   └── {proyecto}-{patron}.md   — GoF: Singleton, Factory, Observer, Strategy, Proxy...
│   ├── architecture/
│   │   └── {proyecto}-{patron}.md   — MVC, Hexagonal, Event-Driven, CQRS, Microservices...
│   ├── code/
│   │   └── {proyecto}-{patron}.md   — Retry, Circuit-Breaker, Cache-Aside, Saga, Rate-Limit...
│   ├── integration/
│   │   └── {proyecto}-{patron}.md   — REST, GraphQL, Pub-Sub, Webhook, gRPC, Message-Queue...
│   └── {proyecto}-patterns-index.md — índice auto-actualizado de todos los patrones del proyecto
│
├── 06_Diagrams/
│   ├── entity/
│   │   ├── {proyecto}-erd.md         — ERD Mermaid auto-generado por vault_relation_add
│   │   └── {proyecto}-relations.json — relaciones en crudo (fuente de verdad del ERD)
│   ├── component/
│   │   └── {proyecto}-{slug}.md      — diagrama de componentes/módulos
│   ├── sequence/
│   │   └── {proyecto}-{slug}.md      — diagrama de secuencia de flujos
│   ├── dependency/
│   │   └── {proyecto}-{slug}.md      — grafo de dependencias entre módulos/paquetes
│   └── flow/
│       └── {proyecto}-{slug}.md      — flujos generales, decisiones de proceso, diagramas de negocio
│
├── 07_Knowledge/
│   ├── glossary/
│   │   ├── {dominio}/               — subcarpeta por área de dominio (ej: finanzas/, ia/, ecommerce/)
│   │   │   └── {slug}.md
│   │   └── {slug}.md                — término de dominio o negocio con su definición completa
│   ├── apis/
│   │   ├── {proveedor-o-proyecto}/  — subcarpeta por proveedor o proyecto (ej: proveedor-externo/, mi-api/, servicio-pago/)
│   │   │   └── {endpoint-slug}.md
│   │   └── {slug}.md                — API externa/interna: endpoints, auth, rate limits, ejemplos
│   ├── concepts/
│   │   ├── {proyecto}/              — subcarpeta por proyecto (ej: mi-servicio/, ecommerce/)
│   │   │   └── {slug}.md
│   │   └── {slug}.md                — cómo funciona algo técnico en este proyecto específico
│   ├── business-rules/
│   │   ├── {modulo-o-dominio}/      — subcarpeta por módulo o área de negocio (ej: facturacion/, inventario/)
│   │   │   └── {slug}.md
│   │   └── {slug}.md                — regla de negocio no obvia, con contexto y excepciones
│   ├── configs/
│   │   ├── {herramienta}/           — subcarpeta por herramienta o entorno (ej: nginx/, postgres/, node/)
│   │   │   └── {slug}.md
│   │   └── {slug}.md                — configuración importante de herramienta o entorno
│   ├── dependencies/
│   │   ├── {proyecto}/              — subcarpeta por proyecto (ej: api-gateway/, ecommerce/)
│   │   │   └── {package-slug}.md   — paquete/librería: nombre, versión, propósito, por qué se eligió, alternativas descartadas
│   │   └── {package-slug}.md
│   └── frameworks/
│       ├── {proyecto}/              — subcarpeta por proyecto
│       │   └── {framework-slug}.md — framework: rol en el proyecto, convenciones adoptadas, decisiones de configuración
│       └── {framework-slug}.md
│
├── 08_Runbooks/
│   ├── deploy/
│   │   └── {proyecto}-{slug}.md     — procedimiento de despliegue paso a paso
│   ├── debug/
│   │   └── {proyecto}-{slug}.md     — cómo debuggear un tipo específico de problema
│   ├── setup/
│   │   └── {proyecto}-{slug}.md     — instalación y configuración inicial del entorno
│   ├── rollback/
│   │   └── {proyecto}-{slug}.md     — cómo revertir un deploy o migración
│   ├── maintenance/
│   │   └── {proyecto}-{slug}.md     — tareas periódicas de mantenimiento
│   ├── pipeline/
│   │   └── {proyecto}-{slug}.md     — cómo ejecutar, reparar o reintentar un pipeline CI/CD: qué hace cada etapa, cómo diagnosticar fallos
│   └── incident/
│       └── {proyecto}-{slug}.md     — respuesta a incidentes: pasos de contención y recuperación
│
├── 09_Infrastructure/
│   ├── servers/
│   │   ├── {entorno}/               — subcarpeta por entorno (ej: homelab/, produccion/, staging/)
│   │   │   └── {nombre}.md
│   │   └── {nombre}.md              — servidor físico, VM o VPS: IP, OS, recursos, rol
│   ├── services/
│   │   ├── {proyecto}/              — subcarpeta por proyecto o stack (ej: mi-servicio/, ecommerce/)
│   │   │   └── {nombre}.md
│   │   └── {nombre}.md              — servicio desplegado: puerto, versión, dependencias
│   ├── databases/
│   │   ├── {proyecto}/              — subcarpeta por proyecto (ej: erp/, analytics/)
│   │   │   └── {nombre}.md
│   │   └── {nombre}.md              — BD, cache, cola: tipo, versión, host, esquema
│   ├── network/
│   │   ├── {entorno}/               — subcarpeta por entorno o ubicación (ej: homelab/, cloud/)
│   │   │   └── {nombre}.md
│   │   └── {nombre}.md              — nginx, proxy, firewall, VLAN, DNS, CDN
│   ├── containers/
│   │   ├── {proyecto}/              — subcarpeta por proyecto o stack (ej: docker-compose/, k8s/)
│   │   │   └── {nombre}.md
│   │   └── {nombre}.md              — contenedor Docker, LXC, pod Kubernetes
│   ├── pipelines/
│   │   ├── {proyecto}/              — subcarpeta por proyecto
│   │   │   └── {nombre}.md
│   │   └── {nombre}.md              — pipeline CI/CD: plataforma (GitHub Actions/GitLab CI/Jenkins), etapas, triggers, artefactos generados
│   ├── secrets/
│   │   ├── {proyecto}/              — subcarpeta por proyecto
│   │   │   └── {nombre}.md
│   │   └── {nombre}.md              — secreto documentado: nombre de la variable, proveedor de gestión, scope, política de rotación — NUNCA el valor real
│   ├── .infra-index.json            — índice estructurado de componentes (fuente de verdad del mapa)
│   └── infra-map.md                 — mapa de red Mermaid auto-generado (todas las conexiones)
│
├── 10_Migrated/                     — documentación externa migrada por vault_migrate_docs
│   ├── _staging/                    — zona de aterrizaje: TODOS los docs llegan aquí primero
│   │   └── {slug}.md                — copia del original convertida a Markdown + frontmatter, sin distribuir aún
│   ├── direct/
│   │   └── {slug}.md                — stub de archivo distribuido con relación DIRECTA (link → destino final)
│   ├── indirect/
│   │   └── {slug}.md                — stub de archivo distribuido con relación INDIRECTA (link → destino final)
│   ├── excluded/
│   │   └── {slug}.md                — stub de archivo EXCLUIDO (sin relación ni directa ni indirecta)
│   └── _report-{proyecto}-{fecha}.md — reporte de migración: staging → clasificación → distribución
│
├── 11_Code/                         ← ★ documentación de código (vault_code_module/relation/map/query/sync)
│   ├── .code-index.json             — índice estructurado: módulos, relaciones, métodos y clases indexados (fuente de verdad)
│   └── {project-slug}/
│       ├── code-map.md              — diagrama Mermaid auto-generado de relaciones entre módulos
│       └── {file-slug}.md           — doc IEEE 1016: propósito, métodos, clases, constantes, excepciones, classDiagram
│
├── 12_Bibliography/                 ← referencias externas consultadas por el agente (web, papers, docs, APIs)
│   ├── web/
│   │   └── {slug}.md               — página web, artículo, post de blog
│   ├── papers/
│   │   └── {slug}.md               — paper académico, RFC, especificación técnica
│   ├── docs/
│   │   └── {slug}.md               — documentación oficial de herramienta o librería
│   ├── apis/
│   │   └── {slug}.md               — referencia de API externa consultada
│   └── books/
│       └── {slug}.md               — libro o capítulo específico
│
├── 13_Flows/                        ← ★ workflow, pipeline, lifecycle y dataflow (vault_flow_save)
│   ├── workflow/
│   │   └── {project}-{slug}.md     — proceso de negocio multi-actor con pasos, actores, triggers y Mermaid flowchart TD
│   ├── pipeline/
│   │   └── {project}-{slug}.md     — CI/CD o data pipeline: etapas, artefactos, triggers — Mermaid flowchart LR
│   ├── lifecycle/
│   │   └── {project}-{slug}.md     — ciclo de vida de entidad/componente: estados, transiciones — Mermaid stateDiagram-v2
│   └── dataflow/
│       └── {project}-{slug}.md     — transformación de datos: fuente → proceso → destino — Mermaid flowchart TD
│
├── 14_Requirements/                 ← ★ requerimientos del sistema (vault_requirement_save — ISO/IEC/IEEE 29148)
│   ├── .requirements-index.json     — índice: req_id, tipo, prioridad, estado, trazabilidad
│   └── {project}/
│       └── req-{n}-{slug}.md        — requerimiento: descripción, criterios de aceptación, trazabilidad a código
│
├── 15_Tests/                        ← ★ casos de prueba (vault_test_save — ISO/IEC/IEEE 29119-3)
│   ├── .tests-index.json            — índice: test_id, tipo, estado, trazabilidad a requisito y código
│   ├── unit/
│   │   └── {project}-{slug}.md      — test unitario: precondiciones, pasos, resultado esperado
│   ├── integration/
│   │   └── {project}-{slug}.md      — test de integración
│   ├── e2e/
│   │   └── {project}-{slug}.md      — test end-to-end
│   ├── performance/
│   │   └── {project}-{slug}.md      — test de rendimiento: SLA, p99, carga
│   ├── security/
│   │   └── {project}-{slug}.md      — test de seguridad: OWASP, penetración
│   └── acceptance/
│       └── {project}-{slug}.md      — test de aceptación: criterios del usuario
│
├── 16_AI_Governance/                ← ★ gobernanza de IA (vault_ai_decision — ISO/IEC 42001:2023)
│   ├── .decisions-log.json          — registro de decisiones: decision_id, tipo, impacto, aprobación humana
│   └── decisions/
│       └── {project}-{slug}.md      — decisión de IA: descripción, justificación, alternativas, riesgos
│
├── 17_Preferences/                  ← ★ contexto estable del usuario (vault_preferences — v39)
│   ├── workflow/                    — cómo quiere que se trabaje: flujo, ritmo, qué confirmar antes de actuar
│   ├── style/                       — estilo de comunicación y de código: idioma, tono, formato, convenciones
│   ├── tooling/                     — herramientas, lenguajes y librerías preferidas o vetadas
│   ├── constraints/                 — restricciones duras: qué no se debe tocar, mover, borrar o propagar
│   └── domain/                      — preferencias específicas de un proyecto o dominio concreto
│                                      (nota: strength must|should|may · revocar marca status: revoked, no borra)
│
├── 18_Bugs/                         ← ★ ciclo del defecto (vault_bug_save — v39)
│   ├── .bugs-index.json             — índice: bug_id, fase, estado, severidad
│   ├── open/                        — defectos reproducidos y sin corregir, con síntoma y pasos
│   ├── root-causes/                 — causa raíz, enlazada al bug que la manifestó
│   └── fixed/                       — corregidos y verificados, con la evidencia
│                                      (nota: la fase ES la subcarpeta · causes/caused_by son aristas tipadas)
│
├── 19_Audits/                       ← ★ bitácora del vault (vault_tags, vault_audit — v39)
│   ├── vocabulary/                  — registro append-only de términos: qué entró, cuándo, quién, a qué sucede
│   ├── runs/                        — resultados de auditorías ejecutadas (ISO 9001 §9.2)
│   └── findings/                    — hallazgos con norma incumplida y estado de resolución
│
├── 20_Quarantine/                   ← ★ retención sin borrado (vault_quarantine — v39)
│   ├── .quarantine-ledger.json      — ledger append-only: origen, razón, agente, restaurada sí/no
│   ├── unclassified/                — sin sección determinable: se retienen hasta que haya criterio
│   ├── suspicious/                  — disparó el pre-vuelo anti-poisoning (POISON-01..05), sin revisar
│   └── duplicates/                  — candidatas a duplicado pendientes de decidir la canónica (PAT-1)
│                                      (nota: la nota se MUEVE, no se copia · el origen viaja dentro de la nota)
│
├── 21_QA/                          ← ★ proceso QA (vault_qa_save, vault_test_runner — v40.35)
│   ├── test-plans/                 — planes de test ISO 29119
│   ├── metrics/                   — métricas de calidad ISO 25010
│   ├── reports/                   — reportes de ejecución de suite
│   ├── strategy/                 — estrategia QA ISO 9001
│   └── coverage-reports/          — resultados de coverage
│
└── 99_Index/
    ├── search-index.json        — índice full-text (score ponderado: título×4, palabras, preview)
    └── graph.json               — grafo de nodos y aristas de wiki-links
```

> **Nota sobre el orden numérico:** `11_Code` aparece después de `10_Migrated` respetando el orden numérico. La sección de documentación de código se numeró 11 al agregarse posteriormente al diseño original de 10 carpetas. `99_Index` usa el prefijo alto para quedar siempre al final del árbol en cualquier explorador.

**Directorio de backups físicos** (hermano del vault, fuera de su árbol para no incluirse en copias propias):

```
vault-backups/
├── .backup-registry.json                 — log centralizado de todos los backups realizados
└── vault-{YYYY-MM-DD-HHMMSS}[-label]/    ← una carpeta por snapshot del vault
    ├── .manifest.json                    — inventario: secciones, notas, archivos, KB por carpeta
    ├── 00_System/                        ┐
    ├── 01_Projects/                      │
    ├── ...                               │ copia exacta del vault en el momento del backup
    └── 99_Index/                         ┘
```

---

## Las Tools del Vault — Contrato normativo

> **Dónde está la referencia completa y vigente.** El catálogo de las tools
> registradas — el número actual, sus parámetros y sus ejemplos — vive en
> `scripts/README.md`, que `vault_doc_sync` verifica contra el catálogo Python;
> y en el recurso MCP `vault://catalog`, que el servidor publica en runtime.
> Este documento **no** repite esa referencia: lleva el **contrato normativo**
> de las herramientas de memoria — qué garantizan, qué no, y las convenciones
> que ninguna firma de función puede expresar. Una referencia copiada a mano
> aquí envejecería en la dirección cómoda (AP-47).

> **Tools vs Skills:** las **tools** son funciones atómicas registradas en el harness — cada una hace exactamente una cosa. Una **skill** es un protocolo de múltiples pasos (secuencia de tools + lógica de decisión) que el agente ejecuta para un objetivo complejo. Las skills no son tools adicionales — son instrucciones de orquestación referenciadas en los casos de uso concretos (ej: `security-auditor`, `vault-migrator`). Un agente puede implementar skills como instrucciones en su system prompt o como flujos de trabajo.

> **Convención de parámetro `project`:** en todas las tools, `project` es siempre un **slug kebab-case** del nombre del proyecto (ej: `"mi-api"`, `"vault-ans"`, `"ecommerce-backend"`). Nunca usar el nombre con espacios ni mayúsculas. El slug es el identificador canónico que determina las rutas de carpeta en el vault.

> **Cambios v34 — Detección de vault + nextActions + scaffolds:** `vault_init` (Grupo 32) es la nueva entry point que crea las 18 carpetas `vault_init --name <nombre>` crea el vault en la casa (`~/.vault-master/<nombre>`, con su repositorio git) y `--list` lista los que hay., aplica migraciones, auto-indexa cada sección, agrega un scaffold primer con contenido real en cada sección vacía (marcado `scaffold: true` para reemplazo posterior), y reporta el health score inicial. `vault_audit` ahora incluye un bloque `nextActions` prescriptivo que lista exactamente qué comandos ejecutar para mantener o recuperar 100/100 — el audit deja de ser solo diagnóstico y se vuelve una lista de tareas ejecutable. `_detect_vault_root` se hizo robusto para layouts consumer-repo donde el vault contiene el spec file como referencia, y excluye `vault-sandbox/` y `*.bak` para evitar el chicken-and-egg donde la detección creaba un side-effect que luego se confundía con el vault real.

---

### Grupo 1 — Core (escritura, lectura, búsqueda)

---

#### `vault_write(folder, title, content, tags?, meta?)`

Crea o actualiza cualquier nota del vault con frontmatter YAML correcto.

**Parámetros:**
| Parámetro | Tipo | Default | Descripción |
|---|---|---|---|
| `folder` | string | — | Ruta relativa al vault root (ej: `"01_Projects/mi-api"`, `"03_Decisions"`) |
| `title` | string | — | Título de la nota — también determina el nombre del archivo (normalizado a kebab-case) |
| `content` | string | — | Contenido completo en Markdown |
| `tags` | string[] | `[]` | Tags para búsqueda e indexación |
| `meta` | object | `{}` | Campos adicionales de frontmatter (ej: `{ status: "en_desarrollo" }`) |

**Comportamiento:**
- Si la nota existe → copia la versión anterior a `.history/` con timestamp antes de sobreescribir
- Genera automáticamente: `id` (UUID), `createdAt`, `updatedAt`
- Actualiza `99_Index/search-index.json` con la nueva nota

**Retorna:**
```json
{ "ok": true, "path": "01_Projects/mi-api/status.md", "id": "uuid", "created": true }
```

**Regla de escritura atómica (content gate):** Cuando `vault_write` crea una nota nueva (la nota no existía), valida que `content` tenga al menos 3 líneas con texto real (excluye frontmatter, líneas `TODO`, guiones vacíos y líneas en blanco). Si el contenido no pasa el gate, retorna `{ ok: false, error: "content_too_short" }` — la nota no se crea. Esta regla **no aplica** al agregar contenido a una nota existente (usar `vault_append` para eso) ni a notas del sistema (`00_System/`).

> **Regla de wiki-links:** solo agregar `[[nombre-nota]]` en el contenido cuando la nota destino ya existe en el vault. Antes de escribir un wiki-link: `vault_search(query:"nombre-nota")` → si no hay resultado → escribir el nombre en texto plano hasta que la nota exista. Escribir `[[]]` o `[[ ]]` está prohibido (ver AP-14).

**Cuándo usar:** documentación de proyecto, notas de arquitectura, ADRs, runbooks manuales, cualquier nota sin tool específica.

---

#### `vault_read(path)`

Lee una nota por ruta relativa y retorna su contenido estructurado.

**Parámetros:**
| Parámetro | Tipo | Default | Descripción |
|---|---|---|---|
| `path` | string | — | Ruta relativa al vault root (ej: `"01_Projects/mi-api/status.md"`) |

**Retorna:**
```json
{
  "meta": { "id": "...", "title": "...", "tags": [...], "status": "...", "updatedAt": "..." },
  "body": "## Contenido en Markdown...",
  "wikiLinks": ["patron-relacionado", "otro-proyecto"],
  "historyVersions": ["01_Projects__mi-api__status-2026-05-01T14-30-00.md"]
}
```

**Cuándo usar:** antes de tomar cualquier decisión técnica, al inicio de trabajo en un proyecto, al consultar un runbook antes de ejecutarlo.

---

#### `vault_append(path, content, section?, no_timestamp?)`

Agrega contenido a una nota existente sin crear versión histórica (append es no-destructivo).

**Parámetros:**
| Parámetro | Tipo | Default | Descripción |
|---|---|---|---|
| `path` | string | — | Ruta relativa al vault |
| `content` | string | — | Texto a agregar |
| `section` | string | null | Agregar dentro de una sección `## Heading` específica |
| `timestamped` | boolean | true | Si true, agrega `**YYYY-MM-DD HH:MM**` antes del contenido |

**Retorna:**
```json
{ "ok": true, "path": "04_Sessions/2026-05-06.md", "appended": true }
```

**Cuándo usar:** changelog diario, session logs, agregar entradas a decision logs o runbooks sin reescribir todo, registrar nuevos hallazgos en notas existentes.

---

#### `vault_search(query, folder?, tag?)`

Búsqueda full-text ponderada en el vault.

**Algoritmo de score:** `título×4 + coincidencias_en_palabras + coincidencias_en_preview`

**Parámetros:**
| Parámetro | Tipo | Default | Descripción |
|---|---|---|---|
| `query` | string | — | Términos a buscar (múltiples palabras separadas por espacio) |
| `folder` | string | — | Restringir búsqueda a una carpeta y **todos sus subdirectorios** recursivamente (ej: `"02_Observability"` incluye `02_Observability/errors/`, `02_Observability/waf/`, etc.) |
| `tag` | string | — | Filtrar por tag del frontmatter |

**Retorna:**
```json
[
  { "path": "03_Decisions/2026-05-01-auth.md", "title": "ADR Auth JWT", "score": 9, "preview": "Decidimos usar JWT porque..." }
]
```
Hasta 20 resultados ordenados por score descendente, con preview de 200 chars.

**Cuándo usar (OBLIGATORIO):** siempre antes de crear una nota nueva (evitar duplicados), antes de responder sobre errores conocidos, antes de tomar una decisión ya documentada.

---

#### `vault_list(folder?, status?, limit?)`

Lista notas del vault ordenadas por `updatedAt` descendente.

**Parámetros:**
| Parámetro | Tipo | Default | Descripción |
|---|---|---|---|
| `folder` | string | — | Carpeta a listar (ej: `"01_Projects"`). Sin valor: retorna estructura raíz del vault |
| `status` | string | — | Filtrar por campo `status` del frontmatter (ej: `"en_progreso"`) |
| `limit` | number | 50 | Máximo de notas a retornar |

**Retorna:**
```json
{
  "folder": "01_Projects",
  "total": 12,
  "notes": [
    { "path": "01_Projects/mi-api/status.md", "title": "Status", "tags": ["backend"], "status": "en_desarrollo", "updatedAt": "2026-05-06T14:00:00Z", "preview": "Estado actual: ..." }
  ]
}
```
Sin `folder`: retorna la estructura de carpetas raíz con descripciones de cada sección.

**Cuándo usar:** explorar qué notas existen en una sección, listar todos los proyectos, revisar patrones por estado, navegar el vault sin saber rutas exactas.

---

#### `vault_diff(path, version?)`

Compara versión actual vs versión anterior en `.history/`.

**Parámetros:**
| Parámetro | Tipo | Default | Descripción |
|---|---|---|---|
| `path` | string | — | Ruta relativa de la nota a comparar |
| `version` | string | última | Nombre del archivo en `.history/` a comparar (sin valor: usa la versión histórica más reciente) |

**Retorna:**
```json
{
  "path": "01_Projects/mi-api/architecture.md",
  "compared_against": "01_Projects__mi-api__architecture-2026-05-01T12-00-00.md",
  "added":   ["+ ## Sección nueva agregada", "+ descripción..."],
  "removed": ["- ## Sección eliminada", "- contenido anterior..."],
  "history": ["01_Projects__mi-api__architecture-2026-05-01T12-00-00.md", "..."]
}
```

**Cuándo usar:** auditoría de cambios en arquitectura, ver qué decidimos diferente, comparar estado anterior vs actual de un proyecto.

---

#### `vault_graph()`

Regenera `99_Index/graph.json` escaneando todos los wiki-links `[[nota]]` del vault.

**Retorna:**
```json
{
  "ok": true,
  "savedTo": "99_Index/graph.json",
  "stats": {
    "totalNodes": 55,
    "totalEdges": 40,
    "orphanNotes": 22,
    "brokenLinks": 16
  },
  "orphans": [
    { "path": "07_Knowledge/apis/legacy-api.md", "title": "Legacy API", "type": "07_Knowledge" }
  ],
  "brokenLinks": [
    { "from": "01_Projects/mi-api/status.md", "link": "nota-que-no-existe", "targetPath": "nota-que-no-existe" }
  ]
}
```

`orphans` y `brokenLinks` muestran hasta 10 entradas; el total completo queda en `stats`. El grafo completo (todos los nodos y aristas) se persiste en `99_Index/graph.json`.

**Cuándo usar:** después de eliminar o renombrar notas, después de una migración, al detectar AP-14 (broken links), periódicamente como mantenimiento del grafo de conocimiento.

**Tools del grupo sin entrada propia en este bloque** (el grupo lo da el registro, `vault_servicio --trace`; la descripción, el catálogo MCP; referencia de CLI en `scripts/README.md`):

- `vault_merge` — Detecta y resuelve duplicados entre vaults o dentro del mismo vault. Su entrada de contrato está escrita en el Grupo 9; el registro la asigna a este.
- `vault_move` — Reubica notas entre carpetas del vault, actualiza wiki-links, índices y grafo. También retitula (`--title`) y migra los títulos de esqueleto ya escritos (`--upgrade-skeleton-titles`), siempre por el dueño del título y con fila `curated` en el change-log.

---

### Grupo 2 — Observabilidad

---

#### `vault_log_error(type, title, description, context, severity?, project?, mitigation?)`

Registra errores, antipatrones, vulnerabilidades y reglas WAF con trazabilidad completa.

**Tipos:**
| type | Subcarpeta | Uso |
|---|---|---|
| `error` | `02_Observability/errors/` | Error de runtime, compilación o lógica |
| `antipattern` | `02_Observability/antipatterns/` | Código o arquitectura problemática detectada |
| `vulnerability` | `02_Observability/vulnerabilities/` | CVE, OWASP, injection, XSS, SSRF, etc. |
| `waf` | `02_Observability/waf/` | Regla de firewall activada, bypass detectado |
| `metric` | `02_Observability/metrics/` | SLI/KPI definido o actualizado: servicio, qué se mide, objetivo, unidad, herramienta |
| `alert` | `02_Observability/alerts/` | Regla de alerta: condición, umbral, canal, severidad, link al runbook de respuesta |
| `slo` | `02_Observability/slos/` | SLO definido: indicador (SLI), objetivo (%), ventana de tiempo, política de burn rate |

**Parámetros:**
| Parámetro | Tipo | Default | Descripción |
|---|---|---|---|
| `type` | string | — | Tipo de registro: `error` · `antipattern` · `vulnerability` · `waf` · `metric` · `alert` · `slo` |
| `title` | string | — | Título descriptivo del hallazgo |
| `description` | string | — | Qué ocurrió o qué se detectó |
| `context` | string | — | Dónde: archivo, línea, servicio, endpoint, condición de activación |
| `severity` | string | `medium` | `critical` · `high` · `medium` · `low` · `info` |
| `project` | string | — | Slug del proyecto al que pertenece el hallazgo |
| `mitigation` | string | — | Acción correctiva aplicada o recomendada |
| `owasp_category` | string | — | Categoría OWASP: `A01`–`A10` (A01:Broken Access Control, A02:Cryptographic Failures, A03:Injection, A04:Insecure Design, A05:Security Misconfiguration, A06:Vulnerable Components, A07:Auth Failures, A08:Data Integrity Failures, A09:Logging Failures, A10:SSRF) |
| `cwe_id` | string | — | CWE-ID de la vulnerabilidad (ej: `CWE-798`, `CWE-89`, `CWE-79`) |

**Retorna:**
```json
{ "ok": true, "path": "02_Observability/errors/2026-05-06-null-ref-auth.md", "type": "error", "severity": "high" }
```

**Nota importante:** separada de `vault_write` porque los errores tienen ciclo de vida acumulativo — nunca se borran, tienen campos específicos de trazabilidad (severidad, contexto, mitigación), y se registran siempre de forma append, nunca sobreescribiendo.

**Relación con `vault_security_scan`:** `vault_log_error(type:'vulnerability')` se usa para hallazgos individuales detectados manualmente o por revisión de código. `vault_security_scan` es el escáner automatizado que crea el reporte consolidado + notas individuales para hallazgos críticos/altos.

**Cuándo usar:** al detectar cualquier error, antipatrón o vulnerabilidad durante el desarrollo o revisión de código — registrar inmediatamente para que quede trazabilidad antes de la mitigación.

---

#### `vault_project_status(project, status, summary, files?)`

Actualiza `01_Projects/{slug}/status.md` y hace append a `changelog.md`.

**Parámetros:**
| Parámetro | Tipo | Default | Descripción |
|---|---|---|---|
| `project` | string | — | Slug del proyecto (ej: `"mi-api"`) |
| `status` | string | — | Estado actual: `en_desarrollo` · `en_revision` · `bloqueado` · `completado` · `archivado` · `en_produccion` |
| `summary` | string | — | Resumen de qué se hizo o qué cambió en esta sesión |
| `modified_files` | string[] | `[]` | Lista de archivos modificados en esta sesión |

**Retorna:**
```json
{ "ok": true, "statusPath": "01_Projects/mi-api/status.md", "changelogPath": "01_Projects/mi-api/changelog.md", "status": "en_desarrollo" }
```

**Cuándo usar:** al finalizar cualquier sesión de trabajo en un proyecto, cuando el estado cambia, cuando hay blockers nuevos.

---

#### `vault_env_save(project, environment, vars, description?)`

Documenta las variables de entorno de un proyecto por ambiente. Nunca almacena valores reales — solo estructura, propósito y metadatos de gestión.

**Parámetros:**
| Parámetro | Tipo | Default | Descripción |
|---|---|---|---|
| `project` | string | — | Slug kebab-case del proyecto (ej: `"mi-api"`) |
| `environment` | string | — | Nombre del ambiente: `dev` · `staging` · `production` · `test` · `ci` u otro |
| `vars` | object[] | — | Array de variables — ver esquema abajo |
| `description` | string | `""` | Contexto general del ambiente |

**Esquema de cada variable en `vars`:**
| Campo | Tipo | Default | Descripción |
|---|---|---|---|
| `name` | string | — | Nombre de la variable (ej: `DATABASE_URL`, `API_KEY`) |
| `description` | string | — | Para qué sirve — qué configura o activa |
| `required` | boolean | `false` | Si el sistema falla sin ella |
| `default` | string | `""` | Valor por defecto si no es sensible y tiene uno (omitir si sensible) |
| `sensitive` | boolean | `false` | `true` si contiene credenciales, tokens o datos privados |
| `provider` | string | `"env-file"` | Dónde se gestiona: `env-file` · `k8s-secret` · `vault` · `ci-secrets` · `manual` |

**Comportamiento:**
- Crea o actualiza `01_Projects/{slug}/envs.md`
- Upsert por ambiente: si el ambiente ya existe, reemplaza su tabla; si es nuevo, agrega una sección `## {environment}`
- Genera tabla Markdown por ambiente: `Nombre | Descripción | Requerida | Default | Sensible | Proveedor`
- Variables `sensitive:true` muestran `🔒 (secreto)` en la columna Default — nunca el valor real

**Retorna:**
```json
{ "ok": true, "path": "01_Projects/mi-api/envs.md", "environment": "production", "varCount": 4 }
```

**Ejemplo de `envs.md` generado:**
```markdown
## production

| Nombre | Descripción | Requerida | Default | Sensible | Proveedor |
|---|---|---|---|---|---|
| `PORT` | Puerto en que escucha el servidor | ✓ | `3000` | — | env-file |
| `DATABASE_URL` | Cadena de conexión a la base de datos | ✓ | 🔒 (secreto) | 🔒 | k8s-secret |
| `LOG_LEVEL` | Nivel de verbosidad de logs | — | `info` | — | env-file |
| `JWT_SECRET` | Clave para firmar tokens de sesión | ✓ | 🔒 (secreto) | 🔒 | vault |
```

**Cuándo usar:** al documentar un proyecto nuevo, al agregar una variable de entorno, al cambiar el proveedor de un secreto, al onboardear a alguien al proyecto (el `envs.md` es la referencia de configuración sin exponer credenciales).

---

### Grupo 3 — Patrones

---

#### `vault_pattern_save(project, name, type, status, description, files?, related?, notes?)`

Registra o actualiza un patrón con su estado evolutivo.

**Tipos de patrón:**
| type | Ejemplos |
|---|---|
| `design` | Singleton, Factory, Observer, Strategy, Decorator, Proxy, Command, Adapter, Facade |
| `architecture` | MVC, Hexagonal, Event-Driven, CQRS, Microservices, Monolith, BFF, Clean Architecture |
| `code` | Retry, Circuit-Breaker, Cache-Aside, Saga, Idempotency, Rate-Limit, Bulkhead |
| `integration` | REST, GraphQL, WebSocket, Pub-Sub, Webhook, gRPC, Message-Queue, Batch |

**Estados y ciclo de vida:**
```
planificado ──→ en_progreso ──→ implementado
                             ├─→ deprecado
                             └─→ refactoring
```

**Parámetros:**
| Parámetro | Tipo | Default | Descripción |
|---|---|---|---|
| `project` | string | — | Slug del proyecto |
| `name` | string | — | Nombre del patrón (ej: `"Repository"`, `"Circuit-Breaker"`) |
| `type` | string | — | Categoría: `design` · `architecture` · `code` · `integration` |
| `status` | string | — | Estado actual: `planificado` · `en_progreso` · `implementado` · `deprecado` · `refactoring` |
| `description` | string | — | Descripción del patrón en el contexto de este proyecto |
| `files` | string[] | `[]` | Archivos donde está implementado el patrón |
| `related_patterns` | string[] | `[]` | Nombres de patrones relacionados (se convierten en wiki-links) |
| `notes` | string | — | Observaciones, invariantes o decisiones no obvias |

**Comportamiento especial:**
- Si el patrón ya existía con diferente status → registra la transición en `## Evolución` con timestamp
- Crea/actualiza automáticamente `{proyecto}-patterns-index.md` con entrada del patrón
- Los `related_patterns` se convierten en wiki-links `[[patron]]`
- Los `files` quedan documentados como la implementación viva del patrón

**Retorna:**
```json
{ "ok": true, "path": "05_Patterns/architecture/mi-api-hexagonal.md", "status": "implementado", "transition": "en_progreso → implementado" }
```

**Cuándo usar (OBLIGATORIO):**
- Al escribir código que implementa un patrón → llamar inmediatamente
- Al leer código y reconocer un patrón existente → registrar con `status: "implementado"`
- Al inicio de trabajo en un proyecto → `vault_pattern_list()` primero, luego `vault_pattern_save()` para nuevos
- Cuando un patrón cambia de estado → re-llamar con el nuevo status

---

#### `vault_pattern_list(project?, type?, status?)`

Lista patrones registrados agrupados por estado.

**Parámetros:**
| Parámetro | Tipo | Default | Descripción |
|---|---|---|---|
| `project` | string | — | Filtrar por proyecto |
| `type` | string | — | Filtrar por tipo: `design` · `architecture` · `code` · `integration` |
| `status` | string | — | Filtrar por estado: `planificado` · `en_progreso` · `implementado` · `deprecado` |

**Retorna:**
```json
{
  "total": 8,
  "grouped": {
    "implementado": ["Repository", "Factory", "Circuit-Breaker"],
    "en_progreso":  ["Event-Driven"],
    "planificado":  ["CQRS", "Saga"],
    "deprecado":    ["ActiveRecord"]
  },
  "patterns": [{ "path": "...", "pattern": "Repository", "status": "implementado", "updatedAt": "..." }]
}
```

**Cuándo usar:** al iniciar trabajo en un proyecto para conocer el estado del arte arquitectónico sin leer todos los archivos.

---

### Grupo 4 — Diagramas y Cardinalidad

---

#### `vault_diagram_save(project, title, diagram_type, category, content, description?)`

Guarda un diagrama en el vault. Los diagramas Mermaid se renderizan automáticamente en la UI.

**Parámetros:**
| Parámetro | Tipo | Default | Descripción |
|---|---|---|---|
| `project` | string | — | Slug del proyecto |
| `title` | string | — | Título del diagrama (determina el nombre de archivo) |
| `diagram_type` | string | — | Formato: `mermaid` · `ascii` · `plantuml` |
| `category` | string | — | Tipo de diagrama — ver tabla de categorías |
| `content` | string | — | Código interno del diagrama **sin** backticks de bloque — la tool los agrega |
| `description` | string | — | Descripción breve de qué representa el diagrama |

**Categorías (`category`):**
| Categoría | Subcarpeta | Uso | Mermaid típico |
|---|---|---|---|
| `entity` | `06_Diagrams/entity/` | Diagramas ER, relaciones entre entidades de dominio | `erDiagram` |
| `component` | `06_Diagrams/component/` | Módulos, servicios, capas de la aplicación | `graph TD` |
| `sequence` | `06_Diagrams/sequence/` | Flujos de ejecución, llamadas entre servicios | `sequenceDiagram` |
| `dependency` | `06_Diagrams/dependency/` | Grafo de dependencias entre paquetes o módulos | `graph LR` |
| `flow` | `06_Diagrams/flow/` | Flujos generales, decisiones, procesos de negocio | `flowchart TD` |
| `state` | `06_Diagrams/state/` | Máquinas de estado, state machines de componentes | `stateDiagram-v2` |
| `lifecycle` | `06_Diagrams/lifecycle/` | Ciclos de vida de entidades o componentes con fases | `stateDiagram-v2` |

> **`state` vs `13_Flows/lifecycles/`:** usa `06_Diagrams/state/` para diagramas de presentación sin semántica estructurada. Usa `vault_flow_save --type lifecycle` (Grupo 18) cuando necesites también pasos, actores, triggers y condiciones consultables por el agente.

**Retorna:**
```json
{ "ok": true, "path": "06_Diagrams/sequence/mi-api-auth-flow.md", "diagram_type": "mermaid", "category": "sequence" }
```

**Cuándo usar:** al documentar la arquitectura de un servicio, al capturar un flujo de ejecución no obvio, al crear el mapa de dependencias entre módulos.

---

#### `vault_relation_add(project, from, to, relation_type, cardinality, label?, description?, entity_type?)`

Agrega una relación de cardinalidad o dependencia y **auto-genera el ERD Mermaid del proyecto**.

**Tipos de relación (`relation_type`):**
| relation_type | Semántica | Mermaid |
|---|---|---|
| `has_one` | 1 posee 1 (owner → owned) | `\|\|--\|\|` |
| `has_many` | 1 posee N (owner → many) | `\|\|--o{` |
| `belongs_to` | N pertenece a 1 (child → parent) | `}o--\|\|` |
| `many_to_many` | N a M | `}o--o{` |
| `implements` | clase implementa interfaz | `..>` |
| `extends` | herencia/extensión | `--\|>` |
| `depends_on` | dependencia de módulo | `-->` |
| `uses` | uso sin dependencia dura | `-->` |
| `calls` | invocación service → service | `-->` |
| `owns` | composición fuerte | `*--` |
| `aggregates` | agregación débil | `o--` |

**Tipos de entidad (`entity_type`):**
`database` · `module` · `service` · `class` · `api` · `component`

**Auto-generación del ERD:**
1. Persiste la relación en `06_Diagrams/entity/{proyecto}-relations.json` (fuente de verdad)
2. Detecta si las relaciones son DB-like → usa `erDiagram` Mermaid
3. Si son module/service/class → usa `graph TD` Mermaid con flechas
4. Sobreescribe `{proyecto}-erd.md` con el ERD completo actualizado

**Parámetros:**
| Parámetro | Tipo | Default | Descripción |
|---|---|---|---|
| `project` | string | — | Slug del proyecto |
| `from_entity` | string | — | Nombre de la entidad origen |
| `to_entity` | string | — | Nombre de la entidad destino |
| `relation_type` | string | — | Tipo de relación — ver tabla |
| `cardinality` | string | — | Cardinalidad: `1:1` · `1:N` · `N:M` |
| `label` | string | — | Etiqueta descriptiva de la arista en el ERD |
| `description` | string | — | Contexto adicional sobre la relación |
| `entity_type` | string | — | Tipo de entidad: `database` · `module` · `service` · `class` · `api` · `component` |

**Deduplicación:** no agrega la misma relación (from+to+relation_type) dos veces.

**Retorna:**
```json
{ "ok": true, "erdPath": "06_Diagrams/entity/mi-api-erd.md", "relationsTotal": 8, "deduplicated": false }
```

**Cuándo usar:** al modelar el esquema de base de datos, al mapear dependencias entre servicios, al documentar la arquitectura de módulos de código.

**Diferencia con `vault_diagram_save`:**

| Criterio | `vault_relation_add` | `vault_diagram_save` |
|---|---|---|
| Fuente de verdad | Sí — persiste en `{proyecto}-relations.json` | No — el diagrama es el archivo final |
| Auto-actualización | Sí — regenera el ERD en cada llamada | No — manual, solo al llamarla explícitamente |
| Cuándo usarla | Relaciones de datos o módulos evolutivas (se agregan incrementalmente) | Diagramas estáticos de arquitectura: secuencia, flujo, componentes, dependencias |
| ERD de dominio | **Preferir `vault_relation_add`** — el ERD queda sincronizado con el grafo de relaciones | Solo si el ERD ya fue generado y se quiere guardar una versión estática de referencia |

**Regla:** para ERDs y grafos de dependencias → `vault_relation_add`. Para diagramas de secuencia, flujo, componentes o cualquier diagrama sin fuente de datos incremental → `vault_diagram_save`.

**Tools del grupo sin entrada propia en este bloque** (el grupo lo da el registro, `vault_servicio --trace`; la descripción, el catálogo MCP; referencia de CLI en `scripts/README.md`):

- `vault_diagram_export` — Exporta diagramas con opciones de zoom, pan y filtros.
- `vault_mermaid_check` — Valida diagramas Mermaid con el compilador real (oráculo) y sana los bloques que rechaza con sanadores mecánicos verificados.

---

### Grupo 5 — Conocimiento de Dominio

---

#### `vault_knowledge_save(category, title, content, project?, tags?, related?)`

Guarda conocimiento acumulado que no encaja en decisiones (ADR) ni en errores.

**Categorías (`category`):**
| Categoría | Subcarpeta | Cuándo usar |
|---|---|---|
| `glossary` | `07_Knowledge/glossary/` | Término de dominio o negocio con definición, sinónimos, contexto de uso |
| `api` | `07_Knowledge/apis/` | Documentación de API: URL base, auth, endpoints, rate limits, errores, ejemplos de request/response |
| `concept` | `07_Knowledge/concepts/` | Cómo funciona algo técnico en **este proyecto específico** (no documentación genérica) |
| `business-rule` | `07_Knowledge/business-rules/` | Regla de negocio no obvia: cuándo aplica, excepciones, quién la definió |
| `config` | `07_Knowledge/configs/` | Configuración importante de herramienta, entorno o servicio |
| `dependency` | `07_Knowledge/dependencies/` | Paquete o librería instalada: nombre, versión, propósito exacto en el proyecto, por qué se eligió, alternativas descartadas, caveats conocidos |
| `framework` | `07_Knowledge/frameworks/` | Framework completo usado en el proyecto: rol, convenciones adoptadas, decisiones de configuración, patrones que impone |

**Cuándo usar:**
- Al aprender cómo funciona una API externa → `category: "api"` con todos los detalles
- Al descubrir una regla de negocio → `category: "business-rule"` inmediatamente
- Al configurar una herramienta con parámetros no obvios → `category: "config"`
- Al descubrir cómo funciona un mecanismo específico del proyecto → `category: "concept"`
- Al instalar un paquete o librería (`npm install`, `pip install`, etc.) → `category: "dependency"` OBLIGATORIO — documentar propósito y razón de elección
- Al incorporar un framework al proyecto → `category: "framework"` con rol, convenciones y configuración adoptada

**Estructura de una nota `dependency` (contenido mínimo requerido):**
```markdown
## {nombre-paquete} v{versión}

**Propósito:** para qué se usa exactamente en este proyecto (no la descripción genérica del paquete).

**Por qué se eligió:** razón específica sobre las alternativas (ej: "vs axios: fetch nativo suficiente; vs got: zero-deps preferido").

**Alternativas descartadas:** lista con razón de descarte.

**Uso en el proyecto:** dónde y cómo se usa (archivos, módulos).

**Configuración relevante:** parámetros no obvios aplicados.

**Caveats:** comportamientos no intuitivos, bugs conocidos, limitaciones.
```

**Parámetros:**
| Parámetro | Tipo | Default | Descripción |
|---|---|---|---|
| `category` | string | — | Categoría — ver tabla de categorías |
| `title` | string | — | Título de la nota de conocimiento |
| `content` | string | — | Contenido Markdown completo |
| `project` | string | — | Slug del proyecto al que pertenece |
| `tags` | string[] | `[]` | Tags para búsqueda |
| `related` | string[] | `[]` | Notas relacionadas (se convierten en wiki-links) |

**Retorna:**
```json
{ "ok": true, "path": "07_Knowledge/apis/mi-api/pagos-api.md", "category": "api" }
```

**Diferencia con `vault_write`:** `vault_knowledge_save` fuerza la subcarpeta correcta dentro de `07_Knowledge/` y añade metadata de categoría. `vault_write` es para cualquier nota genérica.

---

#### `vault_knowledge_get(query, category?, project?)`

Busca y recupera conocimiento acumulado. Si hay un match fuerte y único, retorna el contenido completo de la nota automáticamente.

**Parámetros:**
| Parámetro | Tipo | Default | Descripción |
|---|---|---|---|
| `query` | string | — | Términos de búsqueda |
| `category` | string | — | Filtrar por categoría: `glossary` · `api` · `concept` · `business-rule` · `config` · `dependency` · `framework` |
| `project` | string | — | Filtrar por proyecto |

**Auto-read:** si solo hay 1 resultado con score >> resto → retorna `topContent` con el cuerpo completo de la nota.

**Retorna:**
```json
{
  "results": [{ "path": "07_Knowledge/apis/pagos-api.md", "title": "Pagos API", "score": 12, "preview": "..." }],
  "topContent": "## Pagos API\n\n..."
}
```

**Cuándo usar:** antes de preguntarle al usuario algo que el agente debería saber, antes de trabajar con una API documentada, antes de aplicar una regla de negocio.

---

### Grupo 6 — Salud del Vault

---

#### `vault_audit(project?)`

Audita la salud completa del vault y retorna un reporte con score.

**Detecta:**

| Problema | Criterio | Penalización |
|---|---|---|
| **Notas huérfanas** | Sin backlinks entrantes (excepto `00_System/`) | −2 por nota |
| **Notas obsoletas** | No actualizadas en >30 días | −1 por nota |
| **Patrones atascados** | `en_progreso` por >7 días sin actualización | −3 por patrón |
| **Proyectos sin status** | `status.md` no actualizado en >14 días | −5 por proyecto |
| **Links rotos** | Wiki-links `[[X]]` que no apuntan a ninguna nota existente | −2 por link |
| **Canonical shadow** (AP-17) | Par de notas con `SequenceMatcher ratio ≥ 0.85` en títulos | −2 por par |
| **Duplicados cross-folder** (AP-18) | Contenido byte-idéntico (MD5) entre carpetas distintas | −3 por par |

**Score:** 100 − penalizaciones (mínimo 0)

> **`healthScore` satura, y se conserva así a propósito.** Las 22 penalizaciones
> tienen topes que suman **285** sobre una base de 100: con dos o tres familias
> mal, el score llega a 0 y deja de distinguir un vault regular de uno perdido.
> Medido, no supuesto — `vault-sandbox/`, el vault de referencia de este repo y
> recién reconstruido, puntúa 0. No se recalibra porque lo leen los repos
> consumidores, y cambiar por debajo lo que significa un número publicado es peor
> que el número malo: es la política de no-derogación aplicada a una métrica.
> Se anota `superseded_by: healthIndex` y lo nuevo va al lado.
>
> **`healthIndex` + `healthProfile`** son la lectura que sí discrimina. Seis
> familias —estructura, conectividad, metadatos, grafo, contenido, ciclo de
> vida— cada una normalizada contra su propio tope, y el índice es su media
> **simple**: ponderarla por tope dejaría que `metadatos` (105 puntos de tope)
> decidiera el número, que es el mismo defecto con otro nombre. Solo llega a 0
> si todas las familias tocan fondo. `saturated` por familia es justo lo que el
> número agregado destruía: dónde seguir empeorando ya no se nota.
>
> Los pesos y los topes viven en el registro `PENALIZACIONES` de `vault_audit`,
> no en esta tabla ni en el cuerpo de la función. Antes eran 22 líneas
> `score -= min(...)` escritas a mano: nadie podía sumar los topes sin leerse la
> función, y agrupar por familia exigía copiarlos a un segundo sitio (AP-05).

> **Qué audita: las notas del vault, no cada `.md` que hay en el disco.**
> Los chequeos de contenido —frontmatter, contrato, huérfanas, obsoletas, AP-24,
> sombra canónica, duplicados— se aplican a las **notas del vault**, y la clase de
> cada fichero la decide el contrato (`vault_contrato_nota.clase_de_nota`:
> `contenido`, `derivada`, `sistema`, `sin_seccion`). El material que vive fuera de
> toda sección —el proyecto de un repositorio dentro del vault, un
> `node_modules`— **no es una nota**: es material ajeno (**AP-15**), y su
> veredicto no es de metadatos. Lo que sí resuelve es el barrido crudo, porque
> ese es el criterio de Obsidian: un enlace a un fichero fuera de las secciones
> resuelve y no es un enlace roto.
>
> Medido en un vault ajeno real (15.614 ficheros), antes y después: `healthScore`
> 13 → **91**, sin frontmatter 78 → 0, AP-24 25 → 0, huérfanas 78 → 0, sombras
> canónicas 110 → 0. Lo que queda son los hallazgos reales. La carpeta que no es
> sección no desaparece del reporte: se informa en `issues.carpetasFueraDeSeccion`,
> **una fila por carpeta y sin penalización**.

**Retorna:**
```json
{
  "healthScore": 87,
  "healthIndex": 91,
  "healthProfile": { "conectividad": { "health": 27, "penalty": 51, "cap": 70, "saturated": false }, "...": {} },
  "penalties": [{ "id": "orphans", "familia": "conectividad", "norm_code": null, "count": 13, "penalty": 26, "cap": 30 }],
  "stats": { "total": 42, "byFolder": { "01_Projects": 8, "05_Patterns": 12, ... } },
  "issues": {
    "orphans":              [{ "path": "...", "title": "...", "daysOld": 15 }],
    "stale":                [...],
    "stuckPatterns":        [...],
    "staleProjects":        [...],
    "brokenLinks":          [{ "from": "...", "link": "..." }],
    "canonicalShadow":      [{ "noteA": "...", "noteB": "...", "titleA": "...", "titleB": "...", "similarity": 0.91 }],
    "crossFolderDuplicates":[{ "hash": "md5hex", "files": ["...", "..."] }],
    "carpetasFueraDeSeccion":[{ "folder": "Plataforma", "files": 18102 }]
  },
  "summary": "Score: 87/100 · 42 notas · 3 huerfanas · 1 link roto · 2 pares AP-17"
}
```

**Cuándo usar:** al final de sesiones intensas de trabajo, semanalmente como mantenimiento, cuando se siente que el vault tiene notas desactualizadas.

---

#### `vault_validate(path?, folder?, check?)`

Valida frontmatter YAML, campos requeridos, estructura de carpetas e integridad de índices. Más quirúrgico que `vault_audit`: opera nota a nota y no calcula un health score global.

**Parámetros:**
| Parámetro | Tipo | Default | Descripción |
|---|---|---|---|
| `path` | string | — | Ruta relativa a una nota específica |
| `folder` | string | — | Carpeta a validar (todas las notas dentro) |
| `check` | string | `"all"` | Qué validar: `"frontmatter"`, `"structure"`, `"indexes"`, `"all"` |

**Validaciones por tipo:**

| Check | Qué verifica |
|---|---|
| `frontmatter` | YAML parseable, campos `id` y `title` presentes, tipos correctos |
| `structure` | Que existan las carpetas numeradas del estándar (`00_System` … `10_Migrated`) |
| `indexes` | Que `99_Index/search-index.json` y `99_Index/graph.json` sean legibles |
| `all` | Las tres anteriores combinadas |

**Retorna:**
```json
{
  "valid":   ["01_Projects/mi-api/status.md", "..."],
  "invalid": [{ "path": "07_Knowledge/api.md", "error": "Missing: id" }],
  "structure": { "expected": 11, "missing": [] },
  "indexes":   { "required": 2, "invalid": [] }
}
```

**Diferencia con `vault_audit`:** `vault_audit` mide salud del vault (orphans, stale, broken links, score). `vault_validate` verifica contratos estructurales — frontmatter correcto, carpetas presentes, índices legibles — sin necesidad de leer el contenido completo de cada nota.

> **Nota de implementación:** el check `structure` verifica las 23 carpetas estándar del vault (`00_System` … `17_Preferences` más `99_Index`). Las carpetas `11_Code`, `17_Preferences` y `99_Index` son opcionales en el check de estructura (un vault sin código documentado no necesita `11_Code`; `99_Index` se crea automáticamente al hacer la primera búsqueda). Las carpetas `14_Requirements`, `15_Tests`, `16_AI_Governance` se crean con `vault_standard_upgrade --to latest` si el vault es previo a v24. El check `indexes` verifica específicamente que `99_Index/search-index.json` y `99_Index/graph.json` sean legibles cuando existan.

**Cuándo usar:** antes de una migración (pre-flight), al detectar AP-12 o AP-13, al integrar notas de fuentes externas que pueden tener frontmatter no estándar.


**`vault_gobernanza.py`** (puerta de entrada del MCP): valida contenido contra las normas de gobernanza antes de que un agente lo escriba — secret scan (AP-08), content gate, brackets y Mermaid. No escribe en el vault.
**Tools del grupo sin entrada propia en este bloque** (el grupo lo da el registro, `vault_servicio --trace`; la descripción, el catálogo MCP; referencia de CLI en `scripts/README.md`):

- `vault_fuente_unica` — AP-05: el mismo dato con valores distintos en varias notas. Era la unica norma critical sin detector desde v19, porque decidir que es el mismo dato sin embeddings es un problema abierto. Lo es en general, no para un valor tipado: una IP, una URL, un puerto o un semver escritos como clave: valor llevan su identidad al lado y se comparan por igualdad. Cubre esa parte y declara el resto.
- `vault_graph` — Genera grafo de relaciones entre notas. Su entrada de contrato está escrita en el Grupo 1; el registro la asigna a este.
- `vault_graph_inspect` — Analiza el grafo del vault: broken links, orphans, duplicates, syntax errors, hubs.
- `vault_graph_merge` — Unifica wikilinks + entity relations + code relations en graph-enriched.json con predicados semánticos.
- `vault_infografia` — Infografía HTML autónoma (sin red ni JavaScript) del estado del vault en `02_Observability/`. Solo lee lo que el vault ya publica y nombra las fuentes ausentes; `--json` devuelve los datos sin escribir.

---

### Grupo 7 — Runbooks Operacionales

---

#### `vault_runbook_save(project, title, trigger, category, steps, estimated_time?, prerequisites?)`

Guarda un procedimiento operacional paso a paso.

**Categorías (`category`):**
| Categoría | Subcarpeta | Ejemplos |
|---|---|---|
| `deploy` | `08_Runbooks/deploy/` | Deploy a producción, hot-reload, blue-green deploy |
| `debug` | `08_Runbooks/debug/` | La app no responde, memory leak, queries lentas |
| `setup` | `08_Runbooks/setup/` | Configurar el entorno de desarrollo, instalar dependencias |
| `rollback` | `08_Runbooks/rollback/` | Revertir deploy, rollback de migración de BD |
| `maintenance` | `08_Runbooks/maintenance/` | Limpiar logs, rotar backups, actualizar certificados |
| `pipeline` | `08_Runbooks/pipeline/` | Cómo lanzar, reparar o reintentar un pipeline CI/CD — qué hace cada etapa, cómo diagnosticar fallos comunes |
| `incident` | `08_Runbooks/incident/` | Respuesta a caída de producción, breach de seguridad |

**Parámetro `steps`:** array de objetos con:
- `step` (string, requerido): descripción del paso
- `command` (string, opcional): comando exacto a ejecutar — se renderiza en bloque de código
- `note` (string, opcional): advertencia o contexto importante — se renderiza como `> ⚠️`

**Ejemplo de steps:**
```json
[
  { "step": "Conectarse al servidor via SSH", "command": "ssh deploy@192.168.1.20", "note": "Asegurarse de tener la VPN activa" },
  { "step": "Hacer pull de la última versión", "command": "cd /app && git pull origin main" },
  { "step": "Reiniciar el servicio", "command": "pm2 restart app", "note": "Verificar que no haya requests en vuelo antes" }
]
```

**Parámetros:**
| Parámetro | Tipo | Default | Descripción |
|---|---|---|---|
| `project` | string | — | Slug del proyecto |
| `title` | string | — | Título descriptivo del procedimiento |
| `trigger` | string | — | Cuándo ejecutar este runbook (condición o evento) |
| `category` | string | — | Tipo de runbook — ver tabla de categorías |
| `steps` | object[] | — | Array de pasos: `{ step, command?, note? }` |
| `estimated_time` | string | — | Tiempo estimado de ejecución (ej: `"15 min"`) |
| `prerequisites` | string[] | `[]` | Requisitos previos antes de ejecutar |

**Comportamiento:** crea la nota con secciones `## Trigger`, `## Prerequisitos`, `## Pasos`, `## Historial de ejecuciones`. Los comandos se formatean en bloques de código bash.

**Retorna:**
```json
{ "ok": true, "path": "08_Runbooks/deploy/mi-api-deploy-produccion.md", "category": "deploy" }
```

**Cuándo usar:** al documentar por primera vez un procedimiento operacional recurrente, al formalizar un proceso que se ha ejecutado ad-hoc varias veces.

---

#### `vault_runbook_log(path, outcome, notes?, duration?)`

Registra la ejecución de un runbook con su resultado.

**Parámetros:**
| Parámetro | Tipo | Default | Descripción |
|---|---|---|---|
| `path` | string | — | Ruta relativa al runbook ejecutado |
| `outcome` | string | — | Resultado: `success` · `failed` · `partial` |
| `notes` | string | — | Observaciones, errores encontrados o desvíos del procedimiento |
| `duration` | string | — | Tiempo real de ejecución (ej: `"8 min"`) |

**Outcomes:** `success` ✅ · `failed` ❌ · `partial` ⚠️

**Comportamiento:**
- Hace append al `## Historial de ejecuciones` de la nota del runbook
- Incrementa el contador `executions` en el frontmatter
- Cada entrada incluye: icono de outcome, timestamp, duración, notas

**Retorna:**
```json
{ "ok": true, "path": "08_Runbooks/deploy/mi-api-deploy-produccion.md", "outcome": "success", "executions": 4 }
```

**Cuándo usar:** siempre después de ejecutar un procedimiento documentado — construye el historial operacional del equipo.

---

### Grupo 8 — Infraestructura

---

#### `vault_infra_save(name, type, description, config, connections?, location, project?, status?, tags?)`

Registra un componente de infraestructura y auto-actualiza el mapa de red Mermaid.

**Tipos de componente (`type`):**
| type | Subcarpeta | Ejemplos |
|---|---|---|
| `server` | `servers/` | Servidor físico, bare metal, servidor dedicado |
| `vm` | `servers/` | Máquina virtual (Proxmox VM, VMware, KVM) |
| `container` | `containers/` | Contenedor Docker, LXC, pod Kubernetes |
| `service` | `services/` | Aplicación Node.js, API Python, servicio desplegado |
| `database` | `databases/` | MySQL, PostgreSQL, MongoDB, SQLite |
| `queue` | `databases/` | Redis como cola, RabbitMQ, Kafka |
| `storage` | `databases/` | MinIO, NFS, S3, almacenamiento persistente |
| `proxy` | `network/` | nginx como reverse proxy, Traefik, HAProxy |
| `loadbalancer` | `network/` | nginx upstream, AWS ALB, Cloudflare LB |
| `network` | `network/` | VLAN, switch, router, VPN, DNS |
| `firewall` | `network/` | iptables, pfSense, Cloudflare WAF |
| `cdn` | `network/` | Cloudflare, Fastly, AWS CloudFront |
| `pipeline` | `pipelines/` | Pipeline CI/CD: GitHub Actions, GitLab CI, Jenkins — etapas, triggers, artefactos |
| `secret` | `secrets/` | Secreto gestionado: variable, proveedor (vault/env-file/k8s-secret), scope, rotación — **nunca el valor real** |

**Parámetro `config`:** objeto libre con los campos técnicos relevantes:
```json
{
  "ip": "192.168.1.10",
  "port": 5432,
  "ports": [80, 443],
  "os": "Debian 12",
  "version": "16.2",
  "cpu": "8 cores",
  "ram": "32 GB",
  "disk": "500 GB SSD",
  "hostname": "db-primary",
  "domain": "api.empresa.com",
  "url": "https://api.empresa.com",
  "auth_method": "certificate",
  "region": "us-east-1",
  "image": "postgres:16-alpine",
  "replicas": 3,
  "vlan": "100",
  "platform": "github-actions",
  "trigger": "push:main",
  "stages": ["lint", "test", "build", "deploy"],
  "artifact": "dist/app.tar.gz",
  "environment": "production",
  "provider": "env-file",
  "scope": "project",
  "rotation_policy": "manual-trimestral",
  "owner": "infraestructura"
}
```

> Para `type:'secret'`: usar solo campos de metadatos (`provider`, `scope`, `rotation_policy`, `owner`). **Nunca incluir el valor real del secreto en `config` ni en ningún campo.**

**Parámetro `connections`:** array de conexiones salientes:
```json
[
  { "to": "postgres-primary", "protocol": "TCP", "port": 5432, "description": "Queries de aplicación" },
  { "to": "redis-cache",      "protocol": "TCP", "port": 6379, "description": "Sesiones y caché" },
  { "to": "nginx-lb",         "protocol": "HTTP", "port": 80,  "description": "Tráfico interno" }
]
```

**Ubicaciones (`location`):**
`local` · `homelab` · `vps` · `cloud-aws` · `cloud-gcp` · `cloud-azure` · `cloud-other` · `datacenter` · `hybrid`

**Parámetros:**
| Parámetro | Tipo | Default | Descripción |
|---|---|---|---|
| `name` | string | — | Nombre del componente (ej: `"postgres-primary"`, `"nginx-lb"`) |
| `type` | string | — | Tipo de componente — ver tabla de tipos |
| `description` | string | — | Descripción funcional del componente |
| `config` | object | — | Objeto libre con campos técnicos relevantes (ver esquema) |
| `connections` | object[] | `[]` | Conexiones salientes: `{ to, protocol, port, description }` |
| `location` | string | — | Ubicación: `local` · `homelab` · `vps` · `cloud-aws` · `cloud-gcp` · `cloud-azure` · `datacenter` · `hybrid` |
| `project` | string | — | Slug del proyecto al que pertenece |
| `status` | string | `"activo"` | Estado: `activo` · `inactivo` · `mantenimiento` · `deprecado` |
| `tags` | string[] | `[]` | Tags para búsqueda y filtrado |

**Auto-generación del mapa de red:**
1. Persiste el componente en `09_Infrastructure/.infra-index.json`
2. Agrupa todos los componentes por `location` → subgrafos Mermaid
3. Asigna forma de nodo según tipo:
   - Servers/VMs: `🖥️ nombre\nIP\nOS`
   - Databases/Storage/Queues: `cylindro`
   - Proxies/LBs/CDN: `paralelogramo`
   - Firewalls/Networks: `rombo`
   - Services: `⚙️ nombre`
   - Containers: `📦 nombre`
4. Dibuja aristas con protocolo:puerto desde `connections[]`
5. Sobreescribe `09_Infrastructure/infra-map.md`

**Ejemplo de mapa auto-generado:**
```mermaid
graph LR
  subgraph homelab["🏠 Homelab"]
    proxmox_main["🖥️ proxmox-main\n192.168.1.10\nProxmox VE 8.1"]
    nginx_lb[/"nginx-lb\n:80/:443"\]
    postgres_primary[("postgres-primary\n192.168.1.30\n:5432 v16")]
    redis_cache[("redis-cache\n:6379")]
    app_backend["⚙️ app-backend\n:3000\nNode.js 22"]
  end
  subgraph cloud-cloudflare["☁️ Cloud"]
    cloudflare_cdn{"cloudflare-cdn"}
  end
  cloudflare_cdn -->|"HTTPS:443"| nginx_lb
  nginx_lb -->|"HTTP:3000"| app_backend
  app_backend -->|"TCP:5432"| postgres_primary
  app_backend -->|"TCP:6379"| redis_cache
```

**Retorna:**
```json
{ "ok": true, "path": "09_Infrastructure/services/mi-api/app-backend.md", "type": "service", "infraMapUpdated": true }
```

**Cuándo usar:** al documentar cualquier servidor, servicio o componente de red por primera vez. Al actualizar configuraciones (IP cambia, versión actualizada, nuevo puerto). Al agregar un nuevo servicio que se conecta a la infraestructura existente.

---

#### `vault_infra_map(project?, location?)`

Regenera el mapa de red Mermaid desde el índice `.infra-index.json`.

**Parámetros:**
| Parámetro | Tipo | Default | Descripción |
|---|---|---|---|
| `project` | string | — | Filtrar mapa por proyecto (solo componentes con ese project tag) |
| `location` | string | — | Filtrar por ubicación: `homelab` · `cloud-aws` · etc. |

**Retorna:**
```json
{ "ok": true, "path": "09_Infrastructure/infra-map.md", "nodesTotal": 8, "edgesTotal": 12 }
```

**Cuándo usar:** si el mapa se desfasó, para generar una vista parcial (solo homelab, solo cloud), al inicio de trabajo en infraestructura para tener el mapa actualizado.

**Tools del grupo sin entrada propia en este bloque** (el grupo lo da el registro, `vault_servicio --trace`; la descripción, el catálogo MCP; referencia de CLI en `scripts/README.md`):

- `vault_env_matrix` — Genera matriz comparativa de entornos. Su entrada de contrato está escrita en el Grupo 29; el registro la asigna a este.
- `vault_env_save` — Guarda variables de entorno y secretos para un proyecto. Su entrada de contrato está escrita en el Grupo 2; el registro la asigna a este.

---

### Grupo 9 — Migración de Documentación

---

#### `vault_migrate_docs(source_path, project, keywords?, formats?, dry_run?)`

Migra documentación existente al vault en formato Obsidian-compatible. Classifica cada archivo en tres niveles de relevancia y convierte el contenido a Markdown con frontmatter YAML válido.

**Parámetros:**
| Parámetro | Tipo | Default | Descripción |
|---|---|---|---|
| `source_path` | string | — | Directorio o archivo fuente con la documentación a migrar |
| `project` | string | — | Slug del proyecto activo. Usado para clasificar relevancia y asignar carpeta |
| `keywords` | string[] | `[]` | Palabras clave adicionales del proyecto (stack, módulos, servicios) para mejorar la clasificación |
| `formats` | string[] | `[".md",".txt",".html",".rst",".adoc"]` | Extensiones de archivo a procesar |
| `dry_run` | boolean | `false` | Si `true`, solo clasifica y devuelve el reporte sin escribir en el vault |

> **Archivos de código fuente — NUNCA se migran.** `vault_migrate_docs` procesa exclusivamente documentación (Markdown, PDF, DOCX, TXT, etc.). Los archivos `.js`, `.mjs`, `.ts`, `.py`, `.go`, etc. no se copian ni mueven — su ruta en disco es su identidad. Para documentar código usa `vault_code_module` (Grupo 12), que crea documentación en `11_Code/` sin tocar el archivo original.

**Protocolo de migración segura — 5 fases con gates de validación:**

```
FASE 0 — PRE-FLIGHT (obligatorio, nunca saltar)
  vault_backup(label:"pre-migration-{proyecto}")   ← punto de retorno garantizado
  vault_audit()                                     ← baseline del vault antes de tocar nada
  Inspección del source: contar .md, detectar vacíos (<100 chars), detectar duplicados
  Declarar canonical por tema (qué archivo gana si hay contenido duplicado)
  ─── GATE: ¿el vault baseline es ≥ 80? Si no, resolver issues antes de migrar ───

FASE 1 — REVISIÓN DEL PLAN con gate de contenido mínimo
  vault_migrate_docs(source_path, project, dry_run:true)  ← plan sin ejecutar
  Revisar plan: ¿algún archivo tiene <100 chars de contenido real?
  Archivos que no pasan el gate → excluir del source explícitamente antes de continuar
  ─── GATE: el plan clasificado no tiene archivos vacíos ni binarios no soportados ───

FASE 2 — MIGRACIÓN COMPLETA (staging → clasificación → distribución)
  vault_migrate_docs(source_path, project, dry_run:false)
  ← ejecuta en una sola llamada: staging en _staging/ → clasificación → distribución → reporte
  ← NOTA: la herramienta no se detiene entre staging y distribución — el control está en Fase 1
  ─── GATE: revisar el reporte _report-{proyecto}-{fecha}.md → ¿destinos correctos? ───

FASE 3 — VERIFICACIÓN DE LINKS
  vault_graph()  ← debe retornar 0 broken links
  Si hay broken links → vault_write para corregir referencias rotas
  ─── GATE: vault_graph() retorna brokenLinks: [] ───

FASE 4 — VERIFICACIÓN POST-MIGRACIÓN
  vault_audit() → health score debe ser ≥ baseline de Fase 0
  Si score bajó: identificar causa antes de declarar la migración exitosa
  Conservar _report-{proyecto}-{fecha}.md hasta confirmación explícita del usuario
  vault_migrate_rollback disponible hasta que el usuario confirme que está satisfecho
```

**Clasificación de relevancia:**

| Nivel | Criterio | Destino final |
|---|---|---|
| **Directo** | Menciona el nombre del proyecto, módulos, stack o keywords con frecuencia ≥ 3 | Carpeta definitiva del vault según tipo de contenido |
| **Indirecto** | Contenido técnico genérico reutilizable (≥ 4 términos técnicos) sin referencias directas | Carpeta definitiva según tipo + stub en `indirect/` |
| **Excluido** | Sin relación técnica ni de dominio con el proyecto | Stub en `10_Migrated/excluded/` — no se distribuye |

**Detección automática de carpeta destino — orden de prioridad:**

> **Importante:** reportes y decisiones tienen prioridad absoluta sobre el contenido temático. Un documento que habla de APIs pero es un reporte de auditoría NO va a `07_Knowledge/apis/` — va a `03_Decisions/` o permanece en `10_Migrated/`. La detección evalúa las señales en el orden de la tabla: la primera que coincide gana.

| Prioridad | Señal en contenido o nombre de archivo | Tipo | Carpeta destino |
|---|---|---|---|
| 1 | `decision`, `adr`, `architecture decision`, `we decided`, `options considered` | **Decisión (ADR)** | `03_Decisions/` — nunca a knowledge ni patterns |
| 2 | `report`, `reporte`, `audit report`, `scan result`, `finding`, `assessment`, `_report-` en nombre | **Reporte** | permanece en `10_Migrated/direct/` con stub — no se distribuye a secciones temáticas |
| 3 | `readme`, `overview`, `introduction` | Descripción de proyecto | `01_Projects/{proyecto}/` |
| 4 | `api`, `endpoint`, `swagger`, `openapi`, `route`, `rest`, `graphql` | Conocimiento de API | `07_Knowledge/apis/{proyecto-o-proveedor}/` |
| 5 | `framework`, `react`, `vue`, `express`, `django`, `nextjs`, `laravel` | Framework | `07_Knowledge/frameworks/{proyecto}/` |
| 6 | `package`, `dependency`, `npm`, `pip`, `library`, `libreria`, `paquete` | Dependencia | `07_Knowledge/dependencies/{proyecto}/` |
| 7 | `deploy`, `install`, `setup`, `rollback`, `how to` | Runbook operacional | `08_Runbooks/setup/` |
| 8 | `architecture`, `pattern`, `design`, `schema`, `diagram` | Patrón arquitectónico | `05_Patterns/architecture/` |
| 9 | `error`, `bug`, `exception`, `fix`, `incident` | Observabilidad | `02_Observability/errors/` |
| 10 | `config`, `env`, `variable`, `setting`, `.env`, `yaml` | Configuración | `07_Knowledge/configs/{herramienta}/` |
| 11 | `glossary`, `term`, `definition`, `glosario` | Glosario | `07_Knowledge/glossary/{dominio}/` |
| 12 | `service`, `server`, `infra`, `host`, `ip`, `port` | Infraestructura | `09_Infrastructure/services/{proyecto}/` |
| — | sin coincidencia relevante | Excluido | `10_Migrated/excluded/` |

**Diferencia clave entre reporte, decisión y conocimiento:**

| Tipo | Propósito | Destino | Nunca en... |
|---|---|---|---|
| **Reporte** | Resultado puntual de un proceso (auditoría, migración, escaneo) — snapshot en el tiempo, no referencia permanente | `10_Migrated/direct/` o su sección de observabilidad correspondiente | `07_Knowledge/`, `03_Decisions/`, `05_Patterns/` |
| **Decisión (ADR)** | Registro de por qué se eligió una opción sobre otras — contexto + alternativas + consecuencias | `03_Decisions/` exclusivamente | `07_Knowledge/`, `05_Patterns/`, `10_Migrated/` |
| **Conocimiento** | Referencia permanente y reutilizable — cómo funciona algo, qué hace una API, qué significa un término | `07_Knowledge/{categoria}/{subcarpeta}/` | `03_Decisions/`, `10_Migrated/` |

**Subcarpetas dentro de categorías:** cuando se distribuye a una categoría que soporta subcarpetas (`apis/`, `configs/`, `glossary/`, `services/`, `servers/`, etc.), la tool detecta automáticamente el subfolder adecuado (por proyecto, proveedor, herramienta o entorno) y lo crea si no existe. Esto evita que las categorías se conviertan en listas planas ilegibles conforme crecen.

---

### Convención de Nomenclatura: Sufijos Explícitos para Eliminar Ambigüedad

**Problema resuelto:** Un mismo término (ej: "redis", "postgres", "nginx") puede aplicar a múltiples grupos. Un agente que ve solo el nombre no sabe si debe documentar como:
- Componente de infraestructura desplegado (`09_Infrastructure/`)
- Configuración de herramienta (`07_Knowledge/configs/`)
- Librería/paquete importado en código (`07_Knowledge/dependencies/`)
- Concepto técnico (`07_Knowledge/concepts/`)

**Solución:** Usar sufijos explícitos en los nombres de notas para eliminar la ambigüedad. Cada nombre de nota DEBE incluir el sufijo que indica su tipo.

#### Tabla de Sufijos

| Sufijo | Significado | Ejemplo | Carpeta destino |
|--------|-------------|---------|-----------------|
| `-runtime` | Componente de infraestructura desplegado y ejecutándose | `redis-runtime` | `09_Infrastructure/databases/` (type: queue) |
| `-config` | Configuración de una herramienta/servicio | `nginx-config` | `07_Knowledge/configs/nginx.md` |
| `-client` | Librería/paquete importado en código | `redis-client` | `07_Knowledge/dependencies/redis.md` |
| `-server` | Servidor físico o VM | `proxmox-server` | `09_Infrastructure/servers/` |
| `-service` | Servicio/aplicación desplegada | `api-gateway-service` | `09_Infrastructure/services/` |
| `-db` | Base de datos desplegada | `postgres-db` | `09_Infrastructure/databases/` |
| `-concept` | Concepto técnico/teórico | `jwt-concept` | `07_Knowledge/concepts/` |
| `-api` | Documentación de API externa | `stripe-api` | `07_Knowledge/apis/` |
| `-framework` | Framework usado en el proyecto | `react-framework` | `07_Knowledge/frameworks/` |
| `-pattern` | Patrón arquitectónico | `cqrs-pattern` | `05_Patterns/architecture/` |
| `-runbook` | Procedimiento operacional | `deploy-runbook` | `08_Runbooks/` |

#### Regla de Clasificación por Contexto

| Contexto del término | Sufijo requerido | Grupo destino |
|---------------------|------------------|---------------|
| Se conecta a otros servicios, tiene IP/puerto, está desplegado | `-runtime`, `-server`, `-service`, `-db` | **09_Infrastructure/** |
| Es importado en código (`import X`, `require('X')`, `npm install X`) | `-client`, `-framework` | **07_Knowledge/dependencies/** o **07_Knowledge/frameworks/** |
| Describe cómo configurar algo (parámetros, variables de entorno) | `-config` | **07_Knowledge/configs/** |
| Explica qué es algo teóricamente (no cómo usarlo en este proyecto) | `-concept` | **07_Knowledge/concepts/** |
| Es un procedimiento paso a paso | `-runbook` | **08_Runbooks/** |
| Es un patrón de diseño/arquitectura | `-pattern` | **05_Patterns/** |

#### Ejemplos de Decisión

| Término encontrado | Pregunta | Respuesta → Nombre |
|-------------------|----------|-------------------|
| redis | ¿Es un servicio desplegado con IP/puerto? | `redis-runtime` → `09_Infrastructure/databases/` |
| redis | ¿Se importa en código (`pip install redis`)? | `redis-client` → `07_Knowledge/dependencies/` |
| redis | ¿Es la configuración del servicio redis? | `redis-config` → `07_Knowledge/configs/` |
| postgres | ¿Es un servidor de BD desplegado? | `postgres-db` → `09_Infrastructure/databases/` |
| postgres | ¿Es la librería cliente (`pip install psycopg2`)? | `postgres-client` → `07_Knowledge/dependencies/` |
| nginx | ¿Es el servidor web desplegado? | `nginx-runtime` → `09_Infrastructure/services/` |
| nginx | ¿Es la configuración del nginx? | `nginx-config` → `07_Knowledge/configs/` |
| kubernetes | ¿Es el cluster desplegado? | `k8s-runtime` → `09_Infrastructure/services/` |
| kubernetes | ¿Es la librería cliente Python? | `kubernetes-client` → `07_Knowledge/dependencies/` |
| docker | ¿Es el runtime de contenedores? | `docker-runtime` → `09_Infrastructure/containers/` |
| docker | ¿Es el archivo Dockerfile o docker-compose? | `docker-config` → `07_Knowledge/configs/` |

#### Regla de Desempate

Si un término aplica a múltiples contextos:
1. **Prioridad absoluta:** El contexto de deployment supera a todos los demás (si está desplegado, es `-runtime`)
2. **Segunda prioridad:** Si se importa en código → `-client` o `-framework`
3. **Tercera prioridad:** Si solo se configura → `-config`
4. **Última prioridad:** Solo si no aplica nada anterior → `-concept`

> **Ejemplo:** Redis puede tener both `-client` (librería Python) AND `-runtime` (servicio desplegado) como notas separadas. NO son la misma nota.

---

**Conversiones aplicadas para compatibilidad Obsidian:**

| Elemento | Antes | Después |
|---|---|---|
| Links internos | `[texto](archivo.md)` | `[[archivo]]` |
| Imágenes | `![alt](ruta/img.png)` | `![[img.png]]` |
| Frontmatter existente | Cualquier formato | YAML re-generado con `id`, `title`, `type`, `migrated_from`, `relevance`, `project`, `tags`, `staged_at`, `distributed_to` |
| Nombres de archivo | `My Doc File.md`, `README.MD` | `my-doc-file.md` (kebab-case, sin caracteres especiales) |
| HTML | Tags HTML completos | Texto plano normalizado |
| RST / ADoc | Directivas RST | Markdown equivalente |
| Binarios | `*.exe`, `*.png`, etc. | Omitidos con nota en el reporte de errores |

**Flujo recomendado (secuencia segura):**
```
vault_backup(label:"pre-migration-{proyecto}")          ← Fase 0: punto de retorno
vault_audit()                                           ← Fase 0: baseline
vault_migrate_docs(source_path, project, dry_run:true)  ← Fase 1: revisar plan
→ excluir archivos vacíos o duplicados del source antes de continuar
vault_migrate_docs(source_path, project, dry_run:false) ← Fase 2: staging+clasificación+distribución
→ revisar reporte _report-{proyecto}-{fecha}.md: ¿destinos correctos?
vault_graph()                                           ← Fase 3 gate: 0 broken links
vault_audit()                                           ← Fase 4: score ≥ baseline
→ vault_migrate_rollback disponible si la distribución no convenció
```

**Retorna:**
```json
{
  "ok": true, "dryRun": false, "project": "mi-proyecto",
  "totalScanned": 45, "totalStaged": 38,
  "distributed": { "direct": 20, "indirect": 12, "excluded": 6 },
  "subfoldersCreated": ["03_Decisions", "07_Knowledge/apis/mi-proveedor"],
  "stubsCreated": 32,
  "reportFile": "10_Migrated/_report-mi-proyecto-2026-05-06.md"
}
```

**Salida del reporte `10_Migrated/_report-{proyecto}-{fecha}.md`:**
- Resumen: total archivos en staging, directos/indirectos/excluidos/errores
- Tabla de archivos directos con link al destino final en el vault
- Tabla de archivos indirectos con link al destino final
- Tabla de archivos excluidos con razón de exclusión
- Nuevas subcarpetas creadas durante la distribución
- Lista de errores (binarios, permisos, encoding)

**Cuándo usar:**
- Al incorporar documentación legacy al conocimiento del agente
- Al integrar documentación de un proyecto externo al vault
- Para auditar qué documentación existente tiene relevancia real para el proyecto activo
- Antes de archivar un repositorio: migrar su README, docs/ y ADRs al vault

**Skill `vault-migrator`:** skill especializada que ejecuta el protocolo completo: `dry_run` previo + confirmación + migración con staging + distribución automática a subcarpetas + `vault_audit` post-migración.

**Seguridad — el backup es responsabilidad del agente, no de la tool:**
`vault_migrate_docs` no llama a `vault_backup` internamente. El backup debe hacerse explícitamente en Fase 0 antes de ejecutar la migración (ver protocolo arriba). Ante cualquier problema después de la distribución: `vault_migrate_rollback` (quirúrgico) o `vault_restore` (completo desde el snapshot pre-migración).

---

#### `vault_migrate_rollback(report_path, confirm)`

Deshace una migración ejecutada por `vault_migrate_docs` usando su reporte como mapa de reversión. Operación **quirúrgica** — solo elimina lo que la migración creó, sin tocar el resto del vault.

**Cuándo usar vs `vault_restore`:**

| Situación | Herramienta correcta |
|---|---|
| La migración distribuyó archivos en carpetas incorrectas | `vault_migrate_rollback` — elimina solo lo migrado |
| El vault quedó en estado inconsistente más allá de la migración | `vault_restore` — restaura el snapshot completo |
| Quieres re-migrar con diferentes `keywords` o `formats` | `vault_migrate_rollback` primero, luego `vault_migrate_docs` de nuevo |
| Se corrompieron notas preexistentes (no relacionadas con la migración) | `vault_restore` desde backup `pre-migration-{proyecto}` |

**Parámetros:**
| Parámetro | Tipo | Default | Descripción |
|---|---|---|---|
| `report_path` | string | — | Ruta relativa al reporte de migración: `10_Migrated/_report-{proyecto}-{fecha}.md` |
| `confirm` | boolean | `false` | `false` → retorna preview sin ejecutar; `true` → ejecuta el rollback |

**Qué revierte exactamente:**

```
Lee _report-{proyecto}-{fecha}.md → extrae tabla de archivos distribuidos

Para cada archivo distribuido (direct + indirect):
  1. Elimina la nota del vault en su destino definitivo (ej: 07_Knowledge/apis/mi-api.md)
  2. Elimina el stub correspondiente en 10_Migrated/direct/ o indirect/
  3. Actualiza 99_Index/search-index.json (remueve las entradas)

Para archivos excluidos:
  4. Elimina los stubs en 10_Migrated/excluded/

Limpieza final:
  5. Vacía 10_Migrated/_staging/ si quedaron archivos
  6. Elimina el propio _report-{proyecto}-{fecha}.md
  7. Reconstruye el índice de búsqueda completo
```

> **Los archivos originales en el source_path NO se tocan** — `vault_migrate_docs` nunca mueve ni elimina los originals. El rollback solo limpia lo que se copió al vault.

**Secuencia recomendada antes de ejecutar:**

```
1. vault_migrate_rollback(report_path, confirm:false)
   → muestra lista de lo que se eliminaría, sin ejecutar

2. Revisar la lista — confirmar que son solo los archivos de esa migración

3. vault_migrate_rollback(report_path, confirm:true)
   → ejecuta el rollback

4. vault_audit()
   → verificar que el vault quedó limpio
```

**Retorna con `confirm:false` (preview):**
```json
{
  "ok": true, "preview": true,
  "reportPath": "10_Migrated/_report-mi-proyecto-2026-05-06.md",
  "toDelete": ["07_Knowledge/apis/x.md", "05_Patterns/y.md"],
  "notFound": [],
  "totalInReport": 40, "existingFiles": 40,
  "message": "Preview: 40 files would be deleted. Run with confirm=true to execute."
}
```

**Retorna con `confirm:true` (ejecución):**
```json
{
  "ok": true, "preview": false,
  "deleted": ["07_Knowledge/apis/x.md", "..."],
  "deletedCount": 40,
  "notFound": [],
  "errors": [],
  "indexEntriesRemoved": 40,
  "reportDeleted": true,
  "message": "Rollback complete: 40 files removed, 40 index entries removed."
}
```

**Caso de uso típico:**
```
# La migración distribuyó 40 archivos pero varios quedaron en carpetas incorrectas
vault_migrate_rollback("10_Migrated/_report-mi-proyecto-2026-05-06.md", confirm:false)
→ preview: toDelete: ["07_Knowledge/apis/x.md", "05_Patterns/y.md", ...40 archivos]

# Confirmar que es solo lo de esa migración, luego:
vault_migrate_rollback("10_Migrated/_report-mi-proyecto-2026-05-06.md", confirm:true)
→ { ok:true, deletedCount:40, indexEntriesRemoved:40, reportDeleted:true }

# Re-migrar con mejores keywords
vault_migrate_docs(source_path, project, keywords:["nuevo","contexto"], dry_run:true)
```

---

#### `vault_merge(source, conflict?, action?, pare?, keep?, force?)`

Fusiona un vault externo en el vault activo, o detecta/fusiona notas duplicadas dentro del propio vault.

**Parámetros:**
| Parámetro | Tipo | Default | Descripción |
|---|---|---|---|
| `source` | string | — | Ruta al vault externo a fusionar. **Requerido solo para `action:"merge"`** — ignorado en `"detect"`, `"dedup"` y `"dedup-pare"` |
| `conflict` | string | `"skip"` | Política de conflicto al fusionar vault externo: `"skip"` (conserva el local), `"overwrite"` (usa el externo), `"rename"` (renombra el externo con timestamp) |
| `action` | string | `"merge"` | `"merge"` fusiona vault externo; `"detect"` detecta duplicados internos; `"dedup"` fusiona duplicados internos conservando el más reciente; `"dedup-pare"` fusiona **exactamente dos notas nombradas** |
| `pare` | [string, string] | — | Con `action:"dedup-pare"`: las dos notas a fusionar (rutas relativas al vault) |
| `keep` | `"A"` \| `"B"` | `"A"` | Con `action:"dedup-pare"`: cuál de las dos conserva la identidad |
| `force` | bool | `false` | Con `action:"dedup-pare"`: conserva la sección del ganador y adjunta la del perdedor en `## Aportes de <nota>` |

**Comportamiento al fusionar vault externo (`action:"merge"`):**
- Agrega `mergedFrom` y `mergedAt` al frontmatter de cada nota importada
- Respeta la estructura de carpetas del vault destino
- Excluye `.history/` y archivos que empiezan con `_` del source
- Retorna: `{ merged, skipped, conflicts }`

**Comportamiento de detección de duplicados (`action:"detect"`):**
- Compara nombres de nota normalizados (sin guiones, sin mayúsculas)
- Detecta notas con el mismo stem en distintas carpetas
- Retorna: `{ duplicates: { "nombre-normalizado": ["ruta-a", "ruta-b"] } }`

**Comportamiento de deduplicación (`action:"dedup"`):**
- Determina la nota canonical por recencia: usa `updatedAt` del frontmatter; si no existe o es inválido, fallback a `mtime` del archivo en disco
- Concatena el cuerpo de las demás debajo de la canonical, separado por `---` (sin su frontmatter)
- Elimina las notas no-canonical
- Retorna: `{ merged: N }` — **irreversible**, hacer `vault_backup` antes

##### Fusión por par

La acción `dedup-pare` fusiona **exactamente dos notas nombradas**, y es lo
que usa cuando el agente sabe cuáles son y cuál conserva la identidad.

- A diferencia de `dedup` —que agrupa por stem y elige la más reciente—, aquí el agente nombra las dos notas y cuál conserva la identidad
- La fusión es por secciones `##`: las que el ganador no tiene se añaden; los `tags` y las `relations:` se unen siempre
- Si una sección existe en ambas con contenido distinto, **aborta con el informe** (`error_code: "CONFLICT"` y `conflict_detail`) y no escribe nada; con `force` conserva la del ganador y adjunta la del perdedor en `## Aportes de <nota>`
- El perdedor se borra con `vault_delete --rewrite-links --to <ganador>`: los enlaces entrantes se reapuntan al ganador y no queda ninguno roto
- El H1 es el título de cada nota: no se compara ni se fusiona. El preámbulo es el lead; si el ganador no tiene, se adopta el del perdedor, y si ambos tienen leads distintos, es un conflicto de identidad
- Retorna: `{ ok, keep, remove, sections_added, conflicts, tags_added, relations_added }`

**Retorna:**
```json
{
  "ok": true,
  "action": "merge",
  "merged": 23,
  "skipped": 4,
  "conflicts": 2
}
```

**Cuándo usar:**
- Al consolidar dos repos que aplicaban el estándar por separado
- Al absorber un vault de proyecto terminado en el vault principal
- Antes de una migración masiva: `action:"detect"` para ver duplicados que `vault_migrate_docs` encontraría en staging

> **Guardia de seguridad:** `action:"dedup"` es destructivo — elimina notas no-canonical. Siempre `vault_backup()` antes de ejecutar.

---

### Grupo 10 — Línea de Tiempo y Contexto Histórico

---

#### `vault_timeline(query?, project?, from?, to?, sources?, limit?)`

Reconstruye la trayectoria cronológica de un tema cruzando todas las secciones del vault en una sola llamada. Devuelve un array de eventos ordenados por fecha.

**Parámetros:**
| Parámetro | Tipo | Default | Descripción |
|---|---|---|---|
| `query` | string | `""` | Tema a trazar (ej: `"database"`, `"autenticación"`). Vacío = toda la actividad |
| `project` | string | — | Filtrar por proyecto |
| `from` | string | — | Fecha inicio `YYYY-MM-DD` |
| `to` | string | hoy | Fecha fin `YYYY-MM-DD` |
| `sources` | string[] | todas | Secciones a incluir: `sessions`, `changelog`, `decisions`, `errors`, `patterns`, `infra`, `knowledge`, `dependencies`, `runbooks` |
| `limit` | number | 40 | Máximo de eventos |

**Cómo procesa cada fuente:**

| Source | Estrategia |
|---|---|
| `sessions` | Lee `04_Sessions/YYYY-MM-DD.md`, parsea línea a línea el log `**ts** [tipo] texto`, filtra por query |
| `changelog` | Parsea bloques `### vX — YYYY-MM-DD`, filtra por contenido de cambios |
| `decisions / errors / patterns / infra / knowledge / runbooks` | Usa el search index, filtra por query y rango de fechas |
| `dependencies` | Busca en `07_Knowledge/dependencies/` y `07_Knowledge/frameworks/` |

**Cada evento retornado:**
```json
{
  "date":    "2026-04-12",
  "source":  "changelog",
  "type":    "version",
  "title":   "v1.2 — Implementación del schema de BD",
  "excerpt": "added: db_query tool, migrations | changed: schema users",
  "git_hash": "a3f82b1",
  "path":    "01_Projects/mi-api/changelog.md"
}
```

**Retorna:**
```json
{
  "ok": true, "query": "database", "project": "mi-api",
  "total": 18, "shown": 18,
  "bySource": { "sessions": 4, "changelog": 3, "decisions": 2, "errors": 5, "patterns": 2, "dependencies": 2 },
  "events": [...],
  "hint": "Usa vault_read(path) en cualquier evento para ver el contenido completo."
}
```

**Cuándo usar (OBLIGATORIO):**
- Usuario pregunta `"¿cómo se implementó X?"` → `vault_timeline(query:"X")` antes de responder
- `"¿qué pasó con Y durante el desarrollo?"` → `vault_timeline(query:"Y", project:"...")`
- `"muéstrame la historia de Z"` → `vault_timeline(query:"Z")`
- Antes de tomar una decisión técnica sobre un tema ya trabajado → revisar su timeline primero

**Diferencia con `vault_search`:** `vault_search` encuentra notas relevantes sin orden temporal. `vault_timeline` construye una narrativa cronológica cruzando múltiples secciones — es la respuesta a "¿qué pasó y en qué orden?" no solo "¿dónde está esto documentado?"

---

### Grupo 11 — Vista consolidada del proyecto

---

#### `vault_project_overview(project, description?, runtime?, extra_sections?)`

Crea o actualiza `01_Projects/{slug}/overview.md` — el documento de referencia rápida de un proyecto. Consolida automáticamente en una sola nota todo el conocimiento disperso en el vault que pertenece a ese proyecto: stack técnico, dependencias, frameworks, decisiones ADR, patrones activos e infraestructura relacionada.

**Parámetros:**
| Parámetro | Tipo | Default | Descripción |
|---|---|---|---|
| `project` | string | — | Nombre o slug del proyecto |
| `description` | string | `""` | Descripción breve (1-2 líneas). Solo se usa en la creación inicial; en actualizaciones se preserva la descripción existente |
| `runtime` | string | `""` | Runtime/entorno principal (ej: `"Node.js 20"`, `"Python 3.11"`). Si se omite, se intenta preservar el valor ya escrito en el overview |
| `extra_sections` | object | `{}` | Secciones adicionales a agregar/sobreescribir. Clave = título de sección (sin `##`), valor = contenido Markdown |

**Qué recolecta automáticamente del vault:**

| Sección | Fuente en el vault | Condición de inclusión |
|---|---|---|
| **Stack técnico** | `07_Knowledge/framework/*` | Tag del proyecto presente en frontmatter |
| **Dependencias** | `07_Knowledge/dependency/*` | Tag del proyecto presente en frontmatter |
| **Decisiones ADR** | `03_Decisions/*` | Tag del proyecto presente en frontmatter |
| **Patrones activos** | `05_Patterns/*` | Tag del proyecto + status ≠ `deprecado` |
| **Infraestructura** | `09_Infrastructure/*` | Tag del proyecto presente en frontmatter |

**Formato del overview generado:**

```markdown
---
id: "uuid"
title: "Overview: mi-proyecto"
project: "mi-proyecto"
type: "project-overview"
updatedAt: "2026-05-06T..."
---

## Descripción
API REST de gestión de usuarios con autenticación JWT.

_Actualizado: 2026-05-06 · deps: 4 · frameworks: 1 · ADRs: 2 · patrones: 3_

## Stack técnico
- **Runtime:** Node.js 20

## Frameworks
- [[express|Express v4]]

## Dependencias (4)
- [[jsonwebtoken|jsonwebtoken]]
- [[prisma|Prisma]]

## Decisiones técnicas (ADR) (2)
- [[2026-05-01-elegir-prisma-vs-typeorm|Elegir Prisma vs TypeORM]]

## Patrones activos (3)
- [[mi-proyecto-hexagonal|Hexagonal]] · `implementado`

## Infraestructura (1)
- [[postgres-primary|postgres-primary]]
```

**Comportamiento en actualizaciones:** La sección `## Descripción` y `## Stack técnico → Runtime` se preservan del overview anterior si no se pasan nuevos valores. Las secciones de deps, frameworks, ADRs, patrones e infra se reconstruyen completamente desde el índice en cada llamada — siempre reflejan el estado actual del vault.

**Cuándo usar:**
- Al iniciar un proyecto nuevo → crear el overview con `description` y `runtime`
- Después de registrar una dependencia o framework → actualizar el overview para que aparezca
- Cuando el usuario pregunta "¿qué stack usa este proyecto?" o "¿qué dependencias tiene X?"
- Al finalizar una sesión de trabajo intenso en un proyecto → actualizar para que la próxima sesión arranque con contexto completo

**Retorna:**
```json
{ "ok": true, "path": "01_Projects/mi-api/overview.md", "sections": ["Stack técnico", "Dependencias", "Decisiones técnicas", "Patrones activos", "Infraestructura"] }
```

**Diferencia con `vault_project_status`:** `vault_project_status` registra el estado operacional del proyecto (en_desarrollo, bloqueado, completado) con un resumen de qué se hizo. `vault_project_overview` consolida el conocimiento técnico estructural del proyecto — no qué se hizo hoy, sino qué es este proyecto y cómo está construido.

**Tools del grupo sin entrada propia en este bloque** (el grupo lo da el registro, `vault_servicio --trace`; la descripción, el catálogo MCP; referencia de CLI en `scripts/README.md`):

- `vault_project` — Registro de proyectos (AP-63): lista, resuelve nombre->slug, audita fantasmas, da de alta con alias y enlaza la ruta local en 00_System/.local/.

---

### Grupo 12 — Documentación de Código ★ Corazón del proyecto

> **Principio fundamental:** el código fuente nunca se mueve. Las tools de este grupo crean documentación *sobre* los archivos de código en `11_Code/`, usando la ruta en disco como identificador canónico. La estructura del proyecto queda intacta.

> **Norma aplicada:** la documentación de cada módulo sigue los viewpoints de **IEEE 1016:2009** (Software Design Descriptions): contexto, interfaz, datos, operaciones y dependencias. El tipo de componente sigue **ISO/IEC 12207:2017**: `module`, `component`, `service`, `library`, `script`.

---

#### `vault_code_module(project, file_path, description, language?, iso_type?, methods?, classes?, constants?, exceptions?, exports?, imports?, responsibilities?, notes?, tags?, tag_source?)`

Crea o actualiza la nota de documentación IEEE 1016 de un archivo de código en `11_Code/{project}/{file-slug}.md`. Cuando se proveen `--classes`, genera automáticamente un bloque `classDiagram` Mermaid en la nota. Los campos `methods[]` y `classes[]` se indexan en `.code-index.json` para permitir búsqueda por nombre de método o clase con `vault_code_query`.

**Parámetros:**
| Parámetro | Tipo | Default | Descripción |
|---|---|---|---|
| `project` | string | — | Nombre o slug del proyecto |
| `file_path` | string | — | **Ruta real del archivo en disco** — identificador canónico. El archivo NO se mueve ni copia |
| `description` | string | — | Propósito en 1-3 líneas: ¿qué problema resuelve? ¿por qué existe este archivo? |
| `language` | string | — | Lenguaje del archivo (`"python"`, `"javascript"`, `"typescript"`, etc.) |
| `iso_type` | string | — | Tipo ISO/IEC 12207: `module` · `component` · `service` · `library` · `script` |
| `methods` | object[] | `[]` | IEEE 1016 Operations viewpoint — ver estructura abajo |
| `classes` | object[] | `[]` | IEEE 1016 Data viewpoint — ver estructura abajo. Auto-genera `classDiagram` |
| `constants` | object[] | `[]` | Constantes del módulo con nombre, valor, tipo y descripción |
| `exceptions` | object[] | `[]` | Excepciones lanzadas con nombre y condición de lanzamiento |
| `exports` | string[] | `[]` | Símbolos exportados. Formato: `["nombreFn(params) — descripción"]` |
| `imports_from` | string[] | `[]` | Módulos de los que importa. Ej: `["node:fs", "../utils.mjs"]` |
| `responsibilities` | string[] | `[]` | Responsabilidades principales del módulo |
| `notes` | string | — | Invariantes, limitaciones, decisiones de diseño no obvias |
| `tags` | string[] | `[]` | Tags adicionales para búsqueda |
| `tag_source` | bool | `false` | Si `true`, inyecta `@vault:` en el archivo fuente después de crear la nota — trazabilidad bidireccional en un paso |

**Estructura de `methods[]` (IEEE 1016 Operations viewpoint):**
```json
[{
  "name": "login",
  "signature": "(str, str) -> AuthToken",
  "description": "Authenticates user and returns token",
  "params": [
    {"name": "user", "type": "str", "desc": "Username or email"},
    {"name": "password", "type": "str", "desc": "Plain text password"}
  ],
  "returns": {"type": "AuthToken", "desc": "JWT token with expiry"},
  "raises": ["AuthError", "RateLimitError"]
}]
```

**Estructura de `classes[]` (IEEE 1016 Data viewpoint):**
```json
[{
  "name": "UserService",
  "description": "Handles all user-related business logic",
  "extends": "BaseService",
  "implements": ["IUserService"],
  "properties": [
    {"name": "db", "type": "Database", "desc": "Database connection"}
  ],
  "methods": ["login", "logout", "register"]
}]
```

**Estructura de `constants[]`:**
```json
[{"name": "MAX_RETRY", "value": "3", "type": "int", "description": "Max retry attempts on transient errors"}]
```

**Estructura de `exceptions[]`:**
```json
[{"name": "AuthError", "raised_when": "Invalid credentials or expired session"}]
```

**Formato de la nota generada (`11_Code/{project}/{file-slug}.md`):**

```markdown
---
id: uuid
title: auth.py
project: mi-api
file_path: src/auth.py
type: code-module
language: python
iso_type: service
createdAt: 2026-05-08T...
updatedAt: 2026-05-08T...
tags: ["mi-api", "code", "auth", "service"]
---

**Ruta:** `src/auth.py`  |  **Lenguaje:** `python`  |  **Tipo ISO:** `service`

## Proposito
Servicio de autenticación: login, logout y validación de tokens JWT.

## Metodos
| Metodo | Firma | Descripcion |
|---|---|---|
| `login` | `(str, str) -> AuthToken` | Autentica usuario y retorna token |

**`login`**
Parametros:
- `user` (str) — Username o email
- `password` (str) — Contraseña en texto plano
- **Retorna** `AuthToken` — JWT con expiración

## Clases
### `UserService` (extends `BaseService`) (implements `IUserService`)
Maneja toda la lógica de negocio de usuarios.

**Metodos:**
- `login()` — Autentica usuario

## Diagrama de Clases

```mermaid
classDiagram
    class BaseService{
        +Database db
    }
    class IUserService{
        <<interface>>
    }
    BaseService <|-- UserService
    IUserService <|.. UserService
    class UserService{
        +Database db
        +login()
    }
```

## Constantes
| Nombre | Valor | Tipo | Descripcion |
|---|---|---|---|
| `MAX_RETRY` | `3` | `int` | Max retry attempts |

## Excepciones
| Excepcion | Cuando se lanza |
|---|---|
| `AuthError` | Credenciales inválidas |
```

**Comportamiento en actualizaciones:** upsert por `file_path` — sobreescribe nota y actualiza índice. Los campos `methods[]` y `classes[]` se indexan para `vault_code_query`.

**Retorna:**
```json
{ "ok": true, "path": "11_Code/mi-api/auth.md", "project": "mi-api", "file_path": "src/auth.py", "action": "created", "has_class_diagram": true, "mapRegenerated": false, "source_tagged": true, "tag_action": "inserted" }
```

**Protocolo de documentación de código (IEEE 1016):**
> Si el archivo tiene más de 2 funciones/métodos o 1 clase, usar `--methods` y `--classes` respectivamente. La documentación debe ser comprensible sin leer el código fuente (**ISO/IEC/IEEE 26512**).

**Cuándo usar:**
- Al crear o refactorizar cualquier módulo significativo
- Cuando el usuario pregunta "¿qué hace `X` archivo?", "¿qué métodos tiene?", "¿qué clases define?"
- Al inicio de un proyecto para mapear la arquitectura de código existente con `--scan-path`
- Después de `vault_code_relation` para completar la documentación de los nodos del mapa
- Con `--tag-source` al documentar por primera vez: crea nota + inyecta `@vault:` en el archivo fuente en un solo paso. Usar `vault_code_sync --fix` para backfill en proyectos existentes

---

#### `vault_code_relation(project, from_file, to_file, relation_type, cardinality?, label?)`

Registra una relación de cardinalidad entre dos archivos de código y **auto-regenera `code-map.md`**. La relación persiste en `11_Code/.code-index.json` — el mapa siempre refleja el estado actual del grafo.

**Parámetros:**
| Parámetro | Tipo | Default | Descripción |
|---|---|---|---|
| `project` | string | — | Slug kebab-case del proyecto |
| `from_file` | string | — | Ruta del archivo **origen** (quién depende / quién llama) |
| `to_file` | string | — | Ruta del archivo **destino** (de quién se depende / a quién se llama) |
| `relation_type` | string | — | Tipo de relación — ver tabla |
| `cardinality` | string | — | `1:1` · `1:N` · `N:1` · `N:M` (opcional) |
| `label` | string | `""` | Etiqueta adicional libre (ej: `"solo en tests"`, `"async"`) |

**Tipos de relación:**
| `relation_type` | Semántica | Flecha en Mermaid |
|---|---|---|
| `imports` | A importa B directamente | `-->` |
| `extends` | A hereda de clase B | `-->` |
| `implements` | A implementa interfaz/contrato B | `-.->` |
| `calls` | A invoca funciones de B | `-->` |
| `uses` | A usa B sin dependencia dura | `-->` |
| `re-exports` | A re-exporta símbolos de B | `==>` |
| `depends_on` | Dependencia general | `-->` |

**Cardinalidad:**
| Valor | Cuándo usarla |
|---|---|
| `1:1` | Un módulo importa a otro directamente (relación única) |
| `1:N` | Un módulo llama a muchas funciones de otro (orquestador → helper) |
| `N:1` | Muchos módulos dependen de uno central (hub) |
| `N:M` | Muchos módulos se llaman mutuamente (ej: middleware bidireccional) |

**Deduplicación:** no registra la misma relación `(from, to, type)` dos veces. Si ya existe, igualmente regenera el mapa.

**Retorna:** `{ ok, from, to, relation_type, cardinality, already_existed, mapPath, nodes, edges }`

**Cuándo usar:** al documentar que un módulo importa, llama o extiende a otro; al mapear las dependencias de un proyecto nuevo; después de refactorizar para actualizar las relaciones que cambiaron. Llamar antes de `vault_code_map` si se quiere el mapa actualizado después de agregar varias relaciones en bloque.

---

#### `vault_code_map(project)`

Genera o regenera el mapa visual Mermaid del proyecto en `11_Code/{project}/code-map.md`. Consolida todos los módulos y relaciones del `.code-index.json`. Los nodos muestran solo el nombre del archivo; las aristas llevan el `relation_type` + `cardinality` si existe.

**Parámetros:**
| Parámetro | Tipo | Default | Descripción |
|---|---|---|---|
| `project` | string | — | Slug del proyecto cuyo code-map se regenera |

**Retorna:**
```json
{ "ok": true, "path": "11_Code/mi-api/code-map.md", "modules": 6, "relations": 8 }
```

**Cuándo usar:**
- Para obtener una vista visual completa de la arquitectura de código
- Después de agregar múltiples relaciones en bloque
- Cuando el mapa pudo quedar desincronizado (restauración, edición manual del índice)

**Ejemplo de `code-map.md` generado:**

```mermaid
graph TD
  N0["server.mjs"]
  N1["store.mjs"]
  N2["browser.mjs"]
  N3["cdp-client.mjs"]
  N4["loader.mjs"]
  N0 -->|"imports 1:1"| N1
  N0 -->|"imports 1:1"| N2
  N0 -->|"imports 1:1"| N4
  N2 -->|"imports 1:1"| N3
  N3 -.->|"implements"| N5["WebSocket RFC 6455"]
```

**`.code-index.json` — estructura interna (v23 con métodos y clases indexados):**

```json
{
  "modules": [
    {
      "docId": "uuid",
      "project": "{proyecto}",
      "filePath": "src/auth.py",
      "title": "auth.py",
      "relPath": "11_Code/{proyecto}/auth.md",
      "exports": ["login", "logout"],
      "language": "python",
      "iso_type": "service",
      "methods": ["login", "logout", "refresh"],
      "classes": ["UserService"],
      "updatedAt": "2026-05-08T..."
    }
  ],
  "relations": [
    {
      "from": "src/server.py",
      "to": "src/auth.py",
      "type": "imports",
      "cardinality": "1:1",
      "label": "",
      "project": "{proyecto}",
      "addedAt": "2026-05-08T..."
    }
  ]
}
```

---

#### `vault_code_query(project, file?, method?, class?, list?, deps?)`

Consulta recursiva del índice de código. Permite al agente obtener documentación completa de un archivo, buscar un método por nombre o listar todos los módulos del proyecto sin leer archivos `.md` manualmente.

**Modos:**

| Flag | Descripción |
|---|---|
| `--file PATH` | Documentación completa de un archivo (búsqueda por substring en `filePath`) |
| `--method NOMBRE` | Busca qué módulos tienen ese método indexado |
| `--class NOMBRE` | Busca qué módulos definen esa clase |
| `--list` | Lista todos los módulos del proyecto con sus métodos y clases indexados |
| `--deps` | Agrega relaciones entrantes/salientes (usar junto con `--file`) |

**Retorna para `--file`:**
```json
{
  "ok": true,
  "file_path": "src/auth.py",
  "title": "auth.py",
  "language": "python",
  "iso_type": "service",
  "description": "Servicio de autenticación...",
  "methods_index": ["login", "logout"],
  "classes_index": ["UserService"],
  "methods_doc": "## Metodos\n| Metodo | ...",
  "classes_doc": "## Clases\n### UserService...",
  "relations": { "outgoing": [...], "incoming": [...] }
}
```

**Retorna para `--method login`:**
```json
{
  "ok": true,
  "query": "login",
  "count": 2,
  "matches": [
    {"file_path": "src/auth.py", "title": "auth.py", "matched_methods": ["login"]}
  ]
}
```

**Cuándo usar:**
- Cuando el usuario pregunta "¿qué hace `auth.py`?" → `vault_code_query --file auth.py`
- "¿Dónde está definido el método `login`?" → `vault_code_query --method login`
- "¿Qué módulos tiene este proyecto?" → `vault_code_query --list`
- Antes de documentar relaciones: verificar qué ya está documentado

---

#### `vault_code_sync(project?, scan_dir?, fix?, dry_run?)`

Audita la trazabilidad bidireccional entre notas del vault (`11_Code/{project}/`) y archivos de código fuente. En **Pass 1** recorre cada nota con `source_file` en frontmatter y clasifica el estado de la relación código↔vault. En **Pass 2** escanea archivos fuente en busca de `@vault:` que apunten a notas inexistentes (refs huérfanas). Con `--fix` inyecta el tag `@vault:` en los archivos pendientes.

**Estados posibles por nota:**

| Estado | Condición |
|---|---|
| `complete` | Archivo fuente existe y tiene `@vault:` apuntando a la nota correcta |
| `missing_tag` | Archivo fuente existe pero no tiene `@vault:` — candidato a `--fix` |
| `missing_file` | La nota declara `source_file:` pero el archivo no existe en disco |
| `no_source_ref` | Nota en `11_Code/` sin frontmatter `source_file` — no auditada |
| `orphan_vault_ref` | Archivo fuente tiene `@vault:` a nota que no existe en el vault |

**Hallazgos de AP-67 (v41.15).** Los cinco estados de arriba miran **una
dirección**: la nota que declara el fichero. Los dos de abajo miran la otra, y
son los que faltaban:

| Hallazgo | Condición | ¿Rompe el veredicto? |
|---|---|---|
| `proyecto_sin_conocimiento` | El proyecto está enlazado al vault (`vault_project --link`) y no tiene **ninguna** nota de su código | **Sí**: `status` pasa a `gaps_found` |
| `fuente_sin_nota` | Ficheros del repositorio que ninguna nota apunta (recuento y muestra de 25) | No: es un número que informa de cuánto se documentó, no una deuda |

`fuente_sin_nota` no es una lista de deudas: en un repositorio real hay miles
de ficheros y la mayoría no merecen nota. Lo que tiene que estar en la
memoria es **lo que el agente operó**, y eso se decide con criterio, no con
un automático. Lo que sí es automático es la otra mitad del enlace:
`vault_code_sync --fix` inyecta el `@vault:` que falta en el fichero.

**Parámetros:**
| Parámetro | Tipo | Default | Descripción |
|---|---|---|---|
| `project` | string | — | Slug del proyecto (omitir = todos los proyectos en `11_Code/`) |
| `scan_dir` | string | — | Directorio de código fuente para detectar refs huérfanas (Pass 2) |
| `fix` | bool | `false` | Inyectar `@vault:` en archivos `missing_tag` automáticamente |
| `dry_run` | bool | `false` | Mostrar qué se haría sin modificar archivos |

**Retorna:**
```json
{
  "ok": true,
  "status": "clean",
  "project": "mi-api",
  "dry_run": false,
  "summary": {
    "total_notes_checked": 8,
    "complete": 6,
    "missing_tag": 2,
    "missing_file": 0,
    "no_source_ref": 0,
    "orphan_vault_refs": 0,
    "fix_applied": 2,
    "proyecto_sin_conocimiento": 0,
    "fuente_sin_nota": 17
  },
  "complete": [{ "note": "11_Code/mi-api/auth.md", "source_file": "src/auth.ts" }],
  "missing_tag": [{ "note": "11_Code/mi-api/routes.md", "source_file": "src/routes.ts", "fix_applied": true }],
  "missing_file": [],
  "no_source_ref": [],
  "orphan_vault_refs": [],
  "proyecto_sin_conocimiento": [],
  "fuente_sin_nota": [{ "source_file": "/repo/src/perfil.py" }]
}
```

**Cuándo usar:**
- Auditoría de cierre de sesión: verificar que todos los módulos documentados tienen `@vault:` en su código fuente
- Backfill en proyectos existentes: `vault_code_sync --project {slug} --fix`
- Detectar refs huérfanas cuando se eliminó o renombró una nota vault
- CI gate: `python scripts/vault_code_sync.py --project {slug}` — retorna exit 0 si `status: clean`
- Saber cuánto del proyecto está en la memoria: `fuente_sin_nota` en el `summary`
- Antes de sincronizar al equipo: confirmar trazabilidad completa con `--report`
- Trazabilidad RDD (`--rdd`): cruza `14_Requirements/` (`REQ-NNN`) ↔ métodos anotados con `@vault:` (incluso indentados dentro de clases) ↔ pruebas en `15_Tests/`, y reporta referencias a notas obsoletas (`stale_vault_refs`).

---

#### `vault_code_review(path?, project?, base?, head?, staged?, files?, run_linters?, no_rdd?, html_preview?, save?, report?, strict?)`

Revisión determinista de código / PR guiada por las notas vivas del vault. Integra ambos sentidos de sincronización: cuando un humano o una IA lee el código fuente con etiquetas `@vault:` (en cabecera o encima de un método concreto como `calcular_iva`, usando rutas o códigos cortos como `REQ-042#redondeo`), resuelve las reglas de negocio vigentes desde el vault sin saturar el código; y desde el vault, valida la matriz RDD (`REQ ↔ método ↔ test`) e impacto documental.

**Ejes de revisión:**
1. **Trazabilidad `@vault:` por archivo y símbolo** — resuelve rutas e IDs cortos (`REQ-NNN`, `QA-NNN`, `FLOW-NNN`, `ADR-NNNN`, `proyecto/REQ-NNN` y `#anclas`), entrega las reglas vivas con enlaces `obsidian://` y `file://`, bloquea referencias rotas (`AP-72`) y alerta sobre notas `superseded`/`deprecated`/`obsolete`.
2. **Cobertura RDD y operaciones de negocio (`PAT-10`)** — identifica símbolos tocados en el diff, los clasifica en las 8 operaciones universales (`auth`, `rule`, `lifecycle`, `workflow`, `transform`, `event`, `integration`, `query`) y alerta cuando un método crítico carece de etiqueta `@vault:`.
3. **Seguridad y secretos acotados al diff** — escanea únicamente líneas `+` de código real (omitiendo comentarios y docstrings).
4. **Higiene estática (`AP-51`)** — detecta `except:` desnudos, `except Exception: pass/continue`, funciones tocadas >120 líneas y cambios de código fuente sin pruebas.
5. **Impacto en el vault** — calcula notas afectadas directamente (`11_Code/`, `14_Requirements/`, `@vault:`) y backlinks en `99_Index/graph.json`.
6. **Linters opcionales (`--run-linters`)** — ejecuta linters instalados (`ruff`/`eslint`) sobre los archivos tocados sin inventar resultados si no existen.
7. **Visor web HTML clicable (`--html-preview`) y acta (`--save`)** — genera dentro del vault (`19_Audits/previews/`, `AP-36`) un visor HTML5 autocontenido donde cada `@vault:` del código/diff es clicable y despliega las reglas de la nota en un panel lateral.

```bash
python scripts/vault_code_review.py --path . --project mi-api --base main --head HEAD --report
python scripts/vault_code_review.py --path . --project mi-api --files src/fiscal.py --html-preview
python scripts/vault_code_review.py --path . --project mi-api --staged --run-linters --strict
```

---

#### `vault_code_tag(define?, apply?, remove?, scan?, list?, tag_note?, link_vault?, unlink_vault?)`

Etiquetado bidireccional en comentarios de código fuente (`@norm` y `@vault:`) promovido al Grupo 12 (`Código`, expuesto en MCP y en la wheel del consumidor) para enlazar archivos, namespaces, clases y métodos con sus notas de documentación, requisitos o ADRs sin saturar el código fuente.

- **Trazabilidad `@vault:` multilenguaje (`--link-vault`):** inserta enlaces `@vault:` en cabecera de archivo o sobre una declaración específica (`--symbol` con nombres simples o calificados para `namespace`/`package`/`module`, `class`/`interface`/`struct`/`enum`/`trait`/`record`/`type`, `method`/`function`, incluidos estilos C# Allman y expression-bodied `=>`).
- **Etiquetas `@norm` (`--define`, `--apply`, `--remove`, `--scan`, `--list`, `--tag-note`):** gestiona códigos normativos o de negocio en `00_System/code-tag-registry.json`.

```bash
python scripts/vault_code_tag.py --link-vault REQ-042 --file src/fiscal.py --symbol calcular_iva
python scripts/vault_code_tag.py --scan --path src/
python scripts/vault_code_tag.py --apply AP-22 --file src/parser.py
```

---

### Grupo 13 — Backups: vault, base de datos y archivos

> **Capas de protección:**
> - `.history/` por nota → protege ediciones accidentales individuales (automático en `vault_write`)
> - `vault_backup` → snapshot completo del vault antes de operaciones masivas
> - Backup de BD/archivos → el agente ejecuta el comando de backup y documenta el resultado en `00_System/backups/`

---

#### `vault_backup(label?)`

Crea un snapshot completo del vault con **manifiesto detallado** de cada sección incluida.

**Parámetros:**
| Parámetro | Tipo | Default | Descripción |
|---|---|---|---|
| `label` | string | `""` | Etiqueta descriptiva del snapshot (ej: `"antes-de-migracion"`, `"estado-estable"`). Se normaliza a kebab-case y se agrega al nombre del directorio |

**Comportamiento:**
1. Copia recursiva completa de `{data-dir}/vault/` → `vault-backups/vault-{ts}[-label]/`
2. Escanea el backup y genera `.manifest.json` con desglose por sección
3. Registra el backup en `.backup-registry.json` (log centralizado)

**`.manifest.json` generado dentro de cada backup:**
```json
{
  "name": "vault-2026-05-06-143022-antes-de-migracion",
  "label": "antes-de-migracion",
  "createdAt": "2026-05-06T14:30:22.000Z",
  "vault": {
    "sections": [
      { "folder": "00_System",         "notes": 3,  "files": 3,  "sizeKB": 12  },
      { "folder": "01_Projects",       "notes": 15, "files": 15, "sizeKB": 48  },
      { "folder": "02_Observability",  "notes": 8,  "files": 8,  "sizeKB": 32  },
      { "folder": "03_Decisions",      "notes": 4,  "files": 4,  "sizeKB": 16  },
      { "folder": "04_Sessions",       "notes": 12, "files": 12, "sizeKB": 28  },
      { "folder": "05_Patterns",       "notes": 6,  "files": 6,  "sizeKB": 24  },
      { "folder": "06_Diagrams",       "notes": 5,  "files": 7,  "sizeKB": 18  },
      { "folder": "07_Knowledge",      "notes": 20, "files": 22, "sizeKB": 64  },
      { "folder": "08_Runbooks",       "notes": 4,  "files": 4,  "sizeKB": 20  },
      { "folder": "09_Infrastructure", "notes": 5,  "files": 6,  "sizeKB": 22  },
      { "folder": "10_Migrated",       "notes": 3,  "files": 3,  "sizeKB": 10  },
      { "folder": "11_Code",           "notes": 8,  "files": 9,  "sizeKB": 30  },
      { "folder": "99_Index",          "notes": 0,  "files": 2,  "sizeKB": 96  }
    ],
    "totals": { "notes": 93, "files": 101, "sizeKB": 420 }
  }
}
```

**Retorna:**
```json
{ "ok": true, "name": "vault-2026-05-06-143022-pre-migration", "path": "vault-backups/vault-2026-05-06-143022-pre-migration/", "manifest": { "sections": [...], "totals": { "notes": 93, "files": 101, "sizeKB": 420 } } }
```

**Cuándo usar:** antes de cualquier migración, antes de eliminar o reorganizar notas masivamente, antes de aplicar `vault_restore`, como checkpoint de estado estable del vault.

---

#### `vault_backup_list()`

Lista todos los backups desde el registro centralizado `.backup-registry.json`. Si el registry no existe (backups creados con versión anterior), hace fallback leyendo los `.manifest.json` individuales.

**Retorna:**
```json
{ "ok": true, "total": 3, "backups": [{ "name": "vault-2026-05-06-143022-pre-migration", "label": "pre-migration", "createdAt": "2026-05-06T14:30:22Z", "noteCount": 93, "fileCount": 101, "sizeKB": 420 }] }
```

**Cuándo usar:** para elegir el snapshot correcto antes de `vault_restore`, para auditar el historial de backups, para verificar que el backup pre-migración existe antes de ejecutar `vault_migrate_docs`.

**`.backup-registry.json` — estructura:**
```json
{
  "backups": [
    {
      "name":      "vault-2026-05-06-143022-antes-de-migracion",
      "label":     "antes-de-migracion",
      "createdAt": "2026-05-06T14:30:22.000Z",
      "noteCount": 93,
      "fileCount": 101,
      "sizeKB":    420,
      "sections":  ["00_System","01_Projects","02_Observability","03_Decisions","04_Sessions",
                    "05_Patterns","06_Diagrams","07_Knowledge","08_Runbooks","09_Infrastructure",
                    "10_Migrated","11_Code","99_Index"]
    }
  ]
}
```

---

#### `vault_restore(backup_name, confirm)`

Restaura el vault desde un backup. **Operación destructiva** — sobreescribe el contenido actual del vault. Reconstruye el índice de búsqueda automáticamente tras restaurar.

**Parámetros:**
| Parámetro | Tipo | Default | Descripción |
|---|---|---|---|
| `backup_name` | string | — | Nombre exacto del backup (obtenido de `vault_backup_list`) |
| `confirm` | boolean | `false` | `false` → rechaza la operación con un mensaje informativo; `true` → ejecuta la restauración |

**Secuencia recomendada antes de restaurar:**
```
1. vault_backup(label:"pre-restore")              ← backup del estado actual
2. vault_backup_list()                            ← ver registry con nombre y contenido del backup objetivo
3. vault_restore(backup_name:"vault-...", confirm:true)
```

**Retorna:**
```json
{ "ok": true, "restored_from": "vault-2026-05-06-143022-pre-migration", "noteCount": 93, "message": "Vault restored successfully. Search index rebuilt." }
```

**Cuándo usar:** cuando el vault quedó en estado inconsistente más allá de lo que `vault_migrate_rollback` puede corregir, o cuando una sesión de ediciones masivas dejó el vault en un estado no deseado.

---

#### Backups externos — Base de datos y archivos

Cuando el usuario pide hacer backup de una base de datos o de archivos del proyecto, el agente **ejecuta el backup y luego documenta el resultado** en el vault bajo `00_System/backups/`. No existe una vault-tool específica para esto — se usa la herramienta de ejecución de comandos del harness (`cmd_exec`, `bash_exec`, o equivalente según la implementación) para el backup, y `vault_write` para documentar el resultado.

> **Nota sobre `cmd_exec`:** es una herramienta del harness del agente (no parte de las 37 vault-tools) que permite ejecutar comandos de shell. Su nombre puede variar según la implementación: `cmd_exec`, `bash_exec`, `run_command`, etc. Si el harness no la expone, el agente debe indicar al usuario que ejecute el comando manualmente.

**Flujo para backup de base de datos:**

```
1. cmd_exec — ejecutar el comando de backup según el motor:
   PostgreSQL : pg_dump -Fc -d {db} -f {ruta}/{db}-{fecha}.dump
   MySQL/MariaDB: mysqldump {db} > {ruta}/{db}-{fecha}.sql
   SQLite      : sqlite3 {archivo.db} ".backup '{ruta}/{db}-{fecha}.db'"
   MongoDB     : mongodump --db {db} --out {ruta}/{db}-{fecha}/

2. cmd_exec — verificar el archivo generado (tamaño, existencia):
   Windows: Get-Item {ruta}/{archivo} | Select Name, Length
   Unix   : ls -lh {ruta}/{archivo}

3. vault_write — documentar el backup en 00_System/backups/:
   folder  : "00_System/backups"
   title   : "db-{nombre}-{YYYY-MM-DD}"
   content : (ver formato abajo)
```

**Formato de nota de backup en `00_System/backups/db-{nombre}-{fecha}.md`:**

```markdown
---
type: "backup-db"
db_name: "{nombre-de-la-base}"
engine: "postgresql"   # postgresql | mysql | sqlite | mongodb
status: "ok"           # ok | error | partial
createdAt: "2026-05-06T14:30:00Z"
tags: ["{proyecto}", "backup", "database"]
---

## Base de datos: {nombre}

**Motor:** PostgreSQL · **Host:** localhost · **Puerto:** 5432

## Archivo generado
- **Ruta:** `/backups/{nombre}-2026-05-06.dump`
- **Tamaño:** 24 MB
- **Formato:** pg_dump custom (-Fc) — restaurar con pg_restore

## Contenido
- **Tablas:** users, orders, products, inventory (42 tablas en total)
- **Registros estimados:** 120,000
- **Esquemas incluidos:** public, audit

## Cómo restaurar
```bash
pg_restore -d {nombre} -Fc /backups/{nombre}-2026-05-06.dump
```

## Notas
Backup previo a migración de esquema v3 → v4 (columna archived en orders).
```

**Flujo para backup de archivos o directorio:**

```
1. cmd_exec — comprimir el directorio:
   Windows: Compress-Archive -Path {ruta} -DestinationPath {dest}-{fecha}.zip
   Unix   : tar -czf {dest}-{fecha}.tar.gz -C {padre} {directorio}

2. vault_write — documentar en 00_System/backups/:
   title   : "files-{descripcion}-{YYYY-MM-DD}"
   content : ruta del archivo, tamaño, qué contiene, por qué se hizo el backup
```

**Regla:** todo backup ejecutado por el agente — de vault, BD o archivos — debe tener su nota en `00_System/backups/` para poder rastrear qué copias existen, cuándo se hicieron y cómo restaurarlas.

**Tools del grupo sin entrada propia en este bloque** (el grupo lo da el registro, `vault_servicio --trace`; la descripción, el catálogo MCP; referencia de CLI en `scripts/README.md`):

- `vault_backup_base64` — Crea backup comprimido base64 del vault completo. Antes de cualquier migración o modificación masiva.
- `vault_restore_base64` — Restaura vault desde backup base64. Requiere --confirm true. Restaura a directorio nuevo sin tocar el original.

---

### Grupo 14 — Auditoría de Seguridad

---

#### `vault_security_scan(path, project?, depth?, categories?, save_findings?)`

Escanea archivos de código fuente en busca de vulnerabilidades de seguridad con las reglas de detección de `vault_security_rules`, agrupadas por categoría (cuántas lo imprime `--help` desde el registro; hasta v41.7 aquí decía 45 y 13 con 58 y 14). Guarda todos los hallazgos en el vault automáticamente.

**Parámetros:**
| Parámetro | Tipo | Default | Descripción |
|---|---|---|---|
| `path` | string | — | Ruta del archivo o directorio a escanear |
| `project` | string | `""` | Proyecto al que pertenece el código (para etiquetado en vault) |
| `depth` | integer | `3` | Se acepta por compatibilidad y no se aplica: se recorre el árbol entero bajo `path` (el envelope lo declara con `depthApplied: false`). Hasta v41.7 esta fila prometía «profundidad de recursión en directorios (1–5)» |
| `categories` | string[] | `["all"]` | Categorías a escanear. `["all"]` activa todas las categorías del registro |
| `save_findings` | boolean | `true` | Guarda hallazgos en vault al finalizar |
| `owasp_section` | boolean | `false` | Genera notas OWASP Top 10 en `02_Observability/security/owasp/{categoria}/` además del reporte consolidado |

**Categorías disponibles:**

| Categoría | Reglas | Qué detecta |
|---|---|---|
| `secrets` | 7 | API keys, passwords, JWT secrets, private keys, tokens de proveedores cloud/AI, connection strings con credenciales |
| `injection` | 6 | SQL (concatenación + template literals), NoSQL MongoDB, LDAP, XPath, Server-Side Template Injection |
| `command_injection` | 2 | `exec/spawn` con input de usuario, `shell:true` con variables externas, `eval()` con input externo |
| `xss` | 6 | `innerHTML` sin sanitizar, `document.write`, `res.send` con HTML dinámico, `dangerouslySetInnerHTML`, `javascript:` URIs, `srcdoc` dinámico |
| `auth` | 6 | JWT sin validación de algoritmo (alg:none attack), timing attacks con `==`, rutas sin middleware de auth, cookies sin `httpOnly`/`secure`, CORS wildcard `*`, session fixation |
| `crypto` | 7 | MD5/SHA1 para passwords, `Math.random()` para tokens, DES/RC4/3DES, AES-ECB, IV hardcodeado, `rejectUnauthorized:false`, bcrypt con factor < 10 |
| `path_traversal` | 3 | Input en `readFile/writeFile`, `path.join` sin validar resultado, `__dirname + input` |
| `ssrf` | 3 | URL del usuario en `fetch/axios`, URL construida con input, open redirect sin validación |
| `xxe` | 1 | XML parser sin deshabilitar entidades externas |
| `deserialize` | 2 | `unserialize/deserialize` con input externo, `JSON.parse` sin try/catch |
| `prototype_pollution` | 3 | `Object.assign` con input externo, merge profundo sin sanitizar `__proto__`, acceso directo a `__proto__`/`constructor` |
| `redos` | 1 | `RegExp` construida con input del usuario (backtracking catastrófico) |
| `config` | 7 | Debug activo en producción, stack traces en respuesta HTTP, Express sin `helmet`, `.env` expuesto, HOST/PORT hardcodeado, logs con datos sensibles, sin rate limiting en rutas de auth |
| `dependencies` | 2 | Versiones `*` en `package.json`, `require()` con path dinámico |

**Mapeo OWASP Top 10 (2021):**

| OWASP | Categorías cubiertas |
|---|---|
| A01: Broken Access Control | `path_traversal`, `auth` (rutas sin middleware), `ssrf` (open redirect) |
| A02: Cryptographic Failures | `secrets`, `crypto` |
| A03: Injection | `injection`, `command_injection`, `xss` |
| A05: Security Misconfiguration | `config`, `auth` (CORS, cookies), `xxe` |
| A06: Vulnerable Components | `dependencies` |
| A07: Authentication Failures | `auth`, `crypto` (tokens débiles) |
| A08: Software Integrity Failures | `deserialize`, `prototype_pollution` |
| A09: Security Logging Failures | `config` (logs con datos sensibles) |
| A10: SSRF | `ssrf` |

**Directorios y extensiones ignorados automáticamente:**
- Directorios: `.git/`, `node_modules/`, `.next/`, `dist/`, `build/`, `__pycache__/`, `.venv/`
- Extensiones escaneadas: `.js`, `.mjs`, `.cjs`, `.ts`, `.tsx`, `.jsx`, `.py`, `.php`, `.rb`, `.java`, `.go`, `.rs`, `.cs`, `.env`, `.json`, `.yaml`, `.yml`, `.toml`, `.xml`, `.sh`, `.bash`, `.ps1`, `.html`, `.ejs`, `.hbs`, `.pug`, `.vue`, `.svelte`

**Outputs generados en el vault:**

| Archivo | Ubicación | Contenido |
|---|---|---|
| Reporte consolidado | `02_Observability/vulnerabilities/security-scan-{proyecto}-{fecha}.md` | Resumen ejecutivo, hallazgos por severidad, todos los críticos/altos con código y mitigación, medios/bajos como lista |
| Nota individual | `02_Observability/vulnerabilities/{ruleId}-{slug}-{fecha}.md` | Por cada hallazgo crítico/alto: archivo:línea, snippet de código (secrets redactados), OWASP, CWE, mitigación específica |
| Resumen ejecutivo | `03_Decisions/security-audit-{fecha}.md` | Risk score, top 5 hallazgos por impacto, plan de remediación priorizado (generado por la skill) |
| Nota OWASP | `02_Observability/security/owasp/{A01-A10}/{proyecto}-{slug}.md` | Nota por categoría OWASP con todos los hallazgos de esa categoría, mapeo CWE, severidad agregada, mitigación. Generado con `--owasp_section true` |

**Secretos protegidos en outputs:** los valores de secretos detectados se redactan como `[REDACTED]` en los snippets del vault. Nunca se almacena el valor real del secreto.

**Retorna:**
```json
{
  "ok": true,
  "riskLevel": "CRÍTICO",
  "filesScanned": 23,
  "totalFindings": 12,
  "bySeverity": { "critical": 2, "high": 4, "medium": 5, "low": 1 },
  "byCategory": { "secrets": 3, "auth": 2, "injection": 2, "config": 3, "crypto": 2 },
  "findings": [
    {
      "ruleId": "S001", "severity": "critical", "category": "secrets",
      "name": "API key hardcodeada",
      "file": "src/config.js", "line": 14,
      "snippet": "const API_KEY = '[REDACTED]'",
      "owasp": "A02:2021", "cwe": "CWE-798"
    }
  ],
  "savedToVault": ["02_Observability/vulnerabilities/security-scan-mi-api-2026-05-02.md", "..."],
  "summary": "23 archivos escaneados — 12 hallazgos (2 críticos, 4 altos, 5 medios, 1 bajo) — Riesgo: CRÍTICO"
}
```

`filesWithFindings` (desde v41.8) separa los ficheros con hallazgos de los escaneados, que es lo que `filesScanned` cuenta. Una ruta sin ningún fichero de código devuelve `riskLevel: "SIN_DATOS"`: «BAJO» afirmaría un riesgo que nadie midió.

**Cuándo usar:**
- Al comenzar a trabajar en un proyecto por primera vez
- Antes de hacer code review o merge de cambios sensibles
- Al incorporar código de terceros o librerías externas
- Periódicamente como mantenimiento de seguridad

**Regla clave para la skill:** un falso positivo (reportar algo que no es vulnerabilidad) es **preferible** a un falso negativo (omitir una vulnerabilidad real). Ante la duda → reportar con severidad conservadora.

**Skill `security-auditor`:** skill especializada que ejecuta el protocolo completo: `vault_security_scan` → revisión manual de archivos críticos → `vault_log_error` para hallazgos adicionales → resumen ejecutivo con plan de remediación → `npm audit` si hay `package.json`.

---

### Grupo 15 — Índices de Navegación

---

#### `vault_section_index(folder, no_subdirs?)`

Genera o actualiza `{folder}/index.md` con un índice legible de todas las notas de esa sección. Es un **artefacto derivado** — nunca se edita a mano, siempre se regenera desde las notas existentes.

**Parámetros:**
| Parámetro | Tipo | Default | Descripción |
|---|---|---|---|
| `folder` | string | — | Carpeta de la sección (ej: `"01_Projects"`, `"03_Decisions"`, `"08_Runbooks/deploy"`) |
| `include_subdirs` | boolean | `true` | Si es `true`, lista también notas en subcarpetas |

**Comportamiento:**
- Lee todas las notas `.md` de la carpeta (respetando `include_subdirs`)
- Genera `{folder}/index.md` con: descripción de la sección, tabla de notas (nota, título, **resumen**, tipo, fecha de actualización)
- **Resumen (v40.35):** sale de lo que la nota declara —`summary`, luego `description`— o, si no declara nada, de su primera afirmación: se saltan encabezados, marcadores de pendiente y bloques de código; los wikilinks quedan como texto y el `|` se escapa para no romper la tabla. Acotado a 120 caracteres. Un índice que solo da el nombre obliga a abrir cada nota para saber de qué va, que es lo que un índice existe para evitar
- **Navegación (v40.35, AP-21 precisado):** la migaja enlaza hub, comandos, índice maestro y, en una subcarpeta, el índice padre; cada subcarpeta tiene fila con enlace a su índice. Como `index` es un nombre que comparten todas las secciones, el enlace lleva la ruta entera (`[[02_Observability/index|índice]]`), y **solo se enlaza un índice que existe o que la misma ejecución escribe** — el resto se nombra en texto, porque un enlace a un índice que no llega a existir es un enlace roto
- Si `index.md` ya existe → lo sobreescribe sin versionar en `.history/` (es artefacto derivado, no nota de contenido)
- No llamar `vault_section_index` sobre `99_Index/` — esa carpeta tiene sus propios índices JSON

**Retorna:**
```json
{ "ok": true, "path": "01_Projects/index.md", "noteCount": 12 }
```

**Integración con `vault_write`:** `vault_write` llama a `vault_section_index` automáticamente al final de cada escritura exitosa, regenerando el index de la sección afectada. Para operaciones masivas (migración, reorganización), llamar `vault_section_index` explícitamente después de terminar.

> **Regla de diseño:** los `index.md` generados por esta tool son artefactos derivados. Nunca editarlos manualmente — se sobreescriben en la próxima escritura. Son el equivalente legible por humanos de `search-index.json`. La fuente de verdad siempre son las notas individuales.

**Cuándo usar:** después de reorganizar una sección, después de migrar notas masivamente, para crear navegación visible en Obsidian. En operaciones individuales, `vault_write` lo llama automáticamente.

---

#### `vault_master_index()`

Genera o actualiza `99_Index/index.md` con un índice maestro del vault completo: una entrada por sección con link a su `{sección}/index.md` y conteo de notas.

**Parámetros:** ninguno.

**Comportamiento:**
1. Llama internamente a `vault_section_index` para cada sección numerada de `vault_registry.ORDERED_SECTIONS` (`00_System` … `21_QA`; hasta v40.34 este paso decía `… 17_Preferences`, anterior a las secciones 18–21)
2. Genera `99_Index/index.md` con tabla: carpeta, descripción de la sección, notas totales, link al section index
3. Si una carpeta no tiene notas, la incluye como vacía — el índice maestro siempre muestra el vault completo

**Retorna:**
```json
{ "ok": true, "path": "99_Index/index.md", "sectionsTotal": 22, "notesTotal": 108 }
```

**Cuándo usar:** al inicializar un vault nuevo (paso final después de crear la estructura), después de una migración masiva, cuando el usuario pide una vista general del vault, como primer paso de onboarding en una sesión nueva para entender el estado actual del vault.

---

#### `vault_reindex(dry_run?, graph?)`

Reconstruye `99_Index/search-index.json` desde cero escaneando todas las notas existentes en las secciones del vault. **Tool de recuperación** — usar cuando el índice está vacío, corrupto o desincronizado respecto a las notas reales.

**Parámetros:**
| Parámetro | Tipo | Default | Descripción |
|---|---|---|---|
| `dry_run` | boolean | `false` | Si `true`, muestra qué notas serían indexadas sin escribir el archivo |
| `graph` | boolean | `false` | Si `true`, también reconstruye `graph.json` después del reindex |
| `--check` | flag | — | Retorna estado del índice sin modificarlo (`index_ok` o `index_empty_or_missing`) |

**Comportamiento:**
- Escanea solo notas dentro de las 23 secciones estándar (`00_System` … `21_QA` más `99_Index`, según `vault_registry.ORDERED_SECTIONS`) — ignora archivos en la raíz del vault (`vault-obsidian-architecture.md`, `scripts/`, etc.)
- Parsea frontmatter de cada nota para extraer `title`, `tags`, `updatedAt`
- Genera `99_Index/search-index.json` con `{ notes: [...], rebuiltAt, totalNotes }`
- Sobreescribe cualquier índice previo (incluyendo el vacío `{}`)
- Con `--check`: retorna JSON con estado del índice sin modificarlo (útil en scripts de CI y session-start hooks)

**Retorna:**
```json
{ "ok": true, "indexed": 54, "skipped": 0, "dry_run": false, "path": "99_Index/search-index.json", "graph": { "totalNodes": 55, "totalEdges": 40, "orphanNotes": 22, "brokenLinks": 16 } }
```

**Cuándo usar:**
- Al inicio de cualquier sesión con un vault gestionado por un LLM remoto — verificar con `--check` si el índice tiene notas; si retorna `index_empty_or_missing` → ejecutar `vault_reindex` antes de cualquier otra operación
- Después de operaciones masivas fuera del flujo normal (migración manual, copia de archivos, edición directa sin vault_write)
- Para recuperar vaults con `search-index.json` vacío (`{}`) o corrupto

> **Regla para LLMs remotos:** todo agente cuyo harness no garantice que `vault_write` es la única interfaz de escritura (API sin tools, contexto limitado, o LLM que escribe archivos directamente) DEBE llamar `vault_reindex` al inicio de sesión como primer paso obligatorio.

---

### Grupo 16 — Bibliografía y Referencias Externas

Registra fuentes externas consultadas por el agente durante una sesión de trabajo: páginas web, papers, documentación oficial, APIs. Establece trazabilidad de dónde provino el conocimiento incorporado al vault.

**Principio:** si el agente hace una búsqueda web o consulta documentación externa para responder una pregunta o tomar una decisión, debe dejar registro de la fuente antes de cerrar la sesión. Sin bibliografía, el vault no puede distinguir entre conocimiento derivado de código real y conocimiento sintetizado por el agente.

---

#### `vault_bibliography_save(title, url, summary, source_type, project?, agent?, tags?)`

Guarda una referencia externa en `12_Bibliography/{source_type}/`.

**Parámetros:**
| Parámetro | Tipo | Requerido | Descripción |
|---|---|---|---|
| `title` | string | sí | Título de la fuente |
| `url` | string | sí | URL completa de la fuente |
| `summary` | string | sí | Resumen de qué información útil aportó — mínimo 2 oraciones |
| `source_type` | string | sí | `web` \| `paper` \| `docs` \| `api` \| `book` |
| `project` | string | no | Proyecto al que aplica esta referencia |
| `agent` | string | no | Identificador del agente que consultó la fuente (`claude`, `codex`, `gpt`, etc.) |
| `tags` | array | no | Etiquetas de clasificación temática |

**Categorías y rutas:**
| `source_type` | Carpeta destino | Cuándo usar |
|---|---|---|
| `web` | `12_Bibliography/web/` | Página web, artículo, post de blog, Stack Overflow |
| `paper` | `12_Bibliography/papers/` | Paper académico, RFC, especificación técnica (IETF, W3C) |
| `docs` | `12_Bibliography/docs/` | Documentación oficial de librería, framework o herramienta |
| `api` | `12_Bibliography/apis/` | Referencia de API externa consultada (OpenAPI, Swagger, portal dev) |
| `book` | `12_Bibliography/books/` | Libro técnico o capítulo específico |

**Frontmatter generado:**
```yaml
---
title: Dining Philosophers Problem — Wikipedia
id: {uuid}
url: https://en.wikipedia.org/wiki/Dining_philosophers_problem
source_type: web
project: mi-proyecto
agent: claude
accessed_at: 2026-05-07T14:30:22.000Z
tags: ["concurrency", "deadlock", "algorithms"]
---
```

**Retorna:**
```json
{ "ok": true, "path": "12_Bibliography/web/dining-philosophers-problem.md", "source_type": "web" }
```

**Cuándo usar:** cuando el agente consulta una fuente externa para fundamentar una decisión, explicar un concepto, o incorporar conocimiento al vault. Llamar `vault_bibliography_save` antes de cerrar la sesión, no después de cada búsqueda individual.

---

### Grupo 17 — Detección de Drift de Documentación

Detecta qué archivos del proyecto fueron modificados en la sesión actual y cuáles de esos cambios quedaron sin documentar en el vault. Cierra el loop entre "qué trabajó el agente" y "qué documentó el agente".

**Problema que resuelve:** los agentes LLM tienden a documentar solo lo que recuerdan haber tocado. Sin una herramienta de verificación explícita, los cambios en archivos de código, configuración o infraestructura se pierden silenciosamente. `vault_drift_detect` hace auditable la cobertura documental de cada sesión.

**Backends soportados:**
- **git**: usa `git diff` y `git log` para detectar cambios — preciso, sin overhead, no requiere snapshot previo si el proyecto ya tiene commits
- **hash**: calcula MD5 de todos los archivos al inicio de sesión y compara al final — funciona en cualquier directorio sin git

---

#### `vault_drift_detect(path, project, mode, extensions?)`

**Parámetros:**
| Parámetro | Tipo | Requerido | Descripción |
|---|---|---|---|
| `path` | string | sí | Ruta raíz del proyecto a escanear |
| `project` | string | sí | Slug del proyecto (para cruzar con vault) |
| `mode` | string | sí | `snapshot` \| `status` \| `report` |
| `extensions` | array | no | Extensiones a rastrear. Default: todas las de código/config |

**Modos:**

| Modo | Cuándo usar | Qué hace |
|---|---|---|
| `snapshot` | Inicio de sesión | Guarda baseline en `00_System/.session-snapshot.json`. Con git: guarda el commit HEAD. Sin git: calcula MD5 de todos los archivos. |
| `status` | Bajo demanda | Lista archivos modificados sin cruzar con vault. Útil para revisión rápida. |
| `report` | Fin de sesión | Lista cambios + cruza contra vault. Reporta documentados vs sin documentar con sugerencia de tool. |

**Frontmatter del snapshot (`00_System/.session-snapshot.json`):**
```json
{
  "ans": {
    "project": "ans",
    "path": "/path/to/project",
    "timestamp": "2026-05-08T14:30:00.000Z",
    "git": true,
    "git_commit": "a8257bd936247b9f833958410b677e30aef5ede3",
    "files": {}
  }
}
```

**Retorna (modo `report`):**
```json
{
  "ok": true,
  "mode": "report",
  "project": "ans",
  "backend": "git",
  "since": "2026-05-08T14:30:00.000Z",
  "summary": {
    "total_changed": 12,
    "added": 3,
    "modified": 8,
    "deleted": 1,
    "documented": 7,
    "undocumented": 4,
    "coverage_pct": 64
  },
  "documented": [
    { "file": "src/auth.py", "vault_path": "11_Code/ans/auth-py.md", "source": "code-index", "updatedAt": "2026-05-08T15:00:00.000Z" }
  ],
  "undocumented": [
    { "file": "src/routes.py", "suggestion": "vault_code_module" },
    { "file": "docker-compose.yml", "suggestion": "vault_knowledge_save --category config" }
  ],
  "deleted": ["src/legacy.py"],
  "action_required": true,
  "message": "4 file(s) changed without vault documentation. Coverage: 64%."
}
```

**Archivos ignorados automáticamente:** binarios (`.exe`, `.dll`, `.so`), certificados (`.pem`, `.key`, `.pub`), runtime (`.pid`, `.lock`, `.log`), modelos ML (`.safetensors`, `.gguf`, `.onnx`), imágenes, directorios generados (`node_modules`, `dist`, `__pycache__`, etc.).

**Cuándo usar:**
- `--mode snapshot` como primer paso obligatorio al iniciar una sesión de trabajo
- `--mode report` como último paso antes de cerrar la sesión — verificar que `undocumented: []` o justificar cada archivo pendiente
- `--mode status` en cualquier momento para ver el estado actual de cambios sin overhead de cruce con vault

> **Integración con el protocolo de sesión:** `vault_drift_detect --mode report` se convierte en el Paso 5b del protocolo de LLMs remotos. Si `action_required: true`, el agente debe documentar los archivos faltantes antes de declarar la sesión cerrada.

---

### Grupo 18 — Flows: Workflows, Pipelines, Lifecycles y Dataflows

> **Propósito:** documentar procesos dinámicos con semántica estructurada (pasos, actores, triggers, condiciones) más una representación gráfica Mermaid embebida. A diferencia de `vault_diagram_save`, las notas de `13_Flows/` son consultables y actualizables por el agente como documentación viva.

---

#### `vault_flow_save(project, name, type, description, mermaid, steps?, actors?, triggers?, pre_conditions?, post_conditions?, related_code?)`

Guarda un flow documentado en `13_Flows/{type}/{project}-{slug}.md`.

**Parámetros:**
| Parámetro | Tipo | Default | Descripción |
|---|---|---|---|
| `project` | string | — | Slug del proyecto |
| `name` | string | — | Nombre del flow |
| `type` | string | — | `workflow` · `pipeline` · `lifecycle` · `dataflow` |
| `description` | string | — | Qué hace este flow en 1-3 líneas |
| `mermaid` | string | — | Código Mermaid del diagrama (sin backticks) |
| `steps` | object[] | `[]` | Pasos estructurados: `[{step, name, actor, action}]` |
| `actors` | string | — | Comma-separated: sistemas/usuarios involucrados |
| `triggers` | string | — | Qué inicia este flow |
| `pre_conditions` | string | — | Estado requerido antes del flow |
| `post_conditions` | string | — | Estado garantizado al terminar |
| `related_code` | string | — | Comma-separated: `file_paths` de código relacionado |

**Tipos de flow y Mermaid recomendado:**
| Tipo | Carpeta | Mermaid recomendado | Cuándo usar |
|---|---|---|---|
| `workflow` | `13_Flows/workflows/` | `flowchart TD` | Proceso de negocio multi-actor con decisiones |
| `pipeline` | `13_Flows/pipelines/` | `flowchart LR` | CI/CD, data pipeline, ETL con etapas lineales |
| `lifecycle` | `13_Flows/lifecycles/` | `stateDiagram-v2` | Estados y transiciones de entidad/componente |
| `dataflow` | `13_Flows/dataflows/` | `flowchart TD` | Transformación de datos: fuente → proceso → destino |

**Ejemplo de nota generada para `workflow`:**
```markdown
---
id: uuid
title: User Registration Flow
project: mi-api
flow_type: workflow
type: flow
createdAt: 2026-05-08T...
updatedAt: 2026-05-08T...
tags: ["mi-api", "flow", "workflow"]
---

**Proyecto:** `mi-api`  |  **Tipo:** `workflow`

## Descripcion
Proceso completo de registro de usuario con verificación de email.

## Metadata
| Campo | Valor |
|---|---|
| **Trigger** | Usuario accede a /register |
| **Actores** | `User`, `API`, `Database`, `EmailService` |
| **Pre-condicion** | Usuario no registrado |
| **Post-condicion** | Usuario activo en BD, email de bienvenida enviado |

## Diagrama

```mermaid
flowchart TD
  A[User fills form] --> B[POST /register]
  B --> C{Email exists?}
  C -->|No| D[Create user in DB]
  C -->|Yes| E[Return 409]
  D --> F[Send welcome email]
```

## Pasos
| # | Nombre | Actor | Accion |
|---|---|---|---|
| 1 | Submit form | `User` | POST /register |
| 2 | Validate email | `API` | Check DB uniqueness |
| 3 | Create user | `Database` | INSERT user record |
| 4 | Send email | `EmailService` | Dispatch welcome email |
```

**Retorna:**
```json
{ "ok": true, "path": "13_Flows/workflow/mi-api-user-registration-flow.md", "type": "workflow", "action": "created" }
```

**Cuándo usar:**
- Al documentar un proceso de negocio con múltiples actores y pasos
- Al modelar el ciclo de vida de una entidad (Order, Payment, Session)
- Al documentar un pipeline CI/CD con sus etapas y artefactos
- Al mapear flujos de datos entre sistemas (ETL, event sourcing)

---

### Grupo 19 — Requerimientos (ISO/IEC/IEEE 29148:2018)

> **Norma:** ISO/IEC/IEEE 29148:2018 — *Systems and Software Engineering — Requirements Engineering*. Define los atributos obligatorios de un requerimiento bien formado: identificación única, trazabilidad, criterios de aceptación verificables y estado de ciclo de vida.

---

#### `vault_requirement_save(project, title, description, type, priority, acceptance_criteria?, source?, status?, related_code?, tags?)`

Guarda un requerimiento en `14_Requirements/{project}/req-{n}-{slug}.md` con ID secuencial auto-generado.

**Parámetros:**
| Parámetro | Tipo | Default | Descripción |
|---|---|---|---|
| `project` | string | — | Slug del proyecto |
| `title` | string | — | Nombre conciso del requerimiento |
| `description` | string | — | Descripción completa: qué debe hacer el sistema |
| `type` | string | — | `functional` · `non-functional` · `constraint` · `assumption` |
| `priority` | string | — | MoSCoW: `must-have` · `should-have` · `nice-to-have` · `wont-have` |
| `acceptance_criteria` | string[] | `[]` | Criterios verificables y testables (IEEE 29148 §5.2.5) |
| `source` | string | — | Quién solicitó este requerimiento (stakeholder, normativa, decisión técnica) |
| `status` | string | `draft` | Ciclo de vida: `draft` → `reviewed` → `approved` → `implemented` → `verified` → `obsolete`. Valores válidos = `vault_norms.STATUS_VOCAB` (CN-03, vocabulario unificado v38) |
| `related_code` | string | — | Comma-separated: rutas de archivos que implementan este requerimiento |

**Tipos de requerimiento:**
| Tipo | Descripción |
|---|---|
| `functional` | Comportamiento observable del sistema: "El sistema debe..." |
| `non-functional` | Atributo de calidad: rendimiento, seguridad, disponibilidad (ISO 25010) |
| `constraint` | Restricción externa: legal, regulatoria, de infraestructura |
| `assumption` | Suposición del contexto que puede invalidar el requerimiento si es falsa |

**Retorna:**
```json
{ "ok": true, "path": "14_Requirements/mi-api/req-001-user-authentication.md", "req_id": "REQ-001", "action": "created" }
```

**Trazabilidad:** el campo `related_code` conecta cada requerimiento con su implementación. Combinado con `vault_test_save --related_requirement REQ-001`, cierra el ciclo requerimiento → código → test.

**Cuándo usar:**
- Al inicio de un proyecto para documentar los requerimientos clave antes de codificar
- Cuando el usuario define una feature nueva — documentar antes de implementar
- Para requerimientos no-funcionales (SLA, seguridad, GDPR) que deben ser verificables

---

### Grupo 20 — Tests (ISO/IEC/IEEE 29119-3:2021)

> **Norma:** ISO/IEC/IEEE 29119-3:2021 — *Software and Systems Engineering — Software Testing — Part 3: Test Documentation*. Define la estructura mínima de un caso de prueba: identificación, precondiciones, pasos, resultado esperado y trazabilidad al requerimiento.

---

#### `vault_test_save(project, title, test_type, description, preconditions?, steps?, expected_result?, related_requirement?, related_code?, status?, tags?)`

Guarda un caso de prueba en `15_Tests/{test_type}/{project}-{slug}.md` con ID secuencial auto-generado.

La nota lleva **dos** campos de tipo, y no es redundancia: `type: test` es el
canónico de la sección (`vault_registry.SECTION_TYPES`) y el que exige el
contrato —una nota de `15_Tests/` sin `type` sale incumplida y el audit la
cuenta como `missing_type` (AP-27)—; `test_type` es la granularidad fina
(`unit`, `integration`, …) y va en el nombre de la carpeta. Hasta v41.15 la
tool escribía solo el segundo.

**Parámetros:**
| Parámetro | Tipo | Default | Descripción |
|---|---|---|---|
| `project` | string | — | Slug del proyecto |
| `title` | string | — | Nombre descriptivo del caso de prueba |
| `test_type` | string | — | Tipo de prueba — ver tabla |
| `description` | string | — | Qué comportamiento verifica este test |
| `preconditions` | string | — | Estado requerido antes de ejecutar el test |
| `steps` | object[] | `[]` | Pasos: `[{step, action, expected}]` |
| `expected_result` | string | — | Resultado final esperado al completar todos los pasos |
| `related_requirement` | string | — | ID de requerimiento: `REQ-001` (trazabilidad IEEE 29148 → 29119) |
| `related_code` | string | — | Comma-separated: archivos que este test verifica |
| `status` | string | `not_run` | `not_run` · `pass` · `fail` · `blocked` · `skip` |

**Tipos de test:**
| Tipo | Carpeta | Descripción |
|---|---|---|
| `unit` | `15_Tests/unit/` | Función o clase individual, sin dependencias externas |
| `integration` | `15_Tests/integration/` | Interacción entre módulos o con servicios externos |
| `e2e` | `15_Tests/e2e/` | Flujo completo de usuario de principio a fin |
| `performance` | `15_Tests/performance/` | SLA, latencia, throughput, carga |
| `security` | `15_Tests/security/` | OWASP, inyección, autenticación, autorización |
| `acceptance` | `15_Tests/acceptance/` | Criterios de aceptación del usuario / cliente |

**Retorna:**
```json
{ "ok": true, "path": "15_Tests/unit/mi-api-login-success.md", "test_id": "TEST-001", "action": "created" }
```

**Cuándo usar:**
- Al documentar la estrategia de testing de un módulo nuevo
- Cuando hay un bug — crear un test de regresión antes de corregirlo
- Para tests de aceptación que verifican los criterios de `vault_requirement_save`

**Tools del grupo sin entrada propia en este bloque** (el grupo lo da el registro, `vault_servicio --trace`; la descripción, el catálogo MCP; referencia de CLI en `scripts/README.md`):

- `vault_qa_save` — Registra planes de test, métricas, reportes y estrategias QA en 21_QA/.
- `vault_quality_dashboard` — Genera dashboard de calidad operacional en 02_Observability/qa/ combinando quality-index, tag-registry, qa-index y tests-index.

---

### Grupo 21 — Gobernanza de IA (ISO/IEC 42001:2023)

> **Norma:** ISO/IEC 42001:2023 — *Artificial Intelligence Management System (AIMS)*. Requiere que los sistemas de IA documenten sus decisiones significativas, mantengan trazabilidad de outputs, gestionen riesgos y tengan mecanismos de supervisión humana. Directamente aplicable al vault como infraestructura de agentes LLM.

---

#### `vault_ai_decision(project, title, decision_type, description, rationale, alternatives?, risks?, impact_level?, reversible?, human_approved?, related_code?, tags?)`

Registra una decisión significativa tomada por un agente de IA en `16_AI_Governance/decisions/{project}-{slug}.md`.

**Parámetros:**
| Parámetro | Tipo | Default | Descripción |
|---|---|---|---|
| `project` | string | — | Slug del proyecto |
| `title` | string | — | Nombre de la decisión (conciso, accionable) |
| `decision_type` | string | — | Tipo — ver tabla |
| `description` | string | — | Qué se decidió exactamente |
| `rationale` | string | — | Por qué se tomó esta decisión (evidencia, restricciones, objetivos) |
| `alternatives` | string[] | `[]` | Alternativas consideradas y por qué se descartaron |
| `risks` | string[] | `[]` | Riesgos identificados de esta decisión |
| `impact_level` | string | `medium` | `low` · `medium` · `high` · `critical` |
| `reversible` | bool | `true` | Si la decisión puede deshacerse sin pérdida de datos |
| `human_approved` | bool | `false` | Si un humano revisó y aprobó explícitamente |
| `related_code` | string | — | Comma-separated: archivos afectados por esta decisión |

**Tipos de decisión:**
| Tipo | Ejemplos |
|---|---|
| `architectural` | Elegir JWT vs sessions, microservicios vs monolito, REST vs GraphQL |
| `security` | Algoritmo de hash, política de contraseñas, manejo de secretos |
| `data-model` | Estructura de tablas, tipos de datos, estrategia de particionado |
| `algorithm` | Algoritmo de ranking, estrategia de cache, política de retry |
| `configuration` | Parámetros de infraestructura, timeouts, límites de recursos |
| `process` | Flujo de trabajo, convenciones de código, estrategia de branching |

**Retorna:**
```json
{ "ok": true, "path": "16_AI_Governance/decisions/mi-api-use-jwt.md", "decision_id": "AID-001", "impact_level": "medium", "action": "created" }
```

**Regla de gobernanza ISO 42001:**
> Toda decisión con `impact_level: high` o `critical` debe tener `human_approved: true` antes de implementarse. El agente debe pausar y solicitar confirmación explícita del usuario antes de ejecutar cambios de alto impacto.

**Cuándo usar:**
- Antes de aplicar un cambio arquitectónico importante
- Al elegir entre dos alternativas técnicas con trade-offs no triviales
- Al tomar cualquier decisión irreversible (`reversible: false`)
- Al final de una sesión: registrar las decisiones significativas tomadas

---

### Grupo 22 — Versionado del Estándar

> **Propósito:** Detectar la brecha entre la versión del estándar aplicada en un vault existente y la versión actual, y aplicar las migraciones pendientes (nuevas carpetas, nuevos campos, nuevas reglas) de forma idempotente.

---

#### `vault_standard_upgrade(from?, to?, check?, init?, agent?, upgrade_notes?)`

Detecta y aplica migraciones entre versiones del estándar. Lee `00_System/standard-version.json` para obtener la versión actual aplicada.

**Parámetros:**
| Parámetro | Tipo | Default | Descripción |
|---|---|---|---|
| `from_version` | string | auto | Versión actual del vault (lee `standard-version.json` si se omite) |
| `to_version` | string | `v25` | Versión objetivo (`latest` = versión actual del estándar) |
| `check_only` | bool | `false` | Solo reportar migraciones pendientes sin aplicar nada |
| `init_version` | string | — | Inicializar `standard-version.json` con esta versión (vault nuevo) |
| `agent` | string | `claude` | Nombre del agente para audit trail |
| `upgrade_notes` | bool | `false` | Migrar los títulos de esqueleto ya escritos: delega en `vault_move --upgrade-skeleton-titles` y devuelve su sobre |

**Comportamiento de `upgrade_notes` (P7):**
- Retitula solo las notas cuyo `title:` es `"<project> - Esqueleto de <Sección>"`, al nombre estable `"<project> - Esqueleto - <Folder>"`
- La migración la ejecuta el dueño del título (`vault_move`), por subproceso: el título es de Autoría y Ciclo de Vida no lo importa
- Las notas de 0 bytes se listan en `notes_empty` y no se reescriben: no hay título que migrar
- Con `check_only` o `dry_run` informa sin escribir
- Retorna: `{ ok, notes_retitled, notes_failed, notes_empty }`

**Retorna (modo upgrade):**
```json
{ "ok": true, "action": "upgraded", "from": "v20", "to": "v25", "migrations_applied": [...], "folders_created": [...], "version_file": "00_System/standard-version.json" }
```

**Retorna (modo check):**
```json
{ "ok": true, "action": "check", "current_version": "v20", "target_version": "v25", "pending_count": 5, "pending_migrations": [{ "version": "v21", "description": "...", "folders_to_create": [...] }] }
```

**Versiones disponibles:** v19, v20, v21, v22, v23, v24, v25, v26, v27, v28, v29

**Cuándo usar:**
- Al instalar el estándar en un vault existente: `vault_standard_upgrade --check --from v{actual}` primero
- Al inicio de sesión en un vault que no ha sido actualizado: detectar brecha y preguntar al usuario si aplica
- Al crear un vault nuevo: `vault_standard_upgrade --init v25`

**Archivo `00_System/standard-version.json`:**
```json
{
  "applied_version": "v25",
  "applied_at": "2026-05-09T...",
  "applied_by": "claude",
  "migrations_applied": ["v21", "v22", "v23", "v24", "v25"]
}
```

---

#### `vault_onboard(project, path, depth?, max_modules?, lang?, dry_run?, agent?, skip?, git_phases?, max_commits?, no_git?)`

Documenta un proyecto **existente** al vault en un solo paso. Cubre 13 secciones del vault generando notas a partir de análisis estático del código fuente, `package.json`/`requirements.txt`/`go.mod`, README, y del historial git (ramas, fases temporales, ADRs retroactivos, stashes ocultos). Idempotente: si una nota ya existe, fusiona las secciones faltantes sin sobrescribir.

**Branch archaeology (v2):** detecta historia oculta en ramas tipo `snap/*`, `backup/*`, `archive/*`, `legacy/*`, y en el reflog. Calcula `true_first_date` vs `apparent_first_date` para revelar meses de desarrollo previos al primer commit de `main`.

**Secciones documentadas automáticamente:**

| Sección | Contenido generado | Flag `--skip` |
|---|---|---|
| `01_Projects` | Overview con runtime, framework, contributors, fechas git, versiones (tags) | `01` |
| `02_Observability` | TODO/FIXME/HACK/BUG detectados en código fuente | `02` |
| `03_Decisions` | ADRs retroactivos desde mensajes de commits arquitectónicos | `03` |
| `04_Sessions` | Una nota por fase temporal del proyecto (gap >45 días = nueva fase) | `04` |
| `05_Patterns` | Patrones inferidos por naming de archivos (service, repository, factory...) | `05` |
| `06_Diagrams` | Arquitectura Mermaid desde estructura de carpetas `src/` | `06` |
| `07_Knowledge` | Conceptos desde headers del README + dependencias clave (frameworks) + la documentación del repo (`docs/development`, `docs/reference`), con su fuente | `07` |
| `08_Runbooks` | Scripts `npm run`, `Makefile`, CI jobs → runbooks paso a paso | `08` |
| `09_Infrastructure` | Docker Compose, env vars detectadas, esquemas de BD | `09` |
| `11_Code` | Stubs IEEE 1016 por módulo detectado (priorizado por tipo: service > controller > ...) | `11` |
| `13_Flows` | GitHub Actions / CI workflows → notas de flujo con Mermaid. El workflow se lee **por estructura**: `on:` da los disparadores y `jobs:` da los jobs | `13` |
| `14_Requirements` | Features/user stories del README y reglas normativas de `AGENTS.md`/`CLAUDE.md` → requerimientos ISO 29148, escritos por su dueño (`vault_requirement_save`) | `14` |
| `15_Tests` | Inventario de archivos de test por tipo (unit/integration/e2e) | `15` |

**Lo que no se leyó (`sources_not_read`):** el envelope declara qué tenía el
repo y el onboarding **no** leyó, con su clase y el motivo: `path`, `kind`,
`files` y `reason`. Un informe que calla lo que no miró parece un informe
completo (H-O10). Solo se declara lo que existe: nombrar una fuente que el
repo no tiene sería inventar un hueco.

**Los requisitos los escribe su dueño:** `vault_requirement_save` reserva el
correlativo `REQ-NNN` y escribe el bloque de dominio (`req_id`, `project`,
`req_type`, `priority`, `status`), así que la nota que nace es legible por
`leer_requisitos_de_dominio`. El onboarding solo decide *qué* es requisito y
de dónde sale: las features del README son `functional` y las reglas
normativas de `AGENTS.md`/`CLAUDE.md` son `constraint`, cada una con su cita.

**Parámetros:**
| Parámetro | Tipo | Default | Descripción |
|---|---|---|---|
| `project` | string | — | Slug kebab-case del proyecto |
| `path` | string | — | Ruta al directorio raíz del proyecto a onboardear |
| `depth` | int | `3` | Profundidad de escaneo de directorios para módulos |
| `max_modules` | int | `20` | Máximo de módulos de código a documentar en `11_Code/` |
| `lang` | string | auto | Forzar lenguaje (`typescript`, `python`, `go`, etc.) si la detección falla |
| `dry_run` | bool | `false` | Simular — muestra qué se crearía sin escribir nada |
| `agent` | string | `claude` | Nombre del agente para frontmatter `agent:` |
| `skip` | list | `[]` | Secciones a omitir: `01 02 03 04 05 06 07 08 09 11 13 14 15` |
| `git_phases` | int | `8` | Máximo de fases git a detectar (gaps >45 días) |
| `max_commits` | int | `500` | Máximo de commits a analizar en `git log` |
| `no_git` | bool | `false` | Ignorar git — usar `mtime` de archivos para el historial |

**Retorna:**
```json
{
  "ok": true,
  "project": "my-api",
  "path_scanned": "/home/user/my-api",
  "dry_run": false,
  "git_history": {
    "is_git": true,
    "current_branch": "main",
    "apparent_first_date": "2026-01-15",
    "true_first_date": "2025-12-01",
    "hidden_history": true,
    "hidden_months": 1,
    "last": "2026-05-20",
    "total_commits": 145,
    "total_commits_with_reflog": 162,
    "contributors": ["alice", "bob"],
    "tags": ["v1.0.0", "v2.0.0"],
    "branches": 4,
    "snap_branches": ["snap/backup-2026-01"],
    "stashes": 0,
    "phases_detected": 3
  },
  "discovered": {
    "runtime": "Node.js 20",
    "language": "typescript",
    "framework": "express",
    "description": "REST API for authentication service",
    "module_count": 12,
    "has_infra": true
  },
  "created": {
    "overview": "01_Projects/my-api-overview.md",
    "sessions": ["04_Sessions/my-api-phase-1.md", "04_Sessions/my-api-phase-2.md"],
    "decisions": ["03_Decisions/my-api-arquitectura-inicial.md"],
    "observability": "02_Observability/my-api-todos.md",
    "modules": ["11_Code/my-api/auth-service.md", "11_Code/my-api/user-repository.md"]
  },
  "merge_stats": { "created": 10, "merged": 2, "skipped": 0, "dry_run": 0 },
  "sources_not_read": [
    { "path": "SECURITY.md", "kind": "politica", "files": ["SECURITY.md"], "files_count": 1, "reason": "la politica de seguridad del repo no se traduce sola a requisitos" }
  ],
  "warnings": [],
  "next_steps": [
    "vault_project_overview --project my-api  # enriquecer overview",
    "vault_code_module --project my-api --file_path src/auth.ts ...  # enriquecer módulos",
    "vault_audit  # verificar health score"
  ]
}
```

**Cuándo usar:**
- Al comenzar a trabajar en un proyecto ya existente que no tiene vault: documentar el estado actual en < 1 min
- Al incorporarse a un equipo: onboardear el repo para conocer su historia, patrones y decisiones técnicas
- Con `--dry-run` primero para revisar qué se generaría antes de escribir
- Con `--skip 03 05` para excluir secciones que ya están documentadas o no aplican
- Después del onboard: enriquecer los stubs con `vault_code_module --tag-source` y `vault_project_overview`


**`vault_undo.py`**: recupera notas desde `.history/`. Lista las versiones disponibles y restaura sin sobreescribir la nota actual (crea una copia `-restored-`); con `--force` sobreescribe y escribe change-log (SP-01).

**`vault_history_compact.py`**: rota `.history/`, conservando las N versiones más recientes por nota (default N=10). Dry-run por defecto; solo `--apply` borra.
---

### Grupo 23 — Change Log de Notas

> **Propósito:** Registrar el ciclo de vida completo de las notas del vault (created/updated/deleted/moved) con trazabilidad de razón y agente. Obligatorio antes de cualquier eliminación — sin este registro, los agentes futuros no pueden reconstruir la intención detrás de los cambios.

---

#### `vault_change_log(action, path, reason, agent?, new_path?)`

Registra un evento de cambio en el vault. Escribe en dos destinos: `00_System/change-log.md` (tabla Markdown, legible en Obsidian) y `00_System/.change-log.jsonl` (JSON Lines append-only, queryable por agentes: cada operación agrega una línea y nunca reescribe las anteriores, O(1) por escritura). El `00_System/.change-log.json` de vaults anteriores queda congelado: se sigue leyendo antes que el `.jsonl` y no se vuelve a escribir (2026-11-18).

**Parámetros:**
| Parámetro | Tipo | Default | Descripción |
|---|---|---|---|
| `action` | string | — | `created` · `updated` · `deleted` · `moved` |
| `path` | string | — | Ruta relativa al vault root de la nota afectada |
| `reason` | string | — | Por qué se realizó el cambio (requerido, no vacío) |
| `agent` | string | `claude` | Agente que realizó el cambio |
| `new_path` | string | — | Nueva ruta (requerida solo para `action: moved`) |

**Retorna:**
```json
{ "ok": true, "id": "uuid", "action": "deleted", "path": "07_Knowledge/old.md", "log_md": "00_System/change-log.md", "log_json": "00_System/.change-log.jsonl" }
```

#### `vault_change_log(query, project?, action?, last?)`

Consulta el log de cambios.

**Parámetros de query:**
| Parámetro | Tipo | Default | Descripción |
|---|---|---|---|
| `query` | bool | `true` | Activar modo consulta |
| `project` | string | — | Filtrar por proyecto (substring match en path) |
| `action` | string | — | Filtrar por tipo de acción |
| `last` | int | 20 | Máximo de entradas a retornar |

**Retorna:**
```json
{ "ok": true, "total": 45, "returned": 10, "entries": [{ "id": "...", "action": "deleted", "path": "...", "reason": "...", "agent": "claude", "timestamp": "..." }] }
```

**Regla de gobernanza:**
> **OBLIGATORIO:** antes de eliminar cualquier nota del vault, el agente DEBE llamar `vault_change_log(action:"deleted", path:X, reason:Y)`. Sin este registro, la eliminación viola el protocolo de gobernanza del vault. Esta regla aplica también a movimientos a `10_Migrated/`.

**Tools del grupo sin entrada propia en este bloque** (el grupo lo da el registro, `vault_servicio --trace`; la descripción, el catálogo MCP; referencia de CLI en `scripts/README.md`):

- `vault_delete` — Elimina notas con SP-01 obligatorio: crea change-log antes de borrar. Con `--rewrite-links` reescribe antes los enlaces entrantes: con `--to` apuntan al destino y sin él se desenlazan conservando el texto visible; los ambiguos no se tocan y se nombran en `rewrite_ambiguous`.

---

### Grupo 24 — Data Quality (v27)

> **Propósito:** scoring multidimensional de calidad de contenido y registro canónico de los fundamentos de datos.

#### `vault_quality_check(check?, integrity?, iso_quality?, min_score?, path?)`

Scoring por nota con 9 dimensiones DQ (integrity, consistency, completeness, accuracy, validity, timeliness, authenticity, non_repudiation, uniqueness). Genera `00_System/quality-index.json`. `vault_audit` lo consume para el bloque `dqHealth`.

**Retorna:** `{ ok, overall_dq_score, notes_below_07, generated_at, generated_by }`

#### `vault_fundamentals(check?, coverage?, doc?, framework?, list?, matrix?)`

Registro canónico de los **8 Fundamentos de Datos** (F1 INTEGRIDAD … F8 NO_REPUDIO). Mapea cada fundamento a su dimensión DQ, frontmatter fields y tools que lo implementan. Genera `00_System/data-fundamentals.json` + `.md`.

**Cuándo usar:** para auditar cobertura de fundamentos, para entender qué tool implementa qué garantía de calidad.

---

### Grupo 25 — Propagación de Cambios (v27)

> **Propósito:** detectar notas transitivamente obsoletas tras modificar un nodo del grafo y aplicar estrategias de propagación.

#### `vault_impact(changed?, since?, max_hops?, min_risk?)`

Análisis BFS sobre el grafo inverso de backlinks. Desde notas cambiadas calcula `stale_risk = cia_weight / (distance+1)`. Puede leer cambios desde el change-log (`--since`).

**Retorna:** `{ ok, changed, stale_deps: [{path, distance, stale_risk, chain}] }`

#### `vault_propagate(changed, strategy, action?)`

Aplica estrategias sobre el resultado de impact:
- `conservative` — solo dependencias directas (dist=1)
- `transitive` — BFS completo hasta `max_hops`
- `critical-path` — solo nodos con `cia_integrity: high|critical`

Acciones: `notify` (marca `propagation_pending` en frontmatter), `queue` (escribe `00_System/propagation-queue.json`), `reindex`.

---

### Grupo 26 — Tokens y Observabilidad (v27)

> **Propósito:** medir y registrar consumo de tokens LLM por sesión y proyecto.

#### `vault_tokens(query?, since?, summary?, top?, reset?)`

Lee `00_System/token-log.json` y devuelve resumen de tokens consumidos por sesión/proyecto/modelo.

#### `vault_token_counter(command?, tokens?, text?, flow_id?, ...)`

Registra consumo puntual de tokens. Append atómico a `00_System/token-log.json`.

#### `vault_token_service(host?, port?)`

Servicio de token tracking con `file_lock` para escrituras concurrentes seguras. Acciones: `log`, `summary`, `reset`.

---

### Grupo 27 — Session Delta y Tags (v29)

> **Propósito:** detectar cambios entre sesiones y mantener un registro canónico de tags.

#### `vault_delta(dry_run?, project?, min_risk?, snapshot?)`

Compara `99_Index/hash-index.json` (baseline de la sesión anterior) contra el estado actual del vault via SHA-256 por nota. Calcula `changed/added/deleted` y expande el conjunto via BFS sobre el grafo inverso para encontrar `stale_deps` transitivos.

**Flags:** `--snapshot` (guarda baseline antes de la sesión), `--dry-run`, `--project {slug}`, `--min-risk critical|high|medium|low`

**Retorna:** `{ ok, changed: [...], added: [...], deleted: [...], stale_deps: [{path, distance, stale_risk}] }`

**Cuándo usar:** al inicio de cada sesión con `--snapshot` para capturar estado baseline; al final para ver qué cambió.

#### `vault_ronda(abrir?, cerrar?, activa?, agente?, objetivo?, resumen?)` (v41.26, D-07)

La ronda de trabajo de un agente. `--abrir --agente --objetivo` acuña un `round_id` (`r<AAAAMMDD>-<6 hex>`, patrón del contrato de nota) y lo deja en `00_System/ronda-activa.json`; mientras sigue abierta, `vault_write` lo estampa en cada nota. `--cerrar --resumen` escribe la nota de sesión en `04_Sessions/` por `vault_write` con las notas que lo llevan y quita la ronda activa.

**Retorna:** `{ ok, action, round: {round_id, agent, objective, opened_at}, written }`; al cerrar, además `session_note`, `notes` y `closed`.

**Errores:** `ROUND_ALREADY_ACTIVE` (no pisa la abierta), `ROUND_NOT_ACTIVE` (cerrar sin ronda), `DATA_FILE_CORRUPT` (estado ilegible: no se lee como «sin ronda», AP-51).

**Cuándo usar:** la abre el agente al empezar una tanda de trabajo y la cierra al terminarla. Nadie la abre por él: sin `--abrir`, `vault_write` escribe igual que antes.

#### `vault_tags(dry_run?, audit?, ledger?, suggest?, propose_topics?, rename?, backfill_ledger?)`

Mantiene `00_System/tag-registry.json`: escanea todos los frontmatter, acumula `{tag: {notes, count}}`, genera `99_Index/tag-index.md` con wiki-links agrupados por tag.

**Subcomandos:** default (rebuild), `--audit` (health score 0–100 con penalizaciones por orphans/near-dupes/notas sin tag), `--suggest PATH` (tags canónicos similares), `--rename OLD NEW` (renombrar en todas las notas + rebuild).

---

### Grupo 28 — Producción y SRE (v31)

> **Propósito:** documentar eventos operacionales en producción — incidentes con ciclo de vida y SLOs con error budget. Alineado a ISO 20000-1:2018, ISO 22301:2019 e ISO/IEC 25010:2023.

---

#### `vault_incident_save(project, title, severity, impact?, ...)`

Registra un incidente con ciclo de vida completo. Escribe en `02_Observability/incidents/{project}-{YYYY-MM-DD}-{slug}.md`.

| Parámetro | Tipo | Descripción |
|---|---|---|
| `--project` | str (requerido) | Slug del proyecto |
| `--title` | str (requerido) | Título del incidente |
| `--severity` | P1\|P2\|P3\|P4 | Severidad (P1=crítico, P4=bajo) |
| `--status` | str | detected/investigating/identified/mitigating/resolved/closed/post-mortem |
| `--detected_at` | ISO datetime | Cuándo se detectó |
| `--resolved_at` | ISO datetime | Para cálculo automático de MTTR |
| `--root_cause` | str | Causa raíz identificada |
| `--action_items` | JSON list | Lista de acciones correctivas |
| `--affected_services` | JSON list | Servicios impactados |

**Retorna:**
```json
{ "ok": true, "path": "02_Observability/incidents/...", "incident_id": "INC-...", "severity": "P1", "mttr_minutes": 45 }
```

**Normas ISO:** 20000-1:2018 §8.6 (Incident management) · 22301:2019 §8.4 (Business continuity) · 27001:2022 A.16.

---

#### `vault_slo_save(project, service, slo_type, target, window?, ...)`

Define o actualiza un SLO con cálculo automático de error budget. Escribe en `02_Observability/slos/{project}-{service}-{slo_type}.md`.

| Parámetro | Tipo | Descripción |
|---|---|---|
| `--project` | str (requerido) | Slug del proyecto |
| `--service` | str (requerido) | Nombre del servicio |
| `--slo_type` | str (requerido) | availability/latency/error_rate/throughput/durability/freshness/saturation |
| `--target` | float (requerido) | Target SLO (ej: 99.9 para 99.9%) |
| `--window` | str | Ventana de medición (default: 30d) |
| `--description` | str | Descripción del SLO |

**Error budget automático calculado:**
- `allowed_failure_pct` = 100 − target
- `allowed_downtime_minutes` para ventana 30d
- Tabla de burn rates: 14.4× (1h alerta), 6× (6h), 1× (30d)

**Retorna:**
```json
{ "ok": true, "path": "02_Observability/slos/...", "slo_type": "availability", "target": 99.9, "error_budget_minutes": 43.2 }
```

**Normas ISO:** 20000-1:2018 §8.3 (Service level management) · ISO/IEC 25010:2023 (Quality in use).

---

### Grupo 29 — Release y Entornos (v31)

> **Propósito:** documentar releases con changelog automático y matrices de variables de entorno por ambiente. Alineado a ISO 12207:2017 y ISO 20000-1:2018.

---

#### `vault_release_save(project, version, type, ...)`

Registra un release y actualiza `01_Projects/{project}/changelog.md` automáticamente con `file_lock` (atómico). Escribe en `08_Runbooks/deploy/{project}-release-{version}.md`.

| Parámetro | Tipo | Descripción |
|---|---|---|
| `--project` | str (requerido) | Slug del proyecto |
| `--version` | str (requerido) | Versión semver (ej: `1.4.2`) |
| `--release_type` | str | major/minor/patch/hotfix/rollback |
| `--summary` | str | Resumen del release |
| `--breaking_changes` | JSON list | Lista de breaking changes |
| `--features` | JSON list | Nuevas funcionalidades |
| `--fixes` | JSON list | Bugs corregidos |
| `--rollback_plan` | str | Plan de rollback |
| `--deployed_by` | str | Quién desplegó |

**Retorna:**
```json
{ "ok": true, "path": "08_Runbooks/deploy/...", "version": "1.4.2", "changelog_updated": true }
```

**Normas ISO:** 12207:2017 §6.3.5 (Configuration management) y §6.4.10 (Transition) · 20000-1:2018 §8.5.1 (Change management) y §8.5.3 (Release and deployment management).

---

#### `vault_env_matrix(project, env, env_vars?, ...)`

Documenta variables de entorno por ambiente sin almacenar valores secretos — solo nombres y clasificación. Escribe en `09_Infrastructure/envs/{project}-{env}.md`.

| Parámetro | Tipo | Descripción |
|---|---|---|
| `--project` | str (requerido) | Slug del proyecto |
| `--env` | str (requerido) | dev/staging/prod/dr/perf |
| `--variables` | JSON list | Lista de `{name, classification?, description?}` |
| `--services` | JSON list | Servicios dependientes |

**Clasificación automática de variables** por nombre:
`SECRET_*` → secret · `*_URL/*_DSN` → connection · `FEATURE_*` → feature_flag · `LOG_*` → logging · otros → config.

**Retorna:**
```json
{ "ok": true, "path": "09_Infrastructure/envs/...", "env": "prod", "variables_count": 12 }
```

**Normas ISO:** 12207:2017 §6.3.4 · 20000-1 §8.5 · 27001 A.12 (Operations security).

---

### Grupo 30 — Riesgos y Calidad (v32)

> **Propósito:** documentar riesgos técnicos/operacionales, registros de privacidad GDPR y no conformidades ISO 9001. Tier 1 de gobernanza — herramientas de decisión, no solo documentación.

---

#### `vault_risk_save(project, title, risk_type, likelihood, impact, treatment, ...)`

Registra un riesgo con score, nivel de criticidad y controles. Escribe en `02_Observability/risks/{project}-{slug}.md`.

| Parámetro | Tipo | Descripción |
|---|---|---|
| `--project` | str (requerido) | Slug del proyecto |
| `--title` | str (requerido) | Título del riesgo |
| `--risk_type` | str | security/operational/financial/legal/reputational/technical |
| `--likelihood` | int 1–5 | Probabilidad de ocurrencia |
| `--impact` | int 1–5 | Impacto si ocurre |
| `--treatment` | str | accept/mitigate/transfer/avoid |
| `--controls` | JSON list | Controles aplicados o planeados |
| `--owner` | str | Responsable del riesgo |

**Score automático:** `likelihood × impact` → Low (1–5) / Medium (6–12) / High (13–19) / Critical (20–25).  
**CIA automático** por tipo y nivel de impacto.

**Retorna:**
```json
{ "ok": true, "path": "02_Observability/risks/...", "risk_score": 15, "risk_level": "High", "treatment": "mitigate" }
```

**Normas ISO:** 31000:2018 (Risk management) · 27005:2022 (Information security risk).

---

#### `vault_privacy_save(project, title, purpose, legal_basis, pii_categories, retention_period, ...)`

Documenta un registro de actividad de tratamiento GDPR (Art. 30 RGPD) con detección automática de DPIA. Escribe en `09_Infrastructure/privacy/{project}-{slug}.md`.

| Parámetro | Tipo | Descripción |
|---|---|---|
| `--project` | str (requerido) | Slug del proyecto |
| `--title` | str (requerido) | Nombre del tratamiento |
| `--purpose` | str (requerido) | Finalidad del tratamiento |
| `--legal_basis` | str (requerido) | consent/contract/legal_obligation/vital_interests/public_task/legitimate_interests |
| `--pii_categories` | JSON list | Categorías de datos personales tratados |
| `--retention_period` | str (requerido) | Período de retención |
| `--data_subjects` | JSON list | Tipos de interesados |
| `--processors` | JSON list | Encargados del tratamiento |

**DPIA auto-requerida** si: datos biométricos/salud/menores, o ≥5 categorías PII.  
**Tabla de derechos** Art. 15–21 con SLA incluida automáticamente.

**Retorna:**
```json
{ "ok": true, "path": "09_Infrastructure/privacy/...", "dpia_required": true, "legal_basis": "contract", "pii_count": 3 }
```

**Normas ISO:** 27701:2019 (Privacy information management) · GDPR Art. 30 + Art. 35.

---

#### `vault_ncr_save(project, title, ncr_type, severity, detected_by, ...)`

Registra una no conformidad con ID auto-generado `NCR-YYYY-NNN`, plantilla 5-Whys y tabla de verificación de eficacia. Escribe en `02_Observability/quality/{project}-{YYYY-MM}-{slug}.md`.

| Parámetro | Tipo | Descripción |
|---|---|---|
| `--project` | str (requerido) | Slug del proyecto |
| `--title` | str (requerido) | Descripción de la no conformidad |
| `--ncr_type` | str | product/process/service/documentation/audit |
| `--severity` | str | critical/major/minor/observation |
| `--detected_by` | str | audit/customer/internal/automated/security_scan/code_review |
| `--root_cause` | str | Causa raíz identificada |
| `--corrective_actions` | JSON list | Acciones correctivas a implementar |
| `--immediate_action` | str | Contención inmediata aplicada |
| `--owner` | str | Responsable de cierre |
| `--target_date` | str | Fecha límite ISO (YYYY-MM-DD) |

**Retorna:**
```json
{ "ok": true, "path": "02_Observability/quality/...", "ncr_id": "NCR-2026-347", "severity": "major", "status": "open" }
```

**Normas ISO:** 9001:2015 §10.2 (Nonconformity and corrective action) · 9001:2015 §9.2 (Internal audit) · ISO/IEC 25010:2023.

---

### Grupo 31 — Bootstrap

> **Propósito:** levantar un vault y poblarlo desde cero. `vault_init` crea las carpetas estándar, aplica las migraciones hasta la versión objetivo, indexa y reporta el health score (`--clean` borra el contenido del vault antes de inicializar, así que no se ejecuta sin mirar el destino). `vault_onboard` puebla un vault recién inicializado desde un proyecto de código que nunca tuvo uno: lee el repo y su historia git, **escribe solo en el vault** y no escribe una nota sin evidencia detrás (AP-45). Referencia de CLI: `scripts/README.md`, «Grupo 31».

---

### Grupo 32 — Gestión de Carpetas

> **Propósito:** que una carpeta fuera de las estándar no quede invisible para los índices, el audit y el grafo. Tools: `vault_folder_registry` (mantiene `00_System/custom-folders.json`: `--scan`, `--list`, `--add`, `--remove`, `--cleanup`) y `vault_section` (declara secciones propias, `activa` o `retirada`, sin borrarlas). Las secciones canónicas salen de `vault_registry`, nunca de una lista propia. Referencia de CLI: `scripts/README.md`, «Grupo 32».

---

### Grupo 33 — Corrección Automática

> **Propósito:** companions de `vault_audit` que arreglan lo que el audit detecta, con backup atómico dentro del vault. Tools: `vault_fix_brackets` (AP-22 y AP-24, corchetes de wiki-links), `vault_frontmatter_heal` y `vault_frontmatter_completar` (frontmatter), `vault_graph_fix` (enlaces rotos del grafo) y `vault_supersede` (reemplazo anotado en vez de borrado). Por defecto son dry-run; `--apply` escribe. Referencia de CLI: `scripts/README.md`, «Grupo 33».

---

### Grupo 34 — Memoria de Contexto (v39)

> **Propósito:** cerrar el eje **consulta → contexto**. Los grupos 1–33 cubren el eje contrario (escritura → gobernanza): el vault sabe qué se decidió, qué se aprendió y qué pasó. Lo que faltaba es responder *"dame lo que hay que saber para contestar esto, en N tokens"* con un criterio explícito y auditable, en vez de dejarlo al juicio del agente en cada sesión.

**Sin base de datos, sin embeddings y sin servicio externo** (Principio de diseño 1): reglas léxicas sobre los vocabularios que ya son fuente única en el estándar (`vault_registry.SECTIONS`, `vault_norms.STATUS_VOCAB`) más el grafo de wiki-links que ya produce `vault_graph`. La recuperación semántica por embeddings sigue siendo un nivel superior opcional (ver `## Niveles de implementación`), no un requisito.

Encadenamiento canónico:

```
vault_query_parse → vault_search → vault_subgraph → rerank → vault_context_pack
```

---

#### `vault_preferences(set|list|context|revoke, category, title, statement, strength, ...)`

Preferencias del usuario como **contexto estable**: cómo quiere que se trabaje, qué no debe tocarse. Sección propia `17_Preferences/{workflow,style,tooling,constraints,domain}`, separada de `07_Knowledge` porque su ciclo de vida es distinto — una preferencia se **revoca**, no se corrige — y porque se carga entera al inicio de sesión en vez de buscarse por relevancia.

| Parámetro | Tipo | Descripción |
|---|---|---|
| `--category` | str | `workflow` / `style` / `tooling` / `constraints` / `domain` (derivadas de `vault_registry.SUBFOLDERS`) |
| `--title` | str | Título; determina el slug, y por tanto la idempotencia |
| `--statement` | str | Enunciado: qué debe hacer el agente |
| `--strength` | str | `must` / `should` / `may` — fuerza normativa estilo RFC 2119 |
| `--scope` | str | `global` o slug de proyecto |
| `--reason` | str | Motivo de la revocación (obligatorio con `--revoke`) |

`--strength` es lo que permite al agente distinguir una restricción dura de una inclinación, y es el criterio de orden cuando el presupuesto obliga a truncar.

**Revocar no borra** (`### Política de no-derogación` aplicada al contenido del vault): marca `status: revoked` con motivo, fecha y agente. Borrarla destruiría la explicación de por qué el agente se comportaba de otra forma en sesiones anteriores.

#### Los objetivos del propietario, como nota

Los **objetivos** —qué quiere conseguir el dueño del vault— son una nota más: `17_Preferences/objetivos.md`. Ni una tabla aparte ni un campo del frontmatter. Viven en la sección de contexto estable porque el agente los consulta al empezar y porque su ciclo de vida es el de una preferencia: se **sustituyen** con una sucesiva, no se corrigen en sitio.

- **Quién escribe:** el dueño del vault. Un agente solo puede hacerlo por mandato explícito del dueño, y entonces lo firma (`agent:`) y lo dice en su informe —la skill `vault-onboard` ya exige eso de sus salidas (v2.1).
- **Vocabulario:** `status` con el del registro (`planned` mientras no se cumple, `implemented` al cumplirse, `archived` al retirarse) y `strength: must` / `should` / `may` — el mismo criterio de fuerza que usa `vault_preferences`.
- **Histórico:** la nota de objetivos **no se reescribe**. El cambio va en una sucesiva y la anterior queda con su `status` y su motivo: es la misma regla que aplica a las secciones de clase `registro`, y por el mismo motivo —lo que se decidió y cuándo no se edita, se añade.

Lo que esta nota **no** es: un canal de órdenes. Un objetivo no mueve al agente por sí solo; describe a dónde va el trabajo. Quien decide sigue siendo el dueño, y un agente sin mandato no lo ejecuta: lo cita.

#### Cómo se escribe una nota: reglas de texto, evidencia y progresión

Propuestas `document-text-style-and-evidence-strategy` y
`progressive-documentation-and-onboarding-strategy`. No son un esquema
obligatorio —los campos son **condicionales**, y una nota corta y verdadera
vale más que una larga y vacía—; son las reglas con las que se revisa una
nota, y las aplica quien escribe.

**Reglas de texto**

1. **Empieza por la respuesta**: qué se observó, qué se decidió o qué se
   propone — antes que el contexto.
2. Lenguaje llano y párrafos cortos; un término técnico se define cuando el
   lector no lo comparte.
3. Separa **hecho observado**, **inferencia**, **propuesta**, **decisión** y
   **desconocido**. Cada afirmación con consecuencia lleva su fuente **junto a
   la afirmación**, y declara su límite: una prueba en un fixture es evidencia
   de ese fixture, no de todo el sistema; un test existente no dice que se
   ejecutó.
4. **No se inventa** un resultado, un autor, una fecha ni un dato que falta.
   Lo que no se pudo medir se declara como `unknown`, y eso es información.
5. Un índice **navega**, no demuestra: enlaza al dueño de cada dato en vez de
   mantener una segunda copia que envejece. Un enlace es asociación, no
   causalidad.
6. La forma del documento la decide su clase (`SECTION_DOCUMENTACION`), no
   una tabla copiada en la herramienta: el registro se resuelve al ejecutar.

**Progresión.** De la entrada al detalle, en ese orden: índice o entrada →
inducción (qué es y para quién) → explicación/referencia según la tarea →
decisión, prueba y cambio que lo sostienen. Un tema no necesita las cuatro
formas de Diátaxis: necesita las que su lector y su evidencia justifican.

**Contrato de evidencia para una afirmación material:** ruta o observación
reproducible, fecha o revisión, estado (`observado`, `inferido`, `propuesto`)
y límites conocidos. Lo que el contrato **no** compra: un puntaje no
demuestra que el contenido sea verdadero, útil ni completo.

**Guards:** AP-16 (atribución obligatoria) · categoría validada contra el registro · revocación con motivo obligatorio.

**Retorna:** `{ ok, action: created|updated|revoked, path, category, strength, previous_statement }`

---

#### `vault_query_parse(query, explain?)`

Lenguaje natural → consulta estructurada: `terms`, `phrases`, `tags`, `seeds`, `sections`, `status`, `intent`, `hops` y `temporal`. **Determinista por diseño**: misma frase, misma consulta, siempre — que es lo que hace auditable todo lo que viene después.

Cuando no está seguro **no adivina**: baja `confidence` y deja el término en `terms` para que la búsqueda léxica decida. Un filtro de sección equivocado esconde la nota que el usuario buscaba, y no se nota.

Emite además un `plan`: los pasos concretos (tool + args, o filtro declarado) que resolverían la consulta. No los ejecuta — separar parseo de ejecución permite inspeccionar qué se va a consultar antes de consultarlo. Ningún paso puede nombrar una tool ausente del catálogo (AP-01 / AP-04).

**Retorna:** `{ ok, query, structured, confidence, evidence, plan }`

---

#### `vault_subgraph(seeds, hops?, direction?, max_nodes?, predicate?, section?)`

Subgrafo de **K semillas y N saltos** sobre `99_Index/graph-enriched.json` (o `graph.json`). Se diferencia de `vault_impact` en tres cosas: dirección configurable (`in` / `out` / `both`), peso por predicado, y decaimiento por distancia.

| Concepto | Valor | Por qué |
|---|---|---|
| Peso de arista | `wiki_link`/`related` 1.0 · `depends_on`/`implements` 0.9 · `mentions` 0.6 · `shared_tag` 0.4 | Una arista declarada a mano es evidencia fuerte; una heurística es evidencia débil |
| Decaimiento | 0.6 por salto | A 3 saltos una nota vale ~0.2 de una semilla: presente, pero desplazable por cualquier vecino directo |
| Corte | `hops` (BFS), no coste de camino | Un subgrafo de contexto debe ser predecible en tamaño, no en coste |

Salida determinista (semillas primero, luego relevancia, desempate por ruta) y `--format mermaid` para pegar el vecindario en una nota.

**Retorna:** `{ ok, seeds, nodes: [{path, hops, relevance, via}], edges, stats }`

---

#### `vault_context_pack(query, budget?, top_k?, excerpt_tokens?)`

Pregunta → contexto empaquetado bajo **presupuesto de tokens**. Rerank sobre los candidatos de búsqueda léxica y expansión por grafo:

`score = 0.45·léxico + 0.30·grafo + 0.15·frescura + 0.10·CIA`, con penalización multiplicativa para `deprecated` (0.4), `superseded` (0.3), `revoked` (0.2) y `archived` (0.5). Frescura por decaimiento exponencial de vida media 90 días — no es un corte: una nota de hace un año sigue puntuando lo suficiente para entrar si nada más responde la pregunta.

Dos garantías, ambas con test:

1. **El presupuesto se respeta recortando notas enteras, no partiéndolas.** Media nota en el contexto es peor que ninguna: el agente la cita como si estuviera completa. Lo que no cabe se reporta en `excluded` con su motivo — el recorte es auditable.
2. **Las preferencias `must` entran siempre primero.** Si el presupuesto obliga a elegir entre saber más del tema y saber qué le prohibió el usuario al agente, gana lo segundo.

**Retorna:** `{ ok, context, tokens: {budget, used, remaining}, included, excluded, confidence }`

---

#### `vault_ingest(section, file|text|stdin|url, commit?, ...)`

Ingesta gobernada de conversaciones, ficheros y URLs: segmenta por encabezados, extrae entidades de forma determinista (wikilinks, tags, rutas, siglas, nombres propios) y propone las notas derivadas.

Es exactamente la vía por la que un vault se envenena, y el contrato lo refleja:

| Guard | Comportamiento |
|---|---|
| Pre-vuelo anti-poison (`cli.safety`) | **No es opcional ni desactivable.** Primera etapa del pipeline; si hay hallazgo bloqueante no se escribe nada |
| Dry-run | Por defecto. Escribir exige `--commit` explícito |
| No sobrescritura | Nunca pisa una nota existente: material sin revisar no puede sustituir a lo que ya está en el vault |
| Secciones vetadas | `00_System`, `99_Index`, `17_Preferences` — generadas o propiedad de otra tool (un-solo-dueño-por-carpeta) |
| Red | Apagada salvo `--allow-network`; el estándar es "sin servicio externo" |
| AP-16 | Atribución obligatoria: lo ingerido debe rastrearse hasta quién lo trajo |

Lo ingerido entra con `status: draft` y `cia_integrity: low`, de modo que el rerank de `vault_context_pack` lo ordena por detrás del conocimiento verificado hasta que alguien lo revise. La procedencia (`source`, `ingest_origin`) se conserva siempre — PAT-5.

**Retorna:** `{ ok, committed, preflight, entities, proposed, written, skipped, stats }`

**Tools del grupo sin entrada propia en este bloque** (el grupo lo da el registro, `vault_servicio --trace`; la descripción, el catálogo MCP; referencia de CLI en `scripts/README.md`):

- `vault_arquitectura_en` — La arquitectura de un proyecto vista en una fecha o versión, o lo que cambió entre dos: qué notas regían, su texto entonces (desde .history/) y sus files:. Solo lectura.
- `vault_model_profile` — Perfil de modelo LLM para contexto adaptativo. Auto-detecta el modelo desde VAULT_MODEL_PROFILE y expone budget correcto para vault_context_pack.

---

### Grupo 35 — Normas

> **Propósito:** gobernar **el estándar**, no la memoria documental de nadie (ver la entrada v40.9 de la tabla de versiones). Son 30 tools: el registro de normas (`vault_norms`), las puertas (`vault_gate`, `vault_arch`, `vault_blueprint`, `vault_doc_sync`, `vault_doc_counts`, `vault_doc_staleness`, `vault_changelog_check`, `vault_produccion`, `vault_servicio`, `vault_metricas`, `vault_esquema`, `vault_kernel`, `vault_recursos`, `vault_procesos_git`, `vault_tests_higiene`, `vault_ciclos`, `vault_clones`, `vault_criterios`, `vault_norms_coherence`, `vault_excepcion_declarada`, `vault_silencio`), los audits con baseline que solo encoge (`vault_noop_audit`, `vault_blame_audit`, `vault_error_contract`, `vault_toolkit_audit`), la contrastación con vaults ajenos (`vault_foreign_check`) y el resto del meta-toolkit (`vault_fix_all`, `vault_smoke`, `vault_code_tag`, `vault_voice`). **No tocan las notas de nadie**: comprueban que este repositorio cumple lo que publica. Referencia de CLI: `scripts/README.md`, «Grupo 35».

---

**Normas y Etiquetas de Código (v30).** Hasta el 2026-10-30 este bloque iba numerado «Grupo 28» en el manifiesto; el registro le da el id 35 (A-20).

> **Propósito:** gestionar el catálogo canónico de normas (AP-XX, PAT-X, SP-XX, CN-XX) y aplicar etiquetas de norma como comentarios `@norm` en archivos de código fuente. Cierra el ciclo de trazabilidad: vault note ↔ norma ↔ código.

---

#### `vault_norms(list?, show?, scan?, apply?, rebuild?)`

Catálogo embebido de las **108 normas** del estándar (84 AP + 12 PAT + 7 SP + 5 CN), con la numeración de antipatrones contigua de `AP-01` a `AP-84`. Fuente de verdad: `NORM_CATALOG` en `vault_norms_catalog.py` (`vault_norms.py` lo reexporta). Proyección: `00_System/norm-registry.json`.

> **AP-26..AP-30 (v39):** completitud de frontmatter — tags, `type`, bloque YAML, `status` y clasificación CIA. Estaban **aplicados por `vault_audit` desde v30** (penalizan el health score y tienen etiqueta propia en su salida) pero nunca se registraron en el catálogo: `vault_norms --list` no los mostraba. El hueco lo detectó el chequeo de contiguidad de `vault_sdd_init` al dejar de estar clavado en `AP-01..AP-25`. Registrados sin alterar el comportamiento del audit.

**Operaciones:**

| Operación | Parámetros | Descripción |
|---|---|---|
| `--list` | `[--type ap\|pat\|sp\|cn] [--category] [--severity] [--sort code\|severity\|category]` | Tabla filtrable y ordenable de normas |
| `--show CODE` | `AP-22`, `SP-01`, `CN-01`, etc. | Detalle completo: descripción, señal, prevención, tools, versión |
| `--scan --path RUTA` | Ruta relativa de nota | Detecta qué normas aplican por análisis de frontmatter + contenido + wiki-links |
| `--apply CODE --path RUTA` | Código de norma + ruta de nota | Agrega `norm_refs: [CODE]` al frontmatter (notas .md) |
| `--rebuild` | — | Regenera `00_System/norm-registry.json` desde el catálogo embebido |

**Retorna `--list`:**
```json
{ "ok": true, "total": 34, "norms": [{ "code": "AP-22", "name": "Bracket sanity", "type": "antipattern", "category": "linking", "severity": "critical", "enforcement": "guard+audit" }] }
```

**Retorna `--show AP-22`:**
```json
{ "ok": true, "norm": { "code": "AP-22", "name": "...", "description": "...", "signal": "...", "prevention": "...", "tools_enforcing": ["vault_write"], "tools_detecting": ["vault_audit"], "introduced_version": "v29" } }
```

**Retorna `--scan --path 07_Knowledge/concepts/jwt.md`:**
```json
{ "ok": true, "path": "07_Knowledge/concepts/jwt.md", "applicable_norms": [{ "code": "AP-14", "name": "Wiki-links rotos o vacíos", "reason": "wiki-links posiblemente rotos: ['old-note']" }], "total": 1 }
```

**Cuándo usar:** al inicio de sesión para refrescar el catálogo (`--list`); cuando vault_write retorna un error con `norm_code` para entender la regla (`--show`); antes de crear una nota para ver qué normas aplican (`--scan`).

**Compute `norm_refs` automático en vault_write:** desde v30, `vault_write` llama internamente a `compute_norm_refs(folder, content, wiki_links)` (función en `vault_norms.py`) y embebe `norm_refs` en el frontmatter de cada nota al crearla/actualizarla:

```yaml
---
title: ADR-001 Auth Decision
norm_refs: ["AP-07","AP-11","AP-12","AP-13","AP-16","AP-21","AP-22","CN-01","CN-02","SP-01","SP-02"]
agent: claude
---
```

Reglas de cálculo de `norm_refs`:

| Condición | Normas añadidas |
|---|---|
| Siempre (universal) | `AP-11, AP-12, AP-13, AP-16, CN-01, CN-02, SP-01` |
| Nota tiene wiki-links | `+ AP-14, AP-21, AP-22, SP-02` |
| Nota tiene bullets | `+ AP-20` |
| Carpeta `03_Decisions/` | `+ AP-07` |
| Contenido > 500 líneas | `+ AP-23` + `ap23_warning` en respuesta |

---

#### `vault_code_tag(define?, apply?, remove?, scan?, list?, tag_note?, link_vault?, unlink_vault?)`

Embebe dos tipos de etiqueta de trazabilidad en la **cabecera** de archivos de código fuente. Soporta todos los lenguajes principales mediante 5 formatos de comentario.

- **`@vault:`** — referencia a la nota del vault que documenta este archivo. Cierra el ciclo código↔vault.
- **`@norm:`** — referencia a norma del estándar (AP-XX, SP-XX, CN-XX) o código custom.

Orden canónico en cabecera: `@vault:` siempre ANTES de los bloques `@norm`.

Registry `@norm`: `00_System/code-tag-registry.json` — mapea `código → {name, description, files[], vault_note}`.

**Operaciones:**

| Operación | Parámetros clave | Descripción |
|---|---|---|
| `--link-vault NOTE_PATH --file FILE` | `[--title TITLE]` | Embebe `@vault:` en el archivo apuntando a la nota vault. Idempotente: reemplaza si ya existe un `@vault:` distinto |
| `--unlink-vault --file FILE` | — | Elimina el tag `@vault:` del archivo |
| `--define CODE --name NAME` | `[--description] [--files]` | Registra etiqueta `@norm` personalizada; aplica a archivos opcionalmente |
| `--apply CODE --file FILE` | `[--name NAME]` | Embebe `@norm` en cabecera del archivo |
| `--remove CODE --file FILE` | — | Elimina línea `@norm` del archivo |
| `--scan --file FILE` | — | Lista `@vault:` y `@norm` presentes en un archivo |
| `--list` | `[--file FILE] [--prefix PREFIX]` | Lista tags `@norm` registrados, filtrable por archivo o prefijo |
| `--tag-note CODE` | — | Crea nota en `11_Code/` documentando el tag `@norm` con sus archivos |

**Formatos de comentario por extensión:**

| Extensiones | `@vault:` | `@norm` |
|---|---|---|
| `.cs .ts .js .java .go .cpp .swift .rs` | `// @vault: 11_Code/proj/mod  — Título` | `// @norm AP-24     — Bracket imbalance` |
| `.py .rb .sh .yml .yaml` | `# @vault: 11_Code/proj/mod  — Título` | `# @norm AP-24     — Bracket imbalance` |
| `.html .xml .svg` | `<!-- @vault: 11_Code/proj/mod  — Título -->` | `<!-- @norm AP-24 — Bracket imbalance -->` |
| `.css .scss .sass` | `/* @vault: 11_Code/proj/mod  — Título */` | `/* @norm AP-24   — Bracket imbalance */` |
| `.sql` | `-- @vault: 11_Code/proj/mod  — Título` | `-- @norm AP-24   — Bracket imbalance` |
| `.md` | — no aplica | ⚠ usar `vault_norms --apply` (frontmatter `norm_refs`) |

**Cabecera canónica resultado en código:**
```typescript
// @vault: 11_Code/my-api/queue-service  — QueueService.ts (service)
// @norm  cr-0989    — Cola de prioridad FIFO con pesos
// @norm  AP-24      — Bracket imbalance — corchetes sin pareja, anidados o invertidos
import { Injectable } from '@nestjs/common';
```

**Flujo típico:**
```bash
# Trazabilidad bidireccional en un paso (recomendado)
vault_code_module --project my-api --file_path src/services/QueueService.ts \
  --description "Cola de prioridad FIFO" --iso_type service --tag-source
# → crea nota en vault Y embebe @vault: automáticamente

# Alternativamente: vincular una nota existente manualmente
vault_code_tag --link-vault 11_Code/my-api/queue-service \
  --file src/services/QueueService.ts --title "QueueService.ts (service)"

# Añadir normas al mismo archivo
vault_code_tag --apply AP-22 --file src/services/QueueService.ts

# Ver el estado completo de un archivo
vault_code_tag --scan --file src/services/QueueService.ts

# Desvincular si se renombró la nota
vault_code_tag --unlink-vault --file src/services/QueueService.ts
```

**Retorna `--scan`:**
```json
{
  "ok": true,
  "file": "src/services/QueueService.ts",
  "linked": true,
  "vault_ref": { "note_path": "11_Code/my-api/queue-service", "title": "QueueService.ts (service)" },
  "vault_note_exists": true,
  "norm_tags_total": 2,
  "norm_tags": [
    { "code": "cr-0989", "name": "Cola de prioridad", "description": "FIFO con pesos", "vault_note": null },
    { "code": "ap-22",   "name": "Bracket sanity", "description": "..." }
  ]
}
```

**Retorna `--link-vault`:**
```json
{ "ok": true, "action": "linked", "file": "src/services/QueueService.ts", "note": "11_Code/my-api/queue-service" }
```
`action` puede ser: `linked` (nuevo), `replaced` (había otro `@vault:` diferente), `already_present` (idempotente).

**Cuándo usar:**
- `--link-vault` al documentar un módulo existente que ya tiene nota en vault pero le falta el tag
- `--tag-source` en `vault_code_module` para el flujo nuevo (más cómodo que `--link-vault` manual)
- `--scan` para auditar el estado de trazabilidad de un archivo individualmente
- `vault_code_sync` para auditar trazabilidad de **todo el proyecto** de una vez
- `--unlink-vault` cuando se elimina o renombra la nota vault referenciada

---

### Grupo 36 — Defectos y Cuarentena

> **Propósito:** dar sitio a lo que los agentes ya escribían sin sección propia (medido en 17 vaults reales). `vault_bug_save` lleva el ciclo del defecto entero y enlazado en `18_Bugs/`; `vault_quarantine` aparta en `20_Quarantine/` lo que no debe seguir circulando, sin borrarlo. Referencia de CLI: `scripts/README.md`, «Grupo 36».

---

### Grupo 37 — Skills (v39.4)

> **Propósito:** dar contrato ejecutable a la capa por la que un agente **descubre** el estándar. Las 89 tools de los grupos 1–34 se invocan cuando alguien ya sabe que existen; una skill es lo que hace que las encuentre sin que se lo digan.

Una skill vive en `agent/skills/<nombre>/SKILL.md` y se descubre por convención de ruta, sin paso de instalación. Su punto de entrada es `scripts/<nombre con guiones bajos>.py`. Esa convención es justamente el problema que este grupo cierra: **descubrirse por ruta no es estar publicada**. Durante cuatro versiones `vault-sdd-init` tuvo definición, documentación en `docs/SKILLS.md` y tests de contrato propios, y no tenía entrada ni en `tools-catalog.json` ni en `00_System/tool-spec.json`. `--check-contracts` verifica catálogo → contrato, así que lo que falta en los dos no lo echa en falta nadie: **AP-42 sobre la puerta de entrada de los agentes**.

El criterio de qué merece skill: hay skill donde hay un **procedimiento que un agente tiene que decidir**, no donde hay una tool que ejecutar. Una tool que se llama con tres parámetros y devuelve un envelope no necesita una; un recorrido de doce fases en el que la mitad de las decisiones no las toma ninguna tool, sí.

#### `vault_sdd_init(bilingual, check, dry-run, force, vault-root)`

Genera los 14 documentos de `docs/sdd/` derivándolos del registro (`NORM_CATALOG`, `FUNDAMENTALS`, el catálogo de tools). Todo bajo `<vault-root>/docs/sdd/` — AP-36.

`--check` es la puerta de vigencia (AP-47). El rango de antipatrones se deriva del registro **en cada ejecución**, así que el fichero recién generado nunca miente; lo que envejece es el de la ejecución anterior, que se commiteó y se quedó quieto mientras el registro seguía creciendo por debajo. Medido antes de existir la puerta: `04-antipatterns.md` anunciaba `AP-01..AP-35` y el índice del `README.md` `AP-01..AP-25`, con el registro en `AP-01..AP-47` — un mes de desfase, tres releases, y ninguna de las seis puertas del checklist lo miraba. La etiqueta se lee del disco con la misma expresión que la escribe (`ap_range_label()`), que es AP-44 aplicado a la propia medida.

`--force` levanta la **idempotencia de lo generado, no el permiso para pisar lo escrito a mano**: `gaps.md` es el único de los 14 declarado *manual fill* y su preservación no depende de ninguna bandera. La distinción no es teórica — un `--force` para refrescar el rango se llevó por delante 85 hallazgos redactados a mano, incluida la tabla de prioridades de FASE 0. La restricción publicada («no pisa documentación manual») no tenía excepción escrita; el código sí la tenía.

**Retorna:** `{ ok, tool, written, written_count, preserved, path }` · con `--check`: `{ ok, status, expected_range, found_ranges, stale_files, missing_files, path }`, donde `status ∈ {sdd_ok, sdd_stale, sdd_partial, sdd_missing}`.

#### `vault_sanacion(phase, strict)`

Diagnóstico de solo lectura que devuelve el plan de las 12 fases de `docs/MODO-AGENTICO-SANACION.md` **medido contra el vault que tienes delante**, en vez de la lista completa que había que leer del documento y decidir a ojo. Cada fase sale con veredicto (`applies` / `clean` / `unknown`), su evidencia, la tool que la ejecuta y —cuando la hay— la decisión que ninguna tool toma.

`writes: false` es el contrato, no un descuido de relleno: la regla 2 del modo agéntico es que el diagnóstico no modifica lo que diagnostica. Un test lo comprueba por comportamiento, comparando `st_mtime_ns` de todos los ficheros antes y después.

Dos cosas que solo salieron al ejecutarla. `unknown` **no es** `clean`: el primer intento leía `issues.*` del audit como enteros cuando son listas de hallazgos, y dejó siete de las doce fases a ciegas sin que nada fallara — por eso `phases_unknown` va en el envelope, disjunto de `phases_apply`. Y la fase 5 es **encoding roto, no normalización tipográfica**: contar comillas tipográficas y em-dash como daño daba 106 notas «afectadas» de 111, y una fase que siempre aplica es una fase que nadie lee.

Contrastada contra un vault ajeno al estándar (regla 7): 232 notas, 199 violaciones de norma, 146 enlaces rotos, 4 secciones sin carpeta, `index_stale` con 311 en disco y 290 indexadas — y la fase 9 limpia. Que **discrimine** es la única evidencia de que mide algo.

**Retorna:** `{ ok, tool, vault_root, vault_root_origin, phases, phases_apply, phases_unknown, writes, next }`

#### `vault_toolkit_audit(todo?, grupo?, tools?, check?, strict?, freeze?, admitir-nuevos?, doc?, parcial?)`

El barrido del catálogo: ejecuta la línea `example` de cada tool **de verdad** (en
una copia desechable del sandbox, preparada como prepara el banco AP-37) y la
mide contra lo que declara —C0 superficie, C1 cobertura del ejemplo, C2
ejecución y contrato del envelope, C3 idempotencia en la misma copia, C4 paridad
CLI↔MCP del dueño, C5 degradación sin dependencias opcionales—. Los DEFECTO se
congelan en una baseline que **solo encoge** (`scripts/toolkit-audit-baseline.json`);
crecerla exige `--freeze --admitir-nuevos`, que enumera los nuevos. El informe
publicado (`docs/auditorias/auditoria-toolkit.md`) es derivado: se regenera con
`--doc` y declara su propio alcance —un barrido parcial no se publica como el
estado del catálogo—.

Es la **puerta 25** de `vault_gate`, y desde v41.14 tiene skill propia
(`vault-toolkit-audit`): medir el catálogo es un procedimiento —qué se corre, qué
es un veredicto, qué se congela y por qué— y un procedimiento que solo existe en
prosa se ejecuta distinto cada vez.

---

## Compatibilidad con Obsidian Desktop

El vault en `{data-dir}/vault/` puede abrirse **directamente** en Obsidian desktop:

1. En Obsidian: `Open folder as vault` → seleccionar `{data-dir}/vault/`
2. Obsidian reconoce automáticamente:
   - Frontmatter YAML entre `---` delimitadores
   - Wiki-links `[[nota]]` y backlinks automáticos
   - Imágenes `![[imagen.png]]`
   - Bloques Mermaid renderizados (con plugin Mermaid activado)
   - Estructura de carpetas como árbol de navegación
   - El grafo de conocimiento en `99_Index/graph.json`

**Carpetas visibles en Obsidian:**

| Carpeta | Propósito en Obsidian |
|---|---|
| `00_System` | Identidad, reglas y contratos del agente; historial de backups ejecutados |
| `01_Projects` | Un subfolder por proyecto con overview, arquitectura, estado, decisiones y variables de entorno |
| `02_Observability` | Errores, antipatrones, vulnerabilidades, WAF, métricas, alertas y SLOs — historial acumulativo |
| `03_Decisions` | ADRs navegables con wiki-links |
| `04_Sessions` | Logs de sesión por día |
| `05_Patterns` | Patrones con estado evolutivo en metadatos |
| `06_Diagrams` | Diagramas Mermaid renderizados: ERD, componentes, secuencia, dependencias, flujos |
| `07_Knowledge` | Glosario, APIs, conceptos, reglas de negocio, configuraciones, dependencias, frameworks |
| `08_Runbooks` | Procedimientos operacionales: deploy, rollback, debug, pipeline, incident, mantenimiento |
| `09_Infrastructure` | Mapa de red, servidores, servicios, bases de datos, contenedores, pipelines CI/CD, secrets |
| `10_Migrated` | Documentación externa migrada y clasificada |
| `11_Code` | Mapa de código por proyecto: módulos documentados, exports, imports y grafo de relaciones Mermaid |
| `99_Index` | Índices internos del vault: `search-index.json` (búsqueda full-text) y `graph.json` (grafo de wiki-links). No contiene notas Markdown — Obsidian lo muestra como archivos JSON navegables |

**Plugins de Obsidian recomendados:**
- **Mermaid** (built-in desde v1.0): renderiza los ERDs e infra-maps
- **Dataview**: consultas sobre el frontmatter YAML (ej: todas las notas con `type: error` del último mes)
- **Graph view**: visualiza los wiki-links como grafo de conocimiento
- **Calendar**: navega los `04_Sessions/` por fecha

---

## MCP Server Monolith — Servicio Directo para IAs (v37)

El vault ahora expone sus 132 herramientas como un **servidor MCP monolítico** que las IAs pueden consumir directamente sin registro en harness. El archivo `mcp/nodejs/vault-mcp-server.mjs` implementa:

### Transporte dual
- **Modo stdio:** el cliente MCP lanza `node mcp/nodejs/vault-mcp-server.mjs` como proceso hijo
- **Modo SSE:** `node mcp/nodejs/vault-mcp-server.mjs --port 3000` expone `http://localhost:3000/sse` accesible por cualquier IA sin configuración adicional *(superseded_by: SP-04, v40.34 — hoy exige `Authorization: Bearer` con `VAULT_MCP_TOKEN` o el token que el servidor imprime al arrancar, y rechaza `Origin` y `Host` ajenos)*

### Capas del monolito

| Capa | Función | Estrategias reutilizadas |
|------|---------|--------------------------|
| **MCP Protocol** | JSON-RPC 2.0 nativo (initialize, tools/list, tools/call, resources) | Cero dependencias npm |
| **Tool Registry** | 132 herramientas con inputSchema completo | `vault_mcp_catalog.py` TOOLS_CATALOG |
| **JS-native backend** | 2 tools rápidas en JavaScript puro | `vault_graph_inspect`, `vault_graph`, `vault_read`, backup/restore *(superseded_by: AP-48 — una tool no tiene a la vez backend en Node y script Python; la lista viva es `vault_mcp_catalog.NATIVE_JS_TOOLS`)* |
| **Python backend** | 130 tools via subprocess a `scripts/*.py` | Todas las tools existentes |
| **Guard Chain** | 9 validadores pre-escritura en secuencia | `vault_write`, `vault_regex`, `vault_secret_scan` |
| **File Watcher** | Detección de cambios en vault via `fs.watch` + SHA-256 | `vault_delta`, `vault_drift_detect` |
| **Traceability** | Log inmutable de mutaciones (JSON + MD) | `vault_change_log`, `vault_mcp_context` |
| **Observability** | Health checks, DQ scoring 9 dimensiones | `vault_audit`, `vault_quality_check` |
| **Idempotencia** | File locks, atomic writes, CAS state store | `vault_io` |
| **Versionado** | Merkle snapshots, migration system | `vault_backup`, `vault_standard_upgrade` |
| **Propagación** | BFS impact + strategy/action system | `vault_impact`, `vault_propagate` |

### Nuevos validadores (v37)

Tres validadores nuevos que no existían en el codebase anterior:

1. **Table Bracket Validator:** detecta `[[` o `]]` incompletos dentro de celdas de tablas markdown. Reporta `{row, column, cell_content, type}` por cada anomalía.

2. **Referenced Notes Validator:** a diferencia de los ghost links (advisory), este validador es **bloqueante**. Todo wikilink debe apuntar a una nota existente con contenido real (≥3 líneas, ≥10 palabras). Si la nota destino es un stub o está vacía, el write se rechaza.

3. **Note Has Content Validator:** verifica que una nota referenciada cumple el content gate mínimo. Reutiliza la lógica de `_check_content_gate` de `vault_write.py`.

### Principios del MCP Monolith

| Principio | Implementación |
|-----------|---------------|
| **Observar** | File watcher con debounce 500ms + SHA-256 delta computation |
| **Validar** | Guard chain de 9 pasos antes de cualquier write |
| **Trazar** | TraceLog inmutable con UUID + timestamp + agent + diff |
| **Versionar** | Snapshots pre/post con Merkle root verification |
| **Sanar** | Auto-fix de bracket anomalies y broken links |
| **Servir** | SSE/HTTP directo, sin registro en harness |

### Ubicación

```
mcp/
├── PLAN.md                  ← Plan de implementación detallado
├── nodejs/
│   └── vault-mcp-server.mjs ← Monolito Node.js (~3200 líneas)
└── python/
    └── vault_mcp_server.py  ← Equivalente Python (futuro)
```

---

## Auto-features del Harness

### Auto-context injection
En `buildMessages()`, antes de cada llamada al LLM:
```
1. Toma el último mensaje del usuario
2. Filtra stop-words en español e inglés
3. Busca en search-index.json con score ponderado (título×4, palabras, preview)
4. Inyecta top 4 notas relevantes (score ≥ 2) en el system prompt
5. El agente ve el contexto auto-cargado y puede hacer vault_read() para leer el completo
```
Esto convierte el vault en **RAG sin embeddings**: el contexto relevante aparece automáticamente sin que el agente necesite recordar buscar.

### Auto-session logging
Al inicio de cada turno → `vaultAppendSessionEntry("[inicio] {input}")`.  
Al finalizar → `vaultAppendSessionEntry("[fin] pasos:{n} razón:{motivo}")`.  
Crea `04_Sessions/YYYY-MM-DD.md` si no existe.

### Versionado automático en vault_write
```
Si nota.md existe → copia a .history/{ruta__plana}-{YYYY-MM-DDTHH-mm-ss}.md → sobreescribe nota.md
```

### ERD auto-generado en vault_relation_add
```
vault_relation_add() →
  1. Carga {proyecto}-relations.json, agrega relación (dedup)
  2. Detecta si DB-like → erDiagram | si module/service → graph TD
  3. Sobreescribe {proyecto}-erd.md con Mermaid completo actualizado
```

### Mapa infra auto-generado en vault_infra_save
```
vault_infra_save() →
  1. Persiste en .infra-index.json
  2. Agrupa por location → subgraphs Mermaid
  3. Asigna formas de nodo por type
  4. Dibuja aristas desde connections[]
  5. Sobreescribe infra-map.md
```

### Índice de patrones auto-actualizado en vault_pattern_save
```
vault_pattern_save() →
  1. Escribe/actualiza 05_Patterns/{type}/{proyecto}-{patron}.md
  2. Si status cambió → registra transición en ## Evolución con timestamp
  3. Append a {proyecto}-patterns-index.md con entrada de estado
```

### Mermaid rendering en UI
La UI del vault incluye `mermaid.js` (CDN). Al abrir una nota, el viewer detecta bloques ` ```mermaid ` y llama `mermaid.render()` para mostrarlos como SVG inline. Aplica a: ERDs, mapas de infra, diagramas de componentes, grafos de dependencias, diagramas de secuencia.

---

## Niveles de implementación

| Nivel | Dependencias | Capacidades |
|---|---|---|
| **MVP v20** (este doc) | Zero — solo `node:fs`, `node:path`, `node:crypto` | 37 tools, auto-context injection, ERD + infra auto-map, code-map, backups con manifiesto, rollback de migración, escáner de seguridad OWASP, índices de navegación auto-generados, reindex de recuperación, Mermaid en UI |
| **Búsqueda semántica** | `minisearch` o `lunr` | TF-IDF ponderado en lugar de word-count |
| **Frontmatter robusto** | `gray-matter` | Parsing correcto de YAML complejo |
| **RAG real** | embeddings + pgvector o hnswlib | Búsqueda semántica por similitud vectorial |
| **Integración Obsidian** | URI scheme `obsidian://` | Abrir vault en Obsidian, sincronizar plugins |
| **Multi-agente** | vault compartido en red | Múltiples agentes con vault centralizado |

---

## Casos de uso concretos

### "¿En qué estado está el proyecto X?"
```
auto-context → inyecta 01_Projects/x/status.md
agente → vault_read("01_Projects/x/status.md")
       → responde con estado, blockers, última modificación
```

### "¿Hemos visto este error antes?"
```
auto-context → inyecta nota de error similar si existe
agente → vault_search("TypeError: Cannot read properties")
       → encuentra 02_Observability/errors/2026-04-15-null-ref.md
       → responde con la solución ya documentada
```

### "¿Cómo está montado el servidor Proxmox?"
```
auto-context → inyecta 09_Infrastructure/servers/proxmox-main.md
agente → vault_read("09_Infrastructure/servers/proxmox-main.md")
       → responde con IP, OS, VMs corriendo, recursos, conexiones
       → también muestra infra-map.md con el diagrama completo
```

### "¿Cómo hago deploy?"
```
auto-context → inyecta 08_Runbooks/deploy/proyecto-deploy.md
agente → vault_read() para leer el runbook completo
       → ejecuta los pasos
       → vault_runbook_log(path, "success", "todo ok", "6 min")
```

### "¿Qué patrones tenemos implementados?"
```
agente → vault_pattern_list(project="mi-api")
       → { implementado: ["Repository","Factory"], en_progreso: ["CQRS"] }
       → responde con estado del arte arquitectónico
```

### "Agrega nginx como reverse proxy al mapa de infra"
```
agente → vault_infra_save(
  name: "nginx-lb",
  type: "proxy",
  config: { ip: "192.168.1.5", ports: [80, 443], version: "1.25" },
  connections: [{ to: "app-backend", protocol: "HTTP", port: 3000 }],
  location: "homelab"
)
→ actualiza .infra-index.json + regenera infra-map.md con nginx en el grafo
```

### "¿Cuándo pasamos a implementar Event-Driven?"
```
agente → vault_read("05_Patterns/architecture/mi-api-event-driven.md")
       → sección ## Evolución muestra: planificado (2026-03-01) → en_progreso (2026-04-10) → implementado (2026-04-28)
```

### "Audita la seguridad del proyecto"
```
skill: security-auditor
agente → vault_security_scan(path="src/", project="mi-api", categories=["all"])
       → 23 archivos escaneados, 12 hallazgos (2 críticos: S001 API key hardcodeada en config.js:14, I007 command injection en scripts/deploy.js:88)
       → vault_log_error(type='vulnerability', title='JWT sin validación de algoritmo', severity='high')  ← hallazgo manual adicional
       → cmd_exec("npm audit --json") → 3 dependencias vulnerables
       → vault_write("03_Decisions/security-audit-2026-05-02.md", "Resumen: RIESGO CRÍTICO...")
       → task_complete("12 hallazgos registrados en vault, risk level CRÍTICO, plan de remediación generado")
```

### "¿Tenemos algún hallazgo de SQL injection?"
```
agente → vault_search("SQL injection", folder="02_Observability/vulnerabilities")
       → encuentra 02_Observability/vulnerabilities/I001-sql-injection-concatenacion-2026-05-02.md
       → responde con ubicación (src/users.js:42), mitigación recomendada, fecha de detección
```

### "Migra la documentación del proyecto X al vault"
```
agente → vault_backup(label:"pre-migration-proyecto-x")   ← Fase 0: punto de retorno
       → vault_audit()                                     ← Fase 0: baseline (ej: score 87)
       → inspeccionar source: contar .md, detectar vacíos y duplicados
       → vault_migrate_docs(source_path, "proyecto-x", dry_run:true)
       → revisar plan: excluir archivos con <100 chars, resolver duplicados (elegir canonical)
       → vault_migrate_docs(source_path, "proyecto-x", dry_run:false)  ← solo staging
       → inspeccionar _staging/: confirmar que todos tienen contenido real
       → clasificar (direct/indirect/excluded) resolviendo conflictos de destino
       → distribuir en orden topológico: primero notas sin wiki-links, luego dependientes
       → vault_search() antes de cada [[wiki-link]] → solo linkear si la nota ya existe
       → vault_graph()                                     ← Fase 3 gate: 0 broken links
       → vault_audit()                                     ← Fase 4: score ≥ 87 (baseline)
       → conservar _report-proyecto-x-{fecha}.md hasta confirmación del usuario
       → vault_migrate_rollback disponible si la distribución no convenció
```

---

## Anti-patrones de implementación — Guía de prevención

> Esta sección documenta los patrones de fallo más comunes observados al aplicar el estándar en repositorios reales con documentación preexistente. Cada anti-patrón incluye cómo detectarlo, por qué ocurre y cómo el estándar lo previene.

---

### AP-01 — Documentación alucinada

**Síntoma:** El vault contiene notas que describen tools, funciones o comportamientos que no existen en el código real. El agente los lee, los asume válidos e intenta usarlos — fallando silenciosamente o tomando decisiones basadas en información falsa.

**Por qué ocurre:** Al migrar docs de versiones anteriores o de sesiones de planificación, se mezclan especificaciones aspiracionales con implementaciones reales. También ocurre cuando el agente escribe docs sobre funciones que planea crear y luego no las implementa.

**Señal de alarma:** Un agente intenta llamar una herramienta que no está en el `TOOL_REGISTRY`. Docs que mencionan funciones con nombres muy específicos que no aparecen en ningún `grep` del codebase.

**Regla de oro:** Solo documenta lo que puedes ejecutar hoy. Si es planificado, usar `vault_pattern_save(status:"planificado")` — nunca `vault_write` con descripciones de tools inexistentes.

**Prevención en el estándar:**
- `vault_security_scan` incluye categoría `dependencies` que detecta `require()` con paths dinámicos — aplicar criterio similar a la documentación
- Al hacer `vault_audit()`, revisar manualmente cualquier nota en `07_Knowledge/apis/` que mencione funciones no encontradas con `fs_search`
- Antes de documentar una tool: `cmd_exec("grep -r 'nombreFuncion' src/")` — si no existe, no documentar como implementada

**Criterio ejecutable (v41.3).** Entera, AP-01 no es decidible: saber si la función que
describe la prosa existe exige interpretar la prosa. Una parte sí lo es, y la nota ya la
declara: `files:` dice qué ficheros documenta. `vault_drift_detect --mode vigencia` lista
en `codigo_inexistente`, con la norma nombrada, cada nota que declara un fichero que no
está en el disco del repo. Si no resuelve ni uno, añade una `pista`: medido contra un
vault ajeno, un `--path` equivocado hacía salir como inexistente todo el código, y con la
base buena salía cero. La referencia en prosa y la firma que no coincide siguen sin
detector; por eso el catálogo la declara `cobertura_parcial`.

---

### AP-02 — Proliferación de versiones del mismo documento

**Síntoma:** El mismo contenido existe en múltiples archivos con nombres ligeramente distintos. Por ejemplo: `CLAUDE.md`, `ans-CLAUDE.md`, `ai-agent-playbook.md`, `mcp-agent-guide.md` — todos documentando las mismas capacidades del agente con variaciones menores. Genera ~140KB de redundancia y ambigüedad sobre cuál es el canonical.

**Por qué ocurre:** Cada sesión de actualización crea un nuevo archivo en lugar de actualizar el existente. Los archivos históricos nunca se archivan. `vault_migrate_docs` detecta duplicados en migraciones masivas, pero no en creación incremental.

**Señal de alarma:** Dos notas con score alto en `vault_search` para la misma query. `vault_audit()` reporta múltiples notas con títulos similares sin backlinks cruzados.

**Regla:** Un tema = un archivo canonical. Antes de crear una nota nueva, `vault_search(query)` primero — si existe una nota similar, actualizar con `vault_write` (que versiona automáticamente en `.history/`) en lugar de crear otra.

**Prevención en el estándar:**
- `vault_search` tiene uso `OBLIGATORIO` antes de crear cualquier nota nueva — esta regla previene el 80% de las duplicaciones
- Al identificar un duplicado: mover el archivo no-canonical a `10_Migrated/direct/` con un stub que apunte al canonical — preserva historial sin contaminar el vault activo
- El `.history/` automático de `vault_write` elimina la necesidad de crear "versión backup" como archivo separado

> **v25 — Subcategorías:** (a) **same-folder** — dos notas en la misma carpeta; resolución: eliminar la no-canonical con `vault_change_log --action deleted`. (b) **cross-folder** (AP-18) — mismo contenido en carpetas distintas detectado por hash MD5; `vault_audit()` reporta en `crossFolderDuplicates`. (c) **canonical-shadow** (AP-17) — nota thin creada por `vault_project_overview` cuando ya existe la canónica rica; `vault_audit()` detecta pares con `SequenceMatcher ratio > 0.85` y los reporta en `canonicalShadow`.

---

### AP-03 — Stubs sin política de expansión

> **Distinción con AP-11:** un stub (AP-03) tiene información real pero incompleta — existe propósito declarado y algún dato útil. Un skeleton (AP-11) no tiene ningún contenido real: solo frontmatter + placeholders. El umbral que los separa es: ≥ 3 líneas de texto real = stub aceptable; 0 líneas reales = skeleton que no debe existir.

**Síntoma:** Notas con frontmatter + título + algo de contexto, pero insuficientes para ser operativas. No aportan valor inmediato. Con el tiempo se acumulan silenciosamente y bajan el score de documentación.

**Por qué ocurre:** El agente crea la estructura del vault anticipadamente ("voy a necesitar documentar esto"), pero la sesión termina antes de completarla. La nota queda como stub indefinidamente.

**Señal de alarma:** `vault_audit()` detecta notas sin backlinks y sin actualización en >14 días. Notas con entre 3 y 10 líneas de contenido real que no han sido tocadas en 7+ días.

**Regla del stub:** Si no puedes completar una nota en la sesión actual, no la crees. Si debes crearla para mantener un wiki-link, usa `meta: { status: "stub", expand_by: "YYYY-MM-DD" }` y anótala en `04_Sessions/YYYY-MM-DD.md` como tarea pendiente.

**Prevención en el estándar:**
- `vault_audit()` penaliza notas sin backlinks (−2) y stale (−1) — el health score refleja acumulación de stubs
- El campo `status` en frontmatter permite filtrar stubs con `vault_list(status:"stub")`
- Umbral de acción: si una nota tiene <10 líneas de contenido real (excluyendo frontmatter) tras 7 días de su creación → expandir o eliminar

---

### AP-04 — Features aspiracionales documentadas como implementadas

**Síntoma:** Un `features-log.md` o sección de estado lista 30+ features como "Activo" o "Implementado", pero al revisar el código muchas son aspiracionales, planificadas o parciales. El agente asume que puede usar esas features y falla.

**Por qué ocurre:** La documentación se escribe al inicio del sprint con optimismo, pero no se actualiza cuando las features quedan a medias o se posponen. Los estados no tienen semántica clara.

**Señal de alarma:** Una feature está marcada como "implementada" pero `cmd_exec("grep -r 'nombreFeature' src/")` no la encuentra. El agente falla al intentar invocar un comportamiento documentado.

**Regla:** Todo lo que no está en producción hoy es `planificado` o `en_progreso`. `implementado` significa: existe en el código, está testeado, está en uso.

**Prevención en el estándar:**
- `vault_pattern_save` tiene ciclo de vida explícito: `planificado → en_progreso → implementado | deprecado | refactoring` — usar siempre este flujo, nunca saltar a `implementado` sin que el código lo respalde
- `vault_project_status(status:"en_produccion")` se usa cuando el feature está desplegado y en uso real — no cuando está mergeado
- Los patterns con status `en_progreso` por >7 días sin actualización son penalizados por `vault_audit()` (−3) — esto genera presión para actualizar el estado o admitir que es `planificado`

---

### AP-05 — Múltiples fuentes de verdad para el mismo dato

**Síntoma:** La misma IP, puerto, versión o nombre de host aparece con valores distintos en diferentes notas. Por ejemplo: un nodo documentado como `10.10.10.45` en un archivo y `10.10.10.50` en otro. Un agente que siga estas instrucciones apuntará al host incorrecto.

**Por qué ocurre:** Los valores se copian de documento en documento en lugar de referenciar la fuente autoritativa. Cuando la configuración cambia, solo se actualiza en un lugar.

**Señal de alarma:** `grep -r "10.10.10." vault/` muestra valores distintos para el mismo hostname. Al actualizar infra, hay que editar N archivos en lugar de 1.

**Regla de la fuente única:** Para cada clase de dato (IPs, versiones, variables de entorno, nombres de servicio), declarar **una sola fuente de verdad** y referenciarla. No copiar el valor en el vault — documentar dónde está.

**Prevención en el estándar:**
- `vault_infra_save` persiste en `.infra-index.json` — ese es el canonical para IPs y puertos de infraestructura. Las notas de runbooks deben referenciar el servicio por nombre, no hardcodear IPs
- `vault_env_save` documenta que la variable `DB_HOST` existe y su proveedor — nunca el valor. La fuente real es el `.env` o el secret manager
- `00_System/identity.md` es el lugar para declarar cuál archivo del proyecto es la fuente de verdad de cada tipo de dato (ej: `mcp_config.json` para nodos, `package.json` para versión)

**Detección — `vault_fuente_unica`, puerta 16, desde v40.15.** Fue la última norma `critical` sin detector, y estuvo así desde v19 por un motivo escrito y cierto: decidir qué es «el mismo dato» sin embeddings es un problema de diseño abierto.

Lo es **en general**. Lo que lo desbloquea es que no hace falta resolverlo en general para medir lo que hace daño. Un dato **tipado** —IP, URL, puerto, semver— no se reconoce por parecido: se compara por igualdad. Y su identidad no hay que adivinarla, porque está escrita al lado en forma de clave. `host_ip: 10.10.10.45` en una nota y `host_ip: 10.10.10.50` en otra del mismo ámbito es esta norma sin ninguna semántica de por medio.

El ámbito es `project:` del frontmatter cuando está —lo escribió el autor— y la carpeta de primer nivel cuando no. Es la decisión más discutible de la medida y por eso se declara: demasiado ancho inventa conflictos entre proyectos que comparten nombre de clave; demasiado estrecho no ve la contradicción real.

**Lo que no ve, dicho antes de que nadie se apoye en ello.** La divergencia **en prosa** («el servidor está en el .20») no lleva su clave escrita. Los valores **sin tipo** —un `status:`, un `owner:`— divergen entre notas legítimamente, y medirlos sería el ruido que hace que un guard deje de leerse. El **sinónimo** (`ip:` frente a `direccion_ip:`) es la misma cosa para una persona y dos claves distintas aquí. **Verde no prueba que el vault tenga una sola fuente de verdad**: prueba que no hay divergencia de la clase que se puede decidir sin interpretar. Por eso el catálogo declara `cobertura_parcial` y no da la norma por cubierta.

**El ejemplo de esta sección no era hipotético.** El párrafo de arriba ilustra la norma con `10.10.10.45` frente a `10.10.10.50` desde v19. Al estrenar el detector y contrastarlo contra un vault ajeno —regla 7, solo lectura— apareció exactamente eso: `host_ip` valía `10.10.10.45` en una nota de servidor y `10.10.10.50` en otra del mismo host, y `pve_version` divergía entre `9.1.1` y `8.4.16` en el mismo par. El estándar llevaba diecisiete versiones describiendo el defecto con el número correcto y sin nada que lo mirase. `vault-sandbox/` no podía exhibirlo: lo genera este repo y comparte sus supuestos.

---

### AP-06 — Templates sin instancias reales

**Síntoma:** El vault tiene `metric-template.md`, `alert-template.md`, `slo-template.md` — pero no hay ningún SLO, métrica ni alerta real del sistema documentada. Los templates existen, la capacidad no se usa.

**Por qué ocurre:** Crear el template se percibe como "configurar la capacidad". En realidad, la capacidad solo existe cuando hay al menos una instancia real que la usa.

**Señal de alarma:** `vault_list(folder:"02_Observability/slos")` retorna solo `slo-template.md`. `vault_list(folder:"02_Observability/metrics")` retorna solo `metric-template.md`.

**Regla del template:** Al crear un template, crear también la primera instancia real con datos reales del proyecto. Un template sin instancias es documentación de intención, no de capacidad.

**Prevención en el estándar:**
- Al aplicar el vault por primera vez: crear mínimo 1 SLO real (ej: `deploy_success_rate ≥ 95% rolling 30d`), 1 métrica real (ej: latencia de despliegue P95) y 1 alerta real
- `vault_audit()` puede reportar carpetas con solo 1 nota (el template) como señal de capacidad no adoptada
- `vault_log_error(type:"slo")` es el camino directo — se usa cuando hay un dato real que documentar, no cuando se "planea" tener SLOs

---

### AP-07 — ADRs incompletos

**Síntoma:** Existe un ADR que registra la decisión tomada, pero no las opciones evaluadas ni las consecuencias esperadas. Un ADR sin opciones evaluadas no permite entender por qué se eligió esa opción sobre las alternativas — pierde su valor como herramienta de trazabilidad.

**Por qué ocurre:** La decisión ya se tomó y documentarla "por encima" es suficiente para el momento. Las consecuencias se omiten porque son inciertas.

**Señal de alarma:** Un ADR con sección `## Decisión` pero sin `## Opciones evaluadas` ni `## Consecuencias`.

**Regla:** Un ADR sin opciones evaluadas no es un ADR — es una nota. Mínimo requerido: contexto + al menos 2 opciones comparadas + decisión + consecuencias conocidas al momento de decidir.

**Prevención en el estándar:**
- `vault_knowledge_save(category:"api")` tiene estructura mínima documentada — los ADRs deben tener equivalente
- El template `03_Decisions/adr-template.md` hace obligatorias las secciones de opciones y consecuencias — usarlo siempre
- `vault_audit()`: penalizar ADRs con <4 secciones de contenido (`##`) como "incompleto"

**Criterio ejecutable (v41.3).** La regla de arriba se conserva como aspiración. Lo que
el guard **exige** —y lo mismo en el scan de `vault_norms` y en la auditoría, que hasta
v41.2 decidían con cuatro listas distintas— es Contexto, Decisión y Consecuencias. Las
opciones evaluadas pasan a **recomendadas**: medido contra un vault ajeno (regla 7), ocho
de diez ADR reales registran el porqué sin esa sección, y exigirla habría marcado como
incompletas decisiones que sí lo explican. El criterio tiene un dueño,
`vault.kernel.contenido`:

- **Qué es un ADR** (`es_adr`): una nota de `03_Decisions/` sin `type` o con
  `type: adr|decision`, que no sea el índice ni un primer de sección. Una ruta que solo
  contiene «adr» en otra sección no es una decisión; omitir `type` no es la vía de escape.
- **Qué le falta** (`secciones_adr_faltantes`): un encabezado que nombre cada sección,
  en castellano o en inglés y sin importar tildes. «Contexto detectado» es Contexto; una
  palabra en el cuerpo no es una sección.
- **La plantilla** (`plantilla_adr`): Contexto, Opciones, Decisión, Consecuencias. La
  propone la guía de `vault_audit` y cumple su propio criterio, con un test que lo vigila.

*superseded_by* (en lo que el guard exige, no en lo que el estándar aconseja): «un ADR sin
opciones evaluadas no es un ADR».

**Guard en la frontera de mutación (v41.27).** Desde la Parte A del plan de estrés la
norma es `guard+audit`. El dueño de la escritura (`vault_io.atomic_write_text`) rechaza con
`VALIDATION_FAILED` y la plantilla en la pista la escritura que deja un ADR en un estado
cerrado o terminal sin Contexto, Decisión y Consecuencias, venga del escritor que venga. Un
borrador sigue pudiendo estar incompleto mientras se discute y una nota que no es ADR no se
toca. Una nota que ya existía no se bloquea hasta que se reescribe su cuerpo o se cierra:
cambiar solo su frontmatter —el `superseded_by` de `vault_supersede`— es la salida.

---

### AP-08 — Documentación anclada a versiones obsoletas

**Síntoma:** Una nota documenta el comportamiento de `v0.3.0` pero el sistema está en `v0.7.0`. El agente lee la doc y aplica instrucciones que ya no corresponden al estado real del código.

**Por qué ocurre:** La documentación no se actualiza al mismo tiempo que el código. No hay mecanismo que vincule "este código cambió" con "estas docs deben revisarse".

**Señal de alarma:** El campo `updatedAt` del frontmatter es muy anterior a `updatedAt` de los archivos de código relacionados. La nota menciona un número de versión que no es la actual.

**Regla del ciclo de vida:** Al hacer `vault_project_status()` con archivos modificados, revisar las notas relacionadas en el vault y actualizarlas si el comportamiento documentado cambió.

**Prevención en el estándar:**
- `vault_project_status(modified_files:[...])` registra qué archivos cambiaron — usar esto como trigger para revisar notas relacionadas en `07_Knowledge/`, `08_Runbooks/` y `05_Patterns/`
- `vault_audit()` detecta notas stale (>30 días sin actualización) — penaliza con −1, fuerza revisión
- Al inicio de cada sesión en un proyecto: `vault_timeline(project:"X", from:"hace-30-dias")` para ver qué cambió y qué docs pueden estar desactualizadas

**Criterio ejecutable (v41.3).** La señal de alarma de arriba se medía en condicional
desde v19 y el catálogo declaraba la norma `cobertura_descubierta`. Ahora la mitad que
la nota declara tiene detector: una nota con `files:` —el mismo campo que lee
`vault_arquitectura_en`— está **desfasada** si alguno de esos ficheros tiene un commit
posterior a su `updatedAt` y a su `revisado_en` —el campo opcional del contrato v41 donde
queda una revisión que confirmó la nota sin cambiar el texto—.

```bash
python scripts/vault_drift_detect.py --project <slug> --mode vigencia
```

Solo lectura. La pertenencia al proyecto la decide el predicado único
`vault.kernel.proyectos.pertenencia`; las notas con `superseded_by:` o en un estado sin
vigencia (`deprecated`, `obsolete`, `archived`, `stub`, `template`) no se juzgan. Lo
que no se puede juzgar no se calla: `sin_files` lista las notas que no declaran su
código, y `sin_historia` las que declaran ficheros que git no conoce —renombrados,
borrados o mal escritos—. La otra mitad de la señal, el número de versión escrito en
el cuerpo, sigue sin detector, y por eso el catálogo la declara `cobertura_parcial`.

---

### AP-09 — Runbooks fuera de estructura

**Síntoma:** Todos los runbooks están en `08_Runbooks/deploy/` aunque algunos son de setup, debug o rollback. Sin subcarpetas, la categoría pierde su valor como señal de búsqueda.

**Por qué ocurre:** El agente usa la primera categoría que conoce o la más cercana al contexto actual. La estructura de subcarpetas no se respeta en la creación.

**Señal de alarma:** `vault_list(folder:"08_Runbooks/deploy")` retorna >5 runbooks mezclados de tipos distintos. `vault_list(folder:"08_Runbooks/debug")` retorna 0.

**Prevención en el estándar:**
- `vault_runbook_save(category:...)` fuerza la elección explícita de categoría — nunca escribir runbooks con `vault_write` directamente a `08_Runbooks/`
- Categorías disponibles como referencia rápida: `deploy` · `debug` · `setup` · `rollback` · `maintenance` · `pipeline` · `incident`
- Si el runbook cubre múltiples categorías, dividirlo en notas separadas o elegir la categoría dominante

---

### AP-10 — Migración sin plan de rollback

**Síntoma:** Se ejecuta `vault_migrate_docs` sobre un repo grande, la distribución automática coloca archivos en carpetas incorrectas, y no hay forma de revertir sin eliminar el vault completo o hacer rollback manual archivo por archivo.

**Por qué ocurre:** La migración se trata como una operación de un solo sentido. Se asume que el `dry_run` es suficiente garantía, pero los destinos de distribución automática no siempre coinciden con la intención real — especialmente en repos con documentación heterogénea.

**Señal de alarma:** Después de `vault_migrate_docs`, `vault_audit()` reporta muchos archivos en carpetas incorrectas o `vault_search()` retorna docs irrelevantes en categorías equivocadas. No existe `_report-{proyecto}-{fecha}.md` porque se ejecutó sin capturar el reporte.

**Regla:** Toda migración es reversible. El reporte de migración es el mapa de reversión — nunca eliminarlo hasta confirmar que la distribución fue correcta.

**Prevención en el estándar:**
- `vault_migrate_docs` genera automáticamente backup `pre-migration` antes de distribuir — disponible para `vault_restore` si el rollback quirúrgico no alcanza
- `vault_migrate_rollback(report_path, confirm:false)` muestra el preview de lo que se eliminaría antes de ejecutar
- Secuencia obligatoria: `dry_run:true` → revisar → `dry_run:false` → revisar reporte → confirmar o `vault_migrate_rollback`
- El reporte `_report-{proyecto}-{fecha}.md` en `10_Migrated/` se conserva siempre hasta que el usuario lo elimina explícitamente

---

### AP-11 — Skeleton files — frontmatter válido, contenido vacío

> **Distinción con AP-03:** un skeleton no tiene ningún contenido real — solo frontmatter + `TODO`/placeholders/guiones. Un stub (AP-03) tiene al menos 3 líneas reales pero incompletas. El content gate de `vault_write` previene skeletons en creación; `vault_audit()` los detecta si ya existen.

**Síntoma:** Notas con frontmatter completo y correcto, pero cuyo cuerpo contiene solo `TODO: Add content here`, guiones vacíos (`- `), secciones sin texto o placeholders literales. El agente las trata como notas reales — las incluye en el índice, las inyecta en contexto — y consume tokens sin recibir información.

**Por qué ocurre:** El agente crea la estructura anticipando que llenará el contenido luego. La sesión termina, la nota queda como skeleton indefinidamente.

**Señal de alarma:** `vault_search()` retorna una nota con score alto pero al leerla solo hay placeholders. `vault_audit()` reporta notas sin backlinks con `updatedAt` idéntico al `createdAt` — nunca se tocaron después de crearse.

**Regla:** Una nota sin al menos 3 líneas de texto real no debe existir. Si el contenido no está listo, no crear la nota — anotar la intención en `04_Sessions/YYYY-MM-DD.md`. El content gate de `vault_write` lo bloquea automáticamente en creación.

**Prevención en el estándar:**
- El content gate de `vault_write` rechaza notas nuevas con < 3 líneas de contenido real → retorna `content_too_short`
- `vault_audit()` detecta notas donde el contenido (excluyendo frontmatter) tiene < 3 líneas no vacías → reporta como `skeleton`
- Al hacer `vault_write`, si `content` contiene solo "TODO", "placeholder", "Add content here" → el gate lo rechaza antes de escribir

> **v25 — Variante AP-20 (deceptive skeleton):** nota que pasa el content gate de 3 líneas porque tiene bullets, pero >50% de los bullets están vacíos (`- `, `- [ ]`, `- []`). `vault_write` rechaza con `content_empty_list` si `empty_item_ratio > 50%`. Métrica: `len(empty_bullets) / len(bullets)`.

---

### AP-12 — Frontmatter inconsistente entre notas del mismo tipo

**Síntoma:** Notas del mismo tipo tienen campos diferentes en su frontmatter: algunas tienen `relevance`, otras no; algunas usan timestamps con comillas (`"2026-05-06T..."`), otras sin (`2026-05-06T...Z`); algunas tienen `migratedFrom` con ruta relativa (`10_Migrated/docs/`), otras con ruta absoluta del sistema operativo (`C:\Users\...`). Los parsers de YAML y las queries de `vault_list` se comportan de forma impredecible.

**Por qué ocurre:** Las notas se crean en sesiones distintas con versiones distintas del harness, o con `vault_write` manual que no normaliza los campos. Las migraciones desde diferentes fuentes introducen formatos distintos para el mismo campo.

**Señal de alarma:** `vault_list(tag:"X")` retorna solo la mitad de las notas esperadas. Dos notas idénticas tienen IDs distintos porque se crearon por caminos distintos.

**Regla:** El frontmatter es un contrato. Los campos obligatorios (`id`, `title`, `type`, `createdAt`, `updatedAt`, `tags`) deben existir en todas las notas y con el mismo tipo de dato siempre.

**Prevención en el estándar:**
- `vault_write` es la única forma de crear notas — garantiza normalización de frontmatter: IDs como UUID sin comillas, timestamps como `ISO 8601` completo con zona horaria (`Z`), tags como array YAML
- `migratedFrom` siempre como ruta relativa al vault root — nunca rutas absolutas del SO
- `vault_audit()` debe validar consistencia de tipos en frontmatter: detectar timestamps incompletos (`T...` literal), arrays escritos como string, campos faltantes en notas del mismo `type`

---

### AP-13 — Timestamps inválidos o incompletos en frontmatter

**Síntoma:** El campo `createdAt` o `updatedAt` contiene valores como `"2026-05-06T..."` (literal con puntos suspensivos), sin zona horaria, o completamente vacíos. El sistema de versionado y auditoría no puede ordenar ni comparar versiones.

**Por qué ocurre:** El timestamp se genera con un template que no se completó, o se copió de un ejemplo sin reemplazar el placeholder. También ocurre al editar el frontmatter manualmente con un editor de texto.

**Señal de alarma:** `vault_diff()` no puede establecer cuál versión es más reciente. `vault_timeline()` ordena eventos incorrectamente porque algunos timestamps no son parseable. `vault_audit()` no puede calcular si una nota es "stale" (>30 días).

**Regla:** Todo timestamp en frontmatter debe ser ISO 8601 completo con zona horaria UTC: `2026-05-06T14:30:22.000Z`. Sin excepción. Un timestamp incompleto es peor que no tenerlo — actúa como dato pero no lo es.

**Prevención en el estándar:**
- `vault_write` genera `createdAt` y `updatedAt` automáticamente con `new Date().toISOString()` — nunca dejar que el usuario los escriba manualmente
- `vault_audit()` debe detectar timestamps que no matchean el patrón `^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}` → reportar como `invalid_timestamp`
- Al encontrar un timestamp inválido: corregirlo con `vault_write` (que lo regenera) antes de usar `vault_diff` o `vault_timeline` sobre esa nota

---

### AP-14 — Wiki-links rotos o vacíos

**Síntoma:** El vault contiene wiki-links como `[[]]`, `[[ ]]` (con espacios), o `[[nombre-de-nota]]` que no apuntan a ninguna nota existente. Un agente que siga estos links no encontrará nada — o peor, encontrará una nota diferente si hay una con nombre similar.

**Por qué ocurre:** Links creados anticipando una nota que aún no existe. Links que apuntaban a notas que luego fueron renombradas, movidas a `10_Migrated/` o eliminadas. Links vacíos copiados de templates sin rellenar.

**Señal de alarma:** `vault_graph()` reporta `brokenLinks: [...]` con la lista de links que no resuelven a ninguna nota. `vault_audit()` penaliza −2 por link roto.

**Regla:** Un wiki-link solo se escribe cuando la nota destino ya existe. Si la nota destino no existe todavía, anotar la intención en texto plano — nunca como `[[]]`.

**Prevención en el estándar:**
- `vault_graph()` debe ejecutarse periódicamente y ante cualquier eliminación masiva de notas — reporta broken links antes de que contaminen el vault
- `vault_audit()` ya penaliza broken links (−2 por link) — el health score baja visiblemente con pocos broken links
- Al mover notas a `10_Migrated/` con `vault_migrate_docs`: los stubs generados en `direct/` e `indirect/` mantienen el nombre original como anchor, evitando que los links del vault rompan
- `vault_migrate_rollback` restaura el estado anterior incluyendo los links — no deja broken links tras una migración revertida

> **v25 — Dos causas raíz distintas:** (a) **wrong stem** — el link apunta a un nombre que no coincide con el stem del archivo destino; se corrige renombrando el link o el archivo. (b) **path-anchored links** (AP-21) — `[[carpeta/nota]]` en lugar de `[[nota]]`; Obsidian no resuelve paths, solo stems. `vault_write` rechaza con `path_anchored_wikilinks` cualquier link con `/`. `vault_section_index` genera solo `[[stem|título]]` para evitar este error en índices automáticos.

> **v41.2 — Alcance precisado (`superseded_by:` AP-21 precisado en v40.35).** La causa (b)
> de arriba ya no es AP-14: un `[[carpeta/nota]]` que resuelve a una sola nota no está roto,
> y `vault_audit` no lo cuenta en `brokenLinks`. AP-14 es el destino escrito que no resuelve
> a **ninguna** nota —por nombre de fichero, sufijo de ruta ni `aliases:`—. El `[[]]` y el
> `[[ ]]` del síntoma son AP-22; la carpeta que sobra o el nombre que resuelve a varias
> notas, AP-21. El único caso compartido es la ruta escrita que no resuelve: `vault_write`
> la rechaza como AP-21 y `vault_audit` la cuenta como AP-14. Al mover o renombrar,
> `vault_move` reescribe los enlaces entrantes `[[nota]]` y `[[carpeta/nota]]`. El texto
> de arriba se conserva por la política de no-derogación.

---

### AP-15 — Archivos externos depositados en la raíz del vault

**Síntoma:** El directorio raíz del vault contiene archivos que no son notas del proyecto: el archivo de especificación (`vault-obsidian-architecture.md`), un README, una copia del estándar, o el directorio `scripts/` colocado dentro del vault. Cuando `vault_graph` escanea el vault, parsea estos archivos como si fueran notas del proyecto y trata todos sus `[[wiki-links]]` de ejemplo como links reales — generando decenas de broken links ficticios que contaminan el grafo y bajan el health score artificialmente.

**Por qué ocurre:** El agente LLM no tiene claro dónde termina el vault y dónde comienza el proyecto. Al recibir el estándar como contexto, lo guarda en el primer directorio disponible (la raíz del vault). También ocurre cuando los scripts del harness se ubican dentro del vault en lugar de en un directorio hermano.

**Señal de alarma:** `vault_graph()` reporta `brokenLinks` con destinos como `"nota"`, `"nombre-nota"`, `"img.png"`, `"X"` — todos placeholders de ejemplos del estándar. El archivo `vault_graph.py` (o equivalente) muestra `from: "vault-obsidian-architecture"` como origen de decenas de broken links.

**Regla:** La raíz del vault solo contiene secciones —las del registro
(`vault_registry.ORDERED_SECTIONS`) y las propias que el vault declare (CN-02)— y las
carpetas que no son sección pero el kernel reconoce, como `.history/` o `vault-backups/`
(la lista es `vault_registry.NON_SECTION_ROOT_FOLDERS`). **Ningún archivo suelto en la
raíz del vault.** Los scripts del harness deben vivir en un directorio hermano:
`vault-{nombre}/` y `scripts/` son carpetas al mismo nivel, no anidadas. Hasta v41.2 esta
regla escribía las secciones como rango a mano y se quedó corta cuando el registro creció;
`tests/test_normas_sin_registro_a_mano.py` falla si vuelve.

**Layout de un proyecto que usa el toolkit** (el vault es una carpeta del proyecto; el
toolkit y el estándar son hermanos suyos, no hijos):
```
proyecto/
├── vault-{nombre}/     ← SOLO contiene carpetas numeradas + .history/
│   ├── 00_System/
│   ├── 01_Projects/
│   └── 99_Index/
├── scripts/            ← harness scripts, FUERA del vault
└── vault-obsidian-architecture.md  ← spec, FUERA del vault
```

**Prevención en el estándar:**
- **Guard:** `vault_write` y `vault_move` no aceptan la raíz como destino
  (`INVALID_FOLDER`, con el criterio único `vault_registry.motivo_de_destino_invalido`), y
  `vault_section_index` rechaza un `--folder` en la raíz.
- **Detección:** `vault_norms --audit` lista como AP-15 cada fichero suelto en la raíz, y
  como CN-02 cada carpeta de raíz que no es sección.
- **Contención:** `vault_graph` y `vault_reindex` solo enumeran notas que cuelgan de una
  sección (`vault.kernel.enumeracion.es_nota_indexable`): un `.md` en la raíz no se
  indexa ni se parsea.
- Al inicializar un vault: crear la carpeta `vault-{nombre}/` y mover todos los `.md` de especificación y scripts fuera de ella antes de la primera operación
- `vault_validate(check:"structure")` puede extenderse para detectar `.md` en la raíz del vault y reportarlos como AP-15
  — *superseded_by: `vault_norms --audit`*, que lo hace desde que la higiene de raíz vive
  en `vault.gobernanza.auditoria_runtime`; la propuesta se conserva, no se borra.

---

### AP-16 — Sin identificador de agente en frontmatter

**Síntoma:** Notas en el vault no tienen el campo `agent:` en el frontmatter. El vault acumula conocimiento sin que sea posible determinar qué agente lo generó — si fue producido por un LLM específico (y cuál), por un humano, o por un script automatizado.

**Por qué importa:** cuando múltiples agentes colaboran en el mismo vault (Claude + Codex + humano), la ausencia del campo `agent:` hace imposible auditar la procedencia del conocimiento. Si una nota contiene una alucinación, no hay forma de determinar qué agente la produjo ni cuántas notas similares del mismo agente pueden estar afectadas.

**Señal de alarma:** `vault_audit()` reporta notas sin campo `agent:` como advertencia. Ningún mecanismo de trazabilidad puede reconstruir la cadena `agente → decisión → nota`.

**Regla:** Todo agente que crea o modifica una nota DEBE incluir el campo `agent:` con su identificador. Valores estándar:

| Valor | Cuándo usar |
|---|---|
| `claude` | Cualquier modelo Claude (Anthropic) |
| `codex` | OpenAI Codex / ChatGPT con tool use |
| `gpt` | GPT-4, GPT-4o u otras variantes OpenAI |
| `gemini` | Google Gemini |
| `deepseek` | DeepSeek models |
| `human` | El usuario escribió o editó la nota directamente |
| `script` | Script automatizado (no LLM) generó la nota |

**Prevención:**
- `vault_write` acepta `agent` como parámetro y lo incluye en frontmatter
- Si el harness no pasa el parámetro, `vault_write` lo toma de `VAULT_AGENT`; sin ninguno de los dos **bloquea** con `missing_agent` antes de escribir (las notas de `00_System/` quedan exentas). Hasta el 2026-10-15 esta línea decía que lo omitía «sin bloquear» y el registro que lo rellenaba solo; la instalación ciega de R7 midió que el código bloquea, y es lo que ejerce el consumidor
- Al configurar un agente en un harness nuevo, incluir `agent: {nombre}` en el system prompt como instrucción permanente

---

### AP-17 — Canonical-shadow duplication

**Síntoma:** `vault_project_overview` (u otra herramienta) crea una nota thin ("shadow") sobre un tema para el que ya existe una nota canónica rica en el vault. Resultado: dos notas sobre el mismo tema, una con contenido real y otra que es prácticamente un duplicado vacío.

**Por qué ocurre:** El agente llama `vault_project_overview` sin verificar si ya existe documentación del proyecto en otra carpeta. La shadow tiene un título ligeramente distinto (ej: `ANS Status` vs `ANS — Estado del Proyecto`) y pasa desapercibida.

**Señal de alarma:** `vault_audit()` reporta pares en `canonicalShadow` con `similarity ≥ 0.85` (SequenceMatcher ratio). Si la shadow tiene menos contenido que la canónica, es candidata a eliminación.

**Regla:** Un dominio = una nota canónica rica. El resto son wiki-links hacia ella. Antes de crear una nota de resumen o overview, buscar con `vault_search` si ya existe una canónica.

**Prevención:** `vault_audit()` detecta pares via `difflib.SequenceMatcher(ratio > 0.85)`. Resolución: identificar la canónica (más contenido, más backlinks), mover la shadow a `10_Migrated/` con `vault_change_log --action moved`, actualizar los links que apuntaban a la shadow.

> **v39.2 — Excepción por convención de nomenclatura.** Un contrato y su
> implementación **no** son una sombra. En C#, Java o TypeScript,
> `IRateLimitService` es la interfaz y `RateLimitService` la clase que la cumple:
> son dos artefactos, y cada uno merece su nota. AP-17 comparaba títulos en
> minúsculas, y bajar la `I` borra justo el carácter que los distingue — la
> similitud salía ~0.98 **siempre**. El primer onboarding de un proyecto .NET real
> devolvió 8 pares, los 8 de esta forma: la norma se volvía ruido justo en los
> vaults más grandes. Bajar el umbral habría escondido el síntoma y cegado la
> norma frente a los duplicados de verdad; lo que estaba mal era el criterio de
> comparación, no el número (AP-44).
>
> El registro de marcadores vive en `vault_audit._MARCADORES_DE_CONVENCION`:
> prefijos `I`, `Abstract`, `Base`, `Default`, dobles de prueba (`Mock`, `Fake`,
> `Stub`), Null Object (`Null`, `Noop`) y sufijos `Impl`, `Implementation`,
> `Interface`. Se admite el marcador **a los dos lados** (`ILoggerService` /
> `MockLoggerService`).
>
> Lo que queda fuera importa tanto como lo que entra: `Async`, `Secure`, `Cached`
> describen una **variante**, no un rol dentro del mismo contrato. Ampliar la lista
> hasta que no quede ningún par sería apagar la norma, no afinarla.

> **Resolución sin borrar.** La que no manda se anota con `vault_supersede --path
> <sombra> --by <canónica> --apply`: escribe `superseded_by:` sin tocar el cuerpo,
> resolviendo `--by` por nombre de fichero y `aliases:` (nunca por `title:`), y
> rechaza el enlace roto, el ambiguo y el ciclo. Desde entonces `vault_audit`
> cuenta el par en `canonicalShadowResolved`, sin penalización, y
> `vault_context_pack` deja de dar la sombra como candidata. Mover la sombra a
> `10_Migrated/`, como dice la prevención de arriba, sigue siendo válido; la
> anotación es lo que hace que el movimiento no haga falta para dejar de competir.

---

### AP-18 — Cross-folder content duplication

**Síntoma:** El mismo contenido (byte-idéntico) existe en dos carpetas distintas del vault. Por ejemplo: el mismo runbook en `08_Runbooks/` y en `10_Migrated/docs/`, o la misma decisión en `03_Decisions/` y `07_Knowledge/`. Los agentes actualizan una copia y dejan la otra obsoleta.

**Por qué ocurre:** Migración masiva que no eliminó la fuente original. Copia manual entre carpetas. `vault_migrate_docs` que no limpió el origen tras completarse.

**Señal de alarma:** `vault_audit()` reporta pares en `crossFolderDuplicates` con hash MD5 idéntico. Las dos notas tienen exactamente el mismo contenido pero viven en folders distintos.

**Regla:** Cada nota tiene exactamente una ubicación canónica. Si el mismo contenido debe ser referenciado desde múltiples secciones, usar wiki-links — nunca copiar el archivo.

**Prevención:** `vault_audit()` calcula MD5 del contenido de cada nota y detecta colisiones cross-folder. Resolución: identificar cuál es la ubicación correcta según la taxonomía del vault, eliminar la copia incorrecta con `vault_change_log --action deleted`.

---

### AP-19 — Shadow indexing

**Síntoma:** Un agente crea `indice-de-knowledge.md` o `knowledge-index.md` manualmente cuando ya existe `07_Knowledge/index.md` generado por `vault_section_index`. El resultado son dos índices en la misma sección: uno actualizado automáticamente y otro obsoleto desde el momento en que fue creado.

**Por qué ocurre:** El agente no sabe que `vault_section_index` es la única fuente autorizada de índices de sección. Crea el suyo propio cuando no encuentra un índice obvio.

**Señal de alarma:** Una carpeta contiene dos archivos que actúan como índice: el `index.md` generado automáticamente y una nota con "indice" en el título. El shadow index estará desactualizado en la primera escritura posterior.

**Regla:** `vault_section_index` es la única herramienta que puede crear índices de sección. `vault_write` rechaza títulos que contengan "indice" o "index" si ya existe `index.md` en esa carpeta.

**Prevención:** No crear índices manualmente. Si necesitas un índice, llamar `vault_section_index --folder {carpeta}` — se regenera automáticamente tras cada `vault_write`. El shadow index debe eliminarse con `vault_change_log --action deleted`.

---

### AP-20 — Deceptive skeleton (empty-list)

**Síntoma:** Una nota parece tener contenido porque tiene bullets, pero los bullets están vacíos: `- `, `- [ ]`, `- []`. Pasa el content gate de 3 líneas porque técnicamente tiene líneas — pero no aporta información real. El agente la lee, no encuentra nada útil, y pierde contexto en el intento.

**Por qué ocurre:** El agente genera la estructura de la nota (headers + lista) pero no tiene el contenido para llenarla en el momento. En lugar de no crear la nota, la crea con la estructura vacía.

**Señal de alarma:** `vault_write` retorna `content_empty_list` al intentar guardar. `vault_audit()` puede detectar notas existentes con `empty_item_ratio > 50%`.

**Regla:** Si los bullets están vacíos, el contenido no existe. No crear la nota hasta tener al menos 50% de bullets con contenido real. `vault_write` bloquea automáticamente con `content_empty_list` si `empty_bullets / total_bullets > 0.5`.

**Prevención:** Guard en `vault_write`: `re.findall(r"^\s*[-*]\s*(.*)", content, re.MULTILINE)` → si `len(empty) / len(total) > 0.5` → rechazar con error `AP-20`.

---

### AP-21 — Path-anchored wiki-links

**Síntoma:** El vault contiene links como `[[07_Knowledge/jwt]]` o `[[concepts/jwt]]` en lugar de `[[jwt]]`. Obsidian resuelve wiki-links únicamente por stem — nunca por path. Estos links siempre aparecen como broken, aunque la nota destino exista con ese nombre en exactamente esa ruta.

**Por qué ocurre:** El agente o script incluye el path relativo pensando que ayuda a desambiguar. En el vault ANS se encontraron 160 links path-anchored que causaban broken links masivos y un health score artificialmente bajo.

**Señal de alarma:** `vault_audit()` reporta broken links con `/` en el nombre del link destino. `vault_graph()` muestra decenas de broken links que en realidad son notas existentes.

**Regla:** Los wiki-links en Obsidian son SOLO por stem: `[[jwt]]`, `[[auth-flow]]`. Nunca incluir carpeta ni extensión. `vault_write` rechaza cualquier nota que contenga `[[path/stem]]` con error `path_anchored_wikilinks`.

**Prevención:**
- Guard en `vault_write`: `re.findall(r"\[\[[^\]]*\/[^\]]*\]\]", content)` → si hay matches → rechazar con `AP-21`
- `vault_section_index` genera únicamente `[[stem|título]]` (sin path) desde v25
- Para corregir links existentes: `grep -r "\[\[.*/" vault/` → reemplazar `[[carpeta/nota]]` por `[[nota]]`

> **v40.35 — Regla precisada (`superseded_by: vault_lib.ruta_necesaria`).** La premisa
> «Obsidian resuelve wiki-links únicamente por stem» no es cierta: Obsidian resuelve el
> sufijo de ruta y, con su formato por defecto («ruta más corta posible»), escribe
> `[[demo/overview]]` cuando `overview` se repite. La prohibición total dejaba un solo
> enlace para dos notas del mismo nombre —`[[overview]]`, ambiguo—, medido en un vault de
> consumidor con dos proyectos. La regla vigente: **`[[stem]]` si el nombre es único; si
> se repite, la ruta más corta que resuelve a una sola nota**. Una ruta que no resuelve
> (los 160 enlaces de ANS) o que sobra sigue siendo AP-21, y `vault_write` la rechaza
> igual. El texto de arriba se conserva por la política de no-derogación.

---

### AP-22 — Bracket sanity — wiki-links vacíos `[[]]`

**Síntoma:** Notas contienen `[[]]` o `[[ ]]` (sin target entre los corchetes). El search-index guarda la cadena literal `[[]]` como texto vacío, contaminando los resultados de `vault_search` y rompiendo el grafo de backlinks.

**Por qué ocurre:** Placeholders no reemplazados por el agente (ej: `[[nombre-de-sección]]` dejado como esqueleto); copy-paste de snippets donde el target se borró pero los corchetes quedaron.

**Señal de alarma:** `vault_write` rechaza con `error_code: malformed_wikilinks` y razón `"AP-22: N empty [[]] wiki-link(s)"`. `vault_audit()` reporta en `issues.malformedWikilinks[]` con `norm_code: "AP-22"` y `kind: "empty"`.

**Regla:** `[[]]` y `[[ ]]` están prohibidos en notas de cualquier carpeta **excepto `00_System/`** (que contiene documentación meta que muestra sintaxis `[[...]]` como ejemplo). Cada `[[` debe apuntar a un target real (existente o por crear).

**Severidad:** Leve. Penaliza −2 por nota afectada (cap −5).

**Prevención:**
- Guard en `vault_write._check_content_gate`: rechaza si hay `[[\s*]]` (excepto `00_System/`)
- `vault_audit._detect_malformed_wikilinks`: emite finding con `norm_code: "AP-22"`, `kind: "empty"`, `auto_fixable: True`
- **`vault_fix_brackets.py --only empty --apply`** (Grupo 33 — Corrección automática): elimina los `[[]]` y colapsa espacios adyacentes. Backup atómico antes de modificar.

> **v41.2 — Qué no es AP-22.** «Cada `[[` debe apuntar a un target real (existente o por
> crear)» se precisa (`superseded_by: SP-02`): un destino que aún no existe se escribe en
> texto plano, no como enlace. El aviso `ghost_links[]` de `vault_write` es de SP-02 y el
> destino escrito que no resuelve es AP-14; AP-22 es solo el enlace sin texto entre los
> corchetes, que no tiene nombre que verificar.

---

### AP-23 — Note complexity ceiling — nota demasiado larga

**Síntoma:** Una nota supera las 500 líneas de contenido real. El agente consume demasiado contexto leyéndola completa y tiene dificultad para mantener coherencia entre sus secciones.

**Por qué ocurre:** Acumulación progresiva sin aplicar PAT-2 (stub enrichment gradient) — la nota se va enriqueciendo indefinidamente en lugar de dividirse en sub-notas canónicas.

**Señal de alarma:** `vault_write` retorna `ap23_warning` en la respuesta JSON: `"AP-23: note has NNN lines — consider splitting"`. `vault_norms --scan --path nota.md` reporta AP-23.

**Regla:** Al superar 500 líneas, crear sub-notas en la misma carpeta y reemplazar la sección correspondiente con `[[sub-nota|título]]`. La nota original actúa como índice/resumen con links a las sub-notas.

**Prevención:**
- `vault_write` detecta y advierte (no bloquea) con `ap23_warning`
- Aplicar PAT-1 (canonical source anchoring): fragmentar por dominio cohesivo, no por tamaño arbitrario
- Umbral: 500 líneas reales (sin frontmatter)

---

### AP-24 — Bracket imbalance — corchetes sin pareja, anidados o invertidos

**Síntoma:** Notas con `[[` sin su `]]` correspondiente, `[[[[` o `]]]]` (dobles anidados), u orden invertido `]]…[[` (stray close sin open previo). El parser de wiki-links no puede reconstruir el link; `vault_search` devuelve `[[a]]` como link a una nota llamada literalmente `a`, y los huérfanos no se detectan correctamente.

**Por qué ocurre:** Edición manual con copy-paste mal pegado; agente que escribe `[[a]` y se queda corto; templates con placeholders `[[[` abiertos sin cerrar; markdown anidado como `[[a [[b]] c]]` que confunde al parser.

**Señal de alarma:** `vault_write` rechaza con `error_code: malformed_wikilinks` y razón `"AP-24: bracket imbalance (X [[ vs Y ]])"`. `vault_audit()` reporta en `issues.malformedWikilinks[]` con `norm_code: "AP-24"` y `kinds` específicos.

**Kinds detectados (stack-based walk sobre contenido limpio):**

| Kind | Patrón | Auto-fixable | Acción |
|---|---|---|---|
| `nested_open` | `[[[[` (4+ opens consecutivos) | ✅ | Colapsar a `[[` |
| `nested_close` | `]]]]` (4+ closes consecutivos) | ✅ | Colapsar a `]]` |
| `inverted` | `]]…[[` (stray close sin open previo) | ❌ | Revisión manual |
| `unclosed_open` | `[[` sin cerrar al EOF | ❌ | Revisión manual |
| `inverted_resolvable` | `]]` stray que se resuelve al colapsar nested_close | ✅ | Aplicar nested_close primero |
| `unclosed_open_resolvable` | `[[` sin cerrar que se resuelve al colapsar nested_open | ✅ | Aplicar nested_open primero |

**Regla:** Cada `[[` debe tener exactamente su `]]` de cierre, en el orden correcto, sin anidamiento excesivo. Los kinds auto-fixables (nested_*_*) son seguros de aplicar porque el colapso es determinístico y reversible (el backup atómico permite rollback). Los kinds manuales (`inverted`, `unclosed_open`) requieren decisión humana: ¿el `]]` extra es un corchete literal que debería escaparse, o un `[[` que falta?

**Severidad:** Grave. Penaliza −5 por nota afectada (cap −15).

**Prevención:**
- Guard en `vault_write._check_content_gate`: rechaza si `opens ≠ closes` (medidos sobre contenido limpio, excluyendo code blocks y code spans)
- `vault_audit._detect_malformed_wikilinks`: emite finding con `norm_code: "AP-24"`, lista de `kinds` con conteo, `auto_fixable` global, snippets con `line`+`text`, y `fix_hint` por kind
- **`vault_fix_brackets.py --apply`** (Grupo 33 — Corrección automática): aplica todos los kinds auto-fixables en una pasada; los kinds manuales se reportan en `findings_manual_review` con `fix_hint` accionable
- `nextActions` del audit distingue `priority: medium` (auto-fixeable → sugiere `vault_fix_brackets --apply`) vs `priority: high` (manual → sugiere revisar el archivo)

---

> **Las once secciones que siguen (AP-25..AP-35) llegan tarde, y conviene decir por qué.**
> Las once estaban **aplicadas y midiendo** desde v30, v34.2 y v37 —penalizan el health
> score, tienen etiqueta propia en la salida de `vault_audit`— y registradas en
> `NORM_CATALOG`, pero nunca tuvieron sección en este manifiesto. El orden que el estándar
> declara es *registro canónico primero, doc después*; aquí se cumplió la primera mitad y
> se olvidó la segunda durante diez versiones. El hueco lo destapó el guard de cobertura
> que ahora exige una sección por norma catalogada: sin él, una norma podía estar viva en
> el código y ausente de su representación pública indefinidamente, que es la forma
> silenciosa de AP-47.

### AP-25 — Mermaid con sintaxis inválida — nodos y tipos no definidos

**Severidad: medium · Enforcement: audit · Introducida: v34.2**

Diagramas Mermaid que no renderizan: tipo de diagrama no reconocido, nodos referenciados
en una flecha que nunca se definen, flechas huérfanas, etiquetas mal formadas. El coste no
es estético — **un diagrama que no renderiza es documentación que existe en el repositorio
y no existe para el lector.** Ocupa su sitio, cuenta como cobertura y no informa, que es
AP-45 por otra puerta.

**Prevención:** validar con `vault_mermaid_check` antes de commitear. Usar tipos conocidos
(`graph TD`, `flowchart LR`, `sequenceDiagram`, `classDiagram`) y asegurar que todo nodo
citado en una flecha esté definido.

**Detección:** `vault_audit` lo consume vía `vault_mermaid_check.scan_vault()`, penaliza
−2 por error y marca la nota como `mermaidError`.

---

> **AP-26..AP-30 — completitud de frontmatter.** Las cinco describen el mismo hueco visto
> por cinco campos distintos, y por eso van juntas: una nota a la que le falta un campo del
> frontmatter no está "casi bien", está fuera de la métrica que ese campo sostiene. Todas
> son `audit`, todas penalizan con tope, y la prevención de las cinco es la misma —
> **escribir por tool y no a mano** (SP-04)—, porque el frontmatter escrito a mano es
> justamente AP-46.

### AP-26 — Nota de contenido sin tags

**Severidad: medium · Enforcement: guard+audit · Introducida: v30**

Sin `tags` la nota es invisible para la búsqueda por facetas y no participa en los edges
`shared_tag` del grafo: queda alcanzable **solo por wiki-link directo**. No está perdida,
pero solo la encuentra quien ya sabía que estaba ahí, que para una memoria documental es
casi lo mismo.

**Prevención:** `vault_write` rechaza la nota de contenido sin tags (`missing_tags`; las de
índice y las de `00_System/` están exentas), así que se pasan con `vault_write --tags`.
`vault_ingest` y `vault_preferences` los derivan del origen y la categoría, y
`vault_frontmatter_completar` los completa en notas que ya existen. Hasta v41.2 esta
línea no nombraba a `vault_write`, que es justo la que la hace cumplir. **Detección:**
`vault_audit` la cuenta en `missing_tags`, −2 por nota con tope −15.

---

### AP-27 — Nota sin tipo declarado

**Severidad: medium · Enforcement: guard+audit · Introducida: v30**

El campo `type` es lo que ancla la nota a su sección canónica (CN-02). Sin él no se puede
verificar la coincidencia `type` ↔ carpeta, y esa comprobación es la que sostiene la
dimensión de **exactitud** (F4). Una nota sin tipo no se puede declarar mal colocada
porque no hay contra qué compararla.

**Prevención:** `vault_write` deriva el `type` de la sección
(`vault_registry.section_default_type`; en una sección propia, el primero de sus `tipos`
declarados) o lo toma de `vault_write --meta '{"type": …}'`, y rechaza la nota que no
tiene de dónde sacarlo. `vault_move --type` lo cambia al reclasificar (CN-02), y
`vault_frontmatter_completar` lo completa en notas que ya existen. Hasta v41.2 esta línea
recetaba un `--type` de escritura que `vault_write` nunca tuvo. **Detección:**
`vault_validate` lo exige desde el contrato v41 y lo reporta entre los campos que faltan;
`vault_audit` lo cuenta en `missing_type`, −2 por nota con tope −10. El ajuste
`type` ↔ carpeta no es de AP-27 sino de CN-02.

---

### AP-28 — Nota sin bloque de frontmatter

**Severidad: high · Enforcement: audit · Introducida: v30**

El caso degenerado de AP-26, AP-27, AP-29 y AP-30 **a la vez**: sin frontmatter no hay
`id`, ni `agent`, ni `status`, ni clasificación CIA. La nota queda fuera de toda métrica de
calidad y, lo que importa más, fuera de la cadena de trazabilidad (PAT-5): no se puede
decir quién la escribió, cuándo, ni si sigue vigente.

**Prevención:** no editar `.md` a mano (SP-04). Escribir siempre por tool —
`atomic_write_text` garantiza el bloque. **Detección:** `vault_audit`,
`missing_frontmatter`, −3 por nota con tope −20.

---

### AP-29 — Nota sin estado de ciclo de vida

**Severidad: medium · Enforcement: audit · Introducida: v30**

Sin `status` no se distingue lo vigente de lo obsoleto, y la nota escapa al vocabulario
controlado de CN-03. **Es la vía por la que contenido derogado sigue leyéndose como
vigente** — y en un vault que alimenta a un agente, eso no es una nota vieja: es una
respuesta equivocada con toda la autoridad de la fuente.

**Prevención:** declarar `--status` dentro de `STATUS_VOCAB` (12 valores).
**Detección:** `vault_audit`, `missing_status`, −1 por nota con tope −10.

---

### AP-30 — Nota sin clasificación de la tríada CIA

**Severidad: high · Enforcement: audit · Introducida: v30**

Sin `cia_integrity` / `cia_availability` / `cia_sensitivity` la nota no puede endurecer su
umbral de actualidad (30 d → 15 d en `critical|high`) ni ponderar su peso en el health
score. El pilar del estándar queda declarado y **sin aplicar sobre ella**.

**Prevención:** declarar los tres ejes al escribir. `vault_ingest` asigna
`cia_integrity: low` a todo lo ingerido, por no estar verificado — que es la respuesta
honesta, no un defecto. **Detección:** `vault_audit`, `missing_cia`, −2 por nota con
tope −15; `vault_quality_check` lo pondera.

---

> **AP-31..AP-35 — el grafo semántico.** Las cinco salieron de la misma medición de v37: el
> vault mantenía **tres sistemas de relaciones que no se hablaban entre sí**. Se leen
> mejor en orden, porque describen una cadena — sin tipos no hay semántica (AP-31), con
> tipos inventados no hay ontología (AP-32), con sinónimos no hay unificación (AP-33), con
> extremos inexistentes no hay grafo (AP-34), y con todo eso resuelto pero sin mergear
> siguen siendo silos (AP-35).

### AP-31 — Grafo sin tipos semánticos: aristas sin predicado explícito

**Severidad: high · Enforcement: audit · Introducida: v37**

Todas las aristas usan el mismo tipo `wiki-link` sin distinguir semántica: `depends_on`,
`implements`, `extends`, `calls`, `documents`. Sin predicados tipados, el análisis de
impacto no puede filtrar por tipo de relación — y "¿qué se rompe si cambio esto?" deja de
tener respuesta útil cuando toda relación pesa igual.

**Prevención:** `vault_graph --typed` o `vault_graph_merge` periódicamente. El onboarding ya
contribuye las relaciones que el repo declara: registra en `11_Code/.code-index.json` los
módulos que documenta y los imports que existen entre ellos, y declara en el registro de
entidades que el proyecto es dueño de sus módulos.
**Detección:** `vault_audit`, −3 por cada 100 edges sin tipar, solo si existen relaciones
de entidad o de código que mergear.

---

### AP-32 — Relación tipada con predicado fuera de la ontología

**Severidad: medium · Enforcement: audit · Introducida: v37**

Una relación usa un `relationType`/`type` que no existe en `vault-ontology.json` —
`inherits` cuando el predicado canónico es `extends`. Produce aristas que **no se pueden
interpretar**: el grafo las tiene y nadie sabe qué significan.

**Prevención:** usar solo predicados del vocabulario canónico.
**Detección:** `vault_graph_merge` reporta `unknown_predicates[]` con su fuente y sugiere
el canónico más cercano.

---

### AP-33 — Predicado no canónico: sinónimo sin normalizar

**Severidad: low · Enforcement: audit · Introducida: v37**

Las relaciones de entidad usan `relationType` y las de código usan `type` para el mismo
concepto, y hay predicados semánticamente equivalentes sin unificar (`imports` en código ≈
`depends_on` a nivel de build). La ontología define el mapeo.

**Severidad baja a propósito:** la normalización es automática y no requiere acción manual.
Se registra porque un sinónimo sin declarar en la ontología deja de normalizarse en
silencio, y entonces sí se convierte en AP-32. **Detección:** `vault_graph_merge` reporta
`normalized_predicates[]` con el mapeo aplicado.

---

### AP-34 — Relación tipada huérfana: extremo inexistente en el vault

**Severidad: high · Enforcement: audit · Introducida: v37**

Una relación referencia un extremo que no existe como nota: `User -- has_many --> Order`
sin `User.md` ni `Order.md`. El grafo enriquecido tendrá aristas hacia **nodos fantasma que
nunca resuelven**, y un recorrido que los atraviese devolverá contexto vacío sin decir que
lo hace — que es AP-51 aplicado al grafo.

**Prevención:** SP-02, verificar que los extremos existan antes de registrar la relación.
**Detección:** `vault_audit` lista `orphan_typed_relations[]`; `vault_graph_merge`,
`unresolved_entities[]`.

---

### AP-35 — Silos de relación: sistemas de grafo aislados

**Severidad: high · Enforcement: audit · Introducida: v37**

El vault mantiene tres sistemas que no se integran: wiki-links en `graph.json`, relaciones
de entidad en `06_Diagrams/entity/*-relations.json` y relaciones de código en
`11_Code/.code-index.json`. Cada uno es correcto por separado, y **por eso el fallo cuesta
tanto en encontrarse**: ninguna de las tres fuentes está mal. Lo que falta es la unión, y
sin ella el conocimiento queda fragmentado en tres vistas parciales que nadie compara.

**Prevención:** `vault_graph_merge` cada sesión o cada vez que se registren relaciones
nuevas; `vault_graph --typed` genera el `graph-enriched.json` que unifica los tres.
**Detección:** `vault_audit` reporta `silo_flags[]` (`AP-35-entity`, `AP-35-code`) y
`graph_enriched_outdated` si el enriquecido pasa de 24 h.

---

### AP-36 — Contención e idempotencia — side-effects fuera del vault o no rastreables

**Severidad: critical · Enforcement: guard+audit · Introducida: v38.1**

**Regla:** Toda operación de tooling debe cumplir tres invariantes:

1. **Contención** — escribir ÚNICAMENTE dentro del vault root: backups, traces,
   locks, stubs y logs incluidos. Rutas de salida derivadas SIEMPRE de
   `VAULT_ROOT`/`get_vault_root()` — nunca de `__file__` ni del CWD.
2. **Idempotencia** — ejecutar la operación dos veces no duplica artefactos,
   carpetas ni entradas de índice.
3. **Rastreabilidad** — los artefactos quedan indexados o en ubicaciones
   registradas en `vault_registry` (`02_Observability/maintenance/` para fixes,
   depuraciones y stubs de triage; `00_System/.trash/` para backups de moves).

**Casos históricos que motivaron la norma:**
- `vault_backup` escribía `vault-backups/` en el *abuelo* del repo (fuera del vault).
- `00_System/` y `99_Index/` se generaban fuera del vault por un ciclo auto-reforzado:
  la capa de observabilidad los creaba y la detección de root los aceptaba como marcadores.
- `.bak` de `vault_move` quedaba junto al nodo, contaminando la sección.
- Índices con `[[stem|alias]]` en celdas inducían a los agentes a crear notas en blanco.

**Cómo lo previene el estándar:**
- Guard: `vault_section_index` rechaza raíz y carpetas no canónicas; detección de
  root exige marcador de contenido (no solo `00_System`/`99_Index`).
- Audit: `vault_norms --audit` detecta `.bak`/`.tmp` en secciones, secciones sin
  `index.md`, hermanos `00_System`/`99_Index`/`vault-backups` del vault, e índices
  con formato legacy de alias.
- Saneamiento: `vault_section_index --heal` regenera índices legacy o ausentes
  (idempotente); escribir un `index.md` a mano dispara regeneración canónica inmediata.

---

### AP-37 — No-op silencioso — `ok: true` sin indicador de trabajo

**Severidad: high · Enforcement: audit · Introducida: v39.0**

**Regla:** Una tool con side effects declarados debe exponer un **indicador de
trabajo** — un campo cuyo valor distinga "hice N cosas" de "no hice nada" — y
devolverlo **siempre**, también cuando vale 0. `ok: true` a secas es una
afirmación no falsable: no hay nada en la respuesta que un test, un agente o un
humano puedan contradecir.

**Caso histórico que motivó la norma:**
`vault_standard_upgrade --to latest` devolvía `{"ok": true}` habiendo aplicado
**cero** migraciones. `_version_index()` comparaba `"v39.0"` contra un
`VERSION_ORDER` que solo contiene versiones mayores (`"v39"`), devolvía `-1`, y
`_pending_migrations()` devolvía `[]` en silencio. Toda la ruta de migración
estaba muerta desde v36 y nadie lo notó, porque la respuesta de un upgrade vacío
era idéntica a la de un upgrade correcto.

**Cómo lo previene el estándar:**
- Contrato: `declared_returns` en `tool-spec.json` debe incluir al menos un campo
  de `WORK_INDICATORS` (`changed`, `applied`, `count`, `migrations_applied`,
  `fixes_applied`, `skipped`, `no_op`, `indexed`, `created`…).
- Audit: `vault_noop_audit --check` compara el catálogo contra una **baseline
  congelada** en `scripts/noop-baseline.json`.
- Gate: `vault_noop_audit --strict` falla solo si aparecen infractoras **nuevas**.

> **Por qué baseline y no guard duro.** Al introducir la norma, la inmensa
> mayoría de las tools con side effects no exponía indicador (el conteo vivo lo
> da `vault_noop_audit --check`, no este documento). Un guard que falla en
> decenas de sitios se desactiva el primer día — que es exactamente cómo mueren
> los guards. La baseline congela la deuda
> conocida: no bloquea el trabajo existente, pero **no puede crecer**. Toda tool
> nueva nace conforme, y cada tool que se corrige sale de la baseline y ya no
> puede volver a entrar. La deuda es visible y monótona decreciente, que es una
> propiedad más fuerte que un cero inalcanzable.

---

### AP-38 — Vocabulario validado después de escribir, no antes

**Severidad: high · Enforcement: guard+audit · Introducida: v39.0**

**Regla:** Un campo con vocabulario cerrado se normaliza **en el punto de
escritura** y rechaza lo que no pueda derivar. Validarlo en un audit posterior
no es enforcement: es documentar una intención y confiar en que alguien la
compruebe. Y si varias tools publican vocabularios distintos para el mismo
campo, el vocabulario no existe — hay varios, compitiendo.

**Caso histórico que motivó la norma:**
CN-03 declara `STATUS_VOCAB` (12 valores) y `vault_norms --audit` lo comprueba
desde v38. Un censo sobre **17 vaults reales en producción, 2.929 notas**,
encontró **54 valores distintos de `status`, de los cuales el 6% era canónico**;
de los 12 valores del vocabulario, solo 4 llegaron a usarse alguna vez.

Dos causas, y la segunda es la incómoda:

1. **El audit no lo ejecuta nadie.** En las **1.356 ejecuciones de tools
   registradas** en los `.tool-trace.json` de ese parque, `vault_norms` no
   aparece **ni una vez**. 41 de las 88 tools del catálogo no se han ejecutado <!-- cifra histórica: censo del parque en v39, con 88 tools en el catálogo -->
   jamás. Los agentes escriben; no gobiernan. Un enforcement que depende de que
   alguien se acuerde de invocarlo es enforcement en el papel.
2. **Los valores no canónicos los escribía el propio estándar.** El más
   frecuente, `implementado` (205 notas), lo emitía `vault_pattern_save`, que
   traía su vocabulario **y su propia máquina de transiciones**. En total el
   toolkit publicaba **nueve** vocabularios de `status` en competencia y
   auditaba contra uno solo. `vault_preferences` llegaba a documentar
   *"alineado con `vault_norms.STATUS_VOCAB`"* con sus dos únicos valores
   (`active`, `revoked`) fuera de él. El agente que escribía `implementado`
   estaba **obedeciendo a la tool**, no ignorándola.

**Cómo lo previene el estándar:**
- **Normaliza antes de emitir.** `STATUS_SYNONYMS` + `normalize_status()`
  llevan cualquier valor al canónico en `vault_write`, antes de escribir. Cubre
  español e inglés porque el parque los mezcla dentro de la misma nota.
- **Rechaza lo indecidible.** `1-fixed-6-pending` es un informe de progreso, no
  un estado: `normalize_status` devuelve `None` y la escritura falla. Inventarle
  un canónico sería peor que rechazarlo — el error dejaría de verse y se
  heredaría en cada nota que lo copiase.
- **Conserva lo que no era estado.** `resuelto (v0.58)` → `status: verified` +
  `status_note: v0.58`. No-derogación aplicada al dato: normalizar no puede ser
  destruir.
- **Separa los dos ejes.** `pass` de un test o `mitigating` de un incidente son
  información real que `verified` no expresa. Cada dominio conserva su
  vocabulario **íntegro** en su propio campo (`test_result`, `incident_state`,
  `pattern_state`…) vía `DOMAIN_STATUS_VOCABS`, y `status` queda reservado al
  ciclo de vida de la nota. Las flags de CLI no cambiaron: cambió en qué campo
  aterriza el valor.
- **Posición fija.** Un `status` que llegaba dentro de `meta` salía por el bucle
  genérico del final, detrás del bloque CIA y de `agent`. Mismo campo, distinto
  sitio según por dónde hubiese entrado el dato — que es justamente lo que hace
  que un formato deje de serlo. Ahora se emite siempre en la misma posición.
- **Guard de código fuente.** `tests/test_status_vocabulary.py` falla si un
  script emite `status:` sin pasar por `status_frontmatter_lines()`, o si
  declara una lista de estados que el registro no conoce. Ese guard encontró dos
  bypasses más durante la propia corrección.

**Cobertura medida:** de las 609 notas del parque con `status`, **608 se
normalizan** (99,8%). El único irreducible es el informe de progreso, y se
conserva íntegro en vez de traducirse.

> **Por qué guard duro y no baseline, al revés que AP-37.** AP-37 congeló su
> deuda porque el trabajo pendiente estaba en 52 tools y un guard que falla en
> decenas de sitios se desactiva el primer día. Aquí el punto de escritura es
> **uno** —`generate_frontmatter`— más ocho tools con eje propio, todas
> corregidas en el mismo cambio. Con la deuda ya saldada, la baseline no
> protegería nada: solo dejaría la puerta abierta.

---

### AP-39 — Vocabulario abierto sin memoria

**Severidad: medium · Enforcement: guard+audit · Introducida: v39.0**

**Regla:** Un campo con vocabulario **abierto** —los tags— admite términos
nuevos, pero deja constancia de cuál se introdujo, quién lo hizo, cuándo y en
qué nota. Sin ese registro no hay continuidad: cada sesión empieza sin saber
qué palabras usó la anterior, y el vocabulario crece sin converger nunca.

**Caso histórico que motivó la norma:**
El mismo censo de **17 vaults reales (2.929 notas)** midió **1.180 tags
distintos para 6.358 usos**. El **45% aparece en una sola nota**. Hay **55
familias de casi-duplicados** conviviendo (`ci-cd` / `cicd` / `ci_cd`,
`pattern` / `patterns`, `migracion` / `migración`). Y el dato que cierra el
diagnóstico: la **tasa de invención es plana a lo largo de tres meses**
(37% → 36% → 34% → 27% → 36%). Si los agentes estuviesen aprendiendo el
vocabulario del vault, esa curva bajaría. No baja porque no hay nada que
recuerde por ellos.

La causa vuelve a estar en el código, no en el agente: `vault_write` tenía una
función de sugerencia que leía `registry["tags"]`, una clave que el
`tag-registry.json` **no tiene** desde que las facetas viven bajo
`canonical_tags`. La sugerencia llevaba versiones sin dispararse una sola vez.
Inventar un tag costaba exactamente lo mismo que reutilizar uno: cero.

**Por qué la respuesta no puede ser la de AP-38.** Un vocabulario cerrado
rechaza lo que no reconoce, y hace bien. Uno abierto que rechaza empuja al
agente a **omitir el campo** — y entonces lo que se incumple es AP-26, con el
agravante de que una nota sin tags no aparece en ninguna búsqueda. Tampoco vale
traducir a la fuerza al término más parecido: adivinar destruye la palabra que
quizá era la correcta, y el error se hereda en cada nota que la copie.

**Cómo lo previene el estándar:**
- **Colapsa solo lo que es demostrablemente la misma palabra.** `normalize_tag`
  (acentos, mayúsculas, separadores) y `singular_tag` (plurales inequívocos)
  llevan `CI_CD`, `ci cd` y `CI/CD` al mismo `ci-cd`. Es la misma clase de
  normalización que `normalize_status`, y se detiene donde empieza la conjetura:
  no hay colapso por similitud.
- **Admite el término nuevo y lo anota.** `vault_write` llama a
  `vault_tags.apply_vocabulary()` **antes** de emitir el frontmatter; una vez la
  nota está en disco —y no antes, porque anotar una escritura que falló es
  memoria falsa— `record_new_tags()` la registra en la bitácora append-only
  `19_Audits/vocabulary/tag-ledger.json` con `introduced_by`, `introduced_at` y
  `first_note`. Inventar sigue siendo posible; deja de ser silencioso.
- **Bitácora, no índice.** `tag-index.md` se regenera y refleja el presente. La
  bitácora responde otra pregunta —*quién introdujo esta palabra y cuándo*— y
  por eso es append-only: reescribirla la convertiría en un índice más.
- **Audit y heal.** `vault_norms --audit` reporta las familias de variantes que
  conviven (deuda anterior al guard) y los términos en uso que no son canónicos
  ni constan en la bitácora. `vault_tags --backfill-ledger` retro-anota el
  vocabulario ya existente usando el `agent` de la nota donde cada término
  aparece por primera vez, marcado como `backfill` para no confundirlo con lo
  registrado en vivo.

**Dos defectos de lectura que salieron al implementarla**, ambos AP-05 dentro
del propio toolkit: `vault_tags` mantenía su **propia lista literal de
secciones**, congelada en 18 carpetas, así que dejaba de escanear cada sección
nueva del estándar sin que nada fallara; y tenía su **propio parser** del campo
`tags` que solo entendía la forma inline, mientras el audit usaba el parser
compartido. El audit reportaba términos que el heal no podía tocar. Ambas
lecturas ahora salen de la fuente única.

---

### AP-40 — Contrato publicado que la CLI rechaza

**Regla:** el contrato de argumentos de una tool lo declara su `argparse`, no el
catálogo. Un parámetro publicado que la CLI no acepta no es documentación
desactualizada: es una tool que **no funciona nunca**.

**Severidad:** high · **Enforcement:** `guard+audit` · **Introducida en:** v39

El servidor MCP compone la invocación como `--<param>` **literal** a partir del
nombre declarado en el catálogo. Un param que no existe como flag largo en el
script produce `unrecognized arguments` en cada llamada. La tool aparece en
`tools/list`, se puede seleccionar, se puede invocar — y falla siempre.

Medido al implementar esta norma: **45 de las 82 tools conciliables** publicaban
al menos un parámetro inexistente. `vault_impact` ofrecía `path`/`depth` cuando
la CLI pide `--changed`/`--max-hops`; `vault_test_save` ofrecía
`name`/`type`/`coverage` cuando pide `--title`/`--test_type`; `vault_search`
ofrecía `project`/`limit` cuando pide `--query`/`--folder`/`--tag`. Más de la
mitad de la superficie MCP era inalcanzable.

**Por qué duró tanto sin que nada lo señalara.** Existía un guard de sincronía
—`vault_mcp_catalog --check`— y estaba en verde: comparaba el JSON generado
contra el catálogo Python del que se genera. **Dos copias de la misma
equivocación coinciden perfectamente.** Un guard solo protege si compara contra
algo que pueda contradecirle; aquí lo único capaz de contradecir al catálogo es
el `argparse` del script.

**Cómo se cierra:**

- **`argparse_params(script)`** lee los `add_argument` del script por AST y deriva
  nombre, tipo (`store_true` → boolean, `nargs` → array, resto → string),
  `required` y `choices`. Los **posicionales no se publican**: no hay forma de
  pasarlos como `--flag`.
- **`reconciled_params(tool)`** publica la intersección con la realidad, y
  conserva la descripción escrita a mano cuando el nombre coincide — el catálogo
  aporta la prosa (*para qué* sirve el argumento), `argparse` aporta la verdad
  (*cómo* se llama). Una tool sin script legible mantiene su contrato declarado:
  la reconciliación no deroga.
- **`vault_mcp_catalog --check-params`** audita el **JSON ya generado**, que es lo
  que el servidor consume de verdad, contra el `argparse` real. `vault_norms
  --audit` lo incorpora, de modo que el recorrido que un agente siempre corre
  ve un catálogo roto sin tener que sospecharlo.
- **Heal:** `vault_mcp_catalog --sync`.

`tests/test_catalog_params.py` (13 tests), incluida la prueba activa del guard:
inyectar un flag inventado en una copia del JSON tiene que hacerlo fallar.

---

### AP-41 — Máquina de estados declarada sin verificar

**Regla:** un estado que no controla su transición es una etiqueta, no un ciclo
de vida. Si `STATUS_TRANSITIONS` declara las aristas válidas, alguien tiene que
recorrerlas en el momento de escribir.

**Severidad:** high · **Enforcement:** `guard+audit` · **Introducida en:** v39

`STATUS_TRANSITIONS` existe desde v38: las 12 transiciones del ciclo de vida,
`planned → draft → in-progress → reviewed → approved → implemented → verified →
deprecated → obsolete → archived`. Está bien formada, y
`tests/test_status_vocabulary.py` lo comprueba —dominio idéntico a
`STATUS_VOCAB`, todo destino alcanzable—. Su **único consumidor en todo el repo
era ese test**. Ningún script la importaba.

Consecuencia: `vault_write` validaba que `status` perteneciera al vocabulario,
nunca que la transición fuera legal. Una nota `archived` podía volver a `draft`,
o saltar de `planned` a `verified` sin pasar por revisión. Es la forma exacta del
fallo que este estándar ya se reprocha una vez —**declarar sin ejecutar**— con la
agravante de que había un test en verde: verificaba que el grafo estuviera bien
dibujado, no que alguien lo recorriera.

**Tres defectos más en el mismo sitio.** Para comprobar una transición hay que
leer el frontmatter previo, y al abrir ese camino apareció por qué nadie lo había
usado: la extracción de `id` y `createdAt` estaba escrita **dentro de la rama del
`else`**, es decir en el caso en el que la nota *no* existe y el contenido previo
es la cadena vacía. La regex no encontraba nada nunca. Medido en el sandbox:

- **la identidad de la nota se destruía en cada actualización** — `id` nuevo y
  `createdAt` reseteado en cada escritura, así que ninguna referencia por id
  sobrevivía a una edición;
- **el `id` devuelto no era el de la nota** — `generate_frontmatter` acuñaba un
  `uuid4` y el resultado acuñaba otro, de modo que un agente que guardara el id
  devuelto guardaba una referencia que no existe en ningún sitio;
- **una actualización que no mencionaba `status` degradaba la nota a `draft`**,
  porque caía al valor por defecto. Corregir una frase en una nota `verified` la
  devolvía a borrador.

**Cómo se cierra:**

- **guard** — `vault_write` lee el frontmatter de la nota en disco con el parser
  compartido (no con una regex propia) y rechaza la transición que no está en la
  máquina, citando los destinos válidos: *«desde `draft` solo se puede pasar a
  archived, in-progress, reviewed»*. Y dice de quién es la culpa cuando el salto
  es correcto: **la que está mal es la máquina, no la nota**.
- **conservación** — una escritura que no menciona `status` mantiene el estado
  previo; `id` y `createdAt` sobreviven; el `id` del resultado es el del archivo.
- **idempotencia de formato** — `createdAt` vuelve de PyYAML como
  `...+00:00` cuando en disco estaba como `...000Z`. Los dos son ISO 8601 válido
  y ningún guard de contenido se queja, pero el campo cambiaba de forma en cada
  relectura. `vault_lib.canonical_utc()` lo devuelve a la forma con la que el
  estándar escribe: **leer y reescribir tiene que ser idempotente**.
- **audit** — el guard solo detiene el futuro. Lo ya ocurrido está en
  `.history/`: cada versión guardada es el estado anterior de la nota, así que la
  secuencia de `status` a lo largo del historial es la traza real de la máquina.
  `vault_norms --audit` la recorre ordenada por marca de tiempo y reporta las
  transiciones ilegales ya escritas.
- **no hay heal, y es deliberado.** El estado actual es un hecho; el camino
  irregular es justamente la información que interesa. Se anota, no se reescribe.

`tests/test_status_machine.py` (21 tests), incluidas la transición ilegal
rechazada, el estado terminal sin salida, la identidad estable a lo largo de
varias actualizaciones y el audit sobre un historial fabricado.

---

### AP-42 — Tool publicada sin haberse ejecutado nunca

**Categoría:** process · **Severidad:** high · **Enforcement:** `guard+audit` ·
**Introducida en:** v39

Una tool entra en el catálogo MCP porque responde a `--help` y porque su entrada
existe. `--help` demuestra una sola cosa: que el `argparse` se construye. No
demuestra que el módulo importe sus dependencias, ni que el ejemplo documentado
sea aceptado por la CLI, ni que la salida sea el JSON que el contrato promete.

Esa distancia se llena de defectos silenciosos, y hay medición: **41 de 87
tools** fallaban el primer barrido. La causa dominante —36 de las 41— era que el
`example` del catálogo usaba flags que la propia CLI rechazaba con exit 2. Es
**AP-40 trasladado a la superficie de documentación**: el usuario copia el
ejemplo del README y no funciona. El resto eran contratos de salida (texto para
humanos donde se prometía JSON) y `example` con las comillas sin cerrar, que ni
siquiera se dejan convertir en una línea de comandos.

#### Qué exige el smoke, y qué no

`vault_smoke` ejecuta el ejemplo documentado de cada tool contra una **copia
desechable** del vault de pruebas —así un ejemplo con escritura no contamina el
sandbox ni a la tool siguiente— y pide tres cosas, deliberadamente pocas:

1. que la tool termine dentro del timeout,
2. que su salida sea JSON,
3. que ese JSON tenga un campo `ok`.

**Un `ok: false` bien formado es un aprobado.** El ejemplo apunta a rutas que el
sandbox no tiene, y rechazarlas educadamente *es* el contrato. Lo que se
persigue es el fallo mudo: el traceback, el stdout vacío, el cuelgue.

La invocación no se escribe a mano: se toma del `example` del catálogo, que es
lo que la documentación le promete al usuario. Si el ejemplo documentado no
corre, el defecto es real aunque la tool funcione con otros argumentos.

#### Baseline en cero

Se aplicó el precedente de AP-37 —congelar la deuda conocida, que solo puede
encoger— pero **no hizo falta usarlo**: las 41 quedaron corregidas en la misma
versión, así que la baseline nació en 0 y la norma es un guard duro desde el
primer día. No hay nada que readmitir.

Las tools sin invocación posible —un servicio HTTP que por diseño no retorna— se
declaran en `SIN_SMOKE` **con su motivo**. Omitirlas del barrido en silencio
sería exactamente el fallo que la norma persigue.

`tests/test_smoke.py` (17 tests): la invocación derivada del ejemplo, las
comillas que no llegan al argumento, el modo `--json` pedido a quien lo declara,
la exención con motivo, el sandbox que no se toca, y la baseline que no puede
crecer.

---

### AP-43 — Norma sin refuerzo en el punto de uso

**Categoría:** governance · **Severidad:** high · **Enforcement:** `guard+audit` ·
**Introducida en:** v39

El catálogo de normas está completo, versionado y con guards. Y aun así el
agente que documenta el vault **no lo tiene delante mientras trabaja**: se entera
de que una norma existe cuando la incumple, y solo si esa norma es una de las 14
que previenen, no una de las 33 que se limitan a detectar en un audit que puede
no correrse nunca. El refuerzo llega tarde, fuera de contexto, o no llega.

Una norma que el agente no ve en el momento de escribir no gobierna la
escritura: gobierna el post-mortem.

#### El vault habla, y habla de lo que acaba de pasar

`vault_errors.wrap_main` —el único punto por el que ya pasa la salida de las 97
tools— añade a cada resultado un bloque `vault_says` derivado de `NORM_CATALOG`
(registro canónico: se lee, nunca se duplica) y del estado real de esa llamada:

| `moment` | Cuándo | Qué refuerza |
|---|---|---|
| `blocked` | una norma frenó la llamada | esa norma exacta, y que el rechazo *es* la norma funcionando, no un fallo de la tool |
| `wrote` | hubo escrituras, medidas en el ledger AP-37 | cuántas notas cambiaron y qué auditar después |
| `read` | no cambió nada | una norma de esa tool, con su señal de incumplimiento |

El foco **rota** entre las normas que gobiernan la tool. Repetir siempre la misma
la vuelve invisible a la segunda semana, y un refuerzo que se deja de leer es
peor que ninguno porque da la sensación de estar cubierto.

`VAULT_VOICE=0` silencia el bloque; `VAULT_VOICE=verbose` entrega descripción,
señal y prevención de cada norma aplicable. Un fallo de la voz **nunca** puede
romper una tool.

#### Por qué vive en `wrap_main`

Una capa de refuerzo que hubiera que invocar tool por tool sería exactamente el
registro-que-nadie-consume: el fallo característico de este estándar, el mismo
que produjo `STATUS_TRANSITIONS` sin consumidor (AP-41) y un guard de catálogo
que se comparaba consigo mismo (AP-40). Se engancha donde la salida ya pasa, o
no se engancha.

`vault_voice --coverage` cierra el círculo por el otro lado: una norma sin
`tools_enforcing` ni `tools_detecting` no se pronuncia jamás —existe para el
auditor y no para quien escribe— y `vault_norms --audit` la nombra.

`tests/test_voice.py` (19 tests), incluido el que impide que esto se convierta en
prosa: una tool real, ejecutada de verdad, tiene que devolver `vault_says`.

---

### AP-44 — Verificación autoconsistente: la tool se certifica a sí misma

**Categoría:** quality · **Severidad:** critical · **Enforcement:** `guard+audit` ·
**Introducida en:** v39

Una tool escribe o mide con un criterio propio y verifica el resultado **con ese
mismo criterio**, en vez de con el que usa el consumidor real: Obsidian al
resolver un enlace, el parser de Mermaid al dibujar, YAML al leer un frontmatter,
el audit del propio estándar al juzgar la nota que otra tool acaba de escribir.

La tool queda internamente coherente, y por eso mismo **ciega a su propio
fallo**: no puede detectar el error porque lo comete en los dos lados de la
comparación.

Es más caro que un bug corriente. Un guard que falla se arregla; un guard en
verde que apunta al sitio equivocado **dirige el trabajo hacia donde no hay
problema** — reescribir enlaces que funcionan, "corregir" diagramas válidos,
retaguear notas ya etiquetadas. Y cada una de esas reescrituras es una
oportunidad nueva de romper algo que estaba bien.

#### Los cinco casos que dieron la norma

Todos encontrados en una misma sanación, sobre un vault real preexistente:

| Tool | Criterio propio | Criterio del consumidor | Coste medido |
|---|---|---|---|
| `vault_graph_fix` | indexa destinos por `title:` | Obsidian: nombre de fichero o `aliases:` | enlaces declarados reparados que el lector ve muertos |
| `vault_audit` | ídem, al contar enlaces rotos | ídem | 86 rotos reportados donde había 37 |
| `vault_audit` | regex por líneas para el frontmatter | `yaml.safe_load` | 45 notas etiquetadas, reportadas sin tags |
| `vault_mermaid_check` | patrones anclados con `^` | gramática real de Mermaid | 23 de 23 `undefined_node` falsos, a −2 pts cada uno |
| `vault_init` | escribe primers sin `status` | `vault_audit`, del mismo estándar | 18 de 18 primers reprobados por su propio generador |

Los dos últimos son la variante más incómoda: **el estándar reprobando lo que el
estándar produce**.

#### El síntoma que el guard detecta

De los cinco, uno es automatizable sin ambigüedad: **un wikilink que solo
resuelve por `title:`**. Obsidian resuelve `[[X]]` por nombre de fichero o por
`aliases:`, nunca por `title:`. Ese enlace está verde para el tooling y muerto
para quien lee, y la brecha entre ambos criterios es exactamente la lista que
emite el guard.

`vault_norms --audit` lo reporta con la reparación concreta: **añadir el título a
los `aliases:` del destino**, no reescribir los puntos de llamada. El texto
legible de un enlace es contenido; sustituirlo por un slug degrada la nota para
arreglar una métrica, que es el error que esta norma previene.

AP-44 no se confunde con AP-14: un destino que no existe en ninguna forma es un
enlace roto, y va a otra lista de trabajo — crear la nota, no añadir un alias.

#### Por qué `vault-sandbox/` no basta

Ninguno de los cinco se habría visto contra el vault de pruebas del repo. Lo
genera el propio estándar y **comparte sus supuestos**: escribe los alias que sus
tools esperan, los diagramas que su parser reconoce, el frontmatter que su lector
entiende. Un vault que nunca discrepa no puede revelar una discrepancia.

Corolario operativo: toda medida nueva se contrasta al menos una vez contra un
vault preexistente ajeno al estándar. La copia se sana; el original se conserva
intacto, y las dos se auditan **con el mismo código** — auditar el "antes" con la
herramienta vieja y el "después" con la nueva mide la herramienta, no el vault.

`tests/test_ap44_verificacion_autoconsistente.py` (7 tests) y
`tests/test_audit_resuelve_como_obsidian.py` (8 tests), incluido el que exige lo
contrario del guard: que resolver por `title:` **siga** contando como roto, para
que la corrección no se convierta en la excusa para esconder el problema.

---

### AP-45 — Cobertura sin evidencia: la nota existe para llenar la sección

**Severidad:** high · **Enforcement:** `guard+audit` · **Detecta:**
`vault_norms --audit`, `vault_audit`

Una nota se crea porque una sección estaba vacía, no porque hubiera algo que
afirmar. Su cuerpo son encabezados y marcadores de pendiente —`_Pendiente_`,
`TODO`, `— No detectados`— y no enlaza con nada.

Sube la cobertura y baja la fiabilidad. El conteo de notas dice que la sección
está cubierta, el `healthScore` la cuenta como nota real, y el siguiente lector la
abre esperando contenido. **Es más caro que la ausencia**, porque la ausencia sí se
ve: un hueco invita a llenarlo, un relleno declara que ya está hecho y nadie
vuelve.

El caso que la motivó es del propio estándar. `vault_onboard`, ejecutada por
primera vez contra un repositorio real, emitía ocho notas de concepto cuyo cuerpo
entero era `_Pendiente. Leer la sección del README._`, más cinco ADRs numerados sin
nombre. Ninguna tool lo reprobaba: para el conteo eran trece notas, para el health
score eran cobertura, y para quien las abría eran nada. El generador que las
escribió creía estar documentando.

#### El guard exige las dos condiciones

Se reporta la nota cuyo cuerpo, quitados andamiaje y marcadores, queda vacío **y**
que además no tiene wikilinks salientes. Cada condición por separado tiene usos
legítimos, y confundirlas rompe el guard por donde más duele:

- Una nota de **puros enlaces** es prosa cero y valor alto —un índice temático—:
  ahí el enlace *es* la afirmación.
- Un **primer** de `vault_init` con `status: template` es andamiaje declarado. El
  relleno miente sobre su naturaleza; el primer no.
- Un **índice de sección vacío** refleja una sección vacía. Reportarlo es culpar al
  espejo.
- Nada dentro de `vault-backups/` se reporta: un backup es una foto del pasado, y
  auditarlo multiplica cada hallazgo por el número de copias.

El marcador se reconoce como **línea entera**, o como aparte envuelto en énfasis de
principio a fin. No por prefijo — el primer intento sí lo hacía, y «Pendiente de
revisar el retry, pero el flujo ya está descrito arriba» desaparecía entera siendo
una frase que afirma dos cosas. Es el mismo defecto de `PLACEHOLDER_PATTERNS` en
`vault_audit`, o sea AP-44 otra vez: decidir con criterio propio en vez de mirar lo
que hay.

#### El conflicto con AP-03, y por qué se resolvió a favor de esta

`AP-03` penaliza los índices de sección vacíos. Pero `18_Bugs`, `19_Audits` y
`20_Quarantine` son secciones **dirigidas por eventos**: estar vacías es su estado
correcto mientras no haya pasado nada, y poblarlas al arrancar sería inventar bugs
y auditorías que no ocurrieron. Una norma pedía llenar lo que la otra prohíbe
inventar. `vault_audit._SECCIONES_POR_EVENTO` lo resuelve a favor de AP-45, y las
tools que pueblan un vault declaran ese vacío en su salida
(`sections_left_empty_by_design`) para que se lea como estado correcto y no como
trabajo pendiente.

**El vacío declarado es información. El vacío sin declarar es ambiguo, y por eso se
rellena.**

`tests/test_ap45_cobertura_sin_evidencia.py` (20 tests), la mitad dedicados a la
frontera: lo que el guard **no** debe arrastrar por delante.

---

### AP-46 — Frontmatter a mano: cada tool es su propio escritor

**Severidad:** high · **Enforcement:** `guard+audit` · **Detecta:**
`vault_norms --audit`, `vault_audit`

Veintiséis tools montan el frontmatter concatenando líneas; tres importan el write
path canónico. Cada concatenación es un **segundo autor del formato sin guard
detrás**: el bloque se cierra o no, `type:` está o no, la fecha lleva el formato de
quien la escribió.

Lo que lo hace caro es *cuándo* se ve. No al escribir —la tool devuelve `ok: true`
porque el fichero se creó, que es lo único que comprobó—, sino al auditar, y para
entonces la nota ya es el dato que alguien va a leer. `vault_migrate_docs` cortaba
el documento por la línea 7 y llevó versiones publicándose con el bloque de
frontmatter sin cerrar: Obsidian leía la nota entera como metadatos y su cuerpo
desaparecía. Es la misma forma que produjo 22 implementaciones de `slugify` y tres
verdades para la lista de secciones — una fuente única declarada en la
documentación y N implementaciones en el código (AP-05).

#### Se valida la salida, no se reescriben las 26 tools

La corrección obvia —migrar los 26 constructores a `vault_write`— es la cara y la
que rompe cosas. La barata es comprobar el resultado en el único punto por el que
todas pasan de todos modos: `vault_io.atomic_write_text` **relee** el bloque que va
a escribir con `yaml.safe_load`, que es lo que usa quien consume la nota, y no con
un regex por líneas. Eso es AP-44 aplicado al generador, y deja la adopción de
`vault_write` como una mejora gradual en vez de un requisito previo.

Qué bloquea y qué solo registra:

- **Bloquea** el `---` que abre y nunca cierra, y el bloque que no parsea como
  YAML. Ninguna de las dos cosas es intencional nunca: no hay caso legítimo que
  perder.
- **Registra sin bloquear** el frontmatter que parsea pero sale sin `type:`, en
  `vault_io.frontmatter_degradations()`. Hay escrituras legítimas sin tipo, y tirar
  el estándar entero por eso sería peor; callarlo sería AP-37.
- **No exige** que todo `.md` lleve frontmatter: quien no abre bloque no está
  incumpliendo nada, y exigirlo aquí sería inventar una norma por la puerta de
  atrás.
- **No mira** `vault-backups/`, `.history/` ni `20_Quarantine/`: ahí el bloque roto
  es justamente el dato que se guardó para poder repararlo después.

El audit mira el texto **crudo**, no el frontmatter ya parseado, porque
`parse_frontmatter_with_body` devuelve `{}` tanto para «no tiene» como para «lo
tiene y está roto» — y esa indistinción es exactamente lo que dejó pasar el
defecto de v39.2.

`tests/test_ap46_write_path_unico.py` (9 tests): el guard, el audit sobre notas ya
escritas en disco, y las cuatro fronteras que no debe cruzar.

Contrastado contra vaults ajenos al estándar (regla 7), 377 notas: **un hallazgo,
cero falsos positivos**. Un ADR con `title: ADR: Remediación…` sin comillar — los
dos puntos del propio título rompen el YAML, `ScannerError`, y el bloque entero
deja de existir para quien lo lee. Lo escribió una tool concatenando líneas y
`status: implementado` llevaba dos meses en una nota cuyos metadatos no parseaba
nadie.

---

### AP-47 — Artefacto derivado desfasado: el índice dejó de reflejar el disco

**Severidad:** high · **Enforcement:** `guard+audit` · **Introducida:** v39.3

**Síntoma:** el agente busca una nota que existe, `vault_search` no la devuelve, y
el agente la vuelve a escribir. La duplicación no es un descuido suyo: es la
consecuencia lógica de un índice que miente. Al revés duele igual — una entrada
que apunta a un fichero borrado se encuentra y luego no se puede abrir.

**Causa:** el vault es la fuente de verdad; `99_Index/search-index.json` y
`99_Index/graph.json` son **proyecciones** suyas. Cualquier escritura que no pase
por `vault_write` —un editor, otra tool, un agente remoto, un `git pull`— deja la
proyección atrás. Eso es consistencia eventual, y es la elección de diseño del
estándar: sin base de datos, sin embeddings, sin servicio externo. Lo que no es
aceptable es que el desfase **no se mida**.

**Lo que se estaba midiendo hasta v39.2:** `vault_reindex --check` comprobaba
`len(notes) > 0`. Un índice con una sola entrada sobre un vault de trescientas
notas devolvía `index_ok` — una puerta que no mide lo que dice medir (familia
AP-37), y precisamente en la tool cuya única razón de existir es reconciliar.
Medido al escribir esto:

| vault | notas en disco | en `search-index` | nodos en `graph` | veredicto anterior |
|---|---|---|---|---|
| `vault-sandbox` | 111 | 110 | 100 | `index_ok` |
| vault real ajeno | 317 | 290 | 232 | `index_ok` |

**Cómo se enforce:** `vault_reindex.index_coherence()` contrasta las dos
direcciones —`missing_in_index` (invisible para la búsqueda) y `stale_in_index`
(entrada huérfana)— y `vault_reindex --check` sale 1 cuando hay desfase.
`vault_norms --audit` delega en esa misma función y emite **un** hallazgo por
vault, no uno por nota: el defecto es del índice, no de cada nota que falta en él.
Remedio: `vault_reindex`.

Dos decisiones que van con la norma:

- **El grafo se informa pero no veta.** `graph.json` solo se regenera con
  `--graph`; contarlo como fallo convertiría el check en ruido permanente en todo
  vault que no lo pide. Su desfase se reporta en `graph_drift` para que sea
  visible sin ser bloqueante.
- **La comprobación y la reconstrucción comparten el enumerador**
  (`_notas_en_disco`). Si el `--check` contase con criterio propio mediría algo
  distinto del `--fix`, y reportaría un desfase que `vault_reindex` no cierra
  nunca (AP-44).

Contraste contra material ajeno al estándar (regla 7): el vault real citado arriba
reporta `21 nota(s) en disco fuera del índice … (311 en disco / 290 indexadas)`;
`vault-sandbox`, recién reconstruido, queda limpio. Tests en
`tests/test_ap47_indice_refleja_disco.py`.

**Escrituras en lote: la proyección al día, una vez y no por nota.**
`atomic_write_text` mantiene las proyecciones al escribir: regenera el `index.md`
de la sección, mete la nota en la búsqueda, la refresca en el grafo y deja la
traza. Nota a nota eso es correcto y, en un sanador que toca cientos de notas,
inservible. Medido el 2026-10-14 con cProfile sobre una copia de un vault ajeno:
`vault_frontmatter_completar --apply` tardaba 2990 s, y el 95 % era regenerar la
sección tras cada escritura; `vault_graph_fix --apply --auto-fix-safe` moría por
el watchdog de 60 s con 184 de sus 202 s en lo mismo.

`vault_io.escrituras_en_lote()` es el contrato para quien escriba muchas notas.
Dentro del lote, cada escritura solo **apunta** su sección y su nota. Al salir
—también por excepción— cada sección se regenera una vez, con un solo
inventario de nombres; el grafo se refresca una vez con todas las notas, después
de las secciones, porque los `index.md` que estas crean son nodos; y la traza
(`trazas_en_lote`) se escribe junta al final. Un lote anidado no cierra nada: lo
cierra el de fuera. El resultado tiene que ser el de escribir nota a nota, y
así se comprueba: comparando el árbol de dos copias, no el contador.

- `vault_frontmatter_completar`: 2990 s → 32 s, el vault queda igual.
- `vault_graph_fix --apply --auto-fix-safe`: 107 s sin lote → 15 s, mismo
  árbol salvo la traza y el orden de inserción de `notes` en `search-index.json`.

Lo que el lote **no** hace: mientras dura, el `index.md` de la sección va por
detrás, y un sanador nuevo que no lo abra vuelve a pagar una regeneración por
nota. La otra ruta de `vault_graph_fix` (`apply_fix`) y el resto de sanadores
siguen sin lote; está declarado como deuda en `vault_blueprint.DEUDA_DECLARADA`
(`sanadores_sin_lote`). Tests en `tests/test_escrituras_en_lote.py` y
`tests/test_vault_graph_fix.py`.

---

### AP-48 — Implementación paralela por camino de acceso

**Severidad:** critical · **Enforcement:** `guard+audit` · **Introducida:** v39.5

**Síntoma:** la misma tool publicada tiene dos implementaciones, y cuál se ejecuta
depende de por dónde entres. No es una fachada sobre un núcleo común: son dos
cuerpos de código que nadie contrasta, con un solo nombre y un solo contrato
publicado — así que el contrato describe como mucho a uno de los dos.

Es AP-05 (múltiples fuentes de verdad) desplazado del dato al camino de ejecución,
y se le parece poco en lo que importa. Dos definiciones de un vocabulario acaban
divergiendo y alguien lo nota al leerlas; dos implementaciones divergen **en
silencio**, porque cada una tiene su propio público. La suite prueba una, el
agente ejecuta la otra, y las dos están verdes.

**Medido en v39.5.** El servidor MCP declaraba un `JS_NATIVE_TOOLS` sin una sola
mención en este manifiesto: nueve tools con backend nativo en Node, siete de ellas
con script Python del mismo nombre. Ninguna de las siete compartía un solo campo
de envelope con su contrato de `00_System/tool-spec.json`:

| tool | devolvía por MCP | declara el contrato |
|---|---|---|
| `vault_graph` | `nodes`, `edges`, `totalNodes` | `savedTo`, `written`, `created`, `stats` |
| `vault_fundamentals` | `compliance_pct`, `passed` | `path`, `total`, `fundamentals` |
| `vault_tokens` | `per_file`, `total_tokens` | `action`, `entries`, `grand` |
| `vault_graph_inspect` | `broken_links`, `orphans` | `near_duplicates`, `metrics`, `severity` |

Y la divergencia peor no era de forma sino de efecto: `jsNativeGraph` no tiene un
solo `writeFile`. Un agente llamaba `vault_graph` por MCP, recibía `ok: true`, y
el grafo se quedaba sin regenerar — **AP-37 y AP-47 servidos a la vez por el único
camino que un agente real usa**. `vault_smoke` recorre las 91 tools del catálogo, <!-- cifra histórica: catálogo de v39.5, cuando se midió AP-48 -->
pero ejecuta el `.py`: probaba exactamente la implementación que el agente no toca.

**Prevención:** backend nativo solo para lo que **no tiene** implementación en
Python — quedan las dos de base64, que nunca la tuvieron. Todo lo demás cae al
runner, que es donde vive el contrato publicado. Las siete implementaciones
desplazadas no se borran (no-derogación): se anotan `superseded_by:` y salen del
despacho. El guard vive en `vault_mcp_catalog --check-contracts` y lee el `.mjs`,
porque es lo que se ejecuta — una lista paralela en Python sería el mismo defecto
que la norma persigue.

**Se comprueba por comportamiento, no por lectura del código:** se llama la tool
por MCP y se contrasta el envelope contra el contrato, y en el caso de
`vault_graph` el `st_mtime_ns` de `99_Index/graph.json` antes y después. Es el
criterio del consumidor y no el propio (AP-44). Tests en
`tests/test_ap48_implementacion_paralela.py`.

---

### AP-49 — Vínculo resuelto en tiempo de import

**Severidad:** high · **Enforcement:** `guard+audit` · **Introducida:** v40.0

Un módulo deriva su ruta, su configuración o su dependencia en el momento de
**importarse**, no en el de usarse. `SYSTEM_DIR = VAULT_ROOT / "00_System"` a nivel de
módulo se evalúa una sola vez, cuando el intérprete carga el fichero, y desde ahí es una
constante.

Lo grave no es la constante: es que **la API pública que promete cambiarla deja de
funcionar sin decirlo**. `set_vault_root()` existía desde hacía versiones, `CLAUDE.md` la
declaraba fuente única de la raíz en runtime, y no podía reapuntar ninguno de los 82
vínculos congelados que había en 62 módulos. La tabla de fuentes de verdad decía una cosa
y el código hacía otra, y nada lo comprobaba porque cada módulo era coherente consigo
mismo — el mismo mecanismo que AP-50 describe para las decisiones.

**Cómo se nota antes de medirlo:** las pruebas necesitan subprocesos para aislarse unas de
otras; `set_vault_root()` no cambia dónde escribe una tool; dos vaults no pueden coexistir
en el mismo intérprete. Son tres síntomas de un solo defecto, y el primero es el que más
tiempo se tolera porque parece una peculiaridad de los tests.

**Prevención:** la raíz y sus derivadas **se reciben, no se importan**. El dominio toma un
contexto (`VaultContext`, inmutable, con la raíz y su origen de confianza dentro) y el
adaptador lo construye por llamada; si un módulo necesita una ruta, la resuelve tarde. Los
puertos son `typing.Protocol` — sin herencia, sin framework y sin una dependencia nueva
fuera de stdlib + PyYAML.

**Medido:** 82 vínculos congelados en 62 módulos al declarar la norma, **0** ocho fases
después. Guard: `vault_arch --check`, que vigila además la otra mitad —el nombre
`VAULT_ROOT` importado sin alias—, porque un vínculo se puede reintroducir por la vía del
import tanto como por la de la asignación.

---

### AP-50 — Decisión duplicada sin dueño declarado

**Severidad:** high · **Enforcement:** `guard+audit` · **Introducida:** v40.1

**Síntoma:** la misma **decisión** —qué valores son válidos, cuál es el default,
cómo se escapa un campo— se toma en más de un punto de uso, y ningún registro
declara quién manda. No es AP-05: aquel habla de un **dato** con dos fuentes, y
se ve porque las dos copias divergen. Esto se ve cuando ya divergieron, que es
tarde.

Lo que lo hace caro es que cada copia parece correcta en su sitio.
`SEVERITIES = ['critical', 'high', 'medium', 'low']` no está mal escrito en
ninguno de los catorce ficheros donde se midió; está mal que sean catorce y que
nada los compare. El día que el registro cambie, la copia que se quede atrás
rechazará un valor válido o aceptará uno inventado, y ningún test lo notará
porque cada fichero sigue siendo coherente consigo mismo.

**Medido en v40.1** por sus tres guards: **0 copias de vocabulario, 0 lecturas de
entorno sin declarar, 0 vocabularios sin contexto dueño**. Eran 14 copias del
vocabulario en 13 módulos —cuatro como `choices=` de argparse y diez como
constante— y 13 variables de entorno con su default escrito en cada punto de
lectura, de las que solo seis estaban documentadas. Dos ya habían divergido
antes de que existiera el guard: `VAULT_VOICE` se comparaba contra `'verbose'`
en un módulo y contra `'0'` con default `'1'` en otro, y `VAULT_MCP_LOG` estaba
declarada como fichero de log mientras el único código que la lee la usa como
nivel con default `'info'`.

El caso que cerró la norma fue el frontmatter. Diecisiete `*_save` lo escribían
a mano —AP-46, que llevaba versiones declarada y no tenía dónde cumplirse— con
**cuatro criterios de escapado conviviendo en el mismo vault**: `json.dumps`,
`yaml_scalar`, f-string crudo y comillas escritas a mano dentro de un f-string.
Cada uno parecía correcto en su fichero. Juntos guardaban `Rotación` como
`Rotación` en tres tools, y producían YAML inválido en cuanto un valor
llevaba `: ` — en cuyo caso la nota pierde **todo** el frontmatter al leerse:
sin id, sin tags, sin tipo, y sin error en ninguna parte.

**El dueño es la mitad que faltaba.** `vault_norms.DOMAIN_STATUS_VOCABS` ya había
resuelto esto para `status` en v39 y se quedó solo: compartir la constante evita
la copia, pero no contesta quién decide cuándo cambia. Por eso cada entrada del
registro declara el contexto acotado que manda sobre ella, y ese contexto tiene
que existir en `vault_arch.CONTEXTS`.

**Prevención:** registro canónico con dueño, consumidores derivados, guard sin
baseline. Los vocabularios cerrados en `scripts/vault_vocabulario.py`, la
configuración en `scripts/vault_entorno.py`, el escapado del frontmatter en
`vault/autoria/frontmatter.py` (hoy reexporta a su dueño en el núcleo,
`vault/kernel/frontmatter_escritura.py`: lo escriben todos los contextos y desde
Autoría cada escritor ajeno que lo adoptaba cruzaba una frontera), y
`vault_arch --check` fallando si aparece una
copia, una lectura sin declarar o un vocabulario huérfano. **Sin baseline a
propósito**: las catorce copias se saldaron al declarar el registro, así que la
puerta nace en cero y una baseline solo serviría para admitir la número quince.
Lo que ya tiene registro canónico no se copia: se declara `derivado_de` y se
resuelve al llamarse, nunca al importarse (AP-49).

**Se comprueba contra la salida, no contra el código:** los diecisiete `*_save`
quedaron congelados en un test de caracterización capturado **antes** de tocar
nada —envelope y nota, con los volátiles normalizados— y la unificación se
aceptó porque **ningún envelope cambió**. Los siete cambios de nota son los
buscados, y están en el dorado del mismo commit. Esa caracterización, tomada
antes del refactor, destapó por sí sola cuatro defectos que ningún test veía,
todos de la misma familia: un error de invocación del usuario presentado como
fallo crítico interno de la tool. Tests en
`tests/test_ap50_decision_duplicada.py` y
`tests/test_caracterizacion_de_los_save.py`.

---

### AP-51 — La tool culpa al dato de su propio fallo

**Severidad:** high · **Enforcement:** `guard+audit` · **Introducida:** v40.1

Una tool falla al leer o al interpretar algo, se traga el fallo y devuelve un
vacío que el llamante no puede distinguir de un resultado legítimo. El error
deja de ser un error y pasa a ser un **hecho sobre el vault**: el informe que lo
agregue dirá que N notas no tienen aliases, y no será cierto — es que no se
pudieron leer.

```python
try:
    fm = read_frontmatter(p) or {}
except Exception:
    return []          # el llamante lee "esta nota no tiene aliases"
```

**No es lo mismo "no hay" que "no pude mirar",** y esa es toda la norma. AP-44
cubre la mitad de arriba —verificar con el criterio del consumidor y no con el
propio—; esta cubre la de abajo, que es el mecanismo por el que un fallo propio
acaba pareciendo un dato malo. Salió al ejecutar contra un vault **ajeno al
estándar** (regla 7): tres tools declaraban inválidas notas que Obsidian leía
sin problema. Las notas estaban bien; el criterio que las medía, no.

**Lo que la norma no prohíbe es capturar amplio.** Prohíbe capturar amplio y
callarse: devolver `ok: false` con el error es correcto, porque el llamante
recibe la mala noticia y decide. Capturar `FileNotFoundError` tampoco infringe —
es un criterio, el autor sabe qué tolera y por qué. Lo que infringe es
`except Exception: return []`.

**Nace con baseline, por la misma razón que AP-37,** que empezó en 55 y llegó a
0: la primera medición encontró deuda en decenas de módulos, y un guard que
falla ahí se desactiva el primer día — que es como mueren los guards. La
baseline solo puede encoger, y su clave es `módulo:línea`, no un contador por
módulo: una baseline por conteo se "salda" arreglando un sitio y estrenando
otro, que es justo la regresión que el audit existe para ver. La cifra viva la
da `vault_blame_audit --check`; no se escribe aquí, porque una cifra escrita a
mano en el manifiesto es exactamente lo que AP-47 persigue.

**El propio detector estrenó el fallo que persigue.** La primera versión midió
101 sitios porque clasificaba `except yaml.YAMLError` como captura amplia: son
`ast.Attribute` y no `ast.Name`, así que caían en la rama del `except` desnudo.
Contaba como infracción justo las capturas más precisas del repo — quince falsos
positivos, y el error era el de AP-44 cometido dentro del guard. Por eso la
medida es por AST y no por texto: un detector que buscara la cadena
`except Exception` no distinguiría devolver un vacío de devolver un envelope con
`ok: false`, que es toda la distinción que la norma sostiene.

Guard: `vault_blame_audit --check --strict`. Tests en
`tests/test_ap51_culpar_al_dato.py`.

---

## Patrones recomendados

Los siguientes patrones fueron identificados en auditorías reales de vaults en producción. Complementan los antipatrones: donde los APs describen qué no hacer, los PATs describen qué sí funciona.

---

### PAT-1 — Canonical source anchoring

**Regla:** Un dominio = una nota canónica rica. Todas las referencias desde otros contextos son wiki-links hacia esa nota canónica, nunca copias del contenido.

**Cómo aplicar:**
1. Al crear documentación sobre un tema (ej: JWT), crear UNA nota canónica en la sección más apropiada (`07_Knowledge/concepts/jwt.md`).
2. En notas de otros proyectos o secciones, referenciar con `[[jwt]]` — nunca copiar el contenido.
3. Si la misma nota necesita aparecer en múltiples contextos, crear una nota "bridge" mínima que tenga el wiki-link y 1-2 líneas de contexto local.

**Señal de implementación correcta:** `vault_audit()` muestra 0 `canonicalShadow` y 0 `crossFolderDuplicates`. Cada tema tiene exactamente una nota con backlinks desde múltiples lugares.

---

### PAT-2 — Stub enrichment gradient

**Regla:** Un stub con ≥ 3 líneas reales no se elimina — se enriquece progresivamente en cada sesión que lo toca. La eliminación solo se aplica a skeletons (0 líneas reales) y deceptive skeletons (AP-20).

**Cómo aplicar:**
1. Al encontrar un stub durante una sesión: si tienes información relevante, enriquecer con al menos 3 líneas adicionales antes de continuar.
2. Usar `meta: { status: "stub", expand_by: "YYYY-MM-DD" }` para marcar stubs con fecha límite de expansión.
3. `vault_audit()` reporta stubs sin actualización en >14 días — esos son los candidatos a eliminar (no todos los stubs).

**Señal de implementación correcta:** Los stubs del vault tienen `status: stub` y fecha `expand_by`. Los stubs sin esa metadata son sospechosos de ser skeletons disfrazados.

---

### PAT-3 — Duplicate chain resolution

**Algoritmo estándar para resolver duplicados detectados por `vault_audit()` (canonicalShadow o crossFolderDuplicates):**

```
1. Identificar la nota canónica:
   - Mayor número de backlinks (vault_graph)
   - Más contenido (líneas de texto real)
   - Ubicación más apropiada según taxonomía del vault

2. Registrar la eliminación ANTES de borrar:
   vault_change_log --action deleted --path {nota-no-canonica} \
     --reason "Duplicate of {nota-canonica}" --agent {agente}

3. Mover la no-canónica a 10_Migrated/:
   vault_change_log --action moved --path {nota-no-canonica} \
     --new_path 10_Migrated/duplicates/{slug}.md \
     --reason "Archived: canonical is {nota-canonica}"

4. Actualizar wiki-links rotos:
   grep -r "[[stem-no-canonica]]" vault/ → reemplazar con [[stem-canonica]]

5. Verificar con vault_audit() que canonicalShadow se redujo
```

---

### PAT-4 — Phased audit execution

**Regla:** Las auditorías masivas del vault se ejecutan en 4 fases atómicas y verificables. Cada fase completa antes de iniciar la siguiente.

| Fase | Qué hace | Herramienta | Criterio de completitud |
|---|---|---|---|
| 1. Snapshot | Captura estado inicial | `vault_drift_detect --mode snapshot` | Archivo `.drift-snapshot.json` creado |
| 2. Detección | Identifica issues sin modificar nada | `vault_audit()` | JSON con todos los issues, sin cambios al vault |
| 3. Resolución | Aplica fixes en orden de menor a mayor riesgo | `vault_write`, `vault_change_log` | Cada fix verificado antes del siguiente |
| 4. Verificación | Compara contra snapshot inicial | `vault_drift_detect --mode report` | Score mejorado, 0 regresiones |

**Por qué importa:** Auditorías no-faseadas mezclan detección y corrección, generando loops donde la corrección de un issue introduce otro. La fase de snapshot permite rollback si algo sale mal.

---

### PAT-5 — Frontmatter as provenance chain

**Regla:** Los campos `migratedFrom` + `createdAt` + `updatedAt` + `agent` forman una cadena de custodia completa para cada nota. Sin esta cadena, es imposible auditar de dónde vino un dato o qué agente lo introdujo.

**Campos obligatorios de provenance:**

| Campo | Quién lo llena | Cuándo |
|---|---|---|
| `id` | `vault_write` automático | Al crear la nota |
| `createdAt` | `vault_write` automático | Al crear la nota |
| `updatedAt` | `vault_write` automático | En cada actualización |
| `agent` | El agente que escribe | En cada `vault_write` call |
| `migratedFrom` | `vault_migrate_docs` | Solo en migraciones |

**Señal de implementación correcta:** `vault_audit()` reporta 0 notas sin campo `agent`. Cualquier nota puede rastrearse hasta el agente que la creó y cuándo.

---

### AP-52 — El error se emite fuera del contrato del catálogo

**Síntoma.** Una tool falla, lo dice, y lo dice mal:

```bash
$ python scripts/vault_merge.py
{"ok": false, "error": "action='merge' requires --source"}
```

La frase es correcta. El contrato, no. `vault_errors.emit_error` construye el
envelope desde `ERROR_CATALOG` y añade `error_code`, `category`, `severity`,
`recovery` y `timestamp`. Un `{"ok": False, "error": "..."}` escrito a mano no
añade ninguno de los cinco.

**Por qué importa.** Porque el consumidor no lee la frase: **decide por el
código**. El servidor MCP y `cli/` deciden si reintentar, abortar o pedir
permiso mirando `error_code` y `recovery.action`. Sin ellos, un fallo con
recuperación conocida llega como un fallo opaco, y al agente que lo recibe
solo le queda adivinar — o peor, parsear el mensaje con un regex, que ata su
lógica a la redacción de una cadena que nadie considera contrato.

Es **AP-05 aplicada al contrato de error**: existe un registro que declara cómo
se nombra y cómo se recupera cada fallo, y 158 sitios que lo deciden por su
cuenta. Y es **AP-51 vista desde el otro lado**: allí el fallo se disfrazaba de
dato; aquí llega honestamente como fallo, pero desnudo de todo lo que lo hace
accionable.

**De dónde salió.** De la caracterización maliciosa: invocar las 94 tools de
forma malformada y mirar **cómo** fallan, no si fallan. Dos sondas —invocación
vacía y flag desconocido— sobre toda la superficie:

| Sonda | Resultado |
|---|---|
| `--parametro-que-no-existe` | 92/92 tools Python rechazan por argparse (exit 2 + `usage:`) |
| sin argumentos, con `required_args` declarados | 45/45 rechazan por argparse |
| sin argumentos, sin `required_args` | invocación legítima: `ok: true` es su contrato |

El grueso estaba limpio. El hallazgo no era una tool que se cayera: era la
**forma** del envelope cuando fallaba bien.

> Nota de método. La primera versión de la sonda clasificó 26 tools como
> "éxito ante basura" por devolver `ok: true` sin argumentos. Era falso: para
> esas tools invocar sin argumentos **es** su contrato. La sonda medía con su
> propio criterio —"sin argumentos = malformado"— en vez de con el declarado
> en `required_args` del `tool-spec.json`. AP-44 cometida dentro de la
> caracterización, y por segunda vez en dos normas seguidas: el detector de
> AP-51 también estrenó el fallo que perseguía.

**Señal.** Un literal `{"ok": False, "error": ...}` en el camino de salida de una
tool; un envelope de fallo sin `error_code`; un consumidor que lee `message` con
un regex para saber qué pasó.

**Prevención.** Emitir por `emit_error(tool, CODIGO, mensaje)`. Si el código no
existe, añadirlo a `ERROR_CATALOG` — que es donde vive la decisión de cómo se
recupera ese fallo. Añadir el código cuesta una línea; no añadirlo traslada el
coste a cada consumidor, para siempre.

**Quién escribe el envelope, cuando el que falla es el dominio.** La regla de
arriba dice *cómo* se emite un error. Falta la mitad que costó nueve versiones
decidir: **quién lo emite**. Un vault gobernado tiene código de dominio —el que
sabe que una carpeta ya está registrada, o que un manifiesto no lleva huella— y
código de herramienta —el que le habla al consumidor—. Si el dominio construye
el envelope, cumplir AP-52 obligaría a que importase el catálogo de errores, y
un dominio que sabe qué es un `recovery.action` ha dejado de ser dominio: es la
herramienta escrita en otro directorio.

La frase se parte en dos mitades, cada una con dueño:

| Mitad | Quién | Qué sabe |
|---|---|---|
| **La causa** | el dominio (`vault/kernel/fallos.py`) | qué pasó, en su propio vocabulario, sin saber que existe un JSON |
| **La recuperación** | la herramienta (`vault_errors.emit_fallo`) | qué código del catálogo le corresponde y qué puede hacer el consumidor |

Tres consecuencias que no son de estilo:

1. **La traducción vive en un solo sitio.** La tabla causa → código repartida
   entre los adaptadores serían varios módulos decidiendo por su cuenta qué
   código le toca a una causa que no es suya: AP-57 cometido al cumplir AP-52.
2. **El dominio levanta, no devuelve.** Un fallo devuelto como valor se ignora
   por olvido —basta con no mirar `ok`—, y entre los casos cubiertos está el
   borrado del vault sin confirmar. Que el adaptador tenga que escribir el
   `except` es el punto: es la frontera, y ahí es donde se decide qué ve el
   consumidor.
3. **El código que falta se añade al catálogo, no se aproxima.** Mapear «backup
   inexistente» a `FILE_NOT_FOUND` habría entregado un `recovery` que manda
   buscar entre las notas. Un `recovery` que no recupera es peor que ninguno,
   porque el consumidor sí lo obedece. Varias causas pueden compartir código
   cuando de todas se recupera igual; cuál fue viaja en `causa`.

Y una restricción que sobrevive a la mejora: **los campos declarados estables
siguen saliendo.** Que el envelope gane `error_code` no autoriza a que pierda
`error` o `hint`. Mejorar la salida por debajo es exactamente la clase de
cambio que rompe a un consumidor en nombre de cumplir una norma.

**Enforcement.** `vault_error_contract --check --strict`, por AST. Medido en
v40.2: **158 sitios en 58 módulos**. Nace con baseline por la misma razón que
AP-37 —que empezó en 55 y llegó a 0— y que AP-51: un guard que falla en 158
sitios se desactiva el primer día, y un guard desactivado no protege nada. La
baseline **solo puede encoger**, y llegó a cero en v40.29 sobre el alcance
completo —el cero de v40.6 lo era sobre `scripts/`, y v40.9 lo reabrió al
ensanchar el alcance—. Una baseline vacía deja el fichero en pie con la lista
vacía: una entrada borrada no se distingue de una que nadie volvió a mirar. Lo
que **no** puede hacer una baseline vacía es servir de prueba de vida del
detector; eso lo prueban sus casos de detección, y el test que usaba lo primero
como si fuera lo segundo se cambió de sentido a conciencia en vez de
arrastrarse.

**Límite declarado.** El guard mide **forma, no flujo**: un `dict` con
`ok: False` y pinta de envelope que no lleva `error_code`. No sigue el valor
hasta stdout, porque eso exige análisis de flujo y uno a medias produce falsos
negativos silenciosos — peor que un falso positivo visible. La consecuencia es
que algunos sitios contados son envelopes internos que nunca se imprimen. Están
en la baseline, no bloquean, y quien salde su módulo los verá y decidirá.
Declararlo es parte de la norma: un guard que promete una precisión que no tiene
es la clase de afirmación no falsable que AP-37 persigue.

---

### AP-53 — El historial se afirma a mano y nadie lo contrasta con git

**Síntoma.** Una línea de documentación afirma un hecho del historial:

```
### v39.0 — 2026-07-25 `git: 00731c6`
```

El commit `00731c6` existe. Es de **2026-08-05**. La entrada llevaba once días de
adelanto sobre la realidad y nadie podía notarlo, porque nada leía esa línea
contra `git`.

**Por qué importa.** El hash y la fecha existen en dos sitios: en git, donde son
el dato, y en la documentación, donde son una copia escrita a mano. Es AP-05
aplicada al historial. Y es AP-47 en su forma menos visible: AP-47 persigue
cifras escritas a mano —cuántas tools, cuántas normas— y una fecha de release o
un hash de commit son exactamente la misma clase de dato derivable, solo que
nadie los lee como una cifra y por eso escaparon al guard que ya existía.

**Lo medido.** Primera pasada sobre el changelog de este manifiesto, en v40.7:

| Medida | Valor |
|---|---|
| Entradas de changelog | 55 |
| Con hash real (no `—`, no `pending`) | 31 |
| Hashes que no existen en git | **0** |
| Fechas que contradicen a su commit | **5** |

Que los 31 hashes existan es la buena noticia: ninguno inventado. Las cinco
fechas eran cuatro de un día y una de once. La de once, v39.0, arrastra además un
commit de fijado que corrigió el hash (`13bf9ca -> 00731c6`) **sin tocar la
fecha**. Esa corrección parcial es el modo de fallo típico: quien corrige mira el
dato que le falló, no el que viajaba pegado a él.

**El huevo y la gallina, que es lo que empuja a escribirlo a mano.** La entrada
debe citar el hash del commit que la introduce, y ese hash no existe hasta que el
commit está hecho — y la entrada forma parte de ese commit. La salida adoptada fue
un ritual de dos commits:

```
feat: v40.6 — …                                    (changelog con `git: pending`)
docs: fijar hash del changelog v40.6 (git: pending -> bf8ba6d)
```

Aparece ocho veces en las últimas veinte entradas del historial. Tiene dos costes
que nadie había escrito. El segundo commit depende de acordarse: si se olvida, el
`pending` queda publicado, y el guard que existía —derivado de `CURRENT_VERSION`—
no lo caza hasta la versión **siguiente**. Y el hash publicado apunta a un commit
que no contiene la entrada que lo cita, de modo que el comando que el propio
changelog recomienda para navegar (`git show <hash> -- vault-obsidian-architecture.md`)
enseña el manifiesto sin ella.

**Prevención.** Derivar el dato del repositorio y comprobarlo en una puerta:

```bash
python scripts/vault_changelog_check.py --check --strict
```

Verifica cuatro cosas — que el hash exista y sea un commit, que la fecha coincida
con la de **autoría** (`%as`, no `%cs`: un rebase reescribe la segunda y
estrenaría divergencias falsas), que ninguna versión ya cerrada publique
`pending`, y que el orden sea decreciente.

Y una norma que solo prohibiera no bastaría aquí, porque el paso manual seguiría
siendo manual. `--fijar-hash` lo convierte en comando: sustituye el `pending` de
la versión en curso por el hash real y toma la fecha del commit en vez de
conservar la escrita a mano. No commitea — escribe el manifiesto y devuelve el
mensaje sugerido; una tool de gobernanza que tocase el historial por su cuenta
dejaría de ser un guard.

**Sobre la no-derogación.** Las cinco fechas se **corrigieron**, no se anotaron.
El preámbulo del changelog ya lo autoriza: «solo se corrigen errores factuales
(hashes, rutas, conteos)». La no-derogación prohíbe reescribir la historia; no
prohíbe que la historia diga la verdad. Queda aun así una baseline que solo puede
encoger, para el caso que no se pueda corregir —una entrada cuyo commit deje de
existir tras un filtrado del historial—, porque una puerta que nace en rojo se
desactiva. Hoy está vacía.

**Contraste contra material ajeno (regla 7).** Un vault de fuera conserva cinco
copias archivadas de este manifiesto, la más antigua de v27. Tres conservan el
changelog y el patrón las lee enteras —35/35, 37/37 y 27/27 entradas—, así que
el guard no es ciego a un formato que no acabe de escribir él mismo. Dos son
copias migradas que perdieron la sección: ahí devuelve `PARSE_FAILED`, no un
informe limpio, que es la diferencia entre «no hay problemas» y «no supe leer el
fichero» —y es exactamente el modo de fallo de AP-44 aplicado a este guard—. Las
dos copias con changelog completo ya traían `fuera_de_orden` y
`fecha_divergente` desde mayo: las cinco fechas corregidas no eran un desliz
reciente, llevaban meses publicadas.

El contraste destapó además un defecto en el consumidor, no en la medida:
`comprobar()` tiene dos formas de envelope —el informe y el error—, y el test
que delegaba en ella pedía `problems` sin comprobarlo, de modo que sobre una de
esas copias reventaba con `KeyError` en vez de fallar diciendo qué pasó. Las dos
formas son disjuntas a propósito; el consumidor decide por `ok` y `error_code`,
no adivinando qué claves vinieron.

---

### AP-54 — El lock falla y se escribe igual

**Enforcement:** `guard` · **Severidad:** high · **Introducido:** v40.7

**Síntoma.** `vault_sdd_init` se pasaba del timeout de 60 s de la tool. Moría
dejando `docs/sdd/` a medio escribir, y lo hacía **después** de imprimir
`Generated 14 files` y `Drift status: PASS`. Durante dos comprobaciones eso me
llevó a la conclusión equivocada —creer que el generador no derivaba las normas
del registro— cuando lo que pasaba era que no llegaba a escribirlas.

**Medida.** Instrumentando la adquisición de locks durante una generación real:

| Lock | Tomas | Fallidas | Espera total |
|---|---|---|---|
| `.tool-trace.json.lock` | 26 | 13 | 65,14 s |

Trece por cinco segundos exactos: el `timeout=5` de `log_trace`, consumido
entero, trece veces.

**Las dos causas, que conviene no confundir.** La espera venía de que
`file_lock` no era reentrante: un hilo que volvía a pedir un lock que él mismo
sostenía se bloqueaba contra sí mismo hasta el deadline. Eso se corrige **una
vez**, en el kernel, y ya está hecho — `file_lock` concede la reentrancia por
hilo sin volver a adquirir nada, y solo el bloque más externo libera.

Lo que esta norma vigila es la otra mitad, la que se repite en cada llamante: qué
se hace cuando el lock falla. `vault_errors_trace` caía a
`_append_trace_entry(use_atomic=False)` — escribir el fichero de trazas **sin
lock**, justo mientras quien sí lo tenía lo estaba reemplazando.

**Por qué el razonamiento habitual es al revés.** Quien escribe ese handler
piensa que perder el dato es peor que escribirlo sin sincronizar. Pero un
`TimeoutError` significa que *otro lo tiene tomado ahora mismo*: la escritura del
handler no es una carrera improbable, es la única situación en la que ese código
llega a ejecutarse. La lentitud era el síntoma visible; la escritura sin
sincronizar era el defecto.

**Prevención.** Descartar la escritura o propagar el error. Nunca escribir sin
el lock que se acaba de no conseguir.

```bash
python scripts/vault_arch.py --check --strict   # el patrón sale en `unsynced_writes`
```

El detector busca por AST un `with file_lock(...)` dentro de un `try` cuyo
handler contenga una llamada de escritura. **Omitir** la escritura no se marca:
esa es la respuesta correcta, y `vault_quality_check` ya la tenía —lo que
confirma que la norma distingue las dos reacciones y no persigue a todo el que
toca un lock—.

**Lo que la corrección destapó debajo.** Arreglar la reentrancia hizo visible un
bucle que llevaba latente desde siempre: `atomic_write_text` sanea el texto, y
cuando aplica algún arreglo llama a `log_encoding_fixes`, que llama a
`log_trace`, que vuelve a escribir el fichero de trazas — que se vuelve a
sanear. Medido en un solo `vault_risk_save`: **196 escrituras del trace donde
debía haber una**. Estaba escondido porque el camino que lo dispara era
exactamente el lock reentrante que fallaba, y la rama sin saneado a la que caía
rompía el ciclo **por accidente**. Un defecto tapado por otro defecto: al
corregir el de abajo, el de arriba salió entero.

La corrección es que el trace se escribe con `sanitize=False` — es JSON que
genera el propio módulo, no hay nada que sanear que no hayamos escrito
nosotros—. Y de paso quedó claro un segundo error de medida: el fichero de
trazas entraba en el ledger de AP-37, así que el indicador de trabajo **subía
con el número de errores registrados**, que es justo lo contrario de lo que
mide. La telemetría se declara en `vault_io._NO_ES_TRABAJO` y no cuenta;
escribirla sigue ocurriendo, solo deja de contarse como trabajo sobre el vault.

---

### AP-55 — El catálogo de normas se certifica a sí mismo

**Enforcement:** `guard+audit` · **Severidad:** high · **Introducido:** v40.10

**Síntoma.** El catálogo publica, norma a norma, qué tools la hacen cumplir y
cuáles la detectan. Los dos campos se escriben a mano. Nada los cruza con lo que
las tools hacen, así que la cobertura publicada es una promesa: se lee como un
hecho verificado y no lo es.

Lo caro no es la lista. Es el guard. `vault_voice.coverage()` existe justo para
detectar normas mudas, y comprueba que una norma tenga `tools_enforcing` o
`tools_detecting` **leyendo `tools_enforcing` y `tools_detecting`**. Verifica el
catálogo contra el catálogo. Da verde sobre las 47 afirmaciones que ningún módulo
respalda, y no porque falle: porque es estructuralmente incapaz de verlas.

Es AP-44 cometido dentro del guard de AP-43, y es la tercera vez que el mismo
error aparece en tres sitios distintos —el test de cruces de v40.8, el cero de
AP-52 medido sobre un subconjunto en v40.9, y este—. El patrón que los une: **el
criterio de verificación salía del propio objeto verificado.**

**La forma general.** Dos registros canónicos que hablan del mismo hecho no
pueden contradecirse sin que algo falle. Medido en v40.10:

- **54 valores de `tools_*` que no resolvían.** `"vault_norms --audit"` mezcla la
  tool con su flag; ningún consumidor puede buscarlo en `mapa_de_grupos()`. El
  flag no es parte de la identidad de la tool y se ha retirado.
- **AP-22 declarada `critical`** mientras `vault_audit` la penalizaba con 2
  puntos por unidad y tope 5, frente a los 5 y tope 15 de AP-24, que el catálogo
  llamaba `high`. Seis versiones con los dos registros invertidos. Manda el que
  se ejecuta (regla 3): AP-22 pasa a `medium`.
- **47 afirmaciones de cobertura sin traza.** Ninguna línea del módulo nombrado
  menciona la norma que dice aplicar. `AP-05` —severidad `critical`— nombra
  `vault_graph_inspect` como detector, y esa tool no la menciona en ninguna parte.

**Qué mide el guard, y qué no.** `vault_norms_coherence --check --strict` cruza
el catálogo con el código y con `vault_audit.PENALIZACIONES`. La traza **no
demuestra enforcement**, y no se presenta como si lo hiciera: `vault_write`
podría rechazar AP-12 sin escribir nunca la cadena `"AP-12"`. Demuestra lo
contrario, que es lo útil — si el código no nombra la norma en ninguna parte,
nadie puede seguir la afirmación hasta el sitio que la cumple. Un guard que
prometiera medir enforcement real sería justo la afirmación no falsable que
AP-37 persigue.

Las 47 entran en baseline que solo puede encoger. Se saldan de dos formas
honestas: que el código nombre la norma en el sitio que la aplica, o que el
catálogo deje de afirmar una cobertura que no tiene. Ampliar la baseline es la
tercera y no lo es.

**Saldadas en v40.11, y lo que hizo falta para saldarlas.** La baseline quedó en
`claims: []`. Al triarlas apareció que **la mayoría no eran coberturas falsas
sino mal atribuidas**: AP-27, AP-28 y AP-30 nombraban `vault_validate` o
`vault_quality_check` teniendo entrada propia, con nombre y peso, en
`vault_audit.PENALIZACIONES`. El catálogo no mentía sobre *si* la norma se
aplica; mentía sobre *quién*. Tres rutas, y cada claim se resolvió leyendo la
función que supuestamente la cumple —nunca por grep—:

- **Reatribuir**, cuando la norma se aplica en otra tool.
- **Nombrar la norma en la función que la cumple**, no en la cabecera del
  módulo: una mención de cabecera hace pasar la medida sin llevar a nadie al
  sitio, que es saldarlo haciendo trampa.
- **Retirar la cobertura** y declarar el hueco.

El grep sirve para **descartar** —si nadie la nombra, nadie puede seguirla—,
nunca para **confirmar**. El contraejemplo estaba en el propio dato:
`vault_audit` emite `"norm": "CN-01"` sobre un hallazgo de *scaffold*, que es una
etiqueta equivocada. Confirmar por grep habría cerrado CN-01 reatribuyéndosela, y
eso es el AP-44 que esta tool existe para detectar, cometido al saldar su propia
deuda.

**Dos campos nuevos, porque faltaba vocabulario.** `tools_del_patron` para los
`recommended`: un PAT-x no se detecta, se sigue, y sus ocho afirmaciones eran un
error de categoría contado como deuda. Y `cobertura_descubierta: "<motivo>"`, la
única forma de que un campo requerido quede vacío. **No es una exención**: es el
único sitio del catálogo donde la ausencia de detector se ve al leer la norma en
vez de deducirse de un `[]`, y el guard también muerde en la dirección inversa —
declararse descubierta *y* nombrar tools que la aplican es la misma contradicción
del revés. Cinco normas la declaran hoy: AP-01, AP-02, AP-04, AP-08 y **AP-05,
la única `critical` sin detector**, nombrada aquí y en la capa 7 del plano
porque un hueco de ese tamaño no se guarda en un campo.

**C6 — el hueco en la dirección contraria.** C2 mide afirmaciones sin código;
nadie medía código sin afirmación. Seis entradas de `vault_audit.PENALIZACIONES`
—`orphans`, `stale`, `stuck_patterns`, `stale_projects`, `missing_updated` y
`cia_penalty`— restaban del healthIndex con `norma: null` desde v19. Cada una
declara ahora su norma o se declara **métrica sin norma** con el motivo escrito:
una nota sin enlaces entrantes no incumple nada, y un proyecto parado es un hecho
del proyecto. `missing_updated` es la excepción incómoda y se deja escrita como
tal: sus cinco hermanas de familia tienen norma propia y ella no. No se le
inventa una para tapar el hueco. **C6 nace en cero y sin baseline** — una
baseline aquí permitiría añadir una penalización sin decidir qué norma la
sostiene, que es justo el vacío que la medida cierra.

**C9 — lo que una norma dice de sí misma no se contradice.** C1–C7 cruzan la
norma con el código o con otra norma; nadie leía una norma contra sí misma.
C9 lo hace con cuatro reglas, todas decidibles sin interpretar:
- una `critical` con enforcement `recommended`;
- un patrón con severidad, o un antipatrón con `N/A`;
- una `introduced_version` posterior a la vigente;
- una norma con `superseded_by` que conserva `tools_enforcing`.

Nace en cero y sin baseline. La cuarta regla mira hoy un universo vacío —ninguna
norma del catálogo está sustituida— y lo dice en `superseded_norms_total`, para
que el cero no se lea como una comprobación superada.

**C10 — la máquina de estados y quien la describe.** Los tests de
`STATUS_TRANSITIONS` ya vigilan el vocabulario, la alcanzabilidad y los
sinónimos, y C10 no lo repite. Mide lo que nadie cruzaba:
- un estado desde el que no se llega a ningún terminal;
- una transición de un estado a sí mismo;
- una máquina sin terminal;
- un ciclo de `LIFECYCLE_REGISTRY` que solapa a medias con el vocabulario de
  dominio de su tool.

En la última, iguales es coherente y disjuntos es otro eje —el ciclo de riesgo
publica el tratamiento, no el estado—. La primera medida encontró el caso real:
el SDD publicaba NCR como `open / closed` mientras `vault_ncr_save` acepta cinco
estados. Una máquina de estados publicada incompleta es una contradicción entre
dos registros del mismo hecho, que es lo que AP-55 persigue.

**C8 — un sanador que sube otra norma.** Cada sanador de
`vault_norms_catalog.SANADORES` repara sus normas, y nadie medía qué les hacía
a las demás. C8 tiene dos mitades:
- **La estática**, en `--check`: todo sanador del catálogo declara cómo se ejecuta
  en lote (`SANACION_EN_LOTE`) o por qué no puede (`SANADORES_SIN_LOTE`). Si no
  lo declara, sale en `healers_undeclared`.
- **La dinámica**, en `--colisiones`: cada sanador corre sobre una copia nueva
  del vault, auditada antes y después, y el original no se toca. Una norma ajena
  que sube es una colisión (`collisions`), y una propia que sube es
  `self_worsening`.

Se compara por pares (norma, ruta), no por totales. Un hallazgo nuevo en una nota
que antes no parseaba (AP-46) y que el sanador dejó legible es `unmasked`: ya
estaba, y el sanador lo dejó a la vista. Contarlo como colisión acusaría al que
sana. Un sanador que no cambió nada sale en `healers_idle`, porque cero
colisiones de quien no trabajó no prueba nada (AP-60).

La primera medida, sobre copias de dos vaults ajenos, encontró dos colisiones
reales y las dos se arreglaron en su sitio:
- el `index.md` que crea el gancho de escritura no entraba en la búsqueda (AP-47);
- el respaldo de `vault_fix_brackets` estrenaba una carpeta en la raíz (CN-02).

Además encontró un desenmascaramiento: el ADR-004 de /ans. Solo mide lo que
`vault_norms --audit` emite (`observable_norms`).

**Distinguida de AP-44.** AP-44 se comete al verificar: la tool mide con su
propia normalización y queda ciega a su error. AP-55 está en el dato antes de que
nadie verifique: dos registros canónicos afirman cosas distintas sobre el mismo
hecho. Se pueden dar por separado, y en v40.10 se dieron juntos — que es
precisamente por lo que conviene tenerlos separados por escrito.

---

### AP-56 — Frontmatter presente que el consumidor no puede leer

**Enforcement:** `guard+audit` · **Severidad:** high · **Introducido:** v40.12

**Síntoma.** La nota abre `---`, escribe sus claves y, para `yaml.safe_load`, no
tiene frontmatter: ni id, ni tags, ni tipo, ni estado. El bloque **se ve** al
abrir el fichero, y por eso nadie lo revisa. El dato parece estar y no está.

**Cómo salió.** Midiendo cuatro vaults consumidores con la regla 7. Doce notas,
dos causas:

- **Escalar sin escapar** (nueve de doce). `title: Overview: demo` no es un
  mapeo. Es el defecto que v40.2 ya arregló *en el camino de escritura*.
- **Delimitador sin cerrar** (tres). El bloque nunca se cierra, así que el
  parser se traga la nota entera y revienta cientos de líneas más abajo, dentro
  de un bloque de código. El mensaje de YAML —`while scanning a block
  scalar`— señala **dónde explotó, no dónde está el fallo**, y por eso esas tres
  notas llevaban meses así sin que nadie las mirara.

**La mitad que faltaba.** v40.2 arregló la prevención: `yaml_scalar` escapa antes
de escribir, y desde entonces este toolkit no produce el defecto. Lo que nunca
existió es la reparación de lo que ya estaba en disco — `vault_fix_brackets`
llevaba versiones haciendo exactamente ese trabajo para AP-22/AP-24, y el
frontmatter no tenía equivalente. Una norma que solo previene deja intacto todo
el material anterior a ella, que en un vault consumidor es casi todo.

**Qué se repara y qué no.** `vault_frontmatter_heal` toca las dos causas
mecánicas y **se niega** a adivinar el resto: un YAML truncado se completa
inventando dato, que es peor que el hueco. La reparación se acepta solo si
después `yaml.safe_load` devuelve un mapa **y ninguna clave que ya se leía
cambia de valor** — el criterio del consumidor y no el propio (AP-44).

**Distinguida de AP-28.** AP-28 es la nota sin bloque: el hueco se ve y se
cuenta. AP-56 es la nota con bloque que no parsea, que para toda métrica es
idéntica a AP-28 pero para un humano parece correcta. Se separan porque solo una
de las dos se repara sin escribir metadatos nuevos.

---

### AP-57 — Criterio con dueño, reimplementado en la medida

**Enforcement:** `guard` · **Severidad:** high · **Introducido:** v40.13

**Síntoma:** un criterio —qué cuenta como instantánea congelada, qué es documentación del
estándar y no una nota, qué es código y no un enlace— tiene dueño canónico en el toolkit, y
otro módulo lo vuelve a decidir por su cuenta con un `if` local.

**De dónde sale.** v40.12 arregló cuatro defectos de `vault_foreign_check` en una sola tanda,
y los cuatro tenían la misma forma: **el registro canónico existía y la tool no lo
consultaba**. Instantáneas contadas como notas; documentación del estándar contada como
enlaces rotos; wikilinks dentro de un fence contados como enlaces; destinos con carpeta
resueltos por basename. Cuatro parches y ninguna norma es exactamente lo que la regla 4
prohíbe.

El cuarto tenía el **sentido de error peligroso**: resolver `[[containers/ct105]]` por
basename lo daba por bueno si existía cualquier `ct105.md` en cualquier carpeta, así que la
medida salía **verde** justo donde Obsidian pinta el enlace roto. 13 de 16 en el vault de
control.

**Distinguida de AP-50.** AP-50 mira **datos** duplicados —vocabularios, defaults de entorno,
patrones regex—: dos copias que divergen se ven al compararlas, porque hay algo que leer. AP-57
es su generalización a **criterios**, que viven enterrados en una condición: no hay dato que
comparar y la divergencia solo aparece por el resultado equivocado, años después.

**El caso que no era una métrica.** Auditar con la norma recién escrita encontró la misma
forma en `vault_graph_fix`, que llevaba su propio `skip_set` de instantáneas ya divergido de
`vault_io.SNAPSHOT_DIRS`. Esa tool **escribe**: la divergencia no inflaba un número, reparaba
dentro de una instantánea congelada, que es precisamente dejar de serlo.

**Enforcement:** `guard`. Registro `vault_criterios.CRITERIOS_CON_DUENO` —criterio, dueño,
símbolo por el que se consulta y las constantes que lo delatan—, puerta 15
(`vault_criterios --check --strict`), baseline que **solo encoge**. Se salda importando al
dueño, no ampliando la baseline.

**La frontera de lenguaje, y por qué la norma tenia un lado ciego (v40.19).** Hasta v40.18
esta medida solo leia `scripts/*.py`. El hueco costo una tanda entera: el criterio «esta tool
no tiene script Python» estaba escrito cuatro veces —`cli/registry.py`, el literal del `.mjs`,
`check_contracts` con su regex y el test de AP-48 con otra— y AP-57 no podia verlo porque una
de las copias no era Python. **Una norma que parece cubierta y tiene un lado ciego es peor que
una sin detector**, porque nadie vuelve a mirar.

Un `.mjs`, un workflow de CI o un `Makefile` no pueden importar un registro Python. Esa
imposibilidad es lo que crea la frontera, y también lo que da la exención: al otro lado no se
importa al dueño, se **lee la pasarela** —el artefacto derivado que lleva el criterio—.
Nombrar la constante no es el delito; decidirla por cuenta propia sí. El servidor MCP nombra
cinco variables de entorno y no es una copia: lee `env-table.json`.

Cada frontera se declara con tres cosas que ya tienen dueño y no se redefinen ahí: la **zona**
(clave de `vault_arch.CONTEXTS`), la **norma** (código de `vault_norms`) y la **pasarela**. El
guard comprueba que las tres existen — el detector de criterios copiados no puede permitirse
inventarse los suyos.

Lo que midió al nacer no era hipotético: **la CI listaba a mano seis puertas de las diecisiete
del registro**. Once no se ejecutaban en ningún PR —changelog, arquitectura, servicio,
blueprint, norms_coherence, criterios, fuente_unica, ciclos entre ellas— y nada estaba roto. La
lista simplemente se quedó quieta mientras el registro crecía. Una copia a través de una
frontera no diverge de golpe: **se atrasa**, que es más difícil de ver. El `Makefile` decía
`check` sin ejecutar ninguna. Los dos preguntan ahora al registro.

Y el alcance se declara igual que la medida: un ejecutable de otro lenguaje que no cae en
ninguna zona sale como `frontera_no_declarada`. **Un sitio donde una copia no se vería vale
tanto como una copia** — es el cero fabricado que AP-58 acababa de destapar en los ciclos, un
piso más arriba.

**El límite, dicho antes de que nadie se apoye en él.** La detección es **sintáctica**: mira
si un módulo que clasifica notas reescribe la constante distintiva del dueño sin importar su
símbolo. No hay forma general de decidir si dos funciones calculan lo mismo, así que un módulo
puede reimplementar un criterio sin repetir ninguna constante y esta medida no lo verá.
**Verde aquí no significa que no haya copias**: significa que no hay copias de la forma que
sabemos reconocer. Es lo que da un linter, y es preferible a no mirar.

---

### AP-58 — Ciclo esquivado con un import diferido

**Enforcement:** `guard` · **Severidad:** high · **Introducido:** v40.17

**Síntoma:** dos módulos se necesitan mutuamente y, en vez de invertir la dependencia, uno de
los `import` se mete dentro del cuerpo de una función. Python deja de quejarse, el ciclo sigue
ahí y **deja de verse**.

**De dónde sale.** Este repositorio declaraba **cero ciclos de importación**, y era verdad:
leyendo solo los `import` de nivel de módulo no hay ninguno. El cero lo fabricaban **92
imports diferidos repartidos en 40 módulos** — el rompe-ciclos manual, aplicado tantas veces
que dejó de ser una excepción y pasó a ser la arquitectura sin que nadie lo decidiera.

Contando esas aristas aparece lo que había: un componente fuertemente conexo de **14 módulos**
que contiene el núcleo entero. Ese componente es el que hacía que `vault_errors_trace` —un
escritor de trazas de bajo nivel— importase `vault_io` completo para tres símbolos, y el que
obliga a `cli/runner.py` a aislar cada tool en un subproceso para que dos raíces no se
contaminen.

**El daño no es el arranque.** Es que la **dirección** de la dependencia deja de ser una
decisión revisable: un ciclo escondido no se discute en revisión porque no aparece en ninguna
medida. Lo que se pierde no es rendimiento, es la posibilidad de que alguien objete.

**Distinguida de AP-49.** AP-49 mira **cuándo** se resuelve un vínculo —un valor copiado en
tiempo de import deja de responder a un reanclaje—. AP-58 mira la **dirección** de la
dependencia, no su momento. Se tocan porque el ciclo del núcleo es parte de lo que obliga a
congelar vínculos, pero un módulo puede tener ciclos sin un solo vínculo congelado, y al revés.

**Distinguida de AP-54.** AP-54 habla de escrituras sin sincronizar, y no se confunde con esta
por el tema sino por el remedio: las dos se arreglan moviendo una responsabilidad de sitio. Un
ciclo puede vivir entero dentro de un contexto acotado sin cruzar ninguna frontera — el
componente de 14 módulos está casi todo dentro del kernel.

**Enforcement:** `guard`. `vault_ciclos --check --strict` (puerta 17) calcula los componentes
fuertemente conexos **contando las aristas diferidas**, que es la única forma de que la
pregunta se pueda formular. Baseline que **solo encoge**. Se salda invirtiendo la dependencia
—el módulo de bajo nivel deja de pedirle el módulo entero al de alto y recibe lo que
necesita—; **subir el import a nivel de módulo no lo arregla**, solo hace que Python lo
denuncie al arrancar.

**Por qué la deuda son 30 y no 92.** Un import se difiere también por coste de arranque, por
dependencia opcional o porque solo hace falta en una rama rara. Deuda es el que **esquiva un
ciclo**: aquel cuyo destino puede volver al origen siguiendo el grafo completo. Los otros 62 se
publican como `deferred_benign` sin congelarse. Congelar las 92 daba un número mayor y una
señal peor: una baseline llena de aristas benignas es una baseline que nadie revisa, y el día
que entre una importante no se distinguirá del ruido.

**El límite, dicho antes de que nadie se apoye en el verde.** La medida es del grafo
**estático** de módulos. No ve `importlib`, ni un import construido con una cadena, ni el
acoplamiento que pasa por el sistema de ficheros o por una variable global compartida. Dos
módulos pueden estar perfectamente atados sin que ningún `import` lo diga, y esta medida los
verá sueltos. Verde significa que no crecieron los ciclos que sabemos ver.

---

### AP-59 — Núcleo declarado sin contraste

**Enforcement:** `guard+audit` · **Severidad:** high · **Introducido:** v40.20

**Síntoma:** un sistema declara cuál es su núcleo —la lista de módulos de los que todo lo
demás depende— y **ninguna medida contrasta esa afirmación** contra la forma real del grafo.
La pertenencia al core deja de ser un hecho y pasa a ser una costumbre: se hereda de quien
escribió la lista y envejece en la dirección cómoda.

**De dónde sale.** `vault_arch.CONTEXTS['kernel']['modulos']` era una enumeración de quince
nombres escrita a mano. Sobre ella se apoyaba el guard de fronteras entre contextos acotados
—qué cruces son legítimos, qué dependencias están exentas— y nada la comparaba con nada. Es la
misma clase de afirmación que AP-47 persigue en las cifras y AP-57 en los criterios, cometida
en el sitio más caro que tiene un repositorio.

**Lo caro no es equivocarse de lista.** Es que **todo lo que se apoya en ella hereda el error
en silencio**. Si un módulo está declarado como núcleo sin serlo, el guard de fronteras lo
exime de reglas que sí debería cumplir y sale verde. Si uno lo es sin estar declarado, cada
cambio suyo propaga hacia arriba sin que nadie lo trate como un cambio de núcleo. En ambos
casos el verde es correcto **respecto a un mapa equivocado**, que es la peor clase de verde:
el que no se puede distinguir del bueno leyendo el resultado.

**Con la lista bien elegida, aparecieron tres.** Al medir para v40.20 se comprobó que los
cuatro de cabecera eran los correctos —`vault_errors` con fan-in 113, `vault_io` 83,
`vault_lib` 60, `vault_registry` 27— y que K1 ya estaba verde. Y aun así **tres de quince
módulos del kernel no se comportan como núcleo**: `vault_log_error` está declarado núcleo con
**fan-in 0**, sin un solo consumidor; `vault_io` tiene **fan-out 11** y 30 commits; y
`vault_errors` 14, sobre una mediana de dominio de 9. Ninguno estaba roto. Ninguno se había
visto, porque nadie miraba.

**Las tres invariantes.** **K1** — el núcleo no depende del dominio. **K2** — fan-in alto,
fan-out bajo. **K3** — el núcleo se mueve menos que lo que sostiene.

**K1 no se reimplementa, y eso es la mitad del diseño.** Una tool que mide la pureza del
núcleo con su propio criterio se certifica a sí misma: sería **AP-44 cometido exactamente
donde existe para detectarlo**. K1 se delega en `vault_arch.dependencias_del_kernel()`, que ya
lo hacía bien, y K2 sale del dueño único del grafo de imports (`vault_grafo_import`), no de un
parser propio — un test falla si `vault_kernel` llega a importar `ast` (*superseded_by* v41.3: el test falla si lee un nodo `ast.Import`/`ast.ImportFrom`, porque K3 usa `ast` para otra cosa). K1 además **es
bloqueante y no baselinable**: si el núcleo pasa a depender del dominio dejó de ser núcleo, y
una baseline que se lo tragase convertiría la frontera en una sugerencia.

**Los umbrales se derivan del escalón, no se escriben.** La distribución de fan-in exhibe un
corte limpio (113, 83, 60 ‖ 27, 26, 20, …) y la de fan-out del kernel también (11 ‖ 5, 4,
2, …). El umbral es el valor por encima de la **mayor caída relativa**, y se publica en el
envelope con su ratio en cada ejecución. Escribirlo a mano sería AP-47 dentro de AP-59. La
consecuencia se asume: el umbral **puede oscilar** al crecer el repo, y por eso la baseline
congela la **pertenencia** —qué módulo incumple qué invariante— y nunca el umbral.

**Sin historia de git, `desconocido` — nunca `0`.** En integración continua es el caso normal:
`actions/checkout@v4` clona a profundidad 1 y un cero fabricado daría K3 verde para todo el
mundo, verde respecto a una historia que no se llegó a leer. Es AP-51, y la distinción se
prueba en las dos direcciones: un módulo que existe y nunca se tocó cuenta 0; uno cuya
historia no se pudo leer cuenta `desconocido`.

**K3 mide comportamiento, no el crecimiento de un registro (v41.3).** Contar todo commit que toca el fichero convertía a un registro en inestable por hacer lo que es: crecer. `vault_norms_catalog` llegó a 23 commits contra un umbral de 23,24, y 17 de ellos solo cambiaban datos del catálogo. Desde v41.3 un commit cuenta si cambia la huella de comportamiento del módulo —su árbol `ast` sin docstrings, comentarios ni el **valor** de una asignación literal de nivel de módulo; el **nombre** de esa asignación sí cuenta—. Núcleo y dominio se miden con la misma vara, y el churn bruto se publica al lado (`raw_churn`) para que la distancia entre las dos cifras quede a la vista. Lo que no ve: un literal que gobierna comportamiento, como un umbral escrito como número.

**Distinguida de AP-57.** AP-57 habla de un **criterio escrito dos veces sin dueño**. AP-59
habla de una **pertenencia afirmada y no contrastada**: no hay copia ninguna, hay una sola
lista y nada con qué compararla. Se tocan en el remedio —las dos se cierran dándole dueño a
algo— pero AP-57 se salda importando al dueño y AP-59 derivando el dato de la forma medida.

**Distinguida de AP-58.** AP-58 mira la **dirección** de las dependencias: quién importa a
quién y si eso vuelve. AP-59 mira **quién está declarado como fondo de esa pila**. Un repo
puede tener cero ciclos y un núcleo mal declarado, y un núcleo impecable lleno de ciclos.

**Distinguida de AP-47.** AP-47 es la cifra escrita a mano en la documentación; AP-59 es su
versión estructural, la **lista** escrita a mano en el código. Comparten disciplina —derivar
en vez de escribir— y por eso los umbrales de esta norma no pueden ser literales sin cometer
AP-47 dentro de AP-59.

**Enforcement:** `guard+audit`. `vault_kernel --check --strict` (puerta 18). Un hallazgo se
salda sacando el módulo del kernel o dándole forma de núcleo —fan-out abajo, consumidores
reales—, no ampliando la baseline. `--trace <modulo>` publica el camino más corto de cualquier
módulo hasta el núcleo, con su profundidad y las fugas del camino: responde *si toco esto, qué
se cae*, que es la pregunta que antes no se podía ni formular.

**Dos límites, dichos antes de que nadie se apoye en el verde.** Primero, mide el grafo
**estático** de imports y hereda todas sus cegueras: `importlib`, un import construido con una
cadena, el acoplamiento que pasa por el sistema de ficheros o por una variable global. Segundo
—y es el importante— mide **forma, no propósito**: un módulo puede tener fan-in altísimo sin
ser núcleo de nada, solo un cajón de utilidades que todo el mundo toca. Verde significa que la
lista declarada no contradice a la forma que el grafo deja ver. No significa que la lista sea
la correcta.

---

### AP-60 — El guard cobra por declarar y regala el silencio

**Enforcement:** `guard+audit` · **Severidad:** medium · **Introducido:** v40.21
**Guard:** `python scripts/vault_norms_coherence.py --check --strict` (C7)

Un guard comprueba una propiedad **iterando sobre quien ya la declaró**. Quien no declaró
nada queda fuera de su alcance —no por una decisión, sino por la forma del bucle— y el
envelope publica un verde que es cierto sobre el subconjunto equivocado. El efecto es un
incentivo invertido: declarar cuesta, porque obliga a mantener lo declarado y a veces a
editar el otro extremo; callarse sale gratis y sale verde.

**Cómo se destapó.** C5 de `vault_norms_coherence` exige que si la norma A declara de qué se
distingue de B, B declare lo simétrico. Es una comprobación correcta y con criterio ajeno —no
comete AP-55— pero su bucle empieza en `distinguido_de`, así que en v40.21 alcanzaba a **13
normas de 71**. Las otras 58 no estaban exentas: estaban invisibles. La prueba de que el
incentivo estaba invertido es la tanda inmediatamente anterior: AP-59 declaró tres
distinciones, y eso costó tres ediciones recíprocas y un fallo de puerta. No haber declarado
ninguna habría salido verde a la primera.

Es la misma forma que este estándar ya prohíbe en `cobertura_descubierta` —una norma que
declara su hueco no cuenta como deuda nueva, porque declararse honestamente no puede salir
más caro que callarse—, cometida en el guard que vigila el catálogo donde esa regla está
escrita.

**Qué mide C7, y qué no.** Mide **por norma, no por par**, y esa elección es el punto entero.
Qué dos normas se solapan sigue sin saberlo medir nadie: tres borradores lo intentaron en
v40.10 y un cuarto en v40.21 —emparejar por categoría más tool compartida—, y de sus 68 pares
**59 eran otra vez `vault_audit`, `vault_write` y `vault_norms` consigo mismos**, que
acumulan normas por orquestar el informe, no por dudar. Lo decidible sin interpretar es si la
norma dijo algo alguna vez.

Se admiten dos salidas, y ninguna tercera:

| Salida | Campo | Qué significa |
|---|---|---|
| Declarar | `distinguido_de` con contenido | de qué otra norma se separa, y en qué |
| Eximirse | `distincion_no_aplica` con motivo escrito | no se confunde con ninguna, y por qué |
| — | silencio | cuenta como deuda |

La baseline `scripts/norms-distincion-baseline.json` congela las 57 de hoy y **solo encoge**.
Una norma nueva no se congela: se le escribe la distinción, igual que la capa 4 del plano
exige test a la norma que estrena.

**Lo que verde no prueba.** Que las distinciones declaradas sean correctas, ni que dos normas
con distinción declarada no sigan solapándose de hecho. C7 mide que la pregunta se contestó,
no que la respuesta sea buena — y esa limitación se declara aquí porque un guard que
prometiera lo segundo sería la afirmación no falsable de AP-37.

---

### AP-61 — El guard cae con el dato que vino a medir

**Enforcement:** `guard+audit` · **Severidad:** high · **Introducido:** v40.23
**Guard:** `python scripts/vault_excepcion_declarada.py --check --strict` (puerta 19)

Un handler captura la excepción que una librería **declara** y deja escapar la que esa
librería **lanza de verdad**. El `try` parece contener el fallo y no lo contiene. Lo caro no
es el fallo: es la asimetría de alcance. El dato defectuoso es de una nota; la caída es del
barrido entero, así que un solo fichero hostil deja al vault sin medida.

**Cómo se destapó.** `RecursionError` no hereda de `yaml.YAMLError`. El parser de PyYAML es
recursivo y el frontmatter es dato externo, así que `x: [[[[[…` —doce caracteres de
escribir— desborda la pila **dentro** de `safe_load`, por encima de cualquier
`except yaml.YAMLError`. `vault_lib.parse_frontmatter` lo resolvió en su día, lo dejó escrito
y lo fijó con un test de profundidades. Los otros **doce sitios** que habían copiado el mismo
`try` no se enteraron de la corrección: los cinco de `vault_frontmatter_heal`, los cuatro del
heal de AP-46, `vault_onboard`, el escritor de escalares de `vault_lib` y —el que importa—
`vault_foreign_check`, que es la tool de la regla 7 y por tanto la única que corre contra
material que este repo no generó, que es exactamente donde el dato hostil aparece.

Es primo de AP-57 y llega por su camino: un criterio copiado envejece por su lado, y aquí
envejeció hacia el lado que deja caer la tool.

**Cómo se salda.** Delegando en el dueño que ya lo contuvo —para el frontmatter,
`vault_lib.parse_frontmatter`—, y solo cuando la firma de retorno lo impide, nombrando la
excepción en la tupla y citando al dueño en un comentario. Ampliar la tupla en trece sitios
sin dueño sería AP-57 cometido al arreglar AP-61: la corrección volvería a envejecer copia
por copia. En v40.23 los doce se corrigieron en vez de congelarse, así que la baseline
`scripts/excepcion-declarada-baseline.json` **nace vacía** y solo puede encoger.

**Lo que verde no prueba.** El guard solo ve la llamada de riesgo escrita **a la vista** en
el cuerpo del `try`. Un `safe_load` detrás de un helper queda fuera del alcance, y esa es la
forma correcta de escribirlo: la tool mide mejor el código que peor está escrito, y ese sesgo
se declara aquí en vez de suponerse cubierto. Tampoco valida que la contención sea correcta,
solo que la excepción esté nombrada.

---

### AP-62 — El consumidor paga el fan-out del productor

**Enforcement:** `guard+audit` · **Severidad:** medium · **Introducido:** v40.28
**Guard:** `python scripts/vault_recursos.py --check --strict` (puerta 20)

Un módulo importa a otro **solo para leer un recurso** —una tabla constante, una función
pura— y con el import se lleva todas las dependencias del productor. Cuando los dos están en
contextos distintos, la arquitectura registra un cruce de frontera de negocio donde lo único
que ocurrió fue **leer un dato**.

**Cómo se destapó, y por qué importa que fuera por accidente.** En v40.27 se midió que
veinticuatro de los sesenta y dos cruces del repo iban al mismo destino, `vault_norms`, y que
**veintiuno de sus veinticuatro importadores solo querían datos**: `NORM_CATALOG`,
`STATUS_VOCAB`, `status_frontmatter_lines`. Entraban por una fachada que reexporta el motor de
auditoría y sus once dependencias. Mudado el catálogo a una hoja del núcleo y repuntados los
importadores, los cruces pasaron de **62 a 42** sin que se eliminara una sola capacidad.

Ese hallazgo no lo produjo ninguna medida: salió de partir un fichero por otro motivo. La
pregunta que dejó abierta —«cuántas veces más pasa esto»— no se contesta a ojo con 136
módulos, y contestarla a ojo una vez tampoco sirve, porque el patrón se rehace con cada
import nuevo. AP-62 existe para que la respuesta sea derivada y no encontrada.

**Lo caro es que cada sitio, por separado, parece razonable.** Quien escribe
`from vault_norms import STATUS_VOCAB` no está haciendo nada mal, y ningún guard tenía por
qué ponerse rojo. El daño solo existe en el agregado —que es la forma exacta que tiene el
deterioro por acumulación— y por eso se mide en vez de revisarse.

**Qué cuenta como deuda.** Una arista `A -> B` cuando se dan las cuatro: B no está en el
núcleo —leer del núcleo es gratis por definición, para eso está declarado—, B tiene fan-out
mayor que cero, todo lo que A le pide a B es recurso, y A y B están en contextos distintos.
Las que cumplen las tres primeras y no la cuarta se publican como `arrastre_intracontexto`
sin congelarse: no son deuda mientras los dos compartan contexto, pero el día que uno se mueva
lo serán, y el dato de que ya estaban ahí vale más no reconstruido a posteriori.

**Cómo se salda.** Dándole al recurso **un dueño con forma de hoja**: partir el productor en
catálogo y motor, mudar el catálogo al núcleo si de verdad tiene fan-out cero, y repuntar a
los consumidores al dueño. La lección de v40.27 es la que hay que repetir en voz alta:
**partir el fichero por sí solo no movió una sola cifra**. La arquitectura no cambió hasta
que los importadores dejaron de entrar por la fachada. Y la corrección que **no** vale es
copiar el recurso al consumidor: eso cambia un AP-62 por un AP-57.

**Lo que verde no prueba.** Mide `from X import y` y no `import X`, porque quien importa el
módulo entero no declara qué usa —esos salen del alcance y se publican en
`importadores_opacos`—. Decide la pureza por AST y a punto fijo, propagando el acoplamiento
por quién nombra a quién, así que una función que dependa de un global mutable del módulo
pasará por pura. Da las clases por acopladas sin mirarles el cuerpo, prefiriendo no contar un
sitio a contar uno que no lo es. Y no ve el acoplamiento que no pasa por un `import`: fichero
compartido, variable de entorno, estado en disco.

---

### AP-63 — El nombre de un proyecto como texto libre

**Enforcement:** `guard+audit` · **Severidad:** high · **Introducido:** v40.34
**Guard:** `python scripts/vault_project.py --resolve NOMBRE` · **Audit:** `python scripts/vault_project.py --audit`

El nombre de un proyecto es **identidad**: decide a qué ámbito pertenece cada nota que lo
cita. Hasta v40.34 era texto libre — cada `--project` escribía su valor tal cual, así que una
errata, una variante de mayúsculas o un ejemplo del manifiesto **fundaban** un proyecto con su
carpeta. Medido en solo lectura contra un vault consumidor (regla 7), aparecieron cuatro
proyectos fantasma —`mi-api`, `mi-proyecto`, `demo`, `website-demo`—: los ejemplos de este
documento, copiados por un agente.

**Dónde vive el registro.** La carpeta `01_Projects/<slug>/` registra el slug; no hace falta
declarar nada más para existir. La ficha opcional `01_Projects/<slug>/project.md` aporta
`title`, `aliases` y `status`. No es `index.md`: ese nombre está reservado y lo regenera
`vault_section_index`, y en los vaults ajenos medidos es un índice generado sin frontmatter.
`00_System/project-registry.json` es un **derivado** (`--rebuild`), nunca la fuente.

**Un nombre resuelve a un slug o falla.** `vault_project --resolve` compara por
`slugify_strict` contra slugs y alias. Sin coincidencia, `PROJECT_NOT_FOUND` con
`sugerencias`; con un alias reclamado por dos proyectos, `PROJECT_AMBIGUOUS` con
`candidatos`. Elegir en silencio es exactamente el defecto. `--add` rechaza por la misma razón
un alias que ya es de otro proyecto.

**La ruta local no es del proyecto.** Dónde está el repositorio en disco es de una máquina:
escrita en una nota, viajaría con cada copia del vault. Va a
`00_System/.local/project-paths.json`, y el directorio lleva su propio `.gitignore` (`*`), de
modo que queda fuera de git sin depender del `.gitignore` del vault.

**Lo que verde no prueba.** Las tools que reciben `--project` aún no pasan por el resolutor:
la escritura todavía puede fundar un fantasma, que el audit verá después. El audit lee el
frontmatter (`project:` y sus variantes de clave) y no el cuerpo, así que un nombre citado en
prosa no cuenta — que es lo que impide contar como proyectos los ejemplos de este manifiesto.

### AP-64 — Decisión cerrada sin responsable

**Enforcement:** `guard+audit` (guard desde v41.27) · **Severidad:** medium · **Introducido:** v41.3
**Audit:** `python scripts/vault_norms.py --audit` · **Criterio:** `vault.kernel.contenido.falta_de_responsable`
**Guard:** el dueño de la escritura (`vault_io.atomic_write_text`) rechaza con `VALIDATION_FAILED`
la escritura que cierra un ADR —lo crea cerrado o lo pasa a un estado cerrado— sin
`responsable`, o firmado por su propio agente. La falta que ya había no se bloquea hasta que
alguien cierre la decisión de nuevo, y `vault_write` conserva el `responsable` al reescribir.

**Síntoma.** Un ADR aprobado —lo que un agente consulta antes de actuar: «esto se decidió así
y por esto»— no dice quién responde de su porqué. O lo dice, y es el mismo agente que lo
escribió.

**Por qué importa.** Sin responsable, el agente que consulta no distingue una decisión que
tomó una persona de una que otro agente redactó y dio por buena. AP-07 garantiza que el
porqué está escrito; AP-16, que se sabe quién escribió la nota. Ninguna de las dos dice
quién **responde**, y una decisión cerrada es justo la nota en la que esa pregunta importa.
Medido en solo lectura contra un vault consumidor (regla 7, 2026-10-08): ninguno de sus ADR
aceptados declara quién responde de él, y la mayoría tampoco declara `agent`.

**Señal.** Un ADR —la misma definición que AP-07 (`es_adr`)— cuyo `status`, normalizado, está
en régimen `cerrado` (`approved`, `accepted` como sinónimo, `verified`, `implemented`…) y no
es `template`, y que:

- no tiene `responsable:` en el frontmatter, o
- tiene `responsable:` igual a su `agent:` cuando ese agente no es `human`.

Un ADR en `draft` o `review` aún se discute, y uno `archived` ya no se consulta como
vigente: ninguno de los dos se marca. El régimen lo deriva `vault_registry.regimen_de_estado`;
la norma no lleva su propia lista de estados.

**Prevención.** Al cerrar una decisión, escribir `responsable:` con la persona que responde
de ella. Es un campo opcional del contrato v41, junto a `revisado_en:` (AP-08). Un agente
puede redactar el ADR y dejarlo en `draft`; aprobarlo con su propio nombre como responsable
es lo que la norma marca. La guía de `vault_audit` propone el ADR con la plantilla y el
frontmatter del dueño (`plantilla_adr()`, `meta_adr()`): nace en `draft` y sin `responsable`
de relleno, que pasaría la norma sin que nadie respondiera de nada.

```yaml
type: adr
status: approved
agent: claude          # quién lo escribió (AP-16)
responsable: Ana Ruiz  # quién responde de su porqué (AP-64)
revisado_en: 2026-10-08
```

**Lo que verde no prueba.** La norma no puede saber si el valor de `responsable` es de verdad
una persona: solo que no es el agente que la escribió. Solo mira los ADR de `03_Decisions/`;
las decisiones de IA de `16_AI_Governance/` llevan su propio `human_approved`
(`vault_ai_decision`).

### AP-65 — Decisión de IA de impacto alto sin evaluación de impacto

**Enforcement:** `audit` · **Severidad:** medium · **Introducido:** v41.3
**Audit:** `python scripts/vault_norms.py --audit` · **Criterio:** `vault.kernel.contenido.falta_de_evaluacion_de_impacto`

**Síntoma.** Una decisión de IA `critical` o `high` registra qué se decidió y por qué, pero no
a quién afecta. Hasta v41.3 `vault_ai_decision` no tenía dónde escribirlo.

**Por qué importa.** ISO/IEC 42001 pide el registro de la decisión; ISO/IEC 42005 añade la
evaluación de impacto: quién carga con el coste. Un agente que consulta una decisión de
impacto alto sin esa parte sabe por qué se tomó, pero no a quién tiene que avisar si la
revierte o la extiende.

**Señal.** Una nota de `16_AI_Governance/` que no es plantilla, con `impact_level` en los
dos niveles más altos de la escala `severidad` (`critical`, `high`) y con `impact_assessment`
distinto de `completa`, o sin él. Una decisión anterior a v41.3 no lo declara y se marca: que
no lo declare no dice que alguien la evaluase. Los niveles los decide
`niveles_de_impacto_exigidos` sobre el registro de `vault_vocabulario`; ni la tool ni los
detectores cortan la escala por su cuenta.

**Prevención.** Registrar la decisión con `--affected`:

```bash
python scripts/vault_ai_decision.py --project mi-api --title "Rotar tokens cada hora" \
  --decision_type security --impact_level high \
  --description "..." --rationale "..." \
  --affected '["usuarios finales - reautenticación cada hora"]'
```

La nota declara `impact_assessment: completa` y lleva una sección «Evaluacion de Impacto» con
la lista. Sin `--affected`, la tool escribe igual —un registro incompleto vale más que
ninguno— con `impact_assessment: pendiente` y lo dice en el `hint` del envelope.

**Lo que verde no prueba.** La norma sabe que la nota nombra a quién afecta, no que la
evaluación sea buena: la probabilidad, la severidad por afectado y la mitigación que pide
42005 no se miden. Contrastada en solo lectura contra los vaults ajenos y los trece
consumidores (regla 7, 2026-10-08): ninguno tiene decisiones de IA con `impact_level`, así
que el detector no se ha ejercido sobre material real.

---

### AP-66 — El coste crece con lo que no es trabajo

**Enforcement:** `guard` · **Severidad:** medium · **Introducido:** pendiente de versión (la fija el próximo bump)
**Guard:** `python scripts/vault_arch.py --check --strict` (`growing_costs`) · **Detector:** `vault_arch.costes_que_crecen`

**Síntoma.** Una puerta tarda cada vez más sin que crezca lo que mide. La auditoría del
2026-10-15 midió las puertas en 132 s y encontró cinco sitios así:
`vault_baseline.pendiente` lanzaba un `git show` por cada commit listado por `git log`,
`vault_grafo_import` recorría el árbol entero dentro de su propio recorrido, `vault_arch`
repetía el mismo barrido para resolver cada módulo, `vault_kernel` reparseaba la historia
entera en cada ejecución y `vault_blueprint` volvía a leer cada cuerpo de test.

**Por qué importa.** Ninguno de los cinco daba un resultado erróneo: daban el correcto, cada
vez más tarde. El coste lo paga quien desarrolla en cada commit, y una puerta lenta es una
puerta que se acaba saltando. Eso es justo lo que el estándar no puede permitirse, porque sus
normas solo valen mientras alguien las ejecuta.

**Señal.** Hay dos formas que se reconocen sin ejecutar el código:

- `proceso_por_linea_de_proceso`: un bucle o una comprensión cuyo iterable sale de un
  proceso (`subprocess.run`/`check_output`/`Popen` o `ejecutar` del kernel) y cuyo cuerpo
  lanza otro proceso.
- `recorrido_dentro_de_su_recorrido`: `ast.walk(X)` dentro de un bucle sobre `ast.walk(X)`
  con el mismo `X`. Recorrer el subárbol de cada nodo no se marca, porque es lineal en lo
  que se mide.

**Prevención.**

- Lanzar un proceso por lote y no uno por elemento: `git cat-file --batch` en lugar de un
  `git show` por commit.
- Recorrer cada árbol una sola vez y memorizar el resultado.
- Para la repetición que solo aparece en ejecución, escribir un test que cuente el trabajo
  hecho (procesos lanzados, árboles recorridos) y no el tiempo, que depende de la máquina.

**Lo que verde no prueba.** El detector no ve:

- la repetición dinámica, como reparsear lo mismo en cada llamada o una caché que nunca
  acierta;
- un bucle sobre los ficheros del repo que lanza un proceso por fichero, que es lineal en
  lo medido y a veces es legítimo.

Esos casos los vigilan los tests de trabajo de cada arreglo, no la puerta. La norma mide el
código de este repo y no notas, así que la regla 7 no tiene aquí vault ajeno contra el que
contrastarla.


### AP-67 — El material que el agente opera, sin nota que lo apunte

**Enforcement:** `guard+audit` · **Severidad:** high · **Introducido:** v41.15
**Guard:** `python scripts/vault_code_sync.py --project <p>` (`proyecto_sin_conocimiento`, `fuente_sin_nota`)

**Síntoma.** El agente opera material que vive fuera del vault —el código del
proyecto, sus scripts de prueba, sus prompts, sus artefactos— y el vault no
tiene ninguna nota que lo apunte. El trabajo se pierde al cerrar la sesión: la
memoria no sabe qué se tocó, ni qué se probó, ni qué se decidió.

**Por qué importa.** Es el reverso de AP-05, no su gemelo: AP-05 es el dato
repetido en dos sitios, AP-67 es el dato que no está en ninguno. Un vault puede
estar «limpio» y no saber nada —las cuatro comprobaciones que existían miraban
solo lo que ya estaba enlazado—. El caso medido el 2026-10-21 en un vault real:
se ejecutaron cinco scripts de prueba del motor TTS y sus resultados acabarían
en el vault, pero los scripts quedaban fuera sin nota, y el proyecto estaba
enlazado (`vault_project --link`) con **cero** notas de código: un enlace que
no llevaba a ninguna parte.

**Señal.** `vault_code_sync` informa dos hallazgos nuevos:
`proyecto_sin_conocimiento` (un proyecto enlazado sin una sola nota de su
código) y `fuente_sin_nota` (los ficheros del repositorio que ninguna nota
apunta, con recuento y muestra). El primero es decidible y vuelve el veredicto
`gaps_found`; el segundo es informativo: en un repositorio real hay miles de
ficheros y la mayoría no merecen nota —lo que tiene que estar en la memoria es
**lo que el agente operó**—.

**Prevención.** El proyecto se declara (`vault_project --add` y `--link`) y su
material se documenta con las tools que dejan rastro: `vault_code_module`
(nota de módulo con `source_file:`), `vault_test_save` (técnica de prueba),
`vault_write` (concepto), `vault_move` (lo que se reubica, que deja
`move-log.json`). El enlace va en los dos sentidos —la nota declara
`source_file:` y el fichero lleva su `@vault:`—, y `vault_code_sync --fix`
inyecta la mitad que falta. **Lo que entra al vault entra por una tool; lo que
sale, con ella.**

**Lo que la norma no dice.** No dice que el repositorio entero tenga que estar
documentado: eso convertiría el vault en una copia del proyecto. Dice que el
vault tiene que saber qué material existe y se operó, y que la puerta para
saberlo es el enlace en los dos sentidos. Lo que está fuera del vault y no se
opera, no es deuda: es el proyecto.

---

### AP-68 — El git que ejecuta el toolkit, sin dueño

**Enforcement:** `guard` · **Severidad:** high · **Introducido:** v41.19
**Guard:** `python scripts/vault_procesos_git.py --check --strict`

**Síntoma.** Un proceso del toolkit lanza `git` sin que nadie decida qué puede
lanzar. El síntoma no es el `git` —leer el historial es legítimo y lo hacen
las tools que contrastan contra él—, sino que **la frontera depende del
criterio de quien escribió la línea**.

**Por qué importa.** La auditoría del 2026-10-22 encontró 24 sitios que
levantaban git sin dueño: doce lecturas reales y un mutador —el bootstrap de
`vault_init`, acotado a un vault recién creado, sin `push` ni identidad
configurada—. Ni un `shell=True`, ni un `--force`, ni un reflog `apply`. Todo
correcto, y todo **solo en la inspección de quien miró**: sin guard, un `git
clean -fdx` en una tool habría entrado sin que ninguna puerta se pusiera roja.
La única defensa era acordarse de mirar el verbo —el criterio
reimplementado por persona y distribuido por cada línea, que es AP-57 aplicado
al repo contra sí mismo—. Lo caro es que la propiedad «este repo no borra
historia ajena» era un **saber de cabeza**, la forma más fácil de perder.

**Señal.** Un `subprocess.run(["git", …])`, un `vault_subproceso.ejecutar(["git",
…])` o cualquier equivalente en un módulo que no sea
`vault/kernel/procesos_git.py`; un verbo mutador (`reset`, `checkout`,
`clean`, `push`, `pull`, `gc`) sin motivo escrito; un hash leído de un fichero
—changelog, snapshot, METRICAS— que entra al argv sin validar.

**Prevención.** `vault_procesos_git --check --strict` recorre por AST
`scripts/`, `cli/`, `vault/` y `mcp/` y publica toda llamada que levante git
con el léxico `"git"` primero —literal, concatenado o por variable—, que tiene
que ser cero. El runtime lo aplica `vault.kernel.procesos_git.ejecutar_git`, el
dueño: rechaza verbo desconocido, verbo mutador sin motivo en
`MUTADORES_AUTORIZADOS` (hoy: `init`, `add`, `commit`, los tres del bootstrap
y solo por eso), el uso mutador de un verbo ambiguo (`branch -D`, `tag
<nombre>`, `config k v`, `stash apply`, `reflog expire`) y todo argv que no sea
lista. `asegurar_hash` cierra la inyección de opción: un valor que empieza por
`--`, nacido en un fichero, muere antes de llegar al argv. Se salda **moviendo
la llamada al dueño**, nunca ampliando una lista.

**Lo que la norma no dice.** No dice que git sea prohibido —es la única forma de
contrastar el historial contra la verdad, que es lo que exige AP-53—, ni que
los tests passen por el dueño: un test necesita git crudo para fabricar el
repositorio con el que mide, y medir una tool con su propio ejecutor sería
certificarla a sí mismo (AP-44). La puerta no ve un argv armado con
`" ".join(...)` ni un binario que lance git por su cuenta; lo que sí lo cubre
para siempre es el runtime, porque sin pasar por el dueño no se ejecuta.

---

### AP-69 — El test que construye a mano lo que ya tiene apoyo

**Enforcement:** `guard` · **Severidad:** medium · **Introducido:** pendiente del release
**Guard:** `python scripts/vault_tests_higiene.py --check --strict`

**Síntoma.** Un módulo de test reescribe por su cuenta lo que la suite ya
resuelve en un sitio: el `sys.path` que el conftest prepara, el lanzador de una
tool por subproceso, el texto de una nota de prueba pegado con `+ "\n"`, un
`+=` sobre una cadena, la captura de stdout a mano o un `time.sleep` para
esperar a que algo pase.

**Por qué importa.** Ninguna copia es un fallo por separado, y por eso ninguna
puerta lo veía. El agregado sí lo es, y se paga en el sitio donde más duele: el
desarrollo. Medido el 2026-10-31 sobre los 555 módulos de `tests/`: 476
`sys.path.insert`, 239 lanzadores privados de subproceso —buena parte sin
`timeout` ni `errors=`, así que un hijo colgado bloqueaba al worker entero—, 133
textos multilínea concatenados y 13 `time.sleep`. La mitad del reloj de la suite
era subproceso, y al buscar dónde acelerarlo no había un sitio: había
doscientos treinta y nueve. Es AP-57 dentro de la suite: el criterio de cómo se
lanza una tool o cómo se escribe una nota de prueba, reescrito por fichero.

**Señal.** En un `tests/test_*.py`: `sys.path.insert`/`append`; una función que
llama a `subprocess.run`/`check_output`/`Popen` con `sys.executable`; un `+`
entre cadenas donde una lleva salto de línea; un `+=` de cadena; asignar
`sys.stdout`/`sys.stderr` o `redirect_stdout`; `time.sleep`.

**Prevención.** `vault_tests_higiene --check --strict` recorre por AST los
`tests/test_*.py` y publica cada sitio con su firma de sitio; la baseline solo
encoge y congelar deuda nueva exige `--freeze --admitir-nuevos`. Cada clase
publica su sustituto: `tests/apoyo.py` (`correr_tool`, `entorno`, `nota`,
`escribir_nota`, `ROOT`, `SCRIPTS`), el conftest para el path, `capsys` para la
salida y esperar a la condición en vez de dormir. Se salda **usando el apoyo**,
nunca ampliando la baseline.

**Lo que la norma no dice.** No dice que un test no pueda lanzar subprocesos
—los tests de contrato de CLI tienen que hacerlo—, sino que no se lancen con un
lanzador propio. No mide `tests/apoyo.py` ni el conftest, que son el sitio de
ese código, ni `normas/*/test_*.py`, que corren sin el conftest y necesitan su
path. La puerta es estática: no ve un lanzador sin `sys.executable` ni un texto
armado con `join`. Y verde no dice que la suite sea rápida: eso lo mide
`perfil_suite`, por módulo, contra el presupuesto del carril `dev`.

---

### PAT-6 — Semantic graph enrichment: enriquecimiento periódico del grafo

**Enforcement:** `recommended` · **Introducido:** v37

**Regla:** ejecutar `vault_graph --typed` al final de cada sesión productiva para generar
`graph-enriched.json`, que combina los tres sistemas de relación —wiki-links, relaciones de
entidad y relaciones de código— en un solo grafo consultable con filtros por predicado,
cardinalidad y tipo de nodo.

Es el patrón que cierra AP-31..AP-35: aquellos describen las cinco formas de tener un grafo
roto, y este es la operación que las evita todas de una vez. Va como `recommended` y no
como guard **a propósito**: el enriquecimiento es caro y su momento correcto es el final de
una sesión, no cada escritura. Una puerta que lo exigiera en cada commit obligaría a
desactivarla, y un patrón desactivado no recomienda nada.

**Señal de implementación correcta:** `graph-enriched.json` existe y su `updated_at` tiene
menos de 24 horas. Pasado ese plazo `vault_audit` lo marca como `graph_enriched_outdated`,
que no es un fallo — es la diferencia entre "el grafo dice esto" y "el grafo decía esto
ayer", y conviene saber cuál de las dos se está leyendo.

**Dónde encaja:** en el protocolo de sesión, como paso automático **antes** de
`vault_audit`. Auditar sobre un grafo sin enriquecer mide el vault con una vista parcial y
reporta silos que se acababan de resolver.

---

## Protocolo de sesión — SP-XX (v30)

Los SP (Session Protocol) codifican las reglas de comportamiento del agente durante una sesión de trabajo. Complementan los PATs: donde los PATs describen patrones de contenido, los SPs describen protocolo de operación.

---

### SP-01 — Delete protocol — change_log obligatorio antes de eliminar

**Regla:** Antes de eliminar cualquier nota del vault, el agente DEBE registrar la eliminación:
```bash
vault_change_log --action deleted --path <nota> --reason <motivo>
```
Sin este registro, la nota desaparece sin rastro auditado. Los agentes futuros no pueden reconstruir si la nota fue eliminada intencionalmente o por error.

**Enforcement:** manual — el guard no existe en vault_write (que no borra), sino como gobernanza declarada.

**Señal de violación:** Nota que no aparece en `00_System/.change-log.jsonl` con `action: deleted` antes de su desaparición.

**norm_refs:** `SP-01` se incluye automáticamente en el `norm_refs` de todas las notas creadas por `vault_write` — indica que esa nota está sujeta al delete protocol.

---

### SP-02 — Forward-link verification — buscar antes de linkar

**Regla:** Antes de escribir `[[nombre-nota]]` en contenido, verificar que la nota destino ya existe:
```bash
vault_search --query "nombre-nota"
```
Si no hay resultado, escribir el nombre en **texto plano** hasta que la nota exista.

`vault_write` no bloquea por links a notas inexistentes, pero advierte con `ghost_links: [...]` en la respuesta — el agente debe revisar y decidir si crear las notas target antes de continuar.

**Enforcement:** guard no-bloqueante — `vault_write` retorna `ghost_links[]`.

**Señal de violación:** `vault_write` retorna `ghost_links: ["nombre-nota"]`. `vault_audit()` reporta en `issues.brokenLinks` con `norm_code: "AP-14"`.

**Qué no es SP-02:** el `[[]]` vacío no tiene destino que buscar; lo para `vault_write`
con `malformed_wikilinks` y es AP-22. SP-02 es el protocolo; AP-14, el defecto que deja
cuando no se cumple.

---

### SP-03 — Session snapshot — delta antes de operaciones masivas

**Regla:** Antes de cualquier operación masiva (migración, rename en lote, vault_tags --rename múltiple, delete en lote), capturar snapshot:
```bash
vault_delta --snapshot
```
Permite detectar regresiones y calcular el impacto real de la operación comparando el estado post-operación contra el baseline.

**Enforcement:** manual (convención).

**Señal de violación:** No existe `99_Index/hash-index.json` antes de la operación, o el snapshot fue capturado después en lugar de antes.

**Relación con PAT-4:** SP-03 es el paso 1 de PAT-4 (Phased audit execution). PAT-4 describe el ciclo completo; SP-03 la regla atómica del snapshot inicial.

---

### SP-04 — Sesión MCP por HTTP sin credencial — cualquier proceso local la abre

**Regla:** el transporte HTTP/SSE del servidor MCP (`--port`) no abre ni atiende una sesión sin
`Authorization: Bearer <token>`. El token sale de `VAULT_MCP_TOKEN` o se genera al arrancar y se
imprime una vez por stderr: el default es cerrado. Además:

- una petición con cabecera `Origin` —la firma de un navegador— se rechaza con 403;
- un `Host` distinto de `127.0.0.1:<port>` o `localhost:<port>` se rechaza con 403 (DNS rebinding);
- no hay CORS;
- `/health` sin token solo dice `{ok, version}`, sin rutas;
- cada respuesta va a la sesión que la pidió, nunca a las demás del mismo vault.

stdio no abre puerto y no cambia.

**Perfiles por token (A-13, v41.25):** un único Bearer daba a quien lo tuviera toda tool, incluidas
`vault_delete` y `vault_standard_upgrade`. `VAULT_MCP_TOKENS=lector:<t>,operador:<t>` declara varios
tokens con su perfil, y `VAULT_MCP_TOKEN` sigue valiendo como `operador`. El perfil que exige cada
tool es su `perfil_minimo` en `tools-catalog.json`, derivado en `vault_mcp_catalog` de
`side_effects`: el servidor no nombra ninguno. `lector` no ve en `tools/list` ni ejecuta en
`tools/call` lo que tiene side effects; un perfil que la pasarela no conoce no arranca, y una
sesión no acepta mensajes con otro token que el que la abrió (403).

**Alcance (v41.3):** la regla vale para todo servicio HTTP local del toolkit, no solo para el MCP.
`vault_token_service` (grupo 26) atendía `/status`, `/flows/<id>` y `POST /stop` sin credencial y
aceptaba JSON con cualquier `Content-Type`: un formulario de cualquier página lo apagaba. Hoy aplica
las mismas tres comprobaciones —`Origin` → 403, `Host` ajeno → 403, sin `Bearer` válido → 401—
con el token de `VAULT_TOKEN_SERVICE_TOKEN` o uno generado al arrancar, que deja dentro del vault
junto al fichero de puerto para que `vault_token_counter` lo lea.

**Por qué:** escuchar en `127.0.0.1` no aislaba nada. El navegador del usuario también vive ahí, y
con `Access-Control-Allow-Origin: *` cualquier página podía abrir `/sse`, leer el `sessionId` del
primer evento e invocar `vault_delete` por `POST /message`.

**Enforcement:** guard. `tests/test_mcp_http_seguridad.py` lo ejerce contra el servidor real por
HTTP, `tests/test_token_service_seguridad.py` contra el servicio de tokens real, y `vault_produccion` (promesa `superficie_expuesta`) falla si esa promesa se queda sin ejecutor.

**Señal de violación:** `GET /sse` sin token devuelve 200, o una respuesta lleva
`Access-Control-Allow-Origin`.

**Distinta de AP-36:** AP-36 mira *adónde* escribe una tool; SP-04 mira *quién* puede pedírselo.

---

### SP-05 — Separación Ejecutor-Curador y trazabilidad de banderas en la Fábrica de Conocimiento

**Regla:** los agentes ejecutores operan con el perfil intermedio `ejecutor` (`VAULT_MCP_ROL=ejecutor` en `stdio` o `VAULT_MCP_TOKENS=ejecutor:<t>` en HTTP/SSE): pueden leer el vault y levantar señales no bloqueantes (`FLAG-NNN`) mediante `vault_ronda --flag` sobre la cola append-only `00_System/.flags.jsonl` (con pre-vuelo `scan_poison` obligatorio), sin permiso de edición directa sobre el conocimiento canónico.

La consolidación ocurre en lote bajo el perfil `operador` mediante `vault_propagate --curate-plan` (`dry-run`), `vault_propagate --curate-apply` (anexa vía write path gobernado, estampa `source_flags`/`trace_ref`, transiciona cada bandera a `applied`, anota acción `curated` en `00_System/.change-log.jsonl` y emite acta en `19_Audits/curation/`) y `vault_propagate --mark-contradicts` (`PAT-7`, sin *last-write-wins*).

**Distinta de SP-04:** SP-04 autentica la sesión MCP; SP-05 separa privilegios ejecutor↔curador y garantiza trazabilidad cerrada bandera→nota dentro de esa sesión.

---

### SP-06 — Madurez progresiva XP y disciplina Augmented Coding (opt-in)

**Regla:** un proyecto que declara `xp_level` (`1..4`) en `00_System/reglas.json` (validación O(1) fail-closed en `vault/kernel/normativa/xp.py`) activa la escalera progresiva de prácticas XP sin romper vaults existentes (opt-in):

- **Nivel 1 (Visibilidad):** clasificación explícita de holgura en requisitos (`vault_requirement_save --buffer critical|optional`) y cláusula compacta `## Augmented Coding (SP-06)` emitida por `vault_preferences --adapters` (respetando el techo `PAT-9` de 120 líneas).
- **Nivel 2 (Contratos TDD):** `vault_requirement_save` bloquea pasar requisitos a `implemented`/`verified` sin evidencia `test_result: pass` en `15_Tests/`, y `vault_code_review` escala `NO_TESTS_TOUCHED` a severidad `blocker`.
- **Nivel 3 (Supervisión):** `vault_code_review` avisa ante iteraciones monolíticas (`XP_MONOLITHIC_DIFF`) y exige un revisor humano válido (`--reviewer`, reutilizando `AP-64` / `falta_de_responsable`).
- **Nivel 4 (Flujo continuo / Trunk-Based):** prohibido saltar niveles 1–3; `00_System/reglas.json` exige `xp_prerequisites: {"tdd_pass": true, "human_pair_review": true}`.

**Distinta de SP-05:** SP-05 separa privilegios ejecutor↔curador sobre el conocimiento del vault; SP-06 gobierna la disciplina de ingeniería y verificación TDD/revisión de código del proyecto bajo adopción opt-in.

---

### SP-07 — Compactación adaptativa en 5 umbrales y recordatorios JIT por eventos

**Regla (SPEC-06 / OpenDev):** tratar la ventana de contexto del agente como un presupuesto finito en ambos modos de integración (**Modo A — Harness Nativo** y **Modo B — Standalone CLI/MCP**) mediante `vault/kernel/presupuesto_contexto.py`:

- **Escalera de 5 umbrales (`UMBRALES_COMPACTACION`):** `70%` telemetría sin mutación → `80%` enmascarado de observaciones antiguas a punteros compactos (`~15` tokens con offloading bajo `00_System/context-offload/`, `AP-36`) → `85%` poda rápida sin LLM → `90%` enmascarado agresivo reteniendo últimos 2 turnos → `99%` volcado íntegro a disco + resumen central preservando literales los últimos turnos.
- **Recordatorios JIT por eventos (`evaluar_triggers_jit`):** dispara directivas breves (1–3 líneas) ante `tool_error`, `consecutive_reads >= 5` sin escritura y `post_code_edit` sin verificación, emitidas con `role: "user"` (Modo A) o en `vault_says` (Modo B), deduplicadas y acotadas a `max_active_jit_reminders`.

**Distinta de AP-81:** AP-81 prohíbe saturar el contexto sin presupuesto, offloading ni hard caps; SP-07 fija el protocolo operativo turno a turno (5 umbrales + triggers JIT).

---

## Convenciones de nomenclatura — CN-XX (v30)

Las CN (Convention Naming) codifican las convenciones de nombres y estructura que están implícitas en las tools pero no tenían código de norma propio.

---

### CN-01 — Kebab-case filenames

**Regla:** Los archivos `.md` del vault usan kebab-case: minúsculas, palabras separadas por guiones, sin espacios ni caracteres especiales.

`vault_write` aplica `slugify(title)` automáticamente:
- `"ADR-001 Auth Decision"` → `adr-001-auth-decision.md`
- `"JWT Refresh Tokens"` → `jwt-refresh-tokens.md`

**Enforcement:** guard — `vault_write` siempre aplica slugify. Crear archivos `.md` manualmente sin pasar por `vault_write` viola CN-01.

**Señal de violación:** Archivos con espacios, mayúsculas o caracteres especiales en el nombre detectados por `vault_validate(check:"structure")`.

---

### CN-02 — Numbered folder structure — secciones numeradas como únicos destinos

**Regla:** Solo las secciones del registro canónico `vault_registry.SECTIONS` (fuente
de verdad única — PAT-1) son destinos válidos para notas del vault, más las secciones
propias que el vault declare (abajo). Cuáles y cuántas son lo dice el registro:
`vault_section --list` las enseña junto a las propias, y `vault_registry.ORDERED_SECTIONS`
es la lista del estándar en orden.

**NO duplicar esta lista en docs ni catálogos** — consultarla con
`vault_folder_registry` o `vault_registry.SECTIONS` (la duplicación causó una
contradicción real: este documento listaba 13 secciones obsoletas hasta v38.1, y
hasta v41.2 esta misma regla enumeraba 19 cuando el registro ya tenía más;
`tests/test_normas_sin_registro_a_mano.py` falla si la copia vuelve).

Crear carpetas ad-hoc o escribir `.md` directamente en la raíz del vault viola CN-02 (y AP-15).

**Secciones propias (v41.2).** Un vault que necesita una sección que el estándar no
tiene la **declara** en `00_System/secciones.json` con `vault_section --add NN_Nombre
--documentacion <clase>`. El número sale del rango libre `vault_registry.NUMEROS_PROPIOS`
(derivado del registro, no escrito aquí), y la clase de documentación del mismo
vocabulario que las secciones del estándar. Una vez declarada, cuenta como sección para
el contrato de nota, el audit y los índices. Retirarla (`--retire`, con
`--superseded-by` opcional) no borra nada y sus notas siguen siendo de sección. Lo que
no se declara sigue siendo CN-02, y un `secciones.json` ilegible se reporta como CN-02
en vez de leerse como «no hay secciones propias».

La sección propia declara también sus `tipos` (`--tipos a,b`), que hacen para ella lo
que `vault_registry.SECTION_TYPES` hace para las del estándar: el primero es el `type`
que el write path deriva de la carpeta. Sin `tipos`, la nota tiene que traer su `type`;
`vault_write` no deja nacer una nota de sección sin él, porque el contrato de contenido
lo exige.

Mover una nota es escribirla en otra carpeta, así que `vault_move` aplica el mismo
criterio: el destino tiene que ser una sección del vault y el `type` de la nota tiene que
poder vivir en ella. Si no puede, el movimiento no ocurre hasta que el agente diga qué es
la nota con `--type`; cambiarlo en silencio sería decidir por él. Con `--folder`, todas
las notas se comprueban antes de mover ninguna.

**Enforcement:** guard+audit — `vault_write` requiere `--folder` canónico y `vault_move`
un destino de sección con un `type` que encaje;
`vault_section_index` rechaza raíz/carpetas ad-hoc; `vault_norms --audit` detecta
carpetas no canónicas retroactivamente.

---

### CN-03 — Standard status vocabulary — vocabulario canónico de meta.status

**Regla:** El campo `meta.status` (o `status` en frontmatter) debe usar solo valores
de `vault_norms.STATUS_VOCAB` — vocabulario **unificado v38.1** (12 valores) que
fusiona el vocabulario CN-03 original con el ciclo de vida de requerimientos
(`draft → reviewed → approved → implemented → verified → obsolete`):

| Valor | Cuándo usar |
|---|---|
| `planned` | Decisión o feature documentada pero no implementada |
| `draft` | Borrador en redacción (inicio del ciclo de vida formal) |
| `in-progress` | En desarrollo activo |
| `reviewed` | Revisado, pendiente de aprobación |
| `approved` | Aprobado, pendiente de implementación |
| `implemented` | Completamente implementada y en producción |
| `verified` | Implementada y verificada con criterios de aceptación |
| `deprecated` | Reemplazada por algo nuevo, no eliminar aún |
| `obsolete` | Fin del ciclo de vida formal, sin reemplazo |
| `archived` | Sin uso activo, movida a 10_Migrated/ |
| `stub` | Nota incompleta con `expand_by` pendiente (ver PAT-2) |
| `template` | Plantilla sin instanciar |

**Enforcement:** audit — `vault_norms --audit` valida cada `status` contra `STATUS_VOCAB`.

**Señal de violación:** `vault_list` filtra por `status` y retorna 0 resultados cuando el valor no coincide con el vocabulario.

---

### CN-04 — Note opens with its title — la nota abre con su título como H1

**Regla:** El cuerpo de una nota empieza con su título como encabezado H1 (`# Título`).
Un cuerpo que ya abre con un H1 se respeta: quien lo escribió eligió su título.

Medido en la QA de producto de v40.35: `vault_write`, `vault_knowledge_save` y
`vault_ai_decision` dejaban el título solo en el frontmatter. Obsidian lo disimula con su
título en línea, pero la nota abierta en un editor de texto, en un visor de Markdown o en
un diff empezaba en la primera frase —o, en las decisiones, en una línea de metadatos—
sin decir qué era. El vault tiene que seguir siendo legible sin la herramienta que lo
generó, y eso empieza por saber qué nota tienes delante.

**Enforcement:** guard — `vault.kernel.contenido.con_titulo` es el dueño; las tres tools
lo aplican al escribir. Una nota escrita a mano sin H1 no la detecta nadie todavía
(`tools_detecting` vacío): el hueco se declara, no se da por cubierto.

**Señal de violación:** la primera línea no vacía del cuerpo no es un `# Título`.

---

### CN-05 — One body, one owner — un cuerpo, un dueño

**Regla:** Un cuerpo de código tiene un dueño, y ese dueño es el único sitio donde se
escribe. Si el cuerpo ya existe, se importa; si no, se escribe en el dueño y se llama
desde donde haga falta.

Medido el 2026-10-28 sobre `scripts/`, `vault/` y `cli/`: 39 nombres de función definidos
en más de un módulo —19 de ellos `slugify`, con 15 sombras puras que delegaban en el dueño
sin decirlo— y un par de definiciones byte a byte idénticas en `vault/kernel/proyectos.py`,
donde la segunda tapaba a la primera sin que nada lo dijera. Un cuerpo copiado es una
promesa de que las dos copias se portan igual; esa promesa se rompe sola, sin ruido, en
cuanto una de las dos cambia.

**Enforcement:** guard — `vault_clones` mide por AST dos cosas: la sombra (dos
definiciones del mismo nombre en un módulo, o una que tapa un nombre importado) y el clon
(funciones de módulos distintos con el mismo cuerpo una vez normalizado). Los duplicados
que no se pueden fusionar —porque fusionarlos cruzaría una frontera de contexto o crearía
un módulo para un solo uso— se declaran con su motivo escrito en
`scripts/clones-baseline.json`, y un sitio congelado sin motivo hace fallar la puerta.

**Señal de violación:** dos módulos con la misma función —cuerpo idéntico una vez
normalizado, sin el docstring— o dos definiciones del mismo nombre dentro de un módulo.

---

## Inicializar un vault desde cero

Secuencia mínima para crear un vault operativo en un proyecto nuevo (sin documentación preexistente):

```
1. Crear el directorio raíz: vault-{nombre}/   ← siempre con prefijo vault-
   Con las 11 carpetas numeradas: mkdir 00_System 01_Projects ... 10_Migrated 99_Index

2. vault_write(folder:"00_System", title:"identity", content:"
   ## Quién soy
   [descripción del agente y su propósito en este proyecto]

   ## Proyecto activo
   [nombre del proyecto, stack principal, repositorio]

   ## Fuentes de verdad
   - Versión: package.json / pyproject.toml
   - Hosts/IPs: [archivo de inventario o config]
   - Variables de entorno: .env.example
   ")

3. vault_write(folder:"00_System", title:"rules", content:"
   ## Reglas de comportamiento
   [límites, estándares de código, convenciones del proyecto]
   ")

4. vault_project_overview(project:"{slug}", description:"...", runtime:"...")
   → crea 01_Projects/{slug}/overview.md como punto de entrada del proyecto

5. vault_audit()
   → debe retornar healthScore: 100 (vault vacío, sin orphans, sin broken links)

6. vault_validate(check:"structure")
   → debe retornar structure.missing: []
```

> **El vault está operativo cuando `vault_audit()` retorna score 100 y `vault_validate()` retorna sin errores.** A partir de ahí, cada sesión de trabajo agrega conocimiento incremental.

---

## Sanar un vault preexistente — el modo agéntico

Inicializar un vault desde cero es el caso fácil. El caso real es el otro: un
vault que ya existe, escrito sin el estándar o con una versión vieja, con cientos
de notas que **dicen algo** y no se pueden tirar.

El procedimiento completo —12 fases, con las tools de cada una y las decisiones
que ninguna tool puede tomar sola— vive en
[`docs/MODO-AGENTICO-SANACION.md`](docs/MODO-AGENTICO-SANACION.md). Aquí quedan
las tres reglas que lo gobiernan, porque son normativas:

**1. Se sana la copia, nunca el original.** La copia intacta es la única forma de
medir, y ambas se auditan **con el mismo código**: auditar el "antes" con la
herramienta vieja y el "después" con la nueva mide la herramienta, no el vault.

**2. El subagente propone, no escribe.** Un subagente puede leer el repo de código
asociado, clasificar notas o proponer tags. La escritura pasa siempre por una tool
del estándar, con su guard. Un subagente con permiso de escritura es un segundo
autor sin norma que lo gobierne, y su error no queda atribuido a nadie en
`.change-log.jsonl`.

**3. Nada se borra** (política de no-derogación aplicada a notas). Lo que estorba
se anota: `superseded_by:`, `status: archived`, o una nota de sanación que
explique por qué. Un vault sanado que perdió información no está sanado.

### Lo que la sanación demuestra sobre el propio estándar

La ejecución de referencia sobre un vault real de 232 notas subió el
`healthScore` de 0 a 54 y bajó las violaciones de norma de 216 a 1. Pero el
hallazgo que importa es otro: **cinco defectos del estándar salieron ahí y
ninguno se habría visto contra `vault-sandbox/`** — el sandbox lo genera este
mismo estándar y comparte sus supuestos. Ese es el origen de
[AP-44](#ap-44--verificación-autoconsistente-la-tool-se-certifica-a-sí-misma), y
la razón de que su corolario sea normativo: toda medida nueva se contrasta al
menos una vez contra un vault ajeno.

---

## Poblar un vault desde un proyecto existente — el modo agéntico

El tercer recorrido. No es crear un vault vacío (`vault_init`) ni sanar uno que ya
existe (la sección anterior): es tomar un **proyecto de código que nunca tuvo
vault** y poblarle uno que respete las normas desde la primera nota.

La tool es `vault_onboard`; el procedimiento completo —siete fases, con las
decisiones que ninguna tool toma— vive en
[`docs/MODO-AGENTICO-ONBOARDING.md`](docs/MODO-AGENTICO-ONBOARDING.md). Aquí quedan
las reglas, porque son normativas.

### La regla que sustituye a «nada se borra»

En sanación hay contenido previo y la regla es **nada se borra**. En onboarding no
hay nada que perder, así que el lugar de esa regla lo ocupa otra: **nada se
inventa.**

Y es más difícil de cumplir, porque el incentivo empuja al revés. Borrar duele y se
nota; poblar de más no rompe nada, sube el conteo y sube el `healthScore`. Por eso
la norma que gobierna este modo es
[AP-45](#ap-45--cobertura-sin-evidencia-la-nota-existe-para-llenar-la-sección):
una nota se escribe porque hay algo que afirmar, no porque una sección esté vacía.

Las otras dos: **el proyecto se lee, nunca se escribe** —la única superficie de
escritura es el vault destino—, y **lo reconstruido nace `stub` o `draft`, nunca
`implemented`**, porque una nota deducida del código no la ha revisado nadie y
marcarla como revisada deja el vault incorrecto y con aspecto de correcto.

### El orden importa: migrar antes de poblar

Si el proyecto ya tenía documentación suelta, `vault_migrate_docs` corre **antes**
que `vault_onboard`. Al revés, el onboard vuelve a escribir desde el código lo que
ya estaba escrito a mano — y lo escribe peor, porque lo deduce en vez de saberlo.

### Las decisiones que ninguna tool toma

Un **commit no es un ADR**: un ADR documenta una decisión con alternativas
descartadas, y la mayoría de los commits importantes implementan una decisión ya
tomada. Si del mensaje no sale un título que nombre la decisión, no hay decisión que
documentar — cinco ADRs llamados `adr-00N-retroactivo` no se distinguen entre sí,
que es AP-07 por la vía del nombre.

Un **`TODO` no es una nota de observabilidad**: es un `TODO`, y en el código se lee
mejor. Lo que sí es nota es el inventario —cuántos hay y dónde se concentran—,
porque eso es una observación sobre el proyecto y no está en ningún fichero.

Un **módulo no merece nota por existir**: el umbral es que otra cosa lo referencie.
Una nota sin aristas no es memoria, es un fichero. Y dos ficheros pueden ser un solo
módulo para Obsidian (`browserManager.ts` y `browser-manager.ts` resuelven al mismo
wikilink): se deduplican por `vault_io.normalize_stem`, el criterio del consumidor,
no por comparación de cadenas, que es el del generador.

El **tope de historia es un parámetro, no un hecho**. `--max-commits 500` sobre un
repo de 626 devolvía `total_commits: 500` con `warnings: []`, y con la ventana
truncada la reconstrucción veía historia continua y devolvía **una** fase sobre
cinco meses: una conclusión falsa con aspecto de dato. El tope alcanzado se declara,
y las fases se separan por **tags** —donde el proyecto dijo «aquí cambió algo»— y no
por huecos en el calendario, que en desarrollo continuo no existen.

### Lo que el onboarding demostró sobre el propio estándar

`vault_onboard` llevaba versiones publicada en este manifiesto, con su contrato
documentado, y **no se había ejecutado nunca**:
[AP-42](#ap-42--tool-publicada-sin-haberse-ejecutado-nunca) literal, dentro del
repo que define la norma. La primera ejecución real, contra un repositorio ajeno,
devolvió nueve defectos — y el peor no era ninguno por separado: las 54 notas que
producía nacían **todas** en `missingType`. El estándar suspendía lo que su propia
tool acababa de escribir, igual que los primers de `vault_init` bajo AP-44, pero a
escala.

Tras el saneamiento: 57 notas, `healthScore` 96, cero violaciones de norma, cero
deuda de metadatos, 626 commits reales y tres fases con nombre. El criterio de
aceptación es uno solo y está fijado en `tests/test_vault_onboard.py`, que corre la
tool contra un repositorio con git real y afirma sobre **el vault resultante** —el
audit, las normas, Mermaid— y no sobre el `ok: true` de la propia tool:

> **Un vault recién onboardeado no necesita sanación.**

---

## Protocolo de sesión para LLMs remotos

> Esta sección aplica a agentes que operan via API remota (DeepSeek, GPT-4, Gemini, Claude API) o cualquier LLM cuyo harness no garantice que `vault_write` es la única interfaz de escritura — por ejemplo, harnesses que pasan herramientas de sistema de archivos directas, o agentes que escriben archivos sin pasar por el script de vault.

### Por qué los LLMs remotos son diferentes

Un LLM local con acceso a `vault_write.py` mantiene el `search-index.json` sincronizado en cada escritura. Un LLM remoto (DeepSeek ejecutándose en un harness externo) puede:
- Escribir archivos directamente sin llamar a `vault_write` → search-index queda desactualizado
- Crear `.md` en la raíz del vault en lugar de en secciones numeradas → contaminación AP-15
- Generar timestamps solo con fecha (`2026-05-07`) en lugar de ISO 8601 completo → AP-13
- Crear notas vacías o con solo frontmatter → AP-11
- Escribir `[[wiki-link]]` a notas que no existen → AP-14

### Protocolo de inicio de sesión (obligatorio para LLMs remotos)

```
PASO 0 — Verificar versión del estándar (una vez al instalar/actualizar el agente):
  vault_standard_upgrade --check
  → si hay migraciones pendientes → vault_standard_upgrade --to latest
  → si retorna "up to date" → continuar

PASO 1 — Verificar índice antes de cualquier operación:
  vault_reindex --check
  → si retorna index_empty_or_missing → ejecutar vault_reindex antes de continuar
  → si retorna index_ok → continuar normalmente

PASO 2 — Verificar estructura del vault (no hay archivos en la raíz):
  vault_validate(check:"structure")
  → si hay .md en la raíz → moverlos fuera del vault (AP-15)

PASO 2b — Enriquecer el grafo con los predicados semánticos (PAT-6):
  vault_graph --typed
  → genera graph-enriched.json; el audit compara contra él, así que medir
    contra un grafo viejo da por hecho un defecto que no existe

PASO 3 — Baseline de salud:
  vault_audit()
  → anotar el healthScore inicial de la sesión

PASO 4 — Operar normalmente (toda escritura debe pasar por vault_write)
  vault_ronda --abrir --agente <a> --objetivo <o>  ← opcional: agrupa la tanda bajo un round_id

PASO 5 — Al cerrar la sesión:
  vault_drift_detect --mode report  ← verificar cobertura documental
  → si action_required: true → documentar archivos faltantes antes de continuar
  vault_reindex --graph             ← reconstruye índice + grafo con el estado final
  vault_audit()                     ← verificar que healthScore ≥ baseline de inicio
  vault_ronda --cerrar --resumen <r> ← si se abrió ronda: nota de sesión + exit_checks
  vault_write --folder 04_Sessions   ← si NO se abrió ronda: nota de sesión con plantilla DN (v41.27, SD-3)
```

### Reglas específicas para LLMs remotos

1. **Timestamps completos:** usar siempre ISO 8601 con zona horaria UTC (`2026-05-07T14:30:22.000Z`). Si el harness no lo provee, la implementación de `vault_write` lo genera automáticamente — nunca escribir solo la fecha.

2. **No colocar archivos en la raíz del vault:** las secciones `00_System` … `11_Code` y `99_Index` son los únicos destinos válidos. Un archivo `.md` directamente en `vault-{nombre}/` contamina el grafo (AP-15).

3. **vault_reindex como herramienta de recuperación:** si en cualquier momento `vault_search()` retorna 0 resultados para queries que deberían tener resultados, ejecutar `vault_reindex` antes de diagnosticar otros problemas.

4. **wiki-links solo a notas verificadas:** antes de escribir `[[nombre-nota]]`, ejecutar `vault_search(query:"nombre-nota")` para confirmar que la nota existe. Si no existe, escribir el nombre en texto plano.

5. **Contenido mínimo real:** toda nota nueva debe tener al menos 3 líneas de contenido real (no frontmatter, no `TODO`, no guiones vacíos). `vault_write` lo aplica automáticamente vía content gate.

6. **Identificador de agente (`agent:`):** todo agente debe incluir el campo `agent:` en el frontmatter de cada nota que cree o modifique. Valores estándar: `claude`, `codex`, `gpt`, `gemini`, `deepseek`, `human`. Sin este campo, el vault no puede determinar qué agente generó qué conocimiento — crítico para auditorías de confianza y detección de alucinaciones. Ejemplo:
   ```yaml
   ---
   title: Dining Philosophers Problem
   agent: claude
   ---
   ```
   `vault_write` acepta el campo `agent` como parámetro opcional y lo incluye en el frontmatter. Si el agente no lo pasa, la nota queda sin `agent:` — no bloquea la escritura, pero sí se reporta como advertencia en `vault_audit`.

7. **Registrar eliminaciones con `vault_change_log`:** antes de eliminar cualquier nota (incluyendo moverla a `10_Migrated/`), el agente DEBE llamar `vault_change_log(action:"deleted", path:X, reason:Y)`. Sin este registro, los agentes futuros no pueden determinar por qué desapareció una nota — lo que lleva a recrearla (creando duplicados) o a asumir incorrectamente que nunca existió. Ejemplo:
   ```
   vault_change_log --action deleted --path "07_Knowledge/old-concept.md" \
     --reason "Duplicate of glossary/jwt.md" --agent claude
   ```

> **v41.2 — El protocolo de sesión es un registro (`superseded_by:`
> `vault.kernel.protocolo_de_sesion.PROTOCOLO_DE_SESION`, alias `vault.meta_toolkit.protocolo_de_sesion`).** Los PASOS 0–5 y
> las reglas de arriba se conservan por la política de no-derogación, pero el
> protocolo que se aplica es el del registro, y un test falla si esta sección deja
> de nombrar una de sus tools. Lo que el texto de v22 no decía:
>
> - **Al empezar**, además de los PASOS 0–3: `vault_preferences --context` carga
>   entero el contexto estable de `17_Preferences/`.
> - **Para recordar:** `vault_context_pack --query` convierte la pregunta en un
>   paquete de contexto acotado al presupuesto; `vault_search` comprueba que una
>   nota existe antes de enlazarla (SP-02) y `vault_read` la lee entera. Una
>   respuesta que merece persistir se guarda con `vault_ingest --desde-pack
>   <pack.json> --text <respuesta> --section 07_Knowledge --commit`: un borrador
>   cuyo `related:` son las notas que el paquete incluyó (la LLM Wiki de Karpathy:
>   las buenas respuestas vuelven al wiki como páginas).
> - **Para borrar:** `vault_delete --path --reason`, que escribe la entrada del
>   change-log por sí misma (SP-01). La regla 7 —llamar antes a `vault_change_log`—
>   queda `superseded_by: vault_delete`: hacerlo a mano duplica la entrada.
> - **Antes de una operación masiva:** `vault_delta --snapshot` (SP-03).
> - **Para seguir una pista de recuperación:** `vault_section --list` (la de
>   `INVALID_FOLDER`) y `vault_project --list` (la de `PROJECT_NOT_FOUND`). El
>   PASO 5 necesita `--project`: `vault_drift_detect` lo exige desde AP-63.
> - **Solo en una sesión sobre un proyecto con repo enlazado** (`vault_project --add`
>   y `--link`): al empezar, `vault_drift_detect --project <slug> --mode snapshot`;
>   sin ese snapshot, el `--mode report` del PASO 5 sobre un repo sin git no tiene
>   con qué comparar y devuelve `DRIFT_SNAPSHOT_MISSING`. El registro lo declara en
>   el campo `cuando` de los dos pasos.
>
> La regla 2 nombra las secciones `00_System` … `11_Code` y `99_Index`; desde v41.2
> un vault declara las suyas en `00_System/secciones.json` y lo que vale es
> `vault_registry.secciones_del_vault`. La tabla de abajo dice «las 37 tools»: el
> número vigente lo da el catálogo MCP, y quien no quiera exponerlas todas pide el
> perfil `agente` —las tools del protocolo, derivadas del registro— en
> `tools-catalog.json` → `perfiles`.

### Compatibilidad con harnesses de terceros

El estándar es agnóstico al LLM y al harness. Para adoptar en un harness existente:

| Tipo de harness | Integración recomendada |
|---|---|
| Claude API con tool_use | Registrar las 37 tools como tools del sistema; vault_write es la interfaz de escritura |
| OpenAI function calling | Mismo patrón; vault_write como función de escritura |
| LangChain / LlamaIndex | Implementar tools como `Tool(name="vault_write", func=vault_write)` |
| Harness propio (DeepSeek, local) | Exponer scripts vía `subprocess` o como MCP tools; incluir `vault_reindex` como herramienta disponible |
| Agente sin herramientas de vault | Usar `vault_reindex` manualmente al inicio y fin de cada sesión como mínimo viable |

---

## La casa de los vaults

Los vaults del usuario viven en una carpeta fija, y cada uno con su propio
repositorio git:

| Sistema | Ruta |
|---|---|
| Windows | `%USERPROFILE%\.vault-master\<nombre>\` |
| Linux y macOS | `~/.vault-master/<nombre>/` |

La casa se cambia con `VAULT_MASTER` (la publica `vault_entorno`; todas
las variables, con tipo y default, en `docs/ENTORNO.md`, derivado del registro) y
se lista con `python scripts/vault_init.py --list`. Un vault se crea ahí con
`python scripts/vault_init.py --name <nombre>`: la inicialización y su
repositorio git, de una vez.

**Por qué una casa y no «donde cada uno lo ponga».** Medido en un vault real
(2026-10-21): el vault era una carpeta suelta dentro del repositorio del
proyecto. Las siete notas del proyecto absorbidas quedaron **borradas** del
repo del proyecto y sin versionar en ninguna parte —la memoria del agente sin
historia—, y las tools solo la encontraban con `VAULT_ROOT` puesto a mano,
porque las reglas de autodetección estaban ancladas en el directorio del
programa (site-packages, con la wheel instalada). Con la casa, el vault tiene
sitio fijo, nombre y versión propia; y con su repo, su historia.

**Y el vault personalizado de un proyecto.** Puede declararse de dos maneras,
que no se excluyen:

- **Dentro del repositorio original**, con un fichero `.vault-path` en su raíz
  que dice dónde está el vault. Lo escribe la persona, no una tool: una tool
  que escribiera fuera del vault rompería la contención de AP-36. Las tools
  solo lo leen.
- **Por ruta, en el comando del proyecto**: `vault_project --link <proyecto>
  --vault <ruta>` lo deja en el registro local de la máquina
  (`00_System/.local/vault-paths.json`, fuera de git, como la ruta del
  repositorio).

Las dos reglas de autodetección que hacen que todo esto funcione sin
`VAULT_ROOT`:

| Regla | Qué encuentra | Origen |
|---|---|---|
| `client_cwd` | El vault en el que está el cliente, subiendo desde su directorio | El cliente está en su vault |
| `puntero_repo` | El vault que declara el `.vault-path` del repositorio en el que está el cliente | Lo escribió la persona |

`VAULT_ROOT` sigue siendo la costura que manda sobre todo lo demás: si está
puesta, gana.

## Configuración de VAULT_ROOT en los scripts

Todos los scripts Python del vault calculan la ruta raíz del vault mediante la constante `VAULT_ROOT`. Su valor correcto depende de **dónde están ubicados los scripts** respecto al vault.

### Caso A — Scripts dentro del vault (estructura estándar)

```
vault-{nombre}/
├── scripts/           ← scripts aquí
└── 00_System/
```

En este caso `Path(__file__).parent.parent` apunta correctamente al vault:

```python
VAULT_ROOT = Path(__file__).parent.parent  # correcto para estructura estándar
```

Este es el layout que producen los templates del estándar. `parent` sube de `scripts/` al vault raíz.

### Caso B — Scripts fuera del vault (repo con vault como subdirectorio)

```
mi-repo/
├── scripts/           ← scripts aquí (fuera del vault)
├── src/
└── vault-{nombre}/    ← vault aquí (subdirectorio del repo)
```

En este caso `Path(__file__).parent.parent` apuntaría al repo (`mi-repo/`), **no al vault**. Consecuencia: las tools crearían `02_Observability/`, `99_Index/`, `.history/` directamente en la raíz del repo, fuera del vault — múltiples fuentes de verdad, AP-05.

**Fix obligatorio** — usar la ruta explícita al vault:

```python
VAULT_ROOT = Path(__file__).resolve().parent.parent / "vault-{nombre}"
# Ejemplo: Path(__file__).resolve().parent.parent / "vault-grooming-scheduler"
```

> **Regla de verificación:** antes de ejecutar cualquier script por primera vez en un repo nuevo, verificar que `VAULT_ROOT` apunta al directorio correcto:
> ```python
> python -c "from pathlib import Path; print(Path('scripts/vault_write.py').resolve().parent.parent)"
> ```
> El resultado debe coincidir con el directorio que contiene `00_System/`, `99_Index/`, etc.

### Cómo detectar el problema

Si tras ejecutar `vault_write` aparecen carpetas como `02_Observability/` o `99_Index/` en la raíz del repo (al mismo nivel que `src/`, `package.json`, etc.) en lugar de dentro del vault, `VAULT_ROOT` está mal configurado. Corregir el valor en **todos** los scripts antes de continuar — un solo script con ruta incorrecta puede crear divergencia silenciosa.

---

## Checklist de implementación en repositorio existente

> Antes de aplicar el vault a un repo con documentación preexistente, ejecutar este checklist en orden. Previene el 90% de los anti-patrones anteriores.

### Fase 0 — Auditoría previa (antes de migrar nada)

```
□ vault_search() en el vault vacío para verificar que está limpio
□ Listar TODA la documentación existente: find . -name "*.md" | wc -l
□ Identificar el canonical para cada tema (README, CLAUDE.md, ADRs, etc.)
□ Detectar duplicados: archivos con nombres similares o contenido parecido
□ Identificar docs aspiracionales vs docs de implementación real
□ Declarar en 00_System/identity.md cuál archivo es la fuente de verdad para:
    - versión del proyecto (ej: package.json, pyproject.toml)
    - hosts/IPs de infraestructura (ej: inventory.yml, config.json)
    - variables de entorno (ej: .env.example)
```

### Fase 1 — Migración selectiva (no migrar todo)

```
□ vault_backup(label:"pre-migration") — snapshot antes de cualquier migración
□ vault_migrate_docs(dry_run:true) — revisar el plan ANTES de ejecutar
□ Migrar SOLO documentación activa y válida
□ Archivos hallucinados → eliminar del origen, NO migrar
□ Duplicados → migrar solo el canonical; los demás a 10_Migrated/direct/ con stub
□ Docs aspiracionales → migrar a 10_Migrated/ con tag "planificado", no a secciones activas
□ vault_migrate_docs(dry_run:false) → revisar _report-{proyecto}-{fecha}.md
□ Si la distribución no fue correcta → vault_migrate_rollback(report_path, confirm:true)
□ Conservar el reporte hasta confirmar que la distribución es correcta
□ vault_audit() post-migración → resolver orphans y broken links antes de continuar
```

### Fase 2 — Establecer fuentes canónicas

```
□ vault_infra_save() para CADA componente de infra con IP/puerto real (fuente: config existente)
□ vault_env_save() para CADA ambiente con variables reales (sin valores, solo estructura)
□ vault_pattern_save() para patrones con su estado real (implementado vs planificado)
□ Verificar: todos los ADRs tienen opciones evaluadas y consecuencias
□ Verificar: todos los runbooks están en la subcategoría correcta
```

### Fase 3 — Activar capacidades de observabilidad

```
□ Crear al menos 1 SLO real con vault_log_error(type:"slo") — no dejar solo el template
□ Crear al menos 1 métrica real con vault_log_error(type:"metric")
□ Crear al menos 1 alerta real con vault_log_error(type:"alert")
□ Registrar los errores/incidentes conocidos del proyecto en 02_Observability/errors/
□ vault_security_scan(path:"src/") — registrar hallazgos reales desde el primer día
```

### Fase 4 — Verificación final

```
□ vault_audit() → health score ≥ 80 antes de declarar el vault "operativo"
□ vault_graph() → sin broken links
□ vault_timeline(project:"X") → la línea de tiempo tiene eventos reales
□ Verificar que no hay notas con más de 30 días sin actualizar que sean activas
□ Documentar en 04_Sessions/ el proceso de implementación como referencia
```

---

## Versionado del estándar

El estándar sigue versionado simplificado `vNN` (entero incremental). Cada versión se describe en el Changelog.

### Tabla de versiones

| Versión | Fecha | Cambios principales |
|---|---|---|
| v19 | 2026-04 | Base inicial: 37 tools, 11 carpetas, content gate, AP-01~14 |
| v20 | 2026-04 | AP-15 (archivos en raíz), AP-16 (agent field), 12_Bibliography, vault_drift_detect |
| v21 | 2026-04 | vault_drift_detect como herramienta oficial (Grupo 17), snapshot/report gates en protocolo |
| v22 | 2026-05 | Protocolo de sesión LLMs remotos, vault_reindex actualizado, reglas 1-6 |
| v23 | 2026-05-08 | 13_Flows, vault_flow_save, vault_code_query, IEEE 1016 en vault_code_module, state/lifecycle en vault_diagram_save |
| v24 | 2026-05-09 | ISO 25010/29148/29119/42001: vault_requirement_save, vault_test_save, vault_ai_decision, --quality en vault_code_module |
| v25 | 2026-05-09 | AP-17~21, PAT-1~5, vault_write guards (AP-20/21), vault_section_index stem-only, vault_audit AP-17/18, vault_standard_upgrade, vault_change_log |
| v26 | 2026-05-09 | vault_compact_contracts, vault_manifest, vault_test_runner, --validate y --set-profile en upgrade, envelope `ok:true` via wrap_main, deprecation notices |
| v27 | 2026-05-11 | CIA schema en frontmatter, vault_quality_check (9 dimensiones), vault_fundamentals (F1-F8 registry), vault_impact + vault_propagate (BFS graph-aware), vault_spec_memory (spec-driven memory + validation loop), vault_tokens (observabilidad), 100% DQ annotation, 53/53 tools mapeadas a fundamentos |
| v28 | 2026-05-23 | Validación en campo (vault-electron-fingerprint, 100/100), seguridad confirmada (assert_within_vault + CIA + atomic writes en 12 scripts), protocolo de inicialización corregido, mapa canónico script→carpeta, gitignore pattern consumidores, nota compatibilidad Windows/PowerShell |
| v29 | 2026-05-27 | vault_delta (SHA-256 session delta + BFS stale impact), vault_tags (tag registry canónico, orphan/near-dup audit, rename), vault_backup Merkle tree + --verify, vault_reindex escribe hash-index.json, vault_write tag suggestions + AP-22 bracket guard, vault_audit tagHealth + malformedWikilinks |
| v30 | 2026-05-28 | vault_norms (catálogo AP-XX/PAT-X/SP-XX/CN-XX, 34 normas, list/show/scan/apply/rebuild), vault_code_tag (@norm en código fuente, prefijo libre, 8 formatos de comentario), norm_refs auto-embed en frontmatter via vault_write, AP-23 + SP-01~03 + CN-01~03, norm_code en errores de vault_write + issues de vault_audit |
| v31 | 2026-06-02 | Producción y SRE: vault_incident_save, vault_slo_save, vault_release_save, vault_env_matrix (ISO/IEC 20000-1, ISO 22301, ISO/IEC/IEEE 12207) |
| v32 | 2026-06-04 | Riesgos, privacidad y calidad: vault_risk_save (ISO 31000), vault_privacy_save (ISO/IEC 27701 + GDPR Art. 30/35), vault_ncr_save (ISO 9001 §10.2) |
| v33 | 2026-06-06 | Spec-driven design: tool-spec.json + vault_spec_validate — los contratos de tool pasan a ser verificables |
| v34 | 2026-06-13 | Trazabilidad bidireccional código↔vault: vault_code_sync, vault_onboard, anotación `@vault:` en código fuente |
| v34.1 | 2026-06-19 | Bootstrap de un comando (vault_init), nextActions prescriptivo en vault_audit, scaffolds por sección, fix de `_detect_vault_root` |
| v34.2 | 2026-06-20 | AP-24 (bracket imbalance) + Grupo 33 de corrección automática; AP-22 acotado a wiki-links vacíos |
| v34.3 | 2026-06-21 | Fix de scope en `vault_audit._detect_broken_links` (escaneaba solo index.md) |
| v36 | 2026-06-28 | Sincronización de versión spec/código/sandbox; AP-24 y AP-25 registrados en el catálogo. No existe v35 publicada |
| v37 | 2026-07-01 | MCP Server Monolith (JSON-RPC 2.0, stdio + SSE, 76 tools, cero dependencias npm), 3 validadores nuevos del Guard Chain, mejoras de graph-fix/graph-inspect |
| v38.0 | 2026-07-11 | Robustez de frontmatter: coacción de `datetime`/`date` a ISO en el límite de lectura, sin migración de datos |
| v38.1 | 2026-07-12 | AP-36 (contención e idempotencia), enforcement `manual` eliminado (43 normas, 0 manual), STATUS_VOCAB unificado, índices sin alias con saneamiento en 3 fases, vault-root lazy, CI estricto |
| v40.30 | 2026-08-16 | **Cuatro medidas cuyo alcance declarado era más ancho que el que de verdad recorrían, y tres defectos que solo existen fuera de este repo.** El resultado de una medida así no es un error sino un **cero**, que se lee igual que estar limpio: `cli/` llevaba en `ARBOLES_MEDIDOS` desde v40.9 sin contexto declarado, así que `_mapa_modulos()` devolvía `None` y las dos rutas de detección descartaban sus ficheros antes de leer un import; `vault_ciclos` medía el grafo de `scripts/`, de modo que `vault/` —el paquete que existe para imponer fronteras— era el único cuyos ciclos no contaba nadie; y `vault_audit` recorría el disco 25 veces por invocación para leer lo mismo. Los otros tres salieron de instalar `scripts vault cli mcp` **fuera del repo** y ejecutar contra un vault vacío, que es la regla 7 aplicada al propio programa: la autodetección caía a `repo_root_fallback` —«no encontré nada y estoy suponiendo»— y devolvía el directorio del toolkit, así que las escrituras aterrizaban dentro del programa; el servidor MCP escaneaba hacia arriba y registraba tres vaults ajenos **con `VAULT_ROOT` explícito puesto**, un inventario del disco del usuario expuesto al agente como default; y 23 llamadas a `subprocess` en 13 módulos decodificaban con la locale de la máquina mientras el toolkit emite UTF-8, lo que en cp1252 corrompe el acento en silencio y en cp932 tumba la tool entera. Ninguno de los siete podía verse desde dentro: el entorno que generó la medida comparte sus supuestos |
| v41.2 | 2026-10-07 | **Un vault puede declarar sus propias secciones, y cada sección dice qué clase de documento contiene.** `vault_section` declara, lista y retira secciones propias en `00_System/secciones.json` (rango libre 22–98, clase Diátaxis, tipos admitidos); el registro, el puerto del kernel, el contrato, el audit y los barridos de grafo, validate, tags, delta, completar, graph_fix y section_index las ven. `vault_write` y `vault_move` aplican CN-02 al destino. Normas AP-14/21/22/SP-02, AP-15, AP-26, AP-27 y CN-02 realineadas con el código que las cumple; cuatro deudas halladas, declaradas en el plano. 4605 tests, 23 puertas |
| v41.3 | 2026-10-09 | **El agente tiene protocolo de sesión, cada norma vive en su paquete y el puente de ADR-0002 empieza a caer por lotes.** Perfil MCP `agente` derivado del protocolo; `vault_supersede` y `vault_arquitectura_en`; AP-64 y AP-65; las normas pasan a `normas/<código>/` (deuda #10 pendiente por `guard.py`/`heal.py`); ocho módulos migran del puente (deuda #12 en curso); un solo criterio para `.history/`, el lock, la cascada de índices, el schema del SDD y la exposición MCP; SBOM y `SECURITY.md`. 5289 tests, 23 puertas |
| v41.4 | 2026-10-14 | **El vault se usa como producto instalado sin errores de operación, y tres deudas del registro quedan saldadas.** Caras `guard.py`/`heal.py` derivadas en cada norma (#10); la fase 8 de sanación empieza por el núcleo (#11); `version_pinned` y AP-08 (#2); PAT-2 con plazo en el stub (capa 4 en cero); lotes D–H del puente; una sesión de agente consumidor sobre la wheel destapa y cierra defectos de escritura, lectura, borrado, consulta y protocolo MCP (`isError`, tools que no pueden terminar). F8 y la deuda #12 siguen declaradas. 5530 tests, 23 puertas |
| v41.6 | 2026-10-15 | **Cada norma dice cuándo se revisó, la escritura deja constancia y el piso de Python lo ejecuta una máquina.** Cada `norma.py` declara `revisado_en`, con responsable y cadencia derivados (R4), y `vault_norms_coherence --disparos` lista las normas cuyo código de sostén cambió o cuya cadencia venció (R5); `vault_write` y `vault_append` anotan altas, cambios y añadidos en `.change-log.json` y lo publican en `change_log` (F8, deuda `f8_criterio_sin_decidir` saldada); `vault init` arranca en Python 3.9 —`write_text(newline=)` es de 3.10— y `test_piso_python` vigila también los argumentos nombrados posteriores al piso; la guía de instalación dice qué frena a ciegas, por qué canal sale cada error y que `init` no crea el padre (R7); la suite corre en Linux con Python 3.9. 5633 tests, 24 puertas |
| v41.7 | 2026-10-16 | **Un lock se da por huérfano por su dueño, un registro ilegible se aparta en vez de pisarse y las puertas dejan de crecer con lo que no miden.** El lock guarda máquina e inicio del proceso y solo se rompe si su dueño murió, quien lo perdió no escribe ni mueve (fencing) y la toma va por la ruta real (deuda `lock_caduca_por_reloj_de_pared` saldada); la bitácora, la traza, la cola de propagación, las preferencias, el ledger de voz y una nota ilegible se apartan o se nombran (AP-51); AP-66 «el coste crece con lo que no es trabajo» con su detector en `vault_arch`, y cinco puertas dejan de crecer con la historia o el anidamiento; AP-48 la pronuncia su puerta (deuda `ap48_sin_voz` saldada); AP-51 y AP-52 ven la tupla vacía, el envelope tirado y el `ok: True` mutado a error. **Ruptura:** sin `VAULT_ROOT`, una tool instalada cuya autodetección cae en el propio paquete se niega con `VAULT_NOT_FOUND`. 5772 tests, 24 puertas |
| v41.13 | 2026-10-20 | **El barrido se ejecuta de verdad, es la puerta 25 y la clase de idempotencia está cerrada.** O1–O7: 17 DEFECTO → 1 congelado (release-gated), 121 OK. El instrumento prepara sus corridas como el banco AP-37 (proyecto del ejemplo + ficheros de entrada) y encuentra 17 defectos que el «OK» anterior tapaba. El canal (`atomic_write_text`) no escribe cuando el texto saneado es el del disco ni cuando solo cambian `id`/`createdAt`/`updatedAt`; `vault_merge dedup` deja de fusionar los `index.md` de sección y respalda antes de borrar; los correlativos (BUG/AID/TEST/REQ/NCR) sobreviven a la actualización real; `vault_runbook_log` retira `unchanged` con anotación. `toolkit_audit --check` entra en `vault_gate` (25 puertas) midiendo deuda nueva sobre el catálogo entero. 6022 tests, 25 puertas |
| v41.14 | 2026-10-21 | **El audit deja de medir el ruido ajeno y medir el toolkit pasa de actividad de una persona a procedimiento escrito.** O9: los chequeos de contenido son de las NOTAS del vault —la clase la decide el contrato, `clase_de_nota`—, y el barrido crudo sigue siendo el que resuelve enlaces (el criterio de Obsidian). Medido en un vault ajeno real de 15.614 ficheros: `healthScore` 13 → 91, sin frontmatter 78 → 0, AP-24 25 → 0, huérfanas 78 → 0, sombras canónicas 110 → 0; quedan los hallazgos reales (7 notas desfasadas, 1 enlace roto). La carpeta ajena se informa en `issues.carpetasFueraDeSeccion`, una fila por carpeta y sin penalización; AP-15 lo sigue detectando `vault_norms --audit`. Cuarta skill: `vault-toolkit-audit` v1.0 —el barrido del catálogo como procedimiento escrito—. 6042 tests, 25 puertas |
| v41.15 | 2026-10-21 | **El vault sabe qué material se operó, lo que entra entra por las tools, y cada vault tiene su sitio y su historia.** `~/.vault-master/<nombre>/` (Windows: `%USERPROFILE%\.vault-master\`), cada vault con su repo git (`vault_init --name`, `VAULT_MASTER`); el vault personalizado se declara con `.vault-path` en el repo o con `vault_project --link <p> --vault <ruta>`, y dos reglas de autodetección nuevas (`client_cwd`, `puntero_repo`) hacen que las tools lo encuentren sin `VAULT_ROOT`. AP-67: el material que el agente opera —el código del proyecto, sus scripts de prueba, sus artefactos— tiene que estar enlazado desde la memoria, en los dos sentidos (`source_file:` en la nota, `@vault:` en el fichero). El caso que la destapó: cinco scripts de prueba del TTS ejecutados en un vault real, con los resultados en el vault pero los scripts fuera y el proyecto enlazado con cero notas de código. `vault_code_sync` gana dos hallazgos (`proyecto_sin_conocimiento`, `fuente_sin_nota`). En el camino: `vault_test_save` escribía `test_type` y ningún `type` (sus notas salían del contrato incumplido, AP-27) y el audit contaba un artefacto derivado como nota huérfana. 6051 tests, 25 puertas |
| v41.16 | 2026-10-21 | **El contrato de obligatoriedad que la spec declara queda sostenido por conducta.** La tanda 3 había informado 49 divergencias entre `required_args` y el argparse; con el dueño canónico (`flags_cli.obligatorios`) eran 6, y la sonda de conducta demostró que las 6 las exige el runtime por vía manual (la obligatoriedad condicional que el schema del MCP no puede llevar sin romper `--heal`/`--self-test`). El guard nuevo (`tests/test_spec_required_es_verdad.py`) sostiene las dos direcciones. Corrección honesto: la cifra «~25 side_effects incompletos» era un heurístico en prosa que contradecía el audit AP-37 ya verde — se retira. 6065 tests, 25 puertas |
| v41.17 | 2026-10-22 | La fábrica de release en un comando (vault_release), el bootstrap de la spec rehúsa sobrescribir y sube el campo con --sync-version, los arneses del repo dejan de escribir en la casa del usuario, AP-57 7->2 y AP-58 5->3 |
| v41.18 | 2026-10-22 | vault_onboard pasa a vault_io.escrituras_en_lote (AP-47 para el escritor masivo por excelencia: la 1.ª corrida baja de ~13 s a ~8 s en la medida local) y estrena test de la segunda corrida — todo skipped y los bytes idénticos, la idempotencia del merge deja de confiar en el informe (AP-42). scripts/README.md publica el contrato derivado. .archify/ queda versionado: los tres mapas standalone (contextos, cruces, onboarding) con candidatos y recibos, pinados a revisión y con la evidencia verificada por archify. Deuda declarada: el skip-path de la segunda corrida reindiza por diseño. |
| v41.19 | 2026-10-22 | AP-68: el git que ejecuta el toolkit pasa por un dueño. Nació de auditar si alguna tool lanzaba git sin supervisión o con comandos no autorizados: 24 sitios lo hacían por su cuenta y el veredicto de que todos eran lecturas correctas vivía solo en la inspección, sin guard — al día siguiente un `git clean -fdx` habría entrado sin que ninguna puerta se pusiera roja. Ahora existe `vault/kernel/procesos_git.py` (hoja del núcleo): `ejecutar_git` juzga el verbo contra una lista cerrada (lecturas puras, ambiguos por argumento, mutadores autorizados con motivo escrito) y rechaza todo argv que no sea lista, lo que hace imposible el shell. `asegurar_hash` cierra la inyección de opción sobre los hashes que nacen de ficheros —changelog, METRICAS, snapshot de drift—. Los 24 sitios se mudaron al dueño y la puerta nueva `vault_procesos_git --check` publica por AST cualquier llamada que levante git fuera de él; los tests quedan fuera del alcance y el motivo está escrito: necesitan git crudo para fabricar el repo con el que miden (AP-44). De paso, el `add` del bootstrap de `vault_init` ya no se lanzaba sin mirar su salida, y `git cat-file --batch` en `vault_baseline` entra por el dueño con su excepción de bytes declarada en vez de esquivarlo. |
| v41.20 | 2026-10-23 | v41.20 convierte tres problemas opinados en registros ejecutables. **P1** · `vault_produccion` gana `AFIRMADAS`: la segunda mitad de su registro son las propiedades que el estándar afirma sobre sí mismo —15, 12 con puerta comprobada y 3 descubiertas con su motivo escrito—, porque la pregunta que dejó de hacerse el 2026-10-23 era «qué más afirmamos sin comprobar?». Nació de AP-68: 24 sitios de git sin dueño daban un veredicto correcto que solo existía en la inspección de quien lo miró. **P2** · dos métricas de coste del agente, `contexto_agente_s` y `skip_path_escritura_s`, con dueño y fecha, medidas por runner real y no rellenables a mano: el runner verifica el envelope antes de registrar, porque medir una corrida fallida publica un número rápido y truthful, que es la forma más difícil de detectar de mentir. Medidas hoy: la cadena de consulta de contexto cuesta 0,45 s y el skip-path del onboarding 4,57 s. **P3** · el contraste contra un vault ajeno pasa a ser condición del bump con recibo fechado (`vault_foreign_check --registrar-contraste`), o el hueco queda declarado en el propio changelog con `--declarar-contraste-pendiente`. Este bump va por esa segunda vía: no hay un vault ajeno a mano y el sandbox no contrasta nada, así que queda escrito en vez de dado por bueno. |
| v41.21 | 2026-10-23 | v41.21 cierra lo que v41.20 dejo abierto. **A** · el skip-path del onboarding baja de 4,44 s a 1,05 s (objetivo 2) y la primera pasada de 8,4 s a 4,2 s: el perfil del 2026-10-23 mostro que la segunda pasada pagaba 59 reconstrucciones de indice de seccion y 50 inventarios de nombres del vault entero para dejar todo como estaba. Ahora una corrida sin escrituras no reindexa y lo declara en `indexes_skipped`, y la pasada que si escribe no rehace el mismo indice dos veces: lo hace `vault_reindex` una sola vez. **B** · el primer contraste real contra un vault ajeno (281 ficheros) encontro un defecto del criterio, no del vault: 261 eran `node_modules` y el unico enlace roto del informe era el README de una dependencia. `vault_io` gana el dueno de que es material ajeno, el informe publica los 261 excluidos en vez de encoger en silencio, y la propiedad de la regla 7 pasa de descubierta a con_puerta con el recibo fechado como ejercidor. **C** · `vault_produccion` estrena el estado `medida`: una propiedad con instrumento, dueno y fecha pero sin puerta que falle. 15 afirmadas: 13 con puerta, 1 medida, 1 descubierta. |
| v41.22 | 2026-10-23 | v41.22 cierra el eje de propiedad. **ADRs con responsable** (AP-64 aplicado al propio repo, no solo a los vaults de los consumidores): un ADR sin responsable no es una decision, es una intencion. **El changelog publica quien aprobo cada version**, derivado de git —el mismo origen que sello el hash—, sin cambiar el formato de la tabla. **Los docs vivos declaran su dueno** (`<!-- propiedad: ... -->`) y un guard clasifica cada doc en derivado, registro o vivo; el guard encontro tres que estaban mal clasificados, entre ellos los dos modos agenticos. **docs/GOBIERNO.md**, derivado de los registros, responde ahora 'quien responde de que': el propietario sale del banner del manifiesto y los responsables de cada decision, de los ADR. Y **vault/kernel/rutas.py** es el dueno del layout del repo, con un guard cuya baseline (177 literales) solo encoge. El ciclo destapo cinco copias donde tocaba delegar: la lista de origenes de la deteccion de raiz (reescrita a mano en un test,ayedaba 6 de 9), un criterio con dueno re-enunciado, un perfil de MCP que el repo ya recortaba, el compromiso de una baseline y la ruta del disco dentro de un recibo versionado. Cada una se salta preguntando al dueno, no arreglando el sintoma. |
| v41.23 | 2026-10-23 | v41.23 la saco la reinstalacion limpia probada a ciegas contra la wheel, como manda la guia de instalacion: proyecto consumidor, vault init, primera escritura, MCP por stdio. El ciclo salio con un defecto real y tres falsos positivos del propio piloto que la e2e fue afinando.
| v41.24 | 2026-10-24 | v41.24 la saco una auditoria externa del ciclo v41.22-v41.23: tres hallazgos de gobernanza, los tres confirmados y los tres reparados, mas un cuarto que la propia e2e de reparacion destapo. **La fecha de wall-clock salio del doc derivado.** docs/GOBIERNO.md llevaba incrustada la fecha de generacion y el guard compara bytes: el doc valido el dia N reportaba drift el dia N+1 sin que nadie tocara un registro. ahora el doc es una funcion de los registros y de nada mas — `documento()` puro, el mismo criterio que `vault_metricas.documento()` ya aplicaba — y el cuando lo dice el commit que lo regenero. **La verificacion ya no escribe.** El check de la puerta pedia el doc a la funcion que lo persiste, apuntada a un fichero dentro del repo para leerlo y borrarlo: un fallo a mitad dejaba residuo, un checkout de solo lectura la rompia y dos corridas concurrentes se disputaban el fichero. GENERAR != ESCRIBIR != VERIFICAR quedo separado en tres funciones, la escritura en atomico (AP-36) y la verificacion en memoria. **Autoria no es aprobacion.** `aprobado_por` salia del %an de git: un commit del titular — o de un agente operando bajo su identidad — aparecia como aprobado sin evidencia. Ahora la procedencia (commit_author) y la aprobacion son datos distintos: la aprobacion vive en el registro canonico docs/aprobaciones.json con binding version-commit-alcance y evidencia tipada, los estados los deriva la tool (acreditada/declarada/denegada/desconocida) y acreditar al ultimo requiere evidencia verificable hoy (firma git) del aprobante declarado; sin registro el estado es desconocida y la puerta rechaza la aprobacion amarrada a otro commit o el registro ilegible (AP-51). Ninguna version historica queda acreditada — no se atribuye nada retrospectivamente; el siguiente paso del titular es firmar los commits, que es la evidencia que el repo ya sabe verificar. **Y el cuarto: el quick start del README no parseaba.** El ejemplo de vault_write de 1c34754 partia el --content en lineas sin continuacion de shell; el extractor lo saltaba en silencio y la primera escritura quedaba sin ejercitar. Corregido a una linea y el extractor ejecuta VAR=valor python, con lo que el e2e ejercita la escritura de verdad. |
| v41.25 | 2026-10-28 | **CN-05, un cuerpo un dueño**, con `vault_clones` (puerta 27): 39 nombres duplicados medidos y las sombras de `slugify`/`utcnow`/`parse_frontmatter` borradas, el clon byte a byte de `proyectos.py` y los índices del grupo de código con un solo dueño. El layout del repo pasa a nombrarse por `vault/kernel/rutas.py`: 159 literales migrados y la baseline de rutas de 175 a 16, con los 16 restantes declarados y con motivo escrito. Las 53 regex que se compilaban en un bucle salen de él, el guard gana su quinta regla, y la deuda viva se publica como métrica (92 sitios en ocho baselines). El reparto de la suite queda medido (0,0 % de desviación) y el crash del worker bajo `-n auto`, documentado. |ault_clones\, que mide por AST la sombra dentro de un modulo y el clon entre modulos, con una baseline que solo encoge y ningun sitio congelado sin su motivo escrito. La Fase 5 borro 15 sombras de \slugify\, 9 de \utcnow\ y 5 de \parse_frontmatter\ -todas delegaban en el dueno sin decirlo-, el par byte a byte identico de \ault/kernel/proyectos.py\ que tapaba al primero, y renombro el contrato divergente de \ault_read\. Los duplicados que no se pueden fusionar -el instalador y la frontera instalable- quedan declarados con su motivo. |
| v41.26 | 2026-11-02 | **La rama `reestructura/teseo` sube**: 63 commits que midieron el repo contra sí mismo antes de tocarlo. **La auditoría es lo que decide**: `audits/reestructura/AUDITORIA.md` clasifica cada hallazgo como PURE_REFACTOR, COMPATIBLE_EVOLUTION o NOT_APPLICABLE, y lo que no se puede decidir leyendo se midió —las tres capas de fachada quedan CANDIDATE con su consumidor medido, no retiradas—. **A-1** se descartó: los dos `tools-catalog.json` son proyecciones de un único `TOOLS_CATALOG`. **A-2** fundió un cuerpo duplicado. **A-5** cruzó el catálogo por un puerto declarado. **B-1** movió seis catálogos a `vault/kernel/normativa/`, fuera de la wheel. **C-1** cuenta también el `get_vault_root()` que se dispara al importar. **C-2 (tanda 1)** pasa el comportamiento de los tests a ejecución en proceso —13 ejemplos AP-42 y el barrido de flags de 30 tools— conservando el contrato CLI en un subproceso por tool: `test_comandos_publicados` de 86,0 s a 34,5 s y `test_ap52` de 69,0 s a 52,1 s. **AP-69** entra al catálogo: higiene de los tests, con `tests/apoyo.py` como casa del apoyo compartido. **El instrumento**: `paridad.py` gana la vista `escritos`, que mide el digest de lo que cada tool deja escrito; el golden comparaba envelopes y no el contenido, así que una tool que escribiera el mismo path con otro cuerpo salía verde, y la prueba de sensibilidad lo demuestra. Lo que queda abierto se declara con su nombre: A-3 y A-4 esperan la raíz de composición de `VaultContext` (C-2 tanda 2) y C-4 sigue pendiente. |
| v41.27 | 2026-11-16 | Cierre workspace-miniserver: aislamiento de procesos (A-06), indices con huellas de contenido, ledger de requisitos reproducible, contrato v42 opt-in, evidencia de release atada al SHA, descubrimiento MCP parcial, politica de mutacion con fallo cerrado, identidad de insights, onboarding por seccion; normas de las transcripciones Karpathy (AP-71, PAT-7, ingesta con fuente archivada y bitacora, BM25 opcional) y Torti Code (ADR con --adr, sustitucion opt-in, AP-72, revision por fecha). |
| v41.28 | 2026-12-04 | Los PR #7-#13 del lote collaboration-agent: historial para los 18 escritores de dominio (RDD-7), slug acotado (BUG-040), regresion por bug nombrada (FLAG-011), matriz de trazabilidad requisito-test-ADR (RDD-10) con vault_metricas --trazabilidad, identidad de escritores (P1b), P9 y P10, B5=0; ESC-8 y ESC-9: precalentado del MCP con worker reservado (D1, ~300 ms por llamada) y coherencia de indices por stat (D2), inventario de caches con guard, hook pre-commit portable (interprete resuelto, no fijado); normas nuevas del periodo (transparencia ADR-0019 con silencio declarado RDD-23, topico del conocimiento ADR-0020, idioma de identificadores ADR-0021, un solo significado de capa ADR-0022, calentamiento ADR-0023), vault_silencio (puerta 31), vault_code_review y vault_infografia; PLAN-CURE: cifras manuales al canon (132 tools / 101 expuestas / 30 de mantenimiento) con el guard de conteos extendido a las frases sueltas del mapa por capas y del inventario (resto de P11), P-02 cerrado (la skill vault-sesion llama a vault_ronda), observaciones de suite en METRICAS y contraste de la regla 7 sellado con el vault dev-codex (0 wikilinks sin resolver sobre 2.432, recibo en docs/contrastes). |
| v41.29 | 2026-12-07 | La fase de redaccion del plan PLAN-CURE, completa. La escritura gana vocabulario: 14 formas documentales (ESPECIFICACIONES_FORMA en vault/kernel/redaccion.py) con presupuesto min/nominal/max de lineas y palabras calibrado con percentiles de 418 notas reales del corpus (p50 nominal, p75-p90 techo; evidencia y metodo en audits/redaccion/calibracion-2026-12-07), 12 operaciones de redaccion y la skill vault-redaccion v1.1; vault_write --shape devuelve shape_review con el estado del presupuesto y PAT-12 entra al catalogo como norma formal (recommended): el guard duro se retiro porque la CI mostro que un minimo calibrado rechazaba contenido legitimo - el presupuesto informa, decide quien escribe. La consulta gana cobertura: el onboarding --esqueleto escribe una nota stub declarada (document_shape, expand_by, herramienta duena) en cada seccion del vault que quedaria sin ninguna (AP-45): cubre las secciones activas del vault, no la lista fija del estandar (AP-57), y 00_System/99_Index van a pendientes_por_dueno. La gobernanza se compacta: AGENTS.md 463 a 108 lineas con el detalle en docs/AGENTES/, traza de errores JSONL append-only con rotacion (D3-A), vault_move sin timeout de presupuesto y vault_append --content @file:. Normas del periodo: AP-69 al catalogo con baseline de higiene de tests que solo encoge. |

**El defecto: `vault run` no pedia `--json` a las tools que hablan en prosa.** El servidor MCP lo pasa por el campo `json_flag` del catalogo, criterio cuyo dueno es `vault_mcp_catalog.acepta_modo_json`; `vault run` viaja en el mismo catálogo empaquetado y no consultaba el campo — la conversion a ToolProducto lo llevaba pero lo soltaba. Medido e2e: `vault run vault_move` respondia 'Movido: …' en texto plano al consumidor al que la guia manda leer JSON, siete tools afectadas. La reparacion pregunta al dueno por las dos vias, MCP y CLI; dos tests nuevos en el fichero que guarda el contrato del modo JSON.

Lo que la pasada verifico en verde: init/doctor/status/search y la matriz de codigos 3-4-5-10 con JSON en stderr; missing_agent antes de tocar el disco; change_log tras escribir; CN-02 frenando un cruce de secciones sin reclasificar; handshake MCP con serverInfo v41.22; 97 tools ofertadas sin una sola de gobernanza; PROJECT_NOT_FOUND en el candado de proyecto; y el desinstalado verificado fuera del repo. Los falsos positivos, documentados por si el proximo comete los mismos: los skeletons `00-*` los crea `vault init` (agent: vault_init), el contenido necesita tres lineas Y diez palabras reales (dos gates), y cruzar secciones sujeta a --type. |
| v41.12 | 2026-10-20 | **El toolkit se audita tool por tool, y cerrar un cambio ya no exige correr la suite entera.** `vault_toolkit_audit` (Normas) ejecuta las líneas `example` de cada tool (C0 superficie, C1 cobertura del ejemplo, C2 ejecución+contrato, C3 idempotencia en la misma copia, C4 paridad CLI↔MCP de los dueños, C5 degradación sin `VOAS_*`), contrasta el envelope con `declared_returns` y congela los DEFECTO en una baseline que solo encoge —escrita por `vault_baseline.escribir`, con objetivo, plazo y dueño— y publica su informe derivado en `docs/auditorias/auditoria-toolkit.md`. `vault_test_scope` (internal), arnés de alcance, mide por clausura inversa del grafo ast de imports y literales qué tests toca un cambio, y el carril `-m "not slow"` saca los 23 módulos que el perfil midió >25 s; la suite canónica pasa a `-n auto` (~17 min) y la serie queda para re-verificar rojos (AP-44). Los errores que emiten las tools nuevas salen por `ERROR_CATALOG` (AP-52) y `AUDIT_STILL_RED` entra al catálogo para el gate estricto. La migración del dueño de `test_scope` a `vault/meta_toolkit/` baja el puente otro módulo (ADR-0002, deuda #12). 125 tools, 37 grupos |
| v41.11 | 2026-10-18 | **El porqué de cada puerta se publica derivado, no se escribe dos veces.** `docs/PUERTAS.md` sale de `vault_gate.PUERTAS` y del docstring de cada tool (el del dueño si es alias), con las normas que cita enlazadas a su `porque.md`; `--fix-doc` lo regenera y `--check-doc` falla si diverge. El docstring del catálogo dejaba una cifra a mano (AP-47). 5863 tests, 24 puertas |
| v41.10 | 2026-10-17 | **Un handler se juzga por si el fallo llega al llamante, no por si deja rastro.** AP-51: un `log()` suelto ya no absuelve a un `except Exception` que devuelve un vacío; solo expone la mutación de un contenedor o la llamada a una función del módulo que lo hace (`expositores`). AP-52: `var.update(otro)` se lee cuando `otro` es un dict literal asignado una vez. Lo que ninguno de los dos detectores sigue queda declarado en `cobertura_parcial`, con test. 5858 tests, 24 puertas |
| v41.9 | 2026-10-17 | **El contrato de una tool sale de su código: un solo lector de argparse, el catálogo no afirma params que la CLI no tiene y la puerta de AP-37 mide lo emitido.** `vault/meta_toolkit/flags_cli.py` es el único lector de `add_argument` y los cuatro que leían con regex delegan en él; un flag `BooleanOptionalAction` se publica booleano y su `false` llega a la CLI; `check_sync` falla con un param del catálogo que no es flag de argparse (AP-40) y se retiran 81; `vault_tags` deja de prometer `total`, `renamed` y `tags`; la puerta `noop` corre el banco (deuda `ap37_mide_lo_declarado` saldada). **Cambio de contrato:** campos de `vault_tags` sustituidos (anotados en `superseded_fields`). 5852 tests, 24 puertas |
| v41.8 | 2026-10-17 | **Lo que el producto promete lo ejerce alguien: el banco de AP-37 ejecuta cada ejemplo, el puente de ADR-0002 queda cerrado y los sanadores escriben en lote.** `vault_noop_audit --ejecutado` corre cada línea del `example` de las tools con side effects sobre una copia desechable, con el proyecto y los ficheros que presupone, y contrasta el árbol con el envelope: seis tools que escribían callando lo dicen ya, y la que no escribe declara por qué; `vault_security_scan` cuenta lo que escanea, no afirma «Riesgo: BAJO» sin ficheros de código, rechaza la categoría que no existe y deja de prometer un `--depth` que no aplica; cinco de los seis últimos módulos del puente migran a `vault/kernel`, el sexto queda como ancla declarada y `vault_arch --check` falla si uno queda sin hogar (deuda `puente_scripts_impl_sin_contrato` saldada); `sanadores_sin_lote`, `heal_ap46_escribe_sin_atomic_write` y `spec_validate_returns_ciego` saldadas. **Cambio de contrato:** `--categories` con un valor desconocido devuelve `INVALID_CATEGORY` en vez de descartarlo. 5844 tests, 24 puertas |
| v41.5 | 2026-10-15 | **Las normas tienen métricas, se vigilan entre sí y los sanadores escriben en lote.** `vault_metricas` publica métricas de desarrollo y de producto con objetivo, plazo e histórico observado, y su puerta falla si el documento diverge; `vault_norms_coherence` suma C8 (un sanador que sube otra norma es una colisión medida), C9 (lo que una norma dice de sí misma no se contradice) y C10 (la máquina de estados no atrapa); `vault_io.escrituras_en_lote()` (AP-47) baja `vault_frontmatter_completar` de 2990 s a 32 s y `vault_graph_fix` clasificado de 107 s a 15 s, y `vault_graph_fix` salta la nota ilegible en vez de abortar (AP-46). Los sanadores que siguen sin lote quedan declarados (`sanadores_sin_lote`). 5604 tests, 24 puertas |
| v41.1 | 2026-10-07 | **Qué contrato cumple cada nota y qué notas no pertenecen a ninguna sección.** Clase `sin_seccion` en el contrato: un `.md` de la raíz o de una carpeta no registrada lleva identidad y timestamps, no CIA, `agent`, `tags`, `type` ni `status`. `vault_validate --check cumplimiento` informa por nota las versiones del contrato que cumple y lo que le falta para la vigente. `vault_audit` publica `notIntegrated` (notas que solo enlaza un índice) y la acción de las huérfanas deja de citar AP-13. 4463 tests, 23 puertas |
| v41.0 | 2026-10-07 | **El contrato de nota es el criterio de lo que se escribe y se valida.** `vault_contrato_nota` es el dueño de los campos de una nota y de su nivel en cada versión desde v18; `vault_validate --contrato vNN` valida contra una versión anterior y cada versión desde v18 publica su JSON Schema en `schemas/`. **Ruptura:** `type` y `status` pasan de recomendados (v37–v40) a requeridos en notas de contenido, por presencia; `vault_frontmatter_completar` los pone. Los seis escritores cumplen el contrato entero; `jsonschema` declarado en el extra dev. 4431 tests, 23 puertas |
| v40.36 | 2026-10-05 | **Lo que encontró usar la wheel contra un vault real.** Escritura en LF también en Windows (primitivo atómico e índices de sección); `vault_append` separa el bloque, deja un solo salto final y refresca `updatedAt` (AP-13); una escritura con frontmatter ilegible sale con `FRONTMATTER_PARSE_ERROR` y `vault_read` lo declara (AP-51, AP-52); soltar el último lock retira `.locks/` y `vault_knowledge_save` comparte lock con los demás escritores; `vault_reindex` no muere por el límite de 60 s; `vault tools show` publica los parámetros; el upgrade sella en LF y crea sus carpetas de registro. 4276 tests, 22 puertas |
| v40.35 | 2026-10-04 | **Producto que un tercero instala y usa sin exponer su disco ni su vault.** Seguridad: el MCP por HTTP exige token y rechaza `Origin`/`Host` ajenos (SP-04), los argumentos MCP se validan contra el schema, `vault_diff` no sale del vault y los envelopes no filtran rutas ni traceback. Identidad: registro de proyectos (AP-63), nombre de fichero con `slugify_strict` (CN-01), `Status` y `ErrorCode` derivados de sus registros (CN-03, AP-52) y H1 obligatorio (CN-04). Un solo escritor de frontmatter en el núcleo (AP-46), escrituras bajo lock entre procesos (F1, CIA) y ningún vault fantasma con `VAULT_ROOT` inexistente (AP-36). La wheel deja fuera la gobernanza del estándar y lleva el servidor MCP. 4238 tests, 22 puertas |
| v40.34 | 2026-08-19 | **La cadena de valor optimizada con el algoritmo de Musk, sin tocar una regla del vault.** Tres ganancias de infraestructura que cumplen la misma promesa —memoria documental persistente, auditable y gobernada sobre markdown plano— más barata de mantener. **Caché AST** en `vault_arch` y `vault_grafo_import` (clave ruta+mtime+tamaño): el guard que dibuja las fronteras re-parseaba los ~250 ficheros del alcance en cada analyzer, y el que mide los imports 568 veces por ejecución; `test_arquitectura.py` pasa de 155s a 98s y el gate `arquitectura` de 12.8s a 8s. **Batch de git** en `vault_changelog_check`: ~80 subprocess por ejecución se reducen a dos pasadas (`cat-file --batch-check` + `show` múltiple), y el gate `changelog` pasa de 7.7s a 0.4s. **`vault_fix_all`** — una tool nueva que regenera todos los artefactos derivados en el orden correcto (tools-catalog → env-table → baseline de campos → ARQUITECTURA → BLUEPRINT → cifras → índice), cerrando el drift recurrente que dejaba derivados stale tras cada cambio. El README, además, mentía sobre sí mismo: decía v34, 49 normas y 17 carpetas cuando el registro decía v40.33, 74 y 22 — ninguna puerta lo veía porque `vault_doc_counts` vigila cifras y no prosa; corregido. Ninguna regla de ordenar, clasificar ni estructurar la data cambió: es infraestructura pura |
| v40.33 | 2026-08-19 | **Adapter de modelo LLM: el vault se adapta al que conecta, sin intervención manual.** El estándar funciona con cualquier modelo, pero hasta ahora el budget de contexto era un número fijo (4000 tokens) independiente de la ventana real del modelo. `vault_model_profile` auto-detecta el modelo desde `clientInfo.name` del handshake MCP, resuelve el perfil en `model_profiles.json` y expone el budget correcto. `vault_context_pack` lo consume dinámicamente: claude y cursor reciben 15000 tokens, gpt-4o recibe 8000, deepseek 6000, gemini 4000, y cualquier modelo nuevo recibe un floor de 2000 tokens. La propagación funciona en tres capas: MCP detecta y propaga via `VAULT_MODEL_PROFILE`, la tool la lee via `leer()` del registro de entorno, y el consumer la usa al resolver el budget. El servidor MCP no necesita configuración adicional: el perfil se infiere del nombre del cliente en el handshake. Fix posterior: sincronización de registros derivados (`env-table.json`, `field-compat-baseline.json`, `docs/BLUEPRINT.md`), corrección de encoding UTF-8 en subprocess y registro de entorno vía `leer()` en vez de `os.environ` directo |
| v40.32 | 2026-08-16 | **Lo que se publica es solo el estándar, y ahora lo mide algo.** Al preparar la primera publicación del repositorio apareció la promesa que ninguna puerta cubría: en el mismo disco, al lado del toolkit, viven copias de vaults reales de otros proyectos —notas privadas, runbooks con credenciales, datos de clientes— y lo único que las mantenía fuera de git era el `.gitignore`, que es **advisory**: no para un `git add -f`, ni para un directorio hermano que nadie añada al fichero, ni para una reordenación que rompa la cadena de des-ignorados de `vault-sandbox/`. Un fallo ahí no da error: da un commit publicado, y publicado es publicado aunque se borre después. `tests/test_publicacion_limpia.py` mide **el índice de git**, no el disco, y comprueba las dos direcciones —que nada prohibido entre, y que `tool-spec.json` no salga por exceso de exclusión—. Su propio test de autocomprobación cazó el fallo del primer intento: la exención de rutas de ejemplo buscaba `users` en cualquier posición y casaba con el `C:\Users\` del prefijo, o sea eximía toda ruta de Windows; verde y ciego a la vez, que es el defecto que el fichero existe para no cometer. De paso, `docs/SKILLS.md` afirmaba a mano que `CURRENT_VERSION` era **v39.3** —veintiocho versiones de retraso, en el documento que describe a los agentes qué sabe hacer el vault—: `test_version_coherence` declaraba medir «los cinco sitios» y `docs/` no era ninguno, otra vez alcance declarado más ancho que el recorrido. Y el repositorio estrena `SECURITY.md` y `CONTRIBUTING.md`, que cierran el hueco `contrato_con_quien_contribuye` que v40.31 había publicado como `descubierta` |
| v40.31 | 2026-08-16 | **La pregunta que ninguna de las veinte puertas se hacía: ¿puede usar esto otra persona?** Todas medían el repo contra sus propios registros —que el catálogo no diverja del JSON, que la baseline no crezca, que el plano no envejezca— y en esa sala no estaba el consumidor. Hecha la pregunta con la versión anterior recién cerrada y todo en verde, apareció un defecto en menos de diez minutos: `pyproject.toml` prometía Python >=3.9 y la CI ejecutaba solo 3.11; seis sitios rompían **al importar** en 3.9 —`ast.AST | None` en una anotación se evalúa al definir la función—, dos de ellos en módulos que importa medio repo, de modo que quien instalara en 3.9 o 3.10 no habría arrancado nada. Es la misma forma que los siete ceros de v40.30 y el mismo argumento que la regla 7, aplicado esta vez a lo que el producto **promete**: `vault_produccion` registra cada promesa hecha a quien instala —versión mínima, dependencias, plataformas, superficie de red, forma de invocación— junto al predicado que la ejerce de verdad, y la puerta falla cuando una promesa marcada como cubierta se queda sin ejecutor. Dos huecos quedan publicados como `descubierta` con el motivo escrito, en vez de tapados |
| v40.29 | 2026-08-15 | **La baseline de AP-52 llega a cero: 158 sitios en v40.0, nueve al empezar, ninguno al cerrar.** Los nueve que quedaban llevaban desde v40.9 declarados como deuda con el motivo escrito —«la pregunta de fondo no es cómo se escribe el envelope sino quién lo escribe»—: `vault/indices/` y `vault/durabilidad/` devolvían `{"ok": False, "error": ...}`, la forma exacta del envelope de una tool, y tres adaptadores lo reenviaban al consumidor sin `error_code` ni `recovery`. Las dos salidas obvias eran malas: que el dominio importe `vault_errors` lo ata al catálogo de la herramienta y deja de ser dominio; devolver un dict con más campos no mueve nada. La salida es **partir la frase en dos mitades con dueño**: el dominio nombra la **causa** (`vault/kernel/fallos.py`, hoja sin un solo import fuera de `typing`) y la herramienta nombra la **recuperación**, con la tabla de equivalencias en un único sitio (`vault_errors.emit_fallo`) porque copiarla en tres adaptadores habría sido AP-57 cometido al saldar AP-52. Se **levanta** en vez de devolver: un fallo devuelto como valor se ignora por olvido y uno de los cuatro casos es el borrado del vault sin confirmar. Dos códigos nuevos en el catálogo antes que forzar el mapeo a `FILE_NOT_FOUND`, cuyo `recovery` manda ejecutar `vault_search` sobre las notas: un `recovery` que no recupera es peor que ninguno, porque el consumidor sí lo obedece |
| v40.28 | 2026-08-15 | **La pregunta que v40.27 dejó abierta era «¿cuántas veces más pasa esto?», y a ojo no se contesta con 136 módulos.** El hallazgo de v40.27 —veintiún importadores cruzando una frontera de negocio para leer una tabla— se convierte en norma medida: **AP-62, el consumidor paga el fan-out del productor**, con `vault_recursos` como guard y una vigésima puerta. Una arista es deuda cuando se dan las cuatro: el destino no está en el núcleo, tiene fan-out mayor que cero, todo lo que el origen le pide es un recurso —constante o función pura— y los dos están en contextos distintos. Lo caro fue la tercera: la primera versión miraba referencias directas y daba por «pura» una función que recorre el vault a través de un helper local, que es **AP-44 cometido en la tool que nace para detectar que el consumidor no ve lo que paga**; se arregla propagando el acoplamiento a punto fijo. Medidos diez sitios, se saldan ocho con el mismo movimiento cuatro veces —`vault_version`, `vault_fundamentals_catalog`, `vault_audit_catalog`, `vault_mermaid_reglas`, todos hojas de fan-out cero, con la fachada reexportando por no-derogación—: **10 → 2 sitios, 42 → 35 cruces, cero nuevos**. Los dos que quedan **declaran por qué**: `vault_spec_generate_catalog --write` reescribe `vault_mcp_catalog.py` entero, así que el corte se desharía solo en la primera regeneración. De paso, el test de v40.27 resultó estar **vacío** —comprobaba fan-out contra `grafo()`, que no devuelve una adyacencia, y por tanto era cierto siempre—: el mismo cero fabricado de v40.17, ahora con control negativo |
| v40.27 | 2026-08-14 | **Veinte de los sesenta y dos cruces de contexto eran tools leyendo una tabla constante.** Los cruces de `arch-baseline.json` llevaban veintiséis versiones subiendo —48 → 62— sin que ninguna puerta se pusiera roja, y la medida dice por qué: veinticuatro de ellos iban al mismo destino, `vault_norms`, y veintiuno de sus veinticuatro importadores solo pedían datos. Hasta v40.26 eso no se podía ver, porque el catálogo compartía fichero con el motor que lo audita; partido, quedó con **fan-out cero** —ni un `vault_*`, solo `re` y `typing`—, que es la forma exacta de `vault_registry`, ya en el núcleo. Se muda allí, `compute_norm_refs` se va con él por ser derivación pura de catálogo, y los veintiún importadores pasan a pedirle el dato al dueño en vez de a la fachada que arrastra el motor entero. **62 → 42 cruces, cero nuevos, `off_port_total` intacto en 12.** Y como la cifra bajó por un movimiento y no por una regla más laxa, se añade lo que faltaba para que no vuelva a subir: `PRESUPUESTO_DE_CRUCES` presupuesta el **par de contextos**, no el sitio —«Autoría depende de Gobernanza» se decide una vez—, con `permanente`, `a_eliminar` + fecha o `en_estudio` + hipótesis escrita, y un par nuevo **bloquea la puerta**. La baseline decía cuánta deuda hay; esto dice hacia dónde va, que es la pregunta que nadie tuvo que responder mientras la cifra crecía |
| v40.26 | 2026-08-14 | **`vault_norms` eran 5.158 líneas haciendo de catálogo, de motor y de fachada a la vez**, con el 60% del fichero ocupado por una sola constante. No era un problema de clasificación —su fan-in es 26, no el del núcleo— sino de que tres cosas distintas compartían fichero. Se parte en `vault_norms_catalog` (los datos: `NORM_CATALOG` y el vocabulario de estado, sin leer el vault, sin escribir nada, sin importar ninguna tool), `vault_norms_engine` (el motor de `--audit`, el drift del marco y el heal de AP-46) y la fachada, que **reexporta los siete símbolos públicos y los cinco privados que usan los tests**: por eso ningún llamador se toca y el diff se lee como movimiento puro. Las catorce entradas de `arch-baseline.json` cuyo origen cambió de nombre se migraron por sustitución explícita con el mapeo escrito, no con `--freeze`, y `crossings_total` sigue en 62 y `off_port_total` en 12 antes y después. El corte obligó a decir en voz alta dos cosas que estaban implícitas: `vault_vocabulario` apuntaba con `derivado_de` a la fachada, y al mudarse el dato eso habría contado al catálogo como copia de sí mismo (AP-49); y `vault_norms_coherence` dio diecisiete afirmaciones por sin traza porque el código había cambiado de fichero — ahora **deriva** los módulos hermanos de los imports de la fachada en vez de llevar el reparto escrito a mano, que habría envejecido a la siguiente partición |
| v40.25 | 2026-08-14 | **Se sabía que había 221 enlaces rotos y no se podía decir cuáles.** El truncado a veinte de `wikilinks_unresolved_sample` es presentación — y se había colado en el dato: `--report` escribía a fichero ese mismo dict recortado, en el único destino donde no hay razón para cortar. Como reparar los enlaces es decisión del dueño y no del estándar, entregarle la lista era la única acción que el hallazgo desbloqueaba, y no se podía entregar. Con la lista entera, 221 dejan de ser 221: salen de **20 notas origen** y **125 de un solo fichero**, repartidos en tres tipos que se arreglan de forma distinta. Una nota de auditoría por vault en `/ans`, `vault-builderx` y `/vcloud`, con autorización explícita por vault, sin crear un solo stub —escondería el hueco en vez de cerrarlo— y sin tocar ningún enlace. El contraste devolvió `frontmatter_unparseable` vacío en los tres: las cuatro notas de `/ans` que no parseaban las lee ya la migración de v40.23 a `vault_lib.parse_frontmatter` |
| v40.24 | 2026-08-14 | **Trece baselines, doce ficheros, ocho copias del mismo cargar-y-congelar** — tres de ellas con el cuerpo idéntico palabra por palabra y comentándose entre sí. El campo `objetivo` que pedía la capa 7 no se podía añadir sin escribir la novena copia, así que primero aparece el dueño: `vault_baseline` (núcleo, fan-out cero) se queda con la carga, la escritura, el contrato de metadatos y la negativa a crecer, y los `_baseline()` locales sobreviven reducidos a delegación con `superseded_by:`. Salió de ahí un fallo latente de v40.23: `vault_excepcion_declarada` escribía la clave `sitios` y leía `sites`, invisible solo porque la baseline nació vacía — el primer `--freeze` habría devuelto todo lo congelado como nuevo. Con el mecanismo ya en pie, `gancho_sin_presupuesto` deja de ser informativo: los seis ganchos del kernel declaran objetivo, dueño y cadencia en `PRESUPUESTO_DE_GANCHOS`, un séptimo sin declarar falla la puerta, y el vencimiento de la revisión se deriva de `revisado + cadencia_dias` en vez de escribirse. La pendiente de cada baseline sale de `git log` en cada ejecución — escribirla sería AP-53 |
| v40.23 | 2026-08-14 | **Una nota con doce corchetes tumbaba el barrido entero, y seis parsers llevaban versiones leyendo el vault como si no tuviera frontmatter.** AP-61 «el guard cae con el dato que vino a medir»: `RecursionError` no hereda de `yaml.YAMLError`, así que un `except yaml.YAMLError` alrededor de `safe_load` parece contener el fallo y lo deja subir entero — el radio es asimétrico, el dato malo es una nota y la caída es el vault. El plan contaba cuatro sitios; el barrido por AST encontró **doce**, y se corrigieron los doce en vez de congelarlos, así que la baseline de `vault_excepcion_declarada` **nace vacía**. Medido aparte y peor: los seis parsers de frontmatter escritos con `re.match(r"^---
…")` devolvían `{}` en **110 de las 126** notas de `vault-sandbox/`, porque el patrón no casa `---
` ni sobrevive al BOM de Windows y ambas cosas están en el material real; `{}` no es un error visible, es la respuesta legítima de «esta nota no tiene frontmatter», y por eso la ceguera no la vio ninguna puerta. Los seis delegan ya en `vault_lib.parse_frontmatter`. Y `cli/registry._load_spec` deja de presentar una spec corrupta como catálogo vacío: con ella ilegible `check_required_args` no validaba nada y `cli doctor` seguía diciendo que todo estaba bien — ahora falla cerrado y el diagnóstico distingue ausente de ilegible |
| v40.22 | 2026-08-14 | **Las 57 normas mudas de AP-60 hablaron y la baseline quedó en cero**, saldada por atrición y no por congelación: 40 pares recíprocos de `distinguido_de`, escritos dentro de la categoría porque es donde vive la confusión real —el racimo `linking` AP-31/32/33/34 y el `metadata-completeness` AP-26/27/29/30 fueron los densos—. Cada texto nombra el **discriminador observable**, no la intención: presencia frente a valor (CN-03 vs AP-29), dirección del desfase (AP-04 va por delante del código, AP-08 por detrás), sujeto medido (AP-04 mide la nota, AP-42 mide la tool), dirección del cruce de frontera (AP-15 entra material ajeno, AP-36 salen side-effects). Ninguna necesitó `distincion_no_aplica`: las que parecían aisladas —AP-43 en `governance`, AP-41 en `lifecycle`— tenían pareja fuera de su categoría, que es exactamente lo que un detector por categoría no habría visto. **Contraste de la regla 7** sobre los cuatro vaults consumidores en solo lectura: cifras idénticas a v40.14 (ans 221/1709, builderx 106/1113, vcloud 3/574, electron 0/523), `frontmatter_unparseable` 0 en los cuatro y los dos conflictos de AP-05 de `/ans` en pie — no se reparan sin su dueño |
| v40.21 | 2026-08-14 | Mirando el repo **como grafo** apareció el que ningún guard podía ver: `vault_norms_coherence` C5 comprueba que la distinción entre dos normas sea recíproca **iterando sobre `distinguido_de`**, así que solo alcanzaba a **13 normas de 71** — las otras 58 no estaban exentas, estaban invisibles. El incentivo estaba invertido: declarar una distinción obliga a editar la otra norma (AP-59 pagó tres ediciones y un fallo de puerta en v40.20) y callarse sale gratis y verde, que es justo lo que el estándar prohíbe en `cobertura_descubierta`. **AP-60** y C7 lo miden **por norma y no por par**, porque el detector de pares se probó y se descartó: de sus 68 pares confundibles, **59 eran `vault_audit`, `vault_write` y `vault_norms` consigo mismos** — cuarto intento fallido de detectar solapamiento semántico, que sigue abierto. Dos salidas honestas y ninguna tercera: `distinguido_de` con contenido o `distincion_no_aplica` con motivo escrito; el silencio cuenta como deuda, baseline de 57 que solo encoge. **Sin puerta nueva**: C7 vive en la tool que la puerta 14 ya ejecuta, porque sacarla aparte habría puesto un segundo dueño sobre el catálogo de normas — AP-57 cometido para ganar una casilla en la tabla |
| v40.20 | 2026-08-14 | El **núcleo de este repo era una lista de quince nombres escrita a mano** en `vault_arch.CONTEXTS['kernel']['modulos']`, y ninguna puerta la contrastaba con nada. Sobre ella se apoyaba el guard de fronteras entre contextos: si la lista estaba mal, el verde era correcto respecto a un mapa equivocado. **AP-59** y `vault_kernel` (puerta 18) miden tres invariantes — K1 el núcleo no depende del dominio, K2 fan-in alto y fan-out bajo, K3 se mueve menos que lo que sostiene — con los umbrales **derivados del escalón** de la distribución y publicados con su ratio, porque un literal ahí sería AP-47 dentro de AP-59. Al medir para la tanda **dos hipótesis propias resultaron falsas** y quedaron corregidas antes de escribir código: K1 ya estaba medida y verde, y las seis «fugas» del kernel eran los seis `GANCHOS_DEL_KERNEL` declarados con motivo. Con la lista bien elegida aparecieron aun así **tres módulos que no se comportan como núcleo**: `vault_log_error` declarado kernel con fan-in 0, `vault_io` con fan-out 11 y 30 commits, `vault_errors` con 14 sobre una mediana de dominio de 9. Ninguno roto, ninguno visto. La precondición era otro AP-57 que nadie podía ver: **trece módulos parseaban imports por su cuenta** y los dos principales no coincidían —`vault_arch` filtra por prefijo e ignora los relativos, `vault_ciclos` filtra por pertenencia y los cuenta—, invisible para `vault_criterios` porque solo mide módulos que nombran `*.md`. `vault_grafo_import` es ahora el dueño, con fan-out cero y **las dos proyecciones conservadas con nombre**: unificarlas cambiaría los cruces de uno y las aristas del otro a la vez, estrenando deuda en dos baselines por un refactor que no arregla nada |
| v40.19 | 2026-08-14 | AP-57 tenía un lado ciego declarado en ninguna parte: `vault_criterios` solo leía `scripts/*.py`, así que la copia de un criterio al otro lado de una **frontera de lenguaje** era justo la que la norma no podía ver — y v40.18 acababa de encontrar una. Se añade el registro `FRONTERAS`: cada frontera con su **zona** (clave de `vault_arch.CONTEXTS`), su **norma** y la **pasarela** por la que el criterio debe cruzar; al otro lado la exención no es importar al dueño, que no se puede, sino leer el artefacto derivado. Cuatro fronteras declaradas — `.mjs`, CI, `Makefile`, `.ps1` — y el alcance también: un ejecutable de otro lenguaje fuera de toda zona sale como `frontera_no_declarada`. Lo que midió al nacer: **la CI listaba a mano seis puertas de las diecisiete del registro y once no se ejecutaban en ningún PR** —changelog, arquitectura, blueprint, ciclos, criterios entre ellas—, y `make check` no ejecutaba ninguna. Nada estaba roto: la lista se quedó quieta mientras el registro crecía, que es como envejece una copia a través de una frontera. Los dos preguntan ahora al registro |
| v40.18 | 2026-08-13 | El criterio «esta tool no tiene script Python» estaba escrito **cinco veces** —`cli/registry.py`, el literal del `.mjs`, `check_contracts` con su propia regex, el test de AP-48 con la suya, y ninguna comparación entre ellas— a través de una frontera de lenguaje que `vault_criterios` (AP-57) no puede cruzar porque solo lee módulos Python. Ya había cobrado una vez: siete tools se despachaban en JS mientras `vault_smoke` probaba el `.py`, y `vault_graph` devolvía `ok: true` sin escribir el grafo. Ahora el dueño es `vault_mcp_catalog.NATIVE_JS_TOOLS`, viaja en `js_native_tools` del catálogo, y los cuatro consumidores lo leen de ahí; `--check` contrasta Python, JSON y el respaldo del `.mjs`, y `--check-contracts` y el test de AP-48 dejan de traer lector propio. El cambio de `const` a `let` —necesario para que el catálogo pueda sobreescribirlo— rompió dos lectores en el acto: la prueba de que eran copias, no vistas |
| v40.17 | 2026-08-13 | El repo declaraba **cero ciclos de importación** y era verdad leyendo solo el nivel de módulo: el cero lo fabricaban **92 imports diferidos en 40 módulos**, el rompe-ciclos manual aplicado tantas veces que dejó de ser excepción y pasó a ser la arquitectura sin que nadie lo decidiera. Contándolos aparece un componente fuertemente conexo de **14 módulos** con el núcleo entero dentro — el que hacía que `vault_errors_trace`, un escritor de trazas de bajo nivel, importase `vault_io` completo para tres símbolos. **AP-58** y `vault_ciclos` (puerta 17) lo miden, y la deuda son **30 de 92**: solo los diferidos cuyo destino vuelve al origen; los otros 62 se publican sin congelarse, porque una baseline llena de ruido es una que nadie revisa. La inversión se ejecuta una vez: `vault_raiz`, `vault_fs` y `vault_ledger` salen de `vault_io` como hojas por la costura mecanismo/política, `vault_io` reexporta cada símbolo y ningún consumidor se toca. El trace pasa a pedir `escritura_atomica` con `guarda_secretos` en vez de la política entera. Y verificar las dos afirmaciones del cierre destapó un tercer defecto que el refactor no había tocado: el test que decía medir la cascada de trazas **pasaba con el bucle reintroducido**, porque alimentaba JSON impecable del que el saneado no saca ni un fix — AP-44 cometido dentro de la prueba que existe para cazarlo. Con comillas tipográficas y NBSP: 5 trazas, **960 escrituras** |
| v40.16 | 2026-08-13 | Cinco defectos que un QA externo vio desde fuera y ninguna puerta veía desde dentro, todos con la misma forma: la medida estaba verde y verde no significaba lo que decía. `vault_ingest` extraía wikilinks de dentro de un fence, escribía frontmatter sin `yaml_scalar` y perdía en silencio la nota que no se pudo escribir; `vault_graph_fix` aplicaba un informe sobre un fichero ya cambiado y ahora lo para con `source_sha` y `STALE_REPORT`; dos tools respondían a un `file_lock` fallido escribiendo igual (AP-54). AP-21 corría sobre el texto crudo y rechazaba la nota que documenta AP-21 — es la única medida de `scan_content` que se recorta al fence, porque mide resolución de enlaces y no seguridad. La capacidad consulta → contexto era **inalcanzable por MCP**: la pregunta era posicional, no se publicaba en el `inputSchema` y `--check-params` medía la única dirección que no ve ese caso. Y tres guards medían menos de lo que decían: la capa 4 del plano daba una norma por cubierta si un test la **mencionaba** —22 de 69, irreversible por baseline que solo encoge—, `_BASELINES` publicaba 6 de las 9 baselines del repo, y C2 de AP-55 aceptaba la cabecera del módulo que su propia baseline prohíbe desde v40.11. El checklist de puertas de `CLAUDE.md` deja de escribirse a mano: lo genera `vault_gate --fix-doc` desde `PUERTAS` y `--check-doc` lo compara literalmente |
| v40.15 | 2026-08-12 | **AP-05** deja de ser la última norma `critical` sin detector, diecisiete versiones después. El problema declarado —decidir qué es «el mismo dato» sin embeddings— sigue abierto **en general**, y no hacía falta resolverlo entero: un dato **tipado** (IP, URL, puerto, semver) escrito como `clave: valor` lleva su identidad al lado y se compara por igualdad. `vault_fuente_unica` (puerta 16) mide esa parte y declara el resto en `cobertura_parcial` — la prosa, el valor sin tipo y el sinónimo siguen sin medirlas nadie, porque una medida parcial presentada como total es peor que ninguna. El contraste de la regla 7 devolvió el ejemplo literal que el manifiesto usa desde v19: `host_ip` con `10.10.10.45` y `10.10.10.50` en dos notas del mismo servidor, y `pve_version` entre `9.1.1` y `8.4.16`. Los patrones tipados viven en `vault_regex`, su dueño (AP-50), y no en el detector. `vault_arch` cazó de paso una clasificación equivocada —la tool nació en el meta-toolkit, que no toca las notas de nadie— y se corrigió moviéndola, no ampliando la baseline |
| v40.14 | 2026-08-12 | La validación que corre **al nacer la nota** medía con su propio criterio en los cuatro sitios donde ya había dueño (AP-57), y con los dos signos del error a la vez: resolvía por basename —el enlace roto pasaba, en verde— y no miraba `aliases:` —avisaba del bueno—. Los dos se sostienen: el ruido enseña a ignorar el aviso justo cuando el aviso deja escapar lo que importa, y así un vault real llega a 221 enlaces muertos con la validación puesta. `vault_lib` estrena dos dueños más, `resolver_destino_wikilink` e `indice_de_destinos`; sin origen, una ruta relativa se devuelve sin resolver, porque no saber no es resolver a la raíz. Ninguno de los dos entra en el registro de `vault_criterios`: sus señales (`"|"`, `"#"`, `"aliases"`) no distinguen nada y daban 10 falsos, así que el límite se declara en vez de comprarse el verde con ruido |
| v40.13 | 2026-08-12 | **AP-57** — la norma que v40.12 debió traer y no trajo. Aquella tanda arregló **cuatro** defectos de una misma tool y los cuatro tenían la misma forma: el registro canónico existía y nadie lo consultaba. Cuatro parches sin norma es exactamente lo que la regla 4 prohíbe. AP-57 generaliza AP-50 de **datos** duplicados a **criterios**: qué es una instantánea, qué es documentación del estándar, qué es código y no enlace. La diferencia importa porque un dato duplicado se ve al compararlo y un criterio vive enterrado en un `if`. `vault_criterios` (puerta 15) lo detecta por la constante distintiva del dueño, y **declara su límite antes de que nadie se apoye en él**: la detección es sintáctica, así que verde no prueba que no haya copias — prueba que no hay copias de la forma que sabe reconocer. Auditar con ella el primer día encontró la misma forma en `vault_graph_fix`, que **escribe**: su `skip_set` de instantáneas ya divergía de `vault_io.SNAPSHOT_DIRS`, y ahí la divergencia no infla un número — repara dentro de una instantánea congelada, que es dejar de serlo. Mirando esa tool salieron dos defectos más de la misma familia, ambos de escritura: reescribía wikilinks **dentro de un fence** —corrompiendo el ejemplo de la nota que documenta la sintaxis— y despojaba la carpeta de `[[carpeta/nota]]` a ciegas, que es el error de basename de v40.12 con el signo contrario: allí un enlace roto salía verde, aquí un enlace bueno se vuelve ambiguo. Ahora solo despoja si el destino con carpeta no existe **y** el basename es único; sin índice no toca nada. Y un cuarto, latente: `emit_error` construye el envelope, no lo devuelve como exit code, así que `--apply --check` publicaba `UNEXPECTED_ERROR` —«fallo interno»— sobre un error de uso con arreglo. Ninguna prueba había pisado esa rama |
| v40.12 | 2026-08-12 | **AP-56** y la mitad que faltaba desde v40.2: el frontmatter que existe y el consumidor no lee. v40.2 arregló la escritura —`yaml_scalar` cita el valor— y dio el asunto por cerrado; lo que ya estaba en disco nunca se tocó. El contraste de regla 7 contra los cuatro vaults consumidores encontró **doce notas** con bloque `---` que `yaml.safe_load` rechaza: para Obsidian no tienen id, ni tags, ni estado, y como el bloque se ve al abrir el fichero nadie las revisa. Dos causas —ocho por el `: ` sin escapar, cuatro porque **el bloque no cierra** y el parser revienta cientos de líneas más abajo, señalando dónde explotó y no dónde está el fallo—. `vault_frontmatter_heal` repara las dos y se niega al resto: completar un YAML truncado inventa dato. Su única garantía es del consumidor, no suya: tras reparar, `yaml.safe_load` devuelve un dict y **ninguna clave que ya se leía cambia de valor**, o no escribe. Y tres defectos más de `vault_foreign_check`, los tres con la misma forma —el registro canónico existía y esta tool no lo consultaba—: instantáneas congeladas contadas como notas, wikilinks dentro de un fence contados como enlaces rotos (87 de 301 en /ans; solo visibles tras excluir la doc del estándar) y destinos con carpeta resueltos por basename, que daba por bueno lo que Obsidian pinta roto — el sentido de error peligroso, porque la medida sale verde |
| v40.11 | 2026-08-12 | Las 47 afirmaciones de cobertura que v40.10 congeló, saldadas a cero **una a una**, y el hueco en la dirección contraria. Al triarlas se vio que la mayoría no eran coberturas falsas sino **mal atribuidas**: AP-27, AP-28 y AP-30 nombraban `vault_validate` o `vault_quality_check` teniendo entrada propia, con nombre y peso, en `vault_audit.PENALIZACIONES` — el catálogo no mentía sobre *si* la norma se aplica sino sobre *quién*. Cada claim se resolvió leyendo la función que dice cumplirla, nunca por grep: el grep sirve para **descartar**, jamás para **confirmar**, y el contraejemplo estaba en el propio dato — `vault_audit` emite `"norm": "CN-01"` sobre un hallazgo de *scaffold*, así que confirmar por grep habría cerrado CN-01 con el criterio del propio guard, que es el AP-44 que la tool existe para detectar. Dos campos nuevos porque faltaba vocabulario: `tools_del_patron` —un PAT-x no se detecta, se sigue, y sus ocho afirmaciones eran un error de categoría contado como deuda— y `cobertura_descubierta`, la única forma de que un campo requerido quede vacío, con el motivo escrito y mordiendo también en la dirección inversa. Cinco normas lo declaran, entre ellas **AP-05, la única `critical` sin detector**, nombrada en el changelog y en la capa 7 del plano en vez de esconderse en un `[]`. Y **C6**: seis penalizaciones del healthIndex restaban con `norma: null` desde v19 — nadie medía código sin afirmación mientras C2 medía afirmación sin código. Nace en cero y sin baseline, a propósito |
| v40.10 | 2026-08-12 | Dos ejes que nadie había separado, y un catálogo que se certificaba a sí mismo. **AP-55**: `NORM_CATALOG` declara a mano qué tools aplican y detectan cada norma, y el guard que existía para vigilarlo —`vault_voice.coverage()`, el guard de AP-43— comprobaba esos dos campos **leyéndolos**. Verifica el catálogo contra el catálogo, así que daba verde sobre 47 afirmaciones que ningún módulo respalda y era estructuralmente incapaz de verlas: AP-44 cometido dentro de un guard, por tercera vez en tres sitios distintos. `vault_norms_coherence` lo cruza con el código y con `vault_audit.PENALIZACIONES`, y destapó 54 valores de `tools_*` que mezclaban la tool con su flag y no resolvían para ningún consumidor, y AP-22 declarada `critical` mientras el audit la penalizaba por debajo de una `high` — seis versiones con los dos registros canónicos invertidos. Manda el que se ejecuta. En paralelo, el registro `NATURALEZAS` separa por **tool** lo que `CAPACIDADES` solo podía decir por grupo: construcción, documentación, custodia, consulta y meta-estándar, porque la mezcla ocurría dentro de los grupos —el grupo 1 tenía `vault_write` junto a `vault_move`, que decide dónde vive una nota— y forzarlo a dos categorías habría exigido afirmar que `vault_backup` construye |
| v40.9 | 2026-08-12 | El pilar y el plano, y el cero que estaba medido sobre un subconjunto. Se declara el **servicio** (`vault_servicio`) y sus capacidades, y la medida corrigió al plan: no son dos ejes sino **tres** — el grupo 35 gobierna *el estándar*, no la memoria documental de nadie, y sus 14 tools se venían contando como si sirvieran al vault del usuario. Encima de eso, `vault_blueprint` genera `docs/BLUEPRINT.md` atando once registros canónicos que no tenían nada que los uniera, con la capa norma → puerta → test naciendo con 16 normas sin cobertura y baseline que solo encoge. El defecto de fondo era de **alcance**: siete guards hacían su propio `glob("vault_*.py")` y publicaban ceros que solo valían dentro de ese glob. Con un alcance único y declarado, AP-52 pasa de 0 a 21 sitios reales —doce en `cli/`, que es justo donde el consumidor lee el error, convertidos a `emit_error`— y el detector de cruces, que solo miraba `ast.ImportFrom`, pasa de 0 a 16: `import X` seguido de `X._privado` era invisible, y el test que escribí en v40.8 pasaba porque el guard no podía ver lo que lo falsificaba. Además el generador de `vault-commands.md` publicaba `vault_restore.py --name`, un flag inexistente, en cada vault que el estándar crea, y `escribir_baseline` destruía la lista v1 anotada en el segundo `--freeze` |
| v40.8 | 2026-08-12 | La baseline de cruces fuera de puerto, de 47 a **0**, distinguiendo lo que nunca fue deuda de lo que sí: ~40 eran puertos que el código ya usaba y el registro no nombraba —doce `*_save` entrando por `status_frontmatter_lines` no son doce fugas—, y 5 eran cruces reales, cuatro de ellos un símbolo privado atravesando un contexto acotado. Antes de declarar nada se cerró el agujero que habría convertido el ejercicio en un blanqueo: un puerto ya no puede nombrar un símbolo que empiece por `_`, porque si no bastaba con escribir `vault_norms:_NORM_BY_CODE` en el registro para que la deuda desapareciera sin arreglar nada. Además `off_port_total` pasa a contarse por clave como su propia baseline —publicaba 48 junto a 47 sin que hubiera regresión— y el bootstrap del tool-spec deja de alimentarse de un derivado de su propia salida |
| v40.7 | 2026-08-08 | Terminación del recorrido de grafos convertida en invariante comprobado al importar (`peso × HOP_DECAY ≤ 1`), medido en el punto exacto de vuelco: peso 1,6 visita 59 nodos, 1,7 pasa a 605 y 2,0 a más de 3,6 millones; el `RecursionError` de PyYAML ante un frontmatter con ~500 niveles de anidamiento deja de matar la auditoría entera y se contiene en la nota que lo trae; **AP-53** — el changelog publicaba 5 fechas que el commit citado desmentía, y `vault_changelog_check` lo convierte en la undécima puerta con `--fijar-hash` para el paso que se hacía a mano; **AP-54** — `file_lock` no era reentrante y un hilo se bloqueaba contra sí mismo (26 tomas, 13 fallidas, 65,14 s), pero el defecto era que al fallar el lock se escribía igual, sin sincronizar, encima de quien sí lo tenía |
| v40.6 | 2026-08-07 | Las tres baselines de deuda pasan a indexarse por **firma de sitio** (`módulo::función::hash` sobre `ast.unparse`) porque `módulo:línea` reportaba como deuda nueva el mismo código diez líneas más abajo, y `--freeze` se niega a congelar sitios sin precedente en vez de fiarse de una receta manual de tres pasos; el heal de AP-46 dejaba de reparar tres de cada cuatro notas por deducir la clase de rotura de la presencia de un `---` que era una regla horizontal del cuerpo, y ahora prueba las candidatas contra `yaml.safe_load`; AP-52 de 110 sitios a **0** con tres códigos nuevos y exenciones por `módulo::función` para los tres sitios que parecen un envelope de error sin serlo; el `superseded_by` de `healthScore` deja de ser un registro sin consumidor y pasa a contrato de campos vigilado sobre 1.038 campos de 96 tools — décima puerta |
| v40.5 | 2026-08-07 | Contraste de la regla 7 contra dos vaults ajenos (609 y 128 notas): la documentación del estándar embarcada en un vault se contaba como enlaces rotos porque se excluía por nombre exacto, y una copia archivada con sufijo de versión —lo que la no-derogación pide— aportaba 75 falsos de 624 con `broken_links` saturando a los diez; pasa a ser el registro `DOCUMENTACION_DEL_ESTANDAR` y el `healthIndex` del sandbox sube de 60 a 64 sin tocar una nota; se confirma que el defecto de títulos de v40.2 llegó a vaults reales y que AP-46 tiene guard y audit pero **no heal**; deuda de AP-52 de 158 a 110, con dos clases de falso positivo del detector anotadas |
| v40.4 | 2026-08-07 | `CLAUDE.md` publicaba los dos comandos de salud del vault con `--root`, que ninguna de las dos tools acepta —contradiciendo la regla 1 del propio fichero— así que el comando que un agente copia para medir moría en `unrecognized arguments`, y duró versiones porque los comandos de la documentación eran lo único sin guard; `vault_doc_sync` gana una sexta comprobación estática sobre `CLAUDE.md`/`README.md`/`scripts/README.md`, con un test que ejecuta los comandos de salud leídos del documento y no copiados; la suite deja de escribir la versión corriente a mano (AP-47 dentro de los tests) |
| v40.3 | 2026-08-07 | `healthScore` satura (22 penalizaciones con topes que suman 285 sobre base 100: el propio `vault-sandbox/` puntúa 0) y se conserva igual porque lo leen los consumidores — se anota `superseded_by: healthIndex` y se le añaden al lado `healthIndex` y `healthProfile`, seis familias normalizadas cada una contra su tope y con `saturated` por familia; los 22 pesos pasan al registro `PENALIZACIONES` sin mover ni un punto, verificado contra una reimplementación literal del bloque viejo; `--check` de `vault_standard_upgrade` dejaba sellada la versión de quien solo preguntaba, y ahora declara `stamp_pending` sin escribir |
| v40.2 | 2026-08-07 | AP-52 (el error se emite fuera del contrato del catálogo): baseline de 158 sitios en 58 módulos que solo puede encoger, salida de la caracterización maliciosa de las 96 tools —92/92 rechazan un flag inexistente, 45/45 la invocación vacía, ninguna con traceback: el defecto no era cómo fallan sino la forma del envelope cuando fallan bien—; `vault_gate`, la puerta única que corre las nueve puertas de cierre con `PUERTAS` como registro canónico y `--check-doc` verificando el checklist contra él; `vault_foreign_check`, la regla 7 ejecutable — única tool sin destino por defecto, que rechaza toda raíz del repo y midió 317 notas ajenas para destapar siete sitios que componían `title:` fuera de las comillas |
| v40.1 | 2026-08-07 | AP-50 (decisión duplicada sin dueño declarado): las decisiones cerradas del estándar pasan a registros con contexto dueño — `vault_vocabulario.py` (12 vocabularios, 14 copias saldadas en 13 módulos), `vault_entorno.py` (13 variables, dos de ellas ya divergidas) y `vault/autoria/frontmatter.py`, el escritor único que cumple AP-46 en el punto de uso y sustituye los cuatro criterios de escapado que convivían en los 17 `*_save`; puertos de contexto verificados por AST en `vault_arch --check`; caracterización congelada de los 17 `*_save`, que destapó cuatro defectos presentados como fallo crítico interno |
| v40.0 | 2026-08-06 | Contextos acotados: los 112 módulos de `scripts/` se reparten en ocho contextos de dominio más un kernel compartido, con `scripts/vault_arch.py` como registro ejecutable de fronteras (`--check`, `--blueprint`, `--map`) y baseline que solo encoge; AP-49 (vínculo resuelto en tiempo de import) pasa de 82 vínculos congelados en 62 módulos a 0, con lo que `set_vault_root()` deja de ser una costura decorativa; `VaultContext` inmutable y puertos `Protocol` en `vault/kernel/`; la prohibición del Meta-toolkit deja de ser prosa y se mide por AST (`forbidden_writes`); puerta nueva de AP-05 sobre rutas declaradas en dos repositorios de dominio |
| v39.6 | 2026-08-06 | Las dos tools base64 (únicas sin script Python) ejercidas por primera vez: contrato incumplido, backup incompleto silencioso y restore fuera del vault con traversal sin validar; `vault_smoke` contrasta el envelope contra `declared_returns` como puerta dura; invariante nuevo del tool-spec contra módulos ejecutables sin clasificar (5 encontrados) y motivo obligatorio en toda entrada no publicada; `01-state-machines.md` derivado de `vault_norms.LIFECYCLE_REGISTRY` (dos de trece filas estaban desfasadas) |
| v39.5 | 2026-08-06 | AP-48 (implementación paralela por camino de acceso): el servidor MCP servía backend nativo en Node para 7 tools que también tenían script Python, con envelopes que no coincidían con el contrato y `vault_graph` devolviendo `ok` sin escribir el grafo; catálogo de normas generado con las cuatro familias (PAT y SP faltaban); prosa constante de `docs/sdd/` declarada como deuda que solo puede encoger |
| v39.4 | 2026-08-05 | Grupo 37 (Skills): la capa por la que un agente descubre el estándar entra en el catálogo y en el tool-spec (cierra AP-42 sobre sí misma), puerta de vigencia del SDD generado (`--check`, AP-47), `--force` deja de pisar `gaps.md`, `vault_sanacion` (plan de 12 fases medido, sin escrituras) |
| v39.3 | 2026-08-05 | El camino de ejecución comprobado por donde se ejecuta: runner MCP con tests (encoding, envelope de exit≠0, timeout, CWD del cliente), `set_vault_root` alcanza a los 89 módulos que congelaban `VAULT_ROOT`, 12 escrituras crudas migradas al write path, AP-46 (frontmatter a mano), AP-47 (índice desfasado) y el lost update del registro de tags |
| v39.2 | 2026-08-05 | Slug canónico único con transliteración (22 implementaciones divergentes), `vault_migrate_docs` (destino duplicado, cuerpo truncado, escaneo de secretos saltado), AP-17 con excepción por convención de nomenclatura |
| v39.1 | 2026-08-05 | Onboarding de proyectos sin vault: `vault_onboard` publicada y saneada (cierra AP-42 sobre sí misma), AP-45 (cobertura sin evidencia), registro único de secciones, `docs/MODO-AGENTICO-ONBOARDING.md` |
| v39.0 | 2026-07-25 | Marco de Datos y Gobernanza explícito (CIA, F1–F8, 9 dimensiones DQ, FAIR, V's del Big Data, ISO, matriz de trazabilidad), `vault_fundamentals --framework/--matrix`, guard anti-drift `vault_norms --check-framework`, política de no-derogación, changelog consolidado |

### Cómo inicializar el estándar en un vault nuevo (v28)

> **Corrección v28:** el flag `--upgrade` no existe. El flujo correcto es el siguiente.

```bash
# 1. Copiar scripts DENTRO del vault (colocation recomendada desde v28):
#    vault-{nombre}/scripts/  ← scripts del estándar, gitignoreados en el consumer repo
#    vault-{nombre}/          ← vault root

# 2. Registrar la versión:
python vault_standard_upgrade.py --init v28

# 3. Crear las carpetas estándar (el --init NO las crea):
mkdir -p 00_System 01_Projects 02_Observability 05_Patterns 06_Diagrams \
         07_Knowledge 08_Runbooks 09_Infrastructure 10_Migrated 11_Code \
         12_Bibliography 13_Flows 14_Requirements 15_Tests 16_AI_Governance 99_Index

# 4. Verificar que no haya migraciones pendientes:
python vault_standard_upgrade.py --to v28
# → "Vault is up to date at v28. No migrations needed."

# 5. Generar section indexes para evitar links rotos en vault_master_index:
for folder in 00_System 01_Projects 02_Observability 05_Patterns 06_Diagrams \
              07_Knowledge 08_Runbooks 09_Infrastructure 10_Migrated 11_Code \
              12_Bibliography 13_Flows 14_Requirements 15_Tests 16_AI_Governance 99_Index; do
  python vault_section_index.py --folder "$folder"
done

# 6. Baseline health check:
python vault_audit.py
# → Score 100/100 con vault vacío (solo indexes generados)
```

**Patrón `.gitignore` para repos consumidores:**
```gitignore
# Claude Code session data
.claude/

# Vault scripts (versionados en Vault-Obsidian-Architecture, no aquí)
vault-*/scripts/
```

### Cómo instalar el estándar en un vault existente

```bash
# Detectar la brecha de versión:
python vault_standard_upgrade.py --check
# → lista migraciones pendientes sin aplicar nada

# Si la versión actual es desconocida, estimar por carpetas presentes:
# - Sin 12_Bibliography/ → v20 o anterior
# - Sin 13_Flows/        → v22 o anterior
# - Sin 14_Requirements/ → v23 o anterior
# - Sin 00_System/standard-version.json → v19 o anterior

# Aplicar las migraciones pendientes:
python vault_standard_upgrade.py --to v28

# Verificar:
python vault_standard_upgrade.py --check
# → "Vault is up to date at v28. No migrations needed."
```

### Mapa canónico script → carpeta (v28)

Tabla authoritative de qué constante `_DIR` usa cada grupo de tools. Prevalece sobre cualquier descripción en la estructura del árbol.

| Carpeta real | Tools que escriben aquí | Subcarpetas |
|---|---|---|
| `00_System/` | `vault_audit`, `vault_change_log`, `vault_compact_contracts`, `vault_drift_detect`, `vault_fundamentals`, `vault_manifest`, `vault_propagate`, `vault_quality_check`, `vault_spec_memory`, `vault_standard_upgrade`, `vault_token_*` | `token-usage/` |
| `01_Projects/` | `vault_env_save`, `vault_project_overview`, `vault_project_status` | `{slug}/` |
| `02_Observability/` | `vault_log_error`, `vault_security_scan` | `errors/`, `antipatterns/`, `vulnerabilities/`, `waf/`, `metrics/`, `alerts/`, `slos/` |
| `05_Patterns/` | `vault_pattern_save`, `vault_pattern_list` | `design/`, `architecture/`, `code/`, `integration/` |
| `06_Diagrams/` | `vault_diagram_save`, `vault_relation_add` | `entity/`, `component/`, `sequence/`, `dependency/`, `flow/`, `state/`, `lifecycle/` |
| `07_Knowledge/` | `vault_knowledge_save`, `vault_knowledge_get` | `glossary/`, `apis/`, `concepts/`, `business-rules/`, `config/`, `dependencies/`, `frameworks/` |
| `08_Runbooks/` | `vault_runbook_save`, `vault_runbook_log` | `deploy/`, `debug/`, `setup/`, `rollback/`, `maintenance/`, `pipeline/`, `incident/` |
| `09_Infrastructure/` | `vault_infra_save`, `vault_infra_map` | `servers/`, `vms/`, `containers/`, `services/`, `databases/`, `network/`, `pipelines/`, `secrets/` |
| `10_Migrated/` | `vault_migrate_docs` | `_staging/`, `direct/`, `indirect/`, `excluded/` |
| `11_Code/` | `vault_code_module`, `vault_code_map`, `vault_code_query`, `vault_code_relation` | `{project-slug}/` |
| `12_Bibliography/` | `vault_bibliography_save` | `web/`, `papers/`, `docs/`, `apis/`, `books/` |
| `13_Flows/` | `vault_flow_save` | `workflow/`, `pipeline/`, `lifecycle/`, `dataflow/` |
| `14_Requirements/` | `vault_requirement_save` | `{project}/` |
| `15_Tests/` | `vault_test_save` | `unit/`, `integration/`, `e2e/`, `performance/`, `security/`, `acceptance/` |
| `16_AI_Governance/` | `vault_ai_decision` | `decisions/` |
| `17_Preferences/` | `vault_preferences` | `workflow/`, `style/`, `tooling/`, `constraints/`, `domain/` |
| `18_Bugs/` | `vault_bug_save` | `open/`, `root-causes/`, `fixed/` |
| `19_Audits/` | `vault_tags` (vocabulary), `vault_audit` (runs, findings) | `vocabulary/`, `runs/`, `findings/` |
| `20_Quarantine/` | `vault_quarantine` | `unclassified/`, `suspicious/`, `duplicates/` |
| `99_Index/` | `vault_master_index`, `vault_reindex`, `vault_graph`, `vault_impact` | — |
| `.history/` | `vault_write`, `vault_read` (lectura de historial) | ruta plana con `__` como separador |

> **Nota:** `03_Decisions/` y `04_Sessions/` aparecen en la estructura conceptual del vault (documentación de sesión y ADRs genéricos) pero ningún script actual tiene una constante `_DIR` que apunte a ellas directamente — se escriben via `vault_write` con `--folder 03_Decisions`. El resto de carpetas del árbol son generadas automáticamente por las tools especializadas.

### Archivo `00_System/standard-version.json`

Todo vault gestionado por este estándar debe tener este archivo en `00_System/`. Se crea con `vault_standard_upgrade --init v{version}` al instalar el estándar en un vault nuevo.

```json
{
  "applied_version": "v29",
  "applied_at": "2026-05-27T...",
  "applied_by": "claude",
  "migrations_applied": ["v21", "v22", "v23", "v24", "v25", "v26", "v27", "v28", "v29"]
}
```

---

## Directivas de Proyecto — Extensión del 00_System

Las directivas de proyecto son **reglas de arquitectura y seguridad específicas** declaradas en `00_System/rules.md` que el agente debe respetar en todas las sesiones. Van más allá de las reglas de comportamiento genéricas del vault (documentar, no duplicar, content gate) y capturan decisiones técnicas obligatorias propias del proyecto.

### Convención de nomenclatura

| Prefijo | Tipo | Ámbito |
|---|---|---|
| `DA-{N}` | **Architecture Directive** — decisión técnica de arquitectura obligatoria para todo el código del proyecto | Diseño, patrones, testing, validación, artefactos |
| `DS-{N}` | **Security Directive** — regla de seguridad no negociable | Secretos, credenciales, datos sensibles, compliance |

Los números son secuenciales dentro de cada prefijo. Una vez asignado un número, no se reutiliza aunque la directiva se deprece.

### Estructura de una directiva

```markdown
### DA-{N} — {Título descriptivo}

> ⚠️ **Una frase que resume la obligación principal.**

{Descripción del patrón o decisión técnica — qué es y por qué es obligatorio}

**Principios:**
1. {principio uno}
2. {principio dos}

**Reglas:**
1. {regla concreta y verificable}
2. {regla concreta y verificable}

**Anti-patrón:**
```
# ❌ MAL: ...
# ✅ BIEN: ...
```

**Solo activo cuando:** {condición si la directiva no aplica siempre — ej: "solo en development"}
```

### Directivas de referencia — Templates validados en producción

Las siguientes directivas son plantillas derivadas de proyectos reales. Copiar las que apliquen y ajustar los detalles específicos del proyecto.

---

#### DA-001 — Agentic Observability Event Bus (AOEB)

El patrón **AOEB** instrumenta toda la observabilidad del proyecto como un bus de eventos desacoplado.

**Principios:**
1. **Captura desacoplada**: toda señal de ejecución (logs, errores, eventos de dominio, métricas) se transforma en evento estructurado con contrato universal: `{ type, time, traceId, source, level, message, payload }`
2. **Correlación obligatoria**: todo evento lleva `traceId` y, cuando aplique, `workflowId` para reconstrucción de timelines
3. **Pub/sub sobre acoplamiento directo**: la aplicación nunca llama al agente directamente — los eventos se publican en el bus y el agente es un suscriptor más
4. **Redacción de datos sensibles**: antes de publicar un evento, los campos `password`, `token`, `secret`, `apiKey` deben ser enmascarados
5. **No destructividad**: el agente puede diagnosticar y recomendar, nunca modificar sin política de aprobación explícita
6. **Solo desarrollo**: AOEB solo se activa en `NODE_ENV=development` con `AOEB_ENABLED=true` — nunca en producción

Documentar el patrón completo en `05_Patterns/architecture/{proyecto}-aoeb.md`.

---

#### DA-002 — Testing Visual con Herramienta de Browser Automation

Toda validación del frontend debe realizarse mediante herramienta de automatización de navegador real (ej: Playwright MCP Chrome) que controle un navegador real Chromium.

**Principios:**
1. **Navegar** por las rutas de la aplicación
2. **Interactuar** con elementos de UI (botones, formularios, chat, mapas)
3. **Capturar screenshots** en cada paso del flujo
4. **Verificar comportamiento** contra el resultado esperado
5. **Inspeccionar la consola del navegador** en cada paso para detectar errores JS, warnings y peticiones fallidas

**Criterios de aceptación:**
- Cero errores en consola (`console.error`, excepciones no capturadas, Promise rejections)
- Cero peticiones HTTP con código 4xx o 5xx
- Si se detecta cualquier error → marcar el flujo como fallido y documentar antes de iterar

**Evidencias requeridas:** screenshots numerados por paso + logs de consola y network, guardados en `temp/screenshots/` y `temp/logs/`. Documentar resultados en `08_Runbooks/debug/{proyecto}-browser-tests.md`.

---

#### DA-003 — Verificación Real de Endpoints

> ⚠️ **No asumir que HTTP 200 significa éxito. Toda respuesta HTTP debe inspeccionarse: código de estado + body + headers.**

| Capa | Qué verificar |
|---|---|
| **1. Código HTTP** | Status code correcto según la operación (200, 201, 401, 404, 500…) |
| **2. Body no vacío** | Que la respuesta tenga contenido real, no `null` ni `{}` vacío |
| **3. Headers de contenido** | `Content-Type` correcto, `Content-Length > 0`, `Authorization` cuando corresponde |

**Reglas:**
1. Nunca confiar solo en el status code — verificar el contenido del body
2. Nunca asumir que un endpoint funciona porque una sesión anterior lo dio por bueno — verificar de nuevo con cada tarea
3. Documentar el resultado completo: status code + tamaño del body + fragmento del body + headers relevantes

**Anti-patrón:**
```bash
# ❌ MAL: asume que 200 = todo bien
curl -s -o /dev/null -w "%{http_code}" http://localhost:3001/api/health

# ✅ BIEN: verifica código + body + headers
RESULT=$(curl -s -w "\n%{http_code}\n%{content_type}\n%{size_download}" http://localhost:3001/api/health)
```

---

#### DA-004 — Gestión de Archivos Temporales

> ⚠️ **Todo archivo generado durante la ejecución de una tarea debe vivir en `temp/`, estar documentado con un `index.md` y nunca enlazar al vault.**

**Estructura obligatoria:**
```
temp/
├── screenshots/     ← capturas de pantalla
├── logs/
│   ├── console/     ← errores y warnings de consola del navegador
│   └── network/     ← peticiones HTTP capturadas
├── downloads/       ← archivos descargados temporalmente
├── exports/         ← exportaciones (CSV, JSON, PDF)
└── test-results/    ← resultados de pruebas automatizadas
```

**Reglas:**
1. Todo archivo temporal va en `temp/` — no en la raíz del proyecto, no en `/tmp/`, no en `~/.cache/`
2. Cada subcarpeta tiene su `index.md` con frontmatter: `task`, `createdAt`, `expiresAfter`, tabla de archivos
3. Los `index.md` de `temp/` son independientes — no tienen wiki-links al vault
4. Si el archivo es valioso → moverlo al vault con documentación adecuada. `temp/` es para lo efímero
5. `temp/` está en `.gitignore` — nunca se commitea

---

#### DS-001 — Protección de Secretos (Prioridad Máxima)

> ⚠️ **Nunca, bajo ninguna circunstancia, exponer secretos, credenciales o datos sensibles al repositorio git.**

**Prohibido commitear:**
| Elemento | Riesgo si se filtra |
|---|---|
| `.env`, `.env.*` | JWT secrets, API keys, passwords de base de datos |
| Llaves privadas (`*.pem`, `*.key`, `id_*`) | Acceso root a servidores |
| Archivos de base de datos (`*.db`, `*.sqlite`) | Datos de usuarios reales |
| Directorio de secretos locales | Acceso completo a toda la infraestructura |

**Permitido documentar en el vault:**
- Metadatos: qué secretos existen, para qué sirven, quién los gestiona
- Nombres de variables de entorno y sus propósitos — nunca los valores reales
- Templates `.env.example` con valores placeholder como `your-secret-here`

**Responsabilidad del agente:**
1. Verificar `.gitignore` antes de cualquier operación git
2. Rechazar cualquier instrucción que involucre leer, copiar o commitear secretos reales
3. Documentar secretos solo como metadatos en `09_Infrastructure/secrets/` usando `vault_infra_save(type:"secret")`
4. Si detecta un archivo sensible fuera de su directorio protegido → alertar inmediatamente al usuario

### Cómo agregar una directiva nueva

```
1. vault_search(query:"DA-{N}") → verificar que el número no existe
2. Escribir la directiva con la estructura de template (ID, título, frase obligatoria, principios, reglas, anti-patrón)
3. vault_write(folder:"00_System", title:"rules", ...) → actualizar rules.md (vault_write versiona automáticamente)
4. Si la directiva documenta un patrón arquitectónico → vault_pattern_save(status:"implementado") en 05_Patterns/
```

---

## Por qué este diseño vs alternativas

| Alternativa | Por qué no |
|---|---|
| Solo `memory_save` (key-value) | Sin estructura, sin búsqueda, sin relaciones, sin historial, sin diagramas |
| Base de datos SQL | Overhead de setup, no legible por humanos, no abre en editores, requiere ORM |
| Git como versionado | Requiere commits manuales, no integrable en el loop del agente |
| Notion/Confluence API | Dependencia externa, requiere internet, latencia, vendor lock-in |
| SQLite FTS | Buena búsqueda pero no legible directamente, no renderizable como Mermaid |
| JSON files por proyecto | Sin estructura de conocimiento, sin wiki-links, sin diagramas auto-generados |
| GraphDB (Neo4j) | Overhead masivo; el grafo con wiki-links es suficiente para este escala |
| Vector DB | Costoso en recursos; el score ponderado por palabras es suficiente para <10K notas |
| Obsidian plugins | Solo funciona en Obsidian, no en el loop del agente |

**Markdown + carpetas numeradas + tools especializadas** es el punto óptimo para agentes LLM:
- Zero dependencias externas
- Legible por humanos

## Changelog

> Formato: [Keep a Changelog](https://keepachangelog.com/es/1.0.0/).  
> Cuando el proyecto usa **git**, cada versión incluye el hash del commit que la introdujo (`git: abcd123`).  
> El hash referencia el commit **que introdujo la versión** — normalmente el del código, no el de este documento, que suele actualizarse en un commit posterior. Cuando difieren se anota `doc: abcd123` junto al hash de código.  
> Para navegar al estado exacto del manifiesto en una versión: `git show <hash> -- vault-obsidian-architecture.md`  
> Para el historial completo del documento: `git log --follow -- vault-obsidian-architecture.md`

> **Política de no-derogación:** las entradas de este changelog no se eliminan ni se reescriben.
> Solo se corrigen errores factuales (hashes, rutas, conteos) y se añaden las que falten.

---

### v41.29 — 2026-12-06 `git: edffc6601a0bd759ba3a919c4912a674e5de9aae`

La fase de redaccion del plan PLAN-CURE, completa. La escritura gana vocabulario: 14 formas documentales (ESPECIFICACIONES_FORMA en vault/kernel/redaccion.py) con presupuesto min/nominal/max de lineas y palabras calibrado con percentiles de 418 notas reales del corpus (p50 nominal, p75-p90 techo; evidencia y metodo en audits/redaccion/calibracion-2026-12-07), 12 operaciones de redaccion y la skill vault-redaccion v1.1; vault_write --shape devuelve shape_review con el estado del presupuesto y PAT-12 entra al catalogo como norma formal (recommended): el guard duro se retiro porque la CI mostro que un minimo calibrado rechazaba contenido legitimo - el presupuesto informa, decide quien escribe. La consulta gana cobertura: el onboarding --esqueleto escribe una nota stub declarada (document_shape, expand_by, herramienta duena) en cada seccion del vault que quedaria sin ninguna (AP-45): cubre las secciones activas del vault, no la lista fija del estandar (AP-57), y 00_System/99_Index van a pendientes_por_dueno. La gobernanza se compacta: AGENTS.md 463 a 108 lineas con el detalle en docs/AGENTES/, traza de errores JSONL append-only con rotacion (D3-A), vault_move sin timeout de presupuesto y vault_append --content @file:. Normas del periodo: AP-69 al catalogo con baseline de higiene de tests que solo encoge.


### v41.28 — 2026-12-04 `git: 5c740939`

Los PR #7-#13 del lote collaboration-agent: historial para los 18 escritores de dominio (RDD-7), slug acotado (BUG-040), regresion por bug nombrada (FLAG-011), matriz de trazabilidad requisito-test-ADR (RDD-10) con vault_metricas --trazabilidad, identidad de escritores (P1b), P9 y P10, B5=0; ESC-8 y ESC-9: precalentado del MCP con worker reservado (D1, ~300 ms por llamada) y coherencia de indices por stat (D2), inventario de caches con guard, hook pre-commit portable (interprete resuelto, no fijado); normas nuevas del periodo (transparencia ADR-0019 con silencio declarado RDD-23, topico del conocimiento ADR-0020, idioma de identificadores ADR-0021, un solo significado de capa ADR-0022, calentamiento ADR-0023), vault_silencio (puerta 31), vault_code_review y vault_infografia; PLAN-CURE: cifras manuales al canon (132 tools / 101 expuestas / 30 de mantenimiento) con el guard de conteos extendido a las frases sueltas del mapa por capas y del inventario (resto de P11), P-02 cerrado (la skill vault-sesion llama a vault_ronda), observaciones de suite en METRICAS y contraste de la regla 7 sellado con el vault dev-codex (0 wikilinks sin resolver sobre 2.432, recibo en docs/contrastes).


### v41.27 — 2026-11-16 `git: deda923a`

Cierre workspace-miniserver: aislamiento de procesos (A-06), indices con huellas de contenido, ledger de requisitos reproducible, contrato v42 opt-in, evidencia de release atada al SHA, descubrimiento MCP parcial, politica de mutacion con fallo cerrado, identidad de insights, onboarding por seccion; normas de las transcripciones Karpathy (AP-71, PAT-7, ingesta con fuente archivada y bitacora, BM25 opcional) y Torti Code (ADR con --adr, sustitucion opt-in, AP-72, revision por fecha).


### v41.26 — 2026-11-02 `git: dd86ee3`

**La rama `reestructura/teseo` sube**: 63 commits que midieron el repo contra sí mismo antes de tocarlo. **La auditoría es lo que decide**: `audits/reestructura/AUDITORIA.md` clasifica cada hallazgo como PURE_REFACTOR, COMPATIBLE_EVOLUTION o NOT_APPLICABLE, y lo que no se puede decidir leyendo se midió —las tres capas de fachada quedan CANDIDATE con su consumidor medido, no retiradas—. **A-1** se descartó: los dos `tools-catalog.json` son proyecciones de un único `TOOLS_CATALOG`. **A-2** fundió un cuerpo duplicado. **A-5** cruzó el catálogo por un puerto declarado. **B-1** movió seis catálogos a `vault/kernel/normativa/`, fuera de la wheel. **C-1** cuenta también el `get_vault_root()` que se dispara al importar. **C-2 (tanda 1)** pasa el comportamiento de los tests a ejecución en proceso —13 ejemplos AP-42 y el barrido de flags de 30 tools— conservando el contrato CLI en un subproceso por tool: `test_comandos_publicados` de 86,0 s a 34,5 s y `test_ap52` de 69,0 s a 52,1 s. **AP-69** entra al catálogo: higiene de los tests, con `tests/apoyo.py` como casa del apoyo compartido. **El instrumento**: `paridad.py` gana la vista `escritos`, que mide el digest de lo que cada tool deja escrito; el golden comparaba envelopes y no el contenido, así que una tool que escribiera el mismo path con otro cuerpo salía verde, y la prueba de sensibilidad lo demuestra. Lo que queda abierto se declara con su nombre: A-3 y A-4 esperan la raíz de composición de `VaultContext` (C-2 tanda 2) y C-4 sigue pendiente.


### v41.25 — 2026-10-28 `git: 666967c`

v41.25 cierra la consolidación del código del toolkit. Nació de medir el repo contra sí mismo: ningún guard miraba el cuerpo duplicado, y había 39 nombres de función definidos en más de un módulo —19 `slugify`, con 15 sombras puras que delegaban en el dueño sin decirlo— y un par de definiciones byte a byte idénticas en `vault/kernel/proyectos.py` donde la segunda tapaba a la primera sin que nada lo dijera.

**CN-05 — un cuerpo, un dueño** entra al catálogo con guard propio: `vault_clones` (puerta 27) mide por AST la sombra dentro de un módulo y el clon entre módulos, y las dos exenciones —contrato sustituido (`superseded_by:`) y respaldo declarado (el nombre se reimporta en un `try/except ImportError`)— se publican en el envelope. Los duplicados que no se pueden fusionar se declaran **con su motivo escrito** en `scripts/clones-baseline.json`, y un sitio congelado sin motivo hace fallar la puerta. La consolidación borró 15 sombras de `slugify`, 9 de `utcnow` y 5 de `parse_frontmatter`, el clon de `proyectos.py`, y unificó los índices del grupo de código en `vault_io.cargar_indice` y `guardar_indice`.

**El layout del repo lo nombra su dueño:** 159 literales de `scripts/`, `docs/`, `tests/`… migrados a `vault/kernel/rutas.py` con `ruta_repo()` y `cita_repo()`, incluida la prosa de los registros y las 83 citas de test del plano —que no eran prosa: el plano comprueba que el test que sostiene cada deuda exista—. La baseline de rutas bajó de 175 a 16; los 16 que quedan no son rutas del repo —claves de contrato, secciones de un vault, canales, unidades de métrica— y cada uno lleva su motivo escrito. La fase encontró dos cosas que el plan no preveía: la wheel **reubica el layout** (`vault_toolkit/_impl`, `vault_toolkit/normas`), así que `ruta_repo()` describe el checkout y `norms_catalog` vuelve a su derivación junto al directorio del programa; y el dueño de un protocolo **tiene que seguir siendo hoja** —`subproceso` importa a su hermano con import relativo, no al paquete—.

**Las regex salen de los bucles:** 53 llamadas compilaban su patrón dentro de un `for`/`while` —la caché de `re` evita recompilar, pero busca en cada iteración—, entre ellas el contador de tokens y el conteo de palabras de cada nota. El guard de regex gana una quinta regla, y el repo queda limpio sin baseline. La transformación dejó dos lecciones anotadas: `re.search(P, s, flags)` lleva los flags en el tercer argumento y `P.search(s, flags)` los toma como posición; y en `re.sub` el segundo argumento es el reemplazo, no los flags.

**La deuda viva se mide:** nueva métrica `deuda_viva_baselines` —92 sitios vivos en ocho baselines— con su desglose por baseline en el envelope. Una baseline que declara no ser deuda (el contrato de campos con los consumidores, 1.471 entradas) queda fuera: contarla inflaría la métrica con un contrato que no se negocia.

**El reparto de la suite, medido:** el LPT deja los cuatro trozos en 865 s cada uno (0,0 % de desviación sobre la media) con el perfil y los módulos de hoy; los cuatro módulos más pesados suman 566 s. El crash del worker `gw1` de `test_noop_audit` bajo `-n auto` queda documentado —pasa limpio en serie y con `-n 4`, y el banco copia el sandbox una vez por tool— con la hipótesis marcada como hipótesis, no como causa. De paso se retiraron dos cifras escritas a mano que ya mentían: «los 23 módulos» del carril rápido (hoy son 37) y «hoy son 53» infractoras del banco (su baseline está vacía).

Verificación de release: wheel 41.25 construida y probada con los gates de producto (clean_install y memory_e2e PASS; MCP por stdio con 97 tools), smoke 127/127, barrido del toolkit con 127 tools y 0 defectos, puertas 27/27 y suite 6465 en verde con `-n 4`.

**Contraste contra material ajeno (regla 7): no medido en este release.** El recibo vigente (`docs/contrastes/ultimo-contraste.json`, vault «Agente», 2026-10-23) es de v41.20: el plazo de 60 días lo da por vigente, pero es anterior a todo lo que cambia aquí —la unificación de `parse_frontmatter`, los índices del grupo de código en `vault_io`, la migración de 159 rutas y las 53 regex movidas—, justo la clase de código que ya ha fallado de forma distinta contra material de otra persona. `vault-sandbox/` lo genera este repo y no sustituye al contraste. Queda declarado para que sea revisable y se salda con `vault_foreign_check --root <vault ajeno> --registrar-contraste`.

**Actualización 2026-10-29: el contraste de la regla 7 sí se midió después.** `vault_foreign_check` sobre una copia de `vault-ans` (original intacto por hash antes y después): 633 notas medidas, 38 instantáneas y 20 documentos del estándar excluidos, 87 wikilinks en código excluidos, 81 de 2121 wikilinks sin resolver (los mismos que el 2026-10-16) y 1 nota con frontmatter ilegible (ADR-004, la de siempre; no se sanó). `vault_fuente_unica` da los dos conflictos conocidos (`host_ip`, `pve_version`). Sin anomalía nueva respecto al contraste anterior; recibo sellado en `docs/contrastes/ultimo-contraste.json`. No cambia el código del release.

### v41.24 — 2026-10-24 `git: 71a9f0e`

v41.24 la saco una auditoria externa del ciclo v41.22-v41.23: tres hallazgos de gobernanza, los tres confirmados y los tres reparados, mas un cuarto que la propia e2e de reparacion destapo. **La fecha de wall-clock salio del doc derivado.** docs/GOBIERNO.md llevaba incrustada la fecha de generacion y el guard compara bytes: el doc valido el dia N reportaba drift el dia N+1 sin que nadie tocara un registro. ahora el doc es una funcion de los registros y de nada mas — `documento()` puro, el mismo criterio que `vault_metricas.documento()` ya aplicaba — y el cuando lo dice el commit que lo regenero. **La verificacion ya no escribe.** El check de la puerta pedia el doc a la funcion que lo persiste, apuntada a un fichero dentro del repo para leerlo y borrarlo: un fallo a mitad dejaba residuo, un checkout de solo lectura la rompia y dos corridas concurrentes se disputaban el fichero. GENERAR != ESCRIBIR != VERIFICAR quedo separado en tres funciones, la escritura en atomico (AP-36) y la verificacion en memoria. **Autoria no es aprobacion.** `aprobado_por` salia del %an de git: un commit del titular — o de un agente operando bajo su identidad — aparecia como aprobado sin evidencia. Ahora la procedencia (commit_author) y la aprobacion son datos distintos: la aprobacion vive en el registro canonico docs/aprobaciones.json con binding version-commit-alcance y evidencia tipada, los estados los deriva la tool (acreditada/declarada/denegada/desconocida) y acreditar al ultimo requiere evidencia verificable hoy (firma git) del aprobante declarado; sin registro el estado es desconocida y la puerta rechaza la aprobacion amarrada a otro commit o el registro ilegible (AP-51). Ninguna version historica queda acreditada — no se atribuye nada retrospectivamente; el siguiente paso del titular es firmar los commits, que es la evidencia que el repo ya sabe verificar. **Y el cuarto: el quick start del README no parseaba.** El ejemplo de vault_write de 1c34754 partia el --content en lineas sin continuacion de shell; el extractor lo saltaba en silencio y la primera escritura quedaba sin ejercitar. Corregido a una linea y el extractor ejecuta VAR=valor python, con lo que el e2e ejercita la escritura de verdad.


### v41.23 — 2026-10-23 `git: 6ddf04e`

v41.23 la saco la reinstalacion limpia probada a ciegas contra la wheel, como manda la guia de instalacion: proyecto consumidor, vault init, primera escritura, MCP por stdio. El ciclo salio con un defecto real y tres falsos positivos del propio piloto que la e2e fue afinando.

**El defecto: `vault run` no pedia `--json` a las tools que hablan en prosa.** El servidor MCP lo pasa por el campo `json_flag` del catalogo, criterio cuyo dueno es `vault_mcp_catalog.acepta_modo_json`; `vault run` viaja en el mismo catálogo empaquetado y no consultaba el campo — la conversion a ToolProducto lo llevaba pero lo soltaba. Medido e2e: `vault run vault_move` respondia 'Movido: …' en texto plano al consumidor al que la guia manda leer JSON, siete tools afectadas. La reparacion pregunta al dueno por las dos vias, MCP y CLI; dos tests nuevos en el fichero que guarda el contrato del modo JSON.

Lo que la pasada verifico en verde: init/doctor/status/search y la matriz de codigos 3-4-5-10 con JSON en stderr; missing_agent antes de tocar el disco; change_log tras escribir; CN-02 frenando un cruce de secciones sin reclasificar; handshake MCP con serverInfo v41.22; 97 tools ofertadas sin una sola de gobernanza; PROJECT_NOT_FOUND en el candado de proyecto; y el desinstalado verificado fuera del repo. Los falsos positivos, documentados por si el proximo comete los mismos: los skeletons `00-*` los crea `vault init` (agent: vault_init), el contenido necesita tres lineas Y diez palabras reales (dos gates), y cruzar secciones sujeta a --type.


### v41.22 — 2026-10-23 `git: 8f24030`

v41.22 cierra el eje de propiedad. **ADRs con responsable** (AP-64 aplicado al propio repo, no solo a los vaults de los consumidores): un ADR sin responsable no es una decision, es una intencion. **El changelog publica quien aprobo cada version**, derivado de git —el mismo origen que sello el hash—, sin cambiar el formato de la tabla. **Los docs vivos declaran su dueno** (`<!-- propiedad: ... -->`) y un guard clasifica cada doc en derivado, registro o vivo; el guard encontro tres que estaban mal clasificados, entre ellos los dos modos agenticos. **docs/GOBIERNO.md**, derivado de los registros, responde ahora 'quien responde de que': el propietario sale del banner del manifiesto y los responsables de cada decision, de los ADR. Y **vault/kernel/rutas.py** es el dueno del layout del repo, con un guard cuya baseline (177 literales) solo encoge. El ciclo destapo cinco copias donde tocaba delegar: la lista de origenes de la deteccion de raiz (reescrita a mano en un test,ayedaba 6 de 9), un criterio con dueno re-enunciado, un perfil de MCP que el repo ya recortaba, el compromiso de una baseline y la ruta del disco dentro de un recibo versionado. Cada una se salta preguntando al dueno, no arreglando el sintoma.


### v41.21 — 2026-10-23 `git: 1066e93`

v41.21 cierra lo que v41.20 dejo abierto. **A** · el skip-path del onboarding baja de 4,44 s a 1,05 s (objetivo 2) y la primera pasada de 8,4 s a 4,2 s: el perfil del 2026-10-23 mostro que la segunda pasada pagaba 59 reconstrucciones de indice de seccion y 50 inventarios de nombres del vault entero para dejar todo como estaba. Ahora una corrida sin escrituras no reindexa y lo declara en `indexes_skipped`, y la pasada que si escribe no rehace el mismo indice dos veces: lo hace `vault_reindex` una sola vez. **B** · el primer contraste real contra un vault ajeno (281 ficheros) encontro un defecto del criterio, no del vault: 261 eran `node_modules` y el unico enlace roto del informe era el README de una dependencia. `vault_io` gana el dueno de que es material ajeno, el informe publica los 261 excluidos en vez de encoger en silencio, y la propiedad de la regla 7 pasa de descubierta a con_puerta con el recibo fechado como ejercidor. **C** · `vault_produccion` estrena el estado `medida`: una propiedad con instrumento, dueno y fecha pero sin puerta que falle. 15 afirmadas: 13 con puerta, 1 medida, 1 descubierta.


### v41.20 — 2026-10-23 `git: 077ec81`

v41.20 convierte tres problemas opinados en registros ejecutables. **P1** · `vault_produccion` gana `AFIRMADAS`: la segunda mitad de su registro son las propiedades que el estándar afirma sobre sí mismo —15, 12 con puerta comprobada y 3 descubiertas con su motivo escrito—, porque la pregunta que dejó de hacerse el 2026-10-23 era «qué más afirmamos sin comprobar?». Nació de AP-68: 24 sitios de git sin dueño daban un veredicto correcto que solo existía en la inspección de quien lo miró. **P2** · dos métricas de coste del agente, `contexto_agente_s` y `skip_path_escritura_s`, con dueño y fecha, medidas por runner real y no rellenables a mano: el runner verifica el envelope antes de registrar, porque medir una corrida fallida publica un número rápido y truthful, que es la forma más difícil de detectar de mentir. Medidas hoy: la cadena de consulta de contexto cuesta 0,45 s y el skip-path del onboarding 4,57 s. **P3** · el contraste contra un vault ajeno pasa a ser condición del bump con recibo fechado (`vault_foreign_check --registrar-contraste`), o el hueco queda declarado en el propio changelog con `--declarar-contraste-pendiente`. Este bump va por esa segunda vía: no hay un vault ajeno a mano y el sandbox no contrasta nada, así que queda escrito en vez de dado por bueno.


### v41.19 — 2026-10-23 `git: 4759c21`

AP-68: el git que ejecuta el toolkit pasa por un dueño. Nació de auditar si alguna tool lanzaba git sin supervisión o con comandos no autorizados: 24 sitios lo hacían por su cuenta y el veredicto de que todos eran lecturas correctas vivía solo en la inspección, sin guard — al día siguiente un `git clean -fdx` habría entrado sin que ninguna puerta se pusiera roja. Ahora existe `vault/kernel/procesos_git.py` (hoja del núcleo): `ejecutar_git` juzga el verbo contra una lista cerrada (lecturas puras, ambiguos por argumento, mutadores autorizados con motivo escrito) y rechaza todo argv que no sea lista, lo que hace imposible el shell. `asegurar_hash` cierra la inyección de opción sobre los hashes que nacen de ficheros —changelog, METRICAS, snapshot de drift—. Los 24 sitios se mudaron al dueño y la puerta nueva `vault_procesos_git --check` publica por AST cualquier llamada que levante git fuera de él; los tests quedan fuera del alcance y el motivo está escrito: necesitan git crudo para fabricar el repo con el que miden (AP-44). De paso, el `add` del bootstrap de `vault_init` ya no se lanzaba sin mirar su salida, y `git cat-file --batch` en `vault_baseline` entra por el dueño con su excepción de bytes declarada en vez de esquivarlo.


### v41.18 — 2026-10-22 `git: 220d036`

vault_onboard pasa a vault_io.escrituras_en_lote (AP-47 para el escritor masivo por excelencia: la 1.ª corrida baja de ~13 s a ~8 s en la medida local) y estrena test de la segunda corrida — todo skipped y los bytes idénticos, la idempotencia del merge deja de confiar en el informe (AP-42). scripts/README.md publica el contrato derivado. .archify/ queda versionado: los tres mapas standalone (contextos, cruces, onboarding) con candidatos y recibos, pinados a revisión y con la evidencia verificada por archify. Deuda declarada: el skip-path de la segunda corrida reindiza por diseño.


### v41.17 — 2026-10-22 `git: b961699`

La fábrica de release en un comando (vault_release), el bootstrap de la spec rehúsa sobrescribir y sube el campo con --sync-version, los arneses del repo dejan de escribir en la casa del usuario, AP-57 7->2 y AP-58 5->3


### v41.16 — 2026-10-21 `git: 10d7e4e`

**El contrato de obligatoriedad que la spec declara queda sostenido por conducta.**
La tanda 3 había informado 49 divergencias entre `required_args` de
`tool-spec.json` y el argparse del código. Medido con el dueño canónico
(`flags_cli.obligatorios`), la divergencia real eran **6** — y la sonda de
conducta sobre vault temporal demostró que el runtime las **exige** por vía
manual (`parser.error`, con su vocabulario de obligatoriedad condicional):
`context_pack.query`, `query_parse.query`, `drift_detect.path` (o repo
enlazado), `foreign_check.root`, `onboard.{path,project}`,
`section_index.folder`. La spec no mentía; el derivador solo miraba el
canal de argparse. De la medida salen dos cosas:

- **Canal 1 (`required=True` de argparse)**: la spec lo hereda —
  `test_el_argparse_obligatorio_esta_en_la_spec` falla si un obligatorio
  del código no está en la spec.
- **Canal 2 (validación manual, condicional)**: la spec es su única copia
  declarable; el overlay del catálogo no puede llevarlos (`required: true`
  en el schema haría rechazar al servidor Node las alternativas —
  `--heal`, `--self-test`— que el flag exige condicionalmente;
  `vault-mcp-server.mjs` impone el `required` del schema en L1240). Su
  verdad queda sostenida por **sonda de conducta** en
  `tests/test_spec_required_es_verdad.py`: quitarle los condicionales a
  cada tool y exigirle rechazo — con un fixture de vault temporal, sin
  special-casing, así que vale hoy para las 6 y mañana para las que
  escribamos mal.

**El caso concreto que estaba sin declarar**: `vault_section_index
--folder` no aparecía en el overlay del catálogo (era el único de las 6
sin su mención); se declara `required: false` con el condicional
documentado, porque el servidor impone el `required` del schema y una
declaración rígida rompería `--heal`.

**Corrección honesto de la auditoría de la tanda 3**: la cifra «~25
side_effects incompletos» venía del mismo fallo de medición (AP-57
cometido al medir una mitad que ya tenía dueño — AP-37/noop, que ya
estaba en verde auditando la cobertura de side effects). Se retira; el
dueño real de esa dirección es la petición `--audit` de AP-37 y para las
dos contravenciones demostradas en la tanda 3 (`test_save`,
`bibliography_save`) el fix ya va en v41.15.

En el camino: `vault_init --name` escribe en **VAULT_MASTER** (la casa),
no en `VAULT_ROOT` — ese era el origen del `mi-vault` residual que
apareció en `~/.vault-master/`. Documentado en el help del flag.


### v41.15 — 2026-10-21 `git: 76c9387`

**El vault sabe qué material se operó, y lo que entra entra por las tools.**

**El caso de evento.** En un vault real se ejecutaron cinco scripts de prueba
del motor TTS —`test-tts-simple.py`, `test-tts-streaming.ps1`,
`test-tts-emoji.ps1`, `test-tts-fix.ps1`, `test-tts-warnings.js`— para
comprobar la funcionalidad. Los **resultados** acabarían en el vault (tres
notas en `02_Observability`); los **scripts** quedaron fuera, sin que ninguna
nota los apuntara, y el proyecto estaba enlazado al vault con cero notas de
código. El vault podía estar «limpio» y no saber nada: las cuatro
comprobaciones que existían miraban solo lo que ya estaba enlazado.

**La norma (AP-67).** *El material que el agente opera tiene que estar en la
memoria.* Es el reverso de AP-05, no su gemelo: AP-05 es el dato repetido en
dos sitios, AP-67 es el dato que no está en ninguno. Su señal es
decidible —`vault_code_sync` gana dos hallazgos: `proyecto_sin_conocimiento`
(un proyecto enlazado sin una sola nota de su código) y `fuente_sin_nota` (los
ficheros del repositorio que ninguna nota apunta, con recuento y muestra)—, y
su prevención es el procedimiento que ya existía: **lo que entra al vault
entra por una tool**, que es la que deja el registro, y lo que sale, con ella.

**Lo que la norma no dice.** No dice que el repositorio entero tenga que
estar documentado —eso convertiría el vault en una copia del proyecto—. Dice
que el vault tiene que saber qué material existe y se operó. Lo que está
fuera y no se opera, no es deuda: es el proyecto.

**La casa de los vaults.** Un vault del usuario vive en una carpeta fija —
`~/.vault-master/<nombre>/` en Linux y macOS, `%USERPROFILE%\.vault-master\<nombre>\`
en Windows — y **cada uno con su repositorio git**: la memoria del agente se
versiona como lo que es. `vault_init --name <nombre>` la crea y la inicializa
de una vez; `vault_init --list` dice qué hay en la casa; `VAULT_MASTER` mueve
la casa. La ruta es multiplataforma porque la dice `Path.home()`, no una
constante por sistema.

**Y el vault personalizado de un proyecto** se declara de dos maneras que no se
excluyen: dentro del repositorio original, con un `.vault-path` en su raíz
(lo escribe la persona —una tool que escribiera fuera del vault rompería la
contención de AP-36— y las tools solo lo leen), o por ruta, con
`vault_project --link <proyecto> --vault <ruta>`, que lo deja en el registro
local de la máquina, fuera de git.

**Dos reglas de autodetección que hacen que todo esto sirva.** `client_cwd`: el
vault en el que está el cliente, subiendo desde su directorio. `puntero_repo`:
el vault que declara el `.vault-path` del repositorio en el que está. Las dos
están **antes** que las viejas, que estaban ancladas en el directorio del
programa —con la wheel instalada, site-packages—, así que sin `VAULT_ROOT` a
mano las tools no encontraban nada. `VAULT_ROOT` sigue mandando sobre todo.

**El contrato que no miente.** Tres cosas que la auditoría del repo
encontró midiendo, no leyendo:

- `vault --version` decia **41.12** con el estándar en 41.15: el metadata de
  una instalación editable se congela en el momento de instalar, y la CLI lo
  leía sin mirar el código que se estaba ejecutando. Ahora dice la mayor
  entre el metadata y el código —el código que corre es la verdad—, y hay un
  test que lo vigila.
- `vault_move` imprimía **prosa** («Movido: …», «Error: …») salvo que se pasara
  `--json`, mientras el resto de las tools imprimen el envelope siempre: un
  consumidor que parsea stdout se llevaba texto donde el contrato publica un
  envelope (AP-40). La bandera se conserva (no-derogación) y deja de decidir
  el formato.
- Dos tools **declaraban un side effect falso**: `vault_test_save` anunciaba
  `01_Projects/{project}/tests/` y escribe en `15_Tests/{test_type}/`;
  `vault_bibliography_save` anunciaba `07_Knowledge/bibliography/` y escribe en
  `12_Bibliography/`. Y `vault_code_sync` no decía que `--fix` escribe **dentro
  de los ficheros del proyecto** (fuera del vault): un side effect sin
  declarar no se puede revisar (AP-36).

**Dos defectos que el caso destapó de paso.** `vault_test_save` escribía
`test_type` y ningún `type:` —sus notas salían del contrato incumplido
(AP-27) y el audit las contaba como `missing_type`—: corregido, con test.
Y el audit contaba `99_Index/tag-index.md` —un artefacto derivado— como nota
huérfana: lo `derivada` no es nota, y ahora el conjunto lo decide el contrato
(`clase_de_nota`), como en v41.14.

**El acomodo, hecho con las tools.** En el vault real: el proyecto se registró
y se enlazó (`vault_project --add`/`--link`), siete notas se renombraron a
kebab-case con `vault_move` (que dejó su `move-log.json`), el material
operado se documentó con `vault_code_module` y `vault_test_save`, la
trazabilidad bidireccional se cerró con `vault_code_sync --fix` (que inyectó
el `@vault:` en los cinco scripts), y el vocabulario se anotó con
`vault_tags --backfill-ledger`. Resultado: `healthScore` 93 → **88 con 0
huérfanas y 0 notas sin contrato**, y `vault_norms --audit` de 17
violaciones a **1**.

### v41.14 — 2026-10-21 `git: 588f964`

**El audit deja de medir el ruido ajeno, y medir el toolkit pasa de actividad de
una persona a procedimiento escrito.**

**El defecto.** `vault_audit` pedía el contrato de una nota a *todo* `.md` que
encontraba en el disco. Medido en un vault ajeno real (15.614 ficheros): 78
«notas sin frontmatter» —75 de ellas READMEs de `node_modules`—, 25 corchetes
malformados de dependencias (AP-24), 78 huérfanas y 110 sombras canónicas. El
`healthScore` de ese vault era **13**, y los hallazgos reales —7 notas
desfasadas y un enlace roto— quedaban debajo del ruido. No era un problema de
la métrica: era que el audit medía un conjunto que no era el suyo.

**El arreglo, con su dueño.** La clase de una nota ya la decidía el contrato
(`vault_contrato_nota.clase_de_nota`): `contenido`, `derivada`, `sistema` o
`sin_seccion`. El audit la usaba solo para pedir la CIA. Ahora la usa para
decidir **el conjunto**: los chequeos de contenido —frontmatter, contrato,
huérfanas, obsoletas, AP-24, sombra canónica, duplicados— son de las **notas
del vault**, y el material ajeno a las secciones deja de contarlas. Lo que
queda —el barrido crudo— sigue resolviendo enlaces, porque ese es el criterio
de Obsidian: un enlace a `Plataforma/README.md` resuelve y no es un enlace
roto. El enlace roto se mide donde el enlace vive; la nota se mide donde la
nota vive.

**Lo que no se perdió.** El veredicto de lo ajeno no desaparece: cambia de
sitio y de dueño. **AP-15** (material ajeno en la raíz) lo detecta
`vault_norms --audit` —así lo declara la norma— y la carpeta que no es sección
se informa en `issues.carpetasFueraDeSeccion`: **una fila por carpeta, sin
penalización**, porque un vault puede llevar dentro el proyecto del que se
documentó y la estructura la weigh con su propio criterio.

**Medición, en el vault ajeno.** `healthScore` 13 → **91**; `healthIndex` 78 →
97; notas contadas 107 → 29 (las que hay); sin frontmatter 78 → 0; AP-24 25 →
0; huérfanas 78 → 0; sombras canónicas 110 → 0. Lo que queda son los hallazgos
reales: 7 notas desfasadas y 1 enlace roto.

**La deuda del barrido, saldada.** El DEFECTO que quedaba congelado desde
v41.12 —`vault_changelog_check`— no era un defecto de la tool: era **la línea de
release en curso** (el changelog publicaba `git: pending` de una versión que
todavía no era la vigente, y el check trata eso como error hasta que
`--fijar-hash` la cierra). Congelar el reloj no es congelar un defecto. Con la
entrada escrita, el veredicto pasó a OK y `scripts/toolkit-audit-baseline.json`
queda **vacía por primera vez**: 122 OK, 3 NO-VERIFICABLE, 0 DEFECTO sobre 125
tools. La deuda no se borra: pasa a `saldada` en la capa 7 del plano, con la
versión que la cerró y el motivo por el que reaparece (barrer el catálogo
dentro de la ventana de release).

**La cuarta skill.** `vault-toolkit-audit` (v1.0) convierte el barrido del
catálogo en un procedimiento escrito: qué mide cada control (C0–C5), cómo se
corre (completo, por grupo, por tools), qué es un veredicto (DEFECTO, MEJORA,
NO-VERIFICABLE), por qué la baseline solo encoge y cómo se publica el informe
derivado. El criterio no es nuevo: **hay skill donde hay un procedimiento que
un agente tiene que decidir**. Medir el catálogo exigía decidir qué congelar y
cuándo recongelar, y eso se hacía de una manera cada vez.

**Corrección de una ruta que no existía.** El manifiesto decía que una skill
vive en `.claude/skills/<nombre>/SKILL.md`. Esa carpeta se renombró a `agent/`
hace tiempo (commit `67319bd`) y el texto se quedó: dos sitios del documento
normativo apuntaban a una ruta que no está. Corregido en v41.14.

### v41.13 — 2026-10-20 `git: b22926b`

**El barrido se ejecuta de verdad, es la puerta 25 y la clase de idempotencia está cerrada.**

Las olas O1–O7 de la auditoría funcional dejan el catálogo en **121 OK · 1 DEFECTO
congelado · 0 MEJORA · 3 NO-VERIFICABLE**. El defecto que queda —`vault_changelog_check`
con su línea de release— está declarado en la baseline con su motivo: solo corre
cuando hay una versión `git: pending`.

**Lo que estaba mal en el instrumento.** El barrido daba por buena la idempotencia de
un camino que nunca se ejecutaba: sin el proyecto de los ejemplos (`mi-api`) ni sus
ficheros (`@file:`), quince `*_save` morían en `PROJECT_NOT_FOUND` y el C3 medía el
silencio. Ahora pasa `origen` y `preparar` a `run_one` —la misma preparación que el
banco AP-37 y los tests de escritores— y encontró **17 defectos de golpe**. En el
mismo gesto, C1 dejó de casar flags por substring (`-h` vive dentro de `must-have` y
`--host`) y `contract_gap` dejó de exigir el contrato de éxito a un envelope de error.

**La clase de idempotencia, cerrada donde corresponde.** Regenerar lo mismo movía el
fichero porque el texto compuesto (`—`) no era el del disco (`--`, plegado al sanear)
y porque cada llamada acuñaba `id`/`updatedAt`. El canal no escribe cuando el texto
saneado coincide ni cuando solo cambian esos sellos (regla del dueño,
`frontmatter_escritura.texto_estable`); al no escribir, no dispara la cascada. Los
índices conservan su línea de marca (`seccion.con_marca_de`), los registros por
correlativo tienen identidad por ruta, y `vault_merge dedup` deja de fusionar los 23
`index.md` de sección —respalda antes de borrar y toma lock del canónico—.

**La puerta.** `toolkit_audit` entra en `vault_gate` (25 puertas): `--check` sin
alcance audita el catálogo entero y mide deuda nueva contra
`scripts/toolkit-audit-baseline.json` (solo encoge; crecer exige `--freeze
--admitir-nuevos`). El checklist de `AGENTS.md` y `docs/PUERTAS.md` se derivan del
registro.

**Presupuesto.** `vault_init` comparte el escape de `vault_reindex`:
`max(VAULT_TOOL_TIMEOUT, 3600)` — medido en un vault ajeno real de 15.785 ficheros,
donde el límite genérico de 60 s lo mataba a mitad de escritura (dejaba índices y
sello, y el envelope en `TOOL_TIMEOUT`). Y `vault_entorno --limites` publica las 22
variables declaradas con su help — `--filtro` acota por nombre o propósito, `--json`
para consumir — para que el presupuesto no se descubra leyendo once ficheros.

| Límite | Valor | Dueño | Veredicto |
|---|---|---|---|
| `VAULT_TOOL_TIMEOUT` | 60 s | `vault_errors` (watchdog de toda tool) | **Mordió**: con 15.785 ficheros, el init y el reindex morían a mitad de escritura. Hoy las tools que recorren el vault entero (init, reindex, audit, quality_check, graph, master_index, merge dedup, frontmatter_heal) llevan fondo de 3600 s vía `presupuesto_de_vault()`; el default sigue detecting una tool colgada y un `VAULT_TOOL_TIMEOUT` mayor manda. |
| `VAULT_SMOKE_TIMEOUT` | 90 s | `vault_smoke` | Aceptado: el smoke arranca un intérprete nuevo por tool, y 90 s es holgado para una tool que sí responde. |
| Lock de nota | 10 s | `vault_write`, `vault_release_save`, `vault_code_sync` | Aceptado: es contención por fichero, no escala con el tamaño del vault. |
| Lock de índice compartido | 30 s | `vault_io`, `vault_code_tag`, `vault_quality_check` | Aceptado por la misma razón. |
| `VAULT_DQ_CACHE_MINUTES` | 30 min | `vault_audit` | Aceptado: el índice de calidad se recalcula cada cuarto de hora. |
| Extracto de índice | 200 caracteres | `vault.indices.reconstruccion` | Aceptado y es contrato: quien lee el índice lo lee con ese recorte. |

**Ruptura:** ninguna de contrato público. `vault_runbook_log.unchanged` sale de
`declared_returns` con `superseded_fields` anotado —una bitácora cuenta ejecuciones y
no puede prometer idempotencia—; el resto de campos estables no se mueve.

### v41.12 — 2026-10-20 `git: 3061ed0`

**El toolkit se audita tool por tool, y cerrar un cambio ya no exige correr la suite entera.**

Tanda O0 de la auditoría funcional: `vault_toolkit_audit` entra al catálogo (Normas,
naturaleza `meta_estandar`) con los seis controles C0–C5 por tool. El arnés
`vault_test_scope` (internal, con razón en el spec) mide qué tests toca un cambio —
clausura inversa del grafo `ast` de imports y literales, profundidad acotada — y el
checklist manda la suite en paralelo (`-n auto`, ~17 min); la serie queda para
re-verificar un rojo que solo aparezca así.

De paso, lo que la tanda destapó y arregló: los errores de las tools nuevas salen por
`ERROR_CATALOG` (`emit_error`, AP-52) y `AUDIT_STILL_RED` entra al catálogo; la baseline
del auditor se escribe por `vault_baseline.escribir` con objetivo, plazo y dueño (los
dos guards de higiene que la señalaron en cuanto nació); `_counts` del `tool-spec.json`
se deriva en el bootstrap en vez de mentir tres versiones; el dueño de `test_scope`
adquiere hogar en `vault/meta_toolkit/` con su alias `runpy` (puente, deuda #12); y la
fixture del contrato de campos deja de mutar el spec canónico bajo xdist, que corrompió
la fila `vault_audit` y la congeló así en la baseline de campos.

### v41.11 — 2026-10-18 `git: 3e0fd3b`

**El porqué de cada puerta se publica derivado, no se escribe dos veces.**

Hasta v41.10 el checklist de `AGENTS.md` decía qué mide cada puerta y cómo se arregla,
pero el porqué solo vivía en el docstring de cada tool: quien leía el checklist no lo
veía y quien quisiera publicarlo tenía que copiarlo, que es AP-05. `vault_gate.razones()`
genera `docs/PUERTAS.md` desde `PUERTAS` y el docstring de cada tool —el del dueño si el
script es un alias (ADR-0002)— y enlaza las normas citadas a `normas/<código>/porque.md`.
`--fix-doc` lo regenera junto al checklist y `--check-doc` falla con `reasons_drift` si se
edita a mano. El docstring de `vault_mcp_catalog` decía «69 tools» (AP-47) y ahora remite a
`len(TOOLS_CATALOG)`. `docs/README.md` enlaza puertas y normas.

### v41.10 — 2026-10-17 `git: b37e1b1`

**Un handler se juzga por si el fallo llega al llamante, no por si deja rastro.**

**AP-51.** Hasta v41.9 cualquier llamada suelta en un `except Exception` sacaba al handler
del detector, así que `log(); return []` —que escribe en stderr y le da al llamante el
mismo vacío— salía en verde. El criterio pasa a ser si el fallo llega a quien llama: una
llamada solo expone si muta un contenedor (`append`, `extend`, `update`…) o si llama a una
función del mismo módulo que lo hace (`vault_blame_audit.expositores`). Medido: los únicos
sitios que el criterio viejo absolvía eran los once de `vault_onboard`, que exponen por
`_registrar_degradacion` → `degraded`. La baseline no cambia.

**AP-52.** `var.update(otro)` se lee cuando `otro` se asigna una sola vez a un dict literal
en la misma función (`_literales_unicos`); reasignado según el camino o venido de una
llamada no se adivina. 0 sitios en el repo.

**Registro.** Lo que cada detector no sigue pasa del docstring a `cobertura_parcial` en el
catálogo de AP-51 y AP-52, con un test por norma.

### v41.9 — 2026-10-17 `git: 733993d`

**El contrato de una tool sale de su código: un solo lector de argparse, el catálogo no afirma params que la CLI no tiene y la puerta de AP-37 mide lo emitido.**

**Un solo lector de flags.** `vault/meta_toolkit/flags_cli.py` lee los `add_argument`
por AST; `vault_spec_validate`, `vault_manifest`, `vault_spec_memory` y `vault_doc_sync`
leían cada uno con su regex —el productor de `tool-spec.json` y su validador con criterios
distintos, AP-44 por AP-57— y delegan en él. Un flag `BooleanOptionalAction` se publica por
MCP como booleano con `x-negable` y el servidor emite `--no-<flag>` con `false`: antes
salía como texto y `--reversible false` no llegaba a la CLI.

**El catálogo no afirma params que la CLI no tiene (AP-40).** `params_huerfanos()` hace
fallar `vault_mcp_catalog --check` con un param declarado que no es flag de argparse; antes
`reconciled_params` lo descartaba en silencio. Se retiran 81 de 41 tools, ninguno publicado:
el `tools-catalog.json` no cambia.

**`vault_tags` dice lo que escribe.** Su ejemplo ejercita `--ledger` y el contrato deja de
prometer campos que ningún modo emite. **Cambio de contrato:** `total` → `total_tags`/`written`,
`renamed` → `updated_notes`/`updated_count`, `tags` → `current_tags`, anotados en
`superseded_fields` desde v41.9.

**AP-37 mide lo emitido en la puerta.** `vault_noop_audit --check --ejecutado` combina el
estático y el banco, y la puerta `noop` lo corre (83–104 s, bajo `LIMITE_POR_PUERTA`). La
deuda `ap37_mide_lo_declarado` queda saldada.

**Suite.** Los tests sobre el catálogo real de normas se miden contra el reloj real: con
la fecha fija, la primera revisión posterior a ella salía «en el futuro».

### v41.8 — 2026-10-17 `git: d8238a0`

**Lo que el producto promete lo ejerce alguien: el banco de AP-37 ejecuta cada ejemplo, el puente de ADR-0002 queda cerrado y los sanadores escriben en lote.**

**Banco de AP-37 sobre lo emitido.** `vault_noop_audit --ejecutado` ejecuta cada línea
`python …` del `example` de las tools con side effects, cada una en su copia desechable
del sandbox con el proyecto del ejemplo dado de alta y los ficheros que presupone
(`FICHEROS_DEL_EJEMPLO`), y compara el árbol con el envelope: una tool que escribe sin
indicador de trabajo es un ofensor. Destapó seis: `vault_delta --snapshot`,
`vault_graph_fix --apply`, `vault_delete`, `vault_folder_registry --scan`/`--add`,
`vault_model_profile --set` y `vault_drift_detect --mode snapshot`, que ya lo dicen. Las
tools cuyo ejemplo no escribe llevan el motivo medido en `SIN_ESCRITURA_DECLARADA`; una sin
motivo, o declarada que sí escribe, deja el banco en rojo. Las de la gobernanza del
estándar no se ejecutan: escriben en el repo, no en el vault. La deuda
`ap37_mide_lo_declarado` sigue pendiente con la cifra del banco, porque la puerta corre el
modo estático.

**`vault_security_scan`.** `filesScanned` cuenta los ficheros escaneados y no los que
tuvieron hallazgos (nuevo `filesWithFindings`); sin un solo fichero de código da
`riskLevel: "SIN_DATOS"` en vez de «BAJO» y dice que las notas `.md` no se escanean.
**Cambio de contrato:** una categoría desconocida devuelve `INVALID_CATEGORY` con las
admitidas, en vez de descartarse y escanear con cero reglas; `"secrets,injection"` separado
por comas se acepta, como documentaba la ayuda. Un `--path` relativo que no existe en el
vault se resuelve desde el directorio actual. Las cifras de reglas y categorías salen del
registro (decía 45 y 13 con 58 y 14, AP-47) y `--depth` declara que no se aplica
(`depthApplied: false`): aplicarlo ahora haría que el mismo comando mirara menos.

**Puente de ADR-0002.** `vault_raiz`, `vault_fs`, `vault_baseline`, `vault_registry` y
`vault_norms_catalog` migran a `vault/kernel/`; `vault_grafo_import` queda como ancla
declarada. `vault_arch --check` falla si un módulo de `scripts/` en la wheel no es alias
ni tiene hogar (deuda `puente_scripts_impl_sin_contrato` saldada).

**Sanadores en lote.** `vault_fix_brackets`, `vault_frontmatter_heal`, `vault_project` y
`vault_graph_fix.apply_fix` escriben dentro de `vault_io.escrituras_en_lote()`, con árbol
idéntico al de sin lote sobre copias de dos vaults ajenos; `vault_supersede` queda fuera
con el motivo medido (deuda `sanadores_sin_lote` saldada). `heal_ap46` escribe por el
write path, con lock y dentro del lote (deuda `heal_ap46_escribe_sin_atomic_write`
saldada). Un fallo al escribir no deja a `vault_fix_brackets` en un bucle sin fin ni lo
deja salir `ok` (AP-51).

**Contratos y ejemplos.** `returns_match` de `vault_spec_validate` queda `superseded_by:
vault_smoke`, que contrasta lo emitido, y su paso de CI deja de ser informativo (deuda
`spec_validate_returns_ciego` saldada). La ficha de `vault_drift_detect` describe a esta
tool, el ejemplo de `vault_runbook_log` cita `08_Runbooks`, dos ejemplos dejan de usar
valores que su tool rechaza, `vault_restore` deja de documentar una vista previa que no
existe y `vault_qa_save` publica los flags que su CLI acepta. `vault_supersede` no toma la
propia sombra como destino ambiguo.

**Suite.** `vault_init` y el alta del proyecto corren una vez por módulo donde el test no
escribe, y la sesión MCP de prueba deja de inventariar el disco del usuario.

### v41.7 — 2026-10-16 `git: cbca607`

**Un lock se da por huérfano por su dueño, un registro ilegible se aparta en vez de pisarse y las puertas dejan de crecer con lo que no miden.**

**Ruptura: la raíz sin `VAULT_ROOT`.** Una tool instalada cuya autodetección cae en el
propio paquete (`site-packages/vault_toolkit`) se niega con `VAULT_NOT_FOUND` (código de
salida 7) en vez de leer el paquete como si fuera el vault. Hasta v41.6
`vault run vault_query_parse` y `vault run vault_audit` en esa situación devolvían
`ok: true` sobre el código instalado. `docs/INSTALACION-LIMPIA.md` dice qué cambia y qué
sigue pasando: `--help`, `--root`, `VAULT_PERMISSIVE_ROOT=1` y el checkout sin vault. La
pista del rechazo mira el directorio del cliente, no el del proceso, y `vault doctor .`
acepta el directorio actual.

**Lock.** Un lock se da por huérfano por su dueño y no por el reloj de pared: `owner.json`
guarda la máquina —host y plataforma— y el inicio del proceso, y en la misma máquina el
lock solo se rompe si el dueño murió o su pid es ya de otro. En Windows el pid se consulta
con `OpenProcess`, nunca con `os.kill`. Un dueño de otra máquina o un `owner.json`
anterior siguen caducando por edad, y queda declarado. La deuda
`lock_caduca_por_reloj_de_pared` queda saldada. Quien perdió el lock no reemplaza la nota
(fencing), no la mueve y no vacía la cola de propagación, y la toma se guarda por la ruta
real, no por cómo llegó escrita. `os.replace` reintenta la compartición transitoria de
Windows durante un plazo y vuelve a comprobar el lock en cada intento.

**Registros ilegibles (AP-51).** La bitácora F8, la traza, los tokens, el log de
`vault_graph_fix`, la cola de propagación y las preferencias ilegibles se apartan en vez
de pisarse con una entrada nueva, y el paquete de contexto avisa de la preferencia que no
pudo leer. El ledger de voz ilegible no se anuncia como «nada cambió», y una nota
ilegible sale en `notes_unreadable` de `vault_quality_check` en vez de puntuarse como
vacía. Un error sin vault no crea el vault al trazarse (AP-36).

**AP-66 — el coste crece con lo que no es trabajo.** Norma nueva, con detector en
`vault_arch --check` (`growing_costs`): un proceso por línea de otro proceso, o un
`ast.walk` dentro de su propio recorrido. Cinco sitios dejan de crecer con lo que no
miden: `vault_baseline` lee las pendientes de todas las baselines con dos procesos de git,
`vault_grafo_import` recorre cada árbol una vez y su puente solo parsea los candidatos a
alias, `vault_arch` hace el punto fijo de las escrituras de sistema en un recorrido,
`vault_kernel` no reparsea la historia en cada ejecución y `vault_blueprint` parsea cada
fichero de tests una vez. La métrica `puertas_duracion_s` publica cuánto tarda cada
commit en pasar las puertas.

**Detectores.** AP-51 ve la tupla de vacíos, el `emit_error` cuyo envelope se tira y ya no
confunde `return 1` con `return True`; el `log()` genérico sigue sin contar, medido: los 16
sitios que entrarían exponen el fallo. AP-52 ve el `ok: True` mutado a error, también por
`update()`, y dos fallos que lo hacían (`vault_diagram_export`, `vault_init`) salen ya del
catálogo; `DIAGRAM_NOT_FOUND` entra en `ERROR_CATALOG` y en las pistas fuera del perfil
agente. AP-48 la pronuncia la puerta que la ejecuta (deuda `ap48_sin_voz` saldada). AP-55
deja de saldarse con el catálogo que declara la norma, AP-14 usa un solo criterio de
enlace —el de Obsidian— en el escaneo y en los backlinks, y las instantáneas usan el
criterio de `vault_io` (AP-57).

**Arreglos.** `vault_tags rebuild` y `rename` dicen lo que escriben y el índice no se
indexa a sí mismo (AP-37); renombrar con `tags:` en lista de bloque no deja un renombrado a
medias (AP-46). Queda declarada la deuda `ap37_mide_lo_declarado`: `vault_noop_audit`
comprueba lo que el contrato declara, no lo que la tool emite. `saldada_en` exige forma de
versión. Dos cifras escritas a mano pasan a `vault_doc_counts` (AP-47). F5 deja de afirmar
por CN-03 lo que CN-03 no dice.

**CI.** Ningún paso convierte su fallo en verde con `|| echo`, y la matriz ejerce lo que
prometen los classifiers: Python 3.10 y 3.12, y macOS.

### v41.6 — 2026-10-15 `git: 9de222f`

**Cada norma dice cuándo se revisó, la escritura deja constancia y el piso de Python lo ejecuta una máquina.**

**Revisión de normas (R4, R5).** Cada `norma.py` declara `revisado_en`; `responsable` y
`cadencia_dias` se derivan de `RESPONSABLE_POR_DEFECTO` y `CADENCIA_POR_ENFORCEMENT` en
vez de copiarse en cada paquete. La carga inicial es la fecha del último commit que
tocó cada `norma.py`: no afirma una revisión de contenido que no se hizo. `vault_norms
--check-framework` publica las vencidas y la métrica `normas_vencidas` las cuenta.
`vault_norms_coherence --disparos` lista qué normas toca revisar y por qué —cadencia
vencida o código de sostén cambiado en git después de `revisado_en`—; una tool cuya
fecha no se puede medir sale en `codigo_sin_medir` (AP-60). Disparar no es fallar.

**No repudio (F8).** `vault_write` anota cada alta y cada cambio en `.change-log.jsonl` y
`vault_append` cada añadido; los dos lo publican en el campo nuevo `change_log` de su
envelope, o en `change_log_error` si la bitácora falla, sin tumbar la escritura. La
matriz y el manifiesto pasan a «1 por nota», que es lo que el registro ya medía, y la
deuda `f8_criterio_sin_decidir` queda saldada.

**Piso de Python.** `vault init` moría en Python 3.9 con `write_text() got an unexpected
keyword argument 'newline'`, medido en un contenedor `python:3.9-slim` con la wheel
41.5: el argumento llegó en 3.10. Los 19 sitios pasan a `write_bytes(texto.encode
("utf-8"))` y `test_piso_python` vigila los argumentos nombrados posteriores al piso.
`vault_produccion` publica el hueco: la matriz de la CI declara 3.9, pero lo encontró
una prueba a mano.

**Instalación a ciegas (R7).** `docs/INSTALACION-LIMPIA.md` pide `VAULT_AGENT` antes de
la primera escritura (AP-16), explica las tools de gobernanza que el servidor MCP
retira, dice por qué canal sale cada error con la tabla de códigos derivada de
`product_cli`, y avisa de que `vault init` no crea el directorio padre. El
`vault_says` de AP-16 dice lo que `vault_write` hace de verdad: bloquea.

**Arreglos.** `--disparos` lee git por `vault_subproceso.ejecutar`, el dueño de la
codificación, en vez de la locale del sistema.

**Suite en Linux con Python 3.9.** La suite completa corrió en `python:3.9-slim` con un
usuario sin privilegios. Cuatro tests fallaban por su propio supuesto —`Lib/site-packages`,
la mayúscula del nombre de fichero, el `os.mkdir` que antes de 3.11 no alcanza a
`Path.mkdir`— y se corrigieron. Lo demás que falló allí es una deuda declarada, no
arreglada: `lock_caduca_por_reloj_de_pared`. La edad del lock sale del reloj de pared, el
del contenedor saltó 3458 s y `vault_append` escribió con ok:true sobre una nota
bloqueada. Arreglarlo es una decisión de diseño, y un test fija el límite.

### v41.5 — 2026-10-15 `git: a4111e2`

**Las normas tienen métricas, se vigilan entre sí y los sanadores escriben en lote.**

**Métricas.** `vault_metricas` publica las métricas de desarrollo y de producto con su
fuente, su objetivo y su plazo, y distingue las calculadas de las observadas: la suite
y el smoke se registran por ronda con el commit medido (`--registrar-suite`,
`--registrar-smoke`). `docs/METRICAS.md` es derivado y la puerta `metricas` falla si
diverge. Las que no admiten objetivo lo dicen con su motivo en vez de inventarlo.

**Normas que se vigilan entre sí (AP-55).** `vault_norms_coherence` suma tres
comprobaciones: C8, un sanador que al reparar su norma sube el recuento de otra es una
colisión medida, no una sospecha; C9, lo que una norma declara de sí misma —enforcement,
cobertura, tools— no se contradice; C10, la máquina de estados de `status` no tiene
estados trampa y nadie la publica recortada.

**Escrituras en lote (AP-47).** `vault_io.escrituras_en_lote()` regenera cada sección,
la búsqueda, el grafo y la traza una vez al cerrar el lote, no una vez por nota.
`vault_frontmatter_completar` pasa de 2990 s a 32 s y `vault_graph_fix --apply
--auto-fix-safe` de 107 s a 15 s sobre una copia de un vault ajeno, con el mismo árbol
resultante. `vault_graph_fix` clasificado salta una nota cuyo frontmatter ya no parseaba
y la publica en `skipped_unreadable` (AP-46), en vez de abortar el arreglo de las demás.
Los sanadores que siguen escribiendo nota a nota quedan en `sanadores_sin_lote`.

**Arreglos.** `--freeze-fields` ya no borra el compromiso declarado de la baseline
(AP-53); el `index.md` que crea una escritura entra en la búsqueda (AP-47); el respaldo
de `vault_fix_brackets` no estrena carpeta en la raíz (CN-02); `vault_metricas` deja de
interpolar `clave: {valor}` en su fuente (AP-56); el test del guard de AP-48 deja
`sys.path` como lo encontró; las métricas de versión miden las dos últimas versiones
cerradas, porque una entrada `pending` ponía la puerta `metricas` en rojo en el propio
commit del bump.

5604 tests, 24 puertas.

---

### v41.4 — 2026-10-14 `git: 7b21643`

**El vault se usa como producto instalado sin errores de operación, y tres deudas del
registro quedan saldadas.**

**Deudas.** Cada paquete de norma lleva `guard.py` y `heal.py` derivados, que apuntan a
la función dueña sin copiar el criterio (#10). La fase 8 de `vault_sanacion` lista
primero las notas del núcleo del vault (#11). El contrato admite `version_pinned`,
`vault_write --version-pinned` lo escribe y `vault_drift_detect` lo cruza con el
manifiesto para AP-08 (#2). PAT-2: el stub nace con `expand_by` y el audit vigila el
plazo; la capa 4 queda en cero. El puente `scripts/` sigue cayendo por lotes (D a H) y
la deuda #12 sigue pendiente con su cifra. F8 queda declarada como deuda: el registro y
el manifiesto miden el no repudio con criterios distintos y la decisión es del dueño.

**Consumidor.** Una sesión de agente sobre la wheel instalada —escritura, lectura,
borrado, movimiento, consulta y MCP por stdio— destapó defectos que la suite no veía:
títulos que no pueden nombrar una nota, slugs compartidos que se pisaban, enlaces que
`vault_move` no reescribía, `vault_delete` sin restauración, `vault_search` que no
encontraba lo escrito, rutas fuera del vault en `vault_list`, el pre-flight rechazando
ortografía, y `vault_audit` y la calidad resolviendo enlaces por parecido en vez de con
el criterio de Obsidian. El servidor MCP marca `isError` cuando la tool devuelve
`ok: false`, deja de anunciar `vault_token_service` —un servicio que no termina y por MCP
solo daba `TOOL_TIMEOUT`— y `vault run` dice que las tools nativas de Node las sirve el
MCP en vez de darlas por ausentes.

5530 tests, 23 puertas.

---

### v41.3 — 2026-10-09 `git: f526e3c`

**El agente tiene protocolo de sesión, cada norma vive en su paquete y el puente de
ADR-0002 empieza a caer por lotes.**

**Protocolo y perfil.** El protocolo de sesión del agente es un registro, el perfil
`agente` sale de él y `VAULT_MCP_PERFIL` limita `tools/list` y `tools/call` al perfil
pedido. Cada pista de recuperación dice cómo seguirla; las que no llegan al perfil
declaran por qué. El banco de agente mide la promesa del servicio como la ejerce un
agente, con la tarea `cerrar` y drift condicional con snapshot al empezar.

**Tools nuevas.** `vault_supersede` anota `superseded_by` en una nota existente sin tocar
su cuerpo; `vault_arquitectura_en` devuelve la arquitectura de un proyecto en una fecha o
versión. El contrato v41 admite `vigente_desde`, `responsable` y `revisado_en`,
opcionales, y la documentación declara sus ejes de trazabilidad y versionado.

**Normas.** AP-64 (decisión cerrada sin responsable de su porqué) y AP-65 (decisión de
impacto alto sin evaluar a quién afecta, ISO/IEC 42005). AP-01 y AP-08 dejan de estar
descubiertas en la parte decidible; AP-04 sigue descubierta con su hipótesis medida.
**Toda norma vive ahora en `normas/<código>/`** (`norma.py`, `porque.md` con caras
derivadas, test propio) y `NORM_CATALOG` solo la carga en su sitio; el registro sale
idéntico. Faltan `guard.py`/`heal.py` propios: la deuda #10 sigue pendiente. La capa 4
cubre AP-12, AP-18, AP-27, AP-31, PAT-3, PAT-4 y PAT-6 contra su detector real.

**Producción.** SBOM SPDX con inventario de licencias y `SECURITY.md`; el servicio de
tokens exige credencial (SP-04); AP-51 se mide también en la frontera JS y el servidor
MCP deja de publicar como vacío lo ilegible.

**Dueños y fronteras.** Cada subruta de `00_System` tiene dueño y la puerta frena al que
escribe la ajena, siguiendo un nivel la función importada. El puente `scripts/` →
`_impl/` tiene cifra derivada y frontera, no cuenta lo que la wheel no lleva, y migran
`vault_subproceso`, `vault_ledger`, cuatro hojas (lote A), `vault_secret_scan` (lote B)
y `vault_entorno` (lote C) como alias en `sys.modules`; la deuda #12 sigue en curso.

**Un solo criterio donde había varios.** `.history/` se nombra y se lee desde el kernel;
el bucle de `_FileLock` es uno y recupera huérfanos; la cascada de índices no pisa un
índice sin la marca del generador; el schema por tipo del SDD se deriva de lo que
escribe cada escritor; los grupos no expuestos por MCP salen de la capacidad; la
pendiente de una baseline cuenta el cambio en curso y ya no desfasa el plano.

**Medido y descartado.** La prioridad del núcleo en `vault_context_pack` (deuda #11) se
midió con el banco de agente y no se adopta; queda en el plano con su cifra.

---

### v41.2 — 2026-10-07 `git: 136ea7b`

**Un vault puede declarar sus propias secciones, y cada sección dice qué clase de
documento contiene.**

Hasta v41.1 una carpeta de raíz fuera del registro del estándar solo podía ser CN-02:
en un vault ajeno, `scripts/` dejaba sus `.md` sin sección y sin remedio.

**Secciones propias.** `vault_registry` lee y valida `00_System/secciones.json`: nombre
`NN_Nombre` en el rango libre derivado del registro, clase de documento, tipos admitidos
y estado `activa` o `retirada` (no se borra). `vault_section` (grupo 32) las declara,
lista las carpetas de raíz sin sección y las retira con `superseded_by`. Un
`secciones.json` ilegible es `DATA_FILE_CORRUPT`, nunca una lista vacía (AP-51). El
puerto del kernel, el contrato de nota, `vault_audit` y los barridos de `vault_graph`,
`vault_graph_merge`, `vault_validate`, `vault_tags`, `vault_delta`,
`vault_frontmatter_completar`, `vault_graph_fix` y `vault_section_index` las ven; un
test por AST impide que un barrido nuevo vuelva a usar la lista del estándar (AP-57).

**Clase de documento por sección.** `SECTION_DOCUMENTACION` declara una vez por sección
su clase en un vocabulario cerrado: las cuatro de Diátaxis más `registro` e `indice`. El
SDD 06 publica la tabla derivada y dice el hueco: ninguna sección es tutorial.

**CN-02 al escribir y al mover.** `vault_write` solo escribe en una sección del vault y
ninguna nota nace sin `type`; `vault_move` juzga el destino y el `type` de la nota, y
`--type` reclasifica.

**Normas que decían otra cosa que su código.** AP-14, AP-21, AP-22 y SP-02 dejan de
pisarse; AP-15, AP-26 y AP-27 nombran a la tool que las hace cumplir y dejan de recetar
flags que no existen; CN-02 deja de copiar el registro que manda no copiar. Nada se
borra: lo precisado queda anotado.

**Correcciones.** `vault_audit` no cae con `move-log.json` y sin `graph.json`, y sus
acciones de nota borrada y movida citan AP-14 y AP-47. `completar_envelope` conserva la
pista de un envelope canónico. `vault_tags` sin registro apunta a quien lo crea y
`total_tagged_notes` cuenta notas distintas (los usos, en `total_tag_uses`).
`vault_fuente_unica` publica rutas con `/` en todas las plataformas.

**Deuda declarada.** Cuatro hallazgos de la ronda que no se arreglan ahora entran en
`vault_blueprint.DEUDA_DECLARADA` con su motivo: CN-01/CN-04 solo se miden al escribir,
AP-17 compara solo la forma del título, el churn del kernel no ve el commit en curso y
`--meta` decide el orden del frontmatter. `kernel_inestable::vault_registry` se admite en
la baseline de `vault_kernel` con autorización expresa.

### v41.1 — 2026-10-07 `git: e718f65`

**Qué contrato cumple cada nota y qué notas no pertenecen a ninguna sección.**

v41.0 dio al contrato de nota un dueño y una historia. Medido contra dos vaults
ajenos en solo lectura, quedaban tres preguntas que el contrato no sabía contestar.

**Notas fuera de toda sección.** Un `README.md` de la raíz o un `.md` dentro de una
carpeta que el registro no declara se juzgaba como contenido, y el contrato le pedía la
CIA, el `type` y el `status` que decide una sección. La clase nueva `sin_seccion`
(`vault_registry.es_de_seccion`, desde v41) le exige identidad y timestamps. Las
versiones anteriores la siguen juzgando como contenido, que es lo que su validador
hacía: la clase no reescribe la historia. El JSON Schema de v41 publica
`#/$defs/sin_seccion`.

**En qué versión se quedó cada nota.** `vault_validate --check cumplimiento` recorre
las notas y publica, por nota, las versiones cuyo contrato cumple, la más alta y los
campos que le faltan para la vigente. Se publica la lista y no un umbral porque el
cumplimiento no es monótono: una nota con `id` y `title` cumple de v25 a v36 y ni v18
ni v37. El juez es `validate_frontmatter`, el mismo de `--contrato` (AP-57). Es un
informe: no reprueba ni cambia `ok`, y los artefactos derivados se cuentan aparte.

**Notas enlazadas solo desde un índice.** `vault_audit` publica `notIntegrated`: notas
cuyo único entrante es estructural y que no enlazan a nada. No son huérfanas para el
grafo y tampoco están integradas en él. Es una medida, sin penalización. La acción
recomendada para las huérfanas dejaba de ser cierta: citaba AP-13 y prometía que
`type: reference` las eximía; ahora pide el enlace desde una nota del mismo tema.

### v41.0 — 2026-10-07 `git: 75555fa`

**El contrato de nota es el criterio de lo que se escribe y se valida.**

Hasta v40.36 los campos de una nota estaban repartidos entre `vault_validate`, los
escritores y la documentación, y cada uno decidía por su cuenta qué era obligatorio.
Esta versión les da un dueño y lo convierte en contrato versionado.

**Contrato.** `vault_contrato_nota` declara cada campo, su nivel (requerido,
recomendado u opcional) y desde qué versión lo tiene, con la historia desde v18.
`vault_validate` lo lee de ahí, y `--contrato vNN` valida un vault contra una versión
anterior. Cada versión desde v18 publica su JSON Schema en `schemas/`, generado por
`vault_esquema` y vigilado por una puerta; `x-vault-nivel` es el nivel del campo en
esa versión, no el vigente. Una menor se resuelve a su mayor.

**Ruptura — por qué es mayor.** `type` y `status` fueron recomendados de v37 a v40 y
son requeridos en v41 en las notas de contenido (AP-27, AP-29). Se exigen por
presencia, no por valor: `vault_audit` sigue juzgando el valor. Una nota que en v40
aprobaba sin ellos en v41 reprueba. La migración `v41` no reescribe notas;
`vault_frontmatter_completar` pone los campos que falten con el valor del escritor.

**Escritores.** Medidos ejecutando el ejemplo del catálogo de cada uno sobre una copia
del sandbox, cuatro dejaban notas que el contrato reprueba: `vault_bibliography_save`
omitía `tags` vacío, `vault_project` no acuñaba `id`, `vault_quality_dashboard` no
llevaba ni CIA ni `agent`, y a `vault_quality_dashboard` y `vault_log_error` les
faltaba `status`. Un test exige el contrato entero a los seis escritores, con
`faltantes` del dueño y no con una lista propia (AP-57).

**Coherencia.** Las listas `missing*` del audit clasifican con los dueños; un `status`
que `normalize_status` decide no resta en F5; `99_Index/tag-index.md` es artefacto
derivado; el tamaño de `STATUS_VOCAB` se vigila en los documentos; la fase 4 de
sanación la escribe `vault_frontmatter_completar`; `AGENTS.md` nombra en la regla 1 las
tools que aceptan `--root`. `jsonschema` se declara en el extra dev y la suite no lo
salta. Las tres skills pasan a v2.0 con la v1.0 archivada al lado.

### v40.36 — 2026-10-05 `git: 9aaa45c`

**Lo que encontró usar la wheel contra un vault real.**

v40.35 cerró con la pregunta «¿puede usarlo otra persona?» contestada en un venv
limpio. Esta versión es la respuesta a usarla de verdad: la wheel instalada contra
una copia de un vault ajeno de unas 600 notas, en solo lectura sobre el original
(regla 7). Ninguno de estos fallos lo veía `vault-sandbox/`.

**Escritura.** El primitivo atómico abre con `newline=""` y deposita LF también en
Windows, y los índices de sección pasan por él: antes cada reindex dejaba CRLF en un
repo con `eol=lf`. `vault_append` separa el bloque con una línea en blanco, deja la
nota en un solo salto final —el `end-of-file-fixer` del consumidor ya no ensucia el
commit siguiente— y refresca `updatedAt` si la nota lo declara (AP-13), con el
escritor único (AP-46); una nota recién ampliada ya no se audita como obsoleta.

**Errores.** Una escritura bloqueada por frontmatter ilegible sale con
`FRONTMATTER_PARSE_ERROR` (causa de dominio `FRONTMATTER_ILEGIBLE`) en vez de
`UNEXPECTED_ERROR`, y `vault_read` declara `frontmatter_error` en vez de devolver un
frontmatter vacío (AP-51, AP-52). El rechazo previo de `vault run` no ofrece un
`--force` que no existe, y `doctor`/`status` publican la lista que su pista nombra.

**Concurrencia.** Soltar el último lock de una carpeta retira su `.locks/` vacío, y
adquirir sobrevive a que otro proceso lo retire a la vez. `vault_knowledge_save`
tomaba un lock con otro nombre que el de `vault_write`/`vault_append`, así que los
dos escribían a la vez la misma nota: ahora es el mismo.

**Operación.** `vault_reindex` recorre el vault entero y el límite genérico de 60 s
lo mataba a mitad de escritura: su límite es `max(VAULT_TOOL_TIMEOUT, 3600)`.
`vault tools show` publica descripción, grupo y parámetros. El upgrade toma el
destino del registro y no de la lista de migraciones, crea sus carpetas de registro
y sella `standard-version.json` en LF. La semilla del runtime viaja con el catálogo
y una puerta la vigila.

**Normas.** AP-20 (una viñeta vacía no se traga la siguiente), CN-04 (un H1 con BOM
no recibe un segundo título), AP-34 (las relaciones huérfanas se publican) y AP-63
(el audit declara las notas que no puede leer). La capa 4 del plano encoge de 13 a
8 normas sin cobertura.

**Medido** en un worktree limpio y en serie sobre `dd593d0`: 4272 tests, 22 puertas,
product gates en PASS, smoke en verde y la wheel en un venv limpio (22 pasos de
consumidor, MCP por stdio y por HTTP). El commit `14ae633` añade 4 tests; la ronda
sobre el commit del bump se mide antes de darla por cerrada.

### v40.35 — 2026-10-04 `git: a686fb9`

**Producto que un tercero instala y usa sin exponer su disco ni su vault.**

La pregunta de cierre cambió de «¿cumple el repo lo que publica?» a «¿puede
usarlo otra persona?». Contestarla con el criterio del consumidor —wheel limpia,
venv nuevo, MCP por stdio y por HTTP, vaults ajenos en solo lectura— destapó
fallos que ninguna puerta veía porque todas medían el repo contra sí mismo.

**Seguridad.** El transporte HTTP/SSE del MCP servía CORS `*` sin autenticación:
ahora exige `Authorization: Bearer` (`VAULT_MCP_TOKEN` o un token aleatorio
impreso al arrancar), rechaza `Origin` y `Host` ajenos y responde solo a la
sesión que pidió (SP-04). Los argumentos MCP se validan contra el `inputSchema`
antes de lanzar el proceso, `vault_diff` ya no compara ficheros fuera del vault
y los envelopes de error no publican rutas absolutas ni traceback salvo con
`VAULT_DEBUG=1`.

**Identidad.** El nombre de un proyecto pasa por un registro (AP-63): las tools
con `--project` resuelven contra él y una errata ya no funda un proyecto. El
nombre del fichero sale de `slugify_strict` sin duplicar notas viejas (CN-01),
`Status` y `ErrorCode` se derivan de `STATUS_VOCAB` y de `ERROR_CATALOG` (CN-03,
AP-52) y la nota abre con su título como H1 (CN-04).

**Integridad.** Un solo escritor de frontmatter, en el núcleo (AP-46), y un solo
`yaml_scalar`. `file_lock` excluye de verdad entre procesos y los escritores que
leen-modifican-escriben lo hacen bajo él (F1, CIA). Con `VAULT_ROOT` apuntando a
nada ninguna tool se ejecuta, y el rechazo dice qué corregir (AP-36). El grafo se
refresca nota a nota y el SDD se contrasta por contenido, no solo por la lista de
normas (AP-47).

**Empaquetado.** La wheel deja fuera la capacidad `gobernanza_del_estandar`,
derivada del registro y no de una lista, y lleva el servidor MCP para que
funcione sin checkout. El classifier lo sostiene `vault_produccion`.

**Medido** en un worktree limpio y en serie: 4238 tests, 22 puertas en verde,
product gates (instalación limpia y memoria e2e) en PASS y smoke 118/118.

### v40.34 — 2026-08-20 `git: 6d80f0b`

**La cadena de valor optimizada, sin tocar una regla del vault.**

Aplicar el algoritmo de Musk a la cadena de valor —entender → instalar → crear
vault → operar sesión → recuperar contexto → mantener— destapó que el repo
cumplía la promesa pero con costuras de infraestructura caras, y ninguna de las
tres tocaba las normas.

**Cuestionar (paso 1).** El README mentía sobre el repo en prosa que ninguna
puerta vigila: decía v34, 5500+ líneas, 49 normas y 17 carpetas cuando el
registro decía v40.33, ~6000 líneas, 74 normas y 22 carpetas. `vault_doc_counts`
vigila cifras, no frases, y la tabla de tools listaba 34 grupos cuando el
catálogo tenía 37. El consumidor entraba con información falsa.

**Eliminar (paso 2).** Nada de reglas: se eliminó el trabajo repetido. `vault_arch`
re-parseaba los ~250 ficheros del alcance en cada analyzer y `vault_grafo_import`
568 veces por ejecución. `vault_changelog_check` lanzaba ~80 subprocess de git.

**Simplificar y optimizar (paso 3).** Caché AST por firma (ruta, mtime, tamaño)
en `vault_arch` y `vault_grafo_import`: `test_arquitectura.py` 155s → 98s, gate
`arquitectura` 12.8s → 8s. Batch de git en el changelog: gate `changelog`
7.7s → 0.4s.

**Acelerar (paso 4).** El ciclo de verificación baja: la misma honestidad, más
barata de mantener, porque revertir un riesgo cuesta menos.

**Automatizar (paso 5).** `vault_fix_all` orquesta los siete comandos de
regeneración en el orden correcto —`tools_catalog`, `env_table`,
`field_compat`, `arquitectura`, `blueprint`, `doc_counts`, `doc_sync`— con
`--dry-run` y `--step N`. Cierra el drift recurrente que dejaba derivados stale.

### v40.33 — 2026-08-19 `git: dd309b2`

**Adapter de modelo LLM: el vault se adapta al que conecta.**

El problema: `vault_context_pack` usaba un budget hardcodeado de 4000 tokens sin conocer la ventana del modelo. La solución: auto-detección del perfil desde `clientInfo.name` del handshake MCP, registry de perfiles en `model_profiles.json`, y budget dinámico consumido por `vault_context_pack`.

- Nueva tool `vault_model_profile`: `--list`, `--active`, `--set`, `--auto`, `--budget`, `--window`
- Perfiles: claude/cursor (15000), gpt-4o (8000), deepseek (6000), gemini (4000), floor 2000
- MCP servidor: `clientModelProfile` auto-detectado desde nombre del cliente
- `VAULT_MODEL_PROFILE` propagada como env var a subprocess
- Fix: encoding UTF-8 en subprocess, lectura de entorno via `leer()` no `os.environ`
- Fix: sincronización de `env-table.json`, `field-compat-baseline.json`, `docs/BLUEPRINT.md`

### v40.32 — 2026-08-16 `git: e62a1e6`

**Lo que se publica es solo el estándar.**

Este repositorio es público y convive en el disco con `_datasets/`, `_datasets-reports/` y
`_backups-builderx/`: copias de vaults reales de otros proyectos, con notas privadas, runbooks
con credenciales y datos de clientes. Se copian aquí para estudiar cómo se degradan los vaults
en uso real y volcar esas conclusiones en normas — nunca para versionarlas.

Hasta hoy eso lo sostenía **solo el `.gitignore`**, y un `.gitignore` es advisory. No protege
de un `git add -f`, no protege de un directorio hermano nuevo que nadie añada al fichero, y no
protege de que una reordenación rompa la cadena de des-ignorados que mantiene versionado
`vault-sandbox/00_System/tool-spec.json`. Un fallo ahí no devuelve error: devuelve un commit
publicado. Y publicado es publicado aunque se borre después — queda en el historial, en los
forks y en la caché de quien lo indexó.

`tests/test_publicacion_limpia.py` lo convierte en registro ejecutable, midiendo **el índice de
git** y no el disco, que es lo que de verdad se sube. Cubre las dos direcciones: que nada
prohibido entre, y que el contrato de tools no salga por exceso de exclusión. La auditoría
previa confirmó, recorriendo todas las ramas, que ninguno de esos directorios ha estado nunca
en un commit.

**El guard cazó su propio fallo antes que ninguna revisión.** La exención de rutas de ejemplo
buscaba `users` en cualquier posición de la ruta, y casaba con el `C:\Users\` del prefijo: eximía
**toda** ruta de Windows. Habría estado verde sin mirar nada. Lo destapó el test de
autocomprobación que acompaña al barrido y se corrigió anclando la comprobación al segmento de
usuario. Los dos falsos positivos reales quedan **declarados con su motivo** en vez de aflojar
los patrones: los fixtures de `tests/test_vault_secret_scan.py` son secretos a propósito, porque
un escáner de secretos sin secretos de prueba no prueba nada.

`vault_produccion` gana la promesa como novena pregunta, con su hueco escrito: mide el índice de
hoy, no el historial.

**El sexto sitio de la versión, que eran todos los demás.** `docs/SKILLS.md` afirmaba a mano que
`CURRENT_VERSION` era **v39.3** con el estándar en v40.31: veintiocho versiones de retraso, en el
documento que a los agentes les describe qué capacidades tiene el vault. No falló nada, y esa es
la cuestión — el docstring de `test_version_coherence` declaraba medir «los cinco sitios donde se
escribe la versión», `docs/` no era ninguno de los cinco, y el hueco devolvía verde. Es
exactamente la forma que `vault_produccion` nombra, cometida dentro del test escrito para
impedirla. La cura no es actualizar el número: es no escribirlo. `docs/SKILLS.md` apunta ahora a
su dueño, y un barrido recorre **todo** el markdown del repo en vez de llevar lista. El barrido
se verifica en las dos direcciones antes de creerse nada: contra la cadena histórica que lo
motivó —la primera versión estricta pasaba en verde **sin cazarla**, porque un backtick estaba
donde el patrón esperaba un espacio— y contra tres menciones legítimas del pasado, porque un
guard con falsos positivos acaba desactivado y entonces tampoco protege.

**El canal para quien llega de fuera.** `SECURITY.md` declara el modelo de amenaza que hasta
ahora solo estaba en la cabeza de quien lo escribió —el servidor MCP escucha en `127.0.0.1` sin
autenticación **por diseño**, y ponerlo detrás de un proxy inverso publica el vault entero— y
abre el reporte privado de vulnerabilidades. `CONTRIBUTING.md` publica el estado real del
proyecto, sus riesgos conocidos y las reglas duras del repo, con el argumento de por qué un
reporte de fuera vale más que una puerta más: todas las puertas miden el repo contra sí mismo, y
en esa sala no está el consumidor. `README.md` lo lleva a la portada, antes de que nadie
instale nada.

---

### v40.31 — 2026-08-16 `git: 3044231`

**La pregunta que ninguna puerta se hacía.**

Las veinte puertas del estándar miden **el repo contra sí mismo**. Todas correctas, y todas
ciegas a lo mismo: en esa sala no está el consumidor. Con v40.30 recién cerrada, las veinte
en verde y la suite entera pasando, la pregunta *«¿ya puede usarlo otra persona, aparte de mí,
y con resultados fiables?»* destapó un defecto en menos de diez minutos.

`pyproject.toml` prometía **Python >=3.9**. La CI ejecutaba **solo 3.11**. Seis sitios rompían
en 3.9, y no al llamarse: **al importar el módulo**, porque `ast.AST | None` en una anotación
se evalúa al definir la función si el fichero no trae `from __future__ import annotations`.
Dos de los seis eran `vault_grafo_import` —dueño del grafo del que AP-59 deriva sus umbrales—
y `vault_norms_catalog`, que importa medio repo. Quien instalara en 3.9 o 3.10 no habría
arrancado nada, y aquí nada estaba roto.

Es la forma exacta de los siete ceros de v40.30, y el mismo argumento de la regla 7 aplicado
al propio producto:

```
alcance declarado  >  alcance ejercido   ⇒   el hueco devuelve CERO,
                                             y un cero se lee como limpio.
```

**Lo que se construye para que no vuelva a depender de que alguien se acuerde de preguntar.**
`scripts/vault_produccion.py` es un registro, no un documento: cada promesa hecha a quien
instala el toolkit —versión mínima, dependencias, plataformas soportadas, superficie de red,
forma de invocación— va acompañada del **predicado que la ejerce**, y no de una descripción en
prosa, que es lo que vuelve a convertir un criterio en un párrafo que nadie ejecuta. La puerta
21 falla cuando una promesa marcada como `cubierta` se queda sin ejecutor: un fichero borrado,
una versión que se cayó de la matriz de CI, un comando que ya no existe.

Comprueba que el ejecutor **exista**, no que pase — eso es trabajo de la CI y de la suite.
Existir era la condición que faltaba y que no miraba nadie.

**La asimetría que hace que el registro sea barato de mantener.** Una promesa `descubierta`
**con el motivo escrito** no rompe la puerta; lo que la rompe es una cubierta sin ejecutor, que
es una mentira comprobable. Es la misma decisión que el repo tomó en v40.16 para las coberturas
de norma: declararse honestamente no puede salir más caro que callarse. Quedan publicados dos
huecos —no hay `[project.scripts]`, así que no existe un comando `vault`; y no hay
`CONTRIBUTING.md` ni `SECURITY.md` en un repositorio público, lo que significa que hoy un fallo
de seguridad no tiene por dónde llegar salvo un issue abierto— y un tercero declarado dentro de
una promesa cubierta: la CI ejecuta la suite en Linux, pero el **paseo de instalación** fuera
del repo solo se ha hecho en Windows.

`docs/GUIA-DE-PRODUCCION.md` se deriva del registro y se regenera con `--guia`. Lo que se
escriba a mano allí se pierde, que es lo que lo mantiene honesto.

**Qué NO demuestra el verde de esta puerta**, y lo declara igual que `vault_criterios` declara
el suyo: que toda promesa **listada** tiene quien la ejerza, no que la lista esté completa. Una
promesa que nadie escribió en el registro sigue sin medirse, y la tool no puede leer lo que se
prometió en un README que no conoce. El registro se amplía cuando alguien tropieza — que es
exactamente como nació.

---

### v40.30 — 2026-08-16 `git: b03e968`

**Siete ceros que se leían como estar limpio.**

Las cuatro primeras correcciones comparten una sola forma de defecto: una medida cuyo
**alcance declarado es más ancho que el alcance que de verdad recorre**. No produce un
error —produce un cero—, y un cero es la peor salida posible de un guard porque es
indistinguible de no tener nada que reportar.

- **`cli/` estaba medido y sin clasificar.** Llevaba en `vault_arch.ARBOLES_MEDIDOS` desde
  v40.9, pero `CONTEXTS` no declaraba un contexto `cli`, así que `_mapa_modulos()` devolvía
  `None` para sus ficheros y las dos rutas de detección los tiraban con
  `if origen is None: continue` antes de leer un solo import. Al declararlo aparece un cruce
  que existía desde que existe la CLI. La baseline **solo puede encoger**, así que la entrada
  se declara como `excepcion_de_alcance` dentro del propio fichero, con el motivo escrito y
  la anotación de que no es precedente: solo vale para deuda preexistente que un ensanche
  saca a la luz. Contarla como deuda nueva presionaría en la dirección contraria —dejar el
  punto ciego para no ensuciar la cifra—. Y `--freeze` la habría borrado en la siguiente
  regeneración, así que ahora la conserva.
- **`vault_ciclos` no medía `vault/`.** Medía el grafo de `scripts/`, de modo que el paquete
  que existe precisamente para imponer fronteras era el único cuyos ciclos no contaba nadie.
  Se mide sin tocar `vault_grafo_import`: de la forma de **ese** grafo derivan los umbrales
  de AP-59, y ensancharlo movería todos los escalones y varias baselines a la vez —la
  lección de v40.26—. Aparece un ciclo, el de la raíz de composición con lo que compone, y
  se declara con su porqué en vez de congelarse.
- **`vault_audit` recorría el disco 25 veces por invocación** para leer el mismo contenido.
  Quedan 2, con salida byte a byte idéntica.

Las otras tres salieron de **instalar el toolkit fuera del repo** —`scripts vault cli mcp`
copiadas a otro sitio, contra un vault vacío— y son la regla 7 aplicada al propio programa:
una medida tomada en el entorno que la generó comparte sus supuestos y no puede exhibir el
fallo. La suite completa corre dentro del repo, donde los tres pasaban en verde.

- **Escribir sobre una raíz que nadie identificó.** `vault_root_is_confident()` existía
  desde v39 y no lo consultaba nadie. Fuera del repo, `_detect_vault_root()` cae a
  `repo_root_fallback` —que significa literalmente «no encontré nada y estoy suponiendo»— y
  devuelve el directorio del propio programa: las escrituras sembraban artefactos de vault
  **dentro del toolkit**. Se rechaza en `atomic_write_text`, que es el único cuello por el
  que pasa toda escritura, y no en la detección: levantar allí rompería `import vault_io`,
  porque `VAULT_ROOT` se resuelve en tiempo de import. **Leer sigue permitido**: el daño
  empieza al escribir, y rechazar la lectura habría roto el diagnóstico justo cuando hace
  falta diagnosticar. `VAULT_PERMISSIVE_ROOT=1` devuelve el comportamiento anterior.
- **El servidor MCP inventariaba el disco del usuario.** Escaneaba `join(REPO_ROOT, "..")`,
  que aquí es el repo y fuera es una carpeta cualquiera: instalado fuera registró y expuso
  al agente tres vaults ajenos **con `VAULT_ROOT` explícito puesto**. Dentro del repo el
  barrido es legítimo —los vaults de al lado son los consumidores conocidos—; fuera, el
  default pasa a ser no mirar nada. El marcador que distingue un caso del otro es el mismo
  con el que Python decide `spec_repo_sandbox`, para que las dos mitades del toolkit no
  discrepen sobre qué significa «estar dentro del repo».
- **23 llamadas a `subprocess` leían al hijo con la locale de la máquina.** `text=True` sin
  `encoding` decodifica con `locale.getpreferredencoding()`, la del sistema donde corre y no
  la del proceso que escribió; todo este toolkit emite UTF-8. Es AP-44 cruzando una frontera
  de proceso en vez de una de módulo. Medido: `"el Ã­ndice dejÃ³ de reflejar el disco"`
  dentro de los envelopes que devuelve `vault_init`, y en cp932 o cp949 no es cosmético sino
  un `UnicodeDecodeError` que tumba la tool por un acento. La corrección **no** es añadir
  `encoding="utf-8"` en 23 sitios —eso es escribir el mismo criterio 23 veces, AP-57 con
  nombre y apellidos y en el repo que publica esa norma—: es `vault_subproceso`, hoja del
  kernel sin un solo import `vault_*`, con su propio detector AST al lado del dueño.
- **Dos cifras a mano al otro lado de la frontera de lenguaje.** El `.mjs` anunciaba
  `v39.3 (SDD)` con el estándar en v40.29 y «las 71 herramientas» cuando eran 107 — en el
  handshake, en `--version` y en cada evento SSE, o sea en la superficie que ve el agente.
  `vault_doc_counts` no llega ahí porque mira Python, así que la versión viaja por la única
  pasarela que sí cruza, `tools-catalog.json`, y `--check` falla si se desfasa. El literal
  que queda en el `.mjs` es solo el respaldo de arranque, y se llama así: si aparece en una
  respuesta, es que el catálogo no cargó.

Además, `INSTALL.md`: tres pasos, y el porqué de que `VAULT_ROOT` deje de ser opcional
fuera del repo. El servidor SSE escucha solo en `127.0.0.1` y no tiene autenticación —es
local por diseño—, y eso ahora está escrito donde lo lee quien lo instala.

### v40.29 — 2026-08-15 `git: ab844c1`

**El envelope del dominio ya no lo escribe el dominio.**

`error-contract-baseline.json` queda **vacía**. AP-52 empezó con 158 sitios en 60 módulos,
v40.6 la dejó en cero sobre `scripts/`, v40.9 la reabrió al ensanchar el alcance —y ese
ensanche destapó nueve envelopes en `vault/indices/` y `vault/durabilidad/`— y aquí llega a
cero sobre el alcance entero.

Los nueve no se saldaron antes a propósito, y el motivo estaba escrito en
`vault_blueprint.DEUDA_DECLARADA` desde v40.9: *«la pregunta de fondo no es cómo se escribe
el envelope sino quién lo escribe»*. Las dos salidas obvias eran malas:

- **Que el dominio importe `vault_errors`** lo ata al catálogo de la herramienta. Un
  dominio que sabe qué es un `recovery.action` ya no es dominio: es la tool escrita en otro
  directorio, y el kernel dejaría de poder decir que no depende de nadie.
- **Que devuelva un dict con más campos** no mueve nada: el envelope seguiría escrito donde
  no se sabe quién lo va a leer.

**La salida es partir la frase en dos mitades y darle dueño a cada una.** El dominio nombra
la **causa** —qué pasó, en su vocabulario, sin saber que existe un JSON— y la herramienta
nombra la **recuperación** —qué código del catálogo le toca y qué puede hacer el consumidor—.

`vault/kernel/fallos.py` es lo primero: `FalloDeDominio` y `CAUSAS`, siete entradas con su
significado, sin un solo import fuera de `typing`. Es kernel y el kernel no depende de
nadie. La traducción vive en `vault_errors.emit_fallo`, **un solo sitio**: la misma tabla
repartida entre `vault_folder_registry`, `vault_backup` y `vault_restore` habría sido AP-57
cometido justo al saldar AP-52 —tres adaptadores decidiendo por su cuenta qué código le
toca a una causa que no es suya—. Y toma el fallo por pato, no por `isinstance`, porque
importar `vault/kernel` desde el catálogo de errores invertiría la dependencia sin comprar
nada.

**Se levanta, no se devuelve.** Un fallo devuelto como valor se ignora por olvido —basta
con no mirar `["ok"]`— y uno de los cuatro casos es `vault_restore` borrando el vault sin
confirmar. Que el adaptador tenga que escribir el `except` es el punto: es la frontera, y
ahí es donde se decide qué ve el consumidor.

**Dos códigos nuevos en el catálogo, antes que forzar el mapeo.** «Backup inexistente» a
`FILE_NOT_FOUND` habría dado un `recovery` que manda ejecutar `vault_search` sobre las
notas; un `recovery` que no recupera es peor que ninguno, porque el consumidor sí lo
obedece. Entran `BACKUP_NOT_FOUND` y `BACKUP_MANIFEST_INVALID`. Que las tres causas del
manifiesto —ausente, ilegible, sin `merkle_root`— compartan destino no pierde información:
de las tres se recupera igual, y cuál fue lo dice el campo `causa` del envelope.

**Los campos estables siguen saliendo.** `error`, `hint` y `searched` están declarados en
`field-compat-baseline.json` para `vault_restore`, y `error` no es redundante con `message`
por mucho que lo parezca: es contrato. Mejorar el envelope por debajo es exactamente la
clase de cambio que se lleva por delante un `hint` que alguien lee, así que `emit_fallo`
los reemite y un test los fija.

Un test de `test_ap52_contrato_de_error.py` **cambió de sentido**, no se arrastró: afirmaba
que una baseline vacía haría pasar el guard sin medir nada, y con la deuda en cero esa
comprobación deja de decir nada. Que el detector siga detectando lo prueban sus `CASOS`,
que es donde se probaba de verdad.

---

### v40.28 — 2026-08-15 `git: 6653ba6`

**El patrón que v40.27 encontró por accidente ahora se busca a propósito.**

v40.27 quitó veinte cruces de contexto con un solo movimiento, y el hallazgo que lo
permitió no se buscó: se tropezó con él. Veintiún importadores de `vault_norms` entraban
por una fachada que arrastra el motor y sus once dependencias para leer una tabla
constante. La pregunta que quedó abierta era la única que importaba —¿cuántas veces más
pasa esto?— y con 136 módulos no se contesta a mano; contestarla a ojo una vez tampoco
sirve, porque el patrón se rehace con cada import nuevo.

**AP-62 — El consumidor paga el fan-out del productor.** `enforcement: guard+audit`,
dueño `vault_recursos`, vigésima puerta. Una arista `A -> B` es deuda cuando se dan las
cuatro condiciones a la vez:

1. **B no está en el núcleo.** Leer del núcleo es gratis por definición: para eso está
   declarado. Es lo que hace que `vault_lib`, con más de sesenta consumidores que solo le
   piden recursos, no aparezca nunca — y hay un test que lo fija.
2. **B tiene fan-out mayor que cero.** Un productor que ya es hoja no le cuesta nada a
   nadie.
3. **Todo lo que A importa de B es un recurso**: constante de módulo o función cuyo cuerpo
   no toca ninguna dependencia `vault_*` de B.
4. **A y B están en contextos distintos.** Ese es el daño medido. Las que cumplen 1–3 pero
   no la 4 se publican como `arrastre_intracontexto` y no bloquean.

**Lo caro fue la tercera condición, y el error merece quedar escrito.** La primera versión
decidía la pureza mirando referencias *directas* a las dependencias importadas. Con ese
criterio `vault_tags_backfill_ledger` salía «puro»: recorre el vault entero, pero lo hace a
través de `_raiz()`, un helper local. Medir así es certificarse a uno mismo —**AP-44**— en
la tool que nace precisamente para detectar que el consumidor no ve lo que paga. Se
corrige propagando el acoplamiento a punto fijo: un símbolo se contagia si nombra a otro
ya contagiado, y se itera hasta que nadie cambia. Doce sitios pasaron a diez, y los diez
eran reales.

**Ocho de los diez se saldan con el mismo movimiento, aplicado cuatro veces:** partir el
productor en catálogo y motor, mudar el catálogo al núcleo con fan-out cero verificado, y
repuntar a los consumidores al dueño. Salen `vault_version` (siete caracteres que tres
módulos leían importando una tool con CLI y escrituras en disco), `vault_fundamentals_catalog`
(565 líneas de registros), `vault_audit_catalog` (el criterio «esto es documentación, no una
nota» y la tabla de penalizaciones) y `vault_mermaid_reglas` (la gramática, que es texto a
diagnóstico y no sabe qué es un vault). Las cuatro fachadas siguen reexportando: ningún
llamador se rompe. **10 → 2 sitios de arrastre, 42 → 35 cruces, cero nuevos.**

**Los dos que quedan no se congelan en silencio: declaran su motivo.** El corte normal no
se sostiene en `vault_mcp_catalog` porque `vault_spec_generate_catalog --write` **reescribe
el fichero entero** desde `tool-spec.json`, así que el catálogo volvería a la fachada en la
primera regeneración y la deuda reaparecería sin que nadie lo notase. El registro
`EXENCIONES` empareja cada sitio congelado con su porqué y con la condición que lo
desbloquea, y un test falla si algo en la baseline no lo tiene. Una deuda congelada sin
motivo escrito es una deuda que nadie vuelve a mirar.

**Y un cero fabricado más.** El test que v40.27 escribió para fijar que
`vault_norms_catalog` es hoja comprobaba `grafo().get(...) == set()`, y `grafo()` no
devuelve una adyacencia sino `{"top": …, "diferido": …}`: la aserción era cierta
pasara lo que pasara. Es exactamente el fallo de v40.17. Ahora usa `fan_out()` y lleva
control negativo — si la medida volviera a salir vacía, el test cae.

### v40.27 — 2026-08-14 `git: 469ed2a`

**Veinte de los sesenta y dos cruces eran tools leyendo una tabla constante.**

Los cruces de contexto de `arch-baseline.json` llevaban veintiséis versiones subiendo —48, 57,
58, 60, 61, 62— y ninguna puerta se puso roja en todo ese tiempo. No estaba rota: la baseline
hace lo que dice, negarse a crecer sin que alguien la amplíe a mano. El problema era el otro:
ampliarla costaba teclear `--freeze`, y nadie tuvo que contestar nunca si el cruce nuevo
**debía existir**.

La medida señala dónde estaba el bulto. Veinticuatro de los sesenta y dos cruces iban al mismo
destino, `vault_norms`. De sus veinticuatro importadores, **veintiuno solo pedían datos**:
siete `status_frontmatter_lines`, nueve `compute_norm_refs`, y el resto `NORM_CATALOG`,
`STATUS_VOCAB`, `LIFECYCLE_REGISTRY` o `norma_por_codigo`. Solo `vault_blueprint`,
`vault_sanacion` y `vault_onboard` necesitaban algo del motor.

**Hasta v40.26 ese dato no se podía ver.** El catálogo compartía fichero con el motor que lo
audita, así que su forma era la del conjunto. Partido, se pudo medir: `vault_norms_catalog`
tiene **fan-out cero** —no importa ningún `vault_*`, solo `re` y `typing`—, que es exactamente
la forma de `vault_registry`, que lleva versiones en el núcleo por la misma razón. Leer una
constante no es cruzar una frontera de negocio; el motor que decide con ella sí, y ese se
queda en Gobernanza.

Así que el catálogo se muda al núcleo, `compute_norm_refs` se va con él —derivación pura, su
única dependencia es `re`, y estaba arriba por herencia del fichero único—, y los veintiún
importadores pasan a pedirle el dato al dueño en vez de a una fachada que reexporta el motor y
sus once dependencias. **62 → 42 cruces, veinte saldados, cero nuevos**, `off_port_total`
intacto en 12 y `vocabulary_copies` vacío.

**Y la otra mitad, que es la que importa a largo plazo.** Una cifra que baja por un movimiento
vuelve a subir con el siguiente commit si nada cambió en el mecanismo. `PRESUPUESTO_DE_CRUCES`
presupuesta el **par de contextos**, no el sitio: «Autoría depende de Gobernanza» es una
decisión que se toma una vez, y que la ejerzan dos módulos o quince es consecuencia. Cada uno
de los veintiún pares vivos declara `objetivo` —`permanente` si es arquitectura, `a_eliminar`
con `fecha_limite` si es deuda, `en_estudio` con `hipotesis` escrita si es una sospecha sin
verificar—, más dueño y cadencia. **Un par nuevo bloquea la puerta**, y
`test_un_par_nuevo_bloquea_la_puerta` lo ve fallar, que es la única forma de saber que un
guard guarda algo.

`en_estudio` es un estado deliberado y no un cajón: `hipotesis` es obligatoria. La primera que
se escribe apunta al siguiente frente, y es la misma forma que tenía el catálogo antes de
medirlo — **once de los cuarenta y cuatro sitios restantes apuntan a `indices`**, siempre por
lo mismo: quien escribe una nota tiene que reindexarla. Queda sin verificar a propósito, porque
`vault_tags` lleva el ledger de AP-39 y `vault_reindex` escribe, así que fan-out cero no lo
tienen y el movimiento no es el mismo. Decir «no lo sé» con la sospecha escrita es lo que hizo
falta para encontrar esto.

Los nueve sitios que son `vault/<contexto>/repositorio.py` se declaran `permanente` y **se
siguen contando**: un adaptador que cablea el dominio de otro contexto cruza porque es su
oficio, pero dejar de contarlo convertiría la capa de DI en un punto ciego, y esconder cableado
es como se coló AP-48.

---

### v40.26 — 2026-08-14 `git: d7a9db0`

**Un fichero de 5.158 líneas que era tres cosas.**

`vault_norms` acumulaba el catálogo de las 73 normas, el motor que audita un vault contra ellas
y la fachada por la que entra todo el repo. No era deuda de clasificación —su fan-in es 26, no
el del núcleo—: era que el 60% del fichero lo ocupaba una constante y que las tres piezas no se
entrelazaban en ningún punto, así que seguían juntas por inercia. Ahora `vault_norms_catalog`
tiene los datos y no lee el vault, no escribe nada y no importa ninguna tool; `vault_norms_engine`
tiene `--audit`, el drift del marco y el heal de AP-46; y `vault_norms` se queda con la fachada de
datos y la CLI.

**La reexportación es el punto del cambio, no un apaño.** La superficie externa real son siete
símbolos y los tests usan cinco privados más. Reexportarlos todos hace que **ningún llamador se
toque**, y eso es lo que permite leer el diff como movimiento puro: si algo se rompe, fue el
movimiento y no una corrección colada dentro. Recortar de paso la superficie que usan los tests
habría mezclado dos cambios y hecho imposible saber cuál rompió qué.

**Las baselines se migraron a mano, y esa es la parte que no se podía automatizar.**
`arch-baseline.json` se indexa por la cadena `origen -> destino`, así que catorce cruces vivos
aparecieron como nuevos y catorce viejos como resueltos sin que nada se hubiera movido de sitio.
Volver a congelar habría dado el mismo número por un camino que no distingue «este cruce cambió
de módulo» de «este cruce es nuevo», así que se sustituyó entrada por entrada con el mapeo
escrito y se verificó la cifra a los dos lados: `crossings_total` 62 y 62, `off_port_total` 12 y
12. Por lo mismo, el puerto `vault_norms:vault_norms_audit` se declaró en el commit **anterior**:
hacer las dos cosas a la vez habría hecho ilegible cuál movió la cifra. Igual en
`ciclos-baseline.json`, donde el renombrado en bloque se pasó de largo con un sitio que no se
había movido — y donde uno se resolvió de verdad, porque `vault_vocabulario` pide ahora el
catálogo, que no importa ninguna tool y por tanto no cierra ciclo.

**Dos cosas implícitas que el corte obligó a decir en voz alta.** `vault_vocabulario` declaraba
`derivado_de="vault_norms:STATUS_VOCAB"`, y de esa declaración sale la exención de AP-49: seguir
apuntando a la fachada tras mudar el dato habría dejado al fichero que de verdad declara el
vocabulario contado como copia de sí mismo. Y `vault_norms_coherence` dio **diecisiete
afirmaciones por sin traza**: el código que nombra cada norma seguía existiendo, había cambiado
de fichero. Declarar el reparto a mano habría envejecido a la siguiente partición (AP-47), así
que se deriva de los imports de la propia fachada: si mañana el motor se parte en dos, la traza
sigue sola; si un módulo deja de importarse, deja de contar.

**Un test que leía el fichero como texto salió reforzado, no parcheado.**
`test_el_audit_de_normas_conoce_ap40` comprobaba dos afirmaciones sobre el mismo texto, y bastaba
con que la cadena apareciera en alguna parte de las 5.158 líneas. Ahora se comprueban por
separado: la norma tiene que estar **declarada** en el catálogo y **verificada** en el motor.
Leer los dos ficheros concatenados habría dejado pasar el caso en que AP-40 se declara y nadie
la mide.

---

### v40.25 — 2026-08-14 `git: 81a8788`

**Se sabía que había 221 enlaces rotos y no se podía decir cuáles.**

**El truncado era presentación y se había colado en el dato.**
`vault_foreign_check` corta `wikilinks_unresolved_sample` a veinte para que stdout siga
cabiendo en una terminal — decisión correcta. Lo que no lo era: `--report` escribía a fichero
**ese mismo dict recortado**, en el único destino donde no hay ninguna razón para cortar nada.
La consecuencia no es cosmética. Los 221 enlaces sin resolver de `/ans` son material del
dueño, no defecto de la medida —Obsidian los pinta rotos igual que nosotros—, así que lo único
que el hallazgo desbloquea es **entregarle la lista**. Y la lista no se podía entregar. El
fichero lleva ahora `wikilinks_unresolved_all` completa, stdout sigue con la muestra, y la
muestra dice cuántos quedaron fuera y dónde están: una lista recortada en silencio se lee como
la lista completa.

**Con la lista entera, 221 dejan de ser 221.** Salen de **20 notas origen**, y **125 de un
solo fichero** (`10_Migrated/legacy/INDEX.md`). En `builderx`, 106 de 44 notas con 36 en el
`INDEX.md`. Y se reparten en tres tipos que se arreglan de forma distinta: destino que no
existe (escribir la nota o retirar el enlace), prefijo `vault-ans/` que Obsidian no resuelve
porque es la carpeta del vault y no una carpeta dentro de él (quitar el prefijo; el destino ya
existe), y placeholder de plantilla escrito como wikilink real fuera de todo fence (meterlo en
un fence). Ese reparto es la diferencia entre un número y una reparación.

**Una nota de auditoría por vault, y nada más.** Escrita en `02_Observability/audits/` de
`/ans`, `vault-builderx` y `/vcloud`, con autorización explícita por vault. No se ha creado un
stub por destino: un stub vacío no arregla el hueco, lo esconde —el enlace deja de verse roto
y la nota sigue sin existir—, y elegir entre escribir la nota y retirar el enlace es del dueño.
No se ha tocado ningún enlace. No se ha propagado ninguna tool. La nota de `/ans` **cita** a la
de v40.12 en vez de corregirla: si los recuentos no coinciden, la diferencia está en el
criterio de medida —cada tanda corrige alguno— y no necesariamente en el vault.

**El generador aprendió a no afirmar lo que no hay.** La primera versión imprimía «los tres
tipos» con un solo tipo en la tabla, y en `/vcloud` —3 enlaces en 3 notas— anunciaba «1 de los
3 (33%) salen de…» como si fuera una concentración. Es ruido con forma de dato, y en la nota
donde no hay nada que arreglar es exactamente donde cuesta la credibilidad. Ahora la
concentración solo se afirma cuando la hay.

**Lo que el contraste de la regla 7 pagó esta vez.** `frontmatter_unparseable` sale **vacío**
en los tres vaults. Las cuatro notas de `/ans` que no parseaban desde agosto las lee bien la
migración de v40.23 a `vault_lib.parse_frontmatter`, que hace BOM-strip. Es el circuito
completo funcionando: un defecto que solo aparecía en material ajeno, corregido en el dueño
canónico, verificado otra vez contra el mismo material ajeno.

**Los dos conflictos de AP-05 de `/ans` siguen abiertos, a propósito.** `host_ip` 10.10.10.45
frente a 10.10.10.50 y `pve_version` 8.4.16 frente a 9.1.1, en `proxmox-01.md` y
`proxmox-new.md`. Son datos de infraestructura real y **cuál es el bueno no lo sabe el
estándar**. Elegir uno sería inventar.

---

### v40.24 — 2026-08-14 `git: 1c07dc5`

**El campo que faltaba no se podía añadir porque no había dónde ponerlo.**

**Trece baselines, ocho copias del mismo criterio.** La capa 7 del plano llevaba desde v40.20
pidiendo un campo `objetivo` en las baselines: un número al que la deuda tiene que bajar, con
fecha y con dueño. Al ir a escribirlo apareció el problema de verdad. Hay **trece entradas de
baseline en doce ficheros**, y de los diez guards que las leen, **ocho reimplementan carga y
congelado**. Tres de esos ocho —`vault_criterios._baseline`, `vault_ciclos._baseline`,
`vault_kernel._baseline`— eran **literalmente el mismo cuerpo** con el nombre de la norma
cambiado, y sus comentarios se citaban entre sí, que es la forma que toma AP-57 cuando nadie
la mira: cada copia justificándose con la existencia de la anterior. La negativa a congelar
deuda nueva estaba reescrita ocho veces con mensajes de `recovery` distintos, y
`vault_arch.freeze()` ni siquiera tenía `--admitir-nuevos`. Los formatos tampoco coincidían:
nueve nombres distintos para la clave de la lista, el ítem string en unas y dict en otras, el
metadato como `description` / `note` / `why` según el fichero. Añadir `objetivo` a trece
ficheros con nueve formas habría sido escribir la **novena copia** del mismo criterio, en el
repo que publica la norma que lo prohíbe.

**Así que primero el dueño.** `scripts/vault_baseline.py` — núcleo, solo stdlib, **fan-out
cero**, con un test que falla si alguna vez importa una tool. Se queda con las cuatro cosas
que las ocho copias hacían cada una a su manera: cargar distinguiendo *ausente* de *corrupta*
(AP-51: leer una baseline rota como vacía estrena la deuda entera como nueva, o peor, la
congela en el `--freeze` siguiente sin que nadie la vea pasar), escribir **preservando las
claves que el módulo no entiende** —ahí viven `sites_v1_superseded` y `off_port_crossings`, y
borrarlas al reescribir sería derogar por descuido—, el contrato de metadatos, y una única
negativa `DEBT_WOULD_GROW` que **siempre lista los nuevos**. No-derogación: los `_baseline()`
locales siguen existiendo, reducidos a una línea de delegación con `superseded_by:` anotado,
porque el contrato de llamada es de ellos.

**El fallo latente que esto destapó.** `vault_excepcion_declarada`, nacido en v40.23, escribía
su baseline bajo la clave `sitios` y la leía con `vault_firma_sitio.cargar_baseline`, que lee
`sites`. Nunca dio la cara porque los doce sitios de AP-61 se corrigieron en vez de
congelarse y el fichero nació vacío: leer la clave equivocada de un fichero vacío devuelve lo
mismo que leer la correcta. El primer `--freeze` real habría devuelto **todo lo congelado como
nuevo** en la ejecución siguiente. Un desajuste de una palabra, invisible durante una versión
entera, que solo se vio al poner las trece formas una al lado de otra.

**El `objetivo`, con la precondición que la propia deuda declaraba.** Un objetivo sin quién lo
revisa es una cifra a mano más (AP-47), así que el registro no acepta un número suelto: exige
`tamano`, `fecha_limite`, `cadencia_dias` y `dueno`, y un objetivo a medias se publica como
`objetivo_invalido`, nunca como cumplido. No comprometerse no puede salir más barato que
comprometerse. Y no se han inventado trece objetivos plausibles para que la tabla se vea
completa: **solo uno se declara** —el de `excepcion-declarada-baseline.json`, cuya propia
descripción ya decía que el objetivo era seguir vacía—, las demás publican `— sin objetivo`, y
el residuo queda declarado como deuda nueva `baselines_sin_objetivo_asignado`. La **pendiente**
de cada baseline se deriva de `git log` en cada ejecución, tamaño commit a commit; escribirla
en el fichero sería afirmar sobre la historia sin que git la respalde, que es AP-53.

**Lo primero que la pendiente derivada enseñó.** `arch-baseline.json` no está encogiendo: sus
cruces van `58 → 57 → 58 → 60 → 61 → 62`. Es exactamente el dato que el campo existía para
hacer visible, y ninguna puerta lo decía porque nadie medía la serie.

**`gancho_sin_presupuesto` deja de ser informativo.** Su `why` decía literalmente que esperaba
a este mecanismo: bloquear antes de tenerlo solo habría enseñado a ampliar baselines, que es
lo contrario de lo que la norma persigue. Ahora los seis `GANCHOS_DEL_KERNEL` declaran en
`PRESUPUESTO_DE_GANCHOS` su objetivo —`permanente`, o `a_eliminar` con fecha límite—, su dueño
y su cadencia de revisión, y un **séptimo** gancho sin esa declaración falla la puerta. El
vencimiento de la revisión **no** bloquea: sale como `gancho_por_revisar`, y se deriva de
`revisado + cadencia_dias` en vez de escribirse (AP-05). Los dos registros se mantienen
separados a propósito: el motivo en prosa lo consumen tres tests y el plano.

**Un test cambió de sentido, y está escrito por qué.**
`test_los_ganchos_del_kernel_son_informativos_y_no_bloquean` fijaba la decisión contraria, y
esa decisión **era correcta cuando se tomó**. Se sustituye por cinco tests que fijan la nueva,
con la razón del cambio en el docstring en vez de un borrado silencioso: un test que se
arrastra sin que nadie explique por qué dejó de valer es la forma barata de perder el motivo.

**Y dos cifras a mano dentro del mecanismo anti-drift.** `vault_blueprint.DEUDA_DECLARADA`
decía que `vault_norms` tenía 4.257 líneas —ya eran más de cinco mil— y «9 de los 13 cruces
sin puerto», que también había cambiado. Es AP-47 cometido en el registro que publica la deuda
de AP-47. No se sustituyen por cifras nuevas, que envejecerían igual: se nombran los dos
comandos que las miden y se dejan de copiar.

**Lo que un verde aquí no dice.** El dueño garantiza la *forma* de la baseline, no su
contenido: que una deuda tenga objetivo válido no la hace bajar, y doce de las trece siguen
sin comprometerse a nada. Eso es ahora visible en la capa 6 del plano, que era el punto.

---

### v40.23 — 2026-08-14 `git: 77981b5`

**El guard caía con el dato que venía a medir, y seis lectores del frontmatter no lo estaban
leyendo.**

**AP-61, y por qué es una norma y no un parche.** `RecursionError` no hereda de
`yaml.YAMLError`. El parser de PyYAML es recursivo y el frontmatter es dato externo, así que
`x: [[[[[…` —doce caracteres de escribir— desborda la pila DENTRO de `safe_load`. Un
`except yaml.YAMLError` alrededor de esa llamada **parece** contención y no lo es: la excepción
sube entera. La asimetría es lo que la hace grave: el dato defectuoso es una nota, la caída es
el barrido completo del vault. `vault_lib.parse_frontmatter` lo había resuelto y lo dejó
escrito; lo que nadie miraba es que el mismo `try` estaba copiado en otros doce sitios y
ninguno se enteró de la corrección — AP-57 envejeciendo hacia el lado que tumba la tool.

**Doce, no cuatro.** El plan listaba cuatro sitios porque se buscaron a ojo. El barrido por AST
encontró doce: los cinco de `vault_frontmatter_heal`, los cuatro del heal de AP-46 dentro de
`vault_norms`, más `vault_foreign_check` —la tool de la regla 7, que corre contra vaults
ajenos—, `vault_fuente_unica`, `vault_validate`, `vault_migrate_docs`, `vault_onboard`,
`vault_lib` y `vault/autoria/frontmatter`. Se corrigieron los doce en vez de congelarlos, así
que la baseline de `vault_excepcion_declarada` **nace vacía**, que dice bastante más que una
deuda de doce entradas. Donde se pudo, la corrección es delegar en el dueño; donde la forma de
retorno lo impide —`vault_foreign_check` distingue tres estados y el dueño colapsa dos, que es
justo lo que AP-51 pide conservar— se nombra la excepción y se cita al dueño en un comentario.

**El guard declara lo que no ve.** Solo mira el `try` cuyo cuerpo contiene la llamada de riesgo
escrita a la vista. Un `safe_load` detrás de un helper queda fuera, y esa es la forma correcta
de escribirlo: el sesgo está declarado en el docstring —mide mejor el código que peor está
escrito— porque un guard que no publica su alcance certifica más de lo que mide.

**Los seis parsers ciegos.** Seis módulos leían el frontmatter con un regex línea a línea
(`^---
`, `split(":",1)`, `strip("\"'")`). Contrastado contra el dueño canónico sobre las 126
notas de `vault-sandbox/`, ese regex devolvía `{}` en **110**: no casa `---

` y no sobrevive
al BOM que dejan los editores de Windows, y el corpus real tiene las dos cosas. `{}` no es un
error: es la respuesta legítima de «esta nota no tiene frontmatter», y por eso la ceguera llevaba
versiones sin que ninguna puerta la viera. Además leía todo valor como texto, y `'false'` es una
cadena verdadera. Los seis delegan ya en `vault_lib.parse_frontmatter`
(`parse_frontmatter_with_body` en `vault_read`, que conserva su `.strip()` del cuerpo porque ese
contrato es suyo, no del dueño). El test de diferencia se escribió **antes** de migrar y se queda
en el repo con el regex viejo dentro, para que la comparación siga siendo ejecutable.

**La spec corrupta ya no se presenta como catálogo vacío.** `cli/registry._load_spec` respondía
`{}` a cuatro situaciones distintas, y la consecuencia no era cosmética: con la spec ilegible
`required_args` quedaba vacía, `check_required_args` dejaba de validar nada y `cli doctor` seguía
publicando `tool_spec.ok = true` — el diagnóstico decía que todo iba bien justo en el caso que
desactivaba la validación. Ahora `_leer_spec` distingue ausente de ilegible, `check_contract`
**falla cerrado** con `CONTRACT-UNREADABLE` y el doctor reporta el estado. `blame-baseline.json`
encoge de 84 a 83.

**Los acentos de las distinciones.** Los textos de `distinguido_de` que escribió v40.22 iban sin
acentuar mientras el resto del catálogo va acentuado: 55 bloques reacentuados, sin tocar nada
dentro de backticks y dejando a mano las ambiguas que la automatización no puede decidir
(`esta`/`está`, `aun así`, `cuando`/`cuándo`).

**K3 medía edad, no forma.** El propio commit de esta tanda puso roja la puerta del
kernel: `vault_lib` pasó de 9 a 10 commits y la mediana del dominio era 9. El churn es
acumulado y nunca baja, así que contra la mediana pelada cualquier módulo del núcleo acaba
cruzando el umbral **por seguir vivo** — y K3 era el único de los tres criterios sin margen
derivado. Ahora el umbral es la mediana separada por el ratio que deja ver la cola alta, y se
publica (`threshold_churn`, `threshold_churn_ratio`). El corte absoluto se descartó midiendo:
la distribución de churn no tiene escalón —su cola alta es continua, ratio 1.27—, así que
aplicarlo habría dejado la invariante sin marcar a nadie, incluidos los tres de la baseline.
Que un umbral se toque en la tanda a la que estorba es sospechoso por definición, así que el
criterio queda fijado por un test con los números del caso real y la baseline sigue con los
mismos cinco: no se resolvió nada por decreto.

**Cifras:** 19 puertas verdes, 2842 tests, 106 tools, 73 normas (61 AP).

---

### v40.22 — 2026-08-14 `git: 20744de`

**Cincuenta y siete normas no decían de qué se distinguían, y la forma honesta de saldarlo
era escribirlo, no congelarlo.**

v40.21 dejó AP-60 midiendo por norma y una baseline de 57 mudas. Esta tanda la vacía. No hay
código nuevo: hay 40 pares recíprocos de `distinguido_de`, que por C5 se instalan en las dos
direcciones y por eso saldan 57 normas con 40 textos.

**Dónde estaba la confusión.** En la categoría, casi siempre: `linking` (AP-31 arista sin
`predicate`, AP-32 predicate fuera de la ontología, AP-33 sinónimo con canónico al que
normalizar, AP-34 endpoint inexistente) y `metadata-completeness` (AP-26 `tags`, AP-27
`type`, AP-29 `status`, AP-30 CIA) fueron los racimos densos. Pero **ninguna norma necesitó
`distincion_no_aplica`**: las dos que parecían aisladas por categoría —AP-43 en `governance`,
AP-41 en `lifecycle`— tenían pareja fuera de ella (AP-43 con AP-40, AP-41 con CN-03). Es la
confirmación empírica de por qué el detector de pares por categoría de v40.21 no convergía:
la categoría agrupa por dónde se aplica la norma, no por con qué se confunde.

**Cada distinción nombra un discriminador observable, no una intención.** Presencia frente a
valor: una nota sin `status` es AP-29 y no puede ser CN-03. Dirección del desfase: AP-04 va
por delante del código, AP-08 por detrás. Sujeto medido: AP-04 mide la nota, AP-42 mide la
tool, y por eso una la ve el audit de contenido y la otra el smoke. Dirección del cruce de
frontera: AP-15 es material ajeno que entra al vault, AP-36 son side-effects que salen.
Defecto frente a patrón que lo cierra: AP-03/PAT-2, AP-02/PAT-3, AP-05/PAT-1, AP-31/PAT-6 —
saldar el anti-patrón *es* aplicar el patrón, y declararlo evita contarlos como dos hallazgos
sobre la misma nota. Y los dos extremos del mismo eje: AP-11 es la nota vacía, AP-23 la que
supera el techo de complejidad; ninguna nota puede incurrir en las dos.

`scripts/norms-distincion-baseline.json` queda con la lista **vacía y el fichero en pie**:
una deuda saldada no se borra, porque una entrada borrada no se distingue de una que nadie
volvió a mirar.

**Contraste de la regla 7, en solo lectura, sobre los cuatro vaults consumidores.** Las
cifras salen idénticas a las de v40.14 —ans 221/1709, builderx 106/1113, vcloud 3/574,
electron 0/523— con `frontmatter_unparseable` 0 en los cuatro: ninguna medida introducida
desde entonces las movió, que es lo único que este contraste puede certificar. Los dos
conflictos de AP-05 de `/ans` (`host_ip` y `pve_version` en dos notas del mismo servidor)
siguen en pie: se miden, no se reparan — el material no lo generó este repo y su dueño no lo
ha pedido. **No se propagó ninguna tool.**

### v40.21 — 2026-08-14 `git: bdcb2ac`

**El guard de distinciones entre normas cobraba por hablar y regalaba el silencio.**

La tanda salió de mirar el repo como grafo, no como lista de tools. Tres grafos: el de
imports (132 módulos, 450 aristas), el de normas↔tools y el de distinción entre normas. Los
dos primeros no dieron nada nuevo — los 87 módulos sin consumidor son entrypoints que la CLI
invoca por `subprocess`, el ciclo `vault_manifest ↔ vault_spec_memory` ya está congelado, y
la concentración en `vault_errors` (al retirarlo, 12 módulos pierden el camino al núcleo
frente a 3 del siguiente) ya la señala AP-59.

El tercero sí. **13 normas de 71 declaraban alguna distinción; 58 estaban aisladas.** Y no
por dejadez: C5 de `vault_norms_coherence` comprueba que la distinción sea recíproca
*iterando sobre `distinguido_de`*, así que quien no declara nada queda fuera de su alcance
por la forma del bucle. Declarar cuesta —AP-59 declaró tres distinciones en v40.20 y eso
costó tres ediciones recíprocas y un fallo de puerta—; callarse sale gratis y sale verde. Es
la forma exacta que el propio estándar prohíbe en `cobertura_descubierta`, cometida en el
guard que vigila el catálogo donde esa regla está escrita.

**Un detector se descartó por no converger, y queda escrito por qué.** El primer intento
emparejaba normas confundibles por categoría más tool compartida: 68 pares. Al aplicar el
corte derivado de orquestadores, **59 de los 68 eran `vault_audit`, `vault_write` y
`vault_norms` consigo mismos**, que acumulan normas por armar el informe entero, no por
dudar — la misma clase de falso positivo que ya había tumbado tres borradores en v40.10. Es
el cuarto intento fallido de detectar solapamiento semántico entre normas, y sigue siendo un
problema abierto.

Así que **AP-60** y C7 miden lo que sí es decidible sin interpretar: no qué dos normas se
solapan, sino si la norma dijo algo alguna vez. Dos salidas honestas —`distinguido_de` con
contenido, o `distincion_no_aplica` con motivo escrito— y ninguna tercera: el silencio cuenta
como deuda. Baseline `norms-distincion-baseline.json` con las 57 de hoy, solo encoge, y una
norma nueva no se congela: se le escribe la distinción.

**Sin puerta nueva.** C7 vive dentro de `vault_norms_coherence`, que la puerta 14 ya ejecuta.
Sacarlo a una tool aparte habría puesto un segundo dueño sobre el catálogo de normas, que es
AP-57 cometido para ganar una casilla en la tabla de puertas.

Lo que verde no prueba, dicho en la norma: que las distinciones declaradas sean correctas.
C7 mide que la pregunta se contestó, no que la respuesta sea buena.

### v40.20 — 2026-08-14 `git: d899e73`

**El núcleo era una lista y nadie la había contrastado.**

Diecisiete puertas, y **unas diez de ellas existen solo para reconciliar declaraciones
duplicadas**. Cada vez que un dato apareció en dos sitios la respuesta fue una puerta que
los compara — decisión correcta cada vez, pero diecisiete veces seguidas la suma es una
arquitectura, y el coste de un incremento crece con la historia del repo. v40.19 fue el
aviso: la CI listaba seis puertas a mano y once no se ejecutaban en ningún PR.

Esta versión es el primero de cinco movimientos, y empieza por el kernel porque es el único
que **no mueve nada y aun así cambia lo que sabemos**.

**El síntoma.** `vault_arch.CONTEXTS['kernel']['modulos']` era una enumeración de quince
nombres escrita a mano. Decía cuál es el núcleo del repo, y sobre ella se apoyaba el guard
de fronteras entre contextos acotados —qué cruces son legítimos, qué dependencias están
exentas—. Nada la comparaba con nada. Si la lista estaba mal, el verde seguía siendo
correcto **respecto a un mapa equivocado**, que es la peor clase de verde: no se distingue
del bueno leyendo el resultado.

**Dos hipótesis propias, falsas, corregidas antes de escribir código.** Al medir para la
tanda se cayeron las dos afirmaciones más llamativas de la propuesta inicial. Que el kernel
tenía seis fugas hacia arriba sin detectar: **falso** — son exactamente los seis
`GANCHOS_DEL_KERNEL`, cada uno con su motivo escrito, y `dependencias_del_kernel()` devuelve
`[]`. K1 ya estaba medida y verde. Y que `vault_norms` era el núcleo real oculto: **también
falso** — fan-in 26, no 113; los cuatro de cabecera estaban bien elegidos. Quedan escritas
porque una propuesta que solo publica sus aciertos enseña a no medir.

**Lo que sí quedó en pie, y es lo que se arregla.** La pertenencia al kernel era una
afirmación sin contraste. **AP-59** la convierte en un dato derivado, y `vault_kernel`
(puerta 18) mide tres invariantes: **K1** el núcleo no depende del dominio, **K2** fan-in
alto y fan-out bajo, **K3** el núcleo se mueve menos que lo que sostiene.

**K1 no se reimplementa, y esa es la mitad del diseño.** Una tool que mide la pureza del
núcleo con su propio criterio se certifica a sí misma: sería AP-44 cometido exactamente
donde existe para detectarlo. K1 se delega en `vault_arch.dependencias_del_kernel()`, y un
test falla si `vault_kernel` llega a importar `ast`. K1 además es **bloqueante y no
baselinable**: si el núcleo pasa a depender del dominio dejó de ser núcleo, y una baseline
que se lo tragase convertiría la frontera en una sugerencia.

**Los umbrales se derivan del escalón.** La distribución de fan-in tiene un corte limpio
(113, 83, 60 ‖ 27, 26, 20, …) y la de fan-out del kernel también (11 ‖ 5, 4, 2, …). El
umbral es el valor por encima de la mayor caída relativa y se publica en el envelope con su
ratio en cada ejecución. Un literal ahí sería **AP-47 dentro de AP-59**. La consecuencia se
asume: el umbral puede oscilar, y por eso la baseline congela la **pertenencia** y nunca el
umbral.

**Con la lista bien elegida, aparecieron tres.** `vault_log_error` está declarado núcleo con
**fan-in 0** —ningún consumidor—; `vault_io` tiene **fan-out 11** y 30 commits; y
`vault_errors` 14, sobre una mediana de dominio de 9. Ninguno estaba roto. Ninguno se había
visto, porque nadie miraba.

**La precondición era otro AP-57 que la norma no podía ver.** Trece módulos de este repo
parseaban imports por su cuenta, y **los dos principales no coincidían**:
`vault_arch._importaciones` filtra por el prefijo `vault_` e ignora los relativos;
`vault_ciclos._grafo` filtra por pertenencia a `scripts/*.py` y los cuenta. Dos dueños del
mismo criterio, y `vault_criterios` no podía verlo porque solo mide módulos que nombran
`*.md`. El criterio más básico de todo el análisis estructural del repo estaba escrito dos
veces y sin dueño.

`vault_grafo_import` es ahora ese dueño: kernel, **fan-out cero, solo stdlib** — un dueño de
criterio que importa a sus consumidores no es un dueño, es un nudo, y cerraría el ciclo que
AP-58 mide. **Las dos proyecciones se conservan con nombre y no se funden**: `PREFIJO_VAULT`
y `MODULOS_LOCALES`, con sus diferencias documentadas en un solo punto del código.
Unificarlas cambiaría los cruces de `vault_arch` y las aristas de `vault_ciclos` a la vez,
estrenando deuda en dos baselines por un refactor que no arregla nada; queda declarado como
decisión aparte. Un test fija que las dos siguen siendo distintas, y otro que ninguno de los
dos llamadores ha vuelto a parsear por su cuenta — mirando el **cuerpo de la función** y no
el módulo, porque `vault_arch` usa `ast` legítimamente para otras medidas.

**Sin historia de git, `desconocido` — nunca `0`.** En CI es el caso normal:
`actions/checkout@v4` clona a profundidad 1, y un cero fabricado daría K3 verde para todo el
mundo, verde respecto a una historia que no se llegó a leer (AP-51). Y el churn se pide en
**una sola pasada** de `git log`, no una por módulo: preguntar fichero a fichero costaba 130
subprocesos y 14 s, más de la mitad de lo que tarda la tanda entera de puertas.

**`--trace` responde la pregunta que antes no se podía formular.** Camino más corto de
cualquier módulo hasta el núcleo, con profundidad y con las fugas del camino: *si toco esto,
qué se cae*.

**Lo que esta versión declara y no ejecuta.** Los otros cuatro movimientos entran en la capa
7 del plano con nombre y motivo: baselines con `objetivo` y pendiente publicada, partir
`vault_norms` (4.257 líneas, fan-out 10, 9 de los 13 cruces sin puerto), la norma como
paquete, y el kernel del vault. Y `CLAUDE.md` deja de decir «cinco guards llevan baseline»
cuando ya eran diez: el documento que explica el mecanismo anti-drift había driftado, así
que la línea pasa a apuntar al registro en vez de llevar la cifra.

**Los seis ganchos del kernel se publican como informativos y no bloquean.** El hallazgo
`gancho_sin_presupuesto` apunta a un mecanismo que todavía no existe, y bloquear con él solo
enseñaría a ampliar baselines — lo contrario de lo que la norma persigue.

**Estado:** 18 puertas, AP-59 con baseline de **5 hallazgos** que solo puede encoger, y
`vault_arch` y `vault_ciclos` dando exactamente los mismos números que antes de la
extracción.

---

### v40.19 — 2026-08-14 `git: 430c2f2`

**La norma que parecía cubierta y no miraba a un lado.**

v40.18 cerró un criterio escrito cuatro veces a través de la frontera Python↔JavaScript.
Al cerrarlo quedó dicho, y sin arreglar, lo incómodo: **AP-57 existe exactamente para
eso y no pudo verlo**, porque `vault_criterios` solo leía `scripts/*.py`. Una norma sin
detector es una deuda declarada. Una norma con detector y un lado ciego que nadie
publica es peor: parece cubierta, y por eso nadie vuelve a mirar.

**Qué crea la frontera.** Un `.mjs`, un workflow de CI o un `Makefile` no pueden
importar un registro Python. Esa imposibilidad es la frontera, y es también la que da
la exención: al otro lado no se importa al dueño —no se puede—, se **lee la pasarela**,
el artefacto derivado que lleva el criterio. Nombrar la constante no es el delito;
decidirla por cuenta propia sí. El servidor MCP nombra cinco variables de entorno y no
es una copia: lee `env-table.json`.

**El registro.** `vault_criterios.FRONTERAS` declara cada frontera con tres cosas que ya
tienen dueño en otro sitio y no se redefinen ahí: la **zona** (clave de
`vault_arch.CONTEXTS`), la **norma** (código de `vault_norms`) y la **pasarela**. El
guard comprueba que las tres existen — el detector de criterios copiados no puede
permitirse inventarse los suyos. Cuatro fronteras: Node, CI, Make, PowerShell. La última
hoy no nombra nada del registro y se declara igual, para que el día que alguien le añada
una variable entre medida en vez de entrar invisible.

**Lo que midió al nacer, que no era hipotético.** La CI listaba a mano **seis** puertas
de las **diecisiete** del registro. Once no se ejecutaban en ningún PR: changelog,
arquitectura, servicio, blueprint, norms_coherence, criterios, fuente_unica, ciclos entre
ellas. Y `make check` —lo que ejecuta quien no ha leído `CLAUDE.md`— no ejecutaba
ninguna. Nada estaba roto y nada había divergido: la lista escrita a mano simplemente se
quedó quieta mientras el registro crecía. **Una copia a través de una frontera no diverge
de golpe; se atrasa**, que es bastante más difícil de ver. Los dos preguntan ahora al
registro, así que una puerta nueva entra sola el día que entra en `PUERTAS`.

**El alcance se declara, no se supone.** Un ejecutable de otro lenguaje que no cae en
ninguna zona declarada sale como `frontera_no_declarada`. No es una copia: es un sitio
donde una copia no se vería, y vale lo mismo. Es el cero fabricado que AP-58 destapó en
los ciclos, un piso más arriba. Las exclusiones se listan una a una y con motivo —una
exclusión por patrón se traga lo que venga después.

**Lo que sigue sin ver, dicho aquí y no en un campo vacío:** un `.mjs` que reimplemente
la decisión sin escribir ninguna constante. La detección sigue siendo sintáctica a los
dos lados de la frontera.

Dieciséis tests en `tests/test_criterios_fronteras.py`. Los que deciden son los tres
mutantes: un `.mjs` que nombra una tool nativa sin leer el catálogo, una CI que vuelve a
listar puertas a mano, y un `.sh` en una zona que nadie declaró.

---

### v40.18 — 2026-08-13 `git: 1286e49`

**El mismo criterio escrito cinco veces, y por qué ningún guard lo veía.**

Qué tools no tienen script Python y se resuelven en el servidor MCP es un
criterio de despacho: decide qué código se ejecuta cuando un agente llama. Estaba
declarado en `cli/registry.py`, otra vez como literal en `vault-mcp-server.mjs`,
una tercera dentro de `check_contracts` con su propia regex sobre el `.mjs`, y
una cuarta en el test de AP-48 con otra regex distinta. Cuatro lugares que tenían
que coincidir y nada que lo comprobara.

Coincidían hoy. No es un mérito: el propio comentario del `.mjs` registra la vez
que no coincidieron —siete tools con backend nativo y `.py` a la vez— y lo llama
AP-05 en el camino de ejecución. El efecto entonces fue que `vault_graph` por MCP
devolvía `ok: true` sin un solo `writeFile`, mientras `vault_smoke` recorría el
catálogo ejecutando el `.py` que el agente no toca. Las dos cosas verdes, el
índice desfasado.

**Por qué no lo veía nadie.** `vault_criterios` (AP-57) existe justo para esto:
ningún módulo reescribe un criterio que ya tiene dueño canónico. Pero solo lee
módulos Python. Un criterio copiado al otro lado de una frontera de lenguaje cae
fuera de su alcance, y ese hueco no estaba declarado en ninguna parte — lo cual
es peor que una norma sin detector, porque la norma parecía cubierta.

**El arreglo.** El dueño es `vault_mcp_catalog.NATIVE_JS_TOOLS`. Se emite como
`js_native_tools` en `tools-catalog.json`; `cli/registry.py` lo importa,
`loadCatalog()` lo inyecta en el servidor, y `check_contracts` y el test de AP-48
pasan a preguntar al mismo lector en vez de traer regex propia. El literal del
`.mjs` sobrevive como respaldo para un catálogo ausente — pero `--check` lo
contrasta también, porque un respaldo que nadie compara vuelve a ser la segunda
declaración: bastaría con que el catálogo no cargara para que las dos fronteras
despachasen distinto.

**La prueba de que eran copias y no vistas.** Para que el catálogo pueda
sobreescribirlo, `const JS_NATIVE_TOOLS` tuvo que pasar a `let`. Ese cambio de
cuatro caracteres rompió en el acto los dos lectores con regex propia: uno falló
la puerta de contratos, el otro cayó en su propio `assert`. Una vista no se rompe
porque el original cambie de palabra clave.

Once tests nuevos en `tests/test_js_native_frontera.py`. El que decide si esto
sirve de algo es el par de mutantes: divergir Python del JSON, y divergir el
`.mjs` de Python. Los tres pueden coincidir por casualidad; lo que hay que probar
es que **dejar de coincidir se ve**.

---

### v40.17 — 2026-08-13 `git: 6a6c311`

**El cero que estaba fabricado, y la inversión de dependencia que lo redujo.**

Este repositorio declaraba cero ciclos de importación. Era verdad: leyendo los
`import` de nivel de módulo no hay ninguno. El cero lo fabricaban **92 imports
diferidos repartidos en 40 módulos** — mover un import dentro de una función es
el rompe-ciclos manual, y aplicado 92 veces deja de ser una excepción para
convertirse en la arquitectura, tomada sin decidirla.

Contando esas aristas aparece lo que había: un componente fuertemente conexo de
**14 módulos** que contiene el núcleo entero. Ese componente es el que hacía que
`vault_errors_trace` —un escritor de trazas de bajo nivel— importase `vault_io`
completo para tres símbolos, y el que obliga a `cli/runner.py` a aislar cada tool
en un subproceso para que dos raíces no se contaminen. El daño no es el arranque:
es que **la dirección de la dependencia deja de ser una decisión revisable**,
porque un ciclo escondido no se discute en revisión — no aparece en ninguna medida.

**Ni fachada ni contenedor de DI.** Las dos se consideraron y las dos se midieron
antes de descartarlas. Una fachada añade un nodo con fan-out 103 y borra **cero**
aristas del componente: desacopla al consumidor, no al núcleo, y ya había dos. Un
contenedor empuja el binding más hacia el runtime, que es exactamente la forma que
AP-49 penaliza. Lo que el grafo pedía era la D de SOLID sin ceremonia: hojas y
parámetros explícitos.

**El corte, por la costura mecanismo/política.** `atomic_write_text` era un
mecanismo de tres pasos —temporal, fsync, `os.replace`— envuelto en seis políticas:
escaneo de secretos, guardas de traversal y nombre reservado, verificación de
frontmatter, saneado de codificación, ledger AP-37 e índices automáticos. Salen tres
hojas: `vault_raiz` (subsistema de raíz y reanclaje), `vault_fs` (mecanismo y locks,
con `escritura_atomica(path, text, guardas=(...))`) y `vault_ledger` (el contador
AP-37). `vault_io` **reexporta cada símbolo sin cambiar una firma**, así que ninguno
de los ~89 módulos dependientes se toca — no-derogación aplicada al refactor. El
trace pasa a pedir `escritura_atomica(tf, text, guardas=(guarda_secretos,))`: conserva
el escaneo, deja fuera lo que arrastraba el ciclo. Componente: 15 → 14.

**AP-58 y la puerta 17.** `vault_ciclos` calcula los componentes **contando las
aristas diferidas**, que es la única forma de que la pregunta se pueda formular. La
deuda congelada son **30 de 92**: solo los diferidos cuyo destino puede volver al
origen. Los otros 62 se difieren por coste de arranque o dependencia opcional y se
publican como `deferred_benign` sin congelarse — congelar las 92 daba un número
mayor y una señal peor, porque una baseline llena de aristas benignas es una
baseline que nadie revisa.

**Y el defecto que salió de verificar el propio cierre.** Al comprobar la
afirmación «el bucle no puede reaparecer» reintroduciendo el bucle a propósito, el
test de AST mordió en los tres mutantes — pero el test **de comportamiento**, el que
dice medir la cascada en vez de leerla, **pasó en verde con el bucle dentro**.
Alimentaba `{"tool": "prueba", "ok": True}`: JSON impecable del que
`sanitize_content` no saca ni un fix, y sin fix no hay `log_encoding_fixes`, sin eso
no hay `log_trace` y no hay cascada que contar. Medía con una entrada incapaz de
exhibir el fallo: **AP-44 cometido dentro de la prueba que existe para cazarlo**,
latente desde v40.7. Con comillas tipográficas, NBSP y guion largo —verificado
ejecutando `sanitize_content`, no supuesto—: 5 trazas, **960 escrituras**.

`vault_norms_coherence` también corrigió a quien lo escribía: rechazó AP-58 porque
la distinción con AP-49 y AP-54 era **unilateral**, y quien leyera aquellas no vería
la diferencia. La recíproca es ahora obligatoria en las tres.

**Estado:** 2736 tests, 17 puertas, AP-58 con baseline de **30 aristas** que solo
puede encoger.

---
### v40.16 — 2026-08-13 `git: 033adf2`

**Cinco defectos que un QA externo vio desde fuera y ninguna puerta veía desde
dentro, y el checklist que llevaba dieciséis versiones copiándose a sí mismo.**

Todos tienen la misma forma, y es la que este estándar ya conoce: **la medida
estaba verde y verde no significaba lo que decía.** Ninguno lo destapó una
puerta; los destapó mirar el repo con el criterio de quien lo consume.

**El write path presentaba el fallo como resultado.** `vault_ingest` extraía
wikilinks del texto crudo —así que un ejemplo dentro de un fence entraba en el
grafo—, escribía `agent:` y `ingest_origin:` sin pasar por `yaml_scalar`
(AP-56), y una escritura fallida se perdía sin aparecer en el envelope: el
consumidor recibía `ok: true` con la nota ausente. Ahora hay `failed` y `ok`
sale de él. `vault_graph_fix` aplicaba un informe sin comprobar que el fichero
no hubiera cambiado desde que se midió: se añade `source_sha` por nota y un
`STALE_REPORT` que se niega a escribir sobre otra versión.
`vault_frontmatter_heal` y `vault_section_index` responden a un `file_lock`
fallido omitiendo la escritura, no escribiendo igual (AP-54).

**AP-21 rechazaba la nota que documenta AP-21.** El regex del wikilink anclado
a ruta corría sobre el texto crudo en `vault_write` y en `cli/safety.py`, así
que una nota que **enseña** la sintaxis mala dentro de un fence —que es como la
escribe este manifiesto— no se podía guardar. AP-21 es una medida de resolución
de enlaces, no de seguridad, y por eso es la única de `scan_content` que se
recorta: las demás siguen mirando el crudo, porque un carácter invisible dentro
de un fence sigue siendo un carácter invisible.

**La capacidad consulta → contexto era inalcanzable por MCP.**
`vault_query_parse` y `vault_context_pack` tomaban la pregunta como posicional;
el catálogo publica parámetros por nombre de flag, así que `query` no aparecía
en el `inputSchema` y el servidor invocaba con `--query`, que argparse
rechazaba. `--check-params` medía `publicado ⊆ argparse`, la única dirección
que no ve este caso: no sobraba nada, faltaba todo. Se añade la forma nombrada
conservando la posicional (no-derogación) y una medida nueva de posicionales
obligatorios. `scripts/README.md` publicaba además diecinueve comandos con
flags que su tool no acepta, invisibles porque `RE_COMANDO` exigía el prefijo
`scripts/` que ese documento no usa.

**Tres guards medían menos de lo que decían.** La capa 4 del plano daba una
norma por cubierta si algún fichero de `tests/` contenía su código **en
cualquier sitio** —un docstring que la citaba de pasada bastaba—, y como esa
baseline solo encoge, la certificación falsa era irreversible: 22 de 69 normas
estaban cubiertas por mención. Ahora el código tiene que aparecer en el cuerpo
de una función `test_*`, y el límite queda dicho (sigue siendo sintáctico).
Destapó AP-03, AP-17 y AP-30 sin ningún test que tocara su detector: se les
escribe, no se congelan. `_BASELINES` listaba seis de las nueve baselines del
repo, así que tres deudas congeladas —AP-57, C2 de AP-55 y el contrato de
campos— no aparecían en el plano; se añaden, y una puerta falla si vuelve a
faltar alguna. C2 de AP-55 buscaba la norma en el fichero entero cuando su
propia baseline dice desde v40.11 que la cabecera del módulo no vale: se cierra
ahora porque hoy no cambia ningún veredicto, que es cuando cerrar sale gratis.

**El checklist de puertas deja de escribirse a mano.** `CLAUDE.md` tenía
dieciséis párrafos —135 líneas— describiendo lo que `vault_gate.PUERTAS` ya
declara en `mide` y `fix`. Es AP-05 cometido en el documento que instruye al
agente, y `--check-doc` no lo veía porque solo comprobaba que el nombre del
script apareciera. Ahora el bloque lo genera `--fix-doc` desde el registro y
`--check-doc` compara literalmente. El **porqué** de cada puerta no se deriva y
sigue en el docstring de su tool; lo que no se deriva de ninguna parte quedó en
una sección nueva, «Cuatro cosas que el registro no puede decirte».

**Una norma que declara su hueco deja de contar como deuda nueva.** AP-04
apareció como descubierta el día que la cobertura por mención dejó de valer, y
declararse honestamente no puede salir más caro que callarse: `cobertura_
descubierta` se descuenta de la capa 4, que ya la publica en su propia columna.

`vault_criterios` publica por fin su alcance real —`modules_measured: 31` de
125 escaneados—, porque una precondición que no se ve no se discute.

---

### v40.15 — 2026-08-12 `git: 057cce1`

**La última norma `critical` sin detector, y por qué el problema entero no
había que resolverlo.**

AP-05 —el mismo dato con valores distintos en varias notas— es `critical` desde
v19 y fue la última que quedaba descubierta. El motivo estaba escrito en su
`cobertura_descubierta` y era cierto: decidir qué es «el mismo dato» sin
embeddings es un problema de diseño abierto. Diecisiete módulos citaban AP-05
en un comentario, al explicar por qué **no** copiaban un dato, y citar no es
detectar.

Sigue siendo cierto **en general**. Lo que desbloquea la medida es que no hace
falta resolverlo en general para medir lo que hace daño. Un dato **tipado** —una
IP, una URL, un puerto, un semver— no se reconoce por parecido: se compara por
igualdad. Y su identidad no hay que adivinarla, porque está escrita al lado en
forma de clave. `host_ip: 10.10.10.45` en una nota y `host_ip: 10.10.10.50` en
otra del mismo ámbito es AP-05 sin ninguna semántica de por medio.

`vault_fuente_unica` (puerta 16) mide eso y **declara el resto en vez de darlo
por cubierto**: el catálogo pasa de `cobertura_descubierta` a
`cobertura_parcial`. Fuera quedan la divergencia en prosa, la de valores sin
tipo y la del sinónimo (`ip:` frente a `direccion_ip:`). Verde no prueba que el
vault tenga una sola fuente de verdad; prueba que no hay divergencia de la clase
que se puede decidir sin interpretar. La distinción no es un matiz: una medida
parcial presentada como total es peor que ninguna, porque el verde se lee como
garantía.

**El ejemplo del manifiesto no era hipotético.** La sección de AP-05 ilustra la
norma con `10.10.10.45` frente a `10.10.10.50` desde v19. El contraste de la
regla 7 —vault ajeno, solo lectura— devolvió exactamente eso: `host_ip`
divergente entre dos notas del mismo servidor, y `pve_version` entre `9.1.1` y
`8.4.16` en el mismo par. Diecisiete versiones describiendo el defecto con el
número correcto y sin nada que lo mirase. El vault de control salió en cero, que
es lo que hace creíble el hallazgo.

Tres cosas de método que esta tanda dejó por escrito:

- **Los patrones tipados viven en `vault_regex`, no en el detector.** Es su dueño
  (AP-50). Escribir el detector de una norma cometiendo otra habría sido empezar
  torcido.
- **La tool acabó en `Salud del Vault`, no en `Normas`.** El primer intento la
  metió en el meta-toolkit, que por definición no toca las notas de nadie —y
  esta las lee. Lo cazó `vault_arch`: la clasificación equivocada aparecía como
  un cruce de frontera nuevo. La respuesta correcta era mover la tool, no
  ampliar la baseline.
- **El «solo 4 tools aceptan `--root`» de la regla 1 ya era falso.** Había un
  quinto —`vault_foreign_check`— desde que existe la regla 7. Son dos conjuntos
  distintos: las que escriben en el vault señalado y las que miden uno ajeno en
  solo lectura. La cifra a mano estaba mal antes de esta tanda y se corrige aquí.

20 tests nuevos. Los primeros que se escribieron no fijan lo que la tool ve,
sino lo que declara que no ve.

### v40.14 — 2026-08-12 `git: d3d2762`

**El aviso que se ignoraba porque mentía en las dos direcciones a la vez.**

Los 221 enlaces muertos de `/ans` no se acumularon a pesar de la validación:
se acumularon **por** ella. `vault_write._collect_ghost_links` es el aviso de
SP-02 en el único momento en que arreglar un enlace es barato —cuando se
escribe—, y tenía los cuatro defectos de v40.12 a la vez, con los dos signos
del error simultáneamente:

- Resolvía por **basename**, así que `[[otra/ct105]]` pasaba si existía
  cualquier `ct105.md`. Falso negativo, y el sentido peligroso: sale **verde**
  justo donde Obsidian pinta el enlace roto.
- Trataba `.history` como única instantánea, en vez de preguntar a
  `vault_io.is_snapshot_path`.
- **No miraba `aliases:`**, que es la mitad de cómo Obsidian resuelve. Falso
  positivo puro: avisaba del enlace bueno.
- Contaba wikilinks dentro de un fence, que Obsidian no resuelve: los enseña.

Los dos sentidos se sostienen. El ruido de los falsos positivos enseña al
operador a ignorar el aviso, y lo hace justo cuando el aviso está dejando
escapar lo que sí importa. Un aviso que miente en una dirección se corrige; uno
que miente en las dos se desactiva solo, sin que nadie lo decida.

Cerrarlo pedía promover dos criterios más a `vault_lib`, que es AP-57 aplicado:
`resolver_destino_wikilink` (quitar alias y ancla, resolver la relativa contra
la carpeta de la nota) vivía privado en `vault_foreign_check._resolver`, e
`indice_de_destinos` no vivía en ninguna parte —cada tool se hacía la suya, y
cada una se dejaba una de las dos mitades—. Sin `desde`, una ruta relativa se
devuelve sin resolver: **no saber no es lo mismo que resolver a la raíz**.

Y una nota sobre el límite de AP-57, escrita porque el intento se hizo y falló.
Los dos criterios nuevos **no** entran en el registro de `vault_criterios`: sus
constantes distintivas serían `"|"`, `"#"` y `"aliases"`, que media docena de
módulos escribe por motivos legítimos. Registrarlos daba 10 hallazgos, todos
falsos, y congelarlos habría sido comprar el verde con ruido — lo mismo que la
precondición del `"*.md"` existe para evitar. Tienen dueño y sus consumidores lo
importan; lo que no tienen es forma sintáctica de vigilarlo. Decirlo es más
honesto que fingir una señal que no distingue.

La baseline de AP-57 encogió sola al arreglar la validación: `vault_write` deja
de reimplementar qué es una instantánea. De 10 sitios a 9.

---

### v40.13 — 2026-08-12 `git: 60dc4e6`

**Cuatro parches con la misma forma son una norma que falta.**

v40.12 cerró cuatro defectos de `vault_foreign_check` en una sola tanda y los
dio por cerrados. Eran cuatro correcciones puntuales, y la regla 4 dice qué
pasa con esas: se vuelven a romper. Lo que las cuatro compartían no era el
fichero — era la forma. En los cuatro casos **el registro canónico existía y la
tool no lo consultaba**: `vault_io` sabe qué es una instantánea, `vault_audit`
sabe qué es documentación del estándar, `vault_lib` sabe qué es código y no un
enlace. Alguien volvió a decidirlo por su cuenta, tres veces, en la misma tool.

**AP-57** es esa norma. AP-50 ya cubría la decisión duplicada, pero mirando
**datos**: un vocabulario, un default de entorno, un patrón regex. Dos copias
de un dato divergen y se ve al compararlas, porque hay algo que leer. Un
criterio no: vive dentro de una condición, no hay dos listas que enfrentar, y
la divergencia solo se manifiesta años después por el resultado equivocado.

`vault_criterios` (puerta 15) lo detecta por la constante distintiva del dueño
—`".history"`, el nombre del manifiesto, la valla del fence— en los módulos que
clasifican notas. **El límite se declara antes de que nadie se apoye en él:**
no hay forma general de decidir si dos funciones calculan lo mismo, así que la
detección es sintáctica y un módulo puede reimplementar un criterio sin repetir
ninguna constante. Verde aquí no significa que no haya copias; significa que no
hay copias de la forma que sabemos reconocer. Es lo que da un linter, y es
preferible a no mirar.

**Lo que encontró el primer día, y por qué era peor que una métrica inflada.**
`vault_graph_fix` llevaba su propio `skip_set` de instantáneas, ya divergido de
`vault_io.SNAPSHOT_DIRS`. Esa tool **escribe**. La divergencia no inflaba un
número: reparaba dentro de una instantánea congelada, que es precisamente
dejar de serlo.

Mirando esa tool con el criterio nuevo salieron dos más, ambos de escritura:

- **Reescribía wikilinks dentro de un fence.** Obsidian no los resuelve, los
  enseña. Medir sin excluirlos infla un número; escribir sin excluirlos
  corrompe el ejemplo de la nota que documenta la convención.
- **Despojaba la carpeta de `[[carpeta/nota]]` a ciegas.** Es el error de
  basename de v40.12 con el signo contrario: allí un enlace roto salía verde,
  aquí un enlace bueno se vuelve ambiguo. Con dos `ct105.md` en carpetas
  distintas, quitar la carpeta borra la única desambiguación que la nota
  llevaba escrita. Ahora solo despoja cuando quitarlo no pierde información
  —el destino con carpeta no existe **y** el basename es único—, y sin índice
  no toca nada: no saber es motivo para no escribir, no para escribir igual.

**Y uno latente que salió al escribir el test.** `emit_error` **construye** el
envelope; no imprime ni devuelve un exit code. Devolverlo desde `main` hacía
que `wrap_main` lo tomara por un retorno inesperado y publicara
`UNEXPECTED_ERROR`: el consumidor recibía «fallo interno» donde el fallo era
suyo y tenía arreglo escrito. Estaba en `vault_frontmatter_heal` desde v40.12 y
en `vault_criterios` desde su primera línea, y ninguna prueba había pisado esa
rama. Ahora las dos la tienen.

**Estado:** 2608 tests, 15 puertas, AP-57 con baseline de **10 copias
preexistentes** que solo puede encoger. Ninguna se salda ampliándola.

### v40.12 — 2026-08-12 `git: fedfbd4`

**El dato que parece estar y no está.**

v40.2 arregló la prevención: `yaml_scalar` escapa el valor antes de escribirlo,
así que un `title: Overview: demo` ya no sale de este toolkit. Lo que nunca se
arregló es lo que ya estaba en disco, y nadie lo notó porque la mitad
preventiva se sintió como el arreglo entero.

El contraste de regla 7 contra los cuatro vaults consumidores encontró **doce
notas** con bloque `---` que `yaml.safe_load` rechaza. Para el consumidor esas
notas no tienen frontmatter: ni id, ni tags, ni tipo, ni estado. **No es
AP-28**, que es la nota que nunca tuvo bloque — aquí el bloque está, se ve al
abrir el fichero, y por eso nadie lo revisa.

Dos causas, y la segunda es la que explica los meses de retraso:

- ocho por el `: ` sin escapar que v40.2 dejó de producir pero no reparó;
- cuatro porque **el bloque no cierra**. El parser se traga la nota entera y
  revienta cientos de líneas más abajo, en un bloque de código o en una tabla,
  así que su mensaje señala el sitio donde explotó y no el sitio donde está el
  fallo.

**`vault_frontmatter_heal`** (grupo 33, junto a `vault_fix_brackets`) repara
las dos y se niega al resto: completar un YAML truncado es inventar dato, que
es peor que el hueco. Su única garantía es la del consumidor y no la suya
(AP-44): tras reparar, `yaml.safe_load` devuelve un dict **y ninguna clave que
ya se leía cambia de valor**; si no, el fichero no se escribe.

**El límite se declara en vez de taparse.** Si el bloque no cierra y el fichero
no tiene ningún otro `---`, no hay bloque que partir y la nota es
indistinguible de una sin frontmatter. Esas no se cuentan, y hay test que lo
fija — una heurística que adivinara dónde acaba el bloque estaría inventándose
dónde empieza la nota.

**AP-56 se distingue de AP-28 en las dos direcciones.** La reparación es
opuesta —AP-28 pide escribir el frontmatter, AP-56 pide arreglar el que ya
está, y escribir uno encima perdería lo escrito—, así que declararlo solo en
AP-56 dejaba ciego a quien leyera AP-28.

**Y tres defectos más en `vault_foreign_check`, los tres con la misma forma:**
existía un registro canónico y esta tool no lo consultaba. Instantáneas
congeladas contadas como notas del vault (`vault_io.is_snapshot_path`).
Wikilinks dentro de un fence contados como enlaces rotos
(`vault_lib.strip_code_blocks`): 87 de 301 en `/ans`, y solo visibles **después**
de excluir la documentación del estándar, porque las notas del propio vault que
documentan su convención citan la misma sintaxis de ejemplo. Y destinos con
carpeta resueltos tirando la carpeta: `[[containers/ct105]]` se daba por bueno
si existía cualquier `ct105.md`, que es el sentido de error peligroso — la
medida sale verde justo donde el consumidor pinta el enlace roto.

Medido en los cuatro vaults consumidores, con el heal aplicado y los 60 alias
que faltaban escritos en el destino:

| vault | rotos antes | rotos después | frontmatter ilegible |
|---|---|---|---|
| `/ans` | 545 / 2216 | 221 / 1709 | 7 → 0 |
| `/builderx` | 158 / 1115 | 106 / 1113 | 1 → 0 |
| `/vcloud` | 4 / 575 | 3 / 574 | 0 |
| `/electron` | 175 / 719 | 0 / 523 | 4 → 0 |

Lo que queda **no se ha reparado a propósito**: 322 destinos que no existen,
161 de ellos en dos ficheros índice. Crear una nota vacía por cada uno no
arregla el hueco, lo esconde — el enlace deja de verse roto y la nota sigue sin
existir. Cada vault recibe en su lugar una nota de auditoría con el reparto.

### v40.11 — 2026-08-12 `git: 2f80326`

**Una deuda se salda leyendo el código, no buscándolo.**

v40.10 congeló 47 afirmaciones de cobertura sin traza: entradas de
`tools_enforcing` / `tools_detecting` cuyo módulo nombrado no menciona la norma
en ninguna parte. La baseline decía cómo se saldan —nombrando la norma donde se
aplica, o retirando la cobertura— y esta versión la lleva a `claims: []`.

Al triarlas apareció lo que el conteo no dejaba ver: **la mayoría no eran
coberturas falsas sino mal atribuidas.** AP-27, AP-28 y AP-30 declaraban
`vault_validate` o `vault_quality_check` como detector teniendo entrada propia,
con nombre y peso, en `vault_audit.PENALIZACIONES`. El catálogo no mentía sobre
*si* la norma se aplica; mentía sobre *quién*.

**El grep sirve para descartar, nunca para confirmar.** Cerrar una afirmación
porque el grep encuentra el código en otro módulo sería saldar la deuda con el
criterio del propio guard: AP-44 por cuarta vez, y cometido justo en la tool que
existe para detectarlo. El contraejemplo estaba en el dato — `vault_audit` emite
`"norm": "CN-01"` sobre un hallazgo de *scaffold*, que es una etiqueta
equivocada. Confirmar por grep habría «resuelto» CN-01 reatribuyéndosela. Cada
claim se resolvió leyendo la función que dice cumplirla, y las anotaciones fueron
**a la función**, no a la cabecera del módulo: una mención de cabecera pasa la
medida sin llevar a nadie al sitio.

**Dos campos nuevos, porque faltaba vocabulario.** `tools_del_patron` para los
`recommended`: un PAT-x no se detecta, se sigue, y sus ocho afirmaciones eran un
error de categoría contado como deuda. Y `cobertura_descubierta: "<motivo>"`, la
única forma de que un campo requerido quede vacío — no una exención, sino el
único sitio donde la ausencia de detector se ve al leer la norma en vez de
deducirse de un `[]`. El guard muerde también al revés: declararse descubierta y
a la vez nombrar tools que la aplican es la misma contradicción del otro lado.
Cinco normas lo declaran hoy: AP-01, AP-02, AP-04, AP-08 y **AP-05, la única
`critical` sin detector**, nombrada aquí y en la capa 7 del plano porque un hueco
de ese tamaño no se guarda en un campo. AP-02 es el caso fino: sus dos variantes
hermanas —AP-17 canonical-shadow y AP-18 cross-folder— sí pesan en el
healthIndex, y esa cobertura vecina se venía leyendo como suya.

**C6 — el hueco en la dirección contraria.** C2 mide afirmaciones sin código;
nadie medía código sin afirmación. Seis entradas de `vault_audit.PENALIZACIONES`
restaban del healthIndex con `norma: null` desde v19. Cada una declara ahora su
norma o se declara **métrica sin norma** con el motivo: una nota sin enlaces
entrantes no incumple nada, y un proyecto parado es un hecho del proyecto, no del
vault. `missing_updated` es la excepción incómoda y queda escrita como tal —
`agent`, `tags`, `type`, `status` y `cia` tienen anti-patrón propio y ella no; no
se le inventa uno para tapar el hueco. C6 nace en cero y **sin baseline**: una
baseline aquí permitiría añadir una penalización sin decidir qué norma la
sostiene, que es el vacío que la medida cierra.

**Y el guard que se certificaba a sí mismo, cerrado del todo.**
`vault_voice.coverage()` dejó de contar como muda a la norma que declara por
escrito por qué no la mide nadie: mezclarlas hacía que declararse honestamente
saliera más caro que callarse. `vault_blueprint` distingue lo mismo en su capa 4,
y `vault_sdd_init` deja de publicar `**Detectado por:** manual` —una cadena que
contradice la regla 5 en cada vault que el estándar crea— para publicar el motivo
real.

### v40.10 — 2026-08-12 `git: 861b37b`

**El catálogo se certificaba a sí mismo, y dos ejes vivían dentro de uno.**

`NORM_CATALOG` publica, norma a norma, qué tools la hacen cumplir y cuáles la
detectan. Los dos campos se escriben a mano. Nada los cruzaba con lo que las
tools hacen, así que la cobertura publicada se leía como un hecho verificado sin
serlo.

Lo caro no era la lista. `vault_voice.coverage()` existe justo para detectar
normas mudas, y comprueba que una norma tenga `tools_enforcing` o
`tools_detecting` **leyendo `tools_enforcing` y `tools_detecting`**. Verifica el
catálogo contra el catálogo: daba verde sobre las 47 afirmaciones que ningún
módulo respalda, y no por un fallo suyo sino porque es estructuralmente incapaz
de verlas. Es AP-44 cometido dentro del guard de AP-43, y es la **tercera** vez
que el mismo error aparece en tres sitios distintos —el test de cruces de v40.8,
el cero de AP-52 medido sobre un subconjunto en v40.9, y este—. El patrón que los
une está ahora escrito como norma: el criterio de verificación salía del propio
objeto verificado.

`vault_norms_coherence` (puerta 14) lo cruza con el código y con
`vault_audit.PENALIZACIONES`. Cinco medidas; cuatro nacieron en cero después de
corregir lo que destaparon:

- **54 valores de `tools_*` que no resolvían.** `"vault_norms --audit"` mezcla la
  tool con su flag; ningún consumidor puede buscar eso en `mapa_de_grupos()`. El
  flag no es parte de la identidad de la tool y se ha retirado. Quedan siete
  valores que no son tools y no por error —`vault_io.atomic_write_text`,
  `vault_io.assert_within_vault`, `vault_errors`, `vault_mcp_catalog`—: son los
  sitios donde AP-46, AP-36 y AP-43 se cumplen de verdad. Se verifican y se
  publican aparte, porque obligarles a nombrar una tool solo conseguiría una
  afirmación que resuelve y es falsa.
- **AP-22 declarada `critical`** mientras `vault_audit` la penalizaba con 2
  puntos por unidad y tope 5, frente a los 5 y tope 15 de AP-24, que el catálogo
  llamaba `high`. Seis versiones con los dos registros canónicos invertidos.
  Manda el que se ejecuta (regla 3): AP-22 pasa a `medium`.
- **47 afirmaciones de cobertura sin traza.** Ninguna línea del módulo nombrado
  menciona la norma que dice aplicar. `AP-05` —`critical`— nombra
  `vault_graph_inspect` como detector, y esa tool no la menciona en ninguna
  parte. Entran en baseline que solo encoge.

La traza **no demuestra enforcement**, y el guard no lo pretende: `vault_write`
podría rechazar AP-12 sin escribir nunca la cadena `"AP-12"`. Demuestra lo
contrario, que es lo verificable — si el código no nombra la norma en ninguna
parte, nadie puede seguir la afirmación hasta el sitio que la cumple. Prometer
más habría sido justo la afirmación no falsable que AP-37 persigue.

**Lo que no convergió, dicho en voz alta.** C5 iba a detectar por su cuenta qué
dos normas describen el mismo defecto. Tres borradores —dos códigos en el mismo
módulo, luego en la misma función, luego etiquetando registros de la misma
forma— devolvieron decenas de pares de `vault_audit` y `vault_write` consigo
mismos: son los orquestadores, acumulan todas las normas del informe porque lo
arman entero, no porque duden entre dos. C5 quedó verificando que la distinción
sea **recíproca** una vez que alguien la declara, que es poco y es cierto. Los
borradores quedan en el módulo sin llamar, como registro de lo intentado.

**Dos ejes, dos preguntas distintas.** `CAPACIDADES` responde «¿a qué sirve este
grupo?» y se declara por grupo. No alcanza para «¿sobre qué actúa esta tool?»,
porque la mezcla ocurre *dentro* de los grupos: el grupo 1 tiene `vault_write`
junto a `vault_read`, `vault_search` y `vault_move`, y solo el último decide
dónde vive una nota. El registro `NATURALEZAS` clasifica por **tool**: 13 de
construcción, 34 de documentación, 21 de custodia, 16 de consulta y 15 de
meta-estándar. Cinco y no dos porque forzar 99 tools a construcción/documentación
exigiría afirmar que `vault_backup` construye y que `vault_read` documenta — la
misma clase de mentira que la medida desmintió en v40.9. El único punto donde los
dos ejes se tocan (`meta_estandar` ⟺ `gobernanza_del_estandar`) es el único donde
uno puede desmentir al otro, y una puerta falla si discrepan.

**De regalo, los tests encontraron dos defectos en el guard nuevo.**
`--freeze` construía su negativa con `emit_error(..., new_claims=…)`, un kwarg
que `emit_error` no acepta: la operación peligrosa **reventaba con `TypeError`
justo en el camino de frenar**. Y `scan_claims()` tenía cuerpo propio que ya
había divergido de `scan()` —no contemplaba los enforcers que no son tools—, así
que la baseline se congelaba sobre un conjunto distinto del que `--check`
publica. Dos lectores del mismo hecho, AP-05, dentro del guard escrito para
perseguir esa clase de cosa.

---

### v40.9 — 2026-08-12 `git: f20f736`

**Un pilar, un plano, y siete guards midiendo dentro de su propio glob**

Este repo tenía once registros canónicos —`CONTEXTS`, `NORM_CATALOG`, `FUNDAMENTALS`,
`GROUPS`/`TOOLS_CATALOG`, `VOCABULARIOS`, `PUERTAS`, `STATUS_VOCAB`,
`LIFECYCLE_REGISTRY`, el `tool-spec.json`, la tabla de entorno— repartidos en nueve
módulos y **sin nada que los atara**. No se podía responder «esta tool, ¿a qué sirve?»
ni «esta norma, ¿qué puerta la hace cumplir?». `docs/ARQUITECTURA.md` cubría una capa
de las siete.

**El pilar.** `scripts/vault_servicio.py` declara el servicio —memoria documental
persistente, auditable y gobernada sobre markdown plano, sin base de datos, sin
embeddings y sin servicio externo, que es una decisión de producto y no una limitación
pendiente— y las capacidades que lo realizan. El plan asumía dos ejes. La medida los
desmintió: el **grupo 35** no sirve a la memoria de ningún usuario, gobierna *este
estándar*, y sus catorce tools se venían contando como si tocasen las notas de alguien.
Forzarlas dentro de un eje al que no sirven habría sido el mismo fallo que el registro
existe para impedir, así que son tres capacidades y el motivo está escrito en el propio
registro. El grupo 26 (Tokens) cae en el rango 1–33 por orden de llegada pero vive en
`consulta`: existe para que el paquete quepa en la ventana. La puerta exige que **todo
grupo pertenezca a exactamente una capacidad** y que ninguna capacidad se quede sin tool
viva, y no lleva baseline a propósito — una baseline aquí permitiría añadir un grupo sin
decidir a qué sirve, que es justo el vacío que cierra.

**El plano.** `scripts/vault_blueprint.py` genera `docs/BLUEPRINT.md` en siete capas,
de la declaración del servicio a la deuda viva. No reimplementa ningún guard: los
puertos los dice `vault_arch`, los contratos `vault_mcp_catalog`, la trazabilidad
`vault_servicio`. Si midiera por su cuenta sería una segunda fuente de verdad sobre el
repo (AP-05) con criterio propio (AP-44). Y no se edita a mano: `--check` falla si el
documento publicado diverge, que es lo que hace compatible «papelito manda» con la
regla 3 — el papel manda porque lo escribe el código. Su capa 4 nació con **16 normas
sin puerta ni test**; exigir cero el primer día habría hecho nacer la puerta en rojo, y
una puerta en rojo se desactiva.

**El defecto de fondo era de alcance, no una lista de defectos.** Siete guards hacían
`SCRIPTS_DIR.glob("vault_*.py")` y publicaban ceros que solo valían dentro de ese glob.
`cli/` —que es donde el consumidor lee el error— no lo medía nadie. Con un alcance único
y declarado (`ARBOLES_MEDIDOS`: `scripts/`, `vault/`, `cli/`, `mcp/python`):

- **AP-52 pasa de 0 a 21 sitios.** El cero de v40.6 era un cero sobre un subconjunto.
  Los doce de `cli/vault_cli.py` salían como `{"ok": False, "error": "..."}` sin
  `error_code` ni `recovery`, en el punto exacto donde el consumidor decide qué hacer;
  se convierten a `emit_error`, con dos códigos nuevos —`PREFLIGHT_REJECTED` e
  `INTERRUPTED`— porque etiquetarlos con un código ajeno habría sido mentir en el
  campo que el consumidor lee. Los nueve de `vault/durabilidad` y `vault/indices` quedan
  **declarados**: quién construye ahí el envelope es una decisión de capas.
- **AP-51 suma uno**, `cli/registry.py::_load_spec`: un `tool-spec.json` ilegible se
  presentaba como un catálogo sin entradas.
- **El detector de cruces pasa de 0 a 16 sitios.** Filtraba solo `ast.ImportFrom`, así
  que `import vault_tags as _tags` seguido de `_tags._raiz()` era invisible. Tres eran
  símbolos privados atravesando una frontera, y se promueven conservando el alias. Lo
  caro no es el número: el test que escribí en v40.8 —«ningún privado cruza una
  frontera»— **pasaba porque el guard no podía ver lo que lo habría falsificado**. AP-44
  cometido dentro del guard.

**Dos defectos más, de los que no se ven porque el fichero sigue siendo válido.** El
generador de `vault-commands.md` publicaba `python scripts/vault_restore.py --name`, un
flag que la tool no declara, en **cada vault que el estándar crea**: el guard de v40.4
medía los documentos escritos a mano y era ciego a la copia que viaja. Y
`escribir_baseline` destruía `sites_v1_superseded` en el segundo `--freeze`: en la
primera llamada la lista v1 salía de los strings de la baseline vieja, en la segunda ya
era el dict anotado y `sorted(v1)` devolvía sus cuatro claves en el sitio de los 86
sitios migrados. El dato que existe para auditar la migración lo borraba el código
escrito para conservarlo.

`crossings_total` pasa además a contarse por clave como su propia baseline —publicaba 60
sitios junto a 58 claves, dos cifras contiguas que no se pueden restar—, y `cli/` deja
de llevar su propia copia del vocabulario `severidad`.

Trece puertas. Ninguna norma nueva: todo son motivos y alcances de guards que ya
existían.

### v40.8 — 2026-08-12 `git: 684f4c3`

**Cuarenta y siete cruces por detrás, de los que solo cinco lo eran**

`vault_arch` mide desde v40.0 **por dónde** entra un contexto acotado en otro,
no solo hacia dónde. Nació con 47 congelados y esa deuda no se había tocado
desde entonces. Al clasificarla entera resultó que la cifra mezclaba dos cosas
que no se parecen en nada.

- **Un registro que iba por detrás del código, no cuarenta fugas.** Los
  concentradores eran tres: `status_frontmatter_lines` con doce consumidores,
  `compute_norm_refs` con nueve, `vault_section_index` con tres. Doce `*_save`
  importando el mismo helper de estado de Gobernanza no son doce fronteras
  rotas — son **un puerto que el registro no nombraba**. Es literalmente el
  mismo hallazgo que hizo que `puertos` dejara de ser una lista de nombres en
  v40.7: el registro describía un borde imaginario mientras la API real vivía
  al lado. Veintitrés puertos nuevos, ninguna API inventada, 33 → 56.

- **El agujero que habría convertido esto en un blanqueo, cerrado primero.**
  Declarar un puerto encoge la baseline sin tocar una línea de dominio.
  `puertos_rotos()` comprobaba que el símbolo *existiera*, pero no que fuera
  *público*: escribir `vault_norms:_NORM_BY_CODE` en el registro habría hecho
  desaparecer un cruce real sin arreglarlo, y el número habría dicho que la
  arquitectura mejoró. Eso es la tool certificándose a sí misma —AP-44
  aplicado al propio guard—. Desde v40.8 un puerto que nombra un símbolo con
  `_` delante es un puerto roto: puerta dura, sin baseline, porque se midió
  cero al declararla. **Va primero a propósito**: el orden importa, un guard
  que se relaja después de haber medido no prueba nada.

- **Los cinco que sí eran cruces.** Cuatro símbolos privados atravesando un
  contexto acotado —`vault_code_tag` leyendo `vault_norms._NORM_BY_CODE`,
  `vault_io` leyendo `vault_tags._parse_frontmatter_tags`, `vault_onboard`
  leyendo `vault_write._deduce_type_from_folder` y
  `vault_norms._cuerpo_sin_marcadores`—. Un guion bajo cruzando una frontera
  es la definición de lo contrario de una superficie publicada, y ninguno se
  arreglaba declarando nada: los cuatro se promovieron a nombre público del
  lenguaje del contexto (`norma_por_codigo`, `tags_de_frontmatter`,
  `tipo_por_carpeta`, `cuerpo_sin_marcadores`) conservando el privado como
  alias anotado, que es lo que pide la no-derogación.

- **El quinto: un generador comiéndose su propia salida.**
  `vault_manifest._bootstrap_spec()` —que *genera* `tool-spec.json`— tomaba
  `group_id` de `vault_compact_contracts.GROUPS`, que desde v40.7 es un
  derivado **del tool-spec que esa misma función está escribiendo**. Y el
  verificador, `vault_mcp_catalog.check_contracts`, calculaba la suya aparte
  desde `GROUPS` y la numeración de `scripts/README.md`. Productor y
  verificador leyendo fuentes distintas es la forma exacta en que una
  divergencia se estrena sin que nadie la vea nacer. Los dos pasan a
  `mapa_de_grupos()`.

- **Dos cifras contiguas que no se podían restar.** El envelope publicaba
  `off_port_total: 48` junto a `off_port_baseline: 47` sin que hubiera deuda
  nueva: el total contaba sitios y la baseline claves `módulo -> símbolo`, y
  `vault_io` importa `vault_section_index` dos veces en el mismo fichero.
  Quien leyera la diferencia como una regresión se habría puesto a buscar un
  cruce que no existía. `off_port_total` pasa a contarse por clave;
  `off_port_sites` conserva el recuento por sitio.

Resultado: `off_port` 47 → 0 y un cruce de contexto menos (59 → 58), con la
garantía de que ninguna de las cuarenta se fue por relajar la medida. Ningún
argv ni envelope de tool cambia.

---

### v40.7 — 2026-08-08 `git: 1eed203`

**Tres defectos que ninguna prueba podía ver desde dentro**

Los tres se comportaban igual: la tool decía que todo iba bien. Uno terminaba
anunciando `PASS` mientras dejaba ficheros a medio escribir; otro publicaba
fechas que git desmentía; el tercero no fallaba nunca porque nadie le había
dado el dato que lo rompe.

- **Terminación del recorrido de grafos, antes indemostrada.** `vault_subgraph`
  multiplica la relevancia por `HOP_DECAY = 0.6` en cada salto y su BFS reencola
  un nodo cuando mejora. Que eso termine depende de `peso × HOP_DECAY ≤ 1`, un
  invariante que nadie había escrito y que un peso nuevo podía romper sin que
  ningún test lo notara. Medido en el punto exacto de vuelco: con peso 1,6
  (×0,96) el recorrido visita 59 nodos a 2, 4 y 6 saltos; con 1,7 (×1,02) pasa a
  125, 365 y 605, y con 2,0 a más de 3,6 millones. Ahora se comprueba al
  importar. `max_nodes` acota la **salida**, no el trabajo — dice el código, y un
  test lo fija.

- **Una nota hostil tumbaba la auditoría entera del vault.** `x: [[[[…` con unos
  500 corchetes —doce caracteres de escribir— desborda la pila dentro de
  `yaml.safe_load`, que es recursivo, y el `RecursionError` escapaba de
  `parse_frontmatter` hasta matar la tool. La sospecha inicial apuntaba al
  coercionador de fechas propio; la medida dijo que PyYAML desborda antes (400
  niveles pasan, 500 no). El fallo se contiene ahora en la nota que lo trae. Es
  el tipo de dato que `vault-sandbox/` no contiene y un vault ajeno sí: dos notas
  con más de 400 corchetes en el vault medido, cero en el sandbox.

- **AP-53 — el changelog afirmaba lo que git desmentía.** 55 entradas, 31 con
  hash, los 31 existentes, y **5 fechas que no coincidían con el commit citado**
  —cuatro por un día, la de v39.0 por once—. `vault_changelog_check` lo convierte
  en puerta, y `--fijar-hash` convierte en comando el ritual de dos commits que
  originaba la divergencia. Contrastado contra cinco copias archivadas del
  manifiesto en un vault ajeno: tres se leen enteras, dos —migradas, sin la
  sección— devuelven `PARSE_FAILED` en vez de un informe limpio.

- **AP-54 — el lock falla y se escribe igual.** `vault_sdd_init` se pasaba del
  timeout de 60 s y moría dejando `docs/sdd/` a medio escribir tras anunciar
  `PASS`. La causa: `file_lock` no era reentrante, así que un hilo se bloqueaba
  contra sí mismo —26 tomas del lock del trace, 13 fallidas, 65,14 s de espera—.
  Pero el defecto no era la espera: al fallar el lock, `vault_errors_trace`
  reescribía el fichero **sin sincronizar**, justo mientras quien sí lo tenía lo
  reemplazaba. La causa se arregla una vez en el kernel; la reacción se repite en
  cada llamante, y esa es la norma. 66 s → 11 s.

- **Un defecto tapado por otro defecto.** Corregida la reentrancia, salió a la
  luz un bucle que llevaba latente desde siempre: `atomic_write_text` sanea, el
  saneado llama a `log_encoding_fixes`, eso llama a `log_trace`, y el trace se
  vuelve a sanear. **196 escrituras del trace en un solo `vault_risk_save`**
  donde debía haber una. Estaba escondido porque la rama sin lock a la que caía
  antes —la que AP-54 prohíbe— no saneaba, y rompía el ciclo por accidente. El
  trace se escribe ya con `sanitize=False`. Con él cayó un segundo error de
  medida: el fichero de trazas entraba en el ledger de AP-37, así que el
  indicador de trabajo subía con el número de errores registrados. Los siete
  dorados de los `*_save` bajan su `touched` en exactamente esas escrituras —el
  contenido de las notas no cambia un byte—.

Cierra además dos cosas que la limpieza dejó a la vista: el `copytree` del smoke
reventaba si un lock transitorio desaparecía a media copia, y un test delegado
pedía `problems` a un envelope que en su forma de error no lo trae.

---

### v40.6 — 2026-08-07 `git: bf8ba6d`

**Cuatro guards que dependían de que alguien ejecutase bien una receta**

Ninguno de los cuatro defectos de esta versión estaba en el dato. Los cuatro
eran una herramienta de gobernanza que se creía a sí misma: una baseline que
confundía mover código con contraer deuda, un heal que adivinaba en vez de
comprobar, un catálogo de errores que 110 sitios rodeaban, y una anotación de
compatibilidad que no leía nadie.

- **La baseline dejaba de decir la verdad al mover una línea.** Las tres
  baselines de deuda —AP-37, AP-51, AP-52— se indexaban por `módulo:línea`.
  Insertar diez líneas de comentario encima de un sitio conocido lo reportaba
  como **nuevo** y al viejo como **resuelto**, sin que la deuda hubiera cambiado.
  Y como `--freeze` legítimo y `--freeze` que estrena deuda se teclean igual, lo
  único que los separaba era una receta de tres comprobaciones manuales. Se hizo
  mal tres veces en una semana. Ahora la clave es una **firma de sitio**
  (`módulo::función::hash` sobre `ast.unparse`): el formato, la sangría, los
  comentarios y la posición desaparecen antes de hashearse, y el cuerpo del
  handler no. `--freeze` se **niega** a congelar sitios sin precedente con
  `DEBT_WOULD_GROW`; hacerlo exige `--freeze --admitir-nuevos`, que además los
  lista. Las baselines en formato viejo emiten `MIGRATION_REQUIRED` en vez de
  leerse como vacías —que habría estrenado la deuda entera como nueva— y se
  migran con `--migrate`, conservando la lista v1 anotada. Un guard cuya
  corrección depende de que una persona ejecute bien tres pasos no es un guard.

- **AP-46 tenía guard y audit, y su heal adivinaba la avería.** El planificador
  deducía la clase de rotura mirando si más abajo había un `\n---`: si lo había,
  concluía «bloque cerrado que no parsea» y se abstenía. Tres de las cuatro
  notas rotas de un vault ajeno tienen una **regla horizontal** en el cuerpo, así
  que su frontmatter sin cerrar se leía como cerrado y el heal las dejaba
  intactas. Es AP-44 cometida dentro de la tool que hace cumplir AP-46: medir con
  el criterio propio en vez del criterio del consumidor, que aquí es
  `yaml.safe_load`. Ahora la clase **no se deduce, se prueba**: se construyen las
  dos candidatas —escalar sin escapar y bloque sin cerrar— y gana la primera que
  el parser acepta con el cuerpo byte a byte idéntico. Si ninguna parsea, no hay
  reparación: inventarse una es peor que no tenerla.

- **AP-52 pasa de 110 sitios a cero, y con eso deja de ser un contador.** Los 110
  construían su envelope a mano: `{"ok": false, "error": "..."}` sin
  `error_code`, sin `category` y sin `recovery` —la cadena que le dice al
  consumidor qué hacer a continuación—. `vault_write` llegaba a inventarse el
  código en el sitio (`error: "encoding_issue_in_title"`), que es la forma exacta
  que la norma persigue. Tres familias mecánicas, tres códigos nuevos:
  `INVALID_VALUE` (valor fuera de un vocabulario cerrado, la más repetida),
  `ARG_JSON_INVALID` —deliberadamente distinto de `JSON_PARSE_ERROR`, cuyo
  `recovery` es `vault_reindex` y aquí no arreglaría nada— y
  `SERVICE_UNAVAILABLE`. Las claves útiles que acompañaban al envelope
  (`categories`, `fixes`, `suggestion`, `hint`, `path`, `results`, `flow_id`,
  `url`) se conservan fuera de él: ningún consumidor pierde un dato. Tres sitios
  **tienen la forma** de un envelope de error y no lo son —una fila del informe
  de `vault_smoke` y dos cuerpos de respuesta HTTP de `vault_token_service`— y se
  eximen por `módulo::función` con el motivo escrito. Por función y no por
  módulo a propósito: eximir `vault_smoke` entero se habría llevado por delante
  `vault_smoke::freeze`, que sí es un fallo de la tool, y hay un test que lo
  comprueba. Con la baseline en cero, cualquier envelope nuevo escrito a mano
  falla la puerta.

- **La anotación de compatibilidad no la leía ninguna tool.** En v40.3 se anotó
  `healthScore` como `superseded_by: healthIndex` en el tool-spec y ahí se quedó:
  un registro sin consumidor, el mismo modo de fallo que
  `tests/test_orphan_registries.py` persigue en el código. Un repo consumidor no
  lee el catálogo ni este manifiesto — lee el envelope, y lo único que necesita
  saber es qué claves puede seguir esperando el mes que viene. Ahora
  `vault_spec_catalog_check --check-fields` deriva del tool-spec una **tabla de
  compatibilidad** que clasifica los 1.038 campos publicados de las 96 tools en
  `stable`, `superseded` e `internal`, y hace cumplir la no-derogación aplicada
  al cable: **un campo estable no desaparece**. Puede pasar a `superseded_fields`
  —con destino y motivo— pero no evaporarse y romper en silencio a quien lo leía.
  El guard nació exigiendo que todo campo anotado siguiera emitiéndose, y el
  registro le enseñó dos formas que ya existían y no eran errores: `superseded_by`
  puede apuntar a **varios** campos, porque AP-52 partió `error` en
  `error_code`/`message`/`recovery`, y un campo sustituido puede haber dejado de
  emitirse, siendo la anotación su único rastro. Se corrigió el guard, no el
  registro. Décima puerta de `vault_gate`.

---

### v40.5 — 2026-08-07 `git: 6036da0`

**Dos vaults ajenos, dos defectos que el sandbox no podía enseñar**

Contraste de la regla 7 contra `vault-ans` (609 notas, 2.260 wikilinks) y el
vault de un SaaS en producción (128 notas, 550 wikilinks). Ninguno lo generó
este repo. Salió lo de siempre: **el criterio de medida estaba peor que el
material medido**.

- **La documentación del estándar se contaba como vault.** Un consumidor lleva
  dentro el manifiesto, la referencia de tools y los documentos SDD; todos citan
  sintaxis de wikilink —`[[wiki-link]]`, `[[]]`, `[[nota]]`— que no apunta a
  nada porque no pretende apuntar a nada. Se excluían, pero por **igualdad de
  nombre exacto** con `vault-obsidian-architecture.md`. Esa igualdad se rompió
  sola: `vault-obsidian-architecture.v27.backup.md` aportaba **45** enlaces
  rotos falsos y `docs/sdd/04-antipatterns.md` otros **30**. Setenta y cinco de
  624 en un solo vault, con `broken_links` saturando a los diez — el vault
  entero quedaba juzgado por su propia documentación. Y lo llamativo es de
  quién era la culpa: archivar el manifiesto con sufijo de versión es
  exactamente lo que la no-derogación le pide al consumidor. Quien tenía que
  ceder era el criterio, no él. AP-44 en su forma más limpia. Ahora es el
  registro `DOCUMENTACION_DEL_ESTANDAR` y no tres condiciones sueltas dentro de
  un bucle, porque un guard no puede leer un `if`. El sandbox lo exhibía
  también: su `healthIndex` subió de 60 a 64 sin que cambiase una sola nota.

- **El defecto de v40.2 había llegado a vaults reales.** Cuatro notas de
  `vault-ans` tienen frontmatter que no parsea, y una es
  `title: ADR-001: Adopción de MCP…` — dos puntos sin escapar, el mismo fallo
  que v40.2 arregló en siete writers. Se verificó que **no queda ningún writer
  produciéndolo**: las seis emisiones de `title:` sin `yaml_scalar` que quedan
  son constantes literales. El arreglo era correcto y llegó tarde para las
  notas ya escritas. Queda declarado: **AP-46 tiene guard y audit, pero no
  heal.** Un vault sanado con la versión vieja no se repara solo, y hoy el
  estándar no ofrece con qué. No se improvisa aquí porque un heal escribe, y
  escribir en un vault ajeno se pide, no se decide.

**Deuda de AP-52: 158 → 110.** Cuarenta y ocho envelopes de error convertidos a
`emit_error` en nueve tools (`vault_code_tag`, `vault_norms`, `vault_mcp`,
`vault_tags`, `vault_move`, `vault_diff`, `vault_change_log`), que es lo que un
consumidor mira para decidir: `error_code` y `recovery` en vez de una cadena
libre. Y una lección que va al checklist: **el detector tiene falsos positivos
por clase.** `vault_smoke` devuelve una fila por tool fallada —el dato del
informe, no su propio fallo— y `vault_token_service` responde cuerpos HTTP.
Convertir cualquiera de las dos habría roto al consumidor en nombre de cumplir
la norma. Se dejan y se anotan.

La conversión destapó de paso dos contratos publicados que llevaban el código
dentro del texto: `vault_tags` y `vault_diff` declaraban devolver `error`, y un
test afirmaba `result["error"] == "spec_not_found"` — un identificador de
máquina viajando en el campo de prosa, que es AP-52 en su forma más pura. El
campo no se borra: se anota `superseded_by: [error_code, message, recovery]` en
el `tool-spec`, con el motivo escrito.

### v40.4 — 2026-08-07 `git: fc3551f`

**El comando de medir la salud no arrancaba**

`CLAUDE.md` publica, en su sección de comandos habituales, cómo se mide la
salud del vault. Publicaba esto:

```
python scripts/vault_audit.py --root vault-sandbox
python scripts/vault_quality_check.py --root vault-sandbox --min-score 0.7
```

Ninguna de las dos tools acepta `--root`. Un agente que copiaba el comando
—que es literalmente para lo que está esa sección— recibía
`error: unrecognized arguments` y perdía el turno. Y lo contradecía la **regla
1 del propio fichero**, tres pantallas más arriba: solo cuatro tools aceptan
`--root`, y el destino se fuerza con `VAULT_ROOT`. El documento se desmentía a
sí mismo dentro de sí mismo.

Duró versiones porque **nada lo comprobaba**. El manifiesto tiene guard, el
catálogo tiene guard, los conteos tienen guard, los nombres de sección tienen
guard. Los comandos que la documentación le dicta a un agente, no. Es AP-42
—publicado y nunca ejecutado— en el único sitio donde no lo estábamos
buscando; y que el invisible fuese justo el de la salud es lo que lo hace
caro, porque nadie mide el vault a mano para descubrir que la herramienta de
medirlo no arranca.

- **El detector va a `vault_doc_sync`**, que ya vigilaba nombres, como sexta
  comprobación: todo comando `python scripts/X.py --flag` que aparezca en
  `CLAUDE.md`, `README.md` o `scripts/README.md` existe y acepta esos flags.
  Estático —los `add_argument` declarados— y no ejecutando: varios de los
  comandos documentados escriben en el vault. Un parser construido donde el
  regex no llega daría un falso positivo, no un falso negativo: el guard se
  equivoca hacia el lado que se nota. Corre en `vault_gate`, sin puerta nueva.
- **El contraste ejecuta de verdad.** `tests/test_comandos_publicados.py`
  corre los dos comandos de salud tal y como están escritos en `CLAUDE.md`,
  **leídos del documento y no copiados** — copiarlos habría dejado el test
  verde mientras la documentación se rompe, que es el mismo defecto cometido
  una segunda vez.
- **La suite dejó de escribir versiones a mano.** `test_versionado_consumidores`
  afirmaba `"--to v40.2" in message`: cierto, verde, y roto solo al subir a
  v40.3 — no porque el código empeorase, sino porque llevaba dentro una cifra
  que caduca (AP-47 dentro de la propia suite). Se deriva de
  `CURRENT_VERSION`, y un guard falla si algún test vuelve a nombrar la
  versión corriente. Un literal de versión **histórica** sigue siendo legítimo:
  el `introduced_version` de una norma es un hecho del pasado.
- Verificado que `penalties` de `vault_audit` no sale vacío mientras el score
  esté penalizado: un campo publicado que nunca se llena sería AP-37 en la
  lectura que v40.3 acababa de añadir. Desglosa las doce penalizaciones
  activas del sandbox, 139 puntos, familia a familia.

### v40.3 — 2026-08-07 `git: 4f11b5d`

**Un número que dejó de medir, y una consulta que escribía**

Las dos cosas que un repo consumidor le pregunta al estándar: *¿cómo está mi
vault?* y *¿estoy al día?*. Las dos respondían mal, cada una a su manera.

- **`healthScore` satura.** Parte de 100 y resta 22 penalizaciones
  independientes cuyos topes suman **285**. Con dos o tres familias mal llega a
  0, y a partir de ahí un vault regular y uno perdido puntúan igual. No es una
  hipótesis: `vault-sandbox/`, el vault de referencia de este repo y recién
  reconstruido, **puntúa 0**. Lo obvio sería recalibrarlo, y no se hace — lo
  leen los repos consumidores, y cambiar por debajo lo que significa un número
  publicado es peor que el número malo. Es la política de no-derogación
  aplicada a una métrica: `healthScore` se queda igual, se anota
  `superseded_by: healthIndex`, y lo nuevo va al lado. `healthProfile` da seis
  familias normalizadas cada una contra su propio tope, con `saturated` por
  familia —que es exactamente lo que el número agregado destruía: dónde seguir
  empeorando ya no se nota—, y `healthIndex` es su media **simple**. Simple y
  no ponderada por tope a propósito: `metadatos` acumula 105 puntos frente a
  los 5 de `ap35`, y ponderar sería reintroducir el defecto con otro nombre.
  En el sandbox: `healthScore` 0, `healthIndex` 60, conectividad 27 como lo
  peor. El primer número no decía nada; el segundo dice por dónde empezar.

- **Los 22 pesos pasan a un registro.** Vivían en 22 líneas `score -= min(...)`
  dentro de la función: nadie podía sumar los topes sin leérsela entera, y
  agrupar por familia obligaba a copiarlos a un segundo sitio (AP-05). El
  riesgo del refactor era mover el número sin querer, así que el test
  reimplementa **literalmente** el bloque viejo y compara 500 combinaciones al
  azar. Ni un punto de diferencia.

- **`--check` escribía.** La rama de «salto de versión menor sin migración
  estructural» comprobaba `dry_run` pero no `check_only`: un consumidor que solo
  preguntaba si estaba al día salía **sellado** en la versión nueva sin haberlo
  pedido, y el envelope se lo devolvía como `action: version_stamped`. Escribir
  de más en un vault ajeno al preguntar es la peor forma de este fallo, porque
  nadie revisa si una consulta le tocó el estado. Ahora `--check` no escribe,
  declara `stamp_pending` y dice el comando exacto para sellar. Sellar sigue
  disponible; lo que cambia es quién decide.

- **La documentación del score mentía.** `scripts/README.md` publicaba
  `100 − (vacías×2) − (sin_fm×3) − (broken_links×2) − (stale×1)`: cuatro
  términos de veintidós. Ya no hay fórmula escrita a mano — se remite al
  registro, que es la única copia.

### v40.2 — 2026-08-07 `git: 2e75b6e`

**Cómo se falla, y contra qué se comprueba**

Dos preguntas que el estándar tenía sin responder de forma ejecutable: **qué forma
tiene un error cuando una tool falla bien**, y **contra qué material se verifica
que una medida mide algo**.

- **AP-52 — el error se emite fuera del contrato del catálogo.** Salió de la
  caracterización maliciosa: invocar las 96 tools de forma malformada y mirar
  *cómo* fallan. La superficie estaba limpia —92/92 rechazan un flag inexistente,
  45/45 de las que declaran `required_args` rechazan la invocación vacía, ninguna
  con traceback—. El hallazgo no era ése: era la **forma** del envelope cuando la
  tool falla correctamente. `{"ok": false, "error": "action='merge' requires
  --source"}` es una frase correcta y un contrato roto, porque el consumidor no
  lee la frase — decide por `error_code` y `recovery.action`. **158 sitios en 58
  módulos** los omiten. Baseline que solo puede encoger, como AP-37 y AP-51.

- **La puerta única.** `vault_gate` corre las nueve puertas de cierre en un solo
  envelope. El riesgo de diseño era evidente —una segunda lista de puertas junto
  a la del checklist es AP-50 en la versión que estrena AP-50—, así que el
  registro `PUERTAS` es la fuente y `--check-doc` verifica el checklist contra
  él, no al revés. Por lo mismo desapareció el «8/8» escrito a mano de
  `CLAUDE.md`: un conteo que ningún guard cubre es AP-47.

- **La regla 7, ejecutable.** `vault_foreign_check` contrasta las medidas contra
  un vault **ajeno**, en solo lectura. Es la única tool del estándar **sin
  destino por defecto**, y es deliberado: la autodetección caería en
  `vault-sandbox/`, que este repo genera y que por eso no puede exhibir el fallo
  que la regla persigue. Rechaza cualquier raíz dentro del repositorio, no
  escribe una línea en el vault medido, y separa lo ilegible de lo ausente.
  `--self-test` verifica esas negativas sin necesitar un vault de fuera, y dice
  en su propio `hint` que **no sustituye al contraste**.

**El primer contraste automatizado ya pagó la tool, y cerró una deuda de v39.4.**
317 notas de un vault consumidor: una con frontmatter que YAML no parsea. Ese
mismo ADR ya estaba anotado arriba —«un `title:` sin comillar rompía el YAML
entero»— pero se había arreglado el síntoma y no el escritor. **Siete sitios**
componían el título concatenando texto *fuera* de las comillas, o sin comillas:
`f"title: {yaml_scalar(project)} ERD"` produce `title: "Mi: Proy" ERD`, que es
peor que no escapar nada porque parece correcto. `vault_project_overview` lo
rompía **siempre** —su título es literalmente `Overview: <proyecto>`— y
`vault_security_scan` interpolaba identificadores de regla estilo `python:S1234`.
Ahora la cadena se compone y se escapa entera. `vault-sandbox/` no podía
enseñarlo: ninguno de sus nombres lleva `:`.

**Dos deudas declaradas, no resueltas.** Las baselines por `módulo:línea`
(AP-51, AP-52) piden recongelar cada vez que se inserta una línea por encima de
un sitio, y un guard que avisa en falso cada commit acaba desactivado — que es
justo la muerte contra la que se diseñaron. La alternativa por huella de
contenido es ciega a cambiar un sitio por otro de la misma forma en el mismo
módulo; no hay opción gratis. Y `--freeze` escribe la baseline mientras la capa
de voz anuncia «Nada cambió en mí con esta llamada»: una tool afirmando que no
tiene side effect mientras lo tiene, heredado por los tres `--freeze`.

---

### v40.1 — 2026-08-07 `git: 9a6c77b`

**Las decisiones, con dueño**

v40.0 dibujó las fronteras: nueve contextos acotados y un guard que los vigila. Lo que quedó a la vista al limpiarlas es que la frontera contestaba *dónde vive* cada módulo y no *quién decide* — y los cuatro defectos de las últimas rondas eran todos lo mismo: **la misma decisión tomada en más de un sitio sin que ningún registro dijera quién manda**. No datos con dos fuentes (eso es AP-05, y se nota porque divergen), sino criterios: qué valores valen, cuál es el default, cómo se escapa un campo. Se notan cuando ya divergieron.

- **AP-50 — decisión duplicada sin dueño declarado**, `high`, `guard+audit`, sin baseline a propósito. Tres detectores en `vault_arch --check`: copias de vocabulario, lecturas de entorno sin registro y vocabularios sin contexto dueño. Los tres en cero.
- **`scripts/vault_vocabulario.py`** — 12 vocabularios cerrados, cada uno con su contexto dueño, que tiene que existir en `vault_arch.CONTEXTS`. Saldó 14 copias en 13 módulos, cuatro de ellas `choices=` de argparse.
- **`scripts/vault_entorno.py`** — 13 variables con nombre, tipo, default, contexto que la lee y para qué sirve. **Dos ya habían divergido**: `VAULT_VOICE` se comparaba contra `'verbose'` en un módulo y contra `'0'` con default `'1'` en otro; `VAULT_MCP_LOG` estaba documentada como fichero de log mientras el único código que la lee la usa como nivel.
- **`vault/autoria/frontmatter.py`** — AP-46 cumplida por fin en el punto de uso. Los 17 `*_save` escribían su frontmatter a mano con **cuatro criterios de escapado** conviviendo (`json.dumps`, `yaml_scalar`, f-string crudo, comillas a mano dentro de un f-string). Tres tools guardaban `Rotación` como `Rotación`, y el f-string crudo producía YAML inválido en cuanto el valor llevaba `: ` — con lo que la nota pierde **todo** el frontmatter al leerse, sin error en ninguna parte.
- **Puertos verificados.** `puertos` y `lenguaje` de cada contexto eran prosa; ahora el guard resuelve cada puerto declarado contra el módulo real y comprueba que los cruces entren por él, con baseline que solo encoge.

**Lo que destapó la caracterización, que es el motivo de haberla capturado antes.** Los 17 `*_save` se congelaron —envelope y nota, volátiles normalizados— **antes** de tocar una línea. Encontró cuatro defectos que ningún test veía, todos de la misma familia: **un error de invocación del usuario presentado como fallo crítico interno de la tool**. Tres `main()` devolvían un `dict` en la rama de JSON inválido, que llegaba a `sys.exit()` y explotaba: quien escribía mal un `--config` veía un `UNEXPECTED_ERROR` de severidad *critical* con traceback en vez del mensaje «Invalid JSON in --config» que la tool ya tenía escrito para ese caso exacto. Y `--vars` y `--steps` validaban que el argumento fuera JSON pero no que fuera lo que su propia ayuda documenta, así que un array de cadenas moría con `AttributeError` envuelto igual. Ninguno era visible desde `vault-sandbox/`, que no tiene un solo título acentuado en estas tools: el «vault ajeno» de la regla 7 fue aquí simplemente datos con acentos y argumentos mal escritos.

**Criterio de aceptación, cumplido:** **ningún envelope cambió**. Los siete cambios de nota son los buscados —cinco títulos que dejan de citarse sin necesidad, uno que sigue citado porque contiene `: `, y catorce líneas en blanco de más en `vault_diagram_save`— y están en el dorado del mismo commit. Las asimetrías de contrato entre los 17 (`--agent` en 8, `file_lock` en 1, `--dry-run` en 0) quedan declaradas como deuda: unificarlas es otra tanda.

---

### v40.0 — 2026-08-06 `git: a012ed2`

**Fronteras declaradas, y una costura que por fin sirve**

Las dos versiones anteriores encontraron el mismo tipo de defecto una y otra vez —una capacidad implementada dos veces (AP-48), un side-effect fuera del vault, cinco módulos ejecutables que ningún registro conocía— y no por casualidad: **no había frontera declarada en ninguna parte**. Con 112 módulos en un `scripts/` plano y sin paquete, nada impedía que dos contextos se implementaran encima, que un módulo del meta-toolkit escribiera en un vault de usuario, o que la misma ruta se derivara en cuatro sitios. Se detectaban de uno en uno, a mano, después del hecho.

Esta versión declara las fronteras y las convierte en puerta. Ocho contextos de dominio —Autoría, Grafo, Gobernanza, Índices, Consulta, Ciclo de vida, Durabilidad, Meta-toolkit— más un kernel compartido, en `scripts/vault_arch.py`: un registro ejecutable, no un documento. `--check` reconstruye el grafo de importaciones **por AST** y no por una lista escrita a mano, `--map` responde a qué contexto pertenece un módulo —pregunta que antes nadie podía contestar sin leer el código— y `--blueprint` deriva `docs/ARQUITECTURA.md`. Arranca con la deuda congelada como baseline que solo puede encoger, como `vault_noop_audit`: exigir cero el primer día habría significado desactivar la puerta el segundo.

**AP-49 — vínculo resuelto en tiempo de import.** La medida que motivó el refactor: 82 vínculos congelados en 62 módulos, todos de la misma forma, `SYSTEM_DIR = VAULT_ROOT / "00_System"` evaluado **al importar**. `set_vault_root()` existía desde hacía versiones, `CLAUDE.md` la declaraba fuente única de la raíz en runtime, y no podía reapuntar a ninguno de ellos: la API pública de cambiar de vault mentía y el código no cumplía su propia tabla. Ocho fases después la cifra es **0**. Lo que la hizo caer no fue disciplina sino un objeto: `VaultContext`, inmutable, con la raíz y su origen de confianza dentro, y un repositorio por contexto que resuelve las rutas al usarlas. Los puertos son `typing.Protocol` — sin herencia, sin framework y sin una sola dependencia nueva fuera de stdlib + PyYAML.

El criterio que decide si una inyección es real o decorativa no es que compile: es que **dos vaults convivan en el mismo proceso sin contaminarse**. Antes era imposible; hoy lo comprueba un test por contexto.

**Lo que aparecía al migrar cada contexto** es lo que justifica haberlo hecho por fases y no de una vez. Al desaparecer una constante de módulo, los tests que se aislaban reasignándola seguían siendo Python legal y perdían todo efecto: `test_vault_changelog_concurrency` habría lanzado veinticinco escrituras concurrentes contra el change-log **real de `vault-sandbox/`** y habría pasado en verde midiendo el vault equivocado. Aparecieron así, uno por fase, hasta el final.

**La prohibición del Meta-toolkit era falsa.** Declaraba «no escribe en un vault: opera sobre el estándar, no sobre datos», y `vault_manifest` escribía `00_System/tools-manifest.json` desde el primer día. Peor que falsa: no la comprobaba nada —solo se renderizaba en el plano—, que es enforcement `manual`, prohibido por la regla 5 del propio repo. Reformulada con precisión (sí a los artefactos derivados en `00_System/`, sí a los vaults desechables para medirse, **no** a notas o datos de usuario en ninguna sección de contenido) y medida por AST en `forbidden_writes`. Puerta dura, sin baseline: se declaró midiendo cero.

**La frontera del kernel, con la misma vara.** El kernel declaraba «no depender de ningún contexto de dominio» y lo incumplía en tres sitios, todos por importación perezosa dentro de una función: el escaneo de secretos y la regeneración del índice de sección desde el write path, y la voz del vault desde el error. Vivían en la baseline genérica de cruces, indistinguibles de la deuda corriente y sin una línea que dijera por qué. No se invierten, y el motivo es el mismo en los tres: son **ganchos del write path**, y quien los invoca es el kernel porque es el único punto por el que pasan todas las escrituras. Registrar el gancho desde el dominio exigiría que alguien importase ese contexto antes de la primera escritura, y el día que nadie lo hiciera el escaneo de secretos dejaría de correr **en silencio** — cambiar un cruce declarado por un fallo silencioso de seguridad es un mal negocio. Lo que sí se exige es que sean exactamente esos tres y que cada uno lleve su motivo escrito: `GANCHOS_DEL_KERNEL`, y un cuarto rompe la puerta.

**Puerta nueva de AP-05.** Dos contextos seguidos repitieron la misma forma —leer un fichero que otro escribe y volver a derivar su ruta por cuenta propia—, así que dejó de ser anécdota. `rutas_duplicadas()` compara los ficheros declarados en cada repositorio de dominio y encontró seis, una recién introducida por el propio refactor. Las cinco restantes quedan congeladas como deuda que solo puede encoger, con nombre y apellidos en la baseline en vez de esparcidas por el código.

**Sin derogar nada.** Ni un fichero se mueve de `scripts/` — el tool-spec, `cli/registry.py`, el runner del MCP y los repos consumidores siguen resolviendo por la misma ruta—, ni un envelope cambia, y el aislamiento por subproceso de `cli/runner.py` se conserva. El paliativo de reanclaje de `vault_io.set_vault_root()` también se conserva aunque hoy no le quede un solo consumidor.

---

### v39.6 — 2026-08-06 `git: 3aea25d`

**Lo que el `ok` tapaba**

v39.5 arregló el camino de ejecución. Esta versión mira lo que ese camino devuelve, que es lo único que un agente llega a ver, y encuentra que el `ok: true` estaba haciendo de tapadera en cuatro sitios distintos.

Las **dos tools base64** son las únicas del catálogo sin fichero en `scripts/`: viven enteras en el servidor MCP, así que ni `vault_smoke` ni la suite las ejercían nunca. Al escribirles la primera prueba salieron tres defectos, y el orden importa: de los cuatro campos de su contrato devolvían uno; las lecturas fallidas se tragaban con `catch (_) {}`, de modo que un backup **incompleto** salía con `ok: true` —el peor fallo posible en la tool cuyo trabajo entero es que no se pierda nada—; y el restore escribía en `join(vaultRoot, "..")`, fuera del vault (AP-36), montando la ruta de cada entrada sin validar traversal, teniendo `assertWithinVault` en el mismo módulo. Ahora las lecturas saltadas viajan en `degraded[]`, las entradas que escapan en `rejected[]`, y el destino cae bajo `vault-backups/`.

`vault_smoke` comprobaba que la salida fuese un JSON con `ok`, que es literalmente la señal que AP-37 declara insuficiente; para las 41 tools del catálogo sin test, ese `ok` era **toda** la verificación existente. Ahora contrasta el envelope contra `declared_returns`. Medido sobre las 91: dos huecos, los dos reales. `vault_sdd_init` mezclaba el informe humano y el envelope en el mismo stdout —su salida no era JSON parseable, y entró al catálogo en v39.4 sin que nadie la ejecutara por el camino de una tool—; `vault_change_log` declaraba solo `id`, el campo del modo de escritura, dejando el modo de consulta sin contrato. Puerta dura, no baseline: no hay deuda que congelar.

El guard del tool-spec miraba del catálogo al contrato y del contrato al catálogo, pero **nunca al disco**: cinco módulos con CLI propia no estaban en ninguno de los dos registros, y uno era `vault_mcp_catalog`, el que corre las puertas de cierre. Invariante nuevo, con la clasificación sacada del AST y no de una lista a mano. Además, toda entrada no publicada declara ahora su motivo.

Y `01-state-machines.md`, el documento del SDD que describe qué estados tiene cada cosa, se generaba desde una cadena constante de trece filas de las que **dos estaban mal**: la versión del estándar decía «v19 → … → v36» estando en v39.5, y el ciclo de las tools daba `meta` y `removed`, que el tool-spec no usa, omitiendo `archived`, que sí. Ahora deriva de `vault_norms.LIFECYCLE_REGISTRY` y las dos filas con fuente viva se resuelven al generar.

---

### v39.5 — 2026-08-06 `git: 0f5b505`

**Cableado que nadie había seguido hasta el final**

v39.4 cerró AP-42 sobre la capa de skills. Esta versión aplica la misma pregunta al resto del repo —qué hay publicado que nadie ejecuta, y qué se ejecuta que nadie publicó— y la respuesta peor estaba en el servidor MCP, que es el único punto por el que un agente real toca el estándar.

**Corregido**

- **AP-48 — implementación paralela por camino de acceso.** Ver la sección de la norma. `mcp/nodejs/vault-mcp-server.mjs` declaraba un `JS_NATIVE_TOOLS` sin una sola mención en este manifiesto: nueve tools resueltas con backend nativo en Node, **siete de ellas con script Python del mismo nombre**. Ninguna de las siete compartía un solo campo de envelope con su contrato de `00_System/tool-spec.json`, y la divergencia peor no era de forma sino de efecto — `jsNativeGraph` no tiene un solo `writeFile`, así que un agente llamaba `vault_graph` por MCP, recibía `ok: true` y el grafo se quedaba sin regenerar. La suite y `vault_smoke` recorrían las 91 tools del catálogo ejecutando el `.py`: probaban exactamente la implementación que el agente no toca, y por eso todo estaba verde. El backend nativo queda para las dos de base64, que nunca tuvieron Python; las siete desplazadas se conservan anotadas y fuera del despacho. El guard lee el `.mjs` —una lista paralela en Python sería el mismo defecto— y los tests miden por comportamiento: envelope contra contrato, y `st_mtime_ns` de `99_Index/graph.json` antes y después.
- **El catálogo de normas generado entregaba una familia de cuatro.** `generate_antipatterns` filtraba `startswith("AP-")`, así que PAT, SP y CN nunca llegaban a `docs/sdd/04-antipatterns.md` mientras la cabecera anunciaba «catálogo completo». Quedó anotado en el changelog de v39.4 sin causa identificada; la causa era esa línea. Ahora se derivan las cuatro familias y el documento publica el desglose. El test se contrasta contra `NORM_CATALOG` y no contra una lista escrita a mano: si aparece una familia nueva, la exige en vez de conformarse con las que ya conocía.
- **`docs/sdd/` se publica como documentación derivada y ocho de sus catorce generadores devolvían una constante literal** — `return "..."` con la prosa incrustada y cero lecturas del registro. Es peor que documentación escrita a mano, porque *parece* generada: nadie la revisa como texto, ninguna puerta puede cazar su desfase, y `--force` la reescribe idéntica dando sensación de refresco. No se arregla fingiendo: se declara. La lista se calcula por AST sobre el propio fuente —una tabla a mano sería el mismo defecto—, `--check` la publica en `constant_generators`, y el test la congela en una baseline **que solo puede encoger**, igual que hace `vault_noop_audit` con AP-37. Convertir prosa constante en derivación real es trabajo por documento; lo que importa mientras tanto es que nadie pueda añadir el noveno sin que salte una puerta.

**Anotado, no corregido:** `vault_backup_base64` y `vault_restore_base64` siguen siendo las únicas dos tools del catálogo sin fichero en `scripts/` — implementación exclusivamente en Node, así que la CLI de Python las rechaza con un `TOOL-RUNTIME` explícito en vez de fingir que puede ejecutarlas. Eso es correcto y está guardado, pero significa que `vault_smoke` no las ejerce nunca.

---

### v39.4 — 2026-08-05 `git: 2cb22b1`

**La capa por la que un agente descubre el estándar, con contrato ejecutable**

La investigación que abre esta versión preguntaba si la CLI, las tools y el MCP estaban al día. Lo están **por construcción**: los dos despachan desde el catálogo derivado en vez de una lista mantenida a mano, así que una tool nueva les llega sola. Todo el desfase vivía en la única capa que se mantiene a mano y que no miraba ninguna de las seis puertas — la de skills.

**Corregido**

- **Grupo 37 — Skills, y AP-42 sobre la puerta de entrada.** Una skill vive en `agent/skills/<nombre>/SKILL.md` y se descubre por convención de ruta, sin instalación. Eso es exactamente lo que la dejó fuera: durante cuatro versiones `vault-sdd-init` tuvo definición, entrada en `docs/SKILLS.md` y tests de contrato propios, y ninguna entrada en `tools-catalog.json` ni en `00_System/tool-spec.json`. `--check-contracts` verifica catálogo → contrato, de modo que lo que falta en ambos no lo echa en falta nadie. El grupo publica las skills como cualquier otra tool, y `tests/test_skills_catalogo.py` fija la regla en las dos direcciones: toda skill del directorio tiene entrada en el catálogo, y toda entrada tiene contrato.
- **AP-47 sobre la documentación del propio estándar.** `docs/sdd/` se genera derivando el rango de antipatrones de `NORM_CATALOG` en cada ejecución, así que el fichero recién escrito nunca miente — y por eso nadie miraba el de la ejecución anterior, que es el que se commitea. Medido al añadir la puerta: `04-antipatterns.md` anunciaba `AP-01..AP-35` y el índice del `README.md` `AP-01..AP-25`, con el registro en `AP-01..AP-47`. Un mes de desfase y tres releases. `vault_sdd_init --check` compara disco contra registro leyendo la etiqueta **con la misma expresión que la escribe** (AP-44) y devuelve 1 si difieren; un test lo corre sobre el artefacto real que se commitea, no sobre uno sintético.
- **`--force` pisaba el único documento escrito a mano.** Lo descubrió la regeneración que la puerta anterior forzó: `git diff --stat` acusó 104 líneas borradas en `docs/sdd/gaps.md` —85 hallazgos redactados a mano, la tabla de estado de FASE 0 y las de prioridades—. `gaps.md` es el único de los 14 declarado *manual fill*, y su preservación estaba condicionada a `and not args.force`. La restricción publicada («no pisa documentación manual») no tenía excepción escrita; el código sí la tenía, y las dos cosas se leen igual de bien hasta que alguien usa la bandera. `--force` levanta la **idempotencia de lo generado**, no el permiso para pisar lo escrito a mano. El test se hace sobre el fuente y no sobre el comportamiento, porque el defecto es de condición: afirma que la línea que decide no menciona `force`.
- **`vault_sanacion` — el plan de 12 fases, medido.** `docs/MODO-AGENTICO-SANACION.md` describe el recorrido, pero la decisión de qué fase aplica se tomaba leyendo el documento y mirando el vault a ojo, sin quedar escrita en ningún sitio. Ahora sale con veredicto, evidencia, tool que la ejecuta y la decisión que ninguna tool toma. Dos defectos salieron solo al ejecutarla: (1) `issues.*` del audit son **listas de hallazgos, no cifras** — el primer intento exigía `int` y dejó siete de las doce fases en `unknown` sin que nada fallara, de ahí que `phases_unknown` vaya en el envelope y disjunto de `phases_apply`: una fase que no se pudo medir es una fase que sigues debiendo; (2) la fase 5 es encoding roto, no normalización tipográfica — contar comillas tipográficas y em-dash, que este estándar escribe a propósito, daba 106 notas «afectadas» de 111, y una fase que siempre aplica es una fase que nadie lee.
- **AP-37 sobre el propio generador.** `vault_sdd_init` devolvía `ok` sin decir cuánto había escrito, así que una ejecución que no generó nada era indistinguible de una que generó los 14 documentos. El envelope publica `written`/`written_count` y, aparte, `preserved` — `gaps.md` preservado no es `gaps.md` escrito, y sumarlos en un total amable habría vuelto a esconder justo lo que la corrección anterior destapó.

**Contrastado contra un vault ajeno** (regla 7): `vault_sanacion` sobre un vault de fuera devolvió 232 notas, 199 violaciones de norma, 146 enlaces rotos, 4 secciones sin carpeta e `index_stale` con 311 en disco frente a 290 indexadas — y la fase 9 limpia. Que discrimine, y no que aplique todo, es la única evidencia de que mide algo.

**Anotado, no corregido:** el `04-antipatterns.md` regenerado cubre las familias AP y CN, y no contiene ninguna aparición de `PAT-6` ni de `SP-03` — las familias PAT y SP quedan fuera del catálogo generado aunque la cabecera escrita a mano las anunciaba. Queda registrado aquí en vez de arreglado en esta versión.

---

### v39.3 — 2026-08-05 `git: 0b63840`

**El camino de ejecución, comprobado por donde se ejecuta**

Las versiones anteriores auditaron lo que el estándar **escribe**. Esta audita **cómo llega a escribirlo**: el runner, el contexto de ejecución y el write path. Ninguno de los cuatro defectos estaba en una tool concreta — los cuatro estaban en el camino que comparten todas, que es exactamente por qué ninguna suite los veía.

**Corregido**

- **El runner MCP no tenía un solo test.** Es el único punto por el que un agente real toca el estándar —89 tools detrás— y llevaba desde v37 sin nada que lo ejerciera. Cuatro defectos, todos reproducidos antes de tocar nada: (1) el proceso hijo heredaba la codificación de consola de Windows, así que cualquier carácter fuera de cp1252 —el `→` de la matriz de trazabilidad, el `≥` de la señal de AP-17— mataba la tool con `UnicodeEncodeError`, y los acentos, que sí existen en cp1252, salían como mojibake dentro de un JSON con exit 0; (2) un `exit != 0` descartaba el envelope y devolvía «exited with code 1», justo cuando las puertas `--strict` devuelven 1 **con el informe completo** por diseño — el agente perdía el diagnóstico precisamente cuando lo necesitaba; (3) el timeout estaba fijo en 120 s sin variable, así que las tools largas que el propio repo reconoce (`vault_smoke`, `vault_onboard`) eran inalcanzables por MCP; (4) el hijo arranca con `cwd=scripts/`, de modo que un `--file src/foo.ts` del usuario resolvía a `scripts/src/foo.ts` — leía un fichero que no existe o, peor, otro que sí. `tests/test_mcp_runner.py` levanta una sesión JSON-RPC real por stdio y afirma sobre la respuesta, no sobre el código del runner.
- **Una sola verdad para «cuál es el vault».** `CLAUDE.md` declaraba `vault_io.get_vault_root()` como fuente única y el código no cumplía su propia tabla: 89 de 98 módulos hacen `from vault_io import VAULT_ROOT` y derivan sus rutas **en el import** (`CODE_DIR = VAULT_ROOT / "11_Code"`), congelando un `Path` literal. Medido: tras `set_vault_root()`, `get_vault_root()` devolvía el vault nuevo y `vault_audit.VAULT_ROOT` seguía en el viejo — o sea, la API pública de cambiar de vault mentía sobre lo único que importa, dónde se lee y se escribe. Un proxy perezoso sobre `VAULT_ROOT` **no** habría arreglado el caso: no alcanza a las constantes ya derivadas de él. `set_vault_root()` reancla las constantes de los módulos ya importados y publica cuáles tocó en `rebound_constants()`, para que una operación que reescribe estado de módulos sea auditable en vez de mágica.
- **Contención en el write path (AP-36).** Trece sitios escribían con `open(..., "w")` directo, saltándose a la vez el escaneo de secretos, el saneado de encoding y el temp+replace. Doce migrados; el decimotercero —`vault_mcp_catalog`, que escribe `tools-catalog.json`, artefacto del repo y no del vault— queda declarado como la única excepción, en el test, para que cualquier otra aparezca en vez de colarse. El peor de los doce era `vault_security_scan`: **la tool que existe para encontrar secretos los persistía en claro**, con el fragmento vulnerable entero, por la vía que no escanea. Al enrutarla por el write path se descubrió además que tenía su propia `redact_secrets` por longitud, distinta de la del registro por formato: dos criterios para el mismo secreto (AP-05), y el informe se caía al escribirse. Y el escáner fallaba abierto **en silencio** (`except Exception: pass`): un guard roto dejaba de proteger sin que ningún envelope lo dijera. Ahora la escritura sigue pasando —un bug del guard no puede tirar el estándar— pero queda registrada en `vault_io.scanner_degradations()` y en `00_System/scanner-degraded.jsonl`.
- **AP-46 — frontmatter a mano.** Ver la sección de la norma. Se valida la salida en el único punto por el que todas las escrituras pasan, en vez de reescribir los 26 constructores.
- **AP-47 — el índice dejó de reflejar el disco.** Ver la sección de la norma. El estándar aplica ACID sin nombrarlo: **A** con temp+`os.replace` en `atomic_write_text`, **I** con el lock de directorio de `vault_io.file_lock`, **C** con el catálogo de normas y las auditorías. La `C` era la floja, y no por la elección de consistencia eventual —que es de diseño, y normativa: sin base de datos, sin embeddings, sin servicio externo— sino porque **nadie medía el desfase**: `vault_reindex --check` comprobaba `len(notes) > 0` y aprobaba un índice con una entrada sobre trescientas notas. Se sustituye por `index_coherence()`, que contrasta las dos direcciones contra el disco y comparte enumerador con la reconstrucción para que el check no pueda medir algo distinto de lo que el fix arregla (AP-44).
- **La D, declarada como decisión y no dejada como omisión.** Cero `fsync` en todo el repo: `atomic_write_text` daba atomicidad pero no durabilidad, y entre el `os.replace` y el volcado real del sistema de ficheros hay una ventana en la que un corte deja la nota truncada. La elección es **no pagarla por defecto** —el contenido de un vault es reconstruible (git, el proyecto de origen, `vault-backups/`) y hay tools que escriben cientos de ficheros por pasada—, y ofrecerla con **`VAULT_FSYNC=1`** para quien escriba sobre almacenamiento volátil. Lo que cambia no es el comportamiento por defecto: es que ahora hay una palanca, la decisión está escrita donde se toma, y un test la fija — una omisión y una decisión se ven idénticas en el código si nadie escribe cuál de las dos es.
- **Nombres de dispositivo reservados de Windows.** Salió al ejecutar, que es la única forma en que salen estas cosas: un test de durabilidad llamó `con.md` a su fichero de control y **se colgó para siempre en vez de fallar**. `CON`, `PRN`, `AUX`, `NUL`, `COM1`–`COM9`, `LPT1`–`LPT9` son dispositivos, no ficheros, y la reserva ignora la extensión. Medido: `Path("con.md").exists()` devuelve `True` en un directorio vacío, `os.lstat` da `st_mode=S_IFCHR`, la escritura se va a la consola y cualquier lectura bloquea esperando entrada. Una nota titulada «CON» o «Aux» producía por slug exactamente eso. Es la peor forma de fallo que puede tener un vault —el proceso que lo abra no muere ni avisa— y el estándar se desarrolla en Windows sin que nadie lo hubiera escrito nunca. `_rechazar_nombre_reservado` lo bloquea en el write path, junto a `_rechazar_traversal`, y prohíbe el **nombre**, no el prefijo: `console.md` y `contrato.md` siguen siendo notas normales.
- **`degraded[]` en `vault_audit` y `vault_onboard` (AP-37).** Veinte `except Exception` se tragaban lecturas fallidas: nueve en el audit sobre notas, once en el onboard sobre ficheros del proyecto. Saltarse el fichero es correcto —ninguna de las dos puede caerse porque algo esté bloqueado—, pero hacerlo en silencio **invierte el resultado**: cada nota ilegible es una nota que no aporta hallazgos, así que el `healthScore` *sube* cuanto menos se consigue leer, y un vault con permisos rotos se audita como un vault sano. En el onboard el efecto es peor todavía, porque queda escrito: un `docker-compose.yml` ilegible acaba en el vault como «el proyecto no tiene infraestructura», que es una ausencia afirmada sin haberla comprobado. No cambia el comportamiento —se sigue saltando— sino lo que el envelope sabe: `degraded[]` va junto al score y no dentro de `issues`, porque no es un hallazgo del vault sino **el alcance de la medida**.
- **Actualización perdida en el registro de tags de código.** `vault_code_tag` leía el registro entero, lo mutaba y lo guardaba: `atomic_write_json` garantiza que nadie vea el fichero a medias, pero no que nadie pierda una actualización — dos procesos definiendo tags distintos a la vez leen el mismo estado y el segundo escribe encima del primero, sin que nada lo diga. Se serializa el ciclo completo con `file_lock`, que es lo que `vault_tags.record_new_tags` ya hacía con la bitácora de vocabulario: dos acumuladores equivalentes tenían dos criterios de concurrencia distintos (AP-05). El lock es reentrante por hilo a propósito, porque `--define --files` llama a `_apply` desde dentro y un lock no reentrante habría matado la operación por timeout.

**Contrastado contra vaults ajenos** (regla 7): AP-46 sobre 377 notas de tres vaults de fuera devolvió un hallazgo real y cero falsos positivos — un ADR cuyo `title:` sin comillar rompía el YAML entero, con `status: implementado` y dos meses de antigüedad. AP-47 sobre el mismo vault: `311 en disco / 290 indexadas`, mientras `vault-sandbox` —recién reconstruido— queda limpio, que es exactamente el reparto que la regla 7 predice.

---

### v39.2 — 2026-08-05 `git: a48bf33`

**Tres defectos que solo un proyecto ajeno podía enseñar**

Ninguno de los tres es nuevo: llevaban versiones en el código. Salieron a la vez, y solo al ejecutar el onboarding contra un repositorio real —en español, en C#, escrito por otra gente y con otros supuestos—. Es la regla 7 aplicada por tercera vez, y la tercera vez que devuelve lo mismo: `vault-sandbox/` lo genera este repo, comparte sus supuestos y por eso **no puede** exhibir una discrepancia. Un vault de pruebas en inglés no tiene un solo carácter que transliterar.

**Corregido**
- **El slug es uno solo, y translitera.** `vault_onboard._slug` casaba `[^a-z0-9]+`, que no transliteran los acentos: los borra. «Características principales» daba `caracter-sticas-principales.md`; «Índice», `ndice.md`. Al buscar el fallo aparecieron **22 implementaciones de slug** repartidas por `scripts/`, en dos familias divergentes —una conservaba los acentos en el nombre de fichero, la otra los borraba—, y ese era el defecto de verdad: no había fuente única. Es la misma forma que `vault_folder_registry` con sus 13 secciones de 22, y se cierra igual. `vault_lib.slugify` translitera vía NFKD y las 21 copias delegan en ella conservando su nombre y su truncado; `vault_write.slugify` se anota como excepción justificada —usa `vault_encoding.sanitize_filename`, que es otro contrato, el del write path canónico— y el guard verifica que la excepción siga teniendo módulo detrás. Un alfabeto sin equivalente ASCII (CJK, cirílico) **se conserva**: plegar acentos no es exigir ASCII, y borrarlo dejaría la nota en un fichero sin nombre. `vault_io.normalize_stem` pliega acentos también, para que `Índice.md` —escrita antes— e `indice.md` —la que se derivaría hoy— sean la misma nota y no dos.
- **`vault_migrate_docs` escribía siete líneas y perdía el resto.** La distribución cortaba por `split("
", 8)` y se quedaba con `[:7]`: frontmatter **sin el `---` de cierre** y cuerpo entero descartado. De ahí que la nota migrada fuese la única `missingFrontmatter` del vault — el generador suspendía la auditoría de su propio estándar porque nadie releía lo que escribía (AP-44, otra vez). Además componía el destino bajo `10_Migrated/` cuando el clasificador ya lo devuelve relativo a la raíz: el fichero acababa en `10_Migrated/10_Migrated/indirect/`, y para los destinos que **no** son de migración (`03_Decisions`, `07_Knowledge/apis`) el efecto era peor que un segmento repetido — la nota se quedaba enterrada justo en la carpeta de la que la distribución existe para sacarla. Y escribía con `write_text` directo: al pasar a `atomic_write_text` la migración del mismo proyecto **se detuvo con cuatro bearer tokens detectados en el README**, que en la corrida anterior habían entrado al vault sin que nada dijera nada. El envelope gana `distributedFiles[]` con la ruta real de cada fichero: con solo conteos no se podía comprobar **dónde** aterrizó nada, y por eso el destino duplicado sobrevivió — la salida decía «1 indirect» y eso era cierto.
- **AP-17 confundía un contrato con su implementación.** En C#, Java o TypeScript, `IRateLimitService` es la interfaz y `RateLimitService` la clase que la cumple: dos artefactos, dos notas. El detector comparaba títulos en minúsculas, y bajar la `I` borra el único carácter que los distingue — la similitud salía ~0.98 **siempre**. El primer proyecto .NET onboardeado devolvió 8 pares, los 8 de esta forma; cualquier vault de .NET, Java o TypeScript los dispara en proporción a su número de servicios, o sea que la norma se volvía ruido justo en los vaults más grandes. **Bajar el umbral no era la solución**: habría escondido el síntoma y cegado la norma frente a los duplicados de verdad. Lo que estaba mal era el criterio de comparación. `vault_audit._MARCADORES_DE_CONVENCION` registra los marcadores de rol —prefijos `I`, `Abstract`, `Base`, `Default`, dobles de prueba `Mock`/`Fake`/`Stub`, Null Object `Null`/`Noop`; sufijos `Impl`, `Implementation`, `Interface`—, admitidos a los dos lados del par. `Async`, `Secure` y `Cached` se dejan **fuera a propósito**: describen una variante, no un rol dentro del mismo contrato, y ampliar la lista hasta que no quede ningún par sería apagar la norma en vez de afinarla. Sobre el mismo proyecto: 8 pares → 3, y los 3 restantes son exactamente los que merecen ojo humano.

**Verificación** — mismo repositorio ajeno, vault nuevo: **`healthScore` 83 → 90**, 0 `missingFrontmatter`, 0 `missingType`, 0 `missingStatus`, 0 violaciones de norma, 0 errores Mermaid, `canonicalShadow` 8 → 3, nombres de fichero legibles. El proyecto de origen quedó intacto (`git status` vacío, `HEAD` sin mover): el onboarding **lee**, y escribe solo en el vault. 1337 tests.

---

### v39.1 — 2026-08-05 `git: abb7026`

**Poblar un vault desde un proyecto existente — `vault_onboard` publicada y saneada, AP-45**

**Agregado**
- **`vault_onboard` en el catálogo MCP** (Grupo 31 — Bootstrap), con contrato en `00_System/tool-spec.json` (`internal` → `active`), sección en `scripts/README.md`, ejecución en `vault_smoke` y `tests/test_vault_onboard.py`. Cierra **AP-42 sobre sí misma**: la tool llevaba versiones documentada en este manifiesto y no se había ejecutado nunca. La primera ejecución real, contra un repositorio ajeno al estándar, devolvió nueve defectos, y el peor no era ninguno por separado — **las 54 notas que producía nacían todas en `missingType`**: el estándar suspendía lo que su propia tool acababa de escribir. Ninguno se habría visto contra `vault-sandbox/` (corolario de AP-44).
- **`AP-45` — cobertura sin evidencia: la nota existe para llenar la sección** (high, `guard+audit`): una nota se crea porque una sección estaba vacía, no porque hubiera algo que afirmar; su cuerpo son encabezados y marcadores de pendiente y no enlaza con nada. Sube la cobertura y baja la fiabilidad. **Es más cara que la ausencia, porque la ausencia sí se ve**: un hueco invita a llenarlo, un relleno declara que ya está hecho. El guard exige las **dos** condiciones —cuerpo vacío tras quitar andamiaje **y** sin wikilinks salientes—, porque cada una por separado tiene usos legítimos: una nota de puros enlaces es un índice temático, un primer con `status: template` es andamiaje declarado, un índice de sección vacío refleja la sección y reportarlo es culpar al espejo. El marcador se reconoce como **línea entera**, no por prefijo: el primer intento sí lo hacía y se tragaba «Pendiente de revisar el retry, pero el flujo ya está descrito arriba» —una frase que afirma dos cosas—, que es el mismo defecto de `PLACEHOLDER_PATTERNS` en `vault_audit`, o sea AP-44 otra vez. `tests/test_ap45_cobertura_sin_evidencia.py` (20 tests), la mitad dedicados a la frontera. Contrastada contra seis vaults ajenos: cero falsos positivos.
- **Modo agéntico de onboarding (`docs/MODO-AGENTICO-ONBOARDING.md`).** Contraparte del modo de sanación, y con la regla invertida: allí **nada se borra**, aquí **nada se inventa** — y es más difícil, porque el incentivo empuja al revés (borrar duele y se nota; poblar de más sube el conteo y el health score). Documenta el orden —`vault_migrate_docs` **antes** que `vault_onboard`, para que el onboard no reescriba peor lo que ya estaba escrito a mano— y las decisiones que ninguna tool toma: un commit no es un ADR, un `TODO` no es una nota de observabilidad —lo es el inventario—, un módulo no merece nota por existir sino porque otra cosa lo referencie, y lo reconstruido nace `stub` o `draft`, nunca `implemented`.

**Corregido**
- **Cuatro secciones invisibles en el grafo.** `vault_graph`, `vault_delta` y `vault_graph_merge` llevaban `VAULT_SECTIONS` congelada en 18 de 22: las notas de `17_Preferences`, `18_Bugs`, `19_Audits` y `20_Quarantine` **no existían en `graph.json`** — ni como nodo, ni como enlace, ni como hallazgo. Derivadas ahora de `vault_registry.ORDERED_SECTIONS`, junto con `vault_folder_registry.STANDARD_SECTIONS` (13 de 22) y las listas embebidas de `vault_write._SECTION_TYPE_MAP` y `vault_audit._SECTION_TOOL_HINT`. `tests/test_registry_derivation.py` añade el guard que caza la enumeración **incompleta** —casi todas las secciones y justo las últimas ausentes—, que es la forma en que esta deriva pasa desapercibida: no rompe nada, solo deja la sección nueva sin tratar.
- **Los nueve defectos de `vault_onboard`**, en el orden en que se encadenaban: frontmatter sin `type:` (las 54 notas en `missingType`); escritura sin releer, ahora verificada con `yaml.safe_load` desde el disco (AP-44); ocho conceptos de relleno y cinco ADRs `adr-00N-retroactivo` sin nombre, ahora omitidos y **declarados** en `skipped_no_evidence` (AP-45, AP-07); `--max-commits` presentado como hecho del proyecto —`total_commits: 500` con `warnings: []` sobre un repo de 626—, con el efecto de que la reconstrucción devolvía **una** fase sobre cinco meses; fases separadas ahora por **tags**, donde el proyecto dijo que algo cambió, y no por huecos de calendario que en desarrollo continuo no existen; un contribuidor inventado por un `|` en el asunto de un commit; README con BOM leído con `utf-8-sig` y validado contra la ruta del proyecto; módulos duplicados (`browsermanager` y `browser-manager`) deduplicados por `vault_io.normalize_stem`, el criterio del consumidor; diagramas validados con `vault_mermaid_check` antes de escribirse; y 12 de 22 secciones tocadas, ahora 17 más tres vacías por diseño. Resultado medido sobre el mismo repositorio: **57 notas, `healthScore` 96, cero violaciones de norma, cero deuda de metadatos, 626 commits reales, tres fases con nombre.**
- **Conflicto entre AP-03 y AP-45 resuelto.** `AP-03` penalizaba los índices de sección vacíos, pero `18_Bugs`, `19_Audits` y `20_Quarantine` están dirigidas por eventos y estar vacías es su estado correcto mientras no haya pasado nada: una norma pedía llenar lo que la otra prohíbe inventar. `vault_audit._SECCIONES_POR_EVENTO` lo resuelve a favor de AP-45, y las tools que pueblan un vault declaran ese vacío en `sections_left_empty_by_design`. **El vacío declarado es información; el vacío sin declarar es ambiguo, y por eso se rellena.**

**Sin cambios de contrato.** Ninguna tool, norma ni sección eliminada. `vault_folder_registry.STANDARD_SECTIONS` conserva su nombre como alias derivado.

---

### v39.0 — 2026-08-05 `git: 00731c6`

**Marco de Datos y Gobernanza explícito + guard anti-drift + consolidación del changelog**

**Agregado**
- **Sección `## Marco de Datos y Gobernanza`** en el manifiesto, ubicada antes de `## Estructura del Vault` por ser la carta de presentación del estándar. Contiene: Tríada CIA declarada como pilar con su efecto medible por eje, los 8 Fundamentos de Datos con campos verificados y nº de tools, las 9 dimensiones de Data Quality con escala y umbral, **Principios FAIR** y **las V's del Big Data** (ambos ausentes por completo hasta esta versión), estados y ciclo de vida con diagrama de transiciones, los tres planos de versionado, la cadena de trazabilidad y auditabilidad, gobernanza, cobertura ISO con formato de cita unificado, y la **matriz de trazabilidad** concepto → métrica → umbral → tool → artefacto → enforcement (20 filas).
- **Abstract ejecutivo** `## Qué es este estándar` al inicio del documento: qué es, qué problema resuelve, qué garantiza, qué NO es y cómo se consume. El manifiesto pasa a funcionar como representación pública del estándar y no solo como referencia de tools.
- **Registros canónicos en `vault_fundamentals.py`:** `CIA_TRIAD` (3), `FAIR_PRINCIPLES` (4), `BIGDATA_VS` (6), `ISO_COVERAGE` (13) y `TRACEABILITY_MATRIX` (20 filas), más el mapa `FRAMEWORK_REGISTRIES` y el helper `framework_ids()`. Mismo shape que `FUNDAMENTALS` — id estable, descripción, mecanismo real y tools que lo implementan.
- **`vault_fundamentals --framework`:** genera `00_System/data-framework.json` + `data-framework.md` con el marco completo. **`--matrix`:** emite la matriz de trazabilidad.
- **`vault_norms --check-framework [--spec]`:** guard anti-drift que falla si el manifiesto y el registro canónico se desincronizan en cualquiera de las dos direcciones. Es la corrección estructural del patrón que dominó v31–v34.3: documentar sin ejecutar.
- **Política de no-derogación** declarada explícitamente en el manifiesto y en este changelog: ninguna tool, norma, sección ni entrada se elimina. Lo reemplazado se marca `superseded_by:` conservando su contrato y la razón del cambio.
- `tests/test_data_framework.py`: cobertura de los registros, unicidad de ids, existencia de las tools citadas, cobertura de las 9 dimensiones DQ y test anti-drift contra el manifiesto.
- **Contrato de tools dentro del vault (AP-36):** `tool-spec.json` pasa de `scripts/` a **`<vault>/00_System/tool-spec.json`**, resuelto por `vault_io.tool_spec_path()`. `resolve_tool_spec()` conserva la ubicación legacy como fallback **de solo lectura** (no-derogación: la ruta antigua sigue siendo un contrato válido para vaults no migrados). La escritura es atómica vía `atomic_write_json`.
- **Trazabilidad de la detección de raíz:** `vault_io.vault_root_origin()` etiqueta cuál de las 5 ramas resolvió el vault (`env`, `sibling_vault_dir`, `sibling_vault_dir_fresh`, `scripts_inside_vault`, `spec_repo_sandbox`, `repo_root_fallback`) y `vault_root_is_confident()` distingue detección real de suposición. Nueva variable de entorno **`VAULT_STRICT_ROOT`**: convierte el fallback silencioso a la raíz del repo en `RuntimeError` explícito.
- **`vault_norms --audit --strict`:** exit code 1 ante violaciones, para usarse como gate de CI.
- `tests/test_vault_containment.py` (23 tests): detección de raíz y su confianza, ausencia de escrituras en tiempo de importación, contaminación a N niveles, ubicación del contrato y protección del wipe de `vault_restore`.
- **Grupo 34 — Memoria de Contexto (5 tools):** el eje `consulta → contexto`, complementario al eje `escritura → gobernanza` que ya cubría el estándar. `vault_preferences` (contexto estable del usuario, `strength must|should|may`, revocar marca `status: revoked` y no borra), `vault_query_parse` (lenguaje natural → consulta estructurada, determinista, sin modelo), `vault_subgraph` (K semillas / N saltos con decaimiento por salto y peso por predicado), `vault_context_pack` (empaquetado bajo presupuesto de tokens con scoring léxico + grafo + actualidad + CIA) y `vault_ingest` (ingesta gobernada, única con superficie de escritura, con preflight anti-poison no desactivable). Ninguna introduce base de datos, embeddings ni servicio externo.
- **Sección `17_Preferences/`** con 5 subcarpetas (`workflow`, `style`, `tooling`, `constraints`, `domain`), registrada en `vault_registry` con `owner: vault_preferences`. Es la primera sección nueva desde v33.
- **Grupo 36 y secciones `18_Bugs/`, `19_Audits/`, `20_Quarantine/` — derivadas de medir, no de diseñar.** Salen de censar **17 vaults reales en producción (2.929 notas)**: los agentes ya estaban escribiendo estas tres cosas y, al no existir sección, las repartían entre `02_Observability`, `07_Knowledge` y carpetas que se inventaban sobre la marcha — `docs/` (30 notas en 2 vaults), `scripts/` (10 en 4), `certificates/`, y tres `scripts.bak-*` de fixes fallidos. Una nota sin sitio no desaparece: aparece en cualquier sitio.
  - **`18_Bugs/`** (`vault_bug_save`): un error es un *evento observado* —para eso está `02_Observability/errors`— y un bug es un *defecto que se persigue hasta cerrarlo*. Sin sección propia el ciclo vivía en tres notas inconexas: síntoma en observabilidad, causa en conocimiento, corrección en decisiones. La fase **es** la subcarpeta (`open/`, `root-causes/`, `fixed/`), así que estado y ubicación no pueden divergir; y `causes`/`caused_by` son aristas **tipadas**, no un `related` genérico — es la diferencia entre "estas dos notas se mencionan" y "esta explica aquella".
  - **`19_Audits/`** (`vault_tags`, `vault_audit`): la bitácora. `vocabulary/` es un registro **append-only** de cada término introducido, con quién y cuándo. Es la respuesta al hallazgo de que la tasa de invención de tags **no decae**: 1.180 tags distintos, 45% usados una sola vez, y un ritmo de invención plano (37% → 36%) a lo largo de tres meses. Un vocabulario que converge tiene esa curva bajando; plana significa que cada sesión arranca sin memoria de la anterior.
  - **`20_Quarantine/`** (`vault_quarantine`): existe porque **la alternativa a retener no es limpiar, es borrar**, y aquí nada se borra. La nota se **mueve** (dos copias de una nota dudosa es peor que una: la que queda fuera se sigue leyendo como contexto válido), el origen viaja tanto en el frontmatter como en el ledger append-only, y restaurar sobre un origen ocupado falla en vez de sobrescribir.
- **`AP-26`..`AP-30` registrados en `NORM_CATALOG`** (completitud de frontmatter: tags, `type`, bloque YAML, `status`, clasificación CIA). Estaban aplicados por `vault_audit` desde v30 sin entrada canónica — el catálogo pasa de 43 a **48 normas** y la numeración de antipatrones queda contigua de `AP-01` a `AP-36`. Sin cambios en el comportamiento del audit.
- **Camino de migración reparado:** `_version_index()` solo aceptaba coincidencia exacta contra `VERSION_ORDER` (versión mayor, `"v39"`) mientras `CURRENT_VERSION` trae minor (`"v39.0"`); el índice salía `-1` y `--to latest` no aplicaba **ninguna** migración, reportando `ok: true`. Añadidas las migraciones `v37`, `v38` y `v39` — esta última crea `17_Preferences/` y sus 5 subcarpetas en vaults preexistentes. `tests/test_standard_upgrade_path.py` (9 tests) incluye un guard: una sección en el registro sin migración que la cree hace fallar la suite.
- **Skill `vault-sdd-init` alineada:** el rango de antipatrones se derivaba con `len(aps)` (el conteo, no el máximo) y el detector de drift estaba clavado en `AP-01..AP-25`, ciego a todo lo posterior. Ahora ambos se derivan de `NORM_CATALOG` y el drift se calcula por contiguidad. `docs/SKILLS.md` documenta instalación y ciclo de vida; `SKILL_MANIFEST` queda anotado `superseded_by:` (constante declarada en v36 y nunca escrita). `tests/test_skills_contract.py` (9 tests) exige que toda definición en `.claude/skills/` tenga entry point y que sus flags existan en el `argparse` real.
- **`vault_doc_counts` — ninguna cifra de la documentación se escribe a mano.** Guard anti-drift que deriva del registro canónico cada número que describe el estándar (tools activas, grupos, normas, antipatrones, secciones, scripts, tests) y falla si un documento miente. El changelog y la tabla de versiones quedan fuera del escaneo: sus cifras son historia correcta para su versión, no drift. Destapó, entre otras, "34 grupos" cuando el registro tenía 35 y "43 normas" cuando ya eran 48. `tests/test_doc_counts.py` (10 tests) y paso propio en CI. La lista de documentos vigilados se amplió después a `cli/README.md`, `cli/COMMANDS.md` y `mcp/PLAN.md` — escritos a mano y repitiendo las mismas cifras, eran la última posición desde la que un número podía mentir indefinidamente; el guard destapó "76 tools activas" en `cli/README.md` la primera vez que se ejecutó sobre ella. `docs/sdd/` queda fuera a propósito: se regenera desde el registro, así que su cifra no puede divergir por edición manual.
- **`vault_doc_sync` — la referencia de tools no puede quedarse atrás del catálogo.** La otra mitad del problema que ataca `vault_doc_counts`: aquella vigila las cifras, esta los nombres. Comprueba que toda tool del catálogo tenga sección propia en `scripts/README.md`, que toda clave de `GROUPS` tenga su grupo, y que el índice tenga exactamente una fila por sección con el ancla resuelta. Al introducirlo había diecinueve tools sin sección, un índice con 30 filas para 35 grupos, y una fila que apuntaba a un ancla inexistente dentro del propio documento. `--fix` regenera el índice desde `GROUPS` pero **no escribe prosa**: una tool sin sección se reporta, nunca se documenta por defecto. `tests/test_doc_sync.py` (11 tests) y paso propio en CI.
- **Un solo vocabulario de grupos.** Convivían tres: la etiqueta `group` de cada tool en `TOOLS_CATALOG`, la clave de `GROUPS` y el título de sección de `scripts/README.md` ("Normas y Etiquetas" / "Normas", "Salud" / "Salud del Vault", "Vista proyecto" / "Vista del Proyecto"). Ninguno fallaba al divergir: agrupar por un campo o por el otro daba grupos distintos y ambos parecían correctos. La clave de `GROUPS` pasa a ser la única, con guard en `tests/test_registry_derivation.py`. Destapó además que `vault_env_matrix` declaraba el `group_id` de Release siendo de Infraestructura.
- **`vault_mcp_catalog --check-contracts` — el catálogo y los contratos dejan de poder divergir.** Tercer guard de la misma familia: `vault_doc_counts` vigila las cifras, `vault_doc_sync` los nombres, este los contratos. Comprueba que toda tool del catálogo tenga entrada en `<vault>/00_System/tool-spec.json` y que toda entrada que ya no está en el catálogo declare por qué sigue ahí (`status: archived | internal | orphan`) — no-derogación no es abandono. Al introducirlo faltaban **10 contratos** de tools que llevaban versiones expuestas por MCP sin nada que validara su salida (`vault_move`, `vault_graph_fix`, `vault_fix_brackets`, `vault_folder_registry`, `vault_graph_inspect`, `vault_graph_merge`, `vault_mermaid_check`, `vault_diagram_export` y las dos base64), y **15 entradas huérfanas** sin anotar: 5 archivadas desde v21–v25 que ahora conservan `archived_in` y `superseded_by`, y 10 librerías internas nunca expuestas. `declared_returns` de las diez nuevas no se inventó: se tomó de la salida real de cada tool contra `vault-sandbox/`. `tests/test_contract_sync.py` (8 tests) y paso propio en CI.
- **`group_id` deja de ser una cuarta numeración.** Era el último vocabulario suelto: llegaba hasta 33, dejaba grupos enteros sin id (Corrección Automática, Gestión de Carpetas) y colisionaba con la del `scripts/README.md` — el 28 era "Normas" en el contrato y "Producción/SRE" en la referencia, así que `vault_compact_contracts` y `vault_manifest`, que lo usan para titular `## Grupo N — etiqueta`, rendían grupos con nombre y número de grupos distintos. Ahora se deriva de la numeración del README, que es la única que cubre los 35 grupos y la única que otro guard ya mantiene viva; 17 entradas renumeradas y comprobación en `--check-contracts`.
- **`AP-37` — no-op silencioso** (high, `audit`): una tool con side effects que devuelve `ok: true` sin exponer un indicador de trabajo hace una afirmación no falsable. Nace del bug de `--to latest` descrito abajo. `vault_noop_audit` audita el catálogo contra una baseline congelada en `scripts/noop-baseline.json`: la deuda histórica no bloquea, pero **no puede crecer**, y toda tool nueva nace conforme. La baseline nació con 52 tools y **cerró la versión en 0**, así que la norma dejó de ser tolerante: con la lista vacía cualquier tool con side effects y sin indicador aparece como `new_offenders` y `--strict` sale con 1. `tests/test_noop_audit.py` (10 tests) y paso propio en CI.
- **`AP-38` — vocabulario validado después de escribir** (high, `guard+audit`): un campo con vocabulario cerrado se normaliza al escribir, no en un audit posterior. La norma nace de medir el parque real —17 vaults, 2.929 notas— y encontrar **54 valores de `status` con solo el 6% canónico**, pese a que CN-03 lo audita desde v38. La causa no eran los agentes: en 1.356 ejecuciones registradas `vault_norms` **no aparece ni una vez**, y el valor no canónico más frecuente (`implementado`, 205 notas) lo escribía `vault_pattern_save`. El estándar publicaba **nueve** vocabularios de `status` en competencia y auditaba contra uno. `normalize_status()` corrige en `vault_write` y rechaza lo indecidible conservándolo en `status_note`; `DOMAIN_STATUS_VOCABS` separa el eje de dominio (`test_result`, `incident_state`…) del ciclo de vida de la nota, sin perder ningún vocabulario. Cobertura: **608 de 609** notas del parque. `tests/test_status_vocabulary.py` (133 tests), con guard de código fuente que impide que reaparezca una emisión directa.
- **`AP-39` — vocabulario abierto sin memoria** (medium, `guard+audit`): los tags admiten términos nuevos, pero el que se introduce queda registrado. El mismo censo midió **1.180 tags para 6.358 usos**, el **45% usado una sola vez**, 55 familias de casi-duplicados (`ci-cd`/`cicd`/`ci_cd`) y una **tasa de invención plana durante tres meses** (37% → 36% → 34% → 27% → 36%): ninguna sesión hereda el vocabulario de la anterior. La causa estaba otra vez en el código — la sugerencia de `vault_write` leía `registry["tags"]`, una clave que el tag-registry no tiene, y llevaba versiones sin dispararse. A diferencia de AP-38 la respuesta no es rechazar (rechazar un vocabulario abierto empuja a omitir el campo, y se rompe AP-26): `apply_vocabulary()` colapsa lo que es la misma palabra (acentos, mayúsculas, separadores, plural) y `record_new_tags()` anota el término nuevo en la bitácora append-only `19_Audits/vocabulary/tag-ledger.json` con quién, cuándo y en qué nota. Heal: `vault_tags --backfill-ledger`. `tests/test_tag_vocabulary.py` (39 tests).
- **`AP-40` — contrato publicado que la CLI rechaza** (high, `guard+audit`): **45 de las 82 tools conciliables** publicaban en el catálogo MCP al menos un parámetro que su propio `argparse` no acepta, y como el servidor compone `--<param>` literal, más de la mitad de la superficie MCP fallaba con `unrecognized arguments` en cada invocación. Había un guard de sincronía y estaba en verde: comparaba el JSON contra el catálogo Python del que se genera, y **dos copias de la misma equivocación coinciden perfectamente**. Ahora el contrato se deriva del script: `argparse_params()` lee los `add_argument` por AST (tipo desde `action`/`nargs`, `required`, `choices`, sin posicionales) y `reconciled_params()` publica solo lo que la CLI acepta conservando la descripción escrita a mano. Audit: `vault_mcp_catalog --check-params`, incorporado a `vault_norms --audit`. Heal: `vault_mcp_catalog --sync`. `tests/test_catalog_params.py` (13 tests).
- **`AP-41` — máquina de estados declarada sin verificar** (high, `guard+audit`): `STATUS_TRANSITIONS` existía desde v38, bien formada y con test de coherencia, y **su único consumidor era ese test** — ningún script la importaba, así que una nota `archived` podía volver a `draft`. Al abrir el camino de lectura que hacía falta para comprobar la transición apareció por qué nadie lo usaba: la extracción de `id`/`createdAt` estaba **dentro de la rama del `else`**, la del caso en que la nota no existe, donde el contenido previo es la cadena vacía. Tres consecuencias medidas: cada actualización acuñaba un `id` nuevo y reseteaba `createdAt` (la nota perdía identidad en cada escritura), el `id` devuelto por la tool era un `uuid4` distinto al del archivo, y una escritura que no mencionaba `status` degradaba la nota a `draft`. Ahora el guard rechaza la transición ilegal citando los destinos válidos, la escritura sin `status` conserva el estado previo, `canonical_utc()` hace idempotente el formato de `createdAt` entre relecturas, y `vault_norms --audit` reporta desde `.history/` las transiciones ya ocurridas. Sin heal, deliberadamente: el estado actual es un hecho y el camino irregular es la información. `tests/test_status_machine.py` (21 tests).
- **`AP-42` — tool publicada sin haberse ejecutado nunca** (high, `guard+audit`): 84 de 86 tools respondían a `--help` y 31 aparecían nombradas en algún test; el resto **nunca se ejecutaba**, ni en CI ni en la suite, y aun así se publicaba por MCP. `--help` demuestra que el `argparse` se construye, nada más. El primer barrido de `vault_smoke` —el ejemplo documentado de cada tool, contra una copia desechable del vault de pruebas, exigiendo solo que termine, que emita JSON y que ese JSON tenga `ok`— dio **41 de 87 fallando**. La causa dominante, 36 de las 41, era que el `example` del catálogo usaba flags que la propia CLI rechaza con exit 2: **AP-40 trasladado a la superficie de documentación**, con el usuario copiando del README algo que no corre. El resto: contratos de salida en texto donde se prometía JSON, y dos `example` con las comillas sin cerrar que ni siquiera se dejaban convertir en una línea de comandos. Un `ok: false` bien formado aprueba —el ejemplo apunta a rutas que el sandbox no tiene y rechazarlas *es* el contrato—; lo que se persigue es el fallo mudo. Corregidas las 41, la baseline nació en **0**, así que la norma es guard duro desde el primer día en vez de deuda congelada al estilo AP-37. Las tools sin invocación posible se declaran en `SIN_SMOKE` con su motivo: una exención silenciosa sería el mismo fallo. `tests/test_smoke.py` (17 tests).
- **`AP-43` — norma sin refuerzo en el punto de uso** (high, `guard+audit`): el catálogo de normas estaba completo, versionado y con guards, y era **invisible para quien escribe**. El agente se enteraba de que una norma existe al incumplirla, y solo si era una de las 14 que previenen y no una de las 33 que se limitan a detectar en un audit que puede no correrse nunca. Una norma que no se ve en el momento de escribir no gobierna la escritura: gobierna el post-mortem. Ahora `vault_errors.wrap_main` —el único punto por el que ya pasa la salida de las 97 tools— añade a cada resultado un bloque `vault_says` derivado de `NORM_CATALOG` y del estado real de la llamada: `blocked` nombra la norma que acaba de frenarla y aclara que el rechazo *es* la norma funcionando, `wrote` dice cuántas notas cambiaron según el ledger AP-37 y qué auditar, `read` recuerda una norma de esa tool con su señal de incumplimiento. El foco **rota**, porque repetir siempre la misma la vuelve invisible a la segunda semana. Se enganchó ahí y no en cada tool a propósito: una capa que hubiera que invocar tool por tool sería el registro-que-nadie-consume, el mismo fallo que produjo `STATUS_TRANSITIONS` sin consumidor (AP-41) y un guard de catálogo que se comparaba consigo mismo (AP-40). `vault_voice --coverage` cierra el círculo: una norma sin `tools_enforcing` ni `tools_detecting` no se pronuncia jamás, y el audit la nombra. `tests/test_voice.py` (19 tests), incluido el que ejecuta una tool real y exige que devuelva `vault_says`.
- **`AP-44` — verificación autoconsistente: la tool se certifica a sí misma** (critical, `guard+audit`): salió de ejecutar el estándar, por primera vez, contra un **vault real preexistente** en vez de contra `vault-sandbox/`. Cinco tools fallaban de la misma forma —medir con un criterio propio y verificar con ese mismo criterio— y ninguna podía verse: `vault_norms` y `vault_mermaid_check` auditaban `vault-backups/` (194 de 216 violaciones y 46 de 69 errores Mermaid vivían en instantáneas congeladas, y el audit mandaba a "corregir" copias de seguridad, que es exactamente lo que destruye su valor); `vault_mermaid_check` validaba flowcharts con patrones anclados con `^` más un `continue`, así que `F --> G[Output HTML]` no definía G nunca — 23 de 23 hallazgos `undefined_node` falsos, a −2 puntos de health score cada uno, de modo que un vault con diagramas correctos no podía subir de 0; `vault_audit` leía el frontmatter con un mini-parser por líneas ciego a las listas YAML que **el propio estándar escribe**, y reportaba sin tags 45 notas correctamente etiquetadas; `vault_audit` y `vault_graph_fix` resolvían wikilinks por `title:`, campo que **Obsidian no mira jamás**, y marcaban rotos 49 enlaces que el lector abre sin problema; y `vault_init` escribía los primers sin `status`, de forma que el generador del estándar producía 18 de 18 notas que su propia auditoría reprueba. El guard detecta el síntoma inequívoco —un wikilink que solo casa por `title:`— y propone la reparación correcta: **añadir el título a los `aliases:` del destino**, no reescribir los puntos de llamada, porque el texto legible de un enlace es contenido y cambiarlo por un slug degrada la nota para bajar un contador. Es `critical` y no `high` porque un guard en verde que apunta al sitio equivocado es peor que no tener guard: dirige el trabajo hacia donde no hay problema. Corolario normativo: **toda medida nueva se contrasta al menos una vez contra un vault ajeno al estándar** — `vault-sandbox/` lo genera este repo y comparte sus supuestos, y un vault que nunca discrepa no puede revelar una discrepancia. `tests/test_ap44_verificacion_autoconsistente.py` (7 tests) y `tests/test_audit_resuelve_como_obsidian.py` (8 tests), incluido el que exige lo contrario del guard: que resolver por `title:` **siga** contando como roto.
- **Modo agéntico de sanación (`docs/MODO-AGENTICO-SANACION.md`).** El procedimiento de 12 fases para tomar un vault preexistente y dejarlo gobernado sin perder nada, derivado de la ejecución que produjo AP-44: `healthScore` 0 → 54, violaciones de norma 216 → 1, enlaces rotos 146 → 37, errores Mermaid 69 → 0, notas 232 → 235 (**ninguna borrada**). Documenta sobre todo las decisiones que ninguna tool toma: que un `[[editHandler]]` roto es una referencia a un **símbolo de código** y no una nota que falte —aplicar las 14 sugerencias de `partial_match` habría degradado el vault—, que los 36 enlaces rotos de una instantánea archivada **se quedan rotos** porque repararlos reescribe evidencia, que un enlace a una nota marcada "pendiente de crear" es el idioma de Obsidian para declarar trabajo futuro y no un error, que el `status` de una nota vieja se completa con `draft` y nunca con `implemented` —afirmar una revisión que nadie hizo deja el vault incorrecto y con aspecto de correcto—, y que `stale` subiendo de 167 a 185 **no es una regresión**: 26 notas sin frontmatter no eran evaluables para actualidad y al ganarlo entraron por primera vez en el chequeo. Regla de diseño del modo: **el subagente propone, no escribe**.
- **El indicador de trabajo se mide, no se afirma — ledger de escrituras en `vault_io`.** Es lo que hizo posible saldar AP-37 sin retocar 52 returns a mano y sin fiarse de lo que cada tool dice de sí misma: `atomic_write_text()` clasifica toda escritura como `created`, `updated` o `unchanged` en un contador **thread-local** —lo es a propósito: la CLI consolidada ejecuta varias operaciones a la vez y un contador de módulo mezclaría el trabajo de unas con el de otras—, y la tool solo expande `**write_report()` en su return. La clasificación ocurre con el texto **ya saneado**, porque compararlo contra el original daría `updated` en escrituras que el saneado deja idénticas. `written = created + updated`: reescribir un archivo con el mismo contenido **no es trabajo**, y `unchanged: 1` es la respuesta honesta que antes era indistinguible de un `ok: true`. Para el único caso que escribe en crudo a propósito —`vault_section_index`, cuyo índice no puede pasar por `atomic_write_text` sin disparar la recursión de `_auto_section_index`— existe `record_raw_write()`, que clasifica sin escribir. `tests/test_write_ledger.py` (6 tests) incluye el aislamiento entre hilos.
- **`declared_returns` completo: 0 contratos vacíos.** 658 claves añadidas sobre las 99 entradas del `tool-spec.json`. No se generaron recorriendo el AST entero —el primer intento produjo 1.045 claves incluyendo las de funciones auxiliares, un contrato que pasaría la validación mintiendo— sino desde el punto de entrada real de cada tool (`vault_<nombre>` o `main`), unido a los valores que ya había y verificado contra la salida real de las tools que construyen su payload fuera del entry point.
- **`tests/test_registry_derivation.py` (12 tests) — generalización del patrón de contiguidad.** Lo esperado se calcula desde el registro, nunca desde un literal congelado: toda tool pertenece a exactamente un grupo, ningún grupo cita tools inexistentes, la numeración de cada familia de normas es contigua, ninguna norma tiene enforcement `manual`, `STATUS_VOCAB` no está replicado como literal, y toda sección del registro es alcanzable por migración. Destapó `vault_backup_base64` / `vault_restore_base64` (declaraban grupo pero `GROUPS` no las contenía, así que todo recorrido por grupos las omitía) y `vault_code_tag` duplicada en dos grupos.
- `tests/test_context_memory.py` (76 tests): presupuesto de tokens nunca excedido, idempotencia de preferencias, determinismo del parser, contención del subgrafo, bloqueo de ingesta envenenada sin escrituras parciales, y contratos catálogo ↔ `tool-spec.json` ↔ registro.

**Corregido**
- **Tres fallos encadenados en `vault_standard_upgrade`, todos ocultos por el mismo mecanismo.** (1) `SCRIPTS_DIR` se usaba en dos ramas sin estar definido nunca; ambas vivían dentro de un `except Exception`, así que el `NameError` salía como una anotación en `standard-version.json` y la migración seguía devolviendo `ok: true`. (2) El script a invocar se reconstruía como `vault_<segunda palabra>.py`, que para `vault_fix_brackets` daba `vault_fix.py` — inexistente: el fix nunca llegó a aplicarse en ninguna migración. (3) `fixes_failed` solo se escribía cuando había fallos, de modo que un error ya corregido quedaba fijado en el registro del vault versión tras versión. Los tres son la misma patología que motivó AP-37: un resultado que no distingue el trabajo hecho del trabajo no hecho. Regresiones en `tests/test_standard_upgrade_path.py`.
- **`vault_env_matrix` declaraba el `group_id` de Release** siendo una tool de Infraestructura. Lo destapó la unificación del vocabulario de grupos.
- **Once scripts leían nombres que no existían.** `vault_graph` resolvía `move-log.json` contra un `SYSTEM_DIR` que no estaba definido ni importado en ninguna parte, y siete tools (`vault_write`, `vault_env_save`, `vault_flow_save`, `vault_infra_map`, `vault_infra_save`, `vault_requirement_save`, `vault_test_save`) usaban `datetime`/`timezone` sin importarlos; faltaban además `Any`/`Dict` en tres módulos y `safe_wikilink` en `vault_migrate_docs`. Compilan sin una queja: el `NameError` solo salta cuando la ejecución entra en esa rama concreta —en `vault_graph`, la de nodos movidos—, que es exactamente por qué llevaban versiones rotas sin que nadie lo notara. `ast.parse` no lo ve, así que el guard nuevo de `tests/test_source_hygiene.py` compara los nombres leídos contra todos los definidos e importados del módulo.
- **Cuatro tools escribían notas sin atomicidad.** `vault_infra_map` era el único sitio que creaba una nota con `open(..., "w")` directo —sin saneado de encoding, sin escaneo de secretos y sin temp+replace—, y `vault_graph`, `vault_merge` y `vault_relation_add` escribían con `json.dump`/`write_text` en crudo. Además de la atomicidad, era lo que hacía que `vault_graph` devolviese `written: 0` habiendo reescrito el grafo completo.
- **Veinte scripts con retornos de carro desnudos** (`\r` sin `\n`, estilo Mac clásico). Python los ejecuta sin protestar, pero `grep`, `sed` y `git diff` ven el archivo entero como **una** línea: el diff de un cambio de tres caracteres aparecía como "todo el archivo cambió", que es cómo una revisión deja de revisar. Normalizados a LF, con guard por script en `tests/test_source_hygiene.py`. El mismo módulo destapó que `scripts/_archived/vault_create.py` no compila desde que se archivó en v21 (`superseded_by: vault_write`); queda como deuda congelada y anotada — no-derogación dice que no se borra, no que no se sepa.
- **Artefactos de vault generados fuera de todo `vault-*`.** Causa raíz: la última rama de `_detect_vault_root()` devolvía la raíz del repo sin declararlo, de modo que `00_System/`, `99_Index/` y `vault-backups/` se materializaban junto a los scripts. Era estructuralmente invisible para AP-36 porque la contaminación caía *dentro* de `root` y se reportaba como CN-02/AP-15 genérico. Ahora la rama se etiqueta como baja confianza y el audit la señala como AP-36.
- **`vault_io` creaba directorios al importarse.** La rama spec-repo hacía `mkdir()` dentro de `_detect_vault_root()`, que corre en tiempo de importación: cualquier repo que importara el módulo recibía un `vault-sandbox/`. El `mkdir` se elimina; la creación queda a cargo de quien escribe.
- **Guard AP-36 ciego a 2 niveles.** La comprobación de contaminación solo miraba el directorio padre inmediato, justo el punto ciego del patrón legacy `Path(__file__).parent.parent.parent`. Ahora recorre `_CONTAMINATION_DEPTH = 2` niveles con deduplicación, y nueva comprobación (d) que reporta una detección de raíz de baja confianza.
- **Bug destructivo latente en `vault_restore`.** Al mover los backups dentro del vault (v38.1), el barrido previo al restore — que solo saltaba dotfiles — pasó a incluir `vault-backups/`, es decir, borraba el snapshot que estaba a punto de leer. Corregido con `_WIPE_SKIP = {"vault-backups", "vault-sandbox"}`. `LEGACY_BACKUP_ROOT` se conserva como fallback de lectura.
- **Changelog incompleto:** faltaban las entradas de **v34, v35/v36, v38.0 y v38.1** — las versiones más recientes existían solo en el banner de cabecera y en los mensajes de commit. Añadidas y reconstruidas desde `git log`.
- **Changelog desordenado:** la entrada de **v27** estaba intercalada entre v37 y v34.3. Reubicada en su posición cronológica.
- **Hashes `git: pending`** de v37 y v34.2 fijados a `c865e6d` y `3aab8e8`.
- **Ruta inexistente** en la instrucción del changelog: `docs/vault-obsidian-architecture.md` → `vault-obsidian-architecture.md`. El archivo nunca vivió en `docs/` (git no registra ningún rename), por lo que el comando documentado devolvía vacío.
- **Semántica del hash** documentada: referencia al commit que introdujo la versión, típicamente del código y no de este documento.

---

### v38.1 — 2026-07-11 `git: b1f48a4`

**Contención, idempotencia y enforcement total**

**Agregado**
- **AP-36 — Contención e idempotencia** (critical, `guard+audit`): toda operación escribe SOLO dentro del vault root, es idempotente y deja artefactos rastreables. Cierra el síntoma persistente de `00_System/` y `99_Index/` regenerándose fuera de `vault-*`.
- **`vault_norms --audit [--root]`:** auditoría automatizada que cubre AP-06/07/09/10/15/19/36, CN-02/03 y SP-01.
- **`vault_section_index --heal`:** saneamiento retroactivo de índices con formato legacy `[[stem|alias]]` en celdas.
- **`vault_io.set_vault_root()` / `get_vault_root()`:** resolución tardía del vault root — traces, tokens, locks e índices siguen al `--root` objetivo y no al detectado en tiempo de import.

**Corregido**
- **Causa raíz de la contaminación fuera del vault:** bucle auto-reforzante entre la creación de directorios de observabilidad y la detección del root por marcadores. `_detect_vault_root` ahora exige un marcador de **contenido** (`01_Projects`, `02_Observability`, `03_Decisions`, `.obsidian`) además del conteo de marcadores — `00_System` y `99_Index` por sí solos ya no bastan, porque son precisamente los que el bucle generaba.
- **Enforcement `manual` eliminado:** las 14 normas que solo existían como intención pasaron a `audit` o `guard+audit`. Catálogo final: 43 normas, **0 manual**.
- **`STATUS_VOCAB` unificado** (12 valores): resuelve la contradicción entre CN-03 (7 valores) y el ciclo de vida del spec (`draft→…→obsolete`). Fuente única en `vault_norms.STATUS_VOCAB`.
- **CN-02 vs `vault_registry`:** la norma listaba 13 secciones obsoletas frente a las 18 canónicas del registro — el propio AP-05 que la norma advierte. Ahora referencia el registro en lugar de duplicar la lista.
- **Índices sin alias:** las tablas de índice usan `| [[stem]] | Título | Tipo | Actualizado |`, nunca `[[stem|alias]]` en celdas — el formato anterior confundía a los agentes y generaba notas en blanco. Saneamiento en las tres fases: generador (durante), self-heal al escribir `index.md` a mano (después) y `--heal` (retroactivo).
- **BOM de Windows** anulaba silenciosamente bloques de frontmatter completos, produciendo falsos AP-07/CN-03. `parse_frontmatter` y `parse_frontmatter_with_body` ahora lo toleran.
- **Backups fuera del repositorio:** `BACKUP_ROOT` pasó de `Path(__file__).parent.parent.parent` a `VAULT_ROOT / "vault-backups"`. Los `.bak` de `vault_move` van a `00_System/.trash/` y los stubs de graph-fix a `02_Observability/maintenance/stubs/`.
- **`vault_mcp_catalog --check`** apuntaba a un `scripts/tools-catalog.json` inexistente y reportaba DESINCRONIZADO siempre. Repuntado al catálogo canónico `mcp/nodejs/tools-catalog.json`.
- **CI silenciosamente verde:** el paso de pytest usaba `|| echo "Some tests may not exist yet"`, silenciando cualquier fallo. Ahora es estricto y se añadió verificación de sincronía del catálogo.

**Agregado (sección)**
- `02_Observability/maintenance/` — hogar rastreable de fixes, bugs, depuraciones, reorganizaciones y stubs, para no contaminar nodos de contenido.

**Resultado medido:** 276 tests en verde · 43 normas, 0 manual · repo limpio de artefactos generados.

---

### v38.0 — 2026-07-11 `git: d0a5674`

**Robustez de frontmatter — coacción de fechas auto-parseadas**

**Corregido**
- `vault_lib.parse_frontmatter` coacciona valores `datetime`/`date` (auto-parseados por PyYAML) a strings ISO en el límite de lectura. Elimina los crashes `datetime not subscriptable` y `not JSON serializable` de `vault_audit` y `vault_reindex` sobre vaults escritos por tooling anterior — **sin migración de datos**.
- Cubierto por `tests/test_vault_frontmatter_dates.py`.

---

### v37 — 2026-07-01 `git: c865e6d`

**MCP Server Monolith + 3 nuevos validadores + Mejoras en graph tools**

**Agregado**
- **`mcp/nodejs/vault-mcp-server.mjs`:** servidor MCP monolítico con JSON-RPC 2.0 nativo. Transporte dual (stdio + SSE/HTTP en localhost:3000). Expone las 76 tools del vault como MCP tools. Cero dependencias npm — solo `node:*` built-ins. Backend dual: JS-native (~10 tools rápidas) + Python subprocess (~66 tools). Las IAs se conectan directamente sin registro en harness. Catálogo canónico sincronizado desde `vault_mcp_catalog.py --sync`.
- **`mcp/PLAN.md`:** documento de evidencia y plan de trabajo con 8 fases de implementación, arquitectura detallada, estrategias reutilizadas del codebase, y log de cambios.
- **`mcp/python/`:** directorio preparado para el equivalente Python del MCP server.
- **Table Bracket Validator:** nuevo Guard Chain validator que escanea celdas de tablas markdown en busca de `[[` o `]]` incompletos. Reporta `{row, column, cell_content, type}`.
- **Referenced Notes Validator:** validador bloqueante (no advisory) que verifica que todo wikilink en un write apunta a una nota existente con contenido real. Rechaza writes con links a stubs o notas vacías.
- **Note Has Content Validator:** verifica que una nota referenciada cumple ≥3 líneas reales y ≥10 palabras reales, reutilizando la lógica de `_check_content_gate` de `vault_write.py`.
- **`vault_graph_fix.py` mejorado:** auto-apply con thresholds descendentes (0.85 → 0.78 → 0.65 → 0.60 → 0.55), em-dash fix (usa filename stem cuando el title contiene `—`), resolución de 00_System notes, auto-fix-safe mode, stubs mode, wizard mode.
- **`vault_graph_inspect.py` mejorado:** `_stems_set` incluye tanto title-derived como filename-derived stems para resolución bidireccional de em-dash. Include `00_System/` notes en broken link resolution.

**Modificado**
- `vault_obsidian_architecture.md`: bump a v37. Agregada sección "MCP Server Monolith" con arquitectura, capas, principios, y nuevos validadores.
- `scripts/README.md`: actualizado con sección MCP y referencia al monolito.

**Resultado medido**
- ans-test/vault-ans: broken links 591→0 (-100%), syntax errors 9→0 (-100%), 32 stubs created, 212/212 tests pass.

---

### v36.0 — 2026-06-27 `git: ab1fe10`

**Sincronización de versión + registro de AP-24 y AP-25**

**Corregido**
- Versión unificada a v36.0 across spec, código y sandbox — el banner, `CURRENT_VERSION` y la tabla de versiones habían quedado desalineados.
- `AP-24` (bracket imbalance) y `AP-25` (errores de Mermaid) registrados formalmente en el catálogo de normas (`37a1a18`); hasta entonces existían como detección sin entrada en el catálogo.

> **Nota histórica:** no existe una versión **v35** publicada. La numeración salta de v34.3 a v36.0 al sincronizar spec y código. Se documenta aquí en lugar de renumerar, por la política de no-derogación.

---

### v34.3 — 2026-06-21 `git: c364e16`

**Fix de scope bug en `vault_audit._detect_broken_links`**

**Fixed**

- **`vault_audit._detect_broken_links`:** el código pasaba `content_notes` (notas que pasan el content gate) en lugar de `all_notes` (todo el universo de notas del vault). Esto causaba que los `[[wiki-links]]` dentro de archivos `index.md` y otras notas con frontmatter mínimo no se escanearan para detectar destinos rotos. Bug detectado por inspección: el comentario decía "all_notes: index.md roto también importa" pero el código pasaba `content_notes`. Fix de 1 línea: pasar `all_notes` como debe ser. Descubierto al propagar el fix a consumer vaults.

**Resultado medido post-fix**

- Source vault: 8 broken_links adicionales detectados (antes 0 por el bug) — todos en `01_Projects/builderx/index.md`.
- BuilderX: 62 broken_links (antes 0).
- /ans: 119 broken_links (antes 0).
- SMART POS CR, PROYECTO_SAAS_VCLOUD, ElectronJS-fingerprint: 0 broken_links adicionales (los links funcionaban correctamente, scope era correcto en estos consumers por motivos distintos — se mantuvieron sus versiones por compatibilidad).

**Notas**

- No requiere bump de `tool-spec.json` (no cambia contrato público — `_detect_broken_links` es interno).
- No requiere bump de `README.md` ni `scripts/README.md` (cambio interno en scope de una función).
- `vault_io.normalize_stem()` también se incluye en el sync porque `vault_audit._detect_broken_links` ya lo usa internamente desde v34.1.

---

### v34.2 — 2026-06-20 `git: 3aab8e8`

**AP-22 split (empty only) + AP-24 (bracket imbalance) + Grupo 33 — Corrección automática**

**Agregado**

- **`vault_fix_brackets.py` (Grupo 33 — Corrección automática):** companion tool de `vault_audit` que detecta y arregla brackets malformados en wiki-links. Modos: dry-run (default, reporta JSON), `--apply` (aplica auto-fixes seguros con backup atómico en `.vault-fix-backup-YYYYMMDD-HHMMSS/`; desde v41.4+ dentro de `vault-backups/`, la carpeta que `NON_SECTION_ROOT_FOLDERS` declara, porque en la raíz el audit la contaba como CN-02 — lo midió C8 de AP-55 en una copia de /ans), `--only KIND` (filtra por tipo), `--path PATH` (limita a nota/carpeta), `--include-sandbox` (incluye `vault-sandbox/`). Auto-fixable: `empty` (AP-22), `nested_open`/`nested_close` (AP-24), `inverted_resolvable`/`unclosed_open_resolvable` (AP-24 via nested collapse). Manual review only: `inverted`, `unclosed_open` — detectados pero no modificados. Exclusiones automáticas: `vault-obsidian-architecture.md`, `scripts/`, `*.bak`, `.vault-fix-backup-*`. Path traversal bloqueado por `vault_io.assert_within_vault`. Backups gitignored via `.vault-fix-backup-*/` pattern.

- **Norma `AP-24` (Bracket imbalance — corchetes sin pareja, anidados o invertidos):** nueva norma que cubre las pathologies de imbalance (`opens ≠ closes`), nested (`[[[[`, `]]]]`), inverted (`]]…[[`), y unclosed (`[[` sin cerrar). Severidad grave: penaliza −5 por nota afectada (cap −15). Auto-fixable cuando el collapse de nested resuelve el imbalance (`*_resolvable` kinds); manual review cuando no es resoluble determinísticamente.

- **Norma `AP-22` refinada (Bracket sanity — wiki-links vacíos `[[]]`):** antes cubría tanto imbalance como empty. Ahora se enfoca solo en `[[]]` / `[[ ]]` vacíos. Severidad leve: penaliza −2 por nota afectada (cap −5). Excepción para `00_System/` que contiene ejemplos de sintaxis como documentación meta.

- **`vault_audit._detect_malformed_wikilinks` mejorado:** stack-based walk sobre contenido limpio (excluye code blocks y code spans) para detectar `inverted` y `unclosed_open` con precisión — antes la regex global false-positiveaba en links legítimos donde `]]` de un link precede `[[` de otro en otra línea. Cada finding ahora incluye `kinds` (lista), `counts` (dict kind→n), `auto_fixable` (bool global), `snippets` (primeros 3 con `line`+`text`), y `problems[]` (detalle por kind con `examples`, `fix_hint`).

- **`vault_write._check_content_gate`:** ahora rechaza AP-22 (empty `[[]]`) con razón específica, además del AP-24 (imbalance `opens ≠ closes`). Excepción AP-22 para `00_System/`.

- **`vault_audit._is_skipped` y `vault_fix_brackets.EXCLUDE_PATH_SUBSTRINGS`:** añadido `.vault-fix-backup-*` para que los backups generados por el fix no se re-escaneen como contenido nuevo del vault (bug sistémico detectado al aplicar `--apply`: el score bajó de 72 a 63 porque el backup aparecía como nota nueva con todas las pathologies originales).

**Modificado**

- **`nextActions` del audit — categoria `malformed_wikilink`:** ahora distingue entre auto-fixeable (`priority: medium`, `command: "python scripts/vault_fix_brackets.py --apply <path>"`) y manual review (`priority: high`, incluye `snippet` con línea+texto y `command: "Revisar <path> y corregir [[ / ]] huérfanos."`). El audit deja de ser solo diagnóstico y se vuelve lista de tareas ejecutable para bracket pathologies.

- **`vault_audit._compute_score`:** scoring diferenciado — AP-22 cap −5 (leve), AP-24 cap −15 (grave). Antes era un solo bucket AP-22 con cap −20.

**Resultado medido**

- `vault_fix_brackets.py --apply` sobre `vault-sandbox/` con 2 notas de test: 1 archivo arreglado completamente (auto-fixable), 1 archivo con 2 inverted `]]` reportado para revisión manual. Score del vault: 72 → 74 (mejora por eliminación del `[[]]` vacío que también rompía el grafo).

---

### v34.1 — 2026-06-19 `git: 2a73b40`

**Bootstrap de un comando + nextActions prescriptivo + fix de detección**

**Agregado**

- **`vault_init.py` (Grupo 32 — Bootstrap):** nueva entry point que en una sola llamada crea las 18 carpetas estándar, escribe `00_System/standard-version.json`, aplica todas las migraciones pendientes, genera el master index, regenera `search-index.json` + `graph.json` + `hash-index.json`, crea 16 scaffold primers con contenido real (≥3 líneas, ≥10 palabras — pasan el content gate estricto) en cada sección vacía marcados con `scaffold: true` / `type: primer`, y corre `vault_audit` al final. Soporta `--target VERSION`, `--no-audit`, `--clean`. Resultado JSON estructurado con `healthScore`, `noteCount`, `steps[]`, `hub_notes{}`. Reemplaza la secuencia de 4-5 comandos del README quickstart.

- **Bloque `nextActions` en `vault_audit`:** cada issue detectado (broken link, malformed wikilink, empty section, canonical shadow, orphan) ahora viene con remediación específica — `command` o `remediation_options[]` copy-paste ready. En score 100/100 con scaffolds, genera entradas `scaffold_present` con el comando del tool owner. En score 100/100 sin scaffolds, genera entradas `guidance` con un roadmap de qué documentar primero (ADRs, runbooks, SLOs, requirements, tests, code docs).

**Modificado**

- **`vault_audit._detect_vault_root` (en `vault_io.py`):** la detección se hacía chicken-and-egg con `vault-sandbox/` — el fallback creaba el sandbox como side-effect, y la siguiente ejecución lo detectaba como "vault candidato" porque tenía `00_System/`. Ahora se excluyen `vault-sandbox/` y `*.bak` de los candidates. Además, el spec-repo fallback (que redirige a `vault-sandbox/`) solo se activa si `project_root` tiene **<2 VAULT_MARKERS** (00_System, 01_Projects, etc.) — un consumer vault que tenga ≥2 markers ya no se confunde con el repo spec aunque incluya el spec file como referencia.

- **`vault_audit._detect_broken_links` y `_detect_malformed_wikilinks`:** excluyen `vault-obsidian-architecture.md` y `scripts/*` porque contienen ejemplos de sintaxis `[[...]]` que son documentación, no links reales. Antes estos ejemplos generaban 28+ falsos positivos en cualquier consumer vault que incluyera el spec.

- **`vault_audit._detect_canonical_shadow`:** misma exclusión — el spec file es el mismo título por diseño.

- **`vault_audit._detect_empty_indexes`:** excluye `*.bak` y `vault-sandbox/` para no reportar secciones vacías en backups o side-effects.

- **`vault_write._check_content_gate`:** el gate pasó de "≥3 líneas reales" a "≥3 líneas reales + ≥10 palabras reales + ≤800 chars/línea". Notas tipo `ok / test / done` ahora se rechazan. Nueva función `_content_gate_reason()` explica el motivo del rechazo.

- **`vault_audit._normalize`:** ahora también quita `.md` y `.` — un wiki-link `[[Mi Proyecto Demo]]` resuelve correctamente a `mi-proyecto-demo.md`. Antes se reportaba como roto por mismatch de stem.

- **Nuevo `vault_io.normalize_stem()`:** helper canónico usado por `vault_write._collect_ghost_links` y `vault_audit._normalize` para consistencia entre las dos detecciones de link.

- **`vault_audit._detect_orphans` y `_detect_canonical_shadow`:** excluyen notas con `scaffold: true` o `type: primer` para evitar falsos positivos en vaults recién inicializados.

- **`vault_section_index._breadcrumb`:** ya no usa `[[02_Observability/index|...]]` (path-anchored, rompe AP-21). Usa links stem-based a `vault-hub` / `vault-commands` y backticks para paths.

- **`vault_master_index`:** misma corrección — usa `` `99_Index/index.md` `` (backticks) en vez de `[[99_Index/index]]` (path-anchored).

- **`vault_standard_upgrade --init`:** ahora crea las 17 carpetas base del vault en lugar de solo `00_System/`. Previamente había que correr el `--to v32` después del `--init v20` para que las carpetas aparecieran.

- **`tool-spec.json`:** bumped a v34. 68 active tools, 5 deprecated, 33 grupos funcionales (Grupo 32 — Bootstrap, Grupo 33 — Corrección automática). `_counts` agregado al header para inspección rápida.

**Resultado medido**

- `vault_init` desde cero: 19 notas, healthScore 100/100
- Aplicado a `vault-electron-fingerprint` (consumer con 50 notas reales + spec file): 50/100 → 100/100, 66 notas
- Spec validation: 81/81 PASS, 0 drift, 0 unspecced

---

**Trazabilidad bidireccional código↔vault — @vault: tag + vault_code_sync**

**Agregado**

- **`@vault:` tag en código fuente:** nuevo tipo de etiqueta que vincula un archivo de código a su nota en `11_Code/`. Formato: `// @vault: 11_Code/{project}/{slug}  — título (tipo)`. Se inserta ANTES del bloque `@norm` si existe. Soporta todos los estilos de comentario: `//`, `#`, `<!--`, `/*`, `--`. El tag convierte la relación vault→código en **bidireccional**.

- **`vault_code_sync.py` (Grupo 12 — Documentación de Código):** auditoría bidireccional entre notas `11_Code/` y archivos fuente. 5 estados: `complete`, `missing_tag`, `missing_file`, `no_source_ref`, `orphan_vault_ref`. Pass 2 detecta refs huérfanas. Con `--fix` inyecta `@vault:` en archivos `missing_tag`. Modes: `--report` (human-readable), `--dry-run`, `--scan-dir`. Registrado en `tool-spec.json` — **80/80 PASS** post-adición.

- **`vault_code_module --tag-source`:** flag que, tras crear o actualizar la nota IEEE 1016, inyecta automáticamente `@vault:` en el archivo fuente. Documentación + trazabilidad en un paso. Retorna `source_tagged`, `tag_action`, `tag_warning`.

- **`vault_code_tag --link-vault NOTE_PATH --file FILE [--title TITLE]`:** nuevo subcomando CLI para vincular un archivo de código a una nota vault existente en un paso. `--unlink-vault` elimina el tag.

**Modificado**

- **`vault_code_tag.py`:** soporte `@vault:` tag type. `_VAULT_TAG_TEMPLATES` para todos los estilos de comentario. `_VAULT_TAG_PATTERN` regex. `vault_code_tag_scan()` retorna `vault_ref`, `vault_note_exists` y `norm_tags` separados. `vault_code_tag_link_vault()` / `vault_code_tag_unlink_vault()` como funciones públicas.

- **`vault_code_module.py`:** parámetro `tag_source: bool`. Tras crear la nota, si `tag_source=True` y el archivo fuente existe en disco, llama `vault_code_tag_link_vault()`. El campo `source_tagged` indica el resultado en el JSON de retorno.

---

### v34 — 2026-06-13 `git: 83e73e5` · `c5adb56`

**Trazabilidad bidireccional código ↔ vault**

**Agregado**
- **`vault_code_sync`:** sincronización y trazabilidad bidireccional entre el código fuente y las notas del vault que lo documentan.
- **`vault_onboard`:** contrato explícito de onboarding de un repositorio al estándar.
- **`vault_code_tag` con anotación `@vault:`:** etiqueta en el código fuente que apunta a la nota que lo documenta — la base de la detección de drift (AP-08) y del eje V6 (variabilidad).
- Contratos de tool ampliados con `command` y `output` explícitos (`5c363d3`), y convención de nomenclatura con sufijos explícitos para eliminar ambigüedad (`ac5c3e8`).

---

### v33 — 2026-06-06 `git: e048b5e`

**Spec-driven design — tool-spec.json + vault_spec_validate**

**Agregado**

- **`tool-spec.json` (`<vault>/00_System/tool-spec.json`; en v22 vivía en `scripts/tool-spec.json`, reubicado en v39 por AP-36):** fuente de verdad formal de los contratos de las tools —78 en el momento de esta entrada, 84 en v39. Contiene por tool: `group`, `group_id`, `status`, `required_args`, `declared_returns`, `dq_metadata`, `fundamentals`. Debe editarse **antes** de implementar una nueva tool — spec primero, código después.

- **`vault_spec_validate.py` (Meta — Validación spec-driven):** valida que las implementaciones cumplan `tool-spec.json`. Exit 1 en drift → gate de CI. Tres checks por tool: `script_exists` (scripts/{name}.py debe existir), `args_match` (required_args del spec deben estar en argparse del script), `returns_match` (declared_returns deben aparecer en return{} del script via análisis AST + regex). Modos: `--tool NAME` (una sola), `--report` (human-readable), `--strict` (falla si hay scripts sin spec). Baseline: **78/78 PASS**.

- **Flujo spec-driven canónico:**
  1. Editar `tool-spec.json` (declarar spec completo)
  2. Implementar `scripts/{name}.py`
  3. `python vault_spec_validate.py --tool {name}` — verificar conformidad
  4. `python vault_manifest.py` — actualizar manifest desde spec

**Modificado**

- **`vault_manifest.py`:** modo `--bootstrap` genera `tool-spec.json` inicial combinando datos hardcodeados + introspección AST. Modo `--validate` delega a `vault_spec_validate`. Modo normal lee desde `tool-spec.json` en lugar de dicts hardcodeados. Fallback al hardcodeado si el spec no existe aún.

- **`vault_spec_memory.py`:** `DECLARED_RETURNS` cargado desde `tool-spec.json`. Fallback al dict hardcodeado si spec no existe. Elimina duplicación entre los dos archivos.

- **`vault_compact_contracts.py`:** `GROUPS` reconstruido desde `tool-spec.json` en lugar del array hardcodeado. Fallback a lista estática.

**Corregido (drift real detectado)**

- `vault_read` declaraba `"content"` como return key pero el script retorna `"body"`. Inconsistencia que existía desde el principio, invisible sin el spec-driven validator. Corregido en `tool-spec.json` y en el fallback hardcodeado de `vault_spec_memory.py`.

- **`vault_compact_contracts`, `vault_manifest`, `vault_spec_memory`, `vault_token_service`:** calculaban `VAULT_ROOT = SCRIPTS_DIR.parent` hardcodeado, ignorando `_detect_vault_root()` y el guard `vault-sandbox`. Resultado: creaban `00_System/` en la raíz del spec repo. Fix: todos importan `from vault_io import VAULT_ROOT`. Directorio espurio `00_System/` eliminado del spec repo root. `git: 55580ae`.

---

### v32 — 2026-06-04 `git: b3172ff`

**Riesgos, Privacidad y Calidad — ISO 31000 + ISO 27701 + ISO 9001**

**Agregado**

- **`vault_risk_save.py` (Grupo 31 — Riesgos y Calidad):** documenta riesgos técnicos/operacionales con score automático (likelihood × impact → Low/Medium/High/Critical 1–25). 6 tipos de riesgo, 4 tratamientos (accept/mitigate/transfer/avoid), CIA auto-calculado por tipo e impacto, controles asociados. Escribe en `02_Observability/risks/`. Normas: ISO 31000:2018 + ISO/IEC 27005:2022.

- **`vault_privacy_save.py` (Grupo 31 — Riesgos y Calidad):** registro de actividad de tratamiento GDPR (Art. 30). 6 bases legales (Art. 6), 15 categorías PII, detección automática de DPIA requerida (datos biométricos/salud/menores o ≥5 categorías). Tabla de derechos del interesado Art. 15–21 con SLA. Escribe en `09_Infrastructure/privacy/`. Normas: ISO/IEC 27701:2019 + GDPR Art. 30 + Art. 35.

- **`vault_ncr_save.py` (Grupo 31 — Riesgos y Calidad):** no conformidades ISO 9001 con IDs auto-generados `NCR-YYYY-NNN`. 5 tipos, 4 severidades, 6 fuentes de detección. Plantilla 5-Whys + tabla de verificación de eficacia. Escribe en `02_Observability/quality/`. Normas: ISO 9001:2015 §10.2 + §9.2 + ISO/IEC 25010:2023.

- **Grupo 31 — Riesgos y Calidad** añadido a `vault_manifest`, `vault_compact_contracts`, `vault_standard_upgrade`.

**Corregido (auditoría AP-22 + errores silenciosos)**

- **`safe_wikilink(text)` en `vault_io.py`:** sanitiza texto para `[[...]]` — elimina `[`, `]`, `|`, `\n`, `\r`, `"`, `\`. Fallback a `"nota-sin-titulo"` si queda vacío. Aplicado en 15 sitios a través de 10 scripts.

- **`update_section_index(folder)` en `vault_io.py`:** reemplaza `except Exception: pass` en 5 scripts — los errores de section index ahora se loguean via `emit_error` en lugar de silenciarse mientras la tool retorna `ok: true`.

- **YAML frontmatter roto:** `title: {variable}` sin comillas rompe YAML si el título contiene `:` o `"`. Fix: `json.dumps(title)` en `vault_knowledge_save`, `vault_pattern_save`, `vault_runbook_save`.

- **`vault_section_index.py`:** añadido `assert_within_vault` para section_path, index_path y sub_index. `safe_wikilink` aplicado en generación de links de tabla.

- **`vault_release_save.py`:** read-modify-write en changelog sin lock — race condition. Fix: `with file_lock(changelog_path, timeout=10)`.

- **`_detect_vault_root()` en `vault_io.py`:** fallback cuando no hay `vault-*/` encontrado ahora redirige a `vault-sandbox/` si el directorio raíz contiene `vault-obsidian-architecture.md` (spec repo). Previene creación de carpetas vault en el spec repo. `git: febbd12`.

---

### v31 — 2026-06-02 `git: 1e224cf`

**Producción, SRE, Release y Entornos — ISO 20000 + ISO 22301 + ISO 12207**

**Agregado**

- **`vault_incident_save.py` (Grupo 29 — Producción y SRE):** incidentes con ciclo de vida completo. Severidades P1–P4 con targets de respuesta/resolución. Cálculo automático de MTTR. Estados: detected/investigating/identified/mitigating/resolved/closed/post-mortem. Escribe en `02_Observability/incidents/`. Normas: ISO 20000-1:2018 §8.6 + ISO 22301:2019 §8.4 + ISO 27001:2022 A.16.

- **`vault_slo_save.py` (Grupo 29 — Producción y SRE):** SLOs con error budget automático. 7 tipos: availability/latency/error_rate/throughput/durability/freshness/saturation. Cálculo de `allowed_failure_pct`, `allowed_downtime_minutes` y tabla de burn rates (14.4×, 6×, 1×). Escribe en `02_Observability/slos/`. Normas: ISO 20000-1:2018 §8.3 + ISO/IEC 25010:2023.

- **`vault_release_save.py` (Grupo 30 — Release y Entornos):** releases con changelog automático y `file_lock` atómico sobre `01_Projects/{project}/changelog.md`. Tipos: major/minor/patch/hotfix/rollback. Escribe en `08_Runbooks/deploy/`. Normas: ISO 12207:2017 §6.3.7 + ISO 20000-1:2018 §8.5.2.

- **`vault_env_matrix.py` (Grupo 30 — Release y Entornos):** matrices de variables de entorno por ambiente (dev/staging/prod/dr/perf). Nunca almacena valores secretos — solo nombres y clasificación automática (secret/connection/feature_flag/logging/tuning/config). Escribe en `09_Infrastructure/envs/`. Normas: ISO 12207:2017 §6.3.4 + ISO 20000-1 §8.5 + ISO 27001 A.12.

- **`vault_onboard.py` v2 — Branch archaeology:** `_extract_git_history()` usa `git log --all`, `git branch -a`, `git reflog` y `git stash list` para detectar historia oculta en ramas snap/backup/archive/legacy. Calcula `true_first_date` vs `apparent_first_date` y `hidden_months`. `_detect_phases()` agrupa commits por mes con gap >45 días = nueva fase. `--git-phases`, `--max-commits`, `--no-git` flags añadidos. `git: 0d0e0bd`.

- **Grupos 29, 30** añadidos a `vault_manifest`, `vault_compact_contracts`, `vault_standard_upgrade`.

- **subprocess encoding fix universal:** `decode("utf-8", errors="replace")` en lugar de `text=True` — previene `UnicodeDecodeError` en Windows con caracteres especiales en mensajes de commit (em-dash, acentos). Aplicado en `vault_onboard.py` y scripts que usan subprocess con git.

- **`file_lock` en `vault_io.py`:** context manager para atomic read-modify-write — usado en vault_release_save para serializar acceso a changelog compartido.

---

### v30 — 2026-05-29 `git: 23c8d3b`

**Catálogo canónico de normas, etiquetas en código fuente, norm_refs en frontmatter**

**Agregado**

- **`vault_norms.py` (Grupo 28 — Normas y Etiquetas de Código):** catálogo embebido de las 43 normas del estándar como `NORM_CATALOG` en el script (fuente de verdad). Proyección: `00_System/norm-registry.json`. Operaciones: `--list` (filtrable por type/category/severity, ordenable), `--show CODE` (detalle completo con descripción/señal/prevención/tools), `--scan --path RUTA` (detecta normas aplicables a una nota por análisis de frontmatter + contenido + wiki-links), `--apply CODE --path RUTA` (agrega `norm_refs` al frontmatter de una nota), `--rebuild` (regenera norm-registry.json), `--audit [--root]` (v38.1 — audita el vault contra las normas automatizables: AP-06/07/09/10/15/19/36, CN-02/03, SP-01). Función pública `compute_norm_refs(folder, content, wiki_links)` consumida por `vault_write`.

- **`vault_code_tag.py` (Grupo 28 — Normas y Etiquetas de Código):** embebe etiquetas `@norm` como comentarios en la cabecera de archivos de código fuente. Acepta códigos custom (prefijo libre: `cr-0989`, `impl-001`, `bus-004`) y códigos del catálogo estándar (`AP-22`, `SP-01`, `CN-01`). Soporta 8 formatos de comentario según extensión (line `//`, hash `#`, open_close `<!-- -->`, block `/* */`, dash `--`). Registry: `00_System/code-tag-registry.json`. Operaciones: `--define`, `--apply`, `--remove`, `--scan`, `--list`, `--tag-note`.

- **`norm_refs` auto-embed en frontmatter (vault_write):** `vault_write` llama `compute_norm_refs(folder, content, wiki_links)` y escribe `norm_refs: [...]` en el frontmatter de cada nota al crearla/actualizarla. Reglas: universal siempre (AP-11/12/13/16, CN-01/02, SP-01); condicional por wiki-links (+AP-14/21/22, SP-02); condicional por bullets (+AP-20); condicional por folder 03_Decisions (+AP-07); condicional por >500 líneas (+AP-23 + `ap23_warning`). `norm_refs` también se incluye en la respuesta JSON.

- **AP-23 — Note complexity ceiling:** nota > 500 líneas → advertencia no-bloqueante `ap23_warning`. Resolución: dividir en sub-notas con `[[wiki-links]]` desde la nota original como índice.

- **SP-01~03 — Session Protocol:** tres normas que codifican el protocolo de sesión del agente: SP-01 delete protocol (change_log antes de borrar), SP-02 forward-link verification (search antes de linkar, ghost_links warning), SP-03 session snapshot (vault_delta --snapshot antes de ops masivas).

- **CN-01~03 — Naming Conventions:** tres convenciones de nomenclatura: CN-01 kebab-case filenames (vault_write slugify), CN-02 numbered folder structure (13 secciones canónicas), CN-03 standard status vocabulary (7 valores: planned/in-progress/implemented/deprecated/archived/stub/template).

- **`norm_code` + `norm_name` en errores de guards (vault_write):** los 4 guards (AP-11 content_too_short, AP-20 content_empty_list, AP-21 path_anchored_wikilinks, AP-22 malformed_wikilinks) ahora incluyen `norm_code` y `norm_name` en la respuesta de error para correlación directa con el catálogo.

- **`norm_code` en issues de vault_audit:** cada entrada en `issues.brokenLinks`, `issues.canonicalShadow`, `issues.crossFolderDuplicates`, `issues.malformedWikilinks` incluye `norm_code` (AP-14, AP-17, AP-18, AP-22 respectivamente). El resultado incluye `norm_refs` map código→nombre.

- **Documentación de Grupos 24–27 en spec:** los grupos Data Quality (24), Propagación (25), Tokens (26) y Session Delta/Tags (27), documentados en changelogs desde v27–v29, ahora tienen sección formal en "Las 61 Tools del Vault".

**Archivos del sistema:**
- `00_System/norm-registry.json` — 43 normas, clasificadas por severidad/categoría/enforcement (0 con enforcement manual desde v38.1)
- `00_System/code-tag-registry.json` — etiquetas personalizadas y del estándar aplicadas a código

---

### v29 — 2026-05-27 `git: d7e252a`

**Session delta, Merkle integrity, canonical tag registry, bracket sanity**

**Agregado**

- **`vault_delta.py` (Grupo 27 — Session Delta y Tags):** detección de cambios entre sesiones via SHA-256 de contenido. Compara `99_Index/hash-index.json` contra el estado actual, calcula `changed/added/deleted`, y expande el conjunto cambiado via BFS sobre el grafo inverso de backlinks para encontrar notas transitivamente obsoletas (`stale_deps`). Cada nodo en `stale_deps` incluye `distance`, `cia_integrity` y `stale_risk = cia_weight / (distance+1)`. Flags: `--snapshot` (guardar baseline), `--dry-run`, `--project {slug}`, `--min-risk {critical|high|medium|low}`.

- **`vault_tags.py` (Grupo 27 — Session Delta y Tags):** registro canónico de tags en `00_System/tag-registry.json`. Escanea todos los frontmatter del vault y mantiene `{tag: {notes, count}}`. Genera `99_Index/tag-index.md` con wiki-links agrupados por tag. Detecta: orphaned tags (count=0), near-duplicate pairs (score ≥ 0.6 via exact/substring/prefix/char-ratio), singleton tags, notas sin tags. Subcomandos: default (rebuild), `--audit` (health score 0–100), `--suggest PATH` (tags canónicos similares para una nota nueva), `--rename OLD NEW` (renombrar en todas las notas + rebuild), `--dry-run`.

- **`vault_backup.py` — Merkle tree:** `_merkle_root(sorted_leaves)` construye árbol binario determinístico sobre todas las copias de archivo. `merkle_root` y `merkle_file_count` se escriben en `.manifest.json` al hacer backup. `vault_backup_verify(backup_name)` recomputa el árbol y compara roots. Flag `--verify BACKUP_NAME`. Útil para: (1) verificar integridad post-transferencia, (2) detectar corrupción silenciosa en backups archivados.

- **`vault_reindex.py` — hash-index.json:** ahora escribe `99_Index/hash-index.json` con `{path: {hash, size, cia_integrity}}` por nota, junto al search-index existente. Permite a `vault_delta` comparar contra un baseline persistente sin re-leer todos los archivos.

- **`vault_write.py` — tag suggestions:** tras escribir, carga `00_System/tag-registry.json` (si existe) y calcula si algún tag nuevo tiene un canónico similar (score ≥ 0.6). Añade `tag_suggestions` al output (no-bloqueante). El agente puede leerlo y preguntar al usuario si prefiere consolidar antes de confirmar.

- **`vault_audit.py` — tagHealth block:** incluye `tagHealth` en el output cuando `00_System/tag-registry.json` existe: `{total_tags, orphaned_tags, near_duplicate_pairs, untagged_notes_count, tag_health_score}`. El score se descuenta −5 por orphaned, −3 por near-dupe, −2 por nota sin tag (cap −30).

- **AP-22 — Bracket sanity (vault_write + vault_audit):**
  - `vault_write` rechaza (bloqueante) cualquier nota con `[[` sin `]]` matching, o `[[]]` vacíos. Detecta en contenido limpio (excluye bloques de código).
  - `vault_write` advierte (no-bloqueante) con `ghost_links: [...]` cuando un `[[target]]` no existe en ninguna nota del vault.
  - `vault_audit` escanea todas las notas existentes con `_detect_malformed_wikilinks()` y reporta en `issues.malformedWikilinks`. Penaliza −5 por nota afectada (cap −20).

**Modificado**
- `vault_standard_upgrade.py`: `CURRENT_VERSION = "v29"`, v29 añadido a `MIGRATIONS` y `VERSION_ORDER`.
- `README.md` + `scripts/README.md`: badges v29, 27 grupos, Grupo 27 documentado, protocolo de sesión actualizado con `vault_delta --snapshot` y `vault_tags`.

**Corregido (audit de seguridad y runtime — `git: 2395b80, 36dce2d`)**

Auditoría sistemática de los 68 scripts detectó 10 bugs activos. Severidades y fixes:

| Severidad | Archivo | Bug | Fix aplicado |
|---|---|---|---|
| Crítico | `vault_append.py` | Path traversal — `note_path = VAULT_ROOT / path` sin validación | `assert_within_vault()` añadido |
| Crítico | `vault_read.py` | Path traversal — mismo patrón | `assert_within_vault()` añadido |
| Crítico | `vault_tags.py:_similarity_score` | `ZeroDivisionError` cuando un tag es string vacío (`max(len(""),len("")) = 0`) | Guard `if not a or not b: return 0.0` |
| Crítico | `vault_append.py` | `open(path, "w")` no atómico — escritura parcial si el proceso muere | `atomic_write_text()` |
| Alto | `vault_backup.py` | `open(REGISTRY_FILE, "w")` y `open(manifest_path, "w")` no atómicos | `atomic_write_json()` en ambos |
| Alto | `vault_change_log.py` | `open(LOG_MD, "w")` y `open(LOG_MD, "a")` no atómicos | `atomic_write_text()` sobre lectura previa |
| Alto | `vault_log_error.py` | `open(file_path, "w")` no atómico | `atomic_write_text()` |
| Alto | `vault_migrate_docs.py` | 3 × `open(path, "w")` no atómicos (staged, stub, report) | `atomic_write_text()` en los tres |
| Alto | `vault_tags.py:vault_tags_rename` | `search-index.json` no se actualizaba al renombrar tags — index quedaba stale | `_update_search_index_tags(old, new, paths)` patcha el index sin reindex completo |
| Medio | `vault_write.py:update_search_index` | Race condition read-modify-write sin lock — dos writes concurrentes se perdían mutuamente | `atomic_update_json()` (lock + read-modify-write atómico) |

**Operaciones secundarias convertidas a fire-and-forget (no-bloqueantes):**

Tres subprocesos usaban `subprocess.run()` con timeouts largos, bloqueando la respuesta principal:

| Tool | Operación secundaria | Antes | Después |
|---|---|---|---|
| `vault_write` | Regenerar `section_index` | `subprocess.run(timeout=10)` — bloquea hasta 10s | `subprocess.Popen(DEVNULL)` — 0ms |
| `vault_audit` | Refresh `quality_check` | `subprocess.run(timeout=120)` — bloquea hasta **120s** | `Popen` en background; devuelve datos disponibles con `dq_status: "refreshing_in_background"` |
| `vault_change_log` | Trigger `vault_propagate` | `subprocess.run(timeout=60)` — bloquea hasta 60s | `Popen`; devuelve `queued_async: true` inmediatamente |

`vault_reindex --graph` se mantiene síncrono: el usuario lo invocó explícitamente y necesita el resultado en el mismo output.

**Cobertura de `assert_within_vault()` tras el audit:**

Antes de v29 el hardening de v27–v28 cubría los 12 scripts de _creación_ (vault_write, vault_knowledge_save, etc.). El audit descubrió que `vault_append` y `vault_read` — scripts de _modificación y lectura_ — accedían a `VAULT_ROOT / user_input` sin validación. Ambos corregidos. La cobertura es ahora completa sobre todos los scripts que construyen paths desde input externo.

---

### v28 — 2026-05-23 `git: 3c59324`

**Validación en campo, seguridad confirmada y protocolo de inicialización corregido**

**Agregado**
- **Implementación de referencia `vault-electron-fingerprint`:** primer vault de producción inicializado y validado sobre proyecto real (ElectronJS + TypeScript + better-sqlite3 + motor biométrico .NET DP4500). Health score 100/100 al cierre: 13 notas, 0 huérfanas, 0 links rotos, 21 entradas en search index. Publicado en rama `sistema-asistencia` del repo `ElectronJS---Autenticacion-por-huella-dactilar`.
- **Mapa canónico script→carpeta:** tabla authoritative de qué tool escribe en qué directorio real (corrige discrepancias entre spec y constantes `_DIR` de los scripts). Ver sección "Mapa de Carpetas por Tool" más abajo.
- **Nota de compatibilidad Windows/PowerShell:** argumentos JSON con `<`, `>` u otros caracteres especiales de shell deben pasarse via Bash (no PowerShell 5.1). PowerShell 5.1 expande y mangle el JSON antes de que Python lo reciba. Usar la herramienta Bash, o pasar el JSON desde un archivo temporal.
- **Patrón `.gitignore` para repos consumidores:** `vault-*/scripts/` debe ignorarse en repos que usan el vault como sub-directorio. Los scripts vienen de este repo y no deben re-versionarse en el consumer.
- **Grupo 26 — Validación de campo (conceptual):** documenta el ciclo completo init → doc → audit → push como flujo verificado.

**Corregido (security hardening confirmado en campo)**
- **`assert_within_vault()` en `vault_io.py`:** previene path traversal absoluto (`Path(root) / "/etc"` → `Path("/etc")`) y relativo (`../../`). Todos los 12 scripts de escritura la llaman antes de cualquier `open()`. Validado en vault-electron-fingerprint sin incidentes.
- **CIA frontmatter obligatorio en 12 scripts de escritura:** `cia_integrity`, `cia_availability`, `cia_sensitivity`, `agent` presentes en cada nota generada. Valores por defecto semánticamente ajustados por tipo de componente (ej: `secret` → `restricted`, `server` → `high/high/internal`).
- **Escrituras atómicas en todos los paths críticos:** `atomic_write_text` / `atomic_write_json` en `vault_write`, `vault_runbook_save`, `vault_pattern_save`, `vault_knowledge_save`, `vault_ai_decision`, `vault_diagram_save`, `vault_requirement_save`, `vault_test_save`, `vault_flow_save`, `vault_bibliography_save`, `vault_env_save`, `vault_infra_save`. Elimina escrituras parciales en caso de kill del proceso.

**Corregido (protocolo de inicialización)**
- El flag `--upgrade` no existe en `vault_standard_upgrade.py`. El flujo correcto para un vault nuevo es:
  1. `python vault_standard_upgrade.py --init v28` — registra versión en `00_System/standard-version.json`
  2. Crear manualmente las carpetas del mapa canónico (o via script de bootstrap)
  3. `python vault_standard_upgrade.py --to v28` — verifica que no hay migraciones pendientes
  4. `python vault_section_index.py --folder {cada-sección}` — genera `index.md` por sección para que `vault_master_index` no genere links rotos
  5. `python vault_audit.py` — baseline health check (debe ser 100/100 con vault vacío)
- Añadido `.gitignore` pattern: `vault-*/scripts/` y `.claude/` en repos consumidores.

**Modificado**
- `vault_standard_upgrade.py`: `CURRENT_VERSION = "v28"`, v28 añadido a `MIGRATIONS` y `VERSION_ORDER`.
- `vault-obsidian-architecture.md`: versión bumpeada a v28, tabla de versiones actualizada, sección de instalación corregida.

---

### v27 — 2026-05-11 `git: 0928c9e`

**Data Quality, CIA y Propagación de Cambios en Grafo — sin eliminar ni romper nada**

**Agregado**
- **CIA schema en frontmatter:** campos opcionales `cia_integrity` (critical|high|medium|low), `cia_availability` (high|medium|low), `cia_sensitivity` (public|internal|restricted), `dq_validated_at` (tool-set). Las notas `critical/high` tienen umbral de actualidad más estricto (15d vs 30d) y penalizan más el health score.
- **`vault_quality_check.py` (Grupo nuevo — Data Quality):** scoring multidimensional por nota con 9 dimensiones (integrity, consistency, completeness, accuracy, validity, timeliness, authenticity, non_repudiation, uniqueness). Genera `00_System/quality-index.json` con score global, score por nota, issues por dimensión.
- **`vault_fundamentals.py`:** registro canónico de los **8 Fundamentos de Datos** (F1 INTEGRIDAD, F2 CONSISTENCIA, F3 COMPLETITUD, F4 EXACTITUD, F5 VALIDEZ, F6 ACTUALIDAD, F7 AUTENTICIDAD, F8 NO_REPUDIO). Mapea cada fundamento a su dimensión DQ, frontmatter fields verificados, y tools que lo implementan. Genera `00_System/data-fundamentals.json` y `.md`. Cobertura: 53/53 tools activas mapeadas a al menos un F-id.
- **`vault_impact.py` (Grupo nuevo — Propagación):** análisis de impacto BFS sobre el grafo inverso de backlinks (`graph.json`). Desde notas cambiadas, calcula distancia, `stale_risk` ponderado por CIA integrity, y la cadena de links que conecta. Flags: `--changed`, `--since` (lee change-log), `--max-hops`, `--min-risk`.
- **`vault_propagate.py`:** aplica estrategias sobre el resultado de impact: `conservative` (dist=1), `transitive` (BFS completo), `critical-path` (solo nodos con cia_integrity high/critical). Acciones: `notify` (marca `propagation_pending` en frontmatter), `queue` (`00_System/propagation-queue.json`), `reindex` (regenera section-index). Flag `--clear` para marcar revisada.
- **`vault_change_log --propagate [estrategia]`:** flag opcional semi-automático. Al registrar un cambio, dispara internamente `vault_impact` + `vault_propagate` con la estrategia indicada. Sin el flag, comportamiento previo intacto.
- **`vault_spec_memory.py` (Meta — Spec-driven memory):** documento unificado en `00_System/spec-memory.json` que combina (1) contratos declarativos de los 53 tools (required_args, returns, error_codes via introspección argparse), (2) trazabilidad F-id → [tools], (3) memoria del sistema (DQ health, propagation queue, change log), (4) loop de validación con detección de spec drift via subprocess `vault_test_runner`. Modos: `--check`, `--validate`, `--summary`, `--tool NAME`.
- **`vault_tokens.py`, `vault_token_counter.py`, `vault_token_service.py` (Grupo nuevo — Tokens):** observabilidad de tokens consumidos por sesión/proyecto.
- **DQ_METADATA en vault_manifest.py:** anotación `dq_dimensions`, `cia_scope`, `propagation_aware` por tool. 100% de las tools activas (53/53) anotadas. Campo `standard_version` y `generated_at` añadidos al output.
- **`vault_audit.py` extendido:** bloques opcionales `dqHealth` (overall score, notes_below_threshold, dq_status: fresh|stale|update_in_progress|unavailable) y `propagationPending`. Notas stale con `cia_integrity: critical` penalizan 5 pts c/u (vs 1 pt). Notas con `propagation_pending` restan -2 pts hasta despejarse.

**Modificado**
- `vault_write.py`: campo `error_code` añadido a los 3 guards (`content_too_short`, `content_empty_list`, `path_anchored_wikilinks`). Los tests de error-path ahora verifican `error_code` además de `error`.
- `vault_validate.py`: soporte CIA fields. Valida valores permitidos para `cia_integrity`, `cia_availability`, `cia_sensitivity` cuando están presentes (opcionales).
- `vault_security_scan.py`: fix de resolución de paths — `Path(path)` era CWD-relative, ahora se resuelve VAULT_ROOT-relative para paths no absolutos.
- `vault_knowledge_get.py`: añadido campo `total` en todos los paths de retorno (incluyendo resultados vacíos), normalizando el contrato.
- `vault_test_runner.py`: 15 `required_ok_fields` vacíos sustituidos por campos reales (vault_diff, vault_merge, vault_knowledge_get, vault_infra_map, vault_backup, vault_backup_list, vault_security_scan, vault_section_index, vault_master_index, vault_reindex, vault_drift_detect, vault_timeline, vault_code_map). Contratos pasan 45/45.
- `vault_manifest.py`: nuevas categorías en TOOL_GROUPS: `Data Quality`, `Propagación`, `Tokens`. `META_TOOLS` incluye `vault_spec_memory`.

---

### v26 — 2026-05-09 `git: 17d2a8e`

**6 mejoras de madurez — sin eliminar ni romper nada**

**Agregado**
- **`vault_compact_contracts.py` (Grupo nuevo — Contratos):** introspecciona scripts via argparse + tool-spec.json y genera `00_System/tool-contracts.{json,md}` con: nombre, descripción, **comando explícito** (ej: `python scripts/vault_write.py --folder <folder>`), y **output** (campos JSON devueltos). El agente carga ~400 líneas en lugar del spec completo. Soporta `--profile minimal|standard|full`.
- **`vault_manifest.py` (Grupo nuevo — Manifiesto):** genera `00_System/tools-manifest.json` con estado de cada tool (`active` / `deprecated` / `internal` / `meta`). 46 activas, 5 deprecated, 2 internas.
- **`vault_test_runner.py` (Meta — Test suite):** test suite stdlib-only con modos `--smoke` (56/56), `--contracts` (happy-path en vault temporal), `--errors` (error-paths). Detecta BOM, imports rotos, salida no-JSON, campos faltantes.
- **`vault_standard_upgrade --validate`:** compliance check post-migración no bloqueante: carpetas, `frontmatter_compliance`, `audit_score`. Retorna `compliance_score` y `gaps`.
- **`vault_standard_upgrade --set-profile`:** escribe `profile: minimal|standard|full` en `standard-version.json`. `vault_compact_contracts` lo lee para filtrar qué tools documentar.
- **`emit_ok(tool, data)` en `vault_errors.py`:** produce envelope uniforme `{ok:true, tool, timestamp, ...data}` y registra en trace log.
- **Envelope automático en `wrap_main`:** captura stdout via `io.StringIO` e inyecta `tool` + `timestamp` en todo output `ok:true` sin modificar los 53 scripts individualmente.
- **Deprecation notices:** 5 scripts legacy (`vault_migrate`, `vault_reorganize`, `vault_tools`, `vault_create`, `vault_render`) emiten `_deprecation` en stderr — no-breaking.

**Modificado**
- `vault_errors.py`: `emit_ok()`, `_inject_tool_envelope()`, `_write_output()`, stdout capture con `io.StringIO` en `wrap_main`.
- `vault_project_status.py`: campo `statusPath` → `path` (normalización de envelope).
- `vault_relation_add.py`: campo `erdPath` → `path` (normalización de envelope).
- `vault_audit.py`: `_detect_canonical_shadow()` excluye `index.md`/`README.md` — eran 126 falsos positivos AP-17 por diseño.
- `vault_standard_upgrade.py`: flags `--validate` y `--set-profile`.
- 7 scripts legacy: BOM stripped, `import sys` y `from vault_errors import wrap_main` añadidos.

---

### v25 — 2026-05-09 `git: 01213c6`

**Grupos 22-23 — AP-17~21, PAT-1~5, versionado del estándar y change log**

**Agregado**
- **AP-17 — Canonical-shadow duplication:** `vault_audit()` detecta pares de notas con `SequenceMatcher ratio ≥ 0.85` en títulos. Reporta en `issues.canonicalShadow`. Penalización: −2 por par en health score.
- **AP-18 — Cross-folder content duplication:** `vault_audit()` calcula MD5 de cada nota y detecta colisiones entre carpetas distintas. Reporta en `issues.crossFolderDuplicates`. Penalización: −3 por par.
- **AP-19 — Shadow indexing:** regla documentada: `vault_section_index` es la única herramienta para índices de sección. No crear índices manuales.
- **AP-20 — Deceptive skeleton (empty-list):** guard en `vault_write`: rechaza si `empty_bullets / total_bullets > 0.5`. Error: `content_empty_list`.
- **AP-21 — Path-anchored wiki-links:** guard en `vault_write`: rechaza links con `/` (`[[carpeta/nota]]`). Error: `path_anchored_wikilinks`. `vault_section_index` genera solo `[[stem|título]]` desde v25.
- **PAT-1 a PAT-5:** sección nueva `## Patrones recomendados` — canonical source anchoring, stub enrichment gradient, duplicate chain resolution, phased audit execution, frontmatter as provenance chain.
- **Refinamientos a APs existentes:** AP-02 (subcategorías same-folder/cross-folder/canonical-shadow), AP-11 (variante AP-20 deceptive skeleton), AP-14 (dos causas raíz: wrong stem vs path-anchored).
- **Grupo 22 — `vault_standard_upgrade`:** detecta brecha de versión, aplica migraciones (carpetas + identity), modo `--check` sin modificar, modo `--init` para vaults nuevos. Mantiene `00_System/standard-version.json`.
- **Grupo 23 — `vault_change_log`:** registra created/updated/deleted/moved en `00_System/change-log.md` + `.change-log.json`. Modo `--query` con filtros. **Obligatorio antes de eliminar cualquier nota.**
- **Sección `## Versionado del estándar`:** tabla v19→v25, instrucción de instalación en vault existente, formato de `standard-version.json`.
- **Regla 7 en Protocolo de sesión:** antes de eliminar una nota → `vault_change_log --action deleted`.
- Scripts: `vault_standard_upgrade.py` (nuevo), `vault_change_log.py` (nuevo). Total: 53 scripts.

**Modificado**
- `vault_write.py`: guards AP-20 y AP-21 en content validation.
- `vault_section_index.py`: generación de links cambiada a `[[stem|título]]` (sin path).
- `vault_audit.py`: nuevas detecciones `_detect_canonical_shadow()` (AP-17) y `_detect_cross_folder_duplicates()` (AP-18). Resultado incluye `canonicalShadow` y `crossFolderDuplicates` en `issues`.

---

### v24 — 2026-05-09 `git: —`

**Grupos 19-21 — ISO/IEC 25010 + ISO/IEC/IEEE 29148 + 29119 + ISO/IEC 42001**

**Agregado**
- Carpetas `14_Requirements/`, `15_Tests/` (con 6 subcarpetas por tipo), `16_AI_Governance/decisions/` en la estructura del vault.
- **Grupo 19 — Requerimientos** (ISO/IEC/IEEE 29148:2018): `vault_requirement_save` con IDs secuenciales `REQ-{n}`, tipos MoSCoW, criterios de aceptación verificables, trazabilidad a código. Índice `.requirements-index.json`.
- **Grupo 20 — Tests** (ISO/IEC/IEEE 29119-3:2021): `vault_test_save` con IDs `TEST-{n}`, 6 tipos de test (unit/integration/e2e/performance/security/acceptance), trazabilidad a requerimiento y código. Índice `.tests-index.json`.
- **Grupo 21 — Gobernanza de IA** (ISO/IEC 42001:2023 AIMS): `vault_ai_decision` con IDs `AID-{n}`, 6 tipos de decisión, niveles de impacto, registro de alternativas y riesgos, flag `human_approved`. Regla: decisiones `high`/`critical` requieren `human_approved: true`. Índice `.decisions-log.json`.
- **ISO/IEC 25010:2023** integrado en `vault_code_module`: nuevo parámetro `--quality` con 8 atributos de calidad (security, maintainability, reliability, etc.), rating 1-5 con estrellas ★/☆. Campo `quality` indexado en `.code-index.json`.
- Scripts: `vault_requirement_save.py`, `vault_test_save.py`, `vault_ai_decision.py` (nuevos). Total: 51 scripts.

**Modificado**
- `vault_code_module.py`: parámetro `--quality`, sección `## Calidad (ISO 25010)` en notas, campo `quality` en índice.
- Árbol de carpetas: `14_Requirements/`, `15_Tests/`, `16_AI_Governance/` añadidas.

---

### v23 — 2026-05-08 `git: —`

**Grupo 18 — Flows + Documentación de Código IEEE 1016 + vault_code_query**

**Agregado**
- Carpeta `13_Flows/` con 4 subcarpetas: `workflow/`, `pipeline/`, `lifecycle/`, `dataflow/`.
- Grupo 18 — Flows: `vault_flow_save(project, name, type, description, mermaid, steps?, actors?, triggers?, pre_conditions?, post_conditions?, related_code?)`. Tipos: `workflow`, `pipeline`, `lifecycle`, `dataflow`. Cada nota incluye diagrama Mermaid embebido + tabla de pasos + metadata (trigger, actores, condiciones). Almacena en `13_Flows/{type}/`.
- `vault_code_query(project, file?, method?, class?, list?, deps?)` — consulta recursiva del índice de código. Modos: `--file` (doc completa), `--method` (búsqueda por método), `--class` (búsqueda por clase), `--list` (listado del proyecto), `--deps` (árbol de dependencias).
- `vault_code_module` extendido con viewpoints IEEE 1016: `--methods`, `--classes`, `--constants`, `--exceptions`, `--iso_type`. Cuando se provee `--classes`, genera automáticamente un bloque `classDiagram` Mermaid en la nota. Los campos `methods[]` y `classes[]` se indexan en `.code-index.json`.
- Categorías `state` y `lifecycle` agregadas a `vault_diagram_save` (7 categorías totales).
- Sección ISO en Grupo 12: referencia a IEEE 1016:2009, ISO/IEC 12207:2017, ISO/IEC/IEEE 26512:2018.
- Protocolo de documentación de código: si el archivo tiene >2 funciones o ≥1 clase, usar `--methods` y `--classes`.
- Scripts: `vault_flow_save.py` (nuevo), `vault_code_query.py` (nuevo). Total: 48 scripts.

**Modificado**
- `.code-index.json` extendido: campos `iso_type`, `methods[]`, `classes[]` por módulo.
- Árbol de carpetas actualizado: `13_Flows/` añadida, `11_Code` actualizado.
- Contrato de `vault_code_module` reescrito con nuevos parámetros y ejemplo IEEE 1016.
- Contrato de `vault_diagram_save` con columna "Mermaid típico" y nuevas categorías `state`/`lifecycle`.

---

### v22 — 2026-05-08 `git: —`

**Grupo 17 — vault_drift_detect + integración en protocolo de sesión**

**Agregado**
- Grupo 17 — Detección de Drift de Documentación: tool `vault_drift_detect(path, project, mode, extensions?)` con 3 modos (`snapshot`, `status`, `report`), soporte dual git/hash, cross-reference contra `11_Code/.code-index.json` y `99_Index/search-index.json`, filtrado automático de binarios/certs/runtime/ML models, sugerencias de tool por tipo de archivo.
- `vault_drift_detect --mode snapshot` añadido como Paso 0b del protocolo de inicio de sesión.
- `vault_drift_detect --mode report` añadido como Paso 5b del protocolo de cierre de sesión — gate obligatorio antes de `vault_reindex` y `vault_audit`.
- Script `vault_drift_detect.py` implementado (46 scripts totales). Propagado a ANS y dating-agent.

---

### v21 — 2026-05-07 `git: —`

**Grupo 16 — Bibliografía + AP-16 + campo agent: + sección VAULT_ROOT + fix CDF-008**

**Agregado**
- Carpeta `12_Bibliography/` en estructura del vault: 5 subcategorías (`web/`, `papers/`, `docs/`, `apis/`, `books/`) para registrar fuentes externas consultadas por el agente.
- Grupo 16 — Bibliografía y Referencias Externas: tool `vault_bibliography_save(title, url, summary, source_type, project?, agent?, tags?)` con contrato completo, frontmatter generado y tabla de categorías.
- Campo `agent:` en frontmatter: campo opcional estándar que identifica qué agente creó/modificó la nota (`claude`, `codex`, `gpt`, `gemini`, `deepseek`, `human`, `script`). Documentado en Protocolo de sesión para LLMs remotos como Regla 6.
- Sección `## Configuración de VAULT_ROOT en los scripts`: explica los dos casos (scripts dentro del vault vs scripts en directorio hermano del repo), el bug que produce cada configuración, y cómo verificar que `VAULT_ROOT` apunta al directorio correcto antes de ejecutar cualquier script.
- AP-16 — Sin identificador de agente en frontmatter: tabla de valores estándar, cuándo aplica, cómo `vault_write` lo soporta.

**Corregido**
- CDF-008 (Codex): dos menciones de "34 tools" en líneas 248 y 1870 actualizadas a "37 tools".
- CDF-005 (Codex): `VAULT_ROOT` corregido en todos los scripts del dating agent (35 scripts) de `Path(__file__).parent.parent` a `Path(__file__).resolve().parent.parent / "vault-grooming-scheduler"`.

---

### v20 — 2026-05-07 `git: —`

**37ª tool (vault_reindex) + AP-15 + Protocolo para LLMs remotos + 3 parches de scripts**

**Agregado**
- Tool `vault_reindex(dry_run?, graph?)` en Grupo 15: reconstruye `search-index.json` desde cero escaneando todas las notas en secciones del vault. Herramienta de recuperación para vaults con índice vacío (`{}`) o corrupto — el caso más común en harnesses que no usan `vault_write` como única interfaz. `--check` mode para session-start validation.
- AP-15: Archivos externos en la raíz del vault — el anti-patrón de colocar `vault-obsidian-architecture.md`, scripts/ o cualquier `.md` suelto en la raíz. Causa: el grafo parsea sus `[[wiki-links]]` de ejemplo como broken links reales del proyecto (decenas de falsos positivos). Layout correcto: vault/ y scripts/ son hermanos, no anidados.
- Sección `## Protocolo de sesión para LLMs remotos`: guía específica para DeepSeek, GPT, Gemini, Claude API y cualquier LLM que no garantice vault_write como única interfaz. Incluye: protocolo de 5 pasos (check→validate→baseline→operate→close), 5 reglas específicas, tabla de compatibilidad con harnesses de terceros.

**Corregido en scripts (vault_write.py, vault_graph.py)**
- `vault_write.py`: timestamps corregidos a ISO 8601 con UTC (`2026-05-07T14:30:22.000Z`) en lugar de timezone-naive. Agregado content gate: notas nuevas con <3 líneas reales retornan `{ ok:false, error:"content_too_short" }`. Campo de retorno `historySaved` renombrado a `created` (boolean: `true` cuando la nota es nueva, `false` cuando se actualiza).
- `vault_graph.py`: solo escanea archivos dentro de las 13 secciones estándar — ignora archivos en raíz del vault, `scripts/`, `README.md` en raíz, etc. (fix para AP-15). Reemplazada función `slug_to_path` (solo buscaba en raíz) por `_build_slug_map` + `_resolve_link`: resolución recursiva por stem, path relativo y últimas 2 partes del path — resuelve `[[identity]]` → `00_System/identity.md`. Normalización de backslashes en paths Windows para evitar falsos orphans. Contrato `Retorna:` actualizado para reflejar el formato real (stats summary + listas top-10, no arrays completos).
- Conteo de tools actualizado: 36 → 37.
- Nuevos scripts implementados: `vault_section_index.py`, `vault_master_index.py` (cierran la deuda de contratos de Grupo 15 definidos en v19). Total: 44 scripts Python.

---

### v19 — 2026-05-07 `git: —`

**Grupo 15 — Índices de Navegación (2 tools nuevas) + Directivas de Proyecto DA-### / DS-###**

**Agregado**
- Tool `vault_section_index(folder, include_subdirs?)` en Grupo 15: genera/actualiza `{folder}/index.md` como artefacto derivado con lista de notas de la sección. Llamado automáticamente por `vault_write` al final de cada escritura. Resuelve el problema de índices manuales que rotan en AP-02 — los section indexes son siempre auto-generados y nunca se editan a mano.
- Tool `vault_master_index()` en Grupo 15: genera `99_Index/index.md` maestro con links a todos los section indexes y conteo de notas por sección. Llama internamente a `vault_section_index` para todas las secciones numeradas.
- Sección `## Directivas de Proyecto — Extensión del 00_System`: documenta la convención `DA-{N}` (Architecture Directives) y `DS-{N}` (Security Directives) para extender `00_System/rules.md` con reglas específicas del proyecto. Incluye: tabla de prefijos, estructura de template de directiva, 5 directivas de referencia validadas en producción (DA-001 AOEB, DA-002 Testing Visual, DA-003 Verificación de Endpoints, DA-004 Gestión de Archivos Temporales, DS-001 Protección de Secretos), guía de 4 pasos para agregar directivas nuevas.
- Conteo de tools actualizado: 34 → 36.

---

### v18 — 2026-05-06 `git: —`

**Auditoría de inconsistencias — 21 correcciones de ambigüedad, anti-patrones y contratos rotos**

**Corregido**
- Header de versión: 16.0 → 17.0 (era incorrecto tras agregar v17 al changelog sin actualizar el header)
- `vault_write` content gate: eliminada referencia al parámetro `action:"create"` inexistente en la firma. La regla ahora expresa "al crear una nota nueva" en lugar de un parámetro que el agente no puede pasar
- `vault_migrate_rollback` Retorna: campos corregidos para coincidir con la implementación real (`deletedCount`, `indexEntriesRemoved`, `reportDeleted`, `message` — no los campos ficticios `removed_notes`/`indexRebuilt`)
- Conteo de tools: 32 → 34 en la tabla "Niveles de implementación" (y referencia `MVP v13` → `MVP v17`)
- `vault_migrate_docs` protocolo: el paso `dry_run:false` no deposita "SOLO en _staging/" — ejecuta staging+clasificación+distribución en una sola llamada. El control de calidad está en el `dry_run:true` previo. Protocolo de 5 fases reestructurado para reflejar la realidad
- Afirmación falsa eliminada: `vault_migrate_docs` NO llama internamente a `vault_backup`. El backup es responsabilidad explícita del agente en Fase 0
- 5 tablas de parámetros corregidas de 3 columnas a 4 columnas (Parámetro|Tipo|**Default**|Descripción): `vault_migrate_rollback`, `vault_env_save`, `vault_code_relation`, `vault_backup`, `vault_restore`
- Umbrales de "contenido mínimo" unificados: 3 líneas (content gate de vault_write y detección de skeleton en vault_audit). El umbral de migración (100 chars) es independiente — aplica al source antes de migrar, no al vault
- AP-03 vs AP-11: definición diferencial explícita. AP-03 = stub con ≥3 líneas reales pero incompleto; AP-11 = 0 líneas reales. Umbrales de prevención unificados al mismo número (3 líneas)
- `.history/` formato unificado: `{ruta__plana}-{YYYY-MM-DDTHH-mm-ss}.md` con doble guión bajo (eliminada versión con guión simple del Principio 3)
- `vault_merge` parámetro `source`: marcado como "Requerido solo para `action:"merge"`" — no para detect/dedup
- Orden del árbol de estructura: `11_Code` movido a su posición numérica correcta (después de `10_Migrated`), con nota explicativa del prefijo 99 para el índice

**Agregado**
- Glosario de conceptos al inicio de la sección de tools: distinción Tools vs Skills, convención del parámetro `project` (siempre slug kebab-case)
- `vault_search` folder: aclarado que filtra recursivamente incluyendo todos los subdirectorios
- `vault_merge action:"dedup"`: documentado el fallback a `mtime` cuando `updatedAt` no existe o es inválido
- `vault_code_relation`: sección `Cuándo usar` agregada (era la única tool sin ella)
- `vault_relation_add`: tabla de decisión vs `vault_diagram_save` — cuándo usar cada una para ERDs
- `cmd_exec`: definido como herramienta del harness externa a las 34 vault-tools, con nota sobre nombres alternativos según implementación
- Skills `vault-migrator` y `security-auditor`: definidas como protocolos de orquestación (no tools adicionales)
- `vault_validate`: nota sobre carpetas opcionales (`11_Code`, `99_Index`) vs obligatorias (00–10)
- `99_Index` agregada a la tabla "Carpetas visibles en Obsidian"
- Sección "Inicializar un vault desde cero": secuencia de 6 pasos para crear un vault nuevo sin documentación preexistente
- `vault_restore` parámetro `confirm`: aclarado que `false` rechaza la operación (no ejecuta), `true` ejecuta

---

### v17 — 2026-05-06 `git: —`

**Convención de nombre de vault: prefijo `vault-*` obligatorio**

**Agregado**
- Convención de nombre en `## Estructura del Vault`: el directorio raíz del vault debe llamarse `vault-{nombre}` (ej: `vault-mi-proyecto`, `vault-ans`, `vault-homelab`). Regla explícita para el agente: SIEMPRE usar el prefijo `vault-` al crear un vault nuevo.

---

### v16 — 2026-05-06 `git: —`

**2 tools nuevas documentadas + implementación de `vault_migrate_rollback.py`**

**Agregado**
- Tool `vault_validate(path?, folder?, check?)` en Grupo 6 (Salud del Vault): valida frontmatter YAML (campos `id` y `title` requeridos), estructura de carpetas numeradas y legibilidad de índices. Más quirúrgico que `vault_audit` — opera nota a nota sin calcular health score. Previene AP-12 y AP-13 proactivamente.
- Tool `vault_merge(source, conflict?, action?)` en Grupo 9 (Migración): fusiona vault externo en el vault activo (`action:"merge"`, modos `skip/overwrite/rename`); detecta duplicados internos (`action:"detect"`); fusiona duplicados conservando el más reciente (`action:"dedup"`, destructivo — requiere backup previo).
- Script `vault_migrate_rollback.py` implementado en el repo: parsea `_report-{proyecto}-{fecha}.md`, extrae rutas distribuidas y stubs, preview con `confirm=false`, ejecución con `confirm=true`, limpia `search-index.json` de las entradas eliminadas y borra el reporte.

---

### v15 — 2026-05-06 `git: —`

**Protocolo de migración segura — prevención de skeleton files (AP-11) y wiki-links rotos (AP-14)**

**Agregado**
- `vault_migrate_docs`: flujo de 3 fases reemplazado por protocolo de 5 fases con gates de validación explícitos entre cada fase (Fase 0 pre-flight → Fase 1 staging con content gate → Fase 2 clasificación con resolución de duplicados → Fase 3 distribución topológica → Fase 4 verificación post-migración). Cada gate debe pasar antes de continuar a la siguiente fase.
- Regla de escritura atómica en `vault_write`: `action:"create"` requiere mínimo 3 líneas de contenido real (excluye frontmatter, `TODO`, guiones vacíos). Si el contenido no está listo → retorna `content_too_short` → la nota no se crea. No aplica a `action:"append"` ni a notas del sistema.
- Regla de wiki-links en `vault_write`: solo escribir `[[nombre-nota]]` cuando la nota destino ya existe. Verificar con `vault_search` antes de linkear. `[[]]` y `[[ ]]` están prohibidos.
- Caso de uso concreto: "Migra la documentación del proyecto X al vault" — secuencia completa de 5 fases con comandos exactos.

---

### v14 — 2026-05-06 `git: —`

**4 anti-patrones adicionales encontrados por inspección directa de vault real**

**Agregado**
- AP-11: Skeleton files — frontmatter válido, cuerpo con `TODO`/placeholders/guiones vacíos. El agente los indexa y consume contexto sin recibir información. Prevención: mínimo una sección con 2 líneas reales; `vault_audit()` detecta notas <5 líneas de contenido real.
- AP-12: Frontmatter inconsistente entre notas del mismo tipo — campos faltantes, tipos mezclados (timestamp con/sin comillas, `migratedFrom` relativo vs absoluto). Rompe `vault_list`, búsquedas y deduplicación. Prevención: `vault_write` como único punto de creación; nunca editar frontmatter manualmente.
- AP-13: Timestamps inválidos o incompletos — `"2026-05-06T..."` literal con puntos suspensivos, sin zona horaria. `vault_diff` y `vault_timeline` no pueden ordenar versiones. Prevención: `vault_write` genera timestamps con `new Date().toISOString()` automáticamente; `vault_audit()` valida patrón ISO 8601.
- AP-14: Wiki-links rotos o vacíos — `[[]]`, `[[ ]]`, links a notas renombradas o eliminadas. Agentes siguen links que no resuelven. Prevención: `vault_graph()` reporta `brokenLinks[]`; `vault_audit()` penaliza −2 por link roto; links solo se escriben cuando la nota destino ya existe.

---

### v13 — 2026-05-06 `git: —`

**Rollback quirúrgico de migración — `vault_migrate_rollback` + AP-10**

**Agregado**
- Tool `vault_migrate_rollback(report_path, confirm)`: deshace una migración usando el `_report-{proyecto}-{fecha}.md` como mapa. Elimina solo las notas y stubs creados por esa migración — el resto del vault no se toca. Guard `confirm:false` muestra preview antes de ejecutar. Los archivos del `source_path` original nunca se modifican.
- Tabla de decisión `vault_migrate_rollback` vs `vault_restore`: rollback quirúrgico cuando solo la distribución fue incorrecta; restore completo cuando el vault quedó en estado inconsistente más amplio.
- Comportamiento de seguridad en `vault_migrate_docs`: backup automático `pre-migration-{proyecto}-{fecha}` antes de ejecutar Fase 2 (distribución). El reporte se conserva hasta confirmación explícita del usuario.
- AP-10 en anti-patrones: migración sin plan de rollback — síntoma, causa, señal de alarma y prevención.
- Checklist de migración actualizado: `vault_backup` antes de migrar + paso de rollback si la distribución no fue correcta.

---

### v12 — 2026-05-06 `git: —`

**Anti-patrones de implementación + checklist para repos existentes — extraídos de auditoría real**

**Agregado**
- Sección `Anti-patrones de implementación — Guía de prevención`: 9 anti-patrones documentados con síntoma, causa, señal de alarma y prevención específica usando las tools del estándar.
  - AP-01: Documentación alucinada (herramientas que no existen en el código)
  - AP-02: Proliferación de versiones del mismo documento (~140KB de redundancia)
  - AP-03: Stubs sin política de expansión (notas <30 líneas abandonadas)
  - AP-04: Features aspiracionales documentadas como implementadas
  - AP-05: Múltiples fuentes de verdad para el mismo dato (IPs inconsistentes)
  - AP-06: Templates sin instancias reales (SLOs/métricas/alertas sin usar)
  - AP-07: ADRs incompletos (sin opciones evaluadas ni consecuencias)
  - AP-08: Documentación anclada a versiones obsoletas
  - AP-09: Runbooks fuera de estructura (todos en deploy/ independientemente del tipo)
- `Checklist de implementación en repositorio existente`: 4 fases ordenadas — auditoría previa, migración selectiva, fuentes canónicas, activación de observabilidad — con criterio de éxito: `vault_audit() ≥ 80` antes de declarar el vault operativo.
- Árbol actualizado: `06_Diagrams/flow/` y `02_Observability/waf/` faltaban en el árbol pero estaban en las tools.

**Correcciones**
- Grupos reordenados y renumerados correctamente: 10=Timeline, 11=Vista consolidada, 12=Código, 13=Backups, 14=Seguridad.
- `vault_timeline` tenía grupo propio de nombre pero estaba físicamente dentro del Grupo 9 — ahora tiene su propio encabezado `Grupo 10`.
- Versión actualizada de `5.0` a `11.0` (luego `12.0`), "22 tools" corregido a "31 tools", "MVP v5" a "MVP v11".
- `data/vault/` en sección Obsidian → `{data-dir}/vault/`.
- Tabla de Obsidian expandida con `11_Code`, `09_Infrastructure/pipelines`, `09_Infrastructure/secrets` y subfolders de `02_Observability`.

---

### v11 — 2026-05-06 `git: —`

**Cobertura DevOps completa expandiendo secciones existentes — observabilidad, CI/CD, secrets, variables de entorno**

**Árbol ampliado**
- `01_Projects/{slug}/envs.md` — variables de entorno por ambiente: nombre, propósito, si es sensible, proveedor de gestión — nunca valores reales.
- `02_Observability/metrics/` — SLIs y KPIs: qué se mide, servicio, objetivo, unidad, herramienta de recolección.
- `02_Observability/alerts/` — reglas de alerta: condición, umbral, canal de notificación, link al runbook de respuesta.
- `02_Observability/slos/` — SLOs: indicador (SLI), objetivo (%), ventana de tiempo, política de burn rate.
- `08_Runbooks/pipeline/` — procedimientos para ejecutar, reparar o reintentar pipelines CI/CD.
- `09_Infrastructure/pipelines/` — definición de pipelines CI/CD: plataforma, etapas, triggers, artefactos.
- `09_Infrastructure/secrets/` — secretos gestionados: metadatos de qué existe, proveedor, scope, rotación — nunca el valor real.

**Tools extendidas**
- `vault_log_error`: nuevos tipos `metric`, `alert`, `slo` → subsecciones de `02_Observability/`.
- `vault_runbook_save`: nueva categoría `pipeline` → `08_Runbooks/pipeline/`.
- `vault_infra_save`: nuevos tipos `pipeline` (→ `pipelines/`) y `secret` (→ `secrets/`). Campos de `config` documentados para ambos tipos. Guard explícito: `type:'secret'` nunca almacena el valor real.

**Nueva tool**
- `vault_env_save(project, environment, vars[], description?)`: crea/actualiza `01_Projects/{slug}/envs.md`. Upsert por ambiente con tabla Markdown: nombre, descripción, requerida, default, sensible, proveedor. Variables `sensitive:true` muestran `🔒 (secreto)` — el valor nunca se escribe.

---

### v10 — 2026-05-06 `git: —`

**Backups completos: vault + BD + archivos — Grupo 13; manifiesto y registry; correcciones de doc**

**Agregado**
- Tool `vault_backup(label?)`: snapshot completo del vault a `vault-backups/vault-{ts}[-label]/`. Genera `.manifest.json` con desglose por sección (folder, notes, files, sizeKB) y agrega entrada al `.backup-registry.json` centralizado. Retorna `manifest.vault` con `sections[]` y `totals`.
- Tool `vault_backup_list()`: lee `.backup-registry.json` (O(1)) con fallback a leer manifests individuales. Retorna por cada backup: `name`, `label`, `createdAt`, `noteCount`, `fileCount`, `sizeKB`, `sections[]`.
- Tool `vault_restore(backup_name, confirm)`: sobreescribe vault con backup seleccionado. Guard `confirm:true` obligatorio. Reconstruye índice de búsqueda automáticamente.
- `vault-backups/.backup-registry.json` — log cronológico centralizado de todos los snapshots de vault (más reciente primero).
- `.manifest.json` dentro de cada backup — inventario completo: `sections[{ folder, notes, files, sizeKB }]` + `totals`.
- `00_System/backups/` — nueva subcarpeta en el árbol del vault: registro documental de todos los backups ejecutados por el agente (vault, BD, archivos).
- Flujo documentado para backup de BD: `cmd_exec` (pg_dump/mysqldump/sqlite3/mongodump) + `vault_write` → `00_System/backups/db-{nombre}-{fecha}.md` con motor, tablas, tamaño, ruta del dump y comando de restauración.
- Flujo documentado para backup de archivos: `cmd_exec` (Compress-Archive/tar) + `vault_write` → `00_System/backups/files-{desc}-{fecha}.md`.
- Helpers internos para copia recursiva, conteo de notas/archivos, cálculo de tamaño, construcción de manifiesto y gestión del registry.

**Correcciones de documento**
- Árbol de `Estructura del Vault` restaurado con `00_System/` en raíz (sin wrapper de directorio de datos específico).
- `vault-backups/` mostrado como directorio hermano del vault, en bloque separado.
- Ejemplos del Grupo 12 reemplazados por nombres genéricos (`{proyecto}`, `server.mjs`, `store.mjs`) — el doc es un estándar reutilizable, no debe contener nombres específicos de ninguna implementación.
- Regla establecida: todo backup ejecutado por el agente (vault, BD, archivos) debe tener nota en `00_System/backups/`.

**Capas de protección del vault**
1. `.history/` por nota — protege ediciones accidentales (automático desde v1)
2. `vault_backup` snapshot — protege pérdidas catastróficas (carpetas borradas, restauraciones fallidas)
3. `00_System/backups/` — trazabilidad documental de qué, cuándo y cómo restaurar

---

### v9 — 2026-05-06 `git: —`

**Documentación de código con cardinalidad — Grupo 12 (11_Code/)**

**Agregado**
- Carpeta `11_Code/` en la estructura del vault — corazón del proyecto: documentación de archivos de código fuente con propósito, exports, imports, responsabilidades y relaciones de cardinalidad.
- Tool `vault_code_module`: crea/actualiza `11_Code/{project}/{file-slug}.md`. `file_path` es el identificador canónico — el archivo en disco no se mueve ni copia nunca. Campos: `file_path`, `description`, `language`, `exports`, `imports_from`, `responsibilities`, `notes`. Upsert por `filePath` en el índice.
- Tool `vault_code_relation`: registra relación de cardinalidad entre dos archivos (`imports`, `extends`, `implements`, `calls`, `uses`, `re-exports`, `depends_on`), con `cardinality` opcional (`1:1`, `1:N`, `N:1`, `N:M`) y `label` libre. Deduplicación por `(from, to, type)`. Auto-regenera `code-map.md`.
- Tool `vault_code_map`: genera/regenera `11_Code/{project}/code-map.md` con diagrama Mermaid `graph TD` — nodos = archivos, aristas = relaciones con tipo y cardinalidad.
- `11_Code/.code-index.json` — fuente de verdad: array `modules[]` + array `relations[]` por proyecto.
- Helper `regenerateCodeMap(projectSlug)` compartido entre `vault_code_relation` y `vault_code_map`.
- Nota en sección `vault_migrate_docs`: archivos de código fuente (`.js`, `.ts`, `.py`, etc.) **nunca** se migran — solo documentación.
- Grupo 12 documentado en este archivo con formatos de nota, `.code-index.json`, tabla de tipos de relación, tabla de cardinalidades y ejemplo de `code-map.md`.

**Principio establecido**
- `vault_code_module` = documentación del archivo (qué es, qué hace, qué exporta).
- `vault_code_relation` = cardinalidad entre archivos (cómo se conectan).
- `vault_code_map` = vista visual del grafo completo de código.

---

### v8 — 2026-05-06 `git: —`

**Vista consolidada del proyecto — vault_project_overview**

**Agregado**
- Tool `vault_project_overview`: crea/actualiza `01_Projects/{slug}/overview.md` con vista estructural consolidada del proyecto.
- Auto-colecta desde el vault index filtrado por tag de proyecto: dependencias (`07_Knowledge/dependency/`), frameworks (`07_Knowledge/framework/`), decisiones (`03_Decisions/`), patrones activos (`05_Patterns/`, excluye deprecated), infraestructura (`09_Infrastructure/`).
- Parámetro `extra_sections` (objeto `{ "Título": "contenido" }`) para secciones adicionales libres.
- Preservación en re-ejecución: description y runtime se leen del archivo existente si no se pasan como parámetros — evita sobreescribir datos manuales al re-generar.
- Retorna `{ ok, path, action:'created'|'updated', stats: { frameworks, dependencies, decisions, patterns, infra }, summary }`.
- Documentado en Grupo 10 de este archivo (Grupo de Auditoría de Seguridad renombrado a Grupo 11).

**Diferencia conceptual establecida**
- `vault_project_overview` = qué ES el proyecto (stack, deps, decisiones, patrones, infra).
- `vault_project_status` = en qué ESTADO está el proyecto (progreso, blockers, qué se hizo hoy).

---

### v7 — 2026-05-06 `git: —`

**Dependencies, frameworks y vault_timeline**

**Agregado**
- Categorías `dependency` y `framework` en `vault_knowledge_save` — documentación obligatoria al instalar paquetes o incorporar frameworks.
- Carpetas `07_Knowledge/dependencies/{proyecto}/` y `07_Knowledge/frameworks/{proyecto}/` en estructura del vault.
- Estructura mínima requerida para notas `dependency`: propósito, por qué se eligió, alternativas descartadas, uso en proyecto, configuración relevante, caveats.
- Tool `vault_timeline`: reconstruye la trayectoria cronológica de un tema cruzando sesiones, changelog, decisiones, errores, patrones, infra, knowledge y dependencies en una sola llamada.
- Source `dependencies` en `vault_timeline` — busca en `07_Knowledge/dependencies/` y `07_Knowledge/frameworks/`.
- Prioridades 5 y 6 en tabla de detección de `vault_migrate_docs` para frameworks y dependencias.
- Regla en system prompt: `vault_knowledge_save(category:'dependency')` SIEMPRE al instalar un paquete.

**Modificado**
- `vault_knowledge_save`: enum ampliado a 7 categorías (`+ dependency, framework`).
- `vault_migrate_docs`: tabla de prioridades extendida a 12 niveles; señales para `framework`, `package`, `npm`, `pip`, `library` ruteadas a `07_Knowledge/frameworks/` y `dependencies/`.
- `vault_timeline`: ALL_SOURCES incluye `dependencies`; SOURCE_MAP incluye las nuevas carpetas.

---

### v6 — 2026-05-06 `git: —`

**Migración con staging y subcarpetas por tema**

**Agregado**
- `10_Migrated/_staging/` como zona de aterrizaje obligatoria: todos los docs aterrizan aquí antes de clasificarse o distribuirse.
- Flujo de migración en **3 fases explícitas**: Staging → Clasificación → Distribución. Antes era directo al destino sin paso intermedio.
- Subcarpetas por tema en `07_Knowledge`: `apis/{proveedor}/`, `configs/{herramienta}/`, `glossary/{dominio}/`, `concepts/{proyecto}/`, `business-rules/{modulo}/`.
- Subcarpetas por entorno/proyecto en `09_Infrastructure`: `services/{proyecto}/`, `servers/{entorno}/`, `databases/{proyecto}/`, `network/{entorno}/`, `containers/{proyecto}/`.
- Tabla de prioridad de detección de destino con orden explícito (10 niveles) — la primera señal que coincide gana.
- Distinción formal **Reporte / Decisión / Conocimiento**: define qué es cada tipo, su destino correcto y adónde nunca debe ir.
- Frontmatter extendido: nuevos campos `staged_at` y `distributed_to` en notas migradas.

**Modificado**
- `vault_migrate_docs`: flujo actualizado a 3 fases; stubs en `direct/` e `indirect/` ahora incluyen link al destino final.
- Reporte de migración incluye sección de nuevas subcarpetas creadas durante la distribución.
- `vault-migrator` skill: ahora incluye distribución automática a subcarpetas + `vault_audit` post-migración.

---

### v5 — 2026-05-02 `git: —`

**Auditoría de seguridad**

**Agregado**
- Tool `vault_security_scan`: escáner estático con 45 reglas en 13 categorías, cobertura OWASP Top 10 completa.
- Skill `security-auditor`: protocolo completo de auditoría (`vault_security_scan` + revisión manual + `npm audit` + plan de remediación).
- `getMitigation()`: mitigaciones específicas por cada `ruleId` — no genéricas.
- Outputs en vault: reporte consolidado en `02_Observability/vulnerabilities/`, nota individual por hallazgo crítico/alto, resumen ejecutivo en `03_Decisions/`.
- Secretos detectados redactados como `[REDACTED]` en todos los outputs del vault.
- Tabla de mapeo OWASP Top 10 (2021) → categorías cubiertas.

---

### v4 — 2026-05-02 `git: —`

**Migración de documentación y compatibilidad Obsidian**

**Agregado**
- Tool `vault_migrate_docs`: migración de documentación externa con clasificación en 3 niveles (direct/indirect/excluded).
- Carpeta `10_Migrated/` con subcarpetas `direct/`, `indirect/`, `excluded/`.
- Reporte de migración `_report-{proyecto}-{fecha}.md` con tabla de decisiones.
- Skill `vault-migrator`: protocolo con `dry_run` previo + confirmación.
- Conversiones automáticas para compatibilidad Obsidian: wiki-links, imágenes, frontmatter, kebab-case.
- Sección de compatibilidad con Obsidian Desktop + plugins recomendados.

---

### v3 — 2026-05-01 `git: —`

**Knowledge, runbooks, infraestructura y auto-context injection**

**Agregado**
- Tools: `vault_knowledge_save`, `vault_knowledge_get` — conocimiento estructurado por categoría (glossary, api, concept, business-rule, config).
- Tools: `vault_runbook_save`, `vault_runbook_log` — procedimientos operacionales con historial de ejecuciones.
- Tools: `vault_infra_save`, `vault_infra_map` — registro de infraestructura y mapa de red Mermaid auto-generado.
- Tool `vault_audit` — health score del vault con detección de huérfanas, obsoletas, patrones atascados y links rotos.
- Auto-context injection en `buildMessages()`: inyecta las 4 notas más relevantes del vault en cada llamada al LLM (RAG sin embeddings).
- Carpetas `07_Knowledge/`, `08_Runbooks/`, `09_Infrastructure/`.
- Mermaid rendering en la UI del vault.

---

### v2 — 2026-05-01 `git: —`

**Patrones y diagramas**

**Agregado**
- Tool `vault_pattern_save` — registro de patrones con ciclo de vida (planificado → en_progreso → implementado | deprecado | refactoring).
- Tool `vault_pattern_list` — listado agrupado por estado.
- Tool `vault_diagram_save` — diagramas Mermaid/ASCII/PlantUML en 5 categorías (entity, component, sequence, dependency, flow).
- Tool `vault_relation_add` — cardinalidad entre entidades con auto-generación del ERD Mermaid.
- Carpetas `05_Patterns/` y `06_Diagrams/`.
- Auto-actualización del `{proyecto}-patterns-index.md` en cada `vault_pattern_save`.
- ERD auto-generado en `vault_relation_add`: detecta si es DB-like (`erDiagram`) o module/service (`graph TD`).

---

### v1 — 2026-05-01 `git: —`

**Vault core**

**Agregado**
- Diseño inicial del Vault Obsidian como patrón de memoria persistente para agentes LLM.
- 9 tools core: `vault_write`, `vault_read`, `vault_append`, `vault_search`, `vault_list`, `vault_log_error`, `vault_project_status`, `vault_diff`, `vault_graph`.
- Carpetas: `00_System/`, `01_Projects/`, `02_Observability/`, `03_Decisions/`, `04_Sessions/`, `99_Index/`.
- Frontmatter YAML universal: `id`, `title`, `createdAt`, `updatedAt`, `tags`.
- Versionado automático en `.history/` en cada `vault_write` sobre nota existente.
- Índice full-text `99_Index/search-index.json` con score ponderado (título×4, palabras, preview).
- Grafo de wiki-links `99_Index/graph.json`.
- Auto-session logging: `vaultAppendSessionEntry` al inicio y fin de cada turno.


### AP-70 - Politica de mutacion ilegible o invalida

Una politica existente que no se puede leer o interpretar no equivale a una politica ausente. Las operaciones gobernadas deben detenerse y exponer el error; la auditoria informa la incidencia sin inventar ni sobrescribir reglas. La reparacion requiere intervencion del propietario.


### AP-71 - Concepto importante sin página propia

**Enforcement:** `audit` · **Introducido:** v41.26 (2026-11-16)

Un término que varias notas mencionan —un nombre propio de dos o más palabras o una
sigla, con la misma regla de entidades que usa `vault_ingest`— y que ningún fichero ni
`aliases:` resuelve. Es el lint de la LLM Wiki de Karpathy: «conceptos importantes que
se mencionan sin tener su propia página». `vault_audit` lo publica en
`conceptsWithoutPage` y lleva los más citados a `nextActions` con el `vault_write` que
crea la página; no resta salud. La resolución es la del lector: nombre de fichero o
alias, nunca `title:` (AP-44). El umbral (`UMBRAL_CONCEPTO`) está declarado, no
calibrado. Dueño del criterio: `vault/kernel/normativa/conceptos.py`.

### AP-72 - Comentario que cita una decisión que no existe

**Enforcement:** `guard` · **Introducido:** v41.26 (2026-11-16)

Un comentario dice el porqué y apunta a la decisión que lo registra (Torti Code,
«documentación útil»); si la decisión citada no existe, el lector sigue la cita y no
encuentra nada. En el repositorio, `vault_doc_sync --check` falla con
`adr_sin_fichero` por cada `ADR-NNNN` del código sin su `docs/adr/NNNN-*.md`. En un
vault, `vault_code_sync` acepta como destino de `@vault:` una decisión de
`03_Decisions/` que existe (`es_adr`) y sigue dando por huérfana la que no. Lo que no
mide —que el comentario no repita el código— está declarado como
`cobertura_descubierta` en la metodología que publica `vault_sdd_init`, con su motivo:
un detector por parecido léxico sería un guard débil.

### AP-73 - Fuente archivada modificada

**Enforcement:** `guard+audit` · **Introducido:** v41.27 (2026-11-17)

La capa cruda de la LLM Wiki de Karpathy es inmutable: el modelo la lee y nunca la
edita. Una fuente que `vault_ingest --archivar-fuente` guardó en `10_Migrated/fuentes/`
con `type: migrated` y `status: archived` es la prueba que citan en `source:` las notas
derivadas, y una fuente editada después convierte esa cita en una afirmación que nadie
puede comprobar. El dueño de la escritura (`vault_io.atomic_write_text`) rechaza toda
reescritura con `IMMUTABLE_NOTE` y la pista de ingerir la nueva versión como fuente
nueva; escribir los mismos bytes no es reescribir. Al archivar, `vault_ingest` registra
`sha256_cuerpo`, la huella del cuerpo tal como el dueño lo guarda, y `vault_audit`
publica en `archivedSourcesModified` la fuente cuyo cuerpo ya no la tiene —lo que cambió
fuera del dueño—. Una fuente archivada antes de que existiera la huella sale como no
verificable, no como intacta. No declara inmutable `10_Migrated`: eso sigue siendo
decisión del dueño del vault. Dueño del criterio: `vault/kernel/contenido.py`.

### AP-74 - Operación sin fila en la bitácora

**Enforcement:** `audit` · **Introducido:** v41.27 (2026-11-17)

Cada ingesta deja una fila en un log que solo crece (Karpathy). Una nota que entró por
`vault_ingest --commit` sin la fila `ingested` de su pasada en
`00_System/.change-log.jsonl` es material sin procedencia operativa. `vault_ingest`
escribe el mismo id de pasada en cada nota (`ingest_pass`) y en la fila que anota por el
puerto `bitacora_cambios`; `vault_audit` lista en `ingestsWithoutLog` las notas cuya
pasada no nombra ninguna fila, en solo lectura. Una nota ingerida antes de que existiera
el id cuenta como no verificable: enlazarla por una ventana de tiempo sería adivinar.

### AP-75 - Decisión cerrada reescrita

**Enforcement:** `guard+audit` · **Introducido:** v41.27 (2026-11-17)

Una decisión aprobada no se reescribe: se escribe la sucesora y se enlaza (Torti Code).
Cambiar el frontmatter —la transición, el `superseded_by`— no reescribe el porqué;
cambiar el cuerpo sí. Un vault que declara `sustitucion` en `00_System/reglas.json`
convierte la norma en guard: el dueño de la escritura rechaza con `IMMUTABLE_NOTE` el
cambio de cuerpo de una decisión cerrada y señala `vault_supersede`. La auditoría corre
siempre: `vault_audit` publica en `closedDecisionsRewritten` el ADR cerrado cuyo cuerpo
ya no es el de su primera versión cerrada en `.history/`. Sin versiones la decisión sale
como no verificable: el change log no guarda cuerpos y un cambio hecho a mano no deja
versión.

### AP-76 - Nota viva con la revisión vencida

**Enforcement:** `audit` · **Introducido:** v41.27 (2026-11-17)

La documentación desactualizada es peor que ninguna, y lo que la evita es un dueño, una
fecha de revisión y una herramienta que avise (Torti Code). Una nota con `revisado_en`
cuya cadencia —`cadencia_dias` de la nota o la de la llamada— ya pasó sale en la lista de
trabajo de `vault_drift_detect --mode antiguedad`, con la aritmética de las normas
(`estado_de_revision`). Vencer no es fallar: la lista nunca pone `ok` en falso, porque una
puerta por fecha haría que lo barato fuera poner hoy en `revisado_en` sin releer nada.
`vault_audit` publica además en `aiRisksReviewOverdue` la misma señal acotada al registro
de riesgos de IA (`risk_type: ai`, ISO/IEC 23894), que `vault_risk_save` escribe siempre
con `revisado_en` y `cadencia_dias`.

### AP-78 - Decisión de IA de impacto alto sin evaluación por afectado

**Enforcement:** `audit` · **Introducido:** v41.27 (2026-11-18)

ISO/IEC 42005 no se queda en a quién afecta una decisión de IA: por cada afectado, la
evaluación completa dice cuán probable es el daño, cuán grave y cómo se mitiga. AP-65
vigila lo primero; AP-78, lo segundo, y solo sobre las decisiones que AP-65 ya da por
buenas. `vault_ai_decision --assessment` registra por afectado `likelihood` e `impact` en
las escalas 1-5 de `vault_risk_save` y una `mitigation`, rechaza sin escribir una entrada
mal formada (`INVALID_LIKELIHOOD`, `INVALID_IMPACT`, `INVALID_VALUE`) y declara
`evaluacion_por_afectado: completa | parcial`. `vault_audit` publica en
`aiDecisionsWithoutPartyAssessment` las decisiones `critical`/`high` que nombran
afectados sin esa evaluación. Es lista de trabajo, no puerta: un registro incompleto vale
más que ninguno. Una decisión que no usa la opción se escribe como antes.

### AP-77 - Registro con la conservación vencida sin disposición

**Enforcement:** `audit` · **Introducido:** v41.27 (2026-11-18)

ISO 15489 pide un calendario de conservación y una disposición para cada registro. El
calendario vive en `vault_registry` junto a la clase de documento de cada sección
(`CONSERVACION_POR_CLASE`, `CONSERVACION_POR_SECCION`): un plazo en días o `permanente`, y
una disposición entre `conservar`, `revisar` y `archivar`. Ninguna destruye: la
no-derogación vale también para las notas, y destruir es un acto de la organización que el
producto no ejecuta. `vault_drift_detect --mode conservacion` lista en `pendientes` el
registro cuya última actividad —la más reciente de `revisado_en`, `updatedAt` y
`createdAt`— más su plazo ya pasó, con la aritmética de las normas (`estado_de_revision`);
uno en `status: archived` ya tiene su disposición. Vencer no es fallar: la lista nunca pone
`ok` en falso y nunca borra ni mueve nada. Se distingue de AP-76, que solo mira notas que
declaran `revisado_en` y pide comprobar que siguen siendo ciertas.

### AP-79 - Nota sin entrada autosuficiente

**Enforcement:** `audit` · **Introducido:** v41.27 (2026-11-19)

Una nota de una a tres líneas cortas obliga a quien no estuvo en la conversación que la
escribió —un auditor humano, un agente externo— a reconstruir el contexto antes de
entenderla. La nota escalonada se lee como un artículo de enciclopedia: una entrada de
dos a cuatro oraciones que se sostiene sola —qué es, por qué importa, en qué estado está,
de dónde sale— y debajo las capas que crecen con el conocimiento, `## Contexto`,
`## Detalle` y `## Fuentes`, nunca relleno (AP-45): lo que falta se declara como esbozo
con `expand_by`. El criterio es uno, `vault.kernel.contenido.profundidad_de_nota`, para
los generadores que componen la nota y para `vault_audit`, que publica en `notesDepth` la
profundidad por nivel y por tipo, en `issues.notesWithoutLead` la nota de artículo sin
entrada y el registro de evento sin entrada ni enlace a su nota padre, y las primeras en
`nextActions`. Es lista de trabajo, no puerta: no pesa en el `healthScore` ni en el
`healthIndex`, y `vault_write` no rechaza las notas que ya existen. La nota que viene de
una fuente la cita: `## Fuentes` dice de dónde sale, y las tools que escriben desde el
repo —el onboarding, `vault_code_module`, `vault_requirement_save`— ponen la capa con la
ruta, el documento o el fichero de donde sale.

### PAT-7 - Desacuerdo legítimo declarado: contradicts entre notas

**Enforcement:** `recommended` · **Introducido:** v41.26 (2026-11-16)

Cuando dos notas sostienen cosas incompatibles y el desacuerdo es legítimo —dos fuentes
que miden distinto, una evidencia sin cerrar—, una de ellas lo declara en su frontmatter
con el predicado `contradicts` de la ontología (`contradicts: ["[[otra-nota]]"]`, inverso
`contradicted_by`). `vault_fuente_unica` deja de contar ese conflicto como deuda AP-05 y
lo publica en `declared_disagreements`; `vault_context_pack`, al seleccionar una de las
dos notas, entrega también la otra con `disagrees_with`. Una tercera nota que discrepa sin
declararlo mantiene el conflicto abierto. No añade ningún valor de `status`: el
vocabulario es cerrado y el desacuerdo es una relación entre notas, no un estado. Lector
único de la declaración: `vault/kernel/normativa/desacuerdos.py`.

### PAT-8 - Respuesta compilada en el wiki

**Enforcement:** `recommended` · **Introducido:** v41.27 (2026-11-17)

Una respuesta que sintetiza varias notas y valdrá en otra sesión vuelve al vault como
página, con sus citas, en vez de perderse con la conversación: es la consulta de la LLM
Wiki de Karpathy. `vault_ingest --desde-pack` la escribe como un solo borrador que cita en
`related:` y en el cuerpo las notas del paquete de `vault_context_pack`, y su envelope
declara `pattern: PAT-8`. Nace en `draft` y con integridad baja hasta que una persona la
revise, y un paquete sin notas del vault se rechaza. El protocolo de sesión lo propone en
el momento «Para recordar».

### PAT-9 - Esquema del agente generado

**Enforcement:** `recommended` · **Introducido:** v41.27 (2026-11-17)

El fichero que un agente lee en cada tarea —`AGENTS.md`, `CLAUDE.md`…— se genera desde los
registros del vault: mapa de carpetas, CN-01, dónde viven las decisiones, el comando de
pruebas que declara el dueño y el protocolo de sesión (capa de esquema de Karpathy;
AGENTS.md corto de Torti Code). `vault_preferences --adapters` recorta las preferencias para
caber en `LINEAS_MAXIMAS_ADAPTER` líneas y, si un adaptador pasaría del presupuesto aun así,
no escribe ninguno y lo dice con `VALIDATION_FAILED`: un esquema largo se lee en diagonal.

### PAT-10 - Taxonomía de operaciones de lógica de negocio y catálogo oficial de patrones

**Enforcement:** `recommended` · **Audiencia:** `consumidor` · **Introducido:** v41.27 (2026-11-24)

Todo análisis determinista de features, flujos y patrones sobre un repositorio (propio o de
terceros) clasifica cada capacidad en el vocabulario cerrado de las ocho operaciones
universales de lógica de negocio (`auth`, `rule`, `lifecycle`, `workflow`, `transform`,
`event`, `integration`, `query` — o `unclassified` cuando no hay señal verificable, AP-45)
sin acoplar el estándar a un dominio concreto. En paralelo, todo patrón arquitectónico, de
diseño, concurrencia o resiliencia detectado o registrado usa el nombre oficial reconocido
en la industria (GoF, Fowler PoEAA, Evans DDD, Hohpe EIP, Cockburn, Richards & Ford, Nygard)
desde el catálogo canónico único (`vault/autoria/patrones_diseno.py`). `vault_code_query --scan-path`
y `vault_pattern_list --catalog/--scan-path` publican `pattern: PAT-10` en su salida.

### AP-80 - Arista de grafo sin sello epistémico ni confianza

**Enforcement:** `guard` · **Audiencia:** `consumidor` · **Introducido:** v41.27 (2026-11-26)

Mezclar enlaces verificados en disco (`wiki_link`, `implements`, `supersedes`) con heurísticas
(`shared_tag`, `same_section`, `mentions`) o sugerencias ambiguas sin distinguir su origen induce
a tratar conjeturas como hechos (`AP-45`). Toda arista consolidada por `vault.grafo.aristas` y
proyectada por `vault_graph` / `vault_subgraph` lleva `epistemic` en el vocabulario cerrado
`('EXTRACTED', 'INFERRED', 'AMBIGUOUS')` y `confidence` en `[0.0, 1.0]`.

### AP-81 - Saturación de contexto sin presupuesto ni offloading a puntero

**Enforcement:** `guard` · **Audiencia:** `consumidor` · **Introducido:** v41.27 (2026-11-26)

Acumular salidas extensas de herramientas y estructuras sin tope dentro de la ventana de contexto
degrada al agente tras 15–20 turnos (`SPEC-06`). `vault_context_pack` acota toda recuperación a
`budget_tokens` y `vault/kernel/presupuesto_contexto.py` fija `HARD_CAPS_CONTEXTO` y
`offload_texto_a_puntero` bajo `00_System/context-offload/` (`AP-36`) para punteros de `~15` tokens.

### AP-82 - Recurso adquirido sin Dispose/RAII, lease ni cierre ordenado

**Enforcement:** `guard` · **Audiencia:** `interno_estandar` *(privada)* · **Introducido:** v41.27 (2026-11-26)

Norma interna de desarrollo del estándar (`SPEC-05` Pilar 5): todo recurso escaso adquirido en
procesos del toolkit (archivos, locks, timers, subprocesos, temporales) debe liberarse mediante
`GestorDispose` (`vault/kernel/ciclo_ejecucion.py`) o `with`/`ExitStack` en orden LIFO e
idempotente, sin ocultar la causa raíz (`AP-51`), con `LeaseHeartbeat` en operaciones largas y
`instalar_cierre_ordenado` ante `SIGTERM`/`SIGINT`.

### AP-83 - Orquestación o lote sin DAG acíclico, compensación Saga ni checkpoint

**Enforcement:** `guard` · **Audiencia:** `interno_estandar` *(privada)* · **Introducido:** v41.27 (2026-11-26)

Norma interna de desarrollo del estándar (`SPEC-05` Etapa 2): los pipelines internos declaran sus
dependencias como DAG acíclico validado con `graphlib.TopologicalSorter` (`vault_fix_all.py`), y
las mutaciones compuestas en lote disponen de compensación determinista por pre-SHA Git
(`SagaPreSha`) y checkpoints JSONL idempotentes con replay (`CheckpointLog`) bajo `00_System/`.

### AP-84 - Nombres importados o definidos sin consumidor

**Enforcement:** `guard` · **Audiencia:** `interno_estandar` *(privada)* · **Introducido:** v41.29 (2026-12-12)

Un import que su módulo no usa es una arista falsa del grafo de imports y una definición privada
que nadie referencia es una promesa de API que nadie puede tomar. `vault_arch.nombres_muertos` la
detecta por AST —sin dependencias fuera de stdlib, mirando ids de `ast.Name` y no texto— y
`vault_arch --check` bloquea el nombre muerto nuevo en el commit que lo introduce, con la baseline
`dead_names` fundacional congelada que solo puede encoger. Los re-exports de facto —un nombre que
otro módulo toma con `from <módulo> import <nombre>`— se declaran y no se quitan; los imports bajo
`if TYPE_CHECKING:` no se auditan porque su consumidor son las anotaciones. El heal del
2026-12-12 (`audits/architecture/heal_imports_ap84.py`) quitó 233 imports muertos con el criterio
del propio guard y dejó el registro en `audits/_heal_ap84.json`.

### PAT-11 - Navegación Grafo primero y análisis estructural compacto

**Enforcement:** `recommended` · **Audiencia:** `consumidor` · **Introducido:** v41.27 (2026-11-26)

Antes de ejecutar barridos amplios con `grep`/`Glob`, el agente consulta el mapa estructural
compacto (`vault_subgraph --report`: *God Nodes*, comunidades *Label Propagation* deterministas,
puentes y confianza epistémica), explica nodos clave (`--explain`) o traza rutas mínimas
(`--path A B`). `vault_preferences --adapters` publica la directiva *Grafo primero* en los
adaptadores generados para clientes externos.

### PAT-12 - Forma documental con presupuesto

**Enforcement:** `recommended` · **Audiencia:** `consumidor` · **Introducido:** v41.29 (2026-12-07)

Toda nota documental que un agente escribe puede declarar su forma (`document_shape`) entre las del
dueño (`vault.kernel.redaccion.ESPECIFICACIONES_FORMA`), y cada forma lleva un presupuesto de líneas
y palabras min/nominal/max calibrado con percentiles del corpus de notas reales —p50 nominal,
p75-p90 techo—, no a ojo. `vault_write --shape informe` devuelve `shape_review` con el estado
(`bajo`/`en_rango`/`alto`) y las secciones recomendadas; `vault_audit` diagnostica sin penalizar.
El presupuesto es informativo: el guard duro se retiró porque la CI mostró que un mínimo calibrado
con percentiles rechazaba contenido legítimo con todas las secciones correctas — quien escribe
decide. Evidencia y método: `audits/redaccion/calibracion-2026-12-07/`.
