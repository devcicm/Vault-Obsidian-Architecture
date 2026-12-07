# PLAN-CURE — Puesta en orden del repo y del vault

<!-- propiedad: CARLOS IVAN CM — revisión: manual — revisado: 2026-12-04 -->

> **Estado:** PLANEACIÓN. No se ejecuta nada sin el OK del responsable para cada sprint.
> Este documento es la planeación de los dos análisis del 2026-12-04 (análisis del repo y
> análisis de `B:\vault-dev-codex`); no añade trabajo nuevo fuera de ellos.
>
> **Rama:** `cure/voa-clear-repo`, en el worktree dedicado de esta sesión. Nace de
> `68e814b4` (que está 78 commits detrás de `origin/main`): el Sprint 0 la alinea.
>
> **Nota de commit:** este plan se commitea **después** del punto 0.1, para que sus
> cifras y los registros canónicos del worktree digan lo mismo (AP-47). Al commitearlo,
> registrar la clase del documento en `vault_registry.DOCS_DEL_REPO` (mismo tratamiento
> que `PLAN-DE-CIERRE.md`) y regenerar `docs/README.md` si el registro lo pide.

---

## 0. Estado de partida observado (2026-12-04)

### 0.1 El repo (`B:\Vault-Obsidian-Architecture`)

| Dato | Valor observado | Fuente |
|---|---|---|
| HEAD local | `68e814b4` — merge PR #6 (2026-12-02) | `git log` |
| `origin/main` | `86db6b79` — merge PR #13 (2026-12-03) | `git log origin/main` |
| Distancia | **78 commits detrás**; faltan los PR #7–#13 | `git rev-list --left-right --count` |
| Tools | 131 activas locales / **132 en `origin/main`** (101 expuestas por MCP en ambos) | `tools-catalog.json` + sesión ESC-9 del vault |
| ADRs | 15 locales / **23 en `origin/main`** | `docs/adr/` |
| Versión publicada | v41.27 (2026-11-16, `deda923a`); sin release desde entonces (`pyproject.toml` sigue en 41.27) | manifiesto + changelog + `pyproject.toml` |
| Working tree | solo `scripts/toolkit-audit-last.json` modificado (131 resultados: 128 OK + 3 NO-VERIFICABLE), generado sobre el código atrasado | `git status` + artefacto |
| Métricas | última observación de suite en `docs/METRICAS.md`: 2026-11-03 **[V]** — las corridas D6/D7 del 2026-12-02 no están registradas | `docs/METRICAS.md` |

### 0.2 El vault (`B:\vault-dev-codex`)

| Dato | Valor observado | Fuente |
|---|---|---|
| Rama activa | `collaboration-agent`, HEAD `f677179` (2026-12-03); árbol limpio | `git status` |
| Sin subir | **130 commits por delante** de `origin/collaboration-agent` (último push 2026-11-29); 145 por delante de `main` (`47e95eb`, 2026-11-27) | `git status -sb` / `rev-list` |
| Notas | 450 (sin `.history`; 37 snapshots aparte) | `vault_foreign_check` |
| Salud | 2.384 wikilinks, **1 sin resolver** (`[[CARLOS IVAN CM]]`); **0 conflictos AP-05**; 11 banderas, todas `applied`; 44 notas sin frontmatter, todas generadas (42 índices + `change-log.md` + `tool-contracts.md`) | `vault_foreign_check` + `vault_fuente_unica` |
| Estados | 206 `draft`, 74 `verified`, 42 `in-progress`, 39 `stub`, 19 `template`, 14 `archived`, 7 `implemented`, 1 `obsolete`, 48 sin estado (índices) | barrido de frontmatter |
| Derivados | `graph.json` y `search-index.json` frescos (2026-12-03); `index.md` y `hash-index.json` del 2026-12-02; `tag-index.md` y `tag-registry.json` del **2026-11-23**; `tool-spec.json` del **2026-11-17** (v41.27: 155 totales / 130 activas) | fechas de fichero |
| Ruido de sección | 26 ficheros `agent-vault-inventory-2026-11-08-*` dentro de `99_Index`; notas de proyecto (`seguimiento…`, `plano-maestro…`) en la raíz de `01_Projects` en vez de en su carpeta | listado |
| Rutas | 90 notas contienen rutas `C:/Users/...` de otra máquina; `VAULT-PURPOSE.md` apunta a la ruta de esa máquina anterior; sin `.vault-path` en el repo ni `00_System/.local/project-paths.json` en el vault | grep + lectura |
| Proyecto | `overview.md` sigue siendo el stub de `vault_onboard` v2 | lectura |
| Recuento del índice maestro | declara 386 notas (2026-12-02) frente a 450 físicas (313 en primer nivel + 137 en subcarpetas) — alcance sin explicar | `99_Index/index.md` + listado |

### 0.3 Contexto de los PR que el checkout local no tiene

Según las sesiones del vault (`04_Sessions/`), los PR #7–#13 ya cerraron o avanzaron:

- **PR #7** (2026-12-03, 8 sprints): H1/RDD-7 (historial de escritores), BUG-039/040/041/042/043, P7b (106/106 normas con test), P9 y P10, P8/RDD-10 (matriz de trazabilidad + `vault_metricas --trazabilidad`), P2b parcial (`--decided_by` en pattern/runbook, **B5 = 6**), P1b **[V]**.
- **PR #13 / ESC-9** (2026-12-03): D1 (worker reservado, ~270–320 ms por llamada), D2 (`content_stat`), inventario de cachés con guard, portabilidad (hook pre-commit multi-intérprete), limpieza de ramas/worktrees, CI 21/21, wheel reinstalada desde `main`.

Pendientes que esas sesiones dejan abiertos: D5 (piloto L9), RDD-1 (`createdAt` vs `created`),
`gaps.md` manual o derivado (resto de P11), ADR-0016 (opción A/B/C), P2b resto (B5 = 6),
RDD-10 (curar requisitos/tests con `relations:`), FLAG-011 (puerta de familia F10).

### 0.4 Resultado de la verificación (S0.3, 2026-12-04, sobre `86db6b79`)

**Cerrados por los PR #7–#13 (sus puntos se retiran del plan):**

- **ADR-0016**: aceptado (2026-12-03), opción B (veredicto medido por proceso).
- **RDD-1**: cerrado por **ADR-0017** — `created` es alias de lectura de `createdAt`, sin migración.
- **P2/P2b**: cerrado (2026-12-03), **B5 = 0** → el punto **5.1 se retira**.
- **P9**: cerrado (2026-12-03): F10 con guard (`tests/test_regresion_por_bug.py`) y RDD-20 cubierto por ADR-0016 → el punto **5.3 se retira**.
- **P10**: cerrado (2026-12-02).
- **P1b**: cerrado — `tests/test_identidad_escritores_p1b.py`.
- **H2**: cerrado — el pre-commit corre ruff y `tests/test_precommit_lint.py::test_la_seleccion_incluye_f821` fija que la selección incluye F821.

**Estado del repo verificado:**

- Suite: **9.311 tests**; puerta nueva `vault_silencio` (RDD-23/ADR-0019); ~175 scripts.
- Cruces: **37** (`arch-baseline.json` → `crossings`); los 2 módulos «sin hogar» están **admitidos** como `bridge_modules: 2` en la baseline.
- `rutas-baseline.json`: 21 sitios + 3 admitidos — la lectura local «16 → 22» era del checkout atrasado; el baseline encogió con los PR #7–#13.
- Ficheros grandes confirmados: `vault_mcp_catalog` 6.649 / `vault_onboard` 4.882 / `vault_audit` 4.447 líneas.
- METRICAS: última observación de suite 2026-11-03 (`ad66a3d`, 6.773 tests).

**Abiertos confirmados (siguen en su sprint):**

- `MAPA-CAPAS.md` sigue en «130» (l. 20) / «101 expuestas» (l. 31); `INVENTARIO-DE-CARACTERISTICAS.md` en «130 tools activas» (l. 40 y 200) → 3.1.
- `INVENTARIO-DE-PROCESOS.md`: P-02 sigue 🟡 parcial y PR-06 «abierto» → 3.1.
- P11 (p. ej. `docs/sdd/09-metrics.md` fija `healthScore >= 80`, que el código retiró por `healthIndex`) y P12 (erratas del Glosario) → 3.3 / 3.1.
- P8 (RDD-10) parcial: la matriz existe; falta la decisión del responsable y la curación de requisitos → 5.2.
- D5 (arnés `audits/piloto-l9/arnes_piloto_l9.py` preparado) y D3/Linux (ADR-0023) → S8.

