# Lecciones por familia — errores del 2026-11-29

> **Para qué sirve:** antes de tocar una tool, buscar aquí la familia del cambio. Cada familia dice
> cómo se manifestó, cómo encontrarla y qué guard la frena.
>
> **Fuente de verdad:** el índice `vault-sandbox/18_Bugs/.bugs-index.json`, con 48 bugs y 49 entradas;
> ver la nota sobre BUG-001 al final. Este documento es una lectura ordenada de ese índice, no lo
> sustituye.
>
> **Registro detallado:** [2026-11-29-registro-de-errores-y-patrones.md](2026-11-29-registro-de-errores-y-patrones.md).
>
> **Banderas abiertas que apuntan aquí:** `FLAG-001..006` (kind `gap`), en `vault-sandbox/00_System/.flags.jsonl`.

## 0. Cómo buscar antes de repetir un error

Todos los comandos llevan `VAULT_ROOT` apuntando a `vault-sandbox/`.

```bash
python scripts/vault_search.py --query "re-guardar identidad" --folder 18_Bugs
```

```bash
python scripts/vault_ronda.py --flags --status open
```

```bash
python -c "import json,collections;e=json.load(open('vault-sandbox/18_Bugs/.bugs-index.json',encoding='utf-8'))['bugs'];print(collections.Counter(b['family'] for b in e).most_common())"
```

```bash
python scripts/vault_reindex.py --check
```

- **Búsqueda por síntoma:** usar `vault_search` con `--query` (flag obligatorio; con un argumento
  posicional falla, que fue un error F1 propio de esta sesión).
- **Búsqueda por familia:** leer `family` en `.bugs-index.json`. Al guardar,
  `vault_bug_save --family Fn` devuelve `family_recurrence`; con `>= 2` toca escalar a guard + test.
- **Después de mover notas de fase:** `vault_reindex --check`. El índice de búsqueda no se actualiza
  solo al mover; AP-47 lo audita, no lo bloquea. Hoy había 36 rutas `open/` obsoletas, ya
  reconstruidas (`index_ok`, 133/133).

## 1. Ranking de familias

| # | Familia | Bugs | Qué delata | Umbral |
|---|---|---|---|---|
| 1 | **F12** alcance declarado > recorrido real | 16 | Una garantía se declara para todos y solo un camino la cumple | superado, con guard |
| 2 | **F4** código ≠ doc, registro o catálogo | 10 | La fuente cambia y el derivado o la doc no | superado, con guard |
| 3 | **F3** pérdida de datos o identidad | 9 | Re-guardar renumera, duplica, copia o pisa campos | superado, con guard |
| 4 | **F10** pruebas engañosas o frágiles | 4 | Verde por el entorno, no por el código | superado, con guard |
| 5 | **F7** acción destructiva sin freno | 3 | Borrar o trazar sin límite | superado, con guard |
| 6 | **F1** contrato supuesto | 3 | Flags o APIs escritos de memoria | superado, sin guard automático completo |
| — | F13, F2, F5 | 1 cada una | — | vigilar |

## 2. Fichas por familia

### F12 — alcance declarado > recorrido real (16)

**Bugs:**

| Bug | Caso | Bug | Caso |
|---|---|---|---|
| BUG-001 | G-01 | BUG-026 | E-08 |
| BUG-005 | G-05 | BUG-029 | E-10 |
| BUG-006 | G-06 | BUG-032 | E-13 |
| BUG-009 | G-09 | BUG-033 | E-14 |
| BUG-010 | G-10 | BUG-034 | E-15 |
| BUG-011 | G-11 | BUG-037 | E-18 |
| BUG-022 | E-03 | BUG-047 | E-28 |
| BUG-023 | E-04 | BUG-045 | E-26 |

**Cómo se vio:**

- Los saves de dominio guardaban veneno aunque `vault_write` lo frenaba.
- Normas severas sin detector que corriera.
- Onboard omitía módulos a profundidad `>= 4`.
- `undo --restore` elegía el commit del borrado.
- El catálogo MCP publicaba `enum: []` porque el extractor solo entendía listas literales.
- AP-63 (proyecto registrado) solo lo comprobaba el argparse: quien importaba `vault_bug_save()` guardaba bugs fantasma (E-26).

**Cómo buscarla:**

- Cuando una doc o norma diga "todos", "cada" o "siempre", contar los llamadores reales:
  `grep -rn "def .*_save" scripts/`.
- Contrastar ese número con lo que recorre el test.
- Un registro (catálogo, lista de tools) es completo solo si un test lo enumera desde la fuente.

