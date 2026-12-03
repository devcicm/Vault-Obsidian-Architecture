#!/usr/bin/env python3
"""
Vault Tags — Registro canonico de tags, auditoria y control de consistencia.

Construye y mantiene 00_System/tag-registry.json escaneando todos los frontmatter.
Detecta tags huerfanos, notas sin tags, y tags near-duplicados para evitar
proliferacion incontrolada. Genera 99_Index/tag-index.md con backlinks por tag.

El tag-registry es la lista controlada: antes de crear un tag nuevo, el agente
consulta vault_tags --suggest para ver si ya existe uno canonico equivalente.

Usage:
    python vault_tags.py                        # rebuildar registry + tag-index.md
    python vault_tags.py --audit                # reporte de salud de tags
    python vault_tags.py --suggest PATH         # sugerir tags existentes para una nota
    python vault_tags.py --rename OLD NEW       # renombrar tag en todas las notas
    python vault_tags.py --ledger               # bitacora de vocabulario (AP-39)
    python vault_tags.py --backfill-ledger      # anotar el vocabulario ya en uso (heal AP-39)
    python vault_tags.py --dry-run              # rebuildar sin escribir archivos
"""

import argparse
import json
import os
import re
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

from vault_errors import emit_error, wrap_main
from vault_lib import utcnow, parse_frontmatter_with_body, separar_frontmatter
from vault_lib import campos_de_texto
from vault_io import (
    atomic_write_json,
    atomic_write_text,
    assert_within_vault,
    file_lock,
    safe_wikilink,
    write_report,
)

from vault_registry import SECTIONS as _REGISTRY_SECTIONS
from vault_registry import secciones_del_vault

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# La configuración se lee del registro único, no con un default por punto
# de uso. Ver `vault_entorno.py`.
from vault_entorno import leer as _env

from vault.indices.enumeracion import NOMBRES_DE_INDICE  # noqa: E402
from vault.indices.enumeracion import es_nota_indexable  # noqa: E402
from vault.indices.repositorio import RepositorioIndices  # noqa: E402
from vault.indices.vocabulario import (  # noqa: E402
    cargar_bitacora as _cargar_bitacora,
    etiquetas_canonicas as _etiquetas_canonicas,
    normalizar_topicos as _normalizar_topicos,
    revisar_topicos as _revisar_topicos,
    topicos_canonicos as _topicos_canonicos,
    normalizar_etiqueta as _normalizar_etiqueta,
    singularizar_etiqueta as _singularizar_etiqueta,
)
from vault.kernel import construir  # noqa: E402
from vault.kernel.frontmatter_escritura import Frontmatter  # noqa: E402

#: Derivado de `vault_registry.SECTIONS`, no copiado: la lista literal que vivía
#: aquí se quedó en 18 carpetas y dejaba de escanear cada sección nueva del
#: estándar sin que nada fallara — AP-05 dentro del propio toolkit.
#: superseded_by: `vault_registry.secciones_del_vault` — solo el estándar; el
#: filtro de notas usa ya las secciones del vault (v41.2). Se conserva el
#: nombre publicado (no-derogación).
VAULT_SECTIONS = {s["folder"] for s in _REGISTRY_SECTIONS}

#: Se conserva el nombre publicado (no-derogación); el valor sale del dominio.
SKIP_NAMES = NOMBRES_DE_INDICE


# ── Rutas: funciones, no constantes ──────────────────────────────────────────
#
# Eran cinco constantes derivadas de `VAULT_ROOT` al importar el módulo, que es
# AP-49 en su forma literal: `set_vault_root()` no podía reapuntarlas porque ya
# estaban calculadas. Resueltas al usarse, dos vaults conviven en el mismo
# intérprete. Las rutas las da el repositorio del contexto Índices, que es
# también quien garantiza la contención (AP-36).


def _repo(root=None) -> RepositorioIndices:
    return RepositorioIndices(construir(root))


def raiz() -> Path:
    """La raíz del vault que este contexto está usando.

    Pública desde v40.9. `vault_norms` la lee para comprobar que mide el mismo
    vault que `vault_tags`, y un guion bajo atravesando un contexto acotado es
    lo contrario de una superficie publicada: hasta v40.8 el detector no lo veía
    porque solo miraba `from x import y`, no `import x`.
    """
    return _repo().raiz


#: superseded_by: `raiz`. Se conserva el nombre —tools y tests lo importan— con
#: el mismo contrato (no-derogación).
_raiz = raiz


def _tag_registry() -> Path:
    return _repo().registro_etiquetas


def _tag_index_md() -> Path:
    return _repo().indice_etiquetas


def _topic_index_md() -> Path:
    return _repo().indice_topicos


def _vocab_dir() -> Path:
    """Bitácora de vocabulario (AP-39). Append-only y dentro del vault (AP-36)."""
    return _repo().dir_vocabulario


def _tag_ledger() -> Path:
    return _repo().bitacora_etiquetas


def _search_index() -> Path:
    return _repo().indice_busqueda


