<!-- propiedad: CARLOS IVAN CM · revisión: manual · revisado: 2026-11-29 -->

# Registro de errores y patrones de la rama `collaboration-agent` (2026-11-29)

Esta nota recoge lo trabajado en la rama, los errores encontrados y las familias `F1..F13` de la skill
[`vault-mejora-continua`](../../agent/skills/vault-mejora-continua/SKILL.md) que se repiten. Cada error
también está guardado como bug en `vault-sandbox/18_Bugs/` con `vault_bug_save --family`, que cuenta la
recurrencia de cada familia.

## 1. Lo trabajado

| Bloque | Qué cerró | Dónde está el detalle |
|---|---|---|
| S-01, S-08 | Registro maestro, política de acceso y migración de baúl en `vault_init` | `tests/test_init_registro_maestro.py`, `tests/test_init_politica_y_migracion.py` |
| Inventarios | 18 procesos y el inventario de características, cada uno con su veredicto | [INVENTARIO-DE-PROCESOS](../INVENTARIO-DE-PROCESOS.md), [INVENTARIO-DE-CARACTERISTICAS](../INVENTARIO-DE-CARACTERISTICAS.md) |
| PR-01, PR-04 | Saga `SagaPreSha` en la curación; los fallos de bandera y de change-log pasan a `degraded[]` | `tests/test_curacion_saga_y_estado.py` |
| Auditoría de gobierno | 12 hallazgos G-01..G-12, todos cerrados (PR-G1..PR-G6) | [AUDITORIA-DE-GOBIERNO](../AUDITORIA-DE-GOBIERNO.md) |
| P-10, PR-05 | `vault_sanacion --baseline` cierra la fase 12 | `tests/test_sanacion_baseline.py` |
| P-11, PR-07 | `vault_bug_save --family` y el conteo de recurrencia (escala cuando una familia se repite 2 veces o más) | `tests/test_bug_save_familia.py` |
| P-12, PR-02, PR-03 | El doc de orquestación dice «sin cablear» si y solo si la primitiva no tiene llamador, y un test lo vigila | `tests/test_orquestacion_promesa_honesta.py` |
| G-03 residual | `vault_qa_save` y `vault_pattern_save` pasan por `escribir_nota_de_dominio` (18 `*_save`) | goldens de caracterización sin cambio |

**Sigue abierto:** PR-06 (`vault_ronda --abrir/--cerrar` en la skill `vault-sesion`). El cableado real
de `CheckpointLog`, `LeaseHeartbeat` e `instalar_cierre_ordenado` está pendiente y se declara así.

## 2. Errores encontrados

