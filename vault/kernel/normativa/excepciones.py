"""Excepción declarada en una nota (ADR-0010, brecha B13).

Hasta ahora las exenciones vivían en baselines del repo
(`scripts/*-baseline.json`): un vault no podía decir en una nota que una regla
no le aplica, ni por qué, ni quién responde. El campo opcional `exceptions:`
lo permite:

    exceptions:
      - norma: AP-26
        motivo: nota generada por una herramienta externa, sin etiquetas
        owner: Nombre Apellido

Cada entrada necesita las tres claves. `owner` tiene que ser una persona: el
hueco `sin-asignar` (ADR-0007) no responde de nada. Este módulo es el único
lector (AP-57). `vault_validate` avisa si está mal escrita y `vault_audit`
descuenta de la salud las normas por nota que declara (AP-16/26/27/29/30), y
las deja a la vista en `issues.exempted`. `vault_norms_scan` saca de
`applicable_norms` las normas declaradas y las publica en `exempted`, salvo las
de `NORMAS_SIN_EXENCION`, que no son de la nota sino del grafo.
"""

from __future__ import annotations

import re
from typing import Any, Dict, List, Mapping

CAMPO = "exceptions"
_NORMA = re.compile(r"^[A-Z]{1,4}-\d{1,3}$")
_NO_PERSONAS = {"", "sin-asignar", "agent", "claude", "codex"}

#: Normas que la nota no puede eximir: un enlace roto (AP-14) es un defecto del
#: grafo, no una decisión de la nota (ADR-0010, adenda).
NORMAS_SIN_EXENCION = frozenset({"AP-14"})


def excepciones_declaradas(frontmatter: Mapping[str, Any]) -> List[Dict[str, str]]:
    """Las entradas válidas de `exceptions:`."""
    lista = frontmatter.get(CAMPO) if isinstance(frontmatter, Mapping) else None
    if not isinstance(lista, list):
        return []
    validas = []
    for item in lista:
        if isinstance(item, Mapping) and not _errores_de_entrada(item):
            validas.append({k: " ".join(str(item[k]).split()) for k in ("norma", "motivo", "owner")})
    return validas


def _errores_de_entrada(item: Mapping[str, Any]) -> List[str]:
    errores = []
    norma = str(item.get("norma") or "").strip()
    if not _NORMA.match(norma):
        errores.append(f"norma {norma!r} no es un código como AP-26")
    if not str(item.get("motivo") or "").strip():
        errores.append("falta motivo")
    owner = " ".join(str(item.get("owner") or "").split()).lower()
    if owner in _NO_PERSONAS:
        errores.append("owner tiene que ser una persona")
    return errores


def errores_de_excepciones(frontmatter: Mapping[str, Any]) -> List[str]:
    """Lo que está mal escrito en `exceptions:`; vacío si no hay campo."""
    if not isinstance(frontmatter, Mapping) or CAMPO not in frontmatter:
        return []
    lista = frontmatter.get(CAMPO)
    if lista in (None, []):
        return []
    if not isinstance(lista, list):
        return [f"{CAMPO}: debe ser una lista de {{norma, motivo, owner}}"]
    errores = []
    for i, item in enumerate(lista):
        if not isinstance(item, Mapping):
            errores.append(f"{CAMPO}[{i}]: debe ser un mapa con norma, motivo y owner")
            continue
        errores += [f"{CAMPO}[{i}]: {e}" for e in _errores_de_entrada(item)]
    return errores
