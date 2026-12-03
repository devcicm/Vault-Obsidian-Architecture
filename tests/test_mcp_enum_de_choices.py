"""Todo `choices=` de la CLI llega al esquema MCP como `enum` (AP-48).

Medido el 2026-10-04: de los 50 `choices=` de las tools del catálogo, solo
los 15 escritos como lista literal salían en `tools-catalog.json`. Los otros
35 —`CATEGORIES`, `list(TYPE_FOLDERS.keys())`, `_opciones("severidad")`—
se publicaban como `string` libre, así que un cliente que validaba contra el
esquema mandaba cualquier valor y solo se enteraba por el exit 2 de argparse.
"""

import ast
import json
import re
from pathlib import Path

import pytest
from apoyo import correr_tool

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"

from vault_mcp_catalog import TOOLS_CATALOG, enum_publicado  # noqa: E402

PUBLICADO = json.loads(
    (ROOT / "mcp" / "nodejs" / "tools-catalog.json").read_text(encoding="utf-8")
)["tools"]

import vault_grafo_import as gi  # noqa: E402


def _sitios_con_choices():
    for nombre, tool in sorted(TOOLS_CATALOG.items()):
        script = tool.get("script")
        if nombre not in PUBLICADO or not script or not (SCRIPTS / script).is_file():
            continue
        arbol = ast.parse(gi.codigo_de(SCRIPTS / script).read_text(encoding="utf-8"))
        for nodo in ast.walk(arbol):
            if not (isinstance(nodo, ast.Call) and getattr(nodo.func, "attr", "") == "add_argument"):
                continue
            largos = [a.value for a in nodo.args
                      if isinstance(a, ast.Constant) and str(a.value).startswith("--")]
            if largos and any(k.arg == "choices" for k in nodo.keywords):
                yield nombre, script, largos[0]


SITIOS = list(_sitios_con_choices())


def test_hay_choices_no_literales_que_medir():
    # Sin esto el test de abajo pasaría vacío si el recorrido dejara de verlos.
    assert len(SITIOS) >= 40, len(SITIOS)


@pytest.mark.parametrize("nombre,script,flag", SITIOS)
def test_cada_choices_se_publica_como_enum(nombre, script, flag):
    prop = PUBLICADO[nombre]["inputSchema"]["properties"].get(flag[2:])
    assert prop is not None, (nombre, flag)
    assert enum_publicado(prop), (nombre, flag, prop)
    # E-28: `choices=["", *TIPOS_BANDERA]` salía como `enum: [""]`; un enum
    # que solo admite la cadena vacía no es un vocabulario publicado.
    valores = prop.get("enum") or (prop.get("items") or {}).get("enum") or []
    assert [v for v in valores if str(v) != ""], (nombre, flag, prop)


@pytest.mark.parametrize("nombre,script,flag", [
    ("vault_knowledge_save", "vault_knowledge_save.py", "--category"),
    ("vault_log_error", "vault_log_error.py", "--type"),
    ("vault_bug_save", "vault_bug_save.py", "--severity"),
    ("vault_risk_save", "vault_risk_save.py", "--impact"),  # entero: se le da 9
    ("vault_ai_decision", "vault_ai_decision.py", "--decision_type"),
    ("vault_requirement_save", "vault_requirement_save.py", "--priority"),
    ("vault_ronda", "vault_ronda.py", "--kind"),  # E-28: lista con *desempaquetado
])
def test_el_enum_es_lo_que_argparse_acepta(nombre, script, flag):
    """Criterio del consumidor (AP-44): no la expresión evaluada por el
    catálogo, sino la lista que argparse enseña al rechazar un valor."""
    r = correr_tool(script, flag, "9" if flag == "--impact" else "__no_vale__",
                    timeout=120)
    m = re.search(r"choose from (.+?)\)", r.stdout + r.stderr)
    assert m, (r.stdout[-300:], r.stderr[-300:])
    # Python 3.14 los cita y las anteriores no: se normalizan las dos formas.
    aceptados = [v.strip().strip("'") for v in m.group(1).split(",")]
    publicado = PUBLICADO[nombre]["inputSchema"]["properties"][flag[2:]]["enum"]
    assert [str(v) for v in publicado] == aceptados


def test_el_enum_de_un_entero_son_enteros():
    """`vault_risk_save --impact` publicaba `low..critical` sobre un `integer`
    que la CLI acepta como 1-5: ningún valor válido cumplía el esquema."""
    props = PUBLICADO["vault_risk_save"]["inputSchema"]["properties"]
    for flag in ("likelihood", "impact"):
        assert props[flag]["type"] == "integer"
        assert props[flag]["enum"] == [1, 2, 3, 4, 5], props[flag]


