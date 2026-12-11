<!-- propiedad: CARLOS IVAN CM — revisión: manual — revisado: 2026-12-09 -->

# HALLAZGOS-REA-2026-12 — Lo que la curación de `rea` dejó al descubierto

> **Estado:** HALLAZGOS. Ninguna de las propuestas de la sección 8 está
> implementada; requieren el OK del responsable.
> **Origen:** iteración sobre el repo `rea` (el repo del consumidor, 8.997
> ficheros de código analizados en lectura) y sobre el vault curado `rea`
> (176 notas).
> **Regla de este documento:** cada hallazgo lleva evidencia reproducible —
> ruta y línea, o comando y salida. Lo que no se pudo comprobar no se escribe;
> los falsos positivos se anotan como descartados (H-C4).

## 0. Resumen

| # | Área | Hallazgo | Severidad | Evidencia |
|---|---|---|---|---|
| H-N1 | norma | `vault_tags --audit` no ve los tags: dos medidas del mismo hecho | alta | `vault_tags --audit` → «0 tags · 0 notas sin tag» con 428 usos reales |
| H-N2 | norma | No hay tool de renombrado de título | alta | `vault_write` → `IDENTITY_CONFLICT`; `vault_move` deja el `title:` viejo |
| H-N3 | norma | `vault_code_relation` escribe una nota sin contrato | alta | `11_Code/rea/code-map.md` sin `id`/`createdAt`/`status`/`agent`/CIA/tags |
| H-N4 | norma | `vault_merge --action dedup` no se puede dirigir y conserva la nota peor | alta | `--dry-run` en `rea`: 7 borrados propuestos, conservaba la de cuarentena |
| H-N8 | norma | AP-31 cuenta como «arista tipada» una nota borrada | media | `typed_edges: 1` con `predicate_counts: {"wiki_link": 568}` |
| H-N5 | norma | Dos tools, dos vocabularios de tags | media | `vault_write` normaliza `not_run`→`not-run`; `vault_test_save` emite `not_run` |
| H-N6 | norma | No se puede actualizar el frontmatter de una nota de 2 líneas | media | `content_too_short` al re-guardar 5 notas de `07_Knowledge/concepts` |
| H-N7 | norma | `vault_tags --suggest` no sugiere nada | media | 0 sugerencias para las 6 notas sin tags |
| H-N9 | norma | `vault_graph` y `vault_audit` miden distinto los enlaces ambiguos | media | grafo 18→6→0; audit 1→6→0 |
| H-N10 | norma | `vault_delete` no reescribe los enlaces entrantes | baja | su propio `dry_run` lista los `inbound_links` de lo que borra |
| H-N11 | norma | AP-79 se mide pero ninguna puerta de escritura la impone | media | `vault_write` solo exige ≥3 líneas reales (AP-11) |
| H-O1 | onboarding | Cobertura del 0,25 % del código | alta | 27 notas para 5.436 ficheros de `src/`; 7 notas para 65 dominios |
| H-O2 | onboarding | 14 de 27 notas de `11_Code` documentan ficheros de test | alta | `adbdeviceanalysisservicetest.md` y 13 más |
| H-O4 | onboarding | El vault nace bloqueado por AP-31 | alta | nace con 1/569 aristas tipadas; el umbral es 10 % |
| H-O5 | onboarding | Las notas son stubs sin la forma escalonada | media | AP-79: 107 notas, 96 en nivel 1, 0 en nivel 3 |
| H-O8 | onboarding | No hay migración de los vaults ya escritos | alta | P1 y P4 no reescriben lo existente |
| H-T1 | texto | AP-11 y AP-79 son umbrales incompatibles | media | AP-11 acepta 3 líneas; AP-79 exige lead + 3 capas |
| H-G1 | grafo | AP-31 exige ~71 relaciones tipadas en `rea` | alta | ratio 0,013 tras 6 imports + 1 `depends_on` verificados |
| H-G4 | grafo | Los nombres duplicados fabrican ambigüedad | alta | 7 ficheros `rea-esqueleto.md` → 18 enlaces ambiguos |
| H-C1 | código `rea` | Ficheros de producción de 3.385 líneas | media | 542 ficheros de producción ≥700 líneas |
| H-C2 | código `rea` | `as unknown as` sobre JSON sin validar | baja | `src/mcpDoctor.ts:580` |
| H-C3 | onboarding | Los disparadores de un workflow se publican como sus jobs | alta | `rea-ci.md` dice «41 jobs»; el CI tiene 36, y 5 de los 8 listados son eventos |
| H-O10 | onboarding | El envelope no declara las fuentes del repo que no leyó | alta | `AGENTS.md`, `SECURITY.md`, `docs/` (211), `bridge/` (50), `CHANGELOG.md`: ninguna declarada |
| H-O11 | onboarding | La autoridad del repo no llega al vault | alta | 10 reglas obligatorias en `AGENTS.md`; el vault tiene 4 requisitos, todos del README |
| H-O12 | onboarding | El CHANGELOG se lee solo para fabricar un ADR que promete 3.078 líneas | media | `ADR-007 — CHANGELOG.md (retroactivo)` |
| H-O13 | onboarding | 5 de las 8 «decisiones» son mensajes de commit | alta | `ADR-002`…`ADR-006`; 0 de las 14 decisiones reales de `docs/` onboardeadas |
| H-N13 | normas | La divergencia MCP↔script estaba en el lado equivocado | media | el MCP ya aplicaba la regla de P6; su comentario E-17 la daba por rota en la CLI |
| H-O14 | onboarding | El descriptor del MCP del proyecto y sus skills no están onboardeados | media | `mcp.json`/`server.json` (v7.0.0, stdio) y 17 skills: 1 citada de 17 |
| H-C5 | código `rea` | Descartado: el «63 % de `src/` sin test» no es un agujero | — | `AnalysisProvider.ts` no tiene test por nombre y lo mencionan 240 ficheros de test |
| H-T4 | texto | La capa `## Fuentes` no la produce ninguna tool | media | 56 usos de `nota_escalonada` y 0 escrituras de `## Fuentes`; 0 de 166 notas |

---

## 1. Código del repo `rea` (H-C)

El repo está bien gobernado: `lint` con reglas propias (`rea/project-wait-deadline`,
`vitest(no-focused-tests)`), `knip` para código muerto, `jscpd` para duplicados,
guardas de arquitectura, 253 scripts de verificación contra herramientas reales
(Ghidra, IDA, Hopper, Frida, eBPF) y `verify:mutation-targets` con Stryker. Por eso
esta sección es corta: hay poco que reportar y lo que hay, está medido.

