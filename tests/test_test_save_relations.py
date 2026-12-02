"""RDD-8 / ADR-0009 (plan de cierre P2): `vault_test_save` declara
`relations.validates` hacia el requisito que verifica.

`REQ-NNN` es correlativo por proyecto: el mismo ID en otro proyecto no
resuelve. Un ID que no resuelve deja la nota escrita y un aviso, porque un
destino roto es hallazgo de auditoría, no error de escritura."""

import json

import pytest
import yaml

from vault_io import reset_vault_root, set_vault_root
from vault_test_save import vault_test_save

from vault.kernel.normativa.relaciones import errores_de_relaciones, relaciones_declaradas


@pytest.fixture()
def vault(tmp_path, monkeypatch):
    for p in ("mi-api", "otra"):
        (tmp_path / "01_Projects" / p).mkdir(parents=True)
    req = tmp_path / "14_Requirements"
    req.mkdir()
    (req / ".requirements-index.json").write_text(json.dumps({"requirements": [
        {"req_id": "REQ-001", "project": "mi-api",
         "relPath": "14_Requirements/mi-api-login.md"},
        {"req_id": "REQ-002", "project": "otra",
         "relPath": "14_Requirements/otra-pago.md"},
    ]}), encoding="utf-8")
    set_vault_root(tmp_path)
    monkeypatch.setenv("VAULT_ROOT", str(tmp_path))
    monkeypatch.setenv("VAULT_AGENT", "test-relations")
    yield tmp_path
    reset_vault_root()


def _fm(vault, res):
    return yaml.safe_load((vault / res["path"]).read_text(encoding="utf-8").split("---")[1])


def test_el_requisito_del_proyecto_resuelve_a_validates(vault):
    res = vault_test_save(project="mi-api", title="Login ok", test_type="unit",
                          description="entra", related_requirement="REQ-001")
    assert res["ok"], res
    assert "warnings" not in res
    fm = _fm(vault, res)
    assert fm["related_requirement"] == "REQ-001"
    assert relaciones_declaradas(fm) == [("validates", "mi-api-login")]
    assert errores_de_relaciones(fm) == []


def test_el_mismo_id_de_otro_proyecto_no_resuelve(vault):
    res = vault_test_save(project="mi-api", title="Pago", test_type="unit",
                          description="paga", related_requirement="REQ-002")
    assert res["ok"], res
    assert "REQ-002" in res["warnings"][0]
    fm = _fm(vault, res)
    assert fm["related_requirement"] == "REQ-002"
    assert "relations" not in fm


def test_sin_requisito_no_hay_relaciones_ni_aviso(vault):
    res = vault_test_save(project="mi-api", title="Suelto", test_type="unit",
                          description="x")
    assert res["ok"], res
    assert "warnings" not in res
    assert "relations" not in _fm(vault, res)


def test_como_enlace_normaliza_stem_ruta_y_wikilink():
    """P2b: `--decided_by` acepta stem, ruta o enlace y escribe `[[stem]]`."""
    from vault.kernel.normativa.relaciones import como_enlace

    assert como_enlace("adr-0003") == "[[adr-0003]]"
    assert como_enlace("03_Decisions/adr-0003.md") == "[[adr-0003]]"
    assert como_enlace("[[adr-0003|La decisión]]") == "[[adr-0003]]"
    assert como_enlace("  ") == ""
