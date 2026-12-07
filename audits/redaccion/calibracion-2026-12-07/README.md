# Calibracion de los presupuestos por forma (PAT-12)

**Fecha:** 2026-12-07 ? **Corpus:** 418 notas reales de los vaults consumidores
en %TEMP% (14 vaults, v41.28) ? **Metodo:** percentiles por forma
- p50 -> `nominal`
- p75-p90 -> `max` (techo)
- p25 -> `min`

El dato canonico vive en `vault/kernel/redaccion.py` (`ESPECIFICACIONES_FORMA`); esta tabla se genero leyendolo, no a mano.

| Forma | min lin | nom lin | max lin | min pal | nom pal | max pal |
|---|---|---|---|---|---|---|
| `acta` | 10 | 25 | 90 | 70 | 200 | 700 |
| `articulo` | 25 | 70 | 260 | 200 | 600 | 2200 |
| `auditoria` | 20 | 50 | 250 | 150 | 750 | 2400 |
| `decision` | 10 | 25 | 80 | 60 | 180 | 1200 |
| `ensayo` | 25 | 60 | 220 | 200 | 500 | 1800 |
| `esquema` | 6 | 15 | 60 | 30 | 100 | 500 |
| `informe` | 15 | 50 | 200 | 120 | 500 | 1800 |
| `memoria` | 30 | 100 | 350 | 250 | 900 | 3000 |
| `minuta` | 8 | 20 | 60 | 50 | 150 | 500 |
| `referencia` | 8 | 30 | 150 | 50 | 300 | 1200 |
| `reporte` | 12 | 35 | 150 | 80 | 450 | 1500 |
| `resumen` | 8 | 20 | 60 | 50 | 150 | 500 |
| `sintesis` | 12 | 40 | 150 | 90 | 350 | 1200 |
| `sintesis_ejecutiva` | 10 | 25 | 80 | 70 | 200 | 700 |

## La decision que el dato forzo

El primer intento fue un guard duro en `vault_write --shape` (`CONTENT_TOO_SHORT` bajo el minimo). La CI lo ejecuto sobre un informe legitimo de 9 lineas con todas las secciones correctas contra un minimo p25 de 15 (`informe`) y lo rechazo: calibrar el minimo con percentiles del corpus y bloquear castiga la variedad legitima del corpus. El guard se retiro y el veredicto quedo informativo (`shape_review`, estado `bajo`/`en_rango`/`alto`); la norma PAT-12 lo formaliza como `enforcement: recommended`, la misma frontera que PAT-9 dibuja al reves (esquema generado: maximo duro; nota documental: decide quien escribe).

## Verificacion

- `tests/test_redaccion_presupuestos.py`: presupuestos presentes y coherentes en las formas del dueno.
- `tests/test_write_shape_presupuesto.py`: `shape_review` informa y no bloquea; sin `--shape` no hay veredicto.
- `normas/PAT-12/test_pat12_norma.py`: el paquete sirve la entrada del catalogo y el presupuesto vive en el dueno.

## Como reproducir la tabla

```bash
python -c "import sys; sys.path[:0]=['scripts','.']; from vault.kernel.redaccion import ESPECIFICACIONES_FORMA as E; [print(f, E[f]["presupuesto"]) for f in sorted(E)]"
```
