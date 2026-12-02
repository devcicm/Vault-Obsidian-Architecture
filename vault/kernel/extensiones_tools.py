"""Grupos y alias de tools declarados por el vault (ADR-0005, J5).

Un vault consumidor agrupa tools a su manera y les da nombres cortos en
`00_System/extensiones/tools.yaml`. Es **presentación**: un grupo no cambia lo
que una tool hace y un alias solo es otro nombre para una tool existente. Un
alias no puede tapar el nombre de una tool del catálogo (ni su forma corta
sin `vault_`). Solo la CLI resuelve alias; el servidor MCP no los expone.

Formato:

    version: 1
    grupos:
      - nombre: diario            # [a-z][a-z0-9_-]*
        tools: [vault_write, vault_append]
    alias:
      - alias: nota               # [a-z][a-z0-9_-]*
        tool: vault_write

Las tools se comprueban contra el catálogo que recibe `validar`, así que un
fichero que nombra una tool que no existe es inválido, no se ignora.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Dict, Iterable, List

import yaml

RUTA = Path("00_System") / "extensiones" / "tools.yaml"
_NOMBRE = re.compile(r"[a-z][a-z0-9_-]{0,39}")


class ExtensionInvalida(ValueError):
    """`tools.yaml` no cumple el esquema de ADR-0005."""


def _nombre(valor: Any, donde: str) -> str:
    if not isinstance(valor, str) or not _NOMBRE.fullmatch(valor):
        raise ExtensionInvalida(f"{donde}: nombre inválido (se espera [a-z][a-z0-9_-]*)")
    return valor


def validar(datos: Any, tools: Iterable[str]) -> Dict[str, Any]:
    """`{"grupos": {nombre: [tools]}, "alias": {alias: tool}}` o `ExtensionInvalida`."""
    catalogo = set(tools)
    if datos is None:
        return {"grupos": {}, "alias": {}}
    if not isinstance(datos, dict) or datos.get("version") != 1:
        raise ExtensionInvalida("se espera un mapa con `version: 1`")
    sobran = set(datos) - {"version", "grupos", "alias"}
    if sobran:
        raise ExtensionInvalida(f"claves desconocidas: {sorted(sobran)}")
    grupos: Dict[str, List[str]] = {}
    for i, g in enumerate(datos.get("grupos") or []):
        if not isinstance(g, dict) or set(g) != {"nombre", "tools"}:
            raise ExtensionInvalida(f"grupo {i}: se esperan exactamente `nombre` y `tools`")
        nombre = _nombre(g["nombre"], f"grupo {i}")
        if nombre in grupos:
            raise ExtensionInvalida(f"grupo {nombre}: repetido")
        lista = g["tools"]
        if not isinstance(lista, list) or not lista:
            raise ExtensionInvalida(f"grupo {nombre}: `tools` debe ser una lista no vacía")
        desconocidas = [t for t in lista if t not in catalogo]
        if desconocidas:
            raise ExtensionInvalida(f"grupo {nombre}: tools que no existen {desconocidas}")
        grupos[nombre] = list(dict.fromkeys(lista))
    alias: Dict[str, str] = {}
    for i, a in enumerate(datos.get("alias") or []):
        if not isinstance(a, dict) or set(a) != {"alias", "tool"}:
            raise ExtensionInvalida(f"alias {i}: se esperan exactamente `alias` y `tool`")
        nombre = _nombre(a["alias"], f"alias {i}")
        # La CLI resuelve `x` como `vault_x`: un alias así también taparía una tool.
        if nombre in catalogo or f"vault_{nombre}" in catalogo:
            raise ExtensionInvalida(f"alias {nombre}: tapa una tool del catálogo")
        if nombre in alias:
            raise ExtensionInvalida(f"alias {nombre}: repetido")
        if a["tool"] not in catalogo:
            raise ExtensionInvalida(f"alias {nombre}: la tool `{a['tool']}` no existe")
        alias[nombre] = a["tool"]
    return {"grupos": grupos, "alias": alias}


def cargar(raiz: Path, tools: Iterable[str]) -> Dict[str, Any]:
    """La extensión del vault en `raiz`; vacía si el fichero no existe."""
    ruta = Path(raiz) / RUTA
    if not ruta.is_file():
        return {"grupos": {}, "alias": {}}
    try:
        datos = yaml.safe_load(ruta.read_text(encoding="utf-8"))
    except (yaml.YAMLError, RecursionError) as e:  # AP-61
        raise ExtensionInvalida(f"YAML ilegible: {type(e).__name__}") from None
    return validar(datos, tools)
