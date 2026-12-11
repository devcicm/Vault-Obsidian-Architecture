#!/usr/bin/env python3

"""

Vault Code Relation Tool — Register relations between code files



Adds a cardinality relation between two code files and auto-regenerates code-map.md.

Relation persisted in 11_Code/.code-index.json.



Usage:

    python vault_code_relation.py --project "ans" --from_file "src/server.py" --to_file "src/core/models.py" --relation_type "imports" --cardinality "1:1"

    python vault_code_relation.py --project "ans" --from_file "src/api.py" --to_file "src/service.py" --relation_type "calls" --cardinality "1:N"

"""

import argparse

import json

import re

import sys

from vault_errors import emit_error, wrap_main, proyecto_registrado
from vault_lib import slugify_strict, utcnow
import uuid

from pathlib import Path
from typing import Any, Dict, List, Optional


from vault_encoding import sanitize_content
from vault_io import (
    atomic_write_text,
    atomic_write_json,
    cargar_indice,
    guardar_indice,
    write_report,
    indice_compartido,
    owner_por_defecto,
)

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from vault.grafo.repositorio import RepositorioGrafo  # noqa: E402
from vault.kernel import construir, proyectos as _proyectos  # noqa: E402
from vault.kernel.frontmatter_escritura import Frontmatter  # noqa: E402



from vault.kernel.frontmatter_escritura import conservar_nota_generada  # noqa: E402

def _raiz() -> Path:
    """La raiz del vault, resuelta al usarse."""
    return _repo().raiz


def _repo(root=None) -> RepositorioGrafo:
    """Resuelve el vault al usarse, no al importarse (AP-49)."""
    return RepositorioGrafo(construir(root))


def _code_dir() -> Path:
    return _repo().dir_codigo


def _index_file() -> Path:
    """Resuelto al usarse: como constante de módulo se fijaba al importar (AP-49)."""
    return _code_dir() / ".code-index.json"


RELATION_TYPES = [
    "imports",
    "extends",
    "implements",
    "calls",
    "uses",
    "re-exports",
    "depends_on",
]


CARDINALITIES = ["1:1", "1:N", "N:1", "N:M"]


# superseded_by: vault_io.indice_compartido
#
# Leia/escribia el indice fuera de todo tramo exclusivo, que es justo el
# lost update que `indice_compartido` cierra. Se conserva con su contrato
# intacto por la politica de no-derogacion: ya no lo llama el camino de
# guardado, y no debe volver a llamarlo. Si necesitas el indice, entra por
# `indice_compartido`, que cubre desde la lectura hasta la escritura.
def load_index() -> Dict[str, Any]:
    """El índice del grupo de código. El cuerpo es del dueño (`vault_io`)."""
    return cargar_indice(_index_file(), {"modules": [], "relations": []})


# superseded_by: vault_io.indice_compartido
#
# Leia/escribia el indice fuera de todo tramo exclusivo, que es justo el
# lost update que `indice_compartido` cierra. Se conserva con su contrato
# intacto por la politica de no-derogacion: ya no lo llama el camino de
# guardado, y no debe volver a llamarlo. Si necesitas el indice, entra por
# `indice_compartido`, que cubre desde la lectura hasta la escritura.
def save_index(data: Dict[str, Any]) -> None:
    """El cuerpo es del dueño (`vault_io`); el contrato, intacto."""
    guardar_indice(_index_file(), data)


def get_module_nodes(index: Dict[str, Any], project: str) -> List[Dict]:
    es_del = _proyectos.pertenencia_en(_raiz(), project)
    return [
        m
        for m in index.get("modules", [])
        if es_del(m.get("project"))
    ]


