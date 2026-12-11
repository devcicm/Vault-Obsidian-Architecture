#!/usr/bin/env python3

"""

Vault Relation Add Tool — Add entity relations and auto-generate ERD



Adds a relation between entities and auto-generates the Mermaid ERD.

Deduplicates relations (same from+to+type won't be added twice).

Saves relations to {proyecto}-relations.json as source of truth.



Usage:

    python vault_relation_add.py --project "mi-api" --from "User" --to "Order" --relation_type "has_many" --cardinality "1:N"

    python vault_relation_add.py --project "ans" --from "ServiceA" --to "ServiceB" --relation_type "calls" --description "Service communication"

"""

import argparse

import json

import re

import sys

from vault_errors import emit_error, wrap_main, proyecto_registrado
from vault_lib import clave_de_nombre, slugify_strict, utcnow
import uuid

from pathlib import Path


from typing import Any, Dict, List, Optional


from vault_io import atomic_write_text, atomic_write_json, owner_por_defecto, tomar_lock, write_report

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from vault.grafo.repositorio import RepositorioGrafo  # noqa: E402
from vault.kernel import construir  # noqa: E402
from vault.kernel.frontmatter_escritura import Frontmatter  # noqa: E402
from vault.kernel.frontmatter_parsing import parse_frontmatter  # noqa: E402


_LOCK_TIMEOUT = 10.0


def _raiz() -> Path:
    """La raiz del vault, resuelta al usarse."""
    return _repo().raiz


def _repo(root=None) -> RepositorioGrafo:
    """Resuelve el vault al usarse, no al importarse (AP-49)."""
    return RepositorioGrafo(construir(root))


def _diagrams_dir() -> Path:
    return _repo().dir_diagramas


def _entity_dir() -> Path:
    return _repo().dir_entidades



def _relations_file() -> Path:
    """Resuelto al usarse: como constante de módulo se fijaba al importar (AP-49)."""
    return _entity_dir() / "relations.json"


RELATION_TYPES = [
    "has_one",
    "has_many",
    "belongs_to",
    "many_to_many",
    "implements",
    "extends",
    "depends_on",
    "uses",
    "calls",
    "owns",
    "aggregates",
]


ENTITY_TYPES = ["database", "module", "service", "class", "api", "component"]


RELATION_MERMAID = {
    "has_one": "||--||",
    "has_many": "||--o{",
    "belongs_to": "}o--||",
    "many_to_many": "}o--o{",
    "implements": "..>",
    "extends": "--|>",
    "depends_on": "-->",
    "uses": "-->",
    "calls": "-->",
    "owns": "*--",
    "aggregates": "o--",
}


def load_relations(project: str) -> Dict[str, Any]:
    project_file = _entity_dir() / f"{slugify_strict(project)}-relations.json"

    # Solo la ausencia es «sin relaciones». Un JSON ilegible se devolvía también
    # como lista vacía, y el alta siguiente lo reescribía con una sola relación:
    # medido en v40.34, una coma de más hecha a mano borraba todas las demás con
    # `ok: true`. Ahora la excepción sube y quien escribe decide no hacerlo.
    try:
        with open(project_file, "r", encoding="utf-8") as f:
            return json.load(f)

    except FileNotFoundError:
        return {"project": project, "relations": []}


def save_relations(project: str, data: Dict[str, Any]) -> None:
    _entity_dir().mkdir(parents=True, exist_ok=True)

    project_file = _entity_dir() / f"{slugify_strict(project)}-relations.json"

    atomic_write_json(project_file, data)


def detect_is_database_like(relations: List[Dict]) -> bool:
    db_types = {"has_one", "has_many", "belongs_to", "many_to_many"}

    return any(r.get("relationType") in db_types for r in relations)


def generate_erd_mermaid(project: str, relations: List[Dict]) -> str:
    is_db = detect_is_database_like(relations)

    if is_db:
        lines = ["erDiagram"]

        for rel in relations:
            from_e = slugify_strict(rel["fromEntity"])

            to_e = slugify_strict(rel["toEntity"])

            rel_symbol = RELATION_MERMAID.get(rel["relationType"], "-->")

            label = f'"{rel.get("label", "")}"' if rel.get("label") else ""

            lines.append(f"    {from_e} {rel_symbol} {to_e} {label}")

    else:
        lines = ["graph TD"]

        for rel in relations:
            from_e = slugify_strict(rel["fromEntity"])

            to_e = slugify_strict(rel["toEntity"])

            rel_symbol = RELATION_MERMAID.get(rel["relationType"], "-->")

            if rel_symbol == "-->":
                lines.append(f"    {from_e} --> {to_e}")

            elif rel_symbol == "..>":
                lines.append(f"    {from_e} ..> {to_e}")

            elif rel_symbol == "--|>":
                lines.append(f"    {from_e} --|> {to_e}")

    return "\n".join(lines)


