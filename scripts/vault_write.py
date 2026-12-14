#!/usr/bin/env python3

"""

Vault Write Tool — Core writing tool for Obsidian vault



Creates or updates any note with correct YAML frontmatter.

Implements versioning: copies previous version to .history/ before overwriting.

Updates search-index.json automatically.



Usage:

    python vault_write.py --folder "01_Projects/ans" --title "Status" --content "# Status\n\n..."

    python vault_write.py --adr --folder "03_Decisions" --title "Serializar escrituras" --tags "architecture,backend" --content @file:adr.md

"""

import argparse

import difflib

import json


import re


import sys

import unicodedata

import vault_contrato_nota
import vault_fundamentals_catalog
from vault_errors import (emit_error, emit_fallo, fuera_de_sesion, mensaje_de,
                          proyecto_registrado, wrap_main)

from vault_io import (
    is_snapshot_path,  # dueño único de qué es una instantánea (AP-57)
    NotaInmutableError,  # el veto del dueño de la escritura
    DecisionCerradaInvalidaError,  # AP-07/AP-64 en el dueño de la escritura
    PoliticaInvalidaError,  # AP-70: política corrupta en el dueño de la escritura
    FrontmatterIlegible,  # AP-46: frontmatter no parseable en el dueño de la escritura
    _rechazar_raiz_insegura,  # AP-36: antes del mkdir de la carpeta destino
    write_report,
    atomic_write_text,
    escrituras_en_lote,  # ESC-4: una cascada por escritura, no tres
    atomic_write_json,
    atomic_update_json,
    assert_within_vault,
    normalize_stem,
    file_lock,
    guarda_secretos,  # dueño único del escaneo de secretos (AP-57)
    guardar_version_actual,  # dueño único de versionar antes de sobrescribir
    owner_por_defecto,  # ADR-0007: dueño de una Session sin owner declarado
)
from vault_encoding import (
    sanitize_content,
    normalize_to_nfc,
    sanitize_filename,
    detect_issues,
)
from vault_regex import (
    RE_WIKILINK,
    RE_WIKILINK_CON_ALIAS,
    detect_bracket_anomalies,
    detect_path_anchored,
    fix_nested_brackets,
    fix_whitespace_in_links,
    WIKILINK_MAX_LEN,
)
from vault_lib import (
    indice_de_destinos,          # dueño único de qué resuelve (AP-57)
    indice_de_nombres,
    ruta_necesaria,              # dueño único de AP-21 precisado (AP-57)
    inventario_de_nombres,
    resolver_destino_wikilink,   # dueño único de cómo se resuelve (AP-57)
    read_frontmatter,
    separar_frontmatter,
    slug_acotado,                # dueño único del slug y su límite (CN-01, BUG-040)
    utcnow,
    strip_code_blocks,
    Config,
    parse_frontmatter_with_body,
    canonical_utc,
)
from vault_norms_catalog import (
    VINETA_VACIA,
    compute_norm_refs,
    vinetas_de_lista,
    normalize_status,
    STATUS_VOCAB,
    STATUS_TRANSITIONS,
)
from vault_registry import motivo_de_destino_invalido

import uuid

from pathlib import Path

from typing import Any, Dict, List, Optional


sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from vault.kernel.safety import scan_poison  # noqa: E402

# La configuración se lee del registro único, no con un default por punto
# de uso. Ver `vault_entorno.py`.
from vault_entorno import agente_por_defecto, leer as _env
from vault_change_log import vault_change_log_add

from vault.autoria.repositorio import RepositorioAutoria  # noqa: E402
from vault.autoria.ronda import es_round_id, round_id_activo  # noqa: E402
from vault.kernel import construir  # noqa: E402
from vault.kernel.contenido import (  # noqa: E402
    CARPETA_DECISIONES,
    con_titulo,
    lineas_reales,
    meta_adr,
    palabras_reales,
    pista_de_intereses,
    plantilla_adr,
    problemas_de_intereses,
    secciones_adr_faltantes,
    siguiente_numero_adr,
)
from vault.kernel.errores import completar_envelope  # noqa: E402
from vault.kernel.frontmatter_escritura import (  # noqa: E402
    Frontmatter,
    conservar_nota_generada,
)
from vault.kernel.indices_structural import describir_reserva, es_nombre_reservado  # noqa: E402
from vault.kernel.redaccion import FORMAS_DE_DOCUMENTO, evaluar_forma  # noqa: E402
from vault.kernel.normativa.relaciones import como_enlace  # noqa: E402

_RE_VAULT_WRITE_2 = re.compile('^#\\s+(.+)$', re.MULTILINE)


def _raiz() -> Path:
    """La raiz del vault, resuelta al usarse."""
    return _repo().raiz


def _repo(root=None) -> RepositorioAutoria:
    """Resuelve el vault al usarse, no al importarse (AP-49)."""
    return RepositorioAutoria(construir(root))


def _history_dir() -> Path:
    return _repo().dir_historial


def _index_file() -> Path:
    return _repo().indice_busqueda


def _tag_registry() -> Path:
    return _repo().registro_etiquetas


def _check_content_gate(content: str, folder: str) -> bool:
    """AP-45: la puerta que impide la nota que existe para llenar la sección.

    Return True if content passes the strict content gate. 00_System is exempt.

    The gate requires:
    - ≥ 3 real lines (excluding blank, TODO-only, lone-dashes, lone-headings)
    - ≥ 10 real words across those lines (reject lorem-ipsum stubs and 1-word lines)
    - No line longer than 800 chars (reject minified blobs that hide emptiness)
    - Bracket balance: opens == closes for [[...]] (AP-24 prevention)
    - No empty [[]] wiki-links (AP-22 prevention, mild)

    Previous version (3 real lines) allowed trivial notes like:
        "ok
        test
        done"
    which produce orphan/empty notes that pollute the search index.
    """
    if folder.startswith("00_System"):
        return True
    # AP-45: sin líneas ni palabras reales la nota no llega a escribirse. The
    # rule has one owner, shared with the depth measure of the audit
    # (`vault.kernel.contenido`, nota-escalonada): same lines, same words.
    real_lines = lineas_reales(content)
    if len(real_lines) < 3:
        return False
    words = palabras_reales(content)
    if len(words) < 10:
        return False
    # Reject minified blobs
    if any(len(l) > 800 for l in real_lines):
        return False
    # AP-21 prevention: reject [[folder/note]] unless the folder is what
    # fixes the identity (`ruta_necesaria`).
    if _rutas_sin_necesidad(content, folder):
        return False

    # AP-24 prevention: detect bracket anomalies (nested, mixed, etc)
    anomalies = detect_bracket_anomalies(content)
    if anomalies:
        # Try auto-fix first
        fixed_content = fix_nested_brackets(content)
        fixed_content = fix_whitespace_in_links(fixed_content)
        # Check again after auto-fix
        remaining = detect_bracket_anomalies(fixed_content)
        # Filter out empty links (handled separately)
        remaining_non_empty = [r for r in remaining if r["type"] != "empty"]
        if remaining_non_empty:
            return False

    # AP-22 prevention (soft): reject notes with empty [[]] wiki-links.
    # These pass the strict gate otherwise but pollute the search index with
    # literal `[[]]` as text. Allow them only in spec/example documentation
    # where they're meaningful; for regular notes, reject.
    if folder.startswith("00_System"):
        return True
    clean = strip_code_blocks(content)
    if re.search(r"\[\[\s*\]\]", clean):
        return False
    return True


def _content_gate_reason(content: str, folder: str) -> Optional[str]:
    """Return human-readable reason why content failed the gate, or None if it passes."""
    if folder.startswith("00_System"):
        return None
    real_lines = lineas_reales(content)  # one owner with the gate (AP-57)
    if len(real_lines) < 3:
        return f"only {len(real_lines)} real line(s) (need ≥3)"
    words: List[str] = palabras_reales(content)
    if len(words) < 10:
        return f"only {len(words)} real word(s) (need ≥10)"
    if any(len(l) > 800 for l in real_lines):
        return "line longer than 800 chars (minified blob?)"

    # AP-21: path-anchored wiki-links check
    path_anchored = _rutas_sin_necesidad(content, folder)
    if path_anchored:
        return f"AP-21: path-anchored wiki-links detected: {path_anchored}. Use [[note-name]]; a folder is only allowed when the name alone is ambiguous."

    # AP-24 / AP-22 reasons — checked AFTER basic quality gates
    # First try auto-fix
    fixed_content = fix_nested_brackets(content)
    fixed_content = fix_whitespace_in_links(fixed_content)

    # Check for remaining anomalies
    anomalies = detect_bracket_anomalies(fixed_content)
    if anomalies:
        non_empty_anomalies = [a for a in anomalies if a["type"] != "empty"]

        if non_empty_anomalies:
            examples = [a["example"] for a in non_empty_anomalies[:3]]
            return f"AP-24: bracket anomalies detected: {examples}. These will be auto-fixed on save."

    # Check empty links
    clean = strip_code_blocks(content)
    if re.search(r"\[\[\s*\]\]", clean):
        n = len(re.findall(r"\[\[\s*\]\]", clean))
        return (
            f"AP-22: {n} empty `[[]]` wiki-link(s). "
            "Empty wiki-links pollute the search index — remove them or replace with real targets."
        )
    return None


# Configuration


def _tag_suggestions(new_tags: List[str]) -> List[Dict[str, Any]]:
    """Return canonical similar tags for any new_tags not yet in registry. Non-blocking."""

    if not _tag_registry().exists():
        return []

    # AP-39 — leía `registry["tags"]`, una clave que el registro no tiene desde
    # que las facetas viven en `canonical_tags`. La sugerencia llevaba versiones
    # sin dispararse nunca, y por eso inventar un tag no costaba nada.
    canonical: set = set(_repo().etiquetas_canonicas())

    suggestions = []

    for tag in new_tags:
        if tag in canonical:
            continue

        for candidate in canonical:
            # simple similarity: exact prefix/substring

            a, b = tag.lower(), candidate.lower()

            if a == b:
                continue

            if a in b or b in a:
                score = 0.85

            else:
                common_prefix = sum(1 for x, y in zip(a, b) if x == y)

                if common_prefix >= 3:
                    score = 0.6 + (common_prefix / max(len(a), len(b))) * 0.2

                else:
                    score = sum(1 for x, y in zip(a, b) if x == y) / max(len(a), len(b))

            if score >= 0.6:
                suggestions.append(
                    {
                        "new_tag": tag,
                        "similar_canonical": candidate,
                        "score": round(score, 2),
                    }
                )

    return sorted(suggestions, key=lambda x: -x["score"])[:10]


