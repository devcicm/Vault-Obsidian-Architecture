#!/usr/bin/env python3
"""
vault_quality_check.py — Data Quality (DQ) scorer for vault notes.

Evaluates each note on 9 dimensions (8 fundamentals + 1 supplementary) and writes
00_System/quality-index.json. Uses file_lock coordination: if the index is locked
by another instance, reports dq_status: "update_in_progress" and uses cached score.

8 Fundamentals (data-fundamentals.md):
  F1 integrity       — frontmatter parseable + structural fields present (id, title, createdAt)
  F2 consistency     — outgoing wiki-links resolve; type matches folder section
  F3 completeness    — updatedAt present + body has ≥3 content lines
  F4 accuracy        — type↔folder alignment; path field matches actual path
  F5 validity        — CIA/status/type values within allowed sets
  F6 timeliness      — updatedAt within threshold (15d high/critical, 30d default) or evergreen
  F7 authenticity    — agent field present in frontmatter (AP-16)
  F8 non_repudiation — at least one change-log entry references this note

Supplementary:
  uniqueness         — not in AP-17 title-similar pair, not in AP-18 content-duplicate

Score per dimension: 0.0–1.0. Global = unweighted mean.

CIA-weighted thresholds:
  cia_integrity critical|high → timeliness threshold = 15 days
  medium|low (default)        → timeliness threshold = 30 days

Usage:
    python vault_quality_check.py                         # score all vault notes
    python vault_quality_check.py --path "01_Projects"    # scope to folder
    python vault_quality_check.py --min-score 0.7         # report notes below threshold
    python vault_quality_check.py --integrity high        # filter by CIA integrity
    python vault_quality_check.py --check                 # show index without writing
"""

import argparse
import hashlib
import json
import re
import sys
from collections import defaultdict
from datetime import datetime, timezone
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

from vault_errors import presupuesto_de_vault, wrap_main
from vault_lib import (cargar_bloque_tolerante, indice_de_destinos, read_frontmatter,
                       resolver_destino_wikilink, separar_frontmatter, utcnow)
from vault_io import SNAPSHOT_DIRS, atomic_write_json, file_lock, is_snapshot_path, write_report


# F4 exactitud: qué tipos pertenecen a cada sección lo declara el registro.
# El mapa que había aquí tenía un solo tipo esperado por sección y era una de
# las tres copias que se contradecían entre sí. Ver `vault_registry.SECTION_TYPES`
# para por qué el modelo singular no era ampliable, solo sustituible.
from vault_contrato_nota import clase_de_nota
from vault_registry import SCAFFOLD_TYPE, SECTION_TYPES, type_misfiled_in
from vault_fundamentals_catalog import cia_valores
from vault_norms_catalog import STATUS_VOCAB, normalize_status
# El vocabulario se declara una vez y se consume, no se copia. Ver
# `vault_vocabulario.py` para el registro y su contexto dueño.
from vault_vocabulario import opciones as _opciones

# AP-57: las instantáneas las nombra vault_io; `10_Migrated` es de la calidad.
SKIP_FOLDERS = {"10_Migrated", *SNAPSHOT_DIRS}

TIMELINESS_DEFAULT_DAYS = 30
TIMELINESS_HIGH_DAYS = 15

# ── Vocabularios: se derivan, no se copian (AP-44) ────────────────────────────
# Estos cinco conjuntos estaban escritos a mano aquí, y la puntuación de calidad
# —que es salida publicada— se calculaba contra ellos. El resultado es que la
# tool penalizaba por «valor desconocido» valores que el propio estándar
# declara canónicos: `implemented`, `stub`, `verified`, `template` en `status`;
# `infrastructure`, `antipattern`, `error`, `project-overview` en `type`.
# Diecinueve notas del sandbox perdían puntos por escribir exactamente lo que
# el registro manda escribir. Es AP-44 en su forma literal: la tool medía con
# su criterio en vez del criterio de quien produce el dato.
CIA_INTEGRITY_VALUES = cia_valores("cia_integrity")
CIA_AVAILABILITY_VALUES = cia_valores("cia_availability")
CIA_SENSITIVITY_VALUES = cia_valores("cia_sensitivity")

#: Valores que ningún registro declara pero que existen en vaults reales
#: anteriores al vocabulario canónico. No-derogación: seguir aceptándolos es la
#: diferencia entre medir la calidad de un vault heredado y castigarlo por ser
#: heredado. `vault_norms --audit` sí los señala; esta tool solo puntúa.
STATUS_HEREDADOS = frozenset(
    {
        "active", "review", "done", "blocked", "pending",
        "en_progreso", "en_desarrollo", "in_progress",
        "completado", "completed", "cancelado", "cancelled",
    }
)
TYPES_HEREDADOS = frozenset({"infra", "migration", "note"})