### H-C1 — Ficheros de producción de tres o cuatro dígitos de líneas
- **Evidencia:** 542 ficheros de producción con ≥700 líneas. Los mayores de
  producción (excluidos tests): `src/domain/javascript/javascriptSemanticMemberMutations.ts`
  (3.385), `src/artifacts/ReleaseExposureReader.ts` (3.153),
  `src/domain/javascript/javascriptSymbolicBindings.ts` (2.921).
- **Por qué importa:** el onboarding produce *una nota por fichero*. A 3.385
  líneas le corresponde una nota que ni un agente lee; y `--deep-ast` sobre
  esos ficheros es el caso caro que mató la corrida de `rea` (P2 del plan).
- **Propuesta:** que `vault_onboard` mida el tamaño y declare los ficheros
  grandes como «fuera de alcance con motivo», en vez de emitir una nota muda.

### H-C2 — `as unknown as` sobre datos que vienen de fuera
- **Evidencia:** `src/mcpDoctor.ts:580` — `cachedVerifiedCatalog = parsed as unknown as RecordedMcpCatalog;`
  (312 ocurrencias de `as unknown as` en `src/`, la mayoría en tests).
- **Por qué importa:** el tipo afirma una forma que el JSON puede no tener; el
  primer consumidor queconfía en él recibe `undefined` en vez de un error.
- **Propuesta:** no pertenece a este repo (es del consumidor); queda anotado para
  que `rea` lo decida. El estándar no tiene nada que arreglar aquí.

### H-C3 — Tests con reloj
- **Evidencia:** 44 usos de `Date.now()` y 3 de `Math.random()` en `src/`.
  La regla de lint `rea/project-wait-deadline` ya prohíbe las esperas fijas.
- **Por qué importa:** un test que decide con `Math.random()` puede fallar una
  vez de cada N. Es el patrón que el estándar marca como flaky (AP-69, «espera
  fija»).
- **Propuesta:** ninguna del estándar. Se anota para el repo del consumidor.

### H-C4 — Descartado: el `it.only` del repo
- **Evidencia:** `tests/boundary/filesystem/lintRuleConfiguration.test.ts:137`.
- **Por qué se descarta:** el `it.only` está dentro de un *fixture de texto*
  que el test usa para comprobar que la regla `vitest(no-focused-tests)`
  rechaza los tests enfocados. No hay ningún foco real: el barrido de
  `it.only|test.only|describe.only|suite.only` sobre los 8.997 ficheros
  devuelve **1** coincidencia, y es esta.

---

## 2. Normas y reglas del estándar (H-N)

### H-N1 — `vault_tags --audit` no ve los tags que sí ve `vault_audit` (AP-57)
- **Evidencia:** con 176 notas y 428 usos de tag en el vault `rea`,
  `vault_tags --audit` responde `total_tags: 0`, `total_tagged_notes: 0`,
  `total_untagged_notes: 0`, «0 huerfanos», «0 near-dupes»; mientras
  `vault_audit` cuenta 6 notas sin tags y las señala una por una.
- **Por qué importa:** dos tools dan dos cifras del mismo hecho. El agente que
  pregunta a la tool equivocada conclude que el vocabulario está perfecto.
  AP-57 exige un único dueño por criterio.
- **Propuesta:** que `vault_tags --audit` mida con el parser real
  (`yaml.safe_load`), como hace `vault_audit`, y que un test compare ambas
  salidas sobre el mismo vault.

### H-N2 — No hay forma de renombrar el título de una nota
- **Evidencia:** con el fichero ya movido al slug del título nuevo,
  `vault_write` responde `IDENTITY_CONFLICT` («produce el mismo nombre de
  fichero y la reemplazaría») y su pista dice «para actualizar esa nota,
  escribir con su mismo título». `vault_move` renombra el fichero pero deja
  el `title:` del frontmatter como estaba.
- **Por qué importa:** para distinguir dos notas con el mismo nombre (AP-17)
  hay que tocar el frontmatter a mano, fuera del write path y sin que la
  bitácora registre el cambio de título.
- **Propuesta:** `vault_move --title "<nuevo>"` (o una tool `vault_rename`)
  que mueva, reescriba backlinks y actualice el `title:` en la misma
  transacción, con entrada de bitácora.

### H-N3 — `vault_code_relation` escribe una nota que no cumple el contrato
- **Evidencia:** `vault_code_relation` crea `11_Code/rea/code-map.md` con
  frontmatter de cuatro campos (`title`, `project`, `type`, `updatedAt`).
  El audit la cuenta con seis bloqueos: `missing_id`, `missing_created`,
  `missing_status`, `missing_agent`, `missing_cia` y `missing_tags`.
- **Por qué importa:** la tool escribe una nota y esa nota es deudora. Hubo que
  completarla aparte con `vault_frontmatter_completar` (que es el dueño
  correcto y existe).
- **Propuesta:** que `vault_code_relation` use `vault_frontmatter_completar`
  (o su núcleo) antes de escribir el mapa.

### H-N4 — `vault_merge --action dedup` no se puede dirigir y conserva la nota peor
- **Evidencia:** en `rea`, `--action dedup --dry-run` propone 9 fusiones:
  conserva `20_Quarantine/unclassified/documentacion-oficial-de-rea-reatools.md`
  (cuya cuerpo dice literalmente «Ver el cuerpo de la nota original») y borra
  `12_Bibliography/web/...` (que sí tiene el resumen real); y propone borrar
  cinco esqueletos más `18_Bugs/rea-esqueleto.md`, `21_QA/rea-esqueleto.md` y
  `08_Runbooks/maintenance/rea-mutacion-de-reverse-tools-con-stryker.md`,
  que **no** son duplicados sino notas de secciones distintas.
- **Por qué importa:** el merge automático no sabe distinguir «dos rutas de la
  misma referencia» de «dos secciones que comparten nombre», y su criterio de
  conservación no es el del contenido.
- **Propuesta:** `--dedup-pare A B` para un par concreto, y que nunca fusione
  notas de secciones distintas salvo que el título coincida literalmente.

### H-N8 — AP-31 cuenta como arista tipada una nota borrada
- **Evidencia:** antes de la curación, `graph-enriched.json` traía
  `total_edges: 569`, `typed_edges: 1` y `predicate_counts: {"wiki_link": 568}`:
  el único «tipado» era la arista `deleted_node`.
- **Por qué importa:** el ratio de AP-31 (y los 5 puntos de penalización) se
  miden con un numerador que incluye aristas que no son relaciones.
- **Propuesta:** que AP-31 cuente solo predicados de relación
  (`imports`, `depends_on`, `implements`, …) y excluya `deleted_node`.

