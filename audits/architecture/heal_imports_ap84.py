# -*- coding: utf-8 -*-
"""Heal de AP-84, cara 1: quita los imports internos sin consumidor.

El criterio es el propio detector del guard (`vault_arch.nombres_muertos`):
coherencia entre detectar y sanar. La regla de seguridad: si otro módulo
hace `from <este> import <nombre>`, el import es un re-export de facto y se
declara (queda para la baseline), no se quita. Un nombre que solo usa su
propietario en un import de paréntesis multilínea tampoco se toca a mano:
queda en la baseline para un lote con editor de AST.

Uso: python heal_imports_ap84.py <raiz-del-repo>
"""
import ast
import json
import re
import sys
from pathlib import Path

RAIZ = Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
sys.path.insert(0, str(RAIZ / "scripts"))
sys.path.insert(0, str(RAIZ))

import vault_arch  # noqa: E402

DIRECTORIOS = ("scripts", "vault", "cli", "vault_toolkit", "tests")


def _consumo_externo() -> dict:
    """{modulo_stem: {nombre: cuantos}} de los `from <modulo> import <nombre>` ajenos."""
    consumo = {}
    for d in DIRECTORIOS:
        for ruta in sorted((RAIZ / d).rglob("*.py")):
            rel = ruta.relative_to(RAIZ).as_posix()
            if "/_archived/" in f"/{rel}" or "/node_modules/" in f"/{rel}":
                continue
            try:
                arbol = ast.parse(ruta.read_text(encoding="utf-8"))
            except (SyntaxError, UnicodeDecodeError):
                continue
            for nodo in ast.walk(arbol):
                if isinstance(nodo, ast.ImportFrom) and nodo.module:
                    stem = nodo.module.split(".")[-1]
                    for alias in nodo.names:
                        if alias.name != "*":
                            consumo.setdefault(stem, {}).setdefault(alias.name, 0)
                            consumo[stem][alias.name] += 1
    return consumo


def _quita_nombre(ruta: Path, nombre: str) -> str:
    """Quita `nombre` de los imports de `ruta`.

    Retorna 'quitado'|'romperia'|'no'. La guardia final es AST: si el fichero
    deja de compilar —por ejemplo, un `if TYPE_CHECKING:` al que la línea
    borrada dejaba sin cuerpo (daño real cometido el 2026-12-12)—, el fichero
    entero se restaura y el nombre queda sin tocar.
    """
    texto = ruta.read_text(encoding="utf-8")
    lineas = texto.splitlines(keepends=True)
    cambio = "no"
    for i, linea in enumerate(lineas):
        if not re.match(r"\s*(from\s|import\s)", linea):
            continue
        if "noqa" in linea.lower():
            continue  # noqa F401: declaracion humana de import deliberado
        # (el fallo del 2026-12-12: borrar `import vault_regex  # noqa: F401,E402`
        # de vault_encoding rompio el ancla del path y el paso sdd).
        if linea.lstrip().startswith("import "):
            cuerpo = linea.split("#", 1)[0].strip()
            nombres = [n.strip() for n in cuerpo[len("import "):].split(",") if n.strip()]
            restantes = [n for n in nombres if n.split(" as ")[-1] != nombre]
            if len(restantes) < len(nombres):
                cambio = "quitado"
                if not restantes:
                    lineas[i] = ""
                else:
                    comentario = ""
                    if "#" in linea:
                        comentario = "  #" + linea.split("#", 1)[1]
                    sangria = linea[:len(linea) - len(linea.lstrip())]
                    lineas[i] = f"{sangria}import {', '.join(restantes)}{comentario}\n"
        elif " import " in linea and "(" not in linea:
            antes, _, despues = linea.partition(" import ")
            cuerpo = despues.split("#", 1)[0].strip()
            nombres = [n.strip() for n in cuerpo.split(",") if n.strip()]
            restantes = [n for n in nombres if n.split(" as ")[-1] != nombre]
            if len(restantes) < len(nombres):
                cambio = "quitado"
                if not restantes:
                    lineas[i] = ""
                else:
                    comentario = ""
                    if "#" in linea:
                        comentario = "  #" + linea.split("#", 1)[1]
                    sangria = linea[:len(linea) - len(linea.lstrip())]
                    lineas[i] = f"{sangria}{antes} import {', '.join(restantes)}{comentario}\n"
        # un import de paréntesis multilínea no se toca a mano: queda en baseline
    if cambio == "quitado":
        nuevo = "".join(lineas)
        try:
            ast.parse(nuevo)
        except SyntaxError:
            ruta.write_text(texto, encoding="utf-8")
            return "romperia"
        ruta.write_text(nuevo, encoding="utf-8")
        return "quitado"
    return cambio


def es_reexport(nombre: str, stem: str, consumo: dict) -> bool:
    """True si otro módulo toma `nombre` con `from <stem> import <nombre>`.

    La regla de seguridad del heal (2026-12-12, salvó 34 nombres): un import
    "sin uso" cuyo nombre otro módulo consume es un re-export de facto;
    quitarlo rompe al consumidor que el AST de su propio módulo no ve.
    """
    return bool(consumo.get(stem, {}).get(nombre))


def main() -> int:
    muertos = vault_arch.nombres_muertos(RAIZ)
    consumo = _consumo_externo()
    quitados, declarados, parentesis, no_encontrado = [], [], [], []
    por_ruta = {}
    for clave, clase in muertos.items():
        if clase != "import":
            continue
        rel, nombre = clave.rsplit("::", 1)
        ruta = RAIZ / rel
        stem = ruta.stem
        if es_reexport(nombre, stem, consumo):
            declarados.append(clave)  # re-export de facto
            continue
        por_ruta.setdefault(ruta, []).append(nombre)
    for ruta, nombres in sorted(por_ruta.items()):
        for nombre in nombres:
            resultado = _quita_nombre(ruta, nombre)
            if resultado == "quitado":
                quitados.append(f"{ruta.relative_to(RAIZ).as_posix()}::{nombre}")
            else:
                parentesis.append(f"{ruta.relative_to(RAIZ).as_posix()}::{nombre}")
    print(json.dumps({
        "quitados": len(quitados),
        "reexports_declarados": len(declarados),
        "no_tocados_parentesis": len(parentesis),
    }, ensure_ascii=False))
    (RAIZ / "audits" / "_heal_ap84.json").write_text(json.dumps({
        "quitados": sorted(quitados),
        "reexports_declarados": sorted(declarados),
        "no_tocados_parentesis": sorted(parentesis),
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
