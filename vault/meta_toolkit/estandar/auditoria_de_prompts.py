"""Auditoría del texto de las skills como prompt (RSC-3, plan 2026-11-30).

Los tests `test_skills_*` comprueban la forma de una skill: versión, flags y
comandos. Nada miraba el texto como lo que es, un prompt que un agente carga
entero. Esta hoja mide cuatro defectos que cuestan tokens o confunden:

- `skill_modelo_retirado`: cita un ID de modelo que ya no se sirve. El agente
  lo copia a una llamada y falla.
- `skill_frase_historica`: narra la historia del texto («antes se usaba»,
  «hasta v40»). Al agente le sirve la regla vigente; la historia vive en el
  changelog y en las versiones congeladas `SKILL-vX.Y.md`.
- `skill_enlace_a_skill_inexistente`: menciona `agent/skills/<id>/` o
  `../<id>/SKILL.md` de una skill que no existe. Los enlaces Markdown
  relativos ya los mide `enlaces_relativos_rotos`; esta regla cubre la
  mención en texto o en código, que aquella no ve.
- `skill_bloque_sin_cerrar`: número impar de vallas ```` ``` ```` en la
  columna 0. Todo lo que sigue se lee como código.

Solo se audita la versión vigente (`SKILL.md`). Las copias congeladas
`SKILL-vX.Y.md` son historia por diseño y no se reescriben (no-derogación).

**Excepción declarada.** Una línea se exime con
`<!-- prompt-audit: allow <regla> — <motivo> -->` en la misma línea. Sin motivo
la excepción es en sí un hallazgo (`skill_excepcion_sin_motivo`): una
excepción que no dice por qué no se puede revisar.

Hoja sin I/O salvo `auditar_skills`, que lee el árbol que se le da.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Dict, Iterable, List, Optional

__all__ = [
    "MODELOS_RETIRADOS", "REVISION_MODELOS", "REGLAS",
    "auditar_texto", "auditar_skills",
]

#: IDs de modelo que el proveedor ya no sirve. Una sola constante, con fecha de
#: revisión: la lista envejece y quien la amplíe tiene que saber desde cuándo
#: no se miró. Se compara como prefijo de palabra, sin distinguir mayúsculas.
REVISION_MODELOS = "2026-11-30"
MODELOS_RETIRADOS = (
    "claude-instant",
    "claude-1",
    "claude-2",
    "claude-3-sonnet-20240229",
    "claude-3-opus-20240229",
    "claude-3-5-sonnet-20240620",
    "claude-3-5-sonnet-20241022",
    "text-davinci",
    "code-davinci",
    "gpt-3.5-turbo-0301",
    "gpt-4-0314",
)

REGLAS = (
    "skill_modelo_retirado",
    "skill_frase_historica",
    "skill_enlace_a_skill_inexistente",
    "skill_bloque_sin_cerrar",
    "skill_excepcion_sin_motivo",
)

_RE_MODELO = re.compile(
    # Un ID retirado admite su sufijo de versión (`claude-2.1`,
    # `claude-instant-1.2`) y nada más: `claude-2-pasos` no es un modelo.
    r"(?<![\w.-])((?:" + "|".join(re.escape(m) for m in MODELOS_RETIRADOS)
    + r")(?:[.-]\d+)*)(?![\w-])",
    re.IGNORECASE,
)
#: Frases que narran el pasado del texto. Estrechas a propósito: «previously
#: generated» describe un artefacto, no la historia de la skill (medido en
#: vault-ingest), y no debe saltar.
_RE_HISTORIA = re.compile(
    r"\b(?:antes\s+(?:se\s+usaba|era|hab[ií]a)|ya\s+no\s+se\s+usa|anteriormente"
    r"|en\s+versiones\s+anteriores|hasta\s+v\d+(?:\.\d+)*|used\s+to\b"
    r"|previously\s+(?:was|were|used|did|had)\b|no\s+longer\s+(?:used|supported))",
    re.IGNORECASE,
)
_RE_SKILL_CITADA = re.compile(
    r"(?:agent[/\\]skills[/\\]|\.\.[/\\])(?P<id>[a-z0-9][a-z0-9-]*)[/\\]SKILL(?:-v[\d.]+)?\.md"
)
_RE_EXCEPCION = re.compile(
    r"<!--\s*prompt-audit:\s*allow\s+(?P<regla>[a-z_]+)\s*(?:[—:-]+\s*(?P<motivo>[^>]*?))?\s*-->"
)


def _excepciones(linea: str) -> Dict[str, bool]:
    """Reglas eximidas en la línea → si la excepción trae motivo."""
    return {m.group("regla"): bool((m.group("motivo") or "").strip())
            for m in _RE_EXCEPCION.finditer(linea)}


def auditar_texto(texto: str, ruta: str, skills_existentes: Iterable[str]) -> List[Dict]:
    """Hallazgos de un `SKILL.md`. `ruta` solo se usa para el informe."""
    existentes = set(skills_existentes)
    hallazgos: List[Dict] = []

    def _anotar(regla: str, n: int, detalle: str, exenciones: Dict[str, bool]) -> None:
        if exenciones.get(regla):
            return
        hallazgos.append({"kind": regla, "detail": f"{ruta}:{n}: {detalle}"})

    vallas = 0
    for n, linea in enumerate(texto.splitlines(), 1):
        exenciones = _excepciones(linea)
        for regla, con_motivo in exenciones.items():
            if not con_motivo:
                hallazgos.append({"kind": "skill_excepcion_sin_motivo",
                                  "detail": f"{ruta}:{n}: allow {regla} sin motivo"})
        if linea.startswith("```"):
            vallas += 1
        for m in _RE_MODELO.finditer(linea):
            _anotar("skill_modelo_retirado", n, m.group(1), exenciones)
        m = _RE_HISTORIA.search(linea)
        if m:
            _anotar("skill_frase_historica", n, m.group(0), exenciones)
        for m in _RE_SKILL_CITADA.finditer(linea):
            if m.group("id") not in existentes:
                _anotar("skill_enlace_a_skill_inexistente", n, m.group(0), exenciones)
    if vallas % 2:
        hallazgos.append({"kind": "skill_bloque_sin_cerrar",
                          "detail": f"{ruta}: {vallas} vallas ``` en la columna 0"})
    return hallazgos


def auditar_skills(raiz_skills: Path, repo: Optional[Path] = None) -> List[Dict]:
    """Audita cada `<raiz_skills>/<id>/SKILL.md` vigente."""
    if not raiz_skills.is_dir():
        return []
    carpetas = sorted(p for p in raiz_skills.iterdir() if p.is_dir())
    existentes = [p.name for p in carpetas]
    hallazgos: List[Dict] = []
    for carpeta in carpetas:
        skill = carpeta / "SKILL.md"
        if not skill.is_file():
            continue
        ruta = skill.relative_to(repo).as_posix() if repo else skill.as_posix()
        hallazgos.extend(auditar_texto(skill.read_text(encoding="utf-8"), ruta, existentes))
    return hallazgos
