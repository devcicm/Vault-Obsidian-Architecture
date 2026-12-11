# -*- coding: utf-8 -*-
"""H-O17 — los derivados del grafo abren con H1 y traen entrada.

El audit listaba `11_Code/<proyecto>/code-map.md` y
`06_Diagrams/entity/<proyecto>-erd.md` como notas sin título (CN-04) y sin
entrada autosuficiente (AP-79). Los dos son **derivados**: los regenera su
dueño, y un derivado que nace sin H1 ni lead se ve en el índice como un
"sin título" que no lleva a ninguna parte.

CN-04 no es "sin `title:`": es **abrir con H1** sobre el cuerpo. Por eso el
frontmatter estaba completo y el audit lo listaba igual.
"""

from pathlib import Path

import pytest

from vault.kernel.contenido import profundidad_de_nota


def _cuerpo(nota: Path) -> str:
    texto = nota.read_text(encoding="utf-8")
    return texto.split("---", 2)[2] if texto.startswith("---") else texto


def test_el_mapa_de_codigo_abre_con_h1_y_tiene_entrada(tmp_path, monkeypatch):
    import vault_io
    from vault_code_relation import save_code_map

    prev = vault_io.set_vault_root(tmp_path)
    try:
        mapa = save_code_map("demo", "graph TD\n    N0[\"a\"]\n")
        cuerpo = _cuerpo(mapa)
        assert cuerpo.lstrip().startswith("# "), cuerpo[:120]
        assert "## Diagrama" in cuerpo, cuerpo[:200]
        assert profundidad_de_nota(cuerpo)["nivel"] >= 1, cuerpo[:200]
    finally:
        vault_io.set_vault_root(prev)


def test_el_erd_abre_con_h1_y_tiene_entrada(tmp_path, monkeypatch):
    import vault_io
    from vault_relation_add import vault_relation_add

    prev = vault_io.set_vault_root(tmp_path)
    try:
        (tmp_path / "06_Diagrams" / "entity").mkdir(parents=True)
        vault_relation_add("demo", "cliente", "pedido", "has_many")
        erd = tmp_path / "06_Diagrams" / "entity" / "demo-erd.md"
        assert erd.is_file(), sorted(p.name for p in erd.parent.iterdir())
        cuerpo = _cuerpo(erd)
        assert cuerpo.lstrip().startswith("# "), cuerpo[:120]
        assert "## Diagrama" in cuerpo, cuerpo[:200]
        assert profundidad_de_nota(cuerpo)["nivel"] >= 1, cuerpo[:200]
    finally:
        vault_io.set_vault_root(prev)
