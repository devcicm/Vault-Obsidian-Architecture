#!/usr/bin/env python3
"""
vault_incident_save.py — Registro de incidentes y post-mortems de producción.

Estándar aplicado:
  ISO 20000-1:2018 §8.6 — Incident management (clasificación P1–P4, ciclo de vida)
  ISO 22301:2019 §8.4   — Business continuity (RTO, RPO, BCDR)
  ISO/IEC 27001:2022 A.16 — Information security incident management

Escribe en: 02_Observability/incidents/{project}-{YYYY-MM-DD}-{slug}.md

Usage:
    python vault_incident_save.py --project my-api --title "API down" --severity P1
    python vault_incident_save.py --project my-api --title "DB latency spike" \
      --severity P2 --status resolved \
      --detected_at "2026-06-01T14:30:00Z" --resolved_at "2026-06-01T16:45:00Z" \
      --impact "Checkout flow degraded for 40% of users" \
      --root_cause "Index missing on orders table after migration" \
      --timeline '[{"time":"14:30","event":"Alert fired"},{"time":"14:45","event":"On-call paged"}]' \
      --action_items '["Add index monitoring","Review migration checklist"]'
"""

import argparse
import json
import sys
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from vault_errors import emit_error, wrap_main, proyecto_registrado
from vault_entorno import agente_por_defecto
from vault_lib import yaml_scalar, slug_acotado, utcnow
from vault_io import assert_within_vault, get_vault_root, write_report
from vault.autoria.nota_de_dominio import (
    conservar_secciones, escribir_nota_de_dominio, leer_previa,
)
from vault.kernel.normativa.transiciones_dominio import rechazo_de_transicion
from vault_norms_catalog import compute_norm_refs, status_frontmatter_lines
# El vocabulario se declara una vez y se consume, no se copia. Ver
# `vault_vocabulario.py` para el registro y su contexto dueño.
from vault_vocabulario import mapa as _mapa, opciones as _opciones
# Los `*_save` viven en `scripts/`; el paquete se importa desde la raiz.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from vault.autoria.frontmatter import Frontmatter  # noqa: E402
from vault.kernel.registry import assert_folder_owner  # noqa: E402
from vault.kernel.normativa.relaciones import decidida_por  # noqa: E402
from vault.kernel.contenido import nota_escalonada  # noqa: E402
from vault.kernel.proyectos import enlace_a_ficha  # noqa: E402

FOLDER = "02_Observability/incidents"
# G-5/C-6 (2026-12-12): el guard de ownership vive en import time, como
# prescribe su docstring: si otro tool reclama exclusividad sobre esta
# subcarpeta, la colision se declara al importar y no al escribir.
assert_folder_owner("vault_incident_save", FOLDER)

# ISO 20000-1 severity classification
SEVERITY_LEVELS = _mapa("prioridad", {
    "P1": {
        "label": "Critical",
        "description": "Producción caída — todos los usuarios afectados",
        "response_target": "15 min",
        "resolution_target": "4 h",
        "iso_ref": "ISO 20000-1:2018 §8.6.2",
    },
    "P2": {
        "label": "High",
        "description": "Funcionalidad mayor degradada — mayoría de usuarios afectados",
        "response_target": "30 min",
        "resolution_target": "8 h",
        "iso_ref": "ISO 20000-1:2018 §8.6.2",
    },
    "P3": {
        "label": "Medium",
        "description": "Funcionalidad parcial degradada — subconjunto de usuarios",
        "response_target": "2 h",
        "resolution_target": "24 h",
        "iso_ref": "ISO 20000-1:2018 §8.6.2",
    },
    "P4": {
        "label": "Low",
        "description": "Impacto menor — workaround disponible",
        "response_target": "8 h",
        "resolution_target": "72 h",
        "iso_ref": "ISO 20000-1:2018 §8.6.2",
    },
})