def slugify(title: str) -> str:
    """CN-01: el filename en kebab-case, derivado del título y no recibido.

    Aquí se cumple CN-01 entera: si esto no normaliza, nada lo corrige. Desde
    v41.2 `vault_audit` mide los nombres ya escritos con este mismo criterio,
    pero solo informa, sin peso; por eso el enforcement de CN-01 sigue `guard`.

    Delega en el dueño canónico, `slugify_strict` (v40.35). Hasta v40.34 este
    módulo derivaba su propio slug con `sanitize_filename(...).lower()`, que
    conserva acentos, `—`, paréntesis y puntos: «Mapa de Código — ANS (v2)»
    daba `mapa-de-código-—-ans-(v2)` aquí y `mapa-de-codigo-ans-v2` en el resto
    del toolkit — dos identidades para una nota (AP-57). Las notas escritas con
    el slug viejo las sigue encontrando `_nota_heredada`, para no duplicarlas.

    Un título sin un solo carácter de palabra (`!!!`) deja vacío el slug
    estricto; entonces se usa el viejo, que es el nombre que esa nota tendría
    ya, en vez de inventar uno.
    """
    slug = slug_acotado(title, "nota")
    return slug or _slug_heredado(title)


def _slug_heredado(title: str) -> str:
    """superseded_by: slugify (v40.35) — solo para encontrar notas ya escritas.

    Es el slug que `vault_write` usó hasta v40.34. Se conserva su contrato
    (`sanitize_filename` + minúsculas) porque las notas que produjo siguen en
    los vaults de los consumidores, y actualizar una no puede duplicarla.
    """
    return sanitize_filename(title, max_length=200).lower()


def _nota_heredada(vault_path: Path, titulo: Optional[str] = None) -> Path:
    """CN-01: la nota ya escrita con otro nombre para el mismo título.

    Dos generaciones de nombres heredados, en este orden:

    1. El mismo nombre con otras mayúsculas — antes de que el slug fuera a
       minúsculas. En un sistema de ficheros sensible a mayúsculas la primera
       actualización tras el cambio crearía un duplicado (AP-02); y en Windows,
       donde `exists()` sí la encuentra, la escritura atómica la renombraba a
       minúsculas — medido, no supuesto: el test de esta función lo destapó.
    2. El nombre del slug anterior a v40.35 (`_slug_heredado`), con acentos y
       puntuación, si se pasa el título.

    Si alguno existe, es la misma nota: se actualiza ella, con su nombre y su
    identidad. El nombre nuevo solo se estrena cuando no hay ninguna.
    """
    carpeta = vault_path.parent
    if not carpeta.is_dir():
        return vault_path
    buscados = [vault_path.name.lower()]
    if titulo is not None:
        buscados.append(f"{_slug_heredado(titulo)}.md".lower())
    existentes: dict = {}
    for candidato in sorted(carpeta.iterdir()):
        if candidato.is_file():
            existentes.setdefault(candidato.name.lower(), candidato)
    for nombre in buscados:
        if nombre in existentes:
            return existentes[nombre]
    return vault_path


def _aviso_de_indice_de_dominio(vault_path: Path) -> str:
    """El aviso de que esta nota es de dominio y no quedó en su índice.

    F-4: los índices de dominio (`.requirements-index.json` y compañía) los
    registra su dueño (`vault_requirement_save`, `vault_bug_save`, …), no el
    camino genérico de `vault_write`. Registrarla aquí sería una segunda copia
    del correlativo y del formato del índice; avisar es lo que corresponde:
    el consumidor sabe que el índice no la tiene.
    """
    dominios = sorted(q.name for q in vault_path.parent.glob(".*-index.json"))
    if not dominios:
        return ""
    return (
        "La nota vive en una carpeta con índices de dominio "
        f"({', '.join(dominios)}) que solo actualiza el dueño del dominio "
        "(el `*_save` correspondiente); escrita por la vía genérica, no "
        "quedará registrada en ellos."
    )


def _titulo_sin_nombre(titulo: str) -> Optional[str]:
    """CN-01: por qué este título no puede nombrar una nota visible, o None.

    Medido como consumidor el 2026-10-10: «..» daba `...md`, que Obsidian oculta
    por empezar en punto; «   » y «-» caían a `untitled.md`, un nombre que nadie
    eligió y que comparten todos los títulos sin letras; «a⏎b» metía el salto
    de línea en `title:`. `!!!` conserva el nombre heredado que documenta
    `slugify`: lo que se rechaza es el nombre oculto o inventado, no el raro.
    """
    if not titulo.strip():
        return "el título está vacío"
    if any(unicodedata.category(c) == "Cc" for c in titulo):
        return "el título contiene caracteres de control (salto de línea, tabulador…)"
    slug = slugify(titulo)
    if slug.startswith("."):
        return f"produce '{slug}.md', que Obsidian oculta por empezar en punto"
    if slug == "untitled" and _forma_de_titulo(titulo) != "untitled":
        return "no contiene ningún carácter que pueda nombrar la nota"
    return None


def _forma_de_titulo(titulo: str) -> str:
    """Lo que no cambia de nota: mayúsculas, espacios repetidos y forma Unicode."""
    return " ".join(unicodedata.normalize("NFC", titulo).split()).casefold()


def _titulo_en_conflicto(vault_path: Path, titulo: str) -> Optional[str]:
    """AP-02: el título de la nota que ya ocupa `vault_path`, si es OTRO.

    None si no hay nota, si su frontmatter no declara `title` (una nota ajena
    o heredada: no hay con qué comparar y se conserva el comportamiento de
    actualizarla) o si el título es el mismo salvo `_forma_de_titulo`.
    """
    if not vault_path.is_file():
        return None
    try:
        previo, _ = parse_frontmatter_with_body(vault_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError):
        return None
    actual = (previo or {}).get("title")
    if not isinstance(actual, str) or not actual.strip():
        return None
    if _forma_de_titulo(actual) == _forma_de_titulo(titulo):
        return None
    return actual


def _check_bracket_balance(content: str) -> Optional[str]:
    """AP-22 y AP-24: wiki-links vacíos y corchetes desbalanceados.

    AP-22 nombra el `[[]]` vacío y AP-24 los corchetes rotos. Hasta v41.2 este
    docstring los llamaba variantes de AP-14; no lo son: AP-14 es un destino
    escrito que no resuelve, y aquí no hay destino. La parte de AP-14 en
    escritura es el aviso `ghost_links` (SP-02), en `_collect_ghost_links`.
    """
    clean = strip_code_blocks(content)
    opens = len(re.findall(r"\[\[", clean))

    closes = len(re.findall(r"\]\]", clean))

    if opens != closes:
        return f"AP-22: corchetes desbalanceados — {opens} '[[' vs {closes} ']]'"

    empty = re.findall(r"\[\[\s*\]\]", clean)

    if empty:
        return f"AP-22: wiki-links vacios detectados: {empty[:3]}"

    return None


def _inventario():
    """Adaptador: el recorrido vive en `vault_lib.inventario_de_nombres`."""
    return inventario_de_nombres(_raiz(), is_snapshot_path)


def _rutas_sin_necesidad(content: str, folder: str) -> List[str]:
    """AP-21: enlaces con carpeta que **no** fijan una identidad.

    `detect_path_anchored` encuentra los candidatos sin leer el vault; solo si
    hay alguno se construye el índice, y `ruta_necesaria` —el dueño del
    criterio— decide cuáles sobran o no resuelven. Una ruta que desambigua dos
    notas del mismo nombre es lo que Obsidian escribe, y se acepta.
    """
    if not detect_path_anchored(content):
        return []
    limpio = re.sub(r"`[^`\n]+`", "", strip_code_blocks(content))
    enlaces = [
        e for e in RE_WIKILINK_CON_ALIAS.findall(limpio)
        if "/" in e[0] or "\\" in e[0]
    ]
    if not enlaces:
        return []
    relativas, alias_por_ruta = _inventario()
    indice = indice_de_nombres(relativas, alias_por_ruta)
    desde = Path(folder) / "_.md"
    return [
        f"[[{destino}]]" for destino, _ in enlaces
        if not ruta_necesaria(destino, desde, indice)
    ]


def _collect_ghost_links(wiki_links: List[str], desde: Optional[Path] = None) -> List[str]:
    """SP-02 y AP-14: enlaces cuyo destino no existe todavía en el vault.

    SP-02 pide verificar antes de linkar. Esto lo hace por el agente en el
    momento de escribir —no bloquea, avisa— y `vault_graph` y `vault_audit` lo
    vuelven a medir después sobre el vault entero.

    **Es la validación que ocurre al nacer la nota**, y hasta v40.14 medía con
    su propio criterio en los cuatro sitios donde hay un dueño canónico
    (AP-57), con los dos sentidos del error a la vez:

    - Resolvía por **basename**, así que `[[containers/ct105]]` pasaba si
      existía cualquier `ct105.md` en cualquier carpeta. Falso negativo: el
      enlace nace roto y la validación lo bendice — el peor sentido, porque
      sale verde.
    - Trataba `.history` como única instantánea, así que las notas de
      `vault-backups/` y `.trash/` contaban como destinos válidos. Un enlace a
      algo que solo existe en una copia congelada pasaba igual.
    - **No miraba `aliases:`**, que es la mitad de cómo Obsidian resuelve. Un
      `[[Change Log]]` con ese alias declarado se avisaba como fantasma. Falso
      positivo: ruido, y un aviso con ruido se ignora — que es como un vault
      llega a 221 enlaces muertos con la validación puesta.

    Los dos errores se sostienen mutuamente: el ruido enseña a ignorar el aviso
    justo cuando el aviso deja escapar lo que importa.

    ESC-3 (auditoría del 2026-12-03): sin enlaces no hay nada que resolver, y
    el inventario recorre y parsea el vault entero. Se corta antes.
    """
    if not wiki_links:
        return []
    relativas, alias_por_ruta = _inventario()
    alias = [a for lista in alias_por_ruta.values() for a in lista]
    destinos = indice_de_destinos(relativas, alias)

    # AP-14 y SP-02: el destino que no resuelve se avisa al escribir.
    ghost = []
    for link in wiki_links:
        objetivo = resolver_destino_wikilink(link, desde)
        if objetivo and objetivo not in destinos:
            ghost.append(link)

    return ghost


#: Campos que decide el write path y no quien llama. `--meta` los sobrescribía
#: en silencio (medido el 2026-10-04): `{"id":"fijo","createdAt":"ayer"}` dejaba
#: en disco una nota con otra identidad que la que la tool devolvía en `id`, y
#: un timestamp que no es ISO 8601. La identidad no puede ser ambigua (CN-01) y
#: las fechas salen del reloj, no del agente (AP-13).
CAMPOS_DEL_WRITE_PATH: Dict[str, str] = {
    "title": "usa --title",
    "id": "es la identidad de la nota: la acuña vault_write o la conserva al actualizar (CN-01)",
    "createdAt": "sale del reloj al crear, no de quien llama (AP-13)",
    "updatedAt": "sale del reloj en cada escritura (AP-13)",
    "tags": "usa --tags",
    "norm_refs": "se derivan de las normas que aplica la escritura",
    "status_note": "lo deriva la normalización de status (AP-38)",
}

#: Campos con significado que `--meta` sí puede fijar, y por eso los que una
#: errata suele imitar.
CAMPOS_DE_META = ("type", "status", "cia_integrity", "cia_availability",
                  "cia_sensitivity", "agent", "document_shape")


