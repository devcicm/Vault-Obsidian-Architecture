"""ADR-0009 — relaciones tipadas opcionales en `relations:`.

El vocabulario es cerrado y sale de la ontología del grafo; un solo lector
(`vault.kernel.normativa.relaciones`) lo usan `vault_validate` (aviso si está
mal escrito) y `vault_graph_merge` (aristas con predicado; destino que no
resuelve = enlace roto con `source: relations`).
"""

from __future__ import annotations

import json

import pytest

from apoyo import ROOT

import vault_io
from vault.kernel.normativa.relaciones import (
    RELACIONES_TIPADAS,
    errores_de_relaciones,
    relaciones_declaradas,
)


def test_cada_relacion_es_un_predicado_de_la_ontologia():
    ontologia = json.loads((ROOT / "scripts" / "vault_ontology.json").read_text(encoding="utf-8"))
    assert set(RELACIONES_TIPADAS) <= set(ontologia["predicates"])
    assert set(RELACIONES_TIPADAS) <= set(ontologia["edge_priority"])


def test_lectura_de_la_declaracion():
    fm = {"relations": {"depends_on": "[[a]]", "validates": ["[[b|alias]]", "c"], "otra": ["d"]}}
    assert relaciones_declaradas(fm) == [("depends_on", "a"), ("validates", "b"), ("validates", "c")]
    assert relaciones_declaradas({}) == []
    assert relaciones_declaradas({"relations": "x"}) == []


def test_errores_de_escritura():
    assert errores_de_relaciones({}) == []
    assert errores_de_relaciones({"relations": {}}) == []
    assert errores_de_relaciones({"relations": "x"})
    errores = errores_de_relaciones({"relations": {"verifies": ["a"], "implements": []}})
    assert any("verifies" in e for e in errores) and any("implements" in e for e in errores)


@pytest.fixture
def vault(tmp_path):
    for seccion in ("00_System", "14_Requirements", "15_Tests", "99_Index"):
        (tmp_path / seccion).mkdir(parents=True, exist_ok=True)
    (tmp_path / "14_Requirements" / "REQ-001.md").write_text(
        "---\ntitle: Req\n---\n\nCuerpo.\n", encoding="utf-8")
    (tmp_path / "15_Tests" / "TEST-001.md").write_text(
        "---\ntitle: Test\nrelations:\n  validates: ['[[REQ-001]]', '[[NO-EXISTE]]']\n---\n\nCuerpo.\n",
        encoding="utf-8")
    vault_io.set_vault_root(tmp_path)
    return tmp_path


def test_el_grafo_enriquecido_lleva_la_arista_y_el_destino_roto(vault):
    import vault_graph_merge

    _nodos, aristas, rotos, _ids = vault_graph_merge._build_wiki_link_graph()
    assert {"from": "15_Tests/TEST-001.md", "to": "14_Requirements/REQ-001.md",
            "predicate": "validates", "source": "relations"} in aristas
    assert any(r.get("source") == "relations" and r["link"] == "NO-EXISTE" for r in rotos)
