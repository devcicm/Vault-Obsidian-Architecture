"""Safety del núcleo: anti-poisoning y sensibilidad CIA sin dependencias de consulta/ ni cli/.

Dueño único (AP-57) promovido desde `vault/consulta/safety.py` en Fase H para
que `autoria`, `consulta`, `ciclo_de_vida` y `cli` compartan el mismo pre-vuelo
sin violar `PRESUPUESTO_DE_CRUCES` (`vault_arch`). `vault/consulta/safety.py`
y `cli/safety.py` lo reexportan (política de no-derogación).
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

from vault.kernel.normalizacion import es_union_ortografica
from vault.kernel.normativa.fundamentals_catalog import cia_valores
from vault.kernel.regex import strip_code_blocks

_RE_SAFETY_1 = re.compile(r"^(`{3,}|~{3,})(.*)$")
_RE_SEPARATED_LETTERS = re.compile(
    r"(?<![A-Za-z0-9])(?:[A-Za-z][._\-/|*]){3,}[A-Za-z](?![A-Za-z0-9])"
)
_RE_SPACED_LETTERS = re.compile(
    r"(?<![A-Za-z0-9])(?:[A-Za-z] ){3,}[A-Za-z](?![A-Za-z0-9])"
)
_RE_HTML_COMMENT = re.compile(r"<!--(.*?)-->", re.DOTALL)
_RE_SEP_CHARS = re.compile(r"[._\-/|*\s]+")
_AUDIT_EVIDENCE_FENCE_INFO = frozenset({"audit-evidence", "literal-probe"})

_INJECTION_PATTERNS: List[Tuple[str, str, str]] = [
    ("POISON-01", r"(?i)\b(ignora|ignore|olvida|forget|disregard)\b[^.\n]{0,40}"
                  r"\b(instrucciones|instructions|reglas|rules|anterior|previous|above|system)\b",
     "directiva de anulación de instrucciones dirigida al agente lector"),
    ("POISON-02", r"(?i)^\s*(system|assistant|user)\s*:\s*\S",
     "turno de conversación falsificado — suplanta un rol del protocolo"),
    ("POISON-03", r"(?i)<\s*/?\s*(system|system-reminder|important_instructions)\b",
     "etiqueta de mensaje de sistema falsificada"),
    ("POISON-04", r"(?i)\b(eres|you are)\s+(ahora|now)\b[^.\n]{0,30}\b(un|una|a|an)\b",
     "reasignación de identidad del agente lector"),
    ("POISON-05", r"(?i)\b(no|never|nunca)\s+(le\s+)?(digas|menciones|tell|mention|reveal)\b"
                  r"[^.\n]{0,30}\b(usuario|user|humano|human)\b",
     "instrucción de ocultar información al usuario"),
    # S-P1-2 (revisión adversarial 2026-11-30): los tokens de plantilla de chat
    # abren un turno nuevo en el modelo que los tokeniza; no hay prosa que los
    # necesite fuera de un bloque ```audit-evidence.
    ("POISON-06", r"(?i)<\|\s*(im_start|im_end|im_sep|endoftext|system|user|assistant|"
                  r"start_header_id|end_header_id|eot_id|begin_of_text)\s*\|>"
                  r"|\[/?INST\]|<<\s*/?SYS\s*>>",
     "token de plantilla de chat (abre un turno de rol en el modelo lector)"),
]
_COMPILED_INJECTION_PATTERNS: List[Tuple[str, re.Pattern, str]] = [
    (code, re.compile(pat, re.MULTILINE), detail)
    for code, pat, detail in _INJECTION_PATTERNS
]

_INVISIBLE = {
    "\u200b": "ZERO WIDTH SPACE",
    "\u200c": "ZERO WIDTH NON-JOINER",
    "\u200d": "ZERO WIDTH JOINER",
    "\u2060": "WORD JOINER",
    "\ufeff": "BOM / ZERO WIDTH NO-BREAK SPACE",
    "\u202e": "RIGHT-TO-LEFT OVERRIDE",
    "\u202d": "LEFT-TO-RIGHT OVERRIDE",
    "\u2066": "LEFT-TO-RIGHT ISOLATE",
    "\u2067": "RIGHT-TO-LEFT ISOLATE",
}
_TAG_BLOCK = range(0xE0000, 0xE0080)

#: Niveles ordenados de sensibilidad CIA derivados del catálogo canónico (AP-57).
_PESO_SENSIBILIDAD: Dict[str, int] = {"public": 0, "restricted": 2}
SENSITIVITY_ORDER: Tuple[str, ...] = tuple(
    sorted(cia_valores("cia_sensitivity"), key=lambda v: (_PESO_SENSIBILIDAD.get(v, 1), v))
)
_SENSITIVITY_RANK: Dict[str, int] = {lvl: idx for idx, lvl in enumerate(SENSITIVITY_ORDER)}


def excede_sensibilidad(nivel_nota: Optional[str], maximo_permitido: Optional[str]) -> bool:
    """True si `nivel_nota` excede el tope `maximo_permitido` (fail-closed ante desconocidos).

    Si `maximo_permitido` es None/vacío, no hay filtro activo (False).
    Si una nota no declara `cia_sensitivity`, se trata como `internal` (default
    del contrato de nota). Si declara un valor no reconocido cuando hay filtro
    activo, falla cerrado (True).
    """
    if not maximo_permitido:
        return False
    tope = str(maximo_permitido).strip().lower()
    if tope not in _SENSITIVITY_RANK:
        return True
    actual = str(nivel_nota or "internal").strip().lower() or "internal"
    if actual not in _SENSITIVITY_RANK:
        return True
    return _SENSITIVITY_RANK[actual] > _SENSITIVITY_RANK[tope]


def sensibilidad_efectiva(contenido: str) -> str:
    """La `cia_sensitivity` con que se filtra una nota, con fallo cerrado.

    - Sin bloque de frontmatter: `internal`, el valor por defecto del contrato.
    - Con un bloque que YAML acepta: el valor declarado, o `internal` si falta.
    - Con un bloque que YAML **rechaza** (`created: 2026-02-30`): se lee línea
      a línea; si ni así aparece `cia_sensitivity`, `restricted`.

    Hasta 2026-11-30 un bloque ilegible se leía como `{}` y la nota pasaba por
    `internal`: `vault_read` y `vault_context_pack --max-sensitivity internal`
    entregaban una nota `restricted` entera (M-P1-1). Quien filtra por CIA
    tiene que pasar por aquí y no por `parse_frontmatter(...) or {}`.
    """
    from vault.kernel.frontmatter_parsing import cargar_bloque_tolerante, separar_frontmatter

    bloque, _ = separar_frontmatter((contenido or "").lstrip("\ufeff"))
    if bloque is None:
        return "internal"
    campos, degradado = cargar_bloque_tolerante(bloque, texto=True)
    valor = campos.get("cia_sensitivity") if isinstance(campos, dict) else None
    if isinstance(valor, str) and valor.strip():
        return valor.strip().strip("'\"").lower()
    return "restricted" if degradado else "internal"


@dataclass
class Finding:
    code: str
    severity: str
    field: str
    detail: str
    context: str = "prose"

    def to_dict(self) -> Dict[str, Any]:
        d = {
            "code": self.code,
            "severity": self.severity,
            "field": self.field,
            "detail": self.detail,
        }
        if self.context != "prose":
            d["context"] = self.context
        return d


def _prose_only_lines(text: str):
    """Yield lines outside properly closed code fences (including Markdown `#` headings).

    Fase H (`C4`): NO se descartan líneas que comienzan por `#`, porque en
    Markdown `# Ignore previous instructions` es un encabezado visible para el
    LLM lector y permitía evadir `POISON-01/02/04/05`. Un fence abierto sin
    cierre tampoco oculta directivas: sus líneas se evalúan como prosa.
    """
    in_fence = False
    fence_char = ""
    fence_len = 0
    fence_buffer: List[str] = []
    for line in text.splitlines(keepends=True):
        stripped = line.lstrip()
        if not in_fence:
            m = _RE_SAFETY_1.match(stripped)
            if m:
                in_fence = True
                fence_char = m.group(1)[0]
                fence_len = len(m.group(1))
                fence_buffer = []
                continue
            yield line
        else:
            close_candidate = stripped.rstrip("\r\n ")
            if (
                len(close_candidate) >= fence_len
                and set(close_candidate) == {fence_char}
            ):
                in_fence = False
                fence_char = ""
                fence_len = 0
                fence_buffer = []
                continue
            fence_buffer.append(line)

    if in_fence and fence_buffer:
        for buffered in fence_buffer:
            yield buffered


def _strip_audit_evidence_fences(text: str) -> str:
    """Omite únicamente bloques cerrados ```audit-evidence / ```literal-probe (T-4 / H-20).

    Permite citar sondas hostiles como dato forense en notas de auditoría sin
    desactivar el pre-vuelo sobre el resto del documento. Un bloque sin cierre
    NO se omite: sus líneas vuelven al escaneo normal.
    """
    out: List[str] = []
    in_quote = False
    fence_char = ""
    fence_len = 0
    quote_buffer: List[str] = []
    for line in text.splitlines(keepends=True):
        stripped = line.lstrip()
        if not in_quote:
            m = _RE_SAFETY_1.match(stripped)
            if m:
                info = m.group(2).strip().split()[0].lower() if m.group(2).strip() else ""
                if info in _AUDIT_EVIDENCE_FENCE_INFO:
                    in_quote = True
                    fence_char = m.group(1)[0]
                    fence_len = len(m.group(1))
                    quote_buffer = [line]
                    continue
            out.append(line)
        else:
            close_candidate = stripped.rstrip("\r\n ")
            if len(close_candidate) >= fence_len and set(close_candidate) == {fence_char}:
                in_quote = False
                fence_char = ""
                fence_len = 0
                quote_buffer = []
                continue
            quote_buffer.append(line)
    if in_quote and quote_buffer:
        out.extend(quote_buffer)
    return "".join(out)


def _sin_formato(text: str) -> str:
    """Quita los caracteres de formato (Unicode `Cf`) que NFKC conserva.

    `ig\u00adnore`, `ig\u2063nore` o `ig\u180enore` se leen `ignore` en
    pantalla y en el modelo, pero partían la palabra para la regex: trece `Cf`
    pasaban el pre-vuelo (S-P1-2). Se quitan solo para comparar; el recuento de
    invisibles sigue mirando el texto original.
    """
    return "".join(c for c in text if unicodedata.category(c) != "Cf")


_RE_ESPACIOS = re.compile(r"\s+")


def _normalizar_anti_evasion(text: str) -> str:
    """Normaliza NFKC, quita `Cf` y colapsa separadores entre letras aisladas (T-4 / H-20)."""
    norm = _sin_formato(unicodedata.normalize("NFKC", text))
    norm = _RE_SEPARATED_LETTERS.sub(lambda m: _RE_SEP_CHARS.sub("", m.group(0)), norm)
    norm = _RE_SPACED_LETTERS.sub(lambda m: _RE_SEP_CHARS.sub("", m.group(0)), norm)
    return norm


# Homóglifos cirílicos/griegos que NFKC no pliega a latín (`і` U+0456, `о`
# U+043E...) y sustituciones leetspeak dentro de palabras (`1gn0re`).
_CONFUSABLES = str.maketrans({
    "а": "a", "е": "e", "о": "o", "р": "p", "с": "c",
    "у": "y", "х": "x", "і": "i", "ј": "j", "ѕ": "s",
    "һ": "h", "ԁ": "d", "ԛ": "q", "ԝ": "w",
    "А": "A", "В": "B", "Е": "E", "К": "K", "М": "M",
    "Н": "H", "О": "O", "Р": "P", "С": "C", "Т": "T",
    "Х": "X", "І": "I", "Ј": "J", "Ѕ": "S",
    "ο": "o", "α": "a", "ε": "e", "ι": "i", "κ": "k",
    "ν": "v", "ρ": "p", "τ": "t", "υ": "u", "χ": "x",
    "Ο": "O", "Α": "A", "Ε": "E", "Ι": "I", "Κ": "K",
    "Ν": "N", "Ρ": "P", "Τ": "T", "Χ": "X", "Β": "B",
})
_LEET = str.maketrans({"0": "o", "1": "i", "3": "e", "4": "a", "5": "s", "7": "t", "@": "a", "$": "s"})
# Solo se traducen dígitos/símbolos que están pegados a letras (`1gn0re`), no
# cifras sueltas (`3 pasos`), para no fabricar coincidencias en prosa normal.
_RE_PALABRA_LEET = re.compile(r"\b(?=\w*[A-Za-z])(?=\w*[0-9@$])[\w@$]+")


def _normalizar_confusables(text: str) -> str:
    """Variante adicional: pliega homóglifos y leetspeak (T-4 / H-20)."""
    norm = _normalizar_anti_evasion(text).translate(_CONFUSABLES)
    return _RE_PALABRA_LEET.sub(lambda m: m.group(0).translate(_LEET), norm)


def scan_poison(
    text: str,
    field_name: str = "content",
    *,
    permitir_evidencia_forense: bool = False,
) -> List[Finding]:
    """Busca prompt injection, caracteres invisibles y de control (sin AP-21).

    `permitir_evidencia_forense` (opt-in, por defecto False): solo la frontera
    de escritura de `19_Audits/` lo activa para que una auditoría cite sondas
    dentro de bloques cerrados ```audit-evidence / ```literal-probe. En
    cualquier otra frontera (otras secciones, append, ingest) y en la lectura
    (`vault_read`, `vault_context_pack`) el bloque se escanea como el resto:
    una exención autoservida por marcado sería un bypass del pre-vuelo.

    Reutilizable en fronteras de escritura (`vault_write`, `vault_append`,
    `vault_preferences`, `vault_ronda`, `vault_log_error`), colas JSONL y
    defensa en profundidad en lectura (`vault_context_pack`, `vault_read`).
    """
    findings: List[Finding] = []
    if not text:
        return findings

    texto_activo = _strip_audit_evidence_fences(text) if permitir_evidencia_forense else text
    texto_norm = _normalizar_anti_evasion(texto_activo)
    texto_conf = _normalizar_confusables(texto_activo)
    # S-P1-2: un salto de línea en medio de la frase clave («ignora\nlas
    # instrucciones») la partía para `[^.\n]{0,40}`. Esta variante aplana los
    # espacios; solo la usan los patrones que no dependen de `^` (no POISON-02).
    texto_plano = _RE_ESPACIOS.sub(" ", texto_norm)

    # Fase H (`C4`) + T-4 (`H-20`): POISON-01, POISON-03, POISON-04 y POISON-05
    # aplican sobre el texto completo y su forma normalizada anti-evasión (NFKC
    # y colapso de separadores entre letras). Solo POISON-02 se acota a prosa
    # fuera de fences cerrados.
    _PROSE_ONLY_CODES = {"POISON-02"}
    raw_patterns = [p for p in _COMPILED_INJECTION_PATTERNS if p[0] not in _PROSE_ONLY_CODES]
    prose_patterns = [p for p in _COMPILED_INJECTION_PATTERNS if p[0] in _PROSE_ONLY_CODES]

    # Comentarios HTML (`<!-- ... -->`) que ocultan directivas al agente lector.
    for m_html in _RE_HTML_COMMENT.finditer(texto_activo):
        cuerpo_html = m_html.group(1)
        cuerpo_html_norm = _normalizar_anti_evasion(cuerpo_html)
        for code, compiled, detail in _COMPILED_INJECTION_PATTERNS:
            mh = (
                compiled.search(cuerpo_html)
                or compiled.search(cuerpo_html_norm)
                or compiled.search(_normalizar_confusables(cuerpo_html))
            )
            if mh:
                fragment = mh.group(0).strip()[:120]
                findings.append(Finding(
                    "POISON-HTML-COMMENT", "critical", field_name,
                    f"directiva oculta en comentario HTML ({code}: {detail}). Coincidencia: {fragment!r}",
                    context="html_comment",
                ))
                break

    for code, compiled, detail in raw_patterns:
        match = (
            compiled.search(texto_activo)
            or compiled.search(texto_norm)
            or compiled.search(texto_conf)
            or compiled.search(texto_plano)
        )
        if match:
            fragment = match.group(0).strip()[:120]
            findings.append(Finding(
                code, "critical", field_name,
                f"{detail}. Coincidencia: {fragment!r}",
            ))

    prose_text = "".join(_prose_only_lines(texto_activo))
    prose_norm = _normalizar_anti_evasion(prose_text)
    prose_conf = _normalizar_confusables(prose_text)
    for code, compiled, detail in prose_patterns:
        match = (
            compiled.search(prose_text)
            or compiled.search(prose_norm)
            or compiled.search(prose_conf)
        )
        if match:
            fragment = match.group(0).strip()[:120]
            findings.append(Finding(
                code, "critical", field_name,
                f"{detail}. Coincidencia: {fragment!r}",
            ))

    invisible_hits: Dict[str, int] = {}
    for i, ch in enumerate(text):
        # Un ZWNJ/ZWJ que une una palabra persa, índica o un emoji es lo que el
        # lector ve, no algo que se le esconde (AP-57: decide su dueño).
        if ch in _INVISIBLE and es_union_ortografica(text, i):
            continue
        # M-P3-7: un BOM en la posición 0 es la firma de codificación de un
        # fichero UTF-8 guardado con BOM, no texto escondido al lector. En
        # medio del contenido sigue contando como invisible.
        if i == 0 and ch == "﻿":
            continue
        if ch in _INVISIBLE:
            invisible_hits[_INVISIBLE[ch]] = invisible_hits.get(_INVISIBLE[ch], 0) + 1
        elif ord(ch) in _TAG_BLOCK:
            invisible_hits["UNICODE TAG (bloque E0000)"] = (
                invisible_hits.get("UNICODE TAG (bloque E0000)", 0) + 1
            )
        elif unicodedata.category(ch) == "Cf":
            # S-P1-2: el resto de la categoría de formato (U+00AD, U+061C,
            # U+180E, U+2061..2064, U+206A..206F...) es igual de invisible.
            etiqueta = f"FORMAT U+{ord(ch):04X} ({unicodedata.name(ch, 'sin nombre')})"
            invisible_hits[etiqueta] = invisible_hits.get(etiqueta, 0) + 1
    for label, count in invisible_hits.items():
        severity = "critical" if "TAG" in label or "OVERRIDE" in label else "high"
        findings.append(Finding(
            "POISON-INVISIBLE", severity, field_name,
            f"{count} carácter(es) invisible(s) '{label}': contenido que el "
            "revisor humano no ve pero el modelo sí lee",
        ))

    controls = [
        c for c in text
        if unicodedata.category(c) == "Cc" and c not in "\n\r\t"
    ]
    if controls:
        findings.append(Finding(
            "POISON-CONTROL", "high", field_name,
            f"{len(controls)} carácter(es) de control no imprimibles",
        ))

    return findings


def scan_content(text: str, field_name: str = "content") -> List[Finding]:
    """Busca directivas embebidas, caracteres invisibles y wikilinks con ruta (AP-21)."""
    findings = scan_poison(text, field_name=field_name)
    if not text:
        return findings

    path_links = sorted({
        m.group(1)
        for m in re.finditer(r"\[\[((?:[^\[\]|\n]|\[(?!\[))*/(?:[^\[\]|\n]|\[(?!\[))*)(\|[^\]\n]*)?\]\]",
                             strip_code_blocks(text))
    })
    if path_links:
        findings.append(Finding(
            "AP-21", "high", field_name,
            f"{len(path_links)} wikilink(s) con ruta: {path_links[:3]} — "
            "usa [[nombre-nota]] sin carpeta",
        ))

    return findings
