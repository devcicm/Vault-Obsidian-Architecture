#!/usr/bin/env python3

"""

Vault Merge — Merge an external vault or deduplicate internal notes.



Blueprint: vault-obsidian-architecture.md § vault_merge(source, conflict?, action?)



Actions:

  merge  — import all notes from external vault into this vault

  detect — find internally duplicated notes (same stem, different folders)

  dedup  — merge duplicate internal notes, keeping the most recent (DESTRUCTIVE)



Usage:

    python vault_merge.py --source "/path/to/other-vault" --action merge --conflict skip

    python vault_merge.py --action detect

    python vault_merge.py --action dedup   # run vault_backup first!

"""

import argparse

import json

import re

import sys

from vault_errors import presupuesto_de_vault, emit_error, wrap_main

from datetime import datetime, timezone

from pathlib import Path

from typing import Any, Dict, List, Optional


from vault_io import atomic_write_text, get_vault_root, is_snapshot_path, normalize_stem, tomar_lock, write_report, NotaInmutableError, DecisionCerradaInvalidaError  # el veto del dueño de la escritura
from vault_registry import es_artefacto_derivado
from vault_undo import _guardar_version_actual

from vault_lib import campos_de_texto, separar_frontmatter
from vault.kernel import tiempo as _tiempo  # noqa: E402
from vault.kernel.frontmatter_escritura import Frontmatter  # noqa: E402


#: Espera máxima por el lock de la nota; la misma que vault_write y vault_undo.
_LOCK_TIMEOUT = 10.0


def _read_note(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="ignore")


def _tag_frontmatter(content: str, source: str) -> str:
    """Inject mergedFrom and mergedAt into existing frontmatter, or prepend one."""

    bloque, cuerpo = separar_frontmatter(content)

    # AP-46: el bloque lo reescribe su dueño. Antes se añadían las dos líneas
    # al final, así que fusionar dos veces en la misma nota dejaba dos
    # `mergedFrom:` —YAML se queda con la última; otros lectores, no—. Ahora
    # la segunda fusión reemplaza a la primera en su sitio.
    fm = (
        Frontmatter.editar(bloque or "")
        .set("mergedFrom", source)
        .set("mergedAt", _tiempo.instante())  # AP-13 con milisegundos, como createdAt
    )

    if bloque is not None:
        return fm.render() + "\n" + cuerpo

    # No frontmatter — prepend minimal block

    return fm.render() + "\n\n" + content


def _note_updated_at(path: Path) -> str:
    """Extract updatedAt from frontmatter, fallback to mtime."""

    try:
        content = _read_note(path)

        # AP-44 (deuda #5): el campo lo lee el kernel, no un split por líneas.
        valor = campos_de_texto(content).get("updatedAt")

        if isinstance(valor, str):
            return valor

    except Exception as exc:
        emit_error("vault_merge", "UPDATED_AT_PARSE_ERROR", str(exc))

    # Misma forma que `updatedAt` (`instante()`, UTC): el orden de `_action_merge`
    # compara cadenas, y una mtime en hora local sin zona se colaba mal.
    return _tiempo.instante(datetime.fromtimestamp(path.stat().st_mtime, timezone.utc))


# ── action: merge ────────────────────────────────────────────────────────────


