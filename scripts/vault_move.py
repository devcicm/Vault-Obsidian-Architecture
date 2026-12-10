#!/usr/bin/env python3

"""
Vault Move — Reubica notas entre carpetas del vault.

Mueve notas entre carpetas, actualiza todos los wiki-links internos,
actualiza search-index.json y graph.json, y mantiene historial de versiones.

Usage:
    python vault_move.py --from "01_Projects/old/note.md" --to "03_Decisions/note.md"
    python vault_move.py --folder "01_Projects/old" --to "01_Projects/new"
    python vault_move.py --from "01_Projects/foo.md" --to "03_Decisions/foo.md" --dry-run
"""

import argparse
from contextlib import nullcontext
import json
import posixpath
import re
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

from vault_regex import RE_WIKILINK  # dueño único del patrón (AP-50)
from vault.kernel import tiempo as _tiempo  # noqa: E402

from vault_errors import emit_error, fuera_de_sesion, mensaje_de, presupuesto_de_vault, wrap_main
from vault_io import (
    assert_within_vault, atomic_write_text, file_lock, is_snapshot_path,
    actualizar_indices_de_dominio, refrescar_grafo, refrescar_indice_de_seccion,
    tomar_lock, write_report, PoliticaInvalidaError, nota_es_inmutable,
    motivo_proteccion_nota,  # guard único AP-73/AP-75/no_borrar/inmutable
    NotaInmutableError,  # el veto del dueño de la escritura
)
from vault_lib import (  # el reescritor de enlaces tiene un solo dueño (AP-57)
    RE_WIKILINK_ENTERO as _RE_WIKILINK_ENTERO,
    indice_de_nombres, reescribir_enlaces as _reescribir_enlaces,
    resolver_wikilink, sin_sufijo_md as _sin_md, utcnow,
)
from vault_registry import motivo_de_destino_invalido, section_types, type_misfiled_in


sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from vault.autoria.repositorio import RepositorioAutoria  # noqa: E402
from vault.kernel import construir  # noqa: E402
from vault.kernel.bloqueo import comprobar_toma  # noqa: E402
from vault.kernel.frontmatter_escritura import Frontmatter  # noqa: E402
from vault.kernel.frontmatter_parsing import (  # noqa: E402
    parse_frontmatter_with_body, separar_frontmatter,
)
from vault.kernel.indices_structural import es_nombre_reservado  # noqa: E402


def _raiz() -> Path:
    """La raiz del vault, resuelta al usarse."""
    return _repo().raiz


def _repo(root=None) -> RepositorioAutoria:
    """Resuelve el vault al usarse, no al importarse (AP-49)."""
    return RepositorioAutoria(construir(root))


def _fuera_del_vault(*rutas: str) -> Optional[Dict[str, Any]]:
    """AP-36: el envelope de rechazo si alguna ruta sale del vault, o None.

    Hasta 2026-10-02 nada lo comprobaba: `--from ../x.md` metía en el vault un
    fichero de fuera y borraba el original, `--to ../x.md` sacaba la nota, y
    `--impact` leía lo que se le señalara. La raíz misma tampoco vale: mover el
    vault dentro de sí mismo no es mover una carpeta.
    """
    raiz = _raiz()
    for ruta in rutas:
        try:
            if assert_within_vault(raiz / ruta, raiz) == raiz.resolve():
                raise ValueError(f"'{ruta}' es la raíz del vault, no una ruta dentro de él.")
        except ValueError as exc:
            return emit_error("vault_move", "INVALID_PATH", str(exc))
    return None


def _fuera_de_sesion(*rutas: str) -> Optional[Dict[str, Any]]:
    """AP-63, P5: con la sesión atada, ni el origen ni el destino pueden ser
    de otro proyecto — mover es escribir en los dos. `--impact` solo lee y
    no pasa por aquí."""
    return fuera_de_sesion("vault_move", *(_raiz() / ruta for ruta in rutas))


def _system_dir() -> Path:
    return _repo().dir_sistema


def _search_index() -> Path:
    return _repo().indice_busqueda


def _graph_file() -> Path:
    return _repo().grafo


def _move_log() -> Path:
    # La declara y la escribe Grafo, su dueño (deuda #3, residuo, 2026-10-08).
    return _repo().bitacora_movimientos


#: Espera máxima por el lock de una nota o de un índice. La misma que
#: `vault_write` y `vault_append`: el move compite con ellos por las mismas notas.
_LOCK_TIMEOUT = 10.0


def _reescribir_json(path: Path, cambiar) -> Dict[str, Any]:
    """Lee, cambia y escribe `path` bajo su lock (F1).

    No es `atomic_update_json`: esa sustituye un esquema que no sea dict por el
    default, y aquí un índice legacy con otra forma se deja como está.
    `cambiar(data)` devuelve True si modificó `data`. Un lock que no se consigue
    sale como TimeoutError, que el llamador declara como degradado.
    """
    with file_lock(path, timeout=_LOCK_TIMEOUT):
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            return {"updated": False, "reason": f"{path.name} con esquema no reconocido"}
        updated = cambiar(data)
        if updated:
            atomic_write_text(path, json.dumps(data, indent=2, ensure_ascii=False))
        return {"updated": updated}


def load_move_log() -> List[Dict[str, Any]]:
    """Carga el historial de movimientos."""
    if _move_log().exists():
        return json.loads(_move_log().read_text(encoding="utf-8"))
    return []


def save_move_log(log: List[Dict[str, Any]]) -> None:
    """Guarda el historial de movimientos. Lo escribe Grafo, su dueño."""
    _repo().escribir_bitacora_movimientos(log)


def append_move_log(record: Dict[str, Any]) -> None:
    """Añade una entrada al historial bajo su lock: dos moves en paralelo no se
    comen la entrada del otro (F1). El lock y la escritura son del dueño.

    superseded_by: la fila `moved` del change log, con `moved_at`
    (bigo-inmutabilidad, S8 b). `move_note` ya no la llama: `move-log.json`
    queda congelado. Se conserva el contrato por no-derogación."""
    _repo().anotar_movimiento(record, timeout=_LOCK_TIMEOUT)


#: El H1 de la nota: solo la primera línea que abre con `# `.
_RE_H1 = re.compile(r"^#\s+(.+?)\s*$", re.MULTILINE)


def update_wiki_links_in_file(
    file_path: Path, old_rel: str, new_rel: str, indice: Dict[str, List[str]],
    dry_run: bool = False,
) -> Dict[str, Any]:
    """Reescribe en `file_path` todo enlace que resuelve a `old_rel`.

    AP-14 con el criterio del consumidor (AP-44): un enlace apunta a la nota
    movida si Obsidian lo resuelve a ella, y eso lo decide el dueño
    (`vault_lib.resolver_wikilink` sobre `indice_de_nombres`, AP-57), no tres
    `replace` literales. Hasta aquí siete de nueve formas corrientes —alias,
    ancla, mayúsculas, `.md`, enlace markdown, barra escapada de tabla— quedaban rotas
    con `links_pending: []` (medido como consumidor, 2026-10-10). Se conservan
    el ancla, el alias, el `!` y el `.md`. Un enlace que resuelve a varias
    notas no se toca: elegir una sería inventar la identidad, y se devuelve en
    `ambiguous`. Con `dry_run`, solo cuenta.
    """
    content = file_path.read_text(encoding="utf-8")
    desde = file_path.relative_to(_raiz()).as_posix()
    nuevo_contenido, _, ambiguo = _reescribir_enlaces(content, desde, old_rel, new_rel, indice)
    # Por diferencia de texto y no por enlaces casados: `[[b]]` sigue siendo
    # `[[b]]` si solo cambia la carpeta, y reescribir la nota igual dispara su
    # índice de sección, que recreaba la carpeta de origen de un move --folder.
    if nuevo_contenido != content:
        if not dry_run:
            try:
                atomic_write_text(file_path, nuevo_contenido)
            except NotaInmutableError as exc:
                # El veto lo pone el dueño de la escritura; aquí se traduce a
                # envelope. Reescribir los enlaces entrantes tambien es
                # escribir en otra nota: si esa es inmutable, el move no va.
                return emit_error("vault_move", "IMMUTABLE_NOTE", str(exc))
        return {"updated": not dry_run, "links_changed": True, "ambiguous": ambiguo}

    return {"updated": False, "links_changed": False, "ambiguous": ambiguo}


