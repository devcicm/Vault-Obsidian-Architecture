#!/usr/bin/env python3
"""
Vault Delete Tool — Delete a note with SP-01 enforcement.

SP-01 exige que antes de eliminar cualquier nota se registre en change-log.
Esta tool lo hace automatico: si no hay entrada de deleted para esta nota,
la crea ANTES de borrar (SP-01), y luego elimina.

Usage:
    python vault_delete.py --path "07_Knowledge/old-note.md" --reason "Duplicate of glossary/jwt.md"
    python vault_delete.py --path "07_Knowledge/old-note.md" --reason "Outdated" --dry-run
    python vault_delete.py --path "07_Knowledge/old-note.md" --reason "Outdated" --trash-only
"""

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from vault_errors import emit_error, fuera_de_sesion, wrap_main
from vault_entorno import agente_por_defecto
from vault_io import (
    actualizar_indices_de_dominio, assert_within_vault, atomic_write_json, atomic_write_text,
    is_snapshot_path, refrescar_grafo, tomar_lock,
    motivo_proteccion_nota,  # guard único AP-73/AP-75/no_borrar/inmutable
    nota_no_se_borra,  # politica de no-borrado del vault
    nota_es_inmutable, PoliticaInvalidaError,  # politica de inmutabilidad del vault
    NotaInmutableError,
)
from vault_lib import desenlazar_enlaces, indice_de_nombres, reescribir_enlaces
from vault_registry import es_artefacto_derivado
from vault_move import notas_que_enlazan, refrescar_seccion
from vault_quarantine import vault_quarantine_add  # puerto `poner_en_cuarentena`

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from vault.autoria.repositorio import RepositorioAutoria  # noqa: E402
from vault.kernel import construir  # noqa: E402
from vault.kernel import historia  # noqa: E402


def _raiz() -> Path:
    return _repo().raiz


def _repo(root=None) -> RepositorioAutoria:
    return RepositorioAutoria(construir(root))


def _already_deleted(path: str) -> bool:
    """Check if a change_log entry with action=deleted already exists for this path."""
    from vault_change_log import vault_change_log_query

    result = vault_change_log_query(action_filter="deleted")
    if not result.get("ok"):
        return False
    entries = result.get("entries", [])
    path_normalized = path.replace("\\", "/")
    return any(
        e.get("path", "").replace("\\", "/") == path_normalized
        for e in entries
    )


def _write_deleted_entry(path: str, reason: str, agent: str) -> str:
    """Write SP-01 change_log entry via vault_change_log_add. Returns entry id."""
    from vault_change_log import vault_change_log_add

    result = vault_change_log_add(
        action="deleted",
        path=path,
        reason=reason,
        agent=agent,
    )
    if not result.get("ok"):
        raise RuntimeError(f"vault_change_log_add failed: {result}")
    return result["id"]


def _quitar_del_indice(rel_path: str) -> Dict[str, Any]:
    """Retira la nota de search-index.json.

    Sin esto `vault_search` seguia devolviendo la nota borrada: una entrada
    que apunta a un fichero que ya no existe. Es la contraparte de
    `vault_move.update_search_index`, que reescribe la ruta en vez de quitarla.
    """
    indice = _repo().indice_busqueda
    if not indice.exists():
        return {"updated": False, "reason": "search-index not found"}
    datos = json.loads(indice.read_text(encoding="utf-8"))
    if not isinstance(datos, dict):
        return {"updated": False, "reason": "search-index con esquema no reconocido"}
    notas = datos.get("notes", [])
    quedan = [n for n in notas if not (isinstance(n, dict) and n.get("path") == rel_path)]
    if len(quedan) == len(notas):
        return {"updated": False, "removed": 0}
    datos["notes"] = quedan
    atomic_write_json(indice, datos)
    return {"updated": True, "removed": len(notas) - len(quedan)}


def _indice_tras_borrar(rel_path: str) -> Dict[str, Any]:
    """El borrado ya ocurrio: un indice ilegible se degrada a aviso, no a ok:false."""
    try:
        busqueda = _quitar_del_indice(rel_path)
        return {**busqueda, "domain_indexes": actualizar_indices_de_dominio(rel_path)}
    except Exception as exc:  # noqa: BLE001 - la nota ya no esta en disco
        return {"updated": False, "error": f"{type(exc).__name__}: {exc}",
                "hint": "ejecutar vault_reindex"}