def problemas_de_meta(meta: Any, folder: str = "", raiz: Optional[Path] = None) -> List[str]:
    """Lo que `--meta` no puede decir, antes de escribir nada.

    `--meta` es la puerta abierta del frontmatter: el vocabulario de claves es
    abierto a propósito (propiedades propias de quien usa el vault), así que
    aquí no se rechaza lo desconocido sino lo que se hace pasar por conocido:
    un campo del write path, una errata de un campo con significado
    (`statsu`, `tag`, `Status`) o un valor fuera del vocabulario que el
    registro ya declara. Antes todo ello pasaba con `ok: true`.
    """
    if meta is None:
        return []
    if not isinstance(meta, dict):
        return [f"--meta tiene que ser un objeto JSON; llegó {type(meta).__name__}"]

    conocidos = {c.lower(): c for c in (*CAMPOS_DEL_WRITE_PATH, *CAMPOS_DE_META)}
    problemas: List[str] = []
    for clave in meta:
        canon = conocidos.get(clave.lower())
        if meta[clave] is None and canon in ("type", "status", "agent"):
            problemas.append(
                f"`{clave}` no se puede quitar: lo decide el write path; "
                "--meta con null solo quita propiedades propias"
            )
            continue
        if canon in CAMPOS_DEL_WRITE_PATH:
            problemas.append(
                f"`{clave}` no se fija por --meta: {CAMPOS_DEL_WRITE_PATH[canon]}"
            )
        elif canon and canon != clave:
            problemas.append(f"`{clave}` no es un campo; el campo es `{canon}`")
        elif canon is None:
            parecido = difflib.get_close_matches(clave.lower(), list(conocidos), n=1, cutoff=0.8)
            if parecido:
                problemas.append(
                    f"`{clave}` parece una errata de `{conocidos[parecido[0]]}`; "
                    "corrígela o usa un nombre que no se confunda con un campo del estándar"
                )

    if "status" in meta:
        if not isinstance(meta["status"], str) or normalize_status(meta["status"])[0] is None:
            problemas.append(
                f"status {meta['status']!r} no pertenece al vocabulario canónico "
                f"(CN-03); usa uno de {sorted(STATUS_VOCAB)}"
            )

    if meta.get("document_shape") is not None:
        if not isinstance(meta["document_shape"], str) or meta["document_shape"].strip().lower() not in FORMAS_DE_DOCUMENTO:
            problemas.append(
                f"document_shape {meta['document_shape']!r} no pertenece a las formas "
                f"documentales canónicas; usa una de {list(FORMAS_DE_DOCUMENTO)}"
            )

    from vault_fundamentals_catalog import cia_valores

    for campo in ("cia_integrity", "cia_availability", "cia_sensitivity"):
        if meta.get(campo) is not None and meta[campo] not in cia_valores(campo):
            problemas.append(
                f"{campo} {meta[campo]!r} fuera de {sorted(cia_valores(campo))}"
            )

    if meta.get("origin") is not None:
        from vault.kernel.registry import ORIGENES_DE_NOTA

        if not isinstance(meta["origin"], str) or meta["origin"].strip() not in ORIGENES_DE_NOTA:
            problemas.append(
                f"origin {meta['origin']!r} fuera del vocabulario de ADR-0007; "
                f"usa uno de {list(ORIGENES_DE_NOTA)}"
            )

    for campo in ("type", "agent"):
        if campo in meta and (not isinstance(meta[campo], str) or not meta[campo].strip()):
            problemas.append(f"{campo} tiene que ser texto no vacío")

    if isinstance(meta.get("type"), str) and folder:
        from vault_registry import type_misfiled_in

        try:
            destino = type_misfiled_in(folder, meta["type"], raiz)
        except ValueError:
            # `secciones.json` ilegible: el control del destino lo reporta como
            # DATA_FILE_CORRUPT; decidir aquí sin leerlo sería adivinar.
            destino = []
        if destino:
            problemas.append(
                f"type {meta['type']!r} pertenece a {', '.join(destino)}, no a "
                f"{folder.split('/')[0]} (CN-02): escribe la nota allí o deja que el "
                "tipo se derive de la carpeta"
            )

    # ISO/IEC/IEEE 42010: `concerns:`/`viewpoint:` of a decision are optional,
    # but a value outside their registry would become a private vocabulary.
    if folder.replace("\\", "/").split("/", 1)[0] == CARPETA_DECISIONES:
        problemas.extend(problemas_de_intereses(meta))

    # D-07: el patrón es del contrato de nota; un `round_id` que no lo cumple
    # no enlazaría la nota con ninguna ronda y nadie lo notaría.
    if "round_id" in meta and not es_round_id(meta["round_id"]):
        problemas.append(
            f"round_id {meta['round_id']!r} no tiene la forma r<AAAAMMDD>-<6 hex>; "
            "lo acuña vault_ronda --abrir y vault_write lo estampa solo"
        )
    return problemas


def generate_frontmatter(
    title: str,
    tags: Optional[List[str]] = None,
    meta: Optional[Dict[str, Any]] = None,
    existing_id: Optional[str] = None,
    existing_created: Optional[str] = None,
    norm_refs: Optional[List[str]] = None,
    folder: str = "",
    raiz: Optional[Path] = None,
) -> str:
    """El único autor del frontmatter — AP-46, AP-12, AP-13 y CN-02 a la vez.

    AP-46 dice que veintiséis tools montan el bloque concatenando líneas; esta
    función es la que no hay que duplicar. De ahí cuelgan las otras tres:
    AP-12 —el mismo juego de campos para todas las notas del mismo tipo— se
    cumple porque el bloque se arma en un solo sitio; AP-13 —timestamps ISO
    8601 completos— porque las fechas salen de `utcnow()` y no de quien llame;
    y CN-02 porque `type` se deriva de la carpeta con `tipo_por_carpeta()`, que
    es lo que ancla la nota a su sección canónica.

    Generate YAML frontmatter with v37-compliant metadata (type + status + CIA
    + agent + norm_refs).
    """

    meta = dict(meta or {})

    pisados = sorted(set(meta) & set(CAMPOS_DEL_WRITE_PATH))
    if pisados:
        raise ValueError(
            f"meta no puede fijar {pisados}: los decide el write path (CN-01, AP-13)"
        )

    # AP-38 — normalizar antes de escribir, no auditar después.
    #
    # CN-03 audita `status` contra `STATUS_VOCAB` desde v38, y aun así en el
    # parque real hay 54 valores distintos de los que solo el 6% es canónico.
    # El motivo es estructural: `status` llegaba aquí dentro de `meta` y salía
    # tal cual por el bucle genérico del final, sin pasar por ningún control, y
    # el audit que lo habría detectado no lo ejecuta nadie. Se corrige en el
    # único punto por el que pasa toda escritura.
    status_note = None
    if "status" in meta:
        canonico, status_note, _regla = normalize_status(meta["status"])
        if canonico is None:
            raise ValueError(
                f"status {meta['status']!r} no pertenece al vocabulario canónico "
                f"(CN-03) ni se puede derivar de él. Usa uno de "
                f"{sorted(STATUS_VOCAB)} — inventar un estado lo propaga a cada "
                f"nota que lo copie."
            )
        meta["status"] = canonico

    # AP-46: aquí se deciden los campos y su orden; el bloque y su escapado
    # los escribe el dueño del núcleo.
    fm = Frontmatter()

    # AP-56, la mitad preventiva. `yaml_scalar` cita solo si hace falta, y el
    # criterio de "hace falta" es que el parser real no devuelva el mismo texto
    # (AP-44). Sin esto, un título con `: ` dejaba la nota **entera** sin
    # frontmatter para el consumidor: el bloque se ve al abrir el fichero, y
    # por eso nadie lo revisa. Lo que ya está escrito así se repara con
    # `vault_frontmatter_heal`; aquí solo se impide que vuelva a nacer.
    fm.set("title", title, texto=True)

    fm.set("id", existing_id or str(uuid.uuid4()))

    fm.set("createdAt", existing_created or utcnow())

    fm.set("updatedAt", utcnow())

    if tags:
        fm.set("tags", tags)

    # v37: type auto-deduced from folder if not provided in meta.
    # v41.2 (deuda #16): el `type` de `meta` sale en este mismo hueco. Antes
    # caía en el bucle genérico del final, detrás de `agent`, y el mismo campo
    # tenía dos posiciones según por dónde llegara.
    if "type" in meta:
        valor = meta.pop("type")
        fm.set("type", valor, texto=isinstance(valor, str))
    elif folder:
        deduced = tipo_por_carpeta(folder, raiz)
        if deduced:
            fm.set("type", deduced)

    # v37: status defaults to draft if not provided in meta.
    # v39: se emite siempre en esta posición — antes, un `status` que venía en
    # `meta` salía por el bucle genérico del final y quedaba detrás del CIA y de
    # `agent`. El campo era el mismo pero el orden no, y un formato que depende
    # de por dónde entró el dato no es un formato.
    fm.set("status", str(meta.pop("status", vault_contrato_nota.POR_DEFECTO["status"])), texto=True)

    # Lo que el valor original arrastraba y no era estado (progreso, versión en
    # que se resolvió, fecha) se conserva aquí en vez de perderse al normalizar.
    if status_note:
        fm.set("status_note", str(status_note), texto=True)

    if norm_refs:
        fm.set("norm_refs", norm_refs)

    # v27 CIA schema — defaults overridable via meta.
    # AP-57: los valores por defecto los declaran `CIA_TRIAD` y `POR_DEFECTO`;
    # hasta v40.36 aquí iban como literales, una segunda copia que coincidía
    # con `vault_frontmatter_completar` solo mientras nadie tocara el registro.
    # El orden del bloque es el de siempre (AP-12), no el de `CIA_TRIAD`.
    cia = vault_fundamentals_catalog.cia_por_defecto()
    for campo in ("cia_integrity", "cia_availability", "cia_sensitivity"):
        fm.set(campo, str(meta.pop(campo, cia[campo])), texto=True)

    fm.set("agent", str(meta.pop("agent", vault_contrato_nota.POR_DEFECTO["agent"])), texto=True)

    # Deuda #16: el resto de campos del contrato que lleguen por `meta`
    # —`vigente_desde`, `responsable`, `revisado_en`…— salen en el orden de
    # `vault_contrato_nota.CAMPOS`, antes de lo ajeno al contrato. El orden lo
    # declara el contrato; aquí no se escribe una lista nueva (AP-57). Lo que
    # el write path ya emitió arriba conserva su posición de siempre (AP-12):
    # una nota sin estos campos en `meta` no cambia un byte.
    for campo in vault_contrato_nota.CAMPOS:
        if campo in meta:
            valor = meta.pop(campo)
            fm.set(campo, valor, texto=isinstance(valor, str))

    # AP-56 completo. Hasta v40.16 `yaml_scalar` se aplicaba **solo** al
    # título, y todo lo demás salía por aquí concatenado en un f-string —
    # exactamente lo que el docstring de `yaml_scalar` describe como el
    # defecto. El campo con el que se midió: `--meta '{"owner":"#infra"}'`
    # escribía `owner: #infra`, que YAML lee como comentario, así que el valor
    # **desaparecía** y el bloque seguía parseando limpio. `_verificar_frontmatter`
    # lo aprobaba y la nota quedaba en disco con el campo evaporado.
    #
    # La pérdida silenciosa era la peor cara, pero no la única: `"1.0"` volvía
    # como float, `"no"` como False, `"007"` como 7 y `"2026-01-01"` como
    # `datetime.date`. El consumidor no leía lo que el agente escribió.
    #
    # El guard de esto medía un solo campo —el literal del título—, que es por lo que
    # la forma estaba cubierta para el título y no existía para el resto del
    # bloque: un guard que vigila una línea no vigila una norma.
    #
    # Un `str` de `meta` es texto aunque tenga forma de fecha; lo demás sale
    # como JSON, que es YAML de flujo válido.
    # `null` en --meta es la única forma de **quitar** una propiedad: al
    # reescribir, las propias se heredan del frontmatter previo (CRUD-2), así
    # que omitirla no la borra. Antes un `document_shape` equivocado quedaba
    # pegado a la nota para siempre (2026-11-30).
    for key, value in meta.items():
        if value is None:
            continue
        fm.set(key, value, texto=isinstance(value, str))

    return fm.render()


