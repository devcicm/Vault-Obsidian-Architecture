#!/usr/bin/env python3
"""
vault_ncr_save.py — No Conformidades y Acciones Correctivas (ISO 9001:2015).

Estándar aplicado:
  ISO 9001:2015 §10.2  — Non-conformity and corrective action
  ISO 9001:2015 §9.2   — Internal audit (detecta NCRs)
  ISO/IEC 25010:2023   — Quality in use (criterios de no conformidad)

Una NCR documenta un desvío de un requisito — de calidad, proceso, entrega o auditoría.
Las acciones correctivas abordan la causa raíz para prevenir recurrencia.

IDs auto-generados: NCR-YYYY-NNN

Escribe en: 02_Observability/quality/{project}-{YYYY}-{slug}.md

Usage:
    python vault_ncr_save.py --project my-api \\
      --title "API no valida input en endpoint /search" \\
      --ncr_type process --severity major \\
      --detected_by internal \\
      --description "El endpoint /search acepta queries SQL sin sanitizar" \\
      --root_cause "No se aplicó el estándar de validación definido en SP-01" \\
      --corrective_actions '["Añadir validación con Zod","Agregar test de regresión","Revisar todos los endpoints"]'

    python vault_ncr_save.py --project my-api \\
      --title "Deploy sin smoke tests" \\
      --ncr_type process --severity minor \\
      --detected_by audit \\
      --immediate_action "Rollback a versión anterior"
"""

import argparse
import json
import sys
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

from vault_errors import emit_error, wrap_main, proyecto_registrado
from vault_entorno import agente_por_defecto
from vault_lib import yaml_scalar, slug_acotado, utcnow
from vault_io import assert_within_vault, get_vault_root, owner_por_defecto, write_report
from vault.kernel.registry import OWNER_SIN_ASIGNAR, assert_folder_owner
from vault.autoria.nota_de_dominio import (
    conservar_secciones, escribir_nota_de_dominio, leer_previa, reemplazar_seccion,
)
from vault.kernel.normativa.transiciones_dominio import rechazo_de_transicion
from vault_norms_catalog import compute_norm_refs, status_frontmatter_lines
# Los `*_save` viven en `scripts/`; el paquete se importa desde la raiz.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from vault.autoria.frontmatter import Frontmatter  # noqa: E402
from vault.kernel.normativa.relaciones import decidida_por  # noqa: E402
from vault.kernel.contenido import nota_escalonada  # noqa: E402
from vault.kernel.proyectos import enlace_a_ficha  # noqa: E402

FOLDER = "02_Observability/quality"
# G-5/C-6 (2026-12-12): el guard de ownership vive en import time, como
# prescribe su docstring: si otro tool reclama exclusividad sobre esta
# subcarpeta, la colision se declara al importar y no al escribir.
assert_folder_owner("vault_ncr_save", FOLDER)

NCR_TYPES: Dict[str, str] = {
    "product": "El producto/software no cumple con requisitos funcionales o de calidad",
    "process": "Un proceso no se ejecutó según el procedimiento definido",
    "service": "El servicio entregado no cumplió con el SLA o requisitos del cliente",
    "documentation": "Documentación faltante, incorrecta o desactualizada",
    "audit": "Hallazgo de auditoría interna o externa",
}

SEVERITY_LEVELS: Dict[str, str] = {
    "critical": "Fallo que impacta directamente la seguridad, conformidad legal o entrega al cliente",
    "major": "Desvío significativo que requiere acción correctiva antes de continuar",
    "minor": "Desvío menor que no impide operación pero debe corregirse",
    "observation": "Oportunidad de mejora — no es non-conformidad estricta",
}

DETECTED_BY = [
    "audit",
    "customer",
    "internal",
    "automated",
    "security_scan",
    "code_review",
]
VALID_STATUS = ["open", "in_progress", "pending_verification", "closed", "cancelled"]




from vault_encoding import sanitize_content  # noqa: E402

