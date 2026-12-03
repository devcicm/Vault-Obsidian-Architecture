#!/usr/bin/env python3
"""Genera adaptadores de operaciones desde los registros canónicos."""

from __future__ import annotations

import argparse
import ast
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from vault_mcp_catalog import TOOLS_CATALOG

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from vault.kernel import rutas

# v40.34: del dueño y no de `vault_servicio`, que es grupo 35 y no viaja en la
# wheel de producto. `vault_servicio` solo lo reexporta.
from vault.meta_toolkit.naturalezas import NATURALEZAS
from vault.meta_toolkit.distribucion import clasificar_tools

OPERATIONS = rutas.ruta_generada("operations")

_TEMPLATE = '''"""Adaptador generado para la operación canónica ``{name}``."""

from vault_toolkit.loading import import_toolkit_module, legacy_scripts_for

_impl = import_toolkit_module(
    "{implementation}",
    legacy_scripts=legacy_scripts_for(__file__),
)
main = _impl.main


def __getattr__(name):
    return getattr(_impl, name)


if __name__ == "__main__":
    import sys
    _errores = import_toolkit_module(
        "vault_errors",
        legacy_scripts=legacy_scripts_for(__file__),
    )
    sys.exit(_errores.wrap_main(main, "{name}"{timeout}))
'''

SCRIPTS = Path(__file__).resolve().parent


#: Lo que el script toma de `vault_errors` sale del `_errores` del adaptador: un
#: `import vault_errors` dentro del `__main__` del script no existe en `_impl`.
_DE_ERRORES = {"presupuesto_de_vault", "TOOL_TIMEOUT_SECONDS"}


class _DesdeImpl(ast.NodeTransformer):
    """Reescribe los nombres de la expresión para el módulo adaptador.

    `vault_errors.x` → `_errores.x`; `presupuesto_de_vault()` →
    `_errores.presupuesto_de_vault()`; cualquier otro nombre → `_impl.nombre`,
    el módulo de la tool, que es donde el script lo definió o importó.
    """

    def visit_Name(self, node: ast.Name) -> ast.AST:
        if node.id == "vault_errors":
            return ast.copy_location(ast.Name(id="_errores", ctx=node.ctx), node)
        base = "_errores" if node.id in _DE_ERRORES else "_impl"
        return ast.copy_location(
            ast.Attribute(value=ast.Name(id=base, ctx=ast.Load()), attr=node.id, ctx=node.ctx),
            node)


def timeout_declarado(script: Path) -> str | None:
    """La expresión `timeout=` con la que el `__main__` del script llama a `wrap_main`.

    T-P1-1: la plantilla emitía `wrap_main(main, nombre)` a secas y la wheel
    instalada perdía el presupuesto propio de la tool (3600 s en las que
    recorren el vault entero) y caía al de por defecto. Se copia del script,
    que es el dueño, en vez de repetir aquí una lista de tools largas.
    """
    try:
        arbol = ast.parse(script.read_text(encoding="utf-8"))
    except (OSError, SyntaxError):  # silencio: default
        return None
    for nodo in ast.walk(arbol):
        if not isinstance(nodo, ast.Call):
            continue
        f = nodo.func
        nombre = f.id if isinstance(f, ast.Name) else f.attr if isinstance(f, ast.Attribute) else ""
        if nombre != "wrap_main":
            continue
        for kw in nodo.keywords:
            if kw.arg == "timeout":
                return ast.unparse(_DesdeImpl().visit(kw.value))
    return None


def render() -> dict[str, str]:
    distribucion = clasificar_tools(TOOLS_CATALOG, NATURALEZAS)
    salida: dict[str, str] = {}
    for d in distribucion.values():
        if not (d.distributable and d.execution_module):
            continue
        impl = Path(TOOLS_CATALOG[d.nombre].get("script") or f"{d.nombre}.py").stem
        timeout = timeout_declarado(SCRIPTS / f"{impl}.py")
        salida[d.execution_module.rsplit(".", 1)[-1] + ".py"] = _TEMPLATE.format(
            name=d.nombre, implementation=impl,
            timeout=f", timeout={timeout}" if timeout else "")
    return salida


def sync(*, check: bool = False) -> int:
    expected = render()
    actual = {
        p.name: p.read_text(encoding="utf-8")
        for p in OPERATIONS.glob("vault_*.py")
    }
    if check:
        return 0 if actual == expected else 1
    OPERATIONS.mkdir(parents=True, exist_ok=True)
    for stale in set(actual) - set(expected):
        (OPERATIONS / stale).unlink()
    for name, content in expected.items():
        (OPERATIONS / name).write_bytes(content.encode("utf-8"))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    return sync(check=args.check)


if __name__ == "__main__":
    raise SystemExit(main())
