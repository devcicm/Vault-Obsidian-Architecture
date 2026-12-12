#!/usr/bin/env python3

"""

Vault Runbook Save Tool — Save operational procedures



Saves step-by-step operational procedures to 08_Runbooks/ subfolders.

Supports categories: deploy, debug, setup, rollback, maintenance, incident.



Usage:

    python vault_runbook_save.py --project "ans" --title "Deploy to Proxmox" --trigger "Manual deploy" --category "deploy" --steps '[{"step":"SSH to server","command":"ssh user@host"},{"step":"Pull latest","command":"git pull"}]'

    python vault_runbook_save.py --project "mi-api" --title "Memory Leak Debug" --trigger "High memory usage" --category "debug" --estimated_time "30 min"

"""

import argparse

import json


import sys

from vault_errors import emit_error, wrap_main, proyecto_registrado
from vault_lib import yaml_scalar, utcnow, slugify
from vault_encoding import sanitize_content
from vault_io import assert_within_vault, safe_wikilink, write_report
from vault.autoria.nota_de_dominio import escribir_nota_de_dominio
from vault_registry import assert_folder_owner, section_default_type
from vault_norms_catalog import status_frontmatter_lines
import uuid

from pathlib import Path

from typing import Any, Dict, List, Optional


CATEGORIES = [
    "deploy",
    "debug",
    "setup",
    "rollback",
    "maintenance",
    "pipeline",
    "incident",
]


sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from vault.autoria.repositorio import RepositorioAutoria  # noqa: E402
from vault.kernel import construir  # noqa: E402
from vault.kernel.contenido import nota_escalonada  # noqa: E402
from vault.kernel.normativa.relaciones import decidida_por  # noqa: E402
from vault.autoria.frontmatter import Frontmatter  # noqa: E402
from vault.autoria.frontmatter import firmante as _agente  # noqa: E402



from vault.kernel.normativa.procesos_iso import CAMPOS_BIA, validar_bia  # noqa: E402

def _raiz() -> Path:
    """La raiz del vault, resuelta al usarse."""
    return _repo().raiz


def _repo(root=None) -> RepositorioAutoria:
    """Resuelve el vault al usarse, no al importarse (AP-49)."""
    return RepositorioAutoria(construir(root))


def _runbooks_dir() -> Path:
    return _repo().seccion("08_Runbooks")


