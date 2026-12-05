<!-- propiedad: CARLOS IVAN CM · revisión: manual -->
# ADR-0024: D3 sale de C — la traza supera 1 MB y el cold-start de Linux se declara

- **Estado:** D3-A aceptada (2026-12-04); D1-A sigue solo en Windows y su hueco de Linux queda declarado. Lo acepta o lo cambia el responsable.
- **Fecha:** 2026-12-04
- **Pregunta:** ADR-0023 dejó D3 en C con una condición («se revisa si la traza supera ~1 MB») y dejó D1-A solo en Windows. ¿Qué se decide con la medida del 2026-12-04?
- **Alcance:** `vault/kernel/errors_trace.py` y sus lectores (`query_trace`); `scripts/vault_produccion.py` para la propiedad descubierta; `audits/rendimiento/` para la evidencia.
- **Responsable:** CARLOS IVAN CM, mantenedor del estándar (`AP-64`). Las mediciones las hizo el agente.
- **Origen:** cierre S8.2 de `docs/PLAN-CURE.md`, que recoge los riesgos que ADR-0023 dejó declarados.

## Contexto (Observado, 2026-12-04)

`vault/kernel/errors_trace.py` rota la traza por **número de entradas**
(`TRACE_MAX_ENTRIES = 500`), no por tamaño. Cada escritura lee el JSON entero,
lo serializa y lo escribe de forma atómica; ADR-0023 midió 60–135 ms por
entrada. La condición de revisión de D3 era ~1 MB.

| Traza | Bytes | Entradas | Bytes por entrada (aprox.) |
|---|---:|---:|---:|
| `00_System/.tool-trace.json` del vault consumidor | 2.085.783 | 500 | 4,17 KB |
| `vault-sandbox/00_System/.tool-trace.json` | 630.852 | 500 | 1,26 KB |

La traza del vault consumidor **supera el umbral** (2,0 MB frente a ~1 MB) y el
límite por entradas no acota los bytes: con 500 entradas grandes el fichero
puede seguir creciendo. El coste de escritura y el tamaño no dependen del
número de entradas, sino de su contenido.

## Decisión

1. **D3 pasa de C a A.** La traza se escribe en `errors-trace.jsonl`,
   append-only, con rotación **por tamaño** (segmentos de ~1 MB, conservando un
   número declarado) y escritura O(1). Los lectores leen el JSON antiguo
   mientras exista y ambos formatos durante un periodo declarado. La migración
   es compatible y no borra la traza actual.
2. **La implementación va en su propio cambio**, no en el de S7: toca el
   formato de un artefacto de observabilidad y sus lectores. Queda con dueño
   (`meta_toolkit — vault_errors_trace`) y fecha límite **2027-03-31**; hasta
   entonces la traza actual sigue siendo válida y no se reescribe.
3. **El cold-start de Linux se declara, no se finge.** D1-A precalienta el
   worker interior solo en Windows porque es el único sitio donde el límite de
   memoria se puede diferir sobre un proceso vivo. En Linux el supervisor nace
   con el límite y el arranque sigue en frío. Se registra como propiedad
   `descubierta` en `vault_produccion` con su motivo. D1-B (ejecutar en proceso
   dentro de la reserva de un solo uso) sigue descartada por `SP-04`: perdería
   la contención de nietos.

## Consecuencias

- No hay cambio de código de traza en este cierre: D3-A queda decidida y
  fechada, con la medida que la justifica. El formato actual se mantiene hasta
  que su cambio propio aterrice.
- `vault_produccion --check` publica el hueco de Linux como descubierto; la
  madurez del producto no se rebaja porque el registro separa promesas al
  consumidor (`PREGUNTAS`) de propiedades afirmadas que dependen de una máquina
  (`AFIRMADAS`).
- La próxima revisión de D3 compara bytes y latencia por entrada, no solo el
  número de entradas. Si la implementación no llega antes de la fecha, el ADR
  se sustituye con otro que lo declare; no se reescribe este.
