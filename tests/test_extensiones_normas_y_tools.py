"""J3, J2 y J5 (ADR-0005): normas propias, endurecimientos, grupos y alias como datos.

Ver `vault/kernel/extensiones_normas.py` y `vault/kernel/extensiones_tools.py`.
"""

import pytest
import yaml

from vault.kernel import extensiones_normas as en
from vault.kernel import extensiones_tools as et

CATALOGO = {"AP-09": "medium", "AP-16": "high", "AP-50": "critical"}
TOOLS = {"vault_write", "vault_append", "vault_search"}


def _normas(texto: str):
    return en.validar(yaml.safe_load(texto), CATALOGO)


BASE = """version: 1
normas:
  - id: EXT-NR-01
    nombre: Toda decisión tiene dueño
    porque: el equipo pide un dueño por ADR
    severidad: high
    guard: campo_obligatorio
    campo: owner
    tipo: adr
  - id: EXT-NR-02
    nombre: Conocimiento con Contexto
    porque: sin contexto la nota no se entiende
    severidad: low
    guard: encabezado_obligatorio
    encabezado: Contexto
    seccion: 07_Knowledge
  - id: EXT-NR-03
    nombre: Actas en reuniones
    porque: las actas viven juntas
    severidad: medium
    guard: nombre_fuera_de_seccion
    palabras: [acta]
    seccion: 04_Sessions
endurecer:
  - norma: AP-09
    severidad: high
    porque: un runbook perdido nos costó un incidente
"""


# --- J3: normas propias ------------------------------------------------------

def test_un_fichero_valido_se_carga_entero():
    ext = _normas(BASE)
    assert [n["id"] for n in ext["normas"]] == ["EXT-NR-01", "EXT-NR-02", "EXT-NR-03"]
    assert en.severidades_endurecidas(ext["endurecer"]) == {"AP-09": "high"}


def test_campo_obligatorio_solo_en_su_tipo():
    normas = _normas(BASE)["normas"]
    malos = en.incumplimientos(normas, "03_Decisions/adr-1.md", {"type": "adr"}, "")
    assert [m["code"] for m in malos] == ["EXT-NR-01"]
    assert malos[0]["severity"] == "high" and malos[0]["origin"] == "extension"
    assert en.incumplimientos(normas, "03_Decisions/adr-1.md",
                              {"type": "adr", "owner": "ana"}, "") == []
    assert en.incumplimientos(normas, "01_Projects/x.md", {"type": "project"}, "") == []


def test_encabezado_obligatorio_lee_el_cuerpo():
    normas = _normas(BASE)["normas"]
    assert [m["code"] for m in en.incumplimientos(
        normas, "07_Knowledge/a.md", {}, "# Título\n\nTexto")] == ["EXT-NR-02"]
    assert en.incumplimientos(normas, "07_Knowledge/a.md", {}, "## contexto ##\nx") == []


def test_nombre_fuera_de_seccion():
    normas = _normas(BASE)["normas"]
    assert [m["code"] for m in en.incumplimientos(
        normas, "01_Projects/acta-lunes.md", {}, "")] == ["EXT-NR-03"]
    assert en.incumplimientos(normas, "04_Sessions/acta-lunes.md", {}, "") == []


@pytest.mark.parametrize("cambio, mensaje", [
    ("guard: campo_obligatorio", "guard"),  # guard fuera de la lista cerrada
    ("id: AP-16", "estándar"),              # no puede usar un código del estándar
    ("id: NR-01", "EXT-"),
    ("severidad: altísima", "severidad"),
])
def test_normas_invalidas(cambio, mensaje):
    texto = BASE
    if cambio.startswith("guard"):
        texto = texto.replace("guard: campo_obligatorio", "guard: python_arbitrario", 1)
    elif cambio.startswith("id"):
        texto = texto.replace("id: EXT-NR-01", cambio, 1)
    else:
        texto = texto.replace("severidad: high", cambio, 1)
    with pytest.raises(en.ExtensionInvalida, match=mensaje):
        _normas(texto)


def test_clave_desconocida_y_parametro_que_falta():
    with pytest.raises(en.ExtensionInvalida, match="desconocidas"):
        _normas(BASE.replace("    campo: owner\n", "    campo: owner\n    codigo: x\n", 1))
    with pytest.raises(en.ExtensionInvalida, match="campo"):
        _normas(BASE.replace("    campo: owner\n", "", 1))


def test_id_repetido():
    with pytest.raises(en.ExtensionInvalida, match="repetido"):
        _normas(BASE.replace("EXT-NR-02", "EXT-NR-01"))


# --- J2: endurecer sí, relajar no --------------------------------------------

@pytest.mark.parametrize("norma, sev", [("AP-09", "medium"), ("AP-09", "low"),
                                         ("AP-50", "high")])
def test_un_endurecimiento_no_puede_bajar_ni_igualar(norma, sev):
    texto = BASE.replace("norma: AP-09\n    severidad: high",
                         f"norma: {norma}\n    severidad: {sev}")
    with pytest.raises(en.ExtensionInvalida, match="solo puede subirla"):
        _normas(texto)


