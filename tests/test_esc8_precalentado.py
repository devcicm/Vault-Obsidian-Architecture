"""ESC-8: el intérprete precalentado del servidor MCP no cambia ninguna salida.

Cada llamada de tool por MCP lanzaba un Python en frío y pagaba de nuevo el
arranque y los imports comunes (~250 ms de ~850 en `vault_search`). Ahora el
servidor tiene un intérprete de reserva con esos imports hechos y le entrega
la siguiente llamada. El contrato es que nada observable cambie: mismo
exit code, stdout y stderr que `python <script> <args>`; y cuando lo precargado
ya no vale para la llamada, la reserva no ejecuta nada y el servidor corre en frío.
"""

import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

import apoyo
from test_mcp_runner import SesionMCP

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = REPO_ROOT / "scripts"
WORKER = REPO_ROOT / "mcp" / "python" / "precalentado.py"
CATALOGO = REPO_ROOT / "mcp" / "nodejs" / "tools-catalog.json"


def _modulo_worker():
    spec = importlib.util.spec_from_file_location("precalentado_bajo_test", WORKER)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


def _entorno(vault: Path) -> dict:
    # El mismo que `correr_python` dará al hijo (PYTHONPATH incluido): la
    # petición lleva el entorno exacto con el que correría en frío.
    return apoyo._entorno_python(None, apoyo.entorno(vault, PYTHONUTF8="1"))


def _en_frio(script: str, argv: list, env: dict) -> subprocess.CompletedProcess:
    return apoyo.correr_python(SCRIPTS / script, *argv, env=env, cwd=SCRIPTS, modo="bytes", timeout=120)


def _precalentado(script: str, argv: list, env: dict) -> subprocess.CompletedProcess:
    # La reserva importa lo común y luego lee la petición: escribirla ya es
    # lo mismo que escribirla cuando termine, solo que sin esperar.
    peticion = json.dumps({"script": str(SCRIPTS / script), "argv": argv, "env": env})
    return apoyo.correr_python(WORKER, env=env, cwd=SCRIPTS, modo="bytes", timeout=120,
                               input=f"{peticion}\n".encode("utf-8"))


def test_la_precarga_no_incluye_tools_del_catalogo():
    """Precargar una tool ejecutaría dos veces su código de módulo."""
    tools = json.loads(CATALOGO.read_text(encoding="utf-8"))["tools"].values()
    stems = {Path(t["script"]).stem for t in tools if t.get("script")}
    assert stems.isdisjoint(_modulo_worker().PRECARGA)


@pytest.mark.parametrize("script, argv", [
    ("vault_read.py", ["--help"]),
    ("vault_read.py", ["--path", "no-existe.md"]),
    ("vault_search.py", ["--json"]),
    ("vault_write.py", ["--help"]),
    ("vault_list.py", ["--limit", "3"]),
])
def test_misma_salida_en_frio_y_precalentado(tmp_path, script, argv):
    env = _entorno(tmp_path)
    # La primera llamada deja su traza en `00_System/` y la segunda, fría o
    # caliente, ya ve esa carpeta (`vault_list`): se asienta antes de comparar.
    _en_frio(script, argv, env)
    frio = _en_frio(script, argv, env)
    caliente = _precalentado(script, argv, env)
    assert caliente.returncode != _modulo_worker().CODIGO_CADUCADO, caliente.stderr
    quitar_hora = lambda b: [l for l in b.decode("utf-8").splitlines() if '"timestamp"' not in l]  # noqa: E731
    assert (caliente.returncode, caliente.stderr) == (frio.returncode, frio.stderr)
    salida_frio = frio.stdout.decode("utf-8")
    salida_caliente = caliente.stdout.decode("utf-8")
    if salida_frio.lstrip().startswith("{"):
        a, b = json.loads(salida_frio), json.loads(salida_caliente)
        a.pop("timestamp", None)
        b.pop("timestamp", None)
        assert a == b
    else:
        assert quitar_hora(caliente.stdout) == quitar_hora(frio.stdout)


