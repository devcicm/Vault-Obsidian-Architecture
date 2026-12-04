<!-- propiedad: CARLOS IVAN CM · revisión: manual -->
# ADR-0022: Un solo significado para «Capa N» (DISP-1)

- **Estado:** propuesto (2026-12-03). Lo acepta o lo cambia el responsable.
- **Fecha:** 2026-12-03
- **Pregunta:** cuando un documento, un commit o un agente dice «Capa 3», ¿de qué numeración habla?
- **Alcance:** `CLAUDE.md`, `docs/architecture/MAPA-CAPAS.md`, `docs/architecture/layers.md`, `docs/BLUEPRINT.md` (derivado de `scripts/vault_blueprint.py`) y los diagramas de `.archify/`.
- **Responsable:** CARLOS IVAN CM, mantenedor del estándar (`AP-64`). Las opciones las redactó el agente.
- **Origen:** hallazgo DISP-1 de la auditoría del 2026-12.

## Contexto (Observado, 2026-12-03)

Hoy hay tres numeraciones con el mismo nombre:

| Documento | Cuántas | Qué numera | Ejemplo de «Capa 3» |
|---|---|---|---|
| `CLAUDE.md` §2, `MAPA-CAPAS.md`, `.archify/mapa-capas.html` | 6 | Capas de código: dónde vive cada pieza | Gobernanza y Consulta |
| `docs/BLUEPRINT.md` (derivado) | 7 | Planos del registro del blueprint | Contextos acotados → puertos |
| `docs/architecture/layers.md` | 6 | Vista conceptual del producto | Recuperación y contexto |

`CLAUDE.md` ya llama al blueprint «plano de 7 capas», y `layers.md` ya dice que su vista es «conceptual y explicativa, no normativa». Ningún documento dice cuál manda cuando se escribe «Capa N» a secas.

## Opciones

- **A. «Capa N» = capas de código; los otros dos cambian de nombre.** El blueprint pasa a «Plano N» y la vista conceptual a «Vista N». Es la numeración que usa el índice de contexto (`CLAUDE.md`) y la que dice dónde editar.
- **B. Siempre calificado.** Las tres conservan «Capa», pero siempre con apellido: «Capa de código 3», «Capa del blueprint 3», «Capa conceptual 3». No hay que renombrar, pero sí recordar el apellido cada vez.
- **C. Fundir en una sola numeración.** Son tres sujetos distintos (código, registro, producto); fundirlos haría una vista que no sirve a ninguno de los tres.

## Decisión (Propuesta: A)

1. «Capa N» sin calificar = **capa de código** de `MAPA-CAPAS.md` (1 Núcleo … 6 Meta-Gobernanza).
2. El blueprint renombra sus encabezados a «Plano N — …». Se cambia en `vault_blueprint.py` y se regenera con `vault_fix_all`, nunca a mano. Los anclajes viejos (`#capa-3--…`) se conservan con un alias en el propio documento durante un ciclo de release.
3. `layers.md` usa «Vista N» en su tabla y su título («Seis vistas conceptuales»), con una línea de equivalencia a las capas de código.
4. Cada documento afectado enlaza este ADR en su cabecera.

## Consecuencias

- Rompe anclas de enlaces externos al blueprint: por eso el alias de un ciclo.
- Los tests que buscan «Capa N —» en `BLUEPRINT.md` se actualizan en el mismo cambio. Es el único sitio que lo fija por texto.
- Ejecución: un PR propio tras la aceptación, no en el de la auditoría.
