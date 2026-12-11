#!/usr/bin/env python3
"""
vault_errors.py — Observabilidad y trazabilidad centralizada para vault tools.

Uso en cualquier tool:
    from vault_errors import wrap_main, emit_error

    def main():
        # ... lógica ...
        if algo_falla:
            print(json.dumps(emit_error("vault_write", "VAULT_NOT_FOUND",
                                         "Vault root no existe")))
            sys.exit(1)

    if __name__ == "__main__":
        sys.exit(wrap_main(main, "vault_write"))

Componentes (split D2):
  vault_errors_catalog.py — ERROR_CATALOG con metadata + recovery hints
  vault_errors_trace.py   — log_trace, query_trace, log_token_usage
"""

import io
import json
import os
import queue
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

# Adaptador legacy: las tools históricas se ejecutan como ficheros dentro de
# ``scripts/`` y pueden tener como CWD el runtime externo. El servicio de voz
# sí es un módulo de paquete; se hace visible aquí, en el borde legacy.
_REPO_ROOT = Path(__file__).resolve().parents[1]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))
from vault.kernel import tiempo as _tiempo  # noqa: E402

# La configuración se lee del registro único, no con un default por punto
# de uso. Ver `vault_entorno.py`.
from vault_entorno import leer as _env
from vault_raiz import (RaizNoIdentificada, client_cwd, get_vault_root, raiz_es_el_estandar,
                        raiz_es_el_programa, vault_root_origin)
from typing import Any, Callable, Dict, List, Optional

from vault_errors_catalog import (
    ERROR_CATALOG, completar_envelope, construir_error, get_error, mensaje_de, problemas_de_forma,
)
from vault_errors_trace import log_trace, log_token_usage
from vault.kernel import proyectos as _proyectos
from vault.kernel.errores import MAPA_DE_FALLOS as _MAPA_DE_FALLOS, traducir_fallo as _traducir_fallo

TOOL_TIMEOUT_SECONDS: int = _env("VAULT_TOOL_TIMEOUT")


def presupuesto_de_vault() -> int:
    """Presupuesto de las herramientas que recorren el vault ENTERO (init,
    reindex, audit, quality_check, graph, master_index, merge dedup,
    frontmatter_heal) o un proyecto entero (onboarding). El default de 60 s
    existe para detectar una tool COLGADA, no para acotar trabajo legítimo:
    medido en un vault ajeno real de 15.785 ficheros, el init y el reindex lo
    superaban y morían a mitad de escritura; el onboarding de un monorepo de
    10.400 ficheros murió con `VAULT_TOOL_TIMEOUT=600` y terminó con 3600;
    el default real del registro es 60 s.

    Función y no constante por la misma razón que `leer()`: se resuelve AL
    LLAMARSE (AP-49) — una constante evaluada al importar congelaría el
    presupuesto y un `VAULT_TOOL_TIMEOUT` exportado después no mandaría.

    `max()` con el declarado: un `VAULT_TOOL_TIMEOUT` mayor sigue mandando
    (AP-49, se resuelve al llamarse).
    """
    return max(TOOL_TIMEOUT_SECONDS, 3600)


class VaultWriteError(Exception):
    """Error de escritura con código de catálogo conocido.

    Permite a vault_io.atomic_write_text() emitir un error específico
    (DISK_FULL, PERMISSION_DENIED) sin lanzar un Exception genérico que
    wrap_main convertiría en UNEXPECTED_ERROR.
    """

    def __init__(self, error_code: str, message: str) -> None:
        self.error_code = error_code
        self.message = message
        super().__init__(message)


def _map_exception_to_code(e: BaseException) -> str:
    """Mapea excepciones Python comunes a códigos del catálogo.

    Evita que PermissionError, OSError y MemoryError caigan en
    UNEXPECTED_ERROR sin distinguir. Añadir aquí cuando se descubra
    una excepción que el consumidor necesita identificar.
    """
    # Antes que PermissionError, de la que hereda: no saber cuál es el vault
    # no es un problema de permisos (AP-51).
    # Una excepcion que trae su codigo lo declara ella: asi el error de
    # la politica de inmutabilidad sale como `IMMUTABLE_NOTE` sin que cada
    # escritor tenga que traducirlo (AP-52: un error fuera del catalogo no lo
    # puede consumir nadie).
    codigo = getattr(e, "codigo", None)
    if isinstance(codigo, str) and codigo:
        return codigo
    if isinstance(e, RaizNoIdentificada):
        return "VAULT_NOT_FOUND"
    if isinstance(e, PermissionError):
        return "PERMISSION_DENIED"
    if isinstance(e, OSError):
        import errno
        if e.errno == errno.ENOSPC:
            return "DISK_FULL"
        if e.errno == errno.EACCES:
            return "PERMISSION_DENIED"
        if e.errno == errno.ENOENT:
            return "FILE_NOT_FOUND"
    if isinstance(e, FileNotFoundError):
        return "FILE_NOT_FOUND"
    if isinstance(e, IsADirectoryError):
        return "INVALID_PATH"
    if isinstance(e, NotADirectoryError):
        return "INVALID_PATH"
    if isinstance(e, MemoryError):
        return "MEMORY_ERROR"
    if isinstance(e, RecursionError):
        return "FRONTMATTER_PARSE_ERROR"
    if isinstance(e, KeyboardInterrupt):
        return "INTERRUPTED"
    if isinstance(e, (GeneratorExit, SystemExit)):
        return "UNEXPECTED_ERROR"
    return "UNEXPECTED_ERROR"


