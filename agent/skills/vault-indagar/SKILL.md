---
name: vault-indagar
description: "Trigger: answer a question with evidence, compare options before a decision, or check whether the vault knows enough. Interprets the question, retrieves and reads the sources, separates observed from inferred, reports contradictions and gaps, and hands the decision to its human owner."
allowed-tools: Bash(vault *) Read Grep
argument-hint: "--query QUESTION [--max-sensitivity public|internal|restricted]"
entry-point: none
version: "1.0"
---

# vault-indagar (v1.0)

Ciencia de datos sobre el vault sin base de datos ni embeddings: una pregunta se
responde con afirmaciones citadas, su incertidumbre y lo que falta para decidir.
Nace de la propuesta `07_Knowledge/vault-data-science-and-reasoning-proposal.md`
de vault-dev-codex. Esta skill cubre las fases que se pueden hacer hoy con tools
del catálogo. Las afirmaciones se persisten como sección de la nota que las
produce (ADR-0012, A2: ver «Afirmaciones persistidas»); el banco de evaluación es
herramienta de laboratorio fuera de la wheel (ADR-0012, B2).

`vault-recordar` arma el contexto. `vault-indagar` lo examina: decide qué se
sostiene, qué choca y qué falta.

## Hard rules

- La respuesta puede ser «evidencia insuficiente». Nombra entonces el dato que
  falta y dónde se obtendría. No rellenes un hueco con lo que es plausible.
- Cada afirmación lleva su marcador (Observado, Inferencia, Propuesta, Decisión,
  Sin verificar) y la ruta de la nota que la sostiene (SP-02: solo rutas que una
  búsqueda confirmó).
- Varias copias del mismo texto son **una** fuente, no corroboración
  independiente.
- Un enlace o una arista del grafo es una asociación declarada. No prueba
  similitud, correlación ni causa. Una correlación exige población, variables,
  método de medida e incertidumbre. Una causa exige además un diseño causal.
- Filtra por permiso antes de leer: `--max-sensitivity` va en la recuperación,
  no después.
- La decisión es del responsable humano (AP-64). Esta skill presenta opciones,
  criterios y riesgos. No aprueba ni registra un ADR sin orden.
- Una búsqueda truncada, un índice desfasado o una nota ilegible se informan.
  Una consulta incompleta no se reporta como completa.

## Steps

```bash
# 1. Interpretar: intención, sujetos y filtros que el parser entiende
vault run vault_query_parse --query "por qué agrupar las actualizaciones del índice" --explain

# 2. Recuperar candidatos dentro del permiso, con las señales de ranking
vault run vault_context_pack --query "agrupar actualizaciones del índice" --intento revisar --max-sensitivity internal --explain

# 3. Confirmar que existe cada nota antes de citarla
vault run vault_search --query "índice CRUD" --max-sensitivity internal

# 4. Leer entera cada nota que sostiene una afirmación
vault run vault_read --path 07_Knowledge/crud-performance-improvement-proposal.md --max-sensitivity internal

# 5. Relaciones declaradas, acotadas: dirección, saltos y tope de nodos
vault run vault_subgraph --seeds 07_Knowledge/crud-performance-improvement-proposal.md --hops 2 --direction both --max-nodes 40

# 6. Si dos notas vigentes se contradicen, declarar el desacuerdo (PAT-7, escribe)
vault run vault_propagate --mark-contradicts 07_Knowledge/a.md --other-note 07_Knowledge/b.md --reason "cifras de latencia incompatibles"
```

El paso 6 escribe en el vault. Se ejecuta solo si el usuario lo autoriza. Sin
autorización, el desacuerdo se informa en la respuesta.

## Decision gates

