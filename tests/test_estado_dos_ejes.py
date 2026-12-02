"""ADR-0008 — `status` y `*_state` son dos ejes, y no pueden divergir.

`status` es el ciclo de vida canónico de la nota; `*_state` conserva el
vocabulario íntegro del dominio (`detected`, `investigating`… son todos
`in-progress`). Borrar uno perdería información. Lo que vigila este test:
que el valor de dominio y el `status` digan lo mismo según
`DOMAIN_STATUS_VOCABS`, en el juez, en `vault_validate` y en los dorados.
"""

from __future__ import annotations

import json

from apoyo import ROOT

from vault.kernel.frontmatter_parsing import parse_frontmatter_with_body
from vault.kernel.normativa.norms_catalog import DOMAIN_STATUS_VOCABS
from vault.kernel.normativa.transiciones_dominio import incoherencias_de_estado
from vault.kernel.registry import medir_brechas


def test_el_juez_detecta_la_divergencia_y_calla_si_coinciden():
    assert incoherencias_de_estado({"status": "archived", "incident_state": "closed"}) == []
    hallados = incoherencias_de_estado({"status": "in-progress", "incident_state": "closed"})
    assert len(hallados) == 1 and "archived" in hallados[0]


def test_un_valor_de_dominio_desconocido_no_se_juzga_aqui():
    assert incoherencias_de_estado({"status": "draft", "incident_state": "inventado"}) == []
    assert incoherencias_de_estado({"incident_state": "closed"}) == []


def test_todo_valor_de_dominio_tiene_su_status_coherente():
    for campo, mapa in DOMAIN_STATUS_VOCABS.values():
        for valor, status in mapa.items():
            assert incoherencias_de_estado({"status": status, campo: valor}) == []


def test_los_dorados_de_los_save_son_coherentes():
    for p in sorted((ROOT / "tests" / "dorados" / "saves").glob("*.json")):
        nota = json.loads(p.read_text(encoding="utf-8")).get("nota") or ""
        if not nota.startswith("---"):
            continue
        datos, _ = parse_frontmatter_with_body(nota)
        assert incoherencias_de_estado(datos or {}) == [], p.name


def test_b6_mide_estados_sin_eje_declarado():
    assert medir_brechas()["B6"] == 0


def test_vault_validate_avisa_sin_invalidar(tmp_path, monkeypatch):
    import vault_validate

    nota = tmp_path / "x.md"
    nota.write_text(
        "---\ntitle: x\nstatus: in-progress\nincident_state: closed\n---\ncuerpo\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(vault_validate, "_raiz", lambda: tmp_path)
    monkeypatch.setattr(vault_validate, "faltantes", lambda *a, **k: [])
    monkeypatch.setattr(vault_validate, "_validate_cia_fields", lambda d: [])
    monkeypatch.setattr(vault_validate, "cargar_reglas", lambda r: None)
    monkeypatch.setattr(vault_validate, "errores_de_extension", lambda *a: [])
    r = vault_validate.validate_frontmatter(nota)
    assert r["valid"] is True and r["warnings"]
