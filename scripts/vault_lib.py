#!/usr/bin/env python3
"""
Vault Lib — Biblioteca centralizada de utilidades para tools del vault.

Este módulo proporciona funciones centralizadas para:
- Gestión de tiempo (utcnow)
- Utilidades de texto (strip code blocks, extract wikilinks)
- Utilerías JSON (read/write/update)
- Constantes globales
- Validación de contenido

Usage:
    from vault_lib import utcnow, strip_code_blocks, Config
"""

import json
import posixpath
import re
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple
from urllib.parse import quote, unquote

from vault_regex import RE_WIKILINK  # dueño único del patrón (AP-50)
from vault.kernel import tiempo as _tiempo  # noqa: E402
from vault.kernel.regex import RE_BLOQUE_MERMAID  # el fence con un dueño (AP-57)
from vault.kernel.regex import strip_code_blocks as _strip_code_blocks
strip_code_blocks = _strip_code_blocks
# ============================================================


# Dueño desde v40.35: vault.kernel.normalizacion (frontera instalable), que además
# separa la clave de ruta de la de equivalencia. Aquí había una copia de las
# cuatro como «respaldo para cuando `vault` no es importable», tras un
# `try/except ImportError`. Esa rama no se alcanzaba nunca: este módulo ya
# importa `vault.kernel` sin condición más arriba, y vault_clones (CN-05) la
# eximía como respaldo. Se retira la copia muerta; el nombre se conserva
# (MP-1, auditoría del 2026-12-03).
from vault.kernel.normalizacion import (  # noqa: E402,F401 (reexportadas)
    fold_accents, slugify, slugify_strict, clave_de_nombre,
)

# BUG-040: el límite de longitud del slug no tiene respaldo aquí a propósito:
# una segunda copia de la tabla sería otra vez dos fuentes. Quien trunca un
# slug ya depende del paquete `vault`.
from vault.kernel.normalizacion import LIMITE_SLUG, slug_acotado  # noqa: E402,F401


# ============================================================
# CONSTANTES DE CONFIGURACIÓN
# ============================================================


class Config:
    """Constantes globales del vault."""

    # Límites de contenido
    MAX_LINE_LENGTH = 800
    MIN_NOTE_LINES = 3
    MIN_NOTE_WORDS = 10
    MAX_NOTE_LINES_AP23 = 500

    # Días para stale detection
    STALE_DAYS = 30
    STUCK_PATTERN_DAYS = 7
    STALE_PROJECT_DAYS = 14
    DQ_CACHE_MINUTES = 30

    # Paths centralizados
    SEARCH_INDEX = "99_Index/search-index.json"
    QUALITY_INDEX = "00_System/quality-index.json"
    TAG_REGISTRY = "00_System/tag-registry.json"
    HISTORY_DIR = ".history"
    STANDARD_VERSION = "00_System/standard-version.json"

    # Thresholds
    SIMILARITY_RATIO = 0.85
    EMPTY_BULLET_RATIO = 0.5

    # Categorías de salud
    DQ_DIMENSIONS = [
        "completeness",
        "uniqueness",
        "consistency",
        "timeliness",
        "validity",
        "accuracy",
    ]

    CIA_SCOPE = ["confidentiality", "integrity", "availability"]


# ============================================================
# GESTIÓN DE TIEMPO
# ============================================================


def utcnow() -> str:
    """Return current UTC time as ISO 8601 with Z suffix."""
    return _tiempo.instante()


def canonical_utc(value) -> str:
    """Devuelve un instante en el formato con el que el estándar lo escribe.

    `utcnow()` emite `2026-07-30T07:42:40.000Z`, pero PyYAML lee ese escalar como
    `datetime` y `_coerce_dates` lo devuelve como `2026-07-30T07:42:40+00:00`.
    Los dos son el mismo momento y ISO 8601 válido, así que ningún guard de
    contenido se queja — y aun así el campo cambia de forma cada vez que una nota
    se relee y se reescribe. Un formato que depende de cuántas veces pasó por el
    parser no es un formato: leer y volver a escribir tiene que ser idempotente.
    """
    texto = str(value or "").strip()
    if not texto:
        return ""
    if texto.endswith("Z") and "." in texto[10:]:
        return texto  # ya es la forma canónica
    candidato = texto[:-1] + "+00:00" if texto.endswith("Z") else texto
    try:
        dt = datetime.fromisoformat(candidato)
    except ValueError:
        return texto  # no se reconoce: se conserva tal cual, no se inventa
    if dt.tzinfo is not None:
        dt = dt.astimezone(timezone.utc)
    return dt.strftime("%Y-%m-%dT%H:%M:%S.000Z")