MEMORY_ERROR: Dict[str, Any] = {
    "category": "infrastructure",
    "severity": "critical",
    "message": "Memoria agotada durante la ejecución de la tool.",
    "recovery": {
        "action": "manual",
        "hint": "Reducir el alcance de la operación: menos archivos, batches más pequeños. Verificar que no hay fuga de memoria en procesos hijos.",
        "docs": None,
    },
}


#: AP-36 applied to output (a message does not publish the local disk). The
#: owner moved to the trace module of the kernel on 2026-11-17 so the trace
#: can reduce every entry, not only error messages; the names stay here
#: (no-derogation).
from vault_errors_trace import (  # noqa: E402
    rutas_locales as _rutas_locales,
    sin_rutas_locales as _sin_rutas_locales,
)


def emit_error(
    tool: str,
    code: str,
    message: str = None,
    args: Dict[str, Any] = None,
    exception: Exception = None,
    pista: str = None,
) -> Dict[str, Any]:
    """Construye error estructurado y lo registra en el trace log.

    El traceback solo viaja con `VAULT_DEBUG=1`, y las rutas locales del
    mensaje se reducen antes de construirlo.
    """
    entry = construir_error(
        tool, code, _sin_rutas_locales(message), args, exception,
        incluir_traceback=bool(_env("VAULT_DEBUG")),
        pista=pista,
    )
    recovery = entry.get("recovery")
    if isinstance(recovery, dict) and recovery.get("docs"):
        recovery["docs"] = _docs_publicadas(recovery["docs"])
    log_trace(entry)
    return entry


def con_plan_aceptado(
    tool: str,
    aceptado: str,
    ensayar: Callable[[], Dict[str, Any]],
    aplicar: Callable[[], Dict[str, Any]],
    huella: Optional[Callable[[Dict[str, Any]], Optional[str]]] = None,
) -> Dict[str, Any]:
    """Escribe solo si el plan actual es el que el agente aceptó (RSC-1, L3).

    Repite el ensayo, calcula su huella (por defecto `huella_de_resultado`) y
    la compara con `aceptado`. Si el ensayo falla con un `error_code`, devuelve
    ese error. Si la huella no coincide, devuelve `PLAN_CHANGED` sin llamar a
    `aplicar`. Si coincide, devuelve el resultado de `aplicar` con
    `plan_accepted`.
    """
    from vault.kernel.huella_de_plan import huella_de_resultado

    ensayo = ensayar()
    if ensayo.get("error_code"):
        return ensayo
    actual = (huella or huella_de_resultado)(ensayo)
    if actual != aceptado:
        return {
            **emit_error(tool, "PLAN_CHANGED",
                         f"El plan aceptado ({aceptado}) no es el actual ({actual}).",
                         pista="Repetir el ensayo, revisar el plan y aceptar su plan_id."),
            "plan_expected": aceptado,
            "plan_id": actual,
            **({"plan_size": ensayo["plan_size"]} if "plan_size" in ensayo else {}),
        }
    return {**aplicar(), "plan_accepted": aceptado}


def con_huella(resultado: Dict[str, Any]) -> Dict[str, Any]:
    """El sobre de un ensayo con su `plan_id` (RSC-1, L3). Sin tocar los errores."""
    if resultado.get("error_code"):
        return resultado
    from vault.kernel.huella_de_plan import huella_de_resultado

    return {**resultado, "plan_id": huella_de_resultado(resultado)}


def pagina_del_proyecto() -> Optional[str]:
    """The project's Homepage, read from the installed distribution metadata.

    Not written here by hand: `pyproject.toml` `[project.urls]` is the owner
    and the wheel carries it. None when the metadata names no Homepage;
    `importlib.metadata.PackageNotFoundError` when nothing is installed.
    """
    from importlib import metadata

    datos = metadata.metadata("vault-obsidian-architecture")
    for valor in datos.get_all("Project-URL") or []:
        etiqueta, _, url = valor.partition(",")
        if etiqueta.strip().lower() == "homepage" and url.strip():
            return url.strip().rstrip("/")
    return (datos.get("Home-page") or "").strip().rstrip("/") or None


def _docs_publicadas(docs: str) -> str:
    """`recovery.docs` a wheel user can open (QA-PORT-13, 2026-11-17).

    The anchors name repository files (`vault-obsidian-architecture.md §…`,
    `AGENTS.md §…`) that the wheel does not ship. Installed, the file becomes
    its published copy under the Homepage and the section text stays; in a
    checkout the repository path is the right pointer and nothing changes.
    """
    from vault.kernel.registry import corre_instalado

    fichero, _, seccion = docs.partition(" ")
    if not corre_instalado() or not fichero.endswith(".md"):
        return docs
    # Imported only when installed: `importlib.metadata` pulls the whole
    # `email` package, and a checkout's error envelope must not pay for it.
    from importlib import metadata

    try:
        inicio = pagina_del_proyecto()
    except metadata.PackageNotFoundError:
        return docs
    if not inicio:
        return docs
    return f"{inicio}/blob/main/{fichero} {seccion}".rstrip()


