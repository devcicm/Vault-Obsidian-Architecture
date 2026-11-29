#!/usr/bin/env python3

"""

Vault Migrate Rollback — Surgical undo of vault_migrate_docs



Reads _report-{project}-{date}.md as a reversal map and removes ONLY

the notes and stubs created by that migration. The rest of the vault is

untouched. Source files in source_path are never modified.



Usage:

    python vault_migrate_rollback.py --report_path "10_Migrated/_report-ans-2026-05-06.md" --confirm false

    python vault_migrate_rollback.py --report_path "10_Migrated/_report-ans-2026-05-06.md" --confirm true

"""


import argparse

import json

import re
# El patrón del wikilink vive en `vault_regex` (AP-50): aquí sólo se le
# antepone el ancla de la fila de tabla o de la flecha.
from vault_regex import PATRON_WIKILINK

import sys

from vault_errors import emit_error, wrap_main

from pathlib import Path

from typing import Any, Dict, List, Tuple


from vault_io import assert_within_vault, atomic_write_json


sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from vault.ciclo_de_vida.repositorio import RepositorioCicloDeVida  # noqa: E402
from vault.kernel import construir  # noqa: E402


def _raiz() -> Path:
    """La raiz del vault, resuelta al usarse."""
    return _repo().raiz


def _repo(root=None) -> RepositorioCicloDeVida:
    """Resuelve el vault al usarse, no al importarse (AP-49)."""
    return RepositorioCicloDeVida(construir(root))


def _index_file() -> Path:
    return _repo().indice_busqueda


def parse_report(report_path: Path) -> Tuple[List[str], List[str]]:

    """Parse migration report and return (distributed_paths, stub_paths)."""

    content = report_path.read_text(encoding="utf-8", errors="ignore")


    # Parse "## Archivos Distribuidos" table: | `name` | [[destPath]] | relevance |

    distributed = [

        m.strip()

        for m in re.findall(r"\|\s*`[^`]+`\s*\|\s*" + PATRON_WIKILINK + r"\s*\|", content)

    ]


    # Parse "## Stubs Creados": - `name` → [[stubPath]]

    stubs = [

        m.strip()

        for m in re.findall(r"→\s*" + PATRON_WIKILINK, content)

    ]


    return distributed, stubs


#: A conflict line written by `vault_migrate_docs` since 2026-11-04:
#: - `name` → `destPath` ya existía y **se dejó como estaba**; ...
_PATRON_CONFLICTO = re.compile(r"→\s*`([^`]+)`\s*ya existía")


def parse_conflicts(report_path: Path) -> List[str]:
    """Destinations the migration found already taken and left untouched.

    They are also listed in `## Archivos Distribuidos`, the table the rollback
    reads, so deleting every row there removed files the migration did not
    create, owner edits included (2026-11-17). The `## Conflictos` section is
    the migration's own statement of what it did not write; nothing is guessed.
    """
    content = report_path.read_text(encoding="utf-8", errors="ignore")
    return [m.strip() for m in _PATRON_CONFLICTO.findall(content)]


def _stub_de(ruta: str) -> str:
    carpeta, _, nombre = ruta.rpartition("/")
    return f"{carpeta}/_stub-{nombre}" if carpeta else f"_stub-{nombre}"


def remove_from_index(paths_to_remove: List[str]) -> int:

    """Remove entries from search-index.json. Returns count removed."""

    try:

        with open(_index_file(), "r", encoding="utf-8") as f:

            index = json.load(f)

    except (FileNotFoundError, json.JSONDecodeError):

        return 0


    paths_set = set(paths_to_remove)

    original_count = len(index.get("notes", []))

    index["notes"] = [n for n in index.get("notes", []) if n.get("path") not in paths_set]

    removed = original_count - len(index["notes"])


    # atomic_write_* y no `open(..., "w")`: el escaneo de secretos, el
    # saneado de encoding y el temp+replace viven ahí. Escribir en crudo los
    # esquivaba los tres (AP-36) y dejaba la nota a medias si el proceso moría.
    atomic_write_json(_index_file(), index)


    return removed


