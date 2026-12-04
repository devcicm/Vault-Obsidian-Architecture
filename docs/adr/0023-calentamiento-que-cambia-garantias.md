<!-- propiedad: CARLOS IVAN CM · revisión: manual -->
# ADR-0023: Tres ahorros de latencia que cambian una garantía (ESC-9)

- **Estado:** propuesto (2026-12-03). Cada decisión (D1, D2, D3) se acepta o se rechaza por separado.
- **Fecha:** 2026-12-03
- **Pregunta:** después de ESC-8 (reserva precalentada) y de escanear solo lo nuevo en la traza, ¿qué hacemos con los tres costes que quedan? Ninguno se puede quitar sin tocar una garantía.
- **Alcance:**
  - D1: `vault/kernel/aislamiento.py` y `wrap_main` en `scripts/vault_errors.py`;
  - D2: `vault/indices/coherencia.py` y `vault/indices/reconstruccion.py`;
  - D3: `vault/kernel/errors_trace.py` y sus lectores (`query_trace`).
- **Responsable:** CARLOS IVAN CM, mantenedor del estándar (`AP-64`). Las opciones y las mediciones las preparó el agente.
- **Origen:** investigación de precalentado del 2026-12-03, con datos en `audits/rendimiento/evidencias/`.

## Contexto (Observado, 2026-12-03, Windows 10, Python 3.14)

Coste de una llamada MCP después de ESC-8 y del arreglo de la traza:

| Tramo | Coste | Qué lo causa |
|---|---|---|
| Worker aislado interior | 290–370 ms | `wrap_main` lanza un segundo Python (Job object en Windows, supervisor en Linux) que vuelve a importar `vault_errors` y la tool |
| Coherencia del índice en `vault_search` | ~295 de ~440 ms | `coherencia_indice` hashea con SHA-256 todas las notas en cada consulta. La caché `_HUELLAS` solo dura lo que el proceso, y cada llamada es un proceso nuevo |
| Lectura de notas en `vault_context_pack` | ~950 ms de frontmatter y ~630 ms de lectura, sobre 408 notas | Hasta tres pasadas de coherencia más el parseo en vivo |
| Escritura de la traza | 60–135 ms | Cada entrada reescribe el JSON entero de la traza: parsear, serializar y escribir de forma atómica |

Lo que ya se hizo sin cambiar ninguna garantía:

- ESC-8: la reserva precalentada.
- La traza escanea solo lo nuevo.
- La precarga ampliada y el script compilado en memoria (`mcp/python/precalentado.py`).

## D1. El worker aislado interior

- **A. Precalentar también el worker interior.** La reserva exterior lanza, mientras espera la petición, el hijo aislado con sus imports hechos. La contención no cambia: mismo Job object, mismo supervisor y el mismo fichero de admisión. Pero los límites que hoy se fijan al lanzar el hijo pasarían a aplicarse cuando llega la llamada: el tiempo, y en Linux también la memoria vía rlimit. Para la memoria hace falta `prlimit` sobre un proceso vivo, y eso cambia `aislamiento_linux`.
- **B. Ejecutar en proceso cuando ya se está dentro de la reserva de un solo uso.** La reserva ya es un proceso por llamada. Se ahorran 290–370 ms, pero se pierde la contención del árbol: en Windows, sin Job object, un nieto que deje la tool sobrevive al cierre.
- **C. No tocar nada.**

**Propuesta: A**, en un changeset propio, con un test de paridad de límites (tiempo y memoria) en Windows y en Linux. B queda descartada mientras la contención de nietos sea un requisito (`SP-04`).

## D2. Coherencia del índice sin rehashear

- **A. El índice guarda junto a `content_hash` la identidad `stat` con la que se midió** (`ino`, `size`, `mtime_ns` y `ctime_ns`). `coherencia_indice` solo rehashea si el `stat` actual es distinto. El formato del índice crece en un campo opcional: es una evolución compatible, porque quien no lo conozca lo ignora y un índice sin el campo se rehashea como hoy.
  - **Coste para la garantía (Inferencia):** `index_ok` pasa de «los bytes son los indexados» a «el `stat` es el indexado».
    - En Linux `ctime` no se puede fijar desde el espacio de usuario, así que la diferencia es mínima.
    - En Windows `ctime` es la fecha de creación. Una reescritura in situ que conserve tamaño y `mtime` (p. ej. `robocopy /COPY:DAT` sobre el mismo fichero) pasaría por «sin cambios».
- **B. Caché de huellas persistida aparte.** Descartada: `vault_search` es una tool del perfil `lector` y dejaría de ser de solo lectura.
- **C. No tocar nada.** El coste sigue creciendo con el vault, lineal en el número de bytes.

**Propuesta: A**, con un modo estricto (`VAULT_COHERENCIA_ESTRICTA=1`) que rehashea siempre, para auditorías y para la puerta `merge`.

## D3. Traza append-only en JSONL

- **A. Formato nuevo `errors-trace.jsonl`, append-only y con rotación por tamaño.** Se lee el JSON antiguo mientras exista. `query_trace` y los demás lectores leen ambos formatos durante un periodo declarado. Escribir una entrada pasa a ser O(1): 60–135 ms → <5 ms (Inferencia, sin medir).
- **B. Mantener el JSON y añadir una caché del contenido ya parseado.** Ahorra el parseo, pero no la escritura atómica del fichero entero.
- **C. No tocar nada.** Ya bajó de ~2 s a 60–135 ms.

**Propuesta: C por ahora.** El tramo es pequeño frente a D1 y D2, y cambiar el formato obliga a migrar a los lectores. Se revisa si la traza supera ~1 MB.

## Consecuencias

- Hasta que el responsable acepte, el código no cambia en D1, D2 ni D3.
- Cada decisión aceptada va en su propio PR, con banco antes y después en `audits/rendimiento/evidencias/` y tests de paridad.
- Esto no deroga nada: si se rechaza, este ADR queda como registro de las mediciones.
