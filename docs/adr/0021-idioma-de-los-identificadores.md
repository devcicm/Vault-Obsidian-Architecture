<!-- propiedad: CARLOS IVAN CM · revisión: manual -->
# ADR-0021: Idioma de los identificadores (MP-12)

- **Estado:** aceptado (2026-12-03), opción B, por decisión del responsable.
- **Fecha:** 2026-12-03
- **Pregunta:** ¿en qué idioma se nombran funciones, clases, variables y claves nuevas del código del estándar?
- **Alcance:** identificadores de `vault/`, `scripts/`, `cli/`, `tests/` y `mcp/nodejs/`. No toca nombres de tools del catálogo, claves de envelopes ni campos de frontmatter, que son contrato público (línea roja 3 de la refactorización: solo cambian con compatibilidad).
- **Responsable:** CARLOS IVAN CM, mantenedor del estándar (`AP-64`). Las opciones las redactó el agente.
- **Origen:** hallazgo MP-12 de la auditoría del 2026-12 y decisión del responsable: «español para el dominio, el inglés heredado se respeta».

## Contexto (Observado, 2026-12-03)

- El dominio se nombra en español en casi todo el código nuevo: `vault/` tiene 1476 funciones cuya primera palabra no es un verbo inglés común, frente a 91 que sí lo es (`get_`, `read_`, `build_`…). En `scripts/` son 1947 frente a 290.
- El inglés aparece en tres sitios con motivo:
  - **Contrato público:** nombres de tools (`vault_write`, `vault_search`), claves de envelopes (`ok`, `reused_index_rows`, `bridge_logic_lines`), campos de frontmatter (`title`, `tags`, `created`). Los consumen agentes y MCP.
  - **Herencia:** módulos anteriores al cambio de idioma (`vault_lib.parse_frontmatter`, `get_vault_root`). Renombrarlos es mover sin ganar nada y rompe importaciones.
  - **Ecosistema:** nombres que imponen Python, pytest o Node (`main`, `setUp`, `test_*`, `__all__`).
- No hay regla escrita. Cada lote elige, y aparecen mezclas en un mismo nombre (`_fila_heredada` junto a `content_hash`).

## Opciones

- **A. Todo en inglés.** Renombrar el dominio. Coste muy alto, rompe importaciones y no cambia comportamiento: es otro barco.
- **B. Español para el dominio, inglés heredado respetado.** Los nombres nuevos del dominio van en español; lo heredado no se renombra por idioma; el contrato público mantiene su idioma (inglés) y lo nuevo que entra en él sigue la convención del contrato que amplía.
- **C. Sin regla.** Lo que hay hoy.

## Decisión (B)

1. **Identificador interno nuevo** (función, clase, variable, módulo de `vault/`): español, sin tildes ni `ñ` (`tamano`, `pequeno`), por portabilidad de rutas y de terminales.
2. **Contrato público** (tool, parámetro CLI/MCP, clave de envelope, campo de frontmatter, variable de entorno): sigue el idioma del contrato que amplía. Hoy, inglés en claves y parámetros, y `VAULT_<ESPAÑOL>` en variables de entorno (`VAULT_ESCALA_NOTAS`).
3. **Heredado:** no se renombra por idioma. Si un refactor lo toca por otro motivo, puede renombrar con alias de compatibilidad (deprecar antes que borrar).
4. **Ecosistema:** lo que impone la herramienta se deja como está.

## Consecuencias

- Un revisor puede rechazar un nombre interno nuevo en inglés citando este ADR; no puede pedir renombrar lo heredado.
- No se añade guard automático: distinguir dominio de herencia por AST da falsos positivos. Si la mezcla crece, se propone uno con baseline que solo encoge.
- No requiere cambios de código para entrar en vigor.