def _slug(text: str) -> str:
    # Delega en el slug canónico (`vault_lib.slugify`). La copia que había
    # aquí divergía del resto: unas borraban los acentos, otras los dejaban
    # en el nombre de fichero. Una sola fuente, un solo nombre de nota.
    return slug_acotado(text, "dominio")


def _ncr_id(date_str: str) -> str:
    year = date_str[:4]
    import random

    return f"NCR-{year}-{random.randint(100, 999)}"


def _cia_from_severity(severity: str, ncr_type: str) -> Dict[str, str]:
    if severity == "critical":
        return {
            "integrity": "high",
            "availability": "high",
            "sensitivity": "restricted",
        }
    if severity == "major":
        return {
            "integrity": "high",
            "availability": "medium",
            "sensitivity": "internal",
        }
    return {"integrity": "medium", "availability": "medium", "sensitivity": "internal"}


def _ruta_de_la_nota(project: str, title: str) -> Path:
    """La NCR del título: la previa (de cualquier mes) si hay una, o la de este mes."""
    carpeta = get_vault_root() / FOLDER
    base, slug = _slug(project), _slug(title)
    mes = "[0-9]" * 4 + "-" + "[0-9]" * 2
    previas = sorted(carpeta.glob(f"{base}-{mes}-{slug}.md"))
    if len(previas) == 1:
        return previas[0]
    return carpeta / f"{base}-{utcnow()[:7]}-{slug}.md"


