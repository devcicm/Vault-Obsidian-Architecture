# ADR-0014: custodia y confidencialidad del recuerdo (B11)

- **Estado:** aceptado (2026-12-02, CARLOS IVAN CM). Propuesto el mismo día; el responsable eligió A + C.
- **Fecha:** 2026-12-02
- **Decisión:** A + C.
- **Pregunta:** si `cia_sensitivity` basta como campo de confidencialidad y cómo se declara la custodia.
- **Alcance:** `SCHEMA_POR_TIPO` (`vault/kernel/registry.py`), `vault/kernel/safety.py`, filtros de lectura (`vault_context_pack --max-sensitivity`, perfiles MCP).
- **Responsable:** CARLOS IVAN CM, mantenedor del estándar (`AP-64`). Las opciones las redactó el agente (decisión D2 del [plan de cierre](../PLAN-DE-CIERRE.md)).
- **Origen:** brecha B11 del glosario.

## Contexto (Observado, 2026-12-02)

- **Confidencialidad.** Todos los tipos de `SCHEMA_POR_TIPO` escriben `cia_sensitivity`, con vocabulario cerrado `public` < `internal` < `restricted` (`safety.cia_valores`). Una nota sin el campo se lee como `internal`. Ya lo aplican `vault_context_pack --max-sensitivity` (PAT-7) y el perfil MCP `lector`, que lee hasta `internal`.
- **Custodia.** No existe en el recuerdo. Solo aparece como una de las cinco naturalezas del meta-toolkit (`docs/GOBIERNO.md`). Quién responde de un recuerdo lo dice `owner` (ADR-0007, RDD-2), que es dueño, no custodio.
- `registry.BRECHAS_SIN_MEDIDA["B11"]`: «no hay campo de confidencialidad ni de custodia que contar».

## Opciones

- **A. `cia_sensitivity` es la confidencialidad y `owner` es el custodio.** Sin campo nuevo: B11 se cierra por lectura, como B2 (ADR-0007). El glosario lo dice y `BRECHAS_SIN_MEDIDA` cambia su motivo.
- **B. Campo nuevo `custodian`**, distinto de `owner`, para vaults donde quien decide el contenido no es quien guarda el soporte. Exige escritor en todos los tipos (B7) y un contador nuevo.
- **C. Custodia por vault, no por recuerdo**, con la clave `custodio` en `00_System/reglas.json`. La escribe el responsable (ADR-0011); el toolkit solo la lee y la informa en `vault_preferences`.

## Propuesta (Propuesta)

**A + C.** La confidencialidad ya tiene campo, vocabulario y dos lectores que la aplican: un segundo campo duplicaría la regla (AP-57). La custodia de un recuerdo individual no la pide ningún requisito del RDD; la del vault sí tiene sentido operativo (quién hace el backup y responde del soporte) y encaja en `reglas.json`, que ya es del responsable.

## Consecuencias

- B11 pasa a «cerrada por lectura» en `BRECHAS_SIN_MEDIDA`, con este ADR como motivo.
- Con C, `reglas.json` gana la clave opcional `custodio`, documentada en `docs/ARQUITECTURA.md` y leída por `vault_io.py`; sin escritor (ADR-0011).
- Si se elige B, el ADR se supersede por uno que declare el escritor y el contador; nada de lo anterior se borra.

## Decisión (Decisión, 2026-12-02)

El responsable aceptó **A + C**. Hecho:

- `cia_sensitivity` es el campo de confidencialidad y `owner` el custodio del recuerdo; sin campo nuevo.
- `reglas.json` admite la clave opcional de texto `custodio` (`vault_io.CLAVES_TEXTO_REGLAS`). La lee `vault_io.custodio_declarado()` y la publica el adaptador de `vault_preferences --adapters` cuando está declarada. No tiene escritor (ADR-0011).
- `docs/ARQUITECTURA.md` la documenta (derivado de `scripts/vault_arch.py`).
- B11 pasa a «cerrada por lectura» en `BRECHAS_SIN_MEDIDA`.
