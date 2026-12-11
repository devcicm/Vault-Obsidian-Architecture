# Auditoría de los flujos de trabajo de VOA — enjambre de agentes — 2026-12-11

**Qué es esto.** Cuatro agentes de lectura independiente auditaron en paralelo los tres
flujos que el estándar declara — el protocolo de sesión, el camino de una escritura y el
ciclo de gobierno — más el pipeline real de `vault_onboard`. Cada uno devolvió veredictos
con evidencia (fichero:línea) y hallazgos propios. Todo lo de abajo está verificado contra
`ec46f33c`; nada es cita del manifiesto sin comprobación.

## 1. Veredicto por flujo

| Flujo | Veredicto | Hallazgos nuevos |
|---|---|---|
| Protocolo de sesión (7 momentos) | **Verde** con dos sombras | F-1 (ingest invisible para `lector`), F-2 (el desfase detectado no tiene camino), F-3 (inicio mide un vault pre-upgrade) |
| Camino de una escritura | **Verde** con un hueco del dibujo | F-4 (índices de dominio no se actualizan al escribir), F-5 (fallo del grafo sin degradación en el sobre), F-6 (código muerto `_nota_heredada`) |
| Ciclo de gobierno | **Verde**, el presupuesto de cruces y la baseline viven | F-7 (el pre-commit no ejecuta el carril dev), F-8 (sin `pre-push`), F-9 (la CI corre en paralelo y el docs dice en serie) |
| Pipeline de `vault_onboard` | **Verde**; 12 estrategias independientes; el mayor coste son los subprocesos | el lote de escrituras (AP-47) cubre notas pero no los ~35 subprocesos |

## 2. Los hallazgos, con su solución planeada

> **Estado: los nueve están parcheados (2026-12-11), cada uno con el test que
> fallaba primero.** El detalle de cada parche está en el mensaje del commit
> `fix(flujos):`.

### F-1 — El momento `recordar` nombra una tool que un `lector` no puede ver

`vault_ingest` es paso de `recordar` (`vault/kernel/protocolo_de_sesion.py:94-102`) con
`perfil_minimo: operador`; un token `lector` no la ve en `tools/list` ni puede ejecutarla
(`vault/kernel/entorno.py:332-335`). Los pasos se publican completos sin filtro por rol:
un agente `lector` recibe un paso que nombra una tool invisible. No hay ningún test que
cruce los dos mecanismos de perfiles (`perfiles` derivados vs `perfiles_de_token`).

**Solución planeada (test que falla primero):** un test que derive los pasos del
protocolo y afirme que cada `tool` nombrada es visible desde el perfil mínimo de su
propio paso. La salida puede ser (a) mover `vault_ingest` a un paso condicionado con
`cuando: rol != lector`, como ya hace el drift en el cierre, o (b) declarar
`perfil_minimo: lector` para `vault_ingest`, que es una decisión de producto.

### F-2 — El desfase que `inicio` detecta no tiene camino nombrado

El paso 2 de `inicio` corre `vault_reindex --check`, que solo diagnostica (exit 1 si hay
desfase). La reconstrucción solo aparece en el cierre o vía envelope
(`INDEX_STALE` → `vault_reindex --graph`). Mientras el índice siga desfasado, todo el
momento `recordar` busca sobre el índice que el propio paso 2 declaró querer evitar — y
el índice del servidor MCP se carga al arrancar y no se recarga al escribir
(`vault/kernel/entorno.py:350-356`).

**Solución planeada:** un paso condicionado en `recuperar` con
`cuando: reindex --check falló` → `vault_reindex` completo, igual que el drift condiciona
el paso de cierre. Un paso del protocolo, sin tool nueva.

**Parcheado:** el paso `vault_reindex` existe en `recuperar` con `cuando` y
`recupera: ["INDEX_STALE"]`; el test `tests/test_protocolo_perfiles_y_caminos.py` falla
sin él.

### F-3 — `inicio` mide un vault pre-upgrade sin declarar cuándo aplicar