def _grafo_tras_borrar(path: Path, *mas: Path) -> Dict[str, Any]:
    """Report graph refresh failure without undoing an already completed deletion."""
    try:
        return refrescar_grafo(path, *mas)
    except Exception:
        return {"ok": False, "refreshed": False,
                "hint": "ejecutar vault_reindex --graph"}


def _guardar_lo_que_se_borra(note_path: Path, rel_path: str) -> str:
    """CIA-A: la versión que se borra queda en `.history/` antes del `unlink`.

    Hasta 2026-10-10 el borrado era definitivo salvo que una escritura previa
    hubiese dejado versión. Mismo nombre que escribe `vault_write` y lee
    `vault_undo` (`vault.kernel.historia`), así que `vault_undo --restore` la
    encuentra sin saber que vino de un borrado. Devuelve el nombre guardado.
    """
    destino = historia.nombre_libre(_repo().dir_historial, rel_path)
    destino.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_text(destino, note_path.read_text(encoding="utf-8", errors="replace"))
    return destino.name


#: La misma espera que `vault_move` y `vault_write`: compiten por las mismas notas.
_LOCK_TIMEOUT = 10.0


def _destino_de_links(
    to_path: Optional[str], rel_path: str, vault_root: Path,
) -> Tuple[Optional[str], Optional[Dict[str, Any]]]:
    """`(ruta_relativa_del_destino, None)` o `(None, envelope_de_error)`.

    El destino de los enlaces tiene que ser una nota `.md` que exista y viva
    dentro del vault (AP-36): un destino fuera del vault escribiría enlaces
    fuera, y uno que no existe dejaría el mismo enlace roto que se quería
    arreglar.
    """
    if to_path is None:
        return None, None
    destino = vault_root / to_path
    try:
        assert_within_vault(destino, vault_root)
    except ValueError as exc:
        return None, emit_error("vault_delete", "INVALID_PATH", str(exc))
    if destino.suffix.lower() != ".md":
        return None, emit_error(
            "vault_delete", "INVALID_PATH",
            f"AP-36: el destino de los enlaces tiene que ser .md: {to_path}")
    if not destino.is_file():
        return None, emit_error(
            "vault_delete", "FILE_NOT_FOUND", f"La nota destino no existe: {to_path}")
    to_rel = destino.resolve().relative_to(vault_root.resolve()).as_posix()
    if to_rel == rel_path:
        return None, emit_error(
            "vault_delete", "INVALID_INPUT",
            "`--to` no puede ser la nota que se está borrando.")
    return to_rel, None


def _reescritura_de_entrantes(
    entrantes: List[str], rel_path: str, to_path: Optional[str],
    dry_run: bool, vault_root: Path,
) -> Tuple[Dict[str, Any], Optional[Dict[str, Any]]]:
    """`(lo que pasó con los enlaces, None)` o `(None, envelope_de_error)`.

    Si alguna nota entrante no se puede reescribir (lock, política o ilegible),
    el borrado no se hace: dejar el enlace roto sería lo contrario de lo pedido.
    """
    to_rel, error = _destino_de_links(to_path, rel_path, vault_root)
    if error:
        return {}, error
    reescritura = _reescribir_entrantes(entrantes, rel_path, to_rel, dry_run)
    if reescritura["rewrite_failures"]:
        return reescritura, {
            **emit_error(
                "vault_delete", "LINK_REWRITE_FAILED",
                f"{len(reescritura['rewrite_failures'])} nota(s) no se pudieron "
                "reescribir; no se borró nada.",
                pista="Resolver los locks o la política de esas notas, o borrar sin --rewrite-links.",
            ),
            **reescritura,
        }
    return reescritura, None


def _campos_de_reescritura(
    reescritura: Dict[str, Any], rewrite_links: bool, to_path: Optional[str],
    dry_run: bool = False,
) -> Dict[str, Any]:
    """Los campos del sobre que cuentan lo que pasó con los enlaces entrantes."""
    campos = dict(reescritura)
    if rewrite_links:
        campos["links_rewrite_mode"] = "to" if to_path else "unlink"
        if dry_run:
            campos["would_rewrite_links"] = reescritura.get("links_rewritten", 0)
    return campos