#: `_score_validity` normaliza `-` a `_` antes de mirar, así que el vocabulario
#: canónico entra por las dos grafías (`in-progress` / `in_progress`).
STATUS_VALUES = (
    {s.replace("-", "_") for s in STATUS_VOCAB} | STATUS_HEREDADOS
)
#: `SCAFFOLD_TYPE` no pertenece a ninguna sección —lo escribe `vault_init` en
#: las 18— así que no sale de `SECTION_TYPES`. Sin él, las 17 notas andamio que
#: el propio init crea para que el vault arranque en 100/100 perdían un cuarto
#: de punto de validez cada una: la tool reprobaba el estado inicial que otra
#: tool del mismo estándar acababa de producir.
TYPE_VALUES = (
    {t for tipos in SECTION_TYPES.values() for t in tipos}
    | {SCAFFOLD_TYPE}
    | TYPES_HEREDADOS
)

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

from vault.gobernanza.repositorio import RepositorioGobernanza  # noqa: E402
from vault.kernel.escritura import escribir_json_si_cambia  # noqa: E402
from vault.kernel import construir  # noqa: E402
# AP-57: el nombre de índice lo decide su dueño; sin copia de respaldo, que
# era la segunda declaración que envejece en silencio.
from vault.kernel.indices_structural import RESERVED_INDEX_NAMES as STRUCTURAL_NAMES  # noqa: E402

_RE_VAULT_QUALITY_CHECK_1 = re.compile('\\[\\[((?:[^\\[\\]]|\\[(?!\\[))+)\\]\\]')


def _raiz() -> Path:
    """La raiz del vault, resuelta al usarse."""
    return _repo().raiz


def _repo(root=None) -> RepositorioGobernanza:
    """Resuelve el vault al usarse, no al importarse (AP-49)."""
    return RepositorioGobernanza(construir(root))


def _system_dir() -> Path:
    return _repo().dir_sistema


def _quality_index() -> Path:
    return _repo().indice_calidad


def _change_log_json() -> Path:
    return _repo().bitacora_cambios


def _is_skipped(path: Path) -> bool:
    # Segmento a segmento: un `in` sobre la cadena saltaba `como-usar-vault-backups.md`.
    return any(p in SKIP_FOLDERS for p in path.relative_to(_raiz()).parts)


def _is_structural(path: Path) -> bool:
    return path.name.lower() in STRUCTURAL_NAMES


def _get_content_notes(scope: Optional[str] = None) -> List[Path]:
    notes = []
    for n in _raiz().rglob("*.md"):
        if _is_skipped(n) or n.name.startswith("_") or _is_structural(n):
            continue
        rel = str(n.relative_to(_raiz())).replace("\\", "/")
        # AP-57: lo que una tool regenera no es una nota que puntuar. Lo decide
        # el dueño de la clase, como en vault_audit; `change-log.md` salía con
        # integridad 0 en todo vault recién creado.
        if clase_de_nota(rel, _raiz()) == "derivada":
            continue
        if scope:
            if not rel.startswith(scope.rstrip("/")):
                continue
        notes.append(n)
    return notes


def _get_all_notes() -> List[Path]:
    return [
        n
        for n in _raiz().rglob("*.md")
        if not _is_skipped(n)
    ]


def _read_frontmatter_raw(path: Path) -> Tuple[Dict[str, str], str]:
    """Returns (frontmatter_dict, body_text).

    AP-51: un fallo de lectura se propaga. `({}, "")` puntuaba la nota ilegible
    como una nota vacía sin frontmatter; quien la itera decide qué hacer.
    """
    content = path.read_text(encoding="utf-8", errors="ignore")
    bloque, cuerpo = separar_frontmatter(content)
    if bloque is None:
        return {}, content
    # AP-44 (deuda #5): los campos los lee el kernel —YAML, y por líneas solo
    # si YAML lo rechaza—. Leído aquí por líneas, una lista de tags en bloque
    # salía vacía y un `title: >-` salía como `>-`. Los puntuadores esperan
    # texto, así que una lista se une y un mapa se resume.
    campos, _degradado = cargar_bloque_tolerante(bloque, texto=True)
    fm: Dict[str, str] = {
        str(k): (", ".join(str(x) for x in v) if isinstance(v, list)
                 else json.dumps(v, ensure_ascii=False) if isinstance(v, dict)
                 else str(v))
        for k, v in campos.items()
    }
    return fm, cuerpo


