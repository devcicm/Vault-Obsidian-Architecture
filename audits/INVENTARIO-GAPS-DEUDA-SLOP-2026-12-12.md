# Inventario de gaps, deuda, candidatos y slop — 2026-12-12

**Qué es esto.** Barrido del estado actual del estándar (`main` @ `f9da9cf6`) con
las herramientas del propio estándar y con tres agentes de lectura independiente
en paralelo. Todo lo que sigue está **medido**; donde una cifra no se pudo
medir, se dice.

**Fuentes de la medición**

| Fuente | Qué dio |
|---|---|
| `vault_toolkit_audit --todo` (731 s) | 132 tools: **129 OK, 0 defectos, 0 deuda nueva**, 3 no verificables |
| `vault_blueprint --check --strict` | `declared_debt`: 33 entradas, **0 pendientes**, 33 saldadas |
| `vault_arch --check` | 28 cruces (21 pares presupuestados), 92 funciones largas, 0 nuevas, 0 crecidas |
| `vault_criterios` · `vault_fuente_unica` | 2 copias de criterio con dueño (AP-57); 0 conflictos de fuente única |
| `vault_clones` · `vault_recursos` | **0 clones**, 0 arrastre entre contextos, 17 importadores opacos |
| `vault_audit` (sandbox) | 0/100 de salud, pero el sandbox está lleno de fixtures de test: no mide el estándar |
| 3 agentes (deuda / slop / gaps) | 54 definiciones muertas, 185 imports muertos, 12 gaps verificados |

---

## 1. DEUDA

### 1.1 El registro de deuda está limpio

`DEUDA_DECLARADA` tiene 33 entradas y **0 pendientes**: las 33 están `saldada`, con
101 sostenedores (tests) verificados uno a uno en disco, ninguna cita rota y
ninguna entrada vencida. El registro no tiene `vence_en`: su mecanismo es la
versión que la cierra (`saldada_en`).

**Consecuencia que hay que decir:** el registro **no es el inventario de lo que
queda por pagar**. La deuda viva vive en las baselines.

### 1.2 La deuda viva: 773 entradas congeladas

Medida por el propio repo (`vault_metricas._deuda_viva_baselines()` = 682,
descontando 1 fantasma) más las 92 funciones largas que ese contador **no**
incluye.

| Baseline | Importe | Objetivo | Plazo | Revisión | Norma |
|---|---|---|---|---|---|
| `silencio` | **120 sitios** | ≤ 0 | 2027-06-30 | 2027-03-06 | AP-37 / RDD-23 |
| `tests_higiene` | **488 entradas** (487 vivas) | ≤ 432 | 2027-03-31 | **2027-01-01 (20 d)** | AP-69 |
| `arch` cruces | 28 cruces / 62 sitios | ≤ 30 (ya cumplido) | 2027-03-31 | 2027-03-10 | AP-49 |
| `arch` funciones largas | **92 funciones / 21.355 líneas** | **sin objetivo** | — | — | — |
| `rutas` | 21 sitios | ≤ 20 | 2027-06-30 | 2027-03-03 | v41.21 / AP-62 |
| `blame` | 19 sitios | ≤ 20 | 2027-03-31 | 2027-03-05 | AP-51 |
| `kernel` | 4 sitios | ≤ 2 | 2027-03-31 | 2027-01-07 | AP-59 |
| `criterios` | 2 copias | ≤ 6 | 2027-03-31 | 2027-01-20 | AP-57 |

**Ninguna baseline ha vencido su plazo.** Cuatro están por encima de su
objetivo (`silencio` 120/0, `tests_higiene` 488/432, `kernel` 4/2, `rutas` 21/20) y
todas están en estado `en_plazo`.

### 1.3 Dos deudas que ningún contador publica

- **El puente `scripts/`**: 41.109 líneas de lógica del toolkit todavía en
  `scripts/`, **sin baseline, sin objetivo y sin mecanismo que la haga
  encoger** (ADR-0002, transitorio).