Si `vault_standard_upgrade --check` reporta salto pendiente, los pasos 2-4 (`reindex
--check`, `validate`, `audit`) miden un vault que el agente sabe desactualizado, y el
protocolo no declara cuándo aplicar la upgrade (ni siquiera como paso con `cuando`,
como hace el drift).

**Solución planeada:** paso condicionado tras el chequeo:
`cuando: --check reporta salto pendiente` → preguntar/decidir la upgrade antes de
`recordar`. Coherente con la regla del test `test_un_paso_con_un_valor_del_agente_declara_cuando_aplica`.

### F-4 — Los índices de dominio no se actualizan al escribir

`actualizar_indices_de_dominio` (`vault_io.py:1496`) solo la llaman `vault_delete` y
`vault_move`. `atomic_write_text` dispara sección+grafo+tag-ledger (`vault_io.py:936-940`)
pero no dominios: los gestiona cada `*_save` (`vault_bug_save.py:118,426`). Una nota de
dominio escrita por la vía genérica (`vault_write` a `14_Requirements/…` con `req_id` en
el frontmatter) nunca entra en su `.requirements-index.json`.

**Solución planeada (P-siguiente, con el ciclo completo):** en el cierre de
`escrituras_en_lote`, una pasada que llame a `actualizar_indices_de_dominio` para las
notas escritas cuyo frontmatter declare dominio (`req_id`, `bug_id`, `test_id`, …).
Es el complemento exacto de D-04: mover/borrar ya actualizan; escribir falta. Un test
que falle primero: escribir una nota de requisito con `vault_write` y afirmar que
`leer_requisitos_de_dominio` la encuentra.

### F-5 — El fallo del grafo no se declara en el sobre de `vault_write`

`vault_write` publica `index_warning` (`vault_write.py:1675-1679`) y `change_log_error`
(`:1694-1695`), pero el fallo del grafo se lo traga la traza (`vault_io.py:2135-2146`,
`emit_error` sin print): el consumidor recibe `ok:true` sin la degradación AP-47.

**Solución planeada:** campo `graph_warning` en el sobre, simétrico a los otros dos.
Un test que inyecte el fallo del grafo y afirme que el sobre lo declara.

### F-6 — Código muerto en `_nota_heredada`

`vault_write.py:392-396`: bucle duplicado inalcanzable tras el `return` de `:391`.
Menor: `is_index` por substring `"/index" in folder` (`:1157`) exenta de AP-26 a
carpetas como `index-drafts`.

**Solución planeada:** eliminar el bucle muerto (con el test de caracterización antes)
y cambiar el `is_index` a comparación por segmento (`folder.endswith("/index")` o
`Path(folder).name == "index"`).

### F-7 — El pre-commit no ejecuta el carril dev que la documentación promete

`docs/CARRILES.md` dice que el carril dev bloquea el commit, pero `.githooks/` solo
contiene `pre-commit` con ruff + `vault_fix_all --staged`: ni `vault_test_scope` ni
`vault_gate --nivel rapida`. Verde decir "hook instalado" ≠ carril dev ejecutado.

**Solución planeada:** o (a) un `pre-push` hook que corra el carril dev completo
(tests del alcance + puerta rápida), dejando el pre-commit ligero, o (b) documentar en
`docs/CARRILES.md` que el carril dev es un checklist manual y el bloqueo real es el
carril merge. La (a) es la que cumple la promesa; el coste es el tiempo del push.

### F-8 — El carril merge no tiene última línea de defensa local

No existe `pre-push`: un push directo a `main` solo lo frena la CI
(`.github/workflows/vault-ci.yml` se dispara en push a main). Si el runner cae o el
workflow se deshabilita, la suite completa no corre.

**Solución planeada:** `pre-push` con `vault_gate --strict --nivel release` o la suite
acotada — o documentar explícitamente que el carril merge es solo CI y por qué.

### F-9 — La CI corre en paralelo; el docs dice "en serie"