def _parse_date(val: str) -> Optional[datetime]:
    for fmt in ("%Y-%m-%dT%H:%M:%S.%f", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d"):
        try:
            return datetime.strptime(val[:19], fmt[: len(val[:19])])
        except ValueError:  # silencio: default
            continue
    try:
        return datetime.fromisoformat(val[:19])
    except Exception:  # silencio: default
        return None


def _extract_wiki_links(content: str) -> List[str]:
    clean = re.sub(r"```[\s\S]*?```", "", content)
    clean = re.sub(r"`[^`]+`", "", clean)
    links = []
    for m in _RE_VAULT_QUALITY_CHECK_1.finditer(clean):
        link = m.group(1).strip()
        if "|" in link:
            link = link.split("|")[0].strip()
        if link.startswith("http") or link.startswith("#"):
            continue
        if any(link.lower().startswith(ph) for ph in PLACEHOLDER_PATTERNS):
            continue
        links.append(link)
    return links


def _build_all_stems() -> Set[str]:
    """Todo destino que resuelve en el vault, con el criterio de Obsidian.

    AP-44/AP-57: lo decide el dueño, `vault_lib.indice_de_destinos` —sufijos
    de ruta y `aliases:`, nunca `title:`—. Un conjunto de stems propio dejaba
    roto todo enlace con carpeta (`[[99_Index/index]]`) y, por `normalize_stem`,
    daba por resuelto `[[Mi Nota]]` contra `mi-nota.md`, que Obsidian pinta roto.
    """
    raiz = _raiz()
    relativas, aliases = [], []
    for n in raiz.rglob("*.md"):
        # AP-57: las instantáneas las nombra vault_io, no este módulo.
        if is_snapshot_path(n.relative_to(raiz)):
            continue
        relativas.append(n.relative_to(raiz))
        raw = (read_frontmatter(n) or {}).get("aliases") or []
        aliases.extend([raw] if isinstance(raw, str) else raw)
    return indice_de_destinos(relativas, aliases)


# ── Dimension scorers ──────────────────────────────────────────────────────────


def _score_completeness(fm: Dict[str, str], body: str) -> Tuple[float, List[str]]:
    required = ["id", "title", "createdAt", "updatedAt"]
    present = [f for f in required if fm.get(f, "").strip()]
    missing = [f for f in required if f not in present]
    field_score = len(present) / len(required)

    body_lines = [l for l in body.splitlines() if l.strip()]
    content_score = (
        1.0 if len(body_lines) >= 3 else (0.5 if len(body_lines) >= 1 else 0.0)
    )

    score = round(field_score * 0.75 + content_score * 0.25, 3)
    issues = []
    if missing:
        issues.append(f"completeness: missing fields {missing}")
    if len(body_lines) < 3:
        issues.append(
            f"completeness: body has only {len(body_lines)} content line(s), expected ≥3"
        )
    return score, issues


def _score_validity(fm: Dict[str, str]) -> Tuple[float, List[str]]:
    errors: List[str] = []
    if "cia_integrity" in fm:
        v = fm["cia_integrity"].lower()
        if v not in CIA_INTEGRITY_VALUES:
            errors.append(f"validity: cia_integrity '{v}' invalid")
    if "cia_availability" in fm:
        v = fm["cia_availability"].lower()
        if v not in CIA_AVAILABILITY_VALUES:
            errors.append(f"validity: cia_availability '{v}' invalid")
    if "cia_sensitivity" in fm:
        v = fm["cia_sensitivity"].lower()
        if v not in CIA_SENSITIVITY_VALUES:
            errors.append(f"validity: cia_sensitivity '{v}' invalid")
    if "status" in fm:
        v = fm["status"].lower().replace("-", "_")
        # Lo que el dueño normaliza (sinónimo, calificador) es válido: tiene
        # significado, y la lista de heredados no puede ser una segunda tabla de
        # sinónimos que penalice `accepted` (AP-57). Validez no es CN-03: el
        # runtime audit sigue marcando `accepted` por no estar escrito en
        # STATUS_VOCAB, que es otra pregunta. Los heredados que el dueño no
        # decide siguen tolerados (no-derogación).
        if v not in STATUS_VALUES and normalize_status(fm["status"])[0] is None:
            errors.append(f"validity: status '{fm['status']}' not in known values")
    if "type" in fm:
        v = fm["type"].lower()
        if v not in TYPE_VALUES:
            errors.append(f"validity: type '{fm['type']}' not in known values")
    score = max(0.0, round(1.0 - len(errors) * 0.25, 3))
    return score, errors


def _score_timeliness(fm: Dict[str, str], path: Path) -> Tuple[float, List[str]]:
    if fm.get("evergreen", "").lower() in ("true", "yes", "1"):
        return 1.0, []

    integrity = fm.get("cia_integrity", "medium").lower()
    threshold = (
        TIMELINESS_HIGH_DAYS
        if integrity in ("critical", "high")
        else TIMELINESS_DEFAULT_DAYS
    )

    updated_str = (
        fm.get("updatedAt") or fm.get("updated_at") or fm.get("createdAt") or ""
    )
    dt = _parse_date(updated_str) if updated_str else None
    if dt is None:
        try:
            dt = datetime.fromtimestamp(path.stat().st_mtime)
        except Exception:
            return 0.5, ["timeliness: could not determine last updated date"]

    days = (datetime.now(timezone.utc).replace(tzinfo=None) - dt).days
    if days <= threshold:
        return 1.0, []

    days_over = days - threshold
    score = max(0.0, round(1.0 - days_over / 365.0, 3))
    return score, [f"timeliness: {days} days since update (threshold: {threshold}d)"]


def _score_consistency(
    body: str, all_stems: Set[str], desde: Optional[Path] = None
) -> Tuple[float, List[str]]:
    links = _extract_wiki_links(body)
    if not links:
        return 1.0, []
    broken = [lnk for lnk in links
              if resolver_destino_wikilink(lnk, desde) not in all_stems]
    score = round(1.0 - len(broken) / len(links), 3)
    issues = [f"consistency: broken link [[{lnk}]]" for lnk in broken]
    return score, issues


def _score_uniqueness(
    path: Path,
    ap17_paths: Set[str],
    ap18_paths: Set[str],
) -> Tuple[float, List[str]]:
    rel = str(path.relative_to(_raiz())).replace("\\", "/")
    issues: List[str] = []
    score = 1.0
    if rel in ap18_paths:
        score = 0.0
        issues.append("uniqueness: content-identical to another note (AP-18)")
    elif rel in ap17_paths:
        score = 0.5
        issues.append("uniqueness: title-similar to another note (AP-17)")
    return score, issues


# ── Fundamentals (F1, F4, F7, F8) scorers ────────────────────────────────────


def _score_integrity(
    fm: Dict[str, str], frontmatter_parsed: bool
) -> Tuple[float, List[str]]:
    """F1 INTEGRIDAD — frontmatter parseable + structural minimum fields."""
    issues = []
    if not frontmatter_parsed:
        return 0.0, ["integrity: frontmatter missing or unparseable"]
    structural = ["id", "title", "createdAt"]
    present = [f for f in structural if fm.get(f, "").strip()]
    missing = [f for f in structural if f not in present]
    if missing:
        issues.append(f"integrity: missing structural fields {missing}")
    score = round(len(present) / len(structural), 3)
    return score, issues


def _score_accuracy(rel_path: str, fm: Dict[str, str]) -> Tuple[float, List[str]]:
    """F4 EXACTITUD — type↔folder alignment; declared path matches actual."""
    issues = []
    folder = rel_path.split("/")[0] if "/" in rel_path else ""
    actual_type = str(fm.get("type", "")).lower()

    score = 1.0
    deberia = type_misfiled_in(folder, actual_type)
    if deberia:
        issues.append(
            f"accuracy: type='{actual_type}' es canónico de {' o '.join(deberia)}, "
            f"no de '{folder}' — nota archivada en la sección equivocada"
        )
        score -= 0.5

    declared_path = fm.get("path", "").replace("\\", "/")
    if declared_path and declared_path != rel_path:
        issues.append(
            f"accuracy: path field='{declared_path}' differs from actual path='{rel_path}'"
        )
        score -= 0.5

    return max(0.0, round(score, 3)), issues


def _score_authenticity(fm: Dict[str, str]) -> Tuple[float, List[str]]:
    """F7 AUTENTICIDAD — agent field present (AP-16)."""
    agent = fm.get("agent", "").strip()
    if agent:
        return 1.0, []
    return 0.0, ["authenticity: missing 'agent' field in frontmatter (AP-16)"]


def _score_non_repudiation(
    rel_path: str, change_log_paths: Set[str]
) -> Tuple[float, List[str]]:
    """F8 NO REPUDIO — at least one change-log entry references this note."""
    if rel_path in change_log_paths:
        return 1.0, []
    return 0.0, ["non_repudiation: no change-log entry references this note"]


def _load_change_log_paths() -> Set[str]:
    """Load all unique paths referenced in the change log (its owner reads both formats)."""
    repo = _repo()
    if not repo.hay_bitacora_cambios():
        return set()
    try:
        entries = repo.leer_bitacora_cambios().entradas
        paths: Set[str] = set()
        for e in entries:
            if e.get("path"):
                paths.add(e["path"])
            if e.get("new_path"):
                paths.add(e["new_path"])
        return paths
    except Exception:
        return set()


# ── AP-17 / AP-18 pre-computation ────────────────────────────────────────────


def _compute_ap17(notes: List[Path]) -> Set[str]:
    """Return set of vault-relative paths involved in AP-17 title-similarity pairs."""
    _EXCLUDED = {"index", "readme", "change-log", "changelog", "gitkeep"}
    items = []
    for n in notes:
        if n.stem.lower() in _EXCLUDED:
            continue
        try:
            fm, _ = _read_frontmatter_raw(n)
        except OSError:  # silencio: default
            continue  # sale en `notes_unreadable`, que la publica
        title = fm.get("title", n.stem).lower()
        rel = str(n.relative_to(_raiz())).replace("\\", "/")
        items.append((rel, title))

    flagged: Set[str] = set()
    for i in range(len(items)):
        for j in range(i + 1, len(items)):
            rel_a, title_a = items[i]
            rel_b, title_b = items[j]
            if SequenceMatcher(None, title_a, title_b).ratio() >= 0.85:
                flagged.add(rel_a)
                flagged.add(rel_b)
    return flagged


def _compute_ap18(notes: List[Path]) -> Set[str]:
    """Return set of vault-relative paths involved in AP-18 cross-folder duplicates."""
    hash_map: Dict[str, List[str]] = defaultdict(list)
    for n in notes:
        try:
            digest = hashlib.md5(n.read_bytes()).hexdigest()
        except OSError:  # silencio: default
            continue  # ilegible: sale en `notes_unreadable`, que la publica
        rel = str(n.relative_to(_raiz())).replace("\\", "/")
        hash_map[digest].append(rel)

    flagged: Set[str] = set()
    for paths in hash_map.values():
        if len(paths) > 1:
            folders = {p.split("/")[0] for p in paths}
            if len(folders) > 1:
                flagged.update(paths)
    return flagged


# ── Main scoring ──────────────────────────────────────────────────────────────


def vault_quality_check(
    scope: Optional[str] = None,
    min_score: float = 0.0,
    integrity_filter: Optional[str] = None,
    check_only: bool = False,
) -> Dict[str, Any]:
    """
    Score all vault notes on 5 DQ dimensions and write quality-index.json.

    Args:
        scope:            Vault-relative folder prefix to limit scope (e.g. "01_Projects").
        min_score:        Only include notes with overall score below this in the report.
        integrity_filter: Filter output by cia_integrity value.
        check_only:       If True, compute but do not write the index.

    Returns:
        {ok, overall_dq_score, notes_below_threshold, generated_at, path?, notes}
    """
    notes = _get_content_notes(scope)
    all_stems = _build_all_stems()
    ap17 = _compute_ap17(notes)
    ap18 = _compute_ap18(notes)
    change_log_paths = _load_change_log_paths()

    scored: Dict[str, Any] = {}
    total_score = 0.0
    unreadable: List[Dict[str, str]] = []

    for note in notes:
        rel = str(note.relative_to(_raiz())).replace("\\", "/")
        try:
            fm, body = _read_frontmatter_raw(note)
        except OSError as exc:
            # AP-51: «no pude leerla» no es «no tiene frontmatter».
            unreadable.append({"path": rel, "error": type(exc).__name__})
            continue
        frontmatter_parsed = bool(fm)
        integrity_cia = fm.get("cia_integrity", "medium").lower()

        # 8 fundamentals
        i_score, i_issues = _score_integrity(fm, frontmatter_parsed)
        c_score, c_issues = _score_completeness(fm, body)
        v_score, v_issues = _score_validity(fm)
        t_score, t_issues = _score_timeliness(fm, note)
        k_score, k_issues = _score_consistency(body, all_stems, Path(rel))
        a_score, a_issues = _score_accuracy(rel, fm)
        au_score, au_issues = _score_authenticity(fm)
        nr_score, nr_issues = _score_non_repudiation(rel, change_log_paths)
        # Supplementary
        u_score, u_issues = _score_uniqueness(note, ap17, ap18)

        # Global = mean of 9 dimensions (8 fundamentals + uniqueness)
        dim_scores = [
            i_score,
            c_score,
            v_score,
            t_score,
            k_score,
            a_score,
            au_score,
            nr_score,
            u_score,
        ]
        overall = round(sum(dim_scores) / len(dim_scores), 3)
        total_score += overall

        all_issues = (
            i_issues
            + c_issues
            + v_issues
            + t_issues
            + k_issues
            + a_issues
            + au_issues
            + nr_issues
            + u_issues
        )

        scored[rel] = {
            "scores": {
                "integrity": i_score,
                "consistency": k_score,
                "completeness": c_score,
                "accuracy": a_score,
                "validity": v_score,
                "timeliness": t_score,
                "authenticity": au_score,
                "non_repudiation": nr_score,
                "uniqueness": u_score,
            },
            "overall": overall,
            "cia_integrity": integrity_cia,
            "issues": all_issues,
        }

    total = len(scored)
    overall_dq = round(total_score / total, 3) if total else 0.0

    below_07 = sum(1 for v in scored.values() if v["overall"] < 0.7)

    generated_at = utcnow()
    index_data: Dict[str, Any] = {
        "generated_at": generated_at,
        "generated_by": "vault_quality_check",
        "scope": scope or "vault",
        "overall_dq_score": overall_dq,
        "notes_below_07": below_07,
        "total_notes": total,
        "notes_unreadable": unreadable,
        "notes": scored,
    }

    if not check_only:
        _system_dir().mkdir(parents=True, exist_ok=True)
        try:
            with file_lock(_quality_index(), timeout=30.0):
                # Mismo cuerpo ⇒ mismo documento (v41.12): `generated_at` es
                # sello, no contenido — puntuar lo mismo desde el mismo vault
                # no es un hecho nuevo. Sin esto cada corrida movía el JSON
                # y el C3 del auditor lo daba por reescritura.
                escribir_json_si_cambia(
                    atomic_write_json, _quality_index(), index_data,
                    claves_de_sello=frozenset({"generated_at"}),
                )
        except TimeoutError:  # silencio: limpieza
            pass

    # Filter output for response
    filtered = {
        rel: data
        for rel, data in scored.items()
        if (min_score == 0.0 or data["overall"] < min_score)
        and (not integrity_filter or data["cia_integrity"] == integrity_filter.lower())
    }

    result: Dict[str, Any] = {
        "ok": True,
        **write_report(),
        "overall_dq_score": overall_dq,
        "total_notes": total,
        "notes_below_07": below_07,
        "notes_unreadable": unreadable,
        "generated_at": generated_at,
        "scope": scope or "vault",
        "notes": filtered,
    }
    if not check_only:
        result["path"] = str(_quality_index().relative_to(_raiz())).replace("\\", "/")
    return result


# ─── ISO/IEC 25010/25019/25040 and ISO/IEC/IEEE 29119: read-only coverage view ─
#
# The DQ scorer above measures the vault's own notes (ISO/IEC 25012 through the
# fundamentals). This view measures what those notes declare about the
# software they document: which ISO/IEC 25010:2023 and 25019:2023
# characteristics the requirements specify, which tests cover them, and how
# the tests spread over the 29119-1 levels/types and 29119-4 techniques. It
# writes nothing. The vocabularies live in `vault.kernel.normativa.calidad_iso`.

_EJECUTADOS = ("pass", "fail", "blocked", "skip")


def _terminos_declarados(fm: Dict[str, Any], campo: str,
                         modelo: Optional[str]) -> Tuple[List[str], List[str]]:
    """Canonical and unknown terms of one optional ISO field of a note."""
    from vault.kernel.normativa import calidad_iso

    valores = calidad_iso.split_terms(fm.get(campo))
    if not valores:
        return [], []
    if modelo:
        return calidad_iso.resolve_quality(modelo, valores)
    return calidad_iso.resolve_terms(campo, valores)


def _notas_iso(raiz: Path) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]]]:
    """(requirements, tests, invalid declarations) read from the notes' frontmatter."""
    from vault.kernel.normativa import calidad_iso
    from vault_lib import slugify_strict

    invalidas: List[Dict[str, Any]] = []
    requisitos: List[Dict[str, Any]] = []
    pruebas: List[Dict[str, Any]] = []

    def _declaraciones(fm, rel, campos):
        salida = {}
        for campo, modelo in campos:
            canonicos, desconocidos = _terminos_declarados(fm, campo, modelo)
            if desconocidos:
                invalidas.append({"path": rel, "field": campo, "values": desconocidos})
            salida[campo] = canonicos
        return salida

    calidad = (("quality_characteristics", "product"), ("quality_in_use", "in_use"))
    for nota in _get_content_notes("14_Requirements"):
        fm = read_frontmatter(nota)
        if not fm.get("req_id"):
            continue
        rel = nota.relative_to(raiz).as_posix()
        proyecto = slugify_strict(str(fm.get("project") or ""))
        requisitos.append({"id": f"{proyecto}/{fm['req_id']}", "project": proyecto,
                           "req_id": str(fm["req_id"]), **_declaraciones(fm, rel, calidad)})
    for nota in _get_content_notes("15_Tests"):
        fm = read_frontmatter(nota)
        if not (fm.get("test_id") or fm.get("type") == "test"):
            continue
        rel = nota.relative_to(raiz).as_posix()
        proyecto = slugify_strict(str(fm.get("project") or ""))
        decl = _declaraciones(fm, rel, (*calidad, ("test_level", None), ("test_kinds", None),
                                        ("techniques", None)))
        # A note without the 29119-1 fields is read through its folder type.
        nivel, tipo = calidad_iso.LEGACY_TEST_TYPE.get(str(fm.get("test_type") or ""), (None, None))
        decl["test_level"] = decl["test_level"][0] if decl["test_level"] else nivel
        if tipo and tipo not in decl["test_kinds"]:
            decl["test_kinds"] = [*decl["test_kinds"], tipo]
        pruebas.append({"id": f"{proyecto}/{fm.get('test_id') or rel}", "project": proyecto,
                        "related_requirement": str(fm.get("related_requirement") or ""),
                        "result": str(fm.get("test_result") or ""), **decl})
    return requisitos, pruebas, invalidas


