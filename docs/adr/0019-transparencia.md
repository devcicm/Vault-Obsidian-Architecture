<!-- propiedad: CARLOS IVAN CM · revisión: manual -->
# ADR-0019: Transparencia: nada se omite sin un campo que lo diga (RDD-23)

- **Estado:** aceptado (2026-12-03), opción C.
- **Fecha:** 2026-12-03
- **Pregunta:** ¿qué contrato garantiza que una tool no resuelve, omite ni oculta nada en silencio, y cómo se impide que vuelva a pasar?
- **Alcance:** los sobres JSON de las tools del catálogo (`scripts/*.py` y `vault/`) y su backend nativo MCP (`AP-48`). No toca `meta_toolkit`.
- **Responsable:** CARLOS IVAN CM, mantenedor del estándar (`AP-64`). Las opciones las redactó el agente.
- **Origen:** pedido del responsable: «transparencia de lo que pasa, conocimientos, operaciones, datos». Fila RDD-23 del [RDD](../RDD.md) y entrada «Transparencia» del [glosario](../GLOSARIO.md).

## Contexto (Observado, 2026-12-03)

- Ya hay campos que dicen lo que una tool hizo por su cuenta. `vault_read` da `resolved_from`, `resuelta_por` y `vigente_en`. `vault_search` da `incomplete` y `skipped`. Una nota oculta por CIA da `PERMISSION_DENIED` con su nivel.
- Cada campo nació por separado. No hay un vocabulario común ni una regla que obligue a usarlo.
- Un barrido AST cuenta 308 `except` que solo hacen `pass`, `continue` o `return` vacío. Están en 111 módulos y 58 tools. 118 saltan un elemento dentro de un bucle y 190 caen a un valor por defecto.
- Es una cota superior. En una muestra de 21 revisados a mano, unos 6 eran opacos de verdad. El resto eran limpieza o defaults legítimos.
- Los 6 opacos confirmados se corrigieron en el commit 73f031eb y antes; los fija `tests/test_transparencia.py`. Cada uno ganó un campo:
  - `unreadable_notes` en `vault_move --impact`, `vault_delete` y `vault_ingest`;
  - `pack_notes_dropped` en `vault_ingest`;
  - `ap25_warning` en `vault_write`;
  - un aviso en `warnings` en `vault_context_pack`;
  - `secciones_error` en `vault_search --direcciones`.
- El repo ya tiene un patrón para deuda medida: un guard con línea base que solo puede encoger (`vault_baseline`, por ejemplo `vault_excepcion_declarada`).

## Opciones

- **A. Solo el principio.** RDD-23 y el glosario lo enuncian, y cada opaco se corrige cuando aparece. No cuesta nada, pero no impide que entre un `except: continue` nuevo.
- **B. Vocabulario común de omisión.** Un registro en el núcleo nombra los campos permitidos:

  | Qué se dejó fuera | Campo |
  |---|---|
  | Un dato que no se pudo leer | `unreadable_notes` |
  | Un dato excluido a propósito | `skipped` o `*_dropped` |
  | Un resultado parcial | `incomplete` |
  | Una norma sin comprobar | `<norma>_warning` |
  | Una resolución hecha por la tool | `resolved_from` / `resuelta_por` / `vigente_en` |
  | Un aviso libre | `warnings` |

  La regla: si el campo falta, no se omitió nada. Si aparece, nombra qué y por qué. Los `declared_returns` del contrato los declaran, y el backend MCP los devuelve igual (`AP-48`).
- **C. B más un guard que no deja crecer el silencio.** `vault_silencio --check --strict` cuenta los `except` que omiten sin campo y compara contra una línea base congelada que solo puede encoger.
  - Un `except` nuevo que omite tiene dos salidas: escribe uno de los campos de B o declara su motivo en la misma línea (`# silencio: limpieza` o `# silencio: default`).
  - El guard entra en la puerta rápida.
  - Los 89 casos pendientes de Normas y Salud del Vault se revisan contra la línea base, no de golpe.

## Recomendación (Propuesta)

**C.** B sola fija el idioma pero no evita que el hueco vuelva. A no cambia nada de lo que ya pasó. C sigue el mismo patrón que `vault_excepcion_declarada`: mide, congela y solo deja encoger, sin pedir una migración de golpe.

## Decisión

**C**, aceptada por el responsable (`AP-64`) el 2026-12-03: «Acepto C».

Cómo quedó implementada:

- `scripts/vault_silencio.py --check --strict` entra en la puerta rápida (puerta `silencio`, eje seguridad). Se ampara en `AP-37` («no-op silencioso»); no se creó una norma nueva.
- Mide los árboles de `vault_arch` (`scripts/` y `vault/`) salvo `meta_toolkit`, que queda fuera por el alcance de arriba.
- Motivos admitidos: `# silencio: limpieza` (el fallo no toca el resultado) y `# silencio: default` (la ausencia es el valor esperado). Un motivo distinto se reporta en `unknown_reasons` y no exime.
- La línea base `scripts/silencio-baseline.json` nació con 364 sitios (el barrido del contexto contaba 308 sobre un alcance más estrecho). Objetivo: 0 antes del 2027-06-30, revisión cada 90 días. Congelar un sitio nuevo exige `--admitir-nuevos`. Primera revisión (2026-12-03): 312 tras el lote del núcleo; 267 tras el de auditoría y deriva; 225 tras el del grafo; 175 tras el del paquete `vault/` y `cli/`; 123 tras el del meta-toolkit.
- Lo fija `tests/test_silencio.py`.

## Consecuencias

- Ningún sobre pierde campos. Los nuevos solo aparecen cuando hay algo que decir, así que los dorados actuales no cambian.
- La línea base nace con los `except` silenciosos de hoy, menos los ya corregidos. Cada revisión la encoge.
- Una tool nueva que omite en silencio no pasa la puerta rápida.
- El guard no prueba que el campo sea *correcto*, solo que existe o que el silencio está declarado. Un motivo mal puesto (`# silencio: default` sobre un opaco real) se ve en revisión, no en la puerta.