#: La tabla y su traducción viven en el núcleo desde v40.34 (`vault.kernel.
#: errores`); se reexporta para no derogar el nombre.
MAPA_DE_FALLOS = _MAPA_DE_FALLOS


def emit_fallo(tool: str, fallo: Any) -> Dict[str, Any]:
    """Traduce un `FalloDeDominio` al envelope de la herramienta.

    Es el único punto donde el vocabulario del dominio se convierte en contrato
    de salida, y por eso es el único sitio de `scripts/` que sabe que
    `fallos.CAUSAS` existe.

    Toma el fallo por pato y no por `isinstance`: importar `vault/kernel` desde
    aquí invertiría la dependencia —el kernel del vault no debe estar debajo del
    catálogo de errores de la tool— y no compra nada, porque una causa que no
    esté en `MAPA_DE_FALLOS` ya falla igual.

    **`error` se sigue emitiendo.** No es redundante con `message`: es un campo
    estable declarado en `field-compat-baseline.json` para `vault_restore`, y el
    contrato dice que un campo estable no desaparece porque hayamos mejorado el
    envelope por debajo. Lo mismo con `hint` y `searched`, que llegan por
    `fallo.datos`. Quitarlos habría sido cambiar el arreglo de AP-52 por una
    infracción del contrato de campos.
    """
    codigo, mensaje, campos = _traducir_fallo(fallo)
    envelope = emit_error(tool, codigo, mensaje)
    envelope.update(campos)
    return envelope


def proyecto_registrado(tool: str) -> Callable[[str], str]:
    """`type=` de argparse para el `--project` de toda tool (AP-63).

    El nombre de un proyecto es identidad, no texto libre: lo que llega a la
    tool ya es el slug canónico, así que lo que escribe en `project:` o en la
    ruta es la identidad y no la cadena que tecleó alguien. Resolver en
    `type=` y no dentro de cada tool es lo que deja medirlo: un
    `add_argument("--project")` sin él es una tool que vuelve a aceptar texto
    libre, y `test_project_registrado` lo nombra.

    Un nombre que no resuelve no llega a la tool: se imprime el envelope de
    `emit_fallo` con el nombre de **la tool que llama** —por eso es una
    fábrica— y se sale con 1, antes de que la tool cree nada. No se usa
    `ArgumentTypeError`: argparse lo convertiría en un texto por stderr con
    código 2, fuera del contrato de errores que leen la CLI y el MCP. La
    cadena vacía pasa tal cual: es el «sin proyecto» de las opcionales con
    `default=""`.

    **Por qué aquí (v40.34).** Vivió en `vault_project` (Autoría), y cada tool
    de otro contexto que la importaba abría un cruce. Después en un módulo
    propio del núcleo, `vault_proyecto_arg`, que le subía el fan-out a
    `vault_log_error` y volteaba el escalón de AP-59. Aquí no añade ninguna
    arista: todas las tools con `--project` ya importan este módulo, y este
    módulo ya dependía de `vault/kernel` por `vault_errors_catalog`. Es además
    el vecino natural: quien traduce el fallo es `emit_fallo`, dos líneas más
    arriba.
    """

    return _proyectos.proyecto_registrado(tool, get_vault_root, emitir=emit_fallo)


def fuera_de_sesion(tool: str, *rutas: Any) -> Optional[Dict[str, Any]]:
    """El envelope `PROJECT_LOCKED` si alguna ruta es de otro proyecto, o None.

    AP-63, P5: el candado de `proyecto_registrado` para las tools que reciben
    ruta y no `--project`. El criterio es del núcleo
    (`proyectos.comprobar_ruta_en_sesion`); aquí solo se elige el transporte.
    """
    raiz = get_vault_root()
    for ruta in rutas:
        try:
            _proyectos.comprobar_ruta_en_sesion(raiz, ruta)
        except _proyectos.FalloDeDominio as fallo:
            return emit_fallo(tool, fallo)
    return None


def emit_ok(tool: str, data: Dict[str, Any]) -> Dict[str, Any]:
    """Produce envelope de éxito uniforme y registra en trace log."""
    result = {
        "ok": True,
        "tool": tool,
        "timestamp": _tiempo.instante_s(),
        **data,
    }
    log_trace(result)
    return result


def _hablar_por_puerto(tool_name: str, data: Any,
                       writes: Optional[Dict[str, int]]) -> Optional[Dict[str, Any]]:
    """La voz por el puerto `Voz` (A-04), o `None` si nadie atiende.

    El productor se busca en el registro, que es donde se ofrecen las
    implementaciones al importarse. Si no hay ninguno, **no hay voz** —y eso
    es un estado observable (`registro.hay("voz")`), no un fallo: el puerto
    degrada a silencio por diseño, porque una tool no puede romperse por no
    tener recordatorio.
    """
    from vault.kernel.productores import buscar

    voz = buscar("voz")
    if voz is None:
        return None
    return voz.speak(tool_name, data, writes)


