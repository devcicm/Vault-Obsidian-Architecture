"""P6 — actualizar el frontmatter de una nota corta no vuelve a exigir su cuerpo.

Medido en la curación de `rea` (2026-12-08): cinco notas de `07_Knowledge`
—un H1 y un párrafo, dos líneas reales— no podían recibir tags. `vault_write`
sin `--content` conservaba el cuerpo, pero el gate de AP-11 lo volvía a
medir y rechazaba la escritura con `content_too_short`: el error señalaba un
cuerpo que la operación ni siquiera iba a tocar.

El gate sigue valiendo donde vale: al crear una nota o al cambiar su cuerpo.
"""

import pytest

from apoyo import nota
from vault_io import reset_vault_root, set_vault_root

CUERPO = "# Ambitos\n\nsrc/ contiene ochenta dominios de analisis.\n"


@pytest.fixture()
def vault(tmp_path, monkeypatch):
    (tmp_path / "07_Knowledge").mkdir(parents=True)
    (tmp_path / "07_Knowledge" / "ambitos.md").write_text(
        nota({
            "title": "Ambitos",
            "type": "knowledge",
            "category": "concept",
            "status": "draft",
            "agent": "test",
            "id": "1",
            "createdAt": "2026-12-08T00:00:00.000Z",
            "updatedAt": "2026-12-08T00:00:00.000Z",
            "cia_integrity": "medium",
            "cia_availability": "medium",
            "cia_sensitivity": "internal",
        }, CUERPO),
        encoding="utf-8",
    )
    set_vault_root(tmp_path)
    monkeypatch.setenv("VAULT_ROOT", str(tmp_path))
    monkeypatch.setenv("VAULT_AGENT", "test-p6")
    yield tmp_path
    reset_vault_root()


def test_una_nota_corta_puede_recibir_tags_sin_reenviar_su_cuerpo(vault):
    import vault_write

    r = vault_write.vault_write(
        folder="07_Knowledge", title="Ambitos", content=None,
        tags=["concept", "rea"],
    )
    assert r["ok"] is True, r

    texto = (vault / "07_Knowledge" / "ambitos.md").read_text(encoding="utf-8")
    assert 'tags: ["concept", "rea"]' in texto, texto[:400]
    # El cuerpo sigue siendo el de antes: la operación no lo tocó.
    assert "src/ contiene ochenta dominios de analisis." in texto


def test_crear_una_nota_corta_sigue_rechazandose(vault):
    import vault_write

    r = vault_write.vault_write(
        folder="07_Knowledge", title="Nueva corta",
        content="# Nueva corta\n\nUna sola linea real.\n",
        tags=["concept"],
    )
    assert r["ok"] is False, r
    assert r["error_code"] == "content_too_short", r
    assert not (vault / "07_Knowledge" / "nueva-corta.md").exists()


def test_cambiar_el_cuerpo_de_una_nota_corta_sigue_rechazandose(vault):
    import vault_write

    r = vault_write.vault_write(
        folder="07_Knowledge", title="Ambitos",
        content="# Ambitos\n\nUna sola linea real.\n",
        tags=["concept"],
    )
    assert r["ok"] is False, r
    assert r["error_code"] == "content_too_short", r
