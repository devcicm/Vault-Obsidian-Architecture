# Plan de cierre de pendientes del RDD y los ADR

<!-- propiedad: CARLOS IVAN CM · revisión: manual · revisado: 2026-12-02 -->

> **Estado:** propuesto por el agente el 2026-12-02. Es la versión 2, ajustada tras
> el contraste de seis revisores de solo lectura (§5). Es un plan, no una decisión.
> Los pasos marcados «decide el responsable» no se ejecutan sin su orden.
> Contexto: [RDD](RDD.md) §11. Vocabulario: [Glosario](GLOSARIO.md).
>
> **Método:** comprobar antes de corregir. Cada fila dice qué se observó en el
> código (Observado) y qué se propone (Propuesta).

## 1. Premisas que cambian el plan

**`duration` sí tiene fuente (Observado).** `vault_ronda.abrir()` guarda
`opened_at` (`scripts/vault_ronda.py:133`), y `cerrar()` escribe la Session a
través de `vault_write` y ya imprime en el cuerpo las horas de apertura y de
cierre. La adenda del ADR-0006 alega que «`vault_ronda` mide rondas, no
sesiones». El argumento no se sostiene, porque el cierre de la ronda *es* el
escritor de la Session. Aun así, una Session escrita a mano sigue sin duración,
y por eso la forma correcta es `si_se_da` y no `escrito_despues`.

**`medir_brechas()` mide lo declarado, no el disco (Observado).** Cuenta sobre
`SCHEMA_POR_TIPO[...]["escribe"]`, que `tests/test_schema_por_tipo.py` fija
contra los dorados de `tests/dorados/saves/` (y, para ADR y Session, ejecutando
`vault_write` sin ronda). Dos consecuencias:
- Una brecha solo baja si cambian a la vez el escritor, la tupla `escribe` y el dorado.
- B1 = 0 no garantiza que ningún escritor fuera de la tabla deje notas sin dueño.
  `vault_onboard` (`_make_frontmatter`, línea 1749) y `vault_knowledge_save`
  (`vault/autoria/conocimiento.py:115`) escriben sin `owner` ni `origin`, y la
  medida no los ve.

## 2. Pendientes, solución y cierre

Carriles:
- **dev:** tests acotados y puerta rápida.
- **merge:** cambia un dorado, `TECHO_DE_BRECHAS` o una salida fijada por test. Lo lanza el responsable.

