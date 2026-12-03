<!-- propiedad: CARLOS IVAN CM · revisión: manual -->
# ADR-0016: veredicto medido y test de cierre por proceso con etapas (RDD-20)

- **Estado:** aceptado (2026-12-03), opción B.
- **Fecha:** 2026-12-02
- **Pregunta:** si el veredicto de cada proceso con etapas (completo, parcial, incompleto, corto, roto) debe salir de una medida ejecutable con test de cierre, en vez de una revisión manual fechada.
- **Alcance:** [INVENTARIO-DE-PROCESOS.md](../INVENTARIO-DE-PROCESOS.md) (18 procesos, `P-01..P-18`), skills que ordenan etapas, puertas de `vault_gate`.
- **Responsable:** CARLOS IVAN CM, mantenedor del estándar (`AP-64`). Las opciones las redactó el agente (paso P9 del [plan de cierre](../PLAN-DE-CIERRE.md)).
- **Origen:** requisito propuesto RDD-20 del [RDD §12](../RDD.md).

## Contexto (Observado, 2026-12-02)

- El inventario de procesos es **manual**, medido el 2026-11-29 leyendo el código de cada etapa: 16 completos, 2 parciales, 0 incompletos, 0 cortos y 0 rotos sobre 18.
- Ninguna puerta recalcula esos veredictos. Si una etapa deja de estar cableada, el inventario sigue diciendo «completo» hasta la siguiente revisión a mano.
- Sí hay tests por proceso para varios de ellos (por ejemplo, `tests/test_flujo_recuperaciones.py` y `tests/test_flujo_supersede.py`), pero nada los une al veredicto.

## Opciones

- **A. Registro declarativo de procesos** (`PROCESOS` en el kernel): por proceso, sus etapas, la función que ejecuta cada una y el test de cierre. Una puerta comprueba que cada etapa existe y que su test existe y nombra el proceso. El inventario pasa a derivado.
- **B. Solo test de cierre por proceso**: cada `P-NN` tiene un test de punta a punta que lo nombra; el inventario sigue siendo manual, pero una puerta exige que cada fila tenga su test.
- **C. Mantener el inventario manual** con revisión fechada y cerrar RDD-20 por alcance.

## Propuesta (Propuesta)

**B** como primer paso: es la que mide sin cambiar la forma del inventario. **A** queda como evolución si el número de procesos crece.

## Consecuencias

- Con B, un proceso sin test de cierre rompe la puerta; un veredicto sigue pudiendo envejecer, pero su test no.
- Con A, el inventario deja de editarse a mano (regla de derivados: solo `vault_fix_all`).
- Con C, RDD-20 se cierra sin medida y el riesgo de veredictos viejos queda declarado.

## Decisión

**B**, decidida por el responsable el 2026-12-03 («Procede con todos los puntos mencionados y aplica sus parches», sobre la propuesta B de este ADR).

- Cada módulo de tests que cierra un proceso lo declara con `PROCESOS = ("P-NN",)`. Los 18 procesos del inventario tienen el suyo.
- `tests/test_cierre_por_proceso.py` es la medida: falla si una fila `P-NN` del inventario no tiene módulo que la declare (con al menos un test), o si un módulo declara un proceso que el inventario no tiene.
- El inventario sigue siendo manual. Un veredicto puede envejecer, pero un proceso ya no puede quedarse sin test de cierre. **A** queda como evolución si el número de procesos crece.
