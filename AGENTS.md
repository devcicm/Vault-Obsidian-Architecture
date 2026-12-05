# AGENTS.md — instrucciones para agentes en este repo

> **En corto, para un agente:**
> - Esto es el **estándar** (spec + toolkit) que define cómo se construyen los vaults; no es un vault.
> - Antes de cerrar un cambio, el carril `dev`: `python scripts/vault_test_scope.py --changed --correr --sin-suite`
>   y `python scripts/vault_gate.py --strict --nivel rapida`. Salida 3 = el cambio toca kernel o
>   configuración y pide la suite entera: no se lanza sola, queda pendiente para el carril `merge`.
> - Las decisiones viven en `docs/adr/`; el porqué de cada norma, en `normas/<código>/porque.md`.
> - Todo lo que se ejecuta va contra `vault-sandbox/`, nunca contra la raíz del repo ni un vault real.
> - Lo derivado no se edita a mano: se regenera con su dueño (abajo, «Cuatro cosas…»).
> - **Mapa por capas y referencia cruzada para agentes:** [CLAUDE.md](CLAUDE.md) (índice compacto de contexto y skills) · [docs/architecture/MAPA-CAPAS.md](docs/architecture/MAPA-CAPAS.md) (Capas 1–6 y control de flujo) · [.archify/mapa-capas.html](.archify/mapa-capas.html) · [docs/BLUEPRINT.md](docs/BLUEPRINT.md) · [docs/ARQUITECTURA.md](docs/ARQUITECTURA.md) · [docs/GOBIERNO.md](docs/GOBIERNO.md) · [agent/skills/](agent/skills/).

Este repositorio **no es un vault**: es el **estándar** que define cómo se construyen los
vaults. Es spec + toolkit. Confundir ambas cosas es el error más caro que se puede cometer aquí.

---

## Qué contiene

| Ruta | Qué es |
|---|---|
| `vault-obsidian-architecture.md` | **El manifiesto.** Representación pública del estándar (~13.000 líneas). Fuente normativa. |
| `scripts/*.py` | ~176 scripts, 132 tools activas en 37 grupos. Sin dependencias fuera de stdlib + PyYAML. |
| `scripts/README.md` | Referencia de tools por grupo, con ejemplos de CLI. |
| `tests/` | Suite pytest (9324 tests). Toda norma con guard debe tener test. |
| `normas/` | Normas como paquete (`normas/<código>/`: `norma.py`, `porque.md`, `guard.py`, `heal.py`, `test_*.py`). Las carga `vault_norms_catalog` en su sitio del catálogo; la forma la vigila `--check-framework`. Desde m186 toda norma vive aquí (cuántas, `NORMAS_EN_PAQUETE`). `guard.py`/`heal.py` son derivados —apuntan a la función dueña; los sanadores salen de `vault_norms_catalog.SANADORES`— y se regeneran con `vault_norms_engine.escribir_caras_derivadas`, no a mano. |
| `cli/` | CLI consolidada + `safety.py` (guards anti-poison, `scan_content`). |
| `mcp/nodejs/` | Servidor MCP monolítico + `tools-catalog.json` (sincronizado desde Python). |
| `vault-sandbox/` | **Único** vault de pruebas del repo. Todo runtime va aquí. |
| `docs/` | SDD, skills, `MODO-AGENTICO-SANACION.md` (12 fases para sanar un vault preexistente), `MODO-AGENTICO-ONBOARDING.md` (7 fases para poblar uno desde un proyecto sin vault) y `MODO-AGENTICO-ORQUESTACION.md` (5 pilares de ciclo de vida de ejecución durable, ACID y `Dispose`/RAII). Allí la regla es *nada se borra*; aquí, **nada se inventa**. |

---

## El servicio y sus tres capacidades

**Fuente única: `scripts/vault_servicio.py`** (`SERVICIO` + `CAPACIDADES`, cuyos datos viven
en la hoja `vault/meta_toolkit/capacidades.py` desde v41.3 por AP-58). Lo de aquí
abajo es la lectura en prosa de ese registro, no una segunda declaración: si divergen,
manda el registro y esta sección se corrige. Qué capacidad realiza cada grupo lo dice
`python scripts/vault_servicio.py --trace`, y una puerta falla si algún grupo se queda
sin ninguna.

