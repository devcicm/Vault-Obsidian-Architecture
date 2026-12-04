#!/usr/bin/env python3

"""

Vault Search Tool — Full-text weighted search



Searches the vault using weighted scoring: title×4 + word matches + preview matches.

Returns up to 20 results ordered by score.



Usage:

    python vault_search.py --query "mcp tools ansible"

    python vault_search.py --query "deployment" --folder "08_Runbooks"

    python vault_search.py --query "api" --tag "mcp"

"""


import argparse

import hashlib

import json

import os
import re

import sys

from vault_errors import emit_error, wrap_main

from pathlib import Path

from typing import Any, Dict, List, Optional


# Configuration


sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from vault.autoria.repositorio import RepositorioAutoria  # noqa: E402
from vault.kernel import construir  # noqa: E402
from vault.kernel.direccion import direccion, secciones  # noqa: E402
from vault.kernel.normalizacion import STOPWORDS, fold_accents  # noqa: E402
from vault.kernel.enumeracion import dentro_de_la_raiz  # noqa: E402
from vault.kernel.safety import (  # noqa: E402
    SENSITIVITY_ORDER, excede_sensibilidad, sensibilidad_efectiva)
from vault_io import assert_within_vault, is_snapshot_path  # noqa: E402
from vault_lib import parse_frontmatter, separar_frontmatter  # noqa: E402
from vault_entorno import leer as leer_entorno  # dueño del registro (AP-49/05)
from vault.kernel.vigencia import (  # noqa: E402
    ciclo_de_vida, es_seccion_historica, motivo_de_fila, motivo_historico)


#: Campos de la fila que la búsqueda en vivo toma del índice cuando la nota no
#: cambió desde la última indexación (ESC-1). Son los que `_notas_visibles_en_vivo`
#: calcula, con la misma normalización (`reconstruccion.fila`): la CIA no está
#: y `_sensibilidad` la lee solo de las coincidencias.
_CAMPOS_HEREDADOS = ("title", "preview", "tags", "updatedAt", "topic",
                     "terms", "length", "lifecycle")


def _filas_indexadas(root: Path) -> Dict[str, Dict[str, Any]]:
    """Filas con huella del índice, por ruta. Un índice ausente o roto no es un
    error aquí: la búsqueda en vivo parsea entonces cada nota, como antes."""
    try:
        datos = json.loads(_index_file().read_text(encoding="utf-8"))
        filas = datos.get("notes", []) if isinstance(datos, dict) else []
    except (OSError, UnicodeError, ValueError):  # silencio: default (se parsea en vivo)
        return {}
    return {str(f["path"]): f for f in filas
            if isinstance(f, dict) and f.get("path")
            and isinstance(f.get("content_hash"), str) and len(f["content_hash"]) == 64
            and all(c in f for c in _CAMPOS_HEREDADOS)}


def _fila_heredada(fila: Dict[str, Any], crudo: bytes) -> Optional[Dict[str, Any]]:
    """La fila del índice si sus bytes siguen siendo los indexados (ESC-1)."""
    if hashlib.sha256(crudo).hexdigest() != fila["content_hash"]:
        return None
    return {"path": fila["path"], **{c: fila[c] for c in _CAMPOS_HEREDADOS}, "_heredada": True}


