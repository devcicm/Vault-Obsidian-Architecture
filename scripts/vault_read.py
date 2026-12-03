#!/usr/bin/env python3

"""

Vault Read Tool — Read note with metadata



Reads a note by relative path and returns structured content.

Extracts frontmatter, body, wiki-links, and history versions.



Usage:

    python vault_read.py --path "01_Projects/ans/overview.md"

    python vault_read.py --path "07_Knowledge/apis/mcp-tools-index.md"

"""

import argparse

import json

import os

import re

import sys

from vault_errors import emit_error, wrap_main
from vault_lib import parse_frontmatter_with_body as _parse_frontmatter_with_body

from vault_io import assert_within_vault, is_snapshot_path
from vault_encoding import decode_safely, normalize_to_nfc
from vault_regex import extract_wiki_links_strict
from datetime import datetime
from pathlib import Path

from typing import Any, Dict, List, Optional


# Configuration


sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from vault.autoria.repositorio import RepositorioAutoria  # noqa: E402
from vault.kernel import construir  # noqa: E402
from vault.kernel.direccion import (  # noqa: E402
    buscar_seccion, direccion, partir_direccion, resolver_movida, secciones, texto_de_bloque)
from vault.kernel import historia  # noqa: E402
from vault.kernel.frontmatter_parsing import parse_frontmatter_robust  # noqa: E402
from vault.kernel.safety import (  # noqa: E402
    SENSITIVITY_ORDER, excede_sensibilidad, scan_poison, sensibilidad_efectiva)


def _raiz() -> Path:
    """La raiz del vault, resuelta al usarse."""
    return _repo().raiz


def _repo(root=None) -> RepositorioAutoria:
    """Resuelve el vault al usarse, no al importarse (AP-49)."""
    return RepositorioAutoria(construir(root))


def _history_dir() -> Path:
    return _repo().dir_historial


def parse_frontmatter_recortado(content: str) -> tuple[Dict[str, Any], str]:
    """Frontmatter de una nota con el cuerpo recortado. Delega en el dueño canónico (AP-44/AP-57).

    El nombre no es el del dueño a propósito: su contrato difiere —aquí el
    cuerpo sale con `.strip()`— y un sinónimo del nombre canónico con otro
    contrato es la trampa que CN-05 existe para cazar. Hasta v40.23 esto era
    un regex línea a línea, copiado en seis módulos. Medido
    sobre el corpus de `vault-sandbox/` (126 notas), devolvía `{{}}` —"esta nota no
    tiene frontmatter"— en **110** de ellas: el patrón `^---
` no casa `---
`
    ni sobrevive al BOM que dejan los editores de Windows, y ambas cosas están en
    el material real. Además leía todo valor como texto: `evergreen: true` salía
    `'true'`, que es verdadero como cadena aun cuando el dato diga lo contrario.
    `vault_lib.parse_frontmatter` hace BOM-strip, YAML de verdad, normaliza fechas
    y contiene `RecursionError` (AP-61).
    """
    meta, body = _parse_frontmatter_with_body(content)
    return meta, body.strip()  # el `.strip()` es el contrato de esta tool, no del dueño
def extract_wiki_links(content: str) -> List[str]:
    """Extract wiki-links [[note]] from content.

    Uses strict extraction that filters:
    - Empty links
    - Links exceeding max length
    - Links with invalid characters
    """

    return extract_wiki_links_strict(content)


def get_history_versions(note_path: Path) -> List[str]:
    """Get list of historical versions in .history/ (las 10 más recientes).

    Delega en `vault.kernel.historia` (v41.3). Aquí se buscaba el stem como
    subcadena del nombre y se ordenaba alfabéticamente: `a.md` recibía las
    versiones de `casa.md`.
    """
    # Resueltas las dos: con la grafía cruda (`./`, `..`, otra caja en Windows,
    # la raíz en forma 8.3) la clave no casaba y salía `[]` con ok:true (AP-51).
    rel = note_path.resolve().relative_to(_raiz().resolve()).as_posix()
    return [v["filename"] for v in historia.versiones(_history_dir(), rel)][:10]


def _vigente_en(meta) -> Optional[str]:
    """La ruta de la nota que sustituye a esta (`superseded_by:`), si existe."""
    destino = meta.get("superseded_by") if isinstance(meta, dict) else None
    if not isinstance(destino, str) or not destino.strip():
        return None
    nombre = destino.strip().strip("[]").split("|", 1)[0]
    nombre = partir_direccion(nombre)[0].strip()
    if not nombre:
        return None
    raiz = _raiz().resolve()
    for candidata in (nombre, f"{nombre}.md"):
        try:
            ruta = assert_within_vault(raiz / candidata, raiz)
        except ValueError:
            return None
        if ruta.is_file():
            return ruta.relative_to(raiz).as_posix()
    ruta, _ = _resolver_por_nombre(nombre)
    return ruta.resolve().relative_to(raiz).as_posix() if ruta is not None else None