El servicio es uno: **dar a un agente LLM memoria documental persistente, auditable y
gobernada sobre markdown plano**, sin base de datos, sin embeddings y sin servicio
externo. Esa restricción es una decisión de producto, no una limitación pendiente de
resolver: el vault tiene que seguir siendo legible con un editor de texto y sobrevivir a
que este toolkit desaparezca.

Lo realizan tres capacidades, y una tool nueva pertenece a exactamente una:

- **escritura → gobernanza** (el grueso del catálogo): capturar, normalizar, versionar,
  auditar. Cuántos grupos exactamente lo dice `--trace`, no esta línea.
- **consulta → contexto** (grupos 26 y 34, v39): `vault_query_parse` → `vault_subgraph`
  → `vault_context_pack`, con `vault_preferences` (contexto estable en
  `17_Preferences/`) y `vault_ingest` (única con superficie de escritura, con preflight
  anti-poison no desactivable vía `cli/safety.py`). El **grupo 26 (Tokens)** cae en el
  rango 1–33 por orden de llegada, pero sus tres tools viven en el contexto `consulta` y
  existen para que el paquete quepa en la ventana.
- **gobernanza del estándar** (grupo 35): `vault_gate`, `vault_doc_sync`, `vault_arch`,
  `vault_changelog_check`, los tres audits con baseline y el resto del meta-toolkit.
  **No tocan las notas de nadie**: comprueban que este repo cumple lo que publica.
  Hasta v40.9 esta capacidad no tenía nombre y sus tools se contaban como si
  sirvieran a la memoria del agente — que es como un catálogo empieza a crecer por
  acumulación.

---

## Reglas no negociables

1. **`vault-sandbox/` para cualquier ejecución.** Ninguna tool se ejecuta contra la raíz del
   repo ni contra vaults reales del usuario. `--root` lo aceptan **dos conjuntos distintos**,
   y confundirlos es lo que hacía que esta línea llevase versiones diciendo «solo 4» mientras
   había un quinto: las que **escriben** en el vault que se les señala (`vault_norms`,
   `vault_graph_fix`, `vault_graph_inspect`, `vault_section_index`) y las que existen **para
   el contraste de la regla 7** y por eso miden un vault ajeno **en solo lectura**
   (`vault_foreign_check`, que además lo exige y rechaza rutas dentro de este repo, y
   `vault_fuente_unica`). El resto
   resuelve el vault por autodetección (`vault_io._detect_vault_root()`), que en este repo ya
   devuelve `vault-sandbox/` con origen `spec_repo_sandbox`. Para forzar un destino usa la
   variable de entorno `VAULT_ROOT`; para que una detección insegura falle en vez de caer a la
   raíz del repo, exporta `VAULT_STRICT_ROOT=1`. Verifica con `vault_io.vault_root_origin()`.

2. **No-derogación.** No se elimina ninguna tool, grupo, norma ni sección del manifiesto. Lo
   reemplazado se anota `superseded_by:` conservando su contrato. Si algo parece obsoleto,
   anótalo — no lo borres. Esto está declarado como política en el manifiesto
   (`### Política de no-derogación`).

3. **Registro canónico primero, doc después.** Un concepto que solo existe en el manifiesto no
   existe. El orden es: registro en código → doc derivada → guard que falla si divergen → test.
   Documentar sin código ejecutable es el fallo histórico que el estándar ya cometió una vez.

4. **Ciclo obligatorio ante un síntoma:** `síntoma → norma (AP/PAT/SP/CN) → guard + audit +
   heal → test`. Una corrección puntual sin norma que la sostenga se vuelve a romper.

5. **Enforcement real.** Ninguna norma nueva puede tener enforcement `manual`. Debe ser
   `guard`, `audit`, `guard+audit` o `recommended`, y el catálogo lo verifica.

