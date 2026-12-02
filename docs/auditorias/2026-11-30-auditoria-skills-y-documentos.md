# Auditoría de skills y documentos de VOA (2026-11-30)

## Alcance

- **Artefacto:** el checkout de `Vault-Obsidian-Architecture` en la rama `collaboration-agent`, sobre `c37787cd` y con los cambios sin commitear de la sesión.
- **Universo revisado:**
  - las 15 skills de `agent/skills/*/SKILL.md`;
  - los 94 Markdown de la raíz, `docs/` (sin `docs/archivo/`), `agent/`, `cli/` y `scripts/README.md`.
- **Método:** se corrieron los chequeos automáticos y después se hizo un contraste manual de cada skill con su CLI (`--help`) y con las lecciones de la ronda BuilderX.
- **Fuera de alcance:**
  - el contenido normativo del manifiesto;
  - `docs/archivo/`, que es histórico por diseño;
  - la suite completa, porque el responsable pidió no lanzarla.
- **Criterio de éxito:** cada hallazgo tiene un archivo, una evidencia que se puede re-derivar y una propuesta.

## Hallazgos

| ID | Tipo | Hallazgo | Prioridad | Estado |
|---|---|---|---|---|
| SD-0 | Defecto corregido | El test de paridad de modos daba un falso verde (F10) | Alta | Corregido |
| SD-1 | Falta | Ninguna skill enseña la redacción con forma documental (`--shape`, `shape_review`) | Alta | Corregido |
| SD-2 | Desfasado | Tres documentos recomiendan `vault_test_scope --changed --correr` sin avisar que puede lanzar la suite entera | Alta | Corregido |
| SD-3 | Falta | `vault-sesion` no tiene un paso para escribir la nota de sesión cuando no se abrió una ronda | Media | Corregido |
| SD-4 | Incoherente | La tabla de familias no dice dónde va la divergencia entre modos de una misma tool | Media | Corregido (decidido por el agente con autorización) |
| SD-5 | Desfasado | `vault-mejora-continua` no recoge las reglas del observador ni del falso verde por argparse | Media | Corregido |
| SD-6 | Desfasado | Hay 24 enlaces relativos rotos en dos documentos | Media | Corregido |
| SD-7 | Falta | Ninguna skill cubre la cuarentena (`vault_quarantine`) ni la restauración por origen | Baja | Corregido |
| SD-8 | Falta | `vault-curate` no dice que el id de la bandera está en `flag.flag_id` | Baja | Corregido |
| SD-9 | Incoherente | `vault-move` y `vault-curate` cambiaron de contenido sin subir de versión | Baja | Corregido (decidido por el agente con autorización) |
| SD-10 | Mejora | Ninguna puerta comprueba los enlaces relativos de la documentación | Media | Corregido |

### SD-0: el test de paridad de modos daba un falso verde

**Observado:** el test `tests/test_paridad_de_modos.py` se escribió hoy para cerrar FLAG-001, y pasaba sin probar el contrato.
- El caso `move_cn02` llamaba a `vault_move` con `--source` y `--dest`. Los flags reales son `--from` y `--to`.
- Al caso `delete_inexistente` le faltaba `--reason`, que `vault_delete` exige.

**Inferencia:** el modo real y todos los ensayos fallaban con el mismo `INVALID_ARGS`, y la aserción de igualdad se cumplía sin que se ejecutara la regla CN-02.

**Corrección aplicada:**
- Se corrigieron los argumentos de los dos casos.
- El test exige ahora que el `error_code` del modo real no sea `INVALID_ARGS`. Ese guard detectó el segundo caso en su primera ejecución.
- Resultado: 4 tests pasan y ruff está limpio.

**Registro:** antipatrón `02_Observability/antipatterns/2026-11-30-el-test-de-paridad-de-modos-pasaba-con-argumentos-.md` en vault-dev-codex.

### SD-1: falta una guía de redacción en las skills

**Observado:**
- `vault_write --shape` acepta 7 formas: resumen, sintesis, informe, reporte, decision, auditoria y referencia. Al escribir con una de ellas, la tool devuelve `shape_review`.
- `grep -n "shape\|redac\|marcador"` no encuentra nada de esto en ninguna skill.
- La fuente de las formas es `vault/kernel/redaccion.py` (`ESPECIFICACIONES_FORMA`).