def _resolver_por_nombre(nombre: str):
    """`(ruta, candidatos)` resolviendo `nombre` como destino de Obsidian.

    La promesa del catálogo es «por ruta relativa o por título», y el criterio
    con el que Obsidian resuelve un nombre es **stem y `aliases:`** —nunca
    `title:`— (AP-44). El dueño del criterio es `vault_lib`, el mismo que usan
    el write path y los índices: aquí no se reimplementa (AP-57).
    """
    from vault_lib import indice_de_nombres, inventario_de_nombres, resolver_wikilink, slug_acotado

    relativas, aliases = inventario_de_nombres(_raiz(), is_snapshot_path)
    indice = indice_de_nombres(relativas, aliases)
    ruta, candidatos = resolver_wikilink(nombre, None, indice)
    if not ruta and not candidatos:
        # CRUD-6 (2026-11-29): `vault_read --path "Nota Alfa"` fallaba aunque
        # `vault_write --title "Nota Alfa"` acababa de crear `nota-alfa.md`.
        # Sin leer `title:` (AP-44), el título se prueba con el mismo slug con
        # el que el write path nombra el fichero.
        slug = slug_acotado(nombre, "nota")
        if slug and slug != nombre:
            ruta, candidatos = resolver_wikilink(slug, None, indice)
    return (_raiz() / ruta if ruta else None), candidatos


