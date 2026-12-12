#!/usr/bin/env python3
"""
vault_risk_save.py — Registro y tratamiento de riesgos operativos y de seguridad.

Estándar aplicado:
  ISO 31000:2018      — Risk management framework (identificación, análisis, tratamiento)
  ISO/IEC 27005:2022  — Information security risk management (amenazas, vulnerabilidades)
  ISO/IEC 23894:2023  — AI risk management (`--risk_type ai`, revisión con cadencia)

Metodología:
  Risk Score = Likelihood (1–5) × Impact (1–5) → 1–25
  Levels: Low 1–5 | Medium 6–12 | High 13–19 | Critical 20–25

Escribe en: 02_Observability/risks/{project}-{slug}.md

Usage:
    python vault_risk_save.py --project my-api --title "SQL injection en endpoint búsqueda" \\
      --risk_type security --likelihood 3 --impact 5 \\
      --threat "Atacante externo explota input sin sanitizar" \\
      --vulnerability "Parámetro de búsqueda concatenado directamente en query" \\
      --treatment mitigate --controls '["Parametrized queries","WAF rule"]'

    python vault_risk_save.py --project my-api --title "Proveedor cloud cae" \\
      --risk_type operational --likelihood 2 --impact 4 --treatment transfer \\
      --status accepted
"""

import argparse
import json
import sys
import uuid
from datetime import date
from pathlib import Path
from typing import Any, Dict, List, Optional

from vault_errors import emit_error, wrap_main, proyecto_registrado
from vault_entorno import agente_por_defecto
from vault_lib import yaml_scalar, slug_acotado, utcnow
from vault_encoding import sanitize_content
from vault_io import assert_within_vault, get_vault_root, owner_por_defecto, write_report
from vault.kernel.registry import OWNER_SIN_ASIGNAR, assert_folder_owner
from vault.autoria.nota_de_dominio import (
    conservar_secciones, escribir_nota_de_dominio, leer_previa,
)
from vault.kernel.normativa.transiciones_dominio import rechazo_de_transicion
from vault_norms_catalog import (
    CADENCIA_POR_ENFORCEMENT,
    compute_norm_refs,
    estado_de_revision,
    status_frontmatter_lines,
)
# Los `*_save` viven en `scripts/`; el paquete se importa desde la raiz.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from vault.autoria.frontmatter import Frontmatter  # noqa: E402
from vault.kernel.normativa.relaciones import decidida_por  # noqa: E402
from vault.kernel.contenido import nota_escalonada  # noqa: E402
from vault.kernel.proyectos import enlace_a_ficha  # noqa: E402

FOLDER = "02_Observability/risks"
# G-5/C-6 (2026-12-12): el guard de ownership vive en import time, como
# prescribe su docstring: si otro tool reclama exclusividad sobre esta
# subcarpeta, la colision se declara al importar y no al escribir.
assert_folder_owner("vault_risk_save", FOLDER)

RISK_TYPES = {
    "security": "Confidencialidad, integridad o disponibilidad de activos de información",
    "operational": "Fallo en procesos, personas, sistemas o eventos externos",
    "financial": "Pérdida económica directa o indirecta",
    "legal": "Incumplimiento regulatorio, contractual o normativo",
    "reputational": "Daño a la imagen o confianza de stakeholders",
    "technical": "Deuda técnica, obsolescencia o dependencias críticas",
    # ISO/IEC 23894:2023 — AI risk management. Added after the six above; a
    # risk of another type is written exactly as before.
    "ai": "Sistema de IA: sesgo, deriva, salida no fiable o uso indebido",
}

#: ISO/IEC 23894 treats AI risk management as iterative: an AI risk is
#: reviewed on a cadence. Days between reviews when `--review_every_days` is
#: not given. Declared, not calibrated: it is the cadence of a norm watched by
#: an audit (`CADENCIA_POR_ENFORCEMENT`), read from there, not a measured figure.
CADENCIA_RIESGO_IA_POR_DEFECTO = CADENCIA_POR_ENFORCEMENT["audit"]

LIKELIHOOD_LABELS = {
    1: "Raro",
    2: "Improbable",
    3: "Posible",
    4: "Probable",
    5: "Casi certero",
}
IMPACT_LABELS = {
    1: "Negligible",
    2: "Menor",
    3: "Moderado",
    4: "Mayor",
    5: "Catastrófico",
}

VALID_TREATMENTS = ["accept", "mitigate", "transfer", "avoid"]
VALID_STATUS = ["open", "in_treatment", "accepted", "closed"]