| # | Pendiente | Observado | Solución (Propuesta) | Ficheros | Test de cierre | Carril | Depende de |
|---|---|---|---|---|---|---|---|
| P0 | Referencias rotas y erratas | `ganchos.py:9` y `BRECHAS_SIN_MEDIDA["B10"]` (`registry.py:795`) citan `tests/test_registro_de_ganchos.py`, que no existe; el test real es `test_adr0010_subtipo_ganchos_excepciones.py`. El ADR-0006 y `registry.py:727` dicen «tres formas», pero hay cuatro. `docs/README.md` enlaza `PR_BODY.md`, que no existe | Corregir las cadenas. Al ADR se le pone adenda, no se reescribe | `vault/kernel/ganchos.py`, `vault/kernel/registry.py`, `docs/adr/0006-*.md`, `docs/README.md` | El test del ADR-0010 sigue verde | dev | Hecho (0e5b1dbf) |
| P1 | RDD-1/2: ADR y Session sin `owner`, `origin` ni `project` (B1, B3, B4 = 2) | `vault_write` no llama a `completar_identidad`, que solo corre dentro de `escribir_nota_de_dominio` (`nota_de_dominio.py:311`) y solo rellena `owner` y `origin`, no `project`. `test_orden_frontmatter_contrato.py:48-53` fija el orden de claves de `generate_frontmatter`. `--meta '{"owner":..}'` ya funciona | En `vault_write`, y **solo** para `03_Decisions` y `04_Sessions`: añadir `owner` (`OWNER_SIN_ASIGNAR` por defecto en un ADR, nunca el de `reglas.json`, por AP-64) y `origin` (de `ORIGENES`). Para `project` hay que decidir de dónde sale: o se da explícito, o se queda en hueco nombrado. Adenda al ADR-0007 | `scripts/vault_write.py`, `vault/kernel/registry.py` (tuplas `escribe`), `tests/test_schema_por_tipo.py` (`TECHO_DE_BRECHAS`) | B1 = B3 = 0. B4 = 0 solo si se decide la fuente de `project` | **merge** | Hecho: B1 = B3 = 0 (adenda al ADR-0007). B4 sigue en 2 hasta que D8 decida la fuente de `project` |
| P1b | Identidad fuera de la medida | `vault_onboard._make_frontmatter` escribe ADR, Session y Pattern con `provenance: onboarding`, sin `owner` ni `origin`. `vault_knowledge_save` construye su propio `Frontmatter()`. Hay otros escritores fuera de la identidad: `vault_relation_add`, `vault_code_module`, `vault_migrate_docs` y `curacion.py:507` | Onboard: añadir `origin: onboard` y `owner` en `_make_frontmatter` (una línea cerca de la 1781). Knowledge: pasar por `completar_identidad`. Los demás escritores quedan inventariados como deuda | `scripts/vault_onboard.py`, `vault/autoria/conocimiento.py` | El dorado de `vault_knowledge_save` lleva `owner` y `origin`; test de onboard | **merge** (cambia el dorado de knowledge) | Hecho: onboard escribe `origin: onboard` y `owner` (`sin-asignar` en un ADR); knowledge pasa por `completar_identidad`. Arreglo de paso: `vault_risk_save` y `vault_ncr_save` pintaban «Sin asignar» y re-guardaban `sin-asignar`, así que la segunda guarda cambiaba el cuerpo. Los otros escritores (`vault_relation_add`, `vault_code_module`, `vault_migrate_docs`, `curacion.py`) siguen como deuda |
| P1c | `ORIGENES` no valida nada | `ORIGENES` (`nota_de_dominio.py:230`) no lo usa nadie. Cualquier `origin` entra por `--meta`, y el ADR-0007 no trae tests de `owner` ni de `sin-asignar` | Moverlo al registro (fuente única, AP-05). `problemas_de_meta` rechaza un `origin` fuera del vocabulario. Añadir a `test_ap64_responsable.py` casos con `owner` y `sin-asignar`, y un test de que el bloque se conserva al volver a guardar | `vault/kernel/registry.py`, `vault/autoria/nota_de_dominio.py`, `scripts/vault_write.py`, `tests/` | Los casos nuevos | dev | Hecho (6b6b394e) |
| P2 | RDD-8: ningún escritor emite `relations:` (B5 = 10) | `REQ-NNN` es **por proyecto** (`vault_requirement_save.py:519-528`). El índice `14_Requirements/.requirements-index.json` ya guarda `project`, `req_id` y `relPath`. El ADR-0009 dice que un destino inexistente es hallazgo de auditoría, no error de escritura. El dorado de `vault_test_save` se genera sin `--related_requirement` | Resolver `(project, req_id)` con el índice y escribir `relations: {validates: [<nota>]}`. Si el ID no se resuelve, se avisa sin fallar. `related_requirement` se mantiene, porque SP-06 lo lee | `scripts/vault_test_save.py`; dorado de `vault_test_save`; `registry.py` | Test de resolución por proyecto y de aviso. B5 = 9 solo si el dorado incluye la relación | código en **dev** (hecho: `requisito_validado`, `tests/test_test_save_relations.py`); dorado y techo hechos: el dorado lleva `--related_requirement REQ-001` y B5 baja a 9 | P2c |
| P2c | `validates` no es un predicado conocido en el grafo | `RELACIONES_TIPADAS` incluye `validates`, pero `vault/grafo/aristas.py:38+` (`_PREDICADOS_EXTRACTED`), `vault/consulta/subgraph.py:70`, `vault/grafo/analisis.py:45` y `riesgo_de_cambio.py:82` no lo incluyen. Además, los pesos no coinciden (0.9 frente a `semantic_weight` 6) | Que esas tablas deriven de `RELACIONES_TIPADAS` y de `vault_ontology.json` en lugar de copiar la lista (AP-05) | los cuatro módulos | Test: una arista `validates` sale como EXTRACTED con el mismo peso que las otras | dev | Hecho (c33c6f5b) |
| P2b | B5 por debajo de 9 | `--related` de pattern y `related_requirement` de NCR no encajan en el vocabulario cerrado | `--decided_by` en requirement y `--implements` en feature. `tools-catalog.json` declara `additionalProperties: false`, así que hay que regenerar el catálogo para que el MCP acepte los parámetros | saves y catálogo MCP | B5 baja según los tipos cubiertos | merge (cambian dorados) | P2, P2c. Hecho a medias: `--decided_by` en requirement (y en el catálogo MCP) con `como_enlace` en `relaciones.py`; B5 = 8. No hay `*_save` de feature: `--implements` queda sin escritor. 2026-12-02: `--decided_by` también en pattern y runbook (helper `relaciones.decidida_por`, dorados y catálogo al día); B5 = 6. `implements` tiene por dominio `code`, `infrastructure` y `flow` en la ontología, ninguno es tipo del SDD: no baja B5. Los seis tipos restantes (ADR, Session, Incident, SLO, NCR, Risk) los decide el responsable. **Cerrado (2026-12-03):** el responsable lo pidió con «Procede con todos los puntos mencionados». `--decided_by` en incident, SLO, NCR y risk; `--depends_on`/`--decided_by` en `vault_write` para ADR y Session. Dorados y catálogo al día; B5 = 0 con techo 0 |
| P3 | RDD-13: `duration` sin fuente | §1. `opened_at` usa `instante_s` (`...SSZ`), mientras que `createdAt` usa `instante` (`...SS.000Z`). `date` ya está saldado como `superseded_by: createdAt` | `cerrar()` toma **un solo** instante para el cuerpo y para `duration`, que mide en minutos con `tiempo.leer`. **No** se escribe `date`, porque duplicaría `createdAt`. `duration` de Session pasa a `si_se_da`. Adenda al ADR-0006 que responda el argumento «ronda ≠ sesión». Corregir RDD, Glosario y `docs/sdd/06-documentation-methodology.md:55` | `scripts/vault_ronda.py`, `vault/kernel/registry.py`, `docs/` | Test: una ronda cerrada lleva `duration` ≥ 0. Una Session hecha con `vault_write` sigue sin el campo | dev | Hecho (0e5b1dbf, 337f4506) |
| P4 | B13: `vault_audit` no respeta `exceptions:` | Hoy no se filtra nada en ninguna parte. La puerta `excepcion_declarada` y `excepcion-declarada-baseline.json` tratan de AP-61 (bloques `except` en Python), no de `exceptions:`; el Glosario y el ADR-0010 los citan mal. Los hallazgos de `vault_audit` no tienen una forma común: unos llevan `norm`, otros `norm_code` y otros ninguna. `healthScore` sale de `calcular_salud` | Normalizar la norma de cada familia de hallazgo. Descontar **antes** de `calcular_salud`: el hallazgo eximido pasa a `exempted` con su motivo. Retirar B13 de `BRECHAS_SIN_MEDIDA`. Corregir el Glosario y adenda al ADR-0010 | `scripts/vault_audit.py`, `registry.py`, `docs/` | Test con una norma que penalice (por ejemplo AP-26), no con AP-79, que no penaliza | **merge** | Hecho en `vault_audit`: AP-16/26/27/29/30 se descuentan antes de `calcular_salud` y salen en `issues.exempted`; test con AP-26. `vault_norms_scan` también (FLAG-007, 2026-12-02): la norma eximida sale de `applicable_norms` y va a `exempted`. B13 sigue en `BRECHAS_SIN_MEDIDA` porque no es un campo que contar, con la razón al día. Glosario y adendas del ADR-0010 corregidos |
| P5 | RDD-17 no se cumple | RDD-17 pide cuatro contadores: huérfanos, sin dueño, sin origen y prometidos sin escritor. Los huérfanos no son ninguna brecha y B2 vale `None`. `TECHO_DE_BRECHAS` vive en un módulo de test | Llevar el techo al registro y que el test lo importe, sin copiarlo (AP-57). `vault_metricas` publica B1, B3, B4, B5 y B7, más una métrica de huérfanos a partir del grafo. Actualizar «19 métricas» en el RDD §12 | `scripts/vault_metricas.py`, `vault/kernel/registry.py`, `tests/test_schema_por_tipo.py` | Test: las cifras de `vault_metricas` coinciden con las de `medir_brechas()` | dev | Hecho (2026-12-02): `huerfanos` es métrica observada con `vault_metricas --registrar-huerfanos VAULT`; antes «Hecho salvo huérfanos» |
| P6 | RDD-3: `origin` en ingest | Ingest ya escribe `source` (ruta o URL) e `ingest_origin` (el tipo) (`vault_ingest.py:445-446`). Onboard va en P1b | Añadir solo `origin: ingest` y `owner`. No tocar `source`. Revisar también el segundo frontmatter (línea 638) | `scripts/vault_ingest.py` | Test: una nota ingerida lleva `origin: ingest` | dev (hecho: los dos frontmatters; `owner` sale de `vault_io.owner_por_defecto`, el mismo criterio que `completar_identidad`) | Hecho (de9592a5); dependía de P1c |
| P7 | RDD-6 | **Refutado:** la conducta ya está probada en `test_torti_documentacion.py` (cerrada → `IMMUTABLE_NOTE`; abierta, editable) y en `test_flujo_supersede.py:122`. La regla va por clase de sección y solo rige con `sustitucion` en `reglas.json` | Sin código nuevo. Corregir RDD-6 en el RDD §11: cumplido por esos tests. Opcional: un test unitario del predicado por clase de sección | `docs/RDD.md` | — | dev | Hecho: RDD-6 corregido en el RDD §11 |
| P7b | RDD-7, 11 y 14 | 69 tests ejercitan `BitacoraCambios`. La puerta `fuente_unica` existe. `cobertura_de_normas` da todas las normas como cubiertas; cuatro (AP-06, AP-23, AP-66 y CN-05) solo por puerta, sin test | Registrar la medida en el RDD §11. Para las cuatro normas, test o declaración explícita | `docs/RDD.md` | Fila del RDD con la cifra y su fuente | dev | Hecho (2026-12-02): RDD-14 cumplido, 106/106 normas con test; AP-06, AP-23, AP-66 y CN-05 en `tests/test_normas_cubiertas_solo_por_puerta.py`. RDD-11 queda parcial: `fuente_unica` mide AP-05 en notas, no los catálogos |
| P8 | RDD-10: matriz de trazabilidad | Sin `relations` no hay aristas | Generar la cadena requisito → test → ADR desde `relations:`. Lista los requisitos sin test y los tests sin requisito | `vault_metricas` o una tool nueva | Test sobre un baúl de juguete | dev | P2, P2c. Hecho (2026-12-02): `relaciones.matriz_de_trazabilidad` y `vault_metricas --trazabilidad VAULT`; test `tests/test_matriz_de_trazabilidad.py` |
| P9 | RDD-20 y RDD-21 | **RDD-21 ya existe:** la skill `vault-mejora-continua` (v1.2) exige guard y test al segundo incidente de una familia, y RSC-6 (un procedimiento repetido tres veces pasa a `automation_candidates`) no está en el RDD | RDD-21 pasa a «ya cubierto por la skill». Hay que medir si se cumple: familias con `>= 2` casos sin guard. RDD-20 se queda como ADR propuesto. Se añade RSC-6 al RDD y al Glosario | `docs/RDD.md`, `docs/GLOSARIO.md`, `docs/adr/` | Puerta `framework` | dev | Hecho (2026-12-02): medido en vault-dev-codex; F10 sin guard de familia. ADR-0016 propuesto; RSC-6 en RDD §12 y Glosario. 2026-12-03: guard de F10 (`tests/test_regresion_por_bug.py`, FLAG-011) y ADR-0016 aceptado (B, `tests/test_cierre_por_proceso.py`) |
| P10 | Directrices fuera del RDD y del Glosario | Fijan reglas o umbrales y nadie las enlaza: la Constitución arquitectónica, `audits/fase2/catalogo-qg.yaml` y la política de certificación, `PIRAMIDE-VALIDACION` (umbrales L0–L3), los contratos de context-pack y de descubrimiento, HOTFIX, CONCURRENCIA, FORK, RELEASE-EVIDENCE y `scripts/*-baseline.json`. Varios están huérfanos | Añadirlas a la tabla del RDD §12 y del Glosario §7, con su naturaleza (manual o derivada), y enlazar los huérfanos desde `docs/README.md` | `docs/RDD.md`, `docs/GLOSARIO.md`, `docs/README.md` | La puerta `doc_sync` sigue verde | dev | Hecho (2026-12-02): tabla del RDD §12 y del Glosario §7 completa |
| P11 | Documentos que contradicen al código | `docs/sdd/09-metrics.md` fija `healthScore >= 80`, pero el código dice que la puntuación se satura en 0 y que la reemplazó `healthIndex`. `docs/sdd/gaps.md` se presenta como derivado pero lleva cierres hechos a mano, que `--regenerate-gaps` borraría. `AGENTS.md` dice 129 tools y «9024 tests». El RDD §10 dice 16 skills y 728 tests (son 17 y 734) | Los derivados se corrigen en su generador (`vault_sdd_init.GENERATORS`), no en el fichero. Para `gaps.md` hay que decidir si es manual o derivado. Las cifras se corrigen con su fuente | `scripts/vault_sdd_init.py`, `AGENTS.md`, `docs/RDD.md` | La puerta `conteos` sigue verde | dev | Hecho en parte: `09-metrics` corregido en `vault_sdd_init` (healthIndex, healthProfile, exempted); cifras de AGENTS.md y RDD §3 sin número fijo. Falta decidir si `gaps.md` es manual o derivado (responsable). 2026-12-03: `gaps.md` lo resolvió D9. **Cerrado** |
| P12 | Erratas del Glosario | `--max-sensitivity` aparece citado como PAT-7, que es la norma de contradicciones. Relación se atribuye a `vault_graph_inspect`, pero lo lee `vault_graph_merge`. Dueño dice «ocho tipos», cuando son todos los `*_save` de dominio. Origen se lee como si ya se escribiera entero, cuando solo se escribe `session`. Otras: `vault-ontology.json` (es `scripts/vault_ontology.json`), `history_compact` (es `vault_history_compact`), y falta `20_Quarantine` | Corregir cada fila con su evidencia. Añadir los términos que faltan: `BRECHAS_SIN_MEDIDA`, `RELACIONES_TIPADAS`, `ORIGENES`, `prometido`/`escribe`, la confianza epistémica (AP-80), `reglas.json`/`inmutable.json`, «afirmaciones» y «banco de indagar» | `docs/GLOSARIO.md` | — | dev | Hecho: Origen, Dueño, ontología y `20_Quarantine` corregidos; el resto ya estaba. Los términos nuevos quedan para P10 |