def utcnow_compact() -> str:
    """Return UTC as compact string: YYYYMMDD-HHMMSS."""
    return _tiempo.compacto()


def utcnow_filename() -> str:
    """Return UTC as filename-safe string: YYYY-MM-DD-HHMMSS."""
    return _tiempo.para_fichero()


def utcnow_date() -> str:
    """Return UTC date only: YYYY-MM-DD."""
    return _tiempo.fecha()


def utcnow_iso() -> str:
    """Return UTC as full ISO 8601 with timezone."""
    return _tiempo.instante_s()


# ============================================================
# FRONTMATTER UTILITIES
# ============================================================


def _coerce_dates(obj: Any) -> Any:
    """Recursively convert datetime/date values to ISO strings (v38).

    PyYAML's safe_load auto-parses ISO date/datetime scalars into datetime
    objects. Downstream tools then subscript them (`x[...]`) or JSON-dump them,
    raising TypeError ('datetime is not subscriptable' / 'not JSON
    serializable'). Coercing to ISO strings at the frontmatter boundary makes
    every tool tolerant regardless of how a note's dates were written — no data
    migration required. Idempotent; leaves non-date values untouched.
    """
    if isinstance(obj, datetime) or isinstance(obj, date):
        return obj.isoformat()
    if isinstance(obj, dict):
        return {k: _coerce_dates(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_coerce_dates(v) for v in obj]
    return obj


def parse_frontmatter(content: str) -> Dict[str, Any]:
    """Extract frontmatter YAML fields as a dict from markdown content.

    Returns empty dict if no valid frontmatter block is found or if parsing fails.
    """
    # Delegación completa en vault.kernel.frontmatter_parsing (frontera instalable).
    # vault.kernel captura ValueError/yaml.YAMLError/RecursionError y los expone
    # como FrontmatterParseError. Esta fachada los convierte en {} por
    # compatibilidad backward. El respaldo local tras `except ImportError` no
    # se alcanzaba nunca (este módulo ya importa `vault.kernel`); se retiró (MP-1).
    from vault.kernel.frontmatter_parsing import (
        parse_frontmatter as _parse, FrontmatterParseError,
    )
    try:
        return _parse(content)
    except FrontmatterParseError:  # silencio: default
        return {}


def parse_frontmatter_with_body(content: str) -> Tuple[Dict[str, Any], str]:
    """Extract frontmatter dict and body string from markdown content.

    Returns ({}, content) if no frontmatter block is found or if parsing fails.
    """
    # Delegación — ver parse_frontmatter. AP-61.
    from vault.kernel.frontmatter_parsing import (
        parse_frontmatter_with_body as _parse, FrontmatterParseError,
    )
    try:
        return _parse(content)
    except FrontmatterParseError:
        return {}, content


# superseded_by: vault.kernel.frontmatter_parsing.yaml_scalar (v40.34, AP-57).
# El cuerpo era idéntico al de `vault.autoria.frontmatter`: dos dueños del mismo
# criterio de escapado, que es como empezó la divergencia que esa función
# existe para cerrar. Se conserva el nombre: lo importan veinte tools.
from vault.kernel.frontmatter_parsing import yaml_scalar  # noqa: E402,F401
# AP-56 (v40.34): la línea `clave: valor` montada a mano pasa por aquí.
from vault.kernel.frontmatter_parsing import valor_de_frontmatter  # noqa: E402,F401
# AP-57 (2026-10-01): dónde acaba el bloque lo decide el kernel, por líneas.
from vault.kernel.frontmatter_parsing import separar_frontmatter  # noqa: E402,F401
# AP-44 (2026-10-08): leer un campo suelto también lo decide el kernel (deuda #5).
from vault.kernel.frontmatter_parsing import (  # noqa: E402,F401
    cargar_bloque_tolerante, campos_de_texto,
)

_RE_VAULT_LIB_1 = re.compile('^[#\\-\\*\\s|>]+')


def serialize_frontmatter(frontmatter: Dict[str, Any]) -> str:
    """Serialize a dict to YAML frontmatter block (including --- delimiters).

    Returns '' if the dict is empty.
    """
    if not frontmatter:
        return ""
    import yaml

    lines = [
        "---",
        yaml.dump(_coerce_dates(frontmatter), default_flow_style=False, allow_unicode=True).strip(),
        "---",
    ]
    return "\n".join(lines) + "\n"


def read_frontmatter(path: Path) -> Dict[str, Any]:
    """Read file at path and return its frontmatter as a dict."""
    import yaml

    # AP-61: `read_text` declara OSError, pero lo que lanza una nota guardada
    # en ANSI/Latin-1 —habitual en Windows— es UnicodeDecodeError (ValueError).
    # Sin nombrarla, una sola nota así tumbaba `vault_audit` entero con
    # UNEXPECTED_ERROR. Quien necesite distinguir ilegible de vacía lee la nota
    # con su propio registro de degradación (vault_audit._leer_nota).
    try:
        content = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):  # silencio: default
        return {}
    return parse_frontmatter(content)