6. **Escrituras atómicas y contenidas (AP-36).** Todo side-effect (backups, traces, locks,
   stubs) vive DENTRO del vault. Rutas siempre derivadas de `vault_io.get_vault_root()`,
   nunca de `__file__` ni del CWD.

7. **Verificar con el criterio del consumidor, no con el propio (AP-44).** Una tool que
   mide con su misma normalización se certifica a sí misma y queda ciega a su error: los
   wikilinks se resuelven por nombre de fichero y `aliases:` —nunca por `title:`, que
   Obsidian no mira—, el frontmatter con `yaml.safe_load` y no con un regex por líneas.
   Corolario: **toda medida nueva se contrasta al menos una vez contra un vault
   preexistente ajeno al estándar.** `vault-sandbox/` lo genera este repo y comparte sus
   supuestos, así que no puede exhibir este fallo — cinco defectos reales salieron solo al
   ejecutar contra un vault de fuera. Ver `docs/MODO-AGENTICO-SANACION.md`.

8. **No propagar tools a otros repos** salvo petición explícita. Los vaults consumidores se
   sincronizan por decisión del usuario, no como efecto colateral de un cambio aquí.

---

## Fuentes únicas de verdad

Si necesitas un dato de estos, léelo del registro — no lo redefinas ni lo copies:

| Dato | Fuente |
|---|---|
| Normas AP/PAT/SP/CN y su enforcement | `vault_norms_catalog` (dueño `vault/kernel/normativa/norms_catalog.py` desde 2026-10-31; antes `vault/kernel/norms_catalog.py`, desde 2026-10-16) — **hoja del núcleo desde v40.27**. Importa de aquí si solo necesitas el dato; `vault_norms` sigue reexportándolo, pero entrar por la fachada arrastra el motor y sus once dependencias |
| Dirección de cada frontera entre contextos | `vault_arch.PRESUPUESTO_DE_CRUCES` (un par nuevo bloquea la puerta) |
| Vocabulario de `status` (12 valores) | `vault_norms.STATUS_VOCAB` |
| Clase de documento de cada sección (Diátaxis + `registro` + `indice`) | `vault_registry.SECTION_DOCUMENTACION`; el SDD `06-documentation-methodology.md` la publica derivada |
| Ejes de trazabilidad y versionado por clase de documento, y su correlación con el `status` | `vault_registry.EJES_DOCUMENTACION` + `MODOS_DE_VERSION` + `modo_de_version`; el régimen de cada estado lo deriva `vault_registry.regimen_de_estado` de `vault_norms_catalog.STATUS_TRANSITIONS`. El SDD 06 los publica derivados, con la correlación versión → contrato de `vault_contrato_nota.HISTORIA` |
| Fundamentos F1–F8 y dimensiones DQ | `scripts/vault_fundamentals_catalog.py` — hoja del núcleo desde v40.28 (AP-62); `vault_fundamentals` lo reexporta, pero entrar por ahí arrastra el verificador |
| Tríada CIA, FAIR, V's del Big Data, cobertura ISO | `vault_fundamentals_catalog.FRAMEWORK_REGISTRIES` |
| Matriz de trazabilidad concepto → métrica → tool | `vault_fundamentals.TRACEABILITY_MATRIX` — no está en el catálogo hoja ni en `FRAMEWORK_REGISTRIES` |
| Versión vigente del estándar (en código) | `vault_version.CURRENT_VERSION` — hoja del núcleo desde v40.28. El banner, la tabla de versiones, el badge y `pyproject.toml` son documentación y los vigila `tests/test_version_coherence.py` (`vault_doc_counts` vigila cifras, no la versión) |
| Criterio «esto es documentación del estándar, no una nota» y tabla de penalizaciones | `vault_audit_catalog` — hoja del núcleo desde v40.28 |
| Gramática de Mermaid (tipos y validadores) | `vault_mermaid_reglas` — hoja del núcleo desde v40.28; `vault_mermaid_check` es el que recorre el vault aplicándola |
| Causa de un fallo del **dominio** (vocabulario cerrado; cuántas entradas lo dice `CAUSAS`) | `vault/kernel/fallos.py` — `CAUSAS` + `FalloDeDominio`. Hoja del núcleo: sin un solo import fuera de `typing`. El dominio nombra qué pasó; **no** construye el envelope ni conoce `ERROR_CATALOG` |
| Traducción causa del dominio → código del catálogo | `vault.kernel.errores.MAPA_DE_FALLOS` + `traducir_fallo` (núcleo desde v40.34, para que el código instalado no copie la tabla); `vault_errors` la reexporta y `emit_fallo` la emite con traza. Un solo sitio: repartirla entre adaptadores es AP-57 cometido al cumplir AP-52 |
| Catálogo de tools expuesto por MCP | `scripts/vault_mcp_catalog.py` → `mcp/nodejs/tools-catalog.json` |
| Raíz del vault en runtime | `vault_io.get_vault_root()` / `set_vault_root()` |
| Cómo se detectó esa raíz (confianza) | `vault_io.vault_root_origin()` / `vault_root_is_confident()` |
| Contrato de tools (`tool-spec.json`) | `vault_io.tool_spec_path()` → `<vault>/00_System/`; `resolve_tool_spec()` con fallback legacy |
| Decisiones de arquitectura de este repo (ADR) | `docs/adr/NNNN-*.md`. Un comentario del código que cita un ADR apunta a uno que existe (AP-72, `vault_doc_sync --check`); un ADR aceptado se sustituye con uno nuevo, no se reescribe, y lo ya editado tras aceptarse lo declara `tests/test_propiedad_docs.py` con su motivo |
| Clase Diátaxis de cada documento de `docs/` y la que falta | `vault_registry.DOCS_DEL_REPO` + `HUECOS_DOCS_DEL_REPO`; `docs/README.md` publica el hueco |