def _action_merge(source_dir: Path, conflict: str, dry_run: bool = False) -> Dict[str, Any]:
    notes = [
        n
        for n in source_dir.rglob("*.md")
        # AP-57: el dueño del criterio es vault_io.is_snapshot_path —
        # aquí quedaba la escalera ".history" a mano, que dejaba caer
        # vault-backups y .trash dentro del merge.
        if not is_snapshot_path(n) and not n.name.startswith("_")
    ]

    merged = skipped = conflicts = 0

    locked: List[str] = []

    # H2: el ensayo decide lo mismo que la ejecución, sin lock ni escritura.
    # Lo que cambie entre el ensayo y la ejecución (otro escritor) lo vuelve a
    # decidir la ejecución dentro del lock.
    plan: List[Dict[str, str]] = []

    for src in notes:
        # Preserve relative structure from source root

        try:
            rel = src.relative_to(source_dir)

        except ValueError:
            rel = Path(src.name)

        dest = get_vault_root() / rel

        if dest.exists() and conflict == "rename":
            stamp = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")

            dest = dest.with_stem(f"{dest.stem}-{stamp}")

            conflicts += 1

        if dry_run:
            if dest.exists():
                accion = "skip" if conflict == "skip" else "overwrite"
                conflicts += 1
                skipped += accion == "skip"
            else:
                accion = "rename" if dest.stem != src.stem else "create"
            plan.append({"from": rel.as_posix(),
                         "to": dest.relative_to(get_vault_root()).as_posix(),
                         "action": accion})
            merged += accion != "skip"
            continue

        dest.parent.mkdir(parents=True, exist_ok=True)

        content = _tag_frontmatter(_read_note(src), str(source_dir))

        # CIA-A / F1: `overwrite` tapaba la nota del vault sin copiarla antes a
        # .history/ y sin lock. Medido en v40.34: `vault_undo` no tenía nada que
        # devolver y una nota con el lock de otro escritor se reescribía igual,
        # con `ok: true`. La existencia se decide dentro del lock: fuera, `skip`
        # era comprobar-y-luego-escribir.
        lock = tomar_lock(dest, _LOCK_TIMEOUT)

        if lock is None:
            locked.append(rel.as_posix())

            continue

        with lock:
            if dest.exists():
                if conflict == "skip":
                    conflicts += 1

                    skipped += 1

                    continue

                if conflict == "overwrite":
                    conflicts += 1

                # overwrite, o un rename cuyo nombre sellado ya creó otro
                # escritor en el mismo segundo: lo tapado queda en el historial.
                _guardar_version_actual(dest)

            try:
                atomic_write_text(dest, content)
            except NotaInmutableError as exc:
                # El veto lo pone el dueno de la escritura; aqui se traduce
                # a envelope.
                return emit_error("vault_merge", "IMMUTABLE_NOTE", str(exc))
            except DecisionCerradaInvalidaError as exc:
                # AP-07/AP-64: closing a decision is refused by the write owner.
                return emit_error("vault_merge", exc.codigo, str(exc), pista=exc.pista)

        merged += 1

    if dry_run:
        return {"ok": True, "action": "merge", "dry_run": True, "merged": merged,
                "skipped": skipped, "conflicts": conflicts, "plan": plan}

    if locked:
        return emit_error(
            "vault_merge", "NOTE_LOCKED",
            f"{len(locked)} nota(s) las tiene otro escritor y no se fusionaron "
            f"({', '.join(locked)}); se fusionaron {merged} y se omitieron {skipped}",
        )

    return {
        "ok": True,
        **write_report(),
        "action": "merge",
        "merged": merged,
        "skipped": skipped,
        "conflicts": conflicts,
    }


# ── action: detect ───────────────────────────────────────────────────────────


def _normalize(stem: str) -> str:
    # Identidad por nombre: la del dueño, no una copia (AP-57, AP-17).
    return normalize_stem(stem)


def _action_detect() -> Dict[str, Any]:
    buckets: Dict[str, List[str]] = {}

    for note in get_vault_root().rglob("*.md"):
        if is_snapshot_path(note) or note.name.startswith("_"):  # AP-57: dueño vault_io
            continue

        key = _normalize(note.stem)

        buckets.setdefault(key, []).append(note.relative_to(get_vault_root()).as_posix())

    duplicates = {k: v for k, v in buckets.items() if len(v) > 1}

    return {
        "ok": True,
        **write_report(),
        "action": "detect",
        "duplicateGroups": len(duplicates),
        "duplicates": duplicates,
    }


# ── action: dedup ─────────────────────────────────────────────────────────────


