#!/usr/bin/env python3

"""

Vault Flow Save Tool -- Save workflows, pipelines, lifecycles and dataflows



Saves structured flow documentation to 13_Flows/{type}/ with embedded Mermaid diagram.

Supports: workflow, pipeline, lifecycle, dataflow.



Mermaid diagram types by flow type:

  workflow  -> flowchart TD (multi-actor business process with decisions)

  pipeline  -> flowchart LR (CI/CD or data pipeline with stages)

  lifecycle -> stateDiagram-v2 (entity/component state machine)

  dataflow  -> flowchart TD (data transformation: source -> process -> destination)



Usage:

    python vault_flow_save.py --project "mi-api" --name "User Registration" --type workflow --description "Full user registration process" --mermaid "flowchart TD\\n  A[User] --> B[POST /register]"

    python vault_flow_save.py --project "ans" --name "CI Pipeline" --type pipeline --description "GitHub Actions build and deploy" --mermaid "flowchart LR\\n  A[Build] --> B[Test] --> C[Deploy]" --actors "GitHub Actions,Docker,K8s"

    python vault_flow_save.py --project "mi-api" --name "Order Lifecycle" --type lifecycle --description "Order entity state machine" --mermaid "stateDiagram-v2\\n  [*] --> Pending\\n  Pending --> Confirmed"

"""

import argparse

import json

import sys

from vault_errors import emit_error, wrap_main, proyecto_registrado
from vault_lib import yaml_scalar, slugify_strict, utcnow, campos_de_texto
from datetime import datetime, timezone
from vault_encoding import sanitize_content
from vault_io import assert_within_vault, write_report
from vault.autoria.nota_de_dominio import escribir_nota_de_dominio
import uuid

from pathlib import Path


from typing import Any, Dict, List, Optional


sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from vault.autoria.repositorio import RepositorioAutoria  # noqa: E402
from vault.kernel import construir  # noqa: E402
from vault.kernel.features_y_flujos import detectar_features_y_flujos  # noqa: E402
from vault.kernel.contenido import nota_escalonada  # noqa: E402
from vault.autoria.frontmatter import Frontmatter  # noqa: E402




def _raiz() -> Path:
    """La raiz del vault, resuelta al usarse."""
    return _repo().raiz


def _repo(root=None) -> RepositorioAutoria:
    """Resuelve el vault al usarse, no al importarse (AP-49)."""
    return RepositorioAutoria(construir(root))


def _flows_dir() -> Path:
    return _repo().seccion("13_Flows")


FLOW_TYPES = ["workflow", "pipeline", "lifecycle", "dataflow"]


MERMAID_HINTS = {
    "workflow": "flowchart TD",
    "pipeline": "flowchart LR",
    "lifecycle": "stateDiagram-v2",
    "dataflow": "flowchart TD",
}


def normalizar_pasos(pasos: Any):
    """(lista de pasos como objetos, motivo de rechazo o None).

    `--steps '["leer", "emitir"]'` es JSON válido y caía después en
    `AttributeError: 'str' object has no attribute 'get'` como UNEXPECTED_ERROR
    (H-BX-2, 2026-11-30). Un paso de texto es su nombre; cualquier otra forma
    se rechaza aquí con un motivo que el agente puede corregir.
    """
    if not isinstance(pasos, list):
        return None, "--steps debe ser una lista JSON de pasos (objetos o textos)"
    normalizados = []
    for i, paso in enumerate(pasos, start=1):
        if isinstance(paso, str):
            normalizados.append({"step": i, "name": paso})
        elif isinstance(paso, dict):
            normalizados.append(paso)
        else:
            return None, (f"--steps: el paso #{i} es {type(paso).__name__}; cada paso es "
                          "un objeto {step, name, actor, action} o un texto con su nombre")
    return normalizados, None


