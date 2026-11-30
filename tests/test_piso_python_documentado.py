"""P-1 (revisión adversarial 2026-11-30): la documentación promete el mismo piso
de Python que el paquete.

`pyproject.toml` pedía `>=3.10` —igual que `PYTHON_MINIMO` y la matriz de la
CI— mientras README, TUTORIAL y `scripts/README.md` seguían diciendo «Python
3.9+». Quien leyera la doc instalaba en 3.9 y el aviso de `version_python` le
paraba en seco. Este guard compara cada mención vigente con las tres fuentes.

Las menciones históricas (changelog del manifiesto, NOTAS, auditorías) no se
tocan: cuentan lo que pasó con el piso de entonces.
"""

import re
from pathlib import Path

import pytest

from vault.kernel.version_python import PYTHON_MINIMO

REPO_ROOT = Path(__file__).resolve().parent.parent

#: Documentos que prometen requisitos a quien instala hoy.
VIGENTES = (
    "README.md",
    "docs/TUTORIAL.md",
    "docs/INSTALACION-LIMPIA.md",
    "docs/GUIA-DE-PRODUCCION.md",
    "docs/architecture/CONSTITUCION-ARQUITECTONICA.md",
    "scripts/README.md",
    "cli/README.md",
    "AGENTS.md",
)

#: «Python 3.10+», «python-3.10+» (badge), «Python 3.10 o superior»,
#: «Python 3.10–3.12» / «Python 3.10-3.12»: formas de prometer un piso.
_PROMESA = re.compile(r"[Pp]ython[ -](3\.\d+)(?:\+| o superior|\s*[–-]\s*3\.\d+)")


def _version(texto: str) -> tuple[int, int]:
    mayor, menor = texto.split(".")
    return int(mayor), int(menor)


def _piso_pyproject() -> tuple[int, int]:
    texto = (REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8")
    m = re.search(r'requires-python\s*=\s*">=\s*(3\.\d+)"', texto)
    assert m, "pyproject.toml no declara requires-python"
    return _version(m.group(1))


def _piso_ci() -> tuple[int, int]:
    texto = (REPO_ROOT / ".github" / "workflows" / "vault-ci.yml").read_text(encoding="utf-8")
    versiones = [_version(v) for v in re.findall(r"'(3\.\d+)'", texto)]
    assert versiones, "la CI no declara versiones de Python"
    return min(versiones)


def test_las_tres_fuentes_coinciden():
    assert _piso_pyproject() == tuple(PYTHON_MINIMO) == _piso_ci()


@pytest.mark.parametrize("relativo", VIGENTES)
def test_la_doc_vigente_promete_el_piso_del_paquete(relativo):
    fichero = REPO_ROOT / relativo
    if not fichero.exists():
        pytest.skip(f"{relativo} no existe")
    piso = _piso_pyproject()
    malas = [
        (n, m.group(0))
        for n, linea in enumerate(fichero.read_text(encoding="utf-8").splitlines(), 1)
        for m in _PROMESA.finditer(linea)
        if _version(m.group(1)) != piso
    ]
    assert not malas, f"{relativo} promete otro piso que >={piso[0]}.{piso[1]}: {malas}"


def test_el_guard_detecta_un_piso_viejo():
    assert _PROMESA.search("Requisitos: Python 3.9+ y PyYAML").group(1) == "3.9"
    assert _PROMESA.search("compatibilidad declarada en Python 3.9–3.12").group(1) == "3.9"
    assert _PROMESA.search("badge/python-3.9+-yellow").group(1) == "3.9"
    assert _PROMESA.search("Necesitas Python 3.9 o superior").group(1) == "3.9"