def _notas_visibles_en_vivo(root: Path):
    """Read current visible Markdown for MCP; do not follow symlinks or history.

    ESC-1: el inventario sigue siendo el disco —raíz, notas sin indexar y
    borradas incluidas—, pero una nota cuyos bytes coinciden con la huella del
    índice reutiliza su fila: solo se parsea (YAML + BM25) lo nuevo o cambiado.
    """
    notes, skipped = [], []
    indexadas = _filas_indexadas(root)
    def onerror(exc):
        skipped.append(str(exc))
    for directory, dirs, files in os.walk(root, followlinks=False, onerror=onerror):
        parent = Path(directory)
        # `is_symlink()` no ve las uniones de Windows: la ruta real manda (S-P1-1).
        dirs[:] = [d for d in dirs if not d.startswith('.') and not is_snapshot_path(d)
                   and not (parent / d).is_symlink() and dentro_de_la_raiz(parent / d, root)]
        for name in files:
            if name.startswith('.') or not name.lower().endswith('.md'):
                continue
            path = parent / name
            if path.is_symlink() or not dentro_de_la_raiz(path, root):
                continue
            try:
                relativa = path.relative_to(root).as_posix()
                crudo = path.read_bytes()
                heredada = _fila_heredada(indexadas[relativa], crudo) if relativa in indexadas else None
                if heredada is not None:
                    notes.append(heredada)
                    continue
                text = crudo.decode('utf-8').replace('\r\n', '\n').replace('\r', '\n')
                meta = parse_frontmatter(text) or {}
                tags = meta.get('tags') or []
                if isinstance(tags, str):
                    tags = [t.strip() for t in tags.split(',') if t.strip()]
                titulo = meta.get('title') or path.stem
                cuerpo = separar_frontmatter(text)[1]
                notes.append({'path': path.relative_to(root).as_posix(),
                              'title': titulo,
                              'preview': cuerpo.strip()[:200].replace('\n', ' '),
                              'tags': tags, 'updatedAt': meta.get('updatedAt') or meta.get('createdAt') or '',
                              'topic': _repo(root).formas_de_topico(meta.get('topic')),
                              **_repo(root).estadisticas_bm25(str(titulo), cuerpo),
                              'lifecycle': ciclo_de_vida(meta),
                              'cia_sensitivity': sensibilidad_efectiva(text)})
            except (OSError, UnicodeError, ValueError) as exc:
                skipped.append(f'{path.relative_to(root).as_posix()}: {type(exc).__name__}')
    return notes, skipped


def _raiz() -> Path:
    """La raiz del vault, resuelta al usarse."""
    return _repo().raiz


def _repo(root=None) -> RepositorioAutoria:
    """Resuelve el vault al usarse, no al importarse (AP-49)."""
    return RepositorioAutoria(construir(root))


def _index_file() -> Path:
    return _repo().indice_busqueda


def _forma(texto: str) -> str:
    """AP-44: la forma con que se compara texto — sin acentos ni mayúsculas.

    Hasta 2026-10-10 era `.lower()`: «cancion» no encontraba «Canción» ni
    «CONFIGURACION» a «configuración» (medido como consumidor).
    """
    return fold_accents(texto or "").casefold()


def _en_carpeta(ruta: str, folder: str) -> bool:
    """La carpeta es un componente de la ruta, no un prefijo de texto."""
    folder = folder.strip("/")
    return ruta == folder or ruta.startswith(folder + "/")


#: Lexical rankings `vault_search` can use. `pesos` is the historical one
#: (title x4, tags, 200-character preview); `bm25` scores the whole note with
#: the term statistics `vault_reindex` stores (`vault.indices.bm25`).
RANKINGS = ("pesos", "bm25")

#: The default is a measured decision, not a preference: BM25 is adopted only
#: if the agent bench recall (`recall_pack_ajeno`) does not regress. The
#: numbers are in `scripts/README.md` (vault_search) and the feature log.
RANKING_POR_DEFECTO = "pesos"


def formas_de_topico(crudo: Any) -> List[str]:
    """Tópicos en la forma del índice (ADR-0020); un solo dueño para search y context_pack."""
    return _repo().formas_de_topico(crudo)


def _pasa_filtros(note: Dict[str, Any], folder: Optional[str], tag: Optional[str]) -> bool:
    """Folder and tag filters, shared by every ranking."""
    if folder and not _en_carpeta(note.get("path", ""), folder):
        return False
    # AP-44: la tag se compara con la normalización con que `vault_write` la
    # guardó; `--tag Música` no encontraba la `musica` que él mismo escribió.
    forma = _repo().forma_de_etiqueta if tag else None
    if tag and forma(tag) not in {forma(str(t)) for t in note.get("tags", [])}:
        return False
    return True


def score_note(note: Dict[str, Any], query: str, folder: Optional[str], tag: Optional[str]) -> float:

    """Calculate weighted search score for a note."""

    if not _pasa_filtros(note, folder, tag):

        return 0


    query_lower = _forma(query)

    # Each word scores as a substring, so a stopword matched almost every
    # title ("de" inside "decisions", "index"). Same list as the query parser;
    # a query made only of stopwords keeps them (it is still a question).
    query_words = [w for w in query_lower.split() if w not in STOPWORDS] or query_lower.split()


    score = 0

    title_lower = _forma(note.get("title", ""))


    # Title matches (weight ×4)

    if query_lower in title_lower:

        score += 40

    for word in query_words:

        if word in title_lower:

            score += 4


    # Tag matches

    for tag_item in note.get("tags", []):

        tag_lower = _forma(str(tag_item))

        if query_lower in tag_lower:

            score += 3

        for word in query_words:

            if word in tag_lower:

                score += 1


    # Preview/body matches (weight ×1)

    preview_lower = _forma(note.get("preview", ""))

    if query_lower in preview_lower:

        score += 10

    for word in query_words:

        if word in preview_lower:

            score += 1


    return score