## 3. Decide el responsable

| # | Pendiente | Qué hay que decidir | Qué deja listo el agente |
|---|---|---|---|
| D1 | B9: definición en el manifiesto | Un cambio de norma: el texto del manifiesto | Un borrador con `superseded_by` donde aplique |
| D2 | B11: custodia y confidencialidad | Un ADR. `cia_sensitivity` ya existe en todas las notas: falta decidir la custodia y si ese campo basta | El ADR en estado `proposed` |
| D3 | B12: RACI | Un ADR: los roles por tipo de nota | El ADR en estado `proposed` |
| D4 | ADR-0012 | **Afirmaciones:** A1 (nuevo tipo `Claim`, la opción más cara y la más trazable), A2 (sección `C-NNN` dentro de otra nota, sin cambio de esquema) o A3 (no persistirlas). **Banco de indagar:** B1 (subcomando `--evaluar` y 10–20 preguntas etiquetadas) o B2 (declararlo herramienta de laboratorio). Observado (FLAG-008, 2026-12-02): `pyproject.toml:60` empaqueta `meta_toolkit` y solo `meta_toolkit.estandar` queda fuera (`SUBPAQUETES_FUERA_DE_LA_WHEEL` en `vault_servicio`); el ADR ya lo nombra así | Nada más: la elección es del responsable |
| D5 | Piloto L9 | Correrlo sin CLAUDE.md en una copia temporal, en modo headless. Gasta tokens | El guion del arnés |
| D6 | Carril `merge` | Lanzar `vault_gate --strict` y la suite entera. No existe un «golden master L0». Los dorados afectados son: `tests/dorados/saves/*.json` (P1b, P2, P2b), `test_schema_por_tipo.py` (P1, P2, P4, P5), `test_orden_frontmatter_contrato.py` (P1) y el `healthScore` fijado por test (P4) | La lista de dorados por paso |
| D7 | Push | `collaboration-agent` va 30 commits por delante | Nada |
| D8 | `project` en ADR y Session | ¿Se da explícito, se deriva o se queda en hueco nombrado? | Las tres opciones con su coste |
| D9 | `docs/sdd/gaps.md` | ¿Manual o derivado? | Un diff entre el fichero y su generador |