# ============================================================
# UTILIDADES DE TEXTO
# ============================================================


def extract_wikilinks(content: str) -> List[str]:
    """Extract [[wiki-links]] from content. Returns list of link targets."""
    return RE_WIKILINK.findall(content)


def extract_wikilinks_with_context(content: str) -> List[Tuple[str, int, str]]:
    """Extract wiki-links with line number and surrounding context.

    Returns:
        List of (link_target, line_number, line_content)
    """
    results = []
    for i, line in enumerate(content.split("\n"), 1):
        links = RE_WIKILINK.findall(line)
        for link in links:
            results.append((link, i, line.strip()))
    return results


def resolver_destino_wikilink(bruto: str, desde: "Path | None" = None) -> str:
    """Cómo se busca el destino de un wikilink, como lo buscaría Obsidian.

    **Dueño canónico del criterio (AP-57).** Vivía privado en
    `vault_foreign_check._resolver`, que es AP-57 esperando a repetirse: el día
    que una segunda tool necesite resolver un destino, o lo importa de aquí o
    escribe la quinta copia del mismo `if`.

    Se quitan el alias de visualización (`|`) y el ancla (`#`), que no son
    parte del destino, y una ruta relativa se resuelve contra la carpeta de la
    nota que enlaza — `[[../containers/ct220]]` desde `09_Infrastructure/db/`
    apunta a `09_Infrastructure/containers/ct220`, no a un fichero llamado
    `..`. Sin `desde`, una ruta relativa no se puede resolver y se devuelve
    normalizada: no saber no es lo mismo que resolver a la raíz.
    """
    crudo = bruto.split("|")[0].split("#")[0].strip().replace("\\", "/")
    crudo = crudo.removesuffix(".md")
    if not crudo:
        return ""
    if crudo.startswith("./") or crudo.startswith("../"):
        if desde is None:
            return crudo.strip("/").lower()
        partes: List[str] = list(desde.parent.parts)
        for tramo in crudo.split("/"):
            if tramo == "..":
                if partes:
                    partes.pop()
            elif tramo not in (".", ""):
                partes.append(tramo)
        return "/".join(partes).lower()
    return crudo.strip("/").lower()


def indice_de_destinos(relativas, aliases=None) -> set:
    """Todo lo que resuelve en un vault: sufijos de ruta y `aliases:`.

    **Dueño canónico del criterio (AP-57).** Obsidian resuelve por **nombre de
    fichero** y por `aliases:`; `title:` no entra, porque no lo mira.

    Y un destino con carpeta no se resuelve tirando la carpeta: la ruta escrita
    tiene que casar como **sufijo** de la del fichero, así que
    `[[containers/ct105]]` NO lo resuelve un `ct105.md` que viva en otra
    carpeta. Comparar solo el basename daba por bueno lo que el consumidor
    pinta roto —13 de 16 en el vault de control—, y ese es el peor sentido del
    error: la medida sale verde.

    `relativas` son rutas relativas a la raíz del vault (`Path` o `str`).
    """
    return set(indice_de_nombres(relativas, {"": aliases or []}))


def indice_de_nombres(relativas, aliases_por_ruta=None) -> Dict[str, List[str]]:
    """Cada destino que resuelve en el vault → **todas** las notas que lo resuelven.

    El mismo criterio que `indice_de_destinos` —sufijos de ruta y `aliases:`,
    nunca `title:`—, pero sin tirar la información que decide si un nombre es
    una identidad: cuántas notas responden a él. Un mapa destino → ruta con
    `if clave not in mapa` se quedaba con la que el recorrido del disco diera
    primero y escondía a la otra (AP-17). Las listas salen ordenadas, así que
    el resultado no depende de ese recorrido.

    `aliases_por_ruta` mapea ruta relativa → lista de alias de esa nota.
    """
    indice: Dict[str, set] = {}
    for r in relativas:
        rel = str(r).replace("\\", "/")
        partes = Path(rel).with_suffix("").parts
        for i in range(len(partes)):
            indice.setdefault("/".join(partes[i:]).lower(), set()).add(rel)
    for rel, aliases in (aliases_por_ruta or {}).items():
        for a in aliases or []:
            if isinstance(a, str) and a.strip():
                indice.setdefault(a.strip().lower(), set()).add(str(rel).replace("\\", "/"))
    return {destino: sorted(rutas) for destino, rutas in indice.items()}


