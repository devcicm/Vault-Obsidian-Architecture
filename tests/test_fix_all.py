"""Tests de `vault_fix_all` — el orquestador de artefactos derivados.

Tres familias:

  1. **El plan es estable**: los pasos de `PASOS`, en orden, y cada uno es una tool que
     existe y acepta el flag que se le pide (AP-40 aplicado a la orquestación).
  2. **Dry-run no escribe**: `--dry-run` devuelve el plan sin ejecutar nada.
  3. **La ejecución real regenera**: correr `--step N` individual no rompe, y el
     conjunto devuelve `ok` con todos los pasos reportados.
"""
import shutil
import subprocess
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent

import vault_fix_all as vfa  # noqa: E402


def _ficheros_de_la_copia(raiz):
    """Lo que la copia tiene que traer para probar el árbol de trabajo.

    AP-44: hasta aquí era `git ls-files`, el criterio de git —lo que ya está en
    el índice— y no el del árbol que se está probando. Un módulo nuevo sin
    `git add` faltaba en la copia, la recolección fallaba dentro de
    `doc_counts` y el test culpaba a la tool. `--others --exclude-standard`
    añade lo nuevo y sigue dejando fuera lo ignorado.
    """
    salida = subprocess.run(
        ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
        cwd=raiz, capture_output=True, check=True,
    ).stdout.decode("utf-8")
    return sorted(set(filter(None, salida.split("\0"))))


def _quitar_worktree(destino: Path) -> None:
    """Teardown que no convierte un trabajo bien hecho en ERROR.

    `git worktree remove --force` falla con exit 255 en Windows cuando el
    árbol tiene handles recién cerrados (Defender u otro lector escaneando):
    medido 2026-10-18 con `-n auto`, dos tests verdes morían en el `finally`.
    Reintenta, y si el registro sigue atascado poda y borra el directorio —
    un worktree colgado en `.git/worktrees` apuntando a un tmp que ya no
    existe ensuciaría la lista de worktrees del repo.
    """
    def quitar():
        return subprocess.run(
            ["git", "worktree", "remove", "--force", str(destino)],
            cwd=ROOT, capture_output=True, check=False,
        )

    intento = quitar()
    if intento.returncode != 0:
        time.sleep(1.0)
        intento = quitar()
    if intento.returncode != 0:
        shutil.rmtree(destino, ignore_errors=True)
        subprocess.run(["git", "worktree", "prune"], cwd=ROOT, capture_output=True, check=False)


def test_ap44_la_copia_trae_los_ficheros_nuevos_sin_los_ignorados(tmp_path):
    def git(*args):
        subprocess.run(["git", *args], cwd=tmp_path, capture_output=True, check=True)

    git("init", "-q")
    (tmp_path / ".gitignore").write_text("local/\n", encoding="utf-8")
    (tmp_path / "viejo.py").write_text("x = 1\n", encoding="utf-8")
    git("add", ".gitignore", "viejo.py")
    (tmp_path / "nuevo.py").write_text("y = 2\n", encoding="utf-8")
    (tmp_path / "local").mkdir()
    (tmp_path / "local" / "dato.json").write_text("{}", encoding="utf-8")
    assert _ficheros_de_la_copia(tmp_path) == [".gitignore", "nuevo.py", "viejo.py"]


@pytest.fixture(scope="module")
def _copia_del_repo(tmp_path_factory):
    """AP-36/AP-44: regeneración real, sobre una copia con historia propia.

    Cambiar solo cwd no basta: el padre y los scripts resuelven su raíz por
    __file__. El worktree conserva el historial que leen los generadores;
    la superposición prueba los archivos actuales, incluidos cambios sin commit.
    Se copian los archivos del índice y los nuevos sin ignorar
    (`_ficheros_de_la_copia`), nunca lo que `.gitignore` deja fuera.

    Una por módulo y no por test: hasta v41.26 cada uno de los once tests que la
    usan levantaba su worktree y copiaba el árbol entero, y era la mitad de los
    161 s que el perfil medía para este módulo. Compartirla no cambia lo que se
    prueba: los pasos regeneran derivados de lo que hay, que es lo mismo que
    hace `fix_all` al encadenarlos, y un paso que dependiera de no haber corrido
    otro antes sería un defecto del orquestador que este test debe ver.
    """
    base = tmp_path_factory.mktemp("fix_all")
    destino = (base / "repo").resolve()
    assert destino.is_relative_to(base.resolve())
    subprocess.run(
        ["git", "worktree", "add", "--detach", str(destino), "HEAD"],
        cwd=ROOT, capture_output=True, check=True,
    )
    try:
        for relativa in _ficheros_de_la_copia(ROOT):
            origen = ROOT / relativa
            if origen.is_file():
                copia = destino / relativa
                copia.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(origen, copia)
        yield destino
    finally:
        _quitar_worktree(destino)


