#!/usr/bin/env python3

"""

Vault Infra Save Tool — Save infrastructure components



Saves infrastructure components and auto-generates network map Mermaid diagram.

Components stored in 09_Infrastructure/ subfolders by type.



Usage:

    python vault_infra_save.py --name "proxmox-main" --type "server" --description "Main Proxmox host" --config '{"ip":"192.168.1.10","os":"Proxmox VE 8.1","cpu":"32 cores","ram":"128 GB"}' --location "homelab"

    python vault_infra_save.py --name "postgres-primary" --type "database" --config '{"ip":"192.168.1.30","port":5432,"version":"16"}' --location "homelab" --connections '[{"to":"app-backend","protocol":"TCP","port":5432}]'

"""

import argparse

import json

import re

import sys

from vault_errors import emit_error, wrap_main, proyecto_registrado
from vault_norms_catalog import status_frontmatter_lines
from vault_lib import yaml_scalar, slugify_strict, utcnow
from datetime import datetime, timezone
from vault_io import (
    indice_compartido,
    write_report,
    atomic_write_json,
    assert_within_vault,
)
from vault.autoria.nota_de_dominio import escribir_nota_de_dominio
import uuid

from pathlib import Path


from typing import Any, Dict, List, Optional


sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from vault.autoria.repositorio import RepositorioAutoria  # noqa: E402
from vault.kernel import construir, proyectos as _proyectos  # noqa: E402
from vault.kernel.contenido import con_titulo, nota_escalonada  # noqa: E402
from vault.kernel.frontmatter_escritura import conservar_nota_generada  # noqa: E402
from vault.autoria.frontmatter import Frontmatter  # noqa: E402


def _raiz() -> Path:
    """La raiz del vault, resuelta al usarse."""
    return _repo().raiz


def _repo(root=None) -> RepositorioAutoria:
    """Resuelve el vault al usarse, no al importarse (AP-49)."""
    return RepositorioAutoria(construir(root))


def _infra_dir() -> Path:
    return _repo().seccion("09_Infrastructure")


def _index_file() -> Path:
    return _repo().seccion("09_Infrastructure") / ".infra-index.json"


COMPONENT_TYPES = {
    "server": "servers",
    "vm": "servers",
    "container": "containers",
    "service": "services",
    "database": "databases",
    "queue": "databases",
    "storage": "databases",
    "proxy": "network",
    "loadbalancer": "network",
    "network": "network",
    "firewall": "network",
    "cdn": "network",
    "pipeline": "pipelines",
    "secret": "secrets",
    "data_source": "data-sources",
}

#: Límite duro (16 KB) y claves prohibidas para `data_source` (SPEC-04): el vault
#: guarda únicamente el mapa operativo de acceso a datos, nunca volcados tabulares.
MAX_DATA_SOURCE_CONFIG_BYTES = 16_384
CLAVES_PROHIBIDAS_DATA_SOURCE = frozenset({
    "rows", "records", "dump", "raw_data", "table_dump", "csv_data",
})


LOCATIONS = [
    "local",
    "homelab",
    "vps",
    "cloud-aws",
    "cloud-gcp",
    "cloud-azure",
    "cloud-other",
    "datacenter",
    "hybrid",
]


TYPE_SHAPES = {
    "server": "🖥️ {name}\n{ip}\n{os}",
    "vm": "🖥️ {name}\n{ip}",
    "container": "📦 {name}\n{version}",
    "service": "⚙️ {name}\n:{port}",
    "database": '("{name}\n:{port})',
    "queue": '("{name}\n:{port})',
    "storage": '("{name})',
    "proxy": "[/{name}\n:{port}/]",
    "loadbalancer": "[/{name}]",
    "network": "{{{name}}}",
    "firewall": "{{{name}}}",
    "cdn": "[{name}]",
}