def vault_runbook_save(
    project: str,
    title: str,
    trigger: str,
    category: str,
    steps: List[Dict[str, Any]],
    estimated_time: Optional[str] = None,
    prerequisites: Optional[List[str]] = None,
    bia: Optional[Dict[str, Any]] = None,
    decided_by: Optional[List[str]] = None,
) -> Dict[str, Any]:
    category = category.lower()

    # ISO 22301:2019 §8.2.2: the recovery procedure carries the business
    # impact analysis of the function it recovers. Optional and additive: a
    # runbook without it is written byte for byte as before.
    if bia is not None:
        problemas = validar_bia(bia)
        if problemas:
            return emit_error("vault_runbook_save", "INVALID_VALUE",
                              "--bia inválido: " + "; ".join(problemas))
        bia = {k: str(bia[k]).strip() for k in CAMPOS_BIA if str(bia.get(k) or "").strip()}

    if category not in CATEGORIES:
        return emit_error("vault_runbook_save", "INVALID_VALUE", f"Categoría inválida: {category}. Válidas: {CATEGORIES}")

    # G-5/C-6 (2026-12-12): el guard de ownership vive, no es código muerto.
    # Si otro tool declara exclusividad sobre 08_Runbooks/<category>, esto
    # lo declara aquí y no como colisión descubierta después.
    assert_folder_owner("vault_runbook_save", f"08_Runbooks/{category}")

    safe_project = slugify(project)

    safe_title = slugify(title)

    folder = _runbooks_dir() / category

    filename = f"{safe_project}-{safe_title}.md"

    note_path = folder / filename

    timestamp = utcnow()

    note_path_candidate = folder / filename

    try:
        assert_within_vault(note_path_candidate, _raiz())

    except ValueError as exc:
        return {
            "ok": False,
            "error_code": "INVALID_PATH",
            "error": "INVALID_PATH",
            "message": str(exc),
        }

    frontmatter = Frontmatter()

    frontmatter.set("title", title, texto=True)

    frontmatter.set("id", str(uuid.uuid4()))

    frontmatter.set("project", project, texto=True)

    frontmatter.set("type", section_default_type("08_Runbooks"))

    frontmatter.set("category", category)

    frontmatter.set("trigger", trigger)

    frontmatter.lineas(status_frontmatter_lines("vault_runbook_save", "active"))

    frontmatter.set("executions", 0)

    frontmatter.set("createdAt", timestamp)

    frontmatter.set("updatedAt", timestamp)

    if estimated_time:
        frontmatter.set("estimatedTime", estimated_time)

    frontmatter.set("cia_integrity", "medium")

    frontmatter.set("cia_availability", "high")

    frontmatter.set("cia_sensitivity", "internal")

    frontmatter.set("tags", _repo().tags_de_guardado([safe_project, "runbook", category]))

    if bia:
        for campo, valor in bia.items():
            frontmatter.set(f"bia_{campo}", valor, texto=True)
        frontmatter.set("iso_bcm", "ISO 22301:2019 §8.2.2")

    frontmatter.set("agent", _agente())

    # RDD-8 / plan P2b: la decisión de la que nace esta nota, como relación
    # tipada. Un destino que no existe es hallazgo de auditoría (ADR-0009).
    relaciones = decidida_por(decided_by)
    if relaciones:
        frontmatter.set("relations", relaciones)


    body_sections = []

    body_sections.append(f"## Trigger\n\n>{trigger}")

    if bia:
        body_sections.append(
            "## Análisis de impacto (BIA)\n\n> ISO 22301:2019 §8.2.2\n\n| Campo | Valor |\n|---|---|\n"
            + "\n".join(f"| **{campo}** | {valor} |" for campo, valor in bia.items())
        )

    if prerequisites:
        body_sections.append(
            "## Prerequisitos\n\n" + "\n".join(f"- [ ] {p}" for p in prerequisites)
        )

    steps_content = ["## Pasos\n"]

    for i, step in enumerate(steps, 1):
        step_text = step.get("step", "")

        command = step.get("command")

        note = step.get("note")

        steps_content.append(f"\n### {i}. {step_text}")

        if command:
            steps_content.append(f"\n```bash\n{command}\n```")

        if note:
            steps_content.append(f"\n> ⚠️ {note}")

    body_sections.append("\n".join(steps_content))

    body_sections.append(
        "## Historial de Ejecuciones\n\n*Sin ejecuciones registradas.*"
    )

    # nota-escalonada S4: the lead says what the runbook is from its arguments.
    pasos = f"{len(steps)} pasos" if len(steps) != 1 else "un paso"
    disparador = " ".join(str(trigger or "").split()).rstrip(".")
    lead = (f"{title} es un runbook de categoría {category} del proyecto {project}, "
            f"con {pasos}. Su disparador es «{disparador}»")
    if estimated_time:
        lead += f" y su duración estimada, {estimated_time}"
    lead += (". Esta nota se generó con `vault_runbook_save` y sus ejecuciones "
             "se anotan en el Historial de Ejecuciones.")
    final_content = (frontmatter.render() + "\n\n" + nota_escalonada(title, lead)
                     + "\n" + "\n\n".join(body_sections))

    folder.mkdir(parents=True, exist_ok=True)

    escribir_nota_de_dominio(note_path, sanitize_content(final_content, dry_run=False)[0])

    return {
        "ok": True,
        **write_report(),
        "path": str(note_path.relative_to(_raiz())).replace("\\", "/"),
        "category": category,
        "steps": len(steps),
        **({"bia": bia} if bia else {}),
        "message": f"Runbook '{title}' saved to {category}/",
    }


