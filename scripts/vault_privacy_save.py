#!/usr/bin/env python3
"""
vault_privacy_save.py — Inventario de tratamiento de datos personales (PII/GDPR).

Estándar aplicado:
  ISO/IEC 27701:2019  — Privacy Information Management System (PIMS)
  ISO/IEC 27001:2022  — A.5.34 Privacy and protection of PII
  GDPR Art. 30        — Registro de actividades de tratamiento
  GDPR Art. 35        — Evaluación de impacto (DPIA)

Cada nota documenta UNA actividad de tratamiento (procesamiento de datos).
Escribe en: 09_Infrastructure/privacy/{project}-{slug}.md

Usage:
    python vault_privacy_save.py --project my-api \\
      --title "Registro de usuarios" \\
      --purpose "Autenticación y gestión de cuenta" \\
      --legal_basis contract \\
      --pii_categories '["email","name","phone"]' \\
      --retention_period "Mientras la cuenta esté activa + 2 años" \\
      --data_subjects customers

    python vault_privacy_save.py --project my-api \\
      --title "Analytics de comportamiento" \\
      --purpose "Mejorar UX y detectar patrones de uso" \\
      --legal_basis legitimate_interest \\
      --pii_categories '["behavioral","device_id","ip_address"]' \\
      --dpia_required true --transfers_outside_eu true \\
      --third_parties '["Mixpanel","Google Analytics"]'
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
from vault_encoding import sanitize_content
from vault_io import assert_within_vault, get_vault_root, write_report
from vault.autoria.nota_de_dominio import (
    conservar_secciones, escribir_nota_de_dominio, leer_previa,
)
from vault.kernel.normativa.transiciones_dominio import rechazo_de_transicion
from vault_norms_catalog import compute_norm_refs, status_frontmatter_lines
# Los `*_save` viven en `scripts/`; el paquete se importa desde la raiz.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from vault.autoria.frontmatter import Frontmatter  # noqa: E402
from vault.kernel.registry import assert_folder_owner  # noqa: E402
from vault.kernel.contenido import nota_escalonada  # noqa: E402

FOLDER = "09_Infrastructure/privacy"
# G-5/C-6 (2026-12-12): el guard de ownership vive en import time, como
# prescribe su docstring: si otro tool reclama exclusividad sobre esta
# subcarpeta, la colision se declara al importar y no al escribir.
assert_folder_owner("vault_privacy_save", FOLDER)

# GDPR Art. 6 + ISO 27701 §6.2.2 — Legal bases
LEGAL_BASES: Dict[str, str] = {
    "consent": "Art. 6(1)(a) — Consentimiento explícito del interesado",
    "contract": "Art. 6(1)(b) — Ejecución de contrato con el interesado",
    "legal_obligation": "Art. 6(1)(c) — Obligación legal del responsable",
    "vital_interest": "Art. 6(1)(d) — Interés vital del interesado u otra persona",
    "public_task": "Art. 6(1)(e) — Misión de interés público o ejercicio de poderes",
    "legitimate_interest": "Art. 6(1)(f) — Interés legítimo del responsable (requiere LIA)",
}

# ISO 27701 §6.9 — PII principal categories
PII_CATEGORIES: Dict[str, str] = {
    "name": "Nombre completo o parcial",
    "email": "Dirección de correo electrónico",
    "phone": "Número de teléfono",
    "address": "Dirección física",
    "national_id": "DNI, pasaporte, número de seguridad social",
    "financial": "Datos bancarios, tarjetas, historial de pagos",
    "health": "Datos de salud, historial médico",
    "biometric": "Huella dactilar, reconocimiento facial, voz",
    "location": "Geolocalización, dirección IP, datos de viaje",
    "behavioral": "Historial de navegación, clics, preferencias",
    "device_id": "ID de dispositivo, cookies, IMEI",
    "ip_address": "Dirección IP (considerada PII en GDPR)",
    "credentials": "Contraseñas hasheadas, tokens de autenticación",
    "professional": "Cargo, empresa, historial laboral",
    "sensitive": "Origen racial, opiniones políticas, religión, orientación sexual",
}

DATA_SUBJECTS = [
    "customers",
    "employees",
    "contractors",
    "minors",
    "prospects",
    "partners",
]

VALID_STATUS = ["active", "under_review", "deprecated", "closed"]

# DPIA triggers (GDPR Art. 35 + CNIL guidelines)
DPIA_TRIGGERS = [
    "sensitive",  # categorías especiales de datos
    "biometric",  # datos biométricos
    "health",  # datos de salud
    "minors",  # datos de menores
]




def _slug(text: str) -> str:
    # Delega en el slug canónico (`vault_lib.slugify`). La copia que había
    # aquí divergía del resto: unas borraban los acentos, otras los dejaban
    # en el nombre de fichero. Una sola fuente, un solo nombre de nota.
    return slug_acotado(text, "dominio")


def _dpia_auto_required(pii_categories: List[str], data_subjects: List[str]) -> bool:
    return (
        any(c in DPIA_TRIGGERS for c in pii_categories)
        or "minors" in data_subjects
        or len(pii_categories) >= 5
    )


def vault_privacy_save(
    project: str,
    title: str,
    purpose: Optional[str] = None,
    legal_basis: Optional[str] = None,
    pii_categories: Optional[List[str]] = None,
    retention_period: Optional[str] = None,
    data_subjects: Optional[List[str]] = None,
    third_parties: Optional[List[str]] = None,
    transfers_outside_eu: Optional[bool] = None,
    dpia_required: Optional[bool] = None,
    controller: Optional[str] = None,
    processor: Optional[str] = None,
    status: Optional[str] = None,
    agent: str = "claude",
    reopen_reason: Optional[str] = None,
) -> Dict[str, Any]:
    # Re-guardar es revisar (ADR de campos conservados): lo no pasado (None)
    # conserva el valor previo; pasarlo vacío lo borra.
    path = get_vault_root() / FOLDER / f"{_slug(project)}-{_slug(title)}.md"
    previa = leer_previa(path)
    estado_previo = previa.estado_de_dominio("vault_privacy_save") if previa else None
    motivo_nuevo = reopen_reason
    if previa is not None:
        def _fila(etiqueta: str) -> Optional[str]:
            valor = previa.fila(etiqueta)
            return None if valor is None or valor.startswith("—") else valor

        def _lista(clave: str) -> List[str]:
            valor = previa.fm.get(clave)
            return [str(v) for v in valor] if isinstance(valor, list) else []

        purpose = purpose if purpose is not None else _fila("Propósito")
        legal_basis = legal_basis or previa.campo("legal_basis")
        if pii_categories is None:
            pii_categories = _lista("pii_categories")
        if data_subjects is None:
            data_subjects = _lista("data_subjects")
        if retention_period is None:
            retention_period = previa.campo("retention_period")
        if transfers_outside_eu is None:
            transfers_outside_eu = previa.campo("transfers_outside_eu") == "true"
        if dpia_required is None and previa.campo("dpia_required") in ("true", "false"):
            dpia_required = previa.campo("dpia_required") == "true"
        if controller is None:
            controller = _fila("Responsable")
        if processor is None:
            processor = _fila("Encargado")
        if reopen_reason is None:
            reopen_reason = previa.campo("reopen_reason")
    secciones_previas = [t for t, v in (
        ("Terceros receptores (GDPR Art. 30.1.d)", third_parties),) if v is None]
    # Lo que ninguna llamada escribe lo escribe una persona: se conserva siempre.
    secciones_previas += ["Derechos de los interesados (GDPR Cap. III)",
                          "Medidas de seguridad técnicas",
                          "DPIA — Data Protection Impact Assessment (Art. 35)"]
    if not purpose or not legal_basis:
        return emit_error(
            "vault_privacy_save", "MISSING_REQUIRED_ARG",
            "un tratamiento nuevo exige --purpose y --legal_basis")
    status = status or estado_previo or "active"
    retention_period = retention_period or ""
    controller = controller or ""
    processor = processor or ""
    transfers_outside_eu = bool(transfers_outside_eu)
    if legal_basis not in LEGAL_BASES:
        return {
            "ok": False,
            "error_code": "INVALID_LEGAL_BASIS",
            "message": f"legal_basis debe ser: {', '.join(LEGAL_BASES.keys())}",
        }
    if status not in VALID_STATUS:
        return {
            "ok": False,
            "error_code": "INVALID_STATUS",
            "message": f"status debe ser: {', '.join(VALID_STATUS)}",
        }
    rechazo = rechazo_de_transicion("vault_privacy_save", estado_previo, status, motivo_nuevo)
    if rechazo:
        return {**emit_error("vault_privacy_save", "illegal_status_transition",
                             rechazo["message"]), **rechazo["datos"]}

    now = utcnow()
    pii_categories = pii_categories or []
    data_subjects = data_subjects or []
    third_parties = third_parties or []

    # DATA_SUBJECTS estaba declarado y nunca se comprobaba. No es cosmético:
    # `minors` es uno de los DPIA_TRIGGERS del GDPR Art. 35, así que escribir
    # "minor" en singular desactivaba el disparador sin que nada lo dijera. El
    # registro que decide una obligación legal tiene que validarse.
    desconocidos = [s for s in data_subjects if s not in DATA_SUBJECTS]
    if desconocidos:
        return {
            "ok": False,
            "error_code": "INVALID_DATA_SUBJECT",
            "message": (
                f"data_subjects fuera del vocabulario: {', '.join(desconocidos)}. "
                f"Válidos: {', '.join(DATA_SUBJECTS)}"
            ),
            "valid_data_subjects": DATA_SUBJECTS,
            "dpia_triggers": DPIA_TRIGGERS,
        }

    # Auto-detect DPIA requirement if not explicitly set
    if dpia_required is None:
        dpia_required = _dpia_auto_required(pii_categories, data_subjects)

    pii_md = (
        "\n".join(
            f"| `{cat}` | {PII_CATEGORIES.get(cat, 'Sin descripción estándar')} |"
            for cat in pii_categories
        )
        or "| — | Sin categorías definidas |"
    )

    subjects_md = ", ".join(data_subjects) or "— No especificados"

    third_md = (
        "\n".join(f"| `{tp}` | — | Pendiente de DPA | — |" for tp in third_parties)
        or "| — | — | — | — |"
    )

    dpia_text = (
        "**Requerida** — iniciar DPIA antes de procesar datos"
        if dpia_required
        else "No requerida (verificar si aplica)"
    )

    # nota-escalonada S4: the lead says what the processing is from its
    # arguments; what the record of processing lacks stays pending.
    lead = (f"{title} es un tratamiento de datos personales del proyecto {project}, "
            f"con el propósito «{purpose}» y la base legal `{legal_basis}`. Esta nota es "
            "su registro de actividades de tratamiento (GDPR Art. 30) y se generó con "
            "`vault_privacy_save`")
    lead += ("; exige una evaluación de impacto (DPIA) antes de procesar datos."
             if dpia_required else ".")
    faltan = [texto for dato, texto in (
        (pii_categories, "las categorías de datos personales (`--pii_categories`)"),
        (data_subjects, "los interesados (`--data_subjects`)"),
        (retention_period, "el plazo de retención (`--retention_period`)")) if not dato]
    falta = ("faltan " + ", ".join(faltan)) if faltan else None
    body = nota_escalonada(f"Tratamiento de datos: {title}", lead, falta=falta) + f"""