def _inject_voice(data: Any, tool_name: str, writes: Optional[Dict[str, int]]) -> None:
    """AP-43 — añade `vault_says` al resultado. Nunca puede romper la tool.

    Se hace aquí y no en cada tool porque este es el único punto por el que ya
    pasa la salida de las 97 tools: una capa de refuerzo que hubiera que
    invocar tool por tool sería exactamente el registro-que-nadie-consume que
    esta norma existe para evitar.

    **A-04:** la voz llega por el puerto `Voz`, no por un import. Antes este
    módulo importaba `vault.autoria.voz` en el import —el cruce
    `kernel -> autoria`— y quien no quisiera voz cargaba la Autoría igual.
    Ahora el kernel pide un puerto y el producto se ofrece al importarse: si
    nadie se ha ofrecer, no hay `vault_says`, y esa ausencia es un estado
    **observable** en vez de un fallo silencioso.
    """
    # AP-43: el refuerzo va en el punto de uso, en la salida de toda tool.
    if not isinstance(data, dict) or "vault_says" in data:
        return
    try:
        # Compatibilidad para instrumentación histórica: si la fachada ya está
        # cargada y un consumidor parcheó explícitamente su `speak`, se respeta
        # ese seam. El camino normal habla con el puerto; no hay import de
        # `vault_voice` desde el runtime.
        legacy = sys.modules.get("vault_voice")
        speak_legacy = getattr(legacy, "speak", None) if legacy is not None else None
        if callable(speak_legacy):
            bloque = speak_legacy(tool_name, data, writes)
        else:
            bloque = _hablar_por_puerto(tool_name, data, writes)
        if bloque:
            data["vault_says"] = bloque
    except Exception:  # silencio: limpieza
        pass  # AP-37: fail-safe — voice injection must never break the tool


def _inject_tool_envelope(
    text: str, tool_name: str, writes: Optional[Dict[str, int]] = None
) -> str:
    """Inyecta tool+timestamp en el JSON de salida si aún no los tiene.

    Un fallo con `error_code` construido a mano sale en la forma del contrato
    (AP-52, v40.34): había 82 `return {"ok": False, "error_code": …}` en 30
    tools, sin `category`, `severity`, `recovery` ni `timestamp`. Se canoniza
    aquí, la salida por la que pasan todas, y no en cada `return`: así el 83
    no nace igual. Sus textos pasan por el mismo reductor de rutas que
    `emit_error`, para que el error hecho a mano no publique más que el
    canónico.
    """
    text = text.strip()
    if not text:
        return text
    try:
        data = json.loads(text)
        if isinstance(data, dict) and data.get("ok") is True and "tool" not in data:
            data["tool"] = tool_name
            data["timestamp"] = _tiempo.instante_s()
            log_trace(data)
        elif (isinstance(data, dict) and data.get("ok") is False
              and data.get("error_code") and problemas_de_forma(data)):
            # Solo lo que no está en forma: lo que ya emitió `emit_error` está
            # canónico y en el trace, y rehacerlo lo registraría dos veces.
            data = completar_envelope(tool_name, data)
            for clave in ("message", "error"):
                if isinstance(data.get(clave), str):
                    data[clave] = _sin_rutas_locales(data[clave])
            log_trace(data)
        _inject_voice(data, tool_name, writes)
        return json.dumps(data, ensure_ascii=False)
    except Exception:
        return text


def _write_output(text: str, stdout_ref=None) -> None:
    """Escribe texto a stdout con soporte de buffer para UTF-8."""
    target = stdout_ref or sys.stdout
    try:
        buf = getattr(target, "buffer", None)
        if buf:
            buf.write((text + "\n").encode("utf-8"))
            buf.flush()
        else:
            print(text, file=target)
    except Exception:
        # AP-37: fail-safe — error output must never crash the tool
        try:
            print(text)
        except Exception:  # silencio: limpieza
            pass  # AP-37: truly last resort — silent


def _rechazo_por_raiz_inexistente(tool_name: str) -> Optional[Dict[str, Any]]:
    """AP-36: con `VAULT_ROOT` apuntando a nada, la tool no llega a ejecutarse.

    Bloquear solo la escritura de la nota no basta: medido en v40.34, los
    locks, la traza y el contador de voz se escriben por su cuenta y dejaban
    igualmente `00_System/` en la raíz inexistente. Aquí es el único punto por
    el que pasan las 127 tools antes de tocar nada. El envelope no pasa por
    `emit_error` a propósito: registrarlo en la traza sería escribir en el
    vault fantasma justo al rechazarlo.
    """
    if vault_root_origin() != "env_inexistente":
        return None
    return construir_error(
        tool_name, "VAULT_NOT_FOUND",
        _sin_rutas_locales(
            f"VAULT_ROOT apunta a '{get_vault_root()}', que no es un directorio. "
            "No se ejecuta nada para no crear un vault fantasma: revisa la "
            "variable (¿está sin expandir?) o crea el directorio y ejecuta vault_init."
        ),
        # La pista del catálogo habla de `99_Index/` y de la autodetección, que
        # aquí no aplican: la variable ya está definida y apunta a nada. El
        # código no cambia porque los consumidores deciden por él.
        pista=(
            "Corregir VAULT_ROOT: si contiene %VAR% o $VAR literal, la shell no la "
            "expandió. Para un vault nuevo, `vault init <ruta>` crea el directorio "
            "(el padre debe existir) y después VAULT_ROOT apunta a esa ruta."
        ),
    )


