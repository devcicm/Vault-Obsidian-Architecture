"""Dueño único de los formatos de instante y fecha del estándar.

Antes cada módulo escribía su `datetime.now(timezone.utc).strftime(...)` y el
repo convivía con cinco formas del mismo momento. Esta hoja las nombra; no las
unifica, porque cada una ya está persistida en notas, bitácoras y JSON que
otros leen (cambiar una es MIGRATION, no refactor).

| Función            | Forma                        | Dónde se usa                         |
|--------------------|------------------------------|--------------------------------------|
| `instante()`       | `2026-12-02T09:02:29.000Z`   | frontmatter (`created`, `updated`)   |
| `instante_s()`     | `2026-12-02T09:02:29Z`       | envelopes, bitácoras, eventos        |
| `fecha()`          | `2026-12-02`                 | fechas de nota y de informe          |
| `para_fichero()`   | `2026-12-02-090229`          | nombres de fichero                   |
| `compacto()`       | `20261202-090229`            | identificadores de instantánea       |

Unificado el 2026-12-02: los campos de nota `updatedAt` (onboard), `mergedAt`,
`createdAt`/`updatedAt` de los stubs de `vault_graph_fix`, `migratedAt`/`stagedAt`
y el `updated_at` que `vault_move` escribe en índice y grafo pasan a `instante()`.
Migrado el 2026-12-02 (MIGRATION aprobada por el responsable con «procede con
todo»): `historia.py` (`timestamp` de la cadena de versiones), `install.py`
(`instalado`), `indices/carpetas.py` (`updated_at`) e `indices/reconstruccion.py`
(`observed_mtime_utc`) escriben `instante_s()`; `listar.py` y `merge.py`, que
antes daban la mtime en hora local sin zona, escriben `instante()` porque
compiten con el `updatedAt` del frontmatter. Los valores viejos se siguen
leyendo: `leer()` y los lectores de cada fichero aceptan `+00:00`.

Sigue con `isoformat()` a propósito el `instante` del movimiento en
`vault_move` (`moved_at`): `vault_audit._grafo_posterior_a` lo compara con la
mtime de `graph.json` con `>`, y truncarlo a segundos daría por posterior un
grafo escrito en el mismo segundo pero antes del movimiento.

`leer()` es el lector común: acepta cualquiera de las formas ISO anteriores
(con `Z`, con desfase o solo fecha) y devuelve un `datetime` consciente en UTC.

Hoja del kernel: solo stdlib.
"""

from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Optional, Union


def ahora() -> datetime:
    """El instante actual, consciente y en UTC."""
    return datetime.now(timezone.utc)


def _o_ahora(momento: Optional[datetime]) -> datetime:
    return ahora() if momento is None else momento.astimezone(timezone.utc)


def instante(momento: Optional[datetime] = None) -> str:
    """`YYYY-MM-DDTHH:MM:SS.000Z`: la forma con la que el frontmatter guarda un instante."""
    return _o_ahora(momento).strftime("%Y-%m-%dT%H:%M:%S.000Z")


def instante_s(momento: Optional[datetime] = None) -> str:
    """`YYYY-MM-DDTHH:MM:SSZ`: instante a segundos (envelopes, bitácoras)."""
    return _o_ahora(momento).strftime("%Y-%m-%dT%H:%M:%SZ")


def fecha(momento: Optional[datetime] = None) -> str:
    """`YYYY-MM-DD` en UTC."""
    return _o_ahora(momento).strftime("%Y-%m-%d")


def para_fichero(momento: Optional[datetime] = None) -> str:
    """`YYYY-MM-DD-HHMMSS`: apto para nombres de fichero."""
    return _o_ahora(momento).strftime("%Y-%m-%d-%H%M%S")


def compacto(momento: Optional[datetime] = None) -> str:
    """`YYYYMMDD-HHMMSS`."""
    return _o_ahora(momento).strftime("%Y%m%d-%H%M%S")


def leer(valor: Union[str, date, datetime, None]) -> Optional[datetime]:
    """Un instante ISO 8601 como `datetime` UTC consciente, o `None` si no lo es.

    Acepta `...Z`, `...+00:00`, sin zona (se toma como UTC) y solo fecha
    (medianoche UTC). Un `date`/`datetime` ya construido pasa igual.
    """
    if valor is None or valor == "":
        return None
    if isinstance(valor, datetime):
        momento = valor
    elif isinstance(valor, date):
        momento = datetime(valor.year, valor.month, valor.day)
    else:
        texto = str(valor).strip()
        if texto.endswith(("Z", "z")):
            texto = texto[:-1] + "+00:00"
        try:
            momento = datetime.fromisoformat(texto)
        except ValueError:  # silencio: default
            return None
    if momento.tzinfo is None:
        momento = momento.replace(tzinfo=timezone.utc)
    return momento.astimezone(timezone.utc)
