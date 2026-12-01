# Plan: ideas de rsc-harness para VOA (protocolo Teseo)

**Fecha:** 2026-11-30.
**Fuente externa:** `ericrisco/rsc-harness`, commit `0ecba21` (2026-11-25), licencia MIT. Se leyó en solo lectura. Las ideas se reimplementan en Python; no se copia código.
**Protocolo:** skill `refactor-codebase` (Teseo v2.5.1-rc.1).
**Estado:** plan sin ejecutar. No se ha tocado código.

## 1. Alcance

Este plan evalúa ocho ideas del repositorio externo y planea cómo llevarlas a VOA sin romper el contrato de las tools que ya existen.

**Decisión de clasificación.** Ninguna idea es un `PURE_REFACTOR`, porque todas añaden capacidad. Según Teseo, una capacidad nueva no entra en un changeset de refactor. Por eso cada idea va en su propio lote y en su propio commit. A cada lote se le aplica la disciplina preventiva de Teseo: contrato congelado, compuerta, paridad de modos y evidencia.

| Clase | Ideas |
|---|---|
| `COMPATIBLE_EVOLUTION`: añade campos o flags opcionales y el comportamiento sin ellos no cambia | RSC-1, RSC-2, RSC-4 |
| `FEATURE`: tool, puerta o tipo nuevo | RSC-3, RSC-6, RSC-7 |
| Por investigar: puede estar cubierta ya | RSC-5, RSC-8 |

**Fuera de alcance**, por contradecir reglas de VOA:

- los commits automáticos de conocimiento, porque ningún commit se hace sin un «sí» explícito;
- la autoactualización desde npm y los permisos de git sin preguntar, porque rompen las reglas de no usar dependencias externas y de no actuar sin aprobación;
- la instalación en 19 asistentes y el catálogo de 273 skills, porque son otro producto.

## 2. Estado inicial (fases 0A a 0C)

**Observado:**

- **Repositorio:** `HEAD` es `c37787cd`, en la rama `collaboration-agent`.
- **Cambios sin commitear:** 134 entradas, todas del trabajo SD-1..SD-10 de hoy.
- **Salud del trabajo actual:** `vault_gate --strict --nivel rapida` dio 28 de 28 puertas en verde, y pasaron 422 tests acotados.
- **Carril `merge` pendiente:** la suite entera no se ha corrido. El trabajo actual toca `vault/kernel/protocolo_de_sesion.py`.

**Decisión (línea roja 4):** no se empieza ningún lote con el árbol sucio. El lote L0 exige primero commitear el trabajo SD, con el «sí» del responsable, y correr el carril `merge` cuando el responsable lo ordene. Sin eso no hay una línea base limpia contra la que medir la paridad.

### Entorno operacional E(P): solo las dimensiones activas

| Dimensión | Evidencia | Cómo se congela |
|---|---|---|
| Python con stdlib y PyYAML | promesa de producto en `CLAUDE.md` | ningún lote añade dependencias; lo vigila la puerta de dependencias de `vault_gate` |
| Node nativo para MCP | `mcp/nodejs/vault-mcp-server.mjs` | el catálogo se regenera solo con `vault_fix_all` |
| Sistema de archivos del vault | `vault/kernel/` (IO atómico y locks) | los JSONL nuevos usan las mismas primitivas que `banderas.py` |
| Host Windows | entorno de esta sesión | **Limitación:** `teseo_runner.py` responde `BLOCKED` fuera de POSIX. Las compuertas reales serán las de VOA (`vault_gate`, `vault_test_scope --sin-suite` y tests acotados), no el runner de Teseo. |

### Arquitectura AS-IS de los flujos afectados

```text
 agente / CLI / MCP ──► cli/runner.py ──► scripts/vault_*.py (fachadas)
                                              │
     ┌────────────────────────────────────────┼─────────────────────────────┐
     ▼                                        ▼                             ▼
 vault_onboard.py (4743 l.)          vault_code_review.py (345 l.)   vault_ronda --flag
   --dry-run: _merge_stub()            └► vault/kernel/code_review.py   └► vault/kernel/banderas.py
   devuelve "dry_run" por nota            ejecutar_code_review()           TIPOS_BANDERA = gap, stale,
   [l.1479-1492]                          [l.740], findings con            schema_drift, format_feedback
   sin vínculo entre ensayo y real        severity/code; sin memoria       [l.23] ──► 00_System/.flags.jsonl
                                          entre rondas                          │
 vault_sanacion (alias) ──► vault/ciclo_de_vida/sanacion.py                      ▼
   plan medido, solo lectura           vault_propagate --curate-plan / --curate-apply
   [main l.431, --phase/--strict/--baseline]   (vault/ciclo_de_vida/curacion.py, Saga)

 vault_gate.py (PUERTAS) ──► salud (código de salida)
 vault_produccion.py     ──► «¿puede usarlo otra persona?» [? UNVERIFIED: semántica del código de salida]
 vault_doc_counts.py     ──► cifras de la prosa contra el registro canónico
 tests/test_skills_*.py  ──► estructura de las skills (versión, flags, comandos); sin pruebas de comportamiento
```

