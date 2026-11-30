"""AP-40 — el contrato publicado es el que la CLI acepta.

El defecto que estos tests cierran no era una tool mal documentada: era la mitad
del catálogo MCP publicando flags que su argparse rechaza. Pasó inadvertido
durante versiones porque el guard de sincronía comparaba el JSON contra el
Python — y las dos copias contenían la misma equivocación.
"""

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"

import vault_mcp_catalog as cat  # noqa: E402
import vault_norms  # noqa: E402


# ── Extracción desde argparse ────────────────────────────────────────────────

import vault_grafo_import as gi  # noqa: E402

def test_argparse_params_lee_los_flags_reales_de_un_script():
    params = cat.argparse_params("vault_impact.py")
    assert "changed" in params, "el flag que la CLI sí acepta"
    assert "path" not in params, "el param fantasma que el catálogo publicaba"


def test_los_tipos_salen_de_la_accion_de_argparse():
    params = cat.argparse_params("vault_tags.py")
    assert params["audit"]["type"] == "boolean"      # store_true
    assert params["rename"]["type"] == "array"       # nargs
    assert params["suggest"]["type"] == "string"


def test_un_script_inexistente_no_revienta():
    assert cat.argparse_params("no-existe-jamas.py") == {}
    assert cat.argparse_params("") == {}


def test_los_posicionales_no_se_publican():
    """El servidor MCP compone `--<param>`: un posicional publicado así falla.

    `vault_query_parse` dejó de servir de ejemplo en v40.16 — la pregunta pasó
    a tener **también** forma nombrada, que es lo que la hacía alcanzable por
    MCP. La propiedad sigue siendo la misma y se prueba donde aún se ve: lo que
    `argparse_params` devuelve son flags largos, nunca posicionales.
    """
    params = cat.argparse_params("vault_read.py")
    assert params and all(not p.startswith("-") for p in params)
    assert "note" not in params  # el posicional, si lo hubiera, no se publica


def test_un_posicional_obligatorio_es_una_entrada_inalcanzable():
    """La medida que cerró el caso de la capacidad consulta -> contexto."""
    assert cat.posicionales_obligatorios("vault_query_parse.py") == []


# ── Reconciliación ───────────────────────────────────────────────────────────

def test_reconciled_params_conserva_la_descripcion_escrita_a_mano():
    py = cat.TOOLS_CATALOG["vault_tags"]
    escrita = py["params"]["audit"]["description"]
    assert cat.reconciled_params(py)["audit"]["description"] == escrita


def test_reconciled_params_descarta_lo_que_la_cli_rechaza():
    for nombre, py in cat.TOOLS_CATALOG.items():
        reales = cat.argparse_params(py.get("script", ""))
        if not reales:
            continue
        sobran = [p for p in cat.reconciled_params(py) if p not in reales]
        assert not sobran, f"{nombre} publicaría {sobran}"


def test_sin_argparse_legible_se_publica_lo_declarado():
    """Una tool archivada o sin script no pierde su contrato documentado."""
    falsa = {"script": "", "params": {"x": {"type": "string", "description": "d"}}}
    assert cat.reconciled_params(falsa) == falsa["params"]


# ── El guard ─────────────────────────────────────────────────────────────────

def test_check_params_esta_en_verde_sobre_el_json_real():
    r = cat.check_params()
    assert r["ok"], r["problems"]
    assert r["tools_checked"] > 50, "el guard tiene que estar mirando casi todo"


def test_check_params_falla_cuando_alguien_publica_un_flag_inventado(tmp_path):
    """La prueba activa del guard: si no falla aquí, no protege nada."""
    real = json.loads(
        (ROOT / "mcp" / "nodejs" / "tools-catalog.json").read_text(encoding="utf-8")
    )
    tools = real.get("tools", real)
    tools["vault_tags"]["inputSchema"]["properties"]["flag-inventado"] = {"type": "string"}
    roto = tmp_path / "tools-catalog.json"
    roto.write_text(json.dumps(real), encoding="utf-8")

    r = cat.check_params(str(roto))
    assert not r["ok"]
    assert any(p["tool"] == "vault_tags" for p in r["problems"])


def test_reconciled_params_no_sustituye_los_choices_de_la_cli():
    """AP-40 en los valores: `vault_fix_brackets` publicaba `nested`."""
    publicados = cat.reconciled_params(cat.TOOLS_CATALOG["vault_fix_brackets"])
    reales = cat.argparse_params("vault_fix_brackets.py")
    assert publicados["only"]["validators"] == reales["only"]["validators"]
    assert "nested_open" in reales["only"]["validators"][0]


def test_check_params_falla_con_un_valor_de_enum_que_la_cli_rechaza(tmp_path):
    real = json.loads(
        (ROOT / "mcp" / "nodejs" / "tools-catalog.json").read_text(encoding="utf-8")
    )
    tools = real.get("tools", real)
    only = tools["vault_fix_brackets"]["inputSchema"]["properties"]["only"]
    # `--only` es repetible: se publica como array y el enum vive en `items`.
    # Inyectarlo arriba dejaba el test en verde contra un esquema que ya no existe.
    (only["items"] if only.get("type") == "array" else only)["enum"] = ["empty", "nested"]
    roto = tmp_path / "tools-catalog.json"
    roto.write_text(json.dumps(real), encoding="utf-8")

    r = cat.check_params(str(roto))
    assert not r["ok"]
    assert [p for p in r["problems"]
            if p["tool"] == "vault_fix_brackets" and "nested" in p["problem"]]


