"""Validadores de frontmatter declarados por el vault (ADR-0005, hueco J7).

Un vault consumidor añade reglas propias en
`00_System/extensiones/frontmatter.yaml`. Son datos, no código: el toolkit las
valida con un esquema cerrado y las aplica con esta hoja. Una regla solo puede
**añadir** exigencias a una nota que ya cumple el contrato del estándar; no
puede quitar ninguna (no-derogación, ADR-0005 punto J2).

Formato:

    version: 1
    reglas:
      - id: EXT-FM-01             # obligatorio, empieza por EXT-, único
        porque: "..."             # obligatorio: por qué existe la regla
        campo: owner              # obligatorio: campo del frontmatter
        seccion: 07_Knowledge     # opcional: solo notas bajo esa ruta
        tipo: concept             # opcional: solo notas con ese `type`
        obligatorio: true         # al menos una de estas tres
        patron: "^[a-z-]+$"
        valores: [equipo-a, equipo-b]

`patron` se comprueba con `re.fullmatch` sobre el valor como texto. Para
acotar el coste de una expresión hostil, se rechaza un patrón de más de 200
caracteres o con un cuantificador anidado (`(a+)+`). Es una defensa
heurística, no una garantía.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml

RUTA = Path("00_System") / "extensiones" / "frontmatter.yaml"
CLAVES = {"id", "porque", "campo", "seccion", "tipo", "obligatorio", "patron", "valores"}
MAX_PATRON = 200
_ANIDADO = re.compile(r"\([^)]*[+*}][^)]*\)\s*[+*{]")


class ExtensionInvalida(ValueError):
    """`frontmatter.yaml` no cumple el esquema de ADR-0005."""


def _texto(regla: Dict[str, Any], clave: str, i: int) -> Optional[str]:
    valor = regla.get(clave)
    if valor is None:
        return None
    if not isinstance(valor, str) or not valor.strip():
        raise ExtensionInvalida(f"regla {i}: `{clave}` debe ser un texto no vacío")
    return valor


def validar_reglas(datos: Any) -> List[Dict[str, Any]]:
    """Las reglas ya comprobadas, o `ExtensionInvalida` con el primer defecto."""
    if datos is None:
        return []
    if not isinstance(datos, dict) or datos.get("version") != 1:
        raise ExtensionInvalida("se espera un mapa con `version: 1`")
    sobran = set(datos) - {"version", "reglas"}
    if sobran:
        raise ExtensionInvalida(f"claves desconocidas: {sorted(sobran)}")
    reglas = datos.get("reglas") or []
    if not isinstance(reglas, list):
        raise ExtensionInvalida("`reglas` debe ser una lista")
    vistos = set()
    salida: List[Dict[str, Any]] = []
    for i, regla in enumerate(reglas):
        if not isinstance(regla, dict):
            raise ExtensionInvalida(f"regla {i}: no es un mapa")
        sobran = set(regla) - CLAVES
        if sobran:
            raise ExtensionInvalida(f"regla {i}: claves desconocidas {sorted(sobran)}")
        for clave in ("id", "porque", "campo"):
            if _texto(regla, clave, i) is None:
                raise ExtensionInvalida(f"regla {i}: falta `{clave}`")
        if not regla["id"].startswith("EXT-"):
            raise ExtensionInvalida(f"regla {i}: el `id` debe empezar por EXT-")
        if regla["id"] in vistos:
            raise ExtensionInvalida(f"regla {regla['id']}: `id` repetido")
        vistos.add(regla["id"])
        _texto(regla, "seccion", i)
        _texto(regla, "tipo", i)
        if "obligatorio" in regla and not isinstance(regla["obligatorio"], bool):
            raise ExtensionInvalida(f"regla {regla['id']}: `obligatorio` debe ser true o false")
        patron = _texto(regla, "patron", i)
        if patron is not None:
            if len(patron) > MAX_PATRON or _ANIDADO.search(patron):
                raise ExtensionInvalida(
                    f"regla {regla['id']}: `patron` demasiado largo o con cuantificador anidado")
            try:
                re.compile(patron)
            except re.error as e:
                raise ExtensionInvalida(f"regla {regla['id']}: `patron` inválido: {e}") from None
        valores = regla.get("valores")
        if valores is not None and (not isinstance(valores, list) or not valores
                                    or not all(isinstance(v, (str, int, float, bool)) for v in valores)):
            raise ExtensionInvalida(f"regla {regla['id']}: `valores` debe ser una lista de escalares")
        if not (regla.get("obligatorio") or patron or valores):
            raise ExtensionInvalida(
                f"regla {regla['id']}: no exige nada (falta obligatorio, patron o valores)")
        salida.append(regla)
    return salida


def cargar_reglas(raiz: Path) -> List[Dict[str, Any]]:
    """Las reglas del vault en `raiz`; ninguna si el fichero no existe."""
    ruta = Path(raiz) / RUTA
    if not ruta.is_file():
        return []
    try:
        datos = yaml.safe_load(ruta.read_text(encoding="utf-8"))
    except (yaml.YAMLError, RecursionError) as e:  # AP-61
        raise ExtensionInvalida(f"YAML ilegible: {type(e).__name__}") from None
    return validar_reglas(datos)


def _aplica(regla: Dict[str, Any], ruta: str, datos: Dict[str, Any]) -> bool:
    seccion = regla.get("seccion")
    if seccion and not (ruta == seccion or ruta.startswith(seccion.rstrip("/") + "/")):
        return False
    tipo = regla.get("tipo")
    return not tipo or str(datos.get("type")) == tipo


def errores(reglas: List[Dict[str, Any]], ruta: str, datos: Dict[str, Any]) -> List[str]:
    """Lo que la nota incumple de las reglas propias, una línea por regla."""
    salida: List[str] = []
    for regla in reglas:
        if not _aplica(regla, ruta, datos):
            continue
        campo = regla["campo"]
        valor = datos.get(campo)
        if valor is None or valor == "" or valor == []:
            if regla.get("obligatorio"):
                salida.append(f"{regla['id']}: falta `{campo}`")
            continue
        items = valor if isinstance(valor, list) else [valor]
        if regla.get("patron"):
            malos = [str(v) for v in items if not re.fullmatch(regla["patron"], str(v))]
            if malos:
                salida.append(f"{regla['id']}: `{campo}` no cumple el patrón ({', '.join(malos)})")
        if regla.get("valores"):
            permitidos = {str(v) for v in regla["valores"]}
            malos = [str(v) for v in items if str(v) not in permitidos]
            if malos:
                salida.append(f"{regla['id']}: `{campo}` fuera de los valores permitidos ({', '.join(malos)})")
    return salida