def resolver_wikilink(
    bruto: str, desde: "Path | None", indice: Dict[str, List[str]]
) -> Tuple[str, List[str]]:
    """`(ruta, candidatos)`: la nota del enlace si es una sola, y quién responde.

    Con un candidato, `ruta` es ese candidato. Con dos o más el enlace es
    **ambiguo** y `ruta` sale vacía: elegir uno sería inventar la identidad que
    el vault no fija, y la carpeta en el enlace (`[[09_Infra/overview]]`) es lo
    que la fija. Sin candidatos, el enlace está roto.
    """
    candidatos = indice.get(resolver_destino_wikilink(bruto, desde), [])
    return (candidatos[0] if len(candidatos) == 1 else "", list(candidatos))



#: Un wikilink entero, con su `!` de incrustación. El interior se parte a mano
#: porque la barra escapada de una celda de tabla no es un separador que el
#: patrón del dueño (`vault_regex`) conozca, y la reescritura tiene que
#: conservarlo. Dueño único desde 2026-12-10: lo leen `vault_move` y
#: `vault_delete` (P1/P9), que antes habrían tenido una copia cada uno.
#:
#: Los cuantificadores son **posesivos** (`*+`, `++`): el filtro de
#: expresiones regulares del repo midió que la vuelta atrás de un grupo lazy
#: hace que el patrón escale peor que linealmente con una entrada hostil
#: (una nota con mil `[` sin cerrar). Con posesivos no hay vuelta atrás: el
#: grupo se queda con lo que cogió y el motor sigue.
RE_WIKILINK_ENTERO = re.compile(r"(!?)\[\[([^\]\[]++)\]\]")
#: Destino de un enlace markdown: `[texto](destino)`.
RE_ENLACE_MD = re.compile(r"(\]\()([^)\s]++)(\))")
#: Un enlace markdown entero, con su texto visible e imagen opcional. El
#: texto visible tampoco puede contener `[`: sin esa excluyente, una nota con
#: mil corchetes sin cerrar hace que el motor rescanee desde cada posición.
RE_ENLACE_MD_ENTERO = re.compile(r"(!?)\[([^\]\[]*+)\]\(([^)\s]++)\)")
#: El lookbehind no cambia lo que encuentra `.match` (al inicio no hay nada
#: detrás) y deja el patrón lineal también con `search`: sin él, una tirada
#: de letras sin `:` se re-escanea desde cada posición (cuadrático).
RE_ESQUEMA = re.compile(r"(?<![a-z0-9+.-])[a-z][a-z0-9+.-]*:", re.IGNORECASE)
BARRA = chr(92)


def sin_sufijo_md(ruta: str) -> str:
    return ruta[:-3] if ruta.lower().endswith(".md") else ruta


def destino_nuevo(escrito: str, desde: str, new_rel: str) -> str:
    """El destino que sustituye a `escrito`, en su misma forma.

    Desnudo sigue desnudo, con carpeta lleva la ruta nueva desde la raíz y
    relativo (`./`, `../`) sigue relativo a la nota que enlaza.
    """
    sufijo = escrito[-3:] if escrito.lower().endswith(".md") else ""
    nuevo = sin_sufijo_md(new_rel)
    if escrito.startswith(("./", "../")):
        nuevo = posixpath.relpath(nuevo, posixpath.dirname(desde) or ".")
        if not nuevo.startswith(".."):
            nuevo = "./" + nuevo
    elif "/" not in escrito:
        nuevo = posixpath.basename(nuevo)
    return nuevo + sufijo


def _resuelve_markdown(
    href: str, desde: str, old_rel: str, indice: Dict[str, List[str]]
) -> Tuple[bool, bool]:
    """`(resuelve a old_rel, ambiguo)` para el destino de un enlace markdown."""
    ruta_href, _, _ = href.partition("#")
    if RE_ESQUEMA.match(href) or not ruta_href.lower().endswith(".md"):
        return False, False
    claro = unquote(ruta_href)
    if claro.startswith("/"):
        junto = posixpath.normpath(claro.lstrip("/"))
    else:
        junto = posixpath.normpath(posixpath.join(posixpath.dirname(desde), claro))
    if junto == old_rel:
        return True, False
    ruta, candidatos = resolver_wikilink(claro, Path(desde), indice)
    return ruta == old_rel, (not ruta and old_rel in candidatos)