def _reescribir_entrantes(
    entrantes: List[str], rel_path: str, to_rel: Optional[str], dry_run: bool,
) -> Dict[str, Any]:
    """Reescribe o desenlaza los enlaces entrantes antes de borrar la nota.

    Con `to_rel`, cada enlace que resuelve a la nota borrada apunta al destino;
    sin él, se sustituye por su texto visible. El criterio de resolución es el
    del dueño (`vault_lib.reescribir_enlaces` / `desenlazar_enlaces`, AP-44):
    alias, ancla, `.md`, enlace markdown y barra escapada de tabla se tratan
    igual que en un movimiento. Un ambiguo no se toca y se reporta (AP-17).
    Si una nota no se puede reescribir, se devuelve el fallo y quien llama
    aborta el borrado: dejar el enlace roto sería lo contrario de lo pedido.
    """
    raiz = _raiz()
    notas = [md for md in raiz.rglob("*.md") if not is_snapshot_path(md)]
    indice = indice_de_nombres(sorted(md.relative_to(raiz).as_posix() for md in notas))
    reescritas = 0
    ambiguas: List[str] = []
    fallos: List[str] = []
    avisos: List[str] = []

    for rel in entrantes:
        md = raiz / rel
        try:
            contenido = md.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            fallos.append(f"{rel}: {type(exc).__name__}: {exc}")
            continue
        if to_rel:
            nuevo, cambios, ambiguo = reescribir_enlaces(
                contenido, rel, rel_path, to_rel, indice)
        else:
            nuevo, cambios, ambiguo = desenlazar_enlaces(
                contenido, rel, rel_path, indice)
        if ambiguo:
            ambiguas.append(rel)
        if not cambios or nuevo == contenido:
            continue
        if dry_run:
            reescritas += 1
            continue

        try:
            proteccion = motivo_proteccion_nota(md, raiz, accion="write")
        except PoliticaInvalidaError as exc:
            fallos.append(f"{rel}: {exc}")
            continue
        if proteccion:
            fallos.append(f"{rel}: {proteccion[1]}")
            continue
        lock = tomar_lock(md, _LOCK_TIMEOUT)
        if lock is None:
            fallos.append(f"{rel}: NOTE_LOCKED")
            continue
        with lock:
            # Se relee bajo el lock: un append concurrente no se pisa.
            try:
                contenido = md.read_text(encoding="utf-8")
                if to_rel:
                    nuevo, _, _ = reescribir_enlaces(contenido, rel, rel_path, to_rel, indice)
                else:
                    nuevo, _, _ = desenlazar_enlaces(contenido, rel, rel_path, indice)
                if nuevo != contenido:
                    atomic_write_text(md, nuevo)
            except (OSError, NotaInmutableError) as exc:
                fallos.append(f"{rel}: {type(exc).__name__}: {exc}")
                continue
        try:
            refrescar_grafo(md)
        except Exception as exc:  # noqa: BLE001 - el enlace ya está reescrito
            avisos.append(f"{rel}: graph: {type(exc).__name__}: {exc}")
        reescritas += 1

    return {"links_rewritten": reescritas, "rewrite_ambiguous": ambiguas,
            "rewrite_failures": fallos,
            **({"rewrite_warnings": avisos} if avisos else {})}


def _papelera(
    rel_path: str, path: str, reason: str, agent: str, force: bool,
    comunes: Dict[str, Any],
) -> Dict[str, Any]:
    """La papelera: retener en cuarentena por su dueño y devolver el sobre.

    QA-FL-06: the trash is the quarantine, through its owner. Moving the
    file here by hand left it out of the ledger, so `vault_quarantine
    --list` did not see it and `--restore` answered NOT_QUARANTINED: the
    only way back was an undocumented `vault_move`. The owner records
    the origin and the reason, and the adapter moves the indexes along.
    B2: untouched bytes, as the plain move of base kept them.
    """
    retenida = vault_quarantine_add(rel_path, reason, "unclassified", agent,
                                    conservar_bytes=True)
    if not retenida.get("ok"):
        return emit_error("vault_delete", retenida.get("error_code") or "WRITE_ERROR",
                          retenida.get("error") or retenida.get("message") or "")
    change_logged = False
    sp01_note = "papelera: movida a cuarentena"
    if not force:
        from vault_change_log import vault_change_log_add

        anotada = vault_change_log_add(
            action="moved", path=rel_path, new_path=retenida["path"],
            reason=f"papelera (vault_delete --trash-only): {reason}", agent=agent,
        )
        change_logged = bool(anotada.get("ok"))
        sp01_note = ("papelera: movida a cuarentena y anotada en change-log como `moved`"
                     if change_logged else "papelera: movida a cuarentena; el change-log no se pudo escribir")
    indices = retenida.get("indexes", {})
    secciones = indices.get("section_index") or [{}]
    return {
        "ok": True,
        "action": "moved_to_quarantine",
        "note": path,
        "quarantined_to": retenida["path"],
        "deleted": False,
        "trashed": True,
        "change_logged": change_logged,
        "sp01_status": sp01_note,
        "recoverable": {
            "quarantine": retenida["path"],
            "restore": f'vault_quarantine --restore "{retenida["path"]}"',
        },
        **comunes,
        # The origin section's refresh, as before; the others go in `indexes`.
        "section_index": secciones[0],
        # B3: the fields and meanings of base. `domain_indexes` lives inside
        # `search_index` as on a hard delete; `graph_index.path` is the origin.
        "search_index": {**(indices.get("search_index") or {}),
                         "domain_indexes": indices.get("domain_indexes")},
        "graph_index": indices.get("graph_index"),
        "degraded": indices.get("degraded", []),
    }


