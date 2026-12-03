"""La escritura de una nota de dominio: una sola frontera para los `*_save` (PR-G1).

Antes cada `*_save` de dominio hacía `atomic_write_text(p,
conservar_nota_generada(...))` y nada más. La auditoría de gobierno
(`docs/AUDITORIA-DE-GOBIERNO.md`) midió lo que eso dejaba fuera y que
`vault_write` sí hacía:

- **G-03** — re-guardar tapaba la nota sin dejar versión en `.history/`.
- **G-04** — la nota escrita dentro de una ronda abierta no llevaba `round_id`,
  así que la ronda no la veía.

El veneno (G-01) no se mira aquí sino en `vault_io.atomic_write_text`, que es
por donde pasan todos los escritores; aquí solo se adelanta su comprobación para
no versionar una escritura que se va a rechazar.

Vive en Autoría y no en `vault_io` porque leer la ronda es de Autoría
(`vault.autoria.ronda`) y el núcleo no depende del dominio: el gancho habría
sido un cruce kernel → autoría que `vault_arch` no presupuesta. Los `*_save`
de dominio que lo usan son de este mismo contexto.
"""

from __future__ import annotations

import re
import sys
from contextvars import ContextVar
from pathlib import Path
from typing import Any, Dict, Iterable, Optional, Tuple

from vault_io import (
    atomic_write_text,
    exigir_sin_veneno_nuevo,
    file_lock,
    get_vault_root,
    guardar_version_actual,
    owner_por_defecto,
)

from ..kernel.frontmatter_escritura import Frontmatter, conservar_nota_generada
from ..kernel.frontmatter_parsing import (
    FrontmatterParseError,
    parse_frontmatter_with_body,
    separar_frontmatter,
)
from .ronda import round_id_activo
from ..kernel.registry import ORIGENES_DE_NOTA, OWNER_SIN_ASIGNAR
from ..kernel.entorno import agente_por_defecto

_RE_LINEA_ROUND_ID = re.compile(r"(?m)^round_id:[^\n]*\n?")
_RE_SECCION = re.compile(r"(?m)^## (?P<titulo>[^\n]+)\n")


# ── La nota que ya está en disco (G-02, G-03 segunda mitad) ─────────────────


class NotaPrevia:
    """Lo que la nota previa dice: frontmatter y secciones `## …`.

    Sirve a dos preguntas que antes nadie hacía al re-guardar: de qué estado
    viene la nota (para juzgar la transición, AP-41) y qué valor tenía un campo
    que esta llamada no pasó (ADR de campos conservados: un campo no pasado
    conserva el valor previo; pasarlo vacío lo borra).
    """

    def __init__(self, fm: Optional[dict] = None, cuerpo: str = "",
                 cabecera: str = "") -> None:
        self.fm = fm or {}
        self.cuerpo = cuerpo
        self.cabecera = cabecera
        self.secciones = _secciones(cuerpo)

    @classmethod
    def leer(cls, path: Path) -> Optional["NotaPrevia"]:
        from ..kernel.frontmatter_parsing import (
            FrontmatterParseError, parse_frontmatter_with_body,
        )

        try:
            texto = Path(path).read_text(encoding="utf-8")
            fm, cuerpo = parse_frontmatter_with_body(texto)
        except (OSError, UnicodeDecodeError, FrontmatterParseError):
            return None
        fin = texto.find("\n---", 3) if texto.startswith("---") else -1
        cabecera = texto[: fin + 1] if fin != -1 else ""
        return cls(fm if isinstance(fm, dict) else {}, cuerpo or "", cabecera)

    def campo(self, clave: str) -> Optional[str]:
        """El escalar `clave:` de la nota previa, o None si está vacío.

        Una fecha que YAML reinterpreta (`2026-06-01T14:30:00Z` → datetime) se
        devuelve tal como está escrita, para que re-guardar no la reformatee.
        """
        valor = self.fm.get(clave)
        if valor in (None, "", [], {}):
            return None
        if not isinstance(valor, (list, dict)):
            # El parser normaliza fechas (`Z` → `+00:00`); el escalar sin
            # comillas se devuelve tal como está escrito.
            m = re.search(rf"(?m)^{re.escape(clave)}:[ \t]*(?P<v>[^\n]*)$", self.cabecera)
            crudo = m.group("v").strip() if m else ""
            if crudo and crudo[0] not in "\"'[{|>&*!":
                return crudo
        return valor.isoformat() if hasattr(valor, "isoformat") else str(valor)

    def seccion(self, titulo: str) -> Optional[str]:
        return self.secciones.get(titulo)

    def fila(self, etiqueta: str) -> Optional[str]:
        """El valor de la fila `| **etiqueta** | valor |` de una tabla de datos."""
        m = re.search(
            rf"(?m)^\| \*\*{re.escape(etiqueta)}\*\* \| (?P<v>.*?) \|\s*$", self.cuerpo)
        return m.group("v") if m else None

    def estado_de_dominio(self, tool: str) -> Optional[str]:
        """El estado de dominio que la nota tenía (`incident_state`, …)."""
        from ..kernel.normativa.transiciones_dominio import campo_de_dominio

        campo = campo_de_dominio(tool)
        return self.campo(campo) if campo else None