def _is_vault_note(path: Path) -> bool:
    """Criterio del contexto, sin los índices: `index.md` es navegación generada.

    Se conserva el nombre porque el módulo lo usa en tres sitios; el criterio ya
    no vive aquí sino en `vault/indices/enumeracion.py`, compartido con la
    reconstrucción del índice de búsqueda (AP-44).

    Las secciones son las del vault —estándar y propias de `secciones.json`—.
    Hasta v41.2 era `VAULT_SECTIONS`, solo el estándar: las etiquetas de una
    sección propia no entraban en el registro ni las tocaba el renombrado.
    `secciones_del_vault` cachea por firma del fichero y lanza `ValueError` si
    está roto; las entradas públicas lo traducen con `_registro_ilegible`.
    """
    # El índice de tags lo genera esta tool: escaneado, el segundo `rebuild`
    # lo listaba como nota sin tags y la cifra cambiaba sin cambiar el vault.
    if Path(path).resolve() in (_tag_index_md().resolve(), _topic_index_md().resolve()):
        return False
    return es_nota_indexable(path, raiz(), secciones_del_vault(raiz()),
                             incluir_indices=False)


def _registro_ilegible() -> Optional[Dict[str, Any]]:
    """El envelope si `secciones.json` no se lee; `None` si se lee.

    Recorrer el vault con el registro roto daría un informe sin las secciones
    propias, indistinguible de uno donde no hay ninguna (AP-51).
    """
    try:
        secciones_del_vault(raiz())
    except ValueError as exc:
        return emit_error("vault_tags", "DATA_FILE_CORRUPT", str(exc),
                          pista="corregir 00_System/secciones.json (vault_section --list)")
    return None


def tags_de_frontmatter(content: str) -> List[str]:
    """Tags del frontmatter, con el mismo parser que usa el resto del toolkit.

    La versión anterior leía la línea `tags:` a mano y solo entendía la forma
    inline (`tags: [a, b]`): las listas YAML en bloque (`tags:\\n  - a`) le
    salían vacías. Como `vault_norms --audit` sí las ve, el audit reportaba
    términos que el registro y el heal no podían tocar — dos lectores del mismo
    campo discrepando, AP-05 otra vez.
    """
    fm, _ = parse_frontmatter_with_body(content)
    crudos = (fm or {}).get("tags") or []
    if isinstance(crudos, str):
        crudos = [t.strip() for t in crudos.split(",")]
    if not isinstance(crudos, list):
        return []
    return [str(t).strip() for t in crudos if str(t).strip()]


#: superseded_by: `tags_de_frontmatter`. El nombre privado se conserva para los
#: cuatro usos internos de este módulo; lo que dejó de valer en v40.8 es que el
#: write path del kernel entrase por él desde otro contexto.
_parse_frontmatter_tags = tags_de_frontmatter


def _parse_frontmatter_title(content: str) -> str:
    # AP-44: un `title: >-` en bloque salía como `>-` leído por líneas.
    titulo = campos_de_texto(content).get("title", "")
    return titulo if isinstance(titulo, str) else ""


# ───────────────────────────── AP-39 — vocabulario con memoria ──────────────
#
# Medido sobre 17 vaults reales: 1.180 tags distintos, 6.358 usos, **45% usados
# una sola vez** y 55 familias de casi-duplicados (`ci-cd`/`cicd`/`ci_cd`,
# `pattern`/`patterns`, `migracion`/`migración`). El ritmo de invención es plano
# a lo largo de tres meses (37% → 36% → 34% → 27% → 36%): nadie está aprendiendo
# el vocabulario de la sesión anterior porque nada lo recuerda por él.
#
# La causa no es el agente, es el camino de escritura: `vault_write` leía la
# clave `tags` de un registro que guarda `canonical_tags`, así que la sugerencia
# nunca se disparaba. Un tag inventado costaba exactamente lo mismo que uno
# reutilizado — cero.
#
# La regla de AP-39: **un tag nuevo se admite, pero se registra.** No se rechaza
# (rechazar empuja al agente a omitir tags y AP-26 acaba siendo lo que se
# incumple), y no se traduce a la fuerza (adivinar destruye el término que quizá
# era el correcto). Solo colapsa lo que es demostrablemente la misma palabra:
# acentos, mayúsculas, separadores y plural.

def normalize_tag(raw: str) -> str:
    """Forma normalizada de un tag: minúsculas, sin acentos, separado por `-`.

    Es la misma clase de normalización que `vault_norms.normalize_status`:
    colapsa variantes tipográficas del **mismo** término y nada más.
    """
    return _normalizar_etiqueta(raw)


def singular_tag(tag: str) -> str:
    """Plural inglés/castellano → singular, solo en los casos inequívocos."""
    return _singularizar_etiqueta(tag)


def canonical_tags() -> List[str]:
    """Tags canónicos del vault, aplanados desde las facetas del registro."""
    return _etiquetas_canonicas(_repo())
    # Formato legacy `{"tags": {"<tag>": {...}}}` — se sigue leyendo.


def _canonical_index() -> Dict[str, str]:
    """{forma normalizada → tag canónico}, incluyendo la forma en singular."""
    indice: Dict[str, str] = {}
    for tag in canonical_tags():
        norma = normalize_tag(tag)
        if not norma:
            continue
        indice.setdefault(norma, tag)
        indice.setdefault(singular_tag(norma), tag)
    return indice


