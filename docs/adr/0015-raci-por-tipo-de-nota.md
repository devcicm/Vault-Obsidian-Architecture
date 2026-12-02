# ADR-0015: roles RACI por tipo de nota (B12)

- **Estado:** aceptado (2026-12-02, CARLOS IVAN CM). Propuesto el mismo día; el responsable eligió A.
- **Fecha:** 2026-12-02
- **Decisión:** A.
- **Pregunta:** si el estándar declara quién hace, aprueba, es consultado e informado por cada tipo de nota, y dónde.
- **Alcance:** `SCHEMA_POR_TIPO` (`vault/kernel/registry.py`), AP-64, perfiles MCP (`lector` < `ejecutor` < `operador`).
- **Responsable:** CARLOS IVAN CM, mantenedor del estándar (`AP-64`). Las opciones las redactó el agente (decisión D3 del [plan de cierre](../PLAN-DE-CIERRE.md)).
- **Origen:** brecha B12 del glosario (ADR-0010 la dejó fuera).

## Contexto (Observado, 2026-12-02)

- Hoy hay dos roles por recuerdo: `agent`, quien lo escribe (**R**), y `owner`, el humano que responde (**A**, ADR-0007). AP-64 exige que una decisión tenga responsable distinto del agente.
- Los perfiles MCP limitan lo que cada agente puede hacer, pero son roles de transporte, no de contenido.
- «Consultado» e «informado» no existen: 0 usos en el repo (glosario §5). Tampoco hay modelo de consenso entre varios agentes.

## Opciones

- **A. Tabla declarativa `RACI_POR_TIPO` en el registro**, junto a `SCHEMA_POR_TIPO`: por tipo, qué campo hace de R y de A, y qué perfiles son C e I. Solo se lee (auditoría y `vault_context_pack`); no añade campos a las notas.
- **B. Campos `consulted:` e `informed:` en el frontmatter** de cada nota. Exige escritor en todos los tipos (B7) y una regla que los valide.
- **C. No modelar RACI.** Declarar que el estándar solo distingue R (`agent`) y A (`owner`), y cerrar B12 por alcance.

## Propuesta (Propuesta)

**A**, empezando por los tipos donde ya hay aprobación: ADR (R = `agent`; A = `owner`, distinto del agente por AP-64), Session (R = `agent`; A = `owner`) y Requirement (A = `owner`; C = quien firme `validates`). El resto hereda R/A y deja C/I vacíos, declarados y no omitidos. El consenso multi-agente queda fuera: no hay escenario en el RDD que lo pida.

## Consecuencias

- B12 pasa de `None` a contador: tipos sin entrada en `RACI_POR_TIPO`, con techo que solo encoge (RDD-18).
- Las filas **Consenso** y **RACI** del glosario §5 dejan de ser «—» y apuntan a la tabla.
- Si se elige C, B12 se cierra por alcance con este ADR como motivo; si se elige B, se supersede por un ADR que declare escritor y regla.

## Decisión (Decisión, 2026-12-02)

El responsable aceptó la opción **A**. Hecho:

- `RACI_POR_TIPO` en `vault/kernel/registry.py`, con fila para los diez tipos de `SCHEMA_POR_TIPO`: R = `agent` y A = `owner` en todos; C = `relations:validates` en Requirement; el resto de C e I, vacíos y declarados.
- `raci_sin_declarar()` cuenta los tipos sin fila completa o cuyo R/A no escribe su escritor. B12 sale de `BRECHAS_SIN_MEDIDA`, entra en `TECHO_DE_BRECHAS` con techo 0 y en `vault_metricas` como `brecha_B12`.
- Lector hoy: `medir_brechas` y `vault_metricas`. Que la auditoría y `vault_context_pack` lean la tabla queda como trabajo futuro (Sin verificar que haga falta: ningún requisito lo pide todavía).
- El consenso multi-agente queda fuera de alcance.
