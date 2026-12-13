#!/usr/bin/env python3

"""

Vault Audit — Health check for the active vault.



Blueprint: vault-obsidian-architecture.md § vault_audit(project?)



Usage:

    python vault_audit.py

    python vault_audit.py --project "mi-proyecto"

"""

import argparse

import hashlib

import json


import re

import subprocess

import sys
# La configuración se lee del registro único, no con un default por punto
# de uso. Ver `vault_entorno.py`.
from vault_entorno import leer as _env

from vault_registry import SECTIONS as _REGISTRO_DE_SECCIONES, comando_de_tool, es_andamio
from vault_errors import presupuesto_de_vault, emit_error, wrap_main, proyecto_registrado

from collections import defaultdict

from datetime import date, datetime, timezone

from difflib import SequenceMatcher

from pathlib import Path

from typing import Any, Dict, List, Optional, Set, Tuple


from vault_io import SNAPSHOT_DIRS, is_snapshot_path, normalize_stem as _normalize
from vault_regex import (
    detect_bracket_anomalies,
    RE_NESTED_OPEN_3,
    RE_NESTED_CLOSE_3,
    RE_EMPTY_LINK,
)
from vault_mermaid_check import scan_vault as _scan_mermaid

SCRIPTS_DIR = Path(__file__).parent


# AP-57: las instantáneas las nombra vault_io; antes faltaba `.trash`.
SKIP_FOLDERS = set(SNAPSHOT_DIRS)

STALE_DAYS = 30

STUCK_PATTERN_DAYS = 7

STALE_PROJECT_DAYS = 14


VAULT_DQ_CACHE_MINUTES = _env("VAULT_DQ_CACHE_MINUTES")


# Archivos estructurales: auto-generados o de convención, no son "notas de contenido"

# Se excluyen de: orphans, stale, AP-17, duplicados


PLACEHOLDER_PATTERNS = [
    "yyyy",
    "nombre",
    "link-a",
    "{slug}",
    "archivo",
    "patron",
    "imagen",
    "img",
    "prisma",
    "postgres",
    "express",
    "hexagonal",
    "jsonwebtoken",
]


sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from vault.kernel import rutas


from vault.gobernanza.repositorio import RepositorioGobernanza  # noqa: E402
# AP-57: el nombre de índice lo decide su dueño; sin copia de respaldo, que
# era la segunda declaración que envejece en silencio.
from vault.kernel.indices_structural import RESERVED_INDEX_NAMES as _STRUCTURAL_NAMES  # noqa: E402
from vault.kernel import construir  # noqa: E402
from vault.kernel.contenido import abre_con_h1, plantilla_adr  # noqa: E402
from vault.kernel.normalizacion import slugify_strict  # noqa: E402
from vault.kernel.escalon import escalon  # noqa: E402
from vault.kernel.frontmatter_parsing import FrontmatterParseError, parse_frontmatter_with_body  # noqa: E402
from vault.kernel.frontmatter_parsing import cargar_bloque_tolerante  # noqa: E402
from vault_contrato_nota import clase_de_nota, faltantes as _faltantes_del_contrato  # noqa: E402


def _raiz() -> Path:
    """La raiz del vault, resuelta al usarse."""
    return _repo().raiz


def _repo(root=None) -> RepositorioGobernanza:
    """Resuelve el vault al usarse, no al importarse (AP-49)."""
    return RepositorioGobernanza(construir(root))


def _system_dir() -> Path:
    return _repo().dir_sistema


def _tag_registry() -> Path:
    return _repo().registro_etiquetas


def _quality_index() -> Path:
    return _repo().indice_calidad


def _propagation_queue() -> Path:
    return _repo().cola_propagacion


def _is_skipped(path: Path) -> bool:
    path_str = str(path.relative_to(_raiz()))

    if ".vault-fix-backup-" in path_str:
        return True

    # Segmento a segmento: un `in` sobre la cadena saltaba `como-usar-vault-backups.md`.
    return is_snapshot_path(path_str)


def _is_structural(path: Path) -> bool:
    return path.name.lower() in _STRUCTURAL_NAMES


def _barrido_md() -> List[Path]:
    """Todos los `.md` del vault, sin filtrar, en **un** recorrido.

    v40.30. El flujo principal hacía cuatro `rglob("*.md")` completos por
    invocación: dos en `_get_active_notes` (una por valor de
    `include_structural`) y uno más en `_build_indexes` y en
    `_detect_broken_links`, que además **recibían la lista ya construida** y la
    ignoraban para volver a recorrer el disco.

    Lo que no se podía hacer es derivar esos dos del `all_notes` que reciben, y
    por eso no se hizo antes: `_get_active_notes` ya descartó los estructurales,
    los `_privados` y las carpetas saltadas, mientras que el índice de stems y
    el de rutas tienen que ver **todo** lo que no sea instantánea — si no, un
    enlace a `index.md` saldría roto. El dato compartido es el barrido crudo,
    no la lista filtrada.

    No se cachea a nivel de módulo a propósito: el vault activo cambia con
    `set_vault_root()` y los tests escriben notas entre llamadas, así que una
    caché aquí serviría un disco viejo. Se recorre una vez por invocación y se
    pasa como argumento, que es explícito y no puede quedarse rancio.
    """
    return list(_raiz().rglob("*.md"))


def _get_active_notes(
    project: Optional[str] = None, include_structural: bool = False,
    barrido: Optional[List[Path]] = None,
) -> List[Path]:
    notes = []

    for n in (_barrido_md() if barrido is None else barrido):
        if _is_skipped(n) or n.name.startswith("_"):
            continue

        if not include_structural and _is_structural(n):
            continue

        if project:
            rel = str(n.relative_to(_raiz()))

            if project not in rel:
                continue

        notes.append(n)

    return notes


from vault_lib import (
    destino_mas_corto,
    indice_de_nombres,
    inventario_de_nombres,
    partes_ocultas,
    read_frontmatter,
    resolver_sustitucion,
    resolver_wikilink,
    separar_frontmatter,
)

# El vocabulario se declara una vez y se consume, no se copia. Ver
# `vault_vocabulario.py` para el registro y su contexto dueno.
from vault_vocabulario import rango as _rango