def resolve_tag(raw: str, indice: Optional[Dict[str, str]] = None) -> Tuple[str, str]:
    """(tag resuelto, regla). regla ∈ canonical | normalized | singular | new."""
    indice = _canonical_index() if indice is None else indice
    norma = normalize_tag(raw)
    if not norma:
        return "", "empty"
    canonico = indice.get(norma)
    if canonico is not None:
        return canonico, ("canonical" if canonico == str(raw) else "normalized")
    canonico = indice.get(singular_tag(norma))
    if canonico is not None:
        return canonico, "singular"
    # Término nuevo: se admite tal cual (normalizado), y quien llama lo anota.
    return norma, "new"


def load_ledger() -> Dict[str, Any]:
    """La bitácora append-only de términos introducidos.

    Pública desde v40.9 por el mismo motivo que `raiz`: `vault_norms` la lee
    para saber qué etiquetas quedaron sin anotar, y esa lectura cruza una
    frontera. Lo que cruza, se publica.
    """
    return _cargar_bitacora(_repo())


#: superseded_by: `load_ledger`. Cuatro tests lo importan por el nombre viejo.
_load_ledger = load_ledger


def record_new_tags(
    terminos: List[Dict[str, Any]], agent: str = "", note: str = ""
) -> int:
    """Anota términos introducidos en la bitácora append-only. Devuelve cuántos.

    Append-only a propósito: la bitácora responde *quién introdujo esta palabra,
    cuándo y en qué nota*. Reescribirla la convierte en un índice más, y de
    índices que se regeneran ya hay uno (`tag-index.md`).
    """
    if not terminos:
        return 0
    _vocab_dir().mkdir(parents=True, exist_ok=True)
    ahora = utcnow()
    with file_lock(_tag_ledger()):
        ledger = load_ledger()
        ya = {e["tag"] for e in ledger["entries"]}
        nuevos = 0
        for t in terminos:
            if t["tag"] in ya:
                continue
            ledger["entries"].append({
                "tag": t["tag"],
                "raw": t.get("raw", t["tag"]),
                "first_note": t.get("note", note),
                "introduced_by": t.get("agent", agent) or "unknown",
                "introduced_at": ahora,
                "rule": t.get("rule", "new"),
            })
            ya.add(t["tag"])
            nuevos += 1
        if nuevos:
            atomic_write_json(_tag_ledger(), ledger)
    return nuevos


def apply_vocabulary(
    tags: List[str], note: str = "", agent: str = ""
) -> Tuple[List[str], List[Dict[str, Any]]]:
    """Punto de entrada de `vault_write`: (tags resueltos, términos nuevos).

    No escribe nada — anotar es responsabilidad de quien confirma la escritura,
    porque un tag registrado sobre una nota que al final no se escribió es
    memoria falsa.
    """
    indice = _canonical_index()
    resueltos: List[str] = []
    introducidos: List[Dict[str, Any]] = []
    for crudo in tags or []:
        resuelto, regla = resolve_tag(crudo, indice)
        if not resuelto:
            continue
        if resuelto not in resueltos:
            resueltos.append(resuelto)
        if regla == "new":
            introducidos.append({
                "tag": resuelto,
                "raw": str(crudo),
                "note": note,
                "agent": agent,
                "rule": "new",
            })
    return resueltos, introducidos


def registrar_tags_de_nota(
    tags: List[str], nota: str, agente: str = ""
) -> Dict[str, Any]:
    """Canoniza los tags de una nota recién escrita y anota los nuevos.

    Esto lo hacía **solo** `vault_write`, y hay quince escritores: los catorce
    `*_save` que llevan tags construyen su frontmatter y llaman directamente a
    `atomic_write_text`, saltándose el write path entero. El resultado es que
    AP-39 se cumplía en una de cada quince escrituras: el término entraba en el
    vault y la bitácora no se enteraba, así que la auditoría lo denunciaba
    después como vocabulario introducido sin dejar rastro — culpando a la nota
    de algo que era del escritor. Es AP-43 en su forma literal: norma sin
    refuerzo en el punto de uso.

    Se llama **después** de escribir, nunca antes: anotar primero dejaría en la
    bitácora palabras de escrituras que fallaron.

    Un fallo de la bitácora no tumba una escritura válida — devuelve
    `recorded: -1` y el audit de AP-39 lo recoge luego.
    """
    canonicos, nuevos = apply_vocabulary(list(tags or []))
    if not nuevos:
        return {"tags": canonicos, "vocabulary_introduced": [], "recorded": 0}

    agente = agente or _env("VAULT_AGENT")
    for t in nuevos:
        t["note"] = nota
        t["agent"] = agente
    try:
        anotados = record_new_tags(nuevos)
    except OSError:
        anotados = -1
    return {
        "tags": canonicos,
        "vocabulary_introduced": [t["tag"] for t in nuevos],
        "recorded": anotados,
    }


