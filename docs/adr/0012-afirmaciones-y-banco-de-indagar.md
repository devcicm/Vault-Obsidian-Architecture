# ADR-0012: afirmaciones con evidencia y banco de evaluación para `vault-indagar`

- **Estado:** aceptado (2026-12-02, CARLOS IVAN CM). Propuesto el mismo día; el responsable eligió A2 + B2.
- **Fecha:** 2026-12-02
- **Decisión:** A2 + B2 (ver «Decisión»).
- **Alcance:** «Fuera de alcance» de [`vault-indagar`](../../agent/skills/vault-indagar/SKILL.md) y hallazgo S-02 del [inventario](../INVENTARIO-DE-CARACTERISTICAS.md).
- **Responsable:** CARLOS IVAN CM, mantenedor del estándar (`AP-64`).
- **Origen:** «procede con todo» del 2026-12-02; el agente propone en vez de implementar porque las dos piezas crean contrato nuevo.

## Contexto (Observado, 2026-12-02)

- **Afirmaciones:** la skill marca cada afirmación con su marcador y la ruta de su fuente, pero la afirmación vive solo en la respuesta. No tiene identificador estable y no se puede volver a ella. Su dependencia, las relaciones tipadas, existe desde [ADR-0009](0009-relaciones-tipadas.md) (`relations:` con `depends_on`, `implements`, `validates` y `decided_by`). Falta el esquema de la afirmación.
- **Banco de evaluación:** `vault/consulta/evaluacion_memoria.py` al proponer (hoy en `vault/meta_toolkit/estandar/`, ver «Decisión»; 412 líneas, `recall_at_k`, `mrr`, `unanswered_rejection_rate`) tiene un test y ningún importador de producción (S-02). No hay casos etiquetados: preguntas con las notas que deberían salir y las que no.
- **Motores adicionales:** ninguno propuesto. La regla de la skill sigue: un motor nuevo exige ADR y comparación contra la línea base en Markdown.

## Opciones

### Afirmaciones

- **A1. Tipo de nota `Claim`** con escritor propio (`vault_claim_save`): `claim_id`, `statement`, `marker`, `relations.depends_on` hacia sus fuentes. Es lo más trazable, y lo más caro: tipo nuevo en `SCHEMA_POR_TIPO`, golden master, contrato MCP y normas.
- **A2. Afirmaciones como sección de una nota existente** (la nota de sesión o de decisión que las produce), con un identificador local `C-NNN` y la fuente en la misma fila. Sin tipo nuevo; el grafo no las ve.
- **A3. No persistirlas.** La respuesta de la skill basta; se persiste solo lo que acaba en un ADR.

### Banco de evaluación

- **B1. Cablear `evaluacion_memoria`** como `vault_search --evaluar <casos.yaml>`, con un banco pequeño (10–20 preguntas) sobre `vault-sandbox/`. Carril manual, nunca `dev`.
- **B2. Declararlo herramienta de laboratorio**: se queda fuera de la wheel (como `meta_toolkit.estandar`; el resto de `meta_toolkit` sí viaja, FLAG-008) y S-02 se cierra como decisión, no como código.

## Propuesta

**A3 ahora y A2 cuando una indagación acabe en decisión**, porque A1 es un tipo nuevo sin un segundo consumidor que lo pida. **B1**, porque el módulo ya existe y probado, y sin banco «la búsqueda mejoró» no se puede afirmar; el banco se escribe a mano y es del responsable, como `reglas.json` ([ADR-0011](0011-reglas-json-es-del-responsable.md)).

## Lo que el responsable debe decidir

1. A1, A2 o A3 para las afirmaciones.
2. B1 o B2 para el banco y, si B1, quién escribe las preguntas etiquetadas.

## Decisión

**Decisión (CARLOS IVAN CM, 2026-12-02): A2 + B2.** Sustituye a la «Propuesta» (A3 + B1), que se conserva como antecedente.

- **A2. Afirmaciones como sección de la nota que las produce.** Cuando una indagación acaba en una nota de sesión o de decisión, sus afirmaciones van en una sección `## Afirmaciones` con una fila por afirmación: identificador local `C-NNN` (correlativo dentro de la nota), enunciado, marcador (Observado, Inferencia, Propuesta, Decisión, Sin verificar) y la ruta de su fuente. Sin tipo nuevo, sin cambio de `SCHEMA_POR_TIPO` y sin contrato MCP. El grafo no ve la afirmación; ve el enlace a la fuente, que ya cuenta. El formato vive en [`vault-indagar`](../../agent/skills/vault-indagar/SKILL.md).
- **B2. El banco es herramienta de laboratorio.** `evaluacion_memoria` se muda a `vault/meta_toolkit/estandar/` y queda fuera de la wheel (`SUBPAQUETES_FUERA_DE_LA_WHEEL`, `empaquetado/fuera-de-la-wheel.json`). No se deja alias en `vault/consulta/`: un alias tampoco viajaría en la wheel y sería un cruce `consulta → meta_toolkit` sin consumidor de producción. La ruta vieja queda anotada `superseded_by` en el docstring del dueño. S-02 se cierra como decisión.

## Consecuencias

- Antes de la decisión, `vault-indagar` no tenía afirmaciones persistibles ni un destino para el banco. (Texto original conservado: «Hasta la decisión, `vault-indagar` sigue sin afirmaciones tipadas ni banco de evaluación».)
- Con A2, una afirmación se puede citar como `nota#C-NNN` sin esquema nuevo. No es un nodo del grafo: si un segundo consumidor pide consultarlas como nodos, A1 vuelve a abrirse con un ADR nuevo.
- Con B2, sigue sin poder afirmarse que la búsqueda mejoró: no hay banco etiquetado. Si hace falta, B1 exige un ADR nuevo y preguntas escritas a mano por el responsable.
- `vault_arch --check` sin cruces nuevos y `vault_servicio --check` en verde tras la mudanza (2026-12-02).
- Secciones añadidas el 2026-12-02 para cumplir AP-07; no deciden nada.