def _action_dedup(dry_run: bool = False) -> Dict[str, Any]:
    buckets: Dict[str, List[Path]] = {}

    for note in get_vault_root().rglob("*.md"):
        if is_snapshot_path(note) or note.name.startswith("_"):  # AP-57: dueño vault_io
            continue

        # O2: los artefactos derivados no son duplicados entre sí. Medido en
        # una copia del sandbox: los 23 `index.md` de sección comparten stem y
        # `dedup` los fusionaba todos en uno y borraba los otros 22 — daño del
        # mismo tipo que `vault_append` ya rechaza con el dueño del criterio
        # (`vault.kernel.registry.es_artefacto_derivado`).
        relativa = note.relative_to(get_vault_root()).as_posix()

        if es_artefacto_derivado(relativa):
            continue

        key = _normalize(note.stem)

        buckets.setdefault(key, []).append(note)

    merged_count = 0

    locked: List[str] = []

    plan: List[Dict[str, Any]] = []

    for key, paths in buckets.items():
        if len(paths) < 2:
            continue

        # Sort: most recent first (by updatedAt or mtime)

        paths.sort(key=_note_updated_at, reverse=True)

        canonical = paths[0]

        others = paths[1:]

        if dry_run:
            # H2: qué nota queda y cuáles se borrarían tras fusionarse en ella.
            plan.append({
                "keep": canonical.relative_to(get_vault_root()).as_posix(),
                "remove": [o.relative_to(get_vault_root()).as_posix() for o in others],
            })
            merged_count += len(others)
            continue

        # Lock del canónico ANTES de borrar nada: hasta v41.12 el borrado de
        # las duplicadas y la escritura del canónico no tomaban lock, así que
        # un escritor concurrente podía perder la fusión o el canónico quedar
        # sin actualizar con las otras ya borradas (recuperables solo por
        # .history). Misma espera que `vault_write` y `vault_undo`.
        lock = tomar_lock(canonical, _LOCK_TIMEOUT)

        if lock is None:
            locked.append(canonical.relative_to(get_vault_root()).as_posix())

            continue

        with lock:
            canonical_content = _read_note(canonical)

            for other in others:
                body = _read_note(other)

                # Strip frontmatter from the non-canonical note

                body = separar_frontmatter(body)[1]

                canonical_content += "\n\n---\n\n" + body.strip()

                # La promesa del catálogo («Crea backups antes de modificar»)
                # se cumplía solo en la rama overwrite de `_action_merge`:
                # `dedup` borraba la nota duplicada sin dejar versión. El dueño
                # del historial es `vault_undo` — el mismo que usa la otra rama.
                _guardar_version_actual(other)

                other.unlink()

                merged_count += 1

            _guardar_version_actual(canonical)

            atomic_write_text(canonical, canonical_content)

    if dry_run:
        return {"ok": True, "action": "dedup", "dry_run": True,
                "merged": merged_count, "plan": plan}

    resultado: Dict[str, Any] = {
        "ok": True,
        **write_report(),
        "action": "dedup",
        "merged": merged_count,
    }

    if locked:
        resultado["locked"] = locked

    return resultado


# ── action: dedup-pare ────────────────────────────────────────────────────────


def _lista_de(valor: Any) -> List[str]:
    """Una lista de textos sin vacíos; un escalar cuenta como uno."""
    if valor in (None, ""):
        return []
    if isinstance(valor, str):
        return [valor.strip()] if valor.strip() else []
    if isinstance(valor, (list, tuple, set)):
        return [str(v).strip() for v in valor if str(v).strip()]
    return [str(valor).strip()] if str(valor).strip() else []


def _tags(fm: Dict[str, Any]) -> List[str]:
    return _lista_de(fm.get("tags"))


def _relaciones(fm: Dict[str, Any]) -> Dict[str, List[str]]:
    crudo = fm.get("relations")
    if not isinstance(crudo, dict):
        return {}
    return {str(k): _lista_de(v) for k, v in crudo.items() if _lista_de(v)}


#: El encabezado de una sección `##`. Se compila una vez: dentro de un bucle,
#: un patrón literal se busca en la caché de `re` por cada elemento.
_RE_H2 = re.compile(r"^##\s+\S")