TREATMENT_DESC = {
    "accept": "Riesgo aceptado — dentro del apetito de riesgo definido",
    "mitigate": "Controles implementados para reducir probabilidad o impacto",
    "transfer": "Riesgo transferido a tercero (seguro, proveedor, contrato)",
    "avoid": "Actividad eliminada para suprimir el riesgo",
}




def _slug(text: str) -> str:
    # Delega en el slug canónico (`vault_lib.slugify`). La copia que había
    # aquí divergía del resto: unas borraban los acentos, otras los dejaban
    # en el nombre de fichero. Una sola fuente, un solo nombre de nota.
    return slug_acotado(text, "dominio")


def _risk_level(score: int) -> str:
    if score <= 5:
        return "Low"
    if score <= 12:
        return "Medium"
    if score <= 19:
        return "High"
    return "Critical"


def _risk_cia(risk_type: str, impact: int) -> Dict[str, str]:
    high = "high" if impact >= 4 else "medium"
    if risk_type == "security":
        return {"integrity": high, "availability": high, "sensitivity": "restricted"}
    if risk_type == "operational":
        return {"integrity": "medium", "availability": high, "sensitivity": "internal"}
    return {"integrity": "medium", "availability": "medium", "sensitivity": "internal"}


_HISTORIAL = "## Historial de revisiones"


def _historial_previo(path: Path) -> Optional[Dict[str, Any]]:
    """The earlier note's review rows and the analysis it recorded, or None.

    Saving a risk that has a review cadence again is its review (ISO/IEC
    23894 §6.6): the rows already written are kept, never regenerated away.
    """
    from vault.kernel.frontmatter_parsing import (
        FrontmatterParseError, parse_frontmatter_with_body,
    )

    try:
        fm, cuerpo = parse_frontmatter_with_body(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, FrontmatterParseError):
        return None
    filas: List[str] = []
    if _HISTORIAL in cuerpo:
        tabla = cuerpo.split(_HISTORIAL, 1)[1].strip().splitlines()
        for linea in tabla[2:]:  # header and separator
            if not linea.startswith("|"):
                break
            filas.append(linea.rstrip())
    revisado = fm.get("revisado_en")
    return {"filas": filas, "fm": fm or {},
            "revisado_en": revisado.isoformat() if hasattr(revisado, "isoformat") else revisado}