#: RDD-22: cuántas notas de cabeza se parten en secciones con `--direcciones`,
#: y cuántas secciones se devuelven por nota. La localización es perezosa:
#: solo paga quien la pide, y solo sobre notas que BM25 ya eligió.
NOTAS_CON_DIRECCION = 5
SECCIONES_POR_NOTA = 3


def _localizar(query: str, resultados: List[Dict[str, Any]]) -> None:
    """Añade la dirección de memoria a cada resultado y sus mejores secciones a los primeros.

    ADR-0018 (opción D): BM25 local sobre las secciones de la nota, con el
    mismo tokenizador del índice. El índice no cambia de forma.
    """
    repo = _repo()
    for n, resultado in enumerate(resultados):
        ruta = resultado["path"]
        resultado["direccion"] = direccion(ruta)
        if n >= NOTAS_CON_DIRECCION:
            continue
        # Una ruta del índice que escapa de la raíz no se lee (AP-36).
        try:
            nota = assert_within_vault(repo.raiz / ruta, repo.raiz)
            texto = nota.read_text(encoding="utf-8", errors="replace")
        except ValueError:
            resultado["secciones_error"] = "ruta fuera de la raíz: no se lee"  # RDD-23
            continue
        except OSError as exc:
            resultado["secciones_error"] = f"nota ilegible: {type(exc).__name__}"  # RDD-23
            continue
        lista = secciones(texto)
        filas = [{"path": str(k), **repo.estadisticas_bm25(" ".join(s.ruta), s.cuerpo)}
                 for k, s in enumerate(lista)]
        puntos = repo.puntuar_bm25(query, filas)
        mejores = sorted(puntos.items(), key=lambda kv: (-kv[1], int(kv[0])))[:SECCIONES_POR_NOTA]
        resultado["secciones"] = [
            {**direccion(ruta, lista[int(k)]), "score": v,
             "extracto": " ".join(lista[int(k)].cuerpo.split())[:200]}
            for k, v in mejores]


def _pide_historia(folder: Optional[str]) -> bool:
    """Searching inside a section that holds history is asking for history."""
    if not folder:
        return False
    from vault.kernel.contenido import CARPETA_FUENTES

    carpeta = folder.replace("\\", "/").strip("/")
    return es_seccion_historica(carpeta) or _en_carpeta(carpeta + "/x.md", CARPETA_FUENTES)


#: Bitacoras de sistema que generan ruido en busquedas operativas (DZ-07).
#: Quedan fuera de resultados por defecto y se cuentan en `history_excluded`
#: como `system_log`; vuelven con `--incluir-historico` o `--folder 00_System`.
_BITACORAS_DE_SISTEMA = frozenset({"00_System/change-log.md"})


def _sensibilidad(ruta: str, filas: Dict[str, Dict[str, Any]]) -> str:
    """La CIA de una coincidencia: la de su fila en vivo o la de su nota en disco.

    El índice no guarda `cia_sensitivity`; leer solo las coincidencias cuesta
    lo mismo que la vigencia. Lo que no se puede leer, o sale del vault, se
    trata como `restricted` (fallo cerrado, M-P1-1).
    """
    fila = filas.get(ruta) or {}
    if fila.get("cia_sensitivity"):
        return str(fila["cia_sensitivity"])
    nota = _raiz() / ruta
    try:
        assert_within_vault(nota, _raiz())
        if not dentro_de_la_raiz(nota, _raiz()):
            return "restricted"
        return sensibilidad_efectiva(nota.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, ValueError):
        return "restricted"


