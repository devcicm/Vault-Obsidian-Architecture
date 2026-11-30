"""Cierre de los hallazgos P3 de la revisión adversarial del 2026-11-30.

Cada caso fija un defecto reproducido para que no vuelva: D-H8 (pid vivo sin
permiso), S-P3-1 (`--baseline` como oráculo de lectura), T-P3-6 (salida MCP
sin tope), T-P3-8 (`action="append"` aplanado), P-5 (modo CLI distinto del
catálogo), G-5 (dependencia «declarada» por subcadena), G-6 (`//` dentro de
un literal), M-P3-6 (título que inyecta wikilinks o `#` en el H1) y M-P3-7
(BOM inicial tomado por veneno).
"""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
SERVIDOR = RAIZ / "mcp" / "nodejs" / "vault-mcp-server.mjs"


# ── D-H8 ─────────────────────────────────────────────────────────────────────

def test_pid_vivo_distingue_propio_de_inexistente():
    from vault.kernel.escritura import _pid_vivo

    assert _pid_vivo(os.getpid()) is True
    assert _pid_vivo(2**22 + 12345) is False


@pytest.mark.skipif(sys.platform != "win32", reason="ERROR_ACCESS_DENIED es de la API de Windows")
def test_pid_de_sistema_sin_permiso_cuenta_como_vivo():
    from vault.kernel.escritura import _pid_vivo

    # PID 4 (System) existe siempre y OpenProcess lo niega: no es un lock huérfano.
    assert _pid_vivo(4) is True


# ── S-P3-1 ───────────────────────────────────────────────────────────────────

def test_baseline_fuera_del_vault_y_del_cwd_se_rechaza(tmp_path, monkeypatch, capsys):
    from vault.ciclo_de_vida import sanacion

    vault = tmp_path / "vault"
    trabajo = tmp_path / "trabajo"
    fuera = tmp_path / "fuera"
    for d in (vault, trabajo, fuera):
        d.mkdir()
    secreto = fuera / "secreto.json"
    secreto.write_text(json.dumps({"phases": []}), encoding="utf-8")
    monkeypatch.chdir(trabajo)
    monkeypatch.setattr(sanacion.vault_io, "get_vault_root", lambda: vault)
    monkeypatch.setattr(sanacion, "plan_de_sanacion", lambda *a, **k: {"phases": []})
    monkeypatch.setattr(sys, "argv", ["vault_sanacion", "--baseline", str(secreto)])

    assert sanacion.main() == 1
    salida = json.loads(capsys.readouterr().out)
    assert salida["ok"] is False and salida["error_code"] == "INVALID_PATH"


# ── T-P3-8 / P-5 (catálogo y CLI) ────────────────────────────────────────────

def _catalogo():
    return json.loads((RAIZ / "mcp" / "nodejs" / "tools-catalog.json").read_text(encoding="utf-8"))


def test_un_append_se_publica_como_array_repetible():
    prop = _catalogo()["tools"]["vault_write"]["inputSchema"]["properties"]["version-pinned"]
    assert prop["type"] == "array" and prop["x-repetible"] is True, prop


def test_la_cli_repite_el_flag_de_un_append():
    from cli.runner import build_argv
    from cli.scheduler import Operation

    argv = build_argv(Operation("vault_write", {"version-pinned": ["a@1", "b@2"]}))
    assert "--version-pinned=a@1" in argv and "--version-pinned=b@2" in argv, argv


def test_el_modo_de_la_cli_es_el_del_catalogo():
    from cli import registry
    from vault_mcp_catalog import TOOLS_CATALOG, access_mode

    reg = registry.load_registry()
    for nombre, entrada in TOOLS_CATALOG.items():
        if nombre not in reg:
            continue
        esperado = "read" if access_mode(nombre, entrada) == "read" else "write"
        assert reg[nombre].mode == esperado, nombre


# ── T-P3-6 / T-P3-8 (servidor MCP) ───────────────────────────────────────────

def _node(expr: str):
    script = f"import({json.dumps(SERVIDOR.as_uri())}).then(m => process.stdout.write(JSON.stringify({expr})))"
    salida = subprocess.run(
        ["node", "--input-type=module", "-e", script],
        capture_output=True, text=True, encoding="utf-8", timeout=60, check=True,
    ).stdout
    return json.loads(salida)