def _secciones(cuerpo: str) -> List[Dict[str, Any]]:
    """El cuerpo en bloques `##`: el preámbulo (heading "") y cada H2.

    El H1 es el título de la nota y no entra: cada una trae el suyo, y
    compararlos como texto convertiría en conflicto que dos notas se llamen
    distinto. El preámbulo es el lead, lo que va entre el H1 y el primer H2.
    """
    lineas = cuerpo.splitlines()
    if lineas and lineas[0].startswith("# "):
        lineas = lineas[1:]
    bloques: List[Dict[str, Any]] = [{"heading": "", "lineas": []}]
    for linea in lineas:
        if _RE_H2.match(linea):
            bloques.append({"heading": linea.strip(), "lineas": []})
        else:
            bloques[-1]["lineas"].append(linea)
    for b in bloques:
        b["texto"] = "\n".join(b["lineas"]).strip()
    return [b for b in bloques if b["heading"] or b["texto"]]


def _clave_heading(heading: str) -> str:
    return " ".join(heading.split()).casefold()


def _fusionar_listas(base: List[str], extra: List[str]) -> List[str]:
    vistos = {x.casefold() for x in base}
    return base + [x for x in extra if x.casefold() not in vistos]


def _plan_de_fusion(
    keep_content: str, lose_content: str, lose_stem: str,
) -> Dict[str, Any]:
    """Qué se añade, qué choca y qué tags/relaciones se unen. Solo lee."""
    keep_fm, keep_cuerpo = separar_frontmatter(keep_content)
    lose_fm, lose_cuerpo = separar_frontmatter(lose_content)
    keep_datos = campos_de_texto(keep_content)
    lose_datos = campos_de_texto(lose_content)

    tags = _fusionar_listas(_tags(keep_datos), _tags(lose_datos))
    relaciones = _relaciones(keep_datos)
    relaciones_nuevas: Dict[str, List[str]] = {}
    for tipo, destinos in _relaciones(lose_datos).items():
        extra = [d for d in destinos
                 if d.casefold() not in {x.casefold() for x in relaciones.get(tipo, [])}]
        if extra:
            relaciones[tipo] = relaciones.get(tipo, []) + extra
            relaciones_nuevas[tipo] = extra

    keep_secs = _secciones(keep_cuerpo)
    lose_secs = _secciones(lose_cuerpo)
    por_clave = {_clave_heading(s["heading"]): s for s in keep_secs if s["heading"]}
    anadidas: List[str] = []
    conflictos: List[Dict[str, str]] = []
    aportes: List[Dict[str, str]] = []
    lead_adoptado: Optional[str] = None

    lead_keep = next((s["texto"] for s in keep_secs if not s["heading"]), "")
    lead_lose = next((s["texto"] for s in lose_secs if not s["heading"]), "")
    if lead_lose:
        # El lead es la voz de la nota. Si el ganador no tiene, se adopta;
        # dos leads distintos son un conflicto de identidad, no de sección.
        if not lead_keep:
            lead_adoptado = lead_lose
            anadidas.append("(preámbulo)")
        elif lead_keep != lead_lose:
            conflictos.append({"section": "(preámbulo)", "keep": lead_keep,
                               "lose": lead_lose})
            aportes.append({"heading": "", "texto": lead_lose})

    for bloque in lose_secs:
        heading = bloque["heading"]
        texto = bloque["texto"]
        if not heading:
            continue
        clave = _clave_heading(heading)
        if clave not in por_clave:
            anadidas.append(heading)
            continue
        actual = por_clave[clave]["texto"]
        if actual == texto:
            continue
        conflictos.append({"section": heading, "keep": actual, "lose": texto})
        aportes.append({"heading": heading, "texto": texto})

    return {
        "keep_frontmatter": keep_fm or "",
        "keep_cuerpo": keep_cuerpo,
        "keep_datos": keep_datos,
        "tags": tags,
        "tags_previos": _tags(keep_datos),
        "relaciones": relaciones,
        "relaciones_nuevas": relaciones_nuevas,
        "anadidas": anadidas,
        "conflictos": conflictos,
        "aportes": aportes,
        "lead_adoptado": lead_adoptado,
        "lose_secs": lose_secs,
        "lose_stem": lose_stem,
    }


