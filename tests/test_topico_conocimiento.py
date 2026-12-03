"""ADR-0020 (RDD-24): el tópico del conocimiento, de punta a punta.

F0 el rebuild conserva el vocabulario y la siembra es genérica; F1 los
escritores ponen `topic:`; F2 la búsqueda y el paquete filtran por él; F3 el
índice de tópicos se deriva; F4 la propuesta no escribe.
"""

import json
from pathlib import Path

import pytest

from apoyo import escribir_nota

import vault_io  # noqa: E402
from vault.kernel import ledger  # noqa: E402

REGISTRO = {
    "version": "v1.0",
    "generated_at": "2026-12-03T00:00:00Z",
    "canonical_tags": {"topic": ["redes", "bases-de-datos"], "domain": ["seguridad"]},
    "tags": {},
}


@pytest.fixture
def vault(tmp_path, monkeypatch):
    raiz = tmp_path / "vault"
    for sec in ("00_System", "07_Knowledge", "99_Index"):
        (raiz / sec).mkdir(parents=True)
    (raiz / "00_System" / "tag-registry.json").write_text(
        json.dumps(REGISTRO), encoding="utf-8")
    escribir_nota(raiz, "07_Knowledge/concepts/vlan.md",
                  {"title": "VLAN", "type": "knowledge", "tags": ["redes"], "topic": ["redes"]},
                  "# VLAN\n\nUna VLAN separa el tráfico del quetzal en la red.\n")
    escribir_nota(raiz, "07_Knowledge/concepts/indices.md",
                  {"title": "Índices", "type": "knowledge", "tags": ["bases-de-datos"]},
                  "# Índices\n\nUn índice acelera la consulta del quetzal en la base.\n")
    monkeypatch.setenv("VAULT_ROOT", str(raiz))
    monkeypatch.setenv("VAULT_AGENT", "pytest")
    previa = vault_io.set_vault_root(raiz)
    ledger.write_ledger_reset()
    yield raiz
    vault_io.set_vault_root(previa)


def _fm(ruta: Path) -> dict:
    from vault_lib import parse_frontmatter

    return parse_frontmatter(ruta.read_text(encoding="utf-8")) or {}


# ── F0 ───────────────────────────────────────────────────────────────────────

def test_rebuild_conserva_el_vocabulario_canonico(vault):
    """BUG-046: el rebuild reescribía el registro sin `canonical_tags`."""
    import vault_tags

    r = vault_tags.vault_tags_rebuild()

    assert r["ok"], r
    registro = json.loads((vault / "00_System" / "tag-registry.json").read_text(encoding="utf-8"))
    assert registro["canonical_tags"] == REGISTRO["canonical_tags"]
    assert registro["version"] == "v1.0"


def test_rebuild_sobre_registro_ilegible_lo_dice(vault):
    import vault_tags

    (vault / "00_System" / "tag-registry.json").write_text("{roto", encoding="utf-8")
    r = vault_tags.vault_tags_rebuild()

    assert any("vocabulario" in w for w in r.get("warnings", [])), r


def test_la_siembra_no_trae_valores_de_un_entorno_concreto():
    fuente = (Path(__file__).resolve().parent.parent / "scripts" / "vault_init.py").read_text(encoding="utf-8")

    for ajeno in ("homelab", "proxmox", "mikrotik", "deepseek", "builderx"):
        assert f'"{ajeno}"' not in fuente, ajeno
    assert '"topic": []' in fuente


# ── F1 ───────────────────────────────────────────────────────────────────────

def test_knowledge_save_escribe_topic_y_avisa_del_desconocido(vault):
    import vault_knowledge_save

    r = vault_knowledge_save.vault_knowledge_save(
        "concept", "OSPF", "# OSPF\n\nEnrutamiento por estado de enlace.\nCon áreas.\n",
        topic=["Redes", "enrutamiento"])

    assert r["ok"], r
    assert r["topic"] == ["redes", "enrutamiento"]
    assert "enrutamiento" in r["topic_warning"]
    assert _fm(vault / r["path"])["topic"] == ["redes", "enrutamiento"]