@pytest.mark.parametrize("script, motivo", [
    ("vault_que_no_existe.py", "no existe"),
    ("vault_io.py", "precargado"),
])
def test_lo_que_la_reserva_no_puede_correr_igual_lo_devuelve_sin_ejecutar(tmp_path, script, motivo):
    worker = _modulo_worker()
    r = _precalentado(script, [], _entorno(tmp_path))
    assert r.returncode == worker.CODIGO_CADUCADO
    assert worker.MARCA_CADUCADO in r.stderr.decode("utf-8")
    assert motivo in r.stderr.decode("utf-8")
    assert r.stdout == b""


def test_si_cambia_algo_que_la_precarga_leyo_caduca(tmp_path, monkeypatch):
    worker = _modulo_worker()
    # En la suite otro test pudo importar `vault_read` en este proceso; la
    # reserva real nunca lo tiene precargado.
    monkeypatch.delitem(sys.modules, "vault_read", raising=False)
    datos = tmp_path / "config.json"
    datos.write_text("{}", encoding="utf-8")
    foto = {
        "ajenos": [], "entorno_entero": None,
        "entorno": {"VAULT_ROOT": "A"},
        "datos": {str(datos): worker._huella(datos)},
        "fuentes": {},
    }
    peticion = {"script": str(SCRIPTS / "vault_read.py"), "env": {"VAULT_ROOT": "A"}}
    assert worker.motivo_de_caducidad(peticion, foto, str(SCRIPTS)) is None

    otra_raiz = {**peticion, "env": {"VAULT_ROOT": "B"}}
    assert "VAULT_ROOT" in worker.motivo_de_caducidad(otra_raiz, foto, str(SCRIPTS))

    datos.write_text('{"cambiado": true}', encoding="utf-8")
    assert "config.json" in worker.motivo_de_caducidad(peticion, foto, str(SCRIPTS))

    con_ajeno = {**foto, "datos": {}, "ajenos": ["vault de site-packages"]}
    assert "fuera del repo" in worker.motivo_de_caducidad(peticion, con_ajeno, str(SCRIPTS))


_SCRIPT_ESPIA = "\n".join([
    "import sys",
    "VERSION = {v}",
    "print(__name__, __file__, __cached__, __package__, __spec__, sys.argv[0] == __file__, VERSION)",
    "",
])


def test_lo_compilado_antes_corre_igual_que_run_path_y_caduca_si_cambia_el_fuente(tmp_path, monkeypatch, capsys):
    worker = _modulo_worker()
    monkeypatch.setattr(worker, "COMPILAR_ANTES", ("espia.py",))
    script = tmp_path / "espia.py"
    script.write_text(_SCRIPT_ESPIA.format(v=1), encoding="utf-8")
    ruta = str(script)
    monkeypatch.setattr(sys, "argv", [ruta])

    import runpy
    runpy.run_path(ruta, run_name="__main__")
    en_frio = capsys.readouterr().out

    compilados = worker.compilar_antes(str(tmp_path))
    assert set(compilados) == {ruta}
    original = runpy.run_path
    llamadas = []
    monkeypatch.setattr(runpy, "run_path", lambda *a, **k: (llamadas.append(a), original(*a, **k)))
    worker.ejecutar(ruta, compilados)
    assert capsys.readouterr().out == en_frio
    assert llamadas == []  # usó lo compilado

    # El fuente cambió después de compilarlo: corre el nuevo, no el viejo.
    script.write_text(_SCRIPT_ESPIA.format(v=2), encoding="utf-8")
    worker.ejecutar(ruta, compilados)
    assert capsys.readouterr().out.split()[-1] == "2"
    assert len(llamadas) == 1


def _respuestas(vault: Path, precalentado: str) -> list:
    sesion = SesionMCP(vault, env_extra={"VAULT_MCP_PRECALENTADO": precalentado})
    try:
        return [sesion.llamar("vault_read", {"path": "no-existe.md"}) for _ in range(3)]
    finally:
        sesion.cerrar()


def test_por_mcp_la_respuesta_no_depende_del_precalentado(tmp_path):
    """La 1.ª llamada va en frío y las siguientes a la reserva: todas iguales."""
    def sin_hora(r):
        texto = json.dumps(r.get("result", r), ensure_ascii=False, sort_keys=True)
        return re.sub(r'timestamp\\*"?: ?\\*"[^"\\]*', "timestamp", texto)

    con = [sin_hora(r) for r in _respuestas(tmp_path, "1")]
    sin = [sin_hora(r) for r in _respuestas(tmp_path, "0")]
    assert con == sin
    assert con[0] == con[1] == con[2]
