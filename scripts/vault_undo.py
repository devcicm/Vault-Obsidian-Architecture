#!/usr/bin/env python3
"""
Vault Undo Tool — Recover a note from .history/.

Lists available versions in .history/ and restores one to the vault.
Does NOT overwrite the current version — restores to a new file unless --force is used.

SP-01 applies if the restored note replaces an existing one: a change_log entry
with action=updated is written before the restore.

Usage:
    python vault_undo.py --list "01_Projects/ans/status.md"
    python vault_undo.py --restore "01_Projects/ans/status.md"
    python vault_undo.py --restore "01_Projects/ans/status.md" --version "01_Projects__ans__status-2026-07-15T09-00-00.md"
    python vault_undo.py --restore "01_Projects/ans/status.md" --force   # overwrite current
"""

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from vault_errors import emit_error, emit_fallo, wrap_main
from vault_entorno import agente_por_defecto
from vault_io import assert_within_vault, atomic_write_text, tomar_lock
from vault_lib import utcnow

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from vault.autoria.repositorio import RepositorioAutoria  # noqa: E402
from vault.kernel import construir  # noqa: E402
from vault.kernel import historia  # noqa: E402


def _raiz() -> Path:
    return _repo().raiz


def _repo(root=None) -> RepositorioAutoria:
    return RepositorioAutoria(construir(root))


def _history_dir() -> Path:
    return _repo().dir_historial


def _ruta_fuera_del_vault(path: str) -> Optional[Dict[str, Any]]:
    """AP-36: el envelope INVALID_PATH si *path* sale del vault; None si no.

    Sin esto una ruta absoluta acababa en UNEXPECTED_ERROR critical, y una con
    `../` se buscaba en .history/ como si fuera una nota del vault.
    """
    try:
        assert_within_vault(_raiz() / path, _raiz())
    except ValueError as exc:
        return emit_error("vault_undo", "INVALID_PATH", str(exc))
    return None


def get_history_versions(note_path: str) -> List[Dict[str, Any]]:
    """Return sorted list of version metadata for a note (newest first).

    Delega en `vault.kernel.historia.linea_temporal`: une snapshots, deltas
    `.patches.jsonl` y commits git sin mezclar notas ni depender de mtime.
    """
    # Sin exigir que la nota exista: la versión de una nota borrada es justo la
    # que más falta hace encontrar (CIA-A, 2026-10-10).
    raiz = _raiz()
    rel = (raiz / note_path).relative_to(raiz).as_posix()
    versions: List[Dict[str, Any]] = []
    for v in historia.linea_temporal(raiz, rel, dir_historial=_history_dir()):
        origen = v.get("origen", "snapshots")
        ts = v.get("timestamp")
        ts_iso = ts.isoformat() if ts is not None else str(v.get("timestamp_str") or "")
        if origen == "snapshots":
            try:
                st = v["path"].stat()
            except OSError:
                continue
            versions.append({
                "filename": v["filename"],
                "origen": origen,
                "size_bytes": st.st_size,
                "modified": datetime.fromtimestamp(st.st_mtime, tz=timezone.utc).isoformat(),
                "timestamp": ts_iso,
                "_entry": v,
            })
        else:
            versions.append({
                "filename": v["filename"],
                "origen": origen,
                "size_bytes": int(v.get("size_bytes") or 0),
                "modified": ts_iso,
                "timestamp": ts_iso,
                "_entry": v,
            })
    return versions


#: Espera máxima por el lock de la nota; la misma que vault_write y vault_append.
_LOCK_TIMEOUT = 10.0


def _guardar_version_actual(note_path: Path) -> str:
    """Copia la versión actual a .history/ antes de taparla (CIA-A).

    El cuerpo vive en `vault_io.guardar_version_actual` (el dueño único):
    aquí solo se conserva el nombre que ya usaban `vault_merge` y esta tool.
    """
    from vault_io import guardar_version_actual

    return guardar_version_actual(note_path)