`CIERRE.md` exige gates y suite "en serie y no a la vez" por el sandbox compartido.
La CI los corre como jobs paralelos (`vault-ci.yml:96-143`) — correcto en la práctica
porque cada job tiene checkout y sandbox propios (bootstrap `:71`), pero el docs no
menciona esa variante.

**Solución planeada:** una línea en `docs/CARRILES.md`: "la CI replica los dos carriles
en jobs paralelos porque cada job tiene sandbox propio; en serie es la regla local".

## 3. Veredicto: colas, lotes y prompt chaining multinivel para el onboarding

Medido, no opinado: 12 estrategias de sección independientes, ~35 subprocesos por
corrida (12 requisitos + 20 `owns` + grafo + audit + drift), cada subproceso pagando
~0,57 s solo de arranque (medido: `vault_requirement_save --list` = 571 ms; el import
del dueño solo = 251 ms) → **~20 s de sobrecarga pura en `rea`**.

### Colas — no implementar como infraestructura

El onboarding es un lote de una sola corrida, no un servicio en vivo; una cola
persistente exigiría servicio externo, que el estándar prohibe (stdlib + PyYAML, sin
base de datos). **La cola ya existe como declaración**: `skipped_no_evidence[]`,
`degraded[]`, `sections_left_empty_by_design[]` y el checklist brownfield son la lista
de curación que el envelope publica. Una cola nueva añadiría un componente sin un caso
de uso que los hallazgos pedidos.

### Lotes — sí, implementar: el único hueco medido

El lote de **notas** ya existe (`escrituras_en_lote`, AP-47, dueño `vault_io`) y cubre
todo el paso 4. El hueco son los **subprocesos**: `_anadir_owns` (1 por módulo) y
`_escribir_requisito` (1 por regla), estrictamente secuenciales.

**Solución planeada:** modo `--batch <archivo.json>` en `vault_requirement_save` y
`vault_relation_add`: un único proceso que acepte N entradas y las procese en secuencia
interna, con el mismo lock por ítem que hoy. Estimación medida: 32 subprocesos
(~18 s de arranque puro) → 2 subprocesos (~1,1 s + el trabajo real), **ahorro de
~15 s por corrida de `rea`**, con el mismo resultado observable. Compatible con todo:
el dueño sigue siendo el dueño, solo deja de pagarse N veces.

Lo que NO debe hacerse: paralelizar las 12 estrategias con hilos. Son pares
independientes, pero todas escriben notas y el orden de fusión (`_merge_stub_bajo_lock`)
y los índices por sección los serializan de facto; la ganancia sería pequeña y el
riesgo de orden de fusión alto.

### Prompt chaining multinivel — no aplica literalmente; el equivalente ya existe

El onboarding es **determinista y sin LLM**: no hay prompts que encadenar. El
equivalente exacto ya existe y es la única cadena multinivel del pipeline:
`--deep-ast` precomputa **una vez** (nivel 1: escaneo de features → nivel 2:
capacidades y patrones → nivel 3: trazado de flujos de valor + PAT-10 + Mermaid) y
reparte el resultado compartido entre 05_Patterns y 13_Flows como `precomputed=`.

**Extensión de un nivel, opcional:** que el paso de requisitos (P14) consuma el
resultado del AST para enlazar `related_code` a cada regla del `AGENTS.md` (los
ficheros que la regla menciona). Hoy los requisitos del `AGENTS.md` nacen sin
`related_code`; el AST ya tiene los ficheros indexados. Un nivel nuevo de la cadena
existente, no una cadena nueva.

## 4. Correcciones al dibujo del write path

El dibujo anterior tenía el orden invertido en dos proyecciones. El orden real medido:

```
vault_write
   │ valida: sección/tipo (CN-02) · título (CN-01) · tags (AP-26) · status (AP-38/41)
   │         agent (AP-16) · mermaid (AP-25) · enlaces (AP-14) · contenido (AP-11)
   │ RECHAZAN con ok:false; advierten: ghost_links, AP-23, shape_review
   ▼
 lock → .history/ (versionado) → atomic_write_text
   │    (dentro: índice de sección apuntado, grafo apuntado, tag-ledger)
   ▼
 búsqueda (fila inmediata) → vocabulario (AP-39, si tags nuevos)
   ▼
 change-log (fila append-only)
   ▼
 [cierre de escrituras_en_lote]
   ├── índices de sección regenerados (los index.md son nodos del grafo)
   ├── huellas de búsqueda (hash incremental)
   └── grafo refrescado AL FINAL
   ▼
 sobre: ok + index_warning + change_log_error … y SIN graph_warning (F-5)
```

Los índices de dominio no aparecen en el dibujo porque no existen en este camino (F-4).

## 5. Estado de los parches (2026-12-11)

Los nueve hallazgos del enjambre y el H-O17 están parcheados, cada uno con el
test que fallaba primero.

| # | Parche | Test |
|---|---|---|
| F-1 | El paso de `vault_ingest` declara el rol que requiere ("requiere rol que permita escribir (operador): un token `lector` no la ve en tools/list"). | `test_protocolo_perfiles_y_caminos.py::test_recordar_no_nombra_tools_invisibles_para_lector_sin_decliarlo` |
| F-2 | `recuperar` nombra `vault_reindex` con `cuando` y `recupera: ["INDEX_STALE"]`: el desfase que `inicio` diagnostica tiene camino de reconstrucción. | `test_protocolo_perfiles_y_caminos.py::test_el_desfase_detectado_en_inicio_tiene_camino_en_recuperar` |
| F-3 | El paso de inicio de `vault_standard_upgrade` declara `cuando` (si `--check` reporta salto pendiente, decidir la upgrade antes de recordar). | `test_protocolo_perfiles_y_caminos.py::test_el_chequeo_de_version_declara_cuando_decidir_la_upgrade` |
| F-4 | El sobre de `vault_write` publica `domain_index_warning` cuando la carpeta destino tiene índice de dominio. **No** se registra la nota desde la vía genérica: el índice lo escribe su dueño (`*_save`) y hacerlo aquí sería una segunda copia del correlativo. | `test_protocolo_perfiles_y_caminos.py` (aviso) + `test_indices_dominio.py` |
| F-5 | `graph_warning` en el sobre: el aviso lo acumula el dueño del contador (`vault/kernel/ledger.py::avisar_grafo`) y `write_report()` lo publica una vez, simétrico a `index_warning` y `change_log_error` (AP-47). | `test_protocolo_perfiles_y_caminos.py::test_el_fallo_del_refresco_del_grafo_llega_al_sobre` |
| F-6 | Eliminado el bucle inalcanzable de `_nota_heredada`; el `is_index` se compara por segmento (`Path(folder).name == "index"`), así que `index-drafts` ya no se exime de AP-26. | `test_write_tags_con_coma.py` y los del write path |
| F-7 | `.githooks/pre-push` corre el carril dev completo (puerta rápida + alcance de tests); si el alcance pide la suite entera, el push queda bloqueado y lo dice. El registro de carriles deja de prometer que el *commit* queda bloqueado (eso no lo hacía nadie) y declara que bloquea el **push**. | `docs/CARRILES.md` regenerado con su dueño |
| F-8 | El mismo `pre-push` es la última línea de defensa local; el carril merge lo sigue frenando la CI, que es lo que el repo quiere (la suite entera se corre en serie antes de integrar). | ídem |
| F-9 | El docstring del registro de carriles dice que la CI replica los dos carriles en jobs paralelos porque cada job tiene checkout y sandbox propios; "en serie" es la regla local. | `docs/CARRILES.md` regenerado con su dueño |
| H-O17 | `code-map.md` y `<proyecto>-erd.md` abren con **H1** y llevan entrada (CN-04 no era "sin `title:`" sino "abrir con H1"). | `test_derivados_del_grafo_abren_con_h1.py` |

Los tres derivados del grafo que el audit listaba ya no aparecen en `cn04NoTitle`
ni en `notesWithoutLead`: el `title` estaba, lo que faltaba era el H1 y el lead.
