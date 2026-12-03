"""Normalización de cadenas: dueño único de los tres niveles de un texto.

Un mismo título se mira de tres formas, y mezclarlas fue el defecto de G-4
(v40.34): la ruta se decidía con un slug agresivo y el conflicto con igualdad
exacta, así que ``"MI  TITLE"`` sobre ``"Mi Title"`` —el mismo título para
cualquier lector— salía como conflicto, mientras que ``"C++"`` y ``"C#"``
compartían ``c.md`` y solo los separaba la casualidad del ``==``.

1. **Clave de ruta** (``slugify`` / ``slugify_strict``): el nombre de fichero.
   Translitera acentos y quita puntuación; pierde información a propósito.
2. **Clave de equivalencia** (``clave_de_equivalencia``): decide si dos valores
   son *el mismo* dato. NFKC + ``casefold`` + espacios colapsados. Conserva
   acentos y símbolos: ``"Café"`` y ``"Cafe"`` son títulos distintos, y
   ``"C++"`` y ``"C#"`` también.
3. **Valor de presentación**: el texto tal como lo escribió el usuario. No
   tiene función porque no se transforma; se guarda sin tocar.

Hoja del núcleo: solo ``re`` y ``unicodedata``. ``scripts/vault_lib`` reexporta
el slug desde aquí; ``tests/test_slug_canonico.py`` falla si otro módulo —en
``scripts/``, ``cli/`` o ``vault/``— vuelve a implementar el suyo (AP-57).
"""

from __future__ import annotations

import re
import unicodedata
from typing import Any, Dict, Optional

__all__ = [
    "UNIONES_ORTOGRAFICAS", "es_union_ortografica",
    "fold_accents", "plegar_diacriticos_latinos", "slugify", "slugify_strict",
    "LIMITE_SLUG", "slug_acotado",
    "clave_de_equivalencia", "equivalentes", "clave_de_nombre",
]

#: Letras que NFKD no descompone en base + marca y que borrar las destrozaría.
_TRANSLITERACION_EXPLICITA = {
    "ß": "ss", "ø": "o", "Ø": "O", "đ": "d", "Đ": "D", "ł": "l", "Ł": "L",
}


def fold_accents(text: str) -> str:
    """Translitera acentos a su base ASCII (``"Índice"`` → ``"Indice"``).

    No es cosmético: el que borra los acentos en vez de transliterarlos produce
    nombres ilegibles (``'Características'`` → ``'caracter-sticas'``) y
    wikilinks que heredan el destrozo. Salió al correr el onboarding contra un
    proyecto real en español (regla 7 de AGENTS.md, corolario de AP-44).
    """
    text = "".join(_TRANSLITERACION_EXPLICITA.get(ch, ch) for ch in text)
    return "".join(
        ch for ch in unicodedata.normalize("NFKD", text) if not unicodedata.combining(ch)
    )


def plegar_diacriticos_latinos(texto: str) -> str:
    """Quita diacríticos solo cuando la base es latina; el resto queda intacto.

    ``fold_accents`` borra toda marca combinante, y fuera del alfabeto latino
    eso cambia la palabra: ``"ブログ"`` pierde el dakuten y pasa a ``"フロク"``,
    ``"й"`` pasa a ``"и"``. Aquí ``"migración"`` → ``"migracion"`` y
    ``"Straße"`` → ``"Strasse"``, pero ``"ブログ"`` y ``"Проект"`` salen tal cual
    (en NFC). La clave de ruta no usa esta función para no mover ficheros ya
    escritos; la usan las claves nuevas, como la etiqueta.
    """
    texto = "".join(_TRANSLITERACION_EXPLICITA.get(ch, ch) for ch in texto)
    salida: list = []
    base_latina = False
    for ch in unicodedata.normalize("NFD", texto):
        if unicodedata.combining(ch):
            if not base_latina:
                salida.append(ch)
            continue
        base_latina = unicodedata.name(ch, "").startswith("LATIN")
        salida.append(ch)
    return unicodedata.normalize("NFC", "".join(salida))


def slugify(text: str) -> str:
    """Clave de ruta: minúsculas, guiones, sin puntuación.

    ``\\w`` en modo unicode a propósito: tras plegar los acentos, lo que quede
    fuera de ASCII es un alfabeto sin equivalente (CJK, cirílico) y borrarlo
    dejaría el slug vacío. Se conserva; lo que se quita es puntuación.
    """
    slug = fold_accents(text).lower()
    slug = re.sub(r"[^\w\s-]", "", slug)
    slug = re.sub(r"[\s_]+", "-", slug)
    slug = re.sub(r"^-+|-+$", "", slug)
    return slug


def slugify_strict(text: str) -> str:
    """Clave de ruta estricta: sin guiones colgando ni dobles."""
    return re.sub(r"-{2,}", "-", slugify(text)).strip("-")


#: BUG-040: la longitud máxima del slug es parte de la fuente única. Hasta
#: 2026-12-02 cada tool truncaba por su cuenta (60, 32, 200 o nada) y nada
#: decía cuál era el límite de quién. Cada familia conserva el que ya usaba:
#: cambiarlo renombraría notas escritas, y re-guardarlas las duplicaría.
#: `tests/test_slug_acotado.py` fija el límite de cada tool.
LIMITE_SLUG: Dict[str, Optional[int]] = {
    "dominio": 60,     # bug, incident, ncr, risk, privacy, bibliography
    "revision": 32,    # alcance de vault_code_review
    "nota": 200,       # vault_write y la búsqueda por título de vault_read
    "registro": None,  # slo y release: sin truncar
}