def vault_delete(
    path: str,
    reason: str,
    agent: str = "claude",
    trash_only: bool = False,
    dry_run: bool = False,
    force: bool = False,
    refuse_if_linked: bool = False,
    rewrite_links: bool = False,
    to_path: Optional[str] = None,
) -> Dict[str, Any]:
    """
    AP-70: la politica invalida impide la mutacion gobernada.

    Delete a note with SP-01 enforcement.

    SP-01 (Delete protocol): antes de eliminar, debe existir una entrada en
    change-log con action=deleted. Esta tool lo garantiza de forma automatica:
    si no existe la entrada, la crea ANTES de borrar.

    Args:
        path: vault-relative note path
        reason: motivo de eliminacion (requerido)
        agent: agente que realiza la eliminacion
        trash_only: retener en 20_Quarantine/ por vault_quarantine en vez de eliminar
        dry_run: no escribir nada, solo reportar
        force: omitir la verificacion SP-01 (para uso interno)
        rewrite_links: antes de borrar, reescribir los enlaces entrantes
        to_path: con rewrite_links, destino de los enlaces; sin él, se desenlazan
    """
    if not reason or not reason.strip():
        return emit_error(
            "vault_delete", "MISSING_REQUIRED_ARG",
            "`--reason` es obligatorio y no puede estar vacio",
        )
    if to_path is not None and not rewrite_links:
        return emit_error(
            "vault_delete", "INVALID_INPUT",
            "`--to` solo vale con `--rewrite-links`: sin reescribir, el destino no se usa.",
        )
    if rewrite_links and refuse_if_linked:
        return emit_error(
            "vault_delete", "INVALID_INPUT",
            "`--rewrite-links` y `--refuse-if-linked` se contradicen: "
            "el primero arregla los enlaces, el segundo se niega a tocarlos.",
        )

    vault_root = _raiz()
    note_path = vault_root / path

    # AP-36: `--path "../x"` o una ruta absoluta borraban —o movian a
    # cuarentena— un fichero fuera del vault y devolvian ok: true. La
    # contencion se comprueba antes de mirar si existe, para que la respuesta
    # no revele que hay fuera del vault.
    try:
        assert_within_vault(note_path, vault_root)
    except ValueError as exc:
        return emit_error("vault_delete", "INVALID_PATH", str(exc))

    bloqueo = fuera_de_sesion("vault_delete", note_path)
    if bloqueo:
        return bloqueo

    # La politica del vault + AP-73 (/raw inmutable) + AP-75 (sustitucion) +
    # base_inmutable, unificados en el dueño de escritura (`vault_io.motivo_proteccion_nota`).
    # AP-70: una política ilegible impide decidir si el borrado está permitido.
    try:
        proteccion = motivo_proteccion_nota(note_path, vault_root, accion="delete")
    except PoliticaInvalidaError as exc:
        return emit_error("vault_delete", "INVALID_INPUT", str(exc))
    if proteccion:
        codigo_prot, mensaje_prot = proteccion
        return emit_error(
            "vault_delete", codigo_prot, mensaje_prot,
            args={"path": path},
            pista="La politica vive en 00_System/reglas.json y 00_System/inmutable.json; "
                  "las fuentes archivadas (AP-73) y decisiones cerradas (AP-75) nunca se borran.",
        )

    # SP-01 es el protocolo de borrado de notas: los indices, el change-log y
    # cualquier otro fichero del vault no se borran por esta via.
    if note_path.suffix.lower() != ".md":
        return emit_error(
            "vault_delete", "INVALID_PATH",
            f"'{path}' no es una nota (.md); vault_delete solo elimina notas.",
        )

    # AP-47: el `index.md` de una sección lo rehace su generador; borrarlo con
    # ok:true dejaba la sección sin índice hasta la siguiente escritura
    # (medido como consumidor, 2026-10-10). La ruta se resuelve antes de
    # clasificarla, para que `x/../07_Knowledge/index.md` no esquive el criterio.
    relativa = note_path.resolve().relative_to(vault_root.resolve()).as_posix()
    if es_artefacto_derivado(relativa):
        return emit_error(
            "vault_delete", "INVALID_PATH",
            f"AP-47: '{path}' es un artefacto derivado (lo rehace su generador); "
            "vault_delete solo elimina notas.",
        )

    if not note_path.exists():
        return emit_error(
            "vault_delete", "NOTE_NOT_FOUND",
            f"No existe la nota: {path}",
        )

    if note_path.is_dir():
        return emit_error(
            "vault_delete", "INVALID_PATH",
            f" path '{path}' es una carpeta, no un archivo.",
        )

    # La forma con la que vault_write indexa la nota: relativa y con `/`.
    rel_path = note_path.resolve().relative_to(vault_root.resolve()).as_posix()

    already_logged = _already_deleted(path)
    # AP-14: borrar deja rotos los enlaces que llegaban a la nota. Por defecto
    # no se reescriben —no hay destino—, pero el sobre los nombra: hasta
    # 2026-10-10 el consumidor se enteraba al auditar el grafo, no al borrar.
    # Con `--rewrite-links` sí se arreglan antes de borrar (P9).
    ilegibles: List[str] = []
    entrantes = notas_que_enlazan(rel_path, ilegibles)
    # RDD-23: una nota ilegible puede enlazar y no consta; el sobre lo dice.
    sin_leer = {"unreadable_notes": sorted(ilegibles)} if ilegibles else {}

    reescritura: Dict[str, Any] = {}
    if rewrite_links:
        reescritura, error = _reescritura_de_entrantes(
            entrantes, rel_path, to_path, dry_run, vault_root)
        if error:
            return error
    campos = _campos_de_reescritura(reescritura, rewrite_links, to_path, dry_run)
    comunes: Dict[str, Any] = {
        "inbound_links": entrantes,
        **sin_leer,
        **campos,
    }
    # CRUD-7 (2026-11-29): quien no quiere dejar enlaces rotos lo pide y la
    # tool se niega antes de escribir nada; sin el flag se conserva el
    # comportamiento de siempre (borrar y nombrar los enlaces).
    if refuse_if_linked and entrantes:
        return {
            **emit_error(
                "vault_delete", "DELETE_FORBIDDEN",
                f"'{path}' tiene {len(entrantes)} nota(s) que la enlazan; "
                "--refuse-if-linked impide dejarlos rotos.",
                args={"path": path},
                pista="Reescribir o retirar esos enlaces, o borrar sin --refuse-if-linked.",
            ),
            "inbound_links": entrantes,
            **sin_leer,
        }

    if dry_run:
        if already_logged:
            sp01_note = "SP-01: entrada de change-log ya existente"
        elif force:
            sp01_note = "SP-01: forzado con --force (sin change-log)"
        else:
            sp01_note = "SP-01: WOULD escribir entrada en change-log antes de eliminar"
        return {
            "ok": True,
            "action": "dry_run",
            "note": path,
            "sp01_status": sp01_note,
            "would_delete": not trash_only,
            "would_move_to_quarantine": trash_only,
            # AP-37: los indicadores que `tool-spec.json` declara, en falso.
            "deleted": False,
            "trashed": False,
            "change_logged": False,
            **comunes,
        }

    # CRUD-5 (2026-11-29): la papelera no borra, mueve a cuarentena. Se
    # registraba `action: deleted` y la bitácora decía que la nota ya no
    # existía cuando seguía recuperable. Se anota `moved` con su destino, una
    # vez retenida.
    change_logged = not already_logged and not force and not trash_only
    if change_logged:
        entry_id = _write_deleted_entry(path, reason, agent)
        sp01_note = (
            "SP-01: entrada de change-log escrita antes de eliminar "
            f"(id: {entry_id[:8]}...)"
        )
    elif already_logged:
        sp01_note = "SP-01: entrada de change-log ya existente para esta nota"
    else:
        sp01_note = "SP-01: forzado con --force (sin change-log)"

    if trash_only:
        return _papelera(rel_path, path, reason, agent, force, comunes)
    else:
        guardada = _guardar_lo_que_se_borra(note_path, rel_path)
        note_path.unlink()
        seccion = refrescar_seccion(note_path)
        return {
            "ok": True,
            "action": "deleted",
            "note": path,
            "deleted": True,
            "trashed": False,
            "change_logged": change_logged,
            "sp01_status": sp01_note,
            "recoverable": {
                "history": guardada,
                "restore": f'vault_undo --restore "{rel_path}"',
            },
            **comunes,
            "section_index": seccion,
            "search_index": _indice_tras_borrar(rel_path),
            "graph_index": _grafo_tras_borrar(note_path),
        }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Vault Delete — delete a note with SP-01 enforcement",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