> ISO/IEC 27701:2019 — Privacy Information Management System
> GDPR Art. 30 — Registro de actividades de tratamiento
> {("GDPR Art. 35 — DPIA requerida" if dpia_required else "GDPR Art. 35 — DPIA no aplicable")}

## Información del tratamiento

| Campo | Valor |
|---|---|
| **Proyecto** | {project} |
| **Propósito** | {purpose} |
| **Base legal** | {LEGAL_BASES[legal_basis]} |
| **Interesados** | {subjects_md} |
| **Retención** | {retention_period or "— Pendiente de definir"} |
| **Responsable** | {controller or "— Pendiente"} |
| **Encargado** | {processor or "— Mismo responsable"} |
| **Status** | {status} |
| **Transferencias fuera UE/EEE** | {"⚠ Sí — documentar mecanismo de transferencia" if transfers_outside_eu else "No"} |
| **DPIA** | {dpia_text} |

## Categorías de datos personales (ISO 27701 §6.9)

| Categoría | Descripción |
|---|---|
{pii_md}

## Terceros receptores (GDPR Art. 30.1.d)

| Tercero | Rol | Data Processing Agreement | País |
|---|---|---|---|
{third_md}

## Derechos de los interesados (GDPR Cap. III)

| Derecho | Mecanismo | SLA |
|---|---|---|
| Acceso (Art. 15) | — Pendiente de implementar — | 30 días |
| Rectificación (Art. 16) | — Pendiente — | 30 días |
| Supresión / Olvido (Art. 17) | — Pendiente — | 30 días |
| Portabilidad (Art. 20) | — Pendiente — | 30 días |
| Oposición (Art. 21) | — Pendiente — | Inmediato |

