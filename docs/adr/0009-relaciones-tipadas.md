# ADR-0009: relaciones tipadas opcionales (RDD-8 a RDD-10)

- **Estado:** propuesto (2026-12-02). No se escribe código hasta que el responsable lo apruebe.
- **Fecha:** 2026-12-02
- **Decisión propuesta:** el frontmatter admite `relations:` con claves cerradas (`depends_on`, `implements`, `verifies`, `decided_by`), cada una con una lista de destinos simples. El grafo las lee además de los wiki-links.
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