**Inferencia:** un agente que sigue las skills escribe notas sin forma. Por eso las notas de auditoría pasaban la puntuación de calidad 1.0 aun siendo cortas y ambiguas.

**Propuesta:** crear una skill nueva, `vault-redaccion`, que cubra:
- qué forma corresponde a cada carpeta;
- los marcadores epistémicos (Observado, Inferencia, Propuesta, Decisión, Sin verificar);
- que una nota de sesión usa la plantilla DN y ninguna forma;
- que `reporte` es para métricas de datos;
- cómo leer `shape_review.valida`.

`vault-sesion`, `vault-decision` y `vault-mejora-continua` enlazarían a ella.

### SD-2: el carril `dev` recomienda un comando que puede lanzar la suite entera

**Observado:**
- `CLAUDE.md` §4, `AGENTS.md` y `docs/CARRILES.md` recomiendan `vault_test_scope --changed --correr` para el carril `dev`.
- Según su `--help`, `--correr` «ejecuta el pytest del carril decidido (en `merge`, la suite entera)».
- Hoy el carril decidido fue `merge` porque el cambio tocaba `vault/kernel/`, y se lanzó la suite completa en silencio (error de proceso F12 ya registrado).

**Propuesta:**
- En los tres documentos, decir que primero se corre sin `--correr` y se lee el carril decidido.
- Si el carril es `merge`, se corren los tests acotados y la suite queda como puerta pendiente.
- Opcional en código: que `--correr` pida además `--permitir-suite` cuando el carril sea `merge`. Esto sería un cambio opt-in (DN-09).

### SD-3: `vault-sesion` no cierra con la nota de sesión

**Observado:**
- El paso de cierre de `vault-sesion` deja la nota de sesión solo a través de `vault_ronda --cerrar`, y solo si se abrió una ronda. La fuente es `vault/kernel/protocolo_de_sesion.py`, paso G-06.
- La skill no menciona la plantilla DN-01..DN-10, que `vault-mejora-continua` (etapa 5) sí exige.

**Propuesta:**
- Añadir al registro, y después a la skill, un paso de cierre: `vault_write --folder 04_Sessions` con la plantilla DN y sin `--shape` cuando no hubo ronda.
- La skill dice que el registro manda, así que el cambio empieza en `PROTOCOLO_DE_SESION`.

### SD-4: dónde clasificar la divergencia entre modos

**Observado:**
- La tabla canónica define F1 como «Contratos rotos entre CLI, MCP, wheel o tool-spec» y F4 como «Divergencia entre código y documentación/registro».
- Hoy se clasificaron como F4 tres casos de divergencia entre modos de una misma tool: H-BX-1, H-BX-5 y H-BX-6.

**Inferencia:** el caso encaja igual de bien, o mejor, en F1, porque es un contrato roto entre los modos de una tool. La tabla no lo resuelve, y la recurrencia de F1 frente a F4 depende de esa elección.

**Decisión pendiente del responsable:** una de dos opciones:
- ampliar F1 con el texto «o entre modos de una misma tool (`--dry-run`, `--impact`, `--path`)»;
- ampliar F4 de la misma forma.

Con la opción elegida se reclasifican BUG-017, BUG-020 y BUG-021 con `superseded_by` o con una nota, sin borrar nada.

### SD-5: `vault-mejora-continua` no recoge las lecciones de hoy

**Observado:** la etapa 4 (verificación) y la fila F10 de la tabla no cubren tres reglas que salieron de errores reales de esta sesión:

1. **El observador primero.** Antes de cambiar el sistema por una divergencia, se comprueba si es un contrato documentado y fijado por un test. Si lo es, el error está en el observador (H-AUD-1 y H-AUD-2).
2. **El rechazo viene de la regla probada.** Un test de rechazo comprueba que el error viene de la regla que dice probar, no de argparse (SD-0).
3. **Alcance de la verificación.** Antes de lanzar un selector de tests, se inspecciona su plan (SD-2).

**Propuesta:** añadir las tres a la etapa 4 y a la acción de F10, y subir la skill a v1.1 con su versión archivada.

### SD-6: 24 enlaces relativos rotos

