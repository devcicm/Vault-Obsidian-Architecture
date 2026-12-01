"""G3: una nota con marcadores de conflicto de git no pasa `vault_validate`.

Ver `vault/kernel/conflictos_git.py` y `docs/CONCURRENCIA.md`.
"""

import pytest

from apoyo import nota
from vault.kernel.conflictos_git import lineas_de_conflicto

CONFLICTO = "a\n<<<<<<< HEAD\nuno\n=======\ndos\n>>>>>>> rama\nb\n"


def test_detecta_un_bloque_cerrado():
    assert lineas_de_conflicto(CONFLICTO) == [2]


@pytest.mark.parametrize("texto", [
    "Título\n=======\n\ntexto\n",                      # subrayado setext
    "```\n<<<<<<< HEAD\nx\n>>>>>>> rama\n```\n",          # documentado en código
    "~~~text\n<<<<<<< HEAD\n>>>>>>> rama\n~~~\n",
    "<<<<<<< HEAD sin cierre\n",
    "<<<<<<<<< ocho no es marcador\n>>>>>>>>> tampoco\n",
])
def test_no_confunde_markdown_con_un_conflicto(texto):
    assert lineas_de_conflicto(texto) == []


def test_cuenta_cada_bloque():
    assert lineas_de_conflicto(CONFLICTO + CONFLICTO) == [2, 9]


def _vault(tmp_path, monkeypatch, cuerpo):
    import vault_validate

    monkeypatch.setattr(vault_validate, "_raiz", lambda: tmp_path)
    (tmp_path / "07_Knowledge").mkdir()
    (tmp_path / "07_Knowledge" / "x.md").write_text(cuerpo, encoding="utf-8")
    return vault_validate


def test_validate_reprueba_la_nota_con_conflicto(tmp_path, monkeypatch):
    vv = _vault(tmp_path, monkeypatch, nota({"id": "a"}, CONFLICTO))
    r = vv.vault_validate(None, "07_Knowledge", "conflictos")
    assert r["ok"] is False
    assert r["error_code"] == "MERGE_CONFLICT_MARKERS"
    assert r["conflicts"] == [{"path": "07_Knowledge/x.md", "lines": [6]}]


def test_validate_aprueba_una_nota_limpia(tmp_path, monkeypatch):
    vv = _vault(tmp_path, monkeypatch, nota({"id": "a"}, "Título\n=====\n"))
    r = vv.vault_validate("07_Knowledge/x.md", None, "conflictos")
    assert r["ok"] is True and r["conflicts"] == []


def test_all_incluye_conflictos(tmp_path, monkeypatch):
    vv = _vault(tmp_path, monkeypatch, nota({"id": "a"}, CONFLICTO))
    r = vv.vault_validate("07_Knowledge/x.md", None, "all")
    assert r["conflicts"] and r["ok"] is False