def vault_relation_add(
    project: str,
    from_entity: str,
    to_entity: str,
    relation_type: str,
    cardinality: Optional[str] = None,
    label: Optional[str] = None,
    description: Optional[str] = None,
    entity_type: Optional[str] = None,
) -> Dict[str, Any]:
    relation_type = relation_type.lower()

    if relation_type not in RELATION_TYPES:
        return emit_error("vault_relation_add", "INVALID_VALUE", f"Tipo inválido: {relation_type}. Válidos: {RELATION_TYPES}")

    # F1: leer, añadir y reescribir el JSON sin lock perdía relaciones. Medido
    # en v40.34: ocho altas en paralelo respondían las ocho `ok: true` y en
    # disco quedaban seis. El ERD se regenera dentro del mismo lock para que
    # refleje la lista que quedó escrita, no la que leyó cada proceso.
    _entity_dir().mkdir(parents=True, exist_ok=True)
    project_file = _entity_dir() / f"{slugify_strict(project)}-relations.json"
    lock = tomar_lock(project_file, _LOCK_TIMEOUT)
    if lock is None:
        return emit_error(
            "vault_relation_add", "NOTE_LOCKED",
            f"{project_file.name} lo tiene otro escritor; no se añadió la relación",
        )
    with lock:
        return _anadir_bajo_lock(project, from_entity, to_entity, relation_type,
                                 cardinality, label, description, entity_type)


def _anadir_bajo_lock(
    project: str,
    from_entity: str,
    to_entity: str,
    relation_type: str,
    cardinality: Optional[str],
    label: Optional[str],
    description: Optional[str],
    entity_type: Optional[str],
) -> Dict[str, Any]:
    try:
        data = load_relations(project)
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        return emit_error(
            "vault_relation_add", "DATA_FILE_CORRUPT",
            f"{slugify_strict(project)}-relations.json no se puede leer ({exc}); "
            "no se reescribe para no perder las relaciones que guarda",
        )

    relations = data.get("relations", [])

    for rel in relations:
        if (
            rel["fromEntity"] == from_entity
            and rel["toEntity"] == to_entity
            and rel["relationType"] == relation_type
        ):
            erd_path = _entity_dir() / f"{slugify_strict(project)}-erd.md"

            return {
                "ok": True,
                "path": str(erd_path.relative_to(_raiz())).replace("\\", "/"),
                "relationsTotal": len(relations),
                "deduplicated": True,
            }

    new_relation = {
        "id": str(uuid.uuid4()),
        "fromEntity": from_entity,
        "toEntity": to_entity,
        "relationType": relation_type,
        "cardinality": cardinality,
        "label": label,
        "description": description,
        "entityType": entity_type,
        "createdAt": utcnow(),
    }

    relations.append(new_relation)

    data["relations"] = relations

    save_relations(project, data)

    erd_content = generate_erd_mermaid(project, relations)

    erd_path = _entity_dir() / f"{slugify_strict(project)}-erd.md"

    # AP-46: el bloque lo escribe su dueño; aquí solo se declaran los campos.
    # Hasta 2026-11-30 el ERD solo llevaba title/project/updatedAt y
    # `vault_validate` lo reprobaba por nueve campos (medido en la copia de
    # SMART POS CR). Cada valor sale de su dueño en el núcleo, no de un literal
    # (AP-57), y sin pasar por Autoría: este escritor es de Grafo. `id` y
    # `createdAt` se conservan del ERD previo: añadir una relación lo edita,
    # no crea otro documento.
    previo = parse_frontmatter(erd_path.read_text(encoding="utf-8", errors="replace")) \
        if erd_path.is_file() else {}
    fm = (
        Frontmatter()
        .set("title", f"{project} ERD", texto=True)
        .set("project", project, texto=True)
        .base("06_Diagrams", utcnow(), tags=(slugify_strict(project), "erd", "diagram"),
              previo=previo)
        .identidad("session", owner_por_defecto(), previo=previo)
    )
    erd_frontmatter = [fm.render()]

    # H-O17: el derivado abre con H1 y una entrada (CN-04, AP-79), como el
    # mapa de codigo. Antes empezaba por un H2 y sin lead.
    erd_frontmatter.append(f"\n# {project} ERD\n")
    erd_frontmatter.append(
        f"\nDiagrama de relaciones entre las entidades del proyecto {project}, "
        "con la cardinalidad que declara cada relacion. Lo genera "
        "`vault_relation_add` desde el registro de entidades, asi que afirma lo "
        "que ese registro declara.\n"
    )
    erd_frontmatter.append(f"\n## Diagrama\n\n```mermaid\n{erd_content}\n```\n")

    # atomic_write_* y no `open(..., "w")`: el escaneo de secretos, el saneado de
    # encoding y el temp+replace viven ahí (AP-36).
    atomic_write_text(erd_path, "\n".join(erd_frontmatter))

    sin_nota = _entidades_sin_nota((from_entity, to_entity))
    envelope = {
        "ok": True,
        **write_report(),
        "path": str(erd_path.relative_to(_raiz())).replace("\\", "/"),
        "relationsTotal": len(relations),
        "deduplicated": False,
        "entitiesWithoutNote": sin_nota,
    }
    if sin_nota:
        # AP-34: la relación se guarda —el ERD la necesita—, pero hasta
        # 2026-11-30 nada avisaba de que sus extremos no eran notas y la
        # auditoría las contaba después como relaciones huérfanas (SMART POS CR).
        envelope["nextActions"] = [
            f"Entidades sin nota en el vault (AP-34): {', '.join(sin_nota)}. "
            "Créalas con vault_write o añade su nombre como alias de la nota que "
            "las documenta; si no, vault_audit las contará como relaciones huérfanas."
        ]
    return envelope


