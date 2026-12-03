"""Re-guardar un defecto o un documento QA conserva su identidad (F3/F4).

Medido el 2026-11-29 con la CLI instalada (wheel 41.27) sobre un vault nuevo:
re-guardar `BUG-001` dejaba la nota con `bug_id: BUG-003` y un `id` nuevo
mientras `.bugs-index.json` seguía diciendo `BUG-001`; el siguiente defecto
nuevo volvía a salir `BUG-003`. `vault_qa_save` anexaba una entrada por
llamada con `QA-NNN` = longitud + 1.
"""
import json

import pytest

from vault_bug_save import vault_bug_save
from vault_io import reset_vault_root, set_vault_root
from vault_qa_save import vault_qa_save


@pytest.fixture()
def vault(tmp_path, monkeypatch):
    (tmp_path / "01_Projects" / "mi-api").mkdir(parents=True)  # AP-63: proyecto registrado
    set_vault_root(tmp_path)
    monkeypatch.setenv("VAULT_ROOT", str(tmp_path))
    monkeypatch.setenv("VAULT_AGENT", "test-identidad")
    yield tmp_path
    reset_vault_root()


def _fm(path):
    campos = {}
    for linea in path.read_text(encoding="utf-8").split("---")[1].splitlines():
        if ":" in linea:
            k, v = linea.split(":", 1)
            campos[k.strip()] = v.strip()
    return campos


def test_bug_reguardado_conserva_bug_id_id_y_created_at(vault):
    uno = vault_bug_save(project="mi-api", title="Uno", symptom="falla")
    dos = vault_bug_save(project="mi-api", title="Dos", symptom="otra")
    antes = _fm(vault / uno["path"])

    re1 = vault_bug_save(project="mi-api", title="Uno", symptom="falla editada",
                         status="confirmed")
    assert re1["ok"] and re1["bug_id"] == uno["bug_id"] == "BUG-001"
    despues = _fm(vault / re1["path"])
    assert despues["bug_id"] == "BUG-001"
    assert despues["id"] == antes["id"]
    assert despues["createdAt"] == antes["createdAt"]

    tres = vault_bug_save(project="mi-api", title="Tres", symptom="nueva")
    ids = [uno["bug_id"], dos["bug_id"], tres["bug_id"]]
    assert ids == ["BUG-001", "BUG-002", "BUG-003"]

    indice = json.loads((vault / "18_Bugs" / ".bugs-index.json").read_text(encoding="utf-8"))
    por_ruta = {b["relPath"]: b for b in indice["bugs"]}
    assert por_ruta[re1["path"]]["docId"] == despues["id"]


def test_mover_de_fase_no_cuenta_como_recurrencia(vault):
    vault_bug_save(project="mi-api", title="Uno", symptom="falla", family="F3")
    movido = vault_bug_save(project="mi-api", title="Uno", phase="root-cause",
                            status="confirmed", root_cause="causa")
    assert movido["bug_id"] == "BUG-001"
    assert movido["family_recurrence"]["count"] == 1


def test_qa_reguardado_conserva_qa_id_y_una_sola_entrada(vault):
    a = vault_qa_save(project="mi-api", title="Plan Q1", qa_type="test-plan",
                      description="alcance")
    b = vault_qa_save(project="mi-api", title="Plan Q1", qa_type="test-plan",
                      description="alcance revisado")
    assert a["ok"] and b["ok"], (a, b)
    assert b["qa_id"] == a["qa_id"] and b["action"] == "updated"
    c = vault_qa_save(project="mi-api", title="Informe", qa_type="qa-report",
                      description="estado")
    assert c["qa_id"] != a["qa_id"]
    indice = json.loads((vault / "21_QA" / ".qa-index.json").read_text(encoding="utf-8"))
    assert len(indice["qa"]) == 2


def test_test_nuevo_no_repite_id_tras_quitar_uno_del_registro(vault):
    from vault_test_save import vault_test_save
    a = vault_test_save(project="mi-api", title="Caso A", test_type="unit",
                        description="a")
    b = vault_test_save(project="mi-api", title="Caso B", test_type="unit",
                        description="b")
    assert (a["test_id"], b["test_id"]) == ("TEST-001", "TEST-002"), (a, b)
    ruta = vault / "15_Tests" / ".tests-index.json"
    indice = json.loads(ruta.read_text(encoding="utf-8"))
    indice["tests"] = [t for t in indice["tests"] if t["test_id"] != "TEST-001"]
    ruta.write_text(json.dumps(indice), encoding="utf-8")
    c = vault_test_save(project="mi-api", title="Caso C", test_type="unit",
                        description="c")
    assert c["test_id"] == "TEST-003"


def test_mover_de_fase_cambia_la_ruta_y_no_el_id(vault):
    """RDD-19: la ruta es ubicación, el `id` es identidad (2026-12-02).

    `vault_bug_save` mueve la nota de carpeta al cambiar de fase (`os.replace`).
    La ruta cambia; el `id`, el `bug_id` y `createdAt` no.
    """
    abierto = vault_bug_save(project="mi-api", title="Uno", symptom="falla")
    antes = _fm(vault / abierto["path"])
    rutas = {abierto["path"]}
    for fase, extra in (("root-cause", {"root_cause": "causa"}),
                        ("fixed", {"root_cause": "causa", "fix": "arreglo"})):
        movido = vault_bug_save(project="mi-api", title="Uno", phase=fase,
                                status="fixed" if fase == "fixed" else "confirmed", **extra)
        assert movido["ok"], movido
        rutas.add(movido["path"])
        despues = _fm(vault / movido["path"])
        assert (despues["id"], despues["bug_id"], despues["createdAt"]) == (
            antes["id"], antes["bug_id"], antes["createdAt"])
    assert len(rutas) == 3, f"se esperaba una ruta por fase: {rutas}"
    vivas = [r for r in rutas if (vault / r).exists()]
    assert vivas == [movido["path"]], f"la nota se copió en vez de moverse: {vivas}"
