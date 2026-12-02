"""Revisión adversarial 2026-11-30 — transporte (T-P1-1, T-P1-2, T-P1-3).

- **T-P1-1:** los adaptadores de la wheel (`vault_toolkit/operations/`) llamaban
  a `wrap_main(main, nombre)` sin el `timeout=` del script: instalada, una tool
  de 3600 s caía al presupuesto de por defecto.
- **T-P1-2:** el MCP cortaba a los 120 s, por debajo del presupuesto de Python,
  y lo contaba como `Error("killed by signal")`, sin envelope ni `nextActions`.
- **T-P1-3:** la CLI reescribía `_`→`-` en todos los flags, y los declarados con
  guion bajo (`--diagram_type`, `--backup_name`…) no llegaban; `-x` como valor,
  `"true"` en un booleano y `--no-<flag>` tampoco.
"""

import ast
import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

import vault_distribution_sync as sync
from cli.registry import iter_fragments
from cli.runner import build_argv
from cli.scheduler import Operation

REPO_ROOT = Path(__file__).resolve().parent.parent
SERVER = REPO_ROOT / "mcp" / "nodejs" / "vault-mcp-server.mjs"


# --- T-P1-1 -----------------------------------------------------------------

def _timeout_de_wrap_main(fichero: Path) -> str | None:
    for nodo in ast.walk(ast.parse(fichero.read_text(encoding="utf-8"))):
        if isinstance(nodo, ast.Call) and getattr(nodo.func, "attr", getattr(nodo.func, "id", "")) == "wrap_main":
            for kw in nodo.keywords:
                if kw.arg == "timeout":
                    return ast.unparse(kw.value)
    return None


def test_cada_adaptador_lleva_el_timeout_de_su_script():
    esperados = sync.render()
    assert esperados, "no hay adaptadores distribuibles"
    con_timeout = 0
    for nombre, contenido in esperados.items():
        impl = contenido.split('import_toolkit_module(\n    "', 1)[1].split('"', 1)[0]
        del_script = sync.timeout_declarado(sync.SCRIPTS / f"{impl}.py")
        if del_script is None:
            assert "timeout=" not in contenido, nombre
            continue
        con_timeout += 1
        assert f"timeout={del_script}" in contenido, nombre
    assert con_timeout >= 7, "las tools que recorren el vault deberían declarar presupuesto"


def test_los_adaptadores_en_disco_estan_sincronizados():
    assert sync.sync(check=True) == 0, "corre `python scripts/vault_distribution_sync.py`"
    reindex = sync.OPERATIONS / "vault_reindex.py"
    assert _timeout_de_wrap_main(reindex) == "_errores.presupuesto_de_vault()"


def test_la_expresion_se_reescribe_contra_el_adaptador():
    expr = ast.parse("max(vault_errors.TOOL_TIMEOUT_SECONDS, presupuesto_de_vault(), LIMITE)", mode="eval")
    salida = ast.unparse(sync._DesdeImpl().visit(expr.body))
    assert salida == "_impl.max(_errores.TOOL_TIMEOUT_SECONDS, _errores.presupuesto_de_vault(), _impl.LIMITE)"


# --- T-P1-2 -----------------------------------------------------------------

def _bloque(fuente: str, cabecera: str) -> str:
    ini = fuente.index(cabecera)
    return fuente[ini:fuente.index("\n}\n", ini) + 3]


