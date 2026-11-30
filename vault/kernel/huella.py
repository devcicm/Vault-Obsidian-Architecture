"""Huella del cuerpo de una nota: reconocer una copia aunque cambien sus metadatos.

Medido el 2026-11-29 en `vault-sandbox/18_Bugs/`: la nota
`open/…-g-01-saves-de-dominio-guardan-veneno.md` era la misma que la de
`fixed/` con `bug_id`, `status` y sellos distintos. Ningún detector la vio:

- AP-18 compara MD5 del fichero entero, así que un solo campo distinto en el
  frontmatter basta para que dos copias parezcan notas distintas, y además
  solo mira entre carpetas de primer nivel distintas.
- AP-17 compara títulos y la identidad declarada, no el contenido.

Aquí la identidad es el **cuerpo**, no los metadatos:

1. `cuerpo_normalizado` quita el frontmatter, los instantes (ISO 8601), los
   UUID y los identificadores correlativos (`BUG-002`, `REQ-0007`, …), aplica
   la clave de equivalencia del núcleo (NFKC + `casefold`) y se queda con las
   palabras, sin puntuación ni sintaxis Markdown.
2. `huella_de_cuerpo` es el SHA-256 de esa forma: igual huella ⇒ mismo cuerpo.
3. `pares_de_copias` propone candidatos por tejas de `TEJA` palabras
   (Jaccard, `parecido`) y confirma con la razón de `difflib` sobre las
   palabras: detecta la copia con un párrafo retocado. Es léxico, no
   semántico por embeddings: el estándar no tiene dependencias fuera de
   stdlib + PyYAML, y una copia de vault es, en lo medido, una copia de texto.

Hoja del núcleo: sin I/O y sin dependencias de dominio.
"""

from __future__ import annotations

import hashlib
import re
from collections import defaultdict
from difflib import SequenceMatcher
from typing import Dict, FrozenSet, List, Mapping, Optional, Tuple

from .frontmatter_parsing import cargar_bloque_tolerante, separar_frontmatter
from .normalizacion import clave_de_equivalencia

__all__ = [
    "TEJA", "UMBRAL_CASI_COPIA", "MINIMO_PALABRAS",
    "cuerpo_normalizado", "huella_de_cuerpo", "tejas", "parecido",
    "metadatos_distintos", "pares_de_copias",
]

#: Palabras por teja. Con 5, los encabezados de una plantilla de dominio
#: (`## Síntoma`, `## Reproducción`) aportan pocas tejas frente al contenido.
TEJA = 5
#: Jaccard a partir del cual dos cuerpos se tratan como la misma nota.
UMBRAL_CASI_COPIA = 0.9
#: Por debajo de este número de palabras dos notas cortas de la misma
#: plantilla se parecen por la plantilla, no por el contenido: solo cuenta la
#: huella exacta.
MINIMO_PALABRAS = 30
#: Una teja que aparece en más notas que esto es plantilla, no contenido: no
#: se usa para proponer candidatos (el par se mide igual con todas sus tejas).
_TEJA_COMUN = 50
#: Jaccard de tejas mínimo para comparar un par palabra a palabra.
_PREFILTRO = 0.5

_INSTANTE = re.compile(
    r"\b\d{4}-\d{2}-\d{2}(?:[T ]\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?(?:Z|[+-]\d{2}:?\d{2})?)?\b")
_UUID = re.compile(r"\b[0-9a-fA-F]{8}-(?:[0-9a-fA-F]{4}-){3}[0-9a-fA-F]{12}\b")
_CORRELATIVO = re.compile(r"\b[A-Za-z]{2,6}-\d{2,6}\b")
_PALABRA = re.compile(r"[^\W_]+")


def cuerpo_normalizado(texto: str) -> List[str]:
    """Las palabras del cuerpo, sin frontmatter ni valores volátiles."""
    _, cuerpo = separar_frontmatter(texto or "")
    for patron in (_INSTANTE, _UUID, _CORRELATIVO):
        cuerpo = patron.sub(" ", cuerpo)
    return _PALABRA.findall(clave_de_equivalencia(cuerpo))


def huella_de_cuerpo(texto: str) -> str:
    """SHA-256 del cuerpo normalizado: misma huella, mismo contenido."""
    return hashlib.sha256(" ".join(cuerpo_normalizado(texto)).encode("utf-8")).hexdigest()