def _restore_change_log(note_path: str, version_filename: str, agent: str,
                        action: str = "updated") -> str:
    """Write SP-01 entry before restoring. Returns entry id.

    `created` cuando la nota no existía (se restaura una borrada); `updated` si
    se tapa una existente.
    """
    from vault_change_log import vault_change_log_add

    result = vault_change_log_add(
        action=action,
        path=note_path,
        reason=f"Restored from .history/{version_filename}",
        agent=agent,
    )
    if not result.get("ok"):
        raise RuntimeError(f"vault_change_log_add failed: {result}")
    return result["id"]


def vault_undo(
    path: str,
    version: Optional[str] = None,
    force: bool = False,
    dry_run: bool = False,
    agent: str = "claude",
) -> Dict[str, Any]:
    """
    Restore a note from .history/.

    By default restores to a NEW file: <note>-restored-<timestamp>.md
    With --force: overwrites the current note (SP-01 change_log entry is written).

    Args:
        path: vault-relative note path
        version: specific version filename in .history/ (default: most recent)
        force: overwrite current note instead of creating restored copy
        dry_run: don't write anything, just report what would happen
        agent: agent name for change_log
    """
    fuera = _ruta_fuera_del_vault(path)
    if fuera:
        return fuera

    vault_root = _raiz()
    note_path = vault_root / path

    versions = get_history_versions(path)
    if not note_path.exists() and not versions:
        return emit_error(
            "vault_undo", "NOTE_NOT_FOUND",
            f"No existe la nota: {path}",
        )
    if not versions:
        return emit_error(
            "vault_undo", "HISTORY_NOT_FOUND",
            f"No se encontraron versiones en .history/ para: {path}",
        )

    rel_posix = note_path.relative_to(vault_root).as_posix()
    if version is None:
        target = versions[0]
        # CRUD-1 (2026-11-29): tras `vault_delete` la versión más reciente es
        # el commit del borrado, donde el fichero ya no existe; elegirla
        # devolvía FILE_READ_ERROR. Se toma la más reciente que tenga
        # contenido y, si la nota existe, que difiera de la actual.
        actual_txt = (note_path.read_text(encoding="utf-8", errors="replace")
                      if note_path.exists() else None)
        if target.get("origen") == "git" or actual_txt is None:
            for cand in versions:
                txt = historia.contenido_de_version(
                    vault_root, rel_posix, cand.get("_entry") or cand, dir_historial=_history_dir()
                )
                if txt is not None and txt != actual_txt:
                    target = cand
                    break
    else:
        target = next((v for v in versions if v["filename"] == version), None)
        if target is None:
            available = [v["filename"] for v in versions]
            return emit_error(
                "vault_undo", "VERSION_NOT_FOUND",
                f"Version '{version}' no encontrada. Disponibles: {available}",
            )

    restored_content = historia.contenido_de_version(
        vault_root, rel_posix, target.get("_entry") or target, dir_historial=_history_dir()
    )
    if restored_content is None:
        return emit_error(
            "vault_undo", "FILE_READ_ERROR",
            f"No se pudo reconstruir el contenido de la version '{target['filename']}'",
            pista="Listar las versiones con --list y elegir una con --version.",
        )

    if not note_path.exists():
        # CIA-A: la nota se borró (`vault_delete` guardó su versión). Vuelve a
        # su sitio: no hay nada que tapar, así que no hace falta `--force` ni
        # una copia `-restored-`. SP-01 lo anota como creación.
        if not dry_run:
            _restore_change_log(path, target["filename"], agent, action="created")
            atomic_write_text(note_path, restored_content)
        return {
            "ok": True,
            "action": "restored_deleted",
            "note": path,
            "restored_from": target["filename"],
            "restored_at": utcnow(),
            "versions_restored": 1,
            "dry_run": dry_run,
        }

    if force:
        previous_saved_as = None
        if not dry_run:
            # Bajo el lock de la nota: un vault_append concurrente no se pierde
            # bajo la versión restaurada (F1). Y la actual se guarda antes de
            # taparla, o un undo equivocado no tendría vuelta (CIA-A).
            lock = tomar_lock(note_path, _LOCK_TIMEOUT)
            if lock is None:
                return {
                    **emit_error(
                        "vault_undo", "NOTE_LOCKED",
                        f"Otro escritor tiene {path}; no se restauró nada.",
                    ),
                    "path": path,
                }
            with lock:
                previous_saved_as = _guardar_version_actual(note_path)
                _restore_change_log(path, target["filename"], agent)
                atomic_write_text(note_path, restored_content)
        return {
            "ok": True,
            "action": "overwritten",
            "note": path,
            "restored_from": target["filename"],
            "previous_saved_as": previous_saved_as,
            "restored_at": utcnow(),
            "versions_restored": 1,
            "dry_run": dry_run,
        }
    else:
        timestamp = datetime.now(timezone.utc).strftime(historia.FORMATO)
        stem = note_path.stem
        restored_name = f"{stem}-restored-{timestamp}.md"
        restored_path = note_path.parent / restored_name

        if not dry_run:
            _restore_change_log(path, target["filename"], agent)
            atomic_write_text(restored_path, restored_content)

        return {
            "ok": True,
            "action": "restored_as_new",
            "note": path,
            "restored_from": target["filename"],
            "restored_to": str(restored_path.relative_to(vault_root)).replace("\\", "/"),
            "restored_at": utcnow(),
            "versions_restored": 1,
            "dry_run": dry_run,
        }


