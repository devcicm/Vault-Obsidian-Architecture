"""Profundidad de revisión según lo que toca el cambio (RSC-4, plan 2026-11-30).

`vault_code_review` revisaba igual un cambio de un README que uno del módulo de
autenticación. La profundidad la decide aquí la ruta de cada fichero tocado,
nunca un parámetro del autor: quien escribe el cambio no elige cuánto se mira.

Profundidades:

- `0` (`superficial`): solo documentación o texto (`*.md`, `docs/`, licencias).
- `1` (`normal`): cualquier otro fichero.
- `3` (`profunda`): rutas donde un defecto cuesta caro o no se ve en el diff:
  seguridad y credenciales, migraciones y esquemas de datos, núcleo
  (`kernel/`, `core/`), pagos, CI y despliegue, ficheros de dependencias.

La profundidad de un cambio es la máxima de sus ficheros. Sin ficheros es `0`.
La tabla vive solo aquí (una fuente) y es genérica, porque el repositorio
revisado es el del usuario. `vault_test_scope` tiene su propia tabla, que es
de este repositorio y vive fuera de la wheel; no se comparte por eso.

Hoja del núcleo: sin I/O y sin dependencias de dominio.
"""

from __future__ import annotations

import re
from typing import Dict, Iterable, List, Tuple

__all__ = ["PROFUNDIDADES", "NOMBRES", "REGLAS", "profundidad_de_ruta",
           "profundidad_de_cambio"]

PROFUNDIDADES = (0, 1, 3)
NOMBRES = {0: "superficial", 1: "normal", 3: "profunda"}

#: (profundidad, motivo, patrón sobre la ruta POSIX en minúsculas). Gana la
#: primera regla de profundidad 3 que encaje; si ninguna, la de texto; si no, 1.
#: Los prefijos son cerrados a propósito: `author_card` no es `auth`, ni
#: `payload` es `payments`.
REGLAS: Tuple[Tuple[int, str, "re.Pattern[str]"], ...] = (
    (3, "seguridad", re.compile(
        r"(?:^|/)(?:auth(?:n|z|entication|orization)?|security|seguridad|crypto\w*|secrets?|permissions?|rbac"
        r"|safety|sanitiz\w*|oauth\w*|session)(?:/|\.|_|$)")),
    (3, "datos", re.compile(
        r"(?:^|/)(?:migrations?|migraciones|alembic|schema\w*|esquemas?)(?:/|\.|$)"
        r"|\.sql$")),
    (3, "nucleo", re.compile(r"(?:^|/)(?:kernel|core|nucleo)/")),
    (3, "pagos", re.compile(r"(?:^|/)(?:pay(?:ments?)?|billing|pagos?|checkout)(?:/|\.|_|$)")),
    (3, "despliegue", re.compile(
        r"(?:^|/)(?:\.github/workflows|\.gitlab-ci|deploy\w*|infra|terraform|k8s|helm)"
        r"(?:/|\.|$)|(?:^|/)dockerfile$")),
    (3, "dependencias", re.compile(
        r"(?:^|/)(?:requirements[\w.-]*\.txt|pyproject\.toml|setup\.(?:py|cfg)"
        r"|package(?:-lock)?\.json|pnpm-lock\.yaml|yarn\.lock|poetry\.lock|uv\.lock"
        r"|cargo\.(?:toml|lock)|go\.(?:mod|sum)|gemfile(?:\.lock)?|pom\.xml)$")),
    (0, "texto", re.compile(
        r"(?:^|/)docs?/|\.(?:md|markdown|rst|txt|adoc)$"
        r"|(?:^|/)(?:license|licence|changelog|authors|notice)(?:\.\w+)?$")),
)


def profundidad_de_ruta(ruta: str) -> Tuple[int, str]:
    """(profundidad, motivo) de un fichero."""
    r = ruta.replace("\\", "/").lower()
    for profundidad, motivo, patron in REGLAS:
        if profundidad == 3 and patron.search(r):
            return 3, motivo
    for profundidad, motivo, patron in REGLAS:
        if profundidad == 0 and patron.search(r):
            return 0, motivo
    return 1, "codigo"


def profundidad_de_cambio(rutas: Iterable[str]) -> Dict[str, object]:
    """Profundidad del cambio entero: la máxima, con los ficheros que la fijan."""
    por_fichero: List[Dict[str, object]] = []
    for ruta in sorted({r.replace("\\", "/") for r in rutas}):
        p, motivo = profundidad_de_ruta(ruta)
        por_fichero.append({"path": ruta, "depth": p, "reason": motivo})
    nivel = max((f["depth"] for f in por_fichero), default=0)
    return {
        "level": nivel,
        "name": NOMBRES[nivel],
        "decided_by": "path",
        "drivers": [f["path"] for f in por_fichero if f["depth"] == nivel] if por_fichero else [],
        "files": por_fichero,
    }
