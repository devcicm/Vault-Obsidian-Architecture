"""Primitive package-owned de escritura atómica.

No decide qué nota se escribe ni conoce índices, ledger, scripts o una raíz de
runtime. Recibe una ruta ya contenida y deposita el texto mediante temporal y
``os.replace``. ``VAULT_FSYNC=1`` conserva la política histórica de
durabilidad opt-in para consumidores instalados y adaptadores legacy.
"""

from __future__ import annotations

import errno
import json
import os
import re
import time
import uuid
from pathlib import Path
from typing import Any, Callable, Optional, Sequence

from .bloqueo import comprobar_toma
from .ledger import exigir_escritura_permitida


Guarda = Callable[[Path, str], None]

#: Errores de Windows de un destino que otro proceso tiene abierto sin
#: compartir el borrado: acceso denegado (5) y violación de compartición (32).
_COMPARTICION = {5, 32}

#: Segundos que se reintenta el `os.replace` ante esa compartición. Medido en
#: r48 (2026-10-16): un antivirus o indexador abre la nota recién reemplazada
#: y el siguiente escritor, ya con el lock, recibía PERMISSION_DENIED.
PLAZO_DE_COMPARTICION = 2.0


def _fsync_enabled() -> bool:
    # Conserva la semántica de ``vault_entorno.leer``: sólo ``"1"`` activa
    # la durabilidad opt-in. Aceptar otros valores cambiaría silenciosamente
    # el contrato de los scripts legacy.
    return os.environ.get("VAULT_FSYNC") == "1"


def _escribir_temporal(temp: Path, text: str, encoding: str) -> None:
    """Escribe el temporal y sincroniza su descriptor si se solicitó."""
    # `newline=""`: el texto se deposita tal cual. Sin él, Windows traducía
    # cada `\n` a `\r\n` y deshacía el LF que el saneado acababa de fijar.
    with open(temp, "w", encoding=encoding, newline="") as handle:
        handle.write(text)
        if _fsync_enabled():
            handle.flush()
            os.fsync(handle.fileno())