### 3.1 Estado de las decisiones (2026-12-02)

| # | Estado | Qué quedó hecho | Qué espera al responsable |
|---|---|---|---|
| D1 | Hecho | ADR-0013 aceptado (A): subsección «Memoria y recuerdo» en el manifiesto y `superseded_by` en las filas del glosario; B9 cerrada por texto | Nada |
| D2 | Hecho | ADR-0014 aceptado (A + C): clave opcional `custodio` en `reglas.json`, leída por `vault_io.custodio_declarado` e informada en `vault_preferences`; B11 cerrada por lectura | Nada |
| D3 | Hecho | ADR-0015 aceptado (A): `RACI_POR_TIPO` en el registro para los diez tipos; B12 pasa a contador (`raci_sin_declarar`), techo 0, y métrica `brecha_B12` | Nada |
| D4 | Hecho | ADR-0012 aceptado con A2 + B2: sección `## Afirmaciones` en la skill `vault-indagar`; el banco se movió a `vault/meta_toolkit/estandar/evaluacion_memoria.py`, fuera de la wheel. El alias de la ruta vieja se retiró porque cruzaba `consulta→meta_toolkit` (`vault_arch`) | Nada |
| D5 | Preparado | Arnés `audits/piloto-l9/arnes_piloto_l9.py`: copias de `HEAD` sin `evals/` (y sin `CLAUDE.md`, `AGENTS.md` ni la skill en la corrida sin skill), fixtures por `vault_init` + `vault_ronda --flag`, `claude -p` headless y verificador de ADR-0004. Probado con `--ensayo` (6 copias, sin modelo). **Corrido el 2026-12-03: bloqueado.** Las 6 corridas devolvieron «Failed to authenticate: OAuth session expired» y el verificador las dio por medidas (BUG-045, corregido: una corrida con `exit` ≠ 0 es `MEASURE_VOID` y el arnés para en la primera). También se corrigió el lanzamiento en Windows (shim `claude.cmd`, prompt por stdin) | El responsable renueva la sesión del CLI (`claude` → `/login`) y se vuelve a correr |
| D6 | Hecho | Lanzado el 2026-12-02 sobre 1b4a2086, en serie. El gate estricto midió una regresión en `toolkit_audit` (c3, idempotencia): `vault_bug_save`, `vault_test_save` y `vault_ai_decision` reescribían su índice al re-guardar lo mismo, y `vault_bibliography_save` reescribía la nota y dejaba versión en `.history/`. Causa: comparaban su texto sin completar la identidad contra el disco. Arreglo 986c547a (comparan lo que `escribir_nota_de_dominio` deja en disco; test `tests/test_idempotencia_con_identidad.py`, rojo 4/4 sin el arreglo). Suite entera: 9048 verdes y 7 rojos, ninguno de conducta. Dos de `doc_sync` (derivados al día tras el commit); baseline AP-51 que no encogió tras b6e40ab7 (`vault_blame_audit --freeze`, 28 → 21) y su gemelo en `test_firma_de_sitio`; `test_iso_29119_serie` sin `owner`/`origin` del ADR-0007; el grafo aleatorio de `test_bigo_grafo_y_recursion` cambió al sumar `validates` a la tabla de pesos (c33c6f5b), ahora un predicado por peso; y `test_upgrade_vault_mas_nuevo` con la versión corriente escrita a mano | Nada |
| D7 | Hecho | `collaboration-agent` se promovió a `main` por PR el 2026-12-02 y el trabajo sigue en un worktree nuevo (carta H de Teseo) | Nada |
| D8 | Hecho | Derivado o explícito: `vault_write --project` (validado contra el registro, solo en `03_Decisions` y `04_Sessions`) o derivado con `proyecto_unico()` si hay un solo proyecto. Con varios queda vacío. B4: techo 2 → 0 | Nada |
| D9 | Hecho | `docs/sdd/gaps.md` declarado manual con cabecera de propiedad; el generador no cambia | Nada |
| RDD-17 | Hecho | Métrica observada `huerfanos` y `vault_metricas --registrar-huerfanos VAULT` (0 en vault-dev-codex) | Nada |