def vault_risk_save(
    project: str,
    title: str,
    risk_type: Optional[str] = None,
    likelihood: Optional[int] = None,
    impact: Optional[int] = None,
    threat: Optional[str] = None,
    vulnerability: Optional[str] = None,
    affected_assets: Optional[List[str]] = None,
    treatment: Optional[str] = None,
    controls: Optional[List[str]] = None,
    status: Optional[str] = None,
    owner: Optional[str] = None,
    agent: str = "claude",
    decided_by: Optional[List[str]] = None,
    review_every_days: Optional[int] = None,
    reopen_reason: Optional[str] = None,
) -> Dict[str, Any]:
    # Re-guardar es revisar (ADR de campos conservados): lo no pasado (None)
    # conserva el valor previo; pasarlo vacío lo borra.
    path = get_vault_root() / FOLDER / f"{_slug(project)}-{_slug(title)}.md"
    previa = leer_previa(path)
    estado_previo = previa.estado_de_dominio("vault_risk_save") if previa else None
    motivo_nuevo = reopen_reason
    if previa is not None:
        risk_type = risk_type or previa.campo("risk_type")
        treatment = treatment or previa.campo("treatment")
        if owner is None:
            owner = previa.campo("owner")
        if reopen_reason is None:
            reopen_reason = previa.campo("reopen_reason")
        if likelihood is None and (previa.campo("likelihood") or "").isdigit():
            likelihood = int(previa.campo("likelihood"))
        if impact is None and (previa.campo("impact") or "").isdigit():
            impact = int(previa.campo("impact"))
        if review_every_days is None and (previa.campo("cadencia_dias") or "").isdigit():
            review_every_days = int(previa.campo("cadencia_dias"))
    secciones_previas = [t for t, v in (
        ("Amenaza", threat), ("Vulnerabilidad", vulnerability),
        ("Activos afectados", affected_assets),
        ("Controles de tratamiento (ISO/IEC 27005 §9)", controls)) if v is None]
    # Lo que ninguna llamada escribe lo escribe una persona: se conserva siempre.
    secciones_previas.append("Plan de acción")
    risk_type = risk_type or "operational"
    likelihood = 3 if likelihood is None else likelihood
    impact = 3 if impact is None else impact
    treatment = treatment or "mitigate"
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
    threat = threat or ""
    vulnerability = vulnerability or ""
    if risk_type not in RISK_TYPES:
        return {
            "ok": False,
            "error_code": "INVALID_RISK_TYPE",
            "message": f"risk_type debe ser: {', '.join(RISK_TYPES.keys())}",
        }
    if not (1 <= likelihood <= 5):
        return {
            "ok": False,
            "error_code": "INVALID_LIKELIHOOD",
            "message": "likelihood debe ser 1–5",
        }
    if not (1 <= impact <= 5):
        return {
            "ok": False,
            "error_code": "INVALID_IMPACT",
            "message": "impact debe ser 1–5",
        }
    if treatment not in VALID_TREATMENTS:
        return {
            "ok": False,
            "error_code": "INVALID_TREATMENT",
            "message": f"treatment debe ser: {', '.join(VALID_TREATMENTS)}",
        }
    if status not in VALID_STATUS:
        return {
            "ok": False,
            "error_code": "INVALID_STATUS",
            "message": f"status debe ser: {', '.join(VALID_STATUS)}",
        }
    if review_every_days is not None and not (
            isinstance(review_every_days, int) and not isinstance(review_every_days, bool)
            and review_every_days > 0):
        return {
            "ok": False,
            "error_code": "INVALID_VALUE",
            "message": f"review_every_days debe ser un número de días positivo, no {review_every_days!r}",
        }

    rechazo = rechazo_de_transicion("vault_risk_save", estado_previo, status, motivo_nuevo)
    if rechazo:
        return {**emit_error("vault_risk_save", "illegal_status_transition",
                             rechazo["message"]), **rechazo["datos"]}

    now = utcnow()
    score = likelihood * impact
    level = _risk_level(score)
    cia = _risk_cia(risk_type, impact)
    affected_assets = affected_assets or []
    controls = controls or []
    es_ia = risk_type == "ai"

    # ISO/IEC 23894 §6.6: a review cadence, declared with the contract the
    # vault already reads for reviews (`revisado_en` + `cadencia_dias`, AP-76).
    # An AI risk always has one; any other risk only when asked, so a risk
    # that does not use it is written exactly as before.
    cadencia = review_every_days or (CADENCIA_RIESGO_IA_POR_DEFECTO if es_ia else None)
    revision: Optional[Dict[str, Any]] = None
    if cadencia:
        hoy = now[:10]
        revision = estado_de_revision(hoy, cadencia, date.fromisoformat(hoy))
        revision = {k: revision[k] for k in ("revisado_en", "cadencia_dias", "vence_en")}

    assert_within_vault(path, get_vault_root())

    filas_historial = [f"| {now[:10]} | {owner or agent} | Riesgo identificado |"]
    previo = _historial_previo(path) if previa is not None else None
    if previo and previo["filas"]:
        # El historial es la memoria del riesgo: se conserva siempre y crece.
        filas_historial = list(previo["filas"])
        fm_previo = previo["fm"]
        if revision is not None:
            sin_cambio = (previo["revisado_en"] == revision["revisado_en"]
                          and fm_previo.get("likelihood") == likelihood
                          and fm_previo.get("impact") == impact
                          and fm_previo.get("treatment") == treatment)
            if not sin_cambio:
                filas_historial.append(
                    f"| {now[:10]} | {owner or agent} | Riesgo revisado: probabilidad "
                    f"{likelihood} × impacto {impact} = {score} ({level}), "
                    f"tratamiento {treatment} |")
        if estado_previo and estado_previo != status:
            cambio = f"{estado_previo} → {status}"
            if motivo_nuevo:
                cambio += f" ({motivo_nuevo})"
            filas_historial.append(f"| {now[:10]} | {owner or agent} | {cambio} |")
    historial_md = "\n".join(filas_historial)
    if revision is not None:
        historial_md += (
            f"\n\nPróxima revisión: **{revision['vence_en']}** (cada {cadencia} días). "
            "Revisar es releer el riesgo, reevaluar probabilidad, impacto y tratamiento "
            "y volver a guardarlo: `revisado_en` pasa a la fecha del día "
            "(ISO/IEC 23894 §6.6, AP-76)."
        )

    assets_md = "\n".join(f"- `{a}`" for a in affected_assets) or "— No especificados"
    controls_md = (
        "\n".join(f"- [ ] {c}" for c in controls) or "— Sin controles definidos"
    )
    marco_ia = " | ISO/IEC 23894:2023 — AI risk management" if es_ia else ""
    referencia_ia = (
        "\n- ISO/IEC 23894:2023 §6.4–§6.6 — AI risk assessment, treatment, monitoring and review"
        if es_ia else "")

    # nota-escalonada S4: a risk is an event record; it names its parent.
    lead = (f"Riesgo {level} de tipo {risk_type} del proyecto "
            f"{enlace_a_ficha(project)}, en estado `{status}`.")
    body = nota_escalonada(f"Riesgo: {title}", lead) + f"""
> **{level}** — Score {score}/25 (Likelihood {likelihood} × Impact {impact})
> ISO 31000:2018 — Risk management | ISO/IEC 27005:2022 — IS Risk management{marco_ia}

## Clasificación

| Campo | Valor |
|---|---|
| **Tipo** | {risk_type} — {RISK_TYPES[risk_type][:60]} |
| **Status** | {status} |
| **Tratamiento** | {treatment} — {TREATMENT_DESC[treatment]} |
| **Propietario** | {owner or "— Sin asignar"} |

## Análisis de riesgo (ISO 31000 §6.4)

| Dimensión | Valor | Descripción |
|---|---|---|
| **Probabilidad** | {likelihood}/5 | {LIKELIHOOD_LABELS[likelihood]} |
| **Impacto** | {impact}/5 | {IMPACT_LABELS[impact]} |
| **Score** | **{score}/25** | **{level}** |

## Amenaza

{threat or "_Pendiente: describir el evento o agente que puede explotar esta vulnerabilidad._"}

## Vulnerabilidad

{vulnerability or "_Pendiente: describir la debilidad que permite que la amenaza se materialice._"}

## Activos afectados

{assets_md}

## Controles de tratamiento (ISO/IEC 27005 §9)

{controls_md}

## Plan de acción

| Acción | Responsable | Fecha límite | Estado |
|---|---|---|---|
| — | — | — | — |

## Métricas de riesgo residual

| Métrica | Pre-tratamiento | Post-tratamiento |
|---|---|---|
| Probabilidad | {likelihood}/5 | — |
| Impacto | {impact}/5 | — |
| Score | {score}/25 | — |
| Nivel | {level} | — |

## Historial de revisiones

| Fecha | Revisor | Cambio |
|---|---|---|
{historial_md}

## Referencias

- ISO 31000:2018 §6 — Risk management process
- ISO 31000:2018 §6.4 — Risk analysis
- ISO/IEC 27005:2022 §9 — Information security risk treatment
- ISO/IEC 27005:2022 §8.2 — Threat identification{referencia_ia}
"""

    norm_refs = compute_norm_refs(FOLDER, body, [])
    fm_lines = Frontmatter()
    fm_lines.set("title", f'Riesgo: {title}')
    fm_lines.set("id", uuid.uuid4())
    fm_lines.set("createdAt", now)
    fm_lines.set("updatedAt", now)
    fm_lines.set("tags", ['risk', project, risk_type, level.lower(), status])
    fm_lines.set("norm_refs", norm_refs)
    fm_lines.set("project", project, texto=True)
    fm_lines.set("risk_type", risk_type)
    fm_lines.set("likelihood", likelihood)
    fm_lines.set("impact", impact)
    fm_lines.set("score", score)
    fm_lines.set("level", level)
    fm_lines.set("treatment", treatment)
    fm_lines.lineas(status_frontmatter_lines("vault_risk_save", status))
    fm_lines.set("owner", owner, vacio_citado=True)
    if reopen_reason:
        fm_lines.set("reopen_reason", reopen_reason, texto=True)
    fm_lines.set("iso_standard", "ISO 31000:2018")
    fm_lines.set("iso_security_risk", "ISO/IEC 27005:2022")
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
    if revision is not None:
        # Only a risk with a review cadence declares them (AP-76's contract).
        fm_lines.set("revisado_en", revision["revisado_en"], texto=True)
        fm_lines.set("cadencia_dias", revision["cadencia_dias"])
    if es_ia:
        fm_lines.set("iso_ai_risk", "ISO/IEC 23894:2023")
    full = conservar_secciones(fm_lines.render() + "\n\n" + body, previa,
                               secciones_previas)

    path.parent.mkdir(parents=True, exist_ok=True)
    assert_within_vault(path, get_vault_root())
    escribir_nota_de_dominio(path, sanitize_content(full, dry_run=False)[0])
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
        "risk_type": risk_type,
        "score": score,
        "level": level,
        "treatment": treatment,
        "status": status,
        "previous_status": estado_previo,
        "iso_standard": "ISO 31000:2018 / ISO/IEC 27005:2022",
        **({"review": revision} if revision is not None else {}),
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="vault_risk_save — Registra riesgos (ISO 31000:2018 / ISO/IEC 27005:2022)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=f"""
Tipos de riesgo: {", ".join(RISK_TYPES.keys())}
Tratamientos:   {", ".join(VALID_TREATMENTS)}
Escala:         1=mínimo  5=máximo  (likelihood e impact)

