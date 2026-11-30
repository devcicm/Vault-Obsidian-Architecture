# ADR-0003: un campo no pasado conserva su valor al re-guardar una nota de dominio

- **Estado:** aceptado
- **Fecha:** 2026-11-29
- **Decisión:** al re-guardar una nota de dominio, un argumento no pasado (`None`) conserva el valor que la nota previa tenía; un argumento pasado vacío (`""`, `[]`) lo borra.
- **Alcance:** los `*_save` con estado de dominio (`vault_incident_save`, `vault_ncr_save`, `vault_bug_save`, `vault_risk_save`, `vault_release_save`, `vault_privacy_save`). Los demás `*_save` adoptan la regla cuando se migran; mientras no lo hagan, su contrato es el anterior y no cambia en silencio.
- **Responsable:** CARLOS IVAN CM, mantenedor del estándar (`AP-64`). Para cambiar esta decisión hace falta su aprobación explícita y un ADR nuevo que la sustituya.
- **Origen:** `docs/AUDITORIA-DE-GOBIERNO.md`, hallazgos G-02 y G-03 (segunda mitad), plan PR-G2.

## Contexto

La auditoría de gobierno midió dos fallos en los `*_save` que llevan un estado de dominio:

1. **G-02.** Solo se validaba el vocabulario, no el salto. Por ejemplo, se aceptaba `vault_incident_save --status closed` seguido de `--status detected`. `DOMAIN_STATUS_VOCABS` declaraba los valores, pero ninguna tabla declaraba las transiciones y nadie las juzgaba (`AP-41`).
2. **G-03.** Cada llamada reescribía la nota entera con lo que recibía. Re-guardar para cambiar solo el estado dejaba en blanco el impacto, la causa raíz, el plan de acción o las casillas que una persona ya había marcado. PR-G1 hizo que lo tapado quedara versionado en `.history/`, pero la nota viva seguía perdiendo datos.

Para juzgar una transición hay que leer la nota previa. Una vez leída, la herramienta ya sabe qué valía cada campo, así que la pregunta de G-03 se responde con la misma lectura.

## Opciones evaluadas

### A. Reescritura total (lo que había)

Cada llamada es la nota completa. Es simple, pero obliga al agente a reenviar todos los campos para cambiar uno, y olvidar uno es perder datos. Además, cambiar el estado sin repetir el resto deja de ser seguro.

### B. Conservar el valor previo; vacío explícito borra

`None` significa «esta llamada no dice nada de este campo» y se conserva lo que la nota sabía. `""` o `[]` significa «este campo queda vacío» y se borra. La CLI distingue ambos casos porque sus defaults pasan a `None`.

### C. Fusión campo a campo con marcas de borrado

La herramienta mezcla listas y textos con la versión previa y usa un centinela para borrar. Es más expresiva, pero inventa una sintaxis que ningún agente conoce y vuelve ambiguas las listas (¿añadir o sustituir?).

## Decisión

Se adopta la **opción B**:

1. Un argumento no pasado conserva el valor previo, sea un escalar del frontmatter, una fila de la tabla de datos o una sección `## …`. Un argumento pasado lo sustituye, también cuando viene vacío.
2. Las secciones que ninguna llamada escribe se conservan siempre, porque las escribe o marca una persona: lecciones aprendidas, verificación de eficacia, checklists, plan de acción y medidas de seguridad.
3. Sin `--status`, la nota conserva su estado previo y no cae al default de la herramienta.
4. El salto de estado se juzga contra `DOMAIN_STATUS_TRANSITIONS` (`vault/kernel/normativa/norms_catalog.py`). Un salto ilegal se rechaza con `illegal_status_transition` (`AP-41`) y la nota no se escribe. Reabrir lo cerrado (`DOMAIN_STATUS_REOPENINGS`) es legal solo con `--reopen_reason`, que queda en el frontmatter.
5. Si la nota tiene sección `## Historial`, se conserva y gana una fila por cada cambio de estado (`previo → nuevo (motivo)`).
6. El envelope devuelve `previous_status` para que el llamador vea de qué estado venía la nota.
7. La identidad de la nota no cambia. Las notas con fecha en el nombre (incidente por día, NCR por mes) reutilizan la nota previa del mismo proyecto y título cuando hay una sola candidata, para que re-guardar al día siguiente no cree un duplicado.

La lectura de la nota previa vive en `vault/autoria/nota_de_dominio.py` (`NotaPrevia`, `leer_previa`, `conservar_secciones`). El juicio de transición vive en `vault/kernel/normativa/transiciones_dominio.py` (`rechazo_de_transicion`).

## Consecuencias

- **Positivas:**
  - Cambiar el estado es una llamada de tres argumentos que no borra nada.
  - Las transiciones declaradas por fin se recorren.
  - Lo que una persona marcó en la nota sobrevive a la herramienta.
- **Negativas:**
  - Borrar un campo exige pasarlo vacío a propósito.
  - Un agente que confiaba en que omitir un campo lo limpiaba ve ahora el valor previo.
- **Mitigación:**
  - La ayuda de cada argumento dice «sin pasar conserva el previo».
  - `tests/test_transiciones_de_dominio.py` mide los contratos por la herramienta: salto ilegal sin escritura, estado conservado, reapertura con motivo, campo conservado y vacío que borra.