**Guards existentes:**

| Test o puerta | Cubre |
|---|---|
| `tests/test_frontera_nota_de_dominio.py` | G-01, G-03, G-04 |
| `tests/test_audit_poison_y_predicados.py` | — |
| `tests/test_detectores_a_demanda.py` | — |
| `tests/test_severas_solo_deteccion.py` | — |
| `tests/test_onboard_omisiones_declaradas.py` | — |
| `tests/test_crud_nota_individual.py` | — |
| `tests/test_mcp_enum_de_choices.py` | Exige enum no vacío |
| `tests/test_bug_save_familia.py::test_llamada_directa_con_proyecto_no_registrado_se_rechaza` | AP-63 también por la llamada directa |
| `test_hay_*_que_medir` | Mínimos contra el falso vacío |

**Regla:** toda garantía nueva lleva un test que recorre el registro completo (AP-44), más un guard
`>= N` que impide que el recorrido pase vacío.

### F4 — código ≠ doc, registro o catálogo (10)

**Bugs:** BUG-002 (G-02), BUG-008 (G-08), BUG-014, BUG-015, BUG-025 (E-07), BUG-036 (E-17),
BUG-039 (E-20), BUG-040 (E-21), BUG-046 (E-27), BUG-048 (E-29).

**Cómo se vio:**

- Las skills mandaban `--kind norm_violation`, `--type runtime` o `--priority high`, valores que
  argparse rechaza.
- El MCP exigía `content` o enums que la CLI no exige.
- Dos lectores interpretaban distinto el mismo sello legacy.

**Cómo buscarla:**

- La CLI (argparse `choices`) es la fuente. El catálogo MCP y las skills son derivados o ejemplos.
- `python scripts/vault_fix_all.py` y luego la puerta rápida.

**Guards existentes:**

| Test | Comprueba |
|---|---|
| `tests/test_mcp_enum_de_choices.py` | Un enum escrito a mano tiene que respaldarlo la CLI |
| `tests/test_skills_comandos_validos.py` | Los 87 comandos de las skills usan valores que la tool acepta |
| `tests/test_mcp_catalog.py` | — |
| `tests/test_mcp_crud_solo_meta.py` | — |
| `tests/test_sello_de_version_legacy.py` | — |
| `tests/test_skills_versionadas.py` | — |

**Regla:** nunca escribir a mano en el catálogo MCP un vocabulario que la CLI no declara. Tras
tocar flags: `vault_fix_all`, después `test_skills_comandos_validos`, después la puerta rápida.

### F3 — pérdida de datos o identidad (9)

**Bugs:** BUG-003 (G-03), BUG-007 (G-07), BUG-020 (E-01), BUG-021 (E-02), BUG-024 (E-06),
BUG-030 (E-11), BUG-038 (E-19), BUG-043 (E-24), BUG-044 (E-25).

**Cómo se vio:**

- Re-guardar un bug le daba un `bug_id` nuevo.
- `qa_save` duplicaba entradas.
- `test_save` numeraba con `len + 1`.
- `vault_write` sin `--meta` perdía campos.
- Cambiar de fase copiaba la nota a `fixed/` y dejaba la de `open/`, con dos entradas en el índice.

**Cómo buscarla:**

- Re-guardar dos veces con el mismo título: debe quedar una sola nota, una sola entrada y el mismo id.
- Cambiar de fase: la ruta vieja debe dejar de existir (`moved_from` en el sobre).
- Mandar una nota a la papelera: su entrada debe salir del índice de la sección (`vault_reindex --check-indices`
  publica `duplicadas` y `fuera_de_seccion`, E-30).

**Guards existentes:**

| Test | Comprueba |
|---|---|
| `tests/test_identidad_estable_al_reguardar.py` | Identidad estable al re-guardar |
| `tests/test_caracterizacion_de_los_save.py` | — |
| `tests/test_crud_nota_individual.py` | — |
| `tests/test_bug_save_familia.py::test_cambiar_de_fase_mueve_la_nota_sin_duplicarla` | Mover de fase sin duplicar |
| `tests/test_vcs_capa_de_git.py` | — |
| `tests/test_identidad_de_indices_y_copias.py` | Papelera retira la entrada; `docId` repetido y copia por cuerpo se ven |

**Regla:** un `*_save` que numera busca antes la identidad previa por proyecto y título, numera con
`máx + 1` y, si cambia de carpeta, **mueve** con `os.replace` dentro del vault (`assert_within_vault`).
Nunca copia.

