# ADR-0009: relaciones tipadas opcionales (RDD-8 a RDD-10)

- **Estado:** aceptado (2026-12-02). Aprobado por el responsable con «procede con todo»; las respuestas de detalle las propuso el agente.
- **Fecha:** 2026-12-02
- **Decisión:** el frontmatter admite `relations:` con claves cerradas (`depends_on`, `implements`, `validates`, `decided_by`), cada una con una lista de destinos simples. El grafo las lee además de los wiki-links.
- **Alcance:** bloque 7.3 del [RDD](../RDD.md) y brecha B5 del [glosario](../GLOSARIO.md).
- **Responsable:** CARLOS IVAN CM, mantenedor del estándar (`AP-64`).
- **Origen:** revisión del RDD del 2026-12-02.

## Contexto (Observado)

Ningún tipo escribe `relations` (`medir_brechas()["B5"] == 10`). El grafo (`vault/grafo/aristas.py`) solo conoce wiki-links sin tipo y `superseded_by`. La trazabilidad requisito → test → ADR (RDD-10) no se puede medir.

## Opciones

- **A. Wiki-links con prefijo** (`[[depends_on::nota]]`): es sintaxis de un plugin de Obsidian y otros lectores no la entienden.
- **B. Campo `relations:` opcional** en el frontmatter, validado por esquema.
- **C. Fichero de aristas aparte:** separa la relación de la nota y rompe la regla de que la nota es la fuente.

## Propuesta

**B**, opcional y sin escritor obligatorio en la primera versión. `vault_graph_inspect` lista las relaciones y los destinos que no existen. RDD-10 se mide después, sobre los requisitos `M`.

## Lo que el responsable debe decidir

1. La lista cerrada de claves de relación.
2. Si un destino inexistente es error de escritura o solo hallazgo de auditoría.

## Decisión (2026-12-02)

Se aplica **B**.

1. **Claves cerradas:** `depends_on`, `implements`, `validates` y `decided_by` (`RELACIONES_TIPADAS` en `vault/kernel/normativa/relaciones.py`, único lector). La propuesta decía `verifies`; la ontología (`scripts/vault_ontology.json`) ya llamaba `validates` a ese predicado, y se usa su nombre para no tener dos. `decided_by` no existía y se añadió a la ontología (inverso `decides`, rango `decision`).
2. **Destino inexistente:** hallazgo de auditoría, no error de escritura. `vault_graph_merge` lo publica entre los enlaces rotos con `source: relations`. Una nota puede declarar una relación con algo que todavía no se ha escrito.

Además, `vault_validate` avisa (sin invalidar) si `relations:` no es un mapa, usa una clave fuera de la lista o una entrada no tiene destinos legibles.

## Resultado medido (`medir_brechas()`, 2026-12-02)

B5 sigue en 10. El campo ya se lee, se valida y entra en el grafo, pero ningún escritor lo emite todavía: los `*_save` no reciben relaciones. Darles un `--relation` es el paso siguiente y entra con su propio test por escritor. RDD-10 (trazabilidad requisito → test → ADR) se mide cuando haya notas con `relations:`.

Tests: `tests/test_relaciones_tipadas.py`.

## Consecuencias

- `relations:` es opcional: una nota sin el campo sigue siendo válida y el grafo la lee por sus wiki-links.
- Un destino que no existe aparece en `vault_graph_merge` como enlace roto con `source: relations`; la escritura no falla.
- Escritores que ya lo emiten: `vault_test_save` (`validates`, resuelto por proyecto desde el índice de requisitos) y `vault_requirement_save` (`--decided_by`). B5 baja a 8; el resto de escritores queda en [PLAN-DE-CIERRE](../PLAN-DE-CIERRE.md) (P2b).
- Sección añadida el 2026-12-02 para cumplir AP-07; no cambia la decisión.
