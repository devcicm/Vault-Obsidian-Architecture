# AP-04 — Features aspiracionales documentadas como implementadas

## Por qué existe

El texto normativo —descripción, señal, prevención— está en `norma.py` y no se
repite aquí. La entrada se movió tal cual desde `NORM_CATALOG` el 2026-10-09
(deuda #10, lote AP-01..AP-20).

## La hipótesis medida (2026-10-09)

Se probó si la señal podía ser la **historia del `status`**: una nota entregada
cuyo `status` en git hubo tenido antes un estado planificado describiría en
presente lo que su propio histórico demuestra planeado. Medido el 2026-10-09
contra la copia de `/ans`, la señal fue **nula**. Por eso la norma siguió sin
detector y declaró el hueco en `cobertura_descubierta`, y por eso su
enforcement fue `audit` a propósito (Parte A del plan de estrés, L3,
2026-11-17) y no guard: distinguir «lo describe en presente» de «ya está
desplegado» exige leer el cuerpo de la nota contra el estado real del sistema,
que no está en la nota ni en el vault en el momento de escribirla. Un guard
que decidiera por el tiempo verbal del cuerpo rechazaría la referencia que
describe en presente lo que sí existe y dejaría pasar la promesa escrita en
futuro: un guard débil que da verde sin medir. Severidad alta sin
`tools_enforcing` fue decisión anotada el 2026-11-29 (G-11,
`docs/AUDITORIA-DE-GOBIERNO.md`), no un hueco.

## El hueco saldado (2026-12-12)

El 2026-12-12 (C-2 del inventario de curación) el catálogo dejó de prometer lo
que no vigilaba por el otro lado: `enforcement: audit` significa, por
definición del registro (`vault/kernel/normativa/norms_catalog.py`), «vault_audit
la detecta retrospectivamente» — y ninguna tool la detectaba. La salida no fue
bajar a `recommended` sino **cerrar el hueco con un detector real**:
`vault_audit._detect_aspiracional_en_presente` — una nota con `status` de
trabajo no terminado (`planned`, `in-progress`) o sin `status`, que además
describe en presente en su entrada («es», «soporta», «permite»…). El hallazgo
es informativo y sin peso: el audit nombra la nota para que la curación la
revise, no bloquea por el tiempo verbal (la hipótesis del 2026-10-09 sigue
midiendo por qué no es un bloqueo). El campo `cobertura_descubierta` se retiró
del catálogo: declarar un hueco y un detector a la vez es decir dos cosas
contrarias; el registro del hueco vive en la historia de este fichero y de
`norma.py` (git).

## Por qué no es un guard

Sigue sin bloquear en el write path a propósito. El detector es una heurística
de texto declarada como tal: el audit NOMBRA la nota (`aspirationalInPresent`,
informativo y sin peso en el healthIndex) para que la curación la revise, pero
el write path no rechaza una nota por el tiempo verbal de su entrada — la
misma nota que hoy describe en presente lo no desplegado puede ser la que
mañana documenta lo ya desplegado, y un rechazo por heurística daría verde
sin medir. La severidad sigue siendo alta; lo que hay es una detección
informativa, no una puerta de escritura.

## Por qué solo se detecta

G-11 (2026-11-29), vigente tras el detector del 2026-12-12: la norma es de
severidad alta sin `tools_enforcing` porque distinguir «lo describe en
presente» de «ya está desplegado» exige leer el cuerpo de la nota contra el
estado real del sistema — un hecho externo al vault que cambia después de
escribirla. El detector nombra el hallazgo y la curación decide; no hay
herramienta que verifique el despliegue de lo que una nota describe, y
bloquear sin ese dato sería dar verde sin medir.

## Las caras

Derivadas al migrar, no escritas a mano: cada `ruta::símbolo` es una función
que nombra AP-04 en su cuerpo dentro de una tool que el catálogo declara, o un
`test_*` de `tests/` que la ejercita con el criterio de la capa 4.
`vault_norms --check-framework` falla si alguna deja de existir.

- **Detecta**: `vault_audit._detect_aspiracional_en_presente` y `vault_audit.vault_audit`.
- **Tests** (`tests/`): `tests/test_ap04_tiene_detector.py` (el contrato del detector) y `tests/test_ap04_hipotesis.py` (la historia de la hipótesis medida).
