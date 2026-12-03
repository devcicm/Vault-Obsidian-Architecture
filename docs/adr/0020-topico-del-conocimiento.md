<!-- propiedad: CARLOS IVAN CM · revisión: manual -->
# ADR-0020: Tópico del conocimiento: de qué trata un recuerdo (RDD-24)

- **Estado:** propuesto (2026-12-03).
- **Fecha:** 2026-12-03
- **Pregunta:** ¿cómo declara un recuerdo de conocimiento de qué trata, y cómo se consulta y se agrupa el baúl por ese tema?
- **Alcance:** frontmatter de `07_Knowledge` (y de `vault_write` cuando escribe ahí), `vault_tags`, `vault_search`, `vault_context_pack` y su backend nativo MCP (`AP-48`). No toca la ubicación de las notas.
- **Responsable:** CARLOS IVAN CM, mantenedor del estándar (`AP-64`). Las opciones las redactó el agente.
- **Origen:** pedido del responsable: «tópico en tema ámbito en conocimiento». Fila RDD-24 del [RDD](../RDD.md), entrada «Tópico» y brecha B14 del [glosario](../GLOSARIO.md).

## Contexto (Observado, 2026-12-03)

- `vault_knowledge_save` escribe `category`, `project`, `tags` y `related` (`vault/autoria/conocimiento.py`). `category` dice qué **clase** de conocimiento es (glossary, api, concept, business-rule, config, dependency, framework), no de qué trata. No hay campo `topic`, `domain` ni `ambito`.
- El tema solo existe como faceta `domain` de `canonical_tags` en `00_System/tag-registry.json`, que siembra `vault_init`. En la nota las `tags` son una lista plana: no se sabe cuál es el tema y cuál el tipo, la calidad o el agente.
- **Fallo:** `vault_tags_rebuild` (`scripts/vault_tags.py`) reescribe el registro entero sin `canonical_tags`. Tras el primer rebuild se pierden todas las facetas, y `etiquetas_canonicas` cae al formato histórico: cualquier tag usado alguna vez pasa por canónico, lo que anula la sugerencia de AP-39. El registro de `vault-sandbox` ya está así.
- La siembra de `vault_init` trae valores de un entorno concreto (`ans`, `builderx`, `homelab`, `proxmox`, `mikrotik`, `deepseek`…) en un estándar genérico.
- El catálogo dice que `vault_knowledge_save` «Crea nota en 07_Knowledge/{topic}/»; el código usa la carpeta de la categoría (`CATEGORY_FOLDERS`).
- Ninguna consulta filtra por tema: `vault_search` tiene `--tag`, no `--topic`; `vault_context_pack` no tiene filtro de tema. `vault_timeline --query` lo traza por texto.

## Opciones

- **A. Solo la faceta.** El tema sigue siendo una etiqueta de la faceta `domain`. Se arregla el rebuild para que conserve `canonical_tags` y se vacía la siembra. Barato, pero la nota sigue sin decir cuál de sus tags es el tema y no hay consulta por tópico.
- **B. Campo `topic:` declarado.** Una lista corta en el frontmatter de conocimiento, con vocabulario abierto gobernado por la faceta `domain` (que pasa a llamarse `topic`, con `domain` como alias leído):
  - lo escriben `vault_knowledge_save --topic` y `vault_write --topic`;
  - un tópico fuera del vocabulario se escribe y el sobre lo dice en `topic_warning` con la sugerencia más cercana (misma razón que AP-39: rechazar empuja a omitir el campo);
  - `vault_search --topic` y `vault_context_pack --topic` filtran por él;
  - `vault_tags` deriva `99_Index/topic-index.md`: una nota hub por tópico, derivada, nunca escrita a mano.
- **C. B más carpeta por tópico** (`07_Knowledge/<topic>/`). Se descarta de entrada: la ubicación se deriva del tipo y la fase (glosario, «Ubicación»), una nota con dos tópicos no cabe en dos carpetas y mover cambiaría direcciones de memoria (ADR-0018).

## Recomendación (Propuesta)

**B**, por fases, cada una con su commit y sus tests acotados:

| Fase | Qué | Clase | Aceptación |
|---|---|---|---|
| F0 | `vault_tags_rebuild` conserva `canonical_tags`; la siembra de `vault_init` deja de traer valores de un entorno concreto | FIX, aparte | Test: rebuild sobre un registro con facetas las conserva; `vault_init` siembra facetas sin valores ajenos |
| F1 | Campo `topic:` en el esquema de conocimiento (`SCHEMA_POR_TIPO`), escritor en `vault_knowledge_save` y `vault_write`, `topic_warning` | COMPATIBLE_EVOLUTION | Nota escrita con `--topic` lo lleva; sin `--topic` la nota no cambia; tópico desconocido da aviso, no error |
| F2 | `vault_search --topic` y `vault_context_pack --topic`, con paridad MCP (`AP-48`) y `declared_returns` | COMPATIBLE_EVOLUTION | Solo devuelven notas del tópico; el backend MCP devuelve lo mismo |
| F3 | `99_Index/topic-index.md` derivado por `vault_tags` | COMPATIBLE_EVOLUTION | Una entrada por tópico con sus notas; se regenera, no se edita |
| F4 | Propuesta de `topic:` para notas existentes a partir de sus tags de la faceta | Propuesta en seco | `--dry-run` lista notas y tópico sugerido; no escribe sin orden |
| F5 | Catálogo: el efecto de `vault_knowledge_save` dice la carpeta real; RDD-24 y B14 cerradas | Documentación | `vault_doc_sync` y la puerta rápida en verde |

F0 se puede hacer ya con cualquier opción: es un fallo, no una decisión.

## Decisión

Pendiente del responsable (`AP-64`).
