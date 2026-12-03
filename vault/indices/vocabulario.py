"""Lectura estable del vocabulario de etiquetas del runtime (AP-39).

El registro y su bitácora pertenecen a Índices. Esta hoja sólo normaliza y lee
esos artefactos; ``vault_tags`` conserva las decisiones de CLI y las escrituras.
"""

from __future__ import annotations

import json
import re
import unicodedata
from typing import Any, Dict, List, Optional

from ..kernel.normalizacion import plegar_diacriticos_latinos
from .repositorio import RepositorioIndices

_TAG_SEPARADORES = re.compile(r"[\s_.:/\\\\]+")
#: Letras y dígitos de cualquier alfabeto. Hasta v40.34 era ``[^a-z0-9-]`` y una
#: etiqueta en japonés o cirílico salía vacía (``"日本語"`` → ``""``).
_TAG_INVALIDOS = re.compile(r"[^\w-]+")


def normalizar_etiqueta(raw: str) -> str:
    """Forma estable: minúsculas, sin acentos latinos y con guiones.

    NFKC primero para que ``"ﬁle"`` sea ``"file"`` y ``"Ｍi"`` sea ``"mi"`` (antes
    salían ``"le"`` e ``"i"``); los diacríticos se pliegan solo sobre base latina,
    así ``"Straße"`` → ``"strasse"`` sin convertir ``"ブログ"`` en ``"フロク"``.
    """
    texto = unicodedata.normalize("NFKC", str(raw or "")).casefold().strip()
    texto = plegar_diacriticos_latinos(texto)
    texto = _TAG_SEPARADORES.sub("-", texto)
    texto = _TAG_INVALIDOS.sub("-", texto)
    return re.sub(r"-{2,}", "-", texto).strip("-")


def singularizar_etiqueta(tag: str) -> str:
    """Plural inequívoco inglés/castellano a singular."""
    if len(tag) > 4 and tag.endswith("es") and not tag.endswith(("ses", "ees")):
        return tag[:-2]
    if len(tag) > 3 and tag.endswith("s") and not tag.endswith(("ss", "us", "is")):
        return tag[:-1]
    return tag


def etiquetas_canonicas(repo: RepositorioIndices) -> List[str]:
    """Tags canónicos, admitiendo el formato de registro histórico."""
    try:
        registro = json.loads(repo.registro_etiquetas.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    canonicos = registro.get("canonical_tags")
    if isinstance(canonicos, dict):
        planos: List[str] = []
        for valores in canonicos.values():
            if isinstance(valores, list):
                planos.extend(str(v) for v in valores)
        return planos
    legacy = registro.get("tags")
    return sorted(legacy) if isinstance(legacy, dict) else []


#: ADR-0020: faceta del tópico en ``canonical_tags``. ``domain`` es su nombre
#: histórico (los vaults sembrados antes la llaman así) y se sigue leyendo.
FACETAS_DE_TOPICO = ("topic", "domain")


def topicos_canonicos(repo: RepositorioIndices) -> List[str]:
    """Vocabulario de tópicos del vault: las facetas ``topic`` y ``domain``."""
    try:
        registro = json.loads(repo.registro_etiquetas.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):  # silencio: default
        # Registro ausente o ilegible = vocabulario vacío: todo tópico se avisa
        # como nuevo, que es lo que el sobre dice; el rebuild nombra el fallo.
        return []
    canonicos = registro.get("canonical_tags") if isinstance(registro, dict) else None
    if not isinstance(canonicos, dict):
        return []
    vistos: Dict[str, None] = {}
    for faceta in FACETAS_DE_TOPICO:
        valores = canonicos.get(faceta)
        if isinstance(valores, list):
            for v in valores:
                forma = normalizar_etiqueta(str(v))
                if forma:
                    vistos.setdefault(forma, None)
    return list(vistos)


def normalizar_topicos(valores: Any) -> List[str]:
    """Tópicos declarados → lista normalizada, sin vacíos ni repetidos.

    Acepta una cadena (``"a, b"``) o una lista, como ``tags``. La forma es la de
    las etiquetas: un tópico y su tag del mismo nombre son la misma palabra.
    """
    if valores is None:
        return []
    crudos = [valores] if isinstance(valores, str) else list(valores) if isinstance(valores, (list, tuple)) else [valores]
    vistos: Dict[str, None] = {}
    for crudo in crudos:
        for parte in str(crudo).split(","):
            forma = normalizar_etiqueta(parte)
            if forma:
                vistos.setdefault(forma, None)
    return list(vistos)


def revisar_topicos(topicos: List[str], canonicos: List[str]) -> Optional[str]:
    """Aviso para los tópicos fuera del vocabulario, o ``None`` si no hay.

    No rechaza (misma razón que AP-39: rechazar empuja a omitir el campo); dice
    cuáles son nuevos y, si hay uno parecido en el vocabulario, cuál.
    """
    import difflib

    conocidos = set(canonicos)
    nuevos = [t for t in topicos if t not in conocidos]
    if not nuevos:
        return None
    partes = []
    for t in nuevos:
        parecido = difflib.get_close_matches(t, canonicos, n=1, cutoff=0.75)
        partes.append(f"{t} (¿{parecido[0]}?)" if parecido else t)
    vocabulario = (f"{len(canonicos)} tópico(s) en el vocabulario" if canonicos
                   else "el vocabulario de tópicos está vacío")
    return (f"tópico(s) fuera del vocabulario: {', '.join(partes)}; se escribieron igual "
            f"({vocabulario}; faceta `topic` de canonical_tags en 00_System/tag-registry.json)")


def cargar_bitacora(repo: RepositorioIndices) -> Dict[str, Any]:
    """Bitácora AP-39; ausente o ilegible equivale a una vacía."""
    try:
        datos = json.loads(repo.bitacora_etiquetas.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {"version": "v1.0", "entries": []}
    return datos if isinstance(datos, dict) else {"version": "v1.0", "entries": []}