# superseded_by: vault_io.indice_compartido
#
# Leia/escribia el indice fuera de todo tramo exclusivo, que es justo el
# lost update que `indice_compartido` cierra. Se conserva con su contrato
# intacto por la politica de no-derogacion: ya no lo llama el camino de
# guardado, y no debe volver a llamarlo. Si necesitas el indice, entra por
# `indice_compartido`, que cubre desde la lectura hasta la escritura.
def load_index() -> Dict[str, Any]:
    try:
        with open(_index_file(), "r", encoding="utf-8") as f:
            data = json.load(f)
            if "locations" not in data:
                data["locations"] = {}
            return data

    except (FileNotFoundError, json.JSONDecodeError):
        return {"components": [], "locations": {}}


# superseded_by: vault_io.indice_compartido
#
# Leia/escribia el indice fuera de todo tramo exclusivo, que es justo el
# lost update que `indice_compartido` cierra. Se conserva con su contrato
# intacto por la politica de no-derogacion: ya no lo llama el camino de
# guardado, y no debe volver a llamarlo. Si necesitas el indice, entra por
# `indice_compartido`, que cubre desde la lectura hasta la escritura.
def save_index(data: Dict[str, Any]) -> None:
    _infra_dir().mkdir(parents=True, exist_ok=True)

    atomic_write_json(_index_file(), data)


def generate_infra_map(
    components: List[Dict],
    project: Optional[str] = None,
    location: Optional[str] = None,
) -> str:
    es_del = _proyectos.pertenencia_en(_raiz(), project)
    if project:
        components = [
            c for c in components if es_del(c.get("project"))
        ]

    if location:
        components = [c for c in components if c.get("location", "") == location]

    by_location: Dict[str, List[Dict]] = {}

    for comp in components:
        loc = comp.get("location", "unknown")

        if loc not in by_location:
            by_location[loc] = []

        by_location[loc].append(comp)

    lines = ["graph LR"]

    for loc, comps in sorted(by_location.items()):
        loc_label = loc.replace("-", " ").title()

        lines.append(f'    subgraph {loc}["🏠 {loc_label}"]')

        for comp in comps:
            name = slugify_strict(comp["name"])

            ctype = comp.get("type", "service")

            config = comp.get("config", {})

            ip = config.get("ip", "")

            port = config.get("port", "")

            os_val = config.get("os", "")

            version = config.get("version", "")

            shape_template = TYPE_SHAPES.get(ctype, '"{name}"')

            node_content = shape_template.format(
                name=comp["name"],
                ip=ip,
                port=port,
                os=os_val,
                version=version,
            )

            lines.append(f"        {name}{node_content}")

        lines.append("    end")

    connections_added = set()

    for comp in components:
        for conn in comp.get("connections", []):
            from_name = slugify_strict(comp["name"])

            to_name = slugify_strict(conn.get("to", ""))

            protocol = conn.get("protocol", "TCP")

            port = conn.get("port", "")

            edge = (from_name, to_name)

            if edge not in connections_added:
                lines.append(f'    {from_name} -->|"{protocol}:{port}"| {to_name}')

                connections_added.add(edge)

    return "\n".join(lines)


def save_infra_map(
    components: List[Dict],
    project: Optional[str] = None,
    location: Optional[str] = None,
) -> Path:
    mermaid_content = generate_infra_map(components, project, location)

    map_path = _infra_dir() / "infra-map.md"

    frontmatter = Frontmatter()

    frontmatter.set("title", "Infrastructure Map")

    frontmatter.set("updatedAt", utcnow())

    if project:
        frontmatter.set("project", project, texto=True)

    if location:
        frontmatter.set("location", location)

    frontmatter.set("tags", sorted({"infra", "infra-map", *([slugify_strict(project)] if project else [])}))


    cuerpo = "\n## Network Map\n\n```mermaid\n" + mermaid_content + "\n```\n"

    # Mismo cuerpo ⇒ mismo documento (v41.12): el mapa derivado de los mismos
    # componentes no mueve el fichero por mover su `updatedAt`. Por el escritor
    # de dominio, que además completa el contrato (id, cia_*, agent, tags,
    # type, status) que el mapa no llevaba y `vault_validate` daba por inválido.
    escribir_nota_de_dominio(
        map_path,
        frontmatter.render() + "\n\n" + con_titulo("Infrastructure Map", cuerpo),
        campos=("createdAt",),
    )

    return map_path