## Medidas de seguridad técnicas

- [ ] Cifrado en tránsito (TLS 1.2+)
- [ ] Cifrado en reposo (AES-256)
- [ ] Pseudoanonimización donde aplique
- [ ] Control de acceso por roles (RBAC)
- [ ] Registro de accesos a datos personales
- [ ] Política de retención y eliminación automatizada

{f"## DPIA — Data Protection Impact Assessment (Art. 35){chr(10)}{chr(10)}**Estado:** Pendiente de completar antes de iniciar tratamiento.{chr(10)}{chr(10)}- [ ] Descripción sistemática del tratamiento{chr(10)}- [ ] Evaluación de necesidad y proporcionalidad{chr(10)}- [ ] Evaluación de riesgos para los derechos{chr(10)}- [ ] Medidas para abordar los riesgos{chr(10)}- [ ] Consulta previa a la Autoridad de Control (si riesgo alto residual)" if dpia_required else ""}

## Referencias

- ISO/IEC 27701:2019 §6.2.2 — Identify and document purposes
- ISO/IEC 27701:2019 §6.9 — PII principal categories
- GDPR Art. 30 — Records of processing activities
- GDPR Art. 35 — Data protection impact assessment
"""

    norm_refs = compute_norm_refs(FOLDER, body, [])
    fm_lines = Frontmatter()
    fm_lines.set("title", f'Tratamiento: {title}')
    fm_lines.set("id", uuid.uuid4())
    fm_lines.set("createdAt", now)
    fm_lines.set("updatedAt", now)
    fm_lines.set("tags", ['privacy', 'gdpr', 'pii', project, legal_basis])
    fm_lines.set("norm_refs", norm_refs)
    fm_lines.set("project", project, texto=True)
    fm_lines.set("legal_basis", legal_basis)
    fm_lines.set("pii_categories", pii_categories)
    fm_lines.set("data_subjects", data_subjects)
    fm_lines.set("retention_period", retention_period, vacio_citado=True)
    fm_lines.set("transfers_outside_eu", transfers_outside_eu)
    fm_lines.set("dpia_required", dpia_required)
    fm_lines.lineas(status_frontmatter_lines("vault_privacy_save", status))
    if reopen_reason:
        fm_lines.set("reopen_reason", reopen_reason, texto=True)
    fm_lines.set("iso_standard", "ISO/IEC 27701:2019")
    fm_lines.set("gdpr_article", "Art. 30")
    fm_lines.set("cia_integrity", "high")
    fm_lines.set("cia_availability", "medium")
    fm_lines.set("cia_sensitivity", "restricted")
    fm_lines.set("agent", agent)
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
        "legal_basis": legal_basis,
        "status": status,
        "previous_status": estado_previo,
        "pii_count": len(pii_categories),
        "dpia_required": dpia_required,
        "transfers_outside_eu": transfers_outside_eu,
        "iso_standard": "ISO/IEC 27701:2019 / GDPR Art. 30",
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="vault_privacy_save — Inventario de tratamiento de datos PII (ISO 27701 / GDPR)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=f"""
Bases legales: {", ".join(LEGAL_BASES.keys())}
Categorías PII: {", ".join(list(PII_CATEGORIES.keys())[:8])}... (y más)