VALID_STATUS = [
    "detected",
    "investigating",
    "identified",
    "mitigating",
    "resolved",
    "closed",
    "post-mortem",
]




from vault_encoding import sanitize_content  # noqa: E402

def _slug(text: str) -> str:
    # Delega en el slug canónico (`vault_lib.slugify`). La copia que había
    # aquí divergía del resto: unas borraban los acentos, otras los dejaban
    # en el nombre de fichero. Una sola fuente, un solo nombre de nota.
    return slug_acotado(text, "dominio")


def _calc_ttd(detected_at: str, resolved_at: str) -> str:
    """Time to detect/resolve in human-readable format."""
    if not (detected_at and resolved_at):
        return "—"
    try:
        d = datetime.fromisoformat(detected_at.replace("Z", "+00:00"))
        r = datetime.fromisoformat(resolved_at.replace("Z", "+00:00"))
        delta = r - d
        hours, rem = divmod(int(delta.total_seconds()), 3600)
        mins = rem // 60
        return f"{hours}h {mins}m" if hours else f"{mins}m"
    except Exception:
        return "—"


def _ruta_de_la_nota(project: str, title: str, detected_at: Optional[str]) -> Path:
    """La nota del incidente: por fecha de detección, o la previa del título.

    Sin `detected_at`, una nota previa única del mismo proyecto y título es la
    que se actualiza; si no la hay (o hay varias), la de hoy.
    """
    carpeta = get_vault_root() / FOLDER
    slug = _slug(title)
    if detected_at:
        return carpeta / f"{project}-{detected_at[:10]}-{slug}.md"
    fecha = "[0-9]" * 4 + "-" + "[0-9]" * 2 + "-" + "[0-9]" * 2
    previas = sorted(carpeta.glob(f"{project}-{fecha}-{slug}.md"))
    if len(previas) == 1:
        return previas[0]
    return carpeta / f"{project}-{utcnow()[:10]}-{slug}.md"