def _cubre(prueba: Dict[str, Any], requisito: Dict[str, Any]) -> bool:
    return (prueba["project"] == requisito["project"]
            and prueba["related_requirement"] == requisito["req_id"])


def _cobertura_por_caracteristica(requisitos, pruebas, campo: str, modelo: str) -> List[Dict[str, Any]]:
    """One row per characteristic of the model, declared or not (a zero row is a gap in sight)."""
    from vault.kernel.normativa import calidad_iso

    filas = []
    for car in calidad_iso.characteristic_ids(modelo):
        def declara(nota):
            return any(calidad_iso.characteristic_of(t) == car for t in nota[campo])

        reqs = [r for r in requisitos if declara(r)]
        cubiertos = [r["id"] for r in reqs if any(_cubre(p, r) for p in pruebas)]
        tests = {p["id"] for p in pruebas if declara(p) or any(_cubre(p, r) for r in reqs)}
        filas.append({
            "characteristic": car,
            "requirements": [r["id"] for r in reqs],
            "tests": sorted(tests),
            "uncovered_requirements": [r["id"] for r in reqs if r["id"] not in cubiertos],
            "coverage": round(len(cubiertos) / len(reqs), 3) if reqs else None,
        })
    return filas


def informe_iso_calidad() -> Dict[str, Any]:
    """Coverage per quality characteristic and tests per level/type/technique (read-only)."""
    from vault.kernel.normativa import calidad_iso

    requisitos, pruebas, invalidas = _notas_iso(_raiz())
    producto = _cobertura_por_caracteristica(requisitos, pruebas, "quality_characteristics", "product")
    en_uso = _cobertura_por_caracteristica(requisitos, pruebas, "quality_in_use", "in_use")

    def conteo(clave: str) -> Dict[str, int]:
        cuenta = {t: 0 for t in calidad_iso.vocabulary_ids(clave)}
        for p in pruebas:
            valores = p[clave] if isinstance(p[clave], list) else [p[clave]]
            for v in valores:
                if v in cuenta:
                    cuenta[v] += 1
        return cuenta

    por_categoria: Dict[str, int] = {}
    por_resultado: Dict[str, int] = {}
    for p in pruebas:
        for cat in {calidad_iso.technique_category(t) for t in p["techniques"]}:
            por_categoria[cat] = por_categoria.get(cat, 0) + 1
        resultado = p["result"] or "unknown"
        por_resultado[resultado] = por_resultado.get(resultado, 0) + 1

    declarados = [r for r in requisitos if r["quality_characteristics"] or r["quality_in_use"]]
    cubiertos = [r for r in declarados if any(_cubre(p, r) for p in pruebas)]
    de_evaluacion = [p for p in pruebas
                     if p["quality_characteristics"] or p["quality_in_use"]
                     or any(_cubre(p, r) for r in declarados)]
    registros = {
        "establish_evaluation_requirements": len(declarados),
        "specify_evaluation": len(declarados),
        "design_evaluation": len(de_evaluacion),
        "execute_evaluation": sum(1 for p in de_evaluacion if p["result"] in _EJECUTADOS),
        "conclude_evaluation": sum(1 for f in producto + en_uso if f["coverage"] is not None),
    }
    return {
        "ok": True,
        "tool": "vault_quality_check",
        "view": "iso_quality",
        "read_only": True,
        "editions": {"product_quality": calidad_iso.PRODUCT_QUALITY_EDITION,
                     "quality_in_use": calidad_iso.QUALITY_IN_USE_EDITION},
        "product_quality": producto,
        "quality_in_use": en_uso,
        "measures": {
            "requirements": len(requisitos),
            "requirements_with_characteristic": len(declarados),
            "requirements_covered_by_tests": len(cubiertos),
            "requirement_coverage_ratio": (round(len(cubiertos) / len(declarados), 3)
                                           if declarados else None),
            "tests": len(pruebas),
        },
        "testing": {
            "by_level": conteo("test_level"),
            "without_level": sorted(p["id"] for p in pruebas if not p["test_level"]),
            "by_type": conteo("test_kinds"),
            "by_technique": conteo("techniques"),
            "by_technique_category": por_categoria,
            "without_technique": sorted(p["id"] for p in pruebas if not p["techniques"]),
            "by_result": por_resultado,
        },
        "evaluation_25040": [
            {"step": s["id"], "tools": s["tools"], "records": registros[s["id"]],
             "outside_product": s["outside_product"]}
            for s in calidad_iso.EVALUATION_25040
        ],
        "invalid_declarations": invalidas,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="vault_quality_check — DQ scorer for vault notes",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Ejemplos:
  python vault_quality_check.py                            # evalua todo el vault
  python vault_quality_check.py --path "01_Projects"      # scope reducido
  python vault_quality_check.py --min-score 0.7           # solo notas bajo el umbral
  python vault_quality_check.py --integrity high          # filtrar por CIA integrity
  python vault_quality_check.py --check                   # muestra sin escribir indice

Notas:
  - Escribe 00_System/quality-index.json (con file_lock para evitar colisiones)
  - Si el archivo esta bloqueado por otra instancia, aun asi computa y muestra resultado
  - 8 Fundamentos: integrity, consistency, completeness, accuracy, validity,
                   timeliness, authenticity, non_repudiation
  - Suplementario: uniqueness (AP-17/AP-18 detection)
  - Global = media de 9 dimensiones (8 fundamentos + uniqueness)
  - CIA: cia_integrity critical/high -> timeliness umbral 15d (vs 30d por defecto)
  - F8 NO_REPUDIO: requiere entrada en el change log (00_System/.change-log.jsonl) para la nota
  - --iso-quality: vista de solo lectura; cobertura por caracteristica ISO/IEC
    25010:2023 y 25019:2023 (requisitos que la declaran, pruebas que los cubren),
    registros de evaluacion ISO/IEC 25040 y pruebas por nivel, tipo y tecnica
    ISO/IEC/IEEE 29119. No escribe nada.
""",
        allow_abbrev=False,
    )
    parser.add_argument(
        "--path",
        dest="scope",
        metavar="FOLDER",
        help="Vault-relative folder prefix to scope the check",
    )
    parser.add_argument(
        "--min-score",
        type=float,
        default=0.0,
        metavar="SCORE",
        help="Report only notes with overall score below this (0.0-1.0)",
    )
    parser.add_argument(
        "--integrity",
        metavar="LEVEL",
        choices=_opciones("severidad"),
        help="Filter output by CIA integrity level",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Compute scores without writing quality-index.json",
    )
    parser.add_argument(
        "--iso-quality",
        action="store_true",
        help="Read-only view: ISO/IEC 25010:2023/25019:2023 coverage per characteristic "
             "(requirements declared, tests covering them), ISO/IEC 25040 evaluation records "
             "and tests per ISO/IEC/IEEE 29119 level, type and technique. Writes nothing.",
    )

    args = parser.parse_args()
    if args.iso_quality:
        print(json.dumps(informe_iso_calidad(), indent=2, ensure_ascii=False))
        return 0
    result = vault_quality_check(
        scope=args.scope,
        min_score=args.min_score,
        integrity_filter=args.integrity,
        check_only=args.check,
    )
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0 if result.get("ok") else 1


if __name__ == "__main__":
    sys.exit(wrap_main(main, "vault_quality_check", timeout=presupuesto_de_vault()))
