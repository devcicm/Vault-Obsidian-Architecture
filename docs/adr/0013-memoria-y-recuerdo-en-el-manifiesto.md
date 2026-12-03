# ADR-0013: definir «recuerdo» y «memoria = Σ recuerdos» en el manifiesto (B9)

- **Estado:** aceptado (2026-12-02, CARLOS IVAN CM). Propuesto el mismo día; el responsable eligió A.
- **Fecha:** 2026-12-02
- **Decisión:** A (la subsección «Memoria y recuerdo» entra en el manifiesto).
- **Pregunta:** si el manifiesto incorpora la unidad «recuerdo» y la relación memoria = Σ recuerdos como texto normativo.
- **Alcance:** `vault-obsidian-architecture.md` §«Qué es este estándar»; vocabulario del `docs/GLOSARIO.md` §1.
- **Responsable:** CARLOS IVAN CM, mantenedor del estándar (`AP-64`). El borrador lo redactó el agente (decisión D1 del [plan de cierre](../PLAN-DE-CIERRE.md)).
- **Origen:** brecha B9 del glosario.

## Contexto (Observado, 2026-12-02)

- El manifiesto se presenta como «memoria documental persistente» (título y párrafo de apertura), pero no define la unidad de esa memoria.
- El glosario sí lo hace: **Recuerdo** = una nota con frontmatter escrita por el write path único; **Memoria** = la suma de los recuerdos, consultable en conjunto. Esa definición no es norma: vive en un documento de lectura.
- `registry.BRECHAS_SIN_MEDIDA["B9"]` la declara «vocabulario del manifiesto, no un campo»: no hay contador que la cierre; se cierra con texto.

## Opciones

- **A. Añadir una subsección «Memoria y recuerdo» al manifiesto** con el borrador de abajo. El glosario pasa a citarla en vez de definirla.
- **B. Dejar la definición solo en el glosario.** B9 queda abierta: el estándar que promete memoria no dice de qué está hecha.
- **C. Renombrar «nota» a «recuerdo» en todo el manifiesto.** Rompe el vocabulario de Obsidian que los usuarios ya conocen y toca cientos de líneas; no lo pide ningún requisito.

## Propuesta (Propuesta)

**A**, sin derogar nada: el texto actual se conserva y la subsección se añade debajo.

Borrador para el manifiesto, tras el párrafo «Qué es este estándar»:

> ### Memoria y recuerdo
>
> Un **recuerdo** es la unidad de memoria del estándar: una nota Markdown con frontmatter YAML que declara al menos `type`, `status`, `project`, `agent`, `owner`, `origin` y `createdAt` (ADR-0007), escrita por el write path único (`vault_write` / `vault_append` y los `*_save`).
>
> La **memoria** de un agente es la suma de los recuerdos de su vault, más el grafo de enlaces entre ellos y los índices derivados que los hacen consultables (`vault_search`, `vault_context_pack`). Los índices se reconstruyen; los recuerdos no.
>
> «Nota» y «recuerdo» designan el mismo fichero: «nota» es su forma en disco, «recuerdo» su papel en la memoria.

`superseded_by` donde aplica: la fila **Memoria/Recuerdo** del glosario §1 deja de ser la definición y pasa a citar esta sección (`superseded_by: manifiesto §Memoria y recuerdo`). Ningún texto del manifiesto se sustituye.

## Consecuencias

- B9 pasa a «cerrada por texto» en `BRECHAS_SIN_MEDIDA`, con este ADR como motivo; sigue sin contador porque no es un campo.
- Si se acepta, el cambio del manifiesto lleva su propio commit y sube la versión del manifiesto.
- Si se rechaza (B), este ADR queda `rejected` y B9 abierta con ese motivo.

## Decisión (Decisión, 2026-12-02)

El responsable aceptó la opción **A** («procede con las recomendaciones y aplica aceptación»). La subsección está en el manifiesto, bajo «Qué es este estándar», sin sustituir texto. Las filas **Memoria** y **Recuerdo** del glosario §1 llevan `superseded_by: manifiesto §Memoria y recuerdo`. B9 pasa a «cerrada por texto» en `BRECHAS_SIN_MEDIDA`.

Versión: v41.27 aún no está publicada (sin tag); la subsección viaja con ella y no se abre versión nueva. El changelog no se toca: sus entradas van atadas al hash que fija `vault_changelog_check --fijar-hash` al cerrar la versión.
