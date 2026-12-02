# ADR-0008: un solo campo de estado (RDD-5)

- **Estado:** propuesto (2026-12-02). No se escribe código hasta que el responsable lo apruebe.
- **Fecha:** 2026-12-02
- **Decisión propuesta:** `status` es el único campo de estado. `pattern_state`, `runbook_state`, `incident_state`, `ncr_state` y `risk_state` se leen como alias y se anotan `superseded_by: status` en el esquema.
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
