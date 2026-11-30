#!/usr/bin/env python3
"""
Vault Diff Tool — Compare note versions or two arbitrary files.

Compares current note vs .history/ (default) or two explicit paths.
Returns structured hunks with line numbers, similarity ratio and stats.

Usage:
    python vault_diff.py --path "01_Projects/ans/overview.md"
    python vault_diff.py --path "01_Projects/ans/overview.md" --version "2"
    python vault_diff.py --compare "07_Knowledge/a.md" --with "07_Knowledge/b.md"
    python vault_diff.py --path "01_Projects/ans/overview.md" --stat
    python vault_diff.py --hash "01_Projects/ans/overview.md"
"""

import argparse
import difflib
import hashlib
import json
import sys
from vault_errors import emit_error, wrap_main
from vault_io import assert_within_vault
from pathlib import Path
from typing import Any, Dict, List, Optional


sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from vault.autoria.repositorio import RepositorioAutoria  # noqa: E402
from vault.kernel import construir  # noqa: E402
from vault.kernel import historia  # noqa: E402


def _raiz() -> Path:
    """La raiz del vault, resuelta al usarse."""
    return _repo().raiz


def _repo(root=None) -> RepositorioAutoria:
    """Resuelve el vault al usarse, no al importarse (AP-49)."""
    return RepositorioAutoria(construir(root))


def _history_dir() -> Path:
    return _repo().dir_historial


def _history_entries(note_path: Path) -> List[Dict[str, Any]]:
    """Entradas completas de la línea temporal unificada (snapshots + diff + git)."""
    rel = note_path.resolve().relative_to(_raiz().resolve()).as_posix()
    return historia.linea_temporal(_raiz(), rel, dir_historial=_history_dir())


def get_history(note_path: Path) -> List[str]:
    """Get all historical versions sorted newest first across all backends.

    Delega en `vault.kernel.historia.linea_temporal`: une snapshots, `.patches.jsonl`
    y commits git sin mezclar notas ni ordenar por mtime.
    """
    return [v["filename"] for v in _history_entries(note_path)]


def _compute_hash(path: Path) -> Dict[str, Any]:
    """Return MD5 + SHA1 for a file."""
    if not path.is_file():
        return emit_error("vault_diff", "FILE_NOT_FOUND", f"No existe: {_relativa(path)}")
    try:
        data = path.read_bytes()
        return {
            "ok": True,
            "path": _relativa(path),
            "hash_md5":   hashlib.md5(data).hexdigest(),
            "hash_sha1":  hashlib.sha1(data).hexdigest(),
            "size_bytes": len(data),
        }
    except Exception as e:
        return emit_error("vault_diff", "FILE_READ_ERROR", f"No se pudo leer para comparar: {e}", exception=e)


def _run_diff(
    lines_a: List[str],
    lines_b: List[str],
    label_a: str,
    label_b: str,
    context: int = 3,
    stat_only: bool = False,
) -> Dict[str, Any]:
    """Core diff engine shared by all modes."""
    matcher = difflib.SequenceMatcher(None, lines_a, lines_b)
    ratio = matcher.ratio()
    added = removed = 0
    hunks: List[Dict[str, Any]] = []

    if stat_only:
        for tag, i1, i2, j1, j2 in matcher.get_opcodes():
            if tag in ("replace", "delete"):
                removed += i2 - i1
            if tag in ("replace", "insert"):
                added += j2 - j1
    else:
        for group in matcher.get_grouped_opcodes(context):
            hunk: Dict[str, Any] = {"lines": []}
            for tag, i1, i2, j1, j2 in group:
                if tag == "equal":
                    for n, line in enumerate(lines_a[i1:i2], i1 + 1):
                        hunk["lines"].append({"op": " ", "line_a": n, "text": line})
                if tag in ("replace", "delete"):
                    for n, line in enumerate(lines_a[i1:i2], i1 + 1):
                        hunk["lines"].append({"op": "-", "line_a": n, "text": line})
                        removed += 1
                if tag in ("replace", "insert"):
                    for n, line in enumerate(lines_b[j1:j2], j1 + 1):
                        hunk["lines"].append({"op": "+", "line_b": n, "text": line})
                        added += 1
            if hunk["lines"]:
                hunks.append(hunk)

    result: Dict[str, Any] = {
        "ok": True,
        "changed": added > 0 or removed > 0,
        "similarity": round(ratio, 3),
        "lines_added": added,
        "lines_removed": removed,
        "total_lines_a": len(lines_a),
        "total_lines_b": len(lines_b),
        "compared_a": label_a,
        "compared_b": label_b,
    }
    if not stat_only:
        result["hunks"] = hunks
    return result


