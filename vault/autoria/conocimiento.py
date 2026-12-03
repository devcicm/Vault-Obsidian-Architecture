"""Persistencia y recuperación directa de conocimiento Markdown.

Este módulo es la implementación estable del par ``vault_knowledge_save`` /
``vault_knowledge_get``. El índice de búsqueda histórico es una proyección:
la autoridad para recuperar conocimiento es el Markdown de ``07_Knowledge``.
Por eso esta frontera recibe la raíz explícitamente y no importa ``scripts``.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from vault.kernel import tiempo as _tiempo  # noqa: E402
from pathlib import Path
from typing import Any, Callable, Dict, List, Mapping, Optional, Union

import yaml

from .frontmatter import Frontmatter, firmante
from ..kernel.bloqueo import adquirir, rutas_de_lock, soltar
from ..kernel.contenido import abre_con_h1, con_titulo, nota_escalonada, profundidad_de_nota
from ..kernel.errores import construir_error
from ..kernel.escritura import escritura_atomica
from ..kernel.frontmatter_escritura import conservar_nota_generada
from ..kernel.frontmatter_parsing import (
    FrontmatterParseError,
    parse_frontmatter_robust as _canon_parse_fm,
    parse_frontmatter_with_body,
)
from ..kernel.normalizacion import clave_de_equivalencia, slugify_strict
from ..kernel.proyectos import pertenencia_en
from ..kernel.indices_structural import describir_reserva, es_nombre_reservado

CATEGORIES = (
    "glossary", "api", "concept", "business-rule", "config", "dependency", "framework",
)
CATEGORY_FOLDERS = {
    "glossary": "glossary", "api": "apis", "concept": "concepts",
    "business-rule": "business-rules", "config": "configs",
    "dependency": "dependencies", "framework": "frameworks",
}


def _timestamp() -> str:
    return _tiempo.instante()


def _contained(root: Path, path: Path) -> Path:
    root = root.resolve()
    path = path.resolve()
    try:
        path.relative_to(root)
    except ValueError as exc:
        raise ValueError("INVALID_PATH: el destino cae fuera del runtime") from exc
    return path


class _FileLock:
    """Bloqueo exclusivo por nota: el mismo lock que `vault_fs.file_lock`.

    Crea .locks/<nombre>.md.lock dentro del vault. Ruta, alta de `.locks/`,
    retirada y, desde v41.3, el bucle de adquisición vienen de
    `vault.kernel.bloqueo`, compartidos con `vault_fs.file_lock`: escritos aquí
    por separado divergieron tres veces (dd593d0, ad5b10b y el bucle sin
    recuperación de huérfanos). Este módulo no importa `scripts/`.
    """

    def __init__(self, note_path: Path, timeout: float = 30.0) -> None:
        self._note_path = note_path
        self._lock_root, self._lock = rutas_de_lock(note_path)
        self._timeout = timeout

    def acquire(self) -> None:
        # El bucle es `vault.kernel.bloqueo.adquirir` (v41.3): el que había
        # aquí no recuperaba un lock huérfano ni escribía `owner.json`.
        try:
            self._token = adquirir(self._note_path, self._timeout)
        except TimeoutError:
            raise TimeoutError(
                f"timeout acquiring lock for {self._note_path} after {self._timeout}s"
            ) from None

    def release(self) -> None:
        soltar(self._note_path, getattr(self, "_token", ""))

    def __enter__(self) -> "_FileLock":
        self.acquire()
        return self

    def __exit__(self, *_: Any) -> None:
        self.release()


def _validate_frontmatter(text: str) -> None:
    """Lanza ValueError si el texto no tiene frontmatter parseable."""
    try:
        parse_frontmatter_with_body(text)
    except FrontmatterParseError as exc:
        raise ValueError(f"FRONTMATTER_PARSE_ERROR: {exc}") from exc


def _atomic_write(path: Path, text: str) -> None:
    """Valida la nota y delega el mecanismo al primitive compartido."""
    _validate_frontmatter(text)
    escritura_atomica(path, text, encoding="utf-8")


def _render(category: str, title: str, content: str, project: Optional[str],
            tags: Optional[List[str]], related: Optional[List[str]],
            existing_id: Optional[str] = None,
            existing_createdAt: Optional[str] = None,
            agent: Optional[str] = None,
            tipo: Optional[str] = None,
            topic: Optional[List[str]] = None) -> str:
    timestamp = _timestamp()
    frontmatter = Frontmatter()
    frontmatter.set("title", title)
    frontmatter.set("id", existing_id or str(uuid.uuid4()))
    # El tipo lo inyecta el adaptador desde `vault_registry.SECTION_TYPES`: la
    # implementación instalada no importa el registro (ver query_parse._sections).
    if tipo:
        frontmatter.set("type", tipo)
    frontmatter.set("category", category)
    frontmatter.set("status", "draft")
    frontmatter.set("createdAt", existing_createdAt or timestamp)
    frontmatter.set("updatedAt", timestamp)
    if project:
        frontmatter.set("project", project)
    if tags:
        frontmatter.set("tags", tags)
    # ADR-0020: de qué trata el recuerdo; ni su categoría ni su proyecto.
    if topic:
        frontmatter.set("topic", list(topic))
    if related:
        frontmatter.set("related", related)
    frontmatter.set("cia_integrity", "medium")
    frontmatter.set("cia_availability", "medium")
    frontmatter.set("cia_sensitivity", "internal")
    frontmatter.set("agent", firmante(agent))
    if category in ("dependency", "framework"):
        parts = [f"# {title}\n",f"\n**Propósito:** {content}\n", "\n**Caveats:** *(pendiente de documentar)*\n"]
        body = "\n".join(parts)
    else:
        body = content
    if related and category not in ("dependency", "framework"):
        body += "\n\n## Relacionado\n\n" + " ".join(f"[[{item}]]" for item in related)
    # CN-04: la nota abre con su título como H1 (el dueño no duplica uno que ya esté).
    titulado = con_titulo(title, body)
    if profundidad_de_nota(titulado)["tiene_lead"]:
        return frontmatter.render() + "\n\n" + titulado
    # nota-escalonada S4: content that does not open with a lead of its own
    # gets one built from the arguments of the save, between its H1 and the
    # content; the content itself is kept as it came.
    lead = f"{title} es una nota de conocimiento de categoría {category}"
    if project:
        lead += f" del proyecto {project}"
    lead += (". Esta nota se guardó con `vault_knowledge_save` y vive en la sección "
             "de conocimiento del vault")
    lead += (f"; se relaciona con {len(related)} notas, enlazadas en Relacionado."
             if related and category not in ("dependency", "framework") else ".")
    cabeza = nota_escalonada("", lead).strip()
    primera, _, resto = titulado.lstrip("\n").partition("\n")
    if abre_con_h1(primera):
        titulado = primera + "\n\n" + cabeza + "\n\n" + resto.lstrip("\n")
    else:
        titulado = cabeza + "\n\n" + titulado.lstrip("\n")
    return frontmatter.render() + "\n\n" + titulado


def guardar_conocimiento(
    root: Union[str, Path],
    category: str,
    title: str,
    content: str,
    project: Optional[str] = None,
    tags: Optional[List[str]] = None,
    related: Optional[List[str]] = None,
    *,
    writer: Optional[Callable[[Path, str], None]] = None,
    report: Optional[Callable[[], Mapping[str, Any]]] = None,
    agent: Optional[str] = None,
    tipo: Optional[str] = None,
    topic: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Persiste una nota canónica; el adaptador legacy puede inyectar su I/O.

    FL-01: verificación de identidad antes de escribir.
    Identidad = category + slug(título). Si existe una nota con el mismo slug
    y distinto project → IDENTITY_CONFLICT. Proyecto ausente en ambas
    escrituras → actualización intencional (misma identidad).
    """
    category = category.lower().replace(" ", "-")
    if category not in CATEGORIES:
        return construir_error(
            "vault_knowledge_save", "INVALID_VALUE",
            f"Categoría inválida: {category}. Válidas: {list(CATEGORIES)}"
        )
    try:
        runtime = Path(root).resolve()
        if not runtime.is_dir():
            raise ValueError("runtime inexistente o no es directorio")
        filename = slugify_strict(str(title or ""))
        if not filename:
            raise ValueError("el título no produce un nombre de nota válido")
        if es_nombre_reservado(filename):
            return construir_error(
                "vault_knowledge_save", "RESERVED_NAME",
                f"El título '{title}' produce el archivo '{filename}.md': "
                f"{describir_reserva(filename)}. Usar otro título."
            )
        path = _contained(
            runtime,
            runtime / "07_Knowledge" / CATEGORY_FOLDERS[category] / f"{filename}.md"
        )
    except ValueError as exc:
        return construir_error("vault_knowledge_save", "FILE_WRITE_ERROR", str(exc))

    with _FileLock(path, timeout=30.0):
        existing_project = None
        existing_title = None
        existing_id = None
        existing_createdAt = None
        existing_topic = None
        existing_legible = False

        if path.exists():
            try:
                raw = path.read_text(encoding="utf-8")
                fm, _ = parse_frontmatter_with_body(raw)
                existing_project = fm.get("project")
                existing_title = fm.get("title")
                existing_id = fm.get("id")
                existing_createdAt = fm.get("createdAt")
                existing_topic = fm.get("topic")
                existing_legible = True
            except UnicodeDecodeError:
                return construir_error(
                    "vault_knowledge_save", "IDENTITY_CONFLICT",
                    f"archivo no legible: {path.name}",
                    extra={"path": path.relative_to(runtime).as_posix()}
                )
            except (yaml.YAMLError, RecursionError, FrontmatterParseError):
                existing_legible = False

        if path.exists() and not existing_legible:
            return construir_error(
                "vault_knowledge_save", "IDENTITY_CONFLICT",
                f"el archivo '{filename}' tiene frontmatter que no es un objeto YAML",
                extra={"path": path.relative_to(runtime).as_posix()}
            )

        # Título diferente en mismo archivo → conflicto. Un archivo sin frontmatter
        # tiene existing_title=None; si el título intentado es no-None → conflicto.
        # «Mismo título» se decide con la clave de equivalencia del kernel, no con
        # el slug (haría iguales C++ y C#) ni con == (haría distintos "Mi Title"
        # y "MI  TITLE"). Ver vault/kernel/normalizacion.py.
        if existing_legible and clave_de_equivalencia(existing_title) != clave_de_equivalencia(title):
            return construir_error(
                "vault_knowledge_save", "IDENTITY_CONFLICT",
                f"el archivo '{filename}' ya existe "
                + (f"con título '{existing_title}'" if existing_title is not None
                   else "sin `title:` en el frontmatter"),
                extra={
                    "path": path.relative_to(runtime).as_posix(),
                    "conflict_title": existing_title,
                    "attempted_title": title,
                }
            )

        if existing_legible and (existing_project or None) != (project or None):
            return construir_error(
                "vault_knowledge_save", "IDENTITY_CONFLICT",
                f"el slug '{filename}' ya existe "
                + (f"con project='{existing_project}'" if existing_project
                   else "sin `project:` en el frontmatter"),
                extra={
                    "path": path.relative_to(runtime).as_posix(),
                    "conflict_project": existing_project,
                    "attempted_project": project,
                }
            )

        text = _render(category, title, content, project, tags, related,
                       existing_id=existing_id, existing_createdAt=existing_createdAt,
                       agent=agent, tipo=tipo,
                       # Re-guardar sin `topic` conserva el que ya tenía la nota.
                       topic=topic if topic else (
                           existing_topic if isinstance(existing_topic, list) else None))
        # ADR-0007 (P1b del plan de cierre): `owner` y `origin` como los
        # demás `*_save`; esta tool arma su propio bloque y se quedaba fuera.
        # Re-guardar conserva los que ya había en disco.
        from .nota_de_dominio import completar_identidad
        previo = path.read_text(encoding="utf-8") if path.exists() else None
        text = completar_identidad(text, previo)
        # Mismo cuerpo ⇒ misma nota (v41.12): el re-guardado idéntico solo
        # movía `updatedAt`, y el C3 del auditor lo daba por reescritura.
        text = conservar_nota_generada(path, text)

        try:
            (writer or _atomic_write)(path, text)
        except (OSError, ValueError) as exc:
            return construir_error("vault_knowledge_save", "FILE_WRITE_ERROR", str(exc))

    payload: Dict[str, Any] = {
        "ok": True,
        "path": path.relative_to(runtime).as_posix(),
        "category": category,
        "title": title,
        "message": f"Knowledge note saved to {CATEGORY_FOLDERS[category]}/",
    }
    if report:
        payload = {**payload, **dict(report())}
    return payload