---

## Comandos habituales

```bash
# Pre-commit hook — activa el cierre automático de drift (recomendado)
# Instalar (una vez): git config core.hooksPath .githooks
# Automáticamente ejecuta vault_fix_all antes de cada commit.

# Carril dev — cada commit en una rama de trabajo (docs/CARRILES.md).
# Los tests que alcanzan al cambio y las puertas rápidas. Si el cambio no tiene
# subconjunto honesto (kernel, conftest, pyproject, código sin mapa) el
# selector cae a la suite entera y dice por qué. Con --sin-suite no la lanza:
# sale con 3 y la suite queda como puerta pendiente del carril merge.
python scripts/vault_test_scope.py --changed --correr --sin-suite
python scripts/vault_gate.py --strict --nivel rapida

# Carril merge — antes de integrar en main: suite completa y todas las puertas.
# Cuatro workers y no `-n auto`, que mata a un worker (gw1) en la máquina de
# desarrollo. La serie queda para re-verificar un fallo que solo aparezca en
# paralelo (AP-44: un rojo de la corrida no es real hasta que la serie lo dice).
python -m pytest tests/ -q -n 4 --tb=short -p no:cacheprovider

# Para iterar: fuera los módulos que el perfil mide como lentos (los marca el
# conftest; `python -m vault.meta_toolkit.estandar.perfil_suite` los lista y
# `--refrescar` los vuelve a medir tras una corrida de merge). El carril `dev`
# ya los saca de su lista salvo el test que el cambio edita, y los nombra.
# NO sustituye a ningún carril.
python -m pytest tests/ -q -n 4 -m "not slow" --tb=short

# La casa de los vaults: donde viven, con su propio git
python scripts/vault_init.py --name mi-vault   # crea ~/.vault-master/mi-vault/ (Windows: %USERPROFILE%\.vault-master\mi-vault\)
python scripts/vault_init.py --list            # los vaults de la casa
# Todo vault nuevo nace versionado (casa o ruta personalizada): cada operación
# que escribe deja un commit en su repo, y volver a como estaba es volver a uno.
python scripts/vault_undo.py --commits         # las operaciones del vault
python scripts/vault_undo.py --to <sha> --force # el vault vuelve a ese commit
# La casa se cambia con VAULT_MASTER (lo publica `vault_entorno`).
# Un vault personalizado puede declararse en el repositorio original con un
# `.vault-path` en su raíz (lo escribe la persona; las tools solo lo leen) o
# por ruta con `vault_project --link <proyecto> --vault <ruta>`.

# Normas y marco de datos
python scripts/vault_norms.py --audit --root vault-sandbox   # audita el vault contra las normas
python scripts/vault_norms.py --check-framework              # guard anti-drift registro ↔ manifiesto
python scripts/vault_fundamentals.py --framework             # exporta el marco (JSON + MD)
python scripts/vault_fundamentals.py --matrix                # matriz concepto → métrica → tool

# Puertas en un clon recién hecho: `vault_gate` materializa el sandbox por su cuenta
# (`tests/sandbox_fixture.py --bootstrap`, lo mismo que hace la CI) si faltan los
# derivados gitignored de `vault-sandbox/00_System/`, y lo dice en `preparacion`.

# Catálogo MCP
python scripts/vault_mcp_catalog.py --check                  # falla si Python y JSON divergen
python scripts/vault_mcp_catalog.py --sync                   # regenera el JSON

# Presupuesto y variables de entorno (el registro canónico, con su help)
python scripts/vault_entorno.py --limites                    # tabla: default, valor actual, propósito
python scripts/vault_entorno.py --filtro timeout             # solo los presupuestos
python scripts/vault_entorno.py --json --filtro VAULT_ROOT   # para consumir

# Salud del vault de pruebas — sin `--root`: solo lo aceptan las tools que
# nombra la regla 1, y en este repo la autodetección ya resuelve `vault-sandbox/`.
# Para forzar otro destino, `VAULT_ROOT`.
python scripts/vault_audit.py                    # healthIndex + healthProfile por familia
python scripts/vault_quality_check.py --min-score 0.7
```

