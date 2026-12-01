#!/usr/bin/env python3
"""
Vault History Compact Tool — Rotate .history/ versions per note.

Keeps the N most recent versions per note in .history/, deleting the rest.
Default N=10 as documented in the standard changelog (v39).

Usage:
    python vault_history_compact.py              # interactive: shows what would be deleted
    python vault_history_compact.py --apply     # actually delete old versions
    python vault_history_compact.py --apply --keep 5
    python vault_history_compact.py --note "01_Projects/ans/status.md"
    python vault_history_compact.py --apply --note "01_Projects/ans/status.md"
"""

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

from vault_errors import con_huella, con_plan_aceptado, emit_error, wrap_main
from vault_io import get_vault_root
from vault_lib import Config, utcnow


from vault.kernel import historia  # noqa: E402


DEFAULT_KEEP = 10


def _raiz() -> Path:
    return get_vault_root()


def _history_dir() -> Path:
    return _raiz() / Config.HISTORY_DIR


def _note_stem_from_history_filename(filename: str) -> str:
    """Extract note stem from a .history/ filename.

    Format: {folder__note_stem}-{timestamp}.md
    The stem is the part between the last '__' before the timestamp and the first '-'.
    But timestamps have T and - separators, so we need to parse carefully.

    Actually the format is: folder__stem-YYYY-MM-DDTHH-MM-SS.md
    The timestamp starts with a date, so we find the last occurrence of
    the pattern -YYYY (date prefix).
    """
    without_ext = filename[:-3]
    match = without_ext.rfind("-20")
    if match > 0:
        return without_ext[:match]
    return without_ext


def _parse_history_filename(filename: str) -> Dict[str, Any]:
    """Parse metadata from a .history/ filename.

    Lee las dos formas que escribe `vault_undo._guardar_version_actual`:
    `{stem}-{ts}.md` y, con dos versiones en el mismo segundo, `{stem}-{ts}-{n}.md`.
    Sin la segunda, esa versión salía sin fecha y con `-n` pegado al stem: otra
    nota para quien agrupa. `secuencia` ordena las del mismo segundo.
    """
    # superseded_by: vault.kernel.historia.parsear (v41.3). Se conserva la
    # función porque `vault_arquitectura_en` y los tests la llaman.
    return historia.parsear(filename)


def get_notes_with_history() -> Dict[str, List[Dict[str, Any]]]:
    """Group all history files by their note stem (folder__stem)."""
    history_dir = _history_dir()
    if not history_dir.exists():
        return {}

    grouped: Dict[str, List[Dict[str, Any]]] = {}
    for f in history_dir.iterdir():
        if not f.is_file() or not f.name.endswith(".md"):
            continue
        meta = _parse_history_filename(f.name)
        key = meta["stem"]
        if key not in grouped:
            grouped[key] = []
        grouped[key].append({
            "filename": f.name,
            "timestamp": meta["timestamp"],
            "secuencia": meta["secuencia"],
            "size_bytes": f.stat().st_size,
        })

    for versions in grouped.values():
        versions.sort(key=lambda x: (x["timestamp"] or datetime.min.replace(tzinfo=timezone.utc),
                                     x["secuencia"]), reverse=True)

    return grouped


