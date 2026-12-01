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
from typing import Any, Iterable, List, Optional, Tuple

__all__ = ["CAMPOS_VOLATILES", "CLAVES_VOLATILES", "LONGITUD", "contenido_estable",
           "huella_de_bytes", "huella_de_plan", "huella_de_resultado"]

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


#: Claves del sobre de un ensayo que no describen el plan: la propia huella,
#: la voz rotatoria del vault y las medidas de tiempo (L3, 2026-11-30).
CLAVES_VOLATILES = frozenset({
    "plan_id", "plan_size", "plan_accepted", "plan_expected", "timestamp",
    "vault_says", "seconds", "elapsed", "elapsed_ms", "duration_ms",
})
#: Un UUID es un identificador que el ensayo estrena (p. ej. el `id` que
#: `frontmatter_completar` propone): dos ensayos seguidos dan dos distintos.
_RE_UUID = re.compile(r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b")


def _sin_volatiles(valor: Any) -> Any:
    if isinstance(valor, dict):
        return {k: _sin_volatiles(v) for k, v in valor.items() if k not in CLAVES_VOLATILES}
    if isinstance(valor, list):
        return [_sin_volatiles(v) for v in valor]
    if isinstance(valor, str):
        return _RE_UUID.sub("<uuid>", _RE_INSTANTE.sub("<instante>", valor.replace("\\", "/")))
    return valor


def huella_de_resultado(resultado: Any) -> str:
    """Huella del sobre de un ensayo: el plan es lo que el ensayo dijo que haría.

    Para las tools cuyo ensayo ya enumera cada cambio (`supersede`,
    `frontmatter_*`, `history_compact`, `vault_project --heal`,
    `--curate-plan`). Quita `CLAVES_VOLATILES` a cualquier profundidad, cambia
    los instantes ISO por `<instante>`, los UUID por `<uuid>` y las barras invertidas por `/`, y
    serializa como JSON canónico. El orden de las claves no cuenta; el de las
    listas sí, porque una lista de cambios es parte del plan.
    """
    serie = json.dumps(_sin_volatiles(resultado), sort_keys=True,
                       separators=(",", ":"), ensure_ascii=False, default=str)
    return huella_de_bytes(serie.encode("utf-8"))[:LONGITUD]
