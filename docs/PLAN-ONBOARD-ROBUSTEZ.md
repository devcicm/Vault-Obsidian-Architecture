# PLAN-ONBOARD-ROBUSTEZ — Solución a los hallazgos de la prueba real (morluto/rea)

<!-- propiedad: CARLOS IVAN CM — revisión: manual — revisado: 2026-12-07 -->

> **Estado:** EJECUCIÓN. Fases A, B y C cerradas; fase D bloqueada a la espera
> del responsable.
> Los hallazgos que la fase C dejó al descubierto, con evidencia, están en
> [HALLAZGOS-REA-2026-12.md](HALLAZGOS-REA-2026-12.md).
> Este plan nace de la prueba de fuego del onboarding contra `morluto/rea` (10.400
> ficheros) y de la curación manual del vault `rea` en `.vault-master`. No añade
> trabajo fuera de los hallazgos de esa prueba.
>
> **Rama:** `cure/voa-clear-repo`. El bug 1 ya está fusionado en `main` (`92692ead`,
> PR #22). Este plan cubre lo que quedó abierto: timeout, residuo de 0 bytes,
> prioridad de módulos y la deuda de curación del vault.

---

## 0. Evidencia de partida (2026-12-07)

| Hecho | Evidencia | Estado |
|---|---|---|
| El `--esqueleto` rompía `vault_requirement_save` (`INDEX_STALE`) | Corrida real; fix `_SECCIONES_SIN_ESQUELETO` en `92692ead`; test nuevo | **Cerrado** |
| El onboarding de un monorepo murió con `TOOL_TIMEOUT` con `VAULT_TOOL_TIMEOUT=600` | Primera corrida real; con `VAULT_TOOL_TIMEOUT=3600` terminó | **Cerrado** (P2, `7053e28c`) |
| La corrida dejó/expuso un `rea-overview.md` de 0 bytes en la raíz | Fichero vacío; el autocommit lo barrió en `b73c817`; el audit no lo detectaba como residuo | **Cerrado** (P3) |
| El onboarding eligió `*ServiceTest` como módulos `service` | `11_Code/rea/adbdeviceanalysisservicetest.md` documenta `src/application/adb/AdbDeviceAnalysisService.test.ts` | **Cerrado** (P1, `7053e28c`) |
| El audit no distingue un fichero de 0 bytes de una nota | El residuo pasó por metadatos y por el índice de enlaces; la cuarentena lo convirtió en nota | **Cerrado** (P3) |
| El vault `rea` quedó en `healthIndex` 91 y 0 huérfanas | `vault_audit`: 6 notas sin tags, 4 sombras canónicas, AP-31 y 1 enlace ambiguo | **Curado** (P6: 95/98, 1 bloqueo) |

**Corrección de atribución (importante):** el historial del vault demuestra que
`rea-overview.md` no estaba en el árbol tras el onboarding de las 03:28 y que su
primer commit es `b73c817` (un `vault_knowledge_save` cuyo autocommit barrió un
fichero no versionado). **No está probado que lo creara la corrida muerta.** Lo
verificado es que existía, que era de 0 bytes y que el audit no lo detectó como
residuo. El bug se corrige por el lado del audit, no por la atribución.

---

## 1. Principios del plan

1. **Norma antes que parche.** Cada cambio cita la norma que lo sostiene; si no
   existe, se propone y se registra antes de tocar código (regla 4 del repo).
2. **Un solo dueño por criterio (AP-57).** La clasificación de tests ya vive en
   `clasificar_test`; el escaneo de módulos la consume, no la reimplementa.
3. **Presupuesto al llamarse (AP-49).** El timeout se resuelve en la llamada y
   con el mismo valor que usa el aislamiento, no con una copia congelada.
4. **Criterio del consumidor (AP-44).** Un enlace a un fichero de 0 bytes sigue
   siendo ambiguo para Obsidian; el audit lo mide como lo ve el lector, pero no
   lo cuenta como nota.
5. **Cero bytes no es información.** Un `.md` vacío se reporta y se elimina o se
   escribe; no se cuarentena (lección 6 de la prueba real).
6. **Nada se omite en silencio (F12).** Lo que el escaneo excluye se cuenta en el
   envelope.

---

## 2. Problemas y soluciones

### P1 — El escaneo de módulos confunde tests con módulos de producción

**Síntoma.** En `11_Code/rea/` aparecen notas como
`adbdeviceanalysisservicetest.md`, `analysisviewservicetest.md` o
`gobinaryservicetest.md`; el núcleo (`kernel`, `ports`, `composition`, `server`)
queda fuera de los cupos.

**Causa raíz.**
- `_scan_modules` salta directorios de `SKIP_DIRS_TEST` (`test`, `tests`, `spec`…),
  pero **no** ficheros de test que viven en directorios normales.
- `_infer_module_type` aplica `MODULE_TYPE_PATTERNS` en orden: `service` casa con
  `ServiceTest` antes de que nadie pregunte si es un test.
- `MODULE_PRIORITY` pone `service` primero; el test desplaza al módulo real.

**Solución.**
- En `_scan`, tras calcular `rel`, llamar a `clasificar_test(rel)`: si devuelve
  un tipo, añadirlo a `test_files_excluded` y no incluirlo en `found`.
- Añadir al `informe` de `_scan_modules`:
  - `test_files_excluded`: rutas relativas de los ficheros de test descartados.
  - `test_dirs_skipped`: número de directorios de `SKIP_DIRS_TEST` saltados.
- No tocar `clasificar_test`: su criterio es el dueño (C-03).
- Actualizar el docstring de `_scan_modules` (E-04/F12: lo omitido se cuenta).

**Norma.** AP-57 (criterio canónico) y E-04/F12 (omisión declarada).

**Ficheros.** `scripts/vault_onboard.py`, `tests/test_onboard_omisiones_declaradas.py`.

**Test.**
- Fixture con `src/orderService.ts` (producción), `src/order.test.ts` y
  `src/legacy/legacy.spec.ts` (tests: los dos patrones que `clasificar_test`
  reconoce hoy).
- Afirmar que solo el primero está en `modulos` y que los dos últimos aparecen en
  `informe["test_files_excluded"]`.
- Afirmar que un `tests/` completo se cuenta en `test_dirs_skipped`.

**Límite conocido (no se toca en P1).** `clasificar_test` no reconoce la
convención Java `*Test.java` (camelCase): solo `.test.`, `.spec.`, `test_` y
`_test.`. El síntoma de `rea` es TypeScript (`*.test.ts`) y queda cubierto; si
aparece un repo Java con `FooServiceTest.java`, se anota como hallazgo de C-03
antes de ampliar el dueño, no se parchea aquí.

**Aceptación.** Un onboarding de `rea` no escribe ninguna nota `*servicetest` en
`11_Code`; el envelope declara cuántos tests quedaron fuera.

---

### P2 — El timeout por defecto no cubre el trabajo real del onboarding

**Síntoma.** `vault_onboard` sobre un monorepo de ~10.400 ficheros respondió
`TOOL_TIMEOUT` con `VAULT_TOOL_TIMEOUT=600`; la misma corrida terminó con
`VAULT_TOOL_TIMEOUT=3600`. El default real del registro es 60 s, no 600: la
corrida ya había subido el límite y aun así no alcanzó.

**Causa raíz.** `vault_onboard` llama a `wrap_main(main, "vault_onboard")` sin
presupuesto propio. Las tools que recorren el vault entero (`vault_init`,
`vault_reindex`, `vault_audit`, `vault_graph`…) usan `presupuesto_de_vault()`
(`max(VAULT_TOOL_TIMEOUT, 3600)`); el onboarding, que escanea un proyecto externo
y escribe decenas de notas, se quedó con el default genérico.

**Solución.**
- En `scripts/vault_onboard.py`:
  `sys.exit(wrap_main(main, "vault_onboard", timeout=presupuesto_de_vault()))`.
- Ampliar el docstring de `presupuesto_de_vault` para incluir el onboarding entre
  las tools con trabajo proporcional al tamaño de la entrada.
- `_avisar_si_no_cabe_en_el_timeout` debe comparar contra `presupuesto_de_vault()`,
  no contra `TOOL_TIMEOUT_SECONDS`, para que el aviso del `--dry-run` y el límite
  real digan lo mismo (AP-57: un solo dueño del presupuesto).
- Documentar en `scripts/README.md` y `agent/skills/vault-onboard/SKILL.md`:
  - qué hace `VAULT_TOOL_TIMEOUT` y cuándo subirlo;
  - que `--max-modules` reduce el plan y el tiempo de escritura.
- Mantener el aviso del ensayo: sigue siendo la señal temprana para repos enormes.

**Norma.** AP-49 (vínculo resuelto al llamarse) y el patrón existente de
`presupuesto_de_vault` (AP-54 en su señal de tool que se pasa de timeout).

**Ficheros.** `scripts/vault_onboard.py`, `scripts/vault_errors.py` (docstring),
`tests/test_onboard_contratos_por_modo.py`, `scripts/README.md`,
`agent/skills/vault-onboard/SKILL.md`.

**Test.**
- `presupuesto_de_vault()` devuelve al menos 3600 y respeta un
  `VAULT_TOOL_TIMEOUT` mayor (ya cubierto por el patrón; añadir la aserción si no
  existe).
- En `test_dry_run_avisa_si_la_escritura_no_cabe_en_el_timeout`, monkeypatchear
  `vault_errors.presupuesto_de_vault` a `lambda: 60` y ajustar la aserción
  `tool_timeout_seconds` a ese presupuesto. El test actual parchea
  `TOOL_TIMEOUT_SECONDS`; con `max(..., 3600)` ese parche quedaría anulado y el
  aviso no se dispararía.

**Aceptación.** Un onboarding de un monorepo comparable termina con el default
(nuevo presupuesto) sin exigir que el usuario descubra la variable de entorno.
El `--dry-run` avisa si el plan estimado no cabe en ese mismo presupuesto.

---

### P3 — Un fichero de 0 bytes no se detecta como residuo y puede contar como nota

**Síntoma.** `rea-overview.md` (0 bytes) en la raíz del vault:
- el autocommit lo barrió en `b73c817`;
- al cuarentenarlo, el fichero con frontmatter pasó a contar como nota sin tags;
- su nombre competía con el alias `rea-overview` del overview real (AP-21);
- el audit no tenía una lista ni un bloqueo llamado «fichero vacío».

**Causa raíz.**
- `vault_audit` mide contenido, metadatos y enlaces; un `.md` de 0 bytes entra en
  `content_notes`/`notas_del_vault` como cualquier nota y acumula faltantes.
- El modo `vault_audit --path` cuenta ficheros de menos de 100 caracteres, pero
  ese detector no participa en el `healthIndex` del vault.
- La cuarentena es para notas; usarla con un residuo de 0 bytes lo convierte en
  nota y traslada el problema (lección 6).

**Solución.**
- Nuevo detector `_detect_empty_files(barrido)` en `scripts/vault_audit.py`:
  `.md` con `st_size == 0`, excluyendo instantáneas y rutas saltadas. Devuelve
  rutas relativas ordenadas.
- Excluir esos ficheros de `notas_del_vault` (no son notas: no se les piden
  frontmatter, tags, type, status ni contrato). **No** excluirlos de `all_notes`:
  el índice de enlaces sigue resolviendo como Obsidian, y si su nombre colisiona
  con una nota real, AP-21 lo reporta (criterio del consumidor).
- Añadir la penalización en el dueño del catálogo,
  `vault/kernel/normativa/audit_catalog.py`:
  `{"id": "empty_files", "familia": "contenido", "norma": "AP-11", "por_unidad": 5, "tope": 20}`.
- Añadir la guía en `_GUIA_PENALIZACION` de `vault_audit.py`:
  «Eliminar el fichero (0 bytes no es información) o escribirlo con `vault_write`;
  no cuarentenar un residuo vacío».
- Publicar `issues.emptyFiles` (lista con ruta y `bytes`) y la clave de conteo
  `empty_files` que consume `calcular_salud`; añadir la muestra al `toReach100`
  como el resto de bloqueos.
- Ampliar AP-11 en `normas/AP-11/norma.py`: el fichero de 0 bytes es el caso
  extremo del cuerpo vacío (ni siquiera hay frontmatter). Regenerar las caras
  derivadas con `vault_norms_engine.escribir_caras_derivadas`; no editar
  `guard.py` a mano.
- Documentar en `scripts/README.md` (sección de audit) y en el `porque.md` de
  AP-11.

**Implementación (2026-12-08).** Hecha con el diseño de arriba, sin desviaciones:
`_detect_empty_files` filtra por `_is_skipped` (instantáneas y rutas saltadas) y
solo mide `.md`; la resta se aplica a `notas_del_vault` y no a `all_notes`; la
penalización vive en `PENALIZACIONES` y su guía en `_GUIA_PENALIZACION`. AP-11
declara `vault_audit` en `tools_detecting` y `guard.py` se regeneró con su dueño.
El test vive en `tests/test_audit_ficheros_vacios.py` (5 casos: detector,
exclusión de metadatos y publicación, AP-21 con colisión de nombre, registro y
saturación de salud).

**Norma.** AP-11 (skeleton files: contenido vacío), precisada para el caso de
0 bytes.

**Ficheros.** `scripts/vault_audit.py`, `vault/kernel/normativa/audit_catalog.py`,
`normas/AP-11/norma.py`, `normas/AP-11/porque.md`, `scripts/README.md`,
`tests/test_audit_ficheros_vacios.py`.

**Test.**
- Vault de fixture con una nota normal y un `.md` de 0 bytes dentro de una sección.
- El fichero vacío aparece en `issues.empty_files` y en `toReach100.blockers` con
  `id="empty_files"` y `norm_code="AP-11"`.
- **No** aparece en `missing_frontmatter`, `missing_tags` ni `missing_contract`.
- Si su nombre colisiona con el alias de una nota real, `ambiguous_links` sigue
  reportándolo (no se esconde el efecto que ve el lector).
- El test de `test_audit_to_reach_100.py` que exige guía para toda penalización
  sigue verde.

**Aceptación.** Un vault con un residuo de 0 bytes lo declara una sola vez como
`empty_files` (AP-11); al eliminarlo, el bloqueo desaparece y no deja deuda de
metadatos.

---

### P4 — Los esqueletos de secciones distintas colisionan en AP-17

**Síntoma.** El vault `rea` tiene `18_Bugs/rea-esqueleto.md` y
`21_QA/rea-esqueleto.md`; sus títulos («rea - Esqueleto de Bugs» y «rea -
Esqueleto de QA») superan el 85 % de similitud y AP-17 los reporta como sombra
canónica. No son duplicados: son secciones distintas.

**Causa raíz.** `_onboard_esqueleto` titula con `section_name(folder)`, que
devuelve el nombre legible sin el código (`Bugs`, `QA`). El detector de AP-17
solo distingue secciones cuando el título termina en `NN_Nombre`
(`_separar_sufijo_seccion`), y el título generado no lo lleva.

**Solución.**
- Titular el esqueleto con el código de sección al final, tras un separador:
  `f"{project} - Esqueleto - {folder}"` (por ejemplo,
  «rea - Esqueleto - 18_Bugs»). El guion no es cosmético:
  `_separar_sufijo_seccion` exige que el prefijo acabe en guion o dos puntos;
  `"Esqueleto de 18_Bugs"` deja el prefijo en «... de» y el detector no lo
  reconoce. El cuerpo sigue explicando la sección con `section_description`,
  así que no se pierde legibilidad.
- Test que fija el título y que dos esqueletos de secciones distintas no producen
  par AP-17 (o, como mínimo, que el título termina en `folder`).
- Para los esqueletos ya escritos en `rea`, retitular en la fase de curación (P6).

**Norma.** AP-17 (sombra canónica).

**Ficheros.** `scripts/vault_onboard.py`, `tests/test_onboard_esqueleto.py`.

**Aceptación.** Un vault con `--esqueleto` en dos secciones no gana sombras
canónicas por los esqueletos; el audit sigue midiendo los pares reales.

---

### P5 — La nota de causa raíz atribuyó el residuo a una corrida muerta sin prueba

**Síntoma.** `BUG-048` del vault `dev-codex` afirma que «la corrida muerta dejó
un fichero vacío»; el historial no lo demuestra: el fichero no estaba en el árbol
tras el onboarding de las 03:28 y su primer commit es un autocommit de
`vault_knowledge_save`. El creador exacto no se puede reconstruir.

**Riesgo.** Una causa raíz falsa cierra el bug equivocado y el defecto real
(el audit no detecta residuos) sigue vivo.

**Solución.**
- Editar la nota `18_Bugs/root-causes/...timeout...md` en el vault `dev-codex` y
  la nota equivalente del vault `rea`:
  - separar «timeout» (verificado) de «residuo» (verificado como síntoma, no
    como origen);
  - decir «origen no confirmado; el autocommit barrió un fichero no versionado»;
  - enlazar P2 (timeout) y P3 (detección de 0 bytes) como correcciones.
- Si se mantiene un solo bug, que su estado lo diga; si se separan, crear el bug
  del residuo con su propio ciclo.
- No volver a afirmar «la corrida muerta lo creó» sin una traza de escritura.

**Norma.** AP-44 (medir con el criterio del consumidor y no con la hipótesis
propia) y la regla de trazabilidad del ciclo de bug.

**Aceptación.** Las dos notas distinguen lo verificado de lo inferido y apuntan a
las correcciones; el bug del timeout se cierra con P2 y el del residuo con P3.

**Resultado (2026-12-08).** `BUG-048` del vault `dev-codex` está en fase
`fixed` (`bug_state: fixed`, `status: verified`), con la causa raíz reescrita
para separar lo verificado (el timeout con 600 s; el default real es 60 s) de
lo inferido (el origen del residuo), y la corrección apuntando a P2, P3 y sus
commits (`7053e28c`, `ecd55c67`). En el vault `rea` **no existía nota
equivalente**: su único bug es el del `--esqueleto` (BUG-001, ya cerrado en
`92692ead`), así que no había nada que corregir. El residuo de 14 notas de test
y 7 esqueletos con el título viejo es lo que P6 curationó.

---

### P6 — Deuda de curación del vault `rea` (validación del plan)

**Estado.** `healthIndex` 91; 0 huérfanas; 6 notas sin tags, 4 sombras canónicas,
1 enlace ambiguo y AP-31 con 5 elementos (ratio de relaciones tipadas 0.002).
No son bugs del estándar: son trabajo de enriquecimiento y de integración en el
grafo.

**Pasos concretos.**
1. **Tags (AP-26).** Sembrar un vocabulario mínimo y real en las 6 notas sin tags
   (`rea`, `typescript`, `mcp`, `android`, `apk`, `electron`, `arquitectura`,
   `testing`, `build`, `seguridad`), con `vault_write --tags` o el campo
   `--meta tags` del dueño de la escritura; reconstruir el registro con
   `vault_tags` y comprobar `vault_tags --audit`.
2. **Duplicado de bibliografía.** Consolidar
   `20_Quarantine/unclassified/documentacion-oficial-de-rea-reatools.md` con
   `12_Bibliography/web/documentacion-oficial-de-rea-reatools.md` con
   `vault_merge` (o eliminar la copia si el merge demuestra que no aporta nada).
   El enlace ambiguo del overview desaparece al quedar un solo destino.
3. **Par Stryker.** El runbook de mantenimiento y el test de integración
   comparten título. Retitular el test como «Prueba de integración: mutación de
   reverse-tools con Stryker» y dejar el runbook como «Runbook: mutación de
   reverse-tools con Stryker» (o declarar `files:` distintos si el dueño lo
   admite). Actualizar los enlaces entrantes.
4. **Par npm build/prebuild.** Son dos scripts reales, no un duplicado: retitular
   con propósito distinto («Compilar el bundle (npm run build)» y «Preparar
   artefactos antes de compilar (npm run prebuild)») para que AP-17 no los
   confunda.
5. **Esqueletos gemelos.** Retitular `18_Bugs/rea-esqueleto.md` y
   `21_QA/rea-esqueleto.md` con el código de sección (P4) o enriquecerlos hasta
   que dejen de ser esqueletos.
6. **AP-31.** Declarar 5 relaciones tipadas núcleo→puerto→composición, runbook→
   script y test→runbook con `vault_relation_add`/`vault_code_relation`; ejecutar
   `vault_graph --typed`; reauditar.
7. **Cierre.** `vault_reindex` + `vault_audit`; objetivo `healthIndex` ≥ 97 y
   0 bloqueos. Si queda deuda genuina, se documenta con su norma; no se fuerza el
   número.

**Aceptación.** Auditoría antes/después en el vault `rea`, con muestras y puntos
recuperados por bloqueo; sin huérfanas ni enlaces rotos nuevos.

**Resultado (2026-12-08).** `rea` pasó de `healthScore` 70 / `healthIndex` 91 a
**95 / 98**, con 4 bloqueos → 1. Resueltos: `missing_tags` 6→0,
`canonical_shadow` 4→0 y `ambiguous_links` 1→0. Sigue `ap31` (5): el grafo de
`rea` tiene 710 aristas y 9 tipadas, y AP-31 pide el 10 % — deuda genuina del
vault, documentada en H-G1 de los hallazgos, no forzada. El objetivo de
`healthIndex ≥ 97` se cumple. Respaldo previo:
`vault-2026-12-08-084041-antes-p6-curacion` (merkle `ec5814e2`).

**Desviación del plan, y por qué.** El paso 2 pedía consolidar el duplicado de
bibliografía con `vault_merge`. Su `--action dedup` no se puede dirigir: en
`rea` proponía conservar la nota de cuarentena —cuyo cuerpo dice «Ver el cuerpo
de la nota original»— y borrar la que sí tiene el resumen real, además de
fusionar cinco esqueletos de secciones distintas y el runbook de mantenimiento
(H-N4). La consolidación se hizo con `vault_delete` (SP-01, recuperable por
`vault_undo`) conservando la nota original, como decide el plan; la Laguna de
la tool queda como propuesta priorizada.

---

## 3. Fases, orden y dependencias

| Fase | Contenido | Entregable | Depende de | Estado |
|---|---|---|---|---|
| **A** | P1 (tests como módulos), P2 (presupuesto del onboarding), P4 (título del esqueleto) | PR de código + tests + docs + catálogo | — | **Hecha** (`7053e28c`) |
| **B** | P3 (detección de 0 bytes como AP-11) | PR de código + norma + tests + docs | — (paralela a A) | **Hecha** |
| **C** | P5 (corregir notas de bug) y P6 (curar `rea`) | Vault `dev-codex` y vault `rea` actualizados; auditoría final | A y B para validar con el audit nuevo | **Hecha** |
| **D2** | Lote de bajo riesgo de los hallazgos de `rea` (P2, P4, P6, P8, P10) y la medida de AP-31 | PR de código + tests + normas + docs | Decisión del responsable (2026-12-08) | **Hecha** |
| **E** | Lote 1 de los hallazgos de `rea`: P1 (`vault_move --title`), P5 (`vault_merge --action dedup-pare`), P7 (`--upgrade-notes`, la migración de lo ya escrito) y P9 (`vault_delete --rewrite-links`) | PR de código + tests + docs + manifiesto | Decisión del responsable (2026-12-09) | **Hecha** |
| **F** | Lote 2: P12 (workflows por estructura), P13 (`sources_not_read[]`), P14 (`AGENTS.md` como requisitos), P15 (`docs/development` y `docs/reference`), P16 (`## Fuentes`) y P3 (relaciones del repo en el grafo) | PR de código + tests + normas + docs | Decisión del responsable (2026-12-09) | **Hecha** (`6a4c9dd9`) |
| **D** | Diferidos: D5/L9 (OAuth), FLAG-010, S7.2/S7.3, vaults consumidores | Nota de estado, sin código nuevo | Decisión del responsable | Bloqueada |

**Orden recomendado:** A y B en paralelo (dos PR pequeños, cada uno con su test),
C después de fusionar A y B, D cuando el responsable lo decida.

**Esfuerzo orientativo:** A 2–3 h; B 2–3 h; C 2 h; D variable. La fase C no
requiere release: se valida con los scripts del checkout y se sella cuando salga
la versión siguiente.

---

## 4. Riesgos y mitigaciones

| Riesgo | Mitigación |
|---|---|
| Subir el presupuesto del onboarding retrasa detectar una tool colgada | Solo se aplica al onboarding (y ya es el patrón de las tools de vault entero); el default global sigue en 60 s. |
| Excluir ficheros de test oculta un módulo legítimo con «test» en el nombre | Se usa `clasificar_test`, no un patrón nuevo; las exclusiones se cuentan y se publican en el informe. |
| La penalización de 0 bytes baja la salud de vaults consumidores | Es el objetivo: un residuo vacío es deuda. Se anota en el changelog y la remediación es explícita; no hay puerta de salud que rompa la CI. |
| El merge del duplicado de bibliografía pierde una URL o una cita | `vault_merge` conserva el cuerpo; si hay duda, se compara antes y se conserva la nota con la URL. |
| Retitular notas rompe enlaces entrantes | Se actualizan los enlaces con el dueño de movimiento y se reindexa; el audit de enlaces rotos es la verificación. |
| La atribución del residuo vuelve a afirmarse sin prueba | P5 deja la distinción escrita; el bug se cierra por la detección, no por la hipótesis. |

---

## 5. Decisiones que necesita el responsable

1. **Presupuesto del onboarding:** ¿se adopta `presupuesto_de_vault()` (3600 s
   por defecto) o se prefiere solo documentar `VAULT_TOOL_TIMEOUT` y dejar el
   default en 60? *Recomendado: adoptarlo; el usuario no debería descubrir la
   variable para que el caso normal funcione.*
2. **Peso de `empty_files`:** propuesta 5 puntos por fichero, tope 20, familia
   `contenido`, norma AP-11. *Recomendado: adoptarlo; un residuo vacío es un
   defecto crítico de contenido, no metadato.*
3. **Duplicado de bibliografía:** ¿`vault_merge` o eliminar la copia en
   cuarentena? *Recomendado: merge; si el cuerpo es idéntico, eliminar la copia
   y dejar la original.*
4. **Diferidos:** D5/L9 sigue bloqueado por el OAuth de `claude`; FLAG-010 es
   decisión sobre un repo ajeno. No entran en A/B/C.

---

## 6. Definición de hecho y verificación

**Por PR (fases A y B):**

```bash
python scripts/vault_test_scope.py --changed --correr --sin-suite
python scripts/vault_gate.py --strict --nivel rapida
```

Antes de fusionar: `vault_gate --strict` y suite completa en serie; CI verde.
Documentación derivada regenerada con su dueño (`vault_doc_counts --fix`,
`vault_blueprint --blueprint`, `vault_arch --check` si aplica). Nada de editar
`guard.py` a mano: `vault_norms_engine.escribir_caras_derivadas`.

**Fase C:**

```bash
VAULT_ROOT="<ruta del vault rea>" python scripts/vault_reindex.py
VAULT_ROOT="<ruta del vault rea>" python scripts/vault_audit.py
```

Auditoría antes/después con `healthIndex`, bloqueos, muestras y puntos
recuperados. El cierre se registra en el vault `dev-codex` (sesión + bugs) y en
el vault `rea`.

**Criterio global:** ningún bug se declara `fixed` sin test que falle antes y
pase después, sin el hash del merge y sin la verificación en el vault real.

---

## 7. Fuera de alcance

- D5/L9 (piloto con OAuth) y FLAG-010: bloqueados por decisiones externas.
- S7.2/S7.3 (partir `vault_onboard`/`vault_audit`) y las baselines congeladas.
- Actualización de los 14 vaults consumidores de `%TEMP%` (siguen en v41.28).
- Borrado automático de ficheros de 0 bytes: el audit reporta; la eliminación es
  una acción del responsable (destructiva).
- Cualquier cambio de contrato de las tools de escritura más allá de lo aquí
  descrito.