## 3. Hallazgos: qué aporta cada idea y estado

| ID | Idea | Qué falta hoy en VOA (evidencia) | Estado |
|---|---|---|---|
| RSC-1 | **Plan con huella.** El ensayo emite `plan_id` (sha256 del plan canónico). El modo real con `--accept-plan <id>` recalcula el hash y, si no coincide, devuelve `PLAN_CHANGED` sin escribir. | `vault_onboard --dry-run` no vincula el ensayo con la ejecución real (`_merge_stub`, l.1479). Seis tools más siguen el patrón ensayo/`--apply`: `frontmatter_completar`, `frontmatter_heal`, `supersede`, `history_compact`, `vault_project --heal` y `--curate-apply`. | CONFIRMED |
| RSC-2 | **Registro de revisión.** Un JSONL de solo añadir, máximo 3 rondas, sin repetir un hallazgo ya visto. Junta los duplicados y marca `verify: true` en los graves, que luego intenta refutar un agente nuevo. | `ejecutar_code_review` (kernel, l.740) no guarda memoria entre rondas. `findings` no tiene identidad estable ni agrupación. | CONFIRMED |
| RSC-3 | **Auditoría de prompts de skills.** Detecta IDs de modelo retirados, frases que narran la historia del texto, enlaces `../<id>/SKILL.md` a skills inexistentes y bloques de código sin cerrar. Una excepción solo vale si lleva su motivo en la misma línea. | `tests/test_skills_*` comprueban versión, flags y comandos, pero no el texto como prompt. | CONFIRMED |
| RSC-4 | **Profundidad de revisión según la ruta.** La decide lo que toca el cambio, no el autor. | `vault_test_scope` ya elige el carril por ruta (kernel → `merge`). `vault_code_review` no publica ninguna profundidad. | CONFIRMED |
| RSC-5 | **Afirmaciones obsoletas contra una fuente única.** | `vault_doc_counts` ya cubre las cifras. Falta el estado declarado, como «pendiente» sobre trabajo hecho en `docs/sdd/gaps.md`, `08-roadmap.md` o las notas de seguimiento. | CANDIDATE: medir antes cuántos casos hay |
| RSC-6 | **Procedimiento repetido.** A la tercera vez, proponer automatizarlo. | `vault-mejora-continua` escala solo errores, a la segunda repetición. `TIPOS_BANDERA` no tiene un tipo de procedimiento. | CONFIRMED (diseño), CANDIDATE (consumidores del enum) |
| RSC-7 | **Evaluación de skills por comportamiento,** con integridad: anula la medida si el agente sin skill leyó la skill o las respuestas esperadas. | No existe nada equivalente. Necesita ejecutar un modelo, fuera de la promesa «sin dependencias». | CANDIDATE: requiere especificación y ADR |
| RSC-8 | **`doctor` con salud y preparación separadas.** | `vault_gate` (salud) y `vault_produccion` (preparación) ya están separados. | CANDIDATE: probablemente `NOT_APPLICABLE` |

## 4. Contratos a congelar antes de tocar código (golden master, fase 1)

**Propuesta:** el lote L0 congela estas parejas de modo y canal. Cada una se ejecuta en `vault-sandbox/` y se compara antes y después de su lote.

1. Para RSC-1, el sobre de `vault_onboard --dry-run` y el del modo real sin `--accept-plan`, por CLI y por MCP. Con el flag ausente, la salida debe ser idéntica salvo el campo nuevo `plan_id`, que solo se añade.
2. Para RSC-2 y RSC-4, el sobre de `vault_code_review` sobre un repositorio fixture. Se mantienen las claves actuales (`verdict`, `summary`, `findings`, `vault_impact` y demás) y la rama `NO_DATA` (l.226). Los campos nuevos solo se añaden.
3. Para RSC-6, el formato de `00_System/.flags.jsonl` y la salida de `--curate-plan` con los tipos actuales.
4. **Paridad de modos (F4):** cada flag nuevo entra en `tests/test_paridad_de_modos.py`. Lo que el modo real rechaza, el ensayo también lo rechaza, con el mismo `error_code` y sin escribir en disco.

## 5. Plan por lotes (fase 3)

