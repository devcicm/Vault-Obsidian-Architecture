"""Normas propias y endurecimientos declarados por el vault (ADR-0005, J3 y J2).

Un vault consumidor añade normas en `00_System/extensiones/normas.yaml`. Son
datos, no código: cada norma elige un guard de una **lista cerrada** que
implementa esta hoja, así que nada de lo que se aplica sale de fuera del
estándar. Un endurecimiento sube la severidad de una norma del estándar; nunca
la baja ni la desactiva (no-derogación).

Formato:

    version: 1
    normas:
      - id: EXT-NR-01               # obligatorio, empieza por EXT-, único
        nombre: "Toda decisión tiene dueño"
        porque: "..."               # obligatorio
        severidad: high             # critical | high | medium | low
        guard: campo_obligatorio    # uno de GUARDS
        campo: owner                # parámetros del guard
        tipo: adr                   # opcional: solo notas con ese `type`
        seccion: 03_Decisions       # opcional: solo notas bajo esa ruta
    endurecer:
      - norma: AP-09                # código de una norma del estándar
        severidad: high             # debe ser más alta que la del estándar
        porque: "..."

Guards (`GUARDS`):

- `campo_obligatorio` (`campo`): el frontmatter declara `campo` no vacío.
- `encabezado_obligatorio` (`encabezado`): el cuerpo tiene una línea de
  encabezado Markdown cuyo texto es `encabezado` (sin distinguir mayúsculas).
- `nombre_fuera_de_seccion` (`palabras`, `seccion`): una nota cuyo nombre de
  fichero contiene alguna de `palabras` debe vivir bajo `seccion`.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml

from vault.kernel.normativa.vocabulario import valores as _vocabulario

RUTA = Path("00_System") / "extensiones" / "normas.yaml"
#: De menor a mayor: el índice mide cuánto endurece una extensión (AP-50: el
#: conjunto lo declara `vocabulario`, aquí solo se invierte el orden).
SEVERIDADES = tuple(reversed(_vocabulario("severidad")))
GUARDS: Dict[str, Dict[str, type]] = {
    "campo_obligatorio": {"campo": str},
    "encabezado_obligatorio": {"encabezado": str},
    "nombre_fuera_de_seccion": {"palabras": list, "seccion": str},
}
_COMUNES = {"id", "nombre", "porque", "severidad", "guard", "tipo", "seccion"}
_ENDURECER = {"norma", "severidad", "porque"}
_ENCABEZADO = re.compile(r"^\s{0,3}#{1,6}\s+(.+?)\s*#*\s*$")


class ExtensionInvalida(ValueError):
    """`normas.yaml` no cumple el esquema de ADR-0005."""


def _texto(d: Dict[str, Any], clave: str, donde: str, obligatorio: bool = False) -> Optional[str]:
    valor = d.get(clave)
    if valor is None:
        if obligatorio:
            raise ExtensionInvalida(f"{donde}: falta `{clave}`")
        return None
    if not isinstance(valor, str) or not valor.strip():
        raise ExtensionInvalida(f"{donde}: `{clave}` debe ser un texto no vacío")
    return valor


def _severidad(d: Dict[str, Any], donde: str) -> str:
    sev = _texto(d, "severidad", donde, obligatorio=True)
    if sev not in SEVERIDADES:
        raise ExtensionInvalida(f"{donde}: `severidad` debe ser una de {list(SEVERIDADES)}")
    return sev


def _norma(n: Any, i: int, vistos: set) -> Dict[str, Any]:
    donde = f"norma {i}"
    if not isinstance(n, dict):
        raise ExtensionInvalida(f"{donde}: no es un mapa")
    ident = _texto(n, "id", donde, obligatorio=True)
    if not ident.startswith("EXT-"):
        raise ExtensionInvalida(f"{donde}: el `id` debe empezar por EXT-")
    if ident in vistos:
        raise ExtensionInvalida(f"norma {ident}: `id` repetido")
    vistos.add(ident)
    donde = f"norma {ident}"
    for clave in ("nombre", "porque"):
        _texto(n, clave, donde, obligatorio=True)
    _severidad(n, donde)
    guard = _texto(n, "guard", donde, obligatorio=True)
    if guard not in GUARDS:
        raise ExtensionInvalida(f"{donde}: `guard` debe ser uno de {sorted(GUARDS)}")
    params = GUARDS[guard]
    sobran = set(n) - _COMUNES - set(params)
    if sobran:
        raise ExtensionInvalida(f"{donde}: claves desconocidas {sorted(sobran)}")
    _texto(n, "tipo", donde)
    for clave, tipo in params.items():
        valor = n.get(clave)
        if tipo is str:
            _texto(n, clave, donde, obligatorio=True)
        elif not (isinstance(valor, list) and valor
                  and all(isinstance(v, str) and v.strip() for v in valor)):
            raise ExtensionInvalida(f"{donde}: `{clave}` debe ser una lista de textos")
    if guard != "nombre_fuera_de_seccion":
        _texto(n, "seccion", donde)
    return n


def _endurecimiento(e: Any, i: int, catalogo: Dict[str, str], vistos: set) -> Dict[str, Any]:
    donde = f"endurecimiento {i}"
    if not isinstance(e, dict):
        raise ExtensionInvalida(f"{donde}: no es un mapa")
    sobran = set(e) - _ENDURECER
    if sobran:
        raise ExtensionInvalida(f"{donde}: claves desconocidas {sorted(sobran)}")
    codigo = _texto(e, "norma", donde, obligatorio=True)
    _texto(e, "porque", donde, obligatorio=True)
    sev = _severidad(e, donde)
    if codigo not in catalogo:
        raise ExtensionInvalida(f"{donde}: `{codigo}` no es una norma del estándar")
    if codigo in vistos:
        raise ExtensionInvalida(f"{donde}: `{codigo}` endurecida dos veces")
    vistos.add(codigo)
    base = catalogo[codigo]
    if base in SEVERIDADES and SEVERIDADES.index(sev) <= SEVERIDADES.index(base):
        raise ExtensionInvalida(
            f"{donde}: `{codigo}` es {base}; un endurecimiento solo puede subirla (J2)")
    return e


def validar(datos: Any, catalogo: Dict[str, str]) -> Dict[str, List[Dict[str, Any]]]:
    """Normas y endurecimientos comprobados, o `ExtensionInvalida`.

    `catalogo` asigna a cada código del estándar su severidad declarada.
    """
    if datos is None:
        return {"normas": [], "endurecer": []}
    if not isinstance(datos, dict) or datos.get("version") != 1:
        raise ExtensionInvalida("se espera un mapa con `version: 1`")
    sobran = set(datos) - {"version", "normas", "endurecer"}
    if sobran:
        raise ExtensionInvalida(f"claves desconocidas: {sorted(sobran)}")
    salida: Dict[str, List[Dict[str, Any]]] = {"normas": [], "endurecer": []}
    for clave in ("normas", "endurecer"):
        lista = datos.get(clave) or []
        if not isinstance(lista, list):
            raise ExtensionInvalida(f"`{clave}` debe ser una lista")
        vistos: set = set()
        for i, item in enumerate(lista):
            if clave == "normas":
                if isinstance(item, dict) and str(item.get("id")) in catalogo:
                    raise ExtensionInvalida(f"norma {i}: `{item['id']}` ya es del estándar")
                salida[clave].append(_norma(item, i, vistos))
            else:
                salida[clave].append(_endurecimiento(item, i, catalogo, vistos))
    return salida


def cargar(raiz: Path, catalogo: Dict[str, str]) -> Dict[str, List[Dict[str, Any]]]:
    """La extensión del vault en `raiz`; vacía si el fichero no existe."""
    ruta = Path(raiz) / RUTA
    if not ruta.is_file():
        return {"normas": [], "endurecer": []}
    try:
        datos = yaml.safe_load(ruta.read_text(encoding="utf-8"))
    except (yaml.YAMLError, RecursionError) as e:  # AP-61
        raise ExtensionInvalida(f"YAML ilegible: {type(e).__name__}") from None
    return validar(datos, catalogo)


def _bajo(ruta: str, seccion: str) -> bool:
    return ruta == seccion or ruta.startswith(seccion.rstrip("/") + "/")


def _aplica(norma: Dict[str, Any], ruta: str, fm: Dict[str, Any]) -> bool:
    tipo = norma.get("tipo")
    if tipo and str(fm.get("type")) != tipo:
        return False
    if norma["guard"] == "nombre_fuera_de_seccion":
        return True
    seccion = norma.get("seccion")
    return not seccion or _bajo(ruta, seccion)


def incumplimientos(normas: List[Dict[str, Any]], ruta: str, fm: Dict[str, Any],
                    cuerpo: str) -> List[Dict[str, Any]]:
    """Las normas propias que la nota incumple: `{code, name, severity, reason}`."""
    salida: List[Dict[str, Any]] = []
    for n in normas:
        if not _aplica(n, ruta, fm):
            continue
        motivo = None
        if n["guard"] == "campo_obligatorio":
            valor = fm.get(n["campo"])
            if valor is None or valor == "" or valor == []:
                motivo = f"falta `{n['campo']}` en el frontmatter"
        elif n["guard"] == "encabezado_obligatorio":
            buscado = n["encabezado"].strip().lower()
            titulos = {m.group(1).strip().lower()
                       for m in map(_ENCABEZADO.match, cuerpo.splitlines()) if m}
            if buscado not in titulos:
                motivo = f"falta el encabezado «{n['encabezado']}»"
        elif n["guard"] == "nombre_fuera_de_seccion":
            nombre = Path(ruta).stem.lower()
            if (any(p.lower() in nombre for p in n["palabras"])
                    and not _bajo(ruta, n["seccion"])):
                motivo = f"debería estar bajo {n['seccion']}/"
        if motivo:
            salida.append({"code": n["id"], "name": n["nombre"],
                           "severity": n["severidad"], "reason": motivo,
                           "origin": "extension"})
    return salida


def severidades_endurecidas(endurecer: List[Dict[str, Any]]) -> Dict[str, str]:
    """Código del estándar → severidad que exige este vault."""
    return {e["norma"]: e["severidad"] for e in endurecer}
