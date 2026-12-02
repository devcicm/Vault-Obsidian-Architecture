"""FLAG-002: una forma JSON alternativa da `ok` o un `error_code` declarado.

`--steps '[1, 2]'` o `--config 'null'` son JSON válido; antes caían en un
`AttributeError`/`TypeError` y el agente recibía UNEXPECTED_ERROR, que no le
dice qué corregir. Ahora las formas que la tool sabe leer se normalizan y el
resto se rechaza con INVALID_INPUT y un motivo.
"""

import json
from pathlib import Path

import pytest

from apoyo import correr_en_proceso, correr_tool
from vault.kernel.errores import ERROR_CATALOG
from test_caracterizacion_de_los_save import INVOCACIONES

FORMAS = ["null", "{}", "[1, 2]", '[{"a": 1}]', '["uno", "dos"]', '{"a": [1]}', "[null]"]
PARAMETROS = [
    ("vault_infra_save", "config"),
    ("vault_infra_save", "connections"),
    ("vault_privacy_save", "pii_categories"),
    ("vault_privacy_save", "data_subjects"),
    ("vault_privacy_save", "third_parties"),
    ("vault_test_save", "steps"),
]
#: Cualquier código del catálogo vale (p. ej. INVALID_DATA_SUBJECT) salvo UNEXPECTED_ERROR.
DECLARADOS = set(ERROR_CATALOG) - {"UNEXPECTED_ERROR"}


@pytest.fixture(scope="module")
def baul(tmp_path_factory):
    raiz = tmp_path_factory.mktemp("f2") / "v"
    raiz.mkdir()
    assert correr_tool("vault_init", vault=raiz).codigo == 0
    assert correr_tool("vault_project", "--add", "demo", vault=raiz).codigo == 0
    return raiz


def _sobre(salida: str) -> dict:
    for linea in reversed(salida.strip().splitlines() or [""]):
        try:
            return json.loads(linea)
        except ValueError:
            continue
    try:
        return json.loads(salida)
    except ValueError:
        return {}


@pytest.mark.parametrize("tool, param", PARAMETROS)
def test_ninguna_forma_alternativa_es_un_error_inesperado(baul, tool, param):
    for i, forma in enumerate(FORMAS):
        argv = list(INVOCACIONES[tool])
        for j, a in enumerate(argv):
            if a in ("--title", "--name"):
                argv[j + 1] = f"{argv[j + 1]} {param} {i}"
        r = correr_en_proceso(tool, *argv, f"--{param}", forma, vault=baul, agente="claude")
        sobre = _sobre(r.stdout)
        codigo = sobre.get("error_code")
        assert "Traceback" not in r.stderr, (tool, param, forma, r.stderr[-400:])
        if r.codigo == 0:
            continue
        assert codigo in DECLARADOS, (tool, param, forma, r.codigo, sobre)


@pytest.mark.parametrize("tool, param, forma, campo", [
    ("vault_test_save", "steps", '["abrir", "cerrar"]', "abrir"),
    ("vault_infra_save", "connections", '["app-backend"]', "app-backend"),
])
def test_una_lista_de_textos_se_normaliza(baul, tool, param, forma, campo):
    argv = list(INVOCACIONES[tool])
    for j, a in enumerate(argv):
        if a in ("--title", "--name"):
            argv[j + 1] = f"{argv[j + 1]} normalizada"
    r = correr_en_proceso(tool, *argv, f"--{param}", forma, vault=baul, agente="claude")
    sobre = _sobre(r.stdout)
    assert r.codigo == 0 and sobre.get("ok") is not False, sobre
    ruta = sobre.get("path") or sobre.get("file") or sobre.get("relative_path")
    assert ruta, sobre
    nota = Path(ruta) if Path(ruta).is_absolute() else baul / ruta
    assert campo in nota.read_text(encoding="utf-8")