def _fsync_si_procede(temp: Path) -> None:
    """Sincroniza el directorio padre sólo con ``VAULT_FSYNC=1``.

    ``escritura_atomica`` ya garantiza **atomicidad** por temporal y
    ``os.replace``: ningún lector observa contenido a medio escribir. La
    **durabilidad** ante un corte es una decisión independiente. No se paga por
    defecto porque las notas son reconstruibles y algunas operaciones escriben
    cientos de archivos; quien necesita persistencia opt-in fija
    ``VAULT_FSYNC=1``. En POSIX también se sincroniza el directorio padre para
    persistir el rename; Windows no ofrece ``O_DIRECTORY`` y ese paso no aplica.
    """
    if not _fsync_enabled() or not hasattr(os, "O_DIRECTORY"):
        return
    directory_fd = os.open(str(temp.parent), os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(directory_fd)
    finally:
        os.close(directory_fd)


def _reemplazar(temporary: Path, path: Path) -> None:
    """`os.replace` con reintento acotado de la compartición transitoria de Windows.

    El mismo transitorio que `bloqueo.soltar` ya reintenta con los locks. En
    POSIX un `PermissionError` no lleva `winerror` y sale a la primera: allí sí
    es un permiso. El fencing va antes de cada intento —quien pierde el lock
    mientras espera no reemplaza— y agotado el plazo se propaga el error.
    """
    hasta = time.monotonic() + PLAZO_DE_COMPARTICION
    while True:
        # Lo último antes del replace: quien perdió el lock de `path` mientras
        # escribía el temporal no pisa lo que escribió quien se lo quitó.
        comprobar_toma(path)
        try:
            os.replace(temporary, path)
            return
        except PermissionError as exc:
            if (getattr(exc, "winerror", None) not in _COMPARTICION
                    or time.monotonic() >= hasta):
                raise
        time.sleep(0.02)


def escritura_atomica(
    path: Path,
    text: str,
    encoding: str = "utf-8",
    guardas: Sequence[Guarda] = (),
) -> None:
    """Escribe ``path`` por temporal→replace y limpia el temporal si falla."""
    # La valla de cancelación (hallazgo 3.6) se comprueba en el DUEÑO de la
    # escritura, no en el llamador: esta función es la puerta por donde
    # pasan los escritores en crudo —los que declaran por qué no usan el
    # escritor canónico—, así que el veto cubre también a ellos sin tocar
    # cada tool.
    exigir_escritura_permitida()
    for guarda in guardas:
        guarda(path, text)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.parent / f".tmp.{os.getpid()}.{uuid.uuid4().hex[:8]}"
    try:
        _escribir_temporal(temporary, text, encoding)
        _fsync_si_procede(temporary)
        _reemplazar(temporary, path)
    except OSError as exc:
        if exc.errno == errno.ENOSPC:
            exc.errno = errno.ENOSPC
        raise
    finally:
        # El temporal se limpia SIEMPRE, también con `KeyboardInterrupt`: antes
        # solo se limpiaba en dos ramas de `except` y un Ctrl-C dejaba el
        # `.tmp.*` en el vault (medido el 2026-10-30, nota «Atomic-write
        # temporary file after KeyboardInterrupt»). `finally` cubre las dos
        # salidas —éxito y fallo— y `missing_ok` tolera que el `replace` ya
        # lo consumiera.
        try:
            temporary.unlink(missing_ok=True)
        except OSError:  # silencio: limpieza
            pass


def anexar_linea(
    path: Path,
    linea: str,
    encoding: str = "utf-8",
    guardas: Sequence[Guarda] = (),
) -> None:
    """Appends one line at the end of ``path``; written bytes are never rewritten.

    The append-only counterpart of ``escritura_atomica`` for line-oriented
    logs: the cost is the line, not the file. ``linea`` must not contain a
    newline; the terminator is added here. A file whose last byte is not a
    newline ends in a torn line (a crash mid-append): the new line starts on a
    line of its own, so the torn one stays visible to its reader and is never
    merged with the next record. One ``write`` per call under the caller's lock;
    ``VAULT_FSYNC=1`` syncs the descriptor, as for the atomic writer.
    """
    if "\n" in linea or "\r" in linea:
        raise ValueError("anexar_linea: the line must not contain a line break")
    exigir_escritura_permitida()
    for guarda in guardas:
        guarda(path, linea)
    path.parent.mkdir(parents=True, exist_ok=True)
    datos = (linea + "\n").encode(encoding)
    # The fencing check, as before every replace: whoever lost the lock does
    # not append after the one that took it.
    comprobar_toma(path)
    with open(path, "a+b") as handle:
        handle.seek(0, os.SEEK_END)
        if handle.tell():
            handle.seek(-1, os.SEEK_END)
            if handle.read(1) != b"\n":
                datos = b"\n" + datos
        handle.write(datos)
        if _fsync_enabled():
            handle.flush()
            os.fsync(handle.fileno())


#: El nombre exacto del temporal que escribe esta casa. Solo se borran
#: ficheros que lo cumplen: **sin esa prueba, el fichero es de alguien**
#: (hallazgo 4.2 del paper de la re-auditoría del vault).
PATRON_TEMPORAL = re.compile(r"^\.tmp\.\d+\.[0-9a-f]{8}$")


def _pid_vivo(pid: int) -> bool:
    """¿Hay un proceso con ese identificador?

    En Windows, `os.kill(pid, 0)` no existe; se pregunta a la API del
    sistema. Un proceso que existe pero no es nuestro (permisos) cuenta
    como vivo: ante la duda, no se borra nada.
    """
    if pid <= 0:
        return False
    if os.name == "nt":
        try:
            import ctypes

            PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
            ERROR_ACCESS_DENIED = 5
            kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
            handle = kernel32.OpenProcess(
                PROCESS_QUERY_LIMITED_INFORMATION, False, int(pid))
            if handle:
                kernel32.CloseHandle(handle)
                return True
            # D-H8: un proceso protegido o de otro usuario niega el acceso,
            # pero existe. Solo «parámetro inválido» significa que no hay pid.
            return ctypes.get_last_error() == ERROR_ACCESS_DENIED
        except (ImportError, AttributeError, OSError):
            # Ante la duda, el proceso se considera vivo: borrar el temporal
            # de alguien que quizá sigue escribiendo es peor que dejar basura.
            return True
    vivo = True
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        vivo = False
    except OSError:
        vivo = True  # ante la duda, vivo
    return vivo


def temporales_huerfanos(raiz: Path) -> list[dict]:
    """Los temporales que dejó una ejecución muerta, **y solo esos**.

    Un temporal es `.tmp.<pid>.<8 hex>` en la carpeta del fichero que se iba
    a escribir. La propiedad se demuestra por dos cosas a la vez:

    1. el **nombre** tiene la forma que esta casa le da a sus temporales —
       ningún otro fichero se llama así;
    2. el **pid** está muerto: si el proceso vive, la escritura está en
       curso y el temporal es suyo.

    Lo que no cumple las dos se queda: ante la duda, no se borra nada de
    nadie (la regla del modo agéntico: nada se borra).
    """
    huerfanos: list[dict] = []
    try:
        base = Path(raiz)
        candidatos = list(base.rglob(".tmp.*"))
    except OSError:
        return huerfanos
    for cand in candidatos:
        if not cand.is_file():
            continue
        if not PATRON_TEMPORAL.match(cand.name):
            continue
        partes = cand.name.split(".")
        try:
            pid = int(partes[2])
        except (IndexError, ValueError):  # silencio: default
            continue
        if _pid_vivo(pid):
            continue
        huerfanos.append({"path": str(cand), "pid": pid})
    return huerfanos


def limpiar_temporales(raiz: Path, *, dry_run: bool = False) -> dict:
    """Recoge los temporales huérfanos sin tocar nada cuya propiedad no se
    pueda demostrar.

    Devuelve el recuento de lo borrado (o de lo que se borraría) y de lo que
    se dejó, con el motivo. Tras una terminación forzada, el **fichero
    destino está intacto** (la escritura es temporal→rename): lo único que
    queda es el temporal, y esto lo recoge.
    """
    huerfanos = temporales_huerfanos(raiz)
    borrados: list[str] = []
    fallidos: list[dict] = []
    for h in huerfanos:
        if dry_run:
            borrados.append(h["path"])
            continue
        try:
            Path(h["path"]).unlink()
            borrados.append(h["path"])
        except OSError as exc:
            fallidos.append({"path": h["path"], "motivo": str(exc)[:160]})
    return {
        "temporales_encontrados": len(huerfanos),
        "temporales_borrados": len(borrados),
        "borrados": borrados,
        "fallidos": fallidos,
        "dry_run": dry_run,
    }


def apartar_ilegible(path: Path) -> Path:
    """Renombra `path` a `<nombre>.ilegible-<utc>-<hex>` y devuelve la ruta nueva.

    Para los registros de efecto lateral —trazas, contadores, logs de
    arreglos— que no deben tumbar la operación que anotan: un JSON que no se lee
    se **aparta** en vez de leerse como vacío y pisarse con la entrada nueva
    (auditoría del 2026-10-15, AP-51). El contenido queda entero junto al
    original para repararlo a mano, y el nombre queda libre para seguir.
    `os.replace` en el mismo directorio: no hay copia a medias.
    """
    sello = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    destino = path.with_name(f"{path.name}.ilegible-{sello}-{uuid.uuid4().hex[:6]}")
    os.replace(path, destino)
    return destino


# ── Mismo cuerpo ⇒ mismo documento (v41.12, el C3 del auditor) ──────────────


def _sin_sellos(datos: Any, sellos: frozenset) -> Any:
    """El cuerpo de un JSON sin sus claves de sello: lo que identifica el doc.

    Recurre en dicts y listas: los sellos pueden vivir anidados (los de
    `vault_graph_merge` cuelgan de `diagnostics.silo_flags`). Los JSON del
    dominio no tienen ciclos, así que la recursión es segura.
    """
    if isinstance(datos, dict):
        return {k: _sin_sellos(v, sellos) for k, v in datos.items()
                if k not in sellos}
    if isinstance(datos, list):
        return [_sin_sellos(v, sellos) for v in datos]
    return datos


def leer_json_dict(ruta: Path) -> dict:
    """El JSON de `ruta` como dict; `{}` si falta, es ilegible o no es un objeto.

    Único dueño del criterio (CN-05, MP-4 de la auditoría del 2026-12-03): los
    repositorios de seis contextos tenían este cuerpo copiado byte a byte en un
    método `leer_json`. Quien necesita distinguir «falta» de «corrupto» mira
    `ruta.exists()` o la coherencia del índice: aquí no se distingue (AP-37).
    """
    try:
        datos = json.loads(Path(ruta).read_text(encoding="utf-8"))
    except (FileNotFoundError, NotADirectoryError, json.JSONDecodeError, OSError):  # silencio: default
        return {}
    return datos if isinstance(datos, dict) else {}


def escribir_json_si_cambia(
    escribir_json: Callable[[Path, dict], None],
    ruta: Path,
    datos: dict,
    claves_de_sello: frozenset = frozenset(),
) -> bool:
    """Escribe `datos` solo si el cuerpo (sin sellos) difiere del disco.

    Devuelve True si escribió. Sin esto, cada regeneración de un índice o
    registro movía su sello de tiempo (`rebuiltAt`, `updated_at`, …) y el
    diff de bytes daba por trabajo una regeneración que no cambió nada — el
    parpadeo que el C3 del auditor midió por hash de contenido en la ola O1.

    Vive en el kernel porque lo llaman tres contextos distintos (Índices,
    Grafo, Gobernanza) y un cruce hacia Índices solo para traer esta función
    era deuda de arquitectura sin motivo. ES del kernel lo genérico: el
    mecanismo de comparar contra disco y decidir. Lo del dominio —qué claves
    son sello en SUS ficheros— lo declara cada llamador en `claves_de_sello`;
    el kernel no conoce ni `rebuiltAt` ni `updated_at`.

    `escribir_json` es la función del canal (bound method del puerto o
    `atomic_write_json`): el que compara pide la escritura, no la implementa.
    """
    sellos = frozenset(claves_de_sello or frozenset())
    cuerpo = _sin_sellos(datos, sellos)
    try:
        previo = json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        previo = None
    if isinstance(previo, dict) and _sin_sellos(previo, sellos) == cuerpo:
        return False
    escribir_json(ruta, datos)
    return True
