"""AP-31 (P3): el numerador del ratio son las aristas de relación.

Medido en la curación de `rea` (2026-12-08): el grafo recién onboardeado
traía `total_edges: 569`, `typed_edges: 1` y `predicate_counts: {"wiki_link":
568}`. El único «tipado» era una arista `deleted_node` —una nota que ya no
existía—, y el ratio publicaba 0,002 como si el grafo tuviera una relación.

La regla: cuentan las aristas cuyo predicado está en la ontología
(`scripts/vault_ontology.json`), y `wiki_link` queda fuera porque es
navegación, no semántica. La medida y su dueño son el mismo grafo
(`vault_graph_merge`); el audit solo lee lo que este publica.
"""

import json

import pytest

from apoyo import nota
from vault_io import reset_vault_root, set_vault_root

CUERPO = (
    "Primera linea con contenido real para el gate.\n"
    "Segunda linea con contenido real para el gate."
)


def _nota(titulo: str, id_: str, cuerpo: str) -> str:
    return nota({
        "title": titulo,
        "type": "knowledge",
        "category": "concept",
        "status": "draft",
        "tags": ["rea"],
        "agent": "test",
        "id": id_,
        "createdAt": "2026-12-08T00:00:00.000Z",
        "updatedAt": "2026-12-08T00:00:00.000Z",
        "cia_integrity": "medium",
        "cia_availability": "medium",
        "cia_sensitivity": "internal",
    }, cuerpo)


@pytest.fixture()
def vault(tmp_path, monkeypatch):
    for carpeta in ("07_Knowledge", "99_Index"):
        (tmp_path / carpeta).mkdir(parents=True)
    (tmp_path / "07_Knowledge" / "a.md").write_text(
        _nota("A", "1", "\n".join([CUERPO, "Ver [[b]]."])), encoding="utf-8")
    (tmp_path / "07_Knowledge" / "b.md").write_text(
        _nota("B", "2", "\n".join([CUERPO, "Fin."])), encoding="utf-8")
    set_vault_root(tmp_path)
    monkeypatch.setenv("VAULT_ROOT", str(tmp_path))
    monkeypatch.setenv("VAULT_AGENT", "test-ap31")
    yield tmp_path
    reset_vault_root()


def _grafo(vault):
    ruta = vault / "99_Index" / "graph-enriched.json"
    return json.loads(ruta.read_text(encoding="utf-8"))


def test_una_nota_borrada_no_cuenta_como_arista_tipada(vault):
    import vault_graph_merge

    # El grafo previo tenía una nota que ya no está: su arista es
    # `deleted_node` y no es una relación.
    (vault / "99_Index" / "graph.json").write_text(
        json.dumps({
            "nodes": {
                "07_Knowledge/a.md": {"type": "knowledge"},
                "07_Knowledge/b.md": {"type": "knowledge"},
                "07_Knowledge/desaparecida.md": {"type": "knowledge"},
            },
            "edges": [],
        }),
        encoding="utf-8",
    )

    vault_graph_merge.vault_graph_merge()

    grafo = _grafo(vault)
    meta = grafo["metadata"]
    assert grafo["stats"]["deletedNodes"] == 1, grafo["stats"]
    # El wiki-link es navegación: no cuenta como arista tipada.
    assert meta["typed_edges"] == 0, meta
    assert meta["total_edges"] >= 2, meta


def test_una_relacion_declarada_si_cuenta(vault):
    import vault_graph_merge

    # Una relación tipada entre notas (`relations:` del frontmatter).
    (vault / "07_Knowledge" / "a.md").write_text(
        nota({
            "title": "A",
            "type": "knowledge",
            "category": "concept",
            "status": "draft",
            "tags": ["rea"],
            "agent": "test",
            "id": "1",
            "createdAt": "2026-12-08T00:00:00.000Z",
            "updatedAt": "2026-12-08T00:00:00.000Z",
            "cia_integrity": "medium",
            "cia_availability": "medium",
            "cia_sensitivity": "internal",
            "relations": {"depends_on": ["[[b]]"]},
        }, "\n".join([CUERPO, "Ver [[b]]."])),
        encoding="utf-8",
    )

    vault_graph_merge.vault_graph_merge()

    meta = _grafo(vault)["metadata"]
    assert meta["typed_edges"] == 1, meta