def _insertar_lead(cuerpo: str, lead: str) -> str:
    """El lead del perdedor, detrás del H1 del ganador (que se conserva)."""
    lineas = cuerpo.splitlines()
    if lineas and lineas[0].startswith("# "):
        return "\n".join([lineas[0], "", lead] + lineas[1:]).strip()
    return f"{lead}\n\n{cuerpo}".strip()


def _aplicar_fusion(plan: Dict[str, Any], force: bool) -> str:
    """El texto del ganador ya fusionado. No escribe."""
    cuerpo = plan["keep_cuerpo"].rstrip()
    if plan["lead_adoptado"]:
        cuerpo = _insertar_lead(cuerpo, plan["lead_adoptado"])
    por_clave = {_clave_heading(s["heading"]): s for s in _secciones(cuerpo)
                 if s["heading"]}
    for bloque in plan["lose_secs"]:
        heading = bloque["heading"]
        if not heading:
            continue
        clave = _clave_heading(heading)
        if clave not in por_clave:
            cuerpo += f"\n\n{heading}\n\n{bloque['texto']}".rstrip()
            por_clave[clave] = bloque

    if plan["aportes"] and force:
        titulo = f"## Aportes de {plan['lose_stem']}"
        partes = []
        for aporte in plan["aportes"]:
            cabecera = aporte["heading"] or "Introducción"
            partes.append(f"### {cabecera.lstrip('# ').strip()}\n\n{aporte['texto']}")
        if _clave_heading(titulo) in {_clave_heading(s["heading"]) for s in _secciones(cuerpo)}:
            cuerpo += "\n\n" + "\n\n".join(partes)
        else:
            cuerpo += "\n\n" + titulo + "\n\n" + "\n\n".join(partes)

    fm = Frontmatter.editar(plan["keep_frontmatter"])
    if plan["tags"]:
        fm.set("tags", plan["tags"])
    if plan["relaciones"]:
        fm.set("relations", plan["relaciones"])
    fm.set("mergedFrom", plan["lose_stem"])
    fm.set("mergedAt", _tiempo.instante())
    return fm.render() + "\n" + cuerpo.strip() + "\n"


