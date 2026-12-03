<!-- propiedad: CARLOS IVAN CM · revisión: manual -->
# ADR-0017: `created` es alias de lectura de `createdAt` (RDD-1)

- **Estado:** aceptado (2026-12-03), opción B.
- **Fecha:** 2026-12-03
- **Pregunta:** RDD-1 pide que toda nota declare `created`, pero todos los escritores escriben `createdAt`. ¿Se renombra el campo, se migran las notas o se declara un alias?
- **Alcance:** `SCHEMA_POR_TIPO` y `ALIAS_DE_CAMPO` en `vault/kernel/registry.py`, y los lectores de la fecha de creación.
- **Responsable:** CARLOS IVAN CM, mantenedor del estándar (`AP-64`). Las opciones las redactó el agente.
- **Origen:** fila RDD-1 del [RDD §11](../RDD.md), parcial «por el nombre».

## Contexto (Observado, 2026-12-03)

- Los diez tipos de `SCHEMA_POR_TIPO` escriben `createdAt`. Ninguno escribe `created`.
- Ningún lector del repo lee `created` del frontmatter. Los lectores de la fecha usan `createdAt`, por ejemplo `vault/autoria/listar.py`.
- Las notas de vaults ajenos o escritas a mano pueden traer `created:`. `vault_sanacion` las conserva y no renombra campos.

## Opciones

- **A. Renombrar a `created` y migrar.** Hay que reescribir todas las notas de todos los vaults. Rompe dorados, índices y lectores. Es una migración, no un cierre.
- **B. Alias de lectura sin migración.** `createdAt` sigue siendo el nombre canónico que se escribe. `created` es su alias declarado, y los lectores lo aceptan cuando la nota no trae el canónico.
- **C. Corregir solo el RDD** para que diga `createdAt`, sin alias. Las notas ajenas con `created:` siguen sin leerse.

## Decisión

**B**, decidida por el responsable el 2026-12-03: «alias + ADR; no migración masiva». Lo dijo al aceptar el plan de pendientes con «Procede con todos los puntos mencionados y aplica sus parches».

- `ALIAS_DE_CAMPO = {"created": "createdAt"}` en el registro. `valor_de_campo(fm, "createdAt")` devuelve el canónico o, si falta, el alias.
- Los escritores no cambian: solo escriben `createdAt`.
- `vault_list` lee la fecha con `valor_de_campo`.
- `tests/test_schema_por_tipo.py::test_rdd1_created_es_alias_de_createdat_y_todo_tipo_lo_escribe` comprueba dos cosas: que todo tipo escribe `createdAt` y no `created`, y que una nota con solo `created:` se lista con su fecha.

## Consecuencias

- RDD-1 se cumple: la nota declara la fecha de creación con el nombre canónico, y el nombre del RDD queda como alias declarado, no como hueco.
- Ninguna nota se reescribe. No-derogación: el nombre `created` no desaparece del estándar, se resuelve.
- Un lector nuevo de la fecha debe usar `valor_de_campo`. Si lee `fm["createdAt"]` a secas, ignora las notas ajenas.