class _FiltroDeHistoria:
    """Leaves history out of the matches, counting it by reason.

    The rule is `vault.kernel.vigencia` (shared with the context pack); it
    reads the row's `lifecycle`, so no note is read. A row written before the
    row carried it is decided by reading that one matching note.
    """

    def __init__(self, activo: bool, excluir_sistema: bool = False) -> None:
        self.activo = activo
        self.excluir_sistema = excluir_sistema
        self.excluidas: Dict[str, str] = {}
        self.sin_ciclo = 0

    def _motivo(self, path: str, fila: Dict[str, Any]) -> Optional[str]:
        try:
            return motivo_de_fila(fila)
        except KeyError:
            self.sin_ciclo += 1
        ruta = _raiz() / path
        try:
            assert_within_vault(ruta, _raiz())
            meta = parse_frontmatter(ruta.read_text(encoding="utf-8")) or {}
        except (OSError, UnicodeError, ValueError):
            meta = {}
        return motivo_historico(path, meta)

    def excluye(self, nota: Dict[str, Any], filas: Dict[str, Dict[str, Any]]) -> bool:
        path = nota.get("path", "")
        norm = path.replace("\\", "/")
        if self.excluir_sistema and norm in _BITACORAS_DE_SISTEMA:
            self.excluidas[path] = "system_log"
            return True
        # M-P3-7: un `index.md` es estructura (lista títulos de toda su
        # carpeta), así que casa con casi cualquier consulta y desplazaba del
        # top-5 BM25 a las notas que responden. Se cuenta como excluido y
        # `--incluir-historico` lo devuelve, igual que las bitácoras.
        if self.excluir_sistema and Path(norm).name.lower() == "index.md":
            self.excluidas[path] = "structural_index"
            return True
        if not self.activo or Path(path).name.lower() == "index.md":
            return False
        motivo = self._motivo(path, filas.get(path, {"path": path}))
        if motivo:
            self.excluidas[path] = motivo
        return bool(motivo)

    def informe(self) -> Dict[str, Any]:
        """Additive envelope field; absent when nothing was left out."""
        if not self.excluidas:
            return {}
        por_motivo: Dict[str, int] = {}
        for motivo in self.excluidas.values():
            por_motivo[motivo] = por_motivo.get(motivo, 0) + 1
        return {"history_excluded": {
            "total": len(self.excluidas),
            "by_reason": dict(sorted(por_motivo.items())),
            "hint": "solo verdad vigente: --incluir-historico devuelve también estas notas",
        }}


def _carpeta_inexistente(folder: str) -> Dict[str, Any]:
    """The error for a `--folder` that is not on disk, by what can fix it.

    Flow QA 2026-11-17 (QA-FL-03): every missing folder was FOLDER_NOT_FOUND,
    whose recovery creates the standard sections that are missing. That only
    fixes a missing standard section; a misspelt folder (`07_Knowlege`) is
    fixed in the argument, so it is UNKNOWN_SECTION with the sections that
    exist (`valid`), as `vault_ingest` publishes them.
    """
    from vault_registry import secciones_del_vault, standard_folders

    raiz = _raiz()
    seccion = folder.replace("\\", "/").strip("/").split("/")[0]
    if seccion in standard_folders() and not (raiz / seccion).exists():
        return emit_error("vault_search", "FOLDER_NOT_FOUND",
                          f"Falta la sección del estándar {seccion}: {folder}")
    try:
        secciones = secciones_del_vault(raiz)
    except ValueError:
        secciones = standard_folders()
    return {**emit_error("vault_search", "UNKNOWN_SECTION",
                         f"--folder {folder!r} no existe en el vault"),
            "valid": [s for s in secciones if (raiz / s).is_dir()]}