def normalizar_conexiones(conexiones):
    """(lista de conexiones como objetos, motivo de rechazo o None).

    Una conexión de texto es su destino (`"app"` → `{"to": "app"}`); cualquier
    otra forma se rechaza con un motivo que el agente puede corregir (FLAG-002).
    """
    if not isinstance(conexiones, list):
        return None, "--connections debe ser una lista JSON de conexiones (objetos o textos)"
    salida = []
    for i, c in enumerate(conexiones, start=1):
        if isinstance(c, str):
            salida.append({"to": c})
        elif isinstance(c, dict):
            salida.append(c)
        else:
            return None, (f"--connections: la conexión #{i} es {type(c).__name__}; cada "
                          "conexión es un objeto {to, protocol, port} o un texto con su destino")
    return salida, None


def vault_infra_save(
    name: str,
    type: str,
    description: str,
    config: Dict[str, Any],
    connections: Optional[List[Dict[str, Any]]] = None,
    location: str = "local",
    project: Optional[str] = None,
    status: Optional[str] = None,
    tags: Optional[List[str]] = None,
) -> Dict[str, Any]:
    component_type = type.lower()

    if component_type not in COMPONENT_TYPES:
        return emit_error("vault_infra_save", "INVALID_VALUE", f"Tipo inválido: {type}. Válidos: {list(COMPONENT_TYPES.keys())}")

    if component_type == "data_source":
        cfg_dict = config if isinstance(config, dict) else {}
        claves_dump = sorted(k for k in cfg_dict if str(k).strip().lower() in CLAVES_PROHIBIDAS_DATA_SOURCE)
        if claves_dump:
            return emit_error(
                "vault_infra_save", "VALIDATION_FAILED",
                f"SPEC-04: `data_source` no permite volcado de datos en bruto (claves prohibidas: {claves_dump}). "
                "Guarda solo el mapa operativo (source_system, entities, canonical_fields, query_guide, freshness_sla).",
            )
        tamano_cfg = len(json.dumps(cfg_dict, ensure_ascii=False).encode("utf-8"))
        if tamano_cfg > MAX_DATA_SOURCE_CONFIG_BYTES:
            return emit_error(
                "vault_infra_save", "VALIDATION_FAILED",
                f"SPEC-04: `data_source` excede el tope de {MAX_DATA_SOURCE_CONFIG_BYTES} bytes ({tamano_cfg} bytes); "
                "el vault almacena el mapa de acceso, no dumps de datos.",
            )

    if location not in LOCATIONS:
        return emit_error("vault_infra_save", "INVALID_VALUE", f"Ubicación inválida: {location}. Válidas: {LOCATIONS}")

    folder = _infra_dir() / COMPONENT_TYPES[component_type]

    safe_name = slugify_strict(name)

    filename = f"{safe_name}.md"

    note_path = folder / filename

    timestamp = utcnow()

    try:
        assert_within_vault(note_path, _raiz())

    except ValueError as exc:
        return {
            "ok": False,
            "error_code": "INVALID_PATH",
            "error": "INVALID_PATH",
            "message": str(exc),
        }

    cia_sensitivity = "restricted" if component_type == "secret" else "internal"

    cia_integrity = (
        "high" if component_type in ("server", "database", "secret") else "medium"
    )

    frontmatter = Frontmatter()

    frontmatter.set("title", name, texto=True)

    frontmatter.set("id", str(uuid.uuid4()))

    frontmatter.set("type", component_type)

    frontmatter.set("location", location)

    frontmatter.set("createdAt", timestamp)

    frontmatter.set("updatedAt", timestamp)

    if project:
        frontmatter.set("project", project, texto=True)

    if status:
        frontmatter.lineas(status_frontmatter_lines("vault_infra_save", status))

    # Sin `--tags` la nota salía con `tags: []` —válida para `vault_validate`,
    # penalizada por `vault_audit` (AP-26)—, medido en la copia de SMART POS CR
    # el 2026-11-30. El tipo y el proyecto son las etiquetas que ya se conocen.
    frontmatter.set("tags", tags or sorted({"infra", slugify_strict(component_type),
                                            *([slugify_strict(project)] if project else [])}))

    frontmatter.set("cia_integrity", cia_integrity)

    frontmatter.set("cia_availability", "high")

    frontmatter.set("cia_sensitivity", cia_sensitivity)

    frontmatter.set("agent", "system")


    body_sections = [f"## Descripción\n\n{description}\n"]

    if component_type == "secret":
        provider = config.get("provider", "N/A")

        scope = config.get("scope", "N/A")

        rotation = config.get("rotation_policy", "N/A")

        owner = config.get("owner", "N/A")

        body_sections.append(f"""## Secreto — Metadatos


| Campo | Valor |

|---|---|

| Proveedor | {provider} |

| Scope | {scope} |

| Política de rotación | {rotation} |

| Owner | {owner} |


> **Nota:** El valor real del secreto nunca se documenta aquí.

""")

    elif component_type == "pipeline":
        platform = config.get("platform", "N/A")

        stages = config.get("stages", [])

        triggers = config.get("trigger", "N/A")

        artifact = config.get("artifact", "N/A")

        body_sections.append(f"""## Pipeline CI/CD


| Campo | Valor |

|---|---|

| Plataforma | {platform} |

| Triggers | {triggers} |

| Artefacto | {artifact} |


**Etapas:**

""")

        if isinstance(stages, list):
            for stage in stages:
                body_sections.append(f"- {stage}")

    else:
        config_content = ["## Configuración\n"]

        for key, value in config.items():
            config_content.append(f"- **{key}**: `{value}`")

        body_sections.append("\n".join(config_content))

    if connections:
        conn_content = ["## Conexiones\n"]

        for conn in connections:
            to = conn.get("to", "")

            protocol = conn.get("protocol", "")

            port = conn.get("port", "")

            desc = conn.get("description", "")

            conn_content.append(f"- → **{to}** ({protocol}:{port})")

            if desc:
                conn_content.append(f"  - {desc}")

        body_sections.append("\n".join(conn_content))

    # nota-escalonada S4: the lead says what the component is from its arguments.
    lead = f"{name} es un componente de infraestructura de tipo {type}"
    if project:
        lead += f" del proyecto {project}"
    if location:
        lead += f", ubicado en {location}"
    lead += (". Su configuración está en esta nota, que se generó con `vault_infra_save` "
             "en la sección de infraestructura del vault y alimenta su mapa de infraestructura.")
    final_content = (frontmatter.render() + "\n\n" + nota_escalonada(name, lead)
                     + "\n" + "\n\n".join(body_sections))

    folder.mkdir(parents=True, exist_ok=True)

    # Mismo cuerpo ⇒ misma nota (v41.12): re-guardar el mismo componente no
    # fabrica id ni sellos nuevos.
    final_content = conservar_nota_generada(note_path, final_content,
                                            campos=("createdAt",))

    escribir_nota_de_dominio(note_path, final_content)

    # El lock abarca desde la lectura hasta la escritura, no solo la
    # escritura: este indice es tambien el contador del correlativo, y
    # reservar el numero fuera del tramo exclusivo hace que dos guardados
    # concurrentes obtengan el mismo id y el mismo nombre de fichero.
    with indice_compartido(_index_file(), {"components": [], "locations": {}}) as index:

        new_component = {
            "id": str(uuid.uuid4()),
            "name": name,
            "type": component_type,
            "location": location,
            "config": config,
            "connections": connections or [],
            "project": project,
            "status": status,
            "updatedAt": timestamp,
        }

        for i, comp in enumerate(index["components"]):
            if slugify_strict(comp["name"]) == safe_name:
                # La identidad del componente es estable (v41.12): re-guardar
                # lo idéntico no fabrica id nuevo ni mueve `updatedAt` — el
                # C3 del auditor media la reescritura del índice como trabajo.
                nuevo = {**new_component, "id": comp.get("id") or new_component["id"]}
                previo = {k: v for k, v in comp.items() if k != "updatedAt"}
                nuevo_sin_sello = {k: v for k, v in nuevo.items()
                                   if k != "updatedAt"}
                if previo != nuevo_sin_sello:
                    index["components"][i] = nuevo
                else:
                    index["components"][i] = comp

                break

        else:
            index["components"].append(new_component)

        if location not in index["locations"]:
            index["locations"][location] = []

        if name not in index["locations"][location]:
            index["locations"][location].append(name)


    save_infra_map(index["components"], project, location)

    return {
        "ok": True,
        **write_report(),
        "path": str(note_path.relative_to(_raiz())).replace("\\", "/"),
        "type": component_type,
        "infraMapUpdated": True,
    }