# El mapa sección→tipo vivía aquí completo y era la cuarta copia del mismo
# dato; las otras tres (dos auditores y el grafo) se habían quedado en 18, 14 y
# 14 secciones, y dos de ellas se contradecían. Ahora lo declara el registro y
# esto solo lo consume: `SECTION_TYPES[seccion][0]` es exactamente lo que este
# write path escribía, valor por valor.


# `tipo_por_carpeta` dejó de definirse aquí: el dueño es el registro
# (`vault.kernel.registry`), que ya declara `SECTION_TYPES`. Se importa para
# conservar la API del write path, y con ella el alias privado de abajo.
from vault_registry import tipo_por_carpeta  # noqa: E402
import yaml  # noqa: F401  (deliberado: dependencia dura declarada, la mide el mapa de produccion AP-48)
from vault_registry import motivo_de_destino_invalido, regimen_de_estado  # noqa: F401  (deliberado: consumidos por atributo desde la CLI)
from datetime import datetime, timezone  # noqa: F401  (deliberado: consumidos por atributo desde la CLI)
from vault.kernel import historia  # noqa: E402


#: superseded_by: `tipo_por_carpeta`. Se conserva el nombre privado —nada se
#: deroga— pero dejó de ser el canónico en v40.8: `vault_onboard`, del contexto
#: de ciclo de vida, lo importaba con el guion bajo por delante.
_deduce_type_from_folder = tipo_por_carpeta


def extract_wiki_links(content: str) -> List[str]:
    """Los wikilinks de la nota — los que Obsidian resuelve, no los que enseña.

    Un `[[ejemplo]]` dentro de un fence es texto que el consumidor pinta tal
    cual: no es una arista del grafo. Contarlo aquí propagaba el error a todo
    lo que cuelga de esta lista —`norm_refs`, el aviso de enlaces fantasma y el
    `wikiLinks` que publica el resultado—, así que la nota que documenta la
    convención de enlaces nacía avisando de destinos que nunca quiso enlazar.
    Qué es código y no un enlace lo decide `vault_lib.strip_code_blocks` (AP-57).
    """
    return RE_WIKILINK.findall(strip_code_blocks(content))


def update_search_index(
    vault_path: str, title: str, content: str, tags: List[str], is_new: bool = True,
    diferir: bool = False,
) -> str:
    """AP-47: la proyección se actualiza en la misma escritura que la nota.

    `search-index.json` es una proyección del disco. Aquí es donde AP-47 se
    impide en vez de detectarse: una escritura que llegue hasta la nota y no
    hasta aquí deja el índice atrás, y a partir de ahí el agente busca sobre un
    mapa viejo. Lock-protected read-modify-write.

    `diferir=True` (ESC-4): quien llama tiene abierto un lote cuyo cierre
    refresca esta nota con su sección; refrescarla aquí también era una
    tercera escritura de `search-index.json`. Devuelve `index_deferred` y
    quien difirió comprueba el cierre.
    """

    # AP-47: la proyección se escribe en la misma operación que la nota.
    _index_file().parent.mkdir(parents=True, exist_ok=True)

    body = separar_frontmatter(content)[1]

    preview = body.strip()[:200].replace("\n", " ")

    note_entry = {
        "path": vault_path,
        "title": title,
        "preview": preview,
        "tags": tags,
        "updatedAt": utcnow(),
    }

    def _update(index: Dict[str, Any]) -> Dict[str, Any]:
        notes = index.get("notes", [])

        for i, note in enumerate(notes):
            if note.get("path") == vault_path:
                notes[i] = note_entry

                return index

        notes.append(note_entry)

        index["notes"] = notes

        return index

    atomic_update_json(_index_file(), {"notes": []}, _update)
    if diferir:
        return "index_deferred"

    # The legacy row above does not carry the canonical content fingerprint.
    # Reuse the existing incremental-index producer rather than duplicating
    # its row builder or leaving a newly written note unverifiable.
    from vault_io import _regenerador_de_indices

    try:
        regenerador = _regenerador_de_indices()
        if regenerador is None:
            return "index_unavailable"
        regenerador.refrescar_busqueda([_raiz() / vault_path])
    except Exception:
        return "index_unavailable"
    return "index_refreshed"