def vault_flow_save(
    project: str,
    name: str,
    flow_type: str,
    description: str,
    mermaid: str,
    steps: Optional[List[Dict[str, Any]]] = None,
    actors: Optional[str] = None,
    triggers: Optional[str] = None,
    pre_conditions: Optional[str] = None,
    post_conditions: Optional[str] = None,
    related_code: Optional[str] = None,
    tags: Optional[List[str]] = None,
) -> Dict[str, Any]:
    flow_type = flow_type.lower()

    if flow_type not in FLOW_TYPES:
        return emit_error("vault_flow_save", "INVALID_VALUE", f"Flow type '{flow_type}' not valid. Use: {FLOW_TYPES}")

    safe_project = slugify_strict(project)

    safe_name = slugify_strict(name)

    now = utcnow()

    note_id = str(uuid.uuid4())

    flow_dir = _flows_dir() / flow_type

    note_path = flow_dir / f"{safe_project}-{safe_name}.md"

    # Preserve id and createdAt if note exists

    created_at = now

    if note_path.exists():
        with open(note_path, "r", encoding="utf-8") as f:
            existing = f.read()

        # AP-44 (deuda #5): en texto, para volver a escribir lo que había; por
        # líneas, un `createdAt` entre comillas se reescribía con ellas dentro.
        previos = campos_de_texto(existing)

        if isinstance(previos.get("id"), str):
            note_id = previos["id"]

        if isinstance(previos.get("createdAt"), str):
            created_at = previos["createdAt"]

        action = "updated"

    else:
        action = "created"

    tag_list = list(tags or [])

    tag_list.extend([safe_project, "flow", flow_type])

    actors_list = [a.strip() for a in actors.split(",")] if actors else []

    related_list = [r.strip() for r in related_code.split(",")] if related_code else []

    try:
        assert_within_vault(note_path, _raiz())

    except ValueError as exc:
        return {
            "ok": False,
            "error_code": "INVALID_PATH",
            "error": "INVALID_PATH",
            "message": str(exc),
        }

    frontmatter = Frontmatter()
    frontmatter.set("id", note_id)
    frontmatter.set("title", name, texto=True)
    frontmatter.set("project", project, texto=True)
    frontmatter.set("flow_type", flow_type)
    frontmatter.set("type", "flow")
    frontmatter.set("createdAt", created_at)
    frontmatter.set("updatedAt", now)
    frontmatter.set("tags", list(dict.fromkeys(tag_list)))
    frontmatter.set("cia_integrity", "medium")
    frontmatter.set("cia_availability", "medium")
    frontmatter.set("cia_sensitivity", "internal")
    frontmatter.set("agent", "system")

    body = []

    body.append(f"**Proyecto:** `{project}`  |  **Tipo:** `{flow_type}`\n")

    body.append(f"## Descripcion\n\n{description}")

    meta_rows = []

    if triggers:
        meta_rows.append(f"| **Trigger** | {triggers} |")

    if actors_list:
        meta_rows.append(
            f"| **Actores** | {', '.join(f'`{a}`' for a in actors_list)} |"
        )

    if pre_conditions:
        meta_rows.append(f"| **Pre-condicion** | {pre_conditions} |")

    if post_conditions:
        meta_rows.append(f"| **Post-condicion** | {post_conditions} |")

    if related_list:
        links = ", ".join(f"`{r}`" for r in related_list)

        meta_rows.append(f"| **Codigo relacionado** | {links} |")

    if meta_rows:
        meta_block = ["## Metadata\n", "| Campo | Valor |", "|---|---|"] + meta_rows

        body.append("\n".join(meta_block))

    # Mermaid diagram

    body.append(f"## Diagrama\n\n```mermaid\n{mermaid}\n```")

    # Steps table

    if steps:
        step_rows = [
            "## Pasos\n",
            "| # | Nombre | Actor | Accion |",
            "|---|---|---|---|",
        ]

        for s in steps:
            step_rows.append(
                f"| {s.get('step', '')} | {s.get('name', '')} | `{s.get('actor', '')}` | {s.get('action', '')} |"
            )

        body.append("\n".join(step_rows))

    # nota-escalonada S4: the lead says what the flow is from its arguments.
    lead = f"{name} es un flujo de tipo {flow_type} del proyecto {project}"
    if steps:
        lead += f", en {len(steps)} pasos" if len(steps) != 1 else ", en un paso"
    lead += (". Su diagrama Mermaid está en la sección Diagrama de esta nota, que se "
             "generó con `vault_flow_save` en la sección de flujos del vault.")
    final_content = (frontmatter.render() + "\n\n" + nota_escalonada(name, lead)
                     + "\n" + "\n\n".join(body))

    flow_dir.mkdir(parents=True, exist_ok=True)

    escribir_nota_de_dominio(note_path, sanitize_content(final_content, dry_run=False)[0])

    return {
        "ok": True,
        **write_report(),
        "path": str(note_path.relative_to(_raiz())).replace("\\", "/"),
        "type": flow_type,
        "action": action,
    }