def _filas_canonicas(index_data: Dict[str, Any]) -> bool:
    """True when every search row is a dict: the schema the refresh owner writes."""
    notas = index_data.get("notes", [])
    return isinstance(notas, list) and all(isinstance(n, dict) for n in notas)


def _en_busqueda(rel: str) -> bool:
    try:
        datos = json.loads(_search_index().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    notas = datos.get("notes", []) if isinstance(datos, dict) else []
    return any(isinstance(n, dict) and n.get("path") == rel for n in notas)


def _regenerador():
    """The `indices` port; its absence is a reason, not a silent skip (AP-51)."""
    from vault_io import _regenerador_de_indices  # the port, as vault_change_log asks it

    regenerador = _regenerador_de_indices()
    if regenerador is None:
        raise RuntimeError("nadie atiende el puerto `indices`")
    return regenerador


def update_search_index(old_path: str, new_path: str, dry_run: bool = False) -> Dict[str, Any]:
    """Actualiza search-index.json con la nueva ubicación (AP-47).

    The old row leaves and the new path enters through the refresh owner
    (`vault_section_index.refrescar_busqueda`, by the `indices` port), so the
    row carries the moved note's current title, hash and terms. Rewriting
    only the rows that already existed left a note whose row was missing
    (sent to quarantine by the old `vault_delete --trash-only`, then moved
    back) invisible to `vault_search`, and a reclassified note with two rows.
    An index whose rows are not all dicts (legacy) keeps the in-place rewrite.
    """
    if not _search_index().exists():
        return {"updated": False, "reason": "search-index not found"}
    estado = {"canonico": False, "removed": 0}

    def cambiar(index_data: Dict[str, Any]) -> bool:
        if not dry_run and _filas_canonicas(index_data):
            notas = index_data.get("notes", [])
            quedan = [n for n in notas if n.get("path") != old_path]
            estado.update(canonico=True, removed=len(notas) - len(quedan))
            index_data["notes"] = quedan
            return bool(estado["removed"])
        updated = False
        for note in index_data.get("notes", []):
            if not isinstance(note, dict):
                continue
            if note.get("path") == old_path:
                note["path"] = new_path
                note["updated_at"] = utcnow()
                updated = True
        return updated

    if dry_run:
        index_data = json.loads(_search_index().read_text(encoding="utf-8"))
        if not isinstance(index_data, dict):
            return {"updated": False, "reason": "search-index con esquema no reconocido"}
        return {"updated": cambiar(index_data)}
    hecho = _reescribir_json(_search_index(), cambiar)
    if not estado["canonico"]:
        return hecho
    _regenerador().refrescar_busqueda([_raiz() / new_path])
    indexada = _en_busqueda(new_path)
    return {"updated": bool(estado["removed"]) or indexada,
            "removed": estado["removed"], "indexed": indexada}


def refrescar_seccion(ruta: Path) -> Dict[str, Any]:
    """`refrescar_indice_de_seccion` plus the search rows of what it regenerated.

    Regenerating a section `index.md` changes its bytes, and its search row
    carries a content hash: without refreshing that row `vault_reindex
    --check` reported the index as modified after a delete or a move between
    sections. The rows refreshed are the ones `vault_io._regenerar_seccion`
    names (the section index and the note folder's index), only if indexed.
    """
    hecho = refrescar_indice_de_seccion(ruta)
    if not hecho.get("updated"):
        return hecho
    raiz = _raiz()
    nombrados = [raiz / hecho["section"] / "index.md", Path(ruta).parent / "index.md"]
    existentes = [p for p in dict.fromkeys(nombrados) if p.is_file()]
    try:
        _regenerador().refrescar_busqueda([], existentes=existentes)
    except Exception as exc:  # noqa: BLE001 - the index.md is already regenerated
        # AP-51: traced with its reason; `vault_reindex --check` names the row.
        emit_error("vault_move", "AUTO_INDEX_ERROR", f"{type(exc).__name__}: {exc}")
    return hecho


def reubicar_indices(origen: str, destino: str) -> Dict[str, Any]:
    """Derived indexes after a note left `origen` for `destino` outside `vault_move`.

    `vault_quarantine` (add and restore) and `vault_delete --trash-only` move
    the note through the quarantine owner, not through `_mover_nota`. The
    owners are the ones a move uses: search row (old out, new in), domain
    indexes rewritten to the new path, graph node moved and both section
    indexes regenerated. The note already moved, so a failing index degrades
    with its reason; it does not undo the move.
    """
    raiz = _raiz()
    degradado: List[str] = []

    def _safe(nombre: str, fn) -> Dict[str, Any]:
        try:
            return fn()
        except Exception as exc:  # noqa: BLE001 - the note already moved
            degradado.append(f"{nombre}: {type(exc).__name__}: {exc}")
            return {"updated": False, "error": str(exc)}

    busqueda = _safe("search-index", lambda: update_search_index(origen, destino))
    dominio = _safe("domain-indexes", lambda: actualizar_indices_de_dominio(origen, destino))
    degradado.extend(f"domain-indexes: {r} ilegible" for r in dominio.get("unreadable", []))
    # `path` names where the note left, as the trash envelope always did.
    grafo = _safe("graph", lambda: refrescar_grafo(raiz / origen, raiz / destino))
    # The byte-preserving trash does not pass through the write hook, so the
    # `index.md` its destination folder gets is not indexed by anyone else:
    # it enters the search as the hook's `creados` would, and only into an
    # index the search step could read (a corrupt one is never rebuilt here).
    nuevo = raiz / destino
    candidatos = list(dict.fromkeys((raiz / Path(destino).parts[0] / "index.md",
                                     nuevo.parent / "index.md")))
    previos = {p for p in candidatos if p.is_file()}
    secciones: List[Dict[str, Any]] = []
    for ruta in dict.fromkeys((raiz / origen, nuevo)):
        hecho = _safe("section-index", lambda r=ruta: refrescar_seccion(r))
        if hecho.get("section"):
            secciones.append(hecho)
        if hecho.get("ok") is False:
            degradado.append(f"section-index: {hecho.get('section')}: {hecho.get('message')}")
    creados = [p for p in candidatos if p.is_file() and p not in previos]
    if creados and "indexed" in busqueda:
        _safe("search-index", lambda: _regenerador().refrescar_busqueda(creados) or {})
    return {"search_index": busqueda, "domain_indexes": dominio, "graph_index": grafo,
            "section_index": secciones, "degraded": degradado,
            "next": "vault_reindex" if degradado else None}


def update_graph(old_path: str, new_path: str, dry_run: bool = False) -> Dict[str, Any]:
    """Actualiza graph.json con la nueva ubicación."""
    if not _graph_file().exists():
        return {"updated": False, "reason": "graph not found"}

    # AP-47: el grafo de hoy guarda `nodes` como dict indexado por ruta, y quien
    # sabe poner y quitar una nota en él es el refresco (`vault_io.refrescar_grafo`,
    # dueño `vault.grafo.refresco`), con el criterio de la reconstrucción. Hasta
    # aquí el bucle de abajo, escrito para las formas legacy, recorría ese dict con
    # `enumerate` y reventaba en cada move (medido como consumidor, 2026-10-10).
    nodes = json.loads(_graph_file().read_text(encoding="utf-8")).get("nodes")
    if isinstance(nodes, dict):
        if dry_run:
            return {"updated": old_path in nodes}
        refresco = refrescar_grafo(_raiz() / new_path, _raiz() / old_path)
        return {"updated": bool(refresco.get("refreshed")),
                **({"reason": refresco["reason"]} if refresco.get("reason") else {})}

    old_stem = Path(old_path).stem
    new_stem = Path(new_path).stem

    def cambiar(graph_data: Dict[str, Any]) -> bool:
        updated = False
        # Los grafos legacy guardan `nodes` como lista de strings (el stem), no de
        # objetos. Un vault preexistente puede traer cualquiera de las dos formas y
        # mover una nota no puede depender de cuál le tocó.
        nodes = graph_data.get("nodes", [])
        for i, node in enumerate(nodes):
            if isinstance(node, str):
                if node == old_stem or node == old_path:
                    nodes[i] = new_stem if node == old_stem else new_path
                    updated = True
                continue
            if not isinstance(node, dict):
                continue
            if node.get("id") == old_stem or node.get("path") == old_path:
                node["id"] = new_stem
                node["path"] = new_path
                node["title"] = new_stem.replace("-", " ").replace("_", " ").title()
                node["updated_at"] = utcnow()
                updated = True
        return updated

    if dry_run:
        graph_data = json.loads(_graph_file().read_text(encoding="utf-8"))
        if not isinstance(graph_data, dict):
            return {"updated": False, "reason": "graph con esquema no reconocido"}
        return {"updated": cambiar(graph_data)}
    return _reescribir_json(_graph_file(), cambiar)


def _carpeta_de(ruta: str) -> str:
    """La carpeta de una ruta relativa del vault, con `/` ("" si está en la raíz)."""
    ruta = ruta.replace("\\", "/").strip("/")
    return ruta.rsplit("/", 1)[0] if "/" in ruta else ""


def _destino_invalido(origen: str, destino_carpeta: str) -> Optional[Dict[str, Any]]:
    """CN-02 y AP-15: el envelope si el destino no es una sección del vault, o None.

    El criterio es el de `vault_write` (`motivo_de_destino_invalido`): mover
    una nota a una carpeta es escribirla allí. Una sección propia retirada no
    admite notas que vengan de fuera, pero sí reordenar las que ya tiene.
    """
    # AP-15: la raíz no es destino; el criterio es el de vault_write.
    nueva = origen.replace("\\", "/").split("/")[0] != destino_carpeta.split("/")[0]
    try:
        motivo = motivo_de_destino_invalido(destino_carpeta, _raiz(), nueva=nueva)
    except ValueError as exc:
        return emit_error("vault_move", "DATA_FILE_CORRUPT", str(exc))
    if motivo:
        return emit_error(
            "vault_move", "INVALID_FOLDER", f"CN-02: destino {destino_carpeta!r}: {motivo}.",
            pista="Mover a una sección (vault_section --list enseña las del vault) o "
                  "declarar una propia NN_Nombre con vault_section --add.",
        )
    return None


def _tipo_de(nota: Path) -> Optional[str]:
    try:
        fm, _ = parse_frontmatter_with_body(nota.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError):
        return None
    tipo = (fm or {}).get("type")
    return str(tipo) if tipo else None


def _tipo_ajeno(destino_carpeta: str, tipo: str) -> Optional[str]:
    """Por qué `tipo` no puede vivir en `destino_carpeta`; None si puede (CN-02)."""
    try:
        otras = type_misfiled_in(destino_carpeta, tipo, _raiz())
    except ValueError:
        return None  # el registro roto ya lo para `_destino_invalido`
    if not otras:
        return None
    seccion = destino_carpeta.split("/")[0]
    return f"type {tipo!r} pertenece a {', '.join(otras)}, no a {seccion}"


def _pista_de_tipo(destino_carpeta: str) -> str:
    seccion = destino_carpeta.split("/")[0]
    try:
        tipos = section_types(seccion, _raiz())
    except ValueError:
        tipos = ()
    validos = ", ".join(tipos) if tipos else "uno que no sea canónico de otra sección"
    return (f"Mover es reclasificar: pasar --type con un tipo de {seccion} ({validos}), "
            "o elegir la sección a la que el tipo pertenece.")


def _reclasificacion(source: Path, from_path: str, to_path: str,
                     note_type: Optional[str]):
    """(envelope de rechazo o None, {"from", "to"} si el tipo cambia o None).

    Hasta 2026-10-07 mover no miraba nada de esto: `03_Decisions/x.md` llegaba
    a `07_Knowledge/` con `type: decision`, que es justo lo que `vault_write`
    rechaza, y `--to scripts/x.md` sacaba la nota de toda sección. Ahora el
    tipo de la nota tiene que poder vivir en el destino, o se cambia con
    `--type`; cambiarlo en silencio sería decidir por el agente qué es la nota.
    """
    destino = _carpeta_de(to_path)
    rechazo = _destino_invalido(from_path, destino)
    if rechazo:
        return rechazo, None
    actual = _tipo_de(source)
    if note_type is not None:
        note_type = note_type.strip()
        motivo = "--type vacío" if not note_type else _tipo_ajeno(destino, note_type)
        if motivo:
            return emit_error("vault_move", "INVALID_INPUT", f"CN-02: {motivo}.",
                              pista=_pista_de_tipo(destino)), None
        return None, ({"from": actual, "to": note_type} if note_type != actual else None)
    motivo = _tipo_ajeno(destino, actual) if actual else None
    if motivo:
        return emit_error("vault_move", "INVALID_INPUT",
                          f"CN-02: {from_path} -> {to_path}: {motivo}.",
                          pista=_pista_de_tipo(destino)), None
    return None, None


def _escribir_tipo(nota: Path, tipo: str) -> None:
    """Fija `type` y refresca `updatedAt` (AP-13) por el dueño del bloque (AP-46)."""
    texto = nota.read_text(encoding="utf-8")
    bloque, cuerpo = separar_frontmatter(texto)
    fm = Frontmatter.editar(bloque or "").set("type", tipo, texto=True)
    if fm.tiene("updatedAt"):
        fm.set("updatedAt", utcnow())
    try:
        atomic_write_text(nota, fm.render() + "\n" + cuerpo)
    except NotaInmutableError as exc:
        # Mover una nota de una sección inmutable es retirarla del historial.
        return emit_error("vault_move", "IMMUTABLE_NOTE", str(exc))


def _titulo_limpio(title: Any) -> str:
    """El título que se escribe: una línea, sin espacios sobrantes.

    El nombre llega de un agente y acaba en dos sitios con gramática propia —un
    escalar YAML y el H1—. Un salto de línea partiría el frontmatter o el
    encabezado, así que se colapsa el espacio en blanco en vez de confiar en
    que quien lo escribe no lo hará.
    """
    limpio = " ".join(str(title or "").split())
    if not limpio:
        raise ValueError("--title no puede estar vacío")
    return limpio


def _cambiar_titulo(texto: str, nuevo: str) -> "tuple[str, Dict[str, Any]]":
    """`(texto, detalle)` con `title:` cambiado y el H1 si era el mismo. Puro.

    El H1 solo se toca cuando su texto es el título viejo: un encabezado que
    dice otra cosa es contenido, no la identidad de la nota, y reescribirlo
    sería decidir por quien la escribió. `title:` se fija siempre —una nota sin
    él pasaría a tenerlo— y `updatedAt` se refresca si existe (AP-13).
    """
    bloque, cuerpo = separar_frontmatter(texto)
    fm_actual, _ = parse_frontmatter_with_body(texto)
    viejo = str((fm_actual or {}).get("title") or "")
    detalle: Dict[str, Any] = {"from": viejo or None, "to": nuevo, "h1": False}
    nuevo_cuerpo = cuerpo
    if viejo:
        m = _RE_H1.search(cuerpo)
        if m and " ".join(m.group(1).split()) == " ".join(viejo.split()):
            inicio, fin = m.span(1)
            nuevo_cuerpo = cuerpo[:inicio] + nuevo + cuerpo[fin:]
            detalle["h1"] = True
    fm = Frontmatter.editar(bloque or "").set("title", nuevo, texto=True)
    if fm.tiene("updatedAt"):
        fm.set("updatedAt", utcnow())
    return fm.render() + "\n" + nuevo_cuerpo, detalle


def _refrescar_titulo(nota: Path) -> List[str]:
    """Relee la nota para sus dos índices; devuelve los avisos, no lanza."""
    avisos: List[str] = []
    try:
        _regenerador().refrescar_busqueda([nota])
    except Exception as exc:  # noqa: BLE001 - la nota ya está reescrita
        avisos.append(f"search-index: {type(exc).__name__}: {exc}")
    try:
        refrescar_grafo(nota)
    except Exception as exc:  # noqa: BLE001 - la nota ya está reescrita
        avisos.append(f"graph: {type(exc).__name__}: {exc}")
    return avisos


def retitle_note(
    path: str, title: str, dry_run: bool = False, agent: str = "vault_move",
) -> Dict[str, Any]:
    """Retitula una nota en su sitio: `title:` y, si coincide, el H1.

    Hasta 2026-12-10 cambiar el título de una nota ya escrita exigía
    `vault_move` más una edición quirúrgica del frontmatter y del H1: dos
    escrituras fuera del dueño del bloque y sin fila en el change-log. El
    nombre del fichero no cambia —los enlaces no se tocan—, y el grafo y el
    índice de búsqueda releen la nota para no quedarse con el título viejo.
    `agent` firma la fila del change-log: quien pide la migración
    (`vault_standard_upgrade --upgrade-notes`) no es quien mueve la nota.
    """
    rechazo = _fuera_del_vault(path) or _fuera_de_sesion(path)
    if rechazo:
        return rechazo
    try:
        nuevo = _titulo_limpio(title)
    except ValueError as exc:
        return emit_error("vault_move", "INVALID_INPUT", str(exc))
    nota = _raiz() / path
    if not nota.exists():
        return emit_error("vault_move", "FILE_NOT_FOUND", f"Archivo no encontrado: {path}")
    if nota.suffix.lower() != ".md":
        return emit_error("vault_move", "INVALID_PATH",
                          f"AP-36: solo se retitula una nota .md: {path}")
    try:
        proteccion = motivo_proteccion_nota(nota, _raiz(), accion="write")
    except PoliticaInvalidaError as exc:
        return emit_error("vault_move", "INVALID_INPUT", str(exc))
    if proteccion:
        codigo_prot, mensaje_prot = proteccion
        return emit_error("vault_move", codigo_prot, mensaje_prot)

    texto = nota.read_text(encoding="utf-8")
    nuevo_texto, detalle = _cambiar_titulo(texto, nuevo)
    if nuevo_texto == texto:
        return {
            "ok": True, **write_report(), "dry_run": dry_run, "path": path,
            "title": detalle, "changed": False,
            "next": None,
        }

    if dry_run:
        return {
            "ok": True, **write_report(), "dry_run": True, "path": path,
            "title": detalle, "changed": True,
            "change_log": None, "next": "quitar --dry-run para aplicar",
        }

    lock = tomar_lock(nota, _LOCK_TIMEOUT)
    if lock is None:
        return emit_error("vault_move", "NOTE_LOCKED",
                          f"Otro escritor tiene {path}; no se retituló nada.")
    with lock:
        texto = nota.read_text(encoding="utf-8")
        nuevo_texto, detalle = _cambiar_titulo(texto, nuevo)
        try:
            atomic_write_text(nota, nuevo_texto)
        except NotaInmutableError as exc:
            return emit_error("vault_move", "IMMUTABLE_NOTE", str(exc))

    degradado = _refrescar_titulo(nota)
    change_log = None
    try:
        from vault_change_log import vault_change_log_add

        hecho = vault_change_log_add(
            action="curated", path=path,
            reason=f"título: {detalle['from'] or '(sin título)'} -> {nuevo}",
            agent=agent,
        )
        if hecho.get("id"):
            change_log = {"id": hecho["id"], "action": "curated"}
        else:
            degradado.append(f"change-log: {hecho.get('message') or hecho.get('error_code')}")
    except Exception as exc:  # noqa: BLE001 - la nota ya está retitulada
        degradado.append(f"change-log: {type(exc).__name__}: {exc}")

    return {
        "ok": True, **write_report(), "dry_run": False, "path": path,
        "title": detalle, "changed": True, "change_log": change_log,
        "degraded": degradado,
        "next": "vault_reindex --graph" if degradado else None,
    }


#: El título que sembraron las versiones viejas del onboard. El nuevo usa el
#: folder (`rea - Esqueleto - 18_Bugs`) porque la sección visible cambia de
#: nombre y la ruta no (P7). El `project` se conserva: es el único sitio donde
#: consta y el folder no lo dice.
_RE_ESQUELETO_VIEJO = re.compile(r"^(?P<project>.+?) - Esqueleto de (?P<seccion>.+)$")


def upgrade_skeleton_titles(
    dry_run: bool = False, agent: str = "vault_standard_upgrade",
) -> Dict[str, Any]:
    """Retitula las notas de esqueleto que quedaron con el título viejo.

    Hasta 2026-12-08 `vault_onboard` sembraba `title: "<project> - Esqueleto de
    <Sección>"`. Al pasar al nombre estable (`<project> - Esqueleto - <Folder>`)
    las notas ya escritas se quedaron con el viejo, así que el título mentía
    sobre la sección. La migración vive aquí porque el título es de Autoría; el
    upgrade la delega por subproceso (P7), en vez de importar esta tool desde
    Ciclo de Vida. Cada nota pasa por `retitle_note`: fila `curated` en el
    change-log, `updatedAt` refrescado y sin tocar enlaces (el nombre del
    fichero no cambia). Un fallo por nota no aborta el resto; se lista. Las
    notas de 0 bytes se nombran y no se reescriben: no hay título que migrar y
    escribir contenido sería inventarlo.
    """
    raiz = _raiz()
    migradas: List[Dict[str, Any]] = []
    fallidas: List[Dict[str, Any]] = []
    vacias: List[str] = []
    for md in sorted(raiz.rglob("*.md")):
        rel = md.relative_to(raiz).as_posix()
        if is_snapshot_path(md):
            continue
        try:
            texto = md.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            fallidas.append({"path": rel, "error": f"{type(exc).__name__}: {exc}"})
            continue
        if not texto.strip():
            vacias.append(rel)
            continue
        fm, _ = parse_frontmatter_with_body(texto)
        titulo = str((fm or {}).get("title") or "")
        m = _RE_ESQUELETO_VIEJO.match(titulo)
        if not m:
            continue
        carpeta = md.parent.name
        if not carpeta or md.parent == raiz:
            continue
        nuevo = f"{m.group('project')} - Esqueleto - {carpeta}"
        res = retitle_note(rel, nuevo, dry_run=dry_run, agent=agent)
        if not res.get("ok"):
            fallidas.append({"path": rel,
                             "error": res.get("error_code") or res.get("message")})
        elif res.get("changed"):
            migradas.append({"path": rel, "from": titulo, "to": nuevo})
    return {
        "ok": not fallidas,
        "tool": "vault_move",
        "action": "upgrade_skeleton_titles",
        "dry_run": dry_run,
        "notes_retitled": migradas,
        "notes_failed": fallidas,
        "notes_empty": vacias,
    }


def move_note(
    from_path: str, to_path: str, dry_run: bool = False, backup: bool = True,
    note_type: Optional[str] = None, refrescar_secciones: bool = True,
    title: Optional[str] = None,
) -> Dict[str, Any]:
    """Mueve una nota a una nueva ubicación; con `note_type`, la reclasifica.
    AP-70: la politica invalida impide la mutacion gobernada.

    Con `title`, la nota se mueve y se retitula en la misma operación: el
    `title:` y, si coincide, el H1. Un título solo, sin `--to`, lo aplica
    `retitle_note` en su sitio.

    `refrescar_secciones=False` lo pasa `move_folder`, que rehace los índices
    de sección una sola vez al final: nota a nota, el índice de la carpeta de
    origen se regeneraba antes de vaciarla y la carpeta quedaba en pie.
    """
    rechazo = _fuera_del_vault(from_path, to_path) or _fuera_de_sesion(from_path, to_path)
    if rechazo:
        return rechazo
    if title is not None:
        try:
            title = _titulo_limpio(title)
        except ValueError as exc:
            return emit_error("vault_move", "INVALID_INPUT", str(exc))
    source = _raiz() / from_path
    destination = _raiz() / to_path

    # AP-70 + Fase H (C8): validar política (inmutable, no_borrar, AP-73, AP-75,
    # base_inmutable) antes de mover la nota para impedir evadir guards moviéndola.
    try:
        proteccion = motivo_proteccion_nota(source, _raiz(), accion="move")
    except PoliticaInvalidaError as exc:
        return emit_error("vault_move", "INVALID_INPUT", str(exc))
    if proteccion:
        codigo_prot, mensaje_prot = proteccion
        return emit_error("vault_move", codigo_prot, mensaje_prot)

    if not source.exists():
        return emit_error("vault_move", "FILE_NOT_FOUND", f"Archivo no encontrado: {from_path}")

    # AP-36: una nota movida sigue siendo una nota. `--to n.txt` o sin extensión
    # la sacaba de todo lector con `ok: true` (medido como consumidor, 2026-10-10).
    if source.suffix.lower() == ".md" and destination.suffix.lower() != ".md":
        return emit_error("vault_move", "INVALID_PATH",
                          f"AP-36: el destino de una nota tiene que ser .md: {to_path}")

    if destination.exists():
        return emit_error("vault_move", "INVALID_PATH", f"El destino ya existe: {to_path}")

    rechazo, reclasificado = _reclasificacion(source, from_path, to_path, note_type)
    if rechazo:
        return rechazo

    if reclasificado:
        try:
            prot_dest = motivo_proteccion_nota(destination, _raiz(), accion="write")
        except PoliticaInvalidaError as exc:
            return emit_error("vault_move", "INVALID_INPUT", str(exc))
        if prot_dest:
            codigo_prot, mensaje_prot = prot_dest
            return emit_error("vault_move", codigo_prot, mensaje_prot)

    if dry_run:
        return _mover_nota(source, destination, from_path, to_path, dry_run, backup,
                           reclasificado, refrescar_secciones, title)
    # La nota se mueve bajo su lock: un vault_append o vault_write concurrente
    # no puede escribir en el origen mientras desaparece (F1). Si otro escritor
    # la tiene, no se mueve nada y se dice.
    lock = tomar_lock(source, _LOCK_TIMEOUT)
    if lock is None:
        return {
            **emit_error(
                "vault_move", "NOTE_LOCKED",
                f"Otro escritor tiene {from_path}; no se movió nada.",
            ),
            "path": from_path,
        }
    with lock:
        if not source.exists():
            return emit_error("vault_move", "FILE_NOT_FOUND", f"Archivo no encontrado: {from_path}")
        return _mover_nota(source, destination, from_path, to_path, dry_run, backup,
                           reclasificado, refrescar_secciones, title)


def _reescribir_enlaces_entrantes(
    notas: List[Path], destination: Path, old_rel: str, new_rel: str,
    indice: Dict[str, List[str]], dry_run: bool,
) -> Dict[str, Any]:
    """Reescribe, en las notas que enlazan a la movida, los enlaces a ella.

    Sonda sin lock: casi ninguna nota enlaza a la movida, y tomar un lock
    por cada nota del vault sería caro. Solo las que cambian se reescriben,
    y se releen bajo su lock para no escribir encima de un append (F1).
    """
    links_updated = 0
    files_checked = 0
    links_pending: List[str] = []
    fallos_enlaces: List[str] = []
    links_bloqueados: List[str] = []
    links_ambiguous: List[str] = []

    for md in notas:
        if md == destination:
            continue

        files_checked += 1
        sonda = update_wiki_links_in_file(md, old_rel, new_rel, indice, dry_run=True)
        if sonda.get("ambiguous"):
            links_ambiguous.append(md.relative_to(_raiz()).as_posix())
        if not sonda.get("links_changed"):
            continue
        if dry_run:
            links_updated += 1
            continue
        nota_lock = tomar_lock(md, _LOCK_TIMEOUT)
        if nota_lock is None:
            rel = md.relative_to(_raiz()).as_posix()
            links_pending.append(rel)
            links_bloqueados.append(rel)
            continue
        with nota_lock:
            result = update_wiki_links_in_file(md, old_rel, new_rel, indice, dry_run=False)
        if result.get("ok") is False:
            rel = md.relative_to(_raiz()).as_posix()
            links_pending.append(rel)
            fallos_enlaces.append(f"links: {rel}: {result.get('error_code', 'error al actualizar')}; enlace pendiente")
        elif result.get("links_changed"):
            links_updated += 1

    return {
        "links_updated": links_updated,
        "files_checked": files_checked,
        "links_pending": links_pending,
        "fallos_enlaces": fallos_enlaces,
        "links_bloqueados": links_bloqueados,
        "links_ambiguous": links_ambiguous,
    }


def _retitular_despues_de_mover(
    source: Path, destination: Path, title: str,
) -> Tuple[Optional[Dict[str, Any]], Optional[Dict[str, Any]]]:
    """`(detalle_del_título, None)` o `(None, envelope_de_error)`.

    El retitulado entra en la misma operación: si el dueño de la escritura lo
    veta, la nota vuelve a su sitio y no se movió nada.
    """
    nuevo_texto, detalle = _cambiar_titulo(
        destination.read_text(encoding="utf-8"), title)
    try:
        atomic_write_text(destination, nuevo_texto)
    except NotaInmutableError as exc:
        shutil.move(str(destination), str(source))
        return None, emit_error("vault_move", "IMMUTABLE_NOTE", str(exc))
    return detalle, None


def _fila_de_titulo(to_path: str, titulo_cambiado: Dict[str, Any], title: str) -> Dict[str, Any]:
    """La fila `curated` del change-log: el retitulado también queda escrito."""
    from vault_change_log import vault_change_log_add

    return vault_change_log_add(
        action="curated", path=to_path,
        reason=(f"título: {titulo_cambiado['from'] or '(sin título)'} -> {title}"),
        agent="vault_move",
    )


def _mover_nota(
    source: Path, destination: Path, from_path: str, to_path: str,
    dry_run: bool, backup: bool, reclasificado: Optional[Dict[str, Any]] = None,
    refrescar_secciones: bool = True, title: Optional[str] = None,
) -> Dict[str, Any]:
    # The instant of the move, taken before anything changes on disk
    # (bigo-inmutabilidad, S8 b). The audit asks for `vault_graph` only while
    # the graph is older than this instant (QA-FL-08), and this move refreshes
    # the graph below: taken after that refresh, as it was until 2026-11-19,
    # every move on a vault whose change log already existed reported its own
    # refreshed graph as stale. Only the first move of a vault escaped it — it
    # created `change-log.md`, and that write refreshed the graph again.
    instante = datetime.now(timezone.utc).isoformat()
    # Con --dry-run nada toca el disco: ni la carpeta destino, ni los enlaces
    # de otras notas, ni el índice. Medido en v40.34: la simulación reescribía
    # `[[a]]` → `[[z]]` en las notas que enlazaban y creaba la carpeta destino
    # con su index.md, dejando enlaces a una nota que no se había movido.
    titulo_cambiado: Optional[Dict[str, Any]] = None
    if dry_run and title:
        _, titulo_cambiado = _cambiar_titulo(source.read_text(encoding="utf-8"), title)
    if not dry_run:
        destination.parent.mkdir(parents=True, exist_ok=True)
        if backup:
            # AP-36: el .bak NO se deja junto al nodo (contamina la sección y el
            # grafo); va a 00_System/.trash/ con timestamp para rastreabilidad.
            trash_dir = _raiz() / "00_System" / ".trash"
            trash_dir.mkdir(parents=True, exist_ok=True)
            ts = _tiempo.compacto()
            backup_path = trash_dir / f"{source.stem}-{ts}{source.suffix}.bak"
            shutil.copy2(source, backup_path)

        # El movimiento no pasa por `escritura_atomica`, así que el fencing se
        # comprueba aquí, lo último antes del hecho (auditoría del 2026-10-15):
        # quien perdió el lock de la nota mientras copiaba el respaldo no la
        # mueve por debajo del escritor que se la quitó. `LockPerdido` llega a
        # `wrap_main` como NOTE_LOCKED; el respaldo en `.trash/` no estorba.
        comprobar_toma(source)
        shutil.move(str(source), str(destination))
        if reclasificado:
            err_tipo = _escribir_tipo(destination, reclasificado["to"])
            if isinstance(err_tipo, dict) and err_tipo.get("ok") is False:
                shutil.move(str(destination), str(source))
                return err_tipo
        if title:
            titulo_cambiado, error = _retitular_despues_de_mover(source, destination, title)
            if error:
                return error

    old_stem = source.stem
    # AP-14: mover o renombrar no deja enlaces rotos, porque todo enlace que
    # Obsidian resuelve a la nota se reescribe aquí. La resolución es contra el
    # vault de ANTES del movimiento: el índice lleva el origen y no el destino.
    # Con `/` aunque corra en Windows: es la forma en que Obsidian escribe el
    # enlace anclado, y con `\` el `[[carpeta/nota]]` no se reescribía nunca.
    old_rel = source.relative_to(_raiz()).as_posix()
    new_rel = destination.relative_to(_raiz()).as_posix()
    # AP-57: el criterio de instantánea lo dueñece vault_io
    # (is_snapshot_path): vault-backups y .trash también quedan fuera y la
    # nota "como-usar-vault-backups" ya no sufre el falso positivo de cadena.
    notas = [md for md in _raiz().rglob("*.md") if not is_snapshot_path(md)]
    universo = {md.relative_to(_raiz()).as_posix() for md in notas} - {new_rel} | {old_rel}
    indice = indice_de_nombres(sorted(universo))

    enlaces = _reescribir_enlaces_entrantes(
        notas, destination, old_rel, new_rel, indice, dry_run)
    links_updated = enlaces["links_updated"]
    files_checked = enlaces["files_checked"]
    links_pending = enlaces["links_pending"]
    links_ambiguous = enlaces["links_ambiguous"]
    fallos_enlaces = enlaces["fallos_enlaces"]
    links_bloqueados = enlaces["links_bloqueados"]

    # A partir del shutil.move el movimiento ya es un hecho en disco. Si la
    # actualización de los índices falla (esquema legacy, JSON corrupto), la tool
    # no puede devolver ok:false: eso deja al agente creyendo que no movió nada
    # cuando sí lo hizo. Se degrada a aviso y se pide el reindex.
    degraded: List[str] = [
        f"links: {rel} tenía el lock tomado; su enlace sigue apuntando a {old_stem}"
        for rel in links_bloqueados
    ] + fallos_enlaces

    def _safe(nombre: str, fn) -> Dict[str, Any]:
        try:
            return fn()
        except Exception as exc:  # noqa: BLE001 - el movimiento ya ocurrió
            degraded.append(f"{nombre}: {type(exc).__name__}: {exc}")
            return {"updated": False, "error": str(exc)}

    search_result = _safe("search-index", lambda: update_search_index(from_path, to_path, dry_run))
    graph_result = _safe("graph", lambda: update_graph(from_path, to_path, dry_run))
    if not dry_run:
        dominio = _safe("domain-indexes", lambda: actualizar_indices_de_dominio(from_path, to_path))
        degraded.extend(f"domain-indexes: {r} ilegible" for r in dominio.get("unreadable", []))
    # AP-47: `shutil.move` no pasa por el write path, así que ningún índice de
    # sección se enteraba: la nota seguía listada en el de origen (medido como
    # consumidor, 2026-10-10). Se rehacen origen y destino, una vez cada uno.
    secciones: List[Dict[str, Any]] = []
    if not dry_run and refrescar_secciones:
        for ruta in dict.fromkeys((source, destination)):
            hecho = refrescar_seccion(ruta)
            if hecho.get("section") and hecho["section"] not in {x["section"] for x in secciones}:
                secciones.append(hecho)
            if not hecho.get("ok"):
                degraded.append(f"section-index: {hecho.get('section')}: {hecho.get('message')}")

    move_record = {
        "from": from_path,
        "to": to_path,
        "timestamp": instante,
        "links_updated": links_updated,
        "files_checked": files_checked,
        "dry_run": dry_run,
    }

    change_log = None
    if not dry_run:
        # SP-01: la fila `moved` del change-log legible (`00_System/change-log.md`
        # y `.change-log.jsonl`, append-only). `vault_write`, `vault_delete`, `vault_undo` y el
        # append dejan la suya — hasta v41.17 el movimiento solo quedaba en el
        # move-log y en `.tool-trace.json`, y la acción `moved` existía en el
        # contrato del log pero nadie la emitía (medido contra un vault ajeno
        # al estándar, 2026-10-22).
        # bigo-inmutabilidad, S8 (b): esa fila es el ÚNICO registro del
        # movimiento. `move-log.json` guardaba el mismo hecho otra vez; ya no
        # se escribe (queda congelado y se sigue leyendo, por su dueño), y la
        # fila lleva el instante del movimiento (`moved_at`) que el audit y el
        # grafo leían de él.
        hecho = _safe("change-log", lambda: _entrada_change_log(from_path, to_path, instante))
        if hecho.get("id"):
            change_log = {"id": hecho["id"], "action": "moved"}

    change_log_titulo = None
    if titulo_cambiado and not dry_run:
        hecho_titulo = _safe("change-log-title",
                              lambda: _fila_de_titulo(to_path, titulo_cambiado, title))
        if hecho_titulo.get("id"):
            change_log_titulo = {"id": hecho_titulo["id"], "action": "curated"}

    return {
        "ok": True,
        **write_report(),
        "dry_run": dry_run,
        "moved": f"{from_path} -> {to_path}",
        "change_log": change_log,
        "title_change": titulo_cambiado,
        "title_change_log": change_log_titulo,
        "reclassified": reclasificado,
        "links_updated": links_updated,
        "files_checked": files_checked,
        "search_index_updated": search_result.get("updated"),
        "graph_updated": graph_result.get("updated"),
        "section_index": secciones,
        "links_pending": links_pending,
        # Notas con un enlace que resuelve a la movida y a otra a la vez: no se
        # reescribe porque elegir sería inventar la identidad (AP-17).
        "links_ambiguous": links_ambiguous,
        "degraded": degraded,
        "next": ("Revisar links_pending y resolver los enlaces sin vulnerar la politica; despues ejecutar vault_reindex --graph"
                 if links_pending else "vault_reindex --graph" if degraded else None),
        "record": move_record,
    }


def _entrada_change_log(from_path: str, to_path: str,
                        moved_at: Optional[str] = None) -> Dict[str, Any]:
    """La constancia de SP-01 para un movimiento, por el dueño del log.

    Import diferido (AP-58): arista unidireccional — `vault_change_log` no
    importa `vault_move`, este lo consulta a él."""
    from vault_change_log import vault_change_log_add

    return vault_change_log_add(
        action="moved",
        path=from_path,
        new_path=to_path,
        reason="moved by vault_move",
        agent="vault_move",
        moved_at=moved_at,
    )


def move_folder(
    from_folder: str, to_folder: str, dry_run: bool = False
) -> Dict[str, Any]:
    """Mueve una carpeta completa: notas, subcarpetas y adjuntos.

    Medido en v40.34: con `relative.name` las notas de una subcarpeta se
    buscaban en la raíz de la carpeta, fallaban con FILE_NOT_FOUND, y el
    `shutil.rmtree(source)` final las borraba junto con todo adjunto que no
    fuera `.md` — con `ok: true`. Ahora nada se borra:

    - todos los destinos se comprueban ANTES de mover nada; si uno existe,
      INVALID_PATH y la carpeta queda intacta;
    - cada fichero conserva su ruta relativa (subcarpetas incluidas);
    - los índices generados (`index.md`) los rehace el destino, así que el
      del origen va a `00_System/.trash/` en vez de a la basura;
    - del origen solo se retiran los directorios que quedan vacíos.
    """
    rechazo = _fuera_del_vault(from_folder, to_folder) or _fuera_de_sesion(from_folder, to_folder)
    if rechazo:
        return rechazo
    source = _raiz() / from_folder
    destination = _raiz() / to_folder

    # AP-70: validar la política antes de mover la carpeta.
    try:
        seccion = nota_es_inmutable(source, _raiz())
    except PoliticaInvalidaError as exc:
        return emit_error("vault_move", "INVALID_INPUT", str(exc))
    if seccion:
        return emit_error("vault_move", "IMMUTABLE_NOTE", f"La seccion '{seccion}' es inmutable: no se mueve {from_folder}.")

    if not source.exists():
        return emit_error("vault_move", "FOLDER_NOT_FOUND", f"Carpeta no encontrada: {from_folder}")

    if destination.exists():
        return emit_error("vault_move", "INVALID_PATH", f"El destino ya existe: {to_folder}")

    rechazo = _destino_invalido(from_folder, to_folder.replace("\\", "/").strip("/"))
    if rechazo:
        return rechazo

    ficheros = sorted(
        f for f in source.rglob("*")
        if f.is_file() and ".history" not in f.parts and ".locks" not in f.parts
    )
    indices = [f for f in ficheros if f.suffix == ".md" and es_nombre_reservado(f.name)]
    notas = [f for f in ficheros if f.suffix == ".md" and f not in indices]
    adjuntos = [f for f in ficheros if f.suffix != ".md"]

    # CN-02 entero antes de mover nada: un tipo ajeno a mitad de la carpeta
    # dejaría la mitad movida. La carpeta no reclasifica; nota a nota, --type.
    ajenos = []
    for f in notas:
        rel = f"{to_folder}/{f.relative_to(source).as_posix()}"
        tipo = _tipo_de(f)
        motivo = _tipo_ajeno(_carpeta_de(rel), tipo) if tipo else None
        if motivo:
            ajenos.append(f"{f.relative_to(source).as_posix()}: {motivo}")
    if ajenos:
        return emit_error(
            "vault_move", "INVALID_INPUT",
            f"CN-02: {len(ajenos)} nota(s) no pueden vivir en {to_folder}: {ajenos[:5]}",
            pista=_pista_de_tipo(to_folder) + " Con --folder no hay --type: moverlas una a una.",
        )

    plan = [(f, f.relative_to(source).as_posix()) for f in notas + adjuntos]
    ocupados = [rel for _, rel in plan if (destination / rel).exists()]
    if ocupados:
        return emit_error(
            "vault_move", "INVALID_PATH",
            f"Destinos ya existentes en {to_folder}: {ocupados[:5]}",
        )

    notes_moved = []
    attachments_moved = []
    for k, (f, rel) in enumerate(plan):
        origen = f"{from_folder}/{rel}"
        nuevo = f"{to_folder}/{rel}"
        if f.suffix == ".md":
            result = move_note(origen, nuevo, dry_run=dry_run, backup=False,
                               refrescar_secciones=False)
            if not result.get("ok"):
                # El plan se comprobó entero; si aun así falla, se para aquí con
                # lo ya movido declarado, y el origen conserva el resto.
                return {
                    **result,
                    "notes_moved": len(notes_moved),
                    "details": notes_moved,
                    "attachments_moved": attachments_moved,
                    "pending": [r for _, r in plan[k:]],
                }
            notes_moved.append({"from": rel, "to": nuevo})
        else:
            if not dry_run:
                (destination / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(f), str(destination / rel))
            attachments_moved.append(nuevo)

    trashed = []
    if not dry_run:
        if indices:
            trash_dir = _raiz() / "00_System" / ".trash"
            trash_dir.mkdir(parents=True, exist_ok=True)
            ts = _tiempo.compacto()
            for f in indices:
                rel = f.relative_to(source).as_posix()
                if not f.exists():
                    continue
                apartado = trash_dir / f"{rel.replace('/', '__')}-{ts}.bak"
                shutil.move(str(f), str(apartado))
                trashed.append(apartado.relative_to(_raiz()).as_posix())
        # Solo directorios vacíos, de dentro hacia fuera. Lo que quede (un
        # fichero que llegó durante el movimiento) se queda donde está.
        for d in sorted((p for p in source.rglob("*") if p.is_dir()),
                        key=lambda p: len(p.parts), reverse=True) + [source]:
            try:
                if (d / ".locks").is_dir():
                    (d / ".locks").rmdir()  # solo si está vacío
                d.rmdir()
            except OSError:
                pass

    # AP-47: los índices de sección, una vez y con la carpeta ya vaciada. Se
    # nombra un `index.md` de cada carpeta para que el criterio de sección sea
    # el de `refrescar_indice_de_seccion`, exista o no la carpeta todavía.
    secciones: List[Dict[str, Any]] = []
    if not dry_run:
        for carpeta in dict.fromkeys((source, destination)):
            hecho = refrescar_seccion(carpeta / "index.md")
            if hecho.get("section") and hecho["section"] not in {x["section"] for x in secciones}:
                secciones.append(hecho)

    return {
        "ok": True,
        **write_report(),
        "dry_run": dry_run,
        "section_index": secciones,
        "notes_moved": len(notes_moved),
        "details": notes_moved,
        "attachments_moved": attachments_moved,
        "indexes_trashed": trashed,
        "source_removed": not source.exists(),
    }


def relink_note(in_path: str, link: str, to_path: str, dry_run: bool = False) -> Dict[str, Any]:
    """Reescribe en `in_path` el enlace roto `link` para que apunte a `to_path` (FLAG-003).

    Es la reparación de un solo enlace entrante cuando el nombre del fichero
    destino no sale de `slugify(title)` (un slug heredado): `vault_write` no
    renombra y mover la nota reescribiría todos sus backlinks. Solo se toca un
    enlace que no resuelve a nada y cuyo destino escrito es `link`; el ancla,
    el alias y el `!` se conservan, y el destino nuevo sale en la forma corta
    de Obsidian. Si el enlace no está o ya resuelve, no se escribe nada.
    """
    rechazo = _fuera_del_vault(in_path, to_path) or _fuera_de_sesion(in_path)
    if rechazo:
        return rechazo
    nota = _raiz() / in_path
    destino = _raiz() / to_path
    if not nota.is_file():
        return emit_error("vault_move", "FILE_NOT_FOUND", f"Archivo no encontrado: {in_path}")
    if not destino.is_file():
        return emit_error("vault_move", "FILE_NOT_FOUND", f"La nota destino no existe: {to_path}")
    try:
        proteccion = motivo_proteccion_nota(nota, _raiz(), accion="write")
    except PoliticaInvalidaError as exc:
        return emit_error("vault_move", "INVALID_INPUT", str(exc))
    if proteccion:
        return emit_error("vault_move", proteccion[0], proteccion[1])

    buscado = _sin_md(link.strip()).lower()
    desde = nota.relative_to(_raiz()).as_posix()
    new_rel = destino.relative_to(_raiz()).as_posix()
    notas = [md for md in _raiz().rglob("*.md") if not is_snapshot_path(md)]
    indice = indice_de_nombres(sorted(md.relative_to(_raiz()).as_posix() for md in notas))
    cambios = 0

    def wikilink(m: "re.Match[str]") -> str:
        nonlocal cambios
        interior = m.group(2)
        corte = next((i for i, c in enumerate(interior) if c in "#|"), len(interior))
        escrito, resto = interior[:corte], interior[corte:]
        if _sin_md(escrito.strip()).lower() != buscado:
            return m.group(0)
        if resolver_wikilink(escrito, Path(desde), indice)[0]:
            return m.group(0)  # ya resuelve: no es el enlace roto
        cambios += 1
        return f"{m.group(1)}[[{posixpath.basename(_sin_md(new_rel))}{resto}]]"

    lock = tomar_lock(nota, _LOCK_TIMEOUT) if not dry_run else None
    if not dry_run and lock is None:
        return {**emit_error("vault_move", "NOTE_LOCKED",
                             f"Otro escritor tiene {in_path}; no se cambió nada."), "path": in_path}
    with (lock if lock is not None else nullcontext()):
        contenido = nota.read_text(encoding="utf-8")
        nuevo = _RE_WIKILINK_ENTERO.sub(wikilink, contenido)
        if not cambios:
            return emit_error("vault_move", "LINK_NOT_FOUND",
                              f"No hay en {in_path} un enlace roto a «{link}».",
                              pista="Comprobar el texto exacto del enlace con vault_audit.")
        if not dry_run:
            try:
                atomic_write_text(nota, nuevo)
            except NotaInmutableError as exc:
                return emit_error("vault_move", "IMMUTABLE_NOTE", str(exc))
            refrescar_grafo(nota)
    return {"ok": True, "path": desde, "to": new_rel, "links_changed": cambios,
            "dry_run": dry_run}


def notas_que_enlazan(rel: str, ilegibles: Optional[List[str]] = None) -> List[str]:
    """Notas con algún enlace que resuelve a `rel`, con el criterio de mover (AP-14).

    Es el que `_mover_nota` usa para reescribir: wikilink por nombre o ruta,
    con ancla y alias, y enlace markdown. `vault_delete` lo lee para avisar de
    lo que deja roto; un criterio propio allí sería AP-57.

    RDD-23: una nota que no se puede leer no se da por «no enlaza» en
    silencio; si se pasa `ilegibles`, se anota allí para que el sobre lo diga.
    """
    # AP-57: dueño del criterio en vault_io.is_snapshot_path (igual que en
    # la lista de notas del índice: una sola definición).
    notas = [md for md in _raiz().rglob("*.md") if not is_snapshot_path(md)]
    indice = indice_de_nombres(sorted(md.relative_to(_raiz()).as_posix() for md in notas))
    enlazan = []
    for md in notas:
        desde = md.relative_to(_raiz()).as_posix()
        if desde == rel:
            continue
        try:
            contenido = md.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            if ilegibles is not None:
                ilegibles.append(desde)
            continue
        if _reescribir_enlaces(contenido, desde, rel, rel, indice)[1]:
            enlazan.append(desde)
    return sorted(enlazan)


def check_move_impact(from_path: str, to_path: str,
                      note_type: Optional[str] = None) -> Dict[str, Any]:
    """Analiza el impacto de un movimiento sin ejecutarlo.

    El impacto anunciado es el de un movimiento que se puede hacer: hasta
    2026-11-30 respondía `ok:true` a un destino que `move_note` rechaza por
    CN-02 (tipo ajeno a la sección), destino existente o extensión no `.md`
    (H-BX-1, medido sobre el onboarding de BuilderX). Aplica las mismas
    validaciones de solo lectura que `move_note`; no toma locks ni escribe.
    """
    rechazo = _fuera_del_vault(from_path, to_path)
    if rechazo:
        return rechazo
    source = _raiz() / from_path
    destination = _raiz() / to_path

    if not source.exists():
        return emit_error("vault_move", "FILE_NOT_FOUND", f"Archivo no encontrado: {from_path}")
    if source.suffix.lower() == ".md" and destination.suffix.lower() != ".md":
        return emit_error("vault_move", "INVALID_PATH",
                          f"AP-36: el destino de una nota tiene que ser .md: {to_path}")
    if destination.exists():
        return emit_error("vault_move", "INVALID_PATH", f"El destino ya existe: {to_path}")
    rechazo, reclasificado = _reclasificacion(source, from_path, to_path, note_type)
    if rechazo:
        return rechazo

    old_rel = source.relative_to(_raiz()).as_posix()

    # El mismo criterio con el que `_mover_nota` reescribe (AP-57): el impacto
    # que se anuncia es el que el movimiento va a tener.
    ilegibles: List[str] = []
    backlinks = notas_que_enlazan(old_rel, ilegibles)

    return {
        "ok": True,
        **write_report(),
        "source": from_path,
        "destination": to_path,
        "backlinks_count": len(backlinks),
        "backlinks": backlinks,
        # RDD-23: notas que no se pudieron leer; pueden enlazar y no constan.
        **({"unreadable_notes": sorted(ilegibles)} if ilegibles else {}),
        "will_update_index": True,
        "will_update_graph": True,
        **({"reclassified": reclasificado} if reclasificado else {}),
    }


def main():
    parser = argparse.ArgumentParser(
        description="Vault Move - Reubica notas entre carpetas",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Ejemplos:
  python vault_move.py --from "01_Projects/old/note.md" --to "03_Decisions/note.md"
  python vault_move.py --folder "01_Projects/old" --to "01_Projects/new"
  python vault_move.py --from "01_Projects/foo.md" --to "03_Decisions/foo.md" --dry-run
  python vault_move.py --from "01_Projects/foo.md" --title "Foo, la decisión"
  python vault_move.py --from "01_Projects/foo.md" --to "03_Decisions/foo.md" --title "Foo, la decisión"
  python vault_move.py --impact --from "01_Projects/foo.md" --to "03_Decisions/foo.md"
  python vault_move.py --relink --in "04_Sessions/s.md" --link "nota-2-5-1" --to "19_Audits/nota-251.md"
  python vault_move.py --upgrade-skeleton-titles --dry-run
        """,
        allow_abbrev=False,
    )

    parser.add_argument("--from", dest="from_path", type=str, help="Nota origen")
    parser.add_argument("--to", dest="to_path", type=str, help="Nota destino")
    parser.add_argument(
        "--folder", type=str, help="Carpeta origen (mover toda la carpeta)"
    )
    parser.add_argument(
        "--to-folder", dest="to_folder", type=str, help="Carpeta destino"
    )
    parser.add_argument("--dry-run", action="store_true", help="Simular sin aplicar")
    parser.add_argument(
        "--type", dest="note_type", type=str,
        help="Nuevo type de la nota (con --from/--to): reclasificarla al cambiar de sección",
    )
    parser.add_argument(
        "--title", dest="title", type=str,
        help="Nuevo título (con --from): retitula en su sitio, o al mover si hay --to",
    )
    parser.add_argument(
        "--impact", action="store_true", help="Analizar impacto sin ejecutar"
    )
    parser.add_argument(
        "--relink", action="store_true",
        help="Reescribe un enlace roto de --in para que apunte a --to (FLAG-003)",
    )
    parser.add_argument("--in", dest="in_path", type=str, help="Nota que tiene el enlace roto (con --relink)")
    parser.add_argument("--link", type=str, help="Destino escrito del enlace roto (con --relink)")
    parser.add_argument(
        "--upgrade-skeleton-titles", action="store_true",
        help="Migrar los títulos '... - Esqueleto de ...' al nombre estable con el folder",
    )
    parser.add_argument("--json", action="store_true", help="Salida JSON")

    args = parser.parse_args()

    def uso_invalido(mensaje: str) -> int:
        # Con --json (lo que pasa siempre el MCP) la salida entera es un
        # envelope: un «Error:» en texto plano no lo puede leer el servidor.
        if args.json:
            print(json.dumps(emit_error("vault_move", "INVALID_INPUT", mensaje),
                             indent=2, ensure_ascii=False))
        elif mensaje:
            print(f"Error: {mensaje}")
        else:
            parser.print_help()
        return 1

    if args.upgrade_skeleton_titles:
        result = upgrade_skeleton_titles(dry_run=args.dry_run)
    elif args.relink:
        if not (args.in_path and args.link and args.to_path):
            return uso_invalido("--relink requiere --in, --link y --to")
        result = relink_note(args.in_path, args.link, args.to_path, dry_run=args.dry_run)
    elif args.impact:
        if not args.from_path or not args.to_path:
            return uso_invalido("--impact requiere --from y --to")
        result = check_move_impact(args.from_path, args.to_path, note_type=args.note_type)
    elif args.note_type is not None and not (args.from_path and args.to_path):
        return uso_invalido("--type solo vale con --from y --to: se reclasifica nota a nota")
    elif args.title is not None and not args.from_path:
        return uso_invalido("--title requiere --from: se retitula una nota")
    elif args.title is not None and args.folder:
        return uso_invalido("--title no vale con --folder: el título es de una nota")
    elif args.folder:
        if not args.to_folder:
            return uso_invalido("--folder requiere --to-folder")
        result = move_folder(args.folder, args.to_folder, dry_run=args.dry_run)
    elif args.from_path and args.title is not None and not args.to_path:
        result = retitle_note(args.from_path, args.title, dry_run=args.dry_run)
    elif args.from_path and args.to_path:
        result = move_note(args.from_path, args.to_path, dry_run=args.dry_run,
                           note_type=args.note_type, title=args.title)
    elif args.json:
        return uso_invalido("indica --from y --to, --from y --title, o --folder y --to-folder")
    else:
        return uso_invalido("")

    if args.json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
    else:
        if result.get("ok", True):
            if args.dry_run:
                print(f"[SIMULACIÓN] ", end="")
            if "notes_moved" in result:
                print(f"Notas movidas: {result['notes_moved']}")
            elif "notes_retitled" in result:
                print(f"Retituladas: {len(result['notes_retitled'])}")
            elif "title" in result:
                print(f"Retitulada: {result.get('path')} -> {result['title']['to']}")
            else:
                print(f"Movido: {result.get('moved')}")
                print(f"Links actualizados: {result.get('links_updated')}")
                if args.impact:
                    print(f"Backlinks encontrados: {result.get('backlinks_count')}")
        else:
            print(f"Error: {mensaje_de(result) or 'Unknown error'}")
            return 1

    return 0 if result.get("ok", True) else 1


if __name__ == "__main__":
    # Recorre el vault entero para reescribir los enlaces entrantes: medido en
    # un vault de ~450 notas, en frío superaba el límite genérico de 60 s y el
    # corte podía dejar el movimiento hecho y los enlaces a medio actualizar.
    # Mismo criterio que `vault_reindex` y `vault_init`: un presupuesto de
    # vault, y un `VAULT_TOOL_TIMEOUT` mayor sigue mandando.
    sys.exit(wrap_main(main, "vault_move", timeout=presupuesto_de_vault()))
