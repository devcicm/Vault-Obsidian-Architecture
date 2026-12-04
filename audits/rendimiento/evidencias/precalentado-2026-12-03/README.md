# Evidencia: precarga ampliada y script compilado en memoria (2026-12-03)

## Alcance

Latencia vista por la llamada (de la petición a la salida del proceso) de cinco tools frecuentes en tres variantes:

- **frío:** `python <script> <args>`;
- **caliente_base:** la reserva de ESC-8 tal como está en `trabajo/esc-8`;
- **caliente:** la reserva de este cambio.

Datos de la medición:

- Equipo: Windows 10, Python 3.14.3, `PYTHONDONTWRITEBYTECODE=1`.
- Vault: copia de `vault-dev-codex`, 487 notas.
- 7 repeticiones intercaladas por variante.
- Código medido: esta rama combinada con el arreglo de la traza (PR #11). Sin ese arreglo, los ~2 s de escritura de la traza tapan cualquier diferencia.

Reproducir:

```bash
python audits/rendimiento/banco_precalentado.py --vault <copia> --reps 7 --worker-base <precalentado.py de trabajo/esc-8> --json banco.json
```

Los datos completos están en `banco.json`.

## Hallazgos (Observado)

Medianas en ms:

| Tool | Frío | Reserva ESC-8 | Reserva nueva | Nueva vs ESC-8 |
|---|---:|---:|---:|---:|
| vault_write `--help` | 847.7 | 562.4 | 511.9 | −50.5 (−9 %) |
| vault_list `--limit 20` | 875.6 | 599.6 | 562.9 | −36.7 (−6 %) |
| vault_read | 843.0 | 565.6 | 550.9 | −14.7 (−3 %) |
| vault_search | 1177.6 | 886.2 | 876.3 | −9.9 (−1 %) |
| vault_context_pack | 3026.1 | 2820.4 | 2775.1 | −45.3 (−2 %) |

- **De frío a reserva nueva:** entre −250 y −335 ms por llamada.
- **Todas las llamadas salieron con código 0.**
- **La compilación del script principal cuesta poco:** de 0,1 a 16 ms, menos de lo estimado (15–85 ms).
- **La ganancia nueva viene sobre todo de la precarga.** El import residual de `vault_write` baja de 102 a 72 ms y el de `vault_list` de 32 a 8 ms.

## Evidencia

- `banco.json`: mediana, mínimo, máximo y códigos de salida de cada tool y variante.
- Paridad: `tests/test_esc8_precalentado.py`, 11 tests en verde. Cubren la misma salida en frío y en caliente para read, search, write y list, y comprueban que el código compilado en memoria caduca si cambia el fuente.

## Riesgos y remediación

- **El coste grande que queda no es el arranque.** Es el worker aislado interior (~300 ms), la coherencia del índice (~295 ms en search) y la lectura de notas en context_pack. Cada uno cambia una garantía, así que van como propuesta en `docs/adr/0023-calentamiento-que-cambia-garantias.md` para el responsable.
- **El código compilado en memoria usa `runpy._run_module_code`, que es privado.** Si una versión de Python lo quita, `ejecutar` vuelve a `run_path` sin cambiar nada observable.
- **El ruido del equipo es comparable a las ganancias pequeñas** (read, search): de −10 a −15 ms con máximos que varían ±50 ms. Solo write, list y context_pack superan claramente el ruido.