@pytest.fixture(scope="module")
def funciones_mcp(tmp_path_factory) -> Path:
    if shutil.which("node") is None:
        pytest.skip("node no está instalado")
    fuente = SERVER.read_text(encoding="utf-8")
    constantes = [ln for ln in fuente.splitlines()
                  if ln.startswith(("const PRESUPUESTO_DE_VAULT_S", "const MARGEN_TIMEOUT_MS"))]
    assert len(constantes) == 2
    modulo = "\n".join([
        'import { basename } from "node:path";',
        "const envDefault = () => 60;",
        *constantes,
        _bloque(fuente, "function toolTimeoutMs()"),
        _bloque(fuente, "function envelopeDeHijoMatado("),
        "const salida = { ms: toolTimeoutMs(),",
        '  env: envelopeDeHijoMatado("/x/scripts/vault_reindex.py", "SIGTERM", toolTimeoutMs()) };',
        "process.stdout.write(JSON.stringify(salida));",
    ])
    ruta = tmp_path_factory.mktemp("mcp") / "timeout.mjs"
    ruta.write_text(modulo, encoding="utf-8", newline="\n")
    return ruta


def _correr(ruta: Path, timeout_env: str | None) -> dict:
    env = {k: v for k, v in os.environ.items() if k != "VAULT_TOOL_TIMEOUT"}
    if timeout_env is not None:
        env["VAULT_TOOL_TIMEOUT"] = timeout_env
    r = subprocess.run(["node", str(ruta)], capture_output=True, text=True, encoding="utf-8",
                       errors="replace", env=env, timeout=60, check=True)
    return json.loads(r.stdout)


def test_el_limite_del_mcp_no_corta_antes_que_el_presupuesto_de_python(funciones_mcp):
    assert _correr(funciones_mcp, None)["ms"] > 3600 * 1000
    assert _correr(funciones_mcp, "30")["ms"] > 3600 * 1000
    assert _correr(funciones_mcp, "7200")["ms"] > 7200 * 1000


def test_el_hijo_matado_devuelve_un_envelope_tool_timeout(funciones_mcp):
    env = _correr(funciones_mcp, None)["env"]
    assert env["ok"] is False
    assert env["error_code"] == "TOOL_TIMEOUT"
    assert env["tool"] == "vault_reindex"
    assert env["args"]["signal"] == "SIGTERM"
    assert env["nextActions"], "sin siguiente paso el agente no sabe qué hacer"


def test_el_runner_ya_no_rechaza_con_killed_by_signal():
    fuente = SERVER.read_text(encoding="utf-8")
    assert "reject(new Error(`Python process killed by signal" not in fuente
    assert "resolve(envelopeDeHijoMatado(" in fuente


# --- T-P1-3 -----------------------------------------------------------------

def _con_guion_bajo():
    for f in iter_fragments():
        if f.runtime != "python" or not f.exists:
            continue
        for clave, decl in f.params.items():
            if "_" in clave and not clave.startswith("no-") and decl.get("type") == "string":
                yield f.name, clave


CASOS = sorted(_con_guion_bajo())


def test_hay_flags_con_guion_bajo_que_cubrir():
    assert len(CASOS) >= 20


@pytest.mark.parametrize(("tool", "clave"), CASOS)
def test_el_flag_con_guion_bajo_llega_tal_cual(tool, clave):
    argv = build_argv(Operation(tool=tool, args={clave: "valor"}))
    assert f"--{clave}=valor" in argv, argv


def test_la_clave_normalizada_encuentra_el_flag_con_guion():
    argv = build_argv(Operation(tool="vault_move", args={"to_folder": "07_Knowledge"}))
    assert "--to-folder=07_Knowledge" in argv


def test_un_valor_que_empieza_por_guion_no_se_lee_como_opcion():
    argv = build_argv(Operation(tool="vault_write", args={"title": "-x"}))
    assert "--title=-x" in argv


def test_true_en_texto_es_un_booleano():
    argv = build_argv(Operation(tool="vault_move", args={"dry_run": "true"}))
    assert "--dry-run" in argv
    assert not [a for a in argv if a.startswith("--dry-run=")]


def test_false_de_un_flag_negable_emite_no():
    argv = build_argv(Operation(tool="vault_migrate_docs", args={"dry_run": False}))
    assert "--no-dry_run" in argv
    argv = build_argv(Operation(tool="vault_move", args={"dry_run": "false"}))
    assert not [a for a in argv if "dry" in a]