def reescribir_enlaces(
    content: str, desde: str, old_rel: str, new_rel: str, indice: Dict[str, List[str]],
):
    """`(texto, enlaces que resuelven a old_rel, hubo alguno ambiguo)`. Puro.

    AP-14 con el criterio del consumidor (AP-44): un enlace apunta a la nota
    movida si Obsidian lo resuelve a ella, y eso lo decide el dueño
    (`resolver_wikilink`). Se conservan el ancla, el alias, el `!` y el `.md`.
    Un enlace que resuelve a varias notas no se toca: elegir una sería
    inventar la identidad, y se declara ambiguo.
    """
    ambiguo = False
    cambios = 0

    def wikilink(m: "re.Match[str]") -> str:
        nonlocal ambiguo, cambios
        interior = m.group(2)
        corte = next((i for i, c in enumerate(interior) if c in "#|"), len(interior))
        destino, resto = interior[:corte], interior[corte:]
        escape = ""
        if destino.endswith(BARRA) and resto.startswith("|"):
            destino, escape = destino[:-1], BARRA
        ruta, candidatos = resolver_wikilink(destino, Path(desde), indice)
        if ruta != old_rel:
            ambiguo = ambiguo or (not ruta and old_rel in candidatos)
            return m.group(0)
        cambios += 1
        nuevo = destino_nuevo(destino.strip(), desde, new_rel)
        return f"{m.group(1)}[[{nuevo}{escape}{resto}]]"

    def enlace_md(m: "re.Match[str]") -> str:
        nonlocal ambiguo, cambios
        href = m.group(2)
        ruta_href, almohadilla, ancla = href.partition("#")
        if RE_ESQUEMA.match(href) or not ruta_href.lower().endswith(".md"):
            return m.group(0)
        claro = unquote(ruta_href)
        if claro.startswith("/"):
            junto = posixpath.normpath(claro.lstrip("/"))
        else:
            junto = posixpath.normpath(posixpath.join(posixpath.dirname(desde), claro))
        if junto == old_rel:
            nuevo = new_rel if claro.startswith("/") else posixpath.relpath(
                new_rel, posixpath.dirname(desde) or ".")
            nuevo = ("/" + nuevo) if claro.startswith("/") else nuevo
        else:
            # Formato «ruta más corta» de Obsidian: se resuelve como un wikilink.
            ruta, candidatos = resolver_wikilink(claro, Path(desde), indice)
            if ruta != old_rel:
                ambiguo = ambiguo or (not ruta and old_rel in candidatos)
                return m.group(0)
            nuevo = destino_nuevo(claro, desde, new_rel)
        cambios += 1
        if "%" in ruta_href:
            nuevo = quote(nuevo, safe="/.-_~")
        return f"{m.group(1)}{nuevo}{almohadilla}{ancla}{m.group(3)}"

    texto = RE_ENLACE_MD.sub(enlace_md, RE_WIKILINK_ENTERO.sub(wikilink, content))
    return texto, cambios, ambiguo


def desenlazar_enlaces(
    content: str, desde: str, old_rel: str, indice: Dict[str, List[str]],
):
    """`(texto, enlaces desenlazados, hubo alguno ambiguo)`. Puro.

    Sustituye cada enlace que resuelve a `old_rel` por su texto visible:
    el alias si lo hay y, si no, el nombre del fichero sin ruta ni `.md`; un
    ancla se conserva como `nota > ancla`, que es lo que Obsidian pinta. El
    texto no se borra: quien borra la nota decide que el enlace deje de ser
    enlace, no que la frase pierda lo que decía. Los ambiguos no se tocan.
    """
    ambiguo = False
    cambios = 0

    def visible(destino: str, resto: str) -> str:
        ancla = ""
        alias = ""
        if resto.startswith("#"):
            crudo, _, cola = resto.partition("|")
            ancla = crudo.lstrip("#")
            if cola:
                alias = cola
        elif resto.startswith("|"):
            alias = resto[1:]
        if alias:
            return alias.rstrip(BARRA)
        base = posixpath.basename(sin_sufijo_md(destino.strip()))
        return f"{base} > {ancla}" if ancla else base

    def wikilink(m: "re.Match[str]") -> str:
        nonlocal ambiguo, cambios
        interior = m.group(2)
        corte = next((i for i, c in enumerate(interior) if c in "#|"), len(interior))
        destino, resto = interior[:corte], interior[corte:]
        if destino.endswith(BARRA) and resto.startswith("|"):
            destino = destino[:-1]
        ruta, candidatos = resolver_wikilink(destino, Path(desde), indice)
        if ruta != old_rel:
            ambiguo = ambiguo or (not ruta and old_rel in candidatos)
            return m.group(0)
        cambios += 1
        return visible(destino, resto)

    def enlace_md(m: "re.Match[str]") -> str:
        nonlocal ambiguo, cambios
        href = m.group(3)
        resuelve, dudoso = _resuelve_markdown(href, desde, old_rel, indice)
        if not resuelve:
            ambiguo = ambiguo or dudoso
            return m.group(0)
        cambios += 1
        return m.group(2)

    texto = RE_ENLACE_MD_ENTERO.sub(enlace_md, RE_WIKILINK_ENTERO.sub(wikilink, content))
    return texto, cambios, ambiguo