def vault_search(query: str, folder: Optional[str] = None, tag: Optional[str] = None,
                 ranking: Optional[str] = None,
                 incluir_historico: bool = False,
                 max_sensitivity: Optional[str] = None,
                 direcciones: bool = False,
                 topic: Optional[str] = None) -> Dict[str, Any]:

    """

    Search the vault with weighted scoring.



    Args:

        query: Search terms (multiple words separated by space)

        folder: Restrict search to a folder (e.g., "02_Observability")

        tag: Filter by frontmatter tag

        ranking: `pesos` or `bm25` (default `RANKING_POR_DEFECTO`)

        incluir_historico: also return history (superseded, archived,
            deprecated, obsolete, revoked, archived sources, quarantine);
            by default only current truth, the rule of the context pack



    Returns:

        Dict with results ordered by score

    """

    live = leer_entorno("VAULT_MCP_LIVE_SEARCH")
    # S-P1-3 (PAT-7): la búsqueda entrega título y extracto, así que filtra por
    # CIA igual que `vault_context_pack`. Por MCP (modo vivo) el tope por
    # defecto es `internal`; por CLI, quien lo lanza es el operador del vault.
    tope = (max_sensitivity or ("internal" if live else "")).strip().lower() or None
    if tope is not None and tope not in SENSITIVITY_ORDER:
        return {**emit_error("vault_search", "INVALID_INPUT",
                             f"--max-sensitivity {max_sensitivity!r} no es uno de "
                             f"{', '.join(SENSITIVITY_ORDER)}"),
                "query": query, "results": []}

    # AP-37: una consulta vacía no es una búsqueda; devolvía el vault entero.
    if not (query or "").strip():
        return {**emit_error("vault_search", "INVALID_INPUT", "--query vacío."),
                "query": query, "results": []}

    ranking = ranking or RANKING_POR_DEFECTO
    if ranking not in RANKINGS:
        return {**emit_error("vault_search", "INVALID_INPUT",
                             f"--ranking {ranking!r} no es uno de {', '.join(RANKINGS)}"),
                "query": query, "results": []}

    # Una carpeta que no existe o sale del vault respondía 0 resultados con
    # ok:true, indistinguible de «no hay coincidencias» (AP-51).
    if folder:
        carpeta = _raiz() / folder.strip("/")
        try:
            assert_within_vault(carpeta, _raiz())
        except ValueError as exc:
            return {**emit_error("vault_search", "INVALID_PATH", str(exc)),
                    "query": query, "results": []}
        if not carpeta.is_dir():
            return {**_carpeta_inexistente(folder), "query": query, "results": []}

    skipped = []
    try:

        if live:
            notes, skipped = _notas_visibles_en_vivo(_raiz())
        else:

            with open(_index_file(), "r", encoding="utf-8") as f:

                index = json.load(f)

    except (FileNotFoundError, json.JSONDecodeError):

        # `query` y `results: []` se conservan: los consumidores que iteran el
        # resultado sin mirar `ok` no empiezan a romperse por esto.
        return {

            **emit_error("vault_search", "INDEX_NOT_FOUND",
                         "Search index not found. Run vault_reindex first."),

            "query": query,

            "results": [],

        }


    if not live:
        notes = index.get("notes", [])
        from vault.runtime import comprobar_coherencia_indices
        coherencia = comprobar_coherencia_indices(_raiz())


    # Score all notes

    avisos: List[str] = []
    # ADR-0020: `--topic` filtra por el campo declarado, en la forma del índice.
    topicos_pedidos = set(_repo().formas_de_topico(topic)) if topic else set()
    if topicos_pedidos and notes and not any("topic" in n for n in notes):
        avisos.append("índice sin tópicos (anterior a ADR-0020); --topic no encuentra "
                      "nada hasta ejecutar vault_reindex")
    usado = ranking
    puntos_bm25: Dict[str, float] = {}
    if ranking == "bm25":
        sin_datos = _repo().filas_sin_estadisticas(notes)
        if sin_datos:
            # A partial BM25 would rank by two scales at once; the honest
            # fallback is the whole old ranking, said out loud.
            usado = "pesos"
            avisos.append(f"bm25: {sin_datos} nota(s) del índice sin estadísticas de "
                          "términos; se usó el ranking por pesos. Ejecuta vault_reindex")
        else:
            puntos_bm25 = _repo().puntuar_bm25(query, notes)

    scored_notes = []
    filas = {n.get("path", ""): n for n in notes}

    for note in notes:

        if topicos_pedidos and not topicos_pedidos & set(note.get("topic") or []):
            continue

        if usado == "bm25":
            score = (puntos_bm25.get(note.get("path", ""), 0)
                     if _pasa_filtros(note, folder, tag) else 0)
        else:
            score = score_note(note, query, folder, tag)

        if score > 0:

            preview = note.get("preview", "")[:200]

            scored_notes.append(

                {

                    "path": note.get("path", ""),

                    "title": note.get("title", ""),

                    "preview": preview,

                    "tags": note.get("tags", []),

                    "score": score,

                    "updatedAt": note.get("updatedAt", ""),

                }

            )


    # Current truth only (producto-usable S4), before sorting and the cut at 20.
    pide_sistema = bool(folder and any(_en_carpeta(b, folder) for b in _BITACORAS_DE_SISTEMA))
    historia = _FiltroDeHistoria(
        activo=not incluir_historico and not _pide_historia(folder),
        excluir_sistema=not incluir_historico and not pide_sistema,
    )
    scored_notes = [n for n in scored_notes if not historia.excluye(n, filas)]
    excluidas_cia = 0
    if tope:
        visibles = []
        for n in scored_notes:
            if excede_sensibilidad(_sensibilidad(n["path"], filas), tope):
                excluidas_cia += 1
            else:
                visibles.append(n)
        scored_notes = visibles
    if historia.sin_ciclo:
        avisos.append(f"vigencia: {historia.sin_ciclo} coincidencia(s) del índice sin ciclo de "
                      "vida; se leyó su nota para filtrar lo histórico. Ejecuta vault_reindex")

    # Sort by score descending

    scored_notes.sort(key=lambda x: x["score"], reverse=True)


    # Return top 20

    results = scored_notes[:20]
    if direcciones:
        _localizar(query, results)


    return {

        "ok": True,

        "query": query,

        **({"source": "live_visible_markdown", "incomplete": bool(skipped), "skipped": skipped,
            "reused_index_rows": sum(1 for n in notes if n.get("_heredada"))} if live else {}),
        **({"index_coherence": coherencia} if not live else {}),
        **({"warnings": avisos + (
            ["No se pudo confirmar la frescura del índice de búsqueda; revisa vault_reindex"]
            if not live and coherencia.get("status") != "index_ok" else [])}
           if avisos or (not live and coherencia.get("status") != "index_ok") else {}),
        "ranking": usado,

        "folder": folder,

        "tag": tag,

        **({"topic": sorted(topicos_pedidos)} if topic else {}),

        "total": len(results),

        # AP-37: el recorte a 20 se declara; antes `total` era lo devuelto y
        # nada decía cuántas coincidencias quedaban fuera.
        "matched": len(scored_notes),

        "truncated": len(scored_notes) > len(results),

        "results": results,

        **historia.informe(),
        **({"max_sensitivity": tope, "sensitivity_excluded": excluidas_cia} if tope else {}),

        "hint": "Use vault_read(path) to get full note content",

    }


