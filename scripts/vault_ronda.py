#!/usr/bin/env python3
"""vault_ronda — abre, consulta y cierra la ronda de trabajo de un agente (D-07).

## Por qué existe

Una ronda de trabajo no dejaba rastro propio: las notas de una tanda no tenían
nada que las uniera y `04_Sessions/` solo recibía lo que alguien escribiera a
mano. `vault_session` hacía de contenedor y se archivó en favor de
`vault_delta`; esta tool recupera la ronda sin volver a un contenedor que
duplique identidad. La ronda es una vista: un `round_id` que `vault_write`
estampa en cada nota mientras está abierta, y una nota de sesión al cerrar que
enumera lo que lo lleva.

La decisión de 2026-10-30 es que la ronda la abre **el agente**, vía MCP. Nadie
la abre por él: sin `--abrir`, `vault_write` escribe igual que antes.

## Qué hace

    python scripts/vault_ronda.py --activa
    python scripts/vault_ronda.py --abrir --agente claude --objetivo "sanar 10_Migrated"
    python scripts/vault_ronda.py --cerrar --resumen "tres notas canónicas y dos supersedidas"

- `--abrir` escribe `00_System/ronda-activa.json`. Con otra ya abierta devuelve
  `ROUND_ALREADY_ACTIVE` y no la pisa: dos rondas a la vez harían que cada nota
  perteneciera a la que llegó última.
- `--cerrar` escribe `04_Sessions/ronda-<round_id>.md` por `vault_write` —el
  write path único, AP-46— con las notas que llevan su `round_id`, y quita la
  ronda activa. Sin ronda abierta, `ROUND_NOT_ACTIVE`.
- `--cerrar` devuelve además `exit_checks` (G-06): contrato, veneno y banderas
  abiertas de lo escrito en la ronda. Por ahora informa (`blocking: false`).
- `--activa` solo lee.

No acepta `--root` (regla 1): el destino sale de `vault_io.get_vault_root()`.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from vault_entorno import leer as _env
from vault.kernel import tiempo as _tiempo  # noqa: E402
from vault_errors import emit_error, wrap_main
from vault_io import atomic_write_json, get_vault_root, is_snapshot_path, write_report
from vault_lib import destino_mas_corto, indice_de_nombres, inventario_de_nombres
from vault_registry import secciones_del_vault
from vault_write import vault_write

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from vault.autoria.banderas import (  # noqa: E402
    ESTADOS_BANDERA,
    TIPOS_BANDERA,
    levantar_bandera,
    listar_banderas,
)
from vault.autoria.repositorio import RepositorioAutoria  # noqa: E402
from vault.autoria.ronda import leer_activa, nuevo_round_id, ruta_activa  # noqa: E402
from vault.kernel import construir  # noqa: E402
from vault.kernel.contrato_nota import CAMPOS  # noqa: E402
from vault.kernel.enumeracion import notas_en_disco  # noqa: E402
from vault.kernel.frontmatter_parsing import FrontmatterParseError, parse_frontmatter  # noqa: E402
from vault.kernel.safety import scan_poison  # noqa: E402

TOOL = "vault_ronda"
SECCION_SESIONES = "04_Sessions"


def _ahora() -> str:
    return _tiempo.instante_s()


def _activa_o_error():
    try:
        return leer_activa(get_vault_root()), None
    except ValueError as exc:
        return None, emit_error(
            TOOL, "DATA_FILE_CORRUPT", str(exc),
            pista="revisar 00_System/ronda-activa.json; si la ronda no sigue en curso, borrarlo",
        )


def activa() -> Dict[str, Any]:
    ronda, error = _activa_o_error()
    if error:
        return error
    return {"ok": True, "tool": TOOL, "action": "activa", "active": ronda is not None,
            "round": ronda, **write_report()}


def _rechazo_si_ejecutor(accion: str):
    """SP-05: el perfil `ejecutor` solo consulta y levanta banderas (`--flag`/`--flags`)."""
    rol = str(_env("VAULT_MCP_ROL") or "").strip().lower()
    if rol == "ejecutor":
        return emit_error(
            TOOL,
            "PERMISSION_DENIED",
            f"SP-05: el perfil `ejecutor` no puede ejecutar `--{accion}` en `vault_ronda`; "
            "solo puede consultar (`--activa`, `--flags`) y levantar señales (`--flag`).",
        )
    return None


def abrir(agente: str, objetivo: str) -> Dict[str, Any]:
    denegado = _rechazo_si_ejecutor("abrir")
    if denegado:
        return denegado
    agente, objetivo = (agente or "").strip(), (objetivo or "").strip()
    if not agente or not objetivo:
        return emit_error(TOOL, "MISSING_REQUIRED_ARG",
                          "--abrir necesita --agente y --objetivo no vacíos")
    bloqueantes_poison = [
        f for f in scan_poison(objetivo, "ronda:objetivo")
        if f.severity in ("critical", "high")
    ]
    if bloqueantes_poison:
        return {
            **emit_error(TOOL, "POISON_DETECTED", bloqueantes_poison[0].detail),
            "findings": [f.to_dict() for f in bloqueantes_poison],
        }
    ronda, error = _activa_o_error()
    if error:
        return error
    if ronda:
        return {**emit_error(TOOL, "ROUND_ALREADY_ACTIVE",
                             f"la ronda {ronda['round_id']} sigue abierta"),
                "round": ronda}
    ronda = {"round_id": nuevo_round_id(), "agent": agente, "objective": objetivo,
             "opened_at": _ahora()}
    atomic_write_json(ruta_activa(get_vault_root()), ronda)
    return {"ok": True, "tool": TOOL, "action": "abrir", "round": ronda, **write_report()}


def notas_de_la_ronda(round_id: str) -> List[str]:
    """Las notas que llevan `round_id`, por ruta relativa y en orden.

    El frontmatter se lee con el dueño (`parse_frontmatter` del núcleo, que
    lanza en vez de devolver vacío, AP-61); una nota que no se deja leer no es
    de ninguna ronda, y la sanación es de `vault_frontmatter_heal`, no de esta
    tool.
    """
    raiz = get_vault_root()
    encontradas = []
    for nota in notas_en_disco(raiz, secciones_del_vault(raiz), incluir_indices=False):
        try:
            datos = parse_frontmatter(nota.read_text(encoding="utf-8"))
        except (FrontmatterParseError, OSError, UnicodeDecodeError):
            continue
        if datos.get("round_id") == round_id:
            encontradas.append(nota.relative_to(raiz).as_posix())
    return sorted(encontradas)


def comprobaciones_de_salida(round_id: str, notas: List[str]) -> Dict[str, Any]:
    """Criterio de salida de la ronda sobre lo que escribió (G-06, PR-G4).

    Acotado a `notas`, así que es barato y solo usa piezas del núcleo que viajan
    en la wheel: los campos `requerido` del contrato de nota (`contrato_nota`)
    que le faltan a cada nota —una nota retocada a mano a media ronda los
    pierde—, el veneno crítico o alto que quedó escrito y las banderas `open`
    que la ronda levantó. El escaneo de normas de `vault_norms` no entra: es
    meta-estándar y no viaja en la wheel. Por ahora **informa y no bloquea**
    (`blocking: false`): se vuelve bloqueante tras una ronda de observación,
    como decidió la auditoría de gobierno.
    """
    raiz = get_vault_root()
    requeridos = [c for c, d in CAMPOS.items()
                  if d["nivel"] == "requerido" and "contenido" in d["clases"]]
    contrato: List[Dict[str, Any]] = []
    veneno: List[Dict[str, Any]] = []
    for rel in notas:
        try:
            texto = (raiz / rel).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            contrato.append({"path": rel, "missing": ["<ilegible>"]})
            continue
        try:
            fm = parse_frontmatter(texto)
        except FrontmatterParseError:
            fm = {}
        faltan = [c for c in requeridos if fm.get(c) in (None, "", [])]
        if faltan:
            contrato.append({"path": rel, "missing": faltan})
        graves = [f for f in scan_poison(texto, rel) if f.severity in ("critical", "high")]
        if graves:
            # Solo ruta y recuento: el detalle repetiría el veneno en la nota de sesión.
            veneno.append({"path": rel, "findings": len(graves)})
    listado = listar_banderas(RepositorioAutoria(construir(raiz)), status="open")
    banderas = sorted(f["flag_id"] for f in listado.get("flags") or []
                      if f.get("round_id") == round_id)
    return {
        "blocking": False,
        "notes_checked": len(notas),
        "contract_findings": contrato,
        "poison_findings": veneno,
        "open_flags": banderas,
        "clean": not (contrato or veneno or banderas),
    }


def _cuerpo(ronda: Dict[str, Any], resumen: str, notas: List[str], cerrada: str,
            salida: Dict[str, Any] | None = None) -> str:
    lineas = [
        f"# Ronda {ronda['round_id']}",
        "",
        f"- **Agente:** {ronda['agent']}",
        f"- **Objetivo:** {ronda['objective']}",
        f"- **Abierta:** {ronda['opened_at']}",
        f"- **Cerrada:** {cerrada}",
        "",
        "## Resumen",
        "",
        resumen,
        "",
        "## Notas escritas en la ronda",
        "",
    ]
    if notas:
        # El enlace más corto que resuelve a esa nota y a ninguna otra, con el
        # criterio de Obsidian (AP-44): un `[[nombre]]` repetido apuntaría a la
        # que el editor elija.
        relativas, alias_por_ruta = inventario_de_nombres(get_vault_root(), is_snapshot_path)
        indice = indice_de_nombres(relativas, alias_por_ruta)
        lineas += [f"- [[{destino_mas_corto(n, indice)}]] — `{n}`" for n in notas]
    else:
        lineas.append("Ninguna nota lleva el `round_id` de esta ronda.")
    if salida is not None:
        lineas += ["", "## Comprobaciones de salida", ""]
        if salida["clean"]:
            lineas.append("Sin hallazgos: contrato completo, sin veneno ni banderas abiertas.")
        for h in salida["contract_findings"]:
            lineas.append(f"- Faltan campos del contrato en `{h['path']}`: {', '.join(h['missing'])}")
        for h in salida["poison_findings"]:
            lineas.append(f"- Veneno crítico o alto en `{h['path']}` ({h['findings']} hallazgos)")
        if salida["open_flags"]:
            lineas.append(f"- Banderas abiertas de la ronda: {', '.join(salida['open_flags'])}")
    return "\n".join(lineas) + "\n"


def duracion_de_la_ronda(abierta: Any, momento) -> Optional[str]:
    """Minutos entre `opened_at` y `momento`, como `"N min"` (la forma de
    `vault_runbook_log --duration`).

    Sin un `opened_at` legible no hay dato y no se inventa uno (AP-45): la
    Session sale sin `duration`, como una escrita a mano con `vault_write`.
    Un reloj que retrocede da 0, no una duración negativa.
    """
    inicio = _tiempo.leer(abierta)
    if inicio is None:
        return None
    minutos = max(0, int((momento - inicio).total_seconds() // 60))
    return f"{minutos} min"


def cerrar(resumen: str) -> Dict[str, Any]:
    denegado = _rechazo_si_ejecutor("cerrar")
    if denegado:
        return denegado
    resumen = (resumen or "").strip()
    if not resumen:
        return emit_error(TOOL, "MISSING_REQUIRED_ARG", "--cerrar necesita un --resumen no vacío")
    bloqueantes_poison = [
        f for f in scan_poison(resumen, "ronda:resumen")
        if f.severity in ("critical", "high")
    ]
    if bloqueantes_poison:
        return {
            **emit_error(TOOL, "POISON_DETECTED", bloqueantes_poison[0].detail),
            "findings": [f.to_dict() for f in bloqueantes_poison],
        }
    ronda, error = _activa_o_error()
    if error:
        return error
    if not ronda:
        return emit_error(TOOL, "ROUND_NOT_ACTIVE", "no hay ninguna ronda abierta")
    notas = notas_de_la_ronda(ronda["round_id"])
    salida = comprobaciones_de_salida(ronda["round_id"], notas)
    # Un solo instante para el cuerpo y para `duration`: si se tomaran dos,
    # la nota podría decir una hora de cierre y medir otra (RDD-13, ADR-0006).
    momento = _tiempo.ahora()
    meta = {"agent": ronda["agent"], "round_id": ronda["round_id"]}
    duracion = duracion_de_la_ronda(ronda.get("opened_at"), momento)
    if duracion is not None:
        meta["duration"] = duracion
    escrita = vault_write(
        SECCION_SESIONES, f"Ronda {ronda['round_id']}",
        _cuerpo(ronda, resumen, notas, _tiempo.instante_s(momento), salida),
        tags=["ronda", "session-log"],
        meta=meta,
    )
    if not escrita.get("ok"):
        # La ronda sigue abierta: cerrarla sin su nota borraría el único sitio
        # que dice qué se escribió en ella.
        return {**escrita, "tool": TOOL, "round": ronda}
    ruta_activa(get_vault_root()).unlink()
    return {"ok": True, "tool": TOOL, "action": "cerrar", "round": ronda,
            "session_note": escrita.get("path"), "notes": notas, "closed": True,
            "exit_checks": salida,
            **write_report()}


def levantar_senal(
    kind: str,
    observed: str,
    proposed_fix: str = "",
    target_note: str = "",
    trace_ref: str = "",
    agent: str = "",
) -> Dict[str, Any]:
    """Levanta una bandera no bloqueante FLAG-NNN en 00_System/.flags.jsonl (SPEC-04, SP-05).

    Operación segura para el perfil `ejecutor`: nunca modifica notas canónicas.
    """
    repo = RepositorioAutoria(construir(get_vault_root()))
    res = levantar_bandera(
        repo,
        kind=kind,
        observed=observed,
        proposed_fix=proposed_fix,
        target_note=target_note,
        trace_ref=trace_ref,
        agent=agent,
    )
    if not res.get("ok"):
        return {
            **emit_error(TOOL, str(res.get("error_code") or "INVALID_INPUT"), str(res.get("message") or "")),
            **({"findings": res["findings"]} if res.get("findings") else {}),
        }
    return {"ok": True, "tool": TOOL, "action": "flag", **res, **write_report()}


def listar_senales(status: str = "", kind: str = "") -> Dict[str, Any]:
    """Lista las banderas registradas en 00_System/.flags.jsonl (SP-05)."""
    repo = RepositorioAutoria(construir(get_vault_root()))
    res = listar_banderas(repo, status=status or None, kind=kind or None)
    if not res.get("ok"):
        return emit_error(TOOL, str(res.get("error_code") or "INVALID_INPUT"), str(res.get("message") or ""))
    return {"ok": True, "tool": TOOL, "action": "flags", **res, **write_report()}


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Abre, consulta y cierra la ronda de trabajo de un agente; gestiona banderas SP-05",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Ejemplos:
  python vault_ronda.py --activa
  python vault_ronda.py --abrir --agente claude --objetivo "sanar 10_Migrated"
  python vault_ronda.py --cerrar --resumen "tres notas canónicas y dos supersedidas"
  python vault_ronda.py --flag --kind schema_drift --observed "Columna renamed" --target-note "08_Runbooks/etl.md"
  python vault_ronda.py --flags --status open
""",
        allow_abbrev=False,
    )
    accion = parser.add_mutually_exclusive_group()
    accion.add_argument("--abrir", action="store_true", help="Abrir una ronda nueva")
    accion.add_argument("--cerrar", action="store_true", help="Cerrar la ronda abierta")
    accion.add_argument("--activa", action="store_true", help="Consultar la ronda abierta (por defecto)")
    accion.add_argument("--flag", action="store_true", help="Levantar una bandera no bloqueante FLAG-NNN (SP-05)")
    accion.add_argument("--flags", action="store_true", help="Listar banderas registradas en 00_System/.flags.jsonl")
    parser.add_argument("--agente", default="", help="Quién abre la ronda o levanta la bandera")
    parser.add_argument("--objetivo", default="", help="Para qué se abre (con --abrir)")
    parser.add_argument("--resumen", default="", help="Qué se hizo (con --cerrar)")
    parser.add_argument("--kind", default="", choices=["", *TIPOS_BANDERA], help="Tipo de bandera (con --flag / --flags)")
    parser.add_argument("--observed", default="", help="Evidencia observada (con --flag)")
    parser.add_argument("--proposed-fix", default="", help="Ajuste propuesto para el curador (con --flag)")
    parser.add_argument("--target-note", default="", help="Nota objetivo sugerida relativa al vault (con --flag)")
    parser.add_argument("--trace-ref", default="", help="Referencia de traza o ejecución (con --flag)")
    parser.add_argument("--status", default="", choices=["", *ESTADOS_BANDERA], help="Filtrar banderas por estado (con --flags)")
    args = parser.parse_args()

    if args.abrir:
        result = abrir(args.agente, args.objetivo)
    elif args.cerrar:
        result = cerrar(args.resumen)
    elif args.flag:
        result = levantar_senal(
            kind=args.kind,
            observed=args.observed,
            proposed_fix=args.proposed_fix,
            target_note=args.target_note,
            trace_ref=args.trace_ref,
            agent=args.agente,
        )
    elif args.flags:
        result = listar_senales(status=args.status, kind=args.kind)
    else:
        result = activa()
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(wrap_main(main, TOOL))