def generate_code_map(project: str, index: Dict[str, Any]) -> str:
    es_del = _proyectos.pertenencia_en(_raiz(), project)
    modules = get_module_nodes(index, project)

    relations = [
        r
        for r in index.get("relations", [])
        if es_del(r.get("project"))
    ]

    if not modules:
        return "graph TD\n    empty[No modules documented]"

    lines = ["graph TD"]

    node_map = {}

    for i, mod in enumerate(modules):
        title = mod.get("title", mod.get("filePath", ""))

        node_id = f"N{i}"

        lines.append(f'    {node_id}["{title}"]')

        node_map[mod["filePath"]] = node_id

    for rel in relations:
        from_path = rel.get("from", "")

        to_path = rel.get("to", "")

        rel_type = rel.get("type", "")

        cardinality = rel.get("cardinality", "")

        label = rel.get("label", "")

        from_id = node_map.get(from_path)

        to_id = node_map.get(to_path)

        if from_id and to_id:
            label_str = f"{rel_type}"

            if cardinality:
                label_str += f" {cardinality}"

            if label:
                label_str += f" ({label})"

            arrow = "-->"

            if rel_type == "implements":
                arrow = "-.->"

            elif rel_type == "re-exports":
                arrow = "==>"

            lines.append(f'    {from_id} {arrow}|"{label_str}"| {to_id}')

    return "\n".join(lines)


def save_code_map(project: str, mermaid_content: str) -> Path:
    safe_project = slugify_strict(project)

    map_dir = _code_dir() / safe_project

    map_dir.mkdir(parents=True, exist_ok=True)

    map_path = map_dir / "code-map.md"

    timestamp = utcnow()

    # El mapa es una nota del vault, no un artefacto suelto: sin `id`, `status`,
    # CIA, `agent` ni `tags` el audit lo cuenta como deudora (AP-12, AP-13,
    # AP-16, AP-26, AP-29, AP-30) y su autor no se sabe. El bloque base lo
    # escribe su dueño en el nucleo (AP-57) y conserva el `id` y el `createdAt`
    # de la nota previa: regenerar el mapa lo edita, no crea otra nota.
    previo: Dict[str, Any] = {}
    if map_path.is_file():
        from vault.kernel.frontmatter_parsing import parse_frontmatter
        previo = parse_frontmatter(
            map_path.read_text(encoding="utf-8", errors="replace")) or {}
    tags_previos = previo.get("tags") if isinstance(previo.get("tags"), list) else []

    # AP-46: el bloque lo escribe su dueño; aquí solo se declaran los campos.
    frontmatter = [
        Frontmatter()
        .set("title", f"Code Map - {project}")
        .set("project", project, texto=True)
        .set("type", "code-map")
        .base(
            "11_Code",
            timestamp,
            tags={safe_project, "code-map", *[str(t) for t in tags_previos]},
            previo=previo,
        )
        .identidad("session", owner_por_defecto(_raiz()), previo=previo)
        .render()
    ]

    # H-O17: el derivado abre con H1 y una entrada (CN-04, AP-79). Antes
    # empezaba por un H2 y sin lead: el audit lo listaba como nota sin
    # titulo y sin entrada, y un indice de navegacion que muestra un
    # "sin titulo" no lleva a ninguna parte.
    frontmatter.append(f"\n# Code Map - {project}\n")
    frontmatter.append(
        f"\nMapa de codigo del proyecto {project}: cada nodo es un modulo "
        "documentado en `11_Code/` y cada arista una relacion registrada en el "
        "indice de codigo. Lo regenera `vault_code_relation` desde ese indice, "
        "asi que afirma lo que el registro declara.\n"
    )
    frontmatter.append(f"\n## Diagrama\n\n```mermaid\n{mermaid_content}\n```\n")

    # Ver nota en save_index(): el write path canónico, no `open(..., "w")`.
    atomic_write_text(map_path, conservar_nota_generada(map_path, sanitize_content("\n".join(frontmatter), dry_run=False)[0]))

    return map_path


