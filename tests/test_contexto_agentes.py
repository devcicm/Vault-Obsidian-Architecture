"""PAT-9 en el contrato raíz: máximo duro, mínimo y nominal como aviso."""

from pathlib import Path

import vault_doc_counts as vdc
from vault.meta_toolkit.estandar import contexto_agentes

REPO_ROOT = Path(__file__).resolve().parent.parent


def _escribir(raiz: Path, nombre: str, lineas: int, palabras_por_linea: int = 5):
    linea = "palabra " * palabras_por_linea
    (raiz / nombre).write_text(
        "".join(f"{linea}\n" for _ in range(lineas)), encoding="utf-8"
    )


def test_los_limites_declaran_minimo_nominal_y_maximo():
    for rel in ("AGENTS.md", "CLAUDE.md"):
        limite = contexto_agentes.LIMITES[rel]
        assert limite["min_lineas"] < limite["nominal_lineas"] < limite["max_lineas"]
        assert limite["max_palabras"] > 0


def test_un_agents_dentro_del_maximo_pasa(tmp_path):
    _escribir(tmp_path, "AGENTS.md", 150, 8)
    _escribir(tmp_path, "CLAUDE.md", 60, 8)

    r = contexto_agentes.evaluar(tmp_path)

    assert r["ok"] is True, r["violations"]
    assert r["files"]["AGENTS.md"]["lineas"] == 150


def test_un_agents_por_encima_del_maximo_falla(tmp_path):
    _escribir(tmp_path, "AGENTS.md", 201, 1)
    _escribir(tmp_path, "CLAUDE.md", 60, 1)

    r = contexto_agentes.evaluar(tmp_path)

    assert r["ok"] is False
    assert any(v["file"] == "AGENTS.md" and v["reason"] == "max_lineas"
               for v in r["violations"])


def test_un_claude_por_encima_del_maximo_falla(tmp_path):
    _escribir(tmp_path, "AGENTS.md", 100, 1)
    _escribir(tmp_path, "CLAUDE.md", 121, 1)

    r = contexto_agentes.evaluar(tmp_path)

    assert r["ok"] is False
    assert any(v["file"] == "CLAUDE.md" and v["reason"] == "max_lineas"
               for v in r["violations"])


def test_el_minimo_es_aviso_y_no_rompe(tmp_path):
    _escribir(tmp_path, "AGENTS.md", 10, 1)
    _escribir(tmp_path, "CLAUDE.md", 10, 1)

    r = contexto_agentes.evaluar(tmp_path)

    assert r["ok"] is True
    assert {a["reason"] for a in r["warnings"]} >= {"min_lineas"}


def test_la_puerta_de_conteos_mide_el_contexto(tmp_path, monkeypatch):
    _escribir(tmp_path, "AGENTS.md", 201, 1)
    _escribir(tmp_path, "CLAUDE.md", 60, 1)
    monkeypatch.setattr(vdc, "REPO_ROOT", tmp_path)

    r = vdc.scan(docs=["no-existe.md"], include_slow=False)

    assert r["ok"] is False
    assert r["contexto_agentes"]["ok"] is False


def test_el_contexto_real_del_repo_esta_dentro_del_presupuesto():
    r = contexto_agentes.evaluar(REPO_ROOT)
    assert r["ok"] is True, r["violations"]


def test_pat9_declara_el_guard_del_contexto():
    from vault_norms_catalog import norma_por_codigo
    import vault_grafo_import as gi

    pat = norma_por_codigo("PAT-9")
    assert pat["enforcement"] == "recommended"
    assert "vault_doc_counts" in pat["tools_del_patron"]
    assert "vault_doc_counts" in gi.codigo_de(
        REPO_ROOT / "scripts" / "vault_doc_counts.py").read_text(encoding="utf-8")
