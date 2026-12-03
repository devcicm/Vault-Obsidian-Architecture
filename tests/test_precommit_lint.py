"""El pre-commit corre el mismo lint que el CI (2026-12-02).

Python 3.14 evalúa las anotaciones en diferido (PEP 649): `Tuple` sin importar
en una anotación de `vault/kernel/registry.py` pasó la suite local y tumbó el
CI en 3.10–3.12 (aa77d0da). Solo el job de lint lo veía. El pre-commit corre
ahora ruff con la misma selección; este test impide que las dos diverjan.
"""

import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent


def _seleccion_ci() -> str:
    flujo = (RAIZ / ".github" / "workflows" / "vault-ci.yml").read_text(encoding="utf-8")
    m = re.search(r"ruff check --select (\S+)", flujo)
    assert m, "el CI ya no corre ruff --select: revisar este test y el hook"
    return m.group(1)


def _seleccion_hook() -> str:
    hook = (RAIZ / ".githooks" / "pre-commit").read_text(encoding="utf-8")
    m = re.search(r'^RUFF_SELECT="([^"]+)"', hook, re.M)
    assert m, "el pre-commit ya no declara RUFF_SELECT"
    return m.group(1)


def test_el_hook_y_el_ci_seleccionan_las_mismas_reglas():
    assert _seleccion_hook() == _seleccion_ci()


def test_la_seleccion_incluye_f821():
    assert "F821" in _seleccion_hook().split(",")