**Dorados por paso para D6** (lo que la suite entera tiene que confirmar):

| Paso | Dorados y tests que lo fijan |
|---|---|
| D4 | `tests/test_evaluacion_memoria_y_rendimiento.py`; `empaquetado/fuera-de-la-wheel.json` (`vault_servicio --check`); `tests/test_arquitectura.py` (sin crecer `arch-baseline.json`) |
| D8 | `tests/test_schema_por_tipo.py` (`TECHO_DE_BRECHAS`, `--project`); `tests/test_orden_frontmatter_contrato.py` (posición de `project` en ADR y Session); `tools-catalog.json` y `tests/test_catalog_params.py` (parámetro `project` de `vault_write`); `tests/dorados/saves/*.json` no cambian |
| D9 | Idempotencia del SDD (`vault_sdd_init --sync`, paso `sdd` de `vault_fix_all`) sobre `docs/sdd/gaps.md` |
| RDD-17 | `tests/test_metricas.py`; `docs/METRICAS.md` derivado; `scripts/metricas-observaciones.json` |
| ADR 0013–0015 | `doc_sync` y enlaces de `docs/README.md` (sin código) |

### 3.2 Pendientes vivos (auditoría del 2026-12-02)

Banderas FLAG-001 a FLAG-010 aplicadas y rondas cerradas. Lo que sigue abierto,
con su dueño:

| Pendiente | Estado | Qué falta | Quién |
|---|---|---|---|
| FLAG-010 (smart-pos-cr) | **Abierto - ajeno al repo** (2026-12-07) | El repo consumidor tiene el README de este estandar copiado en su propio repo; quitar la copia o declararla es decision del dueno sobre un repo ajeno. Detalle: `docs/PLAN-CURE.md` - pendientes ajenos al repo | dueno |
| P2 / P2b (RDD-8) | **Cerrado (2026-12-03)**: B5 = 0 | — | agente |
| P8 (RDD-10) | Hecho (2026-12-02) | La matriz existe; RDD-10 queda parcial hasta que las notas de requisito y test lleven `relations:` | responsable: decidir qué test valida cada SPEC y qué ADR lo originó. Medido el 2026-12-03: las notas no traen esa evidencia y el agente no la inventa |
| P9 (RDD-21) | **Cerrado (2026-12-03)**: F10 con guard (FLAG-011) y RDD-20 cubierto por ADR-0016 (B) | — | agente |
| P10 | **Cerrado (2026-12-02)**: RDD §12 y Glosario §7 listan Constitución, quality gates, pirámide, contratos, HOTFIX, RELEASE-EVIDENCE, CONCURRENCIA, FORK y baselines | — | Hecho (2026-12-02): tabla del RDD §12 y del Glosario §7 completa |
| P11 | **Cerrado (2026-12-03)**: `gaps.md` resuelto por D9 | — | agente |
| D5 (piloto L9) | Bloqueado (2026-12-03) | Sesión OAuth del CLI `claude` caducada; tras `/login`, volver a correr el arnés (gasta tokens) | responsable |
| RDD-1 | **Cerrado (2026-12-03)**: ADR-0017 (B), `created` alias de lectura de `createdAt`, sin migración | — | agente |
| RDD-7 | Parcial (2026-12-02) | Los escritores de dominio ya dejan fila (BUG-041, ecab60f0). Falta la ronda en la fila y los escritores de P1b | agente |
| RDD-11, RDD-14 (P7b) | **Cerrado (2026-12-02)**: RDD-14 cumplido (106/106 normas con test); RDD-11 parcial, la puerta `fuente_unica` mide AP-05 en notas y no los catálogos | Medida registrada en el RDD §11 | agente |
| B2, B9–B11, B13 | Sin contador | Cerradas por texto o lectura; el motivo vive en `BRECHAS_SIN_MEDIDA` | — |
| ADR-0015 | Trabajo futuro | Que la auditoría y `vault_context_pack` lean `RACI_POR_TIPO` (ningún requisito lo pide aún) | — |
| Escritores sin identidad (P1b) | **Cerrado (2026-12-02)** | `vault_relation_add` (ERD), `vault_code_module` y el reporte de `curacion.py` escriben `origin: session`; `vault_migrate_docs` escribe `origin: migration`, el primer escritor de ese valor. Los cuatro llaman a `Frontmatter.identidad`, que conserva lo previo; `tests/test_identidad_escritores_p1b.py`. Antes: «Deuda» | agente |