def vault_write(
    folder: str,
    title: str,
    content: str,
    tags: Optional[List[str]] = None,
    meta: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    AP-70: la politica invalida impide la mutacion gobernada.


    Create or update a note in the vault.



    Args:

        folder: Relative path to vault root (e.g., "01_Projects/ans")

        title: Note title - also determines filename via slugify

        content: Complete Markdown content

        tags: Tags for search and indexing

        meta: Additional frontmatter fields



    Returns:

        Dict with path, id, and operation details

    """

    # AP-26 / AP-39: `--tags "a,b"` —la forma que enseña el docstring— son dos
    # tags. Llegaba como un valor y la normalización hacía de la coma un guion:
    # una sola tag `a-b` (medido como consumidor, 2026-10-10). Obsidian no
    # admite comas en una tag, así que partir no le quita nada a ninguna.
    tags = [t.strip() for crudo in (tags or []) for t in str(crudo).split(",") if t.strip()]

    # CN-01: los bordes en blanco no son parte del título, y un título que no
    # puede nombrar una nota visible se rechaza antes de escribir nada.
    title = (title or "").strip()
    motivo = _titulo_sin_nombre(title)
    if motivo:
        return emit_error("vault_write", "INVALID_INPUT", f"CN-01: {motivo}.",
                          pista="Usar un título con al menos una letra o cifra, en una línea.")

    # Antes de tocar nada: un `--meta` que pisa la identidad, imita un campo con
    # una errata o trae un valor fuera de vocabulario se rechaza entero, con
    # todos sus problemas a la vez (CN-01, CN-02, CN-03, AP-13).
    problemas = problemas_de_meta(meta, folder, _raiz())
    if problemas:
        return emit_error(
            "vault_write",
            "INVALID_INPUT",
            "--meta rechazado: " + "; ".join(problemas),
            args={"meta_keys": sorted(meta) if isinstance(meta, dict) else None},
        )

    meta = dict(meta or {})

    # ADR-0020: `topic` se normaliza como `tags`; uno fuera del vocabulario se
    # escribe y el sobre lo dice (misma razón que AP-39).
    topic_warning = None
    if meta.get("topic") is not None:
        topicos, topic_warning = _repo().revisar_topicos(meta["topic"])
        if topicos:
            meta["topic"] = topicos
        else:
            meta.pop("topic")

    # D-07: mientras el agente tiene una ronda abierta, cada nota que escribe
    # la lleva. Un estado ilegible no se lee como «sin ronda» (AP-51): la nota
    # se escribiría sin su round_id y la nota de sesión no la vería.
    if "round_id" not in meta:
        try:
            activa = round_id_activo(_raiz())
        except ValueError as exc:
            return emit_error("vault_write", "DATA_FILE_CORRUPT", str(exc),
                              pista="revisar 00_System/ronda-activa.json con vault_ronda --activa")
        if activa:
            meta["round_id"] = activa

    # Secretos antes que forma (2026-10-01). El escaneo solo ocurría al escribir,
    # detrás de once guardas: una nota con una clave AWS y sin tags volvía
    # AP-26 y el agente, obediente, añadía tags y reintentaba con la clave
    # dentro. Lo primero que tiene que oír es lo que no debe escribir. El
    # criterio es del dueño, `guarda_secretos`; aquí solo se adelanta.
    try:
        guarda_secretos(_raiz() / folder, f"{title}\n{content}")
    except PermissionError as exc:
        if getattr(exc, "causa", None) is None:
            raise
        return emit_fallo("vault_write", exc)

    # Fase H (C5): pre-vuelo anti-poison antes que forma (como guarda_secretos),
    # no desactivable en notas de contenido (00_System/ exento).
    if not folder.startswith("00_System"):
        # La cita forense en bloques ```audit-evidence solo vale en 19_Audits/:
        # fuera de ahí el bloque se escanea como cualquier otro texto, para que
        # el marcado no sea una exención autoservida (T-4 / H-20).
        _primer_segmento = folder.replace("\\", "/").strip("/").split("/", 1)[0].lower()
        _es_auditoria = _primer_segmento == "19_audits" and ".." not in folder
        hallazgos_poison = (
            scan_poison(title or "", "write:title")
            + scan_poison(
                content or "", "write:content",
                permitir_evidencia_forense=_es_auditoria,
            )
        )
        bloqueantes_poison = [f for f in hallazgos_poison if f.severity in ("critical", "high")]
        if bloqueantes_poison:
            return {
                **emit_error(
                    "vault_write", "POISON_DETECTED",
                    f"Contenido bloqueado por pre-vuelo anti-poison: {bloqueantes_poison[0].detail}",
                ),
                "findings": [f.to_dict() for f in bloqueantes_poison],
            }

    # El gate mide el cuerpo que se escribe; sin `content` solo cambia el
    # frontmatter y el cuerpo no se toca (P6; la norma: AP-11).
    if content is not None and not _check_content_gate(content, folder):
        reason = _content_gate_reason(content, folder) or "insufficient content"

        return {
            "ok": False,
            "error_code": "content_too_short",
            "error": "content_too_short",
            "norm_code": "AP-11",
            "norm_name": "Skeleton files — frontmatter válido, contenido vacío",
            "message": "AP-11: content rejected - "
            + reason
            + ". If content is not ready, do not create the note.",
        }

    # CRUD-4 (2026-11-29): actualizar solo el frontmatter de una nota que ya
    # existe no obliga a reenviar su cuerpo. Sin `content` se conserva el
    # cuerpo actual (y sus tags si no llegan otras); sin nota previa no hay
    # cuerpo que conservar y se rechaza.
    if content is None:
        previa = _nota_heredada(_raiz() / folder / f"{slugify(title)}.md", title)
        if not previa.is_file():
            return emit_error(
                "vault_write", "MISSING_REQUIRED_ARG",
                f"--content es obligatorio al crear '{folder}/{slugify(title)}.md'.",
                pista="Sin --content solo se actualiza el frontmatter de una nota existente.",
            )
        fm_cuerpo, cuerpo_previo = parse_frontmatter_with_body(
            previa.read_text(encoding="utf-8"))
        content = cuerpo_previo.lstrip("\n")
        if not tags:
            previas = (fm_cuerpo or {}).get("tags") or []
            tags = [str(t) for t in previas] if isinstance(previas, list) else [str(previas)]

    # AP-20 guard: deceptive skeleton — reject if >50% of bullets are empty

    bullets = vinetas_de_lista(content)

    if bullets:
        empty_bullets = [b for b in bullets if b in VINETA_VACIA]

        if len(empty_bullets) / len(bullets) > 0.5:
            return {
                "ok": False,
                "error_code": "content_empty_list",
                "error": "content_empty_list",
                "norm_code": "AP-20",
                "norm_name": "Deceptive skeleton (empty-list)",
                "message": f"AP-20: >{int(len(empty_bullets) / len(bullets) * 100)}% of bullets are empty. Fill content before saving.",
            }

    # AP-21 guard: path-anchored wiki-links — reject [[folder/note]] patterns

    # Por el dueño del criterio, no por un regex propio (AP-57): este sitio
    # corría sobre el contenido **crudo**, así que una nota que documenta la
    # sintaxis —`[[carpeta/nota]]` dentro de un fence, que es lo que enseña el
    # propio manifiesto— se rechazaba por incumplir lo que estaba explicando.
    # Las otras dos comprobaciones de AP-21 de este módulo ya usaban esta vía.
    path_links = _rutas_sin_necesidad(content, folder)

    if path_links:
        return {
            "ok": False,
            "error_code": "path_anchored_wikilinks",
            "error": "path_anchored_wikilinks",
            "norm_code": "AP-21",
            "norm_name": "Path-anchored wiki-links",
            "message": f"AP-21: path-anchored wiki-links detected: {path_links}. Use [[note-name]]; a folder is only allowed when the name alone is ambiguous.",
        }

    # AP-22 guard: unbalanced or empty wiki-link brackets

    bracket_error = _check_bracket_balance(content)

    if bracket_error:
        return {
            "ok": False,
            "error_code": "malformed_wikilinks",
            "error": "malformed_wikilinks",
            "norm_code": "AP-22",
            "norm_name": "Bracket sanity — corchetes desbalanceados o vacíos",
            "message": bracket_error,
        }

    # Mermaid guard: validate syntax in ```mermaid blocks
    mermaid_pattern = r"```mermaid\s*\n(.*?)```"
    mermaid_blocks = re.findall(mermaid_pattern, content, re.DOTALL)
    mermaid_sin_validar = 0
    if mermaid_blocks:
        try:
            # v40.28 — AP-62: la gramática vive en la hoja; el recorrido del
            # vault que la aplica se queda en `vault_mermaid_check`.
            from vault_mermaid_reglas import validate_mermaid

            for block in mermaid_blocks:
                errors = validate_mermaid(block)
                if errors:
                    error_types = [e["type"] for e in errors]
                    return {
                        "ok": False,
                        "error_code": "mermaid_syntax_error",
                        "error": "mermaid_syntax_error",
                        "norm_code": "AP-25",
                        "norm_name": "Mermaid syntax errors",
                        "message": f"AP-25: Errores en diagrama Mermaid: {error_types}. Corregir antes de guardar.",
                        "details": errors[:3],
                    }
        except ImportError:
            # RDD-23: sin el validador, AP-25 no se comprobó; el sobre lo dice.
            mermaid_sin_validar = len(mermaid_blocks)

    # AP-26 guard: tags required for content notes (not index/system). El
    # nombre se compara por segmento: el substring exentaba de la regla a
    # carpetas como `01_X/index-drafts` (F-6).
    is_index = (
        title.lower().strip() in ("index", "índice", "indice")
        or Path(folder).name == "index"
    )
    is_system = folder.startswith("00_System")
    if not tags and not is_index and not is_system:
        return {
            "ok": False,
            "error_code": "missing_tags",
            "error": "missing_tags",
            "norm_code": "AP-26",
            "norm_name": "Missing tags — toda nota de contenido requiere al menos un tag",
            "message": "AP-26: tags required for content notes. "
            "Provide at least one tag via --tags. Index and system notes exempt.",
        }

    # AP-39: resolver el vocabulario ANTES de escribir. Colapsa lo que es la
    # misma palabra (acentos, mayúsculas, separadores, plural) contra el
    # registro canónico; un término que no está no se rechaza — se admite y se
    # anota más abajo, una vez la escritura está confirmada.
    tags, new_terms = _repo().aplicar_vocabulario(tags)

    # AP-16 guard: agent field required
    if not meta.get("agent") and not is_system:
        agent_env = _env("VAULT_AGENT")
        if agent_env:
            meta["agent"] = agent_env
        else:
            return {
                "ok": False,
                "error_code": "missing_agent",
                "error": "missing_agent",
                "norm_code": "AP-16",
                "norm_name": "Missing agent attribution",
                "message": "AP-16: agent field required for content notes. "
                "Set --agent my-agent or VAULT_AGENT env var. "
                "System notes (00_System/) exempt.",
                # `--agent` existe desde 2026-10-07; antes esta pista mandaba a
                # `--meta` porque la del catálogo daba INVALID_ARGS.
                "recovery": "Pasar --agent <nombre> o exportar VAULT_AGENT.",
            }

    # Determine filename and validate path stays inside vault

    filename = f"{slugify(title)}.md"

    # Nombre reservado: el index.md de cada carpeta es del generador. Una nota que se
    # llame igual no convive con él — es el mismo fichero, también con otra
    # capitalización en Windows/macOS — y la siguiente regeneración la pisa
    # dejando el contenido solo en un backup oculto. Se rechaza antes de
    # escribir nada, con el criterio del dueño canónico.
    if es_nombre_reservado(filename):
        return {
            **emit_error(
                "vault_write", "RESERVED_NAME",
                f"El título '{title}' produce '{filename}': "
                f"{describir_reserva(filename)}. Usar otro título.",
            ),
            "error": "RESERVED_NAME",
        }

    vault_path = _nota_heredada(_raiz() / folder / filename, title)

    try:
        assert_within_vault(vault_path, _raiz())

    except ValueError as exc:
        return {
            "ok": False,
            "error_code": "INVALID_PATH",
            "error": "INVALID_PATH",
            "message": str(exc),
        }

    # CN-02: el destino es una sección del vault —del estándar o propia
    # declarada—, y AP-15: nunca la raíz. Hasta v41.2 el catálogo lo afirmaba
    # y aquí no lo miraba nadie: `--folder scripts` o `--folder ""` escribían
    # sin protestar.
    try:
        motivo = motivo_de_destino_invalido(folder, _raiz(), nueva=not vault_path.exists())
    except ValueError as exc:
        return emit_error("vault_write", "DATA_FILE_CORRUPT", str(exc))
    if motivo:
        return emit_error(
            "vault_write", "INVALID_FOLDER", f"CN-02: --folder {folder!r}: {motivo}.",
            pista="Elegir una sección (vault_section --list enseña las del vault) o "
                  "declarar una propia NN_Nombre con vault_section --add.",
        )

    bloqueo = fuera_de_sesion("vault_write", vault_path)
    if bloqueo:
        return bloqueo

    existing_id = None

    existing_created = None

    existing_status = None

    existing_type = None

    existing_content = ""
    # D-H2: lo que se leyó del disco (None: no existía). Dentro del lock se
    # vuelve a comparar; si otro escritor cambió la nota entretanto, todas las
    # decisiones de abajo (id, createdAt, estado, merge de meta) son viejas.
    contenido_leido: Optional[str] = None

    # AP-02: el slug no es la identidad entera. «Café con leche» y
    # «cafe-con-leche» dan el mismo fichero, y la segunda escritura reemplazaba
    # a la primera —título incluido— con `ok: true` (medido como consumidor,
    # 2026-10-10). Otro título es otra nota: se rechaza antes de tocar nada.
    titulo_previo = _titulo_en_conflicto(vault_path, title)
    if titulo_previo is not None:
        return emit_error(
            "vault_write", "IDENTITY_CONFLICT",
            f"AP-02: '{vault_path.relative_to(_raiz()).as_posix()}' ya es la nota "
            f"«{titulo_previo}»; «{title}» produce el mismo nombre de fichero y la "
            "reemplazaría.",
            pista="Para actualizar esa nota, escribir con su mismo título; para "
                  "crear otra, elegir un título que no produzca el mismo slug.",
        )

    # If note exists, backup to history

    if vault_path.exists():
        # La versión previa se lee aquí; el respaldo a `.history/` se escribe
        # JUSTO ANTES de sobrescribir (más abajo), y solo si de verdad hay
        # escritura: reescribir el mismo contenido no debe dejar una versión
        # falsa en el historial (O4: el C3 lo midió al ejecutarse por fin el
        # ejemplo con su `@file:` preparado).
        existing_content = vault_path.read_text(encoding="utf-8")
        contenido_leido = existing_content

        # AP-41 — la identidad de la nota se lee AQUÍ, en la rama en la que la
        # nota existe.
        #
        # Esta extracción vivía en el `else` de abajo, es decir en la rama en la
        # que la nota **no** existe y `existing_content` es la cadena vacía: la
        # regex no encontraba nada nunca. Consecuencia medida en el sandbox: cada
        # actualización acuñaba un `id` nuevo y reseteaba `createdAt`, así que la
        # nota perdía su identidad en cada escritura y ninguna referencia por id
        # sobrevivía. El campo estaba en el frontmatter, el código para leerlo
        # estaba escrito, y no se ejecutaba jamás.
        fm_previo, _ = parse_frontmatter_with_body(existing_content)
        fm_previo = fm_previo or {}
        existing_id = str(fm_previo.get("id") or "") or None
        # `createdAt` vuelve del parser como `...+00:00` cuando en disco estaba
        # como `...000Z`: se re-canoniza para que releer y reescribir no cambie
        # la forma del campo.
        existing_created = canonical_utc(fm_previo.get("createdAt")) or None
        existing_status = str(fm_previo.get("status") or "") or None
        existing_type = str(fm_previo.get("type") or "") or None
        # AP-64: an update that does not mention `responsable` is not removing
        # it. Dropping it on every rewrite turned the edit of a closed decision
        # into a decision nobody answers for (the write owner refuses that).
        if "responsable" not in meta and fm_previo.get("responsable"):
            meta["responsable"] = fm_previo["responsable"]
        # CRUD-2 (2026-11-29): el mismo principio para todo campo propio
        # (`owner`, CIA, `aliases`...). Reescribir sin mencionarlo lo borraba:
        # una nota `cia_sensitivity: restricted` volvía al valor por defecto.
        # Se excluye lo que decide el write path y lo que ya tiene su regla
        # (`type`, `status`, `agent`).
        for clave, valor in fm_previo.items():
            if (clave in meta or clave in CAMPOS_DEL_WRITE_PATH
                    or clave in ("type", "status", "agent") or valor is None):
                continue
            if not isinstance(valor, (str, int, float, bool, list, dict)):
                valor = str(valor)
            meta[clave] = valor

    # Check if note exists in a different folder (auto-move suggestion)
    else:
        search_index = _raiz() / "99_Index" / "search-index.json"
        if search_index.exists():
            try:
                import json as json_module

                index_data = json_module.loads(search_index.read_text(encoding="utf-8"))
                note_stem = slugify(title)
                # Los dos nombres que este título ha tenido (CN-01, v40.35):
                # una nota escrita con el slug viejo en otra carpeta es la
                # misma nota y también se detecta.
                stems = {note_stem, _slug_heredado(title)}
                for note in index_data.get("notes", []):
                    # El stem se **deriva de la ruta**, que es un campo que el
                    # índice sí escribe. Esto comparaba `note.get("stem")`, una
                    # clave que ningún escritor emite —`update_search_index`
                    # escribe path/title/preview/tags/updatedAt—, así que el
                    # guard llevaba muerto desde que se escribió: crear la
                    # misma nota en dos carpetas producía dos notas duplicadas
                    # en silencio, que es justo lo que este bloque impide.
                    # Es la misma forma que la nota de AP-39 describe para
                    # `registry["tags"]`: código escrito contra una clave
                    # inexistente. Derivar de lo que hay evita estrenar un
                    # campo que los índices ya escritos no tendrían.
                    if Path(note.get("path", "")).stem.lower() in stems:
                        current_path = note.get("path", "")
                        if current_path and Path(current_path).parent.as_posix() != Path(folder).as_posix():
                            return {
                                "ok": False,
                                "error_code": "note_moved",
                                "error": "note_moved",
                                "message": f"La nota existe en: {current_path}. Usar vault_move para reubicarla o especificar otra carpeta.",
                                "suggestion": f'python scripts/vault_move.py --from "{current_path}" --to "{folder}/{note_stem}.md"',
                                "current_path": current_path,
                            }
            except (OSError, json.JSONDecodeError, ValueError) as e:
                # AP-51: el índice ilegible no se presenta como "no hay nota
                # duplicada". Se sigue —la escritura es válida— pero se dice.
                print(
                    json.dumps({
                        "warning": "search_index_unreadable",
                        "detail": f"{type(e).__name__}: {e}",
                        "impact": "no se pudo comprobar si la nota existe en otra carpeta",
                    }, ensure_ascii=False),
                    file=sys.stderr,
                )

        # La extracción del frontmatter previo estaba aquí, dentro de la rama en
        # la que la nota no existe: no había nada que extraer. Vive ahora en la
        # rama de arriba (AP-41), con el parser compartido en vez de una regex
        # propia — dos lectores del mismo campo es lo que ya costó una vez.

    # ── AP-41: la máquina de estados se verifica, no solo se declara ──────────
    #
    # `STATUS_TRANSITIONS` estaba escrita y bien formada desde v38, y su único
    # consumidor en todo el repo era su propio test de coherencia: nadie la
    # recorría. Un estado que no controla su transición es una etiqueta, no un
    # ciclo de vida — `archived` podía volver a `draft` sin que nada lo viera.
    if existing_status:
        # Una actualización que no menciona `status` no lo está cambiando. Antes
        # caía al default `draft` de generate_frontmatter, así que tocar una nota
        # `verified` para corregir una frase la degradaba a borrador en silencio.
        if "status" not in meta:
            meta["status"] = existing_status
        else:
            previo, _n, _r = normalize_status(existing_status)
            destino, _n2, _r2 = normalize_status(meta["status"])
            # Si el estado previo no es canónico (deuda anterior a AP-38) no hay
            # máquina que recorrer: se deja pasar y lo reporta el audit.
            if previo and destino and previo != destino:
                permitidos = STATUS_TRANSITIONS.get(previo, set())
                if destino not in permitidos:
                    return {
                        "ok": False,
                        "error_code": "illegal_status_transition",
                        "error": "illegal_status_transition",
                        "norm_code": "AP-41",
                        "norm_name": "Máquina de estados declarada sin verificar",
                        "message": (
                            f"AP-41: transición {previo!r} -> {destino!r} no está en "
                            f"STATUS_TRANSITIONS. Desde {previo!r} solo se puede pasar a "
                            f"{sorted(permitidos) or ['(ninguno: estado terminal)']}. "
                            f"Si el salto es correcto, la que está mal es la máquina: "
                            f"corrígela en vault_norms.STATUS_TRANSITIONS, no la nota."
                        ),
                        "from_status": previo,
                        "to_status": destino,
                        "allowed": sorted(permitidos),
                    }
    else:
        # Fase H (C8): una nota nueva de requerimiento (14_Requirements) o ADR
        # (03_Decisions) no puede nacer directamente en estado `verified` sin
        # recorrer la máquina de estados (AP-41). Los tipos de otra sección ya
        # fueron bloqueados arriba por `problemas_de_meta` (CN-02).
        carpeta_norm = folder.replace("\\", "/").strip("/")
        tipo_decl = str(meta.get("type") or "").strip().lower()
        es_req_o_adr = (
            carpeta_norm.startswith("14_Requirements")
            or carpeta_norm.startswith("03_Decisions")
            or tipo_decl in ("requirement", "adr", "decision")
        )
        if es_req_o_adr and not is_index and meta.get("status"):
            destino_alta, _, _ = normalize_status(str(meta["status"]))
            if destino_alta == "verified":
                return emit_error(
                    "vault_write", "INVALID_STATUS",
                    f"AP-41: una nota nueva en '{carpeta_norm}' no puede nacer directamente como 'verified'; "
                    "créala en estado abierto ('draft' o 'planned') y transiciona con evidencia.",
                )

    # Create folder if not exists. AP-36: la raíz se comprueba ANTES del `mkdir`;
    # la escritura atómica rechazaba la nota pero la carpeta ya quedaba creada
    # dentro de la raíz adivinada (medido como consumidor, 2026-10-10).

    _rechazar_raiz_insegura(vault_path)
    vault_path.parent.mkdir(parents=True, exist_ok=True)

    # Compute applicable norm_refs before generating frontmatter

    wiki_links = extract_wiki_links(content)

    norm_refs = compute_norm_refs(folder, content, wiki_links)

    # AP-23 advisory: note exceeds complexity ceiling

    line_count = len(content.split("\n"))

    ap23_warning = line_count > 500

    # Generate frontmatter and write file (with file lock to prevent concurrent write data loss)

    # El id se decide aquí, una sola vez, y es el que va al frontmatter Y al
    # resultado. Antes `generate_frontmatter` acuñaba un uuid4 y el resultado
    # acuñaba otro: el id que la tool devolvía no era el de la nota, así que
    # cualquier agente que lo guardara guardaba una referencia inexistente.
    nota_id = existing_id or str(uuid.uuid4())

    # Contrato de contenido (AP-27): toda nota de sección lleva `type`, y el
    # write path lo deriva de la carpeta. Una sección propia sin `tipos` declarados no
    # tiene de dónde derivarlo: hasta v41.2 la nota nacía sin `type` y
    # `vault_validate` reprobaba lo que esta misma tool acababa de escribir.
    # Una actualización conserva el tipo que la nota ya tenía.
    if "type" not in meta and not tipo_por_carpeta(folder, _raiz()):
        if not existing_type:
            return emit_error(
                "vault_write", "INVALID_INPUT",
                f"CN-02: la sección de --folder {folder!r} no declara tipos y la nota "
                "necesitaría un type que nadie le da.",
                pista="Pasar el tipo con --meta '{\"type\": \"...\"}' o declarar los tipos "
                      "de la sección (vault_section --add NN_Nombre --tipos a,b).",
            )
        meta["type"] = existing_type

    # ADR-0007 (P1 del plan de cierre): ADR y Session no tienen `*_save`
    # propio —los escribe este write path— y por eso eran los dos tipos sin
    # `owner` ni `origin` (brechas B1 y B3). Se completan aquí, solo para sus
    # dos secciones, y solo si ni `--meta` ni la nota previa los traen (el
    # merge de arriba ya los heredó al reescribir). El `owner` de un ADR nace
    # `sin-asignar`: quien responde de una decisión lo nombra una persona
    # (AP-64), no el `reglas.json` del vault.
    seccion = folder.replace("\\", "/").split("/")[0]
    if seccion in ("03_Decisions", "04_Sessions"):
        from vault.kernel.registry import OWNER_SIN_ASIGNAR
        meta.setdefault("origin", "session")
        if "owner" not in meta:
            meta["owner"] = (OWNER_SIN_ASIGNAR if seccion == "03_Decisions"
                             else owner_por_defecto(_raiz()))
        # D8 del plan de cierre (B4): `project` explícito llega validado por
        # `--project`; sin él se deriva solo si el vault registra un único
        # proyecto. Con cero o varios no se escribe: un hueco es mejor que una
        # atribución inventada.
        if "project" not in meta:
            from vault.kernel.proyectos import proyecto_unico
            unico = proyecto_unico(_raiz())
            if unico:
                meta["project"] = unico

    frontmatter = generate_frontmatter(
        title, tags, meta, nota_id, existing_created, norm_refs, folder, _raiz()
    )

    # CN-04: la nota abre con su título; el dueño respeta un H1 que ya venga.
    final_content = f"{frontmatter}\n\n{con_titulo(title, content)}"

    # Con `/` siempre, como escribe el dueño (`RepositorioIndices.relativa`).
    # Hasta aquí iba `str(relative_to)`: en Windows el índice recibía
    # `07_Knowledge\nota.md`, y `vault_context_pack`, que separa la sección con
    # `split("/")`, descartaba toda coincidencia léxica en cuanto la consulta
    # inducía una sección — «cómo funciona X» devolvía un paquete vacío.
    rel_path = vault_path.relative_to(_raiz()).as_posix()

    # Mismo cuerpo ⇒ misma nota (O4, el criterio del resto de escritores): el
    # id, `createdAt` y `updatedAt` son campos que cada llamada compone, no el
    # contenido. Re-escribir lo idéntico dejaba versión falsa en `.history/`
    # (gastando el historial), movía search-index e índices de sección y
    # anotaba una entrada de bitácora que no correspondía a ningún cambio.
    if vault_path.exists():
        final_content = conservar_nota_generada(vault_path, final_content)
        if final_content == existing_content:
            return {
                "ok": True,
                **write_report(),
                "path": rel_path,
                "id": nota_id,
                "filename": filename,
                "tags": tags,
                "wikiLinks": wiki_links,
                "norm_refs": norm_refs,
                "created": False,
                "unchanged": True,
                "message": "Note unchanged (same content)",
            }

    # La politica de inmutabilidad la comprueba el **dueño de la escritura**
    # (`vault_io.atomic_write_text`): una nota que ya existe en una seccion
    # declarada inmutable no se modifica, y el envelope lo dice con
    # `IMMUTABLE_NOTE`. Aqui no hay una segunda implementacion del criterio
    # (AP-57): antes la valla vivia en esta tool y la esquivaba el
    # onboarding, que escribe por el dueno (medido el 2026-11-09).

    # ESC-4/11 (auditoría del 2026-12-03): la nota, el índice de búsqueda y la
    # constancia del change-log disparaban cada uno la cascada de sección y
    # grafo —medido: `search-index.json` 3 veces y `graph.json` 2 por nota—.
    # En lote se apuntan y el cierre las regenera una vez (AP-47), también si
    # una rama devuelve error a mitad.
    with escrituras_en_lote() as lote:
        with file_lock(vault_path, timeout=10.0):
            en_disco = vault_path.read_text(encoding="utf-8") if vault_path.exists() else None
            if en_disco != contenido_leido:
                return emit_error(
                    "vault_write", "CONCURRENT_MODIFICATION",
                    f"D-H2: '{rel_path}' cambió en disco mientras se preparaba esta "
                    "escritura; se rechaza para no pisar el otro cambio (lost update).",
                    pista="Volver a leer la nota y repetir la escritura sobre su estado actual.",
                )
            try:
                if vault_path.exists():
                    # El nombre sale del fichero, no de `slugify(title)`: una nota
                    # heredada (`_nota_heredada`) tiene otro stem, y su versión quedaba
                    # donde ni `vault_undo` ni `vault_diff` la buscan. Y dos escrituras
                    # en el mismo segundo ya no se pisan (v41.3, `vault.kernel.historia`).
                    # El dueño de "versionar antes de sobrescribir" es `vault_io`
                    # (v41.26): lo usan también `vault_undo` y `vault_merge`.
                    guardar_version_actual(vault_path)

                # AP-70: la escritura común rechaza una política existente inválida.
                atomic_write_text(vault_path, final_content)
            except NotaInmutableError as exc:
                # El veto lo pone el dueno de la escritura; aqui solo se traduce
                # a envelope (el criterio vive en `vault_io`).
                return emit_error("vault_write", "IMMUTABLE_NOTE", str(exc))
            except DecisionCerradaInvalidaError as exc:
                # AP-07/AP-64: el criterio es del dueño de la escritura; aquí se
                # traduce con su pista (la plantilla del ADR, o quién responde).
                return emit_error("vault_write", exc.codigo, str(exc), pista=exc.pista)
            except PoliticaInvalidaError as exc:
                # AP-70 / AP-52: política corrupta sale como envelope del catálogo.
                return emit_error("vault_write", exc.codigo, str(exc))
            except FrontmatterIlegible as exc:
                return emit_error("vault_write", "FRONTMATTER_PARSE_ERROR", str(exc))

            # Update search index (inside lock for consistency)

            index_status = update_search_index(
                rel_path,
                title,
                content,
                tags,
                is_new=(existing_id is None),
                diferir=lote is not None and lote.refresca_busqueda_de(vault_path),
            )

        # El índice de sección ya se regeneró **dentro** de la escritura:
        # `atomic_write_text` llama a `vault_io._auto_section_index(path)` en este
        # mismo proceso y con la raíz activa.
        #
        # Aquí vivía además un `subprocess.Popen` que lanzaba
        # `vault_section_index.py` con la ruta derivada de `__file__` (AP-36) y sin
        # pasarle `VAULT_ROOT` ni `--root`: el hijo **volvía a autodetectar** el
        # vault. Si el padre había fijado el destino con `set_vault_root()` —tools
        # con `--root`, la CLI, los tests con `tmp_path`—, la nota se escribía en un
        # vault y el `index.md`, el `vault-hub.md` y el `vault-commands.md` se
        # generaban en otro; si en el hijo la detección caía en
        # `repo_root_fallback`, ese otro era la raíz de este repo. Con los dos
        # `DEVNULL` y el `except Exception: pass` alrededor, era inobservable por
        # construcción: ninguna prueba podía verlo desde dentro.
        #
        # No se sustituye por una versión con el entorno propagado porque no había
        # nada que propagar: el trabajo ya estaba hecho, y lo único que el
        # subproceso podía aportar era hacerlo en el vault equivocado.

        # AP-39: la nota ya está en disco, así que el término existe de verdad.
        # Anotarlo antes habría dejado en la bitácora palabras de escrituras que
        # fallaron — memoria de algo que nunca se escribió.
        introduced = 0
        if new_terms:
            for t in new_terms:
                t["note"] = rel_path
                t["agent"] = meta.get("agent", "") or _env("VAULT_AGENT")
            try:
                introduced = _repo().anotar_etiquetas(new_terms)
            except OSError:
                # La bitácora no puede tumbar una escritura válida: se registra el
                # fallo en el resultado y el audit de AP-39 lo recoge después.
                introduced = -1

        # F8 (no repudio): la constancia de quién creó o cambió la nota, en la
        # bitácora que el registro de F8 lee. Hasta 2026-10-15 solo la dejaban los
        # borrados (SP-01) y un vault recién poblado puntuaba 0 en `non_repudiation`
        # en todas sus notas. Como la de AP-39, va después de escribir —anotar antes
        # dejaría constancia de escrituras que fallaron— y no tumba la escritura: si
        # falla, la nota ya está en disco y el fallo se publica.
        accion = "created" if existing_id is None else "updated"
        constancia_id: Optional[str] = None
        try:
            constancia = vault_change_log_add(
                accion, rel_path, f"vault_write: nota {'creada' if accion == 'created' else 'actualizada'}",
                agent=meta.get("agent", "") or agente_por_defecto(),
            )
            constancia_id = constancia.get("id") if constancia.get("ok") else None
            constancia_fallo = None if constancia_id else (
                mensaje_de(constancia) or "la bitácora de cambios rechazó la entrada")
        except OSError as exc:
            constancia_fallo = f"la bitácora de cambios no se pudo escribir: {exc}"

    if index_status == "index_deferred":
        # ESC-4: el cierre del lote ya corrió; si no pudo con la sección, la
        # fila de búsqueda de la nota no lleva su huella y se dice.
        index_status = ("index_unavailable" if vault_path in lote.busqueda_fallida
                        else "index_refreshed")

    tag_suggestions = _tag_suggestions(tags)

    # Se pasa la nota que se está escribiendo: un `[[../otra]]` se resuelve
    # contra su carpeta, no contra la raíz (AP-57, el dueño es `vault_lib`).
    ghost_links = _collect_ghost_links(wiki_links, Path(rel_path))

    result: Dict[str, Any] = {
        "ok": True,
        **write_report(),
        "path": rel_path,
        "id": nota_id,
        "filename": filename,
        "tags": tags,
        "wikiLinks": wiki_links,
        "norm_refs": norm_refs,
        "created": existing_id is None,
        "message": f"Note {'created' if existing_id is None else 'updated'} successfully",
    }

    if index_status != "index_refreshed":
        result["index_warning"] = (
            "La nota se guardó, pero no se pudo verificar el índice de búsqueda; "
            "ejecuta vault_reindex."
        )

    if existing_status and meta.get("status") and existing_status != meta["status"]:
        result["status_transition"] = f"{existing_status} -> {meta['status']}"

    if mermaid_sin_validar:
        result["ap25_warning"] = (
            f"validador Mermaid no disponible: {mermaid_sin_validar} bloque(s) sin validar (AP-25)")
    if ap23_warning:
        result["ap23_warning"] = (
            f"AP-23: note has {line_count} lines — consider splitting into sub-notes (threshold: 500)"
        )

    if constancia_id:
        result["change_log"] = {"id": constancia_id, "action": accion}
    else:
        result["change_log_error"] = constancia_fallo

    if ghost_links:
        result["ghost_links"] = ghost_links

    # F-4: los índices de dominio (`.requirements-index.json` y compañía) solo
    # los registra su dueño (`*_save`), no este camino genérico. Si la carpeta
    # destino tiene índice de dominio, el sobre lo declara: el consumidor no
    # puede creer que el índice la tenga.
    aviso_dominio = _aviso_de_indice_de_dominio(vault_path)
    if aviso_dominio:
        result["domain_index_warning"] = aviso_dominio

    _completar_el_sobre(
        result, meta=meta, content=content, line_count=line_count,
        ghost_links=ghost_links, tag_suggestions=tag_suggestions,
        topic_warning=topic_warning, new_terms=new_terms, introduced=introduced,
    )

    return result


def _completar_el_sobre(
    result: Dict[str, Any],
    *,
    meta: Dict[str, Any],
    content: str,
    line_count: int,
    ghost_links: List[Any],
    tag_suggestions: List[Any],
    topic_warning: str,
    new_terms: List[Any],
    introduced: Any,
) -> None:
    """Los avisos del sobre que no son rechazos: forma, tags, topic y vocabulario.

    PAT-12: el presupuesto de la forma es informativo (`shape_review`, no
    error). El guard duro se retiró porque el CI mostró que un mínimo
    calibrado con percentiles rechazaba contenido legítimo con todas las
    secciones correctas; ver `normas/PAT-12/porque.md`.
    """
    if meta.get("document_shape"):
        result["shape_review"] = evaluar_forma(content, str(meta["document_shape"]))

    if tag_suggestions:
        result["tag_suggestions"] = tag_suggestions

    if meta.get("topic"):
        result["topic"] = meta["topic"]
    if topic_warning:
        result["topic_warning"] = topic_warning

    if new_terms:
        result["vocabulary_introduced"] = [t["tag"] for t in new_terms]
        result["vocabulary_recorded"] = introduced


#: Donde viven las decisiones; un ADR fuera de aquí no es un ADR para AP-07.
CARPETA_ADR = CARPETA_DECISIONES


def vault_write_adr(
    folder: str,
    title: str,
    content: str,
    tags: Optional[List[str]] = None,
    meta: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """AP-07 y AP-64 al escribir: un ADR nace con su número, su plantilla y en `draft`.

    El vídeo de Torti Code (fase 4, 2026-11-16) lo resume en contexto,
    decisión («vamos a…») y consecuencias. El ejemplo publicado de esta tool
    enseñaba lo contrario: un ADR `accepted` sin contenido. Aquí:

    - El número es el siguiente `adr-NNN` libre (`siguiente_numero_adr`),
      tomado bajo un lock de la carpeta para que dos escrituras a la vez no
      estrenen el mismo.
    - El cuerpo lo escribe quien decide. Si le falta una sección que AP-07
      exige, se rechaza con la plantilla (`plantilla_adr`) en la pista: un
      encabezado vacío pasaría AP-07 sin que nadie hubiera escrito el porqué.
    - El frontmatter es `meta_adr()`: nace en `draft`. Pedir otro `status` es
      un conflicto, no un valor que se ignora en silencio.
    - `concerns:` y `viewpoint:` (ISO/IEC/IEEE 42010) llegan por `--meta`, son
      opcionales y se validan contra su registro en `problemas_de_meta`.
    """
    carpeta = folder.replace("\\", "/").strip("/")
    if carpeta != CARPETA_ADR and not carpeta.startswith(CARPETA_ADR + "/"):
        return emit_error(
            "vault_write", "INVALID_FOLDER",
            f"--adr escribe en {CARPETA_ADR}/, no en {folder}",
            pista=f'--folder "{CARPETA_ADR}"')
    base = meta_adr()
    pedido = str((meta or {}).get("status") or base["status"]).strip().lower()
    if pedido != base["status"]:
        return emit_error(
            "vault_write", "CONFLICTING_ARGS",
            f"--adr nace en '{base['status']}' y --meta pide '{pedido}': quien redacta "
            "una decisión no la aprueba al escribirla (AP-64)",
            pista="Escribirlo en draft y cerrarlo después con `responsable:` (AP-64).")
    faltan = secciones_adr_faltantes(content or "")
    if faltan:
        return emit_error(
            "vault_write", "VALIDATION_FAILED",
            f"AP-07: al ADR le faltan {', '.join(faltan)}",
            pista="Escribir el porqué con esta plantilla:\n" + plantilla_adr()
                  + "\n" + pista_de_intereses())
    destino = _raiz() / carpeta
    with file_lock(destino / ".adr-numero", timeout=10.0):
        stems = [p.stem for p in destino.glob("*.md")] if destino.is_dir() else []
        numero = siguiente_numero_adr(stems)
        resultado = vault_write(carpeta, f"{numero.upper()} {title}", content, tags,
                                {**(meta or {}), **base})
    if resultado.get("ok"):
        resultado["adr"] = {"numero": numero, "status": base["status"]}
    return resultado



def _relaciones_de_cli(args) -> Dict[str, List[str]]:
    """`--depends_on`/`--decided_by` (separados por comas) como `relations`."""
    salida: Dict[str, List[str]] = {}
    for predicado in ("depends_on", "decided_by"):
        enlaces = [como_enlace(d) for d in (getattr(args, predicado) or "").split(",")
                   if d.strip()]
        enlaces = [e for e in enlaces if e]
        if enlaces:
            salida[predicado] = enlaces
    return salida

def main():
    parser = argparse.ArgumentParser(
        description="Vault Write Tool",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""

Ejemplos:

  python vault_write.py --folder "01_Projects/mi-api" --title "Status" --content "# Status\\n\\nActivo"

  python vault_write.py --adr --folder "03_Decisions" --title "Serializar escrituras" --tags arch backend --content @file:adr.md

  python vault_write.py --folder "07_Knowledge" --title "Glosario" --content "..." --meta-file meta.json

  python vault_write.py --folder "07_Knowledge/concepts" --scan-path "docs/concepts/"



Notas:

  - VAULT_ROOT se detecta automaticamente desde la ubicacion del script

  - Con --scan-path, --title y --content son opcionales

  - Solo se procesan archivos .md en --scan-path

""",
        allow_abbrev=False,
    )

    parser.add_argument(
        "--folder", required=True, help="Folder path relative to vault root"
    )

    parser.add_argument(
        "--title", help="Note title (optional when --scan-path is used)"
    )

    parser.add_argument(
        "--content",
        help="Markdown content (use @file:path to read from file; optional when --scan-path is used)",
    )

    parser.add_argument("--tags", nargs="*", help="Tags for search")
    parser.add_argument("--topic", nargs="*",
                        help="Tópico(s) de qué trata la nota (ADR-0020); fuera del vocabulario avisa")

    parser.add_argument(
        "--meta", type=json.loads,
        help="Additional frontmatter as JSON; a null value removes an inherited property"
    )

    parser.add_argument(
        "--meta-file",
        help="Path to JSON file with additional frontmatter (avoids shell quoting issues)",
    )

    parser.add_argument(
        "--scan-path",
        help="Directory to scan for .md files and write each one to --folder",
    )

    # AP-16: la pista de `missing_agent` dice `--agent`, y las tools de
    # escritura hermanas lo declaran. Gana al `agent` de --meta.
    parser.add_argument("--agent", help="Agente que firma la nota (AP-16)")

    # AP-08: la `prevention` pide `version_pinned` desde v19; sin un escritor
    # que lo emita, el detector de `vault_drift_detect` mediría un universo vacío.
    parser.add_argument(
        "--version-pinned", action="append", metavar="PAQUETE@VERSION",
        help="Versión de paquete que la nota da por buena (repetible; AP-08)",
    )

    # AP-07 + AP-64: el ADR nace numerado, con sus secciones y en draft.
    parser.add_argument(
        "--adr", action="store_true",
        help="Escribe un ADR en 03_Decisions: siguiente adr-NNN libre, status draft, "
             "y exige Contexto/Decisión/Consecuencias (AP-07)",
    )
    # D8 (B4): el proyecto de un ADR o una sesión. Validado contra el registro
    # (AP-63); sin él, `vault_write` lo deriva si el vault registra uno solo.
    parser.add_argument(
        "--project", type=proyecto_registrado("vault_write"),
        help="Proyecto registrado de la nota (solo 03_Decisions y 04_Sessions; "
             "sin él se deriva si el vault registra un único proyecto)",
    )
    # P2b (RDD-8): ADR y Session no tienen `*_save`; sus relaciones tipadas
    # entran por aquí. `--depends_on` para el ADR que se apoya en otro y
    # `--decided_by` para la Session que ejecuta una decisión (ADR-0009).
    parser.add_argument(
        "--depends_on", default=None,
        help="Notas de las que depende, separadas por comas (stem, ruta o [[enlace]]): "
             "se escribe relations.depends_on",
    )
    parser.add_argument(
        "--decided_by", default=None,
        help="Decisiones (ADR) que la originan, separadas por comas (stem, ruta o "
             "[[enlace]]): se escribe relations.decided_by",
    )
    parser.add_argument(
        "--shape",
        choices=list(FORMAS_DE_DOCUMENTO),
        help="Forma documental opcional (estampa document_shape y devuelve shape_review)",
    )

    args = parser.parse_args()

    pins: Dict[str, str] = {}
    for texto in args.version_pinned or []:
        pin = vault_contrato_nota.pin_de_texto(texto)
        if pin is None:
            print(json.dumps(emit_error(
                "vault_write", "INVALID_VALUE",
                f"--version-pinned '{texto}' no tiene la forma paquete@versión",
                pista="Un paquete con ámbito de npm se escribe @scope/pkg@2.1: "
                      "se corta por la última arroba.",
            ), ensure_ascii=False))
            return 1
        pins[pin[0]] = pin[1]

    if args.project and args.folder.replace("\\", "/").split("/")[0] not in (
            "03_Decisions", "04_Sessions"):
        print(json.dumps(emit_error(
            "vault_write", "INVALID_INPUT",
            f"--project solo aplica a 03_Decisions y 04_Sessions, no a {args.folder!r}",
            pista="Las demás notas de proyecto tienen su tool `*_save` con --project.",
        ), ensure_ascii=False))
        return 1

    if args.adr and args.scan_path:
        print(json.dumps(emit_error(
            "vault_write", "CONFLICTING_ARGS",
            "--adr escribe una decisión y --scan-path importa una carpeta: no se combinan",
        ), ensure_ascii=False))
        return 1

    # --scan-path mode: scan directory for .md files

    if args.scan_path:
        scan_dir = Path(args.scan_path)

        if not scan_dir.exists():
            print(
                json.dumps(
                    emit_error("vault_write", "FOLDER_NOT_FOUND", f"scan-path not found: {args.scan_path}"),
                    ensure_ascii=False,
                )
            )

            return 1

        md_files = list(scan_dir.rglob("*.md"))

        written = []

        skipped = []

        meta = args.meta

        if args.meta_file:
            with open(args.meta_file, "r", encoding="utf-8") as f:
                meta = json.load(f)
        if args.agent:
            meta = {**(meta or {}), "agent": args.agent}
        if args.project:
            meta = {**(meta or {}), "project": args.project}
        if pins:
            meta = {**(meta or {}), "version_pinned": pins}
        if args.topic:
            meta = {**(meta or {}), "topic": args.topic}

        for md_file in md_files:
            try:
                file_content = md_file.read_text(encoding="utf-8")

            except Exception as e:
                skipped.append({"file": str(md_file), "reason": str(e)})

                continue

            # Extract title from first # Heading or use filename

            heading_match = _RE_VAULT_WRITE_2.search(file_content)

            title = (
                heading_match.group(1).strip()
                if heading_match
                else md_file.stem.replace("-", " ").replace("_", " ").title()
            )

            # Check if note already exists

            filename = f"{slugify(title)}.md"

            vault_path = _nota_heredada(_raiz() / args.folder / filename, title)

            if vault_path.exists():
                skipped.append(
                    {"file": str(md_file), "reason": "already exists in vault"}
                )

                continue

            result = vault_write(args.folder, title, file_content, args.tags, meta)

            if result["ok"]:
                written.append(result["path"])

            else:
                skipped.append(
                    {"file": str(md_file), "reason": result.get("error", "unknown")}
                )

        scan_result = {
            "ok": True,
            "scanned": len(md_files),
            "written": written,
            "skipped": skipped,
        }

        print(json.dumps(scan_result, indent=2, ensure_ascii=False))

        return 0

    # Standard single-note mode

    if not args.title:
        parser.error("--title is required when --scan-path is not used")

    # Sin --content: actualización solo de frontmatter (vault_write lo valida).
    if args.content is None:
        content = None
    elif args.content.startswith("@file:"):
        file_path = Path(args.content[6:])

        with open(file_path, "r", encoding="utf-8") as f:
            content = f.read()

    else:
        content = args.content

    # Sanitize title and content to fix encoding issues from IA or cross-platform
    title = args.title
    if title:
        # M-P2-3 (revisión adversarial 2026-11-30): el título pasaba por la
        # sanitización de contenido y cualquier cambio era un error, así que
        # «Plan — Q1», «“Cita”» o un título en NFD (macOS) se rechazaban con un
        # mensaje que decía «fueron corregidos». La raya y las comillas son
        # tipografía legítima y NFC no cambia lo que se lee: se normaliza en
        # silencio y solo se rechazan los caracteres de control.
        import unicodedata

        title = unicodedata.normalize("NFC", title)
        de_control = sorted({f"U+{ord(c):04X}" for c in title
                             if unicodedata.category(c) == "Cc"})
        if de_control:
            # `ENCODING_ERROR` es el código del catálogo (AP-52); `fixes` y
            # `suggestion` son lo accionable y viajan junto al envelope.
            limpio = "".join(c for c in title if unicodedata.category(c) != "Cc").strip()
            result = {
                **emit_error(
                    "vault_write",
                    "ENCODING_ERROR",
                    "El título contiene caracteres de control; no se escribió nada.",
                ),
                "fixes": [{"step": "control_chars", "chars": de_control}],
                "suggestion": f"Usa el título sin caracteres de control: {limpio}",
            }
            print(json.dumps(result, indent=2, ensure_ascii=False))
            return 1

    content_fixes: List[Dict[str, Any]] = []
    if content:
        # M-P1-2: el código (fences e inline) no se toca, y lo que se corrigió
        # en la prosa sale en el envelope en vez de perderse en silencio.
        content, content_fixes = sanitize_content(content, dry_run=False)

    meta = args.meta

    if args.meta_file:
        with open(args.meta_file, "r", encoding="utf-8") as f:
            meta = json.load(f)
    if args.agent:
        meta = {**(meta or {}), "agent": args.agent}
    if args.project:
        meta = {**(meta or {}), "project": args.project}
    if pins:
        meta = {**(meta or {}), "version_pinned": pins}
    if args.topic:
        meta = {**(meta or {}), "topic": args.topic}
    if args.shape:
        meta = {**(meta or {}), "document_shape": args.shape}
    relaciones = _relaciones_de_cli(args)
    if relaciones:
        previas = (meta or {}).get("relations")
        meta = {**(meta or {}), "relations": {**(previas if isinstance(previas, dict) else {}),
                                              **relaciones}}

    # D5: los guards de contenido devuelven el envelope a mano; sale canónico.
    escritor = vault_write_adr if args.adr else vault_write
    result = completar_envelope(
        "vault_write", escritor(args.folder, title, content, args.tags, meta))
    if content_fixes and result.get("ok"):
        result["content_fixes"] = content_fixes

    print(json.dumps(result, indent=2, ensure_ascii=False))

    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(wrap_main(main, "vault_write"))