#: Con estos argumentos la tool no lee la raíz adivinada: `--help` no toca el
#: vault y `--root` lo fija la propia tool antes de leer nada.
_ARGUMENTOS_SIN_RAIZ = ("-h", "--help", "--root")


def _rechazo_por_raiz_del_programa(tool_name: str) -> Optional[Dict[str, Any]]:
    """AP-36: la raíz adivinada es el propio toolkit instalado; no se lee.

    Medido como consumidor el 2026-10-15 con la wheel 41.6: sin `VAULT_ROOT`,
    `vault_audit` auditó `site-packages/vault_toolkit`, devolvió `ok: true` y
    propuso reparar los ficheros del paquete, mientras `vault_write` ya se
    negaba. El criterio «esto es el programa» es de `vault_raiz`; aquí solo se
    decide no ejecutar. `VAULT_PERMISSIVE_ROOT=1` conserva lo anterior.
    """
    if not raiz_es_el_programa() or _env("VAULT_PERMISSIVE_ROOT"):
        return None
    if any(a.split("=", 1)[0] in _ARGUMENTOS_SIN_RAIZ for a in sys.argv[1:]):
        return None
    # Donde está el usuario, no el proceso: por MCP el hijo corre en scripts/.
    en_runtime = (client_cwd() / "00_System" / "standard-version.json").is_file()
    pista = (
        "Indica el vault: `VAULT_ROOT=<runtime> vault run <tool> …`. Para crear "
        "uno, `vault init <ruta>`."
    )
    if en_runtime:
        pista = (
            "El directorio actual es un runtime: `VAULT_ROOT=. vault run <tool> …` "
            "lo usa. La raíz no se deduce del directorio actual a propósito: "
            "lanzar una tool desde otra carpeta cambiaría en silencio el vault."
        )
    return construir_error(
        tool_name, "VAULT_NOT_FOUND",
        "No hay vault identificado: sin VAULT_ROOT, la única raíz disponible es "
        "el propio paquete instalado, y leerla sería tratar el programa como si "
        "fuera tu vault. No se ejecuta nada.",
        extra={"cwd_is_runtime": en_runtime},
        pista=pista,
    )


def _rechazo_por_raiz_del_estandar(tool_name: str) -> Optional[Dict[str, Any]]:
    """A-11: la raíz activa es el repo del estándar; no se ejecuta nada.

    Medido el 2026-10-30: con `VAULT_ROOT=<repo>` el origen salía `env`,
    confiado, y `vault_audit` corría y dejaba la traza en `00_System/` de la
    raíz, que la regla 1 de AGENTS.md reserva. Se rechaza aquí, antes de la
    traza, por la misma razón que `_rechazo_por_raiz_inexistente`. El criterio
    es de `vault_raiz.es_repo_del_estandar`. `--root` se deja pasar porque la
    tool lo fija antes de leer, y si apunta al repo `escritura_admitida`
    rechaza la escritura. `VAULT_PERMISSIVE_ROOT=1` conserva lo anterior.
    """
    if not raiz_es_el_estandar() or _env("VAULT_PERMISSIVE_ROOT"):
        return None
    if any(a.split("=", 1)[0] in _ARGUMENTOS_SIN_RAIZ for a in sys.argv[1:]):
        return None
    return construir_error(
        tool_name, "VAULT_NOT_FOUND",
        "La raíz activa es el repositorio del estándar, no un vault: la regla 1 "
        "de AGENTS.md reserva la ejecución a vault-sandbox/ o a un vault real. "
        "No se ejecuta nada.",
        pista=(
            "Quitar VAULT_ROOT (en el repo del estándar la autodetección resuelve "
            "vault-sandbox/) o apuntarla a vault-sandbox/ o a un vault real."
        ),
    )


class _ArgumentosRechazados(SystemExit):
    """argparse rechazó la línea de órdenes antes de que la tool hiciera nada.

    Hereda de `SystemExit`, como el `exit(2)` que sustituye: un `except
    Exception` dentro de la tool no debe tragárselo y seguir ejecutando.
    """

    def __init__(self, prog: str, usage: str, detalle: str):
        super().__init__(2)
        self.prog = prog
        self.usage = usage
        self.detalle = detalle


def _rechazar_argumentos(self, message):
    # Sustituye a `ArgumentParser.error` mientras corre la tool: el texto de
    # uso sigue yendo a stderr, como siempre, y además la tool responde con
    # su envelope en vez de dejar stdout vacío.
    raise _ArgumentosRechazados(self.prog, self.format_usage(), message)


def _ofrecer_voz() -> None:
    """Ofrece los productores del runtime al registro (A-03 y A-04).

    Degrada sin romper la tool: la voz es un refuerzo (AP-43) y una tool no
    puede romperse por no tenerlo. Pero degradar **no** es callar (AP-51): si
    el runtime no está, el motivo queda en la traza —que es donde el resto del
    toolkit deja el suyo—. Los productores de índices y tags degradan igual,
    pero su ausencia también **se dice**: el gancho escribe el motivo.
    """
    try:
        from vault.runtime import componer

        componer("voz", "indices", "tags")
    except Exception as exc:
        # AP-51: el motivo queda escrito. Sin runtime no hay productores y la
        # tool sigue, pero el hueco consta.
        emit_error(
            "vault_errors",
            "PRODUCTORES_NO_DISPONIBLES",
            f"el runtime no se pudo componer: {exc}",
        )