def vault_tags_backfill_ledger(dry_run: bool = False) -> Dict[str, Any]:
    """Heal de AP-39: anota en la bitácora el vocabulario ya en uso.

    Un vault que existía antes de AP-39 tiene términos introducidos por sesiones
    que nadie registró. Retro-anotarlos no inventa historia: usa el `agent` y el
    `created` de la nota donde el término aparece por primera vez, y marca la
    regla como `backfill` para que no se confunda con lo registrado en vivo.
    """
    fallo = _registro_ilegible()
    if fallo:
        return fallo
    indice = _canonical_index()
    vistos: Dict[str, Dict[str, Any]] = {}
    for md in sorted(raiz().rglob("*.md")):
        if not _is_vault_note(md):
            continue
        try:
            contenido = md.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        rel = str(md.relative_to(raiz())).replace("\\", "/")
        agente = campos_de_texto(contenido).get("agent", "")
        agente = agente if isinstance(agente, str) else ""
        for crudo in tags_de_frontmatter(contenido):
            resuelto, regla = resolve_tag(crudo, indice)
            if regla != "new" or not resuelto or resuelto in vistos:
                continue
            vistos[resuelto] = {
                "tag": resuelto,
                "raw": crudo,
                "note": rel,
                "agent": agente,
                "rule": "backfill",
            }

    if dry_run:
        ya = {e["tag"] for e in load_ledger()["entries"]}
        pendientes = [t for t in sorted(vistos) if t not in ya]
        return {
            "ok": True,
            "dry_run": True,
            "would_record": len(pendientes),
            "tags": pendientes,
        }

    anotados = record_new_tags(list(vistos.values()))
    return {
        "ok": True,
        "created": anotados,
        "updated": 0,
        "written": anotados,
        "recorded": anotados,
        "scanned_terms": len(vistos),
        "path": str(_tag_ledger().relative_to(raiz())).replace("\\", "/"),
    }


def vault_tags_ledger() -> Dict[str, Any]:
    """Lee la bitácora de vocabulario (AP-39)."""
    ledger = load_ledger()
    entradas = ledger.get("entries", [])
    por_agente: Dict[str, int] = {}
    for e in entradas:
        por_agente[e.get("introduced_by", "unknown")] = (
            por_agente.get(e.get("introduced_by", "unknown"), 0) + 1
        )
    return {
        "ok": True,
        "path": str(_tag_ledger().relative_to(raiz())).replace("\\", "/"),
        "introduced_total": len(entradas),
        "canonical_total": len(set(canonical_tags())),
        "by_agent": dict(sorted(por_agente.items(), key=lambda kv: -kv[1])),
        "entries": entradas,
    }


def _similarity_score(a: str, b: str) -> float:
    """Simple similarity: exact prefix/suffix overlap + shared chars ratio."""
    a, b = a.lower(), b.lower()
    if a == b:
        return 1.0
    if not a or not b:
        return 0.0
    if a in b or b in a:
        return 0.85
    # common prefix length
    common = sum(1 for x, y in zip(a, b) if x == y)
    prefix = 0
    for x, y in zip(a, b):
        if x == y:
            prefix += 1
        else:
            break
    if prefix >= 3:
        return 0.6 + (prefix / max(len(a), len(b))) * 0.2
    return common / max(len(a), len(b))


def _find_similar_tags(
    new_tag: str, existing_tags: Set[str], threshold: float = 0.6
) -> List[Dict[str, Any]]:
    """Return existing tags similar to new_tag, sorted by similarity desc."""
    results = []
    for tag in existing_tags:
        score = _similarity_score(new_tag, tag)
        if score >= threshold and tag != new_tag:
            results.append({"tag": tag, "score": round(score, 2)})
    return sorted(results, key=lambda x: -x["score"])[:5]


def _scan_all_notes() -> Tuple[Dict[str, List[str]], List[str]]:
    """Scan vault notes → {tag: [paths]}, [untagged_paths]."""
    tag_map: Dict[str, List[str]] = defaultdict(list)
    untagged: List[str] = []

    for note_path in sorted(raiz().rglob("*.md")):
        if not _is_vault_note(note_path):
            continue
        try:
            content = note_path.read_text(encoding="utf-8", errors="ignore")
        except (PermissionError, OSError):
            continue
        rel = str(note_path.relative_to(raiz())).replace("\\", "/")
        tags = tags_de_frontmatter(content)
        if tags:
            for tag in tags:
                tag_map[tag].append(rel)
        else:
            untagged.append(rel)

    return dict(tag_map), untagged


# ───────────────────────────── ADR-0020 — tópico del conocimiento ───────────

def topic_vocabulary() -> List[str]:
    """Tópicos canónicos del vault (faceta `topic`, o `domain` en registros viejos)."""
    return _topicos_canonicos(_repo())


def review_topics(raw: Any) -> Tuple[List[str], Optional[str]]:
    """`(tópicos normalizados, aviso)`. Un tópico nuevo se admite y se avisa."""
    topicos = _normalizar_topicos(raw)
    return topicos, (_revisar_topicos(topicos, topic_vocabulary()) if topicos else None)


def topicos_de_frontmatter(content: str) -> List[str]:
    """El campo `topic:` de la nota, normalizado como lo escribe el write path."""
    fm, _ = parse_frontmatter_with_body(content)
    return _normalizar_topicos((fm or {}).get("topic"))