def vault_history_compact(
    keep: int = DEFAULT_KEEP,
    note_path: str = None,
    apply: bool = False,
    dry_run: bool = True,
) -> Dict[str, Any]:
    """
    Analyze and optionally prune .history/ versions per note.

    Args:
        keep: number of versions to keep per note (default: 10)
        note_path: if provided, only process this specific note
        apply: if True, actually delete the old versions
        dry_run: if True (default), only report without deleting
    """
    # D-H7: `keep=0` borraba todo el historial de cada nota (incluida la única
    # versión que `vault_undo` podía restaurar). El mínimo es una versión.
    if isinstance(keep, bool) or not isinstance(keep, int) or keep < 1:
        return emit_error(
            "vault_history_compact", "INVALID_VALUE",
            f"--keep debe ser un entero >= 1 (recibido: {keep!r}); "
            "borrar todo el historial no es una compactación",
        )
    grouped = get_notes_with_history()
    if not grouped:
        return {
            "ok": True,
            "action": "none",
            "message": "No history files found in .history/",
            "total_notes": 0,
            "total_versions": 0,
            "versions_deleted": 0,
            "space_freed_bytes": 0,
        }

    if note_path:
        # D-H4: la misma clave que escribe el historial (`historia.clave`).
        rel = str(note_path).replace("\\", "/")
        key = historia.clave(rel)
        if key not in grouped:
            key = historia.clave_legada_propia(_history_dir(), rel) or key
        if key not in grouped:
            return emit_error(
                "vault_history_compact", "HISTORY_NOT_FOUND",
                f"No se encontraron versiones en .history/ para: {note_path}",
            )
        grouped = {key: grouped[key]}

    total_deleted = 0
    space_freed = 0
    deleted_files: List[Dict[str, Any]] = []
    failed_files: List[Dict[str, Any]] = []
    notes_processed = 0

    for key, versions in grouped.items():
        if len(versions) <= keep:
            continue

        notes_processed += 1
        to_delete = versions[keep:]
        for v in to_delete:
            if apply:
                history_file = _history_dir() / v["filename"]
                try:
                    history_file.unlink()
                    total_deleted += 1
                    space_freed += v["size_bytes"]
                    deleted_files.append({
                        "filename": v["filename"],
                        "note_key": key,
                        "size_bytes": v["size_bytes"],
                    })
                except OSError as exc:
                    # D-H7: antes `pass`: el informe decía "applied" con
                    # versiones que seguían en disco.
                    failed_files.append({"filename": v["filename"], "note_key": key,
                                         "error": f"{type(exc).__name__}: {exc}"})
            else:
                total_deleted += 1
                space_freed += v["size_bytes"]
                deleted_files.append({
                    "filename": v["filename"],
                    "note_key": key,
                    "size_bytes": v["size_bytes"],
                })

    action = "applied" if apply else "dry_run"
    if failed_files:
        return {
            "ok": False,
            "error_code": "FILE_WRITE_ERROR",
            "error": f"No se pudieron borrar {len(failed_files)} versiones de .history/",
            "action": "partial",
            "keep": keep,
            "total_versions_deleted": total_deleted,
            "space_freed_bytes": space_freed,
            "deleted_files": deleted_files[:50],
            "failed_files": failed_files[:50],
            "dry_run": False,
        }
    return {
        "ok": True,
        "action": action,
        "keep": keep,
        "total_notes_with_history": len(grouped),
        "notes_above_threshold": notes_processed,
        "total_versions_deleted": total_deleted,
        "space_freed_bytes": space_freed,
        "deleted_files": deleted_files[:50],
        "dry_run": not apply,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Vault History Compact — rotate .history/ versions",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Ejemplos:
  # Ver que se borraria (dry-run, default)
  python vault_history_compact.py

  # Aplicar el pruning (borrar versiones antiguas)
  python vault_history_compact.py --apply

  # Mantener solo 5 versiones por nota
  python vault_history_compact.py --apply --keep 5

  # Solo compactar una nota especifica
  python vault_history_compact.py --apply --note "01_Projects/ans/status.md"

Notas:
  - Default: mantiene 10 versiones por nota (N=10, como documenta v39 changelog)
  - --apply es requerido para que algo sea borrado de verdad
  - Los archivos se borran directamente (no van a .trash/)
  - El analisis es por stem de nota: todas las versiones de la misma nota
    (mismo path original) se agrupan juntas
""",
        allow_abbrev=False,
    )
    parser.add_argument("--keep", type=int, default=DEFAULT_KEEP,
                        help=f"Numero de versiones a mantener por nota (default: {DEFAULT_KEEP})")
    parser.add_argument("--note", dest="note_path",
                        help="Solo procesar esta nota especifica")
    parser.add_argument("--apply", action="store_true",
                        help="Aplicar el pruning (sin esto solo hace dry-run)")
    parser.add_argument("--accept-plan", dest="accept_plan", metavar="PLAN_ID",
                        help="escribe solo si el ensayo actual tiene este plan_id (el que publicó el ensayo); si no, PLAN_CHANGED y no escribe nada (RSC-1). Implica --apply")

    args = parser.parse_args()

    def correr(apply: bool) -> Dict[str, Any]:
        return vault_history_compact(keep=args.keep, note_path=args.note_path, apply=apply)

    if args.accept_plan:
        result = con_plan_aceptado("vault_history_compact", args.accept_plan,
                                   lambda: correr(False), lambda: correr(True))
    elif args.apply:
        result = correr(True)
    else:
        result = con_huella(correr(False))
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0 if result.get("ok") else 1


if __name__ == "__main__":
    sys.exit(wrap_main(main, "vault_history_compact"))