def main():

    parser = argparse.ArgumentParser(

        description="Vault Search Tool",

        formatter_class=argparse.RawDescriptionHelpFormatter,

        epilog="""

Ejemplos:

  python vault_search.py --query "mcp tools ansible"

  python vault_search.py --query "deployment" --folder "08_Runbooks"

  python vault_search.py --query "api" --tag "mcp"

  python vault_search.py --query "circuit breaker" --folder "05_Patterns"
  python vault_search.py --query "transporte" --incluir-historico



Notas:

  - VAULT_ROOT se detecta automaticamente desde la ubicacion del script

  - Requiere search-index.json generado por vault_reindex.py

  - Score: title×4 + word matches + preview matches (--ranking pesos)
  - --ranking bm25: BM25 sobre la nota entera con las estadisticas del indice
  - Por defecto solo verdad vigente: lo historico sale y se cuenta en history_excluded

""",

        allow_abbrev=False,
    )

    parser.add_argument("--query", required=True, help="Search terms")

    parser.add_argument("--folder", help="Restrict to folder")

    parser.add_argument("--tag", help="Filter by tag")
    parser.add_argument("--topic", help="Filtra por el tópico declarado en `topic:` (ADR-0020)")

    parser.add_argument("--incluir-historico", action="store_true",
                        help=("devuelve también lo histórico (superseded_by, archived, "
                              "deprecated, obsolete, revoked, fuentes archivadas, cuarentena); "
                              "por defecto solo verdad vigente"))

    parser.add_argument("--max-sensitivity", choices=list(SENSITIVITY_ORDER), default=None,
                        help=("Tope de cia_sensitivity de las notas devueltas (public, internal, "
                              "restricted); por MCP vale internal si no se da"))
    parser.add_argument("--ranking", choices=RANKINGS, default=None,
                        help=("pesos (titulo, tags y extracto) o bm25 (nota entera); "
                              f"por defecto {RANKING_POR_DEFECTO}"))


    parser.add_argument("--direcciones", action="store_true",
                        help=("añade la dirección de memoria de cada resultado "
                              "(zona › estante › nota) y, en los primeros, sus mejores "
                              "secciones con ancla y líneas (RDD-22)"))

    args = parser.parse_args()

    result = vault_search(args.query, args.folder, args.tag, ranking=args.ranking,
                          incluir_historico=args.incluir_historico,
                          max_sensitivity=args.max_sensitivity,
                          direcciones=args.direcciones, topic=args.topic)


    print(json.dumps(result, indent=2, ensure_ascii=False))

    return 0 if result["ok"] else 1


if __name__ == "__main__":

    sys.exit(wrap_main(main, "vault_search"))