def _scan_topics() -> Tuple[Dict[str, List[str]], List[str]]:
    """({tópico: [rutas]}, ilegibles) de las notas que declaran `topic:`.

    Una nota que no se pudo leer no se calla: va en la segunda lista (RDD-23).
    """
    mapa: Dict[str, List[str]] = defaultdict(list)
    ilegibles: List[str] = []
    for note_path in sorted(raiz().rglob("*.md")):
        if not _is_vault_note(note_path):
            continue
        try:
            content = note_path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            ilegibles.append(note_path.relative_to(raiz()).as_posix())
            continue
        rel = note_path.relative_to(raiz()).as_posix()
        for topico in topicos_de_frontmatter(content):
            mapa[topico].append(rel)
    return dict(mapa), ilegibles


def _generate_topic_index_md(topic_map: Dict[str, List[str]]) -> str:
    """Una nota hub por tópico, derivada: se regenera entera, no se edita."""
    lines = [
        Frontmatter()
        .set("title", "Topic Index")
        .set("updatedAt", utcnow())
        .set("type", "index")
        .set("cia_integrity", "low")
        .set("cia_availability", "low")
        .set("cia_sensitivity", "internal")
        .set("agent", "system")
        .render(),
        "",
        "# Topic Index",
        "",
        f"_{len(topic_map)} tópicos · {sum(len(v) for v in topic_map.values())} notas con tópico_",
        "",
    ]
    for topico in sorted(topic_map, key=str.lower):
        notas = sorted(topic_map[topico])
        lines += [f"## `{topico}` ({len(notas)})", ""]
        lines += [f"- [[{safe_wikilink(Path(n).stem)}]] — `{n}`" for n in notas]
        lines.append("")
    return "\n".join(lines)


def vault_tags_propose_topics() -> Dict[str, Any]:
    """F4 (en seco): tópico sugerido para las notas que aún no lo declaran.

    La sugerencia son los tags de la nota que ya están en el vocabulario de
    tópicos. No escribe nada: aplicar la propuesta es una decisión de quien
    cura el vault (`vault_write --topic` o `vault_knowledge_save --topic`).
    """
    fallo = _registro_ilegible()
    if fallo:
        return fallo
    vocabulario = set(topic_vocabulary())
    propuestas: List[Dict[str, Any]] = []
    sin_propuesta = 0
    ilegibles: List[str] = []
    for note_path in sorted(raiz().rglob("*.md")):
        if not _is_vault_note(note_path):
            continue
        try:
            content = note_path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            ilegibles.append(note_path.relative_to(raiz()).as_posix())
            continue
        if topicos_de_frontmatter(content):
            continue
        candidatos = [t for t in dict.fromkeys(normalize_tag(x) for x in tags_de_frontmatter(content))
                      if t in vocabulario]
        if candidatos:
            propuestas.append({"path": note_path.relative_to(raiz()).as_posix(),
                               "suggested_topic": candidatos})
        else:
            sin_propuesta += 1
    return {
        "ok": True,
        "dry_run": True,
        "topic_vocabulary": sorted(vocabulario),
        "proposals": propuestas,
        "total_proposals": len(propuestas),
        "notes_without_proposal": sin_propuesta,
        **({"unreadable_notes": ilegibles} if ilegibles else {}),
        **({"warnings": ["el vocabulario de tópicos está vacío: no hay de dónde proponer; "
                         "añade valores a la faceta `topic` de canonical_tags"]}
           if not vocabulario else {}),
    }


def _generate_tag_index_md(tag_map: Dict[str, List[str]], untagged: List[str]) -> str:
    now = utcnow()
    # AP-46: el bloque lo escribe su dueño; aquí solo se declaran los campos.
    lines = [
        Frontmatter()
        .set("title", "Tag Index")
        .set("updatedAt", now)
        .set("type", "index")
        .set("cia_integrity", "low")
        .set("cia_availability", "low")
        .set("cia_sensitivity", "internal")
        .set("agent", "system")
        .render(),
        "",
        "# Tag Index",
        "",
        f"_{len(tag_map)} tags · {sum(len(v) for v in tag_map.values())} referencias · {len(untagged)} notas sin tag_",
        "",
    ]

    for tag in sorted(tag_map.keys(), key=str.lower):
        notes = sorted(tag_map[tag])
        lines.append(f"## `{tag}` ({len(notes)})")
        lines.append("")
        for note_path in notes:
            stem = Path(note_path).stem
            lines.append(f"- [[{safe_wikilink(stem)}]]")
        lines.append("")

    if untagged:
        lines.append("## Sin tags")
        lines.append("")
        for note_path in sorted(untagged):
            stem = Path(note_path).stem
            lines.append(f"- [[{safe_wikilink(stem)}]] — `{note_path}`")
        lines.append("")

    return "\n".join(lines)