### H-N5 — Dos tools, dos vocabularios de tags
- **Evidencia:** `vault_write` normaliza `not_run` a `not-run`; las notas
  creadas por `vault_test_save` llevan `not_run`. En `rea` hubo que unificar
  con `vault_tags --rename not_run not-run` (2 notas).
- **Propuesta:** que `vault_test_save` (y las demás tools de save) apliquen la
  misma normalización antes de escribir.

### H-N6 — No se puede actualizar el frontmatter de una nota de dos líneas
- **Evidencia:** `vault_write` sin `--content` conserva el cuerpo, pero rechaza
  la escritura con `content_too_short` («only 2 real line(s) (need ≥3)») en
  las cinco notas de `07_Knowledge/concepts` de `rea`, que son un H1 y un
  párrafo. Para ponerles tags hubo que **enriquecerlas** (separar la
  verificación en su propia sección).
- **Por qué importa:** el guard de AP-11 es correcto al crear, pero al
  *actualizar* el frontmatter de una nota existente bloquea la mejora y obliga
  a tocar el cuerpo.
- **Propuesta:** al actualizar una nota existente, el mínimo de líneas reales
  no debería voltar a comprobar el cuerpo que no se está cambiando.

### H-N7 — `vault_tags --suggest` no sugiere nada
- **Evidencia:** para las seis notas sin tags de `rea`, `--suggest` devolvió
  `suggestions: []` en los seis casos.
- **Propuesta:** que `vault_tags --suggest` proponga los tags canónicos de la
  categoría y los del proyecto, como hace `--propose-topics` con `topic:`.

### H-N9 — Dos medidas de los enlaces ambiguos
- **Evidencia:** durante la curación, `vault_graph` contó 18 enlaces ambiguos,
  luego 6, luego 0; `vault_audit` contó 1, luego 6, luego 0. Los dos
  cuentan «dos notas con el mismo nombre», con criterios distintos (el grafo
  no propone `suggest`; el audit sí).
- **Propuesta:** un único detector, con `suggest` en ambos lados.

### H-N10 — `vault_delete` no reescribe los enlaces entrantes
- **Evidencia:** su `--dry-run` lista `inbound_links:
  ["20_Quarantine/index.md", "20_Quarantine/unclassified/index.md"]` de la nota
  que va a borrar; los índices se regeneran, pero un enlace `[[nombre]]` en
  el cuerpo de otra nota queda apuntando a un nombre que ya no existe.
- **Propuesta:** `vault_delete` debería reescribir los enlaces entrantes igual
  que `vault_move` (onegarse a borrar si no puede).

### H-N11 — AP-79 se mide, pero no se impone al escribir
- **Evidencia:** `vault_audit` mide la nota escalonada (`notesDepth`: 107 notas
  comprobadas) y ninguna puerta de escritura exige la entrada, `## Contexto`,
  `## Detalle` ni `## Fuentes`. `vault_write` solo exige ≥3 líneas reales.
- **Propuesta:** que `vault_write --shape` sea el camino por defecto para
  notas de artículo y que su `shape_review` sea bloqueante cuando la forma
  pedida no se cumple.

---

## 3. Cómo implementar el onboarding (H-O)

Lo que la prueba real dejó medido sobre el vault `rea`:

### H-O1 — La cobertura del onboarding es del 0,25 % del código
- **Evidencia:** `src/` tiene 5.436 ficheros de código y 65 directorios de
  primer nivel; el vault tiene **27** notas en `11_Code/rea`, de las que 7
  corresponden a módulos de primer nivel (`kernel`, `ports`, `contracts`,
  `composition`, `createServer.ts`, `javascriptAnalysisWorkerProcess.ts`,
  `rea.mjs`). `bridge/` (28 ficheros), `scripts/` (528), `native/` y
  `website/` (17) no tienen ninguna nota.
- **Lectura:** el onboarding no se propone cubrir el repo: propone *declarar
  el hueco*. Eso está bien, pero el sobre debe decirlo: hoy el vault parece
  documentado y no lo está.

### H-O2 — Más de la mitad de las notas de código documentan tests
- **Evidencia:** 14 de las 27 notas de `11_Code/rea` documentan ficheros
  `*.test.ts` (`adbdeviceanalysisservicetest.md`, `analysisviewservicetest.md`,
  …, `webnetworkcaptureservicetest.md`). El estándar ya no lo hace desde
  `7053e28c` (P1 del plan), pero **el vault existente no se migra**.
- **Por qué importa:** esas notas compiten por los cupos de `--max-modules` y
  displaced la decisión sobre qué módulo entra. Además, un consumidor que lea
  el vault cree que `AdbDeviceAnalysisService.test` es un servicio.

### H-O4 — El vault recién onboardeado nace bloqueado por AP-31
- **Evidencia:** el grafo de `rea` al nacer traía `total_edges: 569`,
  `typed_edges: 1` (ratio 0,002). AP-31 penaliza por debajo del 10 %.
- **Por qué importa:** el estándar produce un vault que no puede pasar su
  propia puerta sin que un agente declare ~60 relaciones a mano. En `rea` se
  declararon 6 relaciones `imports` verificadas contra el repo y 1
  `depends_on` entre notas: ratio 0,013, y el bloqueo sigue.
- **Propuesta:** dos cosas distintas, y las dos son reales: (a) que el
  onboarding declare al menos las relaciones de módulo que puede leer del
  repo (`src/kernel` → `src/ports` → `src/composition` se lee del árbol de
  imports); (b) que AP-31 mida lo que AP-31 quiere medir (H-N8) y reconozca
  que un vault de navegación no tiene por qué tener grafo semántico.

### H-O5 — Las notas del onboarding son huecos declarados, no contenido
- **Evidencia:** AP-79 sobre `rea`: 107 notas comprobadas, 96 en nivel 1
  (solo entrada), 5 en nivel 2, **0** en nivel 3 (con `## Fuentes`). 13 notas
  de `11_Code` llevan `_Pendiente: el propósito del módulo…`.
- **Lectura:** es coherente con AP-45 (un `_Pendiente_` no cuenta como
  cobertura) y con `skipped_no_evidence`. Pero la nota *parece* documentada:
  el título dice «Módulo X del proyecto rea» y el cuerpo no dice nada.

### H-O8 — No hay migración de lo ya escrito
- **Evidencia:** P1 (tests fuera de los cupos), P4 (código de sección en el
  título) y la detección de 0 bytes son cambios de **escritura nueva**: no
  reescriben las notas de un vault existente. `rea` conserva 14 notas de test
  y 7 esqueletos con el título viejo hasta que alguien los cura a mano.
- **Propuesta:** una tool de migración (`vault_upgrade_notes` o similar) que
  aplique a un vault existente los cambios de formato que el estándar ya
  adoptó, con `--dry-run` y bitácora.

---