**Consecuencia para S4:** v41.28 ya no arrastra decisiones de 3.4 (están tomadas); lleva los arreglos de docs (3.1), la puerta de conteos (3.3) y lo que el responsable añada.

---

## 1. Principios del plan

1. **Comprobar antes de corregir (AP-44).** La mitad de los hallazgos se midió sobre el
   checkout atrasado o sobre notas del vault; el Sprint 0 los re-verifica contra
   `origin/main` y este plan se ajusta con lo que salga.
2. **Las reglas de la casa no se negocian:** `vault-sandbox/` para toda ejecución;
   no-derogación (nada se borra: `superseded_by`/`archived`); registro canónico antes que
   doc; ciclo síntoma → norma → guard + audit + heal → test; enforcement real (nunca
   `manual`); lo derivado se regenera con su dueño; baselines que solo encogen.
3. **Carriles:** `dev` en cada commit; `merge` al cierre de cada sprint (puertas completas
   y suite en serie, nunca en paralelo con las puertas); `release` solo en el Sprint 4.
4. **Anti-Goodhart:** B5, cruces y demás cifras bajan con escritores y puertos reales, no
   rellenando notas ni moviendo ficheros para mover la cifra (lección ya registrada en el
   vault al cerrar el PR #7).
5. **El vault es irreemplazable:** cada operación de escritura deja commit en su repo
   (`vault_undo` como red); el vault se empuja a su remoto al cierre de cada sprint que
   lo toque.
6. **Decisiones del responsable (AP-64):** los puntos marcados **[DEC]** no se ejecutan
   sin su orden explícito.

## 2. Cómo leer este plan

- Cada punto lleva etiqueta de ámbito: `[repo]` (Vault-Obsidian-Architecture), `[vault]`
  (vault-dev-codex), `[ambos]`.
- **[V]** = dato a re-verificar en el Sprint 0 (viene del checkout atrasado o de una nota
  del vault; los PR #7–#13 pueden haberlo cerrado o cambiado).
- **[DEC]** = requiere decisión del responsable antes de ejecutarse.
- Cada punto tiene la misma estructura: **Qué · Por qué · Cómo · Evidencia · Cierre ·
  Riesgos**. «Cierre» es el criterio de hecho verificable del punto.
- Cada sprint cierra con: commits en esta rama + carril `merge` en serie + una sesión
  (nota en `04_Sessions/` del vault) + observación en `docs/METRICAS.md` si el sprint
  movió una cifra.

## 3. Definición de Hecho global (DoD)

- Carril `dev` verde en cada commit; carril `merge` verde al cerrar el sprint; CI del PR
  verde (es el árbitro final del merge).
- Ninguna cifra escrita a mano que diverja de su registro canónico (AP-47).
- Ningún derivado editado a mano; toda cifra nueva vive en un registro con dueño.
- Baselines solo encogen; cualquier admisión nueva lleva motivo y dueño escritos.
- El vault queda respaldado (push) y en verde de `vault_foreign_check` al cierre.
- Este plan termina con: `main` en v41.28 publicada, el vault migrado a v41.28, y la
  deuda restante congelada con motivo o planificada en el siguiente ciclo.

---

## 4. Sprints

### Sprint 0 — Una sola verdad (día 1)

**Objetivo:** que todo el trabajo posterior se apoye en `origin/main` y en hallazgos
re-verificados, no en la lectura atrasada del 2026-12-04.

**Estimación:** 2–3 h (sin contar CI).

#### 0.1 `[repo]` Alinear esta rama y el checkout principal con `origin/main`
- **Qué:** traer `cure/voa-clear-repo` del punto `68e814b4` a `86db6b79` (merge PR #13),
  y hacer lo mismo en el checkout principal `B:\Vault-Obsidian-Architecture`.
- **Por qué:** los PR #7–#13 ya cerraron hallazgos que este plan hereda; planear sobre el
  estado atrasado duplica trabajo y puede reabrir lo cerrado.
- **Cómo:** en el checkout principal, apartar primero el artefacto sucio (ver 0.2);
  `git fetch origin`; `git merge --ff-only origin/main` en `main`. En este worktree:
  `git merge --ff-only origin/main` (la rama no tiene commits propios todavía, es
  fast-forward puro).
- **Evidencia:** `git log -1` = `86db6b79` en ambos; `git status` limpio.
- **Cierre:** catálogo con 132 tools / 101 MCP; 23 ADRs en `docs/adr/`; carril `dev`
  verde en el worktree.
- **Riesgos:** el artefacto sucio puede chocar con el de `origin/main` → se descarta, es
  derivado y se regenera (0.2).

#### 0.2 `[repo]` Resolver el artefacto generado sucio
- **Qué:** decidir qué hacer con `scripts/toolkit-audit-last.json` modificado en el
  checkout principal.
- **Por qué:** es derivado y está generado contra código atrasado (131 resultados);
  commitearlo fijaría una cifra falsa en git.
- **Cómo:** descartar la modificación local, sincronizar (0.1) y regenerarlo con su
  dueño (`vault_toolkit_audit`). Decisión pendiente de fondo: ¿se versiona o se ignora?
  **[DEC]** — un derivado versionado se regenera en cada corrida, nunca a mano.
- **Evidencia:** `git status` limpio; el artefacto regenerado coincide con el catálogo.
- **Cierre:** árbol limpio en el checkout principal.
- **Riesgos:** si el pre-commit hook regenera derivados, el fichero puede cambiar en
  cada commit — por eso la decisión [DEC] importa antes de seguir.

#### 0.3 `[repo]` Re-verificación de hallazgos contra `origin/main`
- **Qué:** sellar cada hallazgo de los dos análisis con su estado real sobre
  `origin/main`: abierto / cerrado por PR #7–#13 (con cuál) / cambiado. Entregable: la
  columna «Estado verificado» de la matriz de §7 de este plan, actualizada in situ con
  fecha y commit.
- **Por qué:** el método de la casa es comprobar antes de corregir; este plan hereda
  hallazgos de un checkout 78 commits atrás y de notas del vault que describen trabajo
  que este checkout no tiene.
- **Cómo:** para cada fila de §7: grep/lectura sobre `origin/main` + contraste con las
  sesiones del vault (promoción del PR #6, cierre por sprints del PR #7, ESC-9 del PR
  #13). Los hallazgos ya cerrados se retiran de su sprint con la evidencia.
- **Evidencia:** matriz sin celdas vacías; cada estado lleva su evidencia (commit, PR o
  fichero).
- **Cierre:** ningún punto del plan queda «asumido»: todo queda «verificado» o
  «descartado con motivo».
- **Riesgos:** bajo; es trabajo de lectura.

#### 0.4 `[repo]` Observación de partida en METRICAS
- **Qué:** registrar la observación de partida (suite, puertas, cruces, B5) con fecha y
  commit, vía `vault_metricas` (dueño del formato y del histórico).
- **Por qué:** sin línea base no se puede demostrar que esta «cura» mejora nada; la
  última observación de suite es del 2026-11-03 [V].
- **Cómo:** tomar como observación la corrida del CI del PR #13 (ya existe y es
  verificable) o lanzar la suite local (~19 min) **[DEC]**; `vault_metricas --doc`
  regenera el derivado.
- **Evidencia:** observación nueva en el histórico; `vault_metricas --check --strict`
  verde.
- **Cierre:** línea base registrada antes de tocar nada.
- **Riesgos:** la suite local compite con el sandbox — si se lanza, en serie.

#### 0.5 `[repo]` Ramas y worktrees pendientes de ESC-9 **[DEC]**
- **Qué:** cerrar la limpieza que la sesión ESC-9 dejó a medias: la rama remota
  `trabajo/esc-9` espera el OK del responsable para borrarse, y el worktree
  `B:/voa-trabajo` quedó en HEAD separado sobre `origin/main`.
- **Por qué:** la sesión lo deja explícito: «la rama remota espera el OK del responsable».
- **Cómo:** con OK, `git push origin --delete trabajo/esc-9`; decidir el destino del
  worktree (mantener como único worktree de trabajo o eliminarlo); anotar ambos en
  `B:/voa-registro/HISTORIAL-RAMAS-Y-WORKTREES.md`.
- **Evidencia:** `git ls-remote --heads origin` sin ramas de PRs cerrados; historial
  actualizado.
- **Cierre:** sin ramas huérfanas; cada punta borrada anotada con su motivo.
- **Riesgos:** borrar una rama que alguien aún usa — por eso es [DEC].

#### 0.6 `[repo]` Commitear este plan
- **Qué:** commit de `docs/PLAN-CURE.md` en esta rama, después de 0.1.
- **Cómo:** registrar la clase del documento en `vault_registry.DOCS_DEL_REPO`,
  regenerar los derivados de documentación que apliquen, y cerrar con el carril `dev`
  del cambio (docs).
- **Evidencia:** `vault_doc_sync --check --strict` y `vault_doc_counts --check --strict`
  verdes.
- **Cierre:** el plan es parte de la rama y viaja con ella.
- **Riesgos:** commitearlo antes de 0.1 haría que sus cifras diverjan de los registros
  del worktree — por eso el orden.

**Cierre del Sprint 0:** rama alineada, matriz verificada, línea base registrada, plan
commiteado. Sesión en el vault + push.

---

### Sprint 1 — Respaldo e higiene del vault (día 1–2)

**Objetivo:** que el vault —la memoria de este proyecto— deje de vivir solo en una
máquina y quede higiénico: sin enlaces rotos, sin rutas de otra máquina en sus notas
vivas, sin material histórico en la sección de índices, y con sus derivados al día.

**Estimación:** 3–4 h.

#### 1.1 `[vault]` Subir los 130 commits pendientes
- **Qué:** `push` de `collaboration-agent` a `origin`, y decidir la integración a `main`
  del vault **[DEC]** (¿PR como los lotes anteriores, o push directo a `main`?).
- **Por qué:** cuatro días de trabajo —sesiones ESC-9 y PR #13, bugs, ADRs 006–007,
  auditorías del 2026-12-02— viven solo en esta máquina. Todo este plan depende de esa
  memoria.
- **Cómo:** `git -C B:\vault-dev-codex push origin collaboration-agent`; verificar
  `ahead 0`; abrir PR a `main` si esa es la decisión.
- **Evidencia:** `git status -sb` muestra la rama sin «ahead»; el remoto contiene
  `f677179`.
- **Cierre:** respaldo verificable (clone fresco o `git log origin/collaboration-agent`
  con la punta local).
- **Riesgos:** bajo — el remoto va 130 atrás sin divergir, es fast-forward.

#### 1.2 `[vault]` El único wikilink sin resolver
- **Qué:** resolver `[[CARLOS IVAN CM]]` en `relations.decided_by` de la sesión ESC-9.
- **Por qué:** es el único wikilink roto del vault (sobre 2.384); las `relations`
  alimentan el grafo y la trazabilidad (P8/RDD-10), y un objetivo de persona roto
  contamina ambas.
- **Cómo:** **[DEC]** opción A (recomendada si el contrato de tipos lo admite): crear la
  nota de persona y dejar el wikilink. Opción B: quitar los corchetes y dejar el nombre
  plano. Verificar primero qué tipo de nota admite el estándar para personas.
- **Evidencia:** `vault_foreign_check` con 0 wikilinks sin resolver tras regenerar
  índices.
- **Cierre:** 0 sin resolver; el enlace (si se crea la nota) es útil para el grafo.
- **Riesgos:** crear una nota de un tipo no contemplado rompería el contrato — verificar
  antes.

#### 1.3 `[vault]` Rutas de máquina y vínculo repo ↔ vault
- **Qué:** actualizar `VAULT-PURPOSE.md` (tabla de localizaciones con roles, no rutas
  absolutas de máquina) y declarar el vínculo entre repo y vault.
- **Por qué:** la nota viva del vault apunta a una ruta absoluta de otra máquina.
  Y ni el repo tiene `.vault-path` ni el vault tiene `00_System/.local/project-paths.json`,
  que es donde `project.md` dice que vive la ruta local (AP-63). Hoy el vínculo solo
  existe en la cabeza del agente (`VAULT_ROOT` manual).
- **Cómo:** reescribir la tabla de `VAULT-PURPOSE.md` sin rutas absolutas; crear
  `00_System/.local/project-paths.json` con las dos rutas de esta máquina (queda fuera
  de git por diseño) o ejecutar `vault_project --link` desde el repo; opcionalmente
  `.vault-path` en la raíz del repo **[DEC]** (lo escribe la persona; las tools solo lo
  leen).
- **Evidencia:** ninguna nota viva de sistema contiene rutas absolutas de máquina; el
  vínculo es resoluble por tool.
- **Cierre:** un agente nuevo en otra máquina puede reconstruir el contexto sin conocer
  la historia.
- **Riesgos:** las 90 notas históricas con `C:/Users` **no se tocan aquí** — son
  evidencia citada (ver 2.1).

#### 1.4 `[vault]` Sacar los inventarios históricos de `99_Index`
- **Qué:** mover los 26 ficheros `agent-vault-inventory-2026-11-08-*.md` de `99_Index/`
  a `10_Migrated/` (o marcarlos `status: archived` si el movimiento no procede) **[DEC]**
  destino exacto.
- **Por qué:** `99_Index` es la sección de índices vivos; su contenido mayoritario es
  material histórico del 2026-11-08 que ensucia el índice maestro y el grafo.
- **Cómo:** mover con las tools del vault (preserva `id` y deja fila en `move-log.json`);
  `10_Migrated` es sección `no_borrar` en `reglas.json`, así que nada se pierde.
- **Evidencia:** los 26 ficheros existen en la nueva ubicación con el mismo `id`;
  `99_Index` regenerado sin ellos.
- **Cierre:** `99_Index` solo contiene índices y notas vivas.
- **Riesgos:** bajo — los wikilinks resuelven por nombre de fichero, que no cambia.

#### 1.5 `[vault]` Notas de proyecto a su carpeta
- **Qué:** mover `01_Projects/vault-obsidian-architecture-seguimiento-de-pendientes.md`
  y `01_Projects/plano-maestro-integraciones-y-arquitectura-ddd-voa.md` dentro de
  `01_Projects/vault-obsidian-architecture/`.
- **Por qué:** el índice del proyecto solo ve 2 notas (overview y project), pero el
  seguimiento vivo del proyecto está en la raíz de la sección, fuera de su carpeta.
- **Cómo:** mover con tools; regenerar los índices de `01_Projects`.
- **Evidencia:** el índice del proyecto lista las notas reales del proyecto.
- **Cierre:** `01_Projects/` queda: scaffold + índice + carpeta del proyecto con todo
  dentro.
- **Riesgos:** bajo; mismo argumento de resolución por nombre.

#### 1.6 `[vault]` Regenerar derivados e índices
- **Qué:** refrescar los derivados atrasados con sus dueños: `tag-index.md` y
  `tag-registry.json` (del 2026-11-23), `hash-index.json` e `index.md` del maestro (del
  2026-12-02), tras los movimientos de 1.4/1.5.
- **Por qué:** hay notas de diciembre sin reflejar; y el índice maestro declara 386 notas
  frente a 450 físicas sin explicar el alcance del recuento.
- **Cómo:** herramientas dueñas (`vault_tags`, regeneradores de índices), nunca a mano;
  después `vault_foreign_check` y `vault_fuente_unica --check` como control de que nada
  se rompió.
- **Evidencia:** sin derivado con fecha anterior a la última nota que afecta; el recuento
  del índice maestro coincide con el físico o declara su alcance.
- **Cierre:** control verde en ambas tools de lectura.
- **Riesgos:** `vault_tags_rebuild` borró `canonical_tags` una vez (BUG-046 en el vault,
  fase `fixed` **[V]**) — verificar que la corrección está en la versión aplicada antes
  de correrlo.

**Cierre del Sprint 1:** vault respaldado en su remoto, 0 wikilinks rotos, vínculo
repo↔vault declarado, `99_Index` limpio, derivados frescos. Sesión + push + carril
`merge` del worktree si hubo commits de repo.

#### Registro de ejecución del Sprint 1 (2026-12-04)

**Ejecutado y verificado:** S1.1 push en dos oleadas (`861d0e6..f677179`, luego
`f677179..03bfb92`); S1.2 nota de persona con alias — el wikilink de persona resuelve;
S1.3 `vault_project --link` (escribió `00_System/.local/project-paths.json`) y
actualización de `VAULT-PURPOSE.md` por `vault_append`; S1.4-bis 26 inventarios movidos
a `99_Index/historico-2026-11-08/`; S1.5 dos notas de proyecto a su carpeta (nombre de
fichero preservado, `links_updated: 20`); S1.6 `vault_master_index` + `vault_reindex
--graph` (452 nodos, 1952 aristas). **Verificación:** `vault_foreign_check` — **0
wikilinks sin resolver** sobre 2.417; `vault_fuente_unica` — 0 conflictos AP-05; DEC
resueltas: 0.2 (versionado/regenerado por su dueño), 0.5 (rama `trabajo/esc-9` borrada
y anotada en `B:/voa-registro/HISTORIAL-RAMAS-Y-WORKTREES.md`), 1.2 (nota de persona),
1.4-bis (subcarpeta histórica en la misma sección).

**Incidentes observados (no se arreglan en este changeset — candidatos a bug/mejora):**

1. `vault_move` agotó `TOOL_TIMEOUT` (60 s) en el primer movimiento en frío sobre 450
   notas: la escritura se completó (atomicidad `os.replace`) pero la fila del
   change-log no llegó a escribirse. Mitigación aplicada: `VAULT_TOOL_TIMEOUT=300`.
2. `vault_move` no re-enlaza automáticamente los wikilinks entrantes al mover: 11
   enlaces a la nota de seguimiento quedaron rotos; detectados por
   `vault_foreign_check` y reparados restaurando el nombre de fichero original dentro
   de la subcarpeta.
3. `vault_append` no soporta `@file:` (a diferencia de `vault_write`) y escribió el
   literal; corregido en el momento.
4. Los movimientos a `10_Migrated` fueron frenados por `reglas.json` (`no_borrar`) y
   por CN-02: la gobernanza del vault funcionó contra el plan; motivó la DEC 1.4-bis.
5. Residual: `tag-index.md` (2026-11-23) sin herramienta que lo regenere en la CLI
   aplicada — se lleva a S2/revisión de tools de tags.

---

### Sprint 2 — Triaje del vault y contraste (día 2–3)

**Objetivo:** que el vault se pueda leer sin tropezar con auditorías cerradas que se
ven abiertas, y que el desfase de versión quede declarado en vez de implícito. Además,
dejar registrado el contraste de la regla 7 que el release del Sprint 4 necesita.

**Estimación:** 3–4 h (el triaje puede fraccionarse).

#### 2.1 `[vault]` Triaje de `19_Audits` (140 notas)
- **Qué:** clasificar las auditorías en vivas / superadas / históricas, con
  `superseded_by` apuntando a la nota o PR que cerró cada hallazgo; mantener un índice
  corto de «auditorías vivas».
- **Por qué:** 140 ficheros (31% del vault) sin triaje hacen que hallazgos cerrados se
  lean como abiertos. Ejemplo ya observado: H1 (RDD-7) quedó marcado «alta» el 2026-12-02
  y el sprint 1 del PR #7 lo cerró el mismo día — ambas notas conviven sin cruzarse.
- **Cómo:** por lotes con fecha (primero las del 2026-11-08, luego diciembre): para cada
  auditoría, ¿su hallazgo está en `origin/main`?, ¿qué PR/nota lo cerró? — anotar y
  marcar. Las auditorías de análisis estructural (formas normales, ubicación,
  identificación) quedan vivas hasta que el responsable decida.
- **Evidencia:** `19_Audits/index.md` con estado por nota; ninguna cerrada sin marca.
- **Cierre:** el conjunto «vivas» es pequeño y accionable; el resto queda histórico con
  enlace a lo que lo cerró.
- **Riesgos:** el triaje manual es lento — por lotes; no promete cerrarse en un día.

#### 2.2 `[vault]` Nota de estado del repo y fin del stub
- **Qué:** enriquecer `01_Projects/vault-obsidian-architecture/overview.md` (hoy stub de
  `vault_onboard` v2) con el estado real: commit de referencia, versión publicada vs
  `main` sin release, tools, ADRs; y acordar que se actualiza al cierre de cada sesión.
- **Por qué:** cierra el desfase de versión (el vault aplica v41.27 y documenta trabajo
  sin release) con una declaración explícita y fechada, en vez de una ambigüedad que
  un agente futuro podría leer mal.
- **Cómo:** con `vault_project_overview` / `vault_write`; referencia, no redeclaración
  (AP-05): los datos canónicos viven en el repo, la nota los cita con fecha y commit.
- **Evidencia:** overview sin el texto de stub; datos con fecha y fuente.
- **Cierre:** un agente que abra el vault sabe en qué estado está el repo sin preguntar.
- **Riesgos:** convertirse en otra cifra manual — por eso se actualiza por ceremonia de
  cierre de sesión, no a mano suelta.

#### 2.3 `[ambos]` Contraste de la regla 7 con recibo
- **Qué:** correr `python scripts/vault_foreign_check.py --root B:\vault-dev-codex
  --registrar-contraste` desde el worktree ya alineado (post-S0), y guardar el informe
  fuera del vault.
- **Por qué:** la regla 7 exige contraste contra un vault ajeno antes de release; este
  vault es el ajeno real del proyecto y hoy mide 1 enlace roto y 0 conflictos AP-05.
  El recibo fechado es insumo directo del Sprint 4.
- **Cómo:** después de S1 (para que el recibo mida el vault ya higienizado); si S1 lo
  cambia, re-correr antes del release.
- **Evidencia:** recibo con fecha en el repo; informe JSON guardado.
- **Cierre:** el release de S4 tiene su contraste de regla 7 registrado.
- **Riesgos:** registrar el recibo antes de S1 mediría el estado sucio — el orden
  importa.

#### 2.4 `[vault]` Regla de promoción de `draft`
- **Qué:** acordar y escribir (en `VAULT-PURPOSE.md` o en `reglas.json` **[DEC]**
  ubicación) cuándo una nota pasa de `draft` a `verified`: solo tras re-verificación
  contra el repo, nunca en bloque.
- **Por qué:** 206 de 450 notas son `draft`; sin regla explícita, `verified` (74) pierde
  significado o se infla hasta no decir nada.
- **Evidencia:** regla escrita en el lugar decidido.
- **Cierre:** la siguiente promoción que ocurra en el vault cita la regla.
- **Riesgos:** la promoción masiva sería Goodhart del campo `status` — el plan la
  prohíbe explícitamente.

**Cierre del Sprint 2:** auditorías triadas, estado del repo declarado en el vault,
recibo de regla 7 registrado, regla de estados escrita. Sesión + push.

#### Registro de ejecución del Sprint 2 (2026-12-04)

**Ejecutado y verificado:** S2.1 triaje de las 139 auditorías sobre inventario con
metadatos (`teseo/audits-inventario.json`): **6 vivas**, **4 superadas** con
`superseded_by` aplicado vía `vault_supersede` (auditoría de copias→su cierre;
compact-agent-memory, data-engineering y greenfield-brownfield→sus notas
`sucesora-de-…`), ~40 registros de cierre y ~89 históricas de dos eras (Oct 29–30 y
Nov 7–16) marcadas para re-verificar contra `origin/main` antes de usar — ver la nota
[[triaje-de-auditorias-2026-12-04-vivas-superadas-y-registros]] en el vault. S2.2
`overview.md` enriquecido por `vault_project_overview` (fin del stub: estado del repo
al `86db6b79`, 132 tools, v41.28 pendiente, convención de mantenimiento por sesión).
S2.3 recibo de la regla 7 registrado en `docs/contrastes/ultimo-contraste.json` sobre
el vault ya higienizado: **0 wikilinks sin resolver / 2.432, 0 ilegibles, 454 notas**.
S2.4 regla de promoción de estados escrita en `VAULT-PURPOSE.md` (DEC con ubicación
por defecto: draft→verified solo con re-verificación citando commit; cierres con
`superseded_by`). Sesión del run registrada en `04_Sessions/sesion-2026-12-04-plan-cure-s0-s2-teseo`.
**Incidente menor corregido:** la regla se appendió con un wikilink al nombre corto de
la nota de triaje; el oráculo lo cazó (1 sin resolver) y se corrigió al nombre real.
**Push del vault:** `03bfb92..02cebb7`.

---

### Sprint 3 — Documentación del repo al día (día 3–4)

**Objetivo:** que la documentación manual del repo vuelva a decir la verdad y que deje
de poder mentir: cifra canónica donde corresponde y puerta nueva donde hoy solo hay
prosa.

**Estimación:** 3–5 h.

#### 3.1 `[repo]` Cifras manuales divergentes
- **Qué:** alinear `docs/architecture/MAPA-CAPAS.md` (dice 130 tools / 100 expuestas),
  `docs/INVENTARIO-DE-CARACTERISTICAS.md` (dice 130) y `docs/INVENTARIO-DE-PROCESOS.md`
  (P-02 «ronda» marcado parcial aunque la skill `vault-sesion` ya llama a `vault_ronda`)
  con el catálogo y la realidad post-PR #13 — todo tras la verificación de 0.3 **[V]**.
- **Por qué:** el repo presume que lo derivado no envejece porque no se edita a mano;
  estas tres piezas son manuales y ya envejecieron una vez (la tool 132 nació el
  2026-11-30 y ninguna lo refleja).
- **Cómo:** las cifras las arregla su dueño (`vault_doc_counts --fix`) donde aplique;
  el resto, corrección manual puntual — y el hueco estructural se ataca en 3.3, no aquí.
- **Evidencia:** `vault_doc_counts --check --strict` verde; lectura de las tres piezas
  sin cifras divergentes.
- **Cierre:** ninguna cifra manual diverge del catálogo.
- **Riesgos:** arreglar a mano sin norma garantiza que vuelva a pasar — por eso 3.3
  existe y este punto no se considera «cerrado» solo con el arreglo.

#### 3.2 `[repo]` METRICAS al día
- **Qué:** registrar las corridas pendientes: la suite D6/D7 del 2026-12-02 (7 rojos de
  no-conducta, corregidos en `95e557ab` **[V]**), la del CI del PR #13, y la observación
  de partida de 0.4 si fue otra.
- **Por qué:** el histórico de observaciones solo crece (lo vigila su puerta); lleva
  desde el 2026-11-03 sin observación de suite mientras el repo avanzó 78 commits.
- **Cómo:** `vault_metricas` como dueño; `--doc` regenera `docs/METRICAS.md`;
  `--check --strict` verifica.
- **Evidencia:** histórico sin huecos; puerta de métricas verde.
- **Cierre:** cualquier lector puede reconstruir la salud del repo por fechas.
- **Riesgos:** bajo; es registro, no medición nueva.

#### 3.3 `[repo]` Puerta para los conteos sueltos (resto de P11)
- **Qué:** norma nueva + guard + test (ciclo completo, regla 4) que vigile las cifras
  que hoy solo viven en prosa manual de `docs/` y que `vault_doc_counts` no cubre.
- **Por qué:** 3.1 sin norma se rompe otra vez; «una corrección puntual sin norma que la
  sostenga se vuelve a romper» está escrito en el propio AGENTS.md como fallo histórico
  del repo.
- **Cómo:** identificador nuevo AP/PAT con enforcement real (nunca `manual`); registro
  antes que doc (regla 3); test en `normas/<código>/`; alcance inicial: los conteos de
  los tres ficheros de 3.1, no todo `docs/` de golpe.
- **Evidencia:** la puerta falla si se reintroduce una cifra divergente (test que lo
  demuestre).
- **Cierre:** norma con guard + audit + heal + test; `vault_blueprint` regenerado.
- **Riesgos:** sobre-alcance del guard — empezar pequeño y declarar cobertura parcial
  honesta si no cubre todo.

#### 3.4 `[repo]` Decisiones del responsable **[DEC]** (sin código)
- **Qué:** decidir y anotar, con fecha, el resto de pendientes etiquetados «decide el
  responsable» en el plan de cierre. ADR-0016 (opción B) y RDD-1 (ADR-0017) ya están
  decididos — verificado en S0.3. El principal vivo: qué test valida cada requisito
  (RDD-10, alimenta 5.2).
- **Por qué:** bloquean el contenido de v41.28 (S4) y el trabajo de S5.
- **Cómo:** una línea de decisión por tema en el ADR/RDD correspondiente; el código que
  derive de ellas va en S5, no aquí.
- **Evidencia:** documentos actualizados con decisión y fecha.
- **Cierre:** cero pendientes «decide el responsable» sin fecha.
- **Riesgos:** decidir sin datos — para RDD-1 hay evidencia en el vault (la nota de
  formas normales lo analiza).

**Cierre del Sprint 3:** docs sin deriva, métricas al día, puerta nueva con test,
decisiones fechadas. Sesión + push + carril `merge`.

---

### Sprint 4 — Release v41.28 y migración del vault (día 4–5)

**Objetivo:** publicar el trabajo acumulado desde v41.27 y dejar a los dos repos
contando la misma versión.

**Estimación:** 2–3 h de trabajo local (la CI manda el ritmo).

#### 4.1 `[repo]` Cierre de versión
- **Qué:** checklist de versión de AGENTS.md: banner del manifiesto, tabla de versiones,
  entrada de changelog con hash real, badge del `README.md`, `version` de `pyproject.toml`;
  más `vault_changelog_check` y regeneración del plano (`vault_blueprint --blueprint`).
- **Por qué:** `main` lleva los PR #7–#13 sin versión publicada; cada día sin release
  agranda el bulto y el riesgo del siguiente.
- **Evidencia:** `vault_changelog_check --check --strict` verde; hash real en el
  changelog.
- **Cierre:** v41.28 lista para el carril `release`.
- **Riesgos:** el `pending` del changelog contradiciendo a git — la puerta lo caza.

#### 4.2 `[repo]` Carril merge + release
- **Qué:** puertas completas en serie + suite (`pytest -n 4`, nunca `-n auto`); PR a
  `main`; CI 21/21; carril `release` en CI (wheel, SBOM, recibos QG).
- **Evidencia:** CI verde en el PR; tag v41.28; product gates (`clean_install`,
  `memory_e2e`) en PASS.
- **Cierre:** v41.28 publicada e instalable.
- **Riesgos:** rojos que solo aparecen en paralelo — la serie es la que vale (AP-44).

#### 4.3 `[vault]` Migración del vault a v41.28
- **Qué:** aplicar v41.28 al vault con su mecanismo de migración (el mismo que registró
  `v41.25->v41.27@2026-11-24` en `00_System/standard-version.json`); regenerar
  `tool-spec.json` y `tool-contracts.md`; actualizar la nota de estado de 2.2.
- **Por qué:** cierra el desfase vault ↔ repo; el vault queda gobernado por la versión
  que sus propias notas describen.
- **Evidencia:** `standard-version.json` = v41.28 con su migración registrada; derivados
  de contratos regenerados (132 tools activas).
- **Cierre:** contraste de 2.3 re-corrido si el release cambió mediciones.
- **Riesgos:** la migración toca frontmatter de notas — el vault es versionado por git
  y `vault_undo` existe; probar en una copia primero si la migración es grande.

#### 4.4 `[ambos]` Registro cruzado
- **Qué:** sesión en el vault del release; observación en METRICAS; push del vault;
  changelog del repo cerrado con el hash del merge.
- **Cierre:** los dos repos cuentan la misma historia, con hashes reales y sin
  `pending`.

**Cierre del Sprint 4:** v41.28 publicada, vault migrado y respaldado, registros
cruzados. Este sprint cierra la «cura» propiamente dicha; S5–S8 son deuda planificada.

---

### Sprint 5 — Trazabilidad: RDD-10 y resto de P11 (semana 2)

**Objetivo:** que la trazabilidad requisito → test → ADR sea real de punta a punta, no
una matriz vacía.

> **Ajuste S0.3:** P2/P2b (B5 = 0) y FLAG-011 están cerrados en `origin/main`; el sprint
> queda reducido a RDD-10 y al resto de P11.

**Estimación:** 6–10 h.

#### 5.1 `[repo]` P2b — `relations:` en el resto de tipos (B5 6 → 0) — **RETIRADO en S0.3**
- **Verificado:** P2/P2b cerrado (2026-12-03), **B5 = 0**. Se conserva el punto como
  registro de la verificación; nada que ejecutar.
- **Qué:** decidir qué relación es legítima en ADR, Session, Incident, SLO, NCR y Risk
  (pendiente de decisión desde el PR #7), extender el escritor de `relations:` y los
  dorados con el patrón ya usado en pattern/runbook (`--decided_by`,
  `relaciones.decidida_por`).
- **Por qué:** B5 quedó en 6 tras el P2b parcial; bajarla rellenando notas a mano sin
  escritor es Goodhart — la lección quedó registrada en el vault.
- **Ciclo:** decisión → escritor → dorados → test de brecha.
- **Evidencia:** B5=0 con escritores reales; dorados nuevos en `tests/dorados/`.
- **Cierre:** ninguna brecha de relations sin escritor que la cubra.
- **Riesgos:** el dominio de `implements` (code/infrastructure/flow) no es un tipo del
  SDD — no forzarlo (misma lección).

#### 5.2 `[repo]` RDD-10 — curar requisitos y tests existentes
- **Qué:** los requisitos y tests anteriores a `relations:` no están conectados (medido
  el 2026-12-03 en el vault: 8 requisitos, 0 con test que lo valide). Decidir si se
  curan con escritura asistida o con re-guard **[DEC]**.
- **Por qué:** la matriz de trazabilidad ya existe (`relaciones.matriz_de_trazabilidad` +
  `vault_metricas --trazabilidad`, PR #7) pero refleja un hueco medido; sin curación
  sigue vacía de contenido.
- **Evidencia:** `vault_metricas --trazabilidad` con requisitos conectados a tests.
- **Cierre:** la matriz dice algo útil; RDD-10 deja de ser parcial.
- **Riesgos:** conectar por conectar es Goodhart — cada conexión debe ser verdadera.

#### 5.3 `[repo]` FLAG-011 — puerta de familia F10 — **RETIRADO en S0.3**
- **Verificado:** P9 cerrado (2026-12-03): F10 tiene guard (`tests/test_regresion_por_bug.py`,
  PR #7) y RDD-20 queda cubierto por ADR-0016 (opción B). Se conserva como registro;
  nada que ejecutar. El cierre original del punto decía: falta la puerta que exija que un
  test de regresión nuevo nombre el `BUG-NNN` sobre el commit anterior al arreglo.
- **Ciclo:** norma → guard → test (regla 4).
- **Evidencia:** la puerta falla en un commit de arreglo sin test que nombre el bug.
- **Cierre:** FLAG-011 aplicada del todo (hoy está aplicada a medias según su propio
  registro).
- **Riesgos:** bajo; extiende un guard que ya existe.

#### 5.4 `[repo]` `gaps.md` y resto de P11 **[DEC]**
- **Qué:** decidir si el documento de huecos es manual o derivado; cerrar las cifras
  restantes de P11.
- **Cierre:** P11 cerrado o lo restante congelado con motivo y dueño.
- **Riesgos:** duplicar lo que 3.3 ya resuelve — decidir juntos.

**Cierre del Sprint 5:** trazabilidad completa. Sesión + push + carril `merge`.

---

### Sprint 6 — Arquitectura: cruces y hogares (semanas 2–3)

**Objetivo:** invertir la tendencia de la deuda arquitectónica (32 → 34 → 37) empezando
por el contexto más acoplado.

**Estimación:** 8–16 h (fraccionable por cruce).

#### 6.1 `[repo]` Medir y planificar los cruces de `ciclo_de_vida` (14)
- **Qué:** informe de `vault_arch` sobre los 14 cruces del contexto: qué módulo cruza,
  qué lee del otro lado, qué puerto lo resolvería; priorizar los 5 de mayor tráfico.
- **Por qué:** `ciclo_de_vida` concentra 14 de los 37 cruces; el presupuesto declarado
  es 30 antes del 2027-03-31 y la historia reciente del baseline subía en vez de bajar.
- **Evidencia:** tabla por cruce con: cruce → puerto propuesto → coste estimado → PR.
- **Cierre:** plan por cruce existente; primer cruce listo para 6.2.
- **Riesgos:** elegir cruces por facilidad y no por tráfico — priorizar por uso real.

#### 6.2 `[repo]` Primer lote de reducción (2–3 cruces)
- **Qué:** resolver los cruces priorizados extrayendo puertos declarados en
  `vault_arch` — el patrón que ya funcionó en el repo (motor empaquetado, un solo
  lector, invertir la dependencia).
- **Regla dura:** cada cruce eliminado baja la cifra con trabajo real; medir fan-out
  antes y después (AP-59 lo vigila); un cruce por PR.
- **Evidencia:** `vault_arch --check --strict` verde con baseline menor; fan-out de los
  módulos tocados no creció.
- **Cierre:** 37 → ≤34 con puertos reales, no con reordenación.
- **Riesgos:** un puerto mal cortado crea un cruce nuevo — el presupuesto de cruces
  bloquea pares nuevos en la puerta.

#### 6.3 `[repo]` Módulos sin hogar — ahora: revisar la admisión
- **Qué:** verificado en S0.3: los 2 módulos están **admitidos** como `bridge_modules: 2`
  en `arch-baseline.json`. Revisar esa admisión — ¿se clasifican en un contexto o queda
  la excepción con su motivo y dueño? **[DEC]**.
- **Cierre:** `modulos_sin_hogar` vacío o con motivo escrito y dueño.
- **Riesgos:** clasificar por comodidad en vez de por dependencia real — la clasificación
  la decide el grafo, no el nombre del fichero.

#### 6.4 `[repo]` Baselines bajo revisión
- **Qué:** revisar las admisiones de `rutas-baseline.json` (**21 sitios + 3 admitidos**,
  verificado en S0.3 — la lectura local «16 → 22» era del checkout atrasado) y el estado
  de `arch-baseline.json` (`crossings: 37`); solo encogen; lo que se quede, con motivo
  y dueño escritos.
- **Cierre:** ninguna admisión sin dueño; el plano (capa 6) publica todas las baselines.
- **Riesgos:** confundir «baseline congelada» con «aceptada para siempre» — la revisión
  es justamente para eso.

**Cierre del Sprint 6:** tendencia invertida con evidencia. Sesión + push + carril
`merge`.

---

### Sprint 7 — Módulos gigantes (semanas 3–4)

**Objetivo:** partir el fichero más grande del repo con el patrón que ya funcionó, sin
mover cifras a mano.

**Estimación:** 8–16 h (un módulo por vez; 7.2/7.3 pueden quedar para el siguiente
ciclo).

#### 7.1 `[repo]` `vault_mcp_catalog` — el más grande (~6.6k líneas **[V]**)
- **Qué:** partir en **catálogo** (datos) + **motor** (lógica) + **fachada** (compat), el
  patrón probado con `vault_norms` (v40.27) y en las hojas del núcleo (v40.28).
- **Método:** medir fan-out del módulo antes y después (AP-59 lo vigila); un PR por
  capa; suite tras cada paso; consumidores repuntados al dueño.
- **Evidencia:** `vault_kernel`, `vault_recursos` y `vault_ciclos` verdes tras cada PR.
- **Cierre:** fichero bajo el umbral acordado **[DEC]**; ningún consumidor roto; catálogo
  MCP y `tools-catalog.json` siguen sincronizados (`--check` verde).
- **Riesgos:** es la tool que genera el catálogo que consume el MCP — partir mal rompe la
  frontera de distribución; ir por capas y no todo en un PR.

#### 7.2 `[repo]` `vault_onboard` (~4.9k líneas **[V]**)
- Mismo método. Si el presupuesto de S7 se agota en 7.1, este pasa al siguiente ciclo
  con su motivo anotado (no se congela sin dueño).

#### 7.3 `[repo]` `vault_audit` (~4.4k líneas **[V]**)
- Mismo método; probablemente ciclo siguiente.

**Cierre del Sprint 7:** al menos el módulo más grande partido y verificado. Sesión +
push + carril `merge`.

---

### Sprint 8 — D5/L9 y rendimiento restante (semana 5)

**Objetivo:** cerrar las decisiones de rendimiento y de piloto con datos, no con
intuición.

**Estimación:** 4–8 h.

#### 8.1 `[repo]` Piloto D5 / L9 **[DEC]** (presupuesto de tokens)
- **Qué:** ejecutar el piloto L9 que el plan de cierre dejó «preparado pero no
  ejecutado porque gasta tokens», con el presupuesto acordado; evidencia en el vault.
- **Cierre:** decisión sobre D5 con datos medidos.
- **Riesgos:** coste de tokens — por eso es [DEC] con presupuesto explícito.

#### 8.2 `[repo]` Rendimiento restante **[DEC]**
- **Qué:** los dos riesgos que ADR-0023 dejó declarados: D3 (formato de traza si supera
  ~1 MB — revisar tamaño actual) y el cold-start de Linux (D1 depende del Job object de
  Windows): documentar el límite como promesa descubierta, o abrir el trabajo del
  adaptador.
- **Cierre:** cada riesgo de ADR-0023 con decisión fechada: trabajado o declarado con
  motivo.
- **Riesgos:** convertir un límite de plataforma en defecto — la honestidad declarada es
  el patrón de la casa (`docs/GUIA-DE-PRODUCCION.md`).

**Cierre del Sprint 8 (y del plan):** decisiones fechadas, deuda restante o congelada
con motivo o planificada. Sesión final + push.

---

## 5. Roadmap

| Sprint | Cuándo | Objetivo | Hito de salida | Carril de cierre |
|---|---|---|---|---|
| **S0** | Día 1 | Una sola verdad | rama en `86db6b79`, hallazgos verificados, plan commiteado, línea base en METRICAS | dev |
| **S1** | Día 1–2 | Vault respaldado e higiénico | push + 0 wikilinks rotos + vínculo declarado + derivados frescos | dev + merge |
| **S2** | Día 2–3 | Vault triado y contrastado | auditorías vivas acotadas + recibo regla 7 + regla de estados | dev + merge |
| **S3** | Día 3–4 | Docs del repo sin deriva | cifras canónicas + puerta nueva con test + decisiones fechadas | dev + merge |
| **S4** | Día 4–5 | **v41.28 publicada**, vault migrado | tag + wheel + SBOM + `standard-version` v41.28 | merge + release |
| **S5** | Semana 2 | Trazabilidad completa | RDD-10 curado y matriz real (B5 ya = 0; FLAG-011 ya cerrada — verificado en S0.3) | dev + merge |
| **S6** | Semanas 2–3 | Cruces a la baja | 37 → ≤34, sin hogar = 0, baselines revisadas | dev + merge |
| **S7** | Semanas 3–4 | Un módulo gigante partido | `vault_mcp_catalog` en catálogo/motor/fachada | dev + merge |
| **S8** | Semana 5 | D5 y rendimiento con datos | piloto L9 + decisiones D3/Linux | dev |

- **Camino mínimo (si solo hay una sesión):** 0.1 + 1.1. Con eso el repo deja de estar
  atrasado y el vault queda respaldado; todo lo demás puede esperar.
- **Prioridad de recorte:** S0–S4 son la «cura»; S5–S8 son deuda ya planificada en
  `PLAN-DE-CIERRE` y se pueden mover sin romper el objetivo de S0–S4.
- **Dependencias duras:** 2.3 después de S1 · 3.1 después de 0.3 · S4 después de 3.4 ·
  6.2 después de 6.1 · S7 nunca en paralelo con S6 (tocan los mismos guards).

---

## 6. Riesgos globales y mitigaciones

| Riesgo | Mitigación |
|---|---|
| La suite completa tarda ~19 min y el sandbox se comparte | Carriles en serie, nunca puertas + suite a la vez (medido el 2026-10-23: paralelas publican deuda falsa) |
| `-n auto` mata un worker | Siempre `-n 4` |
| Decisiones [DEC] bloquean sprints | S3.4 está colocado antes de S4 a propósito; agrupar las decisiones del responsable en una sola sesión de decisiones |
| Cifras que bajan sin trabajo real | Anti-Goodhart: cada bajada lleva escritor/puerto/test; el plan lo prohíbe explícitamente en S5 y S6 |
| Rojos que solo aparecen en CI (codificación, paridad CLI/MCP ya pasaron en el PR #13) | El CI es el árbitro del merge; la serie local es presagio, no veredicto |
| El vault se pierde o diverge | Push al cierre de cada sprint que lo toque; toda escritura con commit por operación (`vault_undo`) |
| Este plan envejece como los que critica | La matriz de §7 se actualiza con fecha en 0.3 y al cerrar cada sprint; punto de control al final de S4 |

## 7. Matriz hallazgo → sprint

Estado inicial = fecha de observación del análisis (2026-12-04). La columna «Estado
verificado» se rellena en 0.3 y se actualiza al cerrar cada sprint.

### Del análisis del repo

| # | Hallazgo | Estado inicial | Punto | Verificado (2026-12-04, sobre `86db6b79`) |
|---|---|---|---|---|
| R1 | Checkout local 78 commits detrás de `origin/main` | abierto (git) | 0.1 | **cerrado (S0.1)** — ambos checkouts en `86db6b79` |
| R2 | `toolkit-audit-last.json` sucio (131 vs 132) | abierto (git) | 0.2 | **cerrado (S0.1/0.2)** — evidencia en `teseo/evidencia/`; checkout principal limpio; regeneración con su dueño queda para el carril merge |
| R3 | Ramas/worktree pendientes de ESC-9 | abierto (sesión ESC-9) | 0.5 | verificado abierto — **[DEC]** pendiente |
| R4 | METRICAS sin observación desde 2026-11-03 | abierto **[V]** | 0.4 / 3.2 | verificado — última obs de suite 2026-11-03 (`ad66a3d`, 6.773); obs del CI PR #13 registrada en S0.4 |
| R5 | MAPA-CAPAS dice 130/100 | abierto **[V]** | 3.1 | verificado abierto — «130» (l. 20) / «101 expuestas» (l. 31) |
| R6 | INVENTARIO-DE-CARACTERISTICAS dice 130 | abierto **[V]** | 3.1 | verificado abierto — «130 tools activas» (l. 40 y 200) |
| R7 | INVENTARIO-DE-PROCESOS P-02 desactualizado | abierto **[V]** | 3.1 | verificado abierto — P-02 🟡 parcial, PR-06 «abierto» |
| R8 | Release v41.28 pendiente | abierto (pyproject) | 4.1 / 4.2 | verificado abierto |
| R9 | ADR-0016 sin decisión (A/B/C) | abierto (sesión PR #7) | 3.4 | **cerrado** — aceptado (2026-12-03), opción B |
| R10 | RDD-1 `createdAt` vs `created` sin decisión | abierto (sesión PR #7) | 3.4 | **cerrado** — ADR-0017: `created` alias de lectura |
| R11 | B5 = 6 (P2b parcial) | abierto (sesión PR #7) | 5.1 | **cerrado** — P2/P2b cerrado (2026-12-03), B5 = 0; 5.1 retirado |
| R12 | RDD-10: requisitos/tests sin `relations:` | abierto (medición 2026-12-03) | 5.2 | verificado abierto (parcial) |
| R13 | FLAG-011 aplicada a medias | abierto (bandera del vault) | 5.3 | **cerrado** — P9 cerrado; guard F10 `tests/test_regresion_por_bug.py`; 5.3 retirado |
| R14 | `gaps.md` manual o derivado (resto P11) | abierto (sesión PR #7) | 5.4 | **cerrado (3, 2026-12-05)** — D9 (2026-12-02): `docs/sdd/gaps.md` es manual; `vault_sdd_init` no lo pisa salvo `--regenerate-gaps` |
| R15 | 37 cruces, 14 en `ciclo_de_vida`; objetivo 30 a 2027-03-31 | abierto (vault ADR-006, 2026-12-03) | 6.1 / 6.2 | verificado — `arch-baseline.crossings` = 37; «10 contextos, 183 módulos» |
| R16 | 2 módulos sin hogar | abierto **[V]** | 6.3 | verificado — admitidos como `bridge_modules: 2`; punto pasa a revisión de admisión |
| R17 | `rutas-baseline.json` creció 16 → 22 | abierto **[V]** | 6.4 | verificado — 21 sitios + 3 admitidos; el baseline encogió con los PR #7–#13 |
| R18 | `vault_mcp_catalog` ~6.6k líneas | abierto (vault H7, 2026-12-02) **[V]** | 7.1 | verificado — 6.649 líneas |
| R19 | `vault_onboard` ~4.9k líneas | abierto (vault H7) **[V]** | 7.2 | **pendiente con dueño** — el presupuesto de S7 se agotó en 7.1; dueño `ciclo_de_vida — vault_onboard`, fecha 2027-03-31. El plan lo contempla: pasa al siguiente ciclo, no se congela en silencio |
| R20 | `vault_audit` ~4.4k líneas | abierto (vault H7) **[V]** | 7.3 | **pendiente con dueño** — mismo motivo que R19; dueño `gobernanza — vault_audit`, fecha 2027-03-31 |
| R21 | D5/L9 sin ejecutar | abierto (plan de cierre) | 8.1 | verificado abierto — arnés preparado |
| R22 | D3 y cold-start Linux declarados sin decisión | abierto (ADR-0023) | 8.2 | **decidido (S8.2)** — ADR-0024: la traza real mide 2.085.783 bytes con 500 entradas (>1 MB), D3 pasa a A (JSONL append-only, rotación por tamaño) y el cold-start de Linux queda como propiedad descubierta en `vault_produccion`; implementación de D3 con dueño y fecha 2027-03-31 |
| R23 | H2 (ruff F821) y H3–H10 del vault | **[V]** — posible cierre en PR #7 sprint 3 | 0.3 | **H2 cerrado** — hook con ruff + test de la selección F821; H3–H10 van al triaje del vault (S2.1) |
| R24 | P9/P10/P12 | **[V]** — posible cierre en PR #7 sprint 7 | 0.3 | P9 y P10 **cerrados**; P12 **cerrado (3, 2026-12-05)** — erratas verificadas en `docs/GLOSARIO.md`: Relación lee `vault_graph_merge`, Dueño/Origen, `scripts/vault_ontology.json`, `vault_history_compact` y `20_Quarantine`; los términos nuevos son P10 |
| R25 | P1b (escritores sin identidad) | **[V]** — cerrado en PR #7 sprint 6 según el vault | 0.3 | **cerrado** — `tests/test_identidad_escritores_p1b.py` |

### Del análisis del vault

| # | Hallazgo | Estado inicial | Punto | Verificado |
|---|---|---|---|---|
| V1 | 130 commits sin subir; vault `main` 145 atrás | abierto (git, 2026-12-04) | 1.1 | **cerrado (S1.1)** — push `861d0e6..f677179` y luego `f677179..03bfb92`; sincronizada |
| V2 | 1 wikilink sin resolver (`[[CARLOS IVAN CM]]`) | abierto (foreign_check 2026-12-04) | 1.2 | **cerrado (S1.2)** — nota `07_Knowledge/carlos-ivan-cm.md` con alias; oráculo: **0 sin resolver** sobre 2.417 |
| V3 | `VAULT-PURPOSE.md` con rutas de otra máquina | abierto (lectura) | 1.3 | **cerrado (S1.3)** — sección de actualización sin rutas de máquina (la tabla vieja queda como histórico, nada se borra) |
| V4 | Sin `.vault-path` ni `.local/project-paths.json` | abierto (contrato AP-63) | 1.3 | **cerrado (S1.3)** — `vault_project --link` escribió `00_System/.local/project-paths.json` |
| V5 | 26 inventarios del 2026-11-08 dentro de `99_Index` | abierto (listado) | 1.4 | **cerrado (S1.4-bis)** — movidos a `99_Index/historico-2026-11-08/`; `10_Migrated` estaba vetado por `no_borrar` (la gobernanza frenó el plan original) |
| V6 | Notas de proyecto fuera de su carpeta | abierto (índices) | 1.5 | **cerrado (S1.5)** — 2 movidas a `01_Projects/vault-obsidian-architecture/`; el nombre de fichero se preservó y `links_updated: 20` |
| V7 | `tag-index`/`tag-registry` del 11-23; índices del 12-02; recuento 386 vs 450 | abierto (fechas) | 1.6 | **cerrado (3, 2026-12-05)** — `vault_tags` regeneró `tag-registry.json`, `tag-index.md` y `topic-index.md`: 380 tags, 413 notas y 1.549 usos |
| V8 | 140 auditorías sin triaje (H1 el ejemplo) | abierto (lectura) | 2.1 | **cerrado (S2.1)** — triaje sobre 139 notas: 6 vivas, 4 superadas con `superseded_by` (vault_supersede), registros e históricas clasificados; ver [[triaje-de-auditorias-2026-12-04-vivas-superadas-y-registros]] |
| V9 | `overview.md` sigue siendo stub; desfase de versión sin declarar | abierto (lectura) | 2.2 | **cerrado (S2.2)** — `vault_project_overview` con 5 secciones (estado del repo al `86db6b79`, 132 tools, v41.28 pendiente, convención de mantenimiento) |
| V10 | Contraste regla 7 sin recibo registrado | abierto | 2.3 | **cerrado (S2.3)** — recibo en `docs/contrastes/ultimo-contraste.json` (2026-12-04): 0 sin resolver / 2.432, 0 ilegibles, 454 notas |
| V11 | 206 `draft` sin regla de promoción | abierto (barrido) | 2.4 | **cerrado (S2.4)** — regla escrita en `VAULT-PURPOSE.md` (ubicación por defecto, DEC aplicada): `verified` solo con re-verificación citando commit; cierres van con `superseded_by` |
| V12 | Vault en v41.27 documentando trabajo sin release | abierto (estructura del propio plan) | 4.3 | — |

## 8. Fuera de alcance (no-goals)

- No se tocan vaults de terceros; no se propagan tools a otros repos (regla 8).
- No se deroga nada: lo superado se anota, nunca se borra — en el repo y en el vault.
- Lo documentado como límite declarado del producto (macOS fail-closed, MCP HTTP no para
  proxy inverso/multi-tenant) **no es un defecto** y este plan no lo «arregla».
- Las 90 notas históricas del vault con rutas `C:/Users` no se reescriben: son evidencia
  citada de auditorías pasadas; solo las notas vivas de sistema se limpian (1.3).
- Ningún sprint se ejecuta sin el OK del responsable; este documento no autoriza nada
  por sí mismo.

## 9. Estado de ejecución (2026-12-04)

Los sprints S5 a S8 son deuda planificada después de v41.28; su cierre es sesión + push,
no release. Esta tabla registra lo ejecutado y lo que sigue bloqueado, con su evidencia.

| Punto | Estado | Evidencia |
|---|---|---|
| **S5** — RDD-10 | **cerrado** | 8/8 requisitos SPEC con `relations.validates` y `decided_by` (vault `93b6edb`); matriz `vault_metricas --trazabilidad` 8/8. |
| **S6** — cruces 37 → 30 | **cerrado** | Motor de vocabulario en `vault/indices/vocabulario.py`, expuesto por `RepositorioAutoria` y `RepositorioCicloDeVida`; `tipo_por_carpeta` en `vault/kernel/registry.py`. 30 pares / 64 sitios; `arch-baseline.json` congelada a 30; commit `91d72a18`. |
| **S7** — `vault_mcp_catalog` partido | **cerrado** | Catálogo (datos) en `vault/kernel/tools_catalog.py`, alias `scripts/vault_tools_catalog.py`, motor y CLI en `vault_mcp_catalog` con reexportación. `vault_voice` y `vault_standard_upgrade` leen la hoja del núcleo. Cruces 30 → 28; AP-62 `recursos-baseline` 2 → 0; commit `8a307d68`. |
| **S8.1** — piloto D5/L9 | **bloqueado** | `arnes_piloto_l9.py` devuelve `PILOTO_EXIT=2`, `ORACLE_UNAVAILABLE` («OAuth session expired and could not be refreshed»); reintentado el 2026-12-04 con el mismo resultado. El `--ensayo` sí está verde. Requiere re-autenticar la CLI `claude` de forma interactiva y relanzar `--skill vault-curate --model claude-opus-5-5`. Sin datos del piloto no se decide D5. **Ajeno al repo**: la re-autenticacion de la CLI es una accion del dueno en su maquina, no un cambio de codigo; este repo queda esperando los datos. |
| **S8.2** — rendimiento D3/Linux | **decidido** | ADR-0024: la traza real mide 2.085.783 bytes / 500 entradas (~4,17 KB por entrada) y supera el umbral de ~1 MB de ADR-0023; D3 pasa de C a A (JSONL append-only con rotación por tamaño, implementación en cambio propio, dueño `meta_toolkit — vault_errors_trace` y fecha 2027-03-31). El cold-start de Linux se declara como propiedad descubierta en `vault_produccion`: D1-A solo difiere el límite de memoria en Windows. |

#### Pendientes ajenos al repo (no hay cambio de codigo que este repo pueda hacer)

- **Re-autenticacion de `claude` (D5/L9, S8.1)**: el OAuth de la CLI expiro y solo el dueno puede renovarla en su maquina. Mientras no haya datos del piloto, D5 sigue sin decidir; el arnes (`audits/piloto-l9/arnes_piloto_l9.py`) esta preparado.
- **FLAG-010 (smart-pos-cr)**: el repo consumidor tiene el README de este estandar copiado en su propio repo (hallazgo de la ronda de los 14 vaults, 2026-12-05). La decision -quitar la copia o declararla- es del dueno sobre un repo ajeno; este repo no tiene nada que cambiar. Registrado hasta ahora solo en la nota de sesion del vault consumidor (`04_Sessions/sesion-2026-12-04-plan-cure-s0-s2-teseo.md`).

**Cierre del carril merge (2026-12-05):** `vault_gate --strict --nivel todas` **31/31** y
suite completa **9.277 passed / 41 skipped / 0 failed** (4.833 s, 4 workers); PR #15
fusionado en `main` como `e7901677`. La primera pasada de la suite detectó 4 hallazgos de
S6/S7, corregidos en `a524156f`: baseline AP-51 con el handler que S7 retiró, criterio de
notas indexables duplicado en `vocabulario.py` y el test de `vault_voice` apuntando al
dueño viejo del catálogo.