- **Las 92 funciones largas**: congeladas sin `objetivo` que las mida, y por
  tanto fuera del conteo de `deuda_viva_baselines`.

### 1.4 Deuda ya pagada que sigue ocupando sitio

| Qué | Importe | Acción |
|---|---|---|
| `tests-higiene-baseline.json:128` — fantasma de `test_vault_gate.py` | 1 entrada | **retirable** con `--freeze` (la medida ya da 487 < 488) |
| `clones-baseline.json:4` — 4 motivos de clones ya pagados | 4 entradas | retirables con sus sitios (el guard no los marca) |
| `error-contract-baseline.json:6` — esquema v1 | 1 bloque | **no tocar**: registro histórico declarado |
| `criterios-baseline.json:14` — salida registrada | 3 entradas | **no tocar**: memoria declarada |
| `blame-baseline.json:83` — esquema v1 | 1 bloque | **no tocar** |

### 1.5 Ruido que miente

- `ciclos-baseline.json:11` dice *"tres restantes"* cuando la medida da **0**.
- `arch-baseline.json:53` y `:60` dicen *"Medido: 37 cruces"* y *"Medido: 8"*; hoy
  son **28** y **0**, y sus `tamano` (30 y 4) ya están cumplidos por debajo.

### 1.6 Lo que no es deuda

- `field-compat-baseline.json` (132 tools / 1.554 campos): declara en su propio
  campo que **no es deuda**; el contador lo excluye bien.
- Las 12 normas `recommended` (PAT-1..PAT-12): la regla 5 las admite; significan
  "patrón a seguir", no "check".

---

## 2. SLOP

**Lo que está limpio, medido:** 0 clones (387 módulos / 3.757 funciones
escaneados), 0 arrastre entre contextos, 0 defectos en las 132 tools,
`vault_doc_staleness --check --strict` verde (7/7 derivados), `vault_doc_sync
--check --strict` verde (132 tools, 37 grupos, 0 problemas), 0 docs vivos sin
cabecera `propiedad:`, 0 ADR sin `Responsable:` y **0 TODO/FIXME/XXX/HACK de
deuda viva** (las 63 marcas son detectores, reglas de borrado, scaffolds de test
o texto).

### 2.1 Lo que sí sobra

| # | Qué | Dónde | Tamaño | Acción | ¿Sin OK? |
|---|---|---|---|---|---|
| S-1 | **54 definiciones muertas** (funciones, clases, constantes) | 25 ficheros (tabla completa en el informe del agente) | **189 LOC** | borrar + norma/guard/test (regla 4) | **no** |
| S-2 | **41 imports stdlib/typing muertos** | `scripts/`, `vault/` | 41 líneas | borrar la línea | **sí** |
| S-3 | **~130 imports internos muertos** (aristas falsas) | ídem, menos 11 re-exports declarados | ~130 líneas | borrar el nombre del import | **no** (mide `vault_recursos`) |
| S-4 | 3 motivos rancios en la baseline de clones | `scripts/clones-baseline.json:6-8` | 3 entradas | retirarlos con sus sitios | **no** (puerta) |
| S-5 | `inventario-maestro.yaml` **663 commits atrás** | `audits/architecture/` | **1.289 KB / 47.848 líneas** | regenerar o archivar fuera de git | **no** (dos tests lo leen) |
| S-6 | `toolkit-audit-last.json` derivado versionado: **370 líneas de ruido por audit** | `scripts/` | 161 KB | sacarlo de git (el repo ya lo pidió) | **no** (dos lo leen) |
| S-7 | copia byte-idéntica del catálogo MCP (mismo SHA256) | `mcp/nodejs/` + `vault/meta_toolkit/` | **376 KB redundantes** | decidir si el MCP lee el del meta-toolkit | **no** (paridad AP-57) |
| S-8 | 5 ADR + 1 PLAN sin enlazar del índice | `docs/README.md` | 6 ficheros | añadir las filas | **sí** (doc) |
| S-9 | **78 tests de norma idénticos** salvo el id | `normas/*/test_*.py` | **98,7 KB** de 145 KB | un test parametrizado | **no** (cambia la cobertura) |
| S-10 | artefactos de build en disco (`dist/`, `wheel/`) | raíz | **6,0 MB** | borrar | **sí** (ignorados) |
| S-11 | 23 snapshots `SKILL-v*.md` + `scripts/_archived/` | `agent/skills/`, `scripts/` | 185 KB | archivar | **no** (no-derogación) |

