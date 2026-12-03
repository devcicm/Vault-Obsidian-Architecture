"""FLAG-011 (RDD-21): guard de familia F10, un bug arreglado sin test que lo nombre.

F10 («pruebas engañosas») llegó a 6 casos en vault-dev-codex sin guard
ejecutable: DN-01 («el test falla antes del arreglo y pasa después») era una
casilla del cierre de sesión. Este guard exige la mitad comprobable sin
reconstruir commits viejos: todo `BUG-NNN` que un commit de la historia cita
tiene al menos un test en `tests/` que lo nombra. Que ese test falle sobre el
commit anterior al arreglo sigue siendo DN-01, a mano.

El oráculo es `git log`, no una lista escrita: no puede envejecer (AP-53).
"""

import re
from pathlib import Path

import pytest

from apoyo import git_en

RAIZ = Path(__file__).resolve().parent.parent
TESTS = Path(__file__).resolve().parent
BUG = re.compile(r"\bBUG-\d{3}\b")


def bugs_citados_en_commits(raiz: Path) -> set:
    return set(BUG.findall(git_en(raiz, "log", "--format=%s%n%b")))


def bugs_nombrados_en_tests(carpeta: Path) -> set:
    vistos = set()
    for ruta in carpeta.rglob("*.py"):
        if ruta.name == Path(__file__).name:
            continue  # nombrarlos aquí no los prueba
        vistos |= set(BUG.findall(ruta.read_text(encoding="utf-8", errors="replace")))
    return vistos


def bugs_sin_test(raiz: Path, carpeta: Path) -> list:
    return sorted(bugs_citados_en_commits(raiz) - bugs_nombrados_en_tests(carpeta))


def test_cada_bug_citado_en_un_commit_tiene_un_test_que_lo_nombra():
    if not git_en(RAIZ, "rev-parse", "--is-inside-work-tree") == "true":
        pytest.skip("sin git no hay historia que medir")
    faltan = bugs_sin_test(RAIZ, TESTS)
    assert faltan == [], (
        f"{faltan}: añade un test de regresión que nombre el bug (DN-01: falla "
        "antes del arreglo, pasa después)")


def test_el_guard_ve_un_bug_sin_test_y_lo_suelta_al_nombrarlo(tmp_path):
    repo = tmp_path / "repo"
    pruebas = repo / "tests"
    pruebas.mkdir(parents=True)
    git_en(repo, "init", "-q", check=True)
    (repo / "a.txt").write_text("x", encoding="utf-8")
    git_en(repo, "add", "-A", check=True)
    git_en(repo, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q",
           "-m", "fix(x): arreglo (BUG-901)", check=True)
    assert bugs_sin_test(repo, pruebas) == ["BUG-901"]

    (pruebas / "test_x.py").write_text('"""BUG-901: regresión."""\n', encoding="utf-8")
    assert bugs_sin_test(repo, pruebas) == []


@pytest.fixture()
def vault_bugs(tmp_path, monkeypatch):
    from vault_io import reset_vault_root, set_vault_root
    for carpeta in ("00_System", "18_Bugs"):
        (tmp_path / carpeta).mkdir()
    (tmp_path / "01_Projects" / "mi-api").mkdir(parents=True)
    set_vault_root(tmp_path)
    monkeypatch.setenv("VAULT_ROOT", str(tmp_path))
    monkeypatch.setenv("VAULT_AGENT", "test-regresion")
    yield tmp_path
    reset_vault_root()


def test_bug_save_avisa_de_un_fixed_sin_verified_by(vault_bugs):
    from vault_bug_save import vault_bug_save
    sin = vault_bug_save(project="mi-api", title="Sin test", symptom="Falla",
                         phase="fixed", status="fixed")
    con = vault_bug_save(project="mi-api", title="Con test", symptom="Falla",
                         phase="fixed", status="fixed",
                         verified_by="tests/test_x.py::test_y")
    abierto = vault_bug_save(project="mi-api", title="Abierto", symptom="Falla")
    assert sin["ok"], sin
    assert sin["regression_warning"].startswith("F10:")
    assert con["ok"] and "regression_warning" not in con
    assert abierto["ok"] and "regression_warning" not in abierto
