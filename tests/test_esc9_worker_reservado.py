"""ESC-9 D1 (ADR-0023): el worker aislado interior, lanzado antes de la llamada.

`wrap_main` lanzaba en cada llamada un segundo Python contenido en un Job
(290–370 ms). La reserva del servidor MCP lo lanza ahora mientras espera, con
la misma contención; la llamada lo toma si heredó lo mismo que heredaría en
frío. Estos tests fijan la paridad: mismo resultado, el plazo se cuenta desde
la llamada, stdin es `devnull`, y una reserva que no vale o no se usa no deja
procesos vivos.
"""

import os
import subprocess
import sys
import textwrap
import time

import pytest
from apoyo import ROOT, correr_python, esperar_condicion, proceso_activo

pytestmark = pytest.mark.skipif(os.name != "nt", reason="La reserva interior es solo Windows (Job object)")

SONDA = textwrap.dedent('''
    import os, sys, time

    def pid(payload):
        print(os.getpid())
        return 0

    def stdin(payload):
        print(repr(sys.stdin.read()))
        return 0

    def ruta(payload):
        print(sys.path[:3])
        return 0

    def dormir(payload):
        time.sleep(payload["s"])
        return 0
''')


@pytest.fixture
def aislamiento(tmp_path, monkeypatch):
    from vault.kernel import aislamiento as modulo

    (tmp_path / "sonda_esc9.py").write_text(SONDA, encoding="utf-8")
    monkeypatch.syspath_prepend(str(tmp_path))
    monkeypatch.setattr(modulo, "_RESERVA", None)
    yield modulo
    if modulo._RESERVA is not None:
        modulo._descartar(modulo._RESERVA)
        modulo._RESERVA = None


def _vivo(pid: int) -> bool:
    return proceso_activo(pid)


def test_la_llamada_corre_en_el_worker_reservado(aislamiento):
    assert aislamiento.precalentar_trabajador(("json",))
    reservado = aislamiento._RESERVA["process"].pid

    r = aislamiento.ejecutar_aislado("sonda_esc9", "pid", {}, 30)

    assert r["code"] == 0 and int(r["stdout"]) == reservado
    assert aislamiento._RESERVA is None
    frio = aislamiento.ejecutar_aislado("sonda_esc9", "pid", {}, 30)
    assert int(frio["stdout"]) != reservado


def test_stdin_del_callback_es_devnull_como_en_frio(aislamiento):
    assert aislamiento.precalentar_trabajador(("json",))
    r = aislamiento.ejecutar_aislado("sonda_esc9", "stdin", {}, 30)
    assert r["stdout"].strip() == "''"


def test_el_plazo_se_cuenta_desde_la_llamada_y_detiene_el_arbol(aislamiento):
    assert aislamiento.precalentar_trabajador(("json",))
    reservado = aislamiento._RESERVA["process"].pid
    # La reserva no guarda cuándo nació: el plazo solo puede contarse desde
    # `ejecutar_aislado`. Aquí se fija que se cumple y que detiene el árbol.
    inicio = time.monotonic()
    with pytest.raises(subprocess.TimeoutExpired):
        aislamiento.ejecutar_aislado("sonda_esc9", "dormir", {"s": 20}, 1)
    assert 0.9 <= time.monotonic() - inicio < 10
    assert not _vivo(reservado)


def test_con_otro_entorno_se_descarta_y_corre_en_frio(aislamiento, monkeypatch):
    assert aislamiento.precalentar_trabajador(("json",))
    reservado = aislamiento._RESERVA["process"].pid
    monkeypatch.setenv("VAULT_ESC9_PRUEBA", "otro")

    r = aislamiento.ejecutar_aislado("sonda_esc9", "pid", {}, 30)

    assert r["code"] == 0 and int(r["stdout"]) != reservado
    assert not _vivo(reservado)


def test_una_reserva_sin_usar_muere_con_su_padre(tmp_path):
    codigo = textwrap.dedent('''
        import sys
        from vault.kernel import aislamiento
        assert aislamiento.precalentar_trabajador(("json",))
        print(aislamiento._RESERVA["process"].pid, flush=True)
    ''')
    salida = correr_python("-c", codigo, cwd=ROOT, timeout=60, input="")
    assert salida.returncode == 0, salida.stderr
    pid = int(salida.stdout.split()[0])
    assert esperar_condicion(lambda: not _vivo(pid), timeout=10, intervalo=0.1)


def test_una_entrada_repetida_en_sys_path_no_la_descarta_y_el_worker_la_ve(aislamiento, monkeypatch):
    """Las tools insertan la raíz del repo aunque ya esté: no cambia ningún import."""
    assert aislamiento.precalentar_trabajador(("json",))
    reservado = aislamiento._RESERVA["process"].pid
    monkeypatch.setattr(sys, "path", [sys.path[0], *sys.path])

    r = aislamiento.ejecutar_aislado("sonda_esc9", "ruta", {}, 30)
    assert r["code"] == 0
    assert r["stdout"].strip() == repr(aislamiento._sys_path_del_worker()[:3])
    assert not _vivo(reservado)  # ya terminó: la llamada corrió en él


def test_otro_orden_en_sys_path_la_descarta(aislamiento, monkeypatch):
    assert aislamiento.precalentar_trabajador(("json",))
    reservado = aislamiento._RESERVA["process"].pid
    monkeypatch.setattr(sys, "path", [sys.path[1], sys.path[0], *sys.path[2:]])

    r = aislamiento.ejecutar_aislado("sonda_esc9", "pid", {}, 30)
    assert int(r["stdout"]) != reservado
