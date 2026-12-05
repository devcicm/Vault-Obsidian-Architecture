"""Motor del vocabulario de etiquetas del runtime (AP-39).

El registro, su bitácora y las decisiones de resolución pertenecen a Índices.
``vault_tags`` conserva la superficie de CLI y reexporta estas funciones para
quien ya las importaba por ahí (no-derogación), pero el criterio —normalizar,
resolver contra el registro canónico y anotar lo nuevo— vive aquí.

Hasta v41.28 el motor estaba en la tool: `vault_write` y `vault_onboard`
cruzaban a `vault_tags` para resolver o anotar vocabulario, y eso ataba la
escritura de dos contextos al adaptador de un tercero. El camino de escritura
del kernel ya hablaba con el dueño por el gancho declarado de `vault_io`.
"""

from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from ..kernel.enumeracion import es_nota_indexable, notas_en_disco
from ..kernel.entorno import leer as leer_entorno
from ..kernel.escritura import escribir_json_si_cambia
from ..kernel.frontmatter_parsing import campos_de_texto, parse_frontmatter_with_body
from ..kernel.fs import file_lock
from ..kernel.normalizacion import plegar_diacriticos_latinos
from ..kernel.registry import secciones_del_vault
from ..kernel.tiempo import instante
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


def tags_de_frontmatter(content: str) -> List[str]:
    """Tags del frontmatter, con el parser único del toolkit.

    La versión anterior vivía en la tool y leía la línea `tags:` a mano: solo
    entendía la forma inline (`tags: [a, b]`), así que las listas YAML en bloque
    (`tags:\n  - a`) le salían vacías. `vault_norms --audit` sí las veía, y el
    audit reportaba términos que el registro y el heal no podían tocar — dos
    lectores del mismo campo discrepando (AP-05, AP-57).
    """
    fm, _ = parse_frontmatter_with_body(content)
    crudos = (fm or {}).get("tags") or []
    if isinstance(crudos, str):
        crudos = [t.strip() for t in crudos.split(",")]
    if not isinstance(crudos, list):
        return []
    return [str(t).strip() for t in crudos if str(t).strip()]


def indice_canonico(repo: RepositorioIndices) -> Dict[str, str]:
    """{forma normalizada → tag canónico}, incluyendo la forma en singular."""
    indice: Dict[str, str] = {}
    for tag in etiquetas_canonicas(repo):
        norma = normalizar_etiqueta(tag)
        if not norma:
            continue
        indice.setdefault(norma, tag)
        indice.setdefault(singularizar_etiqueta(norma), tag)
    return indice


def resolver_etiqueta(
    repo: Optional[RepositorioIndices],
    raw: str,
    indice: Optional[Dict[str, str]] = None,
) -> Tuple[str, str]:
    """(tag resuelto, regla). regla ∈ canonical | normalized | singular | new.

    `repo` solo hace falta cuando no se pasa un `indice` ya calculado: así el
    camino de escritura construye el índice una vez por nota, no una por tag.
    """
    indice = indice_canonico(repo) if indice is None else indice
    norma = normalizar_etiqueta(raw)
    if not norma:
        return "", "empty"
    canonico = indice.get(norma)
    if canonico is not None:
        return canonico, ("canonical" if canonico == str(raw) else "normalized")
    canonico = indice.get(singularizar_etiqueta(norma))
    if canonico is not None:
        return canonico, "singular"
    # Término nuevo: se admite tal cual (normalizado), y quien llama lo anota.
    return norma, "new"


def anotar_etiquetas(
    repo: RepositorioIndices,
    terminos: List[Dict[str, Any]],
    agent: str = "",
    note: str = "",
) -> int:
    """Anota términos introducidos en la bitácora append-only. Devuelve cuántos.

    Append-only a propósito: la bitácora responde *quién introdujo esta palabra,
    cuándo y en qué nota*. Reescribirla la convierte en un índice más, y de
    índices que se regeneran ya hay uno (`tag-index.md`).
    """
    if not terminos:
        return 0
    repo.dir_vocabulario.mkdir(parents=True, exist_ok=True)
    ahora = instante()
    with file_lock(repo.bitacora_etiquetas):
        ledger = cargar_bitacora(repo)
        ledger.setdefault("entries", [])
        ya = {e["tag"] for e in ledger["entries"]}
        nuevos = 0
        for t in terminos:
            if t["tag"] in ya:
                continue
            ledger["entries"].append({
                "tag": t["tag"],
                "raw": t.get("raw", t["tag"]),
                "first_note": t.get("note", note),
                "introduced_by": t.get("agent", agent) or "unknown",
                "introduced_at": ahora,
                "rule": t.get("rule", "new"),
            })
            ya.add(t["tag"])
            nuevos += 1
        if nuevos:
            # El escritor del contexto es quien escribe; el criterio de «solo
            # si cambió» es del kernel (AP-37: una anotación sin trabajo nuevo
            # no reescribe la bitácora).
            escribir_json_si_cambia(
                repo.ctx.escritor.escribir_json, repo.bitacora_etiquetas, ledger
            )
    return nuevos