def leer_previa(path: Path) -> Optional[NotaPrevia]:
    """`NotaPrevia.leer(path)` si la nota existe; None si es nueva."""
    path = Path(path)
    return NotaPrevia.leer(path) if path.is_file() else None


def sin_pasar(**argumentos) -> Tuple[str, ...]:
    """Los nombres de los argumentos que la llamada no pasó (valor None)."""
    return tuple(k for k, v in argumentos.items() if v is None)


def _secciones(cuerpo: str) -> dict:
    """`{titulo: cuerpo}` de cada `## titulo`, sin el salto que la separa."""
    marcas = list(_RE_SECCION.finditer(cuerpo or ""))
    salida = {}
    for i, m in enumerate(marcas):
        fin = marcas[i + 1].start() if i + 1 < len(marcas) else len(cuerpo)
        salida[m.group("titulo").strip()] = cuerpo[m.end():fin].strip("\n")
    return salida


def conservar_secciones(texto: str, previa: Optional[NotaPrevia],
                        titulos: Iterable[str]) -> str:
    """`texto` con el cuerpo de cada sección de `titulos` tomado de `previa`.

    El llamador nombra solo las secciones cuyo argumento NO se pasó: lo que la
    llamada no dice no puede borrar lo que la nota ya sabía. Una sección que
    la nota previa no tiene se deja como la compuso la tool.
    """
    if previa is not None:
        for titulo in titulos:
            viejo = previa.seccion(titulo)
            if viejo is not None:
                texto = reemplazar_seccion(texto, titulo, viejo)
    return separacion_canonica(texto)


_RE_HUECO_ANTES_DE_SECCION = re.compile(r"(?m)\n{3,}(?=^## |\Z)")


def separacion_canonica(texto: str) -> str:
    """Una sola línea en blanco antes de cada `## ` y un solo `\\n` al final.

    Un bloque condicional vacío (p. ej. la DPIA no requerida) dejaba tres
    saltos antes de la sección siguiente; `reemplazar_seccion` los colapsa al
    re-guardar, el cuerpo estable cambiaba y `conservar_nota_generada` daba la
    nota por nueva —id y sellos regenerados— en cada re-guardada (C3, E-19).
    Se aplica siempre, con o sin nota previa, para que ambas escrituras
    compongan el mismo texto.
    """
    texto = _RE_HUECO_ANTES_DE_SECCION.sub("\n\n", texto)
    return texto.rstrip("\n") + "\n"


def reemplazar_seccion(texto: str, titulo: str, cuerpo: str) -> str:
    """`texto` con el cuerpo de `## titulo` cambiado por `cuerpo` (si la sección existe)."""
    m = re.compile(rf"(?ms)^(## {re.escape(titulo)}\n)(.*?)(?=^## |\Z)").search(texto)
    if not m:
        return texto
    cola = "\n\n" if m.end() < len(texto) else "\n"
    return texto[:m.start(2)] + "\n" + cuerpo.strip("\n") + cola + texto[m.end():]


def sellar_round_id(texto: str, round_id: str) -> str:
    """Pone `round_id:` en el frontmatter de `texto`, reemplazando el que hubiera.

    Un texto sin frontmatter cerrado se devuelve igual: no es una nota que la
    ronda pueda contar, y fabricarle una cabecera sería escribir lo que la tool
    no compuso.
    """
    if not texto.startswith("---"):
        return texto
    fin = texto.find("\n---", 3)
    if fin == -1:
        return texto
    cabecera = _RE_LINEA_ROUND_ID.sub("", texto[: fin + 1])
    return f"{cabecera}round_id: {round_id}{texto[fin:]}"


