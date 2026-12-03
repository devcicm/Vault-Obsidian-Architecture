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

from typing import Any, Iterable, List, Mapping, Tuple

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


def decidida_por(decisiones: Iterable[str]) -> dict:
    """El bloque `relations:` de una nota que fija una o más decisiones (P2b).

    Cada destino pasa por `como_enlace`, sin repetidos y en orden; vacío si no
    queda ninguno, y entonces quien escribe no pone el campo. Lo comparten los
    escritores que aceptan `--decided_by`, para que el bloque sea uno solo.
    """
    enlaces = [e for e in (como_enlace(d) for d in (decisiones or [])) if e]
    return {"decided_by": list(dict.fromkeys(enlaces))} if enlaces else {}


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


def matriz_de_trazabilidad(notas: Iterable[Tuple[str, Mapping[str, Any]]]) -> dict:
    """La cadena requisito → test → decisión que declaran las notas (RDD-10, P8).

    `notas` son pares `(stem, frontmatter)`. Un requisito es `type: requirement`;
    un test, `type: test`. Un test cubre el requisito al que apunta su
    `relations.validates` (por stem o por `req_id`); las decisiones de un
    requisito son su `relations.decided_by`. La matriz se deriva solo de
    `relations:`: un wiki-link suelto no dice «valida» (ADR-0009).

    Devuelve las filas por requisito, los requisitos sin test y los tests que
    no validan ningún requisito conocido (ni por stem ni por `req_id`).
    """
    requisitos: dict = {}
    por_id: dict = {}
    tests: List[Tuple[str, List[str]]] = []
    for stem, fm in notas:
        if not isinstance(fm, Mapping):
            continue
        tipo = str(fm.get("type") or "").strip().lower()
        pares = relaciones_declaradas(fm)
        if tipo == "requirement":
            requisitos[stem] = {
                "requisito": stem,
                "req_id": str(fm.get("req_id") or "") or None,
                "tests": [],
                "decisiones": sorted({d for p, d in pares if p == "decided_by"}),
            }
            if fm.get("req_id"):
                por_id.setdefault(str(fm["req_id"]), []).append(stem)
        elif tipo == "test":
            tests.append((stem, [d for p, d in pares if p == "validates"]))
    sin_requisito = []
    for stem, destinos in tests:
        cubiertos = set()
        for destino in destinos:
            if destino in requisitos:
                cubiertos.add(destino)
            elif len(por_id.get(destino, [])) == 1:  # REQ-NNN es por proyecto
                cubiertos.add(por_id[destino][0])
        for req in cubiertos:
            requisitos[req]["tests"].append(stem)
        if not cubiertos:
            sin_requisito.append(stem)
    filas = []
    for stem in sorted(requisitos):
        fila = requisitos[stem]
        fila["tests"] = sorted(set(fila["tests"]))
        filas.append(fila)
    return {
        "requisitos": filas,
        "requisitos_sin_test": [f["requisito"] for f in filas if not f["tests"]],
        "requisitos_sin_decision": [f["requisito"] for f in filas if not f["decisiones"]],
        "tests_sin_requisito": sorted(sin_requisito),
    }
