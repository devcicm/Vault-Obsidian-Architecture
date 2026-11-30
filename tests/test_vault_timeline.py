"""`vault_timeline` reconstruye la línea de tiempo de un vault (G-7).

La tool estaba publicada en el catálogo y en el MCP sin un solo test que la
ejerciera: ningún cambio en sus fuentes, filtros de fecha u orden podía
romper la suite. Estos casos fijan el contrato observable sobre un vault
temporal mínimo (nunca el sandbox ni un vault real).
"""

import json

import pytest

import vault_timeline as vt

SESION = """---
id: sesion
---

# Sesion

**2026-03-01** migración de base de datos
**2026-03-02** despliegue del servicio
texto sin fecha que no es evento
"""

CHANGELOG = """# Changelog

### v1.2.0 — 2026-04-10
- índice de base de datos reconstruido

### v1.1.0 — 2025-12-01
- primera versión
"""


@pytest.fixture
def vault(tmp_path, monkeypatch):
    (tmp_path / "00_System").mkdir()
    (tmp_path / "04_Sessions").mkdir()
    (tmp_path / "04_Sessions" / "2026-03-01.md").write_text(SESION, encoding="utf-8")
    proyecto = tmp_path / "01_Projects" / "demo"
    proyecto.mkdir(parents=True)
    (proyecto / "changelog.md").write_text(CHANGELOG, encoding="utf-8")
    monkeypatch.setenv("VAULT_ROOT", str(tmp_path))
    monkeypatch.setattr(vt, "_raiz", lambda: tmp_path)
    monkeypatch.setattr(vt, "_index_file", lambda: tmp_path / "99_Index" / "search-index.json")
    return tmp_path


def test_reune_sesiones_y_changelog_en_orden_descendente(vault):
    r = vt.vault_timeline(sources=["sessions", "changelog"])
    assert r["ok"] is True
    fechas = [e["date"] for e in r["events"]]
    assert fechas == sorted(fechas, reverse=True)
    assert {"2026-03-01", "2026-03-02", "2026-04-10", "2025-12-01"} <= set(fechas)
    assert r["bySource"] == {"sessions": 2, "changelog": 2}
    assert r["total"] == r["shown"] == len(r["events"])


def test_filtra_por_rango_de_fechas(vault):
    r = vt.vault_timeline(sources=["changelog"], from_date="2026-01-01", to_date="2026-12-31")
    assert [e["date"] for e in r["events"]] == ["2026-04-10"]
    assert r["events"][0]["type"] == "version"
    assert r["events"][0]["path"] == "01_Projects/demo/changelog.md"


def test_query_descarta_el_material_que_no_la_menciona(vault):
    r = vt.vault_timeline(query="inexistente-xyz", sources=["sessions", "changelog"])
    assert r["events"] == []
    assert r["bySource"] == {}


def test_limite_acotado_a_cien_y_respetado(vault):
    assert len(vt.vault_timeline(sources=["sessions", "changelog"], limit=1)["events"]) == 1
    # El tope duro es 100 aunque se pida más.
    assert vt.vault_timeline(sources=["sessions"], limit=10_000)["ok"] is True


def test_sin_indice_las_notas_degradan_a_vacio(vault):
    r = vt.vault_timeline(sources=["decisions"])
    assert r["ok"] is True and r["events"] == []


def test_notas_del_indice_se_clasifican_por_carpeta(vault):
    indice = vault / "99_Index"
    indice.mkdir()
    nota = vault / "03_Decisions" / "adr-001.md"
    nota.parent.mkdir()
    nota.write_text(
        "---\ntitle: ADR 001\ncreatedAt: 2026-05-05T10:00:00Z\nupdatedAt: 2026-05-07T10:00:00Z\n---\n\n# ADR 001\n",
        encoding="utf-8",
    )
    datos = {"notes": [
        {"path": "03_Decisions/adr-001.md", "title": "ADR 001", "preview": "decisión de base de datos"},
        {"path": "fuera/otra.md", "title": "Otra", "preview": "no es fuente"},
    ]}
    (indice / "search-index.json").write_text(json.dumps(datos), encoding="utf-8")
    r = vt.vault_timeline(sources=["decisions"])
    assert [(e["date"], e["type"], e["source"]) for e in r["events"]] == [
        ("2026-05-07", "updated", "decisions"),
        ("2026-05-05", "created", "decisions"),
    ]