def vault_flow_scan_and_save(
    project: str,
    scan_path: str,
    feature: Optional[str] = None,
    max_flows: int = 10,
    tags: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Escanea `scan_path` y persiste en `13_Flows/workflow/` los flujos de valor detectados."""
    objetivo = Path(scan_path).expanduser().resolve()
    if not objetivo.exists():
        return emit_error("vault_flow_save", "FILE_NOT_FOUND", f"No existe la ruta a escanear: {scan_path}")

    informe = detectar_features_y_flujos(objetivo, filtro_feature=feature)
    flujos = informe["flows"][: max(1, int(max_flows))]
    guardados: List[Dict[str, Any]] = []
    created = 0
    updated = 0

    for flujo in flujos:
        vs = flujo["value_stream"]
        etapas = " -> ".join(vs.get("stages") or [])
        decisiones = "; ".join(vs.get("decisions") or [])
        desc = (
            f"Flujo detectado deterministamente desde `{flujo['entry_file']}:{flujo['entry_line']}` "
            f"(simbolo `{flujo['entry_symbol']}`, tipo `{flujo['kind']}`). "
            f"Etapas de valor: {etapas or 'N/A'}."
        )
        if decisiones:
            desc += f" Puntos de decision: {decisiones}."

        res = vault_flow_save(
            project=project,
            name=flujo["name"],
            flow_type="workflow",
            description=desc,
            mermaid=flujo["mermaid"],
            steps=flujo["steps"],
            actors=",".join(vs.get("actors") or []),
            triggers=vs.get("trigger"),
            post_conditions=vs.get("outcome"),
            related_code=",".join(flujo.get("related_code") or []),
            tags=list(tags or []) + ["auto-detected", flujo["kind"]],
        )
        if not res.get("ok"):
            return res
        if res.get("action") == "created":
            created += 1
        else:
            updated += 1
        guardados.append({
            "name": flujo["name"],
            "path": res["path"],
            "action": res["action"],
            "steps_count": flujo["steps_count"],
        })

    return {
        "ok": True,
        "mode": "scan_and_save",
        "project": project,
        "target": informe["target"],
        "files_scanned": informe["files_scanned"],
        "features_count": informe["features_count"],
        "flows_detected": informe["flows_count"],
        "flows_saved": len(guardados),
        "written": len(guardados),
        "created": created,
        "updated": updated,
        "saved_flows": guardados,
    }


def main():
    parser = argparse.ArgumentParser(
        description="Vault Flow Save Tool -- workflows, pipelines, lifecycles, dataflows",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=f"""

Tipos de flow y diagrama Mermaid recomendado:

  workflow  -> {MERMAID_HINTS["workflow"]}  (proceso de negocio multi-actor)

  pipeline  -> {MERMAID_HINTS["pipeline"]}  (CI/CD o data pipeline con etapas)

  lifecycle -> {MERMAID_HINTS["lifecycle"]}  (maquina de estados de entidad/componente)

  dataflow  -> {MERMAID_HINTS["dataflow"]}  (transformacion de datos)


Ejemplos:

  # Workflow de negocio

  python vault_flow_save.py --project "mi-api" --name "User Registration" --type workflow \\

    --description "Full registration process with email verification" \\

    --mermaid "flowchart TD\\n  A[User fills form] --> B[POST /register]\\n  B --> C{{Email exists?}}\\n  C -->|No| D[Create user]\\n  C -->|Yes| E[Return 409]" \\

    --actors "User,API,Database,EmailService" \\

    --triggers "User accesses /register" \\

    --steps '[{{"step":1,"name":"Submit form","actor":"User","action":"POST /register"}},{{"step":2,"name":"Validate email","actor":"API","action":"Check DB uniqueness"}}]'


  # Pipeline CI/CD

  python vault_flow_save.py --project "ans" --name "Deploy Pipeline" --type pipeline \\

    --description "GitHub Actions build test deploy" \\

    --mermaid "flowchart LR\\n  Build --> Test --> DockerBuild --> Deploy" \\

    --actors "GitHub Actions,Docker,Kubernetes"


  # Ciclo de vida de entidad

  python vault_flow_save.py --project "mi-api" --name "Order Lifecycle" --type lifecycle \\

    --description "Order state machine from creation to fulfillment" \\

    --mermaid "stateDiagram-v2\\n  [*] --> Pending\\n  Pending --> Confirmed : payment_ok\\n  Confirmed --> Shipped : warehouse_ok\\n  Shipped --> [*] : delivered"


  # Dataflow

  python vault_flow_save.py --project "ans" --name "Log Processing" --type dataflow \\

    --description "Raw logs to structured metrics" \\

    --mermaid "flowchart TD\\n  A[Raw Logs] --> B[Parser]\\n  B --> C[Aggregator]\\n  C --> D[(TimeSeries DB)]"


Notas:

  - VAULT_ROOT se detecta automaticamente desde la ubicacion del script

  - Las notas se guardan en 13_Flows/{{type}}/{{project}}-{{name}}.md

  - --steps acepta JSON array: [{{"step":1,"name":"...","actor":"...","action":"..."}}]

  - --related_code acepta rutas separadas por coma: "src/auth.py,src/user.py"

""",
        allow_abbrev=False,
    )

    parser.add_argument("--project", type=proyecto_registrado("vault_flow_save"), required=True, help="Project slug")

    parser.add_argument("--scan-path", dest="scan_path", help="Ruta interna o externa de codigo para detectar y guardar flujos automaticamente")

    parser.add_argument("--feature", help="Filtro opcional de feature/capacidad al usar --scan-path")

    parser.add_argument("--max-flows", dest="max_flows", type=int, default=10, help="Maximo de flujos a persistir con --scan-path (default: 10)")

    parser.add_argument("--name", required=False, help="Flow name")

    parser.add_argument(
        "--type", choices=FLOW_TYPES, required=False, dest="flow_type", help=f"Flow type: {FLOW_TYPES}"
    )

    parser.add_argument(
        "--description", required=False, help="What this flow does (1-3 lines)"
    )

    parser.add_argument(
        "--mermaid", required=False, help="Mermaid diagram source (without backticks)"
    )

    parser.add_argument(
        "--steps",
        help='JSON array: [{"step":1,"name":"...","actor":"...","action":"..."}]',
    )

    parser.add_argument(
        "--actors", help="Comma-separated list of actors/systems involved"
    )

    parser.add_argument("--triggers", help="What initiates this flow")

    parser.add_argument(
        "--pre_conditions", help="Required state before the flow starts"
    )

    parser.add_argument(
        "--post_conditions", help="Guaranteed state after the flow completes"
    )

    parser.add_argument(
        "--related_code", help="Comma-separated file paths of related source code"
    )

    parser.add_argument("--tags", nargs="*", help="Additional tags")

    args = parser.parse_args()

    if args.scan_path:
        result = vault_flow_scan_and_save(
            project=args.project,
            scan_path=args.scan_path,
            feature=args.feature,
            max_flows=args.max_flows,
            tags=args.tags,
        )
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 0 if result["ok"] else 1

    faltantes = [
        flag for flag, val in (
            ("--name", args.name),
            ("--type", args.flow_type),
            ("--description", args.description),
            ("--mermaid", args.mermaid),
        )
        if not val
    ]
    if faltantes:
        parser.error(f"the following arguments are required: {', '.join(faltantes)} (unless --scan-path is used)")

    steps = None

    if args.steps:
        try:
            steps = json.loads(args.steps)

        except json.JSONDecodeError as e:
            print(json.dumps(emit_error("vault_flow_save", "ARG_JSON_INVALID", f"Invalid JSON in --steps: {e}"), ensure_ascii=False))

            return 1
        steps, motivo = normalizar_pasos(steps)
        if motivo:
            print(json.dumps(emit_error("vault_flow_save", "INVALID_INPUT", motivo), ensure_ascii=False))
            return 1

    result = vault_flow_save(
        args.project,
        args.name,
        args.flow_type,
        args.description,
        args.mermaid,
        steps,
        args.actors,
        args.triggers,
        args.pre_conditions,
        args.post_conditions,
        args.related_code,
        args.tags,
    )

    print(json.dumps(result, indent=2, ensure_ascii=False))

    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(wrap_main(main, "vault_flow_save"))
