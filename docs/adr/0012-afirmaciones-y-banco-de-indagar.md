# ADR-0012: afirmaciones con evidencia y banco de evaluación para `vault-indagar`

- **Estado:** propuesto (2026-12-02). No se escribe código hasta que el responsable elija opción.
- **Fecha:** 2026-12-02
- **Decisión propuesta:** ver «Propuesta».
- **Alcance:** «Fuera de alcance» de [`vault-indagar`](../../agent/skills/vault-indagar/SKILL.md) y hallazgo S-02 del [inventario](../INVENTARIO-DE-CARACTERISTICAS.md).
- **Responsable:** CARLOS IVAN CM, mantenedor del estándar (`AP-64`).
- **Origen:** «procede con todo» del 2026-12-02; el agente propone en vez de implementar porque las dos piezas crean contrato nuevo.

## Contexto (Observado, 2026-12-02)

- **Afirmaciones:** la skill marca cada afirmación con su marcador y la ruta de su fuente, pero la afirmación vive solo en la respuesta. No tiene identificador estable y no se puede volver a ella. Su dependencia, las relaciones tipadas, existe desde [ADR-0009](0009-relaciones-tipadas.md) (`relations:` con `depends_on`, `implements`, `validates` y `decided_by`). Falta el esquema de la afirmación.
- **Banco de evaluación:** `vault/consulta/evaluacion_memoria.py` (412 líneas, `recall_at_k`, `mrr`, `unanswered_rejection_rate`) tiene un test y ningún importador de producción (S-02). No hay casos etiquetados: preguntas con las notas que deberían salir y las que no.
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

Pendiente del responsable. Mientras no elija opción, no hay código ni contrato nuevo.

## Consecuencias

- Hasta la decisión, `vault-indagar` sigue sin afirmaciones tipadas ni banco de evaluación, y no puede afirmarse que la búsqueda mejoró.
- Con la opción propuesta, A2 crea contrato solo cuando una indagación acabe en decisión, y B1 exige un banco escrito a mano por el responsable.
- Secciones añadidas el 2026-12-02 para cumplir AP-07; no deciden nada.