def test_no_se_endurece_una_norma_que_no_existe():
    with pytest.raises(en.ExtensionInvalida, match="no es una norma"):
        _normas(BASE.replace("norma: AP-09", "norma: AP-999"))


def test_sin_fichero_no_hay_extension(tmp_path):
    assert en.cargar(tmp_path, CATALOGO) == {"normas": [], "endurecer": []}


def test_yaml_roto_es_invalido(tmp_path):
    ruta = tmp_path / en.RUTA
    ruta.parent.mkdir(parents=True)
    ruta.write_text("version: [1\n", encoding="utf-8")
    with pytest.raises(en.ExtensionInvalida, match="YAML"):
        en.cargar(tmp_path, CATALOGO)


# --- J5: grupos y alias --------------------------------------------------------

TOOLS_YAML = """version: 1
grupos:
  - nombre: diario
    tools: [vault_write, vault_append]
alias:
  - alias: nota
    tool: vault_write
"""


def test_grupos_y_alias_validos():
    ext = et.validar(yaml.safe_load(TOOLS_YAML), TOOLS)
    assert ext == {"grupos": {"diario": ["vault_write", "vault_append"]},
                   "alias": {"nota": "vault_write"}}


@pytest.mark.parametrize("cambio, mensaje", [
    (("tools: [vault_write, vault_append]", "tools: [vault_borrar_todo]"), "no existen"),
    (("alias: nota", "alias: vault_search"), "tapa una tool"),
    (("tool: vault_write", "tool: vault_x"), "no existe"),
    (("nombre: diario", "nombre: Diario Mío"), "nombre inválido"),
])
def test_tools_invalidas(cambio, mensaje):
    with pytest.raises(et.ExtensionInvalida, match=mensaje):
        et.validar(yaml.safe_load(TOOLS_YAML.replace(*cambio)), TOOLS)


def test_tools_sin_fichero(tmp_path):
    assert et.cargar(tmp_path, TOOLS) == {"grupos": {}, "alias": {}}


# --- Integración: `vault_norms_scan` y la CLI ----------------------------------

@pytest.fixture
def baul(tmp_path):
    import vault_io
    raiz = tmp_path / "v"
    for s in ("00_System/extensiones", "03_Decisions", "07_Knowledge"):
        (raiz / s).mkdir(parents=True)
    previo = vault_io.get_vault_root()
    vault_io.set_vault_root(raiz)
    yield raiz
    vault_io.set_vault_root(previo)


def _scan(rel):
    import vault_norms
    return vault_norms.vault_norms_scan(rel)


def test_scan_suma_normas_propias_y_endurece(baul):
    (baul / en.RUTA).write_text(BASE, encoding="utf-8")
    (baul / "07_Knowledge/runbook-caida.md").write_text(
        "---\ntitle: x\n---\n# Pasos\nuno\ndos\ntres\n", encoding="utf-8")
    scan = _scan("07_Knowledge/runbook-caida.md")
    por_codigo = {n["code"]: n for n in scan["applicable_norms"]}
    assert por_codigo["AP-09"]["severity"] == "high"          # J2: endurecida
    assert por_codigo["AP-09"]["hardened_from"] == "medium"
    assert por_codigo["EXT-NR-02"]["origin"] == "extension"    # J3: propia
    assert por_codigo["AP-16"]["severity"]                     # todas llevan severidad
    assert "extension_invalid" not in scan


def test_scan_informa_extension_invalida_sin_ocultar_el_resto(baul):
    (baul / en.RUTA).write_text(BASE.replace("severidad: high\n    porque: un",
                                             "severidad: low\n    porque: un"),
                                encoding="utf-8")
    (baul / "07_Knowledge/n.md").write_text("---\ntitle: x\n---\nuno\n", encoding="utf-8")
    scan = _scan("07_Knowledge/n.md")
    assert scan["extension_invalid"] is True and "J2" in scan["extension_error"]
    assert any(n["code"] == "AP-16" for n in scan["applicable_norms"])


def test_cli_resuelve_alias_y_muestra_grupos(baul, capsys):
    import argparse
    import json
    from cli import vault_cli
    (baul / et.RUTA).write_text(TOOLS_YAML, encoding="utf-8")
    ops, codigo, error = vault_cli._load_operations(
        argparse.Namespace(file=None, op=["nota title=x", "vault_search query=y"]))
    assert error is None
    assert [o.tool for o in ops] == ["vault_write", "vault_search"]
    assert vault_cli.cmd_groups(argparse.Namespace(pretty=False)) == 0
    salida = json.loads(capsys.readouterr().out)
    assert salida["vault_groups"] == {"diario": ["vault_write", "vault_append"]}
    assert salida["aliases"] == {"nota": "vault_write"}


def test_cli_informa_tools_yaml_invalido(baul, capsys):
    import argparse
    import json
    from cli import vault_cli
    (baul / et.RUTA).write_text(TOOLS_YAML.replace("alias: nota", "alias: write"),
                                encoding="utf-8")
    assert vault_cli.cmd_groups(argparse.Namespace(pretty=False)) == 0
    salida = json.loads(capsys.readouterr().out)
    assert salida["extension_invalid"] is True and "tapa" in salida["extension_error"]
