<!-- propiedad: CARLOS IVAN CM · revisión: manual -->
# ADR-0018: Dirección de memoria: zona › estante › nota › sección (RDD-22)

- **Estado:** aceptado (2026-12-03), opción D.
- **Fecha:** 2026-12-03
- **Pregunta:** ¿cómo dice el baúl *dónde* está un recuerdo, por debajo de la nota, sin embeddings y sin un índice nuevo?
- **Alcance:** `vault/kernel/direccion.py` (hoja nueva), `vault_search`, `vault_read`, `vault_subgraph` y la lectura de `00_System/move-log.json`.
- **Responsable:** CARLOS IVAN CM, mantenedor del estándar (`AP-64`). Las opciones las redactó el agente.
- **Origen:** idea del responsable, inspirada en 5S/Seiton («un lugar para cada cosa»). Fila RDD-22 del [RDD](../RDD.md).

## Contexto (Observado, 2026-12-03)

- `vault_search` puntúa por nota con BM25 (`vault/indices/bm25.py`). Devuelve `path`, `title` y un `preview` de 200 caracteres. No dice en qué parte de la nota está la respuesta.
- `vault_read` lee la nota entera. Para usar un párrafo, el agente gasta el contexto de toda la nota.
- El grafo quita el `#ancla` de los enlaces (`vault/grafo/graph_fix.py`). La sección existe en Obsidian (`[[nota#Encabezado]]`), pero no en las tools.
- `00_System/move-log.json` guarda cada movimiento (`from`, `to`). Ningún lector lo usa para resolver una ruta vieja.
- La idea del responsable: como un artículo en un rack, cada recuerdo tiene una etiqueta de ubicación (área, rack, nivel, hueco). Una consulta devuelve ubicaciones, como un almacén vectorial pero sin embeddings, y luego se consulta solo esa zona. Se puede volver atrás por referencias y avanzar por nodos del grafo.

## Opciones

- **A. Índice por sección en `search-index.json`.** Una fila por encabezado. El índice crece varias veces (hoy 3 MB para 451 notas) y cambian los dorados del índice.
- **B. Campo `zone:` en el frontmatter.** Duplica lo que ya dice la ruta. Dos fuentes para lo mismo, que se desincronizan al mover una nota.
- **C. Embeddings.** Rompe la promesa del producto: sin base de datos, sin embeddings y sin dependencias externas.
- **D. Dirección derivada y localización perezosa.** La dirección se calcula de la ruta y los encabezados, no se guarda. BM25 elige las notas con el índice que ya existe. Solo para las mejores N notas se lee el archivo, se parte en secciones y se puntúan las secciones en local.

## Decisión

**D**, decidida por el responsable el 2026-12-03: «Todo lo que hablas y lo que comentas, sí es a lo que yo me refiero. Está correcto. Vamos a implementarlo.»

La dirección tiene cinco niveles, de lo general a lo particular:

| Nivel | Analogía 5S | De dónde sale |
|---|---|---|
| Zona | Área | Carpeta de sección registrada (`07_Knowledge`) |
| Estante | Rack | Subcarpetas bajo la zona |
| Nota | Nivel | El archivo `.md` |
| Sección | Hueco | Ruta de encabezados (`## A › ### B`), ancla compatible con Obsidian |
| Rango | Posición | Líneas `L40–72`. Pista volátil: cambia al editar la nota |

- `vault/kernel/direccion.py` es una hoja del núcleo, sin dependencias de dominio. Parte el cuerpo en secciones y respeta los bloques de código (```` ``` ```` y `~~~`).
- `vault_search --direcciones` añade a cada resultado sus mejores secciones, con la dirección y el enlace `[[ruta/nota#Encabezado]]` (con ruta, para que dos notas homónimas no compartan dirección). Sin la bandera, la salida no cambia.
- `vault_read --path "nota.md#Encabezado"` devuelve solo esa sección y su dirección.
- **Regresión:** una ruta que ya no existe se resuelve siguiendo `move-log.json`, y la respuesta dice cómo con `resuelta_por`. Una nota con `superseded_by` se sigue leyendo (no-derogación) y la respuesta añade `vigente_en` con la ruta de la que la sustituye. `vault_subgraph --seeds` acepta direcciones (se quita el ancla) y `--direction in` da las referencias entrantes.

## Consecuencias

- RDD-22 queda parcial: la dirección llega a la sección. El rango de líneas es una pista, no una dirección estable.
- `search-index.json` no cambia de forma. Los dorados del índice no se tocan.
- El coste nuevo solo lo paga quien pide `--direcciones`: leer N archivos ya elegidos por BM25.
- Un encabezado renombrado rompe un ancla vieja. `vault_read` responde con las secciones que sí existen, no con un error mudo.