def tejas(palabras: List[str], k: int = TEJA) -> FrozenSet[int]:
    """Tejas de `k` palabras, como enteros de 64 bits (memoria acotada)."""
    if len(palabras) < k:
        return frozenset([_hash64(" ".join(palabras))]) if palabras else frozenset()
    return frozenset(_hash64(" ".join(palabras[i:i + k]))
                     for i in range(len(palabras) - k + 1))


def parecido(a: FrozenSet[int], b: FrozenSet[int]) -> float:
    """Jaccard de dos conjuntos de tejas; 0.0 si ambos están vacíos."""
    if not a and not b:
        return 0.0
    comunes = len(a & b)
    return comunes / (len(a) + len(b) - comunes)


def metadatos_distintos(texto_a: str, texto_b: str) -> List[str]:
    """Claves del frontmatter cuyo valor difiere entre dos notas."""
    fa = _frontmatter(texto_a)
    fb = _frontmatter(texto_b)
    return sorted(k for k in set(fa) | set(fb) if str(fa.get(k)) != str(fb.get(k)))


def pares_de_copias(
    textos: Mapping[str, str],
    umbral: float = UMBRAL_CASI_COPIA,
    minimo_palabras: int = MINIMO_PALABRAS,
) -> List[Dict[str, object]]:
    """Pares `(a, b)` cuyo cuerpo es el mismo o casi, ordenados por ruta.

    `motivo` es `cuerpo_identico` (misma huella) o `casi_copia`: la razón de
    `difflib` entre las dos secuencias de palabras es `>= umbral`. Jaccard de
    tejas solo propone candidatos (`>= _PREFILTRO`): en una nota corta una
    palabra cambiada rompe `TEJA` tejas, y la copia de G-01 —dos palabras de
    68 distintas, la fase que el cuerpo repite— daba 0.855 en tejas y 0.97
    por palabras. Los candidatos salen de las tejas compartidas, no de todos
    los pares: el coste crece con las tejas, no con `n²`.
    """
    palabras = {rel: cuerpo_normalizado(t) for rel, t in textos.items()}
    huellas: Dict[str, List[str]] = defaultdict(list)
    for rel, pal in palabras.items():
        if pal:
            huellas[hashlib.sha256(" ".join(pal).encode("utf-8")).hexdigest()].append(rel)

    pares: Dict[Tuple[str, str], Optional[Dict[str, object]]] = {}
    for grupo in huellas.values():
        # Un grupo de n copias idénticas se publica como n-1 pares contra la
        # primera ruta, no como n² pares: lo que hay que decidir es cuál queda.
        grupo = sorted(grupo)
        for otra in grupo[1:]:
            pares[(grupo[0], otra)] = {"motivo": "cuerpo_identico", "similarity": 1.0}
        for i, x in enumerate(grupo):
            for y in grupo[i + 1:]:
                pares.setdefault((x, y), None)  # ya decidido: no se re-mide

    conjuntos = {rel: tejas(pal) for rel, pal in palabras.items()
                 if len(pal) >= minimo_palabras}
    por_teja: Dict[int, List[str]] = defaultdict(list)
    for rel, conjunto in conjuntos.items():
        for teja in conjunto:
            por_teja[teja].append(rel)
    candidatos = set()
    for rels in por_teja.values():
        if 1 < len(rels) <= _TEJA_COMUN:
            rels = sorted(rels)
            for i, a in enumerate(rels):
                for b in rels[i + 1:]:
                    candidatos.add((a, b))
    for a, b in candidatos:
        if (a, b) in pares:
            continue
        if parecido(conjuntos[a], conjuntos[b]) < _PREFILTRO:
            continue
        comparador = SequenceMatcher(None, palabras[a], palabras[b], autojunk=False)
        if comparador.real_quick_ratio() < umbral or comparador.quick_ratio() < umbral:
            continue
        valor = comparador.ratio()
        if valor >= umbral:
            pares[(a, b)] = {"motivo": "casi_copia", "similarity": round(valor, 3)}

    return [
        {"noteA": a, "noteB": b, **datos,
         "metadatos_distintos": metadatos_distintos(textos[a], textos[b])}
        for (a, b), datos in sorted(pares.items()) if datos is not None
    ]


def _hash64(texto: str) -> int:
    return int.from_bytes(hashlib.blake2b(texto.encode("utf-8"), digest_size=8).digest(), "big")


def _frontmatter(texto: str) -> Dict[str, object]:
    bloque, _ = separar_frontmatter(texto or "")
    if bloque is None:
        return {}
    datos, _ = cargar_bloque_tolerante(bloque)
    return datos if isinstance(datos, dict) else {}