def vault_undo_list(path: str) -> Dict[str, Any]:
    """List available versions in .history/ for a note."""
    fuera = _ruta_fuera_del_vault(path)
    if fuera:
        return fuera
    versions = get_history_versions(path)
    if not versions:
        return emit_error(
            "vault_undo", "HISTORY_NOT_FOUND",
            f"No se encontraron versiones en .history/ para: {path}",
        )
    public_versions = [
        {k: val for k, val in v.items() if k != "_entry"}
        for v in versions
    ]
    return {
        "ok": True,
        "note": path,
        "versions": public_versions,
        "total": len(public_versions),
    }


def _operaciones_del_vault(limite: int = 20) -> dict:
    """Las operaciones del vault, de la más reciente a la más antigua.

    Cada operación que escribe deja un commit en el repo del vault (la capa de
    `vault.kernel.vcs`): este listado es el "qué se ha hecho aquí" con fecha y
    autor, y de ahí se elige el punto al que volver.
    """
    from vault_vcs import commits_con_estado, hay_repo
    from vault_raiz import get_vault_root

    raiz = get_vault_root()
    if not hay_repo(raiz):
        return {"ok": False, "tool": "vault_undo", "action": "commits",
                "error_code": "NO_HAY_REPO",
                "message": "este vault no tiene repositorio git: no hay "
                           "operaciones versionadas"}
    operaciones, error = commits_con_estado(raiz, limite)
    if error:
        # Git no pudo leer el historial: «0 operaciones» sería un fallo
        # disfrazado de respuesta (AP-51). Medido el 2026-11-08 con un repo
        # de otra cuenta: la lista salía vacía y parecía limpia.
        return {"ok": False, "tool": "vault_undo", "action": "commits",
                "error_code": "GIT_NO_RESPONDIO",
                "message": "git no pudo leer el historial del vault: " + error}
    return {"ok": True, "tool": "vault_undo", "action": "commits",
            "operations": operaciones, "total": len(operaciones),
            "message": f"{len(operaciones)} operacion(es) versionada(s)"}


