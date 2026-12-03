"""G-07/G-08: todo `00_System/<x>` que el código nombra está en `ESTADO_DEL_VAULT`.

La puerta se lee del código, no de una lista: un fichero nuevo bajo
`00_System/` sin declarar su naturaleza (memoria, derivado, efímero, local)
hace fallar este test, y con él la política de git que se deriva del catálogo.
"""
import ast
from pathlib import Path

import pytest

from vault.kernel import vcs
from vault.kernel.estado_del_vault import (
    CARPETA, ESTADO_DEL_VAULT, MEMORIA_FUERA_DE_SISTEMA, NATURALEZAS, negaciones_de_git)

ROOT = Path(__file__).resolve().parent.parent
FUENTES = ("scripts", "vault", "cli")


def _docstrings(arbol):
    ids = set()
    for nodo in ast.walk(arbol):
        if isinstance(nodo, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            cuerpo = getattr(nodo, "body", [])
            if cuerpo and isinstance(cuerpo[0], ast.Expr) and isinstance(
                    getattr(cuerpo[0], "value", None), ast.Constant):
                ids.add(id(cuerpo[0].value))
    return ids


def _literales_de_sistema():
    """(fichero, componente) de cada constante de código que empieza por `00_System/`."""
    vistos = []
    for carpeta in FUENTES:
        for src in sorted((ROOT / carpeta).rglob("*.py")):
            if "__pycache__" in src.parts:
                continue
            try:
                arbol = ast.parse(src.read_text(encoding="utf-8"))
            except (SyntaxError, UnicodeDecodeError):
                continue
            docs = _docstrings(arbol)
            for nodo in ast.walk(arbol):
                if (isinstance(nodo, ast.Constant) and isinstance(nodo.value, str)
                        and id(nodo) not in docs
                        and nodo.value.startswith(CARPETA + "/")):
                    comp = nodo.value[len(CARPETA) + 1:].split("/")[0].split()[0] if \
                        nodo.value[len(CARPETA) + 1:].strip() else ""
                    comp = comp.rstrip(".,;:)`'\"")
                    if comp:
                        vistos.append((src.relative_to(ROOT).as_posix(), comp))
    return vistos


def test_cada_literal_de_00_system_esta_en_el_catalogo():
    sin_declarar = sorted({(f, c) for f, c in _literales_de_sistema()
                           if c not in ESTADO_DEL_VAULT and "{" not in c and "<" not in c})
    assert not sin_declarar, (
        "Rutas de 00_System/ sin naturaleza declarada en "
        f"vault/kernel/estado_del_vault.py: {sin_declarar}")


def test_cada_subruta_con_dueno_esta_en_el_catalogo():
    import vault_arch
    faltan = sorted(set(vault_arch.duenos_de_sistema()) - set(ESTADO_DEL_VAULT) - {"*"})
    assert not faltan, f"vault_arch conoce dueño para {faltan} y el catálogo no las declara"


@pytest.mark.parametrize("clave, entrada", sorted(ESTADO_DEL_VAULT.items()))
def test_cada_entrada_declara_naturaleza_git_y_reconstruccion(clave, entrada):
    assert entrada["naturaleza"] in NATURALEZAS
    assert isinstance(entrada["git"], bool)
    assert str(entrada["reconstruye"]).strip()
    if entrada["naturaleza"] in ("efimero", "local"):
        assert entrada["git"] is False, f"{clave}: lo efímero y lo local no viajan"


def test_la_memoria_viaja_y_lo_local_no():
    ignorados = set(vcs.IGNORADOS)
    for clave, e in ESTADO_DEL_VAULT.items():
        if e["naturaleza"] == "memoria" and not clave.endswith(".md"):
            for ruta in e.get("negaciones", [clave]):
                assert f"!{CARPETA}/{ruta}" in ignorados, clave
        if e["naturaleza"] in ("efimero", "local"):
            assert f"!{CARPETA}/{clave}" not in ignorados, clave
    for ruta in MEMORIA_FUERA_DE_SISTEMA:
        assert f"!{ruta}" in ignorados
    assert set(negaciones_de_git()) <= ignorados
    # Las decisiones explícitas del mantenedor (2026-11-29).
    assert "!00_System/ronda-activa.json" not in ignorados
    assert "00_System/token-usage/" in ignorados