@pytest.fixture
def repo_temporal(_copia_del_repo, monkeypatch):
    monkeypatch.setattr(vfa, "REPO_ROOT", _copia_del_repo)
    monkeypatch.setenv("VAULT_ROOT", str(_copia_del_repo / "vault-sandbox"))
    monkeypatch.setenv("VAULT_STRICT_ROOT", "1")
    return _copia_del_repo


def test_los_pasos_en_el_orden_canonico():
    """La lista se escribe aquí a propósito: un paso nuevo tiene que entrar en
    el orden que se decida, no colarse. Lo que no se escribe es su número —el
    «siete» de este test caducó en cuanto entró `esquemas` (AP-47)."""
    assert [p["nombre"] for p in vfa.PASOS] == [
        "tools_catalog",
        # v41.26: los adaptadores de operations/ se materializan desde los
        # registros canónicos que este paso acaba de sincronizar.
        "operations",
        "env_table",
        "field_compat",
        "esquemas",
        "metricas",
        "arquitectura",
        "servicio",
        # DISP-5: PUERTAS/CARRILES y ENTORNO se regeneran aquí, no a mano.
        "puertas",
        "entorno",
        "blueprint",
        "doc_counts",
        "doc_sync",
        # FLAG-004: docs/sdd/ es derivado y el pre-commit no lo regeneraba.
        "sdd",
        # v41.21: las caras de norma son derivadas y el fixer no las regeneraba,
        # así que cambiar una tool que nombra su norma dejaba `guard.py`
        # desfasado hasta que la suite lo decía. Va al final: depende de que
        # todo lo demás esté escrito.
        "caras_de_norma",
    ]


def test_cada_paso_apunta_a_su_dueno_que_existe():
    """Un paso es un script con args, o un módulo con función (v41.21).

    El segundo caso no es una comodidad: el dueño de las caras de norma expone
    una función, no un CLI, y darle uno a la tool que no lo necesita sería
    inventar superficie para satisfacer al fixer.
    """
    for paso in vfa.PASOS:
        if paso.get("script"):
            assert (ROOT / "scripts" / paso["script"]).exists(), \
                f"{paso['script']} no existe en scripts/"
        else:
            assert paso.get("modulo") and paso.get("funcion"), paso
            modulo = ROOT / "scripts" / f"{paso['modulo']}.py"
            assert modulo.exists(), f"{paso['modulo']} no existe en scripts/"
            assert paso["funcion"] in modulo.read_text(encoding="utf-8"), \
                f"{paso['modulo']}.{paso['funcion']} no está definida"


@pytest.mark.parametrize("paso", range(1, len(vfa.PASOS) + 1))
def test_cada_paso_individual_ejecuta_sin_romper(paso, repo_temporal):
    """Cada paso por separado debe poder ejecutarse (--step N)."""
    r = vfa.fix_all(solo_paso=paso)
    assert r["ok"], f"paso {paso} falló: {r['results'][0]}"
    assert r["steps_total"] == 1


def test_dry_run_no_ejecuta():
    r = vfa.fix_all(dry_run=True)
    assert r["dry_run"] is True
    assert r["ok"] is True
    assert len(r["plan"]) == len(vfa.PASOS)
    # cada paso del plan se identifica con su dueño: script o módulo (v41.21)
    assert all("nombre" in p and ("script" in p or "modulo" in p)
               for p in r["plan"])


def test_el_conjunto_reporta_todos_los_pasos(repo_temporal):
    """El envelope del conjunto lista cada paso con su resultado."""
    r = vfa.fix_all()
    total = len(vfa.PASOS)
    assert r["steps_total"] == total
    assert r["steps_ok"] == total, [x["nombre"] for x in r["results"] if not x["ok"]]
    assert r["steps_failed"] == 0
    assert r["failed"] == []
    assert len(r["results"]) == total


#: Test de cierre del proceso P-13 del inventario de procesos (ADR-0016, B).
PROCESOS = ("P-13",)