def _versionar_la_operacion(tool_name: str, writes: Dict[str, Any]) -> None:
    """Versiona en git lo que la operación acaba de escribir.

    El dueño del registro es `vault_errors_trace` (que ya escribe la traza de
    cada llamada): aquí solo se le pasa lo que la operación hizo. Vive allí y
    no aquí porque `vault_errors` es el módulo con más consumidores del núcleo
    y una dependencia más la arrastran todas las tools (AP-59).
    """
    try:
        from vault_errors_trace import versionar_operacion

        versionar_operacion(tool_name, writes)
    except (ImportError, AttributeError, OSError, ValueError):  # silencio: limpieza
        pass


def _isolated_entry(payload: dict) -> int:
    """Reconstruct the explicit execution context inside the admitted worker."""
    import importlib
    import importlib.util
    import vault_raiz

    vault_raiz.VAULT_ROOT = Path(payload["root"])
    vault_raiz._ACTIVE_VAULT_ROOT = None
    vault_raiz._VAULT_ROOT_ORIGIN = payload["root_origin"]
    sys.argv = payload["argv"]
    if payload["module"] in ("__main__", "__vault_callback__"):
        spec = importlib.util.spec_from_file_location("__vault_callback__", payload["file"])
        module = importlib.util.module_from_spec(spec)
        # Nested wrappers must be able to discover this callback's module.
        sys.modules[spec.name] = module
        spec.loader.exec_module(module)
        fn = module
        for part in payload["qualname"].split("."):
            fn = getattr(fn, part)
    else:
        fn = importlib.import_module(payload["module"])
        for part in payload["qualname"].split("."):
            fn = getattr(fn, part)
    return _wrap_main_local(fn, payload["tool"])


#: H3 (2026-11-30): toda tool acepta `--quiet`. Con éxito (código 0) no
#: imprime el envelope: quien llama solo mira el código de salida (scripts de
#: shell, hooks). Un fallo se imprime siempre, porque callar un error es AP-37.
#: Se quita de argv aquí, antes de argparse, así que ninguna tool lo declara y
#: el catálogo MCP no cambia: por MCP el envelope es el contrato y no se calla.
OPCION_SILENCIO = "--quiet"


def _extraer_silencio() -> bool:
    """Quita `--quiet` de `sys.argv` y dice si estaba."""
    if OPCION_SILENCIO not in sys.argv[1:]:
        return False
    sys.argv = [sys.argv[0], *(a for a in sys.argv[1:] if a != OPCION_SILENCIO)]
    return True


def wrap_main(fn: Callable, tool_name: str, timeout: int = None) -> int:
    """Run an importable callback in a contained process, never a timed thread.

    Parent globals, monkeypatches and closure state are not shared. CLI argv,
    environment, cwd, stdin and the resolved vault root are explicit inputs.
    A timeout stops the process tree but cannot roll back previous disk writes.
    """
    import inspect
    import subprocess
    from vault.kernel.aislamiento import ejecutar_aislado, IsolationUnavailable
    from vault.kernel.version_python import comprobar_python_minimo

    aviso_py = comprobar_python_minimo()
    if aviso_py is not None:
        error = emit_error(
            tool_name,
            "UNEXPECTED_ERROR",
            aviso_py,
            args={"python_version": f"{sys.version_info[0]}.{sys.version_info[1]}"},
        )
        _write_output(json.dumps(error, ensure_ascii=False))
        return 2

    rejection = (_rechazo_por_raiz_inexistente(tool_name)
                 or _rechazo_por_raiz_del_programa(tool_name)
                 or _rechazo_por_raiz_del_estandar(tool_name))
    if rejection is not None:
        _write_output(json.dumps(rejection, ensure_ascii=False))
        return 1
    module = inspect.getmodule(fn)
    source = getattr(module, "__file__", None)
    qualname = getattr(fn, "__qualname__", "")
    if (not inspect.isfunction(fn) or "<" in qualname or not source
            or not Path(source).is_file()):
        error = emit_error(tool_name, "INVALID_INPUT",
                           "wrap_main requires an importable named function; "
                           "closures and lambdas cannot run in an isolated process.")
        _write_output(json.dumps(error, ensure_ascii=False))
        return 1
    resolved = module
    for part in qualname.split("."):
        resolved = getattr(resolved, part, None)
    if resolved is not fn:
        error = emit_error(tool_name, "INVALID_INPUT",
                           "The callback is not published under its importable name.")
        _write_output(json.dumps(error, ensure_ascii=False))
        return 1
    silencio = _extraer_silencio()
    limit = timeout if timeout is not None else TOOL_TIMEOUT_SECONDS
    module_name = getattr(getattr(module, "__spec__", None), "name", None) or fn.__module__
    payload = {"module": module_name, "qualname": qualname,
               "file": str(Path(source).resolve()), "argv": list(sys.argv),
               "root": str(get_vault_root()), "root_origin": vault_root_origin(),
               "tool": tool_name}
    try:
        result = ejecutar_aislado("vault_errors", "_isolated_entry", payload, limit)
    except (subprocess.TimeoutExpired, KeyboardInterrupt) as exc:
        interrupted = isinstance(exc, KeyboardInterrupt)
        error = emit_error(
            tool_name, "INTERRUPTED" if interrupted else "TOOL_TIMEOUT",
            "The isolated process tree has stopped. Earlier disk writes may "
            "remain; inspect the vault before retrying.",
            args={"timeout_seconds": limit, "escrituras": "desconocidas",
                  "reintentar": False},
        )
        _write_output(json.dumps(error, ensure_ascii=False))
        return 130 if interrupted else 1
    except (IsolationUnavailable, OSError) as exc:
        # H-02 / T-6 + test_spawn_failure_is_sanitized_without_thread_fallback:
        # reportar la clase de excepción y, cuando `IsolationUnavailable` aporta un
        # `public_reason` fijo del propio toolkit (ej. `pidfd support is required`),
        # incluirlo sin exponer nunca `str(exc)` de excepciones del sistema con rutas.
        motivo_publico = (
            getattr(exc, "public_reason", "")
            if isinstance(exc, IsolationUnavailable)
            else ""
        )
        causa = f"{type(exc).__name__}: {motivo_publico}" if motivo_publico else type(exc).__name__
        error = emit_error(tool_name, "UNEXPECTED_ERROR",
                           "Process isolation or completion could not be verified; "
                           f"no thread fallback was used ({causa}). Inspect state before retrying.",
                           args={"reintentar": False, "causa": causa})
        _write_output(json.dumps(error, ensure_ascii=False))
        return 1
    if result["stdout"] and not (silencio and result["code"] == 0):
        _write_output(result["stdout"].removesuffix("\n"))
    sys.stderr.write(result["stderr"])
    return result["code"]