def main():
    parser = argparse.ArgumentParser(
        description="Vault Runbook Save Tool",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""

Ejemplos:

  python vault_runbook_save.py --project "ans" --title "Deploy to Proxmox" --trigger "Manual deploy" --category "deploy" --steps '[{"step":"SSH to server","command":"ssh user@host"},{"step":"Pull latest","command":"git pull"}]'

  python vault_runbook_save.py --project "mi-api" --title "Memory Leak Debug" --trigger "High memory usage" --category "debug" --estimated_time "30 min"

  python vault_runbook_save.py --project "backend" --title "DB Migration" --trigger "Schema changes" --category "maintenance" --steps '[{"step":"Backup DB","command":"pg_dump ..."}]'

  python vault_runbook_save.py --project "ans" --title "Rollback Deploy" --trigger "Failed deployment" --category "rollback" --prerequisites "Access to server" "Git installed"

  python vault_runbook_save.py --project "ans" --title "Restore checkout" --trigger "Checkout down" --category "incident" --steps '[{"step":"Restore DB"}]' --bia '{"critical_function":"checkout","impact":"lost sales","rto":"4h","rpo":"15min","mtpd":"1d"}'



Notas:

  - VAULT_ROOT se detecta automaticamente desde la ubicacion del script

  - Categorias validas: deploy, debug, setup, rollback, maintenance, pipeline, incident

  - Cada paso puede tener: step (requerido), command (opcional), note (opcional)

""",
        allow_abbrev=False,
    )

    parser.add_argument("--project", type=proyecto_registrado("vault_runbook_save"), required=True, help="Project name")

    parser.add_argument("--title", required=True, help="Runbook title")

    parser.add_argument(
        "--trigger", required=True, help="When this runbook should be triggered"
    )

    parser.add_argument("--category", choices=CATEGORIES, required=True, help=f"Category: {CATEGORIES}")

    parser.add_argument("--steps", required=True, help="Steps as JSON array")

    parser.add_argument("--estimated_time", help="Estimated time (e.g., '30 min')")

    parser.add_argument("--prerequisites", nargs="*", help="Prerequisites list")

    parser.add_argument(
        "--bia",
        help="Business impact analysis (ISO 22301 §8.2.2) as a JSON object: "
             "critical_function (required), impact, rto, rpo, mtpd (durations like 4h, 30min, 2d)",
    )

    parser.add_argument("--decided_by", default=None,
                        help="Decisiones (ADR) de las que nace la nota, separadas por comas (stem, ruta o [[enlace]]): se escribe relations.decided_by")

    args = parser.parse_args()

    bia = None
    if args.bia is not None:
        try:
            bia = json.loads(args.bia)
        except json.JSONDecodeError:
            print(json.dumps(emit_error("vault_runbook_save", "ARG_JSON_INVALID",
                                        "Invalid JSON in --bia parameter"), ensure_ascii=False))
            return 1

    try:
        steps = json.loads(args.steps)

    except json.JSONDecodeError:
        # `main()` devuelve código de salida, no envelope. Ver la misma
        # corrección en `vault_infra_save`: el dict acababa en `sys.exit()`,
        # que lo convierte a entero y falla, y el mensaje escrito para este
        # caso no llegaba nunca a verse.
        print(json.dumps(emit_error("vault_runbook_save", "ARG_JSON_INVALID", "Invalid JSON in --steps parameter"), ensure_ascii=False))
        return 1

    # Misma corrección que en `vault_env_save`: se comprobaba que fuera JSON
    # pero no que fuera lo que la ayuda documenta. Un array de cadenas moría
    # abajo con `AttributeError` envuelto como fallo crítico interno.
    if not isinstance(steps, list) or not all(isinstance(s, dict) for s in steps):
        print(
            json.dumps(
                emit_error(
                    "vault_runbook_save",
                    "ARG_JSON_INVALID",
                    "--steps espera un array JSON de objetos, p. ej. "
                    '[{"step": "Hacer backup", "command": "pg_dump ..."}]',
                ),
                ensure_ascii=False,
            )
        )
        return 1

    result = vault_runbook_save(
        args.project,
        args.title,
        args.trigger,
        args.category,
        steps,
        args.estimated_time,
        args.prerequisites,
        bia=bia,
        decided_by=[d for d in (args.decided_by or "").split(",") if d.strip()],
    )

    print(json.dumps(result, indent=2, ensure_ascii=False))

    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(wrap_main(main, "vault_runbook_save"))