## 4. Limites de cómo escribir texto (H-T)

### H-T1 — AP-11 y AP-79 piden cosas incompatibles
- **Evidencia:** AP-11 acepta una nota con 3 líneas reales; AP-79 penaliza
  (informativamente) cualquier nota sin entrada de 2 oraciones y 20 palabras
  más tres capas. La nota de `rea` «Ambitos de analisis: los dominios de src/»
  cumple AP-11 (2 líneas + H1) y falla AP-79.
- **Propuesta:** que el guard de escritura (AP-11) use el criterio de AP-79
  cuando la nota es de artículo: 3 líneas **de contenido**, no 3 líneas.

### H-T2 — No hay modo de reescribir con la forma escalonada
- **Evidencia:** `vault_write --shape` existe (resumen, informe, decisión,
  auditoría…) y devuelve `shape_review`, pero el esqueleto `Contexto / Detalle
  / Fuentes` no lo impone ninguna tool.
- **Propuesta:** un `--shape` por defecto para cada sección, con la forma
  escalonada como plantilla.

### H-T3 — El texto que produce el onboarding es un muro
- **Evidencia:** las notas de `rea` escritas por el onboarding son un H1 y un
  párrafo largo. Para poderles poner tags hubo que separarlas en secciones
  (H-N6); para pasarlas de nivel 1 a nivel 2 de AP-79 hay que escribir de
  nuevo.
- **Propuesta:** que `_onboard_esqueleto` y las notas de módulo se escriban ya
  en la forma escalonada (con la sección de verificación separada), que es lo
  que la prueba de curación hizo a mano.

---

## 5. Limites del grafo del vault (H-G)

### H-G1 — El umbral de AP-31 es inalcanzable con lo que el onboarding escribe
- **Evidencia:** `rea` tiene 710 aristas y 9 tipadas (0,013) tras declarar 6
  relaciones `imports` verificadas y 1 `depends_on`. Para llegar al 10 % harían
  falta ~71 relaciones tipadas.
- **Lectura:** es deuda **genuina** del vault, no un defecto de la medida: `rea`
  es un vault de navegación, con casi todas sus aristas siendo wikilinks
  legítimos. Pero mientras AP-31 sea la única medida de «grafo vivo», el
  estándar se contradice: su propio onboarding no produce el grafo que AP-31
  mide.

### H-G2 — `vault_graph --typed` reescribe el grafo entero en cada llamada
- **Evidencia:** cada llamada regenera `99_Index/graph-enriched.json` con sus
  710 aristas (7 KB → ~700 KB con las aristas). Con 177 notas y un vault que
  cambia a menudo, es trabajo O(n) por cada mutación.

### H-G3 — `deleted_node` cuenta como tipada
- (H-N8.)

### H-G4 — Los nombres duplicados fabrican ambigüedad
- **Evidencia:** siete ficheros `rea-esqueleto.md` (uno por sección) produjeron
  **18** enlaces ambiguos en `99_Index/tag-index.md`; con el código de sección en
  el nombre de fichero, 0.
- **Lectura:** la ambigüedad es un efecto de la convención de nombres, no del
  grafo. P4 (el título con código de sección) no basta: el **nombre de
  fichero** también tiene que ser único, y el onboarding actual no lo garantiza
  cuando `--esqueleto` escribe en varias secciones.

### H-G5 — Quedan notas borradas en el grafo
- **Evidencia:** `orphanNotes: 2` y `deletedNodes: 2` en `graph-enriched.json`
  de `rea` tras la curación (la duplicada de bibliografía y el esqueleto
  eliminado de `14_Requirements`).

---

## 6. Salud del vault `rea` (S)

| Métrica | Antes (2026-12-08, 08:39) | Después (2026-12-08, 08:56) |
|---|---|---|
| `healthScore` | 70 | **95** |
| `healthIndex` | 91 | **98** |
| Bloqueos | 4 | **1** (`ap31`) |
| `missing_tags` (AP-26) | 6 | **0** |
| `canonical_shadow` (AP-17) | 4 | **0** |
| `ambiguous_links` (AP-21) | 1 | **0** |
| `ap31` (AP-31) | 5 | 5 (deuda genuina, ver H-G1) |
| Huérfanas | 0 | 0 |
| Enlaces rotos | 0 | 0 |
| Ficheros de 0 bytes | 0 | 0 |
| Notas sin contrato | 0 | 0 |
| Estructura / conectividad / metadatos | 73 / 94 / 91 | **100 / 100 / 100** |
| Contenido / ciclo de vida | 100 / 100 | 100 / 100 |
| Grafo | 90 | 90 (tope por AP-31) |
| Notas sin lead (AP-79, informativo) | — | 3 |

**Lo que se hizo en la curación** (todo por tool, con bitácora): tags de 6 notas
verificadas por su contenido; duplicado de bibliografía eliminado con SP-01
(`ba0270ee`); 6 notas renombradas (par Stryker, par npm build/prebuild,
esqueletos) y 5 esqueletos más, con el código de sección en el título; 6
relaciones `imports` declaradas leyendo el repo (`src/composition` →
`src/ports`/`src/kernel`/`src/contracts`, `src/server/createServer.ts` →
`src/composition`/`src/contracts`, `javascriptAnalysisWorkerProcess.ts` →
`src/kernel`); 1 relación `depends_on` (test → runbook); vocabulario
`not_run`→`not-run` unificado; `code-map.md` completado por su dueño; índices
y grafo regenerados.

**Respaldo:** `vault-2026-12-08-084041-antes-p6-curacion` (merkle
`ec5814e2`), con las eliminaciones recuperables por `vault_undo`.

---

## 7. Lo que este documento NO afirma

- No afirma que el repo `rea` tenga errores funcionales: no se ejecutó su suite
  (el repo del consumidor es de solo lectura) ni sus 253 verificaciones.
- No afirma que las 14 notas de test sean un bug del repo `rea`: son un efecto
  del onboarding (H-O2), ya corregido en el estándar pero no migrado.
- No propone cambiar el umbral de AP-31 sin evidencia de lo que mide: H-G1
  describe el conflicto; la decisión es del responsable.

## 8. Propuestas priorizadas (estado tras la decisión del responsable)

El 2026-12-08 el responsable eligió el **lote de bajo riesgo** (P2, P4, P6, P8,
P10) y, para AP-31, **corregir la medida y declarar la deuda**. Eso es lo que
está hecho:

| P | Propuesta | Cierra | Estado |
|---|---|---|---|
| 2 | `vault_code_relation` completa el contrato de la nota que escribe | H-N3 | **Hecha** — `scripts/vault_code_relation.py` pone el bloque base del núcleo y conserva `id`/`createdAt`/`tags` al regenerar el mapa (`tests/test_code_relation_contrato.py`) |
| 4 | `vault_tags --audit` mide con el parser real y declara el desfase del registro | H-N1, H-N7 | **Hecha** — la audit escanea las notas y publica `registry_stale`/`registry_drift`; test que la contrasta con `vault_audit` (`tests/test_tags_audit_misma_medida.py`) |
| 6 | Actualizar el frontmatter no vuelve a exigir ≥3 líneas reales del cuerpo | H-N6 | **Hecha** — `vault_write` solo mide el cuerpo que escribe (`tests/test_write_actualizar_frontmatter.py`); el MCP ya lo hacía (H-N13) |
| 8 | Unificar la normalización de tags entre las tools de save | H-N5 | **Hecha** — `vault_test_save`, `vault_runbook_save`, `vault_bug_save` y `vault_qa_save` resuelven el vocabulario con el dueño (`tests/test_tags_vocabulario_unico.py`) |
| 10 | AP-11 y AP-79 con el mismo criterio de contenido real | H-T1 | **Hecha** — el criterio ya tenía un dueño (`vault.kernel.contenido`); ahora está blindado con un test y escrito en las dos normas (`tests/test_contenido_real_un_dueno.py`) |
| 3 | AP-31: el numerador del ratio son las aristas de relación | H-N8, H-G3 | **Hecha** — corregida la medida (`deleted_node` y `wiki_link` ya no cuentan; `tests/test_ap31_tipadas_son_relaciones.py`) **y** el onboarding ya contribute las relaciones: registra en `11_Code/.code-index.json` los módulos que documenta y los imports reales que existen entre ellos, declara `owns` en el registro de entidades y regenera el grafo enriquecido (`tests/test_onboard_lectura_del_repo.py`). La deuda que queda (alcanzar el 10 % en `rea`) es del vault, no del estándar |
| 1 | `vault_move --title`: mover + cambiar el título + bitácora | H-N2 | **Hecha** — `vault_move --from NOTA [--to NOTA] --title TÍTULO`: cambia `title:` y, solo si coincidía, el H1; refresca `updatedAt`, grafo e índice de búsqueda y deja fila `curated` en el change-log (`tests/test_move_titulo.py`) |
| 5 | `vault_merge --dedup-pare A B` | H-N4 | **Hecha** — `--action dedup-pare --pare A B [--keep A\|B] [--force]`: fusiona por secciones `##`, une `tags` y `relations:`, aborta con informe si una sección choca y borra el perdedor reescribiendo sus enlaces (`tests/test_merge_dedup_pare.py`) |
| 7 | Migración de los vaults ya escritos al formato vigente | H-O2, H-O8 | **Hecha (parcial)** — `vault_standard_upgrade --upgrade-notes` retitula los esqueletos viejos (`"<project> - Esqueleto de <Sección>"` → `"<project> - Esqueleto - <Folder>"`) por el dueño del título; las notas de 0 bytes se nombran y no se reescriben (`tests/test_upgrade_notes_esqueleto.py`). El resto de la migración (P13–P16) sigue pendiente |
| 9 | `vault_delete` reescribe enlaces entrantes | H-N10 | **Hecha** — `--rewrite-links [--to DESTINO]`: con destino reapuntan los enlaces, sin él se desenlazan conservando el texto visible; los ambiguos no se tocan y se nombran en `rewrite_ambiguous` (`tests/test_delete_reescribe_enlaces.py`) |

> **Dónde vive cada cosa.** El reescritor de enlaces es **uno** (`vault_lib`),
> y `vault_move` y `vault_delete` lo consumen: dos copias habrían divergido. La
> migración de títulos vive en `vault_move` —el título es de Autoría— y
> `vault_standard_upgrade` la delega por subproceso, para no cruzar contextos.

### Propuestas de la iteración 2 (2026-12-09)

El responsable decidió **anotar y seguir** con el defecto de los jobs de CI
(H-C3); el resto queda pendiente de su OK:

| P | Propuesta | Cierra | Estado |
|---|---|---|---|
| 12 | El onboarding lee el workflow por estructura: `on:` da los disparadores y `jobs:` da los jobs | H-C3 | **Hecha** — el lector vive en el núcleo (`vault.kernel.features_y_flujos.disparadores_y_jobs_de_workflow`) y separa lo que un patrón mezclaba: los disparadores ya no salían como jobs, y `workflow_run`/`workflow_call` por fin se declaran (`tests/test_onboard_lectura_del_repo.py`) |
| 13 | El envelope declara `sources_not_read[]` | H-O10 | **Hecha** — `sources_not_read` nombra cada fuente no leída con `path`, `kind`, `files` y `reason`; solo se declara lo que existe en el repo (`tests/test_onboard_lectura_del_repo.py`) |
| 14 | `AGENTS.md`/`CLAUDE.md` del repo como fuente de requisitos, con cita | H-O11 | **Hecha** — las reglas normativas del repo llegan como requisitos de tipo `constraint` con su cita (`AGENTS.md — párrafo N`), y **los escribe su dueño** (`vault_requirement_save`): la nota nace con `req_id`/`project` válidos y `leer_requisitos_de_dominio()` no la marca inválida (H-O15) (`tests/test_onboard_lectura_del_repo.py`) |
| 15 | `docs/development/` y `docs/reference/` como decisiones y límites del repo | H-O13 | **Hecha** — la documentación del repo llega como conocimiento con su fuente: H1, lead, `## Contexto`, `## Detalle` y `## Fuentes` con el camino del documento. El resumen copia lo que el documento dice (sus títulos y su prosa), no una paráfrasis inventada (`tests/test_onboard_lectura_del_repo.py`) |
| 16 | `nota_escalonada` deriva `## Fuentes`, o AP-79 mide un campo | H-T4 | **Hecha** — la capa `## Fuentes` la compone el núcleo (`nota_escalonada(fuentes=…)`) y la ponen las tools que escriben desde una fuente: el onboarding (README, el fichero de código, el workflow, los docs del repo), `vault_code_module` y `vault_requirement_save`. La nota del repo llega al nivel 3 que `profundidad_de_nota` mide (`tests/test_onboard_lectura_del_repo.py`) |

**La deuda de AP-31 queda declarada, no forzada.** Con la medida corregida, el
vault `rea` tiene 7 aristas tipadas de 710 (ratio 0,010) y sigue bloqueado:
el umbral del 10 % pide ~71 relaciones semánticas, y `rea` es un vault de
navegación. Declarar 71 relaciones a mano para mover un número no es curar;
queda escrito en la norma AP-31 y en este documento. La parte que sí depende
del estándar —que el onboarding declare las relaciones que puede leer del
repo— sigue pendiente (P3, la mitad que no es la medida).
## 9. Iteración 2 (2026-12-09): lo que la curación no miró