def vault_migrate_rollback(report_path_str: str, confirm: bool = False) -> Dict[str, Any]:

    """

    Undo a vault_migrate_docs migration using its report as a reversal map.



    Args:

        report_path_str: Relative path to the migration report (e.g. '10_Migrated/_report-ans-2026-05-06.md')

        confirm: If False, returns a preview without deleting. If True, executes the rollback.



    Returns:

        Dict with rollback result or preview.

    """

    try:
        report_path = assert_within_vault(_raiz() / report_path_str, _raiz())
    except ValueError as exc:
        return emit_error("vault_migrate_rollback", "INVALID_PATH", str(exc))


    if not report_path.exists():

        return emit_error("vault_migrate_rollback", "FILE_NOT_FOUND", f"Report not found: {report_path_str}")


    distributed_paths, stub_paths = parse_report(report_path)

    all_paths = distributed_paths + stub_paths


    if not all_paths:

        return {

            # PARSE_FAILED, not INDEX_NOT_FOUND: rebuilding indexes (that
            # code's recovery) cannot repair a migration report (2026-11-17).
            **emit_error("vault_migrate_rollback", "PARSE_FAILED",
                         "No files found in report — report may be empty or malformed.",
                         pista="Check that the report has '## Archivos Distribuidos' and '## Stubs Creados' sections."),

            "hint": "Check that the report has '## Archivos Distribuidos' and '## Stubs Creados' sections.",

        }


    # What the migration found and did not write stays: the destination and
    # the stub that already pointed to it belong to the earlier state.
    kept_conflicts = parse_conflicts(report_path)
    conservados = set(kept_conflicts) | {_stub_de(p) for p in kept_conflicts}
    kept_stubs = [p for p in stub_paths if p in conservados]
    all_paths = [p for p in all_paths if p not in conservados]

    resolved_paths = []
    for p in all_paths:
        try:
            resolved_paths.append((p, assert_within_vault(_raiz() / p, _raiz())))
        except ValueError as exc:
            return emit_error(
                "vault_migrate_rollback",
                "INVALID_PATH",
                f"AP-36: ruta fuera del vault en el reporte de migración ({p!r}): {exc}",
            )

    existing_files = [rp for _, rp in resolved_paths if rp.exists()]

    not_found = [p for p, rp in resolved_paths if not rp.exists()]


    if not confirm:

        return {

            "ok": True,

            "preview": True,

            "reportPath": report_path_str,

            "toDelete": [f.relative_to(_raiz()).as_posix() for f in existing_files],

            "notFound": not_found,

            "keptConflicts": kept_conflicts,

            "keptConflictStubs": kept_stubs,

            "totalInReport": len(all_paths),

            "existingFiles": len(existing_files),

            "message": (

                f"Preview: {len(existing_files)} files would be deleted "

                f"({len(not_found)} already missing). "

                f"Run with confirm=true to execute."

            ),

        }


    # Execute rollback

    deleted = []

    errors = []


    for f in existing_files:

        try:

            f.unlink()

            deleted.append(f.relative_to(_raiz()).as_posix())

        except Exception as e:

            errors.append({"path": f.relative_to(_raiz()).as_posix(), "error": str(e)})


    # Remove only actually deleted entries from search index
    index_removed = remove_from_index(deleted) if deleted else 0


    # Delete the report itself, but only when the migration is fully undone.
    # The report is the only map back: deleting it while some of its entries
    # were not found (or failed to delete) left the rest of the migration
    # impossible to undo. That is what a report from the Windows version
    # before QA-FL-02 did, whose links had lost every separator: 0 files
    # deleted, report deleted. Paths are never guessed; the report stays so
    # it can be corrected and the rollback run again.

    report_deleted = False

    report_kept_because = None

    if not_found or errors:

        report_kept_because = (
            f"{len(not_found)} entries not found and {len(errors)} errors; "
            f"the report is kept so the rollback can be completed"
        )

    else:

        try:

            report_path.unlink()

            report_deleted = True

        except OSError:

            pass


    return {

        "ok": True,

        "preview": False,

        "deleted": deleted,

        "deletedCount": len(deleted),

        "notFound": not_found,

        "keptConflicts": kept_conflicts,

        "keptConflictStubs": kept_stubs,

        "errors": errors,

        "indexEntriesRemoved": index_removed,

        "reportDeleted": report_deleted,

        "reportKeptBecause": report_kept_because,

        "message": (

            f"Rollback complete: {len(deleted)} files removed, "

            f"{index_removed} index entries removed."

            if report_kept_because is None else

            f"Rollback incomplete: {len(deleted)} files removed, "

            f"{index_removed} index entries removed; {report_kept_because} "

            f"(see notFound and errors)."

        ),

    }


def main():

    parser = argparse.ArgumentParser(

        description="Vault Migrate Rollback -- Surgical undo of vault_migrate_docs",

        formatter_class=argparse.RawDescriptionHelpFormatter,

        epilog="""

Ejemplos:

  python vault_migrate_rollback.py --report_path "10_Migrated/_report-ans-2026-05-06.md" --confirm false

  python vault_migrate_rollback.py --report_path "10_Migrated/_report-ans-2026-05-06.md" --confirm true

  python vault_migrate_rollback.py --report_path "10_Migrated/_report-mi-api-2026-04-01.md" --confirm true



Notas:

  - VAULT_ROOT se detecta automaticamente desde la ubicacion del script

  - --confirm false (default) muestra preview sin borrar nada

  - --confirm true ejecuta el rollback: borra notas, stubs y actualiza el indice

  - Solo elimina archivos creados por esa migracion especifica

  - El informe solo se borra si la reversion es completa; con notFound o errors se conserva

""",

        allow_abbrev=False,
    )

    parser.add_argument(

        "--report_path",

        required=True,

        help="Relative path to migration report (e.g. '10_Migrated/_report-ans-2026-05-06.md')",

    )

    parser.add_argument(

        "--confirm",

        type=lambda x: x.lower() == "true",

        default=False,

        help="If false (default), shows preview only. If true, executes the rollback.",

    )


    args = parser.parse_args()

    result = vault_migrate_rollback(args.report_path, args.confirm)

    print(json.dumps(result, indent=2, ensure_ascii=False))

    return 0 if result["ok"] else 1


if __name__ == "__main__":

    sys.exit(wrap_main(main, "vault_migrate_rollback"))

