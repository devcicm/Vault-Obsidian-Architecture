"""Dirección de memoria: dónde vive un recuerdo, de lo general a lo particular.

RDD-22, ADR-0018. Como un artículo en un rack (5S/Seiton, «un lugar para cada
cosa»), cada recuerdo tiene una etiqueta de ubicación:

    zona › estante › nota › sección › rango
    07_Knowledge › apis › mcp-tools-index.md › ## Tools › ### vault_read · L40–72

- **Zona**: la carpeta de sección (`07_Knowledge`).
- **Estante**: las subcarpetas bajo la zona.
- **Nota**: el archivo `.md`.
- **Sección**: la ruta de encabezados ATX. Su ancla es la de Obsidian
  (`[[ruta/nota#Encabezado]]`).
- **Rango**: las líneas del archivo. Es una pista volátil: cambia al editar.

La dirección se **deriva** de la ruta y de los encabezados; no se guarda en el
frontmatter ni en el índice (una sola fuente). Este módulo es una hoja del
núcleo: no puntúa ni lee el disco. Quien busca (BM25) o lee (`vault_read`) le
pasa el texto.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import PurePosixPath
from typing import Callable, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

from .frontmatter_parsing import separar_frontmatter
from .normalizacion import fold_accents

#: Separador visible entre niveles de una dirección.
SEPARADOR = " › "
#: Separador del ancla en un enlace de Obsidian (`nota.md#A#B`).
SEPARADOR_ANCLA = "#"
#: Tope de saltos al seguir una cadena de movimientos (una cadena circular no cuelga).
MAX_SALTOS = 32

_RE_ENCABEZADO = re.compile(r"^ {0,3}(#{1,6})[ \t]+(.+?)(?:[ \t]+#+)?[ \t]*$")
_RE_VALLA = re.compile(r"^ {0,3}(`{3,}|~{3,})")
_RE_NO_ALFANUM = re.compile(r"[^\w]+", re.UNICODE)


@dataclass(frozen=True)
class Seccion:
    """Un tramo de la nota bajo un encabezado (o el preámbulo, sin encabezado).

    `inicio`, `fin` y `fin_bloque` son líneas del **archivo**, contadas desde 1
    e incluido el frontmatter. `fin` cierra la sección hoja (hasta el siguiente
    encabezado de cualquier nivel). `fin_bloque` cierra el bloque que muestra
    Obsidian al abrir el ancla (hasta el siguiente encabezado de nivel igual o
    mayor), con sus subsecciones.
    """

    ruta: Tuple[str, ...]
    nivel: int
    inicio: int
    fin: int
    fin_bloque: int
    texto: str
    niveles: Tuple[int, ...] = ()

    @property
    def titulo(self) -> str:
        return self.ruta[-1] if self.ruta else ""

    @property
    def ancla(self) -> str:
        return SEPARADOR_ANCLA.join(self.ruta)

    @property
    def cuerpo(self) -> str:
        """El texto de la sección hoja sin su línea de encabezado."""
        if not self.ruta:
            return self.texto
        return self.texto.split("\n", 1)[1] if "\n" in self.texto else ""


def _forma(texto: str) -> str:
    """Cómo se comparan dos encabezados: sin acentos, sin caja, espacios simples."""
    return " ".join(fold_accents(texto or "").casefold().split())


def _slug(texto: str) -> str:
    """El ancla al estilo GitHub (`#mi-encabezado`), para aceptarla también."""
    return _RE_NO_ALFANUM.sub("-", _forma(texto)).strip("-")


def _lineas_del_cuerpo(texto: str) -> Tuple[int, List[str]]:
    """`(líneas de frontmatter que preceden al cuerpo, líneas del cuerpo)`."""
    sin_bom = (texto or "").lstrip("﻿")
    bloque, cuerpo = separar_frontmatter(sin_bom)
    previas = 0 if bloque is None else sin_bom[: len(sin_bom) - len(cuerpo)].count("\n")
    return previas, cuerpo.replace("\r\n", "\n").split("\n")


def secciones(texto: str) -> List[Seccion]:
    """Las secciones hoja de una nota, en orden, con sus líneas de archivo.

    Respeta los bloques de código: un `# comentario` dentro de ```` ``` ```` o
    `~~~` no es un encabezado. El preámbulo (texto antes del primer
    encabezado) es una sección sin ruta, solo si tiene contenido.
    """
    previas, lineas = _lineas_del_cuerpo(texto)
    cabeceras: List[Tuple[int, int, str]] = []  # (índice en el cuerpo, nivel, título)
    valla: Optional[str] = None
    for i, linea in enumerate(lineas):
        m_valla = _RE_VALLA.match(linea)
        if valla is not None:
            if m_valla and m_valla.group(1)[0] == valla[0] and len(m_valla.group(1)) >= len(valla):
                valla = None
            continue
        if m_valla:
            valla = m_valla.group(1)
            continue
        m = _RE_ENCABEZADO.match(linea)
        if m:
            cabeceras.append((i, len(m.group(1)), m.group(2).strip()))

    total = len(lineas)
    while total and not lineas[total - 1].strip():
        total -= 1

    def a_archivo(i: int) -> int:
        return previas + i + 1

    resultado: List[Seccion] = []
    primera = cabeceras[0][0] if cabeceras else total
    if any(linea.strip() for linea in lineas[:primera]):
        resultado.append(Seccion((), 0, a_archivo(0), a_archivo(primera - 1),
                                 a_archivo(primera - 1), "\n".join(lineas[:primera]).strip("\n")))

    pila: List[Tuple[int, str]] = []
    for n, (i, nivel, titulo) in enumerate(cabeceras):
        while pila and pila[-1][0] >= nivel:
            pila.pop()
        pila.append((nivel, titulo))
        siguiente = cabeceras[n + 1][0] if n + 1 < len(cabeceras) else total
        cierre = next((j for j, nv, _ in cabeceras[n + 1:] if nv <= nivel), total)
        fin = max(i, siguiente - 1)
        resultado.append(Seccion(
            ruta=tuple(t for _, t in pila), nivel=nivel,
            inicio=a_archivo(i), fin=a_archivo(fin), fin_bloque=a_archivo(max(i, cierre - 1)),
            texto="\n".join(lineas[i:fin + 1]).rstrip("\n"),
            niveles=tuple(nv for nv, _ in pila)))
    return resultado


def buscar_seccion(lista: Sequence[Seccion], ancla: str) -> Optional[Seccion]:
    """La sección que nombra `ancla`, como la resuelve Obsidian, o `None`.

    `ancla` puede ser el encabezado solo (`Decisión`), la ruta (`Contexto#Decisión`)
    o el slug de GitHub (`decision`). Sin acentos ni caja. Si varias casan, la
    primera en el texto (Obsidian hace lo mismo).
    """
    partes = [p for p in (ancla or "").lstrip(SEPARADOR_ANCLA).split(SEPARADOR_ANCLA) if p.strip()]
    if not partes:
        return None
    buscada = [_forma(p) for p in partes]
    for s in lista:
        if len(s.ruta) >= len(buscada) and [_forma(t) for t in s.ruta[-len(buscada):]] == buscada:
            return s
    if len(partes) == 1:
        slug = _slug(partes[0])
        for s in lista:
            if s.ruta and _slug(s.titulo) == slug:
                return s
    return None


def texto_de_bloque(texto: str, seccion: Seccion) -> str:
    """El bloque que abre el ancla: la sección y sus subsecciones."""
    lineas = (texto or "").lstrip("﻿").replace("\r\n", "\n").split("\n")
    return "\n".join(lineas[seccion.inicio - 1: seccion.fin_bloque]).strip("\n")


def partir_direccion(direccion: str) -> Tuple[str, Optional[str]]:
    """`("ruta.md", "Encabezado")` de `"ruta.md#Encabezado"`; ancla `None` si no la hay."""
    ruta, sep, ancla = (direccion or "").partition(SEPARADOR_ANCLA)
    return ruta, (ancla if sep and ancla.strip() else None)


def direccion(ruta_rel: str, seccion: Optional[Seccion] = None) -> Dict[str, object]:
    """La dirección de una nota (y de una sección suya, si se da) como dict.

    `texto` es la etiqueta legible; `enlace` es el wiki-link que la abre en
    Obsidian. `lineas` solo aparece con sección y es una pista volátil.
    """
    partes = PurePosixPath(str(ruta_rel).replace("\\", "/")).parts
    zona = partes[0] if len(partes) > 1 else ""
    estante = list(partes[1:-1])
    nota = partes[-1] if partes else ""
    # El enlace lleva la ruta sin `.md`: dos notas con el mismo nombre en
    # estantes distintos no comparten dirección (Obsidian lo resuelve igual).
    destino = str(PurePosixPath(*partes).with_suffix("")) if partes else ""
    niveles = [p for p in [zona, *estante, nota] if p]
    salida: Dict[str, object] = {"zona": zona, "estante": estante, "nota": nota}
    if seccion is not None and seccion.ruta:
        niveles += [f"{'#' * nv} {t}" for nv, t in zip(seccion.niveles, seccion.ruta)]
        salida.update(seccion=list(seccion.ruta), ancla=seccion.ancla,
                      enlace=f"[[{destino}#{seccion.ancla}]]")
    else:
        salida["enlace"] = f"[[{destino}]]"
    texto = SEPARADOR.join(niveles)
    if seccion is not None:
        salida["lineas"] = [seccion.inicio, seccion.fin]
        texto += f" · L{seccion.inicio}–{seccion.fin}"
    salida["texto"] = texto
    return salida


def resolver_movida(ruta: str, movimientos: Iterable[Mapping[str, object]],
                    existe: Callable[[str], bool]) -> Tuple[Optional[str], List[str]]:
    """Sigue la cadena de movimientos desde `ruta` hasta una nota que existe.

    `(ruta_actual, cadena)`: la cadena son los saltos recorridos, `ruta`
    incluida. `(None, cadena)` si la cadena se corta o da vuelta. Gana el
    movimiento más reciente de cada origen (los movimientos llegan del más
    antiguo al más nuevo).
    """
    def clave(r: object) -> str:
        return str(r or "").replace("\\", "/").lstrip("./")

    destino: Dict[str, str] = {}
    for m in movimientos:
        if isinstance(m, Mapping) and m.get("from") and m.get("to") and not m.get("dry_run"):
            destino[clave(m["from"])] = clave(m["to"])
    actual, cadena = clave(ruta), [clave(ruta)]
    for _ in range(MAX_SALTOS):
        siguiente = destino.get(actual)
        if not siguiente or siguiente in cadena:
            return None, cadena
        cadena.append(siguiente)
        if existe(siguiente):
            return siguiente, cadena
        actual = siguiente
    return None, cadena