def main():
    parser = argparse.ArgumentParser(
        description="Vault Infra Save Tool",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""

Ejemplos:

  python vault_infra_save.py --name "proxmox-main" --type "server" --description "Main Proxmox host" --config '{"ip":"192.168.1.10","os":"Proxmox VE 8.1"}' --location "homelab"

  python vault_infra_save.py --name "postgres-primary" --type "database" --config '{"ip":"192.168.1.30","port":5432}' --location "homelab" --connections '[{"to":"app-backend","protocol":"TCP","port":5432}]'

  python vault_infra_save.py --name "api-gateway" --type "proxy" --config '{"ip":"10.0.0.1","port":443}' --location "cloud-aws" --project "mi-api"

  python vault_infra_save.py --name "redis-cache" --type "service" --config '{"ip":"10.0.0.5","port":6379}' --location "local" --status "active"



Notas:

  - VAULT_ROOT se detecta automaticamente desde la ubicacion del script

  - Actualiza automaticamente el mapa de infraestructura (infra-map.md)

  - Ubicaciones validas: local, homelab, vps, cloud-aws, cloud-gcp, cloud-azure, datacenter, hybrid

""",
        allow_abbrev=False,
    )

    parser.add_argument("--name", required=True, help="Component name")

    parser.add_argument(
        "--type", choices=list(COMPONENT_TYPES), required=True, help=f"Component type: {list(COMPONENT_TYPES.keys())}"
    )

    parser.add_argument("--description", required=True, help="Component description")

    parser.add_argument("--config", required=True, help="Config as JSON object")

    parser.add_argument("--connections", help="Connections as JSON array")

    parser.add_argument("--location", choices=LOCATIONS, default="local", help=f"Location: {LOCATIONS}")

    parser.add_argument("--project", type=proyecto_registrado("vault_infra_save"), help="Optional project")

    parser.add_argument("--status", help="Component status")

    parser.add_argument("--tags", nargs="*", help="Tags")

    args = parser.parse_args()

    try:
        config = json.loads(args.config)

    except json.JSONDecodeError:
        # `main()` devuelve código de salida, no envelope. Devolver el dict
        # aquí lo llevaba a `sys.exit()`, que intenta convertirlo a entero y
        # revienta: el usuario veía un UNEXPECTED_ERROR de severidad crítica
        # en lugar de este mensaje, escrito para exactamente este caso.
        print(json.dumps(emit_error("vault_infra_save", "ARG_JSON_INVALID", "Invalid JSON in --config"), ensure_ascii=False))
        return 1

    connections = None

    if args.connections:
        try:
            connections = json.loads(args.connections)

        except json.JSONDecodeError:
            print(
                json.dumps(emit_error("vault_infra_save", "ARG_JSON_INVALID", "Invalid JSON in --connections"), ensure_ascii=False)
            )
            return 1

    motivo = None
    if not isinstance(config, dict):
        motivo = "--config debe ser un objeto JSON ({\"clave\": valor})"
    elif connections is not None:
        connections, motivo = normalizar_conexiones(connections)
    if motivo:
        # FLAG-002: una forma JSON válida pero ajena (lista, null, números)
        # caía en AttributeError como UNEXPECTED_ERROR.
        print(json.dumps(emit_error("vault_infra_save", "INVALID_INPUT", motivo), ensure_ascii=False))
        return 1

    result = vault_infra_save(
        args.name,
        args.type,
        args.description,
        config,
        connections,
        args.location,
        args.project,
        args.status,
        args.tags,
    )

    print(json.dumps(result, indent=2, ensure_ascii=False))

    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(wrap_main(main, "vault_infra_save"))