---

## Antes de cerrar un cambio

**Qué se exige depende del carril, y cada carril bloquea una cosa distinta.** El
registro es `vault.meta_toolkit.estandar.carriles` y `docs/CARRILES.md` lo publica derivado:

- **`dev`**: un commit en una rama de trabajo. Bastan los tests que alcanzan al cambio
  y las puertas de nivel `rapida`, con un presupuesto de dos minutos. No se le pide al
  desarrollo lo que solo decide un release.
- **`merge`**: integrar una rama en `main`. Todas las puertas y la suite completa.
- **`release`**: publicar. Es `merge` más el producto construido: wheel, SBOM y recibos
  QG. Corre en la CI y no frena el desarrollo.

Verde en las puertas no es verde en la suite. Cuántas puertas hay, y en qué nivel está
cada una, lo dice el registro `PUERTAS`, no este documento. Escribir aquí el número lo
convierte en una cifra a mano, que es AP-47. Si el pre-commit hook está instalado,
ejecuta `vault_fix_all` y el ciclo de drift se cierra en cada commit sin intervención
manual.

- [ ] Pre-commit hook instalado: `git config core.hooksPath .githooks`
- [ ] Carril `dev` en cada commit de la rama:
      `python scripts/vault_test_scope.py --changed --correr --sin-suite` y
      `python scripts/vault_gate.py --strict --nivel rapida`.
- [ ] Carril `merge` antes de integrar en `main`: `python scripts/vault_gate.py --strict`
      → todas verdes, y `python -m pytest tests/ -q -n 4 --tb=short -p no:cacheprovider` en verde.
- [ ] Las dos, **en serie y no a la vez**. Las comparten el sandbox: `vault_toolkit_audit`
      copia `vault-sandbox/` por cada línea de ejemplo de cada tool del catálogo, y si la suite
      está escribiendo ahí en ese momento la auditoría ve estado transitorio y publica
      deuda nueva que no existe. Medido el 2026-10-23: `25/26` con `toolkit_audit` en
      rojo por `DEBT_WOULD_GROW` de `vault_fix_all`, y `26/26` al correrla sola cinco
      minutos después, sin tocar una línea. El verde que vale es el de la corrida
      aislada; el paralelismo es una comodidad de quien las lanza, no una propiedad
      del repo.
