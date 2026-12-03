# ADR-0007: bloque de identidad común a todo tipo (RDD-1 a RDD-4)

- **Estado:** aceptado (2026-12-02). Aprobado por el responsable con «procede con todo»; las respuestas de detalle las propuso el agente.
- **Fecha:** 2026-12-02
- **Decisión:** todo tipo de nota escribe `type`, `status`, `project`, `agent`, `createdAt`, `owner` y `origin`.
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

## Decisión (2026-12-02)

Se aplican **C** y **B**:

- **C (B2 cerrada):** AP-64 (`falta_de_responsable` en `vault/kernel/contenido.py`) acepta `owner` como alias de `responsable`. El valor `sin-asignar` cuenta como relleno, no como persona.
- **B, para los `*_save` que pasan por `escribir_nota_de_dominio`:** `completar_identidad` añade `owner` y `origin` cuando la tool no los da. Al re-guardar se conservan los valores que ya había en disco.

Respuestas a las tres preguntas:

1. **`owner` por defecto:** la clave `responsable` de `00_System/reglas.json` (`responsable_declarado()` en `scripts/vault_io.py`). Si el vault no la declara, se escribe el hueco `sin-asignar`, que la auditoría puede contar.
2. **Vocabulario de `origin`:** `session`, `ingest`, `onboard`, `migration` y `manual`. Un `*_save` escribe `session`.
3. **`reglas.json`:** lo edita solo el responsable ([ADR-0011](0011-reglas-json-es-del-responsable.md)).

## Resultado medido (`medir_brechas()`, 2026-12-02)

| Brecha | Antes | Después |
|---|---|---|
| B1 `owner` | 8 | 2 |
| B3 `origin` | 10 | 2 |
| B4 `project` | 2 | 2 |

`TECHO_DE_BRECHAS` en `tests/test_schema_por_tipo.py` baja en el mismo commit. Se regeneraron 16 golden masters de `tests/dorados/saves/`.

## Consecuencias

- Toda nota escrita por un `*_save` de dominio, `vault_write` (ADR y Session), `vault_ingest` y `vault_onboard` lleva `owner` y `origin`; B1 = B3 = 0.
- Un `owner: sin-asignar` es un hueco visible, no una persona: AP-64 lo trata como relleno y la auditoría puede contarlo.
- Re-guardar una nota conserva `owner` y `origin` de disco; si nada más cambia, el `*_save` devuelve `unchanged`.
- B4 (`project` en ADR y Session) sigue abierta hasta la decisión D8.
- Sección añadida el 2026-12-02 para cumplir AP-07; resume lo ya decidido arriba y no cambia la decisión.

## Fuera de esta pasada

- **ADR y Session (los 2 que quedan en B1, B3 y B4):** los escribe `vault_write`, el escritor general de todas las secciones. Además, un `owner` por defecto en un ADR contaría como responsable por el alias de AP-64, y un agente podría cerrar un ADR sin persona. Se tratará en su propio cambio, con el carril `merge`.
- **B9:** es un cambio de norma del manifiesto y necesita aprobación propia.
- **B11:** queda fuera de este ADR.

## Adenda (2026-12-02): ADR y Session

Propuesto por el agente, dentro de la aprobación «procede con todo» del responsable (CARLOS IVAN CM, 2026-12-02).

- `vault_write` completa `origin` y `owner` **solo** para notas de `03_Decisions` y `04_Sessions`, y solo si ni `--meta` ni la nota previa los traen. Al reescribir, el merge de campos propios (CRUD-2) los conserva.
- `origin` por defecto es `session`. `--meta` puede fijar otro valor del vocabulario.
- El `owner` de un ADR nace `sin-asignar`. Ese valor es relleno para AP-64: el ADR sigue necesitando una persona en `responsable` o en `owner` para cerrarse. Así se evita el riesgo descrito arriba.
- El `owner` de una Session es `owner_por_defecto()`, igual que en los `*_save`. Esto cubre también las Session que escribe `vault_ronda --cerrar`.

| Brecha | Antes | Después |
|---|---|---|
| B1 `owner` | 2 | 0 |
| B3 `origin` | 2 | 0 |

B4 (`project` en ADR y Session) sigue abierta: decidir de dónde sale `project` es la decisión D8 del responsable. `TECHO_DE_BRECHAS` vive ahora en `vault/kernel/registry.py`.

## Adenda 2 (2026-12-02): `project` en ADR y Session (D8)

Decisión del responsable (CARLOS IVAN CM, 2026-12-02): «derivar o explícito».

- `vault_write --project <slug>` fija `project` en notas de `03_Decisions` y `04_Sessions`. El valor se valida contra el registro (`proyecto_registrado`, AP-63), igual que en los `*_save`. En otra carpeta, `--project` es `INVALID_INPUT`.
- Sin `--project` ni `project` en `--meta` o en la nota previa, `vault_write` lo deriva **solo** si el vault registra un único proyecto y sin ambigüedades (`vault.kernel.proyectos.proyecto_unico`).
- Con cero proyectos o con dos o más, no se escribe el campo. Un hueco es mejor que una atribución inventada.

| Brecha | Antes | Después |
|---|---|---|
| B4 `project` | 2 | 0 |

`escribe` de ADR y Session incluye `project` medido en un vault con un único proyecto registrado (`tests/test_schema_por_tipo.py`). Ese mismo test cubre el caso explícito, el nombre no registrado, la carpeta ajena y el vault con dos proyectos.
