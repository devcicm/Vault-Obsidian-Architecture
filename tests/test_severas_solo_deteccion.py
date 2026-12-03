"""G-11: una norma alta o crítica sin `tools_enforcing` explica en `porque.md` por qué solo se detecta."""
from pathlib import Path

import vault_norms_catalog

NORMAS = Path(__file__).resolve().parent.parent / "normas"


def test_cada_norma_severa_sin_enforcement_dice_por_que():
    faltan = []
    for norma in vault_norms_catalog.NORM_CATALOG:
        if (norma.get("superseded_by") or norma.get("tools_enforcing")
                or norma.get("severity") not in ("high", "critical")
                or norma.get("type") != "antipattern"):
            continue
        porque = NORMAS / norma["code"] / "porque.md"
        if not porque.is_file() or "## Por qué solo se detecta" not in porque.read_text(encoding="utf-8"):
            faltan.append(norma["code"])
    assert not faltan, f"sin justificar que solo se detectan: {faltan}"