- [ ] `git diff --stat vault-obsidian-architecture.md` sin borrados netos de contenido.
- [ ] Si tocaste una versión: banner del manifiesto, tabla de versiones, entrada de
      changelog con hash real, badge del `README.md` y `version` de `pyproject.toml`.
- [ ] Si añadiste una norma o un id de registro: guard + test que fallen cuando falte.

### Las puertas, una a una

El checklist completo y el porqué de cada puerta viven en [docs/PUERTAS.md](docs/PUERTAS.md).
`AGENTS.md` no repite las 31 filas: el contrato de agente no debe pagar en cada sesión
un texto que solo se consulta cuando una puerta falla. Se regenera con
`python scripts/vault_gate.py --fix-doc`; `--check-doc` falla si diverge y exige que
este enlace siga aquí.

## Cuatro cosas que el registro no puede decirte

Lo que sigue no sale de ningún campo y por eso está escrito: son decisiones y trampas
que costaron una tanda cada una.

**1. Un guard verde dice menos de lo que parece, y cada uno declara cuánto menos.**
`vault_criterios` (AP-57) mide dos cosas con alcances distintos. **En Python**, solo los
módulos que nombran `*.md` o filtran notas por sufijo `.md` (v41.25) —lo publica en
`modules_measured`/`modules_skipped`— y por copia sintáctica: un módulo puede reimplementar un criterio sin repetir una constante y no
lo verá. **En las fronteras de lenguaje** (v40.19) mide los ficheros de `FRONTERAS` —el
`.mjs`, la CI, el `Makefile`, el `.ps1`— y allí la exención no es importar al dueño, que no
se puede, sino **leer la pasarela**: el artefacto derivado por el que el criterio cruza.
El alcance se declara: un ejecutable de otro lenguaje fuera de toda zona sale como
`frontera_no_declarada`, porque un sitio donde una copia no se vería vale tanto como una
copia. Lo que sigue sin ver es el `.mjs` que reimplemente la decisión sin escribir la
constante. `vault_fuente_unica`
(AP-05) cubre el dato **tipado** escrito como `clave: valor`; la divergencia en prosa y
la del sinónimo (`ip:` frente a `direccion_ip:`) no las mide nadie, y por eso el catálogo
declara `cobertura_parcial` en vez de dar la norma por cubierta. `vault_norms_coherence`
(AP-55) mide **traza**, no enforcement: que la afirmación se pueda seguir hasta el código.

**2. Una cobertura se salda nombrando la norma en la función que la cumple.** No en la
cabecera del módulo —desde v40.16 el guard la descuenta— y no ampliando la baseline. Si
de verdad no la mide nadie, se declara `cobertura_descubierta` con el motivo escrito: una
norma que declara su hueco no cuenta como deuda nueva, porque declararse honestamente no
puede salir más caro que callarse. Y el grep sirve para **descartar**, nunca para
confirmar: `vault_audit` emite `"norm": "CN-01"` sobre un hallazgo de *scaffold*, así que
cerrar CN-01 con ese grep habría sido usar el criterio del propio guard — el AP-44 que
esa tool existe para detectar.

**3. Lo derivado no se edita a mano.** `docs/BLUEPRINT.md`, el índice de
`scripts/README.md`, las cifras de la documentación y el bloque de puertas de arriba se
regeneran (`--blueprint`, `--fix`, `--fix-doc`). Que lo escrito a mano se pierda es lo
que los mantiene honestos. Las secciones de `scripts/README.md` sí se escriben a mano.

**4. Una deuda que se salda no se borra.** Pasa a `saldada` con la versión que la cerró
(capa 7 del plano), y una baseline que encoge deja el fichero en pie con la lista vacía.
Una entrada borrada no se distingue de una que nadie volvió a mirar.

---

## Trabajar con las baselines (leer antes de tocarlas)

