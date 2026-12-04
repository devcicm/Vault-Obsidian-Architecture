"""El hook `pre-commit` resuelve su Python: no depende de que exista `python`.

Invocaba `python` a secas. Debian y Ubuntu solo traen `python3`, y en Windows
`python3` puede ser el alias de la Store, que existe pero no ejecuta. Ahora
usa `$PYTHON` (el mismo contrato que `install.sh`), el venv activo, o el
primero de `python3`, `python` y `py -3` que de verdad arranca un 3.9+, y
fija su ruta absoluta en `$PY`.
"""

import os
import re
import shutil
import subprocess
import sys

import pytest

from apoyo import ROOT

HOOK = ROOT / ".githooks" / "pre-commit"

#: Un intérprete invocado a secas como comando (al inicio, tras `|`, `;`,
#: `&&`, `if`, `!` o `$(`), fuera de comentarios y de la función que resuelve.
_A_SECAS = re.compile(r"(?:^|[|;&(]\s*|\bif\s+!?\s*|!\s*)(?:python3?|py)(?:\s|$)")


def _lineas_de_codigo():
    dentro = False
    for n, linea in enumerate(HOOK.read_text(encoding="utf-8").splitlines(), 1):
        if linea.startswith(("ejecutable_de()", "resolver_python()")):
            dentro = True
        if not dentro and not linea.lstrip().startswith("#"):
            yield n, linea
        if dentro and linea == "}":
            dentro = False


def test_el_hook_no_invoca_un_interprete_fijo():
    fijos = [f"{n}: {linea.strip()}" for n, linea in _lineas_de_codigo() if _A_SECAS.search(linea)]
    detalle = "\n".join(fijos)
    assert fijos == [], f'usa "$PY", resuelto por resolver_python:\n{detalle}'


def test_el_hook_usa_el_interprete_resuelto():
    codigo = "\n".join(linea for _, linea in _lineas_de_codigo())
    assert '"$PY" scripts/vault_fix_all.py' in codigo
    assert "PY=$(resolver_python)" in codigo


def _resolver(env):
    sh = shutil.which("sh")
    if sh is None:
        pytest.skip("sin `sh` en PATH")
    texto = HOOK.read_text(encoding="utf-8")
    inicio = texto.index("ejecutable_de() {")
    fin = texto.index("PY=$(resolver_python)")
    script = f"{texto[inicio:fin]}resolver_python\n"
    return subprocess.run([sh, "-c", script], capture_output=True, text=True,
                          encoding="utf-8", errors="replace", env=env, timeout=60)


def test_python_explicito_se_resuelve_a_su_ruta_absoluta():
    r = _resolver({**os.environ, "PYTHON": sys.executable})
    assert r.returncode == 0
    assert os.path.samefile(r.stdout, sys.executable)
    assert "\r" not in r.stdout and "\n" not in r.stdout


def test_un_python_explicito_que_no_arranca_falla_en_vez_de_caer_a_otro():
    r = _resolver({**os.environ, "PYTHON": "no-existe-este-python"})
    assert r.returncode != 0 and r.stdout == ""