| # | Error | Familia | Cómo se cerró |
|---|---|---|---|
| G-01 | Los `*_save` de dominio guardaban veneno que `vault_write` rechaza | F12 | Frontera única `escribir_nota_de_dominio` |
| G-02 | Máquinas de estado de dominio sin transiciones (`closed → detected` aceptado) | F4 | `transiciones` en `LIFECYCLE_REGISTRY` (ADR-0003) |
| G-03 | Re-guardar borraba la nota sin versión ni campos previos | F3 | Versión previa en `.history/` + campos conservados |
| G-04 | Notas de dominio sin `round_id` | F13 | `round_id` inyectado en la frontera |
| G-05 | `vault_audit` no veía veneno ya guardado | F12 | Familias `contenido` y `grafo` |
| G-06 | Cierre de ronda sin criterio de salida | F12 | `exit_checks` en `vault_ronda --cerrar` |
| G-07 | Memoria no derivable ignorada por git | F3 | Negaciones derivadas de `ESTADO_DEL_VAULT` |
| G-08 | Sin registro único de los ficheros de estado | F4 | Catálogo `vault/kernel/estado_del_vault.py` |
| G-09 | AP-32, AP-33 y SP-03 con detector que no corre | F12 | Familias de auditoría + `vault_delta.instantanea_previa` |
| G-10 | 8 detectores sin puerta | F12 | `DETECTORES_A_DEMANDA` con motivo |
| G-11 | 9 normas severas sin enforcement | F12 | Declaradas solo-detección |
| G-12 | `.tool-trace.json` guardaba argumentos crudos | F7 | Traza sin texto libre |
| PR-04 | La curación informaba éxito con la bandera sin actualizar | F2 | `ok` comprobado, fallos a `degraded[]` |
| S-a | Catálogo MCP desfasado tras añadir `--family` | F4 | `vault_fix_all` después de tocar la CLI |
| S-b | Cruces de arquitectura hacia `vault_delta` sin presupuesto | F4 | Puerto `instantanea_sp03` + `_cruce` + `--freeze` |
| S-c | Tests de vcs que codificaban la política vieja de `.gitignore` | F10 | Tests reescritos a la política nueva |
| S-d | API supuesta en un test (`GestorDispose.registrar`) | F1 | Leer la firma: `register(name, fn)` |
| S-e | Flag `--vault` inexistente | F1 | Leer `--help`; la raíz va por `VAULT_ROOT` |
| S-f | `pytest -n 4` lento o colgado en Windows | F5 | Tests acotados, en serie y en segundo plano |
| E-01 | Re-guardar `BUG-001` dejaba la nota en `BUG-003` con `id` nuevo; el índice seguía en `BUG-001` | F3 | `vault_bug_save` reutiliza `bug_id`/`docId`/`createdAt` de la entrada previa; número nuevo = máx + 1 |
| E-02 | `vault_qa_save` anexaba una entrada por llamada (`QA-NNN` = longitud + 1) | F3 | Reemplaza la entrada por `relPath`, conserva `qa_id`; `action: updated` |
| E-03 | Mover un bug de fase contaba como recurrencia de familia | F12 | `_recurrencia` cuenta `bug_id` distintos, no rutas |
| E-04 | `vault_onboard --depth 3` (defecto) omite en silencio el código profundo: en `ans` mapeó 0 de 211 módulos de `ANS/` y 20 de la copia del toolkit en `data/scripts/` | F12 | **Corregido (BUG-023).** Sin `--depth` la profundidad se ajusta sola (3..8) mientras queden cupos; `src/lib/packages/apps` no consumen nivel; copias del toolkit excluidas; `module_scan` y `warnings[]` cuentan lo omitido. Re-onboard de `ans`: 20 módulos de `ANS/`. Test: `tests/test_onboard_omisiones_declaradas.py` |
| E-06 | `vault_test_save` numeraba un caso nuevo con longitud + 1: tras quitar uno repetía un `TEST-NNN` vivo | F3 | Máx + 1 por proyecto; test en `test_identidad_estable_al_reguardar` |
| E-07 | Sello legacy `{"version": "v27"}`: `vault doctor` devolvía `VERSION_READ_ERROR` con mensaje `'applied_version'` y `vault_standard_upgrade --check` lo tomaba por v20 (21 migraciones en vez de 14). `vault_manifest` y `vault_home` sí leían la clave legacy | F4 | Lectura única `applied_version or version` en `producto.diagnosticar_runtime` y `_read_version_file`; test `test_sello_de_version_legacy` |
| E-08 | `vault_onboard` sin git reconstruye fases desde mtime y las sella `confidence: alta` y «Inicio del proyecto» con 1 fichero de evidencia (`ans`, 2026-02) | F12 | **Corregido (BUG-026).** Las fases sin git se declaran `confidence: media`; la confianza que pide quien escribe solo puede bajar la que da la evidencia. Re-onboard de `ans`: 3 fases `media` |
| E-09 | Con la wheel instalada (no editable), `python scripts/vault_gate.py` importaba el `vault` de site-packages, que excluye `meta_toolkit`: `ModuleNotFoundError` y la puerta no arrancaba | F10 | `vault_gate` inserta la raíz del checkout antes de importar `vault`; el resto de scripts ya lo hacía vía `vault_errors` o `parent.parent` |
| E-05 | Harness de auditoría llamó `vault_security_scan` sin `--path` | F1 | Leer `--help`; el escáner recorre código, no el vault |
| E-10 | `vault_undo --restore` de una nota borrada, sin `--version`, elegía el commit del borrado (sin contenido): `FILE_READ_ERROR` | F12 | Elige la versión más reciente con contenido y distinta de la actual; la pista nombra `--list`/`--version` |
| E-11 | Reescribir con `vault_write` sin `--meta` perdía los campos propios (`owner`, CIA…) | F3 | Hereda las claves previas que no son del write path ni `type`/`status`/`agent` |
| E-12 | `vault_delete` borraba `00_System/vault-hub.md` con `ok: true` | F7 | `NOTAS_REQUERIDAS_POR_EL_RUNTIME` en `motivo_proteccion_nota`: `DELETE_FORBIDDEN` / `IMMUTABLE_NOTE` |
| E-13 | No había actualización solo de frontmatter: `--content` era obligatorio | F12 | Sin `--content` reutiliza cuerpo y tags de la nota existente; nota nueva → `MISSING_REQUIRED_ARG` |
| E-14 | `vault_delete --trash-only` anotaba `action: deleted` en el change-log | F12 | Anota `moved` con `new_path` en `20_Quarantine/` |
| E-15 | `vault_read "Nota Alfa"` no encontraba la nota que ese título creó | F12 | Reintento por `slugify_strict` del nombre (sin leer `title:`, AP-44) |
| E-16 | No había forma de negarse a borrar una nota enlazada | F7 | `--refuse-if-linked`: `DELETE_FORBIDDEN` con `inbound_links` |
| E-17 | Por MCP, `vault_write` solo-meta devolvía `INVALID_ARGS`: el catálogo publicaba `title + content` como alternativa obligatoria aunque la CLI ya no lo exigía | F4 | `REQUISITOS_EN_CODIGO`: `[["title"], ["scan-path"]]`, regenerado con `vault_fix_all`; y el guard `tagCompleteness` del servidor, que después exigía `tags`, deja pasar la llamada sin `content`. Test: `tests/test_mcp_crud_solo_meta.py` |
| E-18 | `vault_onboard` llenaba `--max-modules` con el primer paquete recorrido | F12 | Reparto por turnos entre paquetes; `packages` en el informe |
| E-19 | `vault_privacy_save` y `vault_release_save` no eran idempotentes: un bloque condicional vacío (DPIA no requerida) dejaba tres saltos antes de la sección siguiente, el re-guardado los colapsaba y `conservar_nota_generada` regeneraba `id`/sellos en cada llamada; `toolkit_audit` lo marcaba DEFECTO (C3) | F3 | `separacion_canonica` en `conservar_secciones`, con o sin nota previa; dorado de privacy actualizado |
| E-20 | `vault_bug_save` sin `--symptom` en un bug nuevo no devolvía `MISSING_REQUIRED_ARG` (la spec lo declara condicional) y su búsqueda de entrada previa decidía la pertenencia por su cuenta (AP-63) | F4 | `MISSING_REQUIRED_ARG` + `pertenencia_en` |
| E-21 | `vault-sanacion/SKILL.md` no documentaba `--baseline`, que el argparse ya aceptaba | F4 | Fila en la tabla de argumentos y `argument-hint` |
| E-22 | El banco del agente corría el paso condicional `vault_ronda --cerrar` sin abrir antes la ronda | F10 | El banco abre la ronda con el paso `escribir` del protocolo y la cierra con `<resumen>` |
| E-23 | Dos tests de `vault_token_counter` asumían libre el puerto 8765: con otra app local escuchando ahí, `stop-service` respondía (con razón) `SERVICE_UNAVAILABLE` por el 404 ajeno | F10 | Mismo `skip` por puerto ocupado que ya tenía el test de recuperación; la tool no cambia |
| E-24 | `vault_release_save` sin `--changes` seguía sin ser idempotente: `sanitize_content` guarda `—` como `--` y `_previa_dice` comparaba el marcador de vacío solo en su forma compuesta, así que el segundo guardado tomaba `-- Sin cambios documentados` por cambios reales y cambiaba la línea de pendientes | F3 | `_previa_dice` acepta ambas formas; `toolkit_audit --tools` → privacy y release `OK` (C3) |
| E-25 | `vault_bug_save` con otro `--status` escribía la nota en la carpeta de la nueva fase (`fixed/`) y dejaba la de `open/`: dos notas y dos entradas para el mismo `bug_id` | F3 | Mueve la nota previa con `os.replace` dentro del vault y devuelve `moved_from`; `test_cambiar_de_fase_mueve_la_nota_sin_duplicarla` |
| E-26 | El registro de proyectos de `vault-sandbox` estaba vacío: `vault_bug_save` respondía `PROJECT_NOT_FOUND` y los bugs previos quedaban fantasma (AP-63) | F12 | **Corregido (BUG-045).** El registro no se perdió: nunca existió. BUG-001..037 se guardaron importando `vault_bug_save()`, y AP-63 solo se comprobaba en el `type=` de argparse. Ahora la función resuelve el proyecto con `leer_registro().resolver()` y devuelve `PROJECT_NOT_FOUND`. Test: `test_llamada_directa_con_proyecto_no_registrado_se_rechaza` (rojo sin el guard, verde con él) |
| E-27 | Las skills mandaban valores que argparse rechaza con exit 2: `vault_ronda --kind norm_violation`, `vault_log_error --type runtime`, `vault_requirement_save --priority high`, `vault_infra_save --type runtime` | F4 | Valores corregidos en `vault-mejora-continua` y `vault-orquestacion`; `tests/test_skills_comandos_validos.py` recorre 87 comandos |
| E-28 | El catálogo MCP publicaba `enum: []` para `vault_ronda --kind/--status`: el extractor solo entendía listas literales y estas `choices` vienen de una constante | F12 | El extractor evalúa la constante del módulo; `test_cada_choices_se_publica_como_enum` exige enum no vacío |
| E-29 | El catálogo MCP llevaba `validators: ["enum:…"]` escritos a mano en `vault_code_module --language`, `vault_env_save --environment` y `vault_runbook_save --trigger`, más estrictos que la CLI | F4 | Validadores retirados; `test_un_enum_escrito_a_mano_lo_respalda_la_cli` |
| E-30 | `.bugs-index.json` tenía 49 entradas para 48 defectos: `vault_delete --trash-only` reescribía la entrada de la copia de G-01 hacia `20_Quarantine/` en vez de retirarla, y `--check-indices` decía «todas resuelven» porque solo miraba si cada ruta existía | F3 | `actualizar_indices_de_dominio` retira la entrada cuando el destino sale de la sección del índice. `--check-indices` publica `duplicadas` (mismo `docId`) y `fuera_de_seccion`. `vault_reindex --repair-indices [--dry-run]` quita lo inequívoco y no elige entre dos entradas vivas. Sandbox: 48/48. Tests: `tests/test_identidad_de_indices_y_copias.py` |
| E-31 | AP-18 no veía la copia de G-01: comparaba el MD5 del fichero entero (un `bug_id` distinto bastaba) y solo entre carpetas de primer nivel distintas | F12 | Núcleo `vault/kernel/huella.py`: cuerpo sin frontmatter, instantes, UUID ni correlativos; huella SHA-256 y casi-copia por tejas (candidatos) más `difflib` por palabras (≥ 0.9, ≥ 30 palabras). `vault_audit` publica `issues.contentCopies` (informativo, sin peso; omite cuarentena, sesiones, andamios y pares con `superseded_by`). Es léxico, sin embeddings |