def completar_contrato(path: Path, texto: str) -> str:
    """`texto` con los campos del contrato que la tool no puso (AP-12..AP-30).

    Cada `*_save` compone su propio frontmatter y varios dejaban fuera `type`,
    `status` o el bloque base entero (medido en la copia de SMART POS CR el
    2026-11-30: incident, ncr, slo, qa, diagram, infra y el ERD de
    `vault_relation_add` salían inválidos para `vault_validate` y la salud bajó
    de 100 a 54). Completar aquí, en el único escritor de dominio, cierra la
    familia entera en vez de nota a nota. Los valores son los de
    `vault_frontmatter_completar.planificar`, que los lee de sus dueños
    (AP-57): ningún valor que la tool ya puso se toca.

    Una nota fuera del vault, derivada o con bloque ilegible se devuelve igual.
    """
    from .frontmatter_completar import planificar  # perezoso: evita el ciclo de import

    path = Path(path)
    try:
        rel = path.resolve().relative_to(get_vault_root().resolve()).as_posix()
    except ValueError:
        return texto
    try:
        campos, nuevo, _causa = planificar(path, rel, texto)
    except OSError:
        # Sin sellos ni fichero no hay de dónde fechar la nota: se escribe tal cual.
        return texto
    return nuevo if campos and nuevo is not None else texto


#: ADR-0007 (B3): vocabulario cerrado de `origin`, el modo en que nació la nota.
#: Un `*_save` lo llama un agente o una persona dentro de una sesión de trabajo:
#: por eso su valor es `session`. Los otros cuatro los ponen las tools que los
#: conocen (`vault_ingest`, `vault_onboard`, `vault_migrate_docs`) o la persona.
ORIGENES = ORIGENES_DE_NOTA  # fuente única en el registro (P1c)
ORIGEN_DE_UN_SAVE = "session"

#: ADR-0007 (B1): `owner` cuando el vault no declara `responsable` en
#: `00_System/reglas.json`. Es un hueco nombrado (AP-45), no una persona: la
#: auditoría lo puede contar y AP-64 lo trata como relleno.
# `OWNER_SIN_ASIGNAR` se declara en `vault.kernel.registry` y se reexporta aquí.


def _identidad_previa(previo: Optional[str]) -> dict:
    if not previo:
        return {}
    try:
        datos, _ = parse_frontmatter_with_body(previo)
    except FrontmatterParseError:  # silencio: default
        return {}
    return datos or {}


def completar_identidad(texto: str, previo: Optional[str] = None) -> str:
    """`texto` con `owner` y `origin` si la tool no los puso (ADR-0007).

    Lo que la nota ya tenía en disco se conserva: re-guardar no cambia el dueño
    ni el origen. Si es nueva, `owner` es el `responsable` del vault o el hueco
    `sin-asignar`, y `origin` es `session`. Una nota sin bloque o con bloque
    ilegible se devuelve igual (AP-56).
    """
    bloque, cuerpo = separar_frontmatter(texto)
    if bloque is None:
        return texto
    try:
        datos, _ = parse_frontmatter_with_body(texto)
    except FrontmatterParseError:
        return texto
    antes = _identidad_previa(previo)
    fm = Frontmatter.editar(bloque)
    cambio = False
    for campo in ("owner", "origin"):
        if str(datos.get(campo) or "").strip():
            continue
        valor = str(antes.get(campo) or "").strip()
        if not valor and campo == "owner":
            valor = owner_por_defecto()
        if not valor:
            valor = ORIGEN_DE_UN_SAVE
        fm.set(campo, valor, texto=True)
        cambio = True
    return fm.render() + "\n" + cuerpo if cambio else texto


#: La fila de historial de la última escritura de dominio de este contexto:
#: `{"change_log": {...}}` o `{"change_log_error": motivo}`; vacía si la nota
#: no cambió. Un `*_save` que quiera publicarla en su envelope la lee con
#: `constancia_de_la_ultima_escritura()` (BUG-041, RDD-7).
_CONSTANCIA: ContextVar[Dict[str, Any]] = ContextVar("constancia_de_dominio", default={})


def constancia_de_la_ultima_escritura() -> Dict[str, Any]:
    """La fila de historial que dejó la última `escribir_nota_de_dominio`."""
    return dict(_CONSTANCIA.get())