def test_knowledge_save_sin_topic_no_cambia_la_nota(vault):
    import vault_knowledge_save

    r = vault_knowledge_save.vault_knowledge_save(
        "concept", "BGP", "# BGP\n\nEnrutamiento entre sistemas autónomos.\nCon pares.\n")

    assert r["ok"], r
    assert "topic" not in r and "topic_warning" not in r
    assert "topic" not in _fm(vault / r["path"])


def test_tópico_del_alias_domain_no_avisa(vault):
    import vault_knowledge_save

    r = vault_knowledge_save.vault_knowledge_save(
        "concept", "TLS", "# TLS\n\nCifrado del transporte.\nCon certificados.\n",
        topic=["seguridad"])

    assert r["ok"], r
    assert "topic_warning" not in r


def test_write_escribe_topic(vault):
    import vault_write

    r = vault_write.vault_write(
        "07_Knowledge", "Subredes",
        "# Subredes\n\nUna subred divide el espacio de direcciones del quetzal en "
        "bloques más pequeños.\n\nCada bloque se gobierna aparte.\n"
        "Y su máscara dice su tamaño.\n",
        tags=["redes"], meta={"topic": "redes, ipv4"})

    assert r["ok"], r
    assert r["topic"] == ["redes", "ipv4"]
    assert "ipv4" in r["topic_warning"]
    assert _fm(vault / r["path"])["topic"] == ["redes", "ipv4"]


# ── F2 ───────────────────────────────────────────────────────────────────────

def test_search_filtra_por_topic(vault):
    import vault_reindex
    import vault_search

    vault_reindex.vault_reindex()
    r = vault_search.vault_search("quetzal", topic="Redes")

    assert r["ok"], r
    assert [x["path"] for x in r["results"]] == ["07_Knowledge/concepts/vlan.md"]
    assert r["topic"] == ["redes"]


def test_search_sin_topic_no_cambia(vault):
    import vault_reindex
    import vault_search

    vault_reindex.vault_reindex()
    r = vault_search.vault_search("quetzal")

    assert "topic" not in r
    assert len(r["results"]) == 2


def test_context_pack_filtra_por_topic(vault):
    import vault_context_pack
    import vault_reindex

    vault_reindex.vault_reindex()
    r = vault_context_pack.vault_context_pack("quetzal", include_preferences=False, topic="redes")

    assert r["ok"], r
    assert [x["path"] for x in r["included"]] == ["07_Knowledge/concepts/vlan.md"]
    assert r["topic_excluded"] >= 1


# ── F3 y F4 ──────────────────────────────────────────────────────────────────

def test_rebuild_deriva_el_indice_de_topicos(vault):
    import vault_tags

    r = vault_tags.vault_tags_rebuild()

    indice = (vault / "99_Index" / "topic-index.md").read_text(encoding="utf-8")
    assert r["total_topics"] == 1
    assert "redes" in indice and "vlan" in indice


def test_propuesta_de_topicos_no_escribe(vault):
    import vault_tags

    antes = (vault / "07_Knowledge/concepts/indices.md").read_bytes()
    r = vault_tags.vault_tags_propose_topics()

    assert r["ok"], r
    assert {p["path"]: p["suggested_topic"] for p in r["proposals"]} == {
        "07_Knowledge/concepts/indices.md": ["bases-de-datos"]}
    assert (vault / "07_Knowledge/concepts/indices.md").read_bytes() == antes


def test_modulo_instalado_acepta_topic(vault, capsys):
    from vault.autoria import knowledge_save

    codigo = knowledge_save.main(["--root", str(vault), "--category", "concept",
                                  "--title", "DNS", "--content",
                                  "# DNS\n\nResuelve nombres.\nCon zonas.\n",
                                  "--topic", "redes", "nombres"])
    r = json.loads(capsys.readouterr().out)

    assert codigo == 0, r
    assert r["topic"] == ["redes", "nombres"]
    assert "nombres" in r["topic_warning"]