@pytest.mark.skipif(shutil.which("node") is None, reason="sin node no hay servidor MCP que medir")
def test_mcp_repite_el_flag_y_declara_tope_de_salida():
    esquema = {"properties": {
        "pin": {"type": "array", "x-repetible": True},
        "tags": {"type": "array"},
    }}
    argv, tope = _node(
        f"[m.argumentosACli({{pin: ['a', 'b'], tags: ['x', 'y']}}, {json.dumps(esquema)}),"
        " m.TOPE_SALIDA_TOOL_CHARS]"
    )
    assert argv == ["--pin=a", "--pin=b", "--tags", "x", "y"]
    assert isinstance(tope, int) and tope > 0


def test_el_runner_mcp_corta_la_salida_y_lo_declara():
    fuente = SERVIDOR.read_text(encoding="utf-8")
    assert "TOOL_SALIDA_EXCESIVA" in fuente and "proc.kill()" in fuente


# ── G-5 ──────────────────────────────────────────────────────────────────────

def test_dependencias_se_leen_de_project_dependencies(tmp_path, monkeypatch):
    import vault_produccion as vp

    (tmp_path / "pyproject.toml").write_text(
        '[project]\nname = "x"\ndependencies = []\n\n'
        '[project.optional-dependencies]\nyaml = ["PyYAML>=6"]\n# PyYAML en un comentario\n',
        encoding="utf-8",
    )
    monkeypatch.setattr(vp, "RAIZ", tmp_path)
    assert vp._dependencias_runtime() == set()


def test_import_yaml_se_detecta_por_ast(tmp_path):
    import vault_produccion as vp

    casos = {
        "alias.py": ("import yaml as y\n", True),
        "desde.py": ("from yaml import safe_load\n", True),
        "en_funcion.py": ("def f():\n    import yaml\n", True),
        "opcional.py": ("try:\n    import yaml\nexcept ImportError:\n    yaml = None\n", False),
        "texto.py": ('X = "import yaml"\n', False),
    }
    for nombre, (codigo, esperado) in casos.items():
        ruta = tmp_path / nombre
        ruta.write_text(codigo, encoding="utf-8")
        assert vp._importa_yaml_sin_reserva(ruta) is esperado, nombre


# ── G-6 ──────────────────────────────────────────────────────────────────────

def test_un_literal_con_doble_barra_no_esconde_un_catch(tmp_path):
    import vault_blame_audit as vba

    (tmp_path / "a.mjs").write_text(
        'const u = "http://x"; try { f(); } catch (e) {}\n', encoding="utf-8")
    (tmp_path / "b.mjs").write_text("// try { f(); } catch (e) {}\n", encoding="utf-8")
    hallados = {h["file"] for h in vba.catch_silenciosos_js(tmp_path)}
    assert hallados == {"a.mjs"}


# ── M-P3-6 ───────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("titulo,h1", [
    ("[[Otra]] nota", r"# \[\[Otra\]\] nota"),
    ("# Raro", r"# \# Raro"),
    ("Notas #", r"# Notas \#"),
    ("C#", "# C#"),
    ("Normal", "# Normal"),
])
def test_el_titulo_no_inyecta_enlaces_ni_encabezados(titulo, h1):
    from vault.kernel.contenido import con_titulo

    assert con_titulo(titulo, "cuerpo").splitlines()[0] == h1


# ── M-P3-7 ───────────────────────────────────────────────────────────────────

def _invisibles(texto):
    from vault.kernel.safety import scan_content

    return [f for f in scan_content(texto) if "INVISIBLE" in str(f.code)]


def test_bom_inicial_no_es_veneno_pero_en_medio_si():
    assert _invisibles("﻿# Nota\n\ntexto normal\n") == []
    assert _invisibles("# Nota\n\ntexto﻿escondido\n") != []


def test_index_md_sale_del_ranking_de_usuario_y_se_cuenta():
    import vault_search as vs

    filtro = vs._FiltroDeHistoria(activo=False, excluir_sistema=True)
    assert filtro.excluye({"path": "99_Index/index.md"}, {}) is True
    assert filtro.excluidas == {"99_Index/index.md": "structural_index"}
    # Con --incluir-historico (sin exclusión de sistema) vuelve.
    assert vs._FiltroDeHistoria(activo=False, excluir_sistema=False).excluye(
        {"path": "99_Index/index.md"}, {}) is False
