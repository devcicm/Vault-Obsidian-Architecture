# -*- coding: utf-8 -*-
"""Detector del patrón de f-string que CPython 3.14 compila mal.

Un f-string con un subscript de comillas SIMPLES y, en otro campo, un literal
de comillas DOBLES: el compilador genera un `COPY 1` que hace underflow de
pila y el campo siguiente recibe un nombre equivocado. Medido el 2026-12-10
con Python 3.14.3 (el ejemplo va con comillas simples para no cerrar este
docstring):

    f'''{datos['clave'] or "uno"}

    {otro or "dos"}
    '''
    -> NameError: name 'otro' is not defined

El patrón con comillas dobles en el subscript (`datos["clave"]`) no falla; el
que rompe es el de comillas simples. Se busca con AST: un f-string es un
`JoinedStr` y sus campos son `FormattedValue`.

Nota: este docstring no es un f-string a propósito. Con un f delante, el
propio ejemplo lo reprodujo: el fichero no llega a parsearse.
"""

import ast
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DIRECTORIOS = ("scripts", "vault", "cli", "tests", "normas")


def _campos_fstring(nodo: ast.AST):
    """Los `FormattedValue` de un f-string, con su texto literal."""
    for hijo in ast.walk(nodo):
        if isinstance(hijo, ast.FormattedValue):
            yield hijo


def _usa_literal_doble(nodo: ast.AST) -> bool:
    for hijo in ast.walk(nodo):
        if isinstance(hijo, ast.Constant) and isinstance(hijo.value, str):
            if '"' in hijo.value or hijo.value.startswith("or "):
                return True
    return False


def _tiene_subscript_simple(nodo: ast.AST) -> bool:
    for hijo in ast.walk(nodo):
        if isinstance(hijo, ast.Subscript):
            corte = hijo.slice
            if isinstance(corte, ast.Constant) and isinstance(corte.value, str):
                if "'" in corte.value or '"' in corte.value:
                    return True
    return False


def _peligroso(nodo: ast.AST) -> bool:
    """Verdadero si el f-string mezcla un subscript de comillas simples y un literal con comillas dobles en otro campo."""
    campos = list(_campos_fstring(nodo))
    if len(campos) < 2:
        return False
    con_subscript = [c for c in campos if _tiene_subscript_simple(c)]
    con_literal = [c for c in campos if _usa_literal_doble(c)]
    return bool(con_subscript) and bool(con_literal)


def _sitios():
    for carpeta in DIRECTORIOS:
        base = REPO_ROOT / carpeta
        if not base.is_dir():
            continue
        for ruta in sorted(base.rglob("*.py")):
            if "/_archived/" in f"/{ruta.as_posix()}":
                continue
            try:
                arbol = ast.parse(ruta.read_text(encoding="utf-8"))
            except (SyntaxError, UnicodeDecodeError):
                continue
            for nodo in ast.walk(arbol):
                if isinstance(nodo, ast.JoinedStr) and _peligroso(nodo):
                    yield ruta.relative_to(REPO_ROOT).as_posix(), nodo.lineno


def test_no_hay_fstrings_que_cpython_314_compile_mal():
    sitios = list(_sitios())
    assert not sitios, (
        "f-strings con subscript de comillas simples y literal de comillas dobles: "
        f"CPython 3.14 los compila mal y el campo siguiente revienta con NameError. "
        f"Sitios: {sitios}"
    )


if __name__ == "__main__":
    for sitio, linea in _sitios():
        print(f"{sitio}:{linea}")
