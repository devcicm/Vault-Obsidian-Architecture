# -*- coding: utf-8 -*-
"""AP-04 tiene detector desde 2026-12-12.

Hasta entonces era la única norma con `enforcement: audit` sin cara: el
catálogo prometía «vault_audit detecta retrospectivamente» y ninguna tool la
detectaba. El hueco lo declaraba el propio paquete (`cobertura_descubierta`),
pero el catálogo seguía prometiendo lo que no vigila.

El detector es una heurística de texto declarada como tal: una nota con
`status` de trabajo no terminado (`planned`, `in-progress`) o sin `status`,
que además describe en presente en su entrada. Informativa y sin peso: el
audit nombra el hallazgo y no bloquea por el tiempo verbal.
"""

from pathlib import Path

import vault_io
from vault_audit import _detect_aspiracional_en_presente

DEUDA = None


def _nota(tmp_path, titulo, status):
    nota = tmp_path / "07_Knowledge" / f"{titulo}.md"
    nota.parent.mkdir(parents=True, exist_ok=True)
    status_line = f"status: {status}" if status else ""
    nota.write_text(
        f"---\ntitle: {titulo}\ntype: knowledge\n{status_line}\n---\n"
        f"# {titulo}\n\nEste módulo es la nueva API y soporta tres formatos.\n",
        encoding="utf-8",
    )
    return nota


def test_detecta_planned_que_describe_en_presente(tmp_path):
    prev = vault_io.set_vault_root(tmp_path)
    try:
        nota = _nota(tmp_path, "futuro", "planned")
        hallazgos = _detect_aspiracional_en_presente([nota])
        assert len(hallazgos) == 1, hallazgos
        assert hallazgos[0]["norm_code"] == "AP-04"
        assert hallazgos[0]["status"] == "planned"
    finally:
        vault_io.set_vault_root(prev)


def test_no_detecta_lo_ya_entregado(tmp_path):
    prev = vault_io.set_vault_root(tmp_path)
    try:
        nota = _nota(tmp_path, "entregado", "implemented")
        assert _detect_aspiracional_en_presente([nota]) == []
    finally:
        vault_io.set_vault_root(prev)


def test_la_norma_declara_el_detector():
    """El catálogo deja de prometer «vault_audit la detecta» sin que sea cierto."""
    import sys as _sys

    if str(Path(__file__).resolve().parent.parent / "scripts") not in _sys.path:
        _sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
    from vault_norms_catalog import NORM_CATALOG

    norma = next(n for n in NORM_CATALOG if n.get("code") == "AP-04")
    assert norma["enforcement"] == "audit", norma
    assert "vault_audit" in norma.get("tools_detecting", []), norma
