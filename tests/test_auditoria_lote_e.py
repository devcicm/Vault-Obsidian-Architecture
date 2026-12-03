"""Lote E de la auditoría del 2026-12-03: deuda estructural decidida por el responsable.

ESC-1  la búsqueda por MCP (modo vivo) parseaba YAML + BM25 de cada nota en
       cada consulta. Ahora reutiliza la fila del índice cuando los bytes de la
       nota coinciden con su huella; el inventario sigue siendo el disco.
"""

import json

import pytest

import vault_search as search


def _vault(tmp_path):
    from vault.indices.reconstruccion import ServicioReindex
    from vault.indices.repositorio import RepositorioIndices
    from vault.kernel import construir
    from vault_lib import parse_frontmatter

    (tmp_path / "07_Knowledge").mkdir()
    (tmp_path / "99_Index").mkdir()
    for i in range(3):
        (tmp_path / "07_Knowledge" / f"n{i}.md").write_text(
            f"---\ntitle: espectro {i}\ntags: [t]\ntopic: ciencia\n---\nCuerpo espectro número {i}\n",
            encoding="utf-8")
    ServicioReindex(RepositorioIndices(construir(tmp_path)), parse_frontmatter).reconstruir()
    (tmp_path / "RAIZ.md").write_text("---\ntitle: espectro raíz\n---\nsin indexar\n", encoding="utf-8")
    return tmp_path


@pytest.fixture
def vivo(tmp_path, monkeypatch):
    raiz = _vault(tmp_path)
    monkeypatch.setattr(search, "_raiz", lambda: raiz)
    monkeypatch.setattr(search, "_index_file", lambda: raiz / "99_Index" / "search-index.json")
    monkeypatch.setenv("VAULT_MCP_LIVE_SEARCH", "1")
    return raiz


def _parseos(monkeypatch):
    cuenta = []
    original = search.parse_frontmatter
    monkeypatch.setattr(search, "parse_frontmatter",
                        lambda texto: (cuenta.append(1), original(texto))[1])
    return cuenta


def _sin_reuso(monkeypatch):
    monkeypatch.setattr(search, "_filas_indexadas", lambda root: {})


def test_las_notas_sin_cambios_no_se_vuelven_a_parsear(vivo, monkeypatch):
    parseos = _parseos(monkeypatch)

    r = search.vault_search("espectro")

    assert r["ok"] and r["source"] == "live_visible_markdown"
    assert r["reused_index_rows"] == 3
    assert len(parseos) == 1  # solo RAIZ.md, que no está en el índice


def test_el_resultado_es_el_mismo_que_parseando_todo(vivo, monkeypatch):
    for consulta, extra in (("espectro", {}), ("espectro", {"topic": "ciencia"}),
                            ("raíz", {}), ("número", {"ranking": "bm25"})):
        reusado = search.vault_search(consulta, **extra)
        with monkeypatch.context() as m:
            _sin_reuso(m)
            completo = search.vault_search(consulta, **extra)
        assert reusado["results"] == completo["results"], consulta


def test_una_nota_cambiada_tras_indexar_se_lee_del_disco(vivo):
    nota = vivo / "07_Knowledge" / "n1.md"
    nota.write_text("---\ntitle: otra cosa\n---\nfotón\n", encoding="utf-8")

    r = search.vault_search("fotón")

    assert r["reused_index_rows"] == 2
    assert [n["path"] for n in r["results"]] == ["07_Knowledge/n1.md"]
    assert search.vault_search("espectro 1")["results"][0]["path"] != "07_Knowledge/n1.md"


def test_una_nota_borrada_tras_indexar_no_sale(vivo):
    (vivo / "07_Knowledge" / "n2.md").unlink()

    rutas = {n["path"] for n in search.vault_search("espectro")["results"]}

    assert "07_Knowledge/n2.md" not in rutas


def test_un_indice_roto_no_rompe_la_busqueda_viva(vivo):
    (vivo / "99_Index" / "search-index.json").write_text("{roto", encoding="utf-8")

    r = search.vault_search("espectro")

    assert r["ok"] and r["reused_index_rows"] == 0 and len(r["results"]) == 4


def test_una_fila_sin_huella_no_se_reutiliza(vivo):
    indice = vivo / "99_Index" / "search-index.json"
    datos = json.loads(indice.read_text(encoding="utf-8"))
    for fila in datos["notes"]:
        fila["content_hash"] = None
    indice.write_text(json.dumps(datos), encoding="utf-8")

    assert search.vault_search("espectro")["reused_index_rows"] == 0