**Observado:** un barrido de los enlaces `](ruta)` fuera de bloques de código encontró dos documentos con enlaces rotos:
- `docs/product/overview.md:152-153` enlaza `prd-toolkit.md` y `prd-estandar.md`. En `docs/product/` solo existen `prd-cli.md` y `prd-mcp.md`.
- `docs/auditorias/2026-09-25-analisis-del-repositorio.md` tiene 22 enlaces escritos como relativos a la raíz del repo (`scripts/...`, `pyproject.toml`). Desde `docs/auditorias/` deberían empezar por `../../`.

Los 2 enlaces rotos de `vault-obsidian-architecture.md` (`archivo.md` y `ruta/img.png`) son ejemplos de sintaxis, no enlaces reales.

**Propuesta:**
- Para el documento histórico de 2026-09-25, corregir solo las rutas, sin tocar el texto.
- En `overview.md`, quitar las dos líneas o crear los PRD que faltan. Esto lo decide el responsable, porque los PRD son de revisión manual.

### SD-7: la cuarentena no tiene skill

**Observado:**
- `vault_quarantine` (`--add`, `--list` y `--restore`) solo aparece mencionada de pasada en `vault-onboard` y `vault-recordar`.
- La restauración por la ruta de origen, corregida hoy (BUG-020), no está documentada en ninguna skill.

**Propuesta:** añadir una sección «Cuarentena» a `vault-move` o a `vault-backup` (custodia) que explique:
- cuándo poner una nota en cuarentena;
- cómo restaurarla por cualquiera de las dos rutas que publica `--list`;
- que la restauración por origen se niega si hay varias retenciones vivas.

### SD-8: `vault-curate` y el envelope de `--flag`

**Observado:** hoy un lector buscó `flag_id` en la raíz del resultado de `vault_ronda --flag`, pero el id está en `flag.flag_id` (error de observador registrado en `02_Observability/errors`).

**Propuesta:** en la skill, documentar la forma del resultado de `--flag` con un ejemplo.

### SD-9: versiones de skill sin subir

**Observado:**
- `vault-move` añadió la descripción de CN-02 en `--impact`.
- `vault-curate` añadió la regla «solo lo triado se aplica».
- Las dos siguen en v1.0, y `tests/test_skills_versionadas.py` pasa.

**Inferencia:** el test solo exige versionado ante ciertos cambios. Estos son aclaraciones de contrato, no de procedimiento.

**Decisión pendiente:** subir las dos a v1.1 con su copia archivada, o dejarlas en v1.0.

### SD-10: ninguna puerta comprueba los enlaces relativos

**Observado:** `vault_doc_sync`, `vault_doc_counts` y `vault_doc_staleness` dan verde y aun así existen los 24 enlaces rotos de SD-6.

**Propuesta:** crear una puerta `doc_links` en el nivel rápido de `vault_gate`, con una lista de exenciones para los ejemplos de sintaxis, y fijarla con un test que inyecte un enlace roto.

## Evidencia

Lo que está en verde:
- **Sincronía y conteos:**
  - `vault_doc_sync --check`: ok, con 131 tools, 37 grupos y ningún problema;
  - `vault_doc_counts --check`: ok, con 65 afirmaciones y ninguna discrepancia (131 tools, 101 MCP, 106 normas, 8762 tests);
  - `vault_doc_staleness --check`: 7 de 7 derivados presentes;
  - `vault_norms_coherence --check`: ok.
- **Tests de skills:** `tests/test_skills_*.py` y `test_skill_mejora_continua_y_selector_carpetas.py` dan 257 aprobados en 28,9 s.
- **Índices:** las 15 skills aparecen en `CLAUDE.md`, `AGENTS.md`, `README.md` y `docs/SKILLS.md`, y no hay ninguna huérfana.
- **Paridad:** `tests/test_paridad_de_modos.py` da 4 aprobados tras la corrección de SD-0.

Las reproducciones:
- **SD-0:** con el argv viejo, `vault_move` responde `INVALID_ARGS` y el mensaje «unrecognized arguments: --source … --dest …» en los tres modos.
- **SD-6:** el barrido se hizo con un script ad hoc sobre los 94 archivos, sin incluir los bloques de código.

## Riesgos y remediación

