# Plan de cierre de pendientes del RDD y los ADR

<!-- propiedad: CARLOS IVAN CM · revisión: manual · revisado: 2026-12-02 -->

> **Estado:** propuesto por el agente el 2026-12-02. Es un plan y no una decisión.
> Los pasos marcados «decide el responsable» no se ejecutan sin su orden.
> Para el contexto, ver el [RDD](RDD.md) §11. El vocabulario está en el [Glosario](GLOSARIO.md).
>
> **Método:** se comprobó la premisa de cada pendiente en el código antes de proponer
> una solución. Cada fila dice qué se observó (Observado) y qué se propone (Propuesta).

## 1. Premisa refutada

**Observado:** `scripts/vault_ronda.py` guarda `opened_at` al abrir la ronda.
`cerrar()` conoce la hora de cierre (`_ahora()`) y escribe la nota Session a
través de `vault_write`. Por eso `duration` **sí tiene fuente**: es la hora de
cierre menos `opened_at`. La afirmación «`duration` sigue `sin_fuente`», que
aparece en el ADR-0006, el RDD §11 (RDD-13) y el Glosario, es falsa.

**Propuesta:** cerrar este pendiente con P3. Las tres fuentes se corrigen en
el mismo commit, con un addendum al ADR-0006 (no-derogación: no se reescribe
el texto original).

## 2. Pendientes, solución y cierre

Carriles:
- **dev:** tests acotados y puerta rápida.
- **merge:** cambia golden masters o caracterizaciones, o pide la suite entera. Lo lanza el responsable.

| # | Pendiente | Observado | Solución (Propuesta) | Ficheros | Test de cierre | Carril | Depende de |
|---|---|---|---|---|---|---|---|
| P1 | RDD-1/2: ADR y Session sin `owner`, `origin` ni `project` (B1, B3, B4 = 2) | `generate_frontmatter` (`vault_write.py:655`) es el único autor del frontmatter y no llama a `completar_identidad` | `vault_write` completa el bloque de identidad. Valores de `origin`: `manual` por defecto y `session` cuando llama `vault_ronda`. En un ADR, `owner` vale `sin-asignar` salvo `--owner` explícito; nunca toma el `responsable` de `reglas.json`, porque eso esquivaría AP-64 | `scripts/vault_write.py`, `scripts/vault_ronda.py` | B1 = B3 = B4 = 0 en `TECHO_DE_BRECHAS`; test de que un ADR nace con `owner: sin-asignar` | **merge** (cambian las caracterizaciones de `vault_write`) | — |
| P2 | RDD-8: ningún escritor emite `relations:` (B5 = 10) | `vault_test_save` ya recibe `--related_requirement REQ-NNN` (línea 268). Los requisitos viven en `req-NNN-slug.md` | `vault_test_save` traduce `REQ-NNN` al nombre real de la nota y escribe `relations: {validates: [req-NNN-slug]}`. Si no resuelve el ID, falla de forma explícita. Mantiene `related_requirement` como alias | `scripts/vault_test_save.py` | B5 baja a 9; test de la resolución y del rechazo de un ID inexistente | dev | — |
| P2b | B5 por debajo de 9 | `--related` de pattern y `--related_requirement` de NCR no encajan en el vocabulario cerrado (`depends_on`, `implements`, `validates`, `decided_by`) | Añadir `--decided_by ADR-NNNN` a `vault_requirement_save` y `--implements` a feature. No se amplía el vocabulario sin ADR | `scripts/vault_requirement_save.py`, saves de feature | B5 baja según los tipos cubiertos | dev | P2 |
| P3 | RDD-13: `duration` sin fuente | §1 | `cerrar()` pasa `duration` (en minutos) y `date` como meta. En `PROMETIDO_SALDADO`, `duration` de Session pasa de `sin_fuente` a `si_se_da`. Incluye el addendum al ADR-0006 y la corrección del RDD y el Glosario | `scripts/vault_ronda.py`, `vault/kernel/registry.py`, `docs/` | Test: una ronda cerrada lleva `duration` ≥ 0 y `date` | dev | — |
| P4 | B13: `vault_audit` no respeta `exceptions:` | Los hallazgos son dicts con `norm` y `path`. `excepciones.py` ya lee la declaración | Un solo filtro al final de `vault_audit`: si la nota declara esa norma en `exceptions:`, el hallazgo pasa de `findings` a `exempted` con su motivo. Así no se pierde nada | `scripts/vault_audit.py` | Test: una nota exenta de AP-79 sale en `exempted` y no en `findings`; B13 pasa a medirse | **merge** (cambia la salida de la auditoría) | — |
| P5 | RDD-17 (no cumplido); propuesta RDD-19 | `vault_metricas` no publica brechas; `medir_brechas()` vive en `registry` | Añadir entradas `brecha_B1`…`brecha_B8` a `METRICAS` (calculada, sentido `menor`, objetivo = `TECHO_DE_BRECHAS`) con su `CALCULOS`, y regenerar METRICAS.md con `vault_fix_all` | `scripts/vault_metricas.py` | Test: `vault_metricas` da las mismas cifras que `medir_brechas()`. RDD-17 pasa a cumplido | dev | — |
| P6 | RDD-3: `origin` en ingest y onboard | `vault_ingest` sabe si la fuente es inline, stdin, file o url (líneas 257–308), pero no pasa `origin`. Las plantillas de `vault_onboard` (2528, 2696, 2768) tampoco | Ingest escribe `origin: ingest` y `source: <tipo>`. Las plantillas de onboard añaden `origin: onboard` | `scripts/vault_ingest.py`, `scripts/vault_onboard.py` | Test por cada tool: la nota resultante lleva su `origin` | dev (onboard puede tocar el golden master: si lo toca, pasa a **merge**) | P1 (comparte el bloque de identidad) |
| P7 | RDD-6: inmutabilidad del cuerpo | `vault_io.py:521-533` ya aplica `cambio_de_cuerpo_exige_nota_nueva`, pero ningún test la nombra | Test parametrizado por tipo: cambiar el cuerpo de un ADR `accepted` se rechaza y uno en `draft` se acepta | `tests/` (nuevo) | El propio test | dev | — |
| P7b | RDD-7, 11 y 14: sin medir | 69 tests ejercitan `BitacoraCambios`. La puerta `fuente_unica` existe. `cobertura_de_normas` da todas las normas como cubiertas; cuatro (AP-06, AP-23, AP-66, CN-05) solo por puerta, sin test | Registrar la medición en el RDD §11 como Observado. Para esas cuatro normas, test o declaración explícita | `docs/RDD.md`; opcionalmente `tests/` | Fila del RDD con la cifra y su fuente | dev | — |
| P8 | RDD-10: matriz de trazabilidad | Sin `relations` emitidas no hay aristas | `vault_trazabilidad` (o una sección de `vault_metricas`) genera la cadena requisito → test → ADR a partir de `relations:`, y lista los requisitos sin test y los tests sin requisito | tool nueva o `vault_metricas` | Test sobre un vault de juguete con las tres notas | dev | P2, P2b |
| P9 | RDD-20 (veredicto por proceso) y RDD-21 (familia con ≥ 2 casos lleva guard y test) | Propuestos en el RDD §11 | Un ADR propuesto para cada uno, con `Responsable:`. No se implementan antes de aceptarse | `docs/adr/` | Puerta `framework` (AP-07, AP-64) | dev | — |

