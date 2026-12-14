"""P4 — `vault_tags --audit` y `vault_audit` miden lo mismo.

Medido en la curación de `rea` (2026-12-08): `vault_tags --audit` publicaba
«0 tags · 0 huerfanos · 0 near-dupes · 0 notas sin tag» y **salud 100/100**
sobre un vault con 6 notas sin tags. La causa: la audit medía el registro
(un artefacto derivado, AP-47) y el registro de ese vault estaba en otro
formato; el cero no venía de las notas sino de un artefacto viejo, y la salud
perfecta no lo decía.

Dos tools, dos medidas del mismo hecho (AP-57) y, peor, una medida que
reporta verde por no haber mirado (AP-44: se mide con el criterio del
consumidor).
"""

import json
from pathlib import Path

import pytest

from apoyo import nota
from vault_io import reset_vault_root, set_vault_root


def _nota(titulo: str, id_: str, tags, cuerpo: str) -> str:
    frontmatter = {
        "title": titulo,
        "type": "knowledge",
        "category": "concept",
        "status": "draft",
        "agent": "test",
        "id": id_,
        "createdAt": "2026-12-08T00:00:00.000Z",
        "updatedAt": "2026-12-08T00:00:00.000Z",
        "cia_integrity": "medium",
        "cia_availability": "medium",
        "cia_sensitivity": "internal",
    }
    if tags is not None:
        frontmatter["tags"] = tags
    return nota(frontmatter, cuerpo)


CUERPO = (
    "Primera linea con contenido real para el gate.\n"
    "Segunda linea con contenido real para el gate.\n"
)


@pytest.fixture()
def vault(tmp_path, monkeypatch):
    for carpeta in ("00_System", "07_Knowledge", "99_Index"):
        (tmp_path / carpeta).mkdir(parents=True)
    (tmp_path / "07_Knowledge" / "con-tags.md").write_text(
        # Las dos formas de declarar tags: en linea y en bloque.
        _nota("Con tags", "1", ["rea", "concept"], CUERPO).replace(
            "tags:\n- rea\n- concept", "tags: [rea, concept]"),
        encoding="utf-8")
    (tmp_path / "07_Knowledge" / "con-tags-bloque.md").write_text(
        _nota("Con tags en bloque", "2", ["rea", "arquitectura"], CUERPO),
        encoding="utf-8")
    (tmp_path / "07_Knowledge" / "sin-tags.md").write_text(
        _nota("Sin tags", "3", None, CUERPO), encoding="utf-8")
    set_vault_root(tmp_path)
    monkeypatch.setenv("VAULT_ROOT", str(tmp_path))
    monkeypatch.setenv("VAULT_AGENT", "test-p4")
    yield tmp_path
    reset_vault_root()


def test_ambas_tools_cuentan_las_mismas_notas_sin_tags(vault):
    import vault_audit
    import vault_tags

    vault_tags.vault_tags_rebuild()  # el registro derivado, al día
    tags = vault_tags.vault_tags_audit()
    audit = vault_audit.vault_audit()

    sin_tags_tags = {Path(p).name for p in tags["untagged_notes"]}
    sin_tags_audit = {Path(n["path"]).name for n in audit["issues"]["missingTags"]}

    assert sin_tags_tags == {"sin-tags.md"}, tags
    assert sin_tags_audit == sin_tags_tags, (sin_tags_audit, sin_tags_tags)
    # Y el total coincide con la medida del audit, no con el registro.
    assert tags["total_untagged_notes"] == len(sin_tags_audit)
    assert tags["total_tags"] == 3, tags  # rea, concept, arquitectura
    assert tags["total_tagged_notes"] == 2, tags
    assert tags["registry_stale"] is False, tags


def test_un_registro_desfasado_no_convierte_el_audit_en_un_verde(vault):
    import vault_tags

    # Un registro en el formato viejo: sin `tags`, sin `untagged_notes`.
    (vault / "00_System" / "tag-registry.json").write_text(
        json.dumps({"version": "v1.0", "canonical_tags": {"topic": []}}),
        encoding="utf-8",
    )

    tags = vault_tags.vault_tags_audit()

    assert tags["total_tags"] == 3, tags
    assert tags["total_untagged_notes"] == 1, tags
    assert tags["registry_stale"] is True, tags
    assert tags["registry_drift"], tags
    # Con una nota sin tags, la salud no es perfecta.
    assert tags["health_score"] < 100, tags