def vault_ncr_save(
    project: str,
    title: str,
    ncr_type: Optional[str] = None,
    severity: Optional[str] = None,
    detected_by: Optional[str] = None,
    description: Optional[str] = None,
    root_cause: Optional[str] = None,
    immediate_action: Optional[str] = None,
    corrective_actions: Optional[List[str]] = None,
    target_date: Optional[str] = None,
    status: Optional[str] = None,
    owner: Optional[str] = None,
    related_requirement: Optional[str] = None,
    agent: str = "claude",
    decided_by: Optional[List[str]] = None,
    reopen_reason: Optional[str] = None,
) -> Dict[str, Any]:
    # Re-guardar es actualizar (ADR de campos conservados): lo no pasado
    # (None) conserva el valor previo; pasarlo vacío lo borra.
    path = _ruta_de_la_nota(project, title)
    previa = leer_previa(path)
    estado_previo = previa.estado_de_dominio("vault_ncr_save") if previa else None
    if previa is not None:
        ncr_type = ncr_type or previa.campo("ncr_type")
        severity = severity or previa.campo("severity")
        detected_by = detected_by or previa.campo("detected_by")
        if owner is None:
            owner = previa.campo("owner")
        if target_date is None:
            target_date = previa.campo("target_date")
        if related_requirement is None:
            fila = previa.fila("Requisito relacionado")
            related_requirement = None if (fila or "").startswith("—") else fila
    motivo_nuevo = reopen_reason
    if previa is not None and reopen_reason is None:
        reopen_reason = previa.campo("reopen_reason")
    ncr_type = ncr_type or "process"
    severity = severity or "major"
    detected_by = detected_by or "internal"
    status = status or estado_previo or "open"
    # ADR-0007: el dueño por defecto es el del vault, y el que se escribe en
    # el cuerpo es el mismo que acaba en el frontmatter. `sin-asignar` es un
    # hueco, no una persona: se pinta como «Sin asignar». Sin esto, la nota
    # nacía con «— Sin asignar» y la segunda guarda leía `sin-asignar` del
    # disco y cambiaba el cuerpo (test_saves_escalonados, 2026-12-02).
    if owner is None:
        owner = owner_por_defecto()
    if owner == OWNER_SIN_ASIGNAR:
        owner = ""
    owner = owner or ""
    target_date = target_date or ""
    related_requirement = related_requirement or ""
    secciones_previas = [t for t, v in (
        ("Descripción (ISO 9001 §10.2.1.a)", description),
        ("Acción inmediata / Contención (ISO 9001 §10.2.1.b)", immediate_action),
        ("Análisis de causa raíz (ISO 9001 §10.2.1.c)", root_cause),
        ("Acciones correctivas (ISO 9001 §10.2.1.d)", corrective_actions)) if v is None]
    # Lo que ninguna llamada escribe lo escribe una persona: se conserva siempre.
    secciones_previas += ["Verificación de eficacia (ISO 9001 §10.2.1.f)",
                          "Lecciones aprendidas"]
    if ncr_type not in NCR_TYPES:
        return {
            "ok": False,
            "error_code": "INVALID_NCR_TYPE",
            "message": f"ncr_type debe ser: {', '.join(NCR_TYPES.keys())}",
        }
    if severity not in SEVERITY_LEVELS:
        return {
            "ok": False,
            "error_code": "INVALID_SEVERITY",
            "message": f"severity debe ser: {', '.join(SEVERITY_LEVELS.keys())}",
        }
    if detected_by not in DETECTED_BY:
        return {
            "ok": False,
            "error_code": "INVALID_DETECTED_BY",
            "message": f"detected_by debe ser: {', '.join(DETECTED_BY)}",
        }
    if status not in VALID_STATUS:
        return {
            "ok": False,
            "error_code": "INVALID_STATUS",
            "message": f"status debe ser: {', '.join(VALID_STATUS)}",
        }

    rechazo = rechazo_de_transicion("vault_ncr_save", estado_previo, status, motivo_nuevo)
    if rechazo:
        return {**emit_error("vault_ncr_save", "illegal_status_transition",
                             rechazo["message"]), **rechazo["datos"]}

    now = utcnow()
    ncr_id = (previa.campo("ncr_id") if previa else None) or _ncr_id(now)
    acciones_previas = None
    if corrective_actions is None and previa is not None:
        seccion = previa.seccion("Acciones correctivas (ISO 9001 §10.2.1.d)") or ""
        acciones_previas = sum(1 for linea in seccion.splitlines() if linea.startswith("- ["))
    corrective_actions = corrective_actions or []
    n_acciones = len(corrective_actions) if acciones_previas is None else acciones_previas
    cia = _cia_from_severity(severity, ncr_type)

    actions_md = (
        "\n".join(f"- [ ] {a}" for a in corrective_actions)
        or "— Sin acciones correctivas definidas aún"
    )

    # nota-escalonada S4: a nonconformity is an event record; it names its parent.
    lead = (f"No conformidad {ncr_id} de severidad {severity} del proyecto "
            f"{enlace_a_ficha(project)}, en estado `{status}`.")
    body = nota_escalonada(f"NCR: {title}", lead) + f"""
> **{ncr_id}** | {severity.upper()} — {SEVERITY_LEVELS[severity][:60]}
> ISO 9001:2015 §10.2 — Nonconformity and corrective action

## Datos de la no conformidad

| Campo | Valor |
|---|---|
| **ID** | {ncr_id} |
| **Tipo** | {ncr_type} — {NCR_TYPES[ncr_type][:60]} |
| **Severidad** | {severity.upper()} |
| **Detectada por** | {detected_by} |
| **Status** | {status} |
| **Propietario** | {owner or "— Sin asignar"} |
| **Fecha límite** | {target_date or "— Sin definir"} |
| **Requisito relacionado** | {related_requirement or "— No especificado"} |

## Descripción (ISO 9001 §10.2.1.a)

{description or "_Pendiente: describir qué se encontró fuera de conformidad y dónde._"}

## Acción inmediata / Contención (ISO 9001 §10.2.1.b)

{immediate_action or "_Pendiente: acción tomada para contener el problema inmediatamente._"}

## Análisis de causa raíz (ISO 9001 §10.2.1.c)

{root_cause or "_Pendiente: identificar la causa raíz usando 5-Whys, Ishikawa o similar._"}

### 5-Whys (completar si aplica)

1. ¿Por qué ocurrió la no conformidad? _Pendiente_
2. ¿Por qué ocurrió la causa anterior? _Pendiente_
3. ¿Por qué ocurrió la causa anterior? _Pendiente_
4. ¿Por qué? _Pendiente_
5. ¿Por qué? _Pendiente — esta es la causa raíz_

## Acciones correctivas (ISO 9001 §10.2.1.d)

{actions_md}

## Verificación de eficacia (ISO 9001 §10.2.1.f)

| Acción | Evidencia de cierre | Verificado por | Fecha |
|---|---|---|---|
| — | — | — | — |

## Lecciones aprendidas

_¿Qué cambio sistémico previene esta categoría de no conformidad en el futuro?_

## Historial

| Fecha | Actor | Cambio |
|---|---|---|
| {now[:10]} | {owner or agent} | NCR abierta |

## Referencias

- ISO 9001:2015 §10.2 — Nonconformity and corrective action
- ISO 9001:2015 §9.2 — Internal audit
- ISO/IEC 25010:2023 — Quality characteristics (criterios de conformidad)
"""

    norm_refs = compute_norm_refs(FOLDER, body, [])
    fm_lines = Frontmatter()
    fm_lines.set("title", f'NCR: {title}')
    fm_lines.set("id", uuid.uuid4())
    fm_lines.set("ncr_id", ncr_id)
    fm_lines.set("createdAt", now)
    fm_lines.set("updatedAt", now)
    fm_lines.set("tags", ['ncr', 'quality', project, ncr_type, severity])
    fm_lines.set("norm_refs", norm_refs)
    fm_lines.set("project", project, texto=True)
    fm_lines.set("ncr_type", ncr_type)
    fm_lines.set("severity", severity)
    fm_lines.set("detected_by", detected_by)
    fm_lines.lineas(status_frontmatter_lines("vault_ncr_save", status))
    fm_lines.set("owner", owner, vacio_citado=True)
    fm_lines.set("target_date", target_date, vacio_citado=True)
    fm_lines.set("corrective_actions_count", n_acciones)
    if reopen_reason:
        fm_lines.set("reopen_reason", reopen_reason, texto=True)
    fm_lines.set("iso_standard", "ISO 9001:2015 §10.2")
    fm_lines.set("cia_integrity", cia['integrity'])
    fm_lines.set("cia_availability", cia['availability'])
    fm_lines.set("cia_sensitivity", cia['sensitivity'])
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
    if previa is not None:
        # El historial es la memoria del ciclo: se conserva y crece una fila
        # por cada cambio de estado.
        historial = previa.seccion("Historial")
        if historial is not None:
            if estado_previo and estado_previo != status:
                cambio = f"{estado_previo} → {status}"
                if motivo_nuevo:
                    cambio += f" ({motivo_nuevo})"
                historial = historial.rstrip("\n") + f"\n| {now[:10]} | {owner or agent} | {cambio} |"
            full = reemplazar_seccion(full, "Historial", historial)
    path.parent.mkdir(parents=True, exist_ok=True)
    assert_within_vault(path, get_vault_root())
    escribir_nota_de_dominio(path, sanitize_content(full, dry_run=False)[0],
                                         campos=("ncr_id",),
                                         patrones_cuerpo=(
                                             r"^No conformidad NCR-\d{4}-\d+ .*$",
                                             r"^> \*\*NCR-.*$",
                                             r"^\| \*\*ID\*\* \| .*$",))
    # El indice de seccion lo dispara el write path del kernel
    # (`vault_io._auto_section_index`) en cuanto se escribe la nota. La
    # llamada explicita que habia aqui lo regeneraba una segunda vez con
    # el mismo contenido: trabajo duplicado que ademas se contaba como
    # escritura en el envelope.

    return {
        "ok": True,
        **write_report(),
        "path": str(path.relative_to(get_vault_root())).replace("\\", "/"),
        "ncr_id": ncr_id,
        "project": project,
        "ncr_type": ncr_type,
        "severity": severity,
        "status": status,
        "previous_status": estado_previo,
        "corrective_actions_count": n_acciones,
        "iso_standard": "ISO 9001:2015 §10.2",
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="vault_ncr_save — Registra no conformidades y acciones correctivas (ISO 9001:2015)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=f"""
Tipos NCR:   {", ".join(NCR_TYPES.keys())}
Severidades: {", ".join(SEVERITY_LEVELS.keys())}
Detectado por: {", ".join(DETECTED_BY)}

Ejemplos:
  python vault_ncr_save.py --project my-api \\
    --title "API no valida input en /search" \\
    --ncr_type process --severity major \\
    --detected_by internal \\
    --description "El endpoint acepta queries sin sanitizar" \\
    --root_cause "No se aplicó el estándar de validación SP-01" \\
    --corrective_actions '["Validación con Zod","Test de regresión"]'
""",
        allow_abbrev=False,
    )
    parser.add_argument("--project", type=proyecto_registrado("vault_ncr_save"), required=True)
    parser.add_argument("--title", required=True)
    parser.add_argument("--ncr_type", default=None, choices=list(NCR_TYPES.keys()),
                        help="Clase de no conformidad (default: la previa, o process)")
    parser.add_argument(
        "--severity", default=None, choices=list(SEVERITY_LEVELS.keys()),
        help="Severidad (default: la previa, o major)",
    )
    parser.add_argument("--detected_by", default=None, choices=DETECTED_BY,
                        help="Origen de la detección (default: el previo, o internal)")
    parser.add_argument("--description", default=None,
                        help="Qué se encontró (markdown); sin pasar conserva la previa, vacío queda pendiente")
    parser.add_argument("--root_cause", default=None,
                        help="Causa raíz (markdown); sin pasar conserva la previa")
    parser.add_argument("--immediate_action", default=None,
                        help="Acción inmediata de contención (markdown); sin pasar conserva la previa, "
                             "vacío queda pendiente")
    parser.add_argument("--corrective_actions", default=None,
                        help="Array JSON de acciones correctivas sobre la causa raíz; cada una sale como "
                             "casilla por marcar. Sin pasar conserva las previas")
    parser.add_argument("--target_date", default=None,
                        help="Fecha límite para cerrar la NCR, p. ej. 2026-07-15")
    parser.add_argument("--status", default=None, choices=VALID_STATUS,
                        help="Estado de la NCR (default: el previo, o open). La transición se valida "
                             "contra la tabla AP-41")
    parser.add_argument("--reopen_reason", default=None,
                        help="Motivo obligatorio para reabrir una NCR cerrada o cancelada (AP-41)")
    parser.add_argument("--owner", default=None,
                        help="Responsable de la NCR; vacío la deja sin asignar")
    parser.add_argument("--related_requirement", default=None,
                        help="Requisito incumplido, p. ej. su id o nota")
    parser.add_argument("--decided_by", default=None,
                        help="Decisiones (ADR) de las que nace la nota, separadas por comas (stem, ruta o [[enlace]]): se escribe relations.decided_by")
    parser.add_argument("--agent", default=agente_por_defecto(),
                        help="Agente que firma la nota (default: VAULT_AGENT o claude)")

    args = parser.parse_args()
    try:
        corrective_actions = (None if args.corrective_actions is None
                              else json.loads(args.corrective_actions))
    except json.JSONDecodeError as e:
        print(
            json.dumps({"ok": False, "error_code": "INVALID_JSON", "message": str(e)}, ensure_ascii=False)
        )
        return 1

    result = vault_ncr_save(
        project=args.project,
        title=args.title,
        ncr_type=args.ncr_type,
        severity=args.severity,
        detected_by=args.detected_by,
        description=args.description,
        root_cause=args.root_cause,
        immediate_action=args.immediate_action,
        corrective_actions=corrective_actions,
        target_date=args.target_date,
        status=args.status,
        owner=args.owner,
        related_requirement=args.related_requirement,
        agent=args.agent,
        decided_by=[d for d in (args.decided_by or "").split(",") if d.strip()] or None,
        reopen_reason=args.reopen_reason,
    )
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0 if result.get("ok") else 1


if __name__ == "__main__":
    sys.exit(wrap_main(main, "vault_ncr_save"))
