"""vault_infografia: HTML autónomo, escapado, con tope CIA e idempotente."""

import json

import pytest

from apoyo import correr_tool, escribir_nota


@pytest.fixture
def vault(tmp_path):
    raiz = tmp_path / "v"
    (raiz / "00_System").mkdir(parents=True)
    (raiz / "01_Projects" / "mi-api").mkdir(parents=True)
    escribir_nota(raiz, "07_Knowledge/hub.md", {
        "title": "<script>alert(1)</script> Hub", "type": "knowledge",
        "status": "active", "tags": ["arquitectura"], "project": "mi-api",
        "cia_sensitivity": "internal", "updatedAt": "2026-11-01T00:00:00Z",
    })
    escribir_nota(raiz, "07_Knowledge/secreta.md", {
        "title": "Plan secreto de precios", "type": "knowledge",
        "status": "active", "cia_sensitivity": "restricted",
        "tags": ["despido-masivo"], "project": "proyecto-oculto",
        "updatedAt": "2026-11-02T00:00:00Z",
    })
    escribir_nota(raiz, "18_Bugs/bug-abierto.md", {
        "title": "Bug abierto", "type": "bug", "status": "open", "project": "mi-api",
    })
    (raiz / "99_Index").mkdir()
    (raiz / "99_Index" / "graph.json").write_text(json.dumps({
        "nodes": {}, "stats": {"totalNodes": 3, "totalEdges": 2},
        "edges": [
            {"from": "18_Bugs/bug-abierto.md", "to": "07_Knowledge/hub.md", "type": "link"},
            {"from": "18_Bugs/bug-abierto.md", "to": "07_Knowledge/secreta.md", "type": "link"},
        ],
    }), encoding="utf-8")
    return raiz


def _correr(vault, *args):
    corrida = correr_tool("vault_infografia", *args, vault=vault)
    assert corrida.returncode == 0, corrida.stdout + corrida.stderr
    return corrida.envelope


def test_genera_html_escapado_y_con_tope_cia(vault):
    env = _correr(vault)
    assert env["ok"] and env["written"] and env["path"] == "02_Observability/infografia.html"
    html = (vault / env["path"]).read_text(encoding="utf-8")
    assert "<script>alert(1)" not in html and "&lt;script&gt;" in html
    assert "Plan secreto de precios" not in html and "(nota reservada)" in html
    assert "<script" not in html.lower().replace("&lt;script", "")
    assert [f["command"] for f in env["sources_missing"]] == ["vault_quality_check"]


def test_restricted_nombra_el_titulo(vault):
    env = _correr(vault, "--max-sensitivity", "restricted")
    assert "Plan secreto de precios" in (vault / env["path"]).read_text(encoding="utf-8")


def test_segunda_corrida_no_reescribe(vault):
    assert _correr(vault)["written"] is True
    assert _correr(vault)["written"] is False


def test_json_no_escribe(vault):
    env = _correr(vault, "--json")
    assert env["data"]["notes"] == 3 and env["data"]["open_bugs"] == 1
    assert not (vault / "02_Observability").exists()


def test_project_filtra_y_nombra_el_fichero(vault):
    env = _correr(vault, "--project", "mi-api")
    assert env["path"] == "02_Observability/infografia-mi-api.html"
    assert env["notes"] == 2


def test_tags_y_proyecto_de_restricted_no_se_agregan(vault):
    """Los tags y el proyecto revelan tanto como el título (hallazgo de la
    revisión adversarial del 2026-11-30)."""
    datos = _correr(vault, "--json")["data"]
    assert "despido-masivo" not in json.dumps(datos) and "proyecto-oculto" not in json.dumps(datos)
    assert datos["reserved"] == 1
    html = (vault / _correr(vault)["path"]).read_text(encoding="utf-8")
    assert "despido-masivo" not in html and "proyecto-oculto" not in html
    completo = _correr(vault, "--json", "--max-sensitivity", "restricted")["data"]
    assert ["despido-masivo", 1] in completo["tags"]