def resolver_sustitucion(
    valor: Any, desde: "Path | None", indice: Dict[str, List[str]]
) -> Tuple[str, List[str]]:
    """`(ruta, candidatos)` del `superseded_by:` de una nota, como un wikilink.

    **Dueño canónico del criterio (AP-57).** Lo leen quien escribe la
    anotación (`vault_supersede`) y quien la salda (`vault_audit`, AP-17): si
    cada uno la leyera a su manera, la tool escribiría una decisión que el audit
    no ve. Acepta `[[destino]]` y el destino desnudo; resuelve con
    `resolver_wikilink`, así que un `title:` no resuelve (AP-44) y un destino
    ambiguo sale sin ruta.
    """
    if not isinstance(valor, str) or not valor.strip():
        return "", []
    bruto = valor.strip()
    if bruto.startswith("[[") and bruto.endswith("]]"):
        bruto = bruto[2:-2]
    return resolver_wikilink(bruto, desde, indice)


def ruta_necesaria(bruto: str, desde: "Path | None", indice: Dict[str, List[str]]) -> bool:
    """AP-21 precisado: ¿la carpeta de `[[carpeta/nota]]` fija una identidad?

    **Dueño canónico del criterio (AP-57).** Hasta v40.34 AP-21 prohibía toda
    ruta en un enlace alegando que Obsidian solo resuelve por nombre. No es
    así: Obsidian resuelve el sufijo de ruta y, con su formato por defecto
    («ruta más corta posible»), escribe él mismo `[[demo/overview]]` cuando
    `overview` se repite. Prohibirlo dejaba un solo enlace posible para dos
    notas del mismo nombre — `[[overview]]`, que es ambiguo.

    La carpeta es legítima solo si hace falta: el enlace resuelve a **una**
    nota y el nombre solo resuelve a **varias**. Una ruta que no resuelve
    (los 160 enlaces rotos de ANS que originaron AP-21) o que sobra porque el
    nombre ya es único sigue siendo AP-21.
    """
    destino = resolver_destino_wikilink(bruto, desde)
    if "/" not in destino:
        return False
    ruta, _ = resolver_wikilink(bruto, desde, indice)
    return bool(ruta) and len(indice.get(destino.rsplit("/", 1)[-1], [])) >= 2


def destino_mas_corto(relativa: str, indice: Dict[str, List[str]]) -> str:
    """El destino más corto que resuelve a `relativa` y a ninguna otra nota.

    Es el formato «ruta más corta posible» de Obsidian: el nombre si es único,
    y si no, tantas carpetas como hagan falta. Con eso un índice nunca escribe
    un enlace ambiguo, y tampoco una ruta que `ruta_necesaria` rechazaría.
    """
    rel = str(relativa).replace("\\", "/")
    partes = Path(rel).with_suffix("").parts
    for i in range(len(partes) - 1, -1, -1):
        destino = "/".join(partes[i:])
        if indice.get(destino.lower(), []) == [rel]:
            return destino
    # Una nota que el índice no conoce no tiene identidad que fijar: se enlaza
    # por nombre, como antes de v40.35, y no por una ruta que nadie verificó.
    return partes[-1]