Ejemplos:
  python vault_privacy_save.py --project my-api \\
    --title "Registro de usuarios" \\
    --purpose "Autenticación y gestión de cuenta" \\
    --legal_basis contract \\
    --pii_categories '["email","name","phone"]' \\
    --retention_period "Cuenta activa + 2 años"
""",
        allow_abbrev=False,
    )
    parser.add_argument("--project", type=proyecto_registrado("vault_privacy_save"), required=True)
    parser.add_argument("--title", required=True,
                        help="Nombre de la actividad de tratamiento; da nombre a la nota")
    parser.add_argument("--purpose", default=None,
                        help="Finalidad del tratamiento (GDPR Art. 30); obligatoria en un "
                             "tratamiento nuevo, sin pasar conserva la previa")
    parser.add_argument(
        "--legal_basis", default=None, choices=list(LEGAL_BASES.keys()),
        help="Base legal del tratamiento (GDPR Art. 6); obligatoria en un tratamiento nuevo")
    parser.add_argument("--pii_categories", default=None,
                        help=f"Array JSON de categorías de datos personales; con descripción estándar: {', '.join(PII_CATEGORIES)}")
    parser.add_argument("--retention_period", default=None,
                        help="Plazo de conservación, p. ej. 'Mientras la cuenta esté activa + 2 años'")
    parser.add_argument("--data_subjects", default=None,
                        help=f"Array JSON de interesados; solo admite: {', '.join(DATA_SUBJECTS)}")
    parser.add_argument("--third_parties", default=None,
                        help="Array JSON de terceros receptores; sin pasar conserva los previos")
    parser.add_argument(
        "--transfers_outside_eu", type=lambda x: x.lower() == "true", default=None
    ,
                        help="'true' si hay transferencias fuera de la UE/EEE (default: false)")
    parser.add_argument(
        "--dpia_required", type=lambda x: x.lower() == "true", default=None
    ,
                        help="'true' o 'false'; sin él se decide por las categorías y los interesados (GDPR Art. 35)")
    parser.add_argument("--controller", default=None,
                        help="Responsable del tratamiento; vacío queda pendiente")
    parser.add_argument("--processor", default=None,
                        help="Encargado del tratamiento; vacío es el mismo responsable")
    parser.add_argument("--status", default=None, choices=VALID_STATUS,
                        help="Estado de la actividad (default: el previo, o active). La "
                             "transición se valida contra la tabla AP-41")
    parser.add_argument("--reopen_reason", default=None,
                        help="Motivo obligatorio para reabrir un tratamiento cerrado (AP-41)")
    parser.add_argument("--agent", default=agente_por_defecto(),
                        help="Agente que firma la nota (default: VAULT_AGENT o claude)")

    args = parser.parse_args()
    try:
        def _lista(valor):
            return None if valor is None else json.loads(valor)
        pii = _lista(args.pii_categories)
        subj = _lista(args.data_subjects)
        thirds = _lista(args.third_parties)
    except json.JSONDecodeError as e:
        print(
            json.dumps({"ok": False, "error_code": "INVALID_JSON", "message": str(e)}, ensure_ascii=False)
        )
        return 1
    for nombre, valor in (("pii_categories", pii), ("data_subjects", subj),
                          ("third_parties", thirds)):
        # FLAG-002: `[1, 2]` o `[{"a": 1}]` son JSON válido y caían en un
        # TypeError como UNEXPECTED_ERROR; un objeto suelto se leía por sus claves.
        if valor is not None and not (isinstance(valor, list)
                                      and all(isinstance(v, str) for v in valor)):
            print(json.dumps(emit_error(
                "vault_privacy_save", "INVALID_INPUT",
                f"--{nombre} debe ser una lista JSON de textos, p. ej. '[\"email\", \"name\"]'"),
                ensure_ascii=False))
            return 1

    result = vault_privacy_save(
        project=args.project,
        title=args.title,
        purpose=args.purpose,
        legal_basis=args.legal_basis,
        pii_categories=pii,
        retention_period=args.retention_period,
        data_subjects=subj,
        third_parties=thirds,
        transfers_outside_eu=args.transfers_outside_eu,
        dpia_required=args.dpia_required,
        controller=args.controller,
        processor=args.processor,
        status=args.status,
        agent=args.agent,
        reopen_reason=args.reopen_reason,
    )
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0 if result.get("ok") else 1


if __name__ == "__main__":
    sys.exit(wrap_main(main, "vault_privacy_save"))