SP-01 (Delete Protocol): antes de eliminar, debe existir una entrada en
change-log con action=deleted. Esta tool lo garantiza automaticamente.

Si no existe la entrada para esta nota, la CREA ANTES de borrar.

Ejemplos:
  # Eliminacion normal (crea change-log si no existe, luego borra)
  python vault_delete.py --path "07_Knowledge/old-note.md" --reason "Duplicate of glossary/jwt.md"

  # Solo mover a cuarentena (no elimina)
  python vault_delete.py --path "07_Knowledge/old-note.md" --reason "Needs review" --trash-only

  # Simular sin escribir nada
  python vault_delete.py --path "07_Knowledge/old-note.md" --reason "Test" --dry-run

  # Forzar eliminacion sin change-log (uso interno)
  python vault_delete.py --path "07_Knowledge/old-note.md" --reason "Test" --force

  # Fusionar: reapuntar los enlaces entrantes al destino y borrar
  python vault_delete.py --path "07_Knowledge/duplicada.md" --reason "Fusionada" \
      --rewrite-links --to "07_Knowledge/canonica.md"

  # Borrar sin dejar enlaces rotos: desenlazar conservando el texto visible
  python vault_delete.py --path "07_Knowledge/old-note.md" --reason "Outdated" --rewrite-links