def _reparar_indice() -> dict:
    """El verbo de reparación del dueño del versionado, por la CLI del vault.

    Un vault anterior a la capa de git lleva en su índice lo que hoy la
    política ignora. Esto retira esos ficheros del índice (`git rm
    --cached`, el árbol no se toca) y lo deja en un commit con su cifra. En
    un vault que ya cumple la política responde `cero` y no escribe nada.
    """
    from vault_vcs import hay_repo, reparar_indice
    from vault_raiz import get_vault_root

    raiz = get_vault_root()
    base = reparar_indice(raiz)
    resultado = {"ok": bool(base.get("reparado")), "tool": "vault_undo",
                 "action": "reparar-indice", **base}
    if not resultado["ok"]:
        # Dos fallos distintos: git no respondió (no sabemos nada del índice)
        # y la reparación se quedó a medias. No se mezclan (AP-51).
        resultado.setdefault(
            "error_code",
            "GIT_NO_RESPONDIO" if base.get("git_no_respondio")
            else "REPARACION_NO_PUDO")
        resultado.setdefault("message",
                             resultado.get("motivo", "la reparacion no termino"))
    elif resultado.get("cero"):
        resultado["message"] = ("el indice ya cumple la politica: nada que "
                                "destrackear, nada escrito")
    else:
        resultado["message"] = (f"{len(resultado.get('destrackeados', []))} "
                                "fichero(s) fuera del indice; arbol intacto; "
                                "commit de reparacion en `vault_undo --commits`")
    return resultado


def _volver_a(sha: str, dry_run: bool, agent: str, forzar: bool = False) -> dict:
    """Vuelve el vault al estado de un commit (el deshacer de vault).

    **Sin verbos destructivos de git**: el commit se LEE (`git archive` es
    lectura) y el contenido se aplica por el write path —cada nota que vuelve
    a su estado anterior se versiona antes—, y lo que sobra se borra por la
    vía de `vault_delete` (con su motivo y su registro), no con un `checkout`.

    **No trunca:** lo que existe ahora y no estaba en ese commit se DECLARA
    siempre; solo con `--force` desaparece.
    """
    from vault_vcs import (commits as operaciones_del_vault,
                                  contenido_del_commit, es_hash,
                                  ficheros_del_repo, hay_repo)
    from vault_raiz import get_vault_root

    raiz = get_vault_root()
    if not hay_repo(raiz):
        return {"ok": False, "tool": "vault_undo", "action": "to",
                "error_code": "NO_HAY_REPO",
                "message": "este vault no tiene repositorio git"}
    if not es_hash(sha):
        return {"ok": False, "tool": "vault_undo", "action": "to",
                "error_code": "INVALID_ARGS",
                "message": f"'{sha}' no tiene forma de hash de git"}
    if dry_run:
        operaciones = operaciones_del_vault(raiz, 200)
        return {"ok": True, "tool": "vault_undo", "action": "to", "dry_run": True,
                "sha": sha,
                "existe": any(o["sha"].startswith(sha) for o in operaciones),
                "operations": operaciones[:20]}

    contenido = contenido_del_commit(raiz, sha)
    if contenido is None:
        return {"ok": False, "tool": "vault_undo", "action": "to",
                "error_code": "COMMIT_ILEGIBLE",
                "message": f"no se pudo leer el árbol de {sha}"}

    from vault_io import atomic_write_text, guardar_version_actual

    # Lo que hay ahora y no estaba entonces: se declara (y con --force se
    # borra por la vía de `vault_delete`: con motivo y con registro).
    estado = ficheros_del_repo(raiz)
    fuera = sorted(
        (set(estado["versionados"]) - set(contenido))
        | (set(estado["sin_rastrear"]) - set(contenido))
    )

    restaurados = []
    for relativo, texto in sorted(contenido.items()):
        destino = raiz / relativo
        if not destino.exists() or not destino.is_file():
            continue
        actual = destino.read_text(encoding="utf-8", errors="replace")
        if actual == texto:
            continue
        guardar_version_actual(destino)
        atomic_write_text(destino, texto)
        restaurados.append(relativo)

    borrados = []
    if forzar:
        from vault_delete import vault_delete

        for relativo in fuera:
            destino = raiz / relativo
            if not destino.is_file():
                continue
            r = vault_delete(path=relativo.replace("\\", "/"),
                             reason=f"deshacer de vault: el commit {sha} no lo tenia",
                             agent=agent)
            if r.get("ok"):
                borrados.append(relativo)

    resultado = {"ok": True, "tool": "vault_undo", "action": "to", "sha": sha,
                 "restaurados": restaurados,
                 "quedan_fuera_del_commit": fuera,
                 "borrados": borrados, "forzado": bool(forzar)}
    # El propio deshacer queda registrado (SP-01): una vuelta atrás que no
    # se ve en el change-log es una vuelta atrás que nadie puede auditar.
    try:
        from vault_change_log import vault_change_log_add

        vault_change_log_add(
            action="updated",
            path="(vault completo)",
            reason=f"deshacer de vault: el vault vuelve al commit {sha}",
            agent=agent,
        )
    except (OSError, ValueError):  # noqa: BLE001 - el registro no puede impedir el deshacer
        pass
    return resultado


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Vault Undo — recover notes from .history/",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Ejemplos:
  # Listar versiones disponibles
  python vault_undo.py --list "01_Projects/ans/status.md"

  # Restaurar la version mas reciente como nuevo archivo
  python vault_undo.py --restore "01_Projects/ans/status.md"

  # Restaurar version especifica como nuevo archivo
  python vault_undo.py --restore "01_Projects/ans/status.md" --version "01_Projects__ans__status-2026-07-15T09-00-00.md"

  # Restaurar sobreescribiendo la nota actual (SP-01: genera change_log)
  python vault_undo.py --restore "01_Projects/ans/status.md" --force

  # Simular sin escribir nada
  python vault_undo.py --restore "01_Projects/ans/status.md" --dry-run

  # Traer el indice a la politica (vaults anteriores a la capa de git)
  python vault_undo.py --reparar-indice