def inventario_de_nombres(
    raiz: Path, es_instantanea: Callable[[Path], bool]
) -> Tuple[List[Path], Dict[str, List[str]]]:
    """Notas del vault (rutas relativas) y sus `aliases:`, sin instantáneas.

    Es la entrada de `indice_de_nombres` para quien mide identidad sobre el
    vault entero —el write path (SP-02, AP-21) y los índices—: si cada uno
    hiciera su recorrido, uno vería una nota que el otro no y la misma ruta
    saldría única para el índice y ambigua para el guard. `es_instantanea` se
    inyecta porque su dueño es `vault_io.is_snapshot_path` y este módulo no
    depende de `vault_io`.
    """
    import yaml

    relativas: List[Path] = []
    alias_por_ruta: Dict[str, List[str]] = {}
    for p in Path(raiz).rglob("*.md"):
        rel = p.relative_to(raiz)
        if es_instantanea(rel):
            continue
        relativas.append(rel)
        try:
            fm = read_frontmatter(p)
        except (OSError, UnicodeDecodeError, yaml.YAMLError):  # silencio: default
            # Un frontmatter que no se lee no aporta aliases, pero el fichero
            # sigue siendo un destino válido por su ruta: ya está en
            # `relativas`. Las tres concretas y no `Exception`, que convertiría
            # cualquier fallo propio en «esta nota no tiene aliases» (AP-51).
            continue
        alias_por_ruta[rel.as_posix()] = [
            a for a in (fm or {}).get("aliases") or [] if isinstance(a, str)
        ]
    return relativas, alias_por_ruta


def colisiones_de_nombre(relativas) -> List[Dict[str, Any]]:
    """Grupos de notas cuyo nombre colapsa a la misma `clave_de_nombre` (AP-17).

    Es la identidad, no la resolución: `Mi Proyecto.md` y `mi-proyecto.md`
    son dos enlaces distintos para Obsidian, pero el mismo nombre para quien
    lee el vault, y cualquier tool que identifique por nombre los confunde.
    """
    grupos: Dict[str, List[str]] = {}
    for r in relativas:
        rel = str(r).replace("\\", "/")
        grupos.setdefault(clave_de_nombre(Path(rel).stem), []).append(rel)
    return [
        {"clave": clave, "paths": sorted(rutas)}
        for clave, rutas in sorted(grupos.items())
        if len(rutas) > 1
    ]


def normalize_path(path: str) -> str:
    """Normalize path separators for cross-platform consistency."""
    return path.replace("\\", "/")


def truncate_text(text: str, max_len: int = 200) -> str:
    """Truncate text to max length with ellipsis."""
    if len(text) <= max_len:
        return text
    return text[: max_len - 3] + "..."


def is_empty_line(line: str) -> bool:
    """Check if line is empty or just whitespace."""
    return not line.strip()


def is_bullet_line(line: str) -> bool:
    """Check if line is a bullet point."""
    return bool(re.match(r"^\s*[-*+]\s+", line))


# ============================================================
# UTILIDADES JSON
# ============================================================


def read_json(path: Path) -> Dict[str, Any]:
    """Read and parse JSON file."""
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, data: Dict[str, Any], indent: int = 2) -> None:
    """Write JSON to file with proper formatting."""
    path.write_text(
        json.dumps(data, indent=indent, ensure_ascii=False), encoding="utf-8"
    )


def update_json(path: Path, updater: Callable[[Dict], Dict]) -> Dict[str, Any]:
    """Read JSON, apply updater function, write back.

    Args:
        path: Path to JSON file
        updater: Function that takes dict and returns modified dict

    Returns:
        Updated dict
    """
    data = read_json(path)
    updated = updater(data)
    write_json(path, updated)
    return updated


def merge_json(path: Path, updates: Dict[str, Any]) -> Dict[str, Any]:
    """Merge updates into existing JSON file."""

    def merger(existing: Dict) -> Dict:
        result = existing.copy()
        result.update(updates)
        return result

    return update_json(path, merger)


# ============================================================
# UTILIDADES DE VALIDACIÓN
# ============================================================


def count_real_lines(content: str) -> List[str]:
    """Extract non-empty, non-TODO, non-heading lines."""
    return [
        l
        for l in content.split("\n")
        if l.strip()
        and not l.strip().startswith("TODO")
        and l.strip() not in ("-", "- ", "---")
        and not re.match(r"^#+\s*$", l.strip())
    ]


def count_words(real_lines: List[str]) -> int:
    """Count meaningful words from lines, stripping markdown markers."""
    words: List[str] = []
    for line in real_lines:
        cleaned = _RE_VAULT_LIB_1.sub('', line)
        for tok in cleaned.split():
            tok = tok.strip("`*~_[]()#").strip(".,;:!?")
            if tok and len(tok) > 1:
                words.append(tok)
    return len(words)