Notas:
  - --reason es OBLIGATORIO
  - Si la nota ya fue registrada como deleted en change-log, no escribira entrada duplicada
  - --trash-only retiene la nota en 20_Quarantine/unclassified/ por el dueño de la
    cuarentena; se devuelve con vault_quarantine --restore (recoverable.restore)
  - --rewrite-links reescribe los enlaces entrantes antes de borrar: con --to apuntan
    al destino; sin --to se sustituyen por su texto visible. Los ambiguos no se tocan
    y se reportan en rewrite_ambiguous
  - --force omite la creacion de change-log (para recovery de la propia tool)
""",
        allow_abbrev=False,
    )
    parser.add_argument("--path", required=True, help="Ruta relativa al vault de la nota a eliminar")
    parser.add_argument("--reason", required=True, help="Motivo de eliminacion (SP-01)")
    parser.add_argument("--agent", default=agente_por_defecto(), help="Nombre del agente (default: VAULT_AGENT o claude)")
    parser.add_argument("--trash-only", action="store_true",
                        help="Solo mover a 20_Quarantine/ en vez de eliminar")
    parser.add_argument("--dry-run", action="store_true",
                        help="Simular sin escribir nada")
    parser.add_argument("--force", action="store_true",
                        help="Omitir creacion de change-log (uso interno)")
    parser.add_argument("--refuse-if-linked", action="store_true",
                        help="No borrar si otras notas la enlazan (evita enlaces rotos)")
    parser.add_argument("--rewrite-links", action="store_true",
                        help="Antes de borrar, reescribir los enlaces entrantes")
    parser.add_argument("--to", dest="to_path", type=str,
                        help="Con --rewrite-links: nota a la que apuntar los enlaces")

    args = parser.parse_args()
    result = vault_delete(
        path=args.path,
        reason=args.reason,
        agent=args.agent,
        trash_only=args.trash_only,
        dry_run=args.dry_run,
        force=args.force,
        refuse_if_linked=args.refuse_if_linked,
        rewrite_links=args.rewrite_links,
        to_path=args.to_path,
    )
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0 if result.get("ok") else 1


if __name__ == "__main__":
    sys.exit(wrap_main(main, "vault_delete"))
