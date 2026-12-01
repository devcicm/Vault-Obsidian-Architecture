"""Huella de un plan de escritura: el ensayo y la ejecución hablan del mismo plan.

RSC-1 (plan 2026-11-30). Una tool con ensayo (`--dry-run`) y modo real no
vinculaba los dos: el agente revisaba un ensayo, el vault cambiaba (otra
sesión, una edición a mano) y la ejecución escribía un plan distinto del
revisado sin avisar. Con la huella, el ensayo publica `plan_id` y el modo real
con `--accept-plan <id>` recalcula el plan y se niega a escribir si no
coincide (`PLAN_CHANGED`).

Qué entra en la huella, por cada nota que el plan tocaría:

- la ruta relativa al vault, en forma POSIX (en Windows `\\` daría otra huella);
- la huella del fichero que ya está en disco, o `None` si no existe: si alguien
  lo edita entre el ensayo y la ejecución, el plan cambia;
- la huella del contenido que se escribiría, **sin lo volátil**: los campos de
  frontmatter que cada corrida estrena (`id`, `createdAt`, `updatedAt`,
  `expand_by`) y los instantes ISO 8601 del cuerpo. Sin quitarlos, dos ensayos
  seguidos darían huellas distintas y la aceptación sería imposible.

Las entradas se ordenan por ruta y se serializan como JSON canónico
(`sort_keys`, separadores fijos): el orden en que la tool las produjo no
cuenta.

Hoja del núcleo: sin I/O y sin dependencias de dominio.
"""

from __future__ import annotations

import hashlib
import json
import re
from typing import Iterable, List, Optional, Tuple

__all__ = ["CAMPOS_VOLATILES", "LONGITUD", "contenido_estable", "huella_de_bytes",
           "huella_de_plan"]

#: Campos de frontmatter que cada corrida estrena aunque el plan sea el mismo.
CAMPOS_VOLATILES = ("id", "createdAt", "updatedAt", "expand_by")
#: Caracteres hexadecimales del identificador publicado: 64 bits bastan para
#: distinguir planes de una misma tool y caben en una línea de comando.
LONGITUD = 16

_RE_INSTANTE = re.compile(
    r"\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?(?:Z|[+-]\d{2}:?\d{2})?")
_RE_CAMPO_VOLATIL = re.compile(
    r"^(?:" + "|".join(re.escape(c) for c in CAMPOS_VOLATILES) + r")\s*:.*$", re.M)


def contenido_estable(texto: str) -> str:
    """El contenido sin lo que cambia de una corrida a otra, con finales LF."""
    texto = texto.replace("\r\n", "\n")
    if texto.startswith("---\n"):
        fin = texto.find("\n---", 4)
        if fin != -1:
            cabecera = _RE_CAMPO_VOLATIL.sub("", texto[:fin])
            texto = cabecera + texto[fin:]
    return _RE_INSTANTE.sub("<instante>", texto)


def huella_de_bytes(datos: bytes) -> str:
    return hashlib.sha256(datos).hexdigest()


def huella_de_plan(entradas: Iterable[Tuple[str, Optional[str], str]]) -> str:
    """`entradas`: (ruta relativa, huella del fichero actual o None, contenido nuevo)."""
    canonicas: List[List[Optional[str]]] = sorted(
        [ruta.replace("\\", "/"), actual,
         huella_de_bytes(contenido_estable(nuevo).encode("utf-8"))]
        for ruta, actual, nuevo in entradas
    )
    serie = json.dumps(canonicas, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return huella_de_bytes(serie.encode("utf-8"))[:LONGITUD]
