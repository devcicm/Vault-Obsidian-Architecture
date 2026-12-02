# ADR-0007: bloque de identidad común a todo tipo (RDD-1 a RDD-4)

- **Estado:** propuesto (2026-12-02). No se escribe código hasta que el responsable lo apruebe.
- **Fecha:** 2026-12-02
- **Decisión propuesta:** todo tipo de nota escribe `type`, `status`, `project`, `agent`, `createdAt`, `owner` y `origin`.
- **Alcance:** bloque 7.1 del [RDD](../RDD.md) y brechas B1, B2, B3, B4, B9 y B11 del [glosario](../GLOSARIO.md).
- **Responsable:** CARLOS IVAN CM, mantenedor del estándar (`AP-64`).
- **Origen:** revisión del RDD del 2026-12-02.

## Contexto (Observado, `medir_brechas()` del 2026-12-02)

- **B1:** 8 de 10 tipos no escriben `owner`. Solo NCR y Risk lo hacen.
- **B2:** el ADR nombra a su dueño `Responsable:` en el cuerpo; NCR y Risk usan `owner` en el frontmatter.
- **B3:** ningún tipo escribe `origin`.
- **B4:** ADR y Session no escriben `project`.
- **B9:** el manifiesto no define «recuerdo» ni «memoria = suma de recuerdos vigentes».
- **B11:** la confidencialidad depende solo de `cia_sensitivity`; no hay campo de custodia.

## Opciones

- **A. Campos obligatorios ya:** todo escritor exige `owner` y `origin`. Rompe a los consumidores que hoy llaman a los `*_save` sin esos datos.
- **B. Campos con valor por defecto declarado:** `owner` toma el dueño del vault y `origin` toma el modo de escritura (`session`, `ingest:<url>`, `onboard`, `manual`). Un valor por defecto se marca como tal.
- **C. Solo lectura de alias:** AP-64 acepta `owner` y `Responsable:` sin tocar los escritores.

## Propuesta

Primero **C**, que no tiene riesgo y cierra B2. Después **B** tipo por tipo, con un test por escritor. B9 se cierra con una definición en el manifiesto; es un cambio de norma y necesita su propia aprobación. B11 queda fuera de este ADR.

## Lo que el responsable debe decidir

1. Si `owner` por defecto es el dueño del vault o queda vacío y se reporta.
2. El vocabulario cerrado de `origin`.
3. Quién edita `00_System/reglas.json`, que es donde viviría el dueño del vault.