def aplicar_vocabulario(
    repo: RepositorioIndices,
    tags: List[str],
    note: str = "",
    agent: str = "",
) -> Tuple[List[str], List[Dict[str, Any]]]:
    """(tags resueltos, términos nuevos). No escribe nada.

    Anotar es responsabilidad de quien confirma la escritura, porque un tag
    registrado sobre una nota que al final no se escribió es memoria falsa.
    """
    indice = indice_canonico(repo)
    resueltos: List[str] = []
    introducidos: List[Dict[str, Any]] = []
    for crudo in tags or []:
        resuelto, regla = resolver_etiqueta(repo, crudo, indice)
        if not resuelto:
            continue
        if resuelto not in resueltos:
            resueltos.append(resuelto)
        if regla == "new":
            introducidos.append({
                "tag": resuelto,
                "raw": str(crudo),
                "note": note,
                "agent": agent,
                "rule": "new",
            })
    return resueltos, introducidos


def registrar_tags_de_nota(
    repo: RepositorioIndices,
    tags: List[str],
    nota: str,
    agente: str = "",
) -> Dict[str, Any]:
    """Canoniza los tags de una nota recién escrita y anota los nuevos.

    Se llama **después** de escribir, nunca antes: anotar primero dejaría en la
    bitácora palabras de escrituras que fallaron. Un fallo de la bitácora no
    tumba una escritura válida — devuelve `recorded: -1` y el audit de AP-39 lo
    recoge luego.
    """
    canonicos, nuevos = aplicar_vocabulario(repo, list(tags or []))
    if not nuevos:
        return {"tags": canonicos, "vocabulary_introduced": [], "recorded": 0}

    agente = agente or leer_entorno("VAULT_AGENT")
    for t in nuevos:
        t["note"] = nota
        t["agent"] = agente
    try:
        anotados = anotar_etiquetas(repo, nuevos)
    except OSError:  # silencio: default — el fallo se publica como -1
        anotados = -1
    return {
        "tags": canonicos,
        "vocabulary_introduced": [t["tag"] for t in nuevos],
        "recorded": anotados,
    }


def es_nota_de_vocabulario(repo: RepositorioIndices, path: Path) -> bool:
    """Criterio del contexto para el barrido de vocabulario.

    `index.md` es navegación generada y los dos índices de esta tool se
    regeneran enteros: escaneados, el segundo `rebuild` los listaba como notas
    sin tags y la cifra cambiaba sin cambiar el vault. Las secciones son las del
    vault —estándar y propias—, no solo las del estándar (AP-05).
    """
    ruta = Path(path).resolve()
    if ruta in (repo.indice_etiquetas.resolve(), repo.indice_topicos.resolve()):
        return False
    return es_nota_indexable(
        ruta, repo.raiz, secciones_del_vault(repo.raiz), incluir_indices=False
    )


def anotar_vocabulario_existente(
    repo: RepositorioIndices, dry_run: bool = False
) -> Dict[str, Any]:
    """Heal de AP-39: anota en la bitácora el vocabulario ya en uso.

    Un vault que existía antes de AP-39 tiene términos introducidos por sesiones
    que nadie registró. Retro-anotarlos no inventa historia: usa el `agent` y el
    `created` de la nota donde el término aparece por primera vez, y marca la
    regla como `backfill` para que no se confunda con lo registrado en vivo.
    """
    indice = indice_canonico(repo)
    vistos: Dict[str, Dict[str, Any]] = {}
    ilegibles: List[str] = []
    secciones = secciones_del_vault(repo.raiz)
    for md in sorted(notas_en_disco(repo.raiz, secciones, incluir_indices=False)):
        if not es_nota_de_vocabulario(repo, md):
            continue
        try:
            contenido = md.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            # AP-37: una nota que no se pudo leer no es una nota sin términos.
            # Se nombra en el sobre para que el heal no certifique un barrido
            # incompleto como completo.
            ilegibles.append(md.relative_to(repo.raiz).as_posix())
            continue
        rel = md.relative_to(repo.raiz).as_posix()
        agente = campos_de_texto(contenido).get("agent", "")
        agente = agente if isinstance(agente, str) else ""
        for crudo in tags_de_frontmatter(contenido):
            resuelto, regla = resolver_etiqueta(repo, crudo, indice)
            if regla != "new" or not resuelto or resuelto in vistos:
                continue
            vistos[resuelto] = {
                "tag": resuelto,
                "raw": crudo,
                "note": rel,
                "agent": agente,
                "rule": "backfill",
            }

    if dry_run:
        ya = {e["tag"] for e in cargar_bitacora(repo).get("entries", [])}
        pendientes = [t for t in sorted(vistos) if t not in ya]
        return {
            "ok": True,
            "dry_run": True,
            "would_record": len(pendientes),
            "tags": pendientes,
            "unreadable_notes": len(ilegibles),
        }

    anotados = anotar_etiquetas(repo, list(vistos.values()))
    return {
        "ok": True,
        "created": anotados,
        "updated": 0,
        "written": anotados,
        "recorded": anotados,
        "scanned_terms": len(vistos),
        "unreadable_notes": len(ilegibles),
        "path": repo.relativa(repo.bitacora_etiquetas),
    }