**Cerrados en el lote del 2026-12-02 (`trabajo/siguiente`):**

| Bug | Qué era | Commit |
|---|---|---|
| BUG-041 | RDD-7: los 18 escritores de `escribir_nota_de_dominio` no dejaban fila en el historial | ecab60f0 |
| BUG-040 / BUG-004 | Cada tool truncaba el slug con su propio número y `code_review` dejaba un guion colgando; ahora `LIMITE_SLUG` y `slug_acotado` en `vault/kernel/normalizacion.py` | c268b743 |
| BUG-039 | El test de regex medía el reloj absoluto; ahora mide la pendiente | fff13fe0 |
| — | ruff F821 solo en el CI (PEP 649 lo oculta en 3.14): el pre-commit corre la misma selección | fff13fe0 |
| — | Glosario §3.8 (identificador, ubicación, agrupación, consulta, registro, transacción, conocimiento, contexto, formas normales) y RDD-19 | este lote |

## 4. Orden propuesto

1. **Lote dev sin dependencias:** P0, P3, P2c, P1c, P5 y P7. Cada paso con su test acotado, la puerta rápida y su commit.
2. **Documentación:** P7b, P9, P10, P11 y P12.
3. **Código de P2 y P6,** que se apoyan en P2c y P1c.
4. **Lote merge preparado:** P1, P1b, P2 (dorado), P2b y P4. Se implementan, y el responsable lanza D6.
5. **P8,** cuando haya `relations` en los dorados.
6. **D1–D5, D7–D9,** cuando decida el responsable.

