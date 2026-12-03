"""P-11 / PR-07: `vault_bug_save --family` cuenta la recurrencia por familia F1..F13.

La skill vault-mejora-continua exige escalar a guard+test cuando una familia
se repite (>=2), pero hasta ahora el conteo era manual: la familia solo vivía
en prosa dentro de `--root-cause`.
"""
import json

import pytest

from vault_bug_save import FAMILIES, vault_bug_save
from vault_io import reset_vault_root, set_vault_root


@pytest.fixture()
def vault(tmp_path, monkeypatch):
    (tmp_path / "01_Projects" / "mi-api").mkdir(parents=True)  # AP-63: proyecto registrado
    set_vault_root(tmp_path)
    monkeypatch.setenv("VAULT_ROOT", str(tmp_path))
    monkeypatch.setenv("VAULT_AGENT", "test-p11")
    yield tmp_path
    reset_vault_root()


def test_las_familias_son_las_trece_de_la_skill():
    assert FAMILIES == [f"F{n}" for n in range(1, 14)]


def test_la_segunda_de_la_misma_familia_escala(vault):
    r1 = vault_bug_save(project="mi-api", title="Except amplio", symptom="finge exito",
                        family="F2")
    assert r1["ok"], r1
    assert r1["family_recurrence"]["count"] == 1
    assert r1["family_recurrence"]["escalate"] is False

    # Re-guardar el mismo defecto no es recurrencia.
    r1b = vault_bug_save(project="mi-api", title="Except amplio", symptom="finge exito")
    assert r1b["family_recurrence"]["count"] == 1  # la familia previa se conserva

    r2 = vault_bug_save(project="mi-api", title="Otro silencio", symptom="oculta error",
                        family="F2")
    assert r2["family_recurrence"]["count"] == 2
    assert r2["family_recurrence"]["escalate"] is True
    assert r2["family_recurrence"]["required_action"]

    otra = vault_bug_save(project="mi-api", title="Ruta", symptom="sale del vault",
                          family="F6")
    assert otra["family_recurrence"]["count"] == 1

    indice = json.loads((vault / "18_Bugs" / ".bugs-index.json").read_text(encoding="utf-8"))
    assert sorted(b.get("family") for b in indice["bugs"]) == ["F2", "F2", "F6"]
    nota = (vault / r2["path"]).read_text(encoding="utf-8")
    assert "family: F2" in nota


def test_sin_familia_no_hay_recurrencia_y_una_invalida_se_rechaza(vault):
    r = vault_bug_save(project="mi-api", title="Sin familia", symptom="x")
    assert r["ok"] and "family_recurrence" not in r
    mal = vault_bug_save(project="mi-api", title="Mal", symptom="x", family="F99")
    assert mal["ok"] is False and mal["error_code"] == "INVALID_VALUE"


def test_cambiar_de_fase_mueve_la_nota_sin_duplicarla(vault):
    """E-25 (F3): pasar de open a fixed deja UNA nota y UNA entrada en el índice."""
    r1 = vault_bug_save(project="mi-api", title="Fase movida", symptom="x", family="F3")
    assert r1["ok"], r1
    previa = (vault / r1["path"]).read_text(encoding="utf-8")
    r2 = vault_bug_save(project="mi-api", title="Fase movida", phase="fixed", status="fixed")
    assert r2["ok"], r2
    assert r2["bug_id"] == r1["bug_id"] and r2["action"] == "updated"
    assert r2["moved_from"] == r1["path"]
    assert not (vault / r1["path"]).exists()
    nueva = (vault / r2["path"]).read_text(encoding="utf-8")
    id_previo = next(ln for ln in previa.splitlines() if ln.startswith("id:"))
    assert id_previo in nueva.splitlines()
    indice = json.loads((vault / "18_Bugs" / ".bugs-index.json").read_text(encoding="utf-8"))
    entradas = [b for b in indice["bugs"] if b["bug_id"] == r1["bug_id"]]
    assert [b["relPath"] for b in entradas] == [r2["path"]]
    assert r2["family_recurrence"]["count"] == 1


def test_llamada_directa_con_proyecto_no_registrado_se_rechaza(vault):
    # E-26/BUG-045: el argparse frenaba el proyecto sin registrar, pero quien
    # importaba la función no, y los bugs nacían fantasma (AP-63).
    r = vault_bug_save(project="sin-registrar", title="Fantasma",
                       symptom="no debería escribirse", status="open")
    assert r["ok"] is False
    assert r["error_code"] == "PROJECT_NOT_FOUND"
    assert not list(vault.glob("18_Bugs/**/*.md"))


#: Test de cierre del proceso P-08 del inventario de procesos (ADR-0016, B).
PROCESOS = ("P-08",)