def vault_tags_rebuild(dry_run: bool = False) -> Dict[str, Any]:
    fallo = _registro_ilegible()
    if fallo:
        return fallo
    tag_map, untagged = _scan_all_notes()
    # Notas distintas, no usos: hasta v41.2 se sumaban las notas de cada tag y
    # una nota con tres tags contaba tres veces. Los usos siguen publicados en
    # `total_tag_uses`, que es la cifra que el índice llama «referencias».
    etiquetadas = len({n for notas in tag_map.values() for n in notas})
    usos = sum(len(v) for v in tag_map.values())

    # ADR-0020 F0: el rebuild cuenta usos; el vocabulario canónico (facetas) lo
    # siembra `vault_init` y lo cura una persona. Reescribir el registro sin
    # `canonical_tags` hacía canónico todo tag usado alguna vez (AP-39 muerto).
    conservado, aviso_vocabulario = _vocabulario_previo()
    registry = {
        **conservado,
        "updatedAt": utcnow(),
        "total_tags": len(tag_map),
        "total_tagged_notes": etiquetadas,
        "total_tag_uses": usos,
        "total_untagged_notes": len(untagged),
        "tags": {
            tag: {"notes": sorted(paths), "count": len(paths)}
            for tag, paths in sorted(tag_map.items())
        },
        "untagged_notes": sorted(untagged),
    }

    tag_index_content = _generate_tag_index_md(tag_map, untagged)
    topic_map, topicos_ilegibles = _scan_topics()
    topic_index_content = _generate_topic_index_md(topic_map)

    if not dry_run:
        raiz().joinpath("00_System").mkdir(parents=True, exist_ok=True)
        raiz().joinpath("99_Index").mkdir(parents=True, exist_ok=True)
        # Lock the paired writes so concurrent rebuilds cannot interleave and leave
        # the registry (JSON) and the human index (MD) describing different states.
        with file_lock(_tag_registry()):
            atomic_write_json(_tag_registry(), registry)
            atomic_write_text(_tag_index_md(), tag_index_content)
            atomic_write_text(_topic_index_md(), topic_index_content)

    return {
        "ok": True,
        # AP-37: lo escrito lo mide el ledger, no la tool.
        **write_report(),
        "total_tags": len(tag_map),
        "total_tagged_notes": etiquetadas,
        "total_tag_uses": usos,
        "total_untagged_notes": len(untagged),
        "tag_registry": str(_tag_registry().relative_to(raiz())).replace("\\", "/"),
        "tag_index": str(_tag_index_md().relative_to(raiz())).replace("\\", "/"),
        "topic_index": _topic_index_md().relative_to(raiz()).as_posix(),
        "total_topics": len(topic_map),
        **({"unreadable_notes": topicos_ilegibles} if topicos_ilegibles else {}),
        "dry_run": dry_run,
        "canonical_facets": sorted(conservado.get("canonical_tags", {})),
        **({"warnings": [aviso_vocabulario]} if aviso_vocabulario else {}),
    }


#: Claves del registro que no salen del escaneo y el rebuild debe conservar.
_CLAVES_DEL_VOCABULARIO = ("version", "generated_at", "canonical_tags")


def _vocabulario_previo() -> Tuple[Dict[str, Any], Optional[str]]:
    """Lo que el registro guarda y el escaneo no puede reconstruir.

    Un registro ilegible no se calla: se reescribe (es lo que pide el rebuild)
    pero el sobre dice que el vocabulario canónico se perdió (RDD-23).
    """
    ruta = _tag_registry()
    if not ruta.exists():
        return {}, None
    try:
        previo = json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return {}, (f"tag-registry.json ilegible ({type(exc).__name__}): el vocabulario "
                    "canónico no se pudo conservar")
    if not isinstance(previo, dict):
        return {}, "tag-registry.json no es un objeto: el vocabulario canónico no se pudo conservar"
    return {k: previo[k] for k in _CLAVES_DEL_VOCABULARIO if k in previo}, None


def _sin_registro() -> Dict[str, Any]:
    """`INDEX_NOT_FOUND` con la recuperación que de verdad crea el registro.

    La del catálogo es `vault_reindex --graph`, que regenera graph.json y
    search-index.json pero no `tag-registry.json`: seguirla devolvía el mismo
    error. El productor del registro es esta tool sin argumentos
    (`vault_tags_rebuild`), y es a quien apunta `run_tool`.
    """
    envelope = emit_error(
        "vault_tags", "INDEX_NOT_FOUND",
        "No existe `tag-registry.json`; genéralo ejecutando `vault_tags.py` primero.",
        pista="Ejecutar vault_tags sin argumentos para generar 00_System/tag-registry.json.",
    )
    envelope["recovery"]["tool"] = "vault_tags"
    envelope["recovery"]["args"] = []
    return envelope