Varios guards llevan **baseline que solo puede encoger** — `vault_noop_audit` (AP-37),
`vault_blame_audit` (AP-51), `vault_error_contract` (AP-52), `vault_criterios` (AP-57),
`vault_ciclos` (AP-58), `vault_kernel` (AP-59) y la capa 4 de `vault_blueprint`, entre
otras. **Cuántas son exactamente lo dice `vault_blueprint._BASELINES`, no esta línea**:
hasta v40.20 aquí ponía «cinco» y ya eran diez, que es AP-47 cometido en el documento que
explica el mecanismo anti-drift. Derivar el conteo es el movimiento 2, declarado en la
capa 7 del plano. Todas aparecen en la capa 6, y una puerta falla si alguna baseline del
repo no está listada ahí: una deuda congelada que el plano no publica es una deuda que
nadie revisa.

1. **Se indexan por firma de sitio, no por línea** (desde v40.6). La firma es
   `módulo::función::hash del código normalizado`, y el hash sale de `ast.unparse`, así que
   comentarios, sangrado y posición desaparecen antes de hashearse. Desplazar un sitio ya
   **no** lo reporta como deuda nueva; cambiar el cuerpo del handler sí, y debe.

   Hasta v40.5 el índice era `módulo:línea` y esto era la trampa más cara del repo: insertar
   diez líneas de comentario encima de un sitio conocido lo reportaba como *nuevo* y al viejo
   como *resuelto*, y había que verificar tres condiciones a mano antes de cada `--freeze`.
   Pasó tres veces en una semana. **Esa receta manual ya no hace falta y no debe reintroducirse:**
   un guard cuya corrección depende de que una persona ejecute bien tres pasos no es un guard.

   Consecuencia directa: `--freeze` **se niega** a congelar sitios sin precedente y devuelve
   `DEBT_WOULD_GROW`. Congelar deuda nueva exige `--freeze --admitir-nuevos`, que además la
   lista en el envelope. Una baseline en formato viejo emite `MIGRATION_REQUIRED` en vez de
   leerse como vacía —que habría estrenado la deuda entera como nueva— y se migra con
   `--migrate`.

2. **Los detectores tienen falsos positivos por clase.** No conviertas a ciegas lo que
   listan. Medido en la tanda de v40.5, AP-52 marca al menos dos cosas que **no** son
   envelopes de error de una tool:
   - **Filas de un informe** — `vault_smoke` devuelve `{"tool": …, "ok": False, "problem": …}`
     por cada tool que falla el smoke. Es el dato del informe, no el fallo de `vault_smoke`.
   - **Cuerpos HTTP** — `vault_token_service` responde `self._send(404, {"ok": False, …})`.
     El contrato ahí es el de HTTP, no el del catálogo de errores.

   Convertir cualquiera de las dos rompería al consumidor en nombre de cumplir la norma.

3. **Una norma nueva sin cobertura no se congela: se le escribe el test.** La baseline
   existe para la deuda que ya estaba. Y desde v40.16 la capa 4 no acepta una mención de
   pasada como prueba: el código de la norma tiene que aparecer en el cuerpo de una
   función `test_*`.

---

## La regla 7 en la práctica

`vault_foreign_check --root <vault ajeno>` es la forma ejecutable de la regla 7. Exige
`--root` explícito y **rechaza cualquier ruta dentro de este repo**: con autodetección
caería en `vault-sandbox/` y saldría verde justo en el caso que la regla existe para
detectar. Sin un vault ajeno a mano, `--self-test` verifica que las cuatro negativas siguen
en pie.

Lo que ha destapado hasta ahora, ninguno reproducible en `vault-sandbox/`:

- Siete títulos de frontmatter compuestos sin escapar (v40.2), uno de ellos roto siempre.
- El criterio de "esto es documentación, no una nota" comparaba el **nombre exacto** del
  manifiesto, así que una copia archivada con sufijo de versión —que es lo que la
  no-derogación pide a los consumidores— aportaba decenas de enlaces rotos falsos (v40.5).
- Dos conflictos reales de AP-05 —`host_ip` y `pve_version` con valores distintos en dos
  notas del mismo servidor— que `vault-sandbox/`, generado por este repo, no puede
  exhibir (v40.15). `vault_fuente_unica` acepta `--root` para eso, en solo lectura.

Cuando midas un vault ajeno, **solo lectura**. Ninguna tool de escritura se ejecuta contra
material que no generó este repo sin que el dueño lo pida.