Notas:
  - Sin --force: restaura como <nota>-restored-<timestamp>.md (no sobreescribe)
  - Con --force: sobreescribe la nota actual y escribe entrada en change-log (SP-01)
  - Solo funciona para notas que fueron editadas con vault_write (que crea el .history/)
""",
        allow_abbrev=False,
    )
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--list", dest="list_path", metavar="PATH",
                       help="Listar versiones disponibles en .history/ para esta nota")
    group.add_argument("--restore", dest="restore_path", metavar="PATH",
                       help="Restaurar una version desde .history/")
    group.add_argument("--commits", dest="commits", action="store_true",
                       help="Listar las operaciones del vault (los commits)")
    group.add_argument("--to", dest="to_commit", metavar="SHA",
                       help="Volver el vault al estado de un commit")
    group.add_argument("--reparar-indice", dest="reparar_indice",
                       action="store_true",
                       help="Retirar del indice lo volatil que la politica "
                            "ignora (rm --cached; el arbol no se toca); "
                            "idempotente, respuesta 'cero' si ya cumple")

    parser.add_argument("--version", dest="version",
                        help="Filename exacto en .history/ (default: la mas reciente)")
    parser.add_argument("--force", action="store_true",
                        help="Sobrescribir la nota actual en lugar de crear copia")
    parser.add_argument("--dry-run", action="store_true",
                        help="Solo reportar lo que haria, sin escribir nada")
    parser.add_argument("--limite", type=int, default=20,
                        help="Cuantas operaciones listar con --commits (default: 20)")
    parser.add_argument("--agent", default=agente_por_defecto(),
                        help="Nombre del agente para change-log (default: VAULT_AGENT o claude)")

    args = parser.parse_args()

    if args.reparar_indice:
        result = _reparar_indice()
    elif args.commits:
        result = _operaciones_del_vault(args.limite)
    elif args.to_commit:
        result = _volver_a(args.to_commit, args.dry_run, args.agent, args.force)
    elif args.list_path:
        result = vault_undo_list(args.list_path)
    else:
        result = vault_undo(
            path=args.restore_path,
            version=args.version,
            force=args.force,
            dry_run=args.dry_run,
            agent=args.agent,
        )

    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0 if result.get("ok") else 1


if __name__ == "__main__":
    sys.exit(wrap_main(main, "vault_undo"))