def vault_code_relation(
    project: str,
    from_file: str,
    to_file: str,
    relation_type: str,
    cardinality: Optional[str] = None,
    label: Optional[str] = None,
) -> Dict[str, Any]:
    es_del = _proyectos.pertenencia_en(_raiz(), project)
    relation_type = relation_type.lower()

    if relation_type not in RELATION_TYPES:
        return emit_error("vault_code_relation", "INVALID_VALUE", f"Relation type inválido: {relation_type}. Válidos: {RELATION_TYPES}")

    if cardinality and cardinality not in CARDINALITIES:
        return emit_error("vault_code_relation", "INVALID_VALUE", f"Cardinality inválida: {cardinality}. Válidos: {CARDINALITIES}")

    # El tramo exclusivo abarca desde la lectura hasta la escritura: sin el,
    # dos ejecuciones concurrentes leen el mismo indice, cada una anade su
    # entrada, gana la segunda y la primera desaparece con las dos tools
    # devolviendo `ok: true` (AP-37 por la puerta de atras).
    with indice_compartido(_index_file(), {"modules": [], "relations": []}) as index:

        already_existed = False

        for rel in index["relations"]:
            if (
                rel["from"] == from_file
                and rel["to"] == to_file
                and rel["type"] == relation_type
            ):
                already_existed = True

                break

        # O4: la detección existía y no se usaba — cada llamada añadía otra vez
        # la MISMA relación (medido: relations 1 → 2 en la segunda corrida). El
        # registro es un conjunto por (from, to, type), no un log.
        if not already_existed:
            index["relations"].append(
                {
                    "id": str(uuid.uuid4()),
                    "from": from_file,
                    "to": to_file,
                    "type": relation_type,
                    "cardinality": cardinality,
                    "label": label,
                    "project": project,
                    "addedAt": utcnow(),
                }
            )


    modules = get_module_nodes(index, project)

    relations = [
        r for r in index["relations"] if es_del(r.get("project"))
    ]

    mermaid_content = generate_code_map(project, index)

    map_path = save_code_map(project, mermaid_content)

    return {
        "ok": True,
        **write_report(),
        "from": from_file,
        "to": to_file,
        "relation_type": relation_type,
        "cardinality": cardinality,
        "already_existed": already_existed,
        "mapPath": _repo().relativa(map_path),
        "nodes": len(modules),
        "edges": len(relations),
        "message": f"Relation added: {from_file} --[{relation_type}]--> {to_file}. Code map updated.",
    }


def main():
    parser = argparse.ArgumentParser(
        description="Vault Code Relation Tool",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""

Ejemplos:

  python vault_code_relation.py --project "ans" --from_file "src/server.py" --to_file "src/core/models.py" --relation_type "imports" --cardinality "1:1"

  python vault_code_relation.py --project "ans" --from_file "src/api.py" --to_file "src/service.py" --relation_type "calls" --cardinality "1:N"

  python vault_code_relation.py --project "mi-api" --from_file "src/auth.js" --to_file "src/db.js" --relation_type "depends_on"

  python vault_code_relation.py --project "backend" --from_file "src/BaseRepo.py" --to_file "src/UserRepo.py" --relation_type "extends" --cardinality "1:1"



Notas:

  - VAULT_ROOT se detecta automaticamente desde la ubicacion del script

  - Tipos de relacion: imports, extends, implements, calls, uses, re-exports, depends_on

  - Cardinalidades: 1:1, 1:N, N:1, N:M

  - Regenera automaticamente code-map.md

""",
        allow_abbrev=False,
    )

    parser.add_argument("--project", type=proyecto_registrado("vault_code_relation"), required=True, help="Project slug")

    parser.add_argument("--from_file", required=True, help="Source file path")

    parser.add_argument("--to_file", required=True, help="Target file path")

    parser.add_argument(
        "--relation_type", choices=RELATION_TYPES, required=True, help=f"Relation type: {RELATION_TYPES}"
    )

    parser.add_argument("--cardinality", choices=CARDINALITIES, help=f"Cardinality: {CARDINALITIES}")

    parser.add_argument("--label", help="Additional label")

    args = parser.parse_args()

    result = vault_code_relation(
        args.project,
        args.from_file,
        args.to_file,
        args.relation_type,
        args.cardinality,
        args.label,
    )

    print(json.dumps(result, indent=2, ensure_ascii=False))

    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(wrap_main(main, "vault_code_relation"))