def test_check_params_reporta_el_json_ausente(tmp_path):
    r = cat.check_params(str(tmp_path / "no-esta.json"))
    assert not r["ok"]


def test_la_cli_mide_el_json_que_se_le_senala(tmp_path):
    """`--check-params --json X` mide X, no el catálogo del repo (AP-44).

    Hasta v40.34 la CLI no pasaba `--json` a `check_params`: con un catálogo
    roto señalado devolvía verde, porque medía otro.
    """
    import os
    import subprocess

    real = json.loads(
        (ROOT / "mcp" / "nodejs" / "tools-catalog.json").read_text(encoding="utf-8")
    )
    tools = real.get("tools", real)
    tools["vault_tags"]["inputSchema"]["properties"]["flag-inventado"] = {"type": "string"}
    roto = tmp_path / "tools-catalog.json"
    roto.write_text(json.dumps(real), encoding="utf-8")

    p = subprocess.run(
        [sys.executable, str(SCRIPTS / "vault_mcp_catalog.py"), "--check-params",
         "--json", str(roto)],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
        env=dict(os.environ, PYTHONIOENCODING="utf-8"), timeout=120,
    )
    r = json.loads(p.stdout)
    assert p.returncode == 1, r
    assert Path(r["json_path"]) == roto
    assert any(x["tool"] == "vault_tags" for x in r["problems"])


# ── La norma existe y tiene enforcement real ─────────────────────────────────

def test_ap40_esta_en_el_catalogo_con_enforcement_real():
    norma = next((n for n in vault_norms.NORM_CATALOG if n["code"] == "AP-40"), None)
    assert norma is not None
    assert norma["enforcement"] in ("guard", "audit", "guard+audit", "recommended")
    assert "vault_mcp_catalog" in norma["tools_detecting"]


def test_el_audit_de_normas_conoce_ap40():
    """Las dos mitades, cada una en su fichero (v40.26).

    Hasta el corte de `vault_norms` las dos afirmaciones se comprobaban sobre
    el mismo texto, y bastaba con que la cadena apareciera en alguna parte de
    las 5.158 líneas. Ahora se comprueban por separado y eso es más fuerte, no
    menos: la norma tiene que estar **declarada** en el catálogo y
    **verificada** en el motor. Leer los dos ficheros concatenados habría
    dejado pasar el caso en que AP-40 se declara y nadie la mide.
    """
    # Desde m185 (deuda #10) la entrada vive en `normas/AP-40/` y el fuente
    # del catálogo solo dice `_desde_paquete("AP-40")`: buscar la cadena ahí
    # seguiría pasando sin que nada la declarase. Declarada es servida.
    import vault_norms_catalog

    assert vault_norms_catalog.norma_por_codigo("AP-40")["code"] == "AP-40"

    # DEC-02 (ruta B): la composición de AP-40 se declara en el PUERTO del
    # núcleo —dato, no símbolo— y la fachada lo consume como proceso. Que el
    # nombre del dueño ya NO aparezca en `vault_norms` es exactamente lo que
    # elimina el cruce `gobernanza -> meta_toolkit`; se comprueban las dos
    # mitades por separado para que declarar sin medir siga siendo imposible.
    puerto = gi.codigo_de(
        SCRIPTS.parent / "vault" / "kernel" / "controles.py"
    ).read_text(encoding="utf-8")
    assert '"AP-40"' in puerto
    assert "vault_mcp_catalog" in puerto and "--check-params" in puerto
    motor = gi.codigo_de(SCRIPTS / "vault_norms.py").read_text(encoding="utf-8")
    assert "from vault.kernel import controles" in motor
    assert "check_params" not in motor, (
        "la fachada no puede volver a nombrar al dueño: es el cruce que se cerró")


def test_el_schema_json_se_deriva_no_se_copia():
    """Si alguien vuelve a construir el schema desde `params` sin conciliar,
    la divergencia regresa entera y en silencio."""
    fuente = gi.codigo_de(SCRIPTS / "vault_mcp_catalog.py").read_text(encoding="utf-8")
    assert "reconciled_params(py_tool)" in fuente


def test_ap40_ningun_param_del_registro_es_un_flag_que_no_existe():
    """El registro no afirma un contrato que la CLI no tiene (v41.9).

    `reconciled_params` descarta en silencio lo que no es flag, así que el MCP
    no lo veía; el registro sí lo afirmaba, con validadores que contradecían
    al código —`probability: low|medium|high` frente a `--likelihood 1..5`—.
    """
    assert cat.params_huerfanos() == {}


def test_ap40_un_param_inventado_en_el_registro_rompe_check_sync():
    falso = {"vault_ai_decision": {**cat.TOOLS_CATALOG["vault_ai_decision"],
                                   "params": {"decision": {"description": "x"}}}}
    assert cat.params_huerfanos(falso) == {"vault_ai_decision": ["decision"]}