| Situación | Acción |
|---|---|
| `vault_query_parse` deja la intención ambigua y la ambigüedad cambia la respuesta | Pregunta al usuario antes de recuperar |
| El pack viene vacío o sus `warnings` dicen que el índice está desfasado | `vault run vault_reindex --check` y, si lo confirma, reindexa con orden del usuario; después repite el paso 2 |
| Una fuente solo aparece en el extracto del pack | Léela entera (paso 4) antes de apoyarte en ella |
| Dos notas vigentes dan valores incompatibles | Recoge las dos con su fecha y ruta; no elijas una en silencio |
| La pregunta es «por qué» y no hay justificación escrita ni prueba causal | Lista las hipótesis en competencia como Inferencia |
| La pregunta es «qué decidimos» | Entrega opciones, criterios, riesgos y desconocidos; para registrar la decisión usa la skill [vault-decision](../vault-decision/SKILL.md) |
| La síntesis valdrá la próxima sesión | Escríbela como borrador con la skill [vault-redaccion](../vault-redaccion/SKILL.md), forma `sintesis` o `informe` |

## Questions and expected evidence

| Pregunta | Qué evidencia se espera |
|---|---|
| ¿Qué? ¿Cuál? | Extracto de la fuente, alcance y estado vigente; ambigüedad expuesta |
| ¿Cómo? ¿Con qué? | Pasos en orden, prerrequisitos y la fuente real |
| ¿Cuándo? ¿Dónde? | Fecha del hecho distinta de la fecha de observación; ruta y revisión |
| ¿Por qué? | Justificación escrita o prueba causal; si no hay, hipótesis en competencia |
| ¿Para qué? | Objetivo declarado, separado del resultado observado |
| ¿Qué cambió? ¿Qué afecta? | Fuentes antes y después; lo impactado queda como candidato hasta comprobarlo |
| ¿Qué decidimos? | Criterios, evidencia, compromisos, riesgos, desconocidos, responsable y fecha de revisión |

## Filtros que se repiten

| Argumento | Descripción |
|---|---|
| `--query` | La pregunta en lenguaje llano |
| `--max-sensitivity` | Excluye notas cuyo `cia_sensitivity` supere `public`, `internal` o `restricted` |

## Output contract

La respuesta tiene cinco partes, en este orden:

1. **Pregunta interpretada:** el texto original, la intención y los filtros
   aplicados.
2. **Afirmaciones:** cada una con su marcador y la ruta de su fuente. Indica si
   la fuente la sostiene directamente, solo la afirma o la apoya como inferencia.
3. **Contradicciones y desconocidos:** notas en conflicto, fechas que faltan y
   fuentes desfasadas.
4. **Opciones para decidir** (solo si la pregunta lo pide): criterios,
   compromisos, riesgos y lo que falta comprobar. La decisión queda pendiente del
   responsable.
5. **Límites de la consulta:** sensibilidad máxima aplicada, notas excluidas como
   histórico, avisos del pack, truncamientos y notas ilegibles.

## Afirmaciones persistidas (ADR-0012, A2)

Solo cuando la indagación acaba en una nota de sesión o de decisión. La nota
lleva una sección `## Afirmaciones` con una fila por afirmación:

| ID | Afirmación | Marcador | Fuente |
|---|---|---|---|
| C-001 | Enunciado breve y comprobable | Observado | `ruta/de/la-nota.md` |

- `C-NNN` es correlativo dentro de la nota y no se reutiliza; se cita como
  `[[nota#Afirmaciones]]` más el ID.
- Una afirmación sin fuente lleva el marcador «Sin verificar».
- Sin tipo nuevo ni campo de frontmatter: la nota se escribe con `vault_write`
  como cualquier otra.

## Fuera de alcance (propuesta, sin implementar)

- Afirmaciones como nodos del grafo (tipo `Claim`, opción A1): descartada por
  ADR-0012 (aceptado A2 el 2026-12-02); reabrirla exige un ADR nuevo.
- Un banco de evaluación cableado a una tool (opción B1): ADR-0012 eligió B2.
  `evaluacion_memoria` vive en `vault/meta_toolkit/estandar/` y no viaja en la
  wheel.
- Cualquier motor adicional (índice derivado, modelo de lenguaje): exige un ADR y
  una comparación contra la línea base en Markdown.