def _entidades_sin_nota(nombres) -> List[str]:
    """Los extremos sin nota que los identifique, con el criterio de
    `vault_graph_merge` (nombre de fichero o alias por `clave_de_nombre`)."""
    raiz = _raiz()
    claves = {}
    for nombre in nombres:
        claves.setdefault(clave_de_nombre(nombre), nombre)
    notas = [p for p in raiz.rglob("*.md") if not any(t.startswith(".") for t in p.relative_to(raiz).parts)]
    for p in notas:
        claves.pop(clave_de_nombre(p.stem), None)
    if claves:  # solo si queda alguno se leen los alias
        for p in notas:
            try:
                aliases = parse_frontmatter(p.read_text(encoding="utf-8", errors="replace")).get("aliases")
            except (OSError, ValueError):
                continue
            for alias in aliases if isinstance(aliases, list) else [aliases] if aliases else []:
                claves.pop(clave_de_nombre(alias), None)
            if not claves:
                break
    return sorted(claves.values())


def main():
    parser = argparse.ArgumentParser(
        description="Vault Relation Add Tool",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""

Ejemplos:

  python vault_relation_add.py --project "mi-api" --from "User" --to "Order" --relation_type "has_many" --cardinality "1:N"

  python vault_relation_add.py --project "ans" --from "ServiceA" --to "ServiceB" --relation_type "calls" --description "Service communication"

  python vault_relation_add.py --project "backend" --from "AuthModule" --to "UserModule" --relation_type "depends_on" --entity_type "module"

  python vault_relation_add.py --project "mi-api" --from "Product" --to "Category" --relation_type "belongs_to" --cardinality "N:1"



Notas:

  - VAULT_ROOT se detecta automaticamente desde la ubicacion del script

  - Tipos de relacion: has_one, has_many, belongs_to, many_to_many, implements, extends, depends_on, uses, calls, owns, aggregates

  - Genera automaticamente ERD en 06_Diagrams/entity/{project}-erd.md

  - Deduplica relaciones con mismo from+to+type

""",
        allow_abbrev=False,
    )

    parser.add_argument("--project", type=proyecto_registrado("vault_relation_add"), required=True, help="Project name")

    parser.add_argument(
        "--from", dest="from_entity", required=True, help="Source entity"
    )

    parser.add_argument("--to", dest="to_entity", required=True, help="Target entity")

    parser.add_argument(
        "--relation_type", choices=RELATION_TYPES, required=True, help=f"Relation type: {RELATION_TYPES}"
    )

    parser.add_argument("--cardinality", help="Cardinality (e.g., 1:N)")

    parser.add_argument("--label", help="Optional label for the relation")

    parser.add_argument("--description", help="Relation description")

    parser.add_argument("--entity_type", help=f"Entity type: {ENTITY_TYPES}")

    args = parser.parse_args()

    result = vault_relation_add(
        args.project,
        args.from_entity,
        args.to_entity,
        args.relation_type,
        args.cardinality,
        args.label,
        args.description,
        args.entity_type,
    )

    print(json.dumps(result, indent=2, ensure_ascii=False))

    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(wrap_main(main, "vault_relation_add"))