def vault_incident_save(
    project: str,
    title: str,
    severity: Optional[str] = None,
    status: Optional[str] = None,
    detected_at: Optional[str] = None,
    resolved_at: Optional[str] = None,
    impact: Optional[str] = None,
    root_cause: Optional[str] = None,
    timeline: Optional[List[Dict]] = None,
    action_items: Optional[List[str]] = None,
    affected_services: Optional[List[str]] = None,
    rto: Optional[str] = None,
    rpo: Optional[str] = None,
    agent: str = "claude",
    decided_by: Optional[List[str]] = None,
    reopen_reason: Optional[str] = None,
) -> Dict[str, Any]:
    # Re-guardar es actualizar (ADR de campos conservados): lo que la llamada
    # no pasa (None) conserva el valor de la nota previa; pasarlo vacío lo
    # borra. Sin --detected_at se actualiza la nota previa del mismo título.
    path = _ruta_de_la_nota(project, title, detected_at)
    previa = leer_previa(path)
    if previa is not None:
        detected_at = detected_at or previa.campo("detected_at")
        severity = severity or previa.campo("severity")
    estado_previo = previa.estado_de_dominio("vault_incident_save") if previa else None
    severity = (severity or "P3").upper()
    status = status or estado_previo or "detected"
    if severity not in SEVERITY_LEVELS:
        return {
            "ok": False,
            "error_code": "INVALID_SEVERITY",
            "message": f"severity debe ser P1, P2, P3 o P4. Recibido: {severity}",
            "recovery": {"hint": "Usar --severity P1|P2|P3|P4"},
        }

    if status not in VALID_STATUS:
        return {
            "ok": False,
            "error_code": "INVALID_STATUS",
            "message": f"status inválido: {status}",
            "recovery": {"hint": f"Valores válidos: {', '.join(VALID_STATUS)}"},
        }

    rechazo = rechazo_de_transicion("vault_incident_save", estado_previo, status,
                                    reopen_reason)
    if rechazo:
        return {**emit_error("vault_incident_save", "illegal_status_transition",
                             rechazo["message"]), **rechazo["datos"]}
    reabre = bool(reopen_reason) and estado_previo not in (None, status)
    if previa is not None:
        # Reabrir deja sin resolver lo que se resolvió: el `resolved_at`
        # previo no se hereda.
        if resolved_at is None and not reabre:
            resolved_at = previa.campo("resolved_at")
        reopen_reason = reopen_reason or previa.campo("reopen_reason")

    now = utcnow()
    detected_at = detected_at or now
    sev_info = SEVERITY_LEVELS[severity]
    mttr = _calc_ttd(detected_at, resolved_at) if resolved_at else "—"

    servicios_sin_pasar = affected_services is None
    secciones_previas = [t for t, v in (
        ("Impacto", impact), ("Causa raíz (RCA)", root_cause),
        ("Timeline del incidente", timeline),
        ("Action items (post-mortem)", action_items)) if v is None]
    # Lo que ninguna llamada escribe lo escribe una persona: se conserva siempre.
    secciones_previas += ["Análisis de causa raíz — 5 Whys", "Lecciones aprendidas"]
    timeline = timeline or []
    action_items = action_items or []
    affected_services = affected_services or []

    # Build content
    timeline_md = (
        "\n".join(
            f"| {e.get('time', '—')} | {e.get('event', '')} | {e.get('who', '')} |"
            for e in timeline
        )
        or "| — | Sin eventos registrados | |"
    )

    actions_md = (
        "\n".join(f"- [ ] {a}" for a in action_items) or "— Pendiente de definir"
    )
    services_md = ", ".join(f"`{s}`" for s in affected_services) or "— No especificados"
    rto_md = rto or sev_info["resolution_target"]
    rpo_md = rpo or "—"
    if previa is not None:
        if servicios_sin_pasar:
            services_md = previa.fila("Servicios afectados") or services_md
        if rto is None:
            rto_md = previa.fila("RTO objetivo") or rto_md
        if rpo is None:
            rpo_md = previa.fila("RPO objetivo") or rpo_md

    # nota-escalonada S4: an incident is an event record; it names its parent.
    lead = f"Incidente {severity} del proyecto {enlace_a_ficha(project)}, en estado `{status}`."
    body = nota_escalonada(f"Incidente: {title}", lead) + f"""
> **{severity} — {sev_info["label"]}**: {sev_info["description"]}
> ISO 20000-1:2018 §8.6 | ISO 22301:2019 §8.4

## Datos del incidente

| Campo | Valor |
|---|---|
| **Severidad** | {severity} — {sev_info["label"]} |
| **Status** | {status} |
| **Detectado** | {detected_at} |
| **Resuelto** | {resolved_at or "— En curso"} |
| **MTTR** | {mttr} |
| **Servicios afectados** | {services_md} |
| **RTO objetivo** | {rto_md} |
| **RPO objetivo** | {rpo_md} |
| **Target respuesta (ISO 20000)** | {sev_info["response_target"]} |
| **Target resolución (ISO 20000)** | {sev_info["resolution_target"]} |

## Impacto

{impact or "_Pendiente de documentar el impacto en usuarios y negocio._"}

## Timeline del incidente

| Hora | Evento | Responsable |
|---|---|---|
{timeline_md}

## Causa raíz (RCA)

{root_cause or "_Pendiente de análisis de causa raíz._"}

## Action items (post-mortem)

{actions_md}

## Análisis de causa raíz — 5 Whys

1. ¿Por qué ocurrió el incidente? _Pendiente_
2. ¿Por qué ocurrió la causa anterior? _Pendiente_
3. ¿Por qué ocurrió la causa anterior? _Pendiente_
4. ¿Por qué ocurrió la causa anterior? _Pendiente_
5. ¿Por qué ocurrió la causa anterior? _Pendiente_

## Métricas del incidente

| Métrica | Valor |
|---|---|
| Time to Detect (TTD) | — |
| Time to Mitigate (TTM) | — |
| Time to Resolve (TTR / MTTR) | {mttr} |
| Usuarios afectados | — |
| Pérdida estimada | — |

## Lecciones aprendidas

_Qué salió bien, qué salió mal, qué hacer diferente._

## Referencias

- ISO 20000-1:2018 §8.6 — Incident and service request management
- ISO 22301:2019 §8.4 — Business continuity procedures
- ISO/IEC 27001:2022 A.16 — Information security incident management
"""

    norm_refs = compute_norm_refs(FOLDER, body, [])
    fm_lines = Frontmatter()
    fm_lines.set("title", f"Incidente: {title}")
    fm_lines.set("id", uuid.uuid4())
    fm_lines.set("createdAt", now)
    fm_lines.set("updatedAt", now)
    fm_lines.set("tags", ['incident', project, severity.lower(), status])
    fm_lines.set("norm_refs", norm_refs)
    fm_lines.set("project", project, texto=True)
    fm_lines.set("severity", severity)
    fm_lines.lineas(status_frontmatter_lines("vault_incident_save", status))
    fm_lines.set("detected_at", detected_at)
    fm_lines.set("resolved_at", resolved_at or '')
    fm_lines.set("mttr", mttr)
    if reopen_reason:
        fm_lines.set("reopen_reason", reopen_reason, texto=True)
    fm_lines.set("iso_standard", "ISO 20000-1:2018 §8.6")
    fm_lines.set("iso_bcm", "ISO 22301:2019 §8.4")
    fm_lines.set("cia_integrity", "high")
    fm_lines.set("cia_availability", "high")
    fm_lines.set("cia_sensitivity", "internal")
    fm_lines.set("agent", agent)
    # P2b (RDD-8): la decisión de la que nace la nota, como relación
    # tipada `decided_by` (ADR-0009). Sin --decided_by, un re-guardado
    # conserva la de la nota previa.
    relaciones = decidida_por(decided_by) if decided_by else None
    if relaciones is None and previa is not None:
        previas = previa.fm.get("relations")
        relaciones = previas if isinstance(previas, dict) and previas else None
    if relaciones:
        fm_lines.set("relations", relaciones)
    full = conservar_secciones(fm_lines.render() + "\n\n" + body, previa,
                               secciones_previas)

    path = _ruta_de_la_nota(project, title, detected_at)
    path.parent.mkdir(parents=True, exist_ok=True)
    assert_within_vault(path, get_vault_root())
    escribir_nota_de_dominio(path, sanitize_content(full, dry_run=False)[0],
                                         campos=("detected_at",),
                                         patrones_cuerpo=(
                                             r"^\| \*\*Detectado\*\* \| .*$",))

    # El indice de seccion lo dispara el write path del kernel
    # (`vault_io._auto_section_index`) en cuanto se escribe la nota. La
    # llamada explicita que habia aqui lo regeneraba una segunda vez con
    # el mismo contenido: trabajo duplicado que ademas se contaba como
    # escritura en el envelope.

    return {
        "ok": True,
        **write_report(),
        "path": str(path.relative_to(get_vault_root())).replace("\\", "/"),
        "project": project,
        "severity": severity,
        "severity_label": sev_info["label"],
        "status": status,
        "previous_status": estado_previo,
        "mttr": mttr,
        "action_items_count": len(action_items),
        "iso_standard": "ISO 20000-1:2018 §8.6 / ISO 22301:2019 §8.4",
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="vault_incident_save — Registra incidentes y post-mortems (ISO 20000-1 / ISO 22301)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Ejemplos:
  # Incidente abierto
  python vault_incident_save.py --project my-api --title "API down" --severity P1

  # Incidente resuelto con post-mortem
  python vault_incident_save.py --project my-api \\
    --title "DB latency spike" --severity P2 --status resolved \\
    --detected_at "2026-06-01T14:30:00Z" --resolved_at "2026-06-01T16:45:00Z" \\
    --impact "Checkout degradado 40% usuarios" \\
    --root_cause "Index faltante tras migración" \\
    --timeline '[{"time":"14:30","event":"Alert fired","who":"PagerDuty"}]' \\
    --action_items '["Agregar monitoreo de índices","Revisar checklist de migraciones"]'
""",
        allow_abbrev=False,
    )
    parser.add_argument("--project", type=proyecto_registrado("vault_incident_save"), required=True,
                        help="Proyecto registrado al que pertenece el incidente")
    parser.add_argument("--title", required=True)
    parser.add_argument("--severity", default=None, choices=_opciones("prioridad"),
                        help="Severidad (default: la de la nota previa, o P3)")
    parser.add_argument("--status", default=None, choices=VALID_STATUS,
                        help="Fase del ciclo de vida del incidente (default: la de la nota previa, "
                             "o detected). La transición se valida contra la tabla AP-41")
    parser.add_argument("--reopen_reason", default=None,
                        help="Motivo obligatorio para reabrir un incidente resuelto o cerrado (AP-41)")
    parser.add_argument("--detected_at",
                        help="Momento de detección en ISO 8601, p. ej. 2026-06-01T14:30:00Z; por defecto, ahora. Su fecha encabeza el nombre de la nota")
    parser.add_argument("--resolved_at",
                        help="Momento de resolución en ISO 8601; con --detected_at calcula el MTTR. Vacío deja el incidente en curso")
    parser.add_argument("--impact", default=None,
                        help="Impacto en usuarios y negocio (markdown); sin pasar conserva el previo, "
                             "vacío queda pendiente")
    parser.add_argument("--root_cause", default=None,
                        help="Causa raíz (markdown); sin pasar conserva la previa, vacío queda "
                             "pendiente de análisis")
    parser.add_argument("--timeline", default=None,
                        help="Array JSON de eventos; sin pasar conserva el timeline previo")
    parser.add_argument("--action_items", default=None,
                        help="Array JSON de acciones; sin pasar conserva las previas")
    parser.add_argument("--affected_services", default=None,
                        help="Array JSON de servicios afectados, p. ej. '[\"checkout\",\"api\"]'")
    parser.add_argument("--rto", default=None,
                        help="RTO objetivo; vacío usa el objetivo de resolución de la severidad")
    parser.add_argument("--rpo", default=None,
                        help="RPO objetivo, p. ej. '15 min'")
    parser.add_argument("--decided_by", default=None,
                        help="Decisiones (ADR) de las que nace la nota, separadas por comas (stem, ruta o [[enlace]]): se escribe relations.decided_by")
    parser.add_argument("--agent", default=agente_por_defecto(),
                        help="Agente que firma la nota (default: VAULT_AGENT o claude)")

    args = parser.parse_args()
    try:
        timeline = None if args.timeline is None else json.loads(args.timeline)
        action_items = None if args.action_items is None else json.loads(args.action_items)
        affected_services = (None if args.affected_services is None
                             else json.loads(args.affected_services))
    except json.JSONDecodeError as e:
        print(
            json.dumps({"ok": False, "error_code": "INVALID_JSON", "message": str(e)}, ensure_ascii=False)
        )
        return 1

    result = vault_incident_save(
        project=args.project,
        title=args.title,
        severity=args.severity,
        status=args.status,
        detected_at=args.detected_at,
        resolved_at=args.resolved_at,
        impact=args.impact,
        root_cause=args.root_cause,
        timeline=timeline,
        action_items=action_items,
        affected_services=affected_services,
        rto=args.rto,
        rpo=args.rpo,
        agent=args.agent,
        decided_by=[d for d in (args.decided_by or "").split(",") if d.strip()] or None,
        reopen_reason=args.reopen_reason,
    )
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0 if result.get("ok") else 1


if __name__ == "__main__":
    sys.exit(wrap_main(main, "vault_incident_save"))