def _action_dedup_pare(
    pare: List[str], keep: str = "A", dry_run: bool = False, force: bool = False,
) -> Dict[str, Any]:
    """Fusiona exactamente dos notas y borra el perdedor, sin dejar enlaces.

    A diferencia de `dedup` —que agrupa por stem y elige la más reciente—,
    aquí el agente nombra las dos notas y cuál conserva la identidad. La
    fusión es por secciones `##`: las que el ganador no tiene se añaden; si
    una existe en ambos con contenido distinto, se aborta con el informe
    salvo `--force`, que conserva la del ganador y adjunta la del perdedor en
    `## Aportes de <nota>`. Los tags y las `relations:` se unen siempre.
    """
    raiz = get_vault_root()
    if not pare or len(pare) != 2:
        return emit_error("vault_merge", "MISSING_REQUIRED_ARG",
                          "action='dedup-pare' requiere --pare A B")
    # `--pare` llega relativo al vault, no al CWD: el CLI corre desde
    # cualquier sitio. Se resuelve contra la raíz y se guarda la ruta relativa.
    rutas = [Path(p) for p in pare]
    completas = [raiz / r for r in rutas]
    for ruta, completa in zip(rutas, completas):
        try:
            completa.resolve().relative_to(raiz.resolve())
        except ValueError:
            return emit_error("vault_merge", "INVALID_PATH",
                              f"La nota sale del vault: {ruta}")
        if ruta.suffix.lower() != ".md":
            return emit_error("vault_merge", "INVALID_PATH",
                              f"AP-36: dedup-pare solo fusiona notas .md: {ruta}")
        if not completa.is_file():
            return emit_error("vault_merge", "FILE_NOT_FOUND",
                              f"No existe la nota: {ruta}")
    rel_a = rutas[0].as_posix()
    rel_b = rutas[1].as_posix()
    if rel_a == rel_b:
        return emit_error("vault_merge", "INVALID_VALUE",
                          "--pare necesita dos notas distintas")
    if keep.upper() not in ("A", "B"):
        return emit_error("vault_merge", "INVALID_VALUE",
                          "--keep acepta A o B (la posición en --pare)")
    keep_rel, lose_rel = (rel_a, rel_b) if keep.upper() == "A" else (rel_b, rel_a)
    keep_path = raiz / keep_rel
    lose_path = raiz / lose_rel

    # Validar el borrado ANTES de escribir: si la política lo veta, el
    # ganador no se queda fusionado con el perdedor todavía en pie.
    from vault_delete import vault_delete
    from vault_io import motivo_proteccion_nota

    try:
        proteccion = motivo_proteccion_nota(lose_path, raiz, accion="delete")
    except Exception as exc:  # noqa: BLE001 - la política se decide antes de escribir
        return emit_error("vault_merge", "INVALID_INPUT", str(exc))
    if proteccion:
        return emit_error("vault_merge", proteccion[0], proteccion[1])
    previo = vault_delete(
        path=lose_rel, reason="dedup-pare: validación", agent="vault_merge",
        rewrite_links=True, to_path=keep_rel, dry_run=True,
    )
    if not previo.get("ok"):
        return previo

    lose_stem = lose_path.stem
    plan = _plan_de_fusion(_read_note(keep_path), _read_note(lose_path), lose_stem)
    comun = {
        "action": "dedup-pare", "keep": keep_rel, "remove": lose_rel,
        "sections_added": plan["anadidas"],
        "conflicts": [c["section"] for c in plan["conflictos"]],
        "tags_added": [t for t in plan["tags"]
                       if t.casefold() not in {x.casefold() for x in plan["tags_previos"]}],
        "relations_added": plan["relaciones_nuevas"],
    }
    if plan["conflictos"] and not force:
        return {
            **emit_error(
                "vault_merge", "CONFLICT",
                f"{len(plan['conflictos'])} sección(es) con contenido distinto; "
                "no se fusionó nada.",
                pista="Revisar las secciones o repetir con --force: conserva la del "
                      "ganador y adjunta la del perdedor en '## Aportes de <nota>'.",
            ),
            **comun,
            "conflict_detail": plan["conflictos"],
        }
    if dry_run:
        return {"ok": True, **write_report(), "dry_run": True, **comun,
                "would_delete": lose_rel}

    lock = tomar_lock(keep_path, _LOCK_TIMEOUT)
    if lock is None:
        return emit_error("vault_merge", "NOTE_LOCKED",
                          f"Otro escritor tiene {keep_rel}; no se fusionó nada.")
    with lock:
        # Se relee bajo el lock: la fusión no puede escribir sobre un append.
        plan = _plan_de_fusion(_read_note(keep_path), _read_note(lose_path), lose_stem)
        if plan["conflictos"] and not force:
            return {
                **emit_error("vault_merge", "CONFLICT",
                             "Las secciones cambiaron durante la fusión; no se escribió nada."),
                **comun,
                "conflict_detail": plan["conflictos"],
            }
        nuevo = _aplicar_fusion(plan, force)
        _guardar_version_actual(keep_path)
        try:
            atomic_write_text(keep_path, nuevo)
        except NotaInmutableError as exc:
            return emit_error("vault_merge", "IMMUTABLE_NOTE", str(exc))
        except DecisionCerradaInvalidaError as exc:
            return emit_error("vault_merge", exc.codigo, str(exc), pista=exc.pista)

    borrado = vault_delete(
        path=lose_rel, reason=f"dedup-pare: fusionada en {keep_rel}",
        agent="vault_merge", rewrite_links=True, to_path=keep_rel,
    )
    if not borrado.get("ok"):
        return {
            **borrado,
            "partial": True,
            "hint": (f"{keep_rel} ya tiene la fusión, pero {lose_rel} sigue en pie: "
                     "resolver el borrado y repetir, o borrar con vault_delete."),
        }
    return {
        "ok": True, **write_report(), "dry_run": False, **comun,
        "deleted": lose_rel,
        "links_rewritten": borrado.get("links_rewritten"),
        "rewrite_ambiguous": borrado.get("rewrite_ambiguous"),
        "change_log": borrado.get("change_log"),
    }


# ── public API ────────────────────────────────────────────────────────────────