Cada lote va en su propio commit. Al terminar el lote se corren los tests del lote, `vault_test_scope --changed --correr --sin-suite`, `vault_gate --strict --nivel rapida` y `vault_fix_all` si cambian los derivados. Un lote que toca `vault/kernel/` deja pendiente el carril `merge`, que se corre al cerrar el conjunto y solo con la orden del responsable.

| Lote | Idea | Ficheros | Carril | Depende de |
|---|---|---|---|---|
| L0 | Precondición | commit del trabajo SD, el carril `merge` y la captura del golden master del §4 | merge | decisión del responsable |
| L1 | RSC-3 | módulo nuevo `vault/meta_toolkit/estandar/auditoria_de_prompts.py`, puerta `skills_prompt` en `PUERTAS` y `tests/test_auditoria_de_prompts.py` | dev | L0 |
| L2 | RSC-1 | hoja nueva `vault/kernel/huella_de_plan.py` (JSON canónico y sha256, sin marcas de tiempo), `--accept-plan` en `vault_onboard`, el código `PLAN_CHANGED` en el registro de errores y el catálogo MCP regenerado | dev, y merge al cierre | L0 |
| L3 | RSC-1, extensión | `--accept-plan` en `supersede`, `frontmatter_completar`, `frontmatter_heal`, `history_compact`, `vault_project --heal` y `--curate-apply` | dev | L2 |
| L4 | RSC-4 | hoja de datos `vault/kernel/riesgo_de_cambio.py` (ruta → profundidad 0, 1 o 3) y campo `review_depth` en `vault_code_review` | dev, y merge al cierre | L0 |
| L5 | RSC-2 | `00_System/.review-ledger.jsonl` con las primitivas de `banderas.py`, consolidación determinista, `verify: true` en los graves y skill `vault-code-review` v1.1 con el paso del refutador | dev, y merge al cierre | L4 |
| L6 | RSC-6 | tipo `procedimiento` en `TIPOS_BANDERA`, conteo de repeticiones (≥3) en `--curate-plan` y `vault-mejora-continua` v1.2 | dev, y merge al cierre | L0 |
| L7 | RSC-5 | primero, solo una medición en solo lectura de los estados declarados frente al repositorio; el código se decide después | dev | L0 |
| L8 | RSC-8 | leer la semántica de salida de `vault_produccion`. Si ya separa salud y preparación, se cierra como `NOT_APPLICABLE`. | dev | L0 |
| L9 | RSC-7 | especificación y ADR con un responsable humano (AP-64): esquema `agent/skills/<id>/evals/cases.yaml` y verificador de integridad sobre transcripciones. La ejecución del modelo queda fuera del producto. | sin código hasta la decisión | L1 |

**Orden recomendado:** L0 → L1 → L2 → L4 → L5 → L3 → L6 → L7 → L8 → L9.

- **Inferencia:** L1 va primero porque es de coste bajo y no toca el kernel, así que valida el ciclo completo del lote con riesgo mínimo.
- **Inferencia:** L2 y L4 son hojas del kernel sin dependencias de dominio y respetan la capa 1.

### Criterios de aceptación por idea

- **RSC-1:**
  - sin `--accept-plan`, la salida es la de hoy más el campo `plan_id`;
  - con un id correcto, la escritura es la de hoy;
  - con un id viejo, se devuelve `PLAN_CHANGED`, el código de salida no es 0 y el disco queda intacto;
  - CLI y MCP dan el mismo veredicto.
- **RSC-2:**
  - la cuarta ronda se rechaza con un código propio;
  - un hallazgo repetido (mismo fichero y solapamiento alto de palabras, sin contar la línea) no se publica dos veces;
  - el test incluye un caso negativo: dos defectos distintos de la misma clase en un fichero siguen siendo dos.
- **RSC-3:** cada regla tiene un fixture que falla y otro que pasa. Una excepción sin motivo es un hallazgo.
- **RSC-4:** la tabla de rutas vive en un solo sitio, y `review_depth` sale de ella, nunca de un parámetro del autor.
- **RSC-6:** un procedimiento registrado tres veces sobre el mismo destino aparece en `--curate-plan` como candidato a automatizar. Con dos, no aparece.

## 6. Riesgos y remediación