def _resolve_path(p: str) -> Path:
    """Resuelve una ruta del vault; fuera de él lanza ValueError (AP-36).

    superseded_by: v40.34 — antes el orden era absoluta > vault-relative >
    scripts-relative, sin contención: `--compare /etc/x --with nota.md`
    devolvía el fichero ajeno línea a línea en los hunks, y una ruta que no
    existiera en el vault se buscaba en `scripts/`. Por MCP eso es leer el
    disco del usuario desde una sesión que solo debía ver su vault. Una ruta
    absoluta sigue valiendo si cae dentro.
    """
    raiz = _raiz()
    return assert_within_vault(raiz / p, raiz)


def _relativa(p: Path) -> str:
    """La etiqueta pública de una ruta ya contenida: relativa y con `/`."""
    return p.relative_to(_raiz().resolve()).as_posix()


def _fuera_del_vault(p: str) -> Dict[str, Any]:
    # El mensaje no repite la ruta resuelta: diría qué hay fuera del vault.
    return emit_error(
        "vault_diff", "INVALID_PATH",
        f"'{p}' queda fuera del vault; vault_diff solo compara ficheros del vault.",
    )


def vault_diff(
    path: Optional[str] = None,
    version: Optional[str] = None,
    compare_a: Optional[str] = None,
    compare_b: Optional[str] = None,
    stat_only: bool = False,
    hash_only: bool = False,
    context: int = 3,
    timeline: bool = False,
) -> Dict[str, Any]:
    """
    Compare note versions or two arbitrary paths.

    Modes:
      --path                       current vs most recent historical version (snapshots/diff/git)
      --path + --version           current vs specific version ID
      --path + --timeline          full start-to-current evolution across all backends
      --compare A --with B         two explicit paths (absolute or vault-relative)
      --hash PATH                  hash only, no diff
      Any mode + --stat            stats only, no hunk content
    """
    # ── Mode: arbitrary file comparison ──────────────────────────────────────
    if compare_a is not None and compare_b is not None:
        # La contención se comprueba antes de mirar si existe, para que la
        # respuesta no revele qué hay fuera del vault.
        try:
            path_a = _resolve_path(compare_a)
        except ValueError:
            return _fuera_del_vault(compare_a)
        try:
            path_b = _resolve_path(compare_b)
        except ValueError:
            return _fuera_del_vault(compare_b)

        if hash_only:
            return {
                "ok": True,
                "a": _compute_hash(path_a),
                "b": _compute_hash(path_b),
            }

        for p in (path_a, path_b):
            if not p.is_file():
                return emit_error("vault_diff", "FILE_NOT_FOUND", f"No existe: {_relativa(p)}")

        lines_a = path_a.read_text(encoding="utf-8", errors="replace").splitlines()
        lines_b = path_b.read_text(encoding="utf-8", errors="replace").splitlines()
        return _run_diff(lines_a, lines_b, _relativa(path_a), _relativa(path_b), context, stat_only)

    # ── Mode: note vs unified history (snapshots / diff / git) ───────────────
    if path is None:
        return emit_error("vault_diff", "MISSING_REQUIRED_ARG", f"Indica --path, o bien --compare y --with")

    try:
        note_path = _resolve_path(path)
    except ValueError:
        return _fuera_del_vault(path)
    if not note_path.exists():
        return emit_error("vault_diff", "NOTE_NOT_FOUND", f"No existe la nota: {path}")

    if hash_only:
        return _compute_hash(note_path)

    rel = _relativa(note_path)
    current_text = note_path.read_text(encoding="utf-8", errors="replace")
    current_lines = current_text.splitlines()
    entries = _history_entries(note_path)
    history = [e["filename"] for e in entries]
    # D-H3: líneas de `.patches.jsonl` en cuarentena; se avisa, no se calla.
    cuarentena = historia.incidencias_diff(_history_dir(), rel)
    avisos = ({"history_warnings": [
        {"code": "HISTORY_LINE_QUARANTINED", "file": historia.archivo_patches(_history_dir(), rel).name, **i}
        for i in cuarentena]} if cuarentena else {})

    if not entries:
        out: Dict[str, Any] = {
            "ok": True,
            "path": path,
            "changed": False,
            "compared_against": None,
            "history": [],
            "message": "No historical versions found",
        }
        if timeline:
            out.update({"timeline": [], "total_versions": 0, "backends_used": []})
        out.update(avisos)
        return out

    if timeline:
        # Más antigua primero para narrar inicio → estado actual.
        cronologicas = list(reversed(entries))
        primera = cronologicas[0]
        old_text = historia.contenido_de_version(_raiz(), rel, primera, dir_historial=_history_dir())
        old_lines = (old_text or "").splitlines()
        result = _run_diff(old_lines, current_lines, primera["filename"], path, context, stat_only)
        result["history"] = history
        result["total_versions"] = len(cronologicas)
        result["first_version"] = primera["filename"]
        result["backends_used"] = list(dict.fromkeys(e["origen"] for e in cronologicas))
        result["timeline"] = [
            {
                "id": e["filename"],
                "origen": e["origen"],
                "timestamp": e["timestamp"].isoformat() if e.get("timestamp") else e.get("timestamp_str", ""),
            }
            for e in cronologicas
        ]
        result.update(avisos)
        return result

    if version is None:
        # En modo git, el commit HEAD puede coincidir byte a byte con el archivo actual:
        # saltar ese reflejo de HEAD si existe una versión previa distinta.
        target_entry = entries[0]
        for candidato in entries:
            texto_cand = historia.contenido_de_version(_raiz(), rel, candidato, dir_historial=_history_dir())
            if texto_cand is not None and texto_cand != current_text:
                target_entry = candidato
                break
    else:
        target_entry = next((e for e in entries if e["filename"] == version), None)
        if target_entry is None:
            return emit_error("vault_diff", "VERSION_NOT_FOUND", f"Versión '{version}' inexistente. Disponibles: {history}")

    old_text = historia.contenido_de_version(_raiz(), rel, target_entry, dir_historial=_history_dir())
    if old_text is None:
        return emit_error("vault_diff", "FILE_READ_ERROR", f"No se pudo recuperar el contenido de '{target_entry['filename']}'")
    old_lines = old_text.splitlines()
    result = _run_diff(old_lines, current_lines, target_entry["filename"], path, context, stat_only)
    result["history"] = history
    result["backend"] = target_entry["origen"]
    result.update(avisos)
    return result


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Vault Diff Tool — compare note versions or two files",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Ejemplos:
  # Nota vs version mas reciente en .history/
  python vault_diff.py --path "01_Projects/ans/overview.md"

  # Nota vs version especifica
  python vault_diff.py --path "01_Projects/ans/overview.md" --version "01_Projects__ans__overview-2026-05-01.md"

  # Dos ficheros del vault (relativos o absolutos, siempre dentro del vault).
  # superseded_by v40.34: el ejemplo con /tmp y scripts/ ya no vale; una ruta
  # fuera del vault devuelve INVALID_PATH (AP-36).
  python vault_diff.py --compare 07_Knowledge/a.md --with 07_Knowledge/b.md

  # Solo estadisticas (sin contenido de hunks -- mucho mas compacto para LLM)
  python vault_diff.py --path "01_Projects/ans/overview.md" --stat

  # Solo hash (verificar si cambio sin leer el archivo)
  python vault_diff.py --hash "01_Projects/ans/overview.md"

  # Hash de una nota
  python vault_diff.py --hash 07_Knowledge/a.md
