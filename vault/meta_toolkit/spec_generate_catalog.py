#!/usr/bin/env python3
"""vault_spec_generate_catalog — propone el catálogo desde tool-spec.json.

Fuente structural: `00_System/tool-spec.json`.
Fuente de metadatos: el catálogo vigente, que desde el 2026-12-04 vive en
`vault/kernel/tools_catalog.py` (datos) y no en `scripts/vault_mcp_catalog.py`
(motor y CLI).

Uso:
    python scripts/vault_spec_generate_catalog.py --check  # compara sin escribir
    python scripts/vault_spec_generate_catalog.py          # imprime el catálogo
    python scripts/vault_spec_generate_catalog.py --write  # añade las tools nuevas

`--write` **solo inserta entradas nuevas** al final del literal `TOOLS_CATALOG`
de la hoja. No reescribe el módulo ni las entradas existentes: el catálogo
contiene expresiones que un JSON no representa (`cita_repo(...)`,
`BASELINE_DE_CLONES`), y una reescritura completa las convertiría en literales
de layout —el defecto que `tests/test_rutas_repo.py` vigila— o las perdería.
Los campos `group`, `status` y `required_args` de una entrada ya existente se
contrastan en `vault_mcp_catalog --check-contracts`, que es la puerta.
"""

import argparse
import ast
import json
import sys
from pathlib import Path

from vault_errors import wrap_main
from vault_io import resolve_tool_spec, tool_spec_path
import vault_grafo_import

#: El catálogo se lee y se escribe donde vive su código: la hoja del núcleo
#: (2026-12-04). Se deriva con `fuente_de`, que resuelve el alias `vault_tools_catalog`
#: a su dueño, en vez de suponer una ruta.
_CATALOGO = vault_grafo_import.fuente_de("vault_tools_catalog")


def _load_spec() -> dict:
    spec_file = resolve_tool_spec()
    if spec_file is None:
        raise FileNotFoundError(
            f"tool-spec.json no encontrado en {tool_spec_path()}. "
            "Genéralo con: python vault_manifest.py --bootstrap"
        )
    return json.loads(spec_file.read_text(encoding="utf-8"))


def _catalogo_vigente() -> dict:
    """El catálogo en memoria, leído de su dueño.

    Antes se extraía el literal del fuente con `json.loads`, que **siempre**
    devolvía `{}`: el catálogo tiene llamadas y f-strings. El generador creía
    entonces que ninguna tool existía y `--write` las habría convertido todas
    en stubs. Leer el módulo importado mide el mismo dato sin reimplementar el
    parser (AP-44, AP-57).
    """
    from vault.kernel import tools_catalog

    return dict(tools_catalog.TOOLS_CATALOG)


def _purpose_for(required_args: list, group: str) -> str:
    return f"{group} tool (auto-stubs from tool-spec.json). Args: {', '.join(required_args)}"


def generate_catalog() -> dict:
    spec = _load_spec()
    existing = _catalogo_vigente()

    generated = {}

    for tool_name, spec_entry in spec["tools"].items():
        # El catálogo publica la superficie activa. Las entradas `internal` y
        # `archived` del spec existen para que `check-contracts` pueda exigirles
        # un motivo (invariante 2), no para viajar como tools invocables: hasta
        # v41.28 el generador las convertía en 25 stubs con `status: internal`
        # dentro del catálogo, y un `--write` las habría publicado.
        if spec_entry.get("status", "active") != "active":
            continue
        if tool_name in existing:
            existing_entry = dict(existing[tool_name])
            existing_entry["group"] = spec_entry.get(
                "group", existing_entry.get("group", "Other")
            )
            existing_entry["status"] = spec_entry.get("status", "active")
            existing_entry["required_args"] = spec_entry.get("required_args", [])
            existing_entry["source"] = "merged"
            generated[tool_name] = existing_entry
        else:
            required_args = spec_entry.get("required_args", [])
            generated[tool_name] = {
                "name": tool_name,
                "script": f"{tool_name}.py",
                "group": spec_entry.get("group", "Other"),
                "status": spec_entry.get("status", "active"),
                "purpose": _purpose_for(required_args, spec_entry.get("group", "")),
                "params": {},
                "guards": [],
                "side_effects": [],
                "example": "",
                "related": [],
                "source": "auto-stub",
            }

    for tool_name, entry in existing.items():
        if tool_name not in generated:
            entry_copy = dict(entry)
            entry_copy["status"] = "active"
            entry_copy["source"] = "catalog-only"
            generated[tool_name] = entry_copy

    return generated


def _entradas_nuevas(generated: dict, existing: dict) -> dict:
    return {k: v for k, v in generated.items() if k not in existing}


def _render_entrada(nombre: str, entrada: dict) -> str:
    """Una entrada del literal, con la sangría del catálogo (4 espacios)."""
    cuerpo = json.dumps(entrada, indent=4, ensure_ascii=False, sort_keys=True)
    interior = cuerpo.splitlines()[1:-1]
    lineas = "".join("        " + linea + "\n" for linea in interior)
    return f'    "{nombre}": {{\n{lineas}    }},\n'


def insertar_entradas(source: str, nuevas: dict) -> str:
    """Inserta `nuevas` antes del `}` que cierra `TOOLS_CATALOG`.

    Trabaja sobre los offsets del AST, no sobre una regex: el literal contiene
    llaves anidadas y comentarios, y un conteo ingenuo de `}` lo cortaría por
    dentro.
    """
    if not nuevas:
        return source
    arbol = ast.parse(source)
    nodo = next(
        n
        for n in arbol.body
        if isinstance(n, ast.AnnAssign)
        and isinstance(n.target, ast.Name)
        and n.target.id == "TOOLS_CATALOG"
    )
    lineas = source.splitlines(keepends=True)
    cierre = nodo.end_lineno - 1
    bloque = "".join(_render_entrada(n, nuevas[n]) for n in sorted(nuevas))
    lineas.insert(cierre, bloque)
    return "".join(lineas)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Genera el catálogo de tools desde tool-spec.json",
        allow_abbrev=False,
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Compara el catálogo vigente con el generado; no escribe",
    )
    parser.add_argument(
        "--write",
        action="store_true",
        help="Añade al catálogo las tools nuevas de tool-spec.json",
    )
    args = parser.parse_args()

    catalogo = generate_catalog()
    existentes = _catalogo_vigente()
    nuevas = _entradas_nuevas(catalogo, existentes)

    if args.check:
        stubs = sorted(
            n for n, e in nuevas.items() if e.get("source") == "auto-stub"
        )
        print(f"Tools en el catálogo vigente: {len(existentes)}")
        print(f"Tools en tool-spec.json:      {len(catalogo)}")
        print(f"Entradas nuevas:              {len(nuevas)}")
        if stubs:
            print(f"Auto-stubs (necesitan enriquecerse): {len(stubs)}")
            for t in stubs[:10]:
                print(f"  - {t}")
            if len(stubs) > 10:
                print(f"  ... y {len(stubs) - 10} más")
        return 0

    if args.write:
        if not nuevas:
            print("Sin entradas nuevas: el catálogo ya cubre tool-spec.json.")
            return 0
        source = _CATALOGO.read_text(encoding="utf-8")
        actualizado = insertar_entradas(source, nuevas)
        _CATALOGO.write_text(actualizado, encoding="utf-8")
        print(
            f"Añadidas {len(nuevas)} entradas a {_CATALOGO.name} "
            f"({_CATALOGO.parent.as_posix()})"
        )
        return 0

    print(json.dumps(catalogo, indent=4, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(wrap_main(main, "vault_spec_generate_catalog"))