#: Vocabularios que la función comparaba con `not in` y argparse no conocía:
#: el esquema MCP los publicaba como texto libre y el valor inválido llegaba
#: hasta la tool. Fuera quedan, con su motivo, los que no son un `not in` exacto:
#: `vault_code_module --language/--iso_type` normaliza con `lower()` (unos
#: `choices` rechazarían `Python`), y `vault_preferences --category` y
#: `vault_relation_add --entity_type` no rechazan nada fuera de la lista.
VALIDADOS_EN_LA_FUNCION = [
    ("vault_ai_decision", "decision_type"), ("vault_ai_decision", "impact_level"),
    ("vault_change_log", "action"), ("vault_code_relation", "relation_type"),
    ("vault_code_relation", "cardinality"), ("vault_diagram_save", "diagram_type"),
    ("vault_diagram_save", "category"), ("vault_flow_save", "type"),
    ("vault_infra_map", "location"), ("vault_infra_save", "type"),
    ("vault_infra_save", "location"), ("vault_pattern_save", "type"),
    ("vault_pattern_save", "status"), ("vault_qa_save", "type"),
    ("vault_relation_add", "relation_type"), ("vault_requirement_save", "type"),
    ("vault_requirement_save", "priority"), ("vault_requirement_save", "status"),
    ("vault_runbook_log", "outcome"), ("vault_runbook_save", "category"),
    ("vault_test_save", "test_type"), ("vault_test_save", "status"),
]


@pytest.mark.parametrize("nombre,param", VALIDADOS_EN_LA_FUNCION)
def test_el_vocabulario_validado_en_la_funcion_se_publica(nombre, param):
    prop = PUBLICADO[nombre]["inputSchema"]["properties"][param]
    assert enum_publicado(prop), (nombre, param, prop)


def test_el_enum_de_una_lista_acota_cada_elemento():
    """`vault_onboard --skip` fue el primer `nargs="+"` con `choices`, y el
    enum salió al nivel de la lista: un esquema que ningún valor cumple, porque
    nada es a la vez lista y `"07"`. En JSON Schema va en `items`."""
    listas = [(n, k, p) for n, t in PUBLICADO.items()
              for k, p in t["inputSchema"]["properties"].items() if p.get("type") == "array"]
    assert [(n, k) for n, k, p in listas if "enum" in p] == []
    skip = PUBLICADO["vault_onboard"]["inputSchema"]["properties"]["skip"]
    assert "07" in skip["items"]["enum"] and "07_Knowledge" not in skip["items"]["enum"]


def _flags_con_choices(script):
    arbol = ast.parse(gi.codigo_de(SCRIPTS / script).read_text(encoding="utf-8"))
    con = set()
    for nodo in ast.walk(arbol):
        if isinstance(nodo, ast.Call) and getattr(nodo.func, "attr", "") == "add_argument":
            if any(k.arg == "choices" for k in nodo.keywords):
                con.update(str(a.value)[2:].replace("-", "_") for a in nodo.args
                           if isinstance(a, ast.Constant) and str(a.value).startswith("--"))
    return con


def _enums_escritos_a_mano():
    for nombre, tool in sorted(TOOLS_CATALOG.items()):
        for param, spec in (tool.get("params") or {}).items():
            if any(str(v).startswith("enum:") for v in spec.get("validators") or []):
                yield nombre, tool["script"], param


ENUMS_A_MANO = list(_enums_escritos_a_mano())


def test_hay_enums_escritos_a_mano_que_medir():
    assert len(ENUMS_A_MANO) >= 10, len(ENUMS_A_MANO)


@pytest.mark.parametrize("nombre,script,param", ENUMS_A_MANO)
def test_un_enum_escrito_a_mano_lo_respalda_la_cli(nombre, script, param):
    """E-29 (F4): `vault_env_save --environment`, `vault_runbook_save --trigger`
    y `vault_code_module --language` publicaban por MCP un enum que la CLI no
    exige: el servidor rechazaba `production`, `Manual deploy` o `java`, que
    la CLI acepta. Un `enum:` del catálogo vale solo si argparse tiene
    `choices` para ese flag o la función valida ese vocabulario."""
    respaldado = (param.replace("-", "_") in _flags_con_choices(script)
                  or (nombre, param) in VALIDADOS_EN_LA_FUNCION)
    assert respaldado, (nombre, param)
