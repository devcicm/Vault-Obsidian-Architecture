# ADR-0010: subtipo común, hooks, RACI y excepción declarada (RDD-12, RDD-15)

- **Estado:** aceptado en parte (2026-12-02): B8, B10 y la mitad de B13. B12 queda fuera. Aprobado por el responsable con «procede con todo»; las respuestas de detalle las propuso el agente.
- **Fecha:** 2026-12-02
- **Decisión:** cuatro cambios independientes; ver «Decisión» al final.
- **Alcance:** RDD-12 y RDD-15 del [RDD](../RDD.md); brechas B8, B10, B12 y B13 del [glosario](../GLOSARIO.md).
- **Responsable:** CARLOS IVAN CM, mantenedor del estándar (`AP-64`).
- **Origen:** revisión del RDD del 2026-12-02.

## Contexto

La revisión del RDD del 2026-12-02 dejó cuatro brechas del glosario sin escritor ni lector: B8 (subtipo), B10 (hooks), B12 (RACI) y B13 (excepción declarada en una nota). Cada una se observa y se propone por separado en las secciones siguientes.

## B8 — subtipo común

- **Observado:** cinco campos de subtipo con nombres distintos: `ncr_type`, `risk_type`, `slo_type`, `test_type` y `req_type` (`medir_brechas()["B8"] == 5`).
- **Propuesta (descartada):** los escritores emiten además `subtype`; los `*_type` se leen como alias y se anotan `superseded_by: subtype`. Mismo patrón y misma ventana que ADR-0008.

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

## Decisión (2026-12-02)

### B8: un catálogo, no un campo nuevo

Al comprobar la premisa, como en ADR-0008, los cinco vocabularios no se solapan: `major` es una severidad de NCR, `latency` un tipo de SLO, `functional` un tipo de requisito. Un `subtype` común repetiría el mismo valor en dos campos sin unificar nada, y abriría la puerta a que diverjan. Lo común es la pregunta «¿cuál es el subtipo de esta nota?».

- `CAMPO_DE_SUBTIPO` en `vault/kernel/registry.py` declara qué campo es el subtipo de cada tipo; `subtipo_de(fm)` responde la pregunta.
- B8 se redefine: cuenta los `*_type` escritos que no están en el catálogo. Pasa de 5 a 0.
- No se anota `superseded_by` en ningún campo: ninguno se sustituye.

### B10: registro de puntos de gancho

`vault/kernel/ganchos.py` declara los tres puntos, el fichero y la función donde actúan, y sus guards:

| Punto | Dónde | Guards |
|---|---|---|
| pre-escritura | `scripts/vault_io.py` · `atomic_write_text` | 8 (inmutabilidad, ADR cerrado, secretos, anti-poison, raíz, traversal, nombre reservado, frontmatter) |
| pre-borrado | `scripts/vault_delete.py` · `vault_delete` | `motivo_proteccion_nota` |
| pre-commit | `.githooks/pre-commit` | `vault_fix_all` |

`tests/test_adr0010_subtipo_ganchos_excepciones.py` lee el código con `ast` y falla si un guard declarado deja de llamarse en su punto. B10 queda cerrada por registro; su razón en `BRECHAS_SIN_MEDIDA` lo dice.

### B12: fuera

Se acepta la propuesta: con un solo mantenedor no se modela RACI.

### B13: la nota declara, la auditoría aún no descuenta

- `vault/kernel/normativa/excepciones.py` es el único lector del campo opcional `exceptions:`, una lista de `{norma, motivo, owner}`. `owner` tiene que ser una persona: `sin-asignar` y los nombres de agente no valen.
- `vault_validate` avisa, sin invalidar, si el campo está mal escrito.
- **Pendiente:** que `vault_audit` y `vault_norms_scan` descuenten la norma exenta. Cambia la puntuación de salud de vaults reales y entra por el carril `merge`, en su propio cambio. Hasta entonces B13 sigue sin medida y su razón lo dice.

## Resultado medido (`medir_brechas()`, 2026-12-02)

| Brecha | Antes | Después |
|---|---|---|
| B8 subtipo | 5 | 0 |
| B10 hooks | sin medida | cerrada por registro |
| B13 excepción | sin medida | lector y aviso; exención pendiente |

## Consecuencias

- B8 se mide contra el catálogo `CAMPO_DE_SUBTIPO`; un `*_type` nuevo sin entrada en el catálogo vuelve a contar.
- B10 queda fijada por test: quitar la llamada a un guard declarado rompe `test_adr0010_subtipo_ganchos_excepciones.py`.
- B12 no se modela hasta que haya un segundo responsable.
- B13: una nota puede declarar `exceptions:` y el aviso de `vault_validate` la revisa; el descuento en la salud se documenta en la adenda.
- Sección añadida el 2026-12-02 para cumplir AP-07; no cambia la decisión.

## Adenda (2026-12-02): `vault_audit` descuenta la exención

- `vault_audit` lee `exceptions:` con `excepciones_declaradas` solo en las notas que ya tienen un hallazgo y descuenta de la salud las normas por nota AP-16, AP-26, AP-27, AP-29 y AP-30. Lo descontado no desaparece: sale en `issues.exempted` con su norma, motivo y owner.
- Una entrada mal escrita (sin motivo, con `owner: sin-asignar` o un nombre de agente) no exime.
- Sigue pendiente `vault_norms_scan`, y las normas que no son por nota (huérfanas, enlaces rotos) no admiten exención todavía.
- Errata: el gate `excepcion_declarada` y su `excepcion-declarada-baseline.json` son de AP-61 (bloques `except` de Python), no del campo `exceptions:`.
- Lo propuso el agente bajo la aprobación «procede con todo» (2026-12-02).

## Adenda 2 (2026-12-02): `vault_norms_scan` respeta la exención

- `vault_norms_scan` lee `exceptions:` con el mismo lector del kernel y saca de `applicable_norms` las normas declaradas; las publica en `exempted` con su motivo y owner (FLAG-007).
- AP-14 (enlace roto) no se exime: es un defecto del grafo, no de la nota (`NORMAS_SIN_EXENCION`). Las huérfanas tampoco, porque el escaneo por nota no las mide.
- Lo fija `tests/test_adr0010_subtipo_ganchos_excepciones.py::test_vault_norms_scan_saca_la_norma_exenta_y_la_publica`.