def _wrap_main_local(fn: Callable, tool_name: str) -> int:
    """Preserve envelopes, voice and ledger semantics in the isolated worker."""

    # A-04: la voz se ofrece en la raíz de composición, no en el import del
    # kernel. `vault_errors` importaba `vault.autoria.voz` —el cruce
    # `kernel -> autoria`—, y quitarlo sin ofrecerlo desde aquí haría que
    # `vault_says` desapareciera de todos los envelopes: un cambio de C(P)
    # silencioso. El runtime es el sitio del cableado, y aquí es donde el
    # proceso de la tool compone lo que la tool necesita.
    _ofrecer_voz()

    rechazo = (_rechazo_por_raiz_inexistente(tool_name)
               or _rechazo_por_raiz_del_programa(tool_name)
               or _rechazo_por_raiz_del_estandar(tool_name))
    if rechazo is not None:
        _write_output(json.dumps(rechazo, ensure_ascii=False), sys.stdout)
        return 1

    def _run():
        try:
            result = fn()
            if result is None:
                return 0
            return int(result)
        except _ArgumentosRechazados as rechazo:
            # Medido el 2026-10-04: un flag que la tool no programa salía solo
            # como texto de uso en stderr, con stdout vacío. Quien consume el
            # contrato JSON (`vault run`, el agente) no tenía envelope que leer
            # y lo veía como salida no estructurada. El rc sigue siendo 2, el
            # de argparse, y no se ha ejecutado nada.
            sys.stderr.write(f"{rechazo.usage}{rechazo.prog}: error: {rechazo.detalle}\n")
            # Solo los nombres de los flags: los valores pueden ser el
            # contenido de una nota, y el envelope va también al trace log.
            err = emit_error(
                tool_name,
                "INVALID_ARGS",
                f"argumentos rechazados: {rechazo.detalle}",
                args={"flags": [a.split("=", 1)[0] for a in sys.argv[1:] if a.startswith("-")]},
                pista=f"`{rechazo.prog} --help` lista los argumentos que acepta.",
            )
            _write_output(json.dumps(err, ensure_ascii=False), _real_stdout)
            return 2
        except SystemExit as e:
            code = e.code if isinstance(e.code, int) else (1 if e.code else 0)
            return code

    _real_stdout = sys.stdout
    result_q: queue.Queue = queue.Queue()

    # La valla de cancelación (hallazgo 3.6) arranca ABIERTA en cada
    # ejecución: una tool anterior cancelada en este mismo proceso no puede
    # dejar cerrado el portón de la siguiente.
    from vault_ledger import descartar_cancelacion, reanudar_escrituras

    reanudar_escrituras()

    ledger_failure: Dict[str, str] = {}

    def _writes() -> Dict[str, Any]:
        """El ledger AP-37 es thread-local: hay que leerlo en ESTE hilo.

        AP-51: si no se puede leer, se dice. `{}` era «cero escrituras» para la
        voz, que afirmaba «nada cambió» sin haberlo comprobado.
        """
        if ledger_failure:
            return dict(ledger_failure)
        try:
            # v40.17: la hoja `vault_ledger`, no `vault_io`. Contar escrituras no
            # necesita saber de saneado ni de índices, y pedir el módulo entero
            # era lo que ataba el módulo de errores al ciclo del núcleo.
            from vault_ledger import write_report

            return write_report()
        except Exception:
            # Degradation is returned to the caller, not written as a trace.
            # A failed read must neither leak its exception nor imply no writes.
            return {"ledger_ilegible": "read_failed"}

    def _target():
        captured = io.StringIO()
        sys.stdout = captured
        # The callback and ledger reader run in the same isolated worker thread.
        try:
            from vault_ledger import write_ledger_reset

            write_ledger_reset()
        except Exception:
            # Continuing is compatible, but this invocation's write count is
            # unknown even if a subsequent read happens to succeed.
            ledger_failure["ledger_ilegible"] = "reset_failed"
        try:
            exit_code = _run()
            result_q.put(("ok", exit_code, captured.getvalue(), _writes()))
        except Exception as exc:
            result_q.put(("exc", exc, captured.getvalue(), _writes()))
        except BaseException as exc:
            result_q.put(("exc", exc, captured.getvalue(), _writes()))
        finally:
            sys.stdout = _real_stdout
            # Keep the ledger fence scoped to this local invocation.
            descartar_cancelacion()

    import argparse

    _error_original = argparse.ArgumentParser.error
    argparse.ArgumentParser.error = _rechazar_argumentos
    try:
        _target()
    finally:
        argparse.ArgumentParser.error = _error_original

    try:
        kind, value, captured_text, writes = result_q.get_nowait()
    except queue.Empty:
        return 1

    if kind == "exc":
        if isinstance(value, VaultWriteError):
            err = emit_error(tool_name, value.error_code, value.message)
        elif getattr(value, "causa", None) in MAPA_DE_FALLOS:
            # Un fallo con causa del dominio que ningún adaptador capturó —el
            # `IndiceIlegible` de `vault_io.indice_compartido`, que comparten
            # nueve tools— sale con su código y no como UNEXPECTED_ERROR.
            err = emit_fallo(tool_name, value)
        else:
            code = _map_exception_to_code(value)
            if code == "MEMORY_ERROR":
                err = emit_error(tool_name, code, str(value), exception=value)
            elif code == "UNEXPECTED_ERROR":
                err = emit_error(
                    tool=tool_name,
                    code="UNEXPECTED_ERROR",
                    message=f"{type(value).__name__}: {value}",
                    exception=value,
                )
            else:
                err = emit_error(tool_name, code, f"{type(value).__name__}: {value}")
        _inject_voice(err, tool_name, writes)
        _write_output(json.dumps(err, ensure_ascii=False), _real_stdout)
        return 1

    output = _inject_tool_envelope(captured_text, tool_name, writes)
    if output:
        _write_output(output, _real_stdout)

    _versionar_la_operacion(tool_name, writes)

    if _env("VAULT_COUNT_TOKENS"):
        input_text = " ".join(sys.argv)
        log_token_usage(tool_name, input_text, captured_text)

    return value