def _note_updated_at(path: Path) -> datetime:
    fm = read_frontmatter(path)

    for field in ("updatedAt", "updated_at", "createdAt"):
        val = fm.get(field, "")

        if val:
            for fmt in ("%Y-%m-%dT%H:%M:%S.%f", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d"):
                try:
                    return datetime.strptime(val[: len(fmt) - 2], fmt[: len(val[:19])])

                except ValueError:  # silencio: default
                    continue

            try:
                return datetime.fromisoformat(val[:19])

            except ValueError:  # silencio: default
                pass

    return datetime.fromtimestamp(path.stat().st_mtime)


def _extract_wiki_links(
    content: str, known: Optional[Set[str]] = None
) -> List[str]:
    """Wikilinks del contenido, descartando placeholders de plantilla.

    `known` son los stems normalizados de las notas que existen de verdad. Un
    enlace cuyo destino existe NO es un placeholder, por mucho que empiece por
    uno de los prefijos: `PLACEHOLDER_PATTERNS` casa por `startswith`, asi que
    `patron`, `nombre`, `imagen`, `express`... se tragaban todo enlace a una
    nota real cuyo nombre empezara asi. En el vault de BuilderX eso dejaba
    `patron-dsl-compilacion`, `patron-mcp-streaming` y
    `patron-blastmode-weavingmode` reportados como huerfanos con 6, 8 y 2
    enlaces entrantes respectivamente.

    Es AP-44: la tool decidia con criterio propio que algo no era un enlace, en
    vez de preguntarle al vault si el destino existe. Sin `known` el
    comportamiento es el de antes, que es el correcto para una plantilla vacia.
    """
    content_clean = re.sub(r"```[\s\S]*?```", "", content)

    content_clean = re.sub(r"`[^`]+`", "", content_clean)

    links = []

    for m in _RE_VAULT_AUDIT_1.finditer(content_clean):
        link = m.group(1).strip()

        if "|" in link:
            link = link.split("|")[0].strip()

        if link.startswith("http") or link.startswith("#"):
            continue

        if not (known and _normalize(link) in known) and any(
            link.lower().startswith(ph) for ph in PLACEHOLDER_PATTERNS
        ):
            continue

        links.append(link)

    return links


# `_normalize` es `vault_io.normalize_stem` (import de arriba). Aquí había una
# redefinición que tapaba ese import con una copia sin plegar acentos y con el
# `md` mal quitado: el mismo enlace resolvía distinto aquí que en vault_write
# (AP-57, AP-17).


def _is_snapshot(p: Path) -> bool:
    """True si la nota vive en una instantanea congelada del vault.

    Relativo a `VAULT_ROOT`, no absoluto: con la ruta absoluta, un directorio
    ancestro FUERA del vault llamado `.trash` excluiria el vault entero en
    silencio. Fuera de la raiz no hay nada que excluir.
    """
    try:
        return is_snapshot_path(p.relative_to(_raiz()))
    except ValueError:  # pragma: no cover -- rglob siempre cuelga de la raiz  # silencio: default
        return False


#: Notas que el audit no consiguió leer en esta ejecución. Ver `_leer_nota`.
_LECTURAS_FALLIDAS: List[Dict[str, str]] = []


def _reset_degradacion() -> None:
    """Vacía el registro al empezar un audit: es por ejecución, no por proceso."""
    _LECTURAS_FALLIDAS.clear()


def _detector_caido(codigo: str, exc: BaseException) -> None:
    """Un detector que cae no es un detector limpio: va a `degraded[]`.

    Antes el `except Exception: pass` devolvía la lista vacía y el envelope
    decía «sin hallazgos» de una norma que no se había medido (AP-37: éxito con
    cero comprobados). La ruta `detector:<norma>` no choca con ninguna nota.
    """
    _LECTURAS_FALLIDAS.append({"path": f"detector:{codigo}",
                               "error": f"{type(exc).__name__}: {exc}"})


def degradaciones() -> List[Dict[str, str]]:
    """Lecturas que fallaron en el último audit, para tests y para el envelope."""
    return list(_LECTURAS_FALLIDAS)


def _leer_nota(p: Path, *, errors: str = "ignore", binario: bool = False):
    """Lee una nota; si no puede, lo **registra** y devuelve `None`.

    Nueve sitios del audit hacían `except Exception: continue` sobre la lectura
    de una nota. Saltarse la nota es lo correcto —un audit no puede caerse porque
    un fichero esté bloqueado—, pero hacerlo **en silencio** invierte el
    resultado: cada nota ilegible es una nota que no aporta hallazgos, así que el
    `healthScore` **sube** cuanto menos se puede leer del vault. Un vault con
    permisos rotos se audita como un vault sano, que es AP-37 en su forma más
    cara: el fallo no se cuenta como fallo, se cuenta como éxito.

    No se cambia el comportamiento —se sigue saltando la nota—, se cambia lo que
    el envelope sabe: `degraded[]` dice sobre cuántas notas NO se pronunció el
    audit, y `healthScore` deja de ser una cifra sobre un universo desconocido.
    """
    try:
        return p.read_bytes() if binario else p.read_text(
            encoding="utf-8", errors=errors
        )
    except Exception as exc:  # noqa: BLE001 — el audit nunca se cae por una nota
        try:
            rel = str(p.relative_to(_raiz())).replace("\\", "/")
        except ValueError:
            rel = str(p)
        _LECTURAS_FALLIDAS.append({"path": rel, "error": f"{type(exc).__name__}: {exc}"})
        return None


#: Artefactos JSON que el runtime necesita aunque el audit no los puntúe:
#: rotos, `vault status` da el vault por inválido y el grafo deja de servir.
_ARTEFACTOS_DEL_RUNTIME = ("00_System/standard-version.json", "99_Index/graph.json")


def _leer_artefacto_json(p: Path) -> Optional[Any]:
    """Parsea un artefacto JSON del vault; si está roto, lo **registra**.

    AP-37: cada lector de artefacto hacía `except ...: pass` o `return None`, y
    un `graph.json` o un `standard-version.json` corruptos salían como un vault
    con `healthIndex` 95 y `degraded: []` (medido como consumidor, 2026-10-10).
    Ausente sigue siendo `None` sin registro: no tenerlo no es estar roto.
    """
    if not p.exists():
        return None
    texto = _leer_nota(p)
    if texto is None:
        return None
    try:
        return json.loads(texto)
    except json.JSONDecodeError as exc:
        try:
            rel = p.relative_to(_raiz()).as_posix()
        except ValueError:
            rel = str(p)
        if not any(d["path"] == rel for d in _LECTURAS_FALLIDAS):
            _LECTURAS_FALLIDAS.append({"path": rel, "error": f"JSONDecodeError: {exc}"})
        return None


def _aliases_de(p: Path) -> List[str]:
    """Alias declarados en el frontmatter, tolerando forma escalar.

    Obsidian acepta `aliases: nombre` ademas de la lista; leer solo la lista
    dejaria fuera enlaces que el lector resuelve. Un frontmatter ilegible no es
    motivo para fallar un audit: se devuelve vacio.
    """
    try:
        fm = read_frontmatter(p) or {}
    except Exception:  # silencio: default
        return []
    raw = fm.get("aliases") or fm.get("alias") or []
    if isinstance(raw, str):
        raw = [raw]
    return [a for a in raw if isinstance(a, str) and a.strip()]


def _claves_de_nota(notes: List[Path]) -> Dict[Path, str]:
    """La clave de cada nota en el índice de backlinks: su nombre, o su ruta.

    Una nota de nombre único se indexa por su nombre, como siempre: la forma
    del índice no cambia para ella. Dos homónimas —mismo nombre normalizado en
    carpetas distintas— se indexan cada una por su ruta relativa, y así un
    enlace que fija una con su carpeta no saca a la otra de huérfanas (deuda
    `backlinks_del_audit_indexados_por_nombre`, saldada el 2026-10-09). Los
    llamadores leen la clave con `_clave_de`, nunca con `n.stem` a pelo.
    """
    cuenta: Dict[str, int] = defaultdict(int)
    for n in notes:
        cuenta[_normalize(n.stem)] += 1
    claves: Dict[Path, str] = {}
    for n in notes:
        if cuenta[_normalize(n.stem)] > 1:
            try:
                claves[n] = n.relative_to(_raiz()).as_posix()
                continue
            except ValueError:  # silencio: default
                pass
        claves[n] = n.stem
    return claves


def _clave_de(n: Path, backlinks: Dict[str, Set[str]]) -> str:
    """La clave de `n` en un índice ya construido: la ruta si está, si no el nombre.

    Una homónima nunca se guarda por nombre, así que una sin entrantes cae al
    nombre y no encuentra nada: sigue siendo huérfana, que es lo que es.
    """
    try:
        rel = n.relative_to(_raiz()).as_posix()
    except ValueError:
        return n.stem
    return rel if rel in backlinks else n.stem


def _build_indexes(
    notes: List[Path], barrido: Optional[List[Path]] = None
) -> Tuple[Dict[str, Set[str]], Set[str]]:
    """Build backlink index and full-vault stem set for broken-link detection.

    `barrido` es el recorrido crudo del vault, que el llamador ya hizo. Sin él
    se recorre por cuenta propia: la firma vieja sigue siendo válida (los tests
    que llaman con un solo argumento no se tocan), pero el flujo principal lo
    pasa y así el disco se lee una vez en vez de cuatro.
    """

    claves = _claves_de_nota(notes)

    all_stems: Set[str] = set()
    relativas: List[str] = []
    alias_por_ruta: Dict[str, List[str]] = {}

    for n in (_barrido_md() if barrido is None else barrido):
        # `.history` era la unica exclusion; `vault-backups/` y `.trash/` entraban,
        # y con ellas los enlaces de instantaneas congeladas. `is_snapshot_path`
        # centraliza el criterio en `vault_io` (AP-36): los side-effects viven
        # dentro del vault, asi que todo barrido debe saber distinguirlos.
        if not _is_snapshot(n):
            all_stems.add(_normalize(n.stem))
            # Obsidian resuelve `[[X]]` por nombre de fichero O por `aliases:`,
            # nunca por `title:`. Sin leer los alias, el audit declaraba roto todo
            # enlace que usara el nombre legible de una nota — 46 instancias en el
            # vault de BuilderX que Obsidian abre sin problema. Un contador que
            # no modela la resolucion real del lector manda a reescribir enlaces
            # que funcionan.
            aliases = _aliases_de(n)
            # Register folder/stem paths: [[section/note]] resolves even if stem alone not unique
            try:
                rel = n.relative_to(_raiz())
                if len(rel.parts) >= 2:
                    folder_stem = "".join(list(rel.parts[:-1])) + rel.stem
                    all_stems.add(_normalize(folder_stem))
                relativas.append(rel.as_posix())
                alias_por_ruta[rel.as_posix()] = aliases
            except ValueError:  # silencio: default
                pass
            for alias in aliases:
                all_stems.add(_normalize(alias))

    # Los backlinks se resuelven con el mismo criterio que decide si un enlace
    # está roto (AP-44). Hasta 2026-10-09 solo emparejaban el nombre de fichero
    # normalizado, así que `[[Nombre Legible]]` (alias), `[[carpeta/nota]]` y
    # `[[nota#sección]]` salían «no rotos» y a la vez sin destino: la nota
    # enlazada, huérfana. El criterio es el del dueño, `resolver_wikilink`
    # (AP-57), y se **suma** al emparejamiento de siempre: el arreglo solo
    # quita huérfanas falsas, no estrena ninguna. Un destino ambiguo cuenta para
    # todas sus candidatas, como ya hacía la clave por nombre.
    #
    # La suma se retiró en la auditoría del 2026-10-15: el emparejamiento de
    # siempre (`stem_map`, por `normalize_stem`) era el gemelo del atajo que
    # `_detect_broken_links` ya había perdido el 2026-10-14, y daba a un mismo
    # enlace dos veredictos —roto y con destino—. Las únicas huérfanas que
    # estrena son las que solo enlazaba un enlace que Obsidian no sigue.
    indice = indice_de_nombres(relativas, alias_por_ruta)
    ruta_a_stem: Dict[str, str] = {}
    for n in notes:
        try:
            ruta_a_stem[n.relative_to(_raiz()).as_posix()] = claves[n]
        except ValueError:  # silencio: default
            pass

    backlinks: Dict[str, Set[str]] = defaultdict(set)

    for n in notes:
        content = _leer_nota(n)
        if content is None:
            continue

        try:
            desde: Optional[Path] = Path(n.relative_to(_raiz()).as_posix())
        except ValueError:
            desde = None

        for link in _extract_wiki_links(content, known=all_stems):
            for candidata in resolver_wikilink(link, desde, indice)[1]:
                if candidata in ruta_a_stem:
                    backlinks[ruta_a_stem[candidata]].add(claves[n])

    return backlinks, all_stems


def _no_necesita_enlaces(rel: str, n: Path) -> bool:
    """Notas a las que la conectividad no se les pide: el criterio de las huérfanas.

    Lo comparten `_detect_orphans` y `_detect_no_integradas`; dos copias de la
    misma exclusión acabarían divergiendo (AP-57).
    """
    if rel.startswith("00_System"):
        return True

    # Session notes are inherently orphan — each session is the start
    # of a new conversation. They are referenced by date, not by other
    # notes. Excluding them from orphan detection avoids false positives.
    if rel.startswith("04_Sessions/"):
        return True

    # Scaffolds (vault_init primers) are placeholders by design —
    # they don't need inbound links. The user is expected to replace
    # them with real content; the nextActions block in the audit output
    # reminds them to do so. Excluding scaffolds avoids false-positive
    # orphan warnings on a freshly initialized vault.
    text = _leer_nota(n, errors="replace")
    return text is not None and es_andamio(text)


def _detect_orphans(
    notes: List[Path], backlinks: Dict[str, Set[str]]
) -> List[Dict[str, Any]]:
    now = datetime.now(timezone.utc).replace(tzinfo=None)

    orphans = []

    for n in notes:
        rel = str(n.relative_to(_raiz())).replace("\\", "/")

        if backlinks.get(_clave_de(n, backlinks)):
            continue

        if _no_necesita_enlaces(rel, n):
            continue

        fm = read_frontmatter(n)

        days_old = (now - _note_updated_at(n)).days

        orphans.append(
            {
                "path": rel,
                "title": fm.get("title", n.stem),
                "daysOld": days_old,
            }
        )

    return orphans


def _detect_convenciones_cn01_cn04(
    notes: List[Path],
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """CN-01 y CN-04 sobre las notas ya escritas, sin peso (deuda #13).

    Hasta v41.2 las dos se cumplían solo en el write path —`slugify` y
    `con_titulo`— y una nota escrita por otro camino no la medía nadie. Los
    criterios son esos mismos, no unos nuevos (AP-57): CN-01 es que el nombre
    sea su propio `slugify_strict`; CN-04, `abre_con_h1` sobre el cuerpo.

    Medida **informativa**: sin fila en `PENALIZACIONES`, no mueve
    `healthScore`. La medida contra vaults ajenos (regla 7) se publica, con
    fecha, solo en la entrada `cn01_cn04_solo_se_miden_al_escribir` de
    `vault_blueprint.DEUDA_DECLARADA`: copiarla aquí es AP-47. Si penaliza lo
    decide el usuario.

    Los andamios de `vault_init` quedan fuera: su nombre
    (`00-01_projects-primer`) lo fija el propio estándar y ningún consumidor
    puede cambiarlo sin romper sus enlaces.
    """
    cn01: List[Dict[str, Any]] = []
    cn04: List[Dict[str, Any]] = []
    for n in notes:
        texto = _leer_nota(n, errors="replace")
        if texto is None or es_andamio(texto):
            continue
        rel = str(n.relative_to(_raiz())).replace("\\", "/")
        if slugify_strict(n.stem) != n.stem:
            cn01.append({"norm_code": "CN-01", "path": rel,
                         "esperado": f"{slugify_strict(n.stem) or n.stem}.md"})
        _bloque, cuerpo = separar_frontmatter(texto)
        if not abre_con_h1(cuerpo or ""):
            cn04.append({"norm_code": "CN-04", "path": rel})
    return cn01, cn04




def _detect_aspiracional_en_presente(notes: List[Path]) -> List[Dict[str, Any]]:
    """AP-04: notas que describen en presente lo que su estado no da por entregado.

    Detectable hoy, y cierra el hueco que el propio paquete declara en
    `cobertura_descubierta`: una nota con `status` de trabajo no terminado
    (`planned`, `in-progress`) o SIN `status`, que ademas describe en
    presente -"es", "soporta", "permite"...- en su entrada. Informativo y
    sin peso: el audit no bloquea por heuristica de texto (lo que la norma
    declara en su `porque.md`); lo que hace es nombrar el hallazgo para que
    la curacion lo revise.
    """
    from vault.kernel.frontmatter_parsing import parse_frontmatter
    from vault.kernel.contenido import lead_de

    marcas = re.compile(
        r"\b(es|son|tiene|tienen|hace|hacen|soporta|soportan|permite|permiten|"
        r"expone|ofrece|ofrecen|genera|generan|gestiona|gestionan|"
        r"incluye|incluyen|proporciona|proporcionan|integra|integran)\b",
        re.IGNORECASE,
    )
    estados_de_trabajo = {"planned", "in-progress", "in_progress", ""}
    hallazgos: List[Dict[str, Any]] = []
    for n in notes:
        texto = _leer_nota(n, errors="replace")
        if texto is None or es_andamio(texto):
            continue
        frontmatter = parse_frontmatter(texto) or {}
        status = str((frontmatter or {}).get("status") or "").strip().lower()
        if status not in estados_de_trabajo:
            continue
        lead = lead_de((separar_frontmatter(texto)[1] if separar_frontmatter(texto) else "") or "")
        coincidencias = marcas.findall(lead)
        if not coincidencias:
            continue
        hallazgos.append({
            "norm_code": "AP-04",
            "path": str(n.relative_to(_raiz())).replace("\\", "/"),
            "status": status or "(sin status)",
            "evidencia": ", ".join(sorted(set(coincidencias))),
        })
    return hallazgos


def _detect_profundidad(
    notes: List[Path],
) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    """AP-79: how far each note goes from its lead to its detail (nota escalonada).

    The criterion belongs to the kernel owner, `profundidad_de_nota`, the same
    one the generators compose with (AP-57). An article note is a finding
    without a self-sufficient lead; an event record (a section whose document
    class is `registro`) may be short and is a finding only with neither a
    lead nor any wikilink to its parent note. Scaffolds, templates,
    `00_System/`, standard documentation and archived raw sources (AP-73:
    kept as they arrived) are not measured. Informative: no row in
    `PENALIZACIONES`, so neither `healthScore` nor `healthIndex` moves;
    existing notes are reported to be raised, never rejected.

    Returns the summary (`notesDepth`) and the findings, sorted by path.
    """
    from statistics import median

    from vault.kernel.contenido import (
        CAPAS_ESCALONADAS,
        LEAD_MIN_ORACIONES,
        LEAD_MIN_PALABRAS,
        es_fuente_archivada,
        profundidad_de_nota,
    )
    from vault_registry import section_default_type, section_documentacion

    niveles = ("0", "1", "2", "3")
    por_nivel: Dict[str, int] = {n: 0 for n in niveles}
    por_tipo: Dict[str, Dict[str, Any]] = {}
    palabras_por_tipo: Dict[str, List[int]] = defaultdict(list)
    hallazgos: List[Dict[str, Any]] = []
    for n in sorted(notes):
        rel = n.relative_to(_raiz()).as_posix()
        if rel.startswith("00_System"):
            continue
        texto = _leer_nota(n, errors="replace")
        if texto is None or es_andamio(texto) or es_documentacion_del_estandar(rel, texto):
            continue
        leida = _leer_nota_partida(n)
        if leida is None:
            continue
        fm, cuerpo = leida
        if (str(fm.get("status") or "").strip().lower() == "template"
                or es_fuente_archivada(rel, fm)):
            continue
        medida = profundidad_de_nota(cuerpo)
        tipo = (str(fm.get("type") or "").strip()
                or section_default_type(rel.split("/", 1)[0], _raiz()) or "sin_tipo")
        nivel = str(medida["nivel"])
        por_nivel[nivel] += 1
        palabras_por_tipo[tipo].append(medida["lead_palabras"])
        cuenta = por_tipo.setdefault(
            tipo, {"checked": 0, "withoutLead": 0, "byLevel": {k: 0 for k in niveles}})
        cuenta["checked"] += 1
        cuenta["byLevel"][nivel] += 1
        registro = section_documentacion(rel) == "registro"
        if medida["tiene_lead"] or (registro and medida["enlaces"]):
            continue
        cuenta["withoutLead"] += 1
        hallazgos.append({
            "norm_code": "AP-79", "path": rel,
            "title": str(fm.get("title") or n.stem),
            "kind": "record" if registro else "article", "type": tipo,
            "nivel": medida["nivel"], "lead_words": medida["lead_palabras"],
            "lead_sentences": medida["lead_oraciones"], "links": medida["enlaces"],
            "detail": ("registro de evento sin entrada ni enlace a su nota padre" if registro
                       else "sin entrada autosuficiente: un lector sin contexto no sabe "
                            "qué es la nota antes de su detalle"),
        })
    for tipo, cuenta in por_tipo.items():
        cuenta["medianLeadWords"] = median(palabras_por_tipo[tipo])
    todas = [p for lista in palabras_por_tipo.values() for p in lista]
    resumen = {
        "norm": "AP-79",
        "checked": len(todas),
        "criterion": {"lead_min_sentences": LEAD_MIN_ORACIONES,
                      "lead_min_words": LEAD_MIN_PALABRAS,
                      "layers": list(CAPAS_ESCALONADAS)},
        "byLevel": por_nivel,
        "medianLeadWords": median(todas) if todas else 0,
        "articlesWithoutLead": sum(1 for h in hallazgos if h["kind"] == "article"),
        "recordsWithoutLeadOrLink": sum(1 for h in hallazgos if h["kind"] == "record"),
        "byType": dict(sorted(por_tipo.items())),
    }
    return resumen, hallazgos


def _detect_no_integradas(
    notes: List[Path], backlinks: Dict[str, Set[str]], all_notes: List[Path]
) -> List[Dict[str, Any]]:
    """Notas listadas en un índice y nada más: ni las cita nadie ni citan a nadie.

    Una nota cuyo único entrante es el de un índice estructural (`index.md`,
    `_STRUCTURAL_NAMES`) no es huérfana —tiene backlink— pero tampoco está
    integrada: el vault la enumera sin relacionarla. Medido el 2026-10-07 en un
    vault ajeno, eran 356 de 510 notas de contenido, invisibles para el audit.

    Integrada = al menos un entrante que no venga de un índice, o al menos un
    wikilink saliente a otra nota. Disjunta con las huérfanas: sin ningún
    entrante, la nota ya sale allí. Es medida **recomendada**, sin fila en
    `PENALIZACIONES`: no mueve `healthScore`.
    """
    claves = _claves_de_nota(all_notes)
    estructurales = {claves[p] for p in all_notes if _is_structural(p)}

    salientes: Dict[str, Set[str]] = defaultdict(set)
    for destino, origenes in backlinks.items():
        for origen in origenes:
            if origen != destino:
                salientes[origen].add(destino)

    no_integradas = []

    for n in notes:
        clave = claves.get(n) or _clave_de(n, backlinks)
        entrantes = backlinks.get(clave) or set()
        if not entrantes:
            continue  # huérfana: ya la cuenta `_detect_orphans`

        if entrantes - estructurales - {clave}:
            continue

        if salientes.get(clave):
            continue

        rel = str(n.relative_to(_raiz())).replace("\\", "/")
        if _no_necesita_enlaces(rel, n):
            continue

        no_integradas.append(
            {
                "path": rel,
                "title": read_frontmatter(n).get("title", n.stem),
                "linkedFrom": sorted(entrantes),
            }
        )

    return no_integradas


_CRITERIO_DEL_NUCLEO = (
    "fan-in = notas de contenido distintas que citan a cada nota, resuelto como "
    "Obsidian (vault_lib.resolver_wikilink: nombre, aliases, sufijo de carpeta; "
    "nunca title). Un índice estructural no cuenta: enumerar no es citar. Un "
    "enlace ambiguo no cuenta para nadie. Umbral = escalón de vault.kernel.escalon, "
    "el mismo de vault_kernel. Informativo, sin peso."
)


def _nucleo_del_vault(
    notes: List[Path], all_stems: Optional[Set[str]] = None,
    barrido: Optional[List[Path]] = None,
) -> Dict[str, Any]:
    """Las notas por encima del escalón de fan-in: el núcleo del vault (deuda #11).

    `vault_kernel` traza el núcleo del repo sobre el grafo de imports; aquí el
    grafo es el de **enlaces**. Se mide por **ruta**, no por nombre: dos
    homónimas no suman sus entrantes (el índice de backlinks tampoco, desde
    que `_claves_de_nota` las separa). El criterio de resolución es
    el del dueño canónico (AP-57) y el del umbral, `escalon`, el mismo que usa
    `vault_kernel`: una sola definición de «alto».

    Lo que **no** dice: que el núcleo sea lo importante. Es lo más citado, y un
    vault puede citar mucho una nota de convenciones. Por eso no pesa: es un
    orden posible para `vault_context_pack` y la sanación, a decidir aparte.
    Sin escalón no hay núcleo, y no se fabrica uno.
    """
    relativas: List[str] = []
    alias_por_ruta: Dict[str, List[str]] = {}
    for n in (_barrido_md() if barrido is None else barrido):
        if _is_snapshot(n):
            continue
        rel = n.relative_to(_raiz()).as_posix()
        relativas.append(rel)
        alias_por_ruta[rel] = _aliases_de(n)
    indice = indice_de_nombres(relativas, alias_por_ruta)

    contenido = {n.relative_to(_raiz()).as_posix(): n for n in notes}
    entrantes: Dict[str, Set[str]] = {rel: set() for rel in contenido}
    for rel, n in contenido.items():
        texto = _leer_nota(n)
        if texto is None or es_documentacion_del_estandar(rel, texto):
            continue
        for link in _extract_wiki_links(texto, known=all_stems):
            destino, _ = resolver_wikilink(link, Path(rel), indice)
            if destino in entrantes and destino != rel:
                entrantes[destino].add(rel)

    fan_in = {rel: len(origenes) for rel, origenes in entrantes.items()}
    umbral, ratio = escalon(list(fan_in.values()))
    nucleo = [] if umbral is None else sorted(
        ({"path": rel, "fanIn": f} for rel, f in fan_in.items() if f >= umbral),
        key=lambda e: (-e["fanIn"], e["path"]),
    )
    return {"threshold": umbral, "ratio": ratio, "notes": nucleo,
            "criterion": _CRITERIO_DEL_NUCLEO}


def _detect_conceptos_sin_pagina(
    notes: List[Path], barrido: Optional[List[Path]] = None,
) -> List[Dict[str, Any]]:
    """AP-71: terms several notes mention and no note owns (Karpathy's lint).

    The entity rule and the threshold belong to the kernel owner
    (`vault.kernel.normativa.conceptos`), shared with `vault_ingest` (AP-57).
    A page resolves like a wikilink: file name or `aliases:` from the raw
    sweep, never `title:` (AP-44). Standard documentation is not a note and
    does not count as a mention. Informational: no penalty, it feeds
    `nextActions` with what to write next.
    """
    from vault.kernel.normativa.conceptos import conceptos_sin_pagina, terminos_de_concepto

    relativas: List[str] = []
    alias_por_ruta: Dict[str, List[str]] = {}
    for n in (_barrido_md() if barrido is None else barrido):
        if _is_snapshot(n):
            continue
        rel = n.relative_to(_raiz()).as_posix()
        relativas.append(rel)
        alias_por_ruta[rel] = _aliases_de(n)
    indice = indice_de_nombres(relativas, alias_por_ruta)

    terminos: Dict[str, List[str]] = {}
    for n in notes:
        rel = n.relative_to(_raiz()).as_posix()
        texto = _leer_nota(n, errors="replace")
        if texto is None or es_documentacion_del_estandar(rel, texto):
            continue
        terminos[rel] = terminos_de_concepto(separar_frontmatter(texto)[1])
    return conceptos_sin_pagina(terminos, indice)


def _leer_nota_partida(nota: Path) -> Optional[Tuple[Dict[str, Any], str]]:
    """`(frontmatter, body)` of a note, or None when it cannot be read or parsed."""
    texto = _leer_nota(nota, errors="replace")
    if texto is None:
        return None
    try:
        fm, cuerpo = parse_frontmatter_with_body(texto)
    except FrontmatterParseError:  # silencio: default
        return None
    return fm or {}, cuerpo


# B13 / ADR-0010: la norma que cada lista de hallazgos por nota mide. Solo las
# listas de este mapa admiten la exención declarada en `exceptions:`.
_NORMA_DE_LISTA: Dict[str, str] = {
    "missing_agent": "AP-16",
    "missing_tags": "AP-26",
    "missing_type": "AP-27",
    "missing_status": "AP-29",
    "missing_cia": "AP-30",
}


def _aplicar_excepciones(listas: Dict[str, List[Dict[str, Any]]]) -> List[Dict[str, Any]]:
    """Saca de cada lista lo que su nota declara exento y lo devuelve aparte.

    La lectura de `exceptions:` es de `vault.kernel.normativa.excepciones`
    (AP-57): una entrada mal escrita no exime. Solo se leen las notas que ya
    tienen un hallazgo, así que el coste es proporcional a la deuda, no al vault.
    """
    from vault.kernel.normativa.excepciones import excepciones_declaradas

    rutas_con_hallazgo = {h.get("path") for nombre in _NORMA_DE_LISTA
                          for h in listas.get(nombre, []) if h.get("path")}
    declaradas: Dict[str, Dict[str, Dict[str, str]]] = {}
    for rel in sorted(rutas_con_hallazgo):
        partida = _leer_nota_partida(_raiz() / rel)
        if partida is None:
            continue
        por_norma = {e["norma"]: e for e in excepciones_declaradas(partida[0])}
        if por_norma:
            declaradas[rel] = por_norma
    exentos: List[Dict[str, Any]] = []
    if not declaradas:
        return exentos
    for nombre, norma in _NORMA_DE_LISTA.items():
        quedan = []
        for h in listas.get(nombre, []):
            entrada = declaradas.get(h.get("path", ""), {}).get(norma)
            if entrada is None:
                quedan.append(h)
            else:
                exentos.append({"path": h["path"], "norma": norma, "categoria": nombre,
                                "motivo": entrada["motivo"], "owner": entrada["owner"]})
        listas[nombre][:] = quedan
    return exentos


def _detect_fuentes_alteradas(barrido: Optional[List[Path]] = None) -> Dict[str, Any]:
    """AP-73: archived raw sources whose body no longer matches its fingerprint.

    The write owner refuses the rewrite; this sees what changed outside it (an
    editor, a script, a merge). The criterion and the fingerprint belong to
    `vault.kernel.contenido`. A source archived before the fingerprint existed
    is `unverifiable`, never intact. Read-only and without weight.
    """
    from vault.kernel.contenido import es_fuente_archivada, estado_de_fuente_archivada

    modificadas: List[Dict[str, Any]] = []
    sin_huella: List[Dict[str, Any]] = []
    medidas = 0
    for nota in sorted(_barrido_md() if barrido is None else barrido):
        rel = nota.relative_to(_raiz()).as_posix()
        if _is_snapshot(nota):
            continue
        leida = _leer_nota_partida(nota)
        if leida is None or not es_fuente_archivada(rel, leida[0]):
            continue
        medidas += 1
        estado = estado_de_fuente_archivada(*leida)
        if estado == "alterada":
            modificadas.append({"path": rel, "norm": "AP-73",
                                "detail": "el cuerpo ya no coincide con la huella registrada al "
                                          "archivarla; una fuente nueva se ingiere, no se edita"})
        elif estado == "sin_huella":
            sin_huella.append({"path": rel, "norm": "AP-73",
                               "detail": "archivada sin `sha256_cuerpo`: no se puede verificar"})
    return {"norm": "AP-73", "checked": medidas, "modified": modificadas,
            "unverifiable": sin_huella}


def _detect_ingestas_sin_bitacora(barrido: Optional[List[Path]] = None) -> Dict[str, Any]:
    """AP-74: ingested notes whose pass left no `ingested` row in the change log.

    Karpathy's log: every ingest is an operation, and the log is append-only.
    A note follows to its row by the pass id both carry (`ingest_pass`); a note
    written before that id existed is counted as `unverifiable`, not matched by
    a guessed time window. Read-only: the log is read, never repaired.
    """
    repo = _repo()
    filas: List[Dict[str, Any]] = []
    if repo.hay_bitacora_cambios():
        # Through the log's owner, both formats (bigo-inmutabilidad, S6).
        try:
            datos = repo.leer_bitacora_cambios().entradas
        except (OSError, UnicodeDecodeError, ValueError) as exc:
            return {"norm": "AP-74", "unavailable": f"change log ilegible: {type(exc).__name__}"}
        except TypeError:
            datos = []  # not a list of rows: nothing to match, as before
        filas = [f for f in datos if isinstance(f, dict)]
    razones = [str(f.get("reason") or "") for f in filas if f.get("action") == "ingested"]
    faltan: List[Dict[str, Any]] = []
    sin_pasada = 0
    medidas = 0
    for nota in sorted(_barrido_md() if barrido is None else barrido):
        if _is_snapshot(nota):
            continue
        leida = _leer_nota_partida(nota)
        if leida is None or str(leida[0].get("type") or "").lower() != "ingested":
            continue
        medidas += 1
        pasada = str(leida[0].get("ingest_pass") or "").strip()
        if not pasada:
            sin_pasada += 1
        elif not any(pasada in razon for razon in razones):
            faltan.append({"path": nota.relative_to(_raiz()).as_posix(), "norm": "AP-74",
                           "ingest_pass": pasada,
                           "detail": "ninguna fila `ingested` del change log nombra su pasada"})
    return {"norm": "AP-74", "checked": medidas, "missing": faltan,
            "unverifiable": sin_pasada}


def _detect_redaccion_y_citas(barrido: Optional[List[Path]] = None) -> Dict[str, Any]:
    """Diagnostico informativo (sin penalizacion) de formas documentales (PAT-12) y citas APA.

    Revisa:
    - Notas que declaran `document_shape:` contra `vault.kernel.redaccion.evaluar_forma`
      (PAT-12: presupuesto de la forma, reportado sin penalizar).
    - Notas de `12_Bibliography/` contra `auditar_cita_bibliografica` (autor, fecha, URL, APA).
    Solo lectura y sin peso en `healthIndex` para no castigar notas legadas.
    """
    from vault.kernel.redaccion import (
        FORMAS_DE_DOCUMENTO,
        auditar_cita_bibliografica,
        evaluar_forma,
    )

    formas_revisadas = 0
    formas_con_brechas: List[Dict[str, Any]] = []
    citas_revisadas = 0
    citas_incompletas: List[Dict[str, Any]] = []

    for nota in sorted(_barrido_md() if barrido is None else barrido):
        if _is_snapshot(nota):
            continue
        rel = nota.relative_to(_raiz()).as_posix()
        leida = _leer_nota_partida(nota)
        if leida is None:
            continue
        fm, cuerpo = leida

        forma = str(fm.get("document_shape") or "").strip().lower()
        if forma and forma in FORMAS_DE_DOCUMENTO:
            formas_revisadas += 1
            # PAT-12: la forma declarada se diagnostica sin penalizar - el
            # presupuesto informa, no castiga (ver normas/PAT-12/porque.md).
            ev = evaluar_forma(cuerpo, forma)
            if ev["secciones_faltantes"] or ev["recomendaciones"]:
                formas_con_brechas.append({
                    "path": rel,
                    "shape": forma,
                    "missing_sections": ev["secciones_faltantes"],
                    "recommendations": ev["recomendaciones"],
                })

        if rel.startswith("12_Bibliography/") and nota.name.lower() != "index.md":
            citas_revisadas += 1
            estado_cita = auditar_cita_bibliografica(fm)
            if not estado_cita["complete"]:
                citas_incompletas.append({
                    "path": rel,
                    "missing_fields": estado_cita["missing_fields"],
                })

    return {
        "shapes": {
            "checked": formas_revisadas,
            "with_gaps": formas_con_brechas,
        },
        "citations": {
            "checked": citas_revisadas,
            "incomplete": citas_incompletas,
        },
    }


def _detect_decisiones_reescritas(barrido: Optional[List[Path]] = None) -> Dict[str, Any]:
    """AP-75: closed decisions whose body changed after they were closed.

    The reliable history is the note's own `.history/` (the write owner saves
    the previous version before overwriting). The first version in a closed or
    terminal status is when the decision closed; a current body with another
    fingerprint was rewritten instead of superseded. Without any version the
    decision is `unverifiable`, not clean. Runs whether or not the vault opted
    into `sustitucion` (that only turns the guard on). Read-only.
    """
    from vault.kernel import historia
    from vault.kernel.contenido import REGIMENES_DE_CIERRE, es_adr, huella_de_cuerpo
    from vault_norms_catalog import STATUS_TRANSITIONS, normalize_status
    from vault_registry import regimen_de_estado

    def _cerrada(fm: Dict[str, Any]) -> bool:
        bruto = str(fm.get("status") or "").strip()
        canonico = normalize_status(bruto)[0] if bruto else None
        return (canonico in STATUS_TRANSITIONS and canonico != "template"
                and regimen_de_estado(canonico, STATUS_TRANSITIONS) in REGIMENES_DE_CIERRE)

    reescritas: List[Dict[str, Any]] = []
    sin_historia: List[Dict[str, Any]] = []
    medidas = 0
    for nota in sorted(_barrido_md() if barrido is None else barrido):
        rel = nota.relative_to(_raiz()).as_posix()
        if _is_snapshot(nota):
            continue
        leida = _leer_nota_partida(nota)
        if leida is None or not es_adr(rel, leida[0].get("type", ""), nota.stem):
            continue
        if not _cerrada(leida[0]):
            continue
        medidas += 1
        versiones = list(reversed(historia.linea_temporal(_raiz(), rel)))
        if not versiones:
            sin_historia.append({"path": rel, "norm": "AP-75",
                                 "detail": "sin versiones en el historial (.history/ ni git): "
                                           "no se sabe si el cuerpo cambió después de cerrarse"})
            continue

        def _partir_version(entrada: Dict[str, Any]) -> Optional[Tuple[Dict[str, Any], str]]:
            texto_v = historia.contenido_de_version(_raiz(), rel, entrada)
            if texto_v is None:
                return None
            try:
                fm_v, cuerpo_v = parse_frontmatter_with_body(texto_v)
            except FrontmatterParseError:  # silencio: default
                return None
            return fm_v or {}, cuerpo_v

        cierre = None
        cuerpo_al_cerrar = ""
        for v in versiones:
            partida = _partir_version(v)
            if partida and _cerrada(partida[0]):
                cierre = v
                cuerpo_al_cerrar = partida[1]
                break
        if cierre is None:
            continue  # closed in its last write: nothing was rewritten after it
        if huella_de_cuerpo(cuerpo_al_cerrar) != huella_de_cuerpo(leida[1]):
            reescritas.append({"path": rel, "norm": "AP-75", "closed_in": cierre["filename"],
                               "backend": cierre.get("origen", "snapshots"),
                               "detail": "el cuerpo cambió después de cerrarse; una decisión "
                                         "cerrada se sustituye (vault_supersede), no se reescribe"})
    return {"norm": "AP-75", "checked": medidas, "rewritten": reescritas,
            "unverifiable": sin_historia}


def _detect_impacto_sin_evaluacion_por_afectado(
        barrido: Optional[List[Path]] = None) -> Dict[str, Any]:
    """AP-78: high-impact AI decisions whose affected parties lack their assessment.

    ISO/IEC 42005's full assessment records, per affected party, likelihood,
    severity and mitigation (`vault_ai_decision --assessment`, which declares
    `evaluacion_por_afectado`). This looks only at what AP-65 leaves: a
    decision of the levels that require an assessment (the kernel's
    `niveles_de_impacto_exigidos` on the `severidad` scale) that already says
    who is affected (`impact_assessment: completa`) and whose per-party
    assessment is absent or `parcial`. A decision that does not even say who
    is affected is AP-65's, not counted twice. Read-only work list.
    """
    from vault.kernel.contenido import SECCION_DECISIONES_IA, niveles_de_impacto_exigidos
    from vault_vocabulario import valores

    exigidos = niveles_de_impacto_exigidos(valores("severidad"))
    faltan: List[Dict[str, Any]] = []
    medidas = 0
    for nota in sorted(_barrido_md() if barrido is None else barrido):
        rel = nota.relative_to(_raiz()).as_posix()
        if _is_snapshot(nota) or rel.split("/", 1)[0] != SECCION_DECISIONES_IA:
            continue
        leida = _leer_nota_partida(nota)
        if leida is None:
            continue
        fm = leida[0]
        if (str(fm.get("impact_level") or "").strip().lower() not in exigidos
                or str(fm.get("status") or "").strip().lower() == "template"
                or str(fm.get("impact_assessment") or "").strip().lower() != "completa"):
            continue
        medidas += 1
        estado = fm.get("evaluacion_por_afectado")
        if str(estado or "").strip().lower() != "completa":
            faltan.append({"path": rel, "norm": "AP-78", "impact_level": fm.get("impact_level"),
                           "evaluacion_por_afectado": estado,
                           "detail": "dice a quién afecta, pero no la probabilidad, la severidad "
                                     "y la mitigación de cada afectado (ISO/IEC 42005): "
                                     "vault_ai_decision --assessment"})
    return {"norm": "AP-78", "checked": medidas, "missing": faltan}


def _detect_riesgos_ia_vencidos(barrido: Optional[List[Path]] = None) -> Dict[str, Any]:
    """ISO/IEC 23894: AI risks (`risk_type: ai`) whose review is overdue.

    The AP-76 signal (a living note past its review cadence) scoped to the AI
    risk register that `vault_risk_save --risk_type ai` writes. The
    arithmetic has a single owner, `vault_norms_catalog.estado_de_revision`
    (AP-57); a closed risk needs no review. An AI risk without `revisado_en`
    is listed apart (`without_review`), never judged in date. Read-only:
    overdue is work, not failure.
    """

    import vault_norms_catalog

    hoy = vault_norms_catalog.hoy_utc()
    vencidas: List[Dict[str, Any]] = []
    sin_revision: List[str] = []
    ilegibles: List[Dict[str, Any]] = []
    medidas = 0
    for nota in sorted(_barrido_md() if barrido is None else barrido):
        if _is_snapshot(nota):
            continue
        leida = _leer_nota_partida(nota)
        if leida is None:
            continue
        fm = leida[0]
        if (str(fm.get("risk_type") or "").strip().lower() != "ai"
                or str(fm.get("risk_state") or "").strip().lower() == "closed"
                or str(fm.get("status") or "").strip().lower() == "template"):
            continue
        rel = nota.relative_to(_raiz()).as_posix()
        medidas += 1
        if fm.get("revisado_en") in (None, ""):
            sin_revision.append(rel)
            continue
        estado = vault_norms_catalog.estado_de_revision(
            fm.get("revisado_en"), fm.get("cadencia_dias"), hoy)
        if "problema" in estado:
            ilegibles.append({"path": rel, "problema": estado["problema"]})
        elif estado["vencida"]:
            vencidas.append({"path": rel, "norm": "AP-76", "owner": fm.get("owner"), **estado})
    return {"norm": "AP-76", "checked": medidas, "overdue": vencidas,
            "without_review": sin_revision, "unreadable": ilegibles}


def _detect_stale(notes: List[Path]) -> List[Dict[str, Any]]:
    now = datetime.now(timezone.utc).replace(tzinfo=None)

    stale = []

    for n in notes:
        rel = str(n.relative_to(_raiz())).replace("\\", "/")

        if rel.startswith("00_System"):
            continue

        days = (now - _note_updated_at(n)).days

        if days > STALE_DAYS:
            fm = read_frontmatter(n)

            stale.append(
                {
                    "path": rel,
                    "title": fm.get("title", n.stem),
                    "daysSinceUpdate": days,
                }
            )

    return stale


def _detect_stubs_sin_plazo(notes: List[Path]) -> List[Dict[str, Any]]:
    """AP-03 visto desde PAT-2: stubs sin `expand_by`, con él vencido o ilegible.

    La señal la afirmaba el catálogo desde v19 y nadie la leía. Publica la
    cifra en su propia clave y no pesa en el `healthIndex`: no tiene fila en
    `PENALIZACIONES` hasta medirla en vaults ajenos.
    """
    hoy = datetime.now(timezone.utc).date()
    hallazgos = []
    for n in notes:
        fm = read_frontmatter(n)
        if str(fm.get("status", "")).strip().lower() != "stub":
            continue
        rel = str(n.relative_to(_raiz())).replace("\\", "/")
        # PAT-2: el patrón es el plazo; AP-03 es el stub que no lo tiene.
        hallazgo = {"norm_code": "AP-03", "patron": "PAT-2", "path": rel}
        valor = fm.get("expand_by")
        if valor in (None, ""):
            hallazgos.append({**hallazgo, "reason": "sin_expand_by"})
            continue
        try:
            plazo = date.fromisoformat(str(valor)[:10])
        except ValueError:
            hallazgos.append({**hallazgo, "reason": "expand_by_ilegible",
                              "expand_by": str(valor)})
            continue
        if plazo < hoy:
            hallazgos.append({**hallazgo, "reason": "expand_by_vencido",
                              "expand_by": plazo.isoformat(),
                              "daysOverdue": (hoy - plazo).days})
    return hallazgos


def _detect_stuck_patterns(notes: List[Path]) -> List[Dict[str, Any]]:
    now = datetime.now(timezone.utc).replace(tzinfo=None)

    stuck = []

    for n in notes:
        rel = str(n.relative_to(_raiz())).replace("\\", "/")

        if "05_Patterns" not in rel:
            continue

        fm = read_frontmatter(n)

        status = fm.get("status", "").lower().replace("-", "_")

        if status not in ("en_progreso", "in_progress"):
            continue

        days = (now - _note_updated_at(n)).days

        if days > STUCK_PATTERN_DAYS:
            stuck.append(
                {
                    "path": rel,
                    "title": fm.get("title", n.stem),
                    "status": fm.get("status", "en_progreso"),
                    "daysSinceUpdate": days,
                }
            )

    return stuck


def _detect_stale_projects(notes: List[Path]) -> List[Dict[str, Any]]:
    now = datetime.now(timezone.utc).replace(tzinfo=None)

    stale_projects = []

    for n in notes:
        rel = str(n.relative_to(_raiz())).replace("\\", "/")

        if "01_Projects" not in rel or n.name != "status.md":
            continue

        days = (now - _note_updated_at(n)).days

        if days > STALE_PROJECT_DAYS:
            fm = read_frontmatter(n)

            stale_projects.append(
                {
                    "path": rel,
                    "title": fm.get("title", n.stem),
                    "daysSinceUpdate": days,
                }
            )

    return stale_projects


# superseded_by: vault_audit_catalog (v40.28) — AP-62. El criterio y su
# registro se fueron a una hoja del núcleo; aquí se reexportan para no
# derogar el contrato. Ver `vault_audit_catalog` para el porqué.
from vault_audit_catalog import (  # noqa: F401,E402
    DOCUMENTACION_DEL_ESTANDAR,
    MARCA_DEL_ESTANDAR,
    es_documentacion_del_estandar,
)


def _detect_broken_links(
    notes: List[Path], all_stems: Set[str],
    barrido: Optional[List[Path]] = None,
) -> List[Dict[str, Any]]:
    """AP-14 medido sobre el disco, y con él la única traza de **SP-02**.

    SP-02 pide buscar la nota destino antes de escribir `[[…]]`. Un protocolo
    de sesión no se puede observar mientras ocurre; lo que queda cuando no se
    siguió es este enlace roto, así que es aquí donde se detecta y no en el
    momento de la escritura.
    """
    # AP-14 y SP-02: lo que queda cuando no se buscó antes de enlazar.
    broken = []

    # Pre-compute a set of relative paths for path-anchored link resolution.
    # Wiki-links like [[02_Observability/antipatterns/ap-foo]] should resolve
    # to a file at that relative path. The audit was treating them as broken
    # because stem-only normalization doesn't match the full path.
    all_paths: Set[str] = set()
    relativas: List[str] = []
    alias_por_ruta: Dict[str, List[str]] = {}
    for n in (_barrido_md() if barrido is None else barrido):
        if not _is_snapshot(n):
            rel = str(n.relative_to(_raiz())).replace("\\", "/")
            # Add both with and without .md extension
            all_paths.add(rel.lower())
            if rel.lower().endswith(".md"):
                all_paths.add(rel[:-3].lower())
            relativas.append(rel)
            alias_por_ruta[rel] = _aliases_de(n)
    # `[[nota#Sección]]` y `[[../carpeta/nota]]` salían rotos aunque Obsidian los
    # abre (AP-44, medido el 2026-10-09): el ancla entraba en la clave y la ruta
    # relativa no se resolvía contra la carpeta de la nota. Lo resuelve el dueño
    # canónico (AP-57), sumado a lo de arriba: solo quita rotos falsos.
    indice = indice_de_nombres(relativas, alias_por_ruta)

    for n in notes:
        rel = str(n.relative_to(_raiz())).replace("\\", "/")

        # Se lee antes de decidir: el caso aplanado necesita el contenido para
        # distinguir la referencia de tools de una nota que se llame parecido.
        content = _leer_nota(n)
        if content is None:
            continue

        if es_documentacion_del_estandar(rel, content):
            continue

        for link in _extract_wiki_links(content, known=all_stems):
            # Sin atajo por `normalize_stem` (AP-44, 2026-10-14): quita guiones,
            # espacios y tildes, así que `[[Elegir PostgreSQL]]` casaba con
            # `elegir-postgresql.md`, que Obsidian pinta roto. Resuelve el dueño.

            # Try path-anchored resolution: the link might be a relative
            # file path that Obsidian can resolve. Check if a file exists
            # at this path (case-insensitive).
            link_normalized = link.lower().replace("\\", "/")
            if link_normalized in all_paths:
                continue

            if resolver_wikilink(link, Path(rel), indice)[1]:
                continue

            broken.append({"from": rel, "link": link})

    return broken


def _detect_ambiguous_links(
    notes: List[Path], all_stems: Set[str],
    barrido: Optional[List[Path]] = None,
) -> List[Dict[str, Any]]:
    """AP-21 precisado (v40.35): el enlace que el nombre solo no basta a resolver.

    `_detect_broken_links` pregunta si el destino **existe**, y un
    `[[overview]]` con dos proyectos existe dos veces: salía verde. Medido el
    2026-10-04 en un vault de consumidor con dos proyectos, `brokenLinks: []`
    mientras el índice enlazaba dos notas con el mismo nombre. Obsidian abre
    una de las dos sin avisar; cuál, no lo decide el vault.

    El criterio es el del núcleo —`resolver_wikilink`, sufijos de ruta y
    `aliases:`—, y la sugerencia es la ruta más corta de cada candidata.
    """
    relativas: List[str] = []
    alias_por_ruta: Dict[str, List[str]] = {}
    for n in (_barrido_md() if barrido is None else barrido):
        if _is_snapshot(n):
            continue
        rel = n.relative_to(_raiz()).as_posix()
        relativas.append(rel)
        alias_por_ruta[rel] = _aliases_de(n)
    indice = indice_de_nombres(relativas, alias_por_ruta)

    ambiguos: List[Dict[str, Any]] = []
    for n in notes:
        rel = n.relative_to(_raiz()).as_posix()
        content = _leer_nota(n)
        if content is None or es_documentacion_del_estandar(rel, content):
            continue
        for link in _extract_wiki_links(content, known=all_stems):
            _, candidatos = resolver_wikilink(link, Path(rel), indice)
            if len(candidatos) > 1:
                ambiguos.append({
                    "from": rel,
                    "link": link,
                    "candidates": candidatos,
                    "suggest": [destino_mas_corto(c, indice) for c in candidatos],
                })
    return ambiguos


#: Marcadores de convención de nomenclatura que distinguen DOS artefactos
#: distintos, no dos nombres del mismo. Cada uno es una convención de lenguaje,
#: no una preferencia de estilo: en C#/Java, `IRateLimitService` es el contrato y
#: `RateLimitService` la implementación; son dos cosas, y cada una merece su nota.
#:
#: (prefijo, sufijo) — uno de los dos, no ambos.
_MARCADORES_DE_CONVENCION: List[Tuple[str, str]] = [
    ("i", ""),  # C#/TypeScript: IFooService  vs FooService
    ("abstract", ""),  # Java: AbstractFooService vs FooService
    ("base", ""),  # BaseFooService vs FooService
    ("default", ""),  # DefaultFooService vs FooService
    ("", "impl"),  # Java: FooServiceImpl vs FooService
    ("", "implementation"),
    ("", "interface"),  # FooServiceInterface vs FooService
    ("mock", ""),  # dobles de prueba: MockFooService vs FooService
    ("fake", ""),
    ("stub", ""),
    ("null", ""),  # Null Object (GoF): NullFooService vs FooService
    ("noop", ""),
    # El diagrama de entidades de un proyecto, que `vault_relation_add` titula
    # `<proyecto> ERD`: es otro artefacto del mismo proyecto, no su copia. En la
    # copia de SMART POS CR (2026-11-30) daba el único par AP-17 que quedaba
    # (`smart-pos-cr erd` frente a `smart-pos-cr`, similitud 0.857).
    ("", "erd"),
]
#: Lo que NO entra en la lista importa tanto como lo que entra. `Async`,
#: `Secure`, `Cached` y compañía describen una VARIANTE, no un rol dentro del
#: mismo contrato: `SecureApiKeyService` junto a `IApiKeyService` puede ser un
#: decorador legítimo o puede ser la nota duplicada que AP-17 existe para
#: encontrar, y eso lo decide una persona. Ampliar la lista hasta que no quede
#: ningún par sería silenciar la norma, no afinarla.


def _separar_sufijo_seccion(titulo: str) -> Optional[Tuple[str, str]]:
    """Extrae `(prefijo, seccion_nn)` en O(n) si el título termina en `<sep> NN_nombre`."""
    t = titulo.strip().lower()
    i = len(t)
    while i > 0 and (t[i - 1].isalnum() or t[i - 1] == "_"):
        i -= 1
    cola = t[i:]
    if not (len(cola) >= 4 and cola[0:2].isdigit() and cola[2] == "_" and cola[3].isalpha()):
        return None
    antes = t[:i].rstrip(" \t")
    prefijo = antes.rstrip("—–-:")
    if not prefijo or prefijo == antes:
        return None
    return prefijo.rstrip(" \t"), cola


def _separar_sufijo_ubicacion(titulo: str) -> Optional[Tuple[str, str]]:
    """Extrae `(prefijo, ruta:línea)` si el título termina en ` - <ruta>:<línea>`.

    Es el título de un hallazgo de `vault_security_scan`: una nota por
    ubicación. Sin regex, para que un título largo no cueste más que leerlo.
    """
    prefijo, sep, cola = titulo.strip().lower().rpartition(" - ")
    ruta, dos_puntos, linea = cola.rpartition(":")
    if not (sep and prefijo and dos_puntos and ruta and linea.isdigit()) or any(c.isspace() for c in ruta):
        return None
    return prefijo.strip(), cola


def _distintos_por_convencion(titulo_a: str, titulo_b: str) -> Optional[str]:
    """¿Los dos títulos son artefactos distintos por convención de nombres?

    Devuelve el marcador que los distingue, o None.

    Síntoma que lo motivó: `vault_onboard` contra un proyecto .NET real dio
    `canonicalShadow: 8`, todos del mismo par —interfaz e implementación—. AP-17
    compara títulos en minúsculas, y bajar la `I` de `IRateLimitService` borra
    justo el carácter que los distingue: la similitud sale ~0.98 SIEMPRE. No es
    un problema de umbral —bajarlo esconde el síntoma y ciega la norma— sino de
    criterio: se estaba midiendo con la normalización propia en vez de con la
    del dominio (AP-44). Cualquier proyecto .NET, Java o TypeScript dispara esto
    en proporción a su número de servicios.

    También cubre series particionadas por sección numerada del estándar
    (`Agent Vault Inventory — 01_Projects` vs `Agent Vault Inventory — 11_Code`):
    comparten el mismo prefijo y difieren solo en la sección `NN_Nombre` a la
    que pertenecen, no son copias entre sí.
    """
    pa = _separar_sufijo_seccion(titulo_a)
    pb = _separar_sufijo_seccion(titulo_b)
    if pa and pb and pa[0] == pb[0] and pa[1] != pb[1]:
        return f"seccion:{pa[1]}/{pb[1]}"

    # Hallazgos de la misma regla en ubicaciones distintas (2026-11-30): en la
    # copia de SMART POS CR, 35 notas A003 daban 390 pares AP-17 que no eran
    # copias entre sí, sino un hallazgo por línea de código.
    ua = _separar_sufijo_ubicacion(titulo_a)
    ub = _separar_sufijo_ubicacion(titulo_b)
    if ua and ub and ua[0] == ub[0] and ua[1] != ub[1]:
        return f"ubicacion:{ua[1]}/{ub[1]}"

    a = re.sub(r"[^a-z0-9]", "", titulo_a.lower())
    b = re.sub(r"[^a-z0-9]", "", titulo_b.lower())
    if a == b:
        return None  # mismo nombre: eso sí es una sombra

    def _quitar(nombre: str) -> List[Tuple[str, str]]:
        """El nombre desnudo, con y sin marcador. Uno como mucho."""
        salidas = [(nombre, "")]
        for prefijo, sufijo in _MARCADORES_DE_CONVENCION:
            if prefijo and nombre.startswith(prefijo) and len(nombre) > len(prefijo):
                salidas.append((nombre[len(prefijo) :], f"{prefijo}*"))
            if sufijo and nombre.endswith(sufijo) and len(nombre) > len(sufijo):
                salidas.append((nombre[: -len(sufijo)], f"*{sufijo}"))
        return salidas

    # Se quita a los dos lados, no solo a uno: `ILoggerService` y
    # `MockLoggerService` son dos artefactos del mismo contrato y ninguno es
    # prefijo del otro.
    for desnudo_a, marca_a in _quitar(a):
        for desnudo_b, marca_b in _quitar(b):
            if desnudo_a == desnudo_b and (marca_a or marca_b):
                return " / ".join(m for m in (marca_a, marca_b) if m)
    return None


def _sustituida_por(
    rel: str, fm: Dict[str, Any], indice: Dict[str, List[str]]
) -> str:
    """La nota a la que `superseded_by:` lleva desde `rel`, o "" si no lleva a una.

    AP-17 sanado: la anotación es la decisión de cuál manda (procedimiento de
    sanación). Se resuelve como la resuelve Obsidian (AP-44) —por nombre de
    fichero y `aliases:`, nunca por `title:`— con el dueño del criterio,
    `vault_lib.resolver_sustitucion`. Un destino roto o ambiguo no resuelve:
    elegir uno sería inventar la decisión que la nota no tomó.
    """
    return resolver_sustitucion(fm.get("superseded_by"), Path(rel), indice)[0]


def _lista_de_texto(valor: Any) -> List[str]:
    """Un campo de frontmatter que admite texto o lista, como lista de texto."""
    if isinstance(valor, str):
        valor = [valor]
    if not isinstance(valor, list):
        return []
    return [v.strip() for v in valor if isinstance(v, str) and v.strip()]


def _identidad_declarada(n: Path, fm: Dict[str, Any]) -> Tuple[Set[str], frozenset]:
    """Los nombres a los que responde la nota y el código que declara documentar.

    Los nombres son los de Obsidian (AP-44): el nombre de fichero y `aliases:`,
    nunca `title:`. `files:` se compara como conjunto, sin `./` ni mayúsculas;
    `source_file:` (el que escribe `vault_onboard` en sus notas de módulo)
    cuenta como uno más.
    """
    nombres = {n.stem.lower()} | {a.lower() for a in _lista_de_texto(fm.get("aliases"))}
    ficheros = frozenset(
        re.sub(r"^\./", "", f.replace("\\", "/")).lower()
        for f in _lista_de_texto(fm.get("files")) + _lista_de_texto(fm.get("source_file"))
    )
    return nombres, ficheros


def _sombra_por_identidad(a: Tuple[Set[str], frozenset, Set[str]],
                          b: Tuple[Set[str], frozenset, Set[str]]) -> Optional[str]:
    """AP-17 por identidad declarada: `alias`, `files` o None.

    `alias`: un alias de una es el nombre de fichero o un alias de la otra, así
    que `[[ese nombre]]` ya no sabe a cuál lleva. Dos ficheros con el mismo
    nombre en carpetas distintas **no** cuentan aquí: eso es AP-21, y lo mide
    `_detect_ambiguous_links` sobre el enlace que lo sufre. `files`: el mismo
    conjunto no vacío de código documentado por las dos.
    """
    nombres_a, ficheros_a, alias_a = a
    nombres_b, ficheros_b, alias_b = b
    if (alias_a & nombres_b) or (alias_b & nombres_a):
        return "alias"
    if ficheros_a and ficheros_a == ficheros_b:
        return "files"
    return None


def _separar_por_peso(
    pares: List[Dict[str, Any]]
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """AP-17: (pares que pesan, pares informativos).

    Pesa el `motivo` que ya pesaba —`titulo`—. Los de identidad declarada
    (`alias`, `files`) se publican sin peso hasta que la regla 7 dé un dato
    con el que fijarlo: medidos el 2026-10-09 contra ocho consumidores, cero.
    """
    pesan = [p for p in pares if p.get("motivo") == "titulo"]
    return pesan, [p for p in pares if p.get("motivo") != "titulo"]


def _detect_canonical_shadow(
    notes: List[Path], resueltos: Optional[List[Dict[str, Any]]] = None
) -> List[Dict[str, Any]]:
    """AP-17: detect pairs of notes with fuzzy title similarity >85% (SequenceMatcher ratio).

    Desde v41.3 también por identidad declarada (deuda
    `ap17_compara_solo_la_forma_del_titulo`): dos notas que responden al mismo
    nombre o que documentan el mismo conjunto de `files:` son sombra aunque sus
    títulos no se parezcan. Cada par publica su `motivo` —`titulo`, `alias` o
    `files`—, y el título manda cuando hay varios porque es el que ya se medía.

    Un par en el que una nota declara `superseded_by:` hacia la otra ya está
    decidido: no es deuda, y si se pasa `resueltos` se publica ahí para que
    la sanación se vea en vez de desaparecer.
    """

    # Exclude structural files — identical names across sections are by design, not duplicates

    _EXCLUDED_STEMS = {"index", "readme", "change-log", "changelog", "gitkeep"}

    pairs = []

    items = []

    sustituciones: Dict[str, Dict[str, Any]] = {}

    identidad: Dict[str, Tuple[Set[str], frozenset, Set[str]]] = {}

    for n in notes:
        if n.stem.lower() in _EXCLUDED_STEMS:
            continue

        rel = str(n.relative_to(_raiz())).replace("\\", "/")

        # Spec/reference files have the same title by design (it's the spec).
        # Exclude them from canonical-shadow detection.
        if (
            n.name == "vault-obsidian-architecture.md"
            or "/scripts/" in rel
            or rel.startswith("scripts/")
        ):
            continue

        # Session notes have similar titles by design (e.g. "2026-06-13",
        # "2026-06-14"). They're daily logs, not duplicates.
        if rel.startswith("04_Sessions/"):
            continue

        # Scaffolds (vault_init primers) are templates by design — all have
        # similar titles and structure. Excluding them avoids false positives.
        text = _leer_nota(n, errors="replace")
        if text is not None and es_andamio(text):
            continue

        fm = read_frontmatter(n)

        title = fm.get("title", n.stem).lower()

        items.append((rel, title))

        sustituciones[rel] = fm

        nombres, ficheros = _identidad_declarada(n, fm)
        identidad[rel] = (nombres, ficheros, nombres - {n.stem.lower()})

    relativas, alias_por_ruta = inventario_de_nombres(_raiz(), is_snapshot_path)
    indice = indice_de_nombres(relativas, alias_por_ruta)
    destino_de = {rel: _sustituida_por(rel, fm, indice) for rel, fm in sustituciones.items()}

    seen: set = set()

    for i in range(len(items)):
        for j in range(i + 1, len(items)):
            rel_a, title_a = items[i]

            rel_b, title_b = items[j]

            ratio = SequenceMatcher(None, title_a, title_b).ratio()

            motivo = None
            # Dos notas que declaran documentar código distinto no compiten por
            # el título: `user -- module` y `users -- module` del onboarding de
            # SMART POS CR (2026-11-29) son dos ficheros, no una sombra.
            fa, fb = identidad[rel_a][1], identidad[rel_b][1]
            codigo_distinto = bool(fa and fb and fa != fb)
            if (ratio >= 0.85 and not codigo_distinto
                    and not _distintos_por_convencion(title_a, title_b)):
                motivo = "titulo"
            else:
                motivo = _sombra_por_identidad(identidad[rel_a], identidad[rel_b])

            if motivo:
                key = tuple(sorted([rel_a, rel_b]))

                if key not in seen:
                    seen.add(key)

                    # Resuelto si una lleva a la otra, o si las dos llevan a la
                    # misma tercera: ninguna de las dos compite ya.
                    comun = destino_de.get(rel_a) or ""
                    if comun and comun == destino_de.get(rel_b):
                        if resueltos is not None:
                            resueltos.append({"sustituidas": [rel_a, rel_b],
                                              "canonica": comun,
                                              "similarity": round(ratio, 3)})
                        continue
                    for sus, can in ((rel_a, rel_b), (rel_b, rel_a)):
                        if destino_de.get(sus) == can:
                            if resueltos is not None:
                                resueltos.append({"sustituidas": [sus], "canonica": can,
                                                  "similarity": round(ratio, 3)})
                            break
                    else:
                        pairs.append(
                            {
                                "noteA": rel_a,
                                "noteB": rel_b,
                                "titleA": title_a,
                                "titleB": title_b,
                                "similarity": round(ratio, 3),
                                "motivo": motivo,
                            }
                        )

    return pairs


def _detect_malformed_wikilinks(notes: List[Path]) -> List[Dict[str, Any]]:
    """AP-22 / AP-24: detect notes with malformed wiki-link brackets.

    Returns a list of findings with:
      - path: relative path of the offending note
      - norm_code: AP-22 (empty [[]]) or AP-24 (imbalance: opens != closes,
        nested brackets, inverted, or stray brackets)
      - kind: empty | imbalance_open | imbalance_close | nested | inverted
      - opens / closes: bracket counts (after stripping code blocks)
      - snippets: list of {line, text} with the offending context (first 3)
      - examples: short strings demonstrating each problem (first 3)

    Excluded:
      - vault-obsidian-architecture.md (the spec itself documents [[...]] syntax)
      - /scripts/* (tools contain regex examples that legitimately use brackets)
      - .bak backups (side-effects of upgrades)
      - sandbox directories (test fixtures)
    """

    findings: List[Dict[str, Any]] = []

    # Patterns - using 3+ detection from vault_regex for better coverage
    RE_OPEN = re.compile(r"\[\[")
    RE_CLOSE = re.compile(r"\]\]")
    RE_EMPTY = RE_EMPTY_LINK  # Use vault_regex version
    RE_NESTED_OPEN = RE_NESTED_OPEN_3  # [[[ (3+ opens) - more sensitive
    RE_NESTED_CLOSE = RE_NESTED_CLOSE_3  # ]]] (3+ closes) - more sensitive
    # NOTE: "inverted" detection (]] … [[) is done via stack-based scanning
    # below — a naive regex here would false-positive on legitimate wiki-links
    # where `]]` from one link precedes `[[` of another link on a later line.

    for n in notes:
        rel = str(n.relative_to(_raiz())).replace("\\", "/")

        # Spec/reference files contain unbalanced bracket examples as part
        # of documenting the syntax. Exclude them.
        if (
            n.name == "vault-obsidian-architecture.md"
            or "/scripts/" in rel
            or rel.startswith("scripts/")
            or ".bak" in rel
            or ".vault-fix-backup-" in rel
            or rutas.SANDBOX in rel
        ):
            continue

        content = _leer_nota(n)
        if content is None:
            continue

        # Strip code blocks and inline code so we don't count regex examples
        clean = _RE_VAULT_AUDIT_2.sub('', content)
        clean = _RE_VAULT_AUDIT_3.sub('', clean)

        opens = len(RE_OPEN.findall(clean))
        closes = len(RE_CLOSE.findall(clean))
        empty_matches = list(RE_EMPTY.finditer(clean))
        nested_open = list(RE_NESTED_OPEN.finditer(clean))
        nested_close = list(RE_NESTED_CLOSE.finditer(clean))

        # Stack-based detection of stray closes (inverted order) and unclosed
        # opens. More reliable than a regex pattern across the full text,
        # which would false-positive on legitimate links where `]]` from one
        # link precedes `[[` of another link on a later line.
        stack_depth = 0
        stray_closes = 0
        stray_close_examples: List[str] = []
        i = 0
        while i < len(clean):
            if clean[i : i + 2] == "[[":
                stack_depth += 1
                i += 2
            elif clean[i : i + 2] == "]]":
                if stack_depth == 0:
                    stray_closes += 1
                    start = max(0, i - 12)
                    end = min(len(clean), i + 14)
                    stray_close_examples.append(clean[start:end].replace("\n", " "))
                else:
                    stack_depth -= 1
                i += 2
            else:
                i += 1
        leftover_opens = stack_depth

        # Detect when an imbalance is fully resolvable by nested-collapse fixes
        # (so we don't false-block apply mode for fixable pathologies).
        resolvable = (
            leftover_opens <= len(nested_open) * 2
            and stray_closes <= len(nested_close) * 2
        )

        # Collect all bracket problems found in this note (filled below).
        problems: List[Dict[str, Any]] = []

        # AP-22: empty [[]] (no info — safe to auto-fix)
        if empty_matches:
            examples = [m.group(0) for m in empty_matches[:3]]
            problems.append(
                {
                    "kind": "empty",
                    "norm_code": "AP-22",
                    "count": len(empty_matches),
                    "examples": examples,
                    "auto_fixable": True,
                    "fix_hint": "Eliminar `[[]]` (vacío sin info)",
                }
            )

        # AP-24: nested [[ [[ — auto-fixable (collapse)
        if nested_open:
            examples = [m.group(0) for m in nested_open[:3]]
            problems.append(
                {
                    "kind": "nested_open",
                    "norm_code": "AP-24",
                    "count": len(nested_open),
                    "examples": examples,
                    "auto_fixable": True,
                    "fix_hint": "Colapsar `[[[[` → `[[` (dobles corchetes anidados)",
                }
            )

        # AP-24: nested ]] ]] — auto-fixable (collapse)
        if nested_close:
            examples = [m.group(0) for m in nested_close[:3]]
            problems.append(
                {
                    "kind": "nested_close",
                    "norm_code": "AP-24",
                    "count": len(nested_close),
                    "examples": examples,
                    "auto_fixable": True,
                    "fix_hint": "Colapsar `]]]]` → `]]` (dobles corchetes anidados)",
                }
            )

        # AP-24: inverted ]] [[ detected via stack (manual review when unresolvable)
        if stray_closes > 0 and not resolvable:
            problems.append(
                {
                    "kind": "inverted",
                    "norm_code": "AP-24",
                    "count": stray_closes,
                    "examples": stray_close_examples[:3],
                    "auto_fixable": False,
                    "fix_hint": "Orden invertido `]]…[[` (stray close sin open previo). Probable copy-paste mal pegado.",
                }
            )
        elif stray_closes > 0 and resolvable:
            problems.append(
                {
                    "kind": "inverted_resolvable",
                    "norm_code": "AP-24",
                    "count": stray_closes,
                    "examples": stray_close_examples[:3],
                    "auto_fixable": True,
                    "fix_hint": "Stray closes se resolverán al colapsar `]]]]` con nested_close",
                }
            )

        # AP-24: leftover opens at EOF (manual review when unresolvable)
        if leftover_opens > 0 and not resolvable:
            problems.append(
                {
                    "kind": "unclosed_open",
                    "norm_code": "AP-24",
                    "count": leftover_opens,
                    "auto_fixable": False,
                    "fix_hint": f"{leftover_opens} `[[` sin cerrar al final del texto",
                }
            )
        elif leftover_opens > 0 and resolvable:
            problems.append(
                {
                    "kind": "unclosed_open_resolvable",
                    "norm_code": "AP-24",
                    "count": leftover_opens,
                    "auto_fixable": True,
                    "fix_hint": "Opens sin cerrar se resolverán al colapsar `[[[[` con nested_open",
                }
            )

        if not problems:
            continue

        # Collect snippets with line + context for the first 3 problems
        snippets: List[Dict[str, Any]] = []
        for prob in problems[:3]:
            pattern_str = prob.get("examples", [""])
            if not pattern_str or pattern_str == [""]:
                # For imbalance, find the first stray bracket
                if prob["kind"] in ("imbalance_open", "imbalance_close"):
                    target = "[[" if prob["kind"] == "imbalance_open" else "]]"
                    for i, line in enumerate(content.split("\n"), start=1):
                        if target in line:
                            snippets.append({"line": i, "text": line.strip()[:160]})
                            break
            else:
                first_ex = prob["examples"][0]
                for i, line in enumerate(content.split("\n"), start=1):
                    if first_ex in line:
                        snippets.append({"line": i, "text": line.strip()[:160]})
                        break

        # Pick primary norm_code (AP-24 wins over AP-22 if both present)
        primary_norm = (
            "AP-24" if any(p["norm_code"] == "AP-24" for p in problems) else "AP-22"
        )
        kinds = sorted({p["kind"] for p in problems})
        counts = {p["kind"]: p["count"] for p in problems}

        findings.append(
            {
                "path": rel,
                "from": rel,  # alias for consistency with brokenLinks output
                "norm_code": primary_norm,
                "kinds": kinds,
                "counts": counts,
                "opens": opens,
                "closes": closes,
                "auto_fixable": all(p["auto_fixable"] for p in problems),
                "snippets": snippets,
                "problems": problems,
            }
        )

    return findings


#: AP-02: sufijos con los que una nota se declara versión de otra dentro de su
#: carpeta. Se quitan en bucle: `status-v1-final` es versión de `status`.
_SUFIJO_DE_VERSION = re.compile(
    r"^(?P<base>.+?)[-_ .](?:v\d+|final\d*|old|new|copy|copia|draft|borrador|backup|bak)$",
    re.IGNORECASE,
)


def _tronco_de_version(stem: str) -> Tuple[str, bool]:
    """El nombre sin sufijos de versión, y si tenía alguno."""
    tronco, tenia = stem, False
    while True:
        m = _SUFIJO_DE_VERSION.match(tronco)
        if not m:
            return tronco.lower(), tenia
        tronco, tenia = m.group("base"), True


def _detect_same_folder_versions(notes: List[Path]) -> List[Dict[str, Any]]:
    """AP-02: varias versiones de la misma nota conviviendo en su carpeta.

    Las hermanas ya se medían —AP-18 por hash entre carpetas, AP-17 por
    similitud de título— y ninguna veía `status-v1.md` junto a `status-v2.md`:
    no son idénticas byte a byte y AP-17 compara títulos, que pueden no
    parecerse. Aquí el criterio es el nombre de fichero, que es por donde
    Obsidian resuelve el enlace (AP-44): dos ficheros de la misma carpeta cuyo
    tronco coincide al quitar un sufijo de versión, y al menos uno lo lleva.

    `04_Sessions/` queda fuera, como en AP-17: una sesión se nombra por fecha y
    `2026-05-31-v095.md` es la sesión de la release 0.95, no otra versión de
    `2026-05-31.md` — el único hallazgo de los trece consumidores medidos era
    ese. Parcial por diseño: `status-actualizado.md` no declara versión y no se
    ve; el catálogo lo dice en `cobertura_parcial`.
    """
    grupos: Dict[Tuple[str, str], List[Tuple[str, bool]]] = defaultdict(list)
    for n in notes:
        rel = str(n.relative_to(_raiz())).replace("\\", "/")
        if rel.startswith("04_Sessions/"):
            continue
        carpeta = rel.rsplit("/", 1)[0] if "/" in rel else ""
        tronco, versionada = _tronco_de_version(n.stem)
        grupos[(carpeta, tronco)].append((rel, versionada))

    hallazgos = []
    for (carpeta, tronco), miembros in sorted(grupos.items()):
        if len(miembros) < 2 or not any(v for _, v in miembros):
            continue
        hallazgos.append(
            {"folder": carpeta, "stem": tronco, "files": sorted(r for r, _ in miembros)}
        )
    return hallazgos


def _detect_cross_folder_duplicates(notes: List[Path]) -> List[Dict[str, Any]]:
    """AP-18: detect byte-identical content across different folders via MD5 hash."""

    hash_map: Dict[str, List[str]] = defaultdict(list)

    for n in notes:
        content = _leer_nota(n, binario=True)
        if content is None:
            continue

        digest = hashlib.md5(content).hexdigest()

        rel = str(n.relative_to(_raiz())).replace("\\", "/")

        hash_map[digest].append(rel)

    duplicates = []

    for digest, paths in hash_map.items():
        if len(paths) > 1:
            # Only report cross-folder duplicates (different top-level dirs)

            folders = {p.split("/")[0] for p in paths}

            if len(folders) > 1:
                duplicates.append({"hash": digest, "files": paths})

    return duplicates


def _detect_content_copies(notes: List[Path]) -> List[Dict[str, Any]]:
    """AP-18 por cuerpo: la misma nota con metadatos distintos (2026-11-29).

    `_detect_cross_folder_duplicates` compara el fichero entero, así que un
    `bug_id` o un `updatedAt` distinto en el frontmatter bastaba para que dos
    copias pasaran por notas distintas; y solo miraba entre carpetas de primer
    nivel distintas. La copia de G-01 en `18_Bugs/open/` frente a la de
    `fixed/` no la vio nadie. Aquí manda el cuerpo (`vault.kernel.huella`):
    sin frontmatter ni instantes, UUID o correlativos, igual o casi igual
    palabra a palabra, en cualquier carpeta.

    Se informa y no pesa, como AP-02 y AP-17 por identidad: un peso no se fija
    sin medirlo en vaults de consumidores. Quedan fuera la cuarentena (una
    copia en la papelera es lo esperado), los andamios de `vault_init`, los
    esbozos (`status: stub`) y los pares en que una nota ya declara
    `superseded_by:` a la otra.

    Los esbozos salieron al onboardear una copia de SMART POS CR (2026-11-29):
    306 «casi copias» entre los stubs de módulo y de concepto de
    `vault_onboard`, que comparten plantilla y solo cambian nombre, ruta y
    líneas. Un esbozo aún no tiene contenido propio que copiar.
    """
    from vault.kernel.huella import pares_de_copias

    textos: Dict[str, str] = {}
    sustituciones: Dict[str, Dict[str, Any]] = {}
    for n in notes:
        rel = str(n.relative_to(_raiz())).replace("\\", "/")
        if rel.startswith("20_Quarantine/") or rel.startswith("04_Sessions/"):
            continue
        texto = _leer_nota(n, errors="replace")
        if texto is None or es_andamio(texto):
            continue
        fm = read_frontmatter(n)
        if str(fm.get("status", "")).strip().lower() == "stub":
            continue
        textos[rel] = texto
        sustituciones[rel] = fm
    if len(textos) < 2:
        return []
    relativas, alias_por_ruta = inventario_de_nombres(_raiz(), is_snapshot_path)
    indice = indice_de_nombres(relativas, alias_por_ruta)
    destino_de = {rel: _sustituida_por(rel, fm, indice) for rel, fm in sustituciones.items()}
    return [
        par for par in pares_de_copias(textos)
        if destino_de.get(par["noteA"]) != par["noteB"]
        and destino_de.get(par["noteB"]) != par["noteA"]
    ]


#: Secciones que solo existen cuando ocurre algo. Estar vacías es su estado
#: correcto mientras no haya pasado nada — no es cobertura pendiente.
_SECCIONES_POR_EVENTO = frozenset({"18_Bugs", "19_Audits", "20_Quarantine", "21_QA"})


def _detect_empty_indexes(
    barrido: Optional[List[Path]] = None
) -> List[Dict[str, Any]]:
    """AP-03: detect section folders whose index.md has no real notes.

    Hasta el 2026-10-15 decía «AP-11/AP-03» y el catálogo le atribuía AP-11.
    No lo es: AP-11 es la nota con frontmatter y sin cuerpo, y la detecta
    `vault_norms --scan`; aquí se emite AP-03, el índice sin notas.



    Scans every top-level vault folder for real notes (excludes index.md / README.md).

    Reports folders that exist but have zero content notes — their index is a stub.

    """

    empty = []

    try:
        raiz = _raiz()
        for section_dir in sorted(raiz.iterdir()):
            if not section_dir.is_dir():
                continue

            name = section_dir.name

            if name.startswith(".") or name in ("scripts", ".history", "vault-backups"):
                continue

            # Skip backup directories created by vault_init --clean or
            # manual copies. These shouldn't be treated as vault sections.
            if name.endswith(".bak") or ".bak-" in name or name == rutas.SANDBOX:
                continue

            # Secciones dirigidas por eventos: se pueblan cuando ocurre el
            # evento, no al crear el vault. Contarlas como deuda empuja a
            # llenarlas —y llenarlas significa inventar bugs, auditorías y
            # cuarentenas que no han pasado, que es exactamente AP-45—. Un
            # vault sano recién creado tiene estas tres vacías; reprobarlo por
            # eso enfrentaba a dos normas del propio estándar entre sí.
            if name in _SECCIONES_POR_EVENTO:
                continue

            # AP-03 es el stub; sin `index.md` no hay stub que reprochar. Un
            # runtime recién iniciado tiene todas sus secciones así, y contarlas
            # restaba diez puntos a un vault por ser nuevo (medido 2026-10-01).
            index_md = section_dir / "index.md"
            if not index_md.exists():
                continue

            # v40.30 — de `barrido` y no de un `rglob` por sección. Eran veinte
            # recorridos, uno por carpeta de primer nivel: cada uno pequeño,
            # pero juntos volvían a leer el vault entero por tercera vez. El
            # filtro es el mismo, aplicado en memoria sobre lo ya leído.
            real_notes = [
                p
                for p in (_barrido_md() if barrido is None else barrido)
                if section_dir in p.parents
                and p.name.lower() not in ("index.md", "readme.md")
                and not partes_ocultas(p, raiz)
            ]

            if len(real_notes) == 0:
                empty.append(
                    {
                        "norm_code": "AP-03",
                        "folder": name,
                        "index_exists": index_md.exists(),
                        "note": "Seccion sin notas — index es stub sin contenido real",
                    }
                )

    except Exception as exc:  # noqa: BLE001 — se declara en degraded[], no se calla
        _detector_caido("AP-03", exc)

    return empty


def _detect_empty_files(
    barrido: Optional[List[Path]] = None,
) -> List[Dict[str, Any]]:
    """AP-11: `.md` de 0 bytes, residuo y no nota.

    Un fichero vacío no tiene frontmatter ni cuerpo: pedirle metadatos lo
    convierte en deuda de nota y cuarentenarlo lo vuelve una nota. Se mide como
    lo que es -un residuo que el lector no puede usar- y se publica aparte.

    No se excluye de `all_notes`: el índice de enlaces debe seguir resolviendo
    como Obsidian, para que una colisión de nombre con una nota real se vea como
    AP-21 (criterio del consumidor, AP-44).
    """
    vacios: List[Dict[str, Any]] = []
    try:
        raiz = _raiz()
        for p in sorted(_barrido_md() if barrido is None else barrido):
            if p.suffix.lower() != ".md" or _is_skipped(p):
                continue
            try:
                if p.stat().st_size == 0:
                    vacios.append({
                        "norm_code": "AP-11",
                        "path": str(p.relative_to(raiz)).replace("\\", "/"),
                        "bytes": 0,
                    })
            except OSError as exc:  # noqa: PERF203 — un fichero ilegible no aborta el barrido
                _detector_caido("AP-11", exc)
    except Exception as exc:  # noqa: BLE001 — se declara en degraded[], no se calla
        _detector_caido("AP-11", exc)
    return vacios


def _notas_auditables(
    content_notes: List[Path], barrido: Optional[List[Path]] = None,
) -> Tuple[List[Path], List[Dict[str, Any]]]:
    """Separa el residuo AP-11 de las notas que se auditan.

    Devuelve las notas auditables y los `.md` de 0 bytes detectados. El set de
    rutas vacías se usa solo aquí; el residuo sigue en `all_notes` para que los
    enlaces resuelvan como Obsidian (ver `_detect_empty_files`).
    """
    raiz = _raiz()
    empty_files = _detect_empty_files(barrido)
    vacios = {e["path"] for e in empty_files}
    notas = [
        p for p in content_notes
        if str(p.relative_to(raiz)).replace("\\", "/") not in vacios
        and clase_de_nota(str(p.relative_to(raiz)).replace("\\", "/"), raiz)
        not in ("sin_seccion", "derivada")
    ]
    return notas, empty_files


def _detect_mermaid_errors() -> List[Dict[str, Any]]:
    """AP-25: detect Mermaid diagram syntax errors.

    Uses vault_mermaid_check to scan all diagrams and collect errors.
    """
    errors = []
    try:
        result = _scan_mermaid()
        for res in result.get("results", []):
            if not res.get("valid", True):
                file_path = res.get("file", "")
                for block in res.get("blocks", []):
                    if not block.get("valid", True):
                        for err in block.get("errors", []):
                            errors.append(
                                {
                                    "norm_code": "AP-25",
                                    "path": file_path,
                                    "block_index": block.get("index", 0),
                                    "error_type": err.get("type", "unknown"),
                                    "message": err.get("message", ""),
                                    "suggestion": err.get("suggestion", ""),
                                }
                            )
    except Exception as exc:  # noqa: BLE001 — se declara en degraded[], no se calla
        _detector_caido("AP-25", exc)
    return errors


def _grafo_posterior_a(momento: Any) -> bool:
    """True when `99_Index/graph.json` was written after the ISO instant `momento`.

    A move without a timestamp (older logs) or without a graph is not known to
    be in the graph, so it stays reported.
    """
    grafo = _raiz() / "99_Index" / "graph.json"
    if not momento or not grafo.exists():
        return False
    try:
        instante = datetime.fromisoformat(str(momento).replace("Z", "+00:00"))
    except ValueError:  # silencio: default
        return False
    if instante.tzinfo is None:
        instante = instante.replace(tzinfo=timezone.utc)
    return grafo.stat().st_mtime > instante.timestamp()


def _detect_graph_knowledge_antipatterns() -> Dict[str, Any]:
    """AP-31/34/35: detect knowledge graph antipatterns in graph-enriched.json.

    Returns dict with:
      - ap31_typed_ratio: percentage of edges that are typed (non-wiki_link)
      - ap34_orphan_relations: list of typed relations with unresolved endpoints
      - ap35_silo_flags: silo detection flags
    """
    ENRICHED_FILE = _raiz() / "99_Index" / "graph-enriched.json"
    ENTITY_DIR = _raiz() / "06_Diagrams" / "entity"
    CODE_INDEX = _raiz() / "11_Code" / ".code-index.json"

    result: Dict[str, Any] = {
        "ap31_typed_ratio": 0.0,
        "ap31_penalty": 0,
        "ap34_orphan_relations": [],
        "ap35_silo_flags": {},
        # G-09a: predicados de `graph-enriched.json["unknownPredicates"]`.
        "ap32_unknown_predicates": [],
        "ap33_synonym_predicates": [],
        # Flow QA 2026-11-17 (QA-FL-08): whether `vault_graph --typed` already
        # merged every relation source as it is now. When it did, running it
        # again cannot add a typed edge; only declaring relations can.
        "ap31_typed_pass_current": False,
    }

    has_entity = ENTITY_DIR.exists() and list(ENTITY_DIR.glob("*relations.json"))
    has_code = CODE_INDEX.exists()

    if not has_entity and not has_code:
        return result

    try:
        silo_flags = {}
        entity_files = list(ENTITY_DIR.glob("*relations.json")) if ENTITY_DIR.exists() else []
        silo_flags["entity_files"] = len(entity_files)
        silo_flags["code_index_exists"] = has_code

        if ENRICHED_FILE.exists():
            from datetime import datetime, timezone as tz
            raw = ENRICHED_FILE.read_bytes()
            if raw.startswith(b"\xef\xbb\xbf"):
                raw = raw[3:]
            enriched = json.loads(raw.decode("utf-8"))
            last_merge = enriched.get("metadata", {}).get("merged_at", "")
            if last_merge:
                dt = datetime.fromisoformat(last_merge.replace("Z", "+00:00"))
                hours_old = (datetime.now(tz.utc) - dt).total_seconds() / 3600
                silo_flags["graph_enriched_hours_old"] = round(hours_old, 1)
                silo_flags["graph_enriched_stale"] = hours_old > 24
            else:
                silo_flags["graph_enriched_stale"] = True
        else:
            silo_flags["graph_enriched_exists"] = False
            silo_flags["graph_enriched_stale"] = True

        result["ap35_silo_flags"] = silo_flags

        if ENRICHED_FILE.exists():
            raw2 = ENRICHED_FILE.read_bytes()
            if raw2.startswith(b"\xef\xbb\xbf"):
                raw2 = raw2[3:]
            enriched = json.loads(raw2.decode("utf-8"))
            total = enriched.get("metadata", {}).get("total_edges", 0)
            typed = enriched.get("metadata", {}).get("typed_edges", 0)
            fuentes = [p.stat().st_mtime for p in entity_files]
            if has_code:
                fuentes.append(CODE_INDEX.stat().st_mtime)
            result["ap31_typed_pass_current"] = (
                ENRICHED_FILE.stat().st_mtime >= max(fuentes, default=0.0))
            if total > 0:
                result["ap31_typed_ratio"] = round(typed / total, 3)
                if result["ap31_typed_ratio"] < 0.1 and (has_entity or has_code):
                    result["ap31_penalty"] = 5

            for u in enriched.get("unknownPredicates") or []:
                if not isinstance(u, dict):
                    continue
                fila = {"predicate": u.get("raw_predicate") or u.get("predicate"),
                        "source": u.get("source"),
                        "occurrences": u.get("occurrences", 1)}
                # Con sugerencia es un sinónimo que nadie normalizó (AP-33);
                # sin ella, un predicado que la ontología no conoce (AP-32).
                if u.get("suggestion"):
                    result["ap33_synonym_predicates"].append(
                        {**fila, "suggestion": u.get("suggestion"), "norm_code": "AP-33"})
                else:
                    result["ap32_unknown_predicates"].append({**fila, "norm_code": "AP-32"})

            diagnostics = enriched.get("diagnostics", {})
            entity_diag = diagnostics.get("entity_relations", {})
            code_diag = diagnostics.get("code_relations", {})

            unresolved_entity = entity_diag.get("unresolved", 0)
            unresolved_code = code_diag.get("unresolved", 0)

            if unresolved_entity > 0:
                result["ap34_orphan_relations"].append({
                    "source": "entity",
                    "count": unresolved_entity,
                    "norm_code": "AP-34",
                    "description": f"{unresolved_entity} entity relations with unresolved endpoints",
                })
            if unresolved_code > 0:
                result["ap34_orphan_relations"].append({
                    "source": "code",
                    "count": unresolved_code,
                    "norm_code": "AP-34",
                    "description": f"{unresolved_code} code relations with unresolved endpoints",
                })
    except Exception as exc:  # noqa: BLE001 — se declara en degraded[], no se calla
        _detector_caido("AP-31/AP-34/AP-35", exc)

    return result


def _detect_poison(notas: List[Path]) -> List[Dict[str, Any]]:
    """G-05: notas del vault con hallazgos anti-poison critical/high en reposo.

    Solo ruta, cuántos y qué códigos: el texto envenenado no se repite en el
    envelope, que un agente leerá.
    """
    from vault.kernel.safety import scan_poison
    hallazgos: List[Dict[str, Any]] = []
    for p in notas:
        texto = _leer_nota(p)
        if texto is None:
            continue
        graves = [f for f in scan_poison(texto)
                  if f.severity in ("critical", "high")]
        if graves:
            hallazgos.append({
                "path": str(p.relative_to(_raiz())).replace("\\", "/"),
                "count": len(graves),
                "codes": sorted({f.code for f in graves}),
            })
    return hallazgos


def _frontmatter_de(bloque: str) -> Dict[str, Any]:
    """Frontmatter de un bloque YAML, con degradación a lectura por líneas.

    El audit tenía su propio mini-parser: `^(\\w[\\w_-]*):\\s*(.+)$` línea a
    línea. Un campo en forma de lista —

        tags:
          - bug
          - error

    — no casa, porque la línea `tags:` no tiene valor. El campo quedaba como
    ausente y AP-26 reportaba "sin tags" sobre notas correctamente etiquetadas:
    45 de ellas en BuilderX, a -2 puntos de health score cada una. El vocabulario
    en bloque es la forma que escriben `vault_write` y `vault_tags`, así que el
    audit no veía lo que el propio estándar produce.

    YAML primero y, si lo rechaza (un `title:` con dos puntos sin comillas
    basta), lectura por líneas: leer algo es mejor que declarar la nota entera
    sin metadatos. Desde 2026-10-08 (deuda #5) las dos mitades las decide el
    kernel —`cargar_bloque_tolerante`—, que es quien ya lee para el resto.
    """
    cargado, _degradado = cargar_bloque_tolerante(bloque)
    # A texto los tipos que YAML materializa y `json.dumps` no sabe escribir:
    # reventaban la serialización del informe entero. El audit solo mira
    # presencia y título, así que el texto basta.
    return {
        k: (v if isinstance(v, (str, int, float, bool, list, dict)) else str(v))
        for k, v in cargado.items()
        if v is not None
    }


def _carpetas_fuera_de_seccion() -> List[Dict[str, Any]]:
    """Carpetas de primer nivel que no son sección (CN-02, informativo).

    No penalizan: un vault puede llevar dentro el proyecto del que se
    documentó —medido en un vault ajeno real con 15.614 ficheros—. Lo que no
    puede es que el CONTENIDO de esas carpetas se audite como si fueran notas
    del vault: 75 READMEs de `node_modules` contaban como notas sin frontmatter
    y 25 corchetes de dependencias como AP-24 (O9).

    Las normas que traigan el caso las tienen: **AP-15** es el material ajeno
    depositado en la raíz, y su detector es `vault_norms --audit` (así lo dice
    la norma: `tools_detecting`), no este audit; **CN-02** es la nota colocada
    en una carpeta que no toca, y aquí no hay nota: hay una carpeta. Por eso
    esto se INFORMA y no se penaliza —la penalización de la estructura la
    weigh con su propio criterio—.

    El criterio es del registro: las secciones son las canónicas más las
    propias declaradas (`secciones_del_vault`), y las carpetas de primer nivel
    que legítimamente no son sección las declara
    `vault_registry.NON_SECTION_ROOT_FOLDERS` (`docs`, `vault-backups`…).
    """
    from vault_registry import NON_SECTION_ROOT_FOLDERS, secciones_del_vault

    secciones = set(secciones_del_vault(_raiz()))
    permitidas = set(NON_SECTION_ROOT_FOLDERS)
    fuera: List[Dict[str, Any]] = []
    try:
        entradas = sorted(_raiz().iterdir())
    except OSError:
        return fuera
    for item in entradas:
        if not item.is_dir() or item.name.startswith("."):
            continue
        if item.name in secciones or item.name in permitidas:
            continue
        try:
            ficheros = sum(1 for p in item.rglob("*") if p.is_file())
        except OSError:
            ficheros = 0
        fuera.append({"folder": item.name, "files": ficheros})
    return fuera


def _falta_al_contrato(raw: str, rel: str) -> Optional[Dict[str, Any]]:
    """Lo que el contrato exige y la nota no lleva, o `None` si no le falta nada.

    Un bloque que no parsea no se adivina: sale con `illegible` y lo repara
    `vault_frontmatter_heal`. Un derivado no tiene contrato.
    """
    if clase_de_nota(rel, _raiz()) in ("derivada", "sin_seccion"):
        # `derivada`: un artefacto generado no tiene contrato de nota.
        # `sin_seccion`: material ajeno a las secciones (el proyecto de un
        # repositorio dentro del vault, un `node_modules`): no es una nota y su
        # veredicto es estructural, no de metadatos. O9, medido en un vault
        # ajeno real: 75 READMEs de `node_modules` contaban como notas sin
        # frontmatter y como contratos incumplidos. La norma que trae el
        # caso es AP-15 (material ajeno), y su detector declarado es
        # `vault_norms --audit`: aquí lo único que corresponde es NO medirlo
        # como nota.
        return None
    try:
        datos, cuerpo = parse_frontmatter_with_body(raw)
    except FrontmatterParseError:
        return {"path": rel, "missing": [], "illegible": True}
    if cuerpo == raw and raw.startswith("---"):
        return {"path": rel, "missing": [], "illegible": True}
    faltan = _faltantes_del_contrato(datos or {}, rel, raiz=_raiz())
    return {"path": rel, "missing": faltan, "illegible": False} if faltan else None


def _detect_missing_metadata(notes: List[Path]) -> Dict[str, List[Dict[str, Any]]]:
    """AP-16/26/27/29/30: detect notes missing required frontmatter fields.

    Returns dict with lists for each missing field category.
    System notes (00_System/) and index.md are excluded from content checks.
    """
    missing_tags = []
    missing_agent = []
    missing_type = []
    missing_status = []
    missing_cia = []
    missing_updated = []
    missing_created = []
    missing_id = []
    missing_frontmatter = []
    missing_contract = []
    for p in notes:
        raw = _leer_nota(p, errors="strict")
        if raw is None:
            continue
        rel = str(p.relative_to(_raiz())).replace("\\", "/")

        # AP-12 / AP-44 / AP-57: las listas de abajo deciden con criterios
        # propios qué es derivado, qué es de sistema y qué falta, y una nota con
        # `type:` y sin `id:` —que `vault_validate` rechaza— no salía en
        # ninguna. Esta es la lectura del dueño del contrato con el parser de
        # `vault_validate`; las de abajo se conservan (no-derogación) porque las
        # pesa la tabla de penalizaciones.
        contrato = _falta_al_contrato(raw, rel)
        if contrato:
            missing_contract.append(contrato)
        # A note without frontmatter already pays `missing_frontmatter`; like
        # the sibling field checks, the missing `id` counts only once a block
        # exists, so the same absence is not penalised twice.
        falta_id = bool(contrato) and "id" in contrato["missing"]
        # La clase la decide el contrato (AP-57). Aquí había dos criterios
        # propios: todo `99_Index/` como derivado —que libraba también al primer
        # de la sección, una nota— y solo los `index.md`, así que
        # `00_System/tool-contracts.md`, declarado en `DERIVED_ARTIFACTS`,
        # salía como nota sin frontmatter.
        clase = clase_de_nota(rel, _raiz())
        is_index = clase == "derivada"
        # Los campos de sección (tags, type, status, CIA, agent) solo se piden
        # a las notas de una sección: `sin_seccion` lleva el contrato de sistema.
        es_de_seccion = clase == "contenido"

        fm = {}
        # El bloque lo delimita el kernel, que quita el BOM: con un regex propio
        # una nota con BOM salía «sin frontmatter» mientras `missing_contract`
        # le leía los campos (AP-44).
        bloque, _cuerpo = separar_frontmatter(raw)
        if bloque is not None:
            fm = _frontmatter_de(bloque)
            if falta_id:
                missing_id.append({"path": rel, "title": p.stem})
        else:
            if not is_index:
                missing_frontmatter.append({"path": rel, "title": p.stem})
            continue

        if es_de_seccion:
            tags_val = fm.get("tags", "")
            if not tags_val or tags_val in ("[]", "[ ]", ""):
                missing_tags.append({"path": rel, "title": fm.get("title", p.stem)})

            if not fm.get("type"):
                missing_type.append({"path": rel, "title": fm.get("title", p.stem)})

            # AP-29: sin `status` lo derogado se sigue leyendo como vigente.
            if not fm.get("status"):
                missing_status.append({"path": rel, "title": fm.get("title", p.stem)})

            cia_fields = ["cia_integrity", "cia_availability", "cia_sensitivity"]
            missing_cia_local = [c for c in cia_fields if c not in fm]
            if missing_cia_local:
                missing_cia.append({"path": rel, "title": fm.get("title", p.stem), "missing": missing_cia_local})

        if is_index:
            continue

        # El contrato exige `agent` solo a las notas de contenido (v37).
        if es_de_seccion and not fm.get("agent"):
            missing_agent.append({"path": rel, "title": fm.get("title", p.stem)})

        if not fm.get("updatedAt"):
            missing_updated.append({"path": rel, "title": fm.get("title", p.stem)})

        # D-01 / AP-13: la fecha de creación es la otra mitad del par.
        if not fm.get("createdAt"):
            missing_created.append({"path": rel, "title": fm.get("title", p.stem)})

    return {
        "missing_tags": missing_tags,
        "missing_agent": missing_agent,
        "missing_type": missing_type,
        "missing_status": missing_status,
        "missing_cia": missing_cia,
        "missing_updated": missing_updated,
        "missing_created": missing_created,
        "missing_id": missing_id,
        "missing_frontmatter": missing_frontmatter,
        "missing_contract": missing_contract,
    }


# ─────────────────────────────────────────────────────────────────────────────
# nextActions helpers — used by vault_audit to prescribe remediation
# ─────────────────────────────────────────────────────────────────────────────

# Pistas de tool con argumentos de ejemplo. El comentario anterior decía que
# esto «refleja el registro para que el comando siga siendo correcto aunque el
# registro cambie» — que es justo lo contrario de lo que hace un espejo: cuando
# el registro cambia, la copia se queda vieja y nadie se entera. Lo que aporta
# de verdad es el ejemplo de argumentos, así que se queda como capa de
# enriquecimiento y lo que no cubre lo pone el registro, no un genérico.
# superseded_by: vault_registry.SECTIONS[*]["tool_hint"] (v40.35). Era una
# segunda copia, completa, de la receta por sección mientras el registro tenía
# la incompleta: la nota de comandos y los índices publicaban la que fallaba.
# Las recetas completas viven ahora en el registro y esto se deriva de él.
_SECTION_TOOL_HINT: Dict[str, str] = {
    s["folder"]: s["tool_hint"] for s in _REGISTRO_DE_SECCIONES if s["tool_hint"]
}


def _suggest_command_for_folder(folder: str) -> str:
    """Return a copy-paste ready command for populating an empty section."""
    from vault_registry import comando_de_tool, section_tool_hint

    hint = _SECTION_TOOL_HINT.get(folder) or section_tool_hint(folder)
    return comando_de_tool(
        hint or f"vault_write --folder {folder} --title '<titulo>' --content '...'"
    )


def _detect_scaffold_only_sections(content_notes: List[Path]) -> List[str]:
    """Return sections that contain ONLY a vault_init primer (scaffold:true).

    These sections are at 100/100 thanks to the primer but the user should
    replace it with real content. Used by nextActions when score == 100.
    """
    sections_with_scaffold: Dict[str, bool] = {}
    sections_with_real: Dict[str, bool] = {}
    for n in content_notes:
        rel = n.relative_to(_raiz())
        if not rel.parts:
            continue
        section = rel.parts[0]
        text = _leer_nota(n, errors="replace")
        is_scaffold = text is not None and (
            es_andamio(text)
        )
        if is_scaffold:
            sections_with_scaffold[section] = True
        else:
            sections_with_real[section] = True
    result = []
    for sec, has_scaffold in sections_with_scaffold.items():
        if has_scaffold and not sections_with_real.get(sec, False):
            result.append(sec)
    return sorted(result)


def _get_roadmap_for_populated_vault(content_notes: List[Path]) -> List[Dict[str, Any]]:
    """When score == 100 AND no scaffolds, suggest what to document NEXT.

    This is the "what to do once everything is green" guidance: documented
    ADRs, runbooks, requirements, tests, SLOs, etc. Each item is ordered
    by the value it adds to the vault's coverage of the standard.
    """
    by_folder: Dict[str, int] = {}
    for n in content_notes:
        rel = n.relative_to(_raiz())
        if rel.parts:
            by_folder[rel.parts[0]] = by_folder.get(rel.parts[0], 0) + 1

    actions: List[Dict[str, Any]] = []
    # Progression: once green, the next valuable things to add.
    if by_folder.get("01_Projects", 0) < 3:
        actions.append(
            {
                "priority": "high",
                "category": "guidance",
                "description": "Documenta cada proyecto activo con `vault_project_overview` (mínimo 3 proyectos para cobertura significativa).",
                "command": comando_de_tool("vault_project_overview --project <slug> --description '...' --runtime '...'"),
            }
        )
    if by_folder.get("03_Decisions", 0) < 2:
        actions.append(
            {
                "priority": "high",
                "category": "guidance",
                "description": (
                    "Registra tus decisiones arquitectónicas (ADRs). Mínimo 2 para mostrar el proceso. "
                    "Nacen en `draft`; al aprobarlas, añade `responsable:` con la persona que "
                    "responde de su porqué (AP-64)."
                ),
                # Plantilla y frontmatter salen del dueño de AP-07/AP-64: escrita
                # aquí a mano, proponía «Decision» y el criterio pedía otra lista
                # (v41.3), y nada decía quién responde de la decisión.
                # `--adr` (fase 4) numera, deja `draft` y rechaza las secciones
                # vacías. La plantilla va como guía: pasarla vacía como
                # contenido la rechaza el gate de contenido (AP-11).
                "template": plantilla_adr(),
                "command": comando_de_tool(
                    "vault_write --adr --folder 03_Decisions "
                    "--title '<decisión>' --content @file:adr.md"
                ),
            }
        )
    if by_folder.get("08_Runbooks", 0) < 1:
        actions.append(
            {
                "priority": "medium",
                "category": "guidance",
                "description": "Crea al menos un runbook para el procedimiento más crítico (deploy, rollback, incident response).",
                "command": comando_de_tool("vault_runbook_save --project <slug> --title 'Deploy' --steps '...'"),
            }
        )
    if by_folder.get("02_Observability", 0) < 1:
        actions.append(
            {
                "priority": "medium",
                "category": "guidance",
                "description": "Registra SLOs y métricas operacionales con `vault_slo_save` y `vault_log_error`.",
                "command": comando_de_tool("vault_slo_save --project <slug> --service api --slo_type availability --target 99.9"),
            }
        )
    if by_folder.get("14_Requirements", 0) < 1:
        actions.append(
            {
                "priority": "medium",
                "category": "guidance",
                "description": "Documenta los requerimientos formales (ISO 29148) con trazabilidad a tests y código.",
                "command": comando_de_tool("vault_requirement_save --project <slug> --title 'REQ-001 ...'"),
            }
        )
    if by_folder.get("15_Tests", 0) < 1:
        actions.append(
            {
                "priority": "medium",
                "category": "guidance",
                "description": "Registra los casos de test formales (ISO 29119) con trazabilidad a requirements.",
                "command": comando_de_tool("vault_test_save --project <slug> --title 'Test: ...' --test_type unit --description '...'"),
            }
        )
    if by_folder.get("11_Code", 0) < 1:
        actions.append(
            {
                "priority": "medium",
                "category": "guidance",
                "description": "Documenta tus módulos de código siguiendo IEEE 1016 con `vault_code_module --tag-source` para inyectar trazabilidad bidireccional.",
                "command": comando_de_tool("vault_code_module --project <slug> --file_path <path> --description '...' --tag-source"),
            }
        )
    if by_folder.get("16_AI_Governance", 0) < 1 and len(content_notes) > 20:
        actions.append(
            {
                "priority": "low",
                "category": "guidance",
                "description": "Una vez que el vault tenga >20 notas, registra decisiones de agentes IA (ISO 42001) en `16_AI_Governance/`.",
                "command": comando_de_tool("vault_ai_decision --project <slug> --title '<decision>' --decision_type architecture"),
            }
        )
    if not actions:
        actions.append(
            {
                "priority": "low",
                "category": "guidance",
                "description": (
                    f"Vault maduro. Siguiente: ejecuta `{comando_de_tool('vault_backup')}` para crear un snapshot "
                    f"con Merkle tree, y `{comando_de_tool('vault_drift_detect --path . --project <slug> --mode report')}` "
                    "para detectar drift desde el último backup."
                ),
            }
        )
    return actions


#: How many AP-71 concepts reach `nextActions`; the rest stay in the result.
MAX_ACCIONES_DE_CONCEPTO = 5


def _acciones_de_conceptos(conceptos: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """AP-71: one next action per concept without a page, most mentioned first."""
    from vault_registry import comando_de_tool

    acciones = []
    for c in conceptos[:MAX_ACCIONES_DE_CONCEPTO]:
        termino = str(c["term"]).replace("'", "")
        acciones.append({
            "priority": "medium" if int(c["notes"]) >= 5 else "low",
            "category": "concept_without_page",
            "description": (
                f"'{termino}' aparece en {c['notes']} notas y ninguna lo explica: "
                "escríbele su página y enlázala desde ellas (AP-71)."),
            "command": comando_de_tool(
                f"vault_write --folder 07_Knowledge --title '{termino}' --content '...'"),
            "examples": c["examples"],
            "norm": "AP-71",
        })
    return acciones


#: How many AP-79 notes reach `nextActions`; the rest stay in
#: `issues.notesWithoutLead`.
MAX_ACCIONES_DE_PROFUNDIDAD = 5


def _acciones_de_profundidad(hallazgos: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """AP-79: one next action per note without a lead, articles first, thinnest first."""
    from vault_registry import comando_de_tool

    orden = sorted(hallazgos, key=lambda h: (h["kind"] != "article", h["lead_words"], h["path"]))
    acciones = []
    for h in orden[:MAX_ACCIONES_DE_PROFUNDIDAD]:
        carpeta, _, fichero = h["path"].rpartition("/")
        carpeta = carpeta or "."
        stem = fichero[:-3] if fichero.endswith(".md") else fichero
        # vault_write names the file by the slug of the title: a title whose
        # slug is not this file's name would write a second note beside this one.
        titulo = str(h["title"]).replace("'", "")
        if slugify_strict(titulo) != stem:
            titulo = stem.replace("'", "")
        if h["kind"] == "record":
            que_hacer = ("es un registro de evento sin entrada ni enlace: enlázalo a la "
                         "nota completa de la que forma parte ([[nota-padre]]) o escribe "
                         "su entrada")
        else:
            que_hacer = ("escribe primero su entrada —dos a cuatro oraciones: qué es, por "
                         "qué importa, en qué estado está y de dónde sale— y después "
                         "## Contexto, ## Detalle y ## Fuentes cuando haya algo que decir "
                         "en ellas; lo que falta se declara como esbozo, nunca se rellena")
        acciones.append({
            "priority": "low",
            "category": "note_without_lead",
            "path": h["path"],
            "description": f"'{titulo}' no se entiende sin contexto: {que_hacer} (AP-79).",
            "command": comando_de_tool(
                f"vault_write --folder {carpeta} --title '{titulo}' --content '...'"),
            "norm": "AP-79",
        })
    return acciones


def _read_quality_index() -> Optional[Dict[str, Any]]:
    qi = _leer_artefacto_json(_quality_index())
    return qi if isinstance(qi, dict) else None


def _dq_is_stale(qi: Dict[str, Any]) -> bool:
    generated_at = qi.get("generated_at", "")

    if not generated_at:
        return True

    try:
        dt = datetime.fromisoformat(generated_at.replace("Z", "+00:00"))

        age_minutes = (datetime.now(timezone.utc) - dt).total_seconds() / 60

        return age_minutes > VAULT_DQ_CACHE_MINUTES

    except (ValueError, IndexError):  # silencio: default
        return None


def _dq_is_locked() -> bool:
    lock_dir = _quality_index().parent / f".{_quality_index().name}.lock"

    return lock_dir.exists()


def _refresh_dq_if_needed() -> Dict[str, Any]:
    """Return dqHealth from current quality-index.json and trigger background refresh if stale."""

    qi = _read_quality_index()

    needs_refresh = (qi is None) or _dq_is_stale(qi)

    if needs_refresh and _dq_is_locked():
        dq_status = "update_in_progress"

    elif needs_refresh:
        # Fire quality_check in background — do NOT wait; read stale data immediately

        try:
            subprocess.Popen(
                [sys.executable, str(SCRIPTS_DIR / "vault_quality_check.py")],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )

            dq_status = "refreshing_in_background" if qi else "unavailable"

        except Exception:
            dq_status = "stale" if qi else "unavailable"

    else:
        dq_status = "fresh"

    overall = qi.get("overall_dq_score") if qi else None

    below = qi.get("notes_below_07") if qi else None

    generated_at = qi.get("generated_at") if qi else None

    generated_by = qi.get("generated_by") if qi else None

    dq_health: Dict[str, Any] = {
        "dq_status": dq_status,
        "threshold": 0.7,
    }

    if overall is not None:
        dq_health["overall_dq_score"] = overall

    if below is not None:
        dq_health["notes_below_threshold"] = below

    if generated_at:
        dq_health["generated_at"] = generated_at

    if generated_by:
        dq_health["generated_by"] = generated_by

    return dq_health


def _read_propagation_pending() -> List[Dict[str, Any]]:
    """Read propagation-queue.json and return pending items sorted by priority."""

    if not _propagation_queue().exists():
        return []

    try:
        data = json.loads(_propagation_queue().read_text(encoding="utf-8"))

        pending = data.get("pending", [])

        risk_order = _rango("severidad")

        pending.sort(
            key=lambda e: (
                -risk_order.get(e.get("priority", "low"), 1),
                e.get("queued_at", ""),
            )
        )

        return [
            {
                "path": e["path"],
                "since": e.get("queued_at", ""),
                "priority": e.get("priority", "low"),
            }
            for e in pending
        ]

    except Exception:
        return []


# superseded_by: vault_audit_catalog (v40.28) — AP-62. Ver arriba.
from vault_audit_catalog import (  # noqa: F401,E402
    FAMILIAS_DE_SALUD,
    PENALIZACIONES,
)

_RE_VAULT_AUDIT_1 = re.compile('\\[\\[((?:[^\\[\\]]|\\[(?!\\[))+)\\]\\]')
_RE_VAULT_AUDIT_2 = re.compile('```[\\s\\S]*?```')
_RE_VAULT_AUDIT_3 = re.compile('`[^`\\n]+`')
_RE_VAULT_AUDIT_4 = re.compile('^#\\s+.+', re.MULTILINE)


def _tope_por_familia() -> Dict[str, int]:
    """Cuánto puede restar cada familia en total. Derivado, nunca escrito."""
    topes: Dict[str, int] = {f: 0 for f in FAMILIAS_DE_SALUD}
    for p in PENALIZACIONES:
        topes[p["familia"]] += p["tope"]
    return topes


def calcular_salud(unidades: Dict[str, int]) -> Dict[str, Any]:
    """El score de siempre y la lectura que no satura, del mismo registro.

    `unidades` mapea id de penalización → cuántas ocurrencias (o, para las
    precalculadas, la penalización que su detector ya resolvió).

    `healthScore` se calcula **exactamente** como antes; que salga de aquí y no
    de 22 líneas sueltas no cambia ni un punto, y hay un test que lo fija. Lo
    nuevo va al lado:

    * `healthProfile`: por familia, cuánto restó y contra qué tope. `saturated`
      dice si esa familia tocó fondo, que es la información que `healthScore`
      destruía al agregarlo todo en un número.
    * `healthIndex`: la media simple de la salud de las seis familias. Media
      simple y no ponderada a propósito — `metadatos` acumula 105 puntos de
      tope frente a los 5 de `ap35`, así que ponderar por tope sería volver a
      dejar que una sola familia decida el número.
    """
    topes = _tope_por_familia()
    restado: Dict[str, int] = {f: 0 for f in FAMILIAS_DE_SALUD}
    detalle: List[Dict[str, Any]] = []

    for p in PENALIZACIONES:
        cantidad = int(unidades.get(p["id"], 0))
        aplicada = min(p["tope"], cantidad * p["por_unidad"])
        restado[p["familia"]] += aplicada
        if aplicada:
            detalle.append({
                "id": p["id"], "familia": p["familia"], "norm_code": p["norma"],
                "count": cantidad, "penalty": aplicada, "cap": p["tope"],
            })

    score = max(0, 100 - sum(restado.values()))

    perfil = {}
    for familia, tope in topes.items():
        # Un tope de 0 sería una familia sin penalizaciones: sana por vacía, no
        # por buena. No puede pasar hoy, y si pasara mañana el 100 sería mentira,
        # así que se marca en vez de dividirse entre cero.
        salud = 100 if not tope else round(100 * (1 - restado[familia] / tope))
        perfil[familia] = {
            "health": salud,
            "penalty": restado[familia],
            "cap": tope,
            "saturated": bool(tope) and restado[familia] >= tope,
            "means": FAMILIAS_DE_SALUD[familia],
        }

    indice = round(sum(f["health"] for f in perfil.values()) / len(perfil))

    return {
        "healthScore": score,
        "healthIndex": indice,
        "healthProfile": perfil,
        "penalties": detalle,
        "rawPenaltyTotal": sum(restado.values()),
        # Lo que el numero **no** dice (punto 5 de la nota
        # `ai-slop-and-evidence-quality-assessment`): el score es estructural.
        # Cuenta carpetas, enlaces y frontmatter; no mide si el contenido es
        # verdadero, util o completo. Un 100 no es un certificado semantico, y
        # el envelope lo dice en vez de dejar que se lea de mas.
        "alcance_de_la_medida": (
            "estructural: mide forma, enlaces y metadatos, no la verdad ni la "
            "utilidad de lo que dicen las notas. Un 100 no certifica contenido."
        ),
    }


#: Receta y explicacion en lenguaje llano por cada id de `PENALIZACIONES`.
#: Garantiza que ninguna penalizacion activa quede sin explicar que falta para 100 %.
_GUIA_PENALIZACION: Dict[str, Dict[str, str]] = {
    "orphans": {
        "reason": "Notas sin enlaces entrantes desde otras notas del vault",
        "remediation": "Enlazar cada nota huerfana desde una nota relacionada o un mapa de seccion con [[nombre-de-nota]].",
    },
    "stale": {
        "reason": "Notas sin actualizar por encima del umbral de vigencia",
        "remediation": "Revisar y actualizar las notas antiguas (o marcarlas archived/deprecated si ya no estan vigentes).",
    },
    "stuck_patterns": {
        "reason": "Patrones estancados en estado planificado/en_progreso sin avance",
        "remediation": "Actualizar el estado del patron con `vault_pattern_save` (implementado/deprecado) o avanzar su implementacion.",
    },
    "stale_projects": {
        "reason": "Proyectos registrados sin actividad reciente",
        "remediation": "Actualizar el overview/estado del proyecto con `vault_project_overview` o cerrarlo en `01_Projects/`.",
    },
    "broken_links": {
        "reason": "Wikilinks que apuntan a notas inexistentes (AP-14)",
        "remediation": "Crear la nota destino con `vault_write`, corregir el destino del enlace o ejecutar `vault_graph_fix`.",
    },
    "ambiguous_links": {
        "reason": "Wikilinks ambiguos que coinciden con varias notas del mismo nombre (AP-21)",
        "remediation": "Desambiguar el enlace usando ruta relativa `[[carpeta/nota|alias]]` o renombrar las notas en colision.",
    },
    "canonical_shadow": {
        "reason": "Notas con titulos o temas casi duplicados sin sucesora declarada (AP-17)",
        "remediation": "Consolidar el par duplicado con `vault_merge` o marcar la nota reemplazada con `vault_supersede`.",
    },
    "cross_folder_dupes": {
        "reason": "Contenido duplicado entre carpetas distintas (AP-18)",
        "remediation": "Mantener una sola nota canonica (PAT-1) y reemplazar la copia por un wikilink o `vault_supersede`.",
    },
    "ap22": {
        "reason": "Wikilinks vacios `[[]]` en el contenido (AP-22)",
        "remediation": "Ejecutar `vault_fix_brackets --apply` para reparar corchetes y wikilinks vacios.",
    },
    "ap24": {
        "reason": "Corchetes de wikilink desbalanceados o rotos (AP-24)",
        "remediation": "Ejecutar `vault_fix_brackets --apply` y revisar los enlaces reportados en `issues.malformedWikilinks`.",
    },
    "empty_indexes": {
        "reason": "Secciones obligatorias del vault vacias sin contenido real (AP-03)",
        "remediation": "Poblar cada seccion vacia con su tool duena o revisar si corresponde inicializarla con `vault_init`.",
    },
    "empty_files": {
        "reason": "Ficheros .md de 0 bytes: residuos, no notas (AP-11)",
        "remediation": "Eliminar el fichero (0 bytes no es informacion) o escribirlo con `vault_write`; no cuarentenar un residuo vacio.",
    },
    "mermaid_errors": {
        "reason": "Diagramas Mermaid con errores de sintaxis (AP-25)",
        "remediation": "Ejecutar `vault_mermaid_check --fix` y corregir los bloques reportados en `issues.mermaidErrors`.",
    },
    "missing_agent": {
        "reason": "Notas sin campo `agent` en frontmatter (AP-16)",
        "remediation": "Completar el frontmatter con `vault_frontmatter_completar` o agregar `agent:` en cada nota faltante.",
    },
    "missing_tags": {
        "reason": "Notas de contenido sin etiquetas `tags` (AP-26)",
        "remediation": "Sugerir y agregar etiquetas canonicas con `vault_tags --suggest <ruta>`.",
    },
    "missing_type": {
        "reason": "Notas sin campo `type` en frontmatter (AP-27)",
        "remediation": "Completar el campo `type` con `vault_frontmatter_completar` o `vault_frontmatter_heal`.",
    },
    "missing_status": {
        "reason": "Notas sin campo `status` canonico en frontmatter (AP-29)",
        "remediation": "Asignar un estado del vocabulario canonico (`draft`, `verified`, `implemented`, etc.) con `vault_frontmatter_completar`.",
    },
    "missing_cia": {
        "reason": "Notas sin clasificacion CIA (`cia_integrity`, `cia_availability`, `cia_sensitivity`) (AP-30)",
        "remediation": "Completar los campos CIA faltantes con `vault_frontmatter_completar`.",
    },
    "missing_updated": {
        "reason": "Notas sin timestamp `updatedAt` en frontmatter",
        "remediation": "Completar `updatedAt` en formato ISO-8601 UTC con `vault_frontmatter_completar`.",
    },
    "missing_created": {
        "reason": "Notas sin timestamp `createdAt` en frontmatter (AP-13)",
        "remediation": "Completar `createdAt` en formato ISO-8601 UTC con `vault_frontmatter_completar`.",
    },
    "missing_id": {
        "reason": "Notas sin identificador unico `id` requerido por el contrato (AP-12)",
        "remediation": "Generar y guardar `id` (UUID) con `vault_frontmatter_completar`.",
    },
    "missing_frontmatter": {
        "reason": "Notas sin bloque de frontmatter YAML valido (AP-28)",
        "remediation": "Ejecutar `vault_frontmatter_heal` o `vault_norms --heal-ap46 --apply-heal` para restaurar el frontmatter.",
    },
    "cia_penalty": {
        "reason": "Notas criticas desactualizadas o con propagacion de impacto pendiente",
        "remediation": "Actualizar las notas criticas en `issues.stale` y resolver `propagationPending` con `vault_propagate`.",
    },
    "ap31": {
        "reason": "Grafo con pocas relaciones semanticas tipadas (<10 % de aristas con predicado) (AP-31)",
        "remediation": "Ejecutar `vault_graph --typed` y declarar relaciones con `vault_code_relation` o `vault_relation_add`.",
    },
    "ap34": {
        "reason": "Relaciones tipadas con endpoints inexistentes o huerfanos (AP-34)",
        "remediation": "Verificar o crear las notas faltantes referenciadas en `issues.graphKnowledge.ap34_orphanTypedRelations`.",
    },
    "ap35": {
        "reason": "Grafo enriquecido ausente o desactualizado respecto a indices de relaciones (AP-35)",
        "remediation": "Ejecutar `vault_graph --typed` para integrar relaciones semanticas y cerrar silos.",
    },
    "ap32": {
        "reason": "Relaciones tipadas con predicados fuera de la ontologia (AP-32)",
        "remediation": "Corregir el predicado en la relacion o declararlo en la ontologia; ver `issues.graphKnowledge.ap32_unknownPredicates`.",
    },
    "ap33": {
        "reason": "Predicados sinonimos sin normalizar al canonico (AP-33)",
        "remediation": "Reescribir la relacion con el predicado sugerido en `issues.graphKnowledge.ap33_synonymPredicates` y ejecutar `vault_graph --typed`.",
    },
    "poison": {
        "reason": "Notas con contenido envenenado (prompt injection, invisibles o control) en reposo",
        "remediation": "Revisar cada nota de `issues.poison` con `vault_read` y aislarla con `vault_quarantine` si no es evidencia legitima.",
    },
}


def _construir_to_reach_100(
    salud: Dict[str, Any],
    muestras_por_id: Optional[Dict[str, List[str]]] = None,
) -> Dict[str, Any]:
    """Calcula el desglose exacto de lo que falta para llegar a 100 % de salud.

    Garantiza trazabilidad 1 a 1: cada penalizacion activa en `salud['penalties']`
    aparece en `blockers` con sus puntos exactos en `healthScore`, su ganancia
    real en `healthIndex`, muestras afectadas y remediacion concreta.
    """
    muestras_por_id = muestras_por_id or {}
    perfil = salud["healthProfile"]
    n_familias = max(1, len(perfil))
    score_actual = int(salud["healthScore"])
    indice_actual = int(salud["healthIndex"])
    raw_total = int(salud.get("rawPenaltyTotal", sum(p["penalty"] for p in salud["penalties"])))

    blockers: List[Dict[str, Any]] = []
    for p in salud["penalties"]:
        pid = p["id"]
        fam = p["familia"]
        pen = int(p["penalty"])
        info_fam = perfil[fam]
        tope_fam = int(info_fam["cap"])
        pen_fam_actual = int(info_fam["penalty"])
        salud_fam_sin = (
            100
            if not tope_fam
            else round(100 * (1 - max(0, pen_fam_actual - pen) / tope_fam))
        )
        indice_sin = round(
            (sum(v["health"] for k, v in perfil.items() if k != fam) + salud_fam_sin)
            / n_familias
        )
        ganancia_indice = max(0, indice_sin - indice_actual)
        guia = _GUIA_PENALIZACION.get(
            pid,
            {
                "reason": f"Penalizacion activa `{pid}` en familia `{fam}`",
                "remediation": "Revisar `issues` y corregir las notas reportadas para esta metrica.",
            },
        )
        blockers.append({
            "id": pid,
            "familia": fam,
            "norm_code": p.get("norm_code"),
            "count": int(p["count"]),
            "score_points_lost": pen,
            "cap": int(p["cap"]),
            "saturated": pen >= int(p["cap"]),
            "index_points_gain": ganancia_indice,
            "reason": guia["reason"],
            "sample_items": list(muestras_por_id.get(pid, []))[:5],
            "remediation": guia["remediation"],
        })

    blockers.sort(
        key=lambda b: (-b["score_points_lost"], -b["index_points_gain"], b["id"])
    )

    at_100 = score_actual >= 100 and indice_actual >= 100 and not blockers
    faltan_score = max(0, 100 - score_actual)
    faltan_indice = max(0, 100 - indice_actual)
    sobre_piso = max(0, raw_total - 100)

    if at_100:
        resumen = "Salud estructural al 100/100: sin penalizaciones activas."
    else:
        top = ", ".join(
            f"{b['id']} (-{b['score_points_lost']} pts, {b['count']} elem.)"
            for b in blockers[:4]
        )
        extra_piso = (
            f" Penalizacion bruta={raw_total} pts ({sobre_piso} pts por encima del piso 0)."
            if sobre_piso > 0
            else ""
        )
        resumen = (
            f"Faltan {faltan_score} pts para healthScore=100 y {faltan_indice} pts "
            f"para healthIndex=100 ({len(blockers)} bloqueos activos).{extra_piso} "
            f"Principales: {top}."
        )

    return {
        "at100": at_100,
        "currentHealthScore": score_actual,
        "currentHealthIndex": indice_actual,
        "missingHealthScorePoints": faltan_score,
        "missingHealthIndexPoints": faltan_indice,
        "rawPenaltyTotal": raw_total,
        "pointsAboveZeroFloor": sobre_piso,
        "blockersCount": len(blockers),
        "blockers": blockers,
        "summary": resumen,
    }


def _cia_score_penalty(
    notes: List[Path],
    stale: List[Dict[str, Any]],
    propagation_pending: List[Dict[str, Any]],
) -> int:
    """Extra health score penalty from CIA-weighted stale notes and propagation_pending."""

    penalty = 0

    stale_paths = {s["path"] for s in stale}

    pending_paths = {p["path"] for p in propagation_pending}

    for n in notes:
        rel = str(n.relative_to(_raiz())).replace("\\", "/")

        fm = read_frontmatter(n)

        integrity = fm.get("cia_integrity", "medium").lower()

        if rel in stale_paths and integrity in ("critical",):
            penalty += 5

        if rel in pending_paths:
            penalty += 2

    return penalty


def _read_tag_health() -> Optional[Dict[str, Any]]:
    """Load tag-registry.json and return tag health summary. Returns None if registry absent."""

    registry = _leer_artefacto_json(_tag_registry())
    if not isinstance(registry, dict):
        return None

    tags = registry.get("tags", {})

    untagged = registry.get("untagged_notes", [])

    orphaned = [t for t, info in tags.items() if info.get("count", 0) == 0]

    tag_names = list(tags.keys())

    near_dupes = 0

    seen_pairs: set = set()

    for i, tag_a in enumerate(tag_names):
        for tag_b in tag_names[i + 1 :]:
            pair = tuple(sorted([tag_a, tag_b]))

            if pair in seen_pairs:
                continue

            a, b = tag_a.lower(), tag_b.lower()

            if a in b or b in a:
                score = 0.85

            else:
                common = sum(1 for x, y in zip(a, b) if x == y)

                score = common / max(len(a), len(b))

            if score >= 0.6:
                seen_pairs.add(pair)

                near_dupes += 1

    tag_health_score = 100

    tag_health_score -= len(orphaned) * 5

    tag_health_score -= near_dupes * 3

    tag_health_score -= min(len(untagged) * 2, 30)

    tag_health_score = max(0, tag_health_score)

    return {
        "total_tags": len(tags),
        "orphaned_tags": orphaned,
        "near_duplicate_pairs": near_dupes,
        "untagged_notes_count": len(untagged),
        "tag_health_score": tag_health_score,
        "registry_at": registry.get("updatedAt", "?"),
    }


def vault_audit(
    project: Optional[str] = None, refresh_dq: bool = False
) -> Dict[str, Any]:
    """

    Run health audit on the active vault.



    Args:

        project:    Optional project slug to filter audit scope.

        refresh_dq: If True, refresh quality-index.json if stale (VAULT_DQ_CACHE_MINUTES threshold).



    Returns:

        { healthScore, stats, issues, dqHealth?, propagationPending?, summary }

    """

    # El registro de lecturas fallidas es por auditoría, no por proceso: sin esto
    # una segunda llamada en el mismo intérprete arrastraría las degradaciones de
    # la primera y las contaría dos veces.
    _reset_degradacion()
    for artefacto in _ARTEFACTOS_DEL_RUNTIME:
        _leer_artefacto_json(_raiz() / artefacto)

    # content_notes: notas reales (excluye index.md/README.md)

    # all_notes: incluye estructurales — para que sus links cuenten como backlinks

    # Un solo recorrido del disco para las cuatro medidas que lo necesitan
    # (v40.30). Antes eran cuatro `rglob` completos por invocación; en un vault
    # grande, tres de ellos eran trabajo repetido sobre el mismo contenido.
    barrido = _barrido_md()

    content_notes = _get_active_notes(project, include_structural=False,
                                      barrido=barrido)

    all_notes = _get_active_notes(project, include_structural=True,
                                  barrido=barrido)

    # O9: los CHEQUEOS DE CONTENIDO son de las notas del vault; el BARRIDO CRUDO
    # sigue siendo el que resuelve enlaces (el criterio de Obsidian: un enlace a
    # `Plataforma/README.md` resuelve, así que no es un enlace roto). Lo que vive
    # fuera de toda sección —el proyecto de un repositorio dentro del vault, un
    # `node_modules`— no es una nota: su veredicto es estructural (CN-02), y
    # pedirle contrato de nota lo convertía en ruido. Medido en un vault ajeno
    # real: 75 READMEs de dependencias contaban como notas sin frontmatter y
    # 25 corchetes de `node_modules` como AP-24.
    #
    # Lo `derivada` tampoco es nota: lo escribe una tool como salida
    # (`vault_registry.es_artefacto_derivado` —los `index.md` y los tres
    # artefactos declarados—). Contarlos como notas hacía que
    # `99_Index/tag-index.md` saliera como huérfana en un vault real
    # (medido el 2026-10-21): un índice generado no es una nota que nadie cita.
    notas_del_vault, empty_files = _notas_auditables(content_notes, barrido)
    carpetas_fuera = _carpetas_fuera_de_seccion()

    # Indexes construidos desde all_notes para que index.md contribuya backlinks

    backlinks, all_stems = _build_indexes(all_notes, barrido=barrido)

    orphans = _detect_orphans(notas_del_vault, backlinks)

    no_integradas = _detect_no_integradas(notas_del_vault, backlinks, all_notes)

    nucleo = _nucleo_del_vault(notas_del_vault, all_stems, barrido=barrido)

    conceptos = _detect_conceptos_sin_pagina(notas_del_vault, barrido=barrido)

    # AP-73, AP-74 and AP-75: what the write owner refuses, seen from the
    # vault as it is (an edit made outside the owner, a log row that never
    # landed, a rewrite in a vault that did not opt into `sustitucion`).
    # Informative work lists, without weight in the healthIndex.
    fuentes_alteradas = _detect_fuentes_alteradas(barrido)
    ingestas_sin_bitacora = _detect_ingestas_sin_bitacora(barrido)
    decisiones_reescritas = _detect_decisiones_reescritas(barrido)
    redaccion_y_citas = _detect_redaccion_y_citas(barrido)
    # ISO/IEC 42005 and 23894: the AI governance records with their cycle
    # unfinished. Informative work lists, without weight in the healthIndex.
    impacto_sin_evaluacion = _detect_impacto_sin_evaluacion_por_afectado(barrido)
    riesgos_ia_vencidos = _detect_riesgos_ia_vencidos(barrido)

    cn01_no_kebab, cn04_sin_titulo = _detect_convenciones_cn01_cn04(notas_del_vault)

    # AP-79: the layered note, measured by the kernel owner. Informative and
    # without weight: it never enters `calcular_salud` below.
    profundidad, sin_lead = _detect_profundidad(notas_del_vault)

    # C-10 / G-10: que detectores midieron cero (universo vacio, no fallo).
    sin_universo = sorted(
        nombre for nombre, valor in (
            ("aiDecisionsWithoutPartyAssessment", impacto_sin_evaluacion),
            ("aiRisksReviewOverdue", riesgos_ia_vencidos),
            ("archivedSourcesModified", fuentes_alteradas),
            ("ingestsWithoutLog", ingestas_sin_bitacora),
            ("writingAndCitations", redaccion_y_citas),
        )
        if isinstance(valor, dict) and valor.get("checked") == 0
    )
    if (isinstance(redaccion_y_citas, dict)
            and isinstance(redaccion_y_citas.get("shapes"), dict)
            and redaccion_y_citas["shapes"].get("checked") == 0):
        sin_universo.append("writingAndCitations.shapes")
        sin_universo.sort()

    # AP-04: notas que describen en presente lo que no está entregado.
    # Informativo y sin peso: la heurística es de texto y el audit no bloquea.
    aspiracionales = _detect_aspiracional_en_presente(notas_del_vault)

    stale = _detect_stale(notas_del_vault)

    stuck_patterns = _detect_stuck_patterns(notas_del_vault)

    stale_projects = _detect_stale_projects(notas_del_vault)

    # broken_links en all_notes: index.md roto también importa (fix 2026-06-21: scope bug — antes pasaba content_notes)

    broken_links = _detect_broken_links(all_notes, all_stems, barrido=barrido)

    ambiguous_links = _detect_ambiguous_links(all_notes, all_stems, barrido=barrido)

    canonical_shadow_resuelto: List[Dict[str, Any]] = []
    canonical_shadow, canonical_shadow_identidad = _separar_por_peso(
        _detect_canonical_shadow(notas_del_vault, resueltos=canonical_shadow_resuelto))

    cross_folder_dupes = _detect_cross_folder_duplicates(notas_del_vault)

    content_copies = _detect_content_copies(notas_del_vault)

    same_folder_versions = _detect_same_folder_versions(notas_del_vault)

    malformed_wikilinks = _detect_malformed_wikilinks(notas_del_vault)

    empty_indexes = _detect_empty_indexes(barrido=barrido)

    stubs_sin_plazo = _detect_stubs_sin_plazo(all_notes)

    mermaid_errors = _detect_mermaid_errors()
    poison = _detect_poison(notas_del_vault)

    meta_issues = _detect_missing_metadata(notas_del_vault)
    missing_tags = meta_issues["missing_tags"]
    missing_agent = meta_issues["missing_agent"]
    missing_type = meta_issues["missing_type"]
    missing_status = meta_issues["missing_status"]
    missing_cia = meta_issues["missing_cia"]
    missing_updated = meta_issues["missing_updated"]
    missing_created = meta_issues["missing_created"]
    missing_id = meta_issues["missing_id"]
    missing_frontmatter = meta_issues["missing_frontmatter"]
    missing_contract = meta_issues["missing_contract"]
    # B13 / ADR-0010: lo que la nota declara exento sale del cálculo de salud
    # y del reporte de faltantes, pero queda a la vista en `exempted`.
    exempted = _aplicar_excepciones(meta_issues)

    # DQ + propagation data (loaded regardless of refresh_dq; only refresh triggers subprocess)

    dq_health = _refresh_dq_if_needed() if refresh_dq else None

    propagation_pending = _read_propagation_pending()

    # AP-31/34/35: Knowledge Graph antipatterns
    graph_knowledge = _detect_graph_knowledge_antipatterns()
    ap31_typed_ratio = graph_knowledge["ap31_typed_ratio"]
    ap31_penalty = graph_knowledge["ap31_penalty"]
    ap34_orphan_relations = graph_knowledge["ap34_orphan_relations"]
    ap35_silo_flags = graph_knowledge["ap35_silo_flags"]
    ap32_unknown = graph_knowledge["ap32_unknown_predicates"]
    ap33_synonyms = graph_knowledge["ap33_synonym_predicates"]
    ap31_typed_pass_current = graph_knowledge["ap31_typed_pass_current"]

    # AP-22 (wikilink vacío) penaliza menos que AP-24 (brackets rotos): el
    # primero es auto-fixable, el segundo rompe el enlace de verdad.
    ap22_count = sum(1 for m in malformed_wikilinks if m.get("norm_code") == "AP-22")
    ap24_count = sum(1 for m in malformed_wikilinks if m.get("norm_code") == "AP-24")
    ap34_count = sum(r.get("count", 0) for r in ap34_orphan_relations)

    # Los pesos y los topes ya no viven aquí: los declara `PENALIZACIONES`, que
    # es lo que permite agrupar por familia sin copiarlos a un segundo sitio.
    # Este bloque solo cuenta ocurrencias.
    salud = calcular_salud({
        "orphans": len(orphans),
        "stale": len(stale),
        "stuck_patterns": len(stuck_patterns),
        "stale_projects": len(stale_projects),
        "broken_links": len(broken_links),
        "ambiguous_links": len(ambiguous_links),
        "canonical_shadow": len(canonical_shadow),
        "cross_folder_dupes": len(cross_folder_dupes),
        "ap22": ap22_count,
        "ap24": ap24_count,
        "empty_indexes": len(empty_indexes),
        "empty_files": len(empty_files),
        "stubs_sin_plazo": len(stubs_sin_plazo),
        "mermaid_errors": len(mermaid_errors),
        "poison": len(poison),
        "missing_agent": len(missing_agent),
        "missing_tags": len(missing_tags),
        "missing_type": len(missing_type),
        "missing_status": len(missing_status),
        "missing_cia": len(missing_cia),
        "missing_updated": len(missing_updated),
        "missing_created": len(missing_created),
        "missing_id": len(missing_id),
        "missing_frontmatter": len(missing_frontmatter),
        # Ya vienen resueltas por su detector: la unidad es el punto, no la
        # ocurrencia. El tope del registro las sigue acotando igual.
        "cia_penalty": _cia_score_penalty(notas_del_vault, stale, propagation_pending),
        "ap31": ap31_penalty,
        "ap34": ap34_count,
        "ap35": 1 if ap35_silo_flags.get("graph_enriched_stale", False) else 0,
        "ap32": len(ap32_unknown),
        "ap33": len(ap33_synonyms),
    })

    score = salud["healthScore"]

    by_folder: Dict[str, int] = defaultdict(int)

    for n in notas_del_vault:
        parts = n.relative_to(_raiz()).parts

        by_folder[parts[0] if parts else "root"] += 1

    summary_parts = [f"Score: {score}/100", f"{len(notas_del_vault)} notas"]

    if orphans:
        summary_parts.append(f"{len(orphans)} huerfanas")

    if broken_links:
        cnt = len(broken_links)

        summary_parts.append(
            f"{cnt} link{'s' if cnt != 1 else ''} roto{'s' if cnt != 1 else ''}"
        )

    if ambiguous_links:
        summary_parts.append(f"{len(ambiguous_links)} link(s) ambiguo(s)")

    if stuck_patterns:
        summary_parts.append(f"{len(stuck_patterns)} patrones bloqueados")

    if stale_projects:
        summary_parts.append(f"{len(stale_projects)} proyectos sin actualizar")

    if canonical_shadow:
        summary_parts.append(f"{len(canonical_shadow)} pares AP-17")

    if canonical_shadow_identidad:
        summary_parts.append(f"{len(canonical_shadow_identidad)} pares AP-17 por identidad")

    if cross_folder_dupes:
        summary_parts.append(f"{len(cross_folder_dupes)} duplicados AP-18")

    if same_folder_versions:
        summary_parts.append(f"{len(same_folder_versions)} versiones AP-02")

    if malformed_wikilinks:
        ap22_count = sum(
            1 for m in malformed_wikilinks if m.get("norm_code") == "AP-22"
        )
        ap24_count = sum(
            1 for m in malformed_wikilinks if m.get("norm_code") == "AP-24"
        )
        parts = []
        if ap22_count:
            parts.append(f"{ap22_count} AP-22")
        if ap24_count:
            parts.append(f"{ap24_count} AP-24")
        summary_parts.append(
            f"{len(malformed_wikilinks)} brackets rotos ({', '.join(parts)})"
        )

    if empty_indexes:
        summary_parts.append(f"{len(empty_indexes)} secciones vacias AP-03")

    if mermaid_errors:
        summary_parts.append(f"{len(mermaid_errors)} errores Mermaid AP-25")

    if poison:
        summary_parts.append(f"{len(poison)} notas con contenido envenenado")

    if ap32_unknown:
        summary_parts.append(f"{len(ap32_unknown)} predicados fuera de la ontologia AP-32")

    if ap33_synonyms:
        summary_parts.append(f"{len(ap33_synonyms)} predicados sin normalizar AP-33")

    if missing_tags:
        summary_parts.append(f"{len(missing_tags)} sin tags AP-26")

    if missing_agent:
        summary_parts.append(f"{len(missing_agent)} sin agent AP-16")

    if ap35_silo_flags.get("graph_enriched_stale", False):
        summary_parts.append("grafo enriquecido desactualizado AP-35")

    if ap34_orphan_relations:
        ap34_count = sum(r.get("count", 0) for r in ap34_orphan_relations)
        summary_parts.append(f"{ap34_count} relaciones huerfanas AP-34")

    result: Dict[str, Any] = {
        "ok": True,
        # `healthScore` se queda exactamente como estaba, con su defecto y todo:
        # lo leen los repos consumidores, y cambiar por debajo lo que significa
        # un número publicado es peor que el número malo. Lo que satura no se
        # corrige aquí — se acompaña.
        "healthScore": score,
        # superseded_by: healthIndex. La media de las seis familias, cada una
        # normalizada contra su propio tope. Solo llega a 0 si TODAS tocan
        # fondo, así que sigue distinguiendo un vault regular de uno perdido
        # justo donde `healthScore` se queda plano en 0.
        "healthIndex": salud["healthIndex"],
        # El desglose que el número agregado destruía: qué familia está mal, y
        # cuál de ellas ya tocó fondo (`saturated`).
        # Lo que el score no dice: es estructural (punto 5 de la nota

        # `ai-slop-and-evidence-quality-assessment`). Viaja en el

        # envelope para que nadie lea el 100 como certificado de contenido.

        "alcance_de_la_medida": salud.get("alcance_de_la_medida"),
        "healthProfile": salud["healthProfile"],
        # Qué restó cada cosa. Antes había que leerse la función para saberlo.
        "penalties": salud["penalties"],
        # Qué falta exactamente para alcanzar 100 % en healthScore y healthIndex.
        "toReach100": _construir_to_reach_100(
            salud,
            {
                "orphans": [o.get("path", "") for o in orphans if o.get("path")],
                "stale": [s.get("path", "") for s in stale if s.get("path")],
                "stuck_patterns": [p.get("path", "") for p in stuck_patterns if p.get("path")],
                "stale_projects": [p.get("path", "") for p in stale_projects if p.get("path")],
                "broken_links": [f"{b.get('from', '')} -> [[{b.get('link', '')}]]" for b in broken_links],
                "ambiguous_links": [f"{a.get('from', '')} -> [[{a.get('link', '')}]]" for a in ambiguous_links],
                "canonical_shadow": [
                    f"{c.get('noteA', c.get('path', ''))} ~ {c.get('noteB', '')}".strip(" ~")
                    for c in canonical_shadow
                ],
                "cross_folder_dupes": [
                    f"{d.get('noteA', d.get('path', ''))} ~ {d.get('noteB', '')}".strip(" ~")
                    for d in cross_folder_dupes
                ],
                "ap22": [m.get("path", "") for m in malformed_wikilinks if m.get("norm_code") == "AP-22"],
                "ap24": [m.get("path", "") for m in malformed_wikilinks if m.get("norm_code") == "AP-24"],
                "empty_indexes": [e.get("folder", "") for e in empty_indexes if e.get("folder")],
                "empty_files": [e.get("path", "") for e in empty_files if e.get("path")],
                "mermaid_errors": [m.get("path", "") for m in mermaid_errors if m.get("path")],
                "poison": [m.get("path", "") for m in poison if m.get("path")],
                "missing_agent": [m.get("path", "") for m in missing_agent if m.get("path")],
                "missing_tags": [m.get("path", "") for m in missing_tags if m.get("path")],
                "missing_type": [m.get("path", "") for m in missing_type if m.get("path")],
                "missing_status": [m.get("path", "") for m in missing_status if m.get("path")],
                "missing_cia": [m.get("path", "") for m in missing_cia if m.get("path")],
                "missing_updated": [m.get("path", "") for m in missing_updated if m.get("path")],
                "missing_created": [m.get("path", "") for m in missing_created if m.get("path")],
                "missing_id": [m.get("path", "") for m in missing_id if m.get("path")],
                "missing_frontmatter": [m.get("path", "") for m in missing_frontmatter if m.get("path")],
                "cia_penalty": [p.get("path", "") for p in propagation_pending if p.get("path")]
                or [s.get("path", "") for s in stale if s.get("path")],
                "ap31": [f"typedRatio={ap31_typed_ratio:.2f}"],
                "ap34": [f"{r.get('source', 'graph')} ({r.get('count', 0)})" for r in ap34_orphan_relations],
                "ap35": ["99_Index/graph-enriched.json"],
                "ap32": [str(u.get("predicate")) for u in ap32_unknown],
                "ap33": [f"{u.get('predicate')} -> {u.get('suggestion')}" for u in ap33_synonyms],
            },
        ),
        # El núcleo del vault por fan-in de enlaces (deuda #11). Informativo:
        # fuera de `healthProfile`, que itera familias con peso, y sin fila en
        # `PENALIZACIONES`. Ver `_nucleo_del_vault`.
        "vaultCore": nucleo,
        # AP-71, informative and without weight: what to write next, read from
        # the notes themselves instead of from folder counts.
        "conceptsWithoutPage": conceptos,
        "archivedSourcesModified": fuentes_alteradas,
        "ingestsWithoutLog": ingestas_sin_bitacora,
        "closedDecisionsRewritten": decisiones_reescritas,
        "writingAndCitations": redaccion_y_citas,
        "aiDecisionsWithoutPartyAssessment": impacto_sin_evaluacion,
        "aiRisksReviewOverdue": riesgos_ia_vencidos,
        # AP-79, informative and without weight: how far the notes go from
        # their lead to their detail, by level and by type.
        "notesDepth": profundidad,
        "stats": {
            "total": len(notas_del_vault),
            "byFolder": dict(sorted(by_folder.items())),
            # Recomendada, sin penalización: ver `_detect_no_integradas`.
            "notIntegrated": len(no_integradas),
            # Informativa, sin peso: ver `_nucleo_del_vault`.
            "vaultCore": len(nucleo["notes"]),
            # Informativas, sin peso: ver `_detect_convenciones_cn01_cn04`.
            "cn01NotKebab": len(cn01_no_kebab),
            "cn04NoTitle": len(cn04_sin_titulo),
            # Informativa, sin peso: ver `_detect_profundidad` (AP-79).
            "notesWithoutLead": len(sin_lead),
        },
        # Notas sobre las que el audit NO se pronunció, por no poder leerlas.
        # Va junto al score y no enterrado en `issues` porque no es un hallazgo
        # del vault: es el alcance de la medida. Un `healthScore` de 95 con
        # `degraded` no vacío es un 95 sobre menos vault del que dice, y quien lo
        # lea tiene derecho a saberlo antes de decidir nada (AP-37).
        # C-10 / G-10 (2026-12-13): los detectores que NO midieron nada, y
        # por que. Un `checked: 0` sin motivo es un verde que no dice nada:
        # en el sandbox (un vault de pruebas) no hay fuentes archivadas que
        # medir. La lista va en el envelope, no enterrada: quien lee el score
        # tiene derecho a saber sobre cuanto vault se calculo (AP-37).
        "detectores_sin_universo": {
            "total": len(sin_universo),
            "detectores": sin_universo,
            "motivo": ("El vault no tiene el contenido que estos detectores "
                       "miden (es un vault de pruebas, no de contenido). No es "
                       "un fallo del detector: su medicion real ocurre en un "
                       "vault de contenido."),
        },
        "degraded": degradaciones(),
        "issues": {
            "orphans": orphans,
            "notIntegrated": no_integradas,
            "cn01NotKebab": cn01_no_kebab,
            "cn04NoTitle": cn04_sin_titulo,
            # AP-04, informativo y sin peso: notas que describen en presente lo
            # que su status no da por entregado (la norma declara el hueco en su
            # `cobertura_descubierta`; este detector lo nombra desde 2026-12-12).
            "aspirationalInPresent": aspiracionales,
            "notesWithoutLead": sin_lead,
            "stale": stale,
            "stuckPatterns": stuck_patterns,
            "staleProjects": stale_projects,
            "brokenLinks": [{"norm_code": "AP-14", **e} for e in broken_links],
            "ambiguousLinks": [{"norm_code": "AP-21", **e} for e in ambiguous_links],
            "canonicalShadow": [{"norm_code": "AP-17", **e} for e in canonical_shadow],
            # Pares que una `superseded_by:` ya decidió: se publican y no pesan.
            "canonicalShadowResolved": [
                {"norm_code": "AP-17", **e} for e in canonical_shadow_resuelto
            ],
            # AP-17 por identidad declarada se informa y no pesa, como AP-02:
            # medida contra las copias de ocho consumidores dio cero, y un
            # peso no se fija sin ningún dato que lo calibre.
            "canonicalShadowIdentity": [
                {"norm_code": "AP-17", **e} for e in canonical_shadow_identidad
            ],
            "crossFolderDuplicates": [
                {"norm_code": "AP-18", **e} for e in cross_folder_dupes
            ],
            # AP-18 por cuerpo (metadatos distintos) se informa y no pesa.
            "contentCopies": [
                {"norm_code": "AP-18", **e} for e in content_copies
            ],
            # AP-02 se informa y no pesa: sin penalización en
            # vault_audit_catalog.PENALIZACIONES hasta medirla en más vaults
            # que los trece consumidores, donde dio cero tras excluir sesiones.
            "sameFolderVersions": [
                {"norm_code": "AP-02", **e} for e in same_folder_versions
            ],
            "malformedWikilinks": [
                {"norm_code": "AP-22", **e} for e in malformed_wikilinks
            ],
            "emptyIndexes": empty_indexes,
            "emptyFiles": empty_files,
        # O9: carpetas de primer nivel que no son sección. No penalizan
        # (CN-02 lo informa); lo que no puede es que su contenido se
        # audite como notas del vault.
        "carpetasFueraDeSeccion": carpetas_fuera,
            "stubsSinPlazo": stubs_sin_plazo,
            "mermaidErrors": mermaid_errors,
            "poison": poison,
            "exempted": exempted,
            "missingTags": missing_tags,
            "missingAgent": missing_agent,
            "missingType": missing_type,
            "missingStatus": missing_status,
            "missingCIA": missing_cia,
            "missingUpdated": missing_updated,
            "missingCreated": missing_created,
            "missingId": missing_id,
            "missingFrontmatter": missing_frontmatter,
            "missingContract": missing_contract,
            "graphKnowledge": {
                "ap31_typedRatio": ap31_typed_ratio,
                "ap34_orphanTypedRelations": ap34_orphan_relations,
                "ap35_siloFlags": ap35_silo_flags,
                "ap32_unknownPredicates": ap32_unknown,
                "ap33_synonymPredicates": ap33_synonyms,
            },
        },
        "norm_refs": {
            "AP-11": "Contenido vacio: fichero .md de 0 bytes o nota sin cuerpo",
            "AP-14": "Wiki-links rotos o vacios",
            "AP-16": "Missing agent attribution",
            "AP-17": "Canonical-shadow duplication",
            "AP-18": "Cross-folder content duplication",
            "AP-22": "Bracket sanity — wiki-links vacios",
            "AP-23": "Note complexity ceiling",
            "AP-24": "Bracket imbalance",
            "AP-25": "Mermaid diagram syntax errors",
            "AP-26": "Missing tags",
            "AP-27": "Missing type field",
            "AP-28": "Missing frontmatter block",
            "AP-29": "Missing status field",
            "AP-30": "Missing CIA classification fields",
            "AP-31": "Grafo sin tipos semanticos — sin predicates",
            "AP-34": "Relaciones tipadas huerfanas — endpoint inexistente",
            "AP-35": "Silos de relacion — sistemas de grafos aislados",
        },
        "summary": " · ".join(summary_parts),
    }

    # nextActions: lista prescriptiva y ejecutable de lo que el agente (o el
    # humano) debe hacer para mantener o recuperar 100/100. Cada acción tiene:
    #   - priority: high | medium | low
    #   - category: empty_section | broken_link | malformed_wikilink | orphan |
    #               stale | scaffold_present | guidance
    #   - description: qué pasa y por qué importa
    #   - command: comando CLI sugerido (si aplica) — copy-paste ready
    #   - norm: AP-XX al que aplica
    #
    # Esto convierte el audit de "diagnóstico" a "agente prescriptivo" — el
    # usuario (o un agente LLM leyendo el output) sabe exactamente qué ejecutar.
    next_actions: List[Dict[str, Any]] = []

    # O9: la carpeta ajena no es ruido: es una carpeta que el registro no
    # declara. Se informa con su pista (declararla como sección propia o
    # sacarla del vault), sin penalizacion: el veredicto de estructura
    # pesa con su propio criterio.
    for carpeta in carpetas_fuera:
        next_actions.append({
            "priority": "medium",
            "category": "carpeta_fuera_de_seccion",
            "path": carpeta["folder"],
            "description": (
                f"La carpeta {carpeta['folder']}/ no es una seccion del "
                f"estandar ni una declarada por este vault "
                f"({carpeta['files']} ficheros). Su contenido no se "
                f"audita como notas del vault."),
            "remediation_options": [
                "Declararla como seccion propia: " + comando_de_tool(
                    f"vault_section --add {carpeta['folder']} <documentacion>"
                ),
                "Sacarla del vault: muevela fuera de la raiz del vault",
            ],
            "norm": "CN-02",
        })


    # Empty sections: sugerir el comando del tool owner
    for e in empty_indexes:
        folder = e["folder"]
        next_actions.append(
            {
                "priority": "high"
                if folder in ("01_Projects", "00_System")
                else "medium",
                "category": "empty_section",
                "folder": folder,
                "description": f"{folder} no tiene notas — la sección existe pero su contenido está vacío.",
                "command": _suggest_command_for_folder(folder),
                "norm": "AP-03",
            }
        )

    # Broken links: 3 opciones
    for bl in broken_links:
        target = bl.get("link", "")
        src = bl.get("from", "")
        next_actions.append(
            {
                "priority": "high",
                "category": "broken_link",
                "from": src,
                "link": target,
                "description": f"Wiki-link [[{target}]] en `{src}` no resuelve a ninguna nota del vault.",
                "remediation_options": [
                    "Crear la nota destino: `"
                    + comando_de_tool(f'vault_write --folder "<carpeta>" --title "{target}" --content "..."')
                    + "`",
                    f"Editar `{src}` y corregir el link a una nota que sí exista.",
                    f"Eliminar el link de `{src}` si ya no aplica.",
                ],
                "norm": "AP-14",
            }
        )

    # Malformed wikilinks (AP-22 + AP-24)
    for ml in malformed_wikilinks:
        kinds = ml.get("kinds", [])
        auto_fixable = ml.get("auto_fixable", False)
        norm = ml.get("norm_code", "AP-22")
        path = ml.get("from", ml.get("path", ""))
        if auto_fixable:
            # `--path` y comillas: la ruta como posicional no existe y argparse
            # rechazaba la receta entera (AP-44: medido ejecutándola).
            cmd = comando_de_tool(f'vault_fix_brackets --apply --path "{path}"')
            desc_kind = ", ".join(kinds)
            next_actions.append(
                {
                    "priority": "medium",
                    "category": "malformed_wikilink",
                    "from": path,
                    "kinds": kinds,
                    "description": (
                        f"Brackets auto-arreglables ({desc_kind}) en `{path}`. "
                        "Ejecutar fix sin riesgo."
                    ),
                    "command": cmd,
                    "norm": norm,
                }
            )
        else:
            snippet = ""
            if ml.get("snippets"):
                s = ml["snippets"][0]
                snippet = f" Línea {s['line']}: `{s['text']}`."
            next_actions.append(
                {
                    "priority": "high",
                    "category": "malformed_wikilink",
                    "from": path,
                    "kinds": kinds,
                    "description": (
                        f"Brackets imbalanceados ({', '.join(kinds)}) en `{path}`."
                        f"{snippet} Revisar manualmente — fix automático NO seguro."
                    ),
                    "command": f"Revisar `{path}` y corregir `[[` / `]]` huérfanos.",
                    "norm": norm,
                }
            )

    # Orphans: notas sin backlinks. La norma la declara `PENALIZACIONES` —las
    # huérfanas son métrica sin norma—; hasta v41.0 aquí se citaba AP-13, que es
    # de timestamps. Y la receta no ofrece `type: reference` como salida:
    # `_detect_orphans` no mira el tipo, así que no sacaba a nadie de la lista.
    norma_huerfanas = next(p["norma"] for p in PENALIZACIONES if p["id"] == "orphans")
    for orph in orphans:
        next_actions.append(
            {
                "priority": "low",
                "category": "orphan",
                "path": orph.get("path", ""),
                "description": f"Nota `{orph.get('path', '')}` no tiene wiki-links entrantes — está huérfana.",
                "command": "Añadir un wiki-link a esta nota desde otra nota del vault que trate el mismo tema.",
                "norm": norma_huerfanas,
            }
        )

    # Deleted nodes: detectar nodos eliminados que tenían inbound links
    graph_file = _raiz() / "99_Index" / "graph.json"
    if graph_file.exists():
        try:
            graph_data = json.loads(graph_file.read_text(encoding="utf-8"))

            for edge in graph_data.get("edges", []):
                if edge.get("to") == "__deleted__":
                    original_path = edge.get("from")
                    next_actions.append(
                        {
                            "priority": "high",
                            "category": "deleted_node",
                            "path": original_path,
                            "description": f"Nodo `{original_path}` fue eliminado pero tenía inbound links — hay enlaces huérfanos.",
                            "remediation_options": [
                                "Restaurar la nota desde backup.",
                                "Crear una nota vacía con el mismo nombre.",
                                f"Ejecutar `{comando_de_tool('vault_graph')}` para limpiar el grafo.",
                            ],
                            # Los entrantes que quedan no resuelven: AP-14. Hasta
                            # v41.2 citaba AP-15, que es material ajeno en la raíz.
                            "norm": "AP-14",
                        }
                    )
        except (FileNotFoundError, json.JSONDecodeError, UnicodeDecodeError, OSError):  # silencio: default
            pass

    # Moved nodes: detectar notas reubicadas. El change log es el único
    # registro de un movimiento desde bigo-inmutabilidad (S8 b): su dueño lee
    # el `move-log.json` congelado (de Grafo, que no se importa aquí: se nombra
    # el fichero, como antes) y después las filas `moved` del log.
    try:
        move_data = _repo().leer_movimientos(_system_dir() / "move-log.json")
        for move in move_data[-5:]:
            # Flow QA 2026-11-17 (QA-FL-08): the last five moves were
            # echoed forever, also after `vault_graph` had done what the
            # action asks. A graph written after the move already has it.
            if _grafo_posterior_a(move.get("timestamp")):
                continue
            next_actions.append(
                {
                    "priority": "low",
                    "category": "moved_node",
                    "from": move.get("from", ""),
                    "to": move.get("to", ""),
                    "description": f"Nota movida de `{move.get('from', '')}` a `{move.get('to', '')}`.",
                    "command": f"Ejecutar `{comando_de_tool('vault_graph')}` para actualizar el grafo.",
                    # El grafo es un artefacto derivado que puede haber quedado
                    # atrás: AP-47. Hasta v41.2 citaba AP-16 (campo `agent`).
                    "norm": "AP-47",
                }
            )
    except (FileNotFoundError, json.JSONDecodeError, UnicodeDecodeError, OSError, TypeError):  # silencio: default
        pass

    # AP-25: Mermaid diagram errors - suggest running mermaid check with fix
    if mermaid_errors:
        next_actions.append(
            {
                "priority": "high",
                "category": "mermaid_errors",
                "description": f"{len(mermaid_errors)} errores de sintaxis en diagramas Mermaid",
                "command": comando_de_tool("vault_mermaid_check --fix"),
                "norm": "AP-25",
            }
        )

    # AP-16: Missing agent attribution - suggest adding agent field
    if missing_agent:
        agent_paths = [m["path"] for m in missing_agent[:5]]
        next_actions.append(
            {
                "priority": "medium",
                "category": "missing_agent",
                "description": f"{len(missing_agent)} notas sin campo 'agent' en frontmatter. Primeras: {agent_paths}",
                "command": "Agregar el campo `agent` al frontmatter de cada nota "
                           "faltante (VAULT_AGENT o el agente que corresponda)",
                "norm": "AP-16",
            }
        )

    # AP-26: Missing tags — one action per note, on the note itself. Flow QA
    # 2026-11-17 (QA-FL-09): the recipe was `vault_write --folder --title`,
    # which wrote a second note next to the untagged one (the file name comes
    # from the title, not from the existing path) with a hard-coded
    # `--tags ans`. No tool edits `tags:` in place: `vault_tags --suggest`
    # proposes the canonical tags for that path and the frontmatter is edited.
    for nota_sin_tags in missing_tags[:5]:
        ruta = nota_sin_tags["path"]
        next_actions.append(
            {
                "priority": "high",
                "category": "missing_tags",
                "path": ruta,
                "description": (
                    f"`{ruta}` es una nota de contenido sin tags "
                    f"({len(missing_tags)} en total). Añadir en su frontmatter los "
                    "tags que propone el comando; no se crea otra nota."),
                "command": comando_de_tool(f'vault_tags --suggest "{ruta}"'),
                "norm": "AP-26",
            }
        )

    # AP-35: Relationship silos — suggest running vault_graph --typed
    if ap35_silo_flags.get("graph_enriched_stale", False):
        next_actions.append(
            {
                "priority": "high",
                "category": "graph_silos",
                "description": (
                    f"El grafo enriquecido esta ausente o desactualizado ({ap35_silo_flags.get('graph_enriched_hours_old', '?')}h). "
                    "Las relaciones semanticas de entity y code no estan integradas en el grafo de conocimiento (AP-35)."
                ),
                "command": comando_de_tool("vault_graph --typed"),
                "norm": "AP-35",
            }
        )

    # AP-34: Orphan typed relations — unresolved endpoints
    if ap34_orphan_relations:
        for rel in ap34_orphan_relations:
            next_actions.append(
                {
                    "priority": "medium",
                    "category": "orphan_typed_relations",
                    "description": f"{rel['count']} {rel['source']} relations tienen endpoints no resueltos (AP-34).",
                    "command": "Verificar que las entidades/modulos referenciados existen como notas en el vault. Ejecutar vault_search para confirmar.",
                    "norm": "AP-34",
                }
            )

    # AP-31: Untyped graph. While a relation source is newer than the typed
    # graph, the step is the typed pass; once it merged them all, repeating it
    # adds nothing (flow QA 2026-11-17, QA-FL-08) and the step is to declare
    # relations: between code files, or between entities.
    if ap31_typed_ratio < 0.1 and ap31_penalty > 0:
        if not ap31_typed_pass_current:
            paso = ("Ejecutar vault_graph --typed para enriquecer el grafo con "
                    "relaciones semanticas (AP-31).")
            comando = comando_de_tool("vault_graph --typed")
        elif (ap35_silo_flags or {}).get("code_index_exists"):
            paso = ("El grafo tipado ya incluye todas las relaciones declaradas: "
                    "declarar relaciones entre ficheros de codigo y regenerarlo (AP-31).")
            comando = comando_de_tool(
                "vault_code_relation --project <project> "
                "--from_file <path> --to_file <path> --relation_type <type>"
            )
        else:
            paso = ("El grafo tipado ya incluye todas las relaciones declaradas: "
                    "declarar relaciones entre entidades y regenerarlo (AP-31).")
            comando = comando_de_tool(
                "vault_relation_add --project <project> "
                "--from <entity> --to <entity> --relation_type <type>"
            )
        next_actions.append(
            {
                "priority": "medium",
                "category": "untyped_graph",
                "description": (
                    f"Solo {ap31_typed_ratio * 100:.1f}% de las aristas tienen predicate. "
                    + paso
                ),
                "command": comando,
                "norm": "AP-31",
            }
        )

    # Guidance cuando score == 100: qué documentar primero (siguiente paso)
    if score >= 100:
        # Detectar secciones que aún tienen solo el primer scaffold
        # para sugerir reemplazo por contenido real
        scaffold_reminders = _detect_scaffold_only_sections(notas_del_vault)
        for sec in scaffold_reminders:
            next_actions.append(
                {
                    "priority": "high",
                    "category": "scaffold_present",
                    "folder": sec,
                    "description": f"{sec} solo tiene el primer scaffold — listo para reemplazar con contenido real.",
                    "command": _suggest_command_for_folder(sec),
                    "norm": "CN-01",
                }
            )
        if not next_actions:
            # Vault is at 100/100 and fully populated — provide a roadmap
            next_actions.extend(_get_roadmap_for_populated_vault(notas_del_vault))

    # AP-71: the concepts the vault keeps mentioning without a page, after the
    # roadmap so they never hide it. Capped: a list of fifty pages to write is
    # not an action, it is a backlog, and the full list is in
    # `conceptsWithoutPage`.
    next_actions.extend(_acciones_de_conceptos(conceptos))

    # AP-79: the notes a reader without context cannot follow, capped like
    # AP-71's; the full list is in `issues.notesWithoutLead`.
    next_actions.extend(_acciones_de_profundidad(sin_lead))

    # Garantía de cierre 100 %: cualquier penalización activa que no haya
    # generado aún una acción específica en `nextActions` (ej. missing_type,
    # missing_status, missing_cia, missing_id, missing_created, missing_updated,
    # missing_frontmatter, ambiguous_links, canonical_shadow, cross_folder_dupes,
    # stale, stuck_patterns, stale_projects, cia_penalty) agrega su acción
    # ejecutable desde `toReach100["blockers"]` para que el rating < 100 nunca
    # quede sin explicación accionable.
    _MAPA_CATEGORIA_ACCION = {
        "empty_indexes": "empty_section",
        "broken_links": "broken_link",
        "orphans": "orphan",
        "mermaid_errors": "mermaid_errors",
        "missing_agent": "missing_agent",
        "missing_tags": "missing_tags",
        "ap35": "graph_silos",
        "ap34": "orphan_typed_relations",
        "ap31": "untyped_graph",
        "ap22": "malformed_wikilink",
        "ap24": "malformed_wikilink",
    }
    categorias_presentes = {a.get("category") for a in next_actions}
    for blocker in result["toReach100"]["blockers"]:
        cat_existente = _MAPA_CATEGORIA_ACCION.get(blocker["id"], blocker["id"])
        if cat_existente in categorias_presentes:
            continue
        muestras = f" Ejemplos: {blocker['sample_items'][:3]}." if blocker["sample_items"] else ""
        next_actions.append({
            "priority": "high" if blocker["score_points_lost"] >= 5 else "medium",
            "category": blocker["id"],
            "points_to_recover": blocker["score_points_lost"],
            "index_points_gain": blocker["index_points_gain"],
            "description": (
                f"{blocker['reason']} ({blocker['count']} elem., -{blocker['score_points_lost']} pts "
                f"en healthScore, +{blocker['index_points_gain']} pts estimados en healthIndex).{muestras}"
            ),
            "command": blocker["remediation"],
            "norm": blocker.get("norm_code") or "HEALTH",
        })
        categorias_presentes.add(blocker["id"])

    if next_actions:
        result["nextActions"] = next_actions
        result["nextActionsCount"] = len(next_actions)

    if dq_health is not None:
        result["dqHealth"] = dq_health

    if propagation_pending:
        result["propagationPending"] = propagation_pending

    tag_health = _read_tag_health()

    if tag_health is not None:
        result["tagHealth"] = tag_health

    if refresh_dq:
        # Karpathy's log: the lint pass is an operation. Only the run that is
        # allowed to write in the vault (`--refresh-dq`, the one that refreshes
        # quality-index.json) leaves its `linted` row; the plain audit stays
        # read-only. Through the port: gobernanza does not import autoria.
        from vault.kernel.entorno import agente_por_defecto
        from vault.runtime import anotar_operacion

        result.update(anotar_operacion(
            "linted", project or ".",
            f"vault_audit --refresh-dq: healthIndex {result.get('healthIndex')}, "
            f"{len(conceptos)} concepto(s) sin página (AP-71)",
            agente_por_defecto()))

    return result


def _audit_external_path(path: Path) -> Dict[str, Any]:
    """Audit .md files in an external directory path (not the vault)."""

    md_files = list(path.rglob("*.md"))

    total = len(md_files)

    no_frontmatter = []

    empty_files = []

    no_title = []

    for md_file in md_files:
        content = _leer_nota(md_file)
        if content is None:
            continue

        if len(content) < 100:
            empty_files.append(str(md_file))

        if not content.startswith("---"):
            no_frontmatter.append(str(md_file))

            no_title.append(str(md_file))

            continue

        bloque, cuerpo = separar_frontmatter(content)

        if bloque is None:
            no_frontmatter.append(str(md_file))

            no_title.append(str(md_file))

            continue

        # AP-44 (deuda #5): el título lo lee el kernel; por líneas, un `>-`
        # contaba como título y una línea `title:` dentro de un bloque no.
        titulo = cargar_bloque_tolerante(bloque, texto=True)[0].get("title")
        has_title = isinstance(titulo, str) and bool(titulo.strip())

        # also check for a # heading — en el cuerpo: hasta 2026-10-08 se leía
        # `parts[2]`, que dejó de existir al migrar `split("---")`, y una nota
        # sin `title:` hacía caer la auditoría entera con NameError.

        if not has_title:
            if _RE_VAULT_AUDIT_4.search(cuerpo):
                has_title = True

        if not has_title:
            no_title.append(str(md_file))

    return {
        "ok": True,
        "mode": "external_path",
        "path": str(path),
        "total": total,
        "noFrontmatter": no_frontmatter,
        "emptyFiles": empty_files,
        "noTitle": no_title,
        "summary": f"{total} files · {len(no_frontmatter)} without frontmatter · {len(empty_files)} empty · {len(no_title)} without title",
    }


#: Section that holds assessment records (owner: this tool, `19_Audits/runs`).
_SECCION_EVALUACIONES = "19_Audits"


def informe_procesos_iso() -> Dict[str, Any]:
    """Read-only report: 12207 process map, 20000 and 90003 clause maps, capability.

    ISO/IEC 33020 capability levels come from assessment records in
    `19_Audits/` that declare `process_capability: {<12207 process>: <0-5>}`
    (written with `vault_write --folder 19_Audits/runs --meta ...`). The latest
    record per process wins, by `assessed_at` and then path. A record whose
    value does not validate is listed with its problems and contributes
    nothing. The assessment itself is made by competent assessors (ISO/IEC
    33002); this only records and validates what they concluded. Writes nothing.
    """
    from vault.kernel.normativa import procesos_iso as pi

    raiz = _raiz()
    seccion = raiz / _SECCION_EVALUACIONES
    capacidad: Dict[str, Dict[str, Any]] = {}
    invalidas: List[Dict[str, Any]] = []
    registros = 0
    notas = sorted(seccion.rglob("*.md")) if seccion.is_dir() else []
    for nota in notas:
        partida = _leer_nota_partida(nota)
        if partida is None or pi.CAMPO_CAPACIDAD not in partida[0]:
            continue
        fm = partida[0]
        rel = nota.relative_to(raiz).as_posix()
        problemas = pi.validar_capacidad(fm[pi.CAMPO_CAPACIDAD])
        if problemas:
            invalidas.append({"path": rel, "problemas": problemas})
            continue
        registros += 1
        orden = (str(fm.get("assessed_at") or ""), rel)
        for proceso, nivel in fm[pi.CAMPO_CAPACIDAD].items():
            previo = capacidad.get(str(proceso))
            if previo and previo["_orden"] > orden:
                continue
            capacidad[str(proceso)] = {
                "nivel": nivel,
                "nombre": pi.nombre_de_nivel(nivel),
                "fuente": rel,
                **{c: str(fm[c]) for c in pi.CAMPOS_EVALUACION if fm.get(c) is not None},
                "_orden": orden,
            }
    for registro in capacidad.values():
        registro.pop("_orden")
    datos = pi.informe(capacidad)
    p = datos["procesos_12207"]
    return {
        "ok": True,
        "mode": "procesos_iso",
        **datos,
        "evaluaciones": registros,
        "evaluaciones_invalidas": invalidas,
        # C-10 / G-11 (2026-12-13): el nivel de capacidad (ISO/IEC 33020) es
        # un DATO DECLARADO, no uno que la tool deduzca: se declara por proceso
        # y se publica. Hoy no hay ninguna declaracion, y el envelope lo dice
        # en vez de dejar que `niveles_capacidad` prometa una capacidad que
        # nadie ha declarado.
        "capacidad": {
            "estado": ("sin declaraciones" if not registros else "declarada"),
            "evaluaciones": registros,
            "quien_declara": ("el propietario del proceso (ISO/IEC 33020 es "
                               "organativo: no lo deduce una tool)"),
            "por_que": ("Publicar los seis niveles sin ninguna declaracion "
                        "promete una medida que no existe: el cero de "
                        "evaluaciones es falta de dato, no un fallo."),
        },
        "summary": (
            f"12207: {p['con_registro']}/{p['total']} procesos con registro, "
            f"{p['evaluados']} con nivel de capacidad · 20000: "
            f"{datos['servicio_20000']['con_registro']}/{datos['servicio_20000']['total']} · "
            f"90003: {datos['clausulas_90003']['con_registro']}/{datos['clausulas_90003']['total']} · "
            f"{len(invalidas)} evaluaciones inválidas"
        ),
    }


def main():
    parser = argparse.ArgumentParser(
        description="Vault Audit -- blueprint: vault-obsidian-architecture.md",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""

Ejemplos:

  python vault_audit.py

  python vault_audit.py --project "mi-proyecto"

  python vault_audit.py --path "/ruta/a/mi-api/docs"

  python vault_audit.py --project "ans" --path "src/docs"

  python vault_audit.py --procesos-iso



Notas:

  - Sin --path audita el vault interno

  - Con --path audita una ruta externa al vault (reporta frontmatter, vacios, sin titulo)

""",
        allow_abbrev=False,
    )

    parser.add_argument("--project", type=proyecto_registrado("vault_audit"), help="Optional project slug to filter audit scope")

    parser.add_argument(
        "--path", help="External directory path to audit instead of vault"
    )

    parser.add_argument(
        "--refresh-dq",
        action="store_true",
        help="Refresh quality-index.json if stale and include dqHealth in output; this write-allowed run also logs one `linted` row in the change log",
    )

    parser.add_argument(
        "--procesos-iso",
        action="store_true",
        help="Read-only report: ISO/IEC/IEEE 12207 processes, ISO/IEC 20000-1 and 90003 "
             "clauses with the tool that records each (or the declared gap), and the "
             "ISO/IEC 33020 capability level per process from 19_Audits assessment records",
    )

    args = parser.parse_args()

    if args.procesos_iso:
        otras = [f for f, v in (("--project", args.project), ("--path", args.path),
                                ("--refresh-dq", args.refresh_dq)) if v]
        if otras:
            print(json.dumps(emit_error(
                "vault_audit", "CONFLICTING_ARGS",
                f"--procesos-iso es un informe de todo el vault y no se combina con {', '.join(otras)}",
            ), ensure_ascii=False))
            return 1
        print(json.dumps(informe_procesos_iso(), indent=2, ensure_ascii=False))
        return 0

    if args.path:
        ext_path = Path(args.path)

        if not ext_path.exists():
            print(json.dumps(emit_error("vault_audit", "FILE_NOT_FOUND", f"Path not found: {args.path}"), ensure_ascii=False))

            return 1

        result = _audit_external_path(ext_path)

    else:
        result = vault_audit(args.project, refresh_dq=args.refresh_dq)

    print(json.dumps(result, indent=2, ensure_ascii=False))

    return 0 if result.get("ok") else 1


if __name__ == "__main__":
    sys.exit(wrap_main(main, "vault_audit", timeout=presupuesto_de_vault()))