## 3. Patrones y reglas para no repetirlos

| Familia | Veces | Patrón | Regla de prevención |
|---|---|---|---|
| **F12** alcance declarado > recorrido real | 16 | Una norma o garantía se declara universal, pero solo un camino la cumple | Toda garantía nueva necesita un test que recorra **todos** los llamadores (registro completo, `AP-44`), no solo el camino feliz |
| **F4** código ≠ doc/registro (o dos lectores del mismo fichero) | 10 | Se cambia la fuente y se olvida el derivado, o el registro no existe | Tras tocar CLI, `choices` o puertos: `vault_fix_all` + puerta rápida **antes** de dar el cambio por hecho; nunca un enum MCP que la CLI no declare |
| **F3** pérdida de datos / identidad | 9 | Reescribir sin versión, estado fuera de git, o identidad recalculada al re-guardar | Toda escritura pasa por la frontera con versión previa; todo estado nuevo se cataloga en `ESTADO_DEL_VAULT`; **un `*_save` que numera (`XXX-NNN`) busca antes la entrada previa y numera con máx + 1, nunca con longitud + 1** (test `test_identidad_estable_al_reguardar`); **si cambia de carpeta, mueve, nunca copia** (E-25) |
| **F10** pruebas engañosas o frágiles | 4 | Verde por el entorno (wheel instalada, puerto libre), no por el código | Test rojo antes del fix (DN-01); sin puertos fijos ni `time.sleep` |
| **F7** acción destructiva sin freno | 3 | Borrar rutas de sistema o notas enlazadas sin freno | Proteger rutas de sistema, modo que se niega con enlaces, preferir `--trash-only` |
| **F1** contrato supuesto | 3 | Nombres de API o flags escritos de memoria | Leer la firma o `--help` antes de usarlos |
| F2, F5, F13 | 1 cada una | — | Vigilar; si alguna llega a 2, `vault_bug_save` lo marca y toca guard + test |