### 2.2 Lo que NO es slop (re-exports verificados uno a uno)

`vault_ledger` (`_NO_ES_TRABAJO`, `_ledger`, `_record_write`), `vault_regex`
(`__all__`), `vault_errors` (`_rutas_locales`), `vault_mcp_catalog`
(`BASELINE_DE_CLONES`, `VALIDATORS`), `vault_context_pack` (`STATUS_PENALTY`),
`vault_errors` (`get_error`, `mensaje_de`), `vault_io` (4 re-exports),
`vault/install.py` (import-check de entry points) y el alias declarado de
`vault_delta` (`VAULT_SECTIONS`, con su `superseded_by:`). Todos llevan su
motivo: son no-derogación.

### 2.3 Lo que no se pudo medir

Si alguna tool MCP «no la llama nadie»: **no hay contador de uso por tool** y la
traza está capada a 500 entradas, así que la ausencia no prueba nada. Solo se
puede afirmar que 40 de las 132 tools no aparecen en la última ventana.

---

## 3. GAPS

Doce huecos, cada uno con su prueba.

| # | Hueco | Gravedad | Prueba |
|---|---|---|---|
| **G-1** | **`vault_token_counter` falla en el 100 % de las llamadas por MCP**: el schema publica `flow-id`+`text` planos y el script exige un subcomando | **crítica** | `['--flow-id=demo','--text=hello']` → exit 2, `INVALID_ARGS` |
| **G-2** | **AP-04 declara `enforcement: audit` sin ningún detector** (las otras 35 audit sí lo tienen); el propio repo lo publica como `uncovered_norms` | alta | `tools_detecting: []`, `GUARD = []` |
| **G-3** | **PAT-6 promete `vault_graph --typed` en el protocolo de sesión** y no está: por eso `vault_audit` reporta `graph_enriched_stale: true` en cada corrida | alta | registro vs `protocolo_de_sesion.py` |
| **G-4** | **16 tools del manifiesto documentan parámetros que el CLI no acepta** (el manifiesto es el contrato normativo) | media | `vault_code_tag` publica `sync_vault`/`dry_run`; no existen |
| **G-5** | **19 subcarpetas del árbol del manifiesto sin dueño en el registro**, y `assert_folder_owner` —el guard que lo detectaría— **no se invoca nunca** | media | `folder_owner('08_Runbooks/debug')` → `None`; `vault_runbook_save` escribe ahí |
| **G-6** | el hook `pre-push` corría el carril `dev` **sin `--sin-suite`** (lanza la suite de 20 min contra su presupuesto de 120 s) | media | **parcheado en este mismo cambio** |
| **G-7** | `vault_fuente_unica` mide **cero conflictos en un universo sin un solo par tipado**: su baseline nunca se congeló | media | `notas con pares tipados: 0` |
| **G-8** | `vault_criterios` **descarta 125 de 175 módulos**; la frontera `powershell` mide 0 ficheros porque `bootstrap.ps1` ya no existe | media | `modules_skipped: 125` |
| **G-9** | el manifiesto dice `manual` para SP-01/SP-03 pero el catálogo dice `audit`, y el propio manifiesto promete cero `manual` | baja | manifiesto:376, 7573 |
| **G-10** | cinco detectores del audit miden **cero notas** en el sandbox (AP-73, AP-74, AP-76, AP-78, PAT-12) | media | `checked: 0` |
| **G-11** | `vault_audit --procesos-iso` promete el **nivel de capacidad ISO/IEC 33020** y publica 0 evaluaciones, `capacidad: null` en los 30 procesos | media | `19_Audits/runs` no existe y ninguna tool lo escribe |
| **G-12** | `vault_gobernanza` declara `--vault-root` en Python y **el schema MCP no lo publica** → llega `None` | baja | schema vs `tool.py:58` |