def _score(metadata: Mapping[str, Any], body: str, query: str,
           category: Optional[str], es_del: Optional[Callable[[object], bool]]) -> int:
    if category and str(metadata.get("category", "")).lower() != category.lower():
        return 0
    # El predicado único de AP-63: un `project: Mi API` escrito antes del
    # registro sigue siendo de `mi-api`.
    if es_del and not es_del(metadata.get("project")):
        return 0
    query = query.lower()
    title = str(metadata.get("title", "")).lower()
    body_lower = body.lower()
    score = 40 if query in title else 0
    score += 20 if query in body_lower else 0
    for word in query.split():
        score += 4 if word in title else 0
        score += 1 if word in body_lower else 0
    return score


def recuperar_conocimiento(
    root: Union[str, Path],
    query: str,
    category: Optional[str] = None,
    project: Optional[str] = None,
    limit: int = 10,
) -> Dict[str, Any]:
    """Recupera desde Markdown, sin hacer de un índice una autoridad."""
    try:
        runtime = Path(root).resolve()
        directory = _contained(runtime, runtime / "07_Knowledge")
        if not runtime.is_dir() or not directory.is_dir():
            raise ValueError("runtime sin 07_Knowledge")
    except ValueError as exc:
        return construir_error("vault_knowledge_get", "VAULT_NOT_FOUND", str(exc))

    matches: List[tuple[int, Path, Dict[str, Any], str]] = []
    unreadable: List[Dict[str, Any]] = []

    # AP-57: el dueño del criterio "esto es un índice" es
    from ..kernel.indices_structural import RESERVED_INDEX_NAMES

    es_del = pertenencia_en(runtime, project) if project else None

    for path in directory.rglob("*.md"):
        if path.name.lower() in RESERVED_INDEX_NAMES:
            continue
        try:
            raw = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            unreadable.append({"path": path.relative_to(runtime).as_posix(), "reason": str(exc)})
            continue

        fm, body, parse_ok, error_msg = _canon_parse_fm(raw)
        if not parse_ok:
            unreadable.append({"path": path.relative_to(runtime).as_posix(), "reason": error_msg})
            continue

        score = _score(fm, body, query, category, es_del)
        if score:
            matches.append((score, path, fm, body))

    matches.sort(key=lambda item: (-item[0], item[1].as_posix()))
    results = [
        {
            "path": path.relative_to(runtime).as_posix(),
            "title": str(data.get("title", path.stem)),
            "category": str(data.get("category", "")),
            "score": score,
        }
        for score, path, data, _ in matches[:limit]
    ]

    warnings: List[str] = []
    if unreadable:
        warnings.append(
            f"Notas no procesables ({len(unreadable)}): "
            + ", ".join(u["path"] for u in unreadable)
        )

    response: Dict[str, Any] = {
        "ok": True,
        "query": query,
        "category": category,
        "project": project,
        "total": len(matches),
        "results": results,
        "warnings": warnings,
    }

    if unreadable:
        response["unreadable_files"] = unreadable
        response["unreadable_count"] = len(unreadable)

    if len(matches) == 1 and matches[0][0] >= 60:
        score, path, data, body = matches[0]
        response.update({
            "autoRead": True,
            "topMatch": {
                "path": path.relative_to(runtime).as_posix(),
                "title": str(data.get("title", path.stem)),
                "score": score,
            },
            "topContent": body.strip(),
        })

    return response
