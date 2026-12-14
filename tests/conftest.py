#!/usr/bin/env python3
"""Shared pytest fixtures for vault tests.

Run from repo root:
    python -m pytest tests/ -v
"""

import sys
import os
import time
from pathlib import Path

import pytest

from sandbox_fixture import bootstrap as bootstrap_sandbox
from sandbox_fixture import clean as clean_sandbox
from sandbox_fixture import ready as sandbox_ready

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = REPO_ROOT / "scripts"

# Ensure scripts/ is importable for all test modules
sys.path.insert(0, str(SCRIPTS_DIR))


def _es_worker(session) -> bool:
    """True en un proceso worker de pytest-xdist; el controller no lo tiene."""
    return hasattr(session.config, "workerinput")


def pytest_sessionstart(session):
    """Materializa el runtime ignorado desde fuentes versionadas antes de colectar.

    Una ejecución normal de pytest no presupone restos de `vault-sandbox/`.
    Si un orquestador ya hizo el bootstrap para ejecutar gates después de la
    suite, el hook no toma propiedad del runtime y no lo elimina.

    Con xdist solo el controller decide el bootstrap. Antes, cada worker lo
    comprobaba por su cuenta: hasta ocho bootstrap concurrentes podían pisar
    el mismo `vault-sandbox/`, y la limpieza de un worker borraba el runtime
    que otro seguía usando (medido 2026-10-18 con `-n auto`). El worker espera,
    acotado, a que el controller lo deje listo; el `pytest_sessionfinish` del
    controller corre después de los de todos los workers, así que la limpieza
    tampoco puede pisar a nadie.
    """
    # Red anti-contención para toda la suite: con `-n auto` la máquina va
    # cargada y el límite de 60s por tool (default de VAULT_TOOL_TIMEOUT)
    # mataba setups enteros de vault_init y pasos de doc_counts sin que
    # hubiera ningún defecto de producto (medido 2026-10-18: 4 ERROR de
    # setup en una corrida y ninguno en la siguiente, misma cabeza). El
    # valor lo puede subir quien lance la suite; nadie lo baja.
    os.environ.setdefault("VAULT_TOOL_TIMEOUT", "180")
    if _es_worker(session):
        plazo = time.monotonic() + 900
        while not sandbox_ready():
            if time.monotonic() > plazo:
                raise RuntimeError(
                    "vault-sandbox no quedó listo: el bootstrap del controller "
                    "de la corrida no terminó en 900s"
                )
            time.sleep(1)
        session.config._sandbox_fixture_owned = False
        return
    if not sandbox_ready():
        bootstrap_sandbox()
        session.config._sandbox_fixture_owned = True
    else:
        session.config._sandbox_fixture_owned = False


@pytest.hookimpl(tryfirst=True)
def pytest_collection_modifyitems(config, items):
    """Marca `slow` desde el perfil y aplica `VAULT_SHARD=i/n` (ver `reparto.py`).

    `slow` no se escribe a mano en ningún módulo: lo decide
    `vault.meta_toolkit.estandar.perfil_suite` con los segundos medidos. Corre antes que
    el `-m` de pytest (`tryfirst`), que si no deseleccionaría sin ver la marca.

    Sin `VAULT_SHARD` el reparto no cambia nada. Con xdist, cada worker colecta,
    marca y reparte igual porque todo es determinista.
    """
    import reparto
    from vault.meta_toolkit.estandar import inventario_tests, perfil_suite

    lentos = perfil_suite.lentos()
    pesos = perfil_suite.pesos()
    for item in items:
        mod = reparto.modulo_de(item.nodeid)
        if mod in lentos:
            item.add_marker(pytest.mark.slow)
        item.add_marker(getattr(pytest.mark, inventario_tests.clasificar_modulo(mod)))

    # Planificación LPT (Longest Processing Time First) cuando corre pytest-xdist:
    # despachar primero los módulos más largos elimina colas de workers ociosos
    # al cierre sin alterar el orden interno de los tests dentro de cada módulo.
    opcion = getattr(config, "option", None)
    en_paralelo = hasattr(config, "workerinput") or bool(getattr(opcion, "numprocesses", None))
    if en_paralelo and pesos and len(items) > 1:
        orden_primera_vez: dict[str, int] = {}
        for idx, item in enumerate(items):
            mod = reparto.modulo_de(item.nodeid)
            if mod not in orden_primera_vez:
                orden_primera_vez[mod] = idx
        items.sort(
            key=lambda it: (
                -pesos.get(reparto.modulo_de(it.nodeid), 0.5),
                orden_primera_vez[reparto.modulo_de(it.nodeid)],
            )
        )

    shard = reparto.leer_shard(os.environ.get("VAULT_SHARD"))
    if shard is None:
        return
    indice, total = shard
    asignacion = reparto.repartir((reparto.modulo_de(i.nodeid) for i in items), total)
    quedan, fuera = [], []
    for item in items:
        (quedan if asignacion[reparto.modulo_de(item.nodeid)] == indice - 1
         else fuera).append(item)
    if fuera:
        config.hook.pytest_deselected(items=fuera)
        items[:] = quedan


