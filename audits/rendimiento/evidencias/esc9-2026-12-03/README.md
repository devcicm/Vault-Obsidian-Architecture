# ESC-9 — evidencias de D1 y D2 (ADR-0023), 2026-12-03

**Alcance.** Este documento mide dos decisiones de ADR-0023:

- **D1:** el servidor MCP precalienta el worker aislado interior. Solo aplica en Windows.
- **D2:** la identidad `stat` se guarda en el índice.

**Banco.** Las medidas se tomaron con `audits/rendimiento/banco_precalentado.py`, con estas condiciones:

- se usó una copia de `vault-dev-codex`, con 449 notas, mtimes conservados y reindexada;
- cada fila es la mediana de 5 repeticiones, en ms;
- la máquina es Windows 10 con Python 3.12.

Las columnas significan:

- `frio`: el proceso arranca sin reserva.
- `caliente_base`: la reserva del servidor sin D1. Es el worker de antes de este cambio.
- `caliente`: la reserva con D1.

## D1 — `banco-d1-d2.json`

| Tool | frío | caliente (base) | caliente (D1) | Δ D1 |
|---|---:|---:|---:|---:|
| vault_write | 805 | 476 | 168 | −308 |
| vault_list | 793 | 518 | 250 | −268 |
| vault_read | 756 | 509 | 240 | −269 |
| vault_search | 1051 | 801 | 530 | −272 |
| vault_context_pack | 2447 | 2215 | 1897 | −318 |

Observado: el ahorro es de unos 270–320 ms por llamada. Esto encaja con el coste medido antes de lanzar el Python contenido en el Job, que estaba entre 290 y 370 ms.

### Primera medición descartada

La primera medición de D1 se publicó en el commit anterior con el fichero de este mismo nombre. En ella solo `vault_list` mejoraba.

La causa: las tools hacen `sys.path.insert(0, raíz)` aunque la raíz ya esté (`scripts/vault_read.py:48`). Esa entrada repetida hacía que `sys.path` no coincidiera con el de la reserva, así que la reserva se descartaba siempre.

La corrección es comparar el orden de búsqueda sin repeticiones (`_orden_de_busqueda`). Además, el worker adopta el `sys.path` exacto de la llamada antes de importar el callback. Lo cubren dos tests:

- `test_una_entrada_repetida_en_sys_path_no_la_descarta_y_el_worker_la_ve`
- `test_otro_orden_en_sys_path_la_descarta`

## D2 — `banco-estricta.json`

Se midió el mismo banco con `VAULT_COHERENCIA_ESTRICTA=1`, es decir, sin D2. La medición se hizo antes de la corrección de D1, así que se compara la columna `caliente_base`.

| Tool | estricta | normal (D2) | Δ D2 |
|---|---:|---:|---:|
| vault_search | 894 | 801 | −93 |
| vault_context_pack | 2312 | 2215–2228 | ≈ −90 |

Inferencia: el ahorro es menor que los ~295 ms que se estimaron. La razón es que `_HUELLAS`, la caché del proceso, ya evitaba rehashear dentro de la reserva cuando quedaba viva. D2 ahorra sobre todo en procesos fríos y en la primera consulta de cada reserva.

## Riesgos y apagado

- **D1:**
  - Si el entorno, el cwd o el orden de `sys.path` difieren, la reserva se descarta: se detiene su Job y la llamada arranca en frío.
  - Una reserva sin usar muere con su padre.
  - Linux sigue en frío, porque no tiene un límite de memoria equivalente al Job.
- **D2:**
  - Una reescritura que conserve tamaño, mtime e inodo no se detecta en modo normal en Windows.
  - `VAULT_COHERENCIA_ESTRICTA=1` la detecta siempre.
  - Las notas con mtime a menos de 2 s del índice se rehashean siempre (el caso «racy»).

Ambas reservas y cachés están en el inventario de ADR-0023, comprobado por `tests/test_esc9_inventario_caches.py`.