""",
        allow_abbrev=False,
    )
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--path",    help="Ruta relativa de nota (vs .history/)")
    group.add_argument("--hash",    dest="hash_path", metavar="PATH",
                       help="Solo calcular hash del archivo (sin diff)")

    parser.add_argument("--version",  help="Archivo en .history/ (default: el mas reciente)")
    parser.add_argument("--compare",  metavar="FILE_A", help="Archivo A para comparacion directa")
    parser.add_argument("--with",     dest="with_file", metavar="FILE_B",
                        help="Archivo B para comparacion directa (requiere --compare)")
    parser.add_argument("--stat",     action="store_true",
                        help="Solo estadisticas (sin hunks) -- ideal para LLM")
    parser.add_argument("--timeline", action="store_true",
                        help="Evolucion completa inicio->actual uniendo snapshots, diff y git")
    parser.add_argument("--context",  type=int, default=3,
                        help="Lineas de contexto alrededor de cada cambio (default: 3)")

    args = parser.parse_args()

    if args.hash_path:
        try:
            result = _compute_hash(_resolve_path(args.hash_path))
        except ValueError:
            result = _fuera_del_vault(args.hash_path)
    elif args.compare and args.with_file:
        result = vault_diff(
            compare_a=args.compare,
            compare_b=args.with_file,
            stat_only=args.stat,
            hash_only=False,
            context=args.context,
        )
    elif args.path:
        result = vault_diff(
            path=args.path,
            version=args.version,
            stat_only=args.stat,
            context=args.context,
            timeline=args.timeline,
        )
    else:
        parser.error("Provide --path, --hash, or --compare/--with")
        return 1

    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0 if result.get("ok") else 1


if __name__ == "__main__":
    sys.exit(wrap_main(main, "vault_diff"))