**Riesgo residual (cerrado el 2026-12-02):** la medida sobre disco existe:
`escritores_sin_identidad` lee el frontmatter escrito de los dorados y la métrica
`identidad_escrita` la publica (FLAG-006). Las claves de `SCHEMA_POR_TIPO` son el
tipo del SDD y cada entrada declara en `type` el valor que escribe la nota; lo
fija `tests/test_schema_por_tipo.py` sobre dorados y `vault_write` (FLAG-009).

## 5. Contraste del 2026-12-02

Seis revisores de solo lectura contrastaron el plan, el RDD, el Glosario, los ADR
0006–0012, las directrices fuera de índice y el código de escritores y esquema.
Antes de ajustar el plan, el agente principal comprobó en el repositorio cada
hallazgo citado aquí.

| Fila de la v1 | Veredicto | Motivo |
|---|---|---|
| P1 | Matizado | Falta la fuente de `project`, el cambio debe limitarse a dos carpetas y hay escritores fuera de la medida (P1b) |
| P2 | Refutado en parte | El ID es por proyecto, la resolución ya existe en el índice, no hay que fallar y el dorado lo lleva a merge |
| P3 | Matizado | No escribir `date`; hay que responder el argumento del ADR-0006 |
| P4 | Refutado como diseño | La forma de los hallazgos no es común; hay que descontar antes de `calcular_salud` |
| P5 | Matizado | RDD-17 pide huérfanos; el techo debe vivir en el registro |
| P6 | Refutado en parte | `source` ya tiene significado; las líneas citadas de onboard eran cuerpo |
| P7 | Refutado | La conducta ya tiene tests |
| P9 | Refutado en parte | RDD-21 ya lo exige la skill `vault-mejora-continua` |
| P2b, P8, D1, D3, D4, D5, D7 | Confirmados | — |