**Sin verificar:**
- **Ejemplos de las skills:** no se ejecutó cada bloque de comandos de cada skill contra un vault. `test_skills_comandos_validos` solo valida que la tool y sus flags existan.
- **Contenido de los MODO-AGENTICO:** no se leyó línea a línea; solo se comprobaron sus enlaces.

**Orden de remediación propuesto:**
1. SD-2 y SD-5: son texto, el riesgo es bajo y evitan repetir los errores de hoy.
2. SD-1 y SD-3: requieren redactar la skill nueva y tocar el registro del protocolo de sesión.
3. SD-6 y SD-10: arreglar los enlaces y crear la puerta que los mantenga.
4. SD-7 y SD-8: secciones cortas en skills existentes.
5. SD-4 y SD-9: decisiones del responsable antes de editar.

## Cierre (2026-11-30)

El responsable pidió aplicar todas las correcciones y dejó al agente las decisiones de SD-4 y SD-9.

**Decisión:**

- **SD-4:** F4 cubre también la divergencia entre modos o canales de una misma operación (`--dry-run`, `--impact`, `--path`, `--list`/`--restore`, CLI/MCP). Así BUG-017, BUG-020 y BUG-021 y la bandera FLAG-001 quedan en una sola familia.
- **SD-9:** `vault-move` y `vault-curate` suben a v1.1 y su v1.0 queda archivada en `SKILL-v1.0.md`.

**Observado:** cambios aplicados.

| Hallazgo | Cambio | Dónde |
|---|---|---|
| SD-1 | Skill nueva `vault-redaccion` v1.0, registrada en `docs/SKILLS.md` y `CLAUDE.md` §3 y enlazada desde `vault-sesion` y `vault-decision` | `agent/skills/vault-redaccion/SKILL.md` |
| SD-2 | `vault_test_scope --sin-suite`: con `--correr`, si el carril es `merge` sale con 3 y no lanza la suite; el paso `dev` de los carriles lo usa | `vault/meta_toolkit/estandar/test_scope.py`, `carriles.py`, `AGENTS.md`, `CLAUDE.md`, `docs/CARRILES.md` |
| SD-3 | Paso de cierre `vault_write --folder 04_Sessions` cuando no se abrió ronda; `vault-sesion` v1.1 | `vault/kernel/protocolo_de_sesion.py`, manifiesto § Protocolo de inicio de sesión |
| SD-4, SD-5 | `vault-mejora-continua` v1.1: F4 ampliada, F10 con el rechazo de la regla probada, etapa 4 con «el observador primero» y el plan del selector | `agent/skills/vault-mejora-continua/SKILL.md` |
| SD-6 | 18 enlaces reescritos con `../../`, 4 a artefactos efímeros convertidos en texto y 2 de `overview.md` cambiados por destinos que existen | `docs/auditorias/2026-09-25-analisis-del-repositorio.md`, `docs/product/overview.md` |
| SD-7, SD-9 | `vault-move` v1.1 con las secciones «Quarantine» y «Parity between modes» | `agent/skills/vault-move/SKILL.md` |
| SD-8, SD-9 | `vault-curate` v1.1 con la sección «Levantar una bandera» y el envelope `flag.flag_id` | `agent/skills/vault-curate/SKILL.md` |
| SD-10 | Octava comprobación de `vault_doc_sync --check` (`enlaces_relativos_rotos`), que entra en la puerta `doc_sync` sin crear una tool nueva | `scripts/vault_doc_sync.py`, `tests/test_torti_documentacion.py` |

**Observado:** verificación.

- `python scripts/vault_gate.py --strict --nivel rapida`: 28 de 28 puertas en verde.
- 422 tests acotados en verde: skills, carriles, `test_scope`, torti, protocolo de sesión, perfil MCP, adaptador, paridad de modos, parámetros del catálogo y comandos publicados.
- `ruff` con la selección de la CI, sin hallazgos.

**Sin verificar:**

- El carril `merge` (`vault_gate --strict` y la suite entera) sigue pendiente, porque el cambio toca `vault/kernel/`. Se corre solo cuando el responsable lo pida.

## Ratificación (2026-12-02)

**Decisión:** el responsable, CARLOS IVAN CM, ratificó SD-4 y SD-9 tal como el agente las decidió en el Cierre, con la orden «procede con todo» del 2026-12-02.