def vault_merge(
    source: Optional[str] = None,
    conflict: str = "skip",
    action: str = "merge",
    dry_run: bool = False,
    pare: Optional[List[str]] = None,
    keep: str = "A",
    force: bool = False,
) -> Dict[str, Any]:
    """

    Merge an external vault or manage internal duplicates.



    Args:

        source:   Path to external vault root (required for action="merge").

        conflict: "skip" | "overwrite" | "rename"  (used by action="merge").

        action:   "merge" | "detect" | "dedup"

        dry_run:  con merge o dedup, devuelve `plan` sin escribir nada (H2).



    Returns:

        { ok, action, merged, skipped, conflicts }          for action="merge"

        { ok, action, duplicateGroups, duplicates: {...} }  for action="detect"

        { ok, action, merged }                              for action="dedup"

    """

    if action == "merge":
        if not source:
            return emit_error("vault_merge", "MISSING_REQUIRED_ARG", "action='merge' requires --source")

        source_dir = Path(source)

        if not source_dir.exists():
            return emit_error("vault_merge", "FOLDER_NOT_FOUND", f"Source not found: {source}")

        return _action_merge(source_dir, conflict, dry_run)

    if action == "detect":
        return _action_detect()

    if action == "dedup":
        return _action_dedup(dry_run)

    if action == "dedup-pare":
        return _action_dedup_pare(list(pare or []), keep, dry_run, force)

    return emit_error("vault_merge", "INVALID_VALUE",
                      f"Unknown action: {action}. Use merge | detect | dedup | dedup-pare")


def main():
    parser = argparse.ArgumentParser(
        description="Vault Merge -- blueprint: vault-obsidian-architecture.md",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""

Ejemplos:

  python vault_merge.py --source "/path/to/other-vault" --action merge --conflict skip

  python vault_merge.py --source "/ruta/a/old-vault" --action merge --conflict rename

  python vault_merge.py --action detect

  python vault_merge.py --action dedup

  python vault_merge.py --action dedup-pare --pare 07_Knowledge/a.md 07_Knowledge/b.md --keep A

Notas:

  - VAULT_ROOT se detecta automaticamente desde la ubicacion del script

  - action=dedup es DESTRUCTIVO -- ejecutar vault_backup primero
  - action=dedup-pare fusiona exactamente dos notas: une tags y relations,
    añade las secciones que faltan y borra el perdedor reescribiendo sus enlaces
  - --dry-run (merge, dedup y dedup-pare): devuelve el plan sin escribir nada

  - conflict=skip (default), overwrite, rename

""",
        allow_abbrev=False,
    )

    parser.add_argument(
        "--source", help="Path to external vault root (required for action=merge)"
    )

    parser.add_argument(
        "--conflict",
        choices=["skip", "overwrite", "rename"],
        default="skip",
        help="Conflict policy when merging external vault (default: skip)",
    )

    parser.add_argument(
        "--action",
        choices=["merge", "detect", "dedup", "dedup-pare"],
        default="merge",
        help="merge=import external vault | detect=find duplicates | dedup=merge duplicates | dedup-pare=merge two named notes",
    )

    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Con merge, dedup o dedup-pare: devuelve el plan (qué se crea, sobrescribe, renombra o borra) sin escribir",
    )

    parser.add_argument(
        "--pare", nargs=2, metavar=("A", "B"),
        help="Con action=dedup-pare: las dos notas a fusionar",
    )

    parser.add_argument(
        "--keep", choices=["A", "B"], default="A",
        help="Con action=dedup-pare: cuál de --pare conserva la identidad (default: A)",
    )

    parser.add_argument(
        "--force", action="store_true",
        help="Con action=dedup-pare: conserva la sección del ganador y adjunta la del perdedor en '## Aportes de <nota>'",
    )

    args = parser.parse_args()

    result = vault_merge(args.source, args.conflict, args.action, args.dry_run,
                         pare=args.pare, keep=args.keep, force=args.force)

    print(json.dumps(result, indent=2, ensure_ascii=False))

    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(wrap_main(main, "vault_merge", timeout=presupuesto_de_vault()))