def slug_acotado(text: str, familia: str) -> str:
    """Slug estricto truncado al límite de su familia (``LIMITE_SLUG``).

    El corte nunca deja un guion colgando (BUG-004): truncar después de
    ``slugify_strict`` podía cortar justo tras un guion.
    """
    limite = LIMITE_SLUG[familia]
    slug = slugify_strict(text)
    return slug if limite is None else slug[:limite].strip("-")


def clave_de_equivalencia(valor: Any) -> Optional[str]:
    """Clave con la que dos valores cuentan como el mismo dato.

    - ``str(valor)``: un ``title: 2026`` que YAML leyó como entero es el título
      ``"2026"``, no otro distinto.
    - NFKC: ``"Ｍi"`` (ancho completo) y ``"ﬁ"`` (ligadura) son ``"Mi"`` y ``"fi"``.
    - ``casefold``: mayúsculas y ``"ß"``/``"ss"`` no distinguen.
    - Espacios colapsados y recortados: ``"MI  TITLE "`` es ``"mi title"``.

    **No** pliega acentos ni quita símbolos: eso es la clave de ruta, y usarla
    aquí haría iguales a ``"Café"`` y ``"Cafe"``, o a ``"C++"`` y ``"C#"``.
    ``None`` y la cadena vacía no tienen clave (``None``).
    """
    if valor is None:
        return None
    texto = unicodedata.normalize("NFKC", str(valor)).casefold()
    texto = " ".join(texto.split())
    return texto or None


def equivalentes(a: Any, b: Any) -> bool:
    """``True`` si ``a`` y ``b`` son el mismo dato según la clave de equivalencia."""
    return clave_de_equivalencia(a) == clave_de_equivalencia(b)


def clave_de_nombre(nombre: Any) -> str:
    """Clave de identidad de una nota por su nombre: a qué fichero apunta un enlace.

    Es la que comparan los wikilinks y los `aliases:` contra el nombre de
    fichero: pliega acentos —``slugify`` translitera al nombrar, así que
    ``Índice.md`` e ``indice.md`` son la misma nota— y quita mayúsculas y los
    separadores ``-``, ``_``, espacio y punto, porque ``[[Mi Proyecto]]``
    apunta a ``mi-proyecto.md``.

    La extensión ``.md`` se quita **antes** que los puntos. Al revés —como hacían
    las cinco copias de v40.35— cualquier nombre terminado en ``md`` perdía esas
    letras: ``cmd.md`` y ``c.md`` daban la misma clave, dos notas con un solo
    ID (AP-17).
    """
    texto = fold_accents(str(nombre)).lower().strip().removesuffix(".md")
    for separador in ("-", "_", " ", "."):
        texto = texto.replace(separador, "")
    return texto


#: ZWNJ y ZWJ son invisibles para quien escribe en latín y ortografía para quien
#: lee persa, árabe, las escrituras índicas o una secuencia de emoji
#: («می + ZWNJ + خواهم», «क् + ZWJ + ष», «👩 + ZWJ + 💻»). Se conservan solo entre
#: dos caracteres de una escritura que une: letra, marca o símbolo fuera del
#: bloque latino. Entre letras latinas o junto a un espacio no unen nada y son
#: el invisible que el saneador quita y el pre-flight anti-poison bloquea
#: («pass + ZWJ + word»). Un solo dueño para los dos (AP-57): hasta 2026-10-10
#: el saneador los borraba siempre y el pre-flight los bloqueaba siempre.
UNIONES_ORTOGRAFICAS = frozenset({"\u200c", "\u200d"})


def _une_escritura(caracter: str) -> bool:
    return ord(caracter) > 0x24F and unicodedata.category(caracter)[0] in "LMS"


def es_union_ortografica(texto: str, i: int) -> bool:
    """¿El ZWNJ/ZWJ en ``texto[i]`` forma parte de la palabra que lo rodea?"""
    return (texto[i] in UNIONES_ORTOGRAFICAS and 0 < i < len(texto) - 1
            and _une_escritura(texto[i - 1]) and _une_escritura(texto[i + 1]))


#: Words that carry no meaning in a query (Spanish and English). One owner for
#: every reader: the query parser of the context pack (`vault.consulta.
#: query_parse`) and the weighted search (`vault_search`), where a stopword
#: scored as a substring of every title ("de" inside "decisions", "index").
STOPWORDS = {
    # español
    "a", "al", "algo", "ante", "aqui", "asi", "como", "con", "cual", "cuando",
    "cuanto", "de", "del", "desde", "donde", "dos", "el", "ella", "ellos", "en",
    "entre", "era", "es", "esa", "ese", "eso", "esta", "estan", "este", "esto",
    "fue", "ha", "hay", "la", "las", "le", "les", "lo", "los", "mas", "me", "mi",
    "muy", "no", "nos", "o", "para", "pero", "por", "porque", "que", "quien", "se",
    "ser", "si", "sin", "sobre", "solo", "son", "su", "sus", "tan", "te", "tiene",
    "todo", "todos", "un", "una", "uno", "y", "ya", "yo", "nuestro", "nuestra",
    "hicimos", "tenemos", "hacer", "dime", "dame", "busca", "buscar", "muestrame",
    # inglés
    "about", "all", "an", "and", "any", "are", "as", "at", "be", "been", "but",
    "by", "can", "did", "do", "does", "for", "from", "had", "has", "have", "how",
    "i", "if", "in", "is", "it", "its", "me", "my", "of", "on", "or", "our", "she",
    "show", "so", "than", "that", "the", "their", "them", "then", "there", "these",
    "they", "this", "to", "up", "us", "was", "we", "were", "what", "when", "where",
    "which", "who", "why", "will", "with", "you", "your",
}