def pytest_runtest_logreport(report):
    """Métrica cruda: cada fase de cada test, con su worker. Solo corre en el controller."""
    nodo = getattr(report, "node", None)
    _REPORTES.append({
        "nodeid": report.nodeid, "start": report.start, "stop": report.stop,
        "duration": report.duration,
        "worker": nodo.gateway.id if nodo is not None else "main"})


_REPORTES: list = []


def pytest_terminal_summary(terminalreporter, exitstatus, config):
    """Escribe los spans de la corrida (`tests/.spans/ultima.json`) y imprime los indicadores."""
    if hasattr(config, "workerinput") or not _REPORTES:
        return
    import json
    import spans

    por_modulo = spans.agregar(_REPORTES)
    ind = spans.indicadores(por_modulo)
    destino = Path(__file__).resolve().parent / ".spans" / "ultima.json"
    destino.parent.mkdir(exist_ok=True)
    destino.write_text(json.dumps({"indicadores": ind, "spans": por_modulo}, indent=1),
                       encoding="utf-8")
    terminalreporter.write_line(
        f"spans: reloj {ind['reloj_s']}s, trabajo {ind['trabajo_s']}s en {ind['workers']} "
        f"workers, eficiencia {ind['eficiencia']}, desbalance {ind['desbalance']}, "
        f"critico {ind['camino_critico']['modulo']} {ind['camino_critico']['s']}s, "
        f"reloj minimo {ind['reloj_minimo_s']}s")


def pytest_sessionfinish(session, exitstatus):
    if not _es_worker(session) and getattr(session.config, "_sandbox_fixture_owned", False):
        clean_sandbox()


@pytest.fixture(scope="session")
def arch_check_real():
    """`vault_arch.check` del repo tal cual está, calculado una vez por worker.

    Para los tests que solo leen el resultado. Uno que parchea el registro llama
    a `vault_arch.check()` directamente: aquí el parche no entraría en la caché.
    """
    import vault_arch
    from memo import memoizar

    return memoizar(vault_arch.check)


@pytest.fixture(scope="session")
def inventario_arquitectura(tmp_path_factory):
    """El inventario maestro de arquitectura, GENERADO (no el que quedó en el repo).

    C-8 (2026-12-13): `audits/architecture/inventario-maestro.yaml` (1,3 MB) y
    su grafo leave de versionarse —eran la foto de un árbol de 663 commits
    atrás— y los tests que los miden generan los suyos. Así el test mide el
    estado real del repo en vez de un artefacto rancio que siempre daba verde.

    El generador lee el árbol GIT (inmutable), no el workspace mutable: el
    resultado depende del commit, no de lo que haya sin commitear. Cuesta
    ~20 s y se paga una vez por sesión.
    """
    import subprocess

    destino = tmp_path_factory.mktemp("inventario-arquitectura")
    generador = REPO_ROOT / "audits" / "architecture" / "generar_inventario.py"
    p = subprocess.run(
        [sys.executable, str(generador), "--salida-dir", str(destino)],
        cwd=str(REPO_ROOT), capture_output=True, text=True,
        encoding="utf-8", errors="replace", timeout=3600)
    assert p.returncode == 0, (p.stdout or "")[-800:] + (p.stderr or "")[-800:]
    return destino


@pytest.fixture
def repo_root() -> Path:
    """Path to the repository root."""
    return REPO_ROOT


@pytest.fixture
def scripts_dir() -> Path:
    """Path to the scripts/ directory."""
    return SCRIPTS_DIR


@pytest.fixture
def tmp_test_dir(tmp_path) -> Path:
    """Isolated temp dir for write tests (no pollution of real vault)."""
    test_dir = tmp_path / "vault_test"
    test_dir.mkdir()
    return test_dir


@pytest.fixture
def sample_note(tmp_test_dir) -> Path:
    """Create a sample .md note in the temp test dir."""
    note = tmp_test_dir / "sample-note.md"
    note.write_text(
        "---\n"
        "title: Sample\n"
        "id: test-sample-001\n"
        "createdAt: 2026-06-27T00:00:00.000Z\n"
        "updatedAt: 2026-06-27T00:00:00.000Z\n"
        "agent: test\n"
        "---\n\n"
        "# Sample\n\nContent here.\n",
        encoding="utf-8",
    )
    return note


@pytest.fixture(autouse=True)
def _raiz_de_vault_limpia():
    """Ningún test hereda el vault que dejó apuntando el anterior.

    `set_vault_root()` reancla constantes de módulo en todo el proceso, así que
    un test que lo llama —o una tool con `--root` que lo llama por él— deja el
    intérprete apuntando a un directorio temporal que ya no existe. Se veía como
    fallos que dependen del orden de los ficheros, y el diagnóstico costaba
    porque el síntoma aparecía en un test que no había tocado nada.

    Esto no sustituye al arreglo de fondo —que los módulos resuelvan la raíz al
    usarla y no al importarla, AP-49— sino que impide que la fuga se propague
    mientras quedan contextos sin migrar.
    """
    yield
    import vault_io

    vault_io.reset_vault_root()
