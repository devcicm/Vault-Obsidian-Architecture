"""Marcadores de conflicto de git dentro de una nota (hueco G3).

Al fusionar dos copias de un vault, git puede dejar una nota con
`<<<<<<<`, `=======` y `>>>>>>>`. Cada copia escribió con sus locks, así
que nada en el write path lo ve: la nota queda con las dos versiones
mezcladas y el frontmatter puede quedar ilegible.

Esta hoja solo detecta. No escribe ni elige versión: resolver el conflicto
es una decisión humana.

Criterio:

- Un bloque es una línea que empieza por `<<<<<<<` seguida, más abajo, de una
  que empieza por `>>>>>>>`. Una línea `=======` suelta no cuenta, porque en
  Markdown es el subrayado de un título (setext).
- Lo que va dentro de un bloque de código (``` o ~~~) no cuenta, porque es la
  forma de documentar los marcadores sin tenerlos.
"""

from __future__ import annotations

import re
from typing import List, Optional

_INICIO = re.compile(r"^<{7}(?:\s|$)")
_FIN = re.compile(r"^>{7}(?:\s|$)")
_VALLA = re.compile(r"^\s{0,3}(`{3,}|~{3,})")


def lineas_de_conflicto(texto: str) -> List[int]:
    """Las líneas (base 1) donde empieza cada bloque de conflicto cerrado."""
    bloques: List[int] = []
    valla: Optional[str] = None
    abierto: Optional[int] = None
    for numero, linea in enumerate(texto.splitlines(), start=1):
        m = _VALLA.match(linea)
        if m:
            marca = m.group(1)[0]
            if valla is None:
                valla = marca
            elif marca == valla:
                valla = None
            continue
        if valla is not None:
            continue
        if _INICIO.match(linea):
            abierto = numero
        elif _FIN.match(linea) and abierto is not None:
            bloques.append(abierto)
            abierto = None
    return bloques