La primera iteración preguntó «qué está mal en lo que hay». Esta preguntó
**«qué no llegó»**, contrastando el vault con el repo real, fichero a
fichero. Resultado: el vault de `rea` es **fiel** en lo que afirma (los 23
ficheros citados por sus notas de código existen, los comandos `npm run` que
cita existen) y **mudo** en lo que no recogió. Los cinco hallazgos de aquí
son de ese segundo tipo, y todos tienen la misma raíz: el onboarding lee
algunas fuentes del repo y no declara las que no lee.

### H-O10 — El envelope no declara las fuentes del repo que no leyó

- **Evidencia:** el envelope publica `skipped_no_evidence` (notas concretas que
  no se escribieron), `omitidas_por_politica`, `sections_left_empty_by_design`
  y `degraded` (pasos que fallaron). Ninguno dice qué fuentes del repo no se
  abrieron. En `rea` eso son, sin declarar: `AGENTS.md` (13.985 B),
  `SECURITY.md` (8.027 B), `CONTRIBUTING.md` (30.546 B), `docs/` (211 `.md`),
  `bridge/` (50 ficheros), `native/` (12), `licenses/` (24),
  `THIRD_PARTY_NOTICES.md` (28.498 B) y `CHANGELOG.md` (583.761 B) como
  historial.
- **Por qué importa:** F12 dice «nada se omite en silencio». Hoy se declara lo
  excluido *dentro de lo que se escaneó* (los tests, los directorios de test,
  P1) y no lo excluido *por no haberlo mirado*. Un vault recién onboardeado
  parece completo y no dice que no ha visto el 60 % de las fuentes de su
  proyecto.
- **Propuesta:** que el envelope declare `sources_not_read[]` con la ruta y el
  motivo, y que la nota de overview lo diga también: un hueco nombrado
  dirige el siguiente trabajo.

### H-O11 — La autoridad del repo no llega al vault

- **Evidencia:** el `AGENTS.md` de `rea` declara **10 reglas obligatorias**:
  Ghidra usa bases efímeras y no modifica bytes ni controla GUI, IDA es de
  solo lectura, `npx rea-agents setup` es la ruta de onboarding que no puede
  romperse, los cambios de configuración son aditivos e idempotentes con
  respaldo, cada interpretación y recurso tiene un dueño, la prueba de
  propiedad va separada de la validez, los JSON Schemas se validan tras la
  conversión, las claves de caché cubren las entradas que afectan al
  resultado, `docs/public/product-catalog.json` y `skills/` son salidas
  ignoradas, y el diseño de tools sigue `docs/development/tool-design.md`.
  El vault tiene **4 requisitos, todos derivados del README**, y ninguno de
  estas reglas. `SECURITY.md` (8.027 B) tampoco se lee: `vault_onboard` no
  menciona ese fichero ni una vez (las tres apariciones de «SECURITY» son la
  palabra *security* en la detección de tipos de módulo).
- **Por qué importa:** el documento que un agente del repo lee primero es su
  fuente de autoridad. El vault declara el proyecto sin su autoridad: no sabe
  qué tiene derecho a hacer el producto ni qué rutas son canónicas.
- **Propuesta:** que `vault_onboard` recoja `AGENTS.md`/`CLAUDE.md` como fuente
  de requisitos, con la cita literal —el mismo mecanismo que ya usa con el
  README («Derivado del README: …»)—, y que una regla con «must» produzca un
  requisito con su cita, no una nota de contexto.

### H-O12 — El CHANGELOG se lee solo para fabricar un ADR que promete 3.078 líneas

- **Evidencia:** `vault_onboard` lee `CHANGELOG.md` en un único sitio
  (`scripts/vault_onboard.py:2603`, dentro del extractor de ADRs
  retroactivos). En `rea` eso produjo **ADR-007 — CHANGELOG.md (retroactivo)**:
  «Registro retroactivo del fichero `CHANGELOG.md` que el onboarding encontró
  en la raíz del proyecto rea, con 3078 líneas. Recoge su comienzo literal
  para que las decisiones que contiene se extraigan una a una como ADR».
  La nota promete 3.078 líneas y no extrae ninguna; el fichero tiene 584 KB.
- **Por qué importa:** una decisión cuya decisión es «este fichero» no es una
  decisión: ocupa una plaza y promete un trabajo que nadie hizo.
- **Propuesta:** que el `CHANGELOG.md` de la raíz sea una fuente de *historial*
  (04_Sessions o 19_Audits) y no de decisiones, y que si se usa para extraer
  ADR, se extraigan o no se afirme que se van a extraer.

### H-O13 — Cinco de las ocho «decisiones» del vault son mensajes de commit