### 3.1 Lo que NO es gap

Las 23 secciones de primer nivel coinciden exactamente entre manifiesto y
registro; los 37 grupos también; los 24 pasos del protocolo de sesión tienen
tool real y flags válidos (G-3 es sobre PAT-6, no sobre el protocolo);
`vault_mcp_catalog --check` está verde; `vault_norms --check-framework` verde.

---

## 4. CANDIDATOS

Ordenados por relación entre daño y coste. Cada uno con la vía que exige.

| # | Candidato | Daño si no se paga | Coste | Vía |
|---|---|---|---|---|
| **C-1** | **G-1**: el schema MCP de `vault_token_counter` | tool expuesta que falla siempre | bajo | schema ↔ CLI: una línea + test |
| **C-2** | **G-2**: AP-04 sin detector | el catálogo miente sobre su enforcement | medio | detector en `vault_audit`, o `cobertura: parcial` como ya hace `fundamentals_catalog` |
| **C-3** | **G-3**: el paso `vault_graph --typed` del protocolo | el grafo enriquecido nunca se regenera solo | bajo | un paso en el registro + test |
| **C-4** | **S-2**: 41 imports stdlib muertos | ruido en el código | bajo | borrar líneas + suite |
| **C-5** | **S-8**: 5 ADR + 1 PLAN sin enlazar | docs inalcanzables desde el índice | bajo | `docs/README.md` |
| **C-6** | **G-5**: `assert_folder_owner` muerto + 19 subcarpetas sin dueño | colisiones de escritura entre tools | medio | invocar el guard + dueño de 19 subcarpetas |
| **C-7** | **G-4**: 16 tools con parámetros inexistentes en el manifiesto | un cliente que sigue el contrato falla | medio | corregir el manifiesto (es derivado) o el CLI |
| **C-8** | **S-6 + S-5**: derivados versionados (161 KB + 1.289 KB) | ruido de 370 líneas por audit; inventario rancio | medio | sacarlos de git (el repo ya lo pidió) |
| **C-9** | **S-1 + S-3**: 54 definiciones y ~130 imports muertos | ~320 LOC de código que nadie llama | medio | norma + guard + test por el ciclo completo |
| **C-10** | **G-7 + G-8 + G-10 + G-11**: criterios que miden cero | verdes que no dicen nada | alto | crear el dato que falta o declarar la cobertura parcial |
| **C-11** | **1-3**: 92 funciones largas sin objetivo + puente sin baseline | deuda que ningún contador ve | alto | declarar objetivos (registro canónico primero) |
| **C-12** | **S-9**: 78 plantillas de test idénticas | 98,7 KB de repetición | medio | un test parametrizado (cambia la cobertura por norma) |
| **C-13** | **1-5**: 64 de 107 normas vencen el mismo día (2027-01-07) | pico de revisión concentrado | bajo | repartir las revisiones |

**Seguro sin OK:** C-4, C-5, C-10 (parcial), S-10 (artefactos de build).
**Necesitan ciclo completo (síntoma → norma → guard → test):** C-2, C-9, C-12.
**Necesitan decisión de producto:** C-7 (el manifiesto es el contrato: ¿se corrige el doc o el CLI?), C-8 (sacar derivados de git cambia lo que la CI ve), C-13 (repartir revisiones).
**Candidatos que he aplicado en este mismo cambio:** G-6 (el hook), y el
documental que lo nombra (`AGENTS.md`, `docs/AGENTES/CIERRE.md`).
