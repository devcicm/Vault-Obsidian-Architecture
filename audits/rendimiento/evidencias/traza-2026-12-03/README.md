# Traza de tools: el escáner de secretos solo mira lo nuevo (2026-12-03)

## Alcance

**Lo medido:** cuánto cuesta escribir `00_System/.tool-trace.json` en cada llamada a una tool, antes y después de que la guarda de secretos escanee solo las entradas nuevas. El cambio está en `vault/kernel/errors_trace.py`, en `_append_trace_entry` y `_guarda_de_las_nuevas`.

**Arnés:** [`audits/rendimiento/banco_traza.py`](../../banco_traza.py).

- **Vaults:** el arnés monta un vault limpio (`vault_init`) para cada combinación de tamaño de traza y tool.
- **Traza sembrada:** las `h` primeras entradas de una traza real de un vault de trabajo, de 500 entradas y 3,75 MB. La semilla no se versiona.
- **Tools:** `vault_list` y `vault_search --query arquitectura`.
- **Repeticiones:** 5 por caso, más una de calentamiento que no se cuenta.
- **Estadístico:** mediana.

**Máquina:** Windows 10 19045, Python 3.14.3.

**Código medido:**

| Etiqueta | Código | Fecha |
|---|---|---|
| `antes` | commit `90f5669e`, sin cambios | 2026-12-03 19:04 −06 |
| `despues` | el mismo commit con el cambio aplicado en el árbol | 2026-12-03 19:11 −06 |

## Hallazgos

**Observado:** antes, el coste por llamada crecía linealmente con el tamaño de la traza, y casi todo era el escáner. Con la traza llena (500 entradas, 3,85 MB), `traza.guarda_secretos` se llevaba unos 1,95 s de los 2,05–2,07 s de la llamada. La tool en sí trabajaba entre 4 y 22 ms.

**Observado:** después, el escáner tarda 2 ms o menos sea cual sea el tamaño de la traza. Lo que todavía crece es leer el JSON y reescribirlo entero.

### En proceso (envoltorio + trabajo + traza, sin worker aislado), ms

| h | traza | tool | llamada antes | llamada después | guarda antes | guarda después | append antes | append después |
|---:|---:|---|---:|---:|---:|---:|---:|---:|
| 0 | 0 MB | vault_list | 68,6 | 61,3 | 7,9 | 1,9 | 21,7 | 15,3 |
| 0 | 0 MB | vault_search | 41,6 | 42,7 | 0,9 | 0,2 | 12,7 | 13,6 |
| 100 | 0,81 MB | vault_list | 525,0 | 79,0 | 448,9 | 1,9 | 478,9 | 32,2 |
| 100 | 0,81 MB | vault_search | 469,9 | 53,5 | 415,4 | 0,2 | 439,0 | 24,8 |
| 250 | 2,37 MB | vault_list | 1499,5 | 106,9 | 1373,6 | 1,9 | 1454,9 | 59,6 |
| 250 | 2,37 MB | vault_search | 1311,4 | 72,5 | 1237,4 | 0,2 | 1281,9 | 43,8 |
| 500 | 3,85 MB | vault_list | 2074,0 | 134,8 | 1944,9 | 2,1 | 2029,4 | 86,9 |
| 500 | 3,85 MB | vault_search | 2048,2 | 86,8 | 1954,8 | 0,2 | 2019,3 | 58,6 |

### Extremo a extremo en frío (`python scripts/<tool>.py`, con el worker aislado), ms

| h | vault_list antes | vault_list después | vault_search antes | vault_search después |
|---:|---:|---:|---:|---:|
| 0 | 749 | 817 | 738 | 754 |
| 100 | 1223 | 826 | 1207 | 739 |
| 250 | 2120 | 785 | 2000 | 773 |
| 500 | 2764 | 815 | 2606 | 780 |

**Observado:** con h = 0 las dos versiones quedan dentro del ruido (±70 ms entre corridas).

**Observado:** con la traza llena, una llamada en frío baja de 2,6–2,8 s a 0,8 s. Esos 0,8 s que quedan son el arranque de dos intérpretes; ver `ESC-8` y la propuesta sobre el worker aislado.

## Evidencia

| Fichero | Qué contiene |
|---|---|
| `antes.json` · `despues.json` | Metadatos (commit, Python, plataforma, repeticiones) y la mediana de cada span por caso. |
| `antes.spans.jsonl` · `despues.spans.jsonl` | Un span por línea, 376 por corrida, con campos al estilo OpenTelemetry: `trace_id`, `span_id`, `parent_id`, `name`, `start_ns`, `dur_ms`, `attrs` y `etiqueta`. Las llamadas en frío solo tienen el span `llamada`. |

### Árbol de spans de una llamada en proceso

`envelope.inyectar` incluye la traza: es dentro de la inyección del envelope donde se escribe.

```
llamada {tool, h, rep, modo}
├── tool.trabajo {tool}
└── envelope.inyectar
    └── traza.append {entradas_nuevas}
        ├── traza.leer
        └── traza.escritura_atomica {bytes}
            └── traza.guarda_secretos {bytes}
```

**Observado:** el atributo `bytes` de `traza.guarda_secretos` muestra la diferencia de forma directa. Antes coincidía con el de `traza.escritura_atomica`, es decir, el fichero entero. Después es el tamaño de la entrada nueva.

**Cómo se instrumenta:** el arnés envuelve las funciones del camino de la traza dentro de su propio intérprete. El código del producto no lleva instrumentación.

### Reproducir

```bash
python audits/rendimiento/banco_traza.py --h 0,100,250,500 --reps 5 --frio \
  --etiqueta antes --semilla <vault>/00_System/.tool-trace.json \
  --json antes.json --spans antes.spans.jsonl
```

Sin `--semilla`, el arnés genera entradas sintéticas de unos 7 KB.

## Riesgos y remediación

**Decisión: por qué la equivalencia se sostiene.** Cada entrada que hay en disco pasó esta misma guarda cuando se escribió, y la rotación solo quita entradas. La guarda sigue corriendo antes de escribir: si una entrada nueva lleva un secreto, el fichero queda intacto. Lo fija `tests/test_traza_escanea_solo_lo_nuevo.py::test_una_entrada_nueva_con_secreto_no_se_escribe`.

**Observado: lo que cambia.** Si alguien mete a mano un secreto en la traza, ya no bloquea las escrituras siguientes. Antes las bloqueaba todas, y `log_trace` las descartaba sin avisar. Encontrar ese secreto en disco pasa a ser trabajo del auditor de secretos. Lo fija `test_un_secreto_puesto_a_mano_en_disco_ya_no_bloquea_lo_siguiente`.

**Observado: los tests nuevos discriminan.** Contra el código anterior fallan 2 de los 3, que es lo esperado: el tercero comprueba lo que no cambia.

**Propuesta: riesgo residual.** La lectura y la reescritura completas siguen siendo O(tamaño): unos 45 + 15 ms con la traza llena. Quitarlas exige un JSONL de solo añadir con rotación por tamaño, que cambia el formato que leen `query_trace` y otros lectores. Eso es una `COMPATIBLE_EVOLUTION` aparte y no entra aquí.
