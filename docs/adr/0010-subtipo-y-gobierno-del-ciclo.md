# ADR-0010: subtipo común, hooks, RACI y excepción declarada (RDD-12, RDD-15)

- **Estado:** propuesto (2026-12-02). No se escribe código hasta que el responsable lo apruebe.
- **Fecha:** 2026-12-02
- **Decisión propuesta:** cuatro cambios independientes que se aprueban por separado.
- **Alcance:** RDD-12 y RDD-15 del [RDD](../RDD.md); brechas B8, B10, B12 y B13 del [glosario](../GLOSARIO.md).
- **Responsable:** CARLOS IVAN CM, mantenedor del estándar (`AP-64`).
- **Origen:** revisión del RDD del 2026-12-02.

## B8 — subtipo común

- **Observado:** cinco campos de subtipo con nombres distintos: `ncr_type`, `risk_type`, `slo_type`, `test_type` y `req_type` (`medir_brechas()["B8"] == 5`).
- **Propuesta:** los escritores emiten además `subtype`; los `*_type` se leen como alias y se anotan `superseded_by: subtype`. Mismo patrón y misma ventana que ADR-0008.

## B10 — registro de hooks

- **Observado:** solo existe el hook Git `pre-commit` en `.githooks/`.
- **Propuesta:** un registro único con tres puntos (pre-escritura, pre-borrado y pre-commit) y el guard de cada uno. La pre-escritura ya existe en el write path; falta declararla.

## B12 — RACI

- **Observado:** 0 usos en el repo. Solo existe el par `agent` (hace) y `Responsable:` (aprueba).
- **Propuesta:** no modelarlo todavía. Con un solo mantenedor, un RACI completo es ceremonia. Se reabre si entra un segundo responsable.

## B13 — excepción declarada en una nota

- **Observado:** las exenciones viven en `scripts/excepcion-declarada-baseline.json`, que es del repo. Un vault no puede declarar en una nota que una regla no le aplica.
- **Propuesta:** un campo `exceptions:` con norma, motivo y dueño, que `vault_norms_scan` respete y publique. Reutiliza el formato de `00_System/extensiones/` (ADR-0005).

## Lo que el responsable debe decidir

Qué partes aprueba (B8, B10, B13) y si acepta dejar B12 fuera.
