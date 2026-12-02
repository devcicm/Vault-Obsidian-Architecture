# ADR-0008: un solo campo de estado (RDD-5)

- **Estado:** aceptado con la opción D (2026-12-02). Aprobado por el responsable con «procede con todo»; la opción D la propuso el agente tras comprobar la premisa.
- **Fecha:** 2026-12-02
- **Decisión propuesta originalmente (descartada):** `status` es el único campo de estado. `pattern_state`, `runbook_state`, `incident_state`, `ncr_state` y `risk_state` se leen como alias y se anotan `superseded_by: status` en el esquema.
- **Alcance:** bloque 7.2 del [RDD](../RDD.md) y brecha B6 del [glosario](../GLOSARIO.md).
- **Responsable:** CARLOS IVAN CM, mantenedor del estándar (`AP-64`).
- **Origen:** revisión del RDD del 2026-12-02.

## Contexto (Observado)

5 de 10 tipos escriben a la vez `status` y un `*_state` (`medir_brechas()["B6"] == 5`). Los dos pueden divergir y ninguna tool lo detecta.

## Opciones

- **A. Dejar los dos:** no rompe nada, pero la divergencia sigue sin vigilar.
- **B. Alias de lectura y escritura única:** los escritores dejan de emitir `*_state`; los lectores aceptan ambos durante una versión.
- **C. B más un guard:** `vault_validate` avisa si una nota trae los dos con valores distintos.

## Propuesta

**C.** Es `COMPATIBLE_EVOLUTION`: los consumidores que leen `*_state` siguen funcionando durante la ventana de alias. Necesita un vocabulario de `status` por tipo, que hoy no vive en un solo catálogo (RDD-11).

## Lo que el responsable debe decidir

1. La duración de la ventana de alias: una versión menor o una mayor.
2. Si el vocabulario de `status` por tipo vive en `vault/kernel/registry.py` o en un catálogo propio.

## Comprobación de la premisa (Observado, 2026-12-02)

La premisa «dos campos para lo mismo» es falsa. `vault/kernel/normativa/norms_catalog.py` ya declara en `DOMAIN_STATUS_VOCABS` que son **dos ejes**:

- `status` es el ciclo de vida canónico de la nota.
- `*_state` guarda el vocabulario completo del dominio.

La traducción pierde información: `detected`, `investigating`, `identified` y `mitigating` son todos `in-progress`. Borrar `*_state` (opciones B y C) borraría ese dato.

Lo que sí faltaba es la vigilancia: nada comprobaba que los dos ejes dijeran lo mismo.

## Decisión

**D. Dos ejes declarados más un guard de coherencia.**

- **Juez:** `incoherencias_de_estado(fm)` en `vault/kernel/normativa/transiciones_dominio.py`. Usa la misma tabla `DOMAIN_STATUS_VOCABS`, sin copiarla.
- **Aviso:** `vault_validate` pone la clave `warnings` cuando `status` no es el que exige el valor de dominio. Es un aviso, no un rechazo, y la clave solo aparece si hay algo que decir.
- **B6 redefinida:** ahora cuenta los `*_state` que se escriben sin eje declarado en `DOMAIN_STATUS_VOCABS`. Ya no cuenta todo `*_state`. Medida: 5 → 0.
- **Tests:** `tests/test_estado_dos_ejes.py` cubre el juez, el aviso, la tabla completa y los golden masters de los `*_save`.

Las dos preguntas del responsable ya no aplican: no hay ventana de alias, y el vocabulario vive en `DOMAIN_STATUS_VOCABS`, que ya era su único dueño.

## Consecuencias

- Una tool nueva con `*_state` declara su eje en `DOMAIN_STATUS_VOCABS` o sube B6, y el techo de `tests/test_schema_por_tipo.py` la para.
- El glosario cambia la definición de B6. Lección de método: comprobar la premisa antes de corregir.