| Riesgo | Remediación |
|---|---|
| Cambiar el sobre de una tool rompe a sus consumidores MCP | solo se añaden campos; el golden master del §4 lo comprueba; el catálogo se regenera con `vault_fix_all` |
| Un ensayo acepta lo que el modo real rechaza (familia F4) | cada flag nuevo entra en `tests/test_paridad_de_modos.py` |
| Falso verde de un test cuyo argv no llega al contrato (familia F10) | se comprueba que `error_code` sea distinto de `INVALID_ARGS` |
| Un hash de plan no estable (orden de claves, rutas con `\` en Windows, marcas de tiempo) | JSON canónico (`sort_keys`, rutas POSIX, sin campos temporales) y un test que calcula el hash dos veces |
| Un enum nuevo en `TIPOS_BANDERA` que un consumidor no conoce | **Sin verificar:** antes de L6 hay que buscar cada lector del enum, incluido el catálogo MCP |
| La lista de modelos retirados de RSC-3 envejece | una sola constante declarada, con su fecha de revisión |
| RSC-7 introduce una dependencia de un modelo | la ejecución queda fuera de la wheel; el producto solo trae el esquema y el verificador determinista |

## 7. Decisiones del responsable

1. **L0:** autorizar el commit del trabajo SD y el carril `merge`. Hasta entonces el plan está bloqueado.
2. **Alcance:** decidir si se ejecutan solo L1, L2, L4 y L5 (las ideas confirmadas) o también L6 a L9.
3. **RSC-7:** nombrar a un responsable humano para el ADR de la evaluación por comportamiento.

## 8. Ejecución (2026-11-30)

El responsable eligió L1, L2, L4 y L5. L0 se cerró con los commits `faca0f30` (VOA)
y `e7e9bb7` (Teseo), sin `wheel/`. El golden master de `vault_onboard --dry-run` y
de `vault_code_review --files` se capturó antes de tocar código; sus claves se
comprueban como subconjunto en los tests de cada lote.

| Lote | Hecho | Pruebas | Estado |
|---|---|---|---|
| L1 (RSC-3) | `vault/meta_toolkit/estandar/auditoria_de_prompts.py`, enganchada en `vault_doc_sync.scan()` | `tests/test_auditoria_de_prompts.py` (10) | Observado: verde; skills del repo limpias |
| L2 (RSC-1) | hoja `vault/kernel/huella_de_plan.py`; `vault_onboard --dry-run` publica `plan_id` y `plan_size`; `--accept-plan <id>`; código `PLAN_CHANGED` | `tests/test_huella_de_plan.py` (9) y contratos de catálogo y errores (130) | Observado: verde |
| L4 (RSC-4) | hoja `vault/kernel/riesgo_de_cambio.py`; campo `review_depth` en `vault_code_review` | `tests/test_riesgo_de_cambio.py` (22) | Observado: verde |
| L5 (RSC-2) | hoja `vault/kernel/registro_de_revision.py`; `vault_code_review --ledger <clave>`; código `REVIEW_ROUNDS_EXCEEDED`; skill `vault-code-review` v1.1 (v1.0 congelada) con el paso del refutador | `tests/test_registro_de_revision.py` (7) | Observado: verde |

**Desviaciones del plan (Decisión):**

- **L1** no añade una tool ni una puerta nuevas: la auditoría vive dentro de la
  puerta `doc_sync`. Una tool nueva exige catálogo MCP, README, spec y RBAC; la
  puerta existente ya agrega problemas por `kind`.
- **L2:** solo el ensayo publica `plan_id`. En el modo real cada nota escrita
  cambia el disco a mitad de corrida, y su huella no describiría el plan
  revisado. `--accept-plan` recalcula el plan con un ensayo interno antes de
  escribir.
- **L4:** la tabla de rutas no es la de `vault_test_scope`. Aquella es de este
  repositorio y vive fuera de la wheel; la de revisión es genérica, porque el
  repositorio revisado es el del usuario. Cada tabla tiene una sola fuente.
- **L5:** `findings` sigue completo en cada ronda (contrato L0). Lo nuevo de la
  ronda va en `review_ledger.new`. Sin `--ledger` el sobre no cambia.
- **Paridad de modos (F4):** `--accept-plan` con `--dry-run` se rechaza con
  `INVALID_ARGS`, con test. `--ledger` no tiene modo de ensayo, así que no entra
  en `tests/test_paridad_de_modos.py`.

**Pendiente (Sin verificar):** el carril `merge` (suite completa y
`vault_gate --strict`), obligatorio porque L2, L4 y L5 tocan `vault/kernel/`.
Se lanza solo con orden del responsable. L6 a L9 siguen fuera de alcance.

- **Hallazgo de la puerta rápida (corregido):** `arquitectura` marcó `00_System/.review-ledger.jsonl` como escritura de sistema sin dueño. Se declara con dueño kernel en `SUBRUTAS_DE_SISTEMA_SIN_REPOSITORIO` (`scripts/vault_arch.py`) y como memoria con git en `ESTADO_DEL_VAULT` (`vault/kernel/estado_del_vault.py`). Tras corregirlo, `vault_gate --strict --nivel rapida` da 28/28.