- **Evidencia:** `03_Decisions` del vault tiene 9 notas: `ADR-001` (historia
  oculta de ramas, del onboarding), `ADR-002`…`ADR-006` (retroactivos de
  commits: «tally environment comparison report facts once (#17845)», «reuse
  native matching page selection (#17843)», «collect CI job timing facts in
  one pass (#17842)», «share skill manifest tool-count validation (#17840)»,
  «share managed unread inventory fields (#17838)») y `ADR-007` (el
  `CHANGELOG.md`). El propio texto lo admite: «El commit registra el cambio,
  pero el porqué de la decisión no está escrito en el proyecto».
  Enfrente, el repo **sí** documenta sus decisiones: `docs/development/`
  (7 documentos: `tool-design`, `testing`, `releasing`, `documentation`,
  `client-verification`, `artifact-formats`, `reconstruction-readiness`) y
  `docs/reference/` (7: `mcp-contracts`, `directory-identity`,
  `limits-and-recovery`, `rea-limit-inventory`, `supported-targets`,
  `target-failures`, `reconstruction-obligation-ledgers`).
- **Contraste medido:** de los 14 documentos de decisión y límite del repo,
  **0** están onboardeados (las 4 coincidencias que aparecen al buscar sus
  nombres son la palabra suelta en un índice o en otra nota). Y su contenido
  es justo lo que un vault necesita decir: «decrypting or otherwise recovering
  protected content is not [in contribution scope], and needs a maintainer
  decision first»; «its temporary-filesystem coverage verifies REA's
  configuration and applicability boundaries only; it does not establish that
  FreeBuff consumes the written registration or skill».
- **Propuesta:** que `docs/development/` y `docs/reference/` del repo se
  onboardeen como decisiones y límites (con cita), y que un mensaje de commit
  no se registre como decisión sino como *cambio* (04_Sessions o 13_Flows).

### H-C3 — El onboarding confunde los disparadores de un workflow con sus jobs

- **Evidencia (código):** `scripts/vault_onboard.py:251` usa
  `_RE_VAULT_ONBOARD_12 = re.compile('^\\s{2}([\\w-]+):\\s*$')` para «jobs»:
  captura **toda clave con dos espacios**, que en un workflow de GitHub son
  los hijos de `on:` (los disparadores) y los hijos de `jobs:` (los jobs), y no
  distingue unas de otras. Los jobs reales (cuatro espacios, bajo `jobs:`)
  no se ven. El regex de disparadores (`_RE_VAULT_ONBOARD_13`) solo conoce
  `push|pull_request|workflow_dispatch|schedule|release`: no incluye
  `workflow_run` ni `workflow_call`.
- **Evidencia (efecto en el vault):** 4 de las 5 notas de flujo de `rea`
  afirman una estructura del CI que no es la real:
  - `rea-ci.md`: publica como «jobs» `push`, `pull_request`, `schedule`,
    `workflow_dispatch`, `workflow_call`, `changes`, `static`, `static-deep`
    — cinco de los ocho son disparadores — y su lead dice «ejecuta 41 jobs»
    cuando el workflow tiene **36** (41 = 5 disparadores + 36 jobs).
  - `rea-codeql.md`: «6 jobs» (4 disparadores + 2 reales; el workflow tiene 2).
  - `rea-ci-full-pr.md`: «2 jobs» (1 + 1; tiene 1).
  - `rea-ci-timings.md`: «3 jobs» (2 + 1; tiene 1).
  - `rea-cache-retention.md`: «**Trigger:** — No detectados» cuando el
    workflow se dispara con `workflow_run`; y `rea-ci.md` no declara
    `workflow_call`.
- **Por qué importa:** el vault afirma un número de jobs que el repo desmiente,
  y como el parser «detecta» algo, el mecanismo que declara lo que falta
  (`falta=`) no se activa: la nota se da por completa.
- **Propuesta:** leer el workflow por estructura —`on:` da los disparadores,
  `jobs:` da los jobs— y no afirmar ningún número que no se haya leído. Es un
  cambio local a `_onboard_13_flows` (dos regex por un parser) con un test.

### H-T4 — La capa `## Fuentes` de la nota escalonada no la produce ninguna tool

- **Evidencia (código):** 56 usos de `nota_escalonada` (el generador de la
  forma escalonada: `vault_ai_decision`, `vault_bibliography_save`,
  `vault_bug_save`, `vault_code_module`, `vault_diagram_save`,
  `vault_env_save`, `vault_flow_save`…) y **ninguna** escribe `## Fuentes`: la
  única aparición de la cadena en todo el código es prosa de un mensaje del
  audit (`scripts/vault_audit.py:2885`: «`## Contexto, ## Detalle y ## Fuentes`
  cuando haya algo que decir»).
- **Evidencia (efecto):** en el vault `rea`, **0 de 166** notas tienen
  `## Fuentes`, y la profundidad lo confirma: `byLevel: {"0": 6, "1": 96,
  "2": 5, "3": 0}`. El nivel 3 de AP-79 es **inalcanzable por construcción**.
- **Por qué importa:** la norma define un techo y ninguna puerta de escritura
  permite alcanzarlo. `vault_write --shape` tampoco lo propone entre las
  formas. Una capa que nadie puede escribir no es una capa: es un techo
  fantasma, y quien lo ve concluye que el vault está lejos del máximo cuando
  en realidad no existe el camino.
- **Propuesta:** que `nota_escalonada` derive `## Fuentes` de lo que la nota
  ya cita (enlaces, rutas, commits), o que AP-79 mida «la fuente declarada»
  como un campo, no como una sección que nadie escribe.

### Lo que esta iteración NO encuentra

- Los **23** ficheros citados por las notas de `11_Code` existen en el repo.
- Los **comandos** `npm run …` y `verify:…` citados por las notas existen en
  `package.json` (253 scripts); tres falsos positivos de mi extracción
  corregidos.
- Los **workflows** citados por las notas de `13_Flows` existen (37 en el repo).
- El vault no inventa: su defecto es la profundidad y el silencio, no la
  invención.
---

## 10. Iteración 3 (2026-12-09): el descriptor que falta y el agujero que no era

### H-O14 — El descriptor del MCP del proyecto y sus skills no están onboardeados

- **Evidencia:** el repo publica `mcp.json` (`npx -y rea-agents@7.0.0 mcp`) y
  `server.json` (`io.github.morluto/rea`, versión 7.0.0, transporte `stdio`,
  `runtimeHint: npx`), más **17 skills de agente** en `.agents/skills/` y 9
  documentos de plugin en `.cursor-plugin/`. En el vault `rea` el descriptor no
  aparece y de las 17 skills se cita **1** (por el nombre de un fichero, en la
  nota de la curación manual).
- **Por qué importa:** el vault tiene un requisito entero sobre «integración con
  agentes vía MCP y CLI» (REQ-004) y una nota de concepto sobre «CLI y servidor
  MCP: un catálogo, dos superficies», pero **no tiene el descriptor** que
  define esa superficie: ni el nombre del servidor, ni la versión, ni el
  transporte, ni el comando de arranque. Una nota que describe la superficie sin
  su descriptor obliga a quien lee a buscarlo fuera del vault.
- **Propuesta:** que `vault_onboard` recoja `mcp.json`/`server.json` como
  entrada de la superficie MCP (el nombre del servidor, su versión y su
  comando), y que las skills del repo se declaren como lo que son: ficheros
  que el proyecto publica para los agentes, contadas en el envelope.

### H-C5 — Descartado: el 63 % de `src/` «sin test» no es un agujero

- **Medida (y por qué se descartó):** por convención de nombre, 1.290 de 3.518
  ficheros de producción de `src/` tienen su `.test.ts` y 2.228 (63 %) no: el
  peor es `src/ports` (96 % sin test por convención). La cifra parece un
  agujero y no lo es: `src/ports/AnalysisProvider.ts` no tiene
  `AnalysisProvider.test.ts`, pero **240** ficheros de test lo mencionan;
  `src/process/ProcessOwnership.ts`, 197; `src/ghidra/GhidraClient.ts`, 22.
  El repo prueba **por comportamiento** (aceptación, proceso, frontera,
  propiedad), no por convención de nombre.
- **Por qué lo anoto igual:** es la clase de error que este informe quiere
  evitar —una cifra que parece una laguna y que se desarma al comprobarla— y
  además explica por qué el vault `15_Tests` documenta **fronteras**
  (aceptación, proceso, MCP, dominio) y no ficheros: porque en `rea` el test
  no tiene nombre de módulo. El onboarding no puede derivar cobertura por
  nombre, y el vault no debe fingir que sí.

---

### La validacion del lote 2 contra el repo real (`rea`)

Onboard completo de `rea` con el toolkit del lote 2 (2026-12-10):

- **Workflows:** las cinco notas declaran sus disparadores por estructura;
  `ci.yml` declara `pull_request, push, schedule, workflow_call,
  workflow_dispatch` y `cache-retention.yml` declara `workflow_run` —los dos
  que el patron no conocia. Ningun disparador sale como job.
- **Requisitos:** 12 reglas normativas del `AGENTS.md`, todas de tipo
  `constraint` y con su cita; **cero inválidas** (H-O15 era el bloqueo).
- **Documentacion:** 16 notas de conocimiento citan un documento de
  `docs/development/` o `docs/reference/`.
- **Relaciones:** 20 modulos registrados y 10 relaciones `imports` reales en
  `.code-index.json`; 20 declaraciones de `owns` en el registro de entidades.
- **Lo no leido:** el envelope nombra `SECURITY.md`, `CHANGELOG.md`, los 50
  documentos de `docs/` que no se onboardearon, los 50 ficheros de `bridge/`
  y las 24 licencias.

### La aplicacion al vault real (`.vault-master/rea`, 2026-12-11)

Respaldo previo: `vault-2026-12-11-065510-antes-lote2-2026-12-11` (177 notas,
merkle `f0462eb8`). Resultado del re-onboarding idempotente: **41 notas
creadas, 17 fusionadas, 20 intactas**; cero degradaciones.

El estado que queda, con el criterio del audit (AP-44: quien manda a quien lo
va a usar):

- **healthScore: 89** (antes 95). La baja no es rotura: el vault tiene
  contenido nuevo sin enriquecer y el audit lo lista como trabajo.
- **`notIntegrated`: 13** — los doce requisitos nuevos y la ficha de un
  modulo nadie los enlaza todavia. La curacion siguiente enlaza cada
  requisito desde el overview y los documentos de `docs/`.
- **`cn04NoTitle`: 9** — siete esqueletos derivados de la curacion manual mas
  dos artefactos derivados: `11_Code/rea/code-map.md` (preexistente) y
  `06_Diagrams/entity/rea-erd.md` (**nuevo**: lo estrena P3 con el registro
  de entidades).
- **`notesWithoutLead`: 4** — los dos derivados de arriba y dos registros de
  la curacion manual.
- **`orphans`: 2 y `canonicalShadow`: 1** — los dos runbooks que el paso 08
  creo (`npm run build` / `npm run prebuild`) se hacen sombra: el titulo
  generico de un runbook de script es una clase de defecto que el paso 08
  deberia nombrar mejor.
- **Ratio AP-31: 4,3 %** (37 aristas tipadas de 862: `owns` 20, `imports` 16,
  `depends_on` 1). Antes era 1,0 % (7 de 710). El umbral del 10 % sigue lejos
  y sigue siendo deuda del vault, no del estandar.
- **`emptyFiles`: 0 - `brokenLinks`: 0 - `ambiguousLinks`: 0 -
  `missingContract`: 0** — el vault no quedo roto.

### H-O17 — Los derivados del grafo nacen sin titulo y sin entrada

- **Evidencia:** `vault_relation_add` genera `06_Diagrams/entity/<proyecto>-erd.md`
  y `vault_code_relation` genera `11_Code/<proyecto>/code-map.md` sin
  frontmatter de contrato (sin `title:`) y sin entrada autosuficiente. El
  audit los lista en CN-04 y AP-79.
- **Por que importa:** son artefactos derivados que crecen con el vault, y su
  titular dice "sin titulo". Un indice de navegacion que muestra "sin titulo"
  enlaza a nada.
- **Propuesta:** que cada generador escriba su derivado con el bloque de
  contrato del nucleo y una entrada de una linea (que es lo que ya hace
  `vault_section_index` con sus indices).

### Remap de arquitectura del repo (archify, 2026-12-11)

Analisis estatico de los 852 ficheros de produccion (905 excluidos por rol:
generados y tests; el analisis no mide el parque de pruebas). Resultado: 485
hallazgos — **0 de nivel error**, 192 de advertencia, 293 informativos — y tres
liderazgos, todos **deuda ya declarada** en los registros del repo:

1. **Ciclo de modulos `gobernanza -> indices -> grafo -> gobernanza`.** Son los
   adaptadores de DI que `PRESUPUESTO_DE_CRUCES` ya declara permanentes (cablear
   el dominio de otro contexto es su oficio) y los cruces `auditoria_runtime ->
   vault/indices` que el estudio de indices tiene en estudio. No es deuda nueva.
2. **`auditar_runtime`: complejidad ciclomatica 165 sobre 616 lineas.** Es la
   funcion larga congelada de `arch-baseline.json` (616) y el audit que las
   doce fases de sanacion invocan.
3. **`vault/kernel/patrones_diseno.py`: 2503 lineas** con fan-in 14 (83 ficheros
   la leen). Concentracion conocida del nucleo.

El analisis interactivo queda en disco, no en git:
`<repo>/.archify/code-analysis-voa-20261211/analysis/repo.analysis.html`.
Lo que el remap aporta al plan: **ninguna deuda nueva**; los tres liderazgos
confirman, con una herramienta independiente, los registros que ya gobiernan el
repo (baseline de funciones largas que solo encoge, presupuesto de cruces por
par de contextos, `DEUDA_DECLARADA`).


## 11. Iteración 4 (2026-12-10): el runtime que compila mal un f-string

### H-O16 — En Python 3.14.3, un f-string puede compilarse mal y caer en el campo equivocado

- **Evidencia:** al escribir el resumen de los documentos del repo (P15) el
  onboarding falló con `NameError: name 'secciones_md' is not defined`, sin
  que ese nombre estuviera mal escrito. Aislado en un fichero de seis líneas:
  un f-string **triple** con un subscript de comillas **simples**
  (`datos['clave']`) y, en otro campo, un literal de comillas **dobles**
  (`or "uno"`) hace que el campo siguiente reciba un nombre equivocado.
- **Por qué lo anoto:** no es un defecto de `rea` ni del estándar, es del
  runtime que ejecuta el toolkit, y por eso es más peligroso: no se ve al
  leer el código y estalla en producción. El bytecode generado lleva un
  `COPY 1` que hace underflow de pila. Con comillas dobles en el subscript
  (`datos["clave"]`) no falla: el patrón que rompe es el de comillas simples.
- **Qué se hace:** el código affected saca los valores a variables antes del
  f-string, y `tests/test_fstrings_seguros.py` busca el patrón en todo el
  repo con AST, para que nadie lo reintroduzca. Hoy el repo tiene **0**
  sitios con ese patrón.

