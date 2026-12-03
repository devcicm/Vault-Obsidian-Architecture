"""Relaciones tipadas declaradas en el frontmatter (ADR-0009, RDD-8 a RDD-10).

Un wiki-link dice «estas dos notas se tocan», no cómo. La trazabilidad
requisito → test → decisión necesita el cómo, así que una nota puede
declararlo en su frontmatter:

    relations:
      depends_on: ["[[otra-nota]]"]
      validates: ["[[REQ-001]]"]

El campo es opcional. Las claves son un vocabulario cerrado tomado de la
ontología del grafo (`scripts/vault_ontology.json`): un solo nombre por
relación, el mismo que ya usan `vault_graph_merge`, `subgraph` y el análisis.
Este módulo es el único lector de la declaración (AP-57).

Un destino que no resuelve no impide escribir la nota: es un hallazgo de
auditoría que publica `vault_graph_merge` en sus enlaces rotos.
"""

from __future__ import annotations

from typing import Any, List, Mapping, Tuple

CAMPO = "relations"

#: Vocabulario cerrado. `validates` es el nombre que la ontología da a
#: «verifica» (el ADR-0009 lo proponía como `verifies`); `decided_by` se añadió
#: a la ontología con este ADR.
RELACIONES_TIPADAS: Tuple[str, ...] = ("depends_on", "implements", "validates", "decided_by")


def _destinos(valor: Any) -> List[str]:
    if isinstance(valor, str):
        valor = [valor]
    if not isinstance(valor, list):
        return []
    destinos = []
    for item in valor:
        if isinstance(item, str) and item.strip():
            bruto = item.strip()
            if bruto.startswith("[[") and bruto.endswith("]]"):
                bruto = bruto[2:-2]
            destinos.append(bruto.split("|")[0].strip())
    return destinos


def como_enlace(destino: str) -> str:
    """`destino` escrito como lo guarda `relations:`: `[[stem]]` (plan P2b).

    Acepta un stem, una ruta (`03_Decisions/adr-0003.md`) o un wikilink con
    alias; devuelve cadena vacía si no queda nada. Que el destino exista lo
    comprueba la auditoría, no la escritura (ADR-0009).
    """
    limpios = _destinos(destino)
    if not limpios:
        return ""
    stem = limpios[0].replace("\\", "/").rsplit("/", 1)[-1]
    if stem.lower().endswith(".md"):
        stem = stem[:-3]
    return f"[[{stem}]]" if stem else ""


def relaciones_declaradas(frontmatter: Mapping[str, Any]) -> List[Tuple[str, str]]:
    """Los pares `(predicado, destino)` válidos que declara la nota."""
    bloque = frontmatter.get(CAMPO) if isinstance(frontmatter, Mapping) else None
    if not isinstance(bloque, Mapping):
        return []
    pares = []
    for clave in RELACIONES_TIPADAS:
        for destino in _destinos(bloque.get(clave)):
            pares.append((clave, destino))
    return pares


def errores_de_relaciones(frontmatter: Mapping[str, Any]) -> List[str]:
    """Lo que está mal escrito en `relations:`; vacío si no hay campo."""
    if not isinstance(frontmatter, Mapping) or CAMPO not in frontmatter:
        return []
    bloque = frontmatter.get(CAMPO)
    if bloque in (None, {}):
        return []
    if not isinstance(bloque, Mapping):
        return [f"{CAMPO}: debe ser un mapa de relación → lista de destinos"]
    errores = []
    for clave, valor in bloque.items():
        if clave not in RELACIONES_TIPADAS:
            errores.append(
                f"{CAMPO}.{clave}: relación desconocida; admitidas: "
                + ", ".join(RELACIONES_TIPADAS)
            )
        elif not _destinos(valor):
            errores.append(f"{CAMPO}.{clave}: sin destinos legibles")
    return errores