### F10 — pruebas engañosas o frágiles (4)

**Bugs:** BUG-016, BUG-027 (E-09), BUG-041 (E-22), BUG-042 (E-23).

**Cómo se vio:**

- Tests que codificaban una política vieja.
- La wheel instalada sombreaba el `vault/` del checkout.
- Tests que dependían del puerto 8765 libre.

**Cómo buscarla:** un test que pasa sin el fix no prueba nada. Correrlo antes del fix, donde debe
fallar (DN-01), y fuera del entorno feliz: wheel instalada, puerto ocupado.

**Guards existentes:** `tests/test_banco_agente.py`, `tests/test_flujo_token_counter.py` y la puerta
rápida.

**Regla:** reproducir primero (rojo), arreglar después (verde). Nada de puertos fijos ni de
`time.sleep` (AP-69).

### F7 — acción destructiva sin freno (3)

**Bugs:** BUG-012 (G-12), BUG-031 (E-12), BUG-035 (E-16).

**Cómo se vio:**

- `vault_delete` borraba `00_System/vault-hub.md`.
- No había forma de negarse a borrar una nota enlazada.
- La traza guardaba argumentos crudos.

**Guards existentes:** `tests/test_crud_nota_individual.py` y `tests/test_traza_sin_texto_libre.py`.

**Regla:** toda tool destructiva protege las rutas de sistema, ofrece un modo que se niega si hay
enlaces y prefiere `--trash-only`.

### F1 — contrato supuesto (3, más un tropiezo propio hoy)

**Bugs:** BUG-017, BUG-018, BUG-028 (E-05).

**Cómo se vio:**

- Nombres de API inventados.
- `--vault` inexistente.
- Harness con flags supuestos.
- Hoy mismo, `vault_search` con la consulta posicional en vez de `--query`.

**Cómo buscarla:** leer `--help` o la firma antes de la primera llamada. `test_skills_comandos_validos`
cubre las skills, pero no lo que escribe el agente en vivo.

**Regla:** primera invocación de una tool en la sesión, primero `--help`.

### Familias con un solo caso (vigilar)

| Familia | Bug | Caso | Qué hacer si se repite |
|---|---|---|---|
| F13 seguimiento disperso | BUG-004 | G-04, notas sin `round_id` | Guard en la frontera (ya existe) |
| F2 | BUG-013 | PR-04, la curación ignoraba el `ok` de la bandera | `test_curacion_saga_y_estado.py` |
| F5 | BUG-019 | Suite con xdist lenta en Windows | Medir antes de paralelizar |

## 3. Pendientes conocidos

1. **BUG-045 (E-26) cerrado como F12.**
   - El registro no se perdió: `01_Projects/vault-obsidian-architecture/` no existía cuando se guardaron BUG-001..037,
     porque se llamó a `vault_bug_save()` desde Python y AP-63 solo vivía en el argparse.
   - `vault_bug_save()` ya rechaza el proyecto sin registrar con `PROJECT_NOT_FOUND`.
   - **Residual F12:** los otros 17 `*_save` siguen comprobando AP-63 solo por CLI/MCP; la frontera
     `escribir_nota_de_dominio` no conoce el proyecto. `vault_project --audit` detecta los fantasmas (`no_registrado`).
2. **Copia obsoleta de G-01 en la papelera.**
   - La nota `open/vault-obsidian-architecture-g-01-…md` quedó de antes del fix E-25, con `bug_id: BUG-002` erróneo.
   - Con autorización del responsable humano, `vault_delete --trash-only` la movió a `20_Quarantine/unclassified/`.
   - Su entrada BUG-001 (phase `open`) quedó en `.bugs-index.json` apuntando a la cuarentena (E-30, F3):
     `actualizar_indices_de_dominio` reescribía la ruta en vez de quitarla. Ya la retira cuando el destino sale de la
     sección, y `vault_reindex --repair-indices` limpió la existente: 48 entradas para 48 defectos. La nota sigue en la
     papelera; el borrado definitivo queda a decisión humana.
   - `vault_audit` ya ve este tipo de copia por el cuerpo aunque cambien los metadatos (E-31, `issues.contentCopies`).
     En el sandbox publica 9 pares: `07_Knowledge/fixture-incomplete-00..09`, idénticos salvo el `title`.
3. **Índice y grafo reconstruidos.** Antes había `index_stale` (169 entradas indexadas para 133
   notas) y `graph_drift -28`. Tras `vault_reindex --graph`: `index_ok`, 133 nodos, deriva 0.