## 3. Decide el responsable

Estos pendientes no tienen solución técnica sin una decisión humana.

| # | Pendiente | Qué hace falta decidir | Qué deja listo el agente |
|---|---|---|---|
| D1 | B9: definición en el manifiesto | Es un cambio de norma: el texto del manifiesto | Un borrador de la sección con `superseded_by` donde aplique |
| D2 | B11: custodia y confidencialidad | Un ADR nuevo: quién custodia y qué niveles CIA | El ADR en estado `proposed` |
| D3 | B12: RACI | Un ADR nuevo: los roles por tipo de nota | El ADR en estado `proposed` |
| D4 | ADR-0012 | Elegir una opción del ADR propuesto | Nada más: la elección es del responsable |
| D5 | Piloto L9 | Correr sin CLAUDE.md en una copia temporal, en modo headless. Gasta tokens | El guion del arnés, sin ejecutar |
| D6 | Carril `merge` | Lanzar `vault_gate --strict` y la suite entera; regenerar el golden master L0 si P1, P4 o P6 lo cambian | Lista de los tests y golden masters afectados |
| D7 | Push | `collaboration-agent` está por delante del remoto | Nada: el push es del responsable |

## 4. Orden propuesto

1. **Lote dev sin dependencias:** P3, P5, P2 y P7. Cada uno lleva su test acotado, la puerta rápida y su propio commit.
2. **P7b y P9:** documentación y ADR propuestos.
3. **P2b y P8:** la trazabilidad, cuando ya hay `relations`.
4. **Lote merge:** P1, P4 y P6. Se implementan en dev y se dejan listos; el responsable lanza D6.
5. **D1–D5 y D7:** cuando el responsable decida.

**Riesgo residual:** P1 y P4 cambian salidas que hoy consumen otros tests. Si
se implementan antes de D6, el carril `merge` fallará hasta regenerar el golden
master, y ese fallo es esperado. Las cifras de B5 tras P2b no están medidas
(Sin verificar).