def validate_content_basic(content: str) -> Tuple[bool, str]:
    """Basic content validation.

    Returns:
        (is_valid, reason_if_invalid)
    """
    real_lines = count_real_lines(content)

    if len(real_lines) < Config.MIN_NOTE_LINES:
        return (
            False,
            f"only {len(real_lines)} real line(s) (need ≥{Config.MIN_NOTE_LINES})",
        )

    word_count = count_words(real_lines)
    if word_count < Config.MIN_NOTE_WORDS:
        return False, f"only {word_count} real word(s) (need ≥{Config.MIN_NOTE_WORDS})"

    if any(len(l) > Config.MAX_LINE_LENGTH for l in real_lines):
        return (
            False,
            f"line longer than {Config.MAX_LINE_LENGTH} chars (minified blob?)",
        )

    return True, ""


# ============================================================
# UTILIDADES DE FORMATO
# ============================================================


def format_file_size(size_bytes: int) -> str:
    """Format file size in human-readable format."""
    for unit in ["B", "KB", "MB", "GB"]:
        if size_bytes < 1024:
            return f"{size_bytes:.1f} {unit}"
        size_bytes /= 1024
    return f"{size_bytes:.1f} TB"


def format_timestamp(ts: str) -> str:
    """Format ISO timestamp for display."""
    try:
        dt = datetime.fromisoformat(ts.replace("Z", "+00:00"))
        return dt.strftime("%Y-%m-%d %H:%M:%S")
    except ValueError:
        return ts


# ============================================================
# UTILIDADES DE RUTAS
# ============================================================


def partes_ocultas(ruta: Path, raiz: Path) -> list:
    """Las partes ocultas de `ruta` **dentro del vault**, no las de su ruta absoluta.

    El filtro de "carpetas ocultas" (`.history`, `.locks`, `.tmp.*`) es sobre
    lo que hay DENTRO del vault. Medido el 2026-11-04: el criterio usaba las
    partes de la ruta ABSOLUTA, así que un vault que vive bajo una carpeta con
    punto —la casa de vaults, `~/.vault-master/gestion`— perdía todas sus
    notas: `vault_audit` veía cero notas en cada sección y penalizaba al
    vault entero con AP-03, y `vault_delta` no encontraba ningún hash para
    detectar drift. El sandbox del repo no lo exhibit porque su ruta no tiene
    partes con punto: el defecto solo se ve fuera (la regla 7, en la práctica).

    `ruta` puede no estar bajo `raiz` —una ruta de otro sitio—: en ese caso
    se mide tal cual, que es lo que se haría con la ruta relativa.
    """
    try:
        relativa = ruta.relative_to(raiz)
    except ValueError:
        relativa = ruta
    return [parte for parte in relativa.parts if parte.startswith(".")]


def get_vault_path(name: str) -> Path:
    """Get common vault paths by name.

    Args:
        name: One of: search_index, quality_index, tag_registry, history, standard_version
    """
    # El dueño del puerto es `vault_raiz` (hoja). Pedírselo a `vault_io` cerraba
    # el ciclo vault_lib <-> vault_io por un solo nombre (AP-58).
    from vault_raiz import get_vault_root

    paths = {
        "search_index": get_vault_root() / Config.SEARCH_INDEX,
        "quality_index": get_vault_root() / Config.QUALITY_INDEX,
        "tag_registry": get_vault_root() / Config.TAG_REGISTRY,
        "history": get_vault_root() / Config.HISTORY_DIR,
        "standard_version": get_vault_root() / Config.STANDARD_VERSION,
    }
    if name not in paths:
        raise ValueError(f"Unknown vault path: {name}")
    return paths[name]


# ============================================================
# UTILIDADES DE DEBUG
# ============================================================


def dump_structure(obj: Any, max_depth: int = 3, _depth: int = 0) -> str:
    """Dump object structure for debugging."""
    if _depth >= max_depth:
        return "..."

    if isinstance(obj, dict):
        lines = ["{"]
        for k, v in list(obj.items())[:5]:
            lines.append(f"  {k}: {dump_structure(v, max_depth, _depth + 1)}")
        if len(obj) > 5:
            lines.append(f"  ... ({len(obj) - 5} more)")
        lines.append("}")
        return "\n".join(lines)

    elif isinstance(obj, list):
        if len(obj) > 5:
            return f"[{', '.join(str(x) for x in obj[:3])}, ... ({len(obj)} items)]"
        return str(obj)

    else:
        return str(obj)