def _anotar_en_historial(path: Path, accion: str, texto: str) -> Dict[str, Any]:
    """Deja la fila de RDD-7 (agente, ruta y motivo) tras escribir.

    Va después de escribir, como en `vault_write`: anotar antes dejaría
    constancia de escrituras que fallaron. No tumba la escritura; si falla, el
    motivo queda en la constancia y se avisa por stderr (nunca en silencio, F2).
    """
    datos: Dict[str, Any] = {}
    try:
        datos, _ = parse_frontmatter_with_body(texto)
    except FrontmatterParseError:  # silencio: default
        pass
    agente = str(datos.get("agent") or "").strip() or agente_por_defecto()
    tipo = str(datos.get("type") or "nota").strip()
    try:
        rel = path.resolve().relative_to(get_vault_root().resolve()).as_posix()
    except ValueError:
        rel = path.name
    motivo = f"{tipo}: nota de dominio {'creada' if accion == 'created' else 'actualizada'}"
    try:
        from vault_change_log import vault_change_log_add

        fila = vault_change_log_add(accion, rel, motivo, agent=agente)
    except Exception as exc:  # la nota ya está en disco: se informa, no se tumba
        constancia: Dict[str, Any] = {"change_log_error": f"bitacora_cambios: {type(exc).__name__}"}
    else:
        if isinstance(fila, dict) and fila.get("ok") and fila.get("id"):
            constancia = {"change_log": {"id": fila["id"], "action": accion}}
        else:
            codigo = fila.get("error_code") if isinstance(fila, dict) else None
            constancia = {"change_log_error": f"bitacora_cambios: {codigo or 'fila rechazada'}"}
    if "change_log_error" in constancia:
        print(f"[aviso] {rel}: sin fila en el historial ({constancia['change_log_error']})",
              file=sys.stderr)
    _CONSTANCIA.set(constancia)
    return constancia


def escribir_nota_de_dominio(
    path: Path,
    texto: str,
    campos: Iterable[str] = (),
    patrones_cuerpo: Iterable[str] = (),
) -> str:
    """Escribe una nota de dominio y devuelve el texto que queda en disco.

    En orden:

    1. **Mismo cuerpo estable ⇒ mismo documento** (`conservar_nota_generada`,
       que ignora id, sellos, los `campos`/`patrones_cuerpo` del llamador y
       `round_id`): re-guardar lo mismo, también en otra ronda, no reescribe.
    2. **Ronda.** Si hay una abierta, la nota que cambia la lleva en
       `round_id`, que es lo que `vault_ronda.notas_de_la_ronda` cuenta. Un
       estado de ronda ilegible levanta `ValueError` (AP-51): no se lee como
       «sin ronda».
    3. **Versión.** Si la nota existe y cambia, `guardar_version_actual`
       guarda lo que se va a tapar, bajo el lock de la nota.
    4. **Escritura** por `atomic_write_text`, que aplica secretos, veneno e
       inmutabilidad como a todo escritor.
    5. **Historial** (RDD-7, BUG-041): una fila `created`/`updated` con agente,
       ruta y motivo en `.change-log.jsonl`; ninguna si no cambió.
    """
    path = Path(path)
    try:
        previo: Optional[str] = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        previo = None
    texto = completar_contrato(path, texto)
    texto = completar_identidad(texto, previo)
    texto = conservar_nota_generada(path, texto, tuple(campos), tuple(patrones_cuerpo))
    if previo is not None and texto == previo:
        # Sin cambio: se pasa lo que ya hay para que el canal lo registre como
        # siempre (byte a byte idéntico, no toca el disco). Tampoco el
        # historial: re-guardar lo mismo no es una operación (BUG-037).
        atomic_write_text(path, previo)
        _CONSTANCIA.set({})
        return previo

    activa = round_id_activo(get_vault_root())
    final = sellar_round_id(texto, activa) if activa else texto

    if previo is None:
        atomic_write_text(path, final)
        _anotar_en_historial(path, "created", final)
        return final
    # La guarda de veneno corre antes de versionar: una escritura que se va a
    # rechazar no debe dejar una versión que no tapó nada.
    exigir_sin_veneno_nuevo(path, final)
    with file_lock(path, timeout=10.0):
        guardar_version_actual(path)
        atomic_write_text(path, final)
    _anotar_en_historial(path, "updated", final)
    return final