def vault_tags_audit() -> Dict[str, Any]:
    if not _tag_registry().exists():
        return _sin_registro()

    try:
        registry = json.loads(_tag_registry().read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as e:
        return emit_error("vault_tags", "FILE_READ_ERROR",
                          f"No se pudo leer el registro de tags: {e}", exception=e)

    tags = registry.get("tags", {})
    untagged = registry.get("untagged_notes", [])

    # Orphaned: tags that exist in registry but no current notes use them
    orphaned = [t for t, info in tags.items() if info.get("count", 0) == 0]

    # Near-duplicates: pairs of tags with high similarity
    tag_names = list(tags.keys())
    near_dupes: List[Dict[str, Any]] = []
    seen_pairs: Set[Tuple[str, str]] = set()
    for i, tag_a in enumerate(tag_names):
        for tag_b in tag_names[i + 1 :]:
            pair = tuple(sorted([tag_a, tag_b]))
            if pair in seen_pairs:
                continue
            score = _similarity_score(tag_a, tag_b)
            if score >= 0.6:
                seen_pairs.add(pair)
                near_dupes.append(
                    {
                        "tag_a": tag_a,
                        "tag_b": tag_b,
                        "score": round(score, 2),
                        "counts": {
                            "a": tags[tag_a]["count"],
                            "b": tags[tag_b]["count"],
                        },
                    }
                )
    near_dupes.sort(key=lambda x: -x["score"])

    # Singleton tags (count == 1, not linked elsewhere)
    singletons = [t for t, info in tags.items() if info.get("count", 1) == 1]

    health_score = 100
    health_score -= len(orphaned) * 5
    health_score -= len(near_dupes) * 3
    health_score -= min(len(untagged) * 2, 30)
    health_score = max(0, health_score)

    return {
        "ok": True,
        "health_score": health_score,
        "total_tags": registry.get("total_tags", 0),
        "total_tagged_notes": registry.get("total_tagged_notes", 0),
        "total_tag_uses": registry.get("total_tag_uses", 0),
        "total_untagged_notes": len(untagged),
        "orphaned_tags": orphaned,
        "near_duplicate_pairs": near_dupes[:10],
        "singleton_tags": singletons[:20],
        "untagged_notes": untagged[:20],
        "summary": (
            f"Score {health_score}/100 · {len(tags)} tags · "
            f"{len(orphaned)} huerfanos · {len(near_dupes)} near-dupes · "
            f"{len(untagged)} notas sin tag"
        ),
        "registry_at": registry.get("updatedAt", "?"),
    }


def vault_tags_suggest(note_path_str: str) -> Dict[str, Any]:
    note_path = raiz() / Path(note_path_str)
    try:
        content = note_path.read_text(encoding="utf-8", errors="ignore")
    except (FileNotFoundError, PermissionError) as e:
        return emit_error("vault_tags", "FILE_READ_ERROR",
                          f"No se pudo leer el registro de tags: {e}", exception=e)

    existing_tags = set(tags_de_frontmatter(content))
    title = _parse_frontmatter_title(content)

    if not _tag_registry().exists():
        return _sin_registro()

    try:
        registry = json.loads(_tag_registry().read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as e:
        return emit_error("vault_tags", "FILE_READ_ERROR",
                          f"No se pudo leer el registro de tags: {e}", exception=e)

    canonical_tags: Set[str] = set(registry.get("tags", {}).keys())

    words = re.findall(r"[a-zA-ZÀ-ɏ]{3,}", title + " " + " ".join(existing_tags))
    words = [w.lower() for w in words]

    candidates: Dict[str, float] = {}
    for word in words:
        for similar in _find_similar_tags(word, canonical_tags, threshold=0.5):
            tag = similar["tag"]
            score = similar["score"]
            if tag not in existing_tags:
                candidates[tag] = max(candidates.get(tag, 0), score)

    suggestions = [
        {
            "tag": tag,
            "score": round(score, 2),
            "count": registry["tags"].get(tag, {}).get("count", 0),
        }
        for tag, score in sorted(candidates.items(), key=lambda x: -x[1])
        if tag not in existing_tags
    ][:10]

    return {
        "ok": True,
        "path": note_path_str,
        "current_tags": sorted(existing_tags),
        "suggestions": suggestions,
        "canonical_tag_count": len(canonical_tags),
    }


def _update_search_index_tags(
    old_tag: str, new_tag: str, updated_paths: List[str]
) -> None:
    """Patch search-index.json so renamed tags are reflected without a full reindex."""
    if not _search_index().exists():
        return
    try:
        index = json.loads(_search_index().read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return
    path_set = set(updated_paths)
    changed = False
    for note in index.get("notes", []):
        if note.get("path") in path_set and old_tag in note.get("tags", []):
            note["tags"] = [new_tag if t == old_tag else t for t in note["tags"]]
            changed = True
    if changed:
        atomic_write_json(_search_index(), index)


def vault_tags_rename(
    old_tag: str, new_tag: str, dry_run: bool = False
) -> Dict[str, Any]:
    if not old_tag or not new_tag:
        return emit_error("vault_tags", "MISSING_REQUIRED_ARG",
                          "`old_tag` y `new_tag` son obligatorios para renombrar")
    fallo = _registro_ilegible()
    if fallo:
        return fallo

    updated_notes: List[str] = []
    skipped: List[str] = []
    # SP-03: renombrar en todas las notas es una operación masiva; el snapshot
    # previo es la línea base con la que `vault_delta` dirá qué tocó. Se toma
    # antes de la PRIMERA escritura, no al empezar: un rename sin notas que
    # cambiar no escribe nada, tampoco el snapshot (AP-37).
    instantanea = None

    for note_path in raiz().rglob("*.md"):
        if not _is_vault_note(note_path):
            continue
        try:
            content = note_path.read_text(encoding="utf-8", errors="ignore")
        except (PermissionError, OSError):
            skipped.append(str(note_path))
            continue

        tags = tags_de_frontmatter(content)
        if old_tag not in tags:
            continue

        new_tags = [new_tag if t == old_tag else t for t in tags]
        # AP-46: el campo lo reescribe su dueño. Hasta el 2026-10-15 era un
        # `re.sub` sobre la línea `tags:` —antes, una plantilla que leía el
        # `\u` de `json.dumps` como escape—, y con la lista en bloque dejaba
        # los `- item` viejos debajo del valor nuevo. `editar` reemplaza la
        # clave con su continuación y conserva el resto línea a línea.
        bloque, cuerpo = separar_frontmatter(content)
        if bloque is None:
            continue
        # `render() + "\n" + cuerpo` devuelve los mismos bytes (separar_frontmatter).
        new_content = Frontmatter.editar(bloque).set("tags", new_tags).render() + "\n" + cuerpo
        if new_content != content:
            rel = str(note_path.relative_to(raiz())).replace("\\", "/")
            if not dry_run:
                if instantanea is None:
                    from vault_delta import instantanea_previa
                    instantanea = instantanea_previa("vault_tags")
                atomic_write_text(note_path, new_content)
            updated_notes.append(rel)

    if not dry_run and updated_notes:
        vault_tags_rebuild(dry_run=False)
        _update_search_index_tags(old_tag, new_tag, updated_notes)

    return {
        "ok": True,
        # AP-37: notas, registro e índice, medidos por el ledger.
        **write_report(),
        "old_tag": old_tag,
        "new_tag": new_tag,
        "updated_count": len(updated_notes),
        "updated_notes": updated_notes,
        "skipped": skipped,
        "dry_run": dry_run,
        **({"sp03_snapshot": instantanea} if instantanea is not None else {}),
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Vault Tags — registro canonico de tags y auditoria",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Ejemplos:
  python vault_tags.py                     # rebuildar registry + tag-index.md
  python vault_tags.py --audit             # reporte de salud de tags
  python vault_tags.py --suggest "01_Projects/mi-api/overview.md"
  python vault_tags.py --rename "api-rest" "rest-api"
  python vault_tags.py --ledger            # quien introdujo cada termino (AP-39)
  python vault_tags.py --dry-run           # simular sin escribir
  python vault_tags.py --propose-topics    # topic: sugerido desde los tags (ADR-0020)

Notas:
  - Tag registry: 00_System/tag-registry.json
  - Tag index: 99_Index/tag-index.md (con [[wiki-links]] por tag)
  - Topic index: 99_Index/topic-index.md (una entrada por topic:, ADR-0020)
  - vault_write resuelve los tags contra el registry antes de escribir (AP-39)
  - Bitacora append-only: 19_Audits/vocabulary/tag-ledger.json
  - vault_audit incluye tag_health en su output cuando el registry existe
""",
        allow_abbrev=False,
    )
    parser.add_argument("--audit", action="store_true", help="Reporte de salud de tags")
    parser.add_argument(
        "--suggest", metavar="PATH", help="Sugerir tags canonicos para una nota"
    )
    parser.add_argument(
        "--rename",
        nargs=2,
        metavar=("OLD", "NEW"),
        help="Renombrar tag en todas las notas",
    )
    parser.add_argument(
        "--backfill-ledger",
        action="store_true",
        help="Heal AP-39: anotar en la bitacora el vocabulario ya en uso",
    )
    parser.add_argument(
        "--ledger",
        action="store_true",
        help="Bitacora de vocabulario: que termino se introdujo, quien y cuando (AP-39)",
    )
    parser.add_argument(
        "--propose-topics",
        action="store_true",
        help="ADR-0020 F4: tópico sugerido (en seco) para las notas sin `topic:`, desde sus tags",
    )
    parser.add_argument(
        "--dry-run", action="store_true", help="Simular sin escribir archivos"
    )

    args = parser.parse_args()

    if args.backfill_ledger:
        result = vault_tags_backfill_ledger(dry_run=args.dry_run)
    elif args.ledger:
        result = vault_tags_ledger()
    elif args.audit:
        result = vault_tags_audit()
    elif args.suggest:
        result = vault_tags_suggest(args.suggest)
    elif args.propose_topics:
        result = vault_tags_propose_topics()
    elif args.rename:
        result = vault_tags_rename(args.rename[0], args.rename[1], dry_run=args.dry_run)
    else:
        result = vault_tags_rebuild(dry_run=args.dry_run)

    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0 if result["ok"] else 1


class _BitacoraDeTags:
    """El productor del puerto `BitacoraTags` (A-03).

    `vault_io` anota los tags de cada nota escrita —el gancho que hace que
    AP-39 se cumpla en los quince escritores y no solo en `vault_write`— y hoy
    lo hace importando este módulo de forma diferida. Con el registro de
    productores, el kernel pide el puerto y este adaptador se ofrece al
    importarse: `vault_io` deja de conocer a su productor.
    """

    def anotar(self, texto: str, ruta_relativa: str) -> None:
        registrar_tags_de_nota(tags_de_frontmatter(texto), ruta_relativa)


def _ofrecer() -> None:
    """Se ofrece al registro de productores del kernel."""
    from vault.kernel.productores import registrar

    registrar("tags", _BitacoraDeTags())


_ofrecer()


if __name__ == "__main__":
    sys.exit(wrap_main(main, "vault_tags"))