def _main():
    """CLI standalone: consulta trace log y catálogo de errores."""
    import argparse

    parser = argparse.ArgumentParser(
        description="vault_errors — Consulta el trace log y el catálogo de errores",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Ejemplos:
  python vault_errors.py query --last 10
  python vault_errors.py query --tool vault_write --severity error
  python vault_errors.py query --category governance
  python vault_errors.py catalog
  python vault_errors.py catalog --code AP21_PATH_WIKILINKS
""",
        allow_abbrev=False,
    )
    parser.add_argument("command", choices=["query", "catalog"], help="Comando")
    parser.add_argument("--tool", "-t", help="Filtrar por tool")
    parser.add_argument(
        "--severity",
        "-s",
        choices=["critical", "error", "warning"],
        help="Filtrar por severity",
    )
    parser.add_argument("--category", "-c", help="Filtrar por categoría")
    parser.add_argument("--last", "-l", type=int, default=20, help="Últimas N entradas")
    parser.add_argument(
        "--code", "-k", help="Código de error específico (para catalog)"
    )
    args = parser.parse_args()

    if args.command == "query":
        from vault_errors_trace import query_trace

        results = query_trace(
            tool=args.tool,
            severity=args.severity,
            category=args.category,
            last=args.last,
        )
        print(
            json.dumps(
                {"ok": True, "count": len(results), "entries": results},
                indent=2,
                    ensure_ascii=False,
                )
        )
    elif args.command == "catalog":
        if args.code:
            entry = ERROR_CATALOG.get(args.code)
            if entry:
                print(
                    json.dumps(
                        {"ok": True, "code": args.code, **entry},
                        indent=2,
                            ensure_ascii=False,
                        )
                )
            else:
                print(
                    json.dumps(
                        {"ok": False, "error": f"Código '{args.code}' no encontrado"},
                        ensure_ascii=False,
                    )
                )
        else:
            catalog = {
                code: {**data, "code": code} for code, data in ERROR_CATALOG.items()
            }
            print(
                json.dumps(
                    {"ok": True, "count": len(catalog), "catalog": catalog},
                    indent=2,
                        ensure_ascii=False,
                    )
            )


if __name__ == "__main__":
    sys.exit(wrap_main(_main, "vault_errors"))