Risk levels:  Low 1-5 | Medium 6-12 | High 13-19 | Critical 20-25

Ejemplos:
  python vault_risk_save.py --project my-api \\
    --title "SQL injection en búsqueda" \\
    --risk_type security --likelihood 3 --impact 5 \\
    --treatment mitigate \\
    --controls '["Parametrized queries","Input validation","WAF"]'

  python vault_risk_save.py --project my-api \\
    --title "Dependencia única en proveedor cloud" \\
    --risk_type operational --likelihood 2 --impact 4 \\
    --treatment transfer --status accepted

  python vault_risk_save.py --project my-api \\
    --title "Deriva del modelo de clasificación" \\
    --risk_type ai --likelihood 3 --impact 4 \\
    --treatment mitigate --review_every_days 60
""",
        allow_abbrev=False,
    )
    parser.add_argument("--project", type=proyecto_registrado("vault_risk_save"), required=True)
    parser.add_argument("--title", required=True)
    parser.add_argument(
        "--risk_type", default=None, choices=list(RISK_TYPES.keys()),
        help="Clase de riesgo (default: la previa, o operational)")
    parser.add_argument("--likelihood", type=int, default=None, choices=[1, 2, 3, 4, 5],
                        help="Probabilidad 1–5 (default: la previa, o 3); score = probabilidad × impacto")
    parser.add_argument("--impact", type=int, default=None, choices=[1, 2, 3, 4, 5],
                        help="Impacto 1–5 (default: el previo, o 3)")
    parser.add_argument("--threat", default=None,
                        help="Amenaza: evento o agente que puede explotar la vulnerabilidad; sin pasar "
                             "conserva la previa")
    parser.add_argument("--vulnerability", default=None,
                        help="Debilidad que permite que la amenaza se materialice; sin pasar conserva "
                             "la previa")
    parser.add_argument("--affected_assets", default=None,
                        help="Array JSON de activos afectados; sin pasar conserva los previos")
    parser.add_argument("--treatment", default=None, choices=VALID_TREATMENTS,
                        help="Tratamiento del riesgo (default: el previo, o mitigate)")
    parser.add_argument("--controls", default=None,
                        help="Array JSON de controles; cada uno sale como casilla por marcar. Sin pasar "
                             "conserva los previos")
    parser.add_argument("--status", default=None, choices=VALID_STATUS,
                        help="Estado del riesgo (default: el previo, o open). La transición se valida "
                             "contra la tabla AP-41")
    parser.add_argument("--reopen_reason", default=None,
                        help="Motivo obligatorio para reabrir un riesgo cerrado (AP-41)")
    parser.add_argument("--owner", default=None,
                        help="Propietario del riesgo; vacío lo deja sin asignar")
    parser.add_argument("--decided_by", default=None,
                        help="Decisiones (ADR) de las que nace la nota, separadas por comas (stem, ruta o [[enlace]]): se escribe relations.decided_by")
    parser.add_argument("--agent", default=agente_por_defecto(),
                        help="Agente que firma la nota (default: VAULT_AGENT o claude)")
    parser.add_argument("--review_every_days", type=int, default=None,
                        help="Cadencia de revisión en días (ISO/IEC 23894): escribe revisado_en "
                             "y cadencia_dias; un riesgo ai la lleva siempre (default: 90). "
                             "Volver a guardar el riesgo es revisarlo")

    args = parser.parse_args()
    try:
        affected_assets = (None if args.affected_assets is None
                           else json.loads(args.affected_assets))
        controls = None if args.controls is None else json.loads(args.controls)
    except json.JSONDecodeError as e:
        print(
            json.dumps({"ok": False, "error_code": "INVALID_JSON", "message": str(e)}, ensure_ascii=False)
        )
        return 1

    result = vault_risk_save(
        project=args.project,
        title=args.title,
        risk_type=args.risk_type,
        likelihood=args.likelihood,
        impact=args.impact,
        threat=args.threat,
        vulnerability=args.vulnerability,
        affected_assets=affected_assets,
        treatment=args.treatment,
        controls=controls,
        status=args.status,
        owner=args.owner,
        agent=args.agent,
        decided_by=[d for d in (args.decided_by or "").split(",") if d.strip()] or None,
        review_every_days=args.review_every_days,
        reopen_reason=args.reopen_reason,
    )
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0 if result.get("ok") else 1


if __name__ == "__main__":
    sys.exit(wrap_main(main, "vault_risk_save"))