Conteo tomado de `vault-sandbox/18_Bugs/.bugs-index.json` (48 bugs). F12, F4, F3, F10, F7 y F1
superan el umbral (`>= 2`); las banderas `FLAG-001..006` los dejan a la vista en `vault_ronda --flags`.
Ficha por familia (cómo se vio, cómo buscarla, guard existente):
[2026-11-29-lecciones-por-familia.md](2026-11-29-lecciones-por-familia.md).

## 4. Auditoría de vaults externos (copias en `%TEMP%`, 2026-11-29)

Se buscaron en el disco las carpetas que contienen `vault-obsidian-architecture.md` con un vault
inicializado (`00_System/standard-version.json`). Se copiaron 7 a `%TEMP%\voa-audit-2026-11-29\vaults\`
(el `.BAK` de SMART POS y los `scripts/vault-spec` quedaron fuera por no ser vaults vivos). **Los originales
no se tocaron.** Sobre cada copia: manifiesto SHA-256 antes y después, `vault doctor`, `vault status`,
`vault_standard_upgrade --check`, `vault_audit`, `vault_validate`, `vault_sanacion` y `vault_norms --audit`.

| Copia | Notas | Estándar | Migraciones pendientes | Notas inválidas | `healthScore` / `healthIndex` | Penalización mayor |
|---|---|---|---|---|---|---|
| ans `vault-ans` | 735 ficheros, 5,9 MB | v40.35 | 1 (v41) | 505 | 0 / 56 | 502 `stale`, 111 `canonical_shadow`, 80 enlaces rotos |
| SMART POS | 314, 1,7 MB | v41.11 | 0 | 140 | 0 / 68 | 189 `stale`, 26 sin `agent` |
| synesis | 184, 0,9 MB | v33 | 8 | 78 | 0 / 69 | 85 `stale`, 80 enlaces ambiguos, 34 rotos |
| synesis-codex | — | v33 | 8 | 79 | 0 / 69 | idem |
| synesis-deepseek | — | v33 | 8 | 99 | 0 / 69 | idem |
| `.claude/vault-standard` | 149, 2,3 MB | v27 (sello legacy) | 14 | 5 | 13 / 81 | 5 huérfanas, 4 mermaid |
| electron-fingerprint | 179, 2,1 MB | v34 | 7 | 68 | 0 / 72 | 67 `stale`, 38 sin `type` |

**Comportamiento del toolkit**

- **Destrucción de datos:** 0 ficheros borrados y 0 notas modificadas en las 7 copias. Las tools de lectura
  solo escriben telemetría (`00_System/.tool-trace.json`, `.voice-counter`); está catalogada, pero
  conviene saber que «solo lectura» no deja el árbol byte a byte igual.
- **Desbordamiento:** ningún fichero > 5 MB; el índice mayor es `99_Index/search-index.json` de ans
  (263 KB). `vault_audit` sobre ans tarda ~50 s y su JSON supera 200 KB: un consumidor que trunque
  la salida pierde el `healthScore`, que va al principio (le pasó al harness de esta auditoría).
- **Versionado:** ninguno de los 7 vaults tiene `.git` propio. `doctor`/`status` responden
  `STANDARD_INCOMPATIBLE` (exit 8) a todo vault < v41 y guían a `vault_standard_upgrade --check`, que
  lista las migraciones sin aplicarlas. El sello legacy de `.claude/vault-standard` destapó E-07.
- **Omisiones:** `notIntegrated` (notas solo enlazadas desde índices) va de 70 a 262 por vault;
  SMART POS y synesis tienen índices vacíos (`empty_indexes` 3–10).
- **Normas:** las más violadas son AP-39, AP-36, AP-15, AP-64 y AP-07.

**Onboarding de prueba sobre `ans`** (copia sin `.git`, `.venv`, `_archive`, `.opencode` ni `vault-ans`,
1.764 ficheros, vault nuevo v41.27): `--dry-run` en 3 s y real con `--post-check` en 39 s;
37 notas creadas y 1 fusionada, `healthScore` 96, sin `degraded` ni `warnings`. Pero el onboard mapeó
como módulos los 20 scripts de la copia del toolkit en `data/scripts/` y ninguno de los 255 `.py` de
`ANS/` (E-04), y selló como `confidence: alta` fases reconstruidas por mtime (E-08). Ambos corregidos el mismo día (BUG-023, BUG-026).

**CRUD de nota individual** (vault nuevo, scripts del repo, CLI de la wheel 41.27 y servidor MCP):
crear, leer por título, actualizar solo el meta, negarse a borrar una nota enlazada, proteger el hub,
papelera anotada como `moved`, borrar y restaurar sin `--version`. E-10..E-16 salieron por scripts;
E-17 solo por MCP. Registrados en `vault-sandbox` como BUG-029..BUG-037 (`fixed`). Tests:
`tests/test_crud_nota_individual.py` y `tests/test_mcp_crud_solo_meta.py`. El envelope de `PREFLIGHT_REJECTED`
por stderr con stdout vacío no es defecto: es el contrato de `docs/INSTALACION-LIMPIA.md` §5.

**Evidencia en `vault-sandbox`** (cierre del día):

- E-30 y E-31 registrados como BUG-049 (F3) y BUG-050 (F12), ambos `fixed`.
- E-19..E-29 registrados como BUG-038..BUG-048. Todos están `fixed`; BUG-045 (E-26) se cerró como F12 al encontrar la causa.
- Con el fix E-25, 36 notas previas pasaron de `18_Bugs/open/` a `18_Bugs/fixed/` y recuperaron su `bug_id`.
- `vault_reindex --check` encontró 36 rutas obsoletas (`index_stale`, 169 entradas para 133 notas).
  Tras `vault_reindex --graph` quedó `index_ok`, con deriva 0. `--check-indices`: 49 entradas, todas
  resuelven.
- Queda la copia previa `open/…g-01-…md`, con `bug_id: BUG-002` erróneo y una segunda entrada BUG-001
  en el índice. El intento de `vault_delete --trash-only` lo denegó el clasificador de permisos y queda
  para el responsable humano.
- Banderas `FLAG-001..006` (kind `gap`), una por familia escalada.