def vault_read(path: str, max_sensitivity: Optional[str] = None) -> Dict[str, Any]:
    """

    Read a note from the vault.



    Args:

        path: Relative path to the note (e.g., "01_Projects/ans/overview.md")



    Returns:

        Dict with meta, body, wikiLinks, and historyVersions

    """

    # RDD-22 (ADR-0018): `nota.md#Encabezado` es una dirección de memoria;
    # se lee solo esa sección. Una ruta que de verdad contiene `#` gana.
    ancla = None
    if "#" in path and not (_raiz() / path).exists():
        path, ancla = partir_direccion(path)
    resuelta_por = None

    try:
        note_path = assert_within_vault(_raiz() / path, _raiz())
    except ValueError as exc:
        return {"ok": False, "error_code": "INVALID_PATH", "error": str(exc)}

    if not note_path.exists():
        # «Por ruta relativa o por título»: si la ruta no existe, el nombre se
        # resuelve como un destino de Obsidian antes de darlo por ausente.
        resuelta, candidatos = _resolver_por_nombre(path)
        if resuelta is not None:
            note_path = resuelta
            resuelta_desde = path
        elif candidatos:
            return {**emit_error(
                "vault_read", "NOTE_NOT_FOUND",
                f"Name '{path}' matches {len(candidatos)} notes: "
                f"{', '.join(candidatos)}; give the path to pick one"),
                "path": path, "candidates": candidatos}
        else:
            # Regresión (RDD-22): una nota movida se sigue por la cadena de
            # movimientos registrados, y se dice por dónde se llegó.
            movida, cadena = resolver_movida(
                path, _repo().leer_movimientos(), lambda r: (_raiz() / r).is_file())
            if movida is None:
                return {**emit_error("vault_read", "NOTE_NOT_FOUND", f"Note not found: {path}"), "path": path}
            note_path = assert_within_vault(_raiz() / movida, _raiz())
            resuelta_desde = path
            resuelta_por = {"moves": cadena}
    else:
        resuelta_desde = None

    # AP-51: un directorio no es una nota. Hasta 2026-10-10 su lectura salía
    # como PERMISSION_DENIED (el PermissionError de Windows), y el agente
    # buscaba un problema de permisos donde había una ruta equivocada.
    if note_path.is_dir():
        return {**emit_error("vault_read", "INVALID_PATH",
                             f"Not a note: {path} (is a directory; use vault_list)"), "path": path}

    # AP-51: el `path` del sobre es la identidad de la nota, no el eco de la
    # petición. Hasta 2026-10-10 `./07_Knowledge//Nota.md` o `07_knowledge/nota.MD`
    # volvían tal cual: dos identidades para una nota (medido como consumidor).
    # La ruta resuelta trae la caja real del disco en Windows.
    canonica = note_path.relative_to(_raiz().resolve()).as_posix()

    # Use decode_safely for proper encoding detection with fallback
    bytes_content = note_path.read_bytes()
    content, encoding_used = decode_safely(bytes_content)

    # Normalize to NFC for consistency
    content = normalize_to_nfc(content)

    # Parse frontmatter

    # AP-51: `parse_frontmatter` devuelve `{}` tanto si la nota no tiene bloque
    # como si lo tiene y no parsea, y el agente no podía distinguirlos. La forma
    # robusta del dueño dice cuál de los dos es; el cuerpo es el mismo.
    meta, body, legible, causa = parse_frontmatter_robust(content)
    body = body.strip()

    # Fase H (C5): filtro opcional por cia_sensitivity y aviso anti-poison en lectura.
    if max_sensitivity is not None:
        if str(max_sensitivity).strip().lower() not in SENSITIVITY_ORDER:
            return emit_error(
                "vault_read", "INVALID_INPUT",
                f"--max-sensitivity {max_sensitivity!r} no es uno de {', '.join(SENSITIVITY_ORDER)}",
            )
        # M-P1-1: `meta` es `{}` también cuando el bloque no parsea; la CIA se
        # lee del texto con fallo cerrado (`restricted`), no del dict.
        nivel_nota = sensibilidad_efectiva(content)
        if excede_sensibilidad(nivel_nota, max_sensitivity):
            return {
                **emit_error(
                    "vault_read", "PERMISSION_DENIED",
                    f"La nota '{canonica}' tiene cia_sensitivity={nivel_nota!r}"
                    f"{'' if legible else ' (frontmatter ilegible: fallo cerrado)'}, "
                    f"que excede el límite --max-sensitivity={max_sensitivity!r}.",
                ),
                "path": canonica,
            }

    poison_hits = [
        f.to_dict() for f in scan_poison(body, f"read:{canonica}")
        if f.severity in ("critical", "high")
    ]

    # Extract wiki-links

    wiki_links = extract_wiki_links(content)

    # Get history versions

    history_versions = get_history_versions(note_path)

    result = {
        "ok": True,
        "path": canonica,
        "meta": meta,
        "body": body,
        "wikiLinks": wiki_links,
        "historyVersions": history_versions,
        "stats": {
            "size": len(content),
            "lines": len(content.split("\n")),
            "words": len(body.split()),
            "links": len(wiki_links),
        },
    }
    if ancla is not None:
        lista = secciones(content)
        seccion = buscar_seccion(lista, ancla)
        if seccion is None:
            return {**emit_error(
                "vault_read", "NOTE_NOT_FOUND",
                f"Section '{ancla}' not found in {canonica}; pick one of 'sections'"),
                "path": canonica, "section": ancla,
                "sections": [s.ancla for s in lista if s.ruta]}
        result["body"] = texto_de_bloque(content, seccion)
        result["section"] = seccion.ancla
        result["direccion"] = direccion(canonica, seccion)
    if resuelta_por is not None:
        result["resuelta_por"] = resuelta_por
    vigente = _vigente_en(meta)
    if vigente is not None:
        # Regresión (RDD-22): la nota sustituida se sigue leyendo
        # (no-derogación), y se dice dónde está la vigente.
        result["vigente_en"] = vigente
    if resuelta_desde is not None:
        # El nombre pedido no era una ruta: se dice por qué se resolvió, para
        # que el agente no crea que `path` es el eco de su petición (AP-51).
        result["resolved_from"] = resuelta_desde
    if not legible:
        result["frontmatter_error"] = causa
    if poison_hits:
        result["poison_warning"] = poison_hits
    return result


def main():
    parser = argparse.ArgumentParser(
        description="Vault Read Tool",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""

Ejemplos:

  python vault_read.py --path "01_Projects/ans/overview.md"

  python vault_read.py --path "07_Knowledge/apis/mcp-tools-index.md"

  python vault_read.py --path "03_Decisions/adr-001-arquitectura.md"

  python vault_read.py --path "08_Runbooks/deploy/ans-deploy.md"



Notas:

  - VAULT_ROOT se detecta automaticamente desde la ubicacion del script

  - La ruta debe ser relativa a la raiz del vault

""",
        allow_abbrev=False,
    )

    parser.add_argument("--path", required=True,
                        help="Relative path to note; 'nota.md#Encabezado' reads only that section")
    parser.add_argument(
        "--max-sensitivity", choices=list(SENSITIVITY_ORDER), default=None,
        help="Tope máximo de cia_sensitivity permitido al leer (public, internal, restricted)",
    )

    args = parser.parse_args()

    result = vault_read(args.path, max_sensitivity=args.max_sensitivity)

    print(json.dumps(result, indent=2, ensure_ascii=False))

    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(wrap_main(main, "vault_read"))
