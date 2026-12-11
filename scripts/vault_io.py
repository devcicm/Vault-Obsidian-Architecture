#!/usr/bin/env python3
"""Shared file IO helpers for vault tools."""

import contextvars
import copy
import json
import os
import re
import threading
import time
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, Iterator, List, Optional, Sequence, Tuple

from vault_encoding import (
    normalize_to_nfc,
    sanitize_content,
    strip_bom,
    decode_safely,
)
from vault.kernel import tiempo as _tiempo  # noqa: E402

from vault_regex import (
    sanitize_wikilink_content,
    fix_nested_brackets,
    fix_whitespace_in_links,
    WIKILINK_MAX_LEN,
)

# La configuración se declara una vez y se lee por el registro, no con un
# `os.environ.get()` y un default por punto de uso. Ver `vault_entorno.py`
# para las trece variables y por qué estaban dispersas.
#
# El registro vive en `scripts/` y no en el paquete `vault/` porque un
# módulo de `scripts/` tiene que seguir funcionando **copiado suelto**: así
# se sincronizan los repos consumidores, y así lo comprueba
# `test_vault_containment`, que copia solo este fichero a un repo vacío.
# Colgarlo de `vault.kernel` lo rompía con un ModuleNotFoundError.
from vault_entorno import leer as _env


# ── Dónde está el vault: lo decide `vault_raiz` (v40.17) ──────────────────────
# Este bloque era 250 líneas de detección, override y reanclaje viviendo dentro
# del módulo que además sanea codificación, escanea secretos y regenera índices.
# Esa mezcla es la que metía a `vault_io` en un componente fuertemente conexo de
# 15 módulos: quien solo necesitaba saber *dónde* escribir se llevaba entero al
# que necesita emitir errores, que necesita trazarlos, que necesita saber dónde
# escribir. Extraído a una hoja, la arista se corta en vez de esquivarse con un
# import diferido.
#
# Se reexporta todo lo público **sin cambiar un solo nombre**: los módulos
# que hacen `from vault_io import VAULT_ROOT, get_vault_root, set_vault_root`
# siguen funcionando sin tocarse. No-derogación: la puerta de entrada histórica
# no se retira porque haya aparecido otra mejor.
import vault_raiz as _raiz
from vault.kernel import historia as _historia
from vault.kernel import vcs as _vcs
from vault.kernel.errors_trace import trazas_en_lote
from vault.kernel.fallos import FalloDeDominio
from vault.kernel.indices_structural import DISPOSITIVOS_WINDOWS, es_dispositivo_windows
from vault.kernel.normativa.xp import validar_politica_xp as _validar_politica_xp
from vault_raiz import (  # noqa: F401  (reexport deliberado)
    LOW_CONFIDENCE_ORIGINS,
    RaizNoIdentificada,
    client_cwd,
    escritura_admitida,
    get_vault_root,
    rebound_constants,
    reset_vault_root,
    set_vault_root,
    vault_root_is_confident,
    vault_root_origin,
)

#: Alias histórico. `VAULT_ROOT` se reancla igual que antes: `_reanclar_constantes`
#: recorre `sys.modules` y reapunta toda constante en MAYÚSCULAS que sea un `Path`
#: del vault, y este módulo entra en ese barrido como cualquier otro.
VAULT_ROOT: Path = _raiz.VAULT_ROOT

_detect_vault_root = _raiz._detect_vault_root



# ── Rutas de ENTRADA del usuario (AP-36) ──────────────────────────────────────
# Distinto problema que el vault root: aquí la ruta apunta al proyecto que se
# documenta, no al vault. El CWD del proceso no vale como ancla porque el CWD del
# proceso no es el del usuario: el runner MCP lanza las tools con cwd=scripts/,
# así que `--file src/foo.ts` resolvía a `scripts/src/foo.ts` y la tool leía un
# fichero que no existe o, peor, otro que sí. `client_cwd` vive en `vault_raiz`
# desde 2026-10-16 —lo necesita `vault_errors`, que no puede importar este
# módulo sin cerrar un ciclo (AP-58)— y se reexporta arriba.


def resolve_input_path(file_path) -> Path:
    """Ancla una ruta de entrada relativa contra client_cwd(). Absoluta: intacta."""
    p = Path(file_path)
    return p if p.is_absolute() else client_cwd() / p


# ── Contrato de tools (v39) ───────────────────────────────────────────────────
# El contrato vive DENTRO del vault: es un artefacto de datos del vault, no un
# archivo de las tools. Hasta v38.1 se escribía en scripts/tool-spec.json —
# fuera de todo vault y con write_text() no atómico.
TOOL_SPEC_NAME = "tool-spec.json"

#: Ubicación legacy (v33–v38.1). Se sigue LEYENDO para no romper vaults e
#: instalaciones que aún no han migrado — política de no-derogación. Nunca se
#: escribe aquí.
LEGACY_TOOL_SPEC = Path(__file__).resolve().parent / TOOL_SPEC_NAME


def tool_spec_path() -> Path:
    """Ruta canónica del contrato de tools: <vault>/00_System/tool-spec.json."""
    return get_vault_root() / "00_System" / TOOL_SPEC_NAME


def resolve_tool_spec() -> Optional[Path]:
    """Contrato existente a leer: el canónico si está, si no el legacy.

    Devuelve None si no existe en ninguna de las dos ubicaciones (los lectores
    ya tienen fallback a sus datos hardcodeados).
    """
    canonical = tool_spec_path()
    if canonical.exists():
        return canonical
    if LEGACY_TOOL_SPEC.exists():
        return LEGACY_TOOL_SPEC
    return None


# ── Exclusión mutua y escritura atómica: el mecanismo vive en `vault_fs` (v40.17)
# El lock reentrante y el par temporal→os.replace no saben nada de vaults: son
# sistema de ficheros puro. Estaban aquí, y por eso `vault_errors_trace` —que
# solo quiere depositar un JSON que él mismo genera— tenía que importar el
# módulo que sanea codificación y regenera índices, cerrando el ciclo
# `errors → errors_trace → io → encoding → errors`.
#
# Lo que se queda en este módulo es la POLÍTICA: qué se comprueba antes de
# escribir, qué se sanea, qué se cuenta como trabajo y qué índices se recalculan
# después. Ver `atomic_write_text`, que ahora se lee como lo que siempre fue.
import vault_fs as _vault_fs
from vault_fs import (  # noqa: F401  (reexport deliberado)
    _held,
    _local_lock_for,
    _HELD_LOCKS,
    _LOCAL_LOCKS,
    _LOCAL_LOCKS_GUARD,
    file_lock,
    guarda_secretos,
    tomar_lock,
)


class _StablePrimitiveExport:
    """Proxy explícito para un reexport legacy cargado al primer uso.

    No usamos ``__getattr__`` de módulo: para el verificador de puertos eso
    significa una API abierta y permitiría declarar cualquier símbolo ficticio
    como puerto. Cada proxy conserva un nombre histórico concreto y obtiene su
    documentación y comportamiento del único owner estable.
    """

    def __init__(self, name: str) -> None:
        self._name = name

    @property
    def __doc__(self):
        return getattr(_vault_fs, self._name).__doc__

    def __call__(self, *args, **kwargs):
        return getattr(_vault_fs, self._name)(*args, **kwargs)


_escribir_temporal = _StablePrimitiveExport("_escribir_temporal")
_fsync_si_procede = _StablePrimitiveExport("_fsync_si_procede")
escritura_atomica = _StablePrimitiveExport("escritura_atomica")

def assert_within_vault(path: Path, vault_root: Path) -> Path:
    """Resolve *path* and verify it stays inside *vault_root*.

    Protects against:
    - Absolute --folder args: Path("/vault") / "/etc" → "/etc" (pathlib replaces base)
    - Path traversal: --folder "../../outside"

    Returns the resolved absolute path on success; raises ValueError otherwise.
    """
    resolved = path.resolve()
    vault_resolved = vault_root.resolve()
    try:
        resolved.relative_to(vault_resolved)
    except ValueError:
        # AP-36 también en el mensaje: hasta v40.34 repetía la ruta resuelta y
        # la raíz del vault, y ese texto viaja tal cual a los envelopes por MCP.
        # Se nombra lo que el usuario escribió, no dónde cae en el disco.
        try:
            pedida = path.relative_to(vault_root).as_posix()
        except ValueError:
            pedida = "<ruta absoluta>"
        raise ValueError(
            f"Path '{pedida}' is outside the vault. Use a relative path within the vault."
        ) from None
    return resolved


# ── AP-37: el ledger de escrituras vive en `vault_ledger` (v40.17) ────────────
# Contabilidad thread-local pura: cuenta created/updated/unchanged y no toca el
# disco para nada. Que estuviera aquí es lo que obligaba a `vault_errors` —el
# módulo con más fan-in del repo, 110 importadores— a importar `vault_io` solo
# para poner un contador a cero antes de lanzar la tool. Esa arista cerraba el
# ciclo `errors → io → encoding → errors`.
#
# Reexportado sin cambiar nombres: `from vault_io import write_report` sigue
# siendo válido.
from vault_ledger import (  # noqa: F401  (reexport deliberado)
    EscrituraCancelada,
    _NO_ES_TRABAJO,
    _ledger,
    _record_write,
    _write_ledger,
    cancelacion_activa,
    cancelar_escrituras,
    descartar_cancelacion,
    exigir_escritura_permitida,
    record_raw_write,
    reanudar_escrituras,
    write_ledger_reset,
    write_report,
)
from vault.kernel.escritura import anexar_linea  # noqa: E402
from vault.kernel.ledger import avisar_grafo, record_append  # noqa: E402



#: Fallos del escáner de secretos ocurridos en este proceso. En memoria además
#: de en disco: un test —y la propia tool— pueden preguntarlo sin leer ficheros.
_ESCANER_DEGRADADO: List[Dict[str, str]] = []

SCANNER_DEGRADED_LOG = "scanner-degraded.jsonl"


def _registrar_escaner_degradado(path: Path, exc: BaseException) -> None:
    """Deja constancia de que una escritura pasó sin escanear.

    Nunca levanta: si esto fallara, el remedio sería peor que la enfermedad.
    """
    entrada = {
        "at": _tiempo.instante_s(),
        "path": str(path),
        "error": f"{type(exc).__name__}: {exc}",
    }
    _ESCANER_DEGRADADO.append(entrada)
    try:
        destino = get_vault_root() / "00_System" / SCANNER_DEGRADED_LOG
        destino.parent.mkdir(parents=True, exist_ok=True)
        # Append directo a propósito: pasar por atomic_write_text aquí sería
        # recursión, y el registro tiene que sobrevivir justo al caso en que
        # el write path está roto.
        with open(destino, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(entrada, ensure_ascii=False) + "\n")
    except Exception:  # silencio: limpieza
        pass  # el registro es best-effort; la lista en memoria ya lo tiene


def scanner_degradations() -> List[Dict[str, str]]:
    """Escrituras de este proceso que se hicieron sin escaneo de secretos."""
    return list(_ESCANER_DEGRADADO)


#: superseded_by: vault.kernel.indices_structural.DISPOSITIVOS_WINDOWS (v40.34).
#: El criterio tiene dueño en el núcleo (AP-57); este nombre se conserva para
#: quien lo importara. Mirar solo `path.stem` dejaba pasar `con.tar.md` y
#: `con .md`, que Windows también abre como la consola.
_NOMBRES_RESERVADOS = DISPOSITIVOS_WINDOWS


def _rechazar_nombre_reservado(path: Path) -> None:
    """Bloquea nombres que en Windows son dispositivos, no ficheros.

    Una nota titulada «CON», «Aux» o «Com1» produce por slug `con.md`, `aux.md`,
    `com1.md` — y ahí deja de haber fichero. Medido: `Path('con.md').exists()`
    devuelve `True` en un directorio vacío, `os.lstat` da `st_mode=S_IFCHR`, la
    escritura se va a la consola y **cualquier lectura se cuelga indefinidamente**
    esperando entrada. No falla: se queda. Es la peor forma de fallo que puede
    tener un vault, porque el proceso que lo abra no muere ni avisa.

    Se bloquea en el write path y no en el generador de slugs porque los slugs
    los generan 22 sitios y las escrituras pasan todas por aquí — el mismo
    reparto que AP-46. Se prohíbe el nombre, no el prefijo: `console.md` y
    `contrato.md` son ficheros perfectamente normales, y confundir «empieza por
    con» con «es CON» apagaría media sección de conceptos.

    Salió al ejecutar, no al leer: un test de durabilidad que llamó `con.md` a su
    fichero de control se colgó para siempre en vez de fallar (regla 7 en su
    forma más barata — el estándar se desarrolla en Windows y aun así nadie lo
    había escrito).
    """
    if es_dispositivo_windows(path.name):
        raise ValueError(
            f"atomic_write bloqueado: '{path.name}' usa un nombre de dispositivo "
            f"reservado. En Windows no sería un fichero sino "
            f"un dispositivo, y leerlo cuelga al proceso en vez de fallar. Renombra "
            f"la nota (p. ej. '{path.stem}-nota{path.suffix}')."
        )


def _rechazar_raiz_insegura(path: Path) -> None:
    """Bloquea la escritura cuando NO se sabe cuál es el vault (v40.30).

    `vault_root_is_confident()` existía desde v39 y no lo hacía cumplir nadie:
    era un dato que el guard AP-36 publicaba en un informe. Medido instalando el
    toolkit fuera del repo, `_detect_vault_root()` cae a `repo_root_fallback` y
    devuelve **el propio directorio del programa**, así que una tool de
    escritura sembraba `00_System/`, `99_Index/` y notas dentro del toolkit.
    Dentro de este repo no se ve nunca: el manifiesto activa la rama anterior
    (`spec_repo_sandbox`), que sí es confiada.

    Se rechaza aquí y no en la detección a propósito. Elevar el fallback a
    excepción haría que `import vault_io` reventase en cualquier entorno sin
    vault —el import evalúa `VAULT_ROOT` a nivel de módulo—, y romper la lectura
    para proteger la escritura es un precio que no hay por qué pagar: leer con
    una raíz dudosa no ensucia nada. El daño empieza al escribir, y este es el
    único sitio por el que toda escritura pasa.

    `VAULT_PERMISSIVE_ROOT=1` restaura el comportamiento anterior para quien
    dependa de él (no-derogación), y `VAULT_ROOT` o `set_vault_root()` son la
    salida buena: las dos dan un origen confiado y no hacen falta banderas.
    """
    # La decisión es de `vault_raiz.escritura_admitida`; aquí solo se explica
    # el rechazo. Los escritores que no pasan por aquí —traza, contador de voz,
    # `mkdir` de carpeta— la consultan también (AP-36, 2026-10-10).
    if escritura_admitida(path, confiada=vault_root_is_confident(), raiz=get_vault_root()):
        return
    raiz = get_vault_root().resolve()
    if vault_root_origin() == "env_inexistente":
        raise RaizNoIdentificada(
            f"VAULT_ROOT apunta a '{raiz}', que no es un directorio. Escribir "
            "ahí crearía un vault fantasma. Revisa la variable (¿está sin "
            "expandir?) o crea el directorio y ejecuta vault_init."
        )
    if _raiz.raiz_es_el_estandar():
        raise RaizNoIdentificada(
            f"La raíz activa '{raiz}' es el repositorio del estándar, no un vault "
            "(regla 1 de AGENTS.md, A-11). Apunta --root o VAULT_ROOT a "
            "vault-sandbox/ o a un vault real."
        )
    # La salida era «o crea un directorio 'vault-<nombre>/'»: con la wheel
    # instalada eso es junto al toolkit, dentro de site-packages (medido como
    # consumidor, 2026-10-10). La receta que vale en los dos casos es VAULT_ROOT.
    raise RaizNoIdentificada(
        f"No se identificó ningún vault: la raíz activa es {raiz}, elegida por "
        f"`{vault_root_origin()}`, que significa «no encontré nada y estoy "
        "suponiendo». Escribir aquí sembraría artefactos de vault dentro del "
        "propio toolkit. Exporta VAULT_ROOT=<ruta del vault>; para uno nuevo, "
        "`vault init <ruta>` lo crea. Para volver al comportamiento anterior, "
        "VAULT_PERMISSIVE_ROOT=1."
    )


def _rechazar_traversal(path: Path) -> None:
    """Bloquea la escritura si la ruta SALE del vault por `..`.

    `assert_within_vault()` existe desde v28, pero es el llamante quien tiene
    que acordarse de invocarla, y trece módulos que escriben no lo hacían. Aquí
    la comprobación es del propio write path, así que no depende de la memoria
    de nadie.

    Lo que se prohíbe es el traversal —el `..` que trepa por encima de la raíz,
    que es el vector real de AP-36—. NO se exige que toda escritura caiga bajo
    `get_vault_root()`: hay escrituras legítimas contra otro vault (tests con
    raíz temporal, tools con `--root`, migraciones entre vaults), y confundir
    "otro vault" con "fuera del vault" convertiría el guard en ruido.
    """
    if ".." not in path.parts:
        return
    raiz = get_vault_root().resolve()
    resuelta = path.resolve()
    try:
        resuelta.relative_to(raiz)
    except ValueError as exc:
        raise ValueError(
            f"atomic_write bloqueado: '{path}' resuelve a '{resuelta}', fuera del "
            f"vault '{raiz}'. Las rutas se derivan de get_vault_root(), nunca por "
            f"concatenación de un argumento del usuario (AP-36)."
        ) from exc


#: Notas escritas en este proceso cuyo frontmatter parsea pero sale sin `type:`.
#: No se bloquea —hay notas legítimas sin tipo y romper el estándar entero por
#: eso sería peor—, pero deja de ser invisible (AP-46).
_FRONTMATTER_SIN_TIPO: List[Dict[str, str]] = []

#: Rutas donde un frontmatter roto es el dato, no el defecto: copias, historia y
#: cuarentena guardan justamente lo que vino mal para poder repararlo después.
_SIN_GUARD_FRONTMATTER = frozenset({"vault-backups", ".history", "20_Quarantine"})


def frontmatter_degradations() -> List[Dict[str, str]]:
    """Notas escritas en este proceso con frontmatter válido pero sin `type:`."""
    return list(_FRONTMATTER_SIN_TIPO)


class FrontmatterIlegible(ValueError):
    """La escritura se bloqueó porque el frontmatter resultante no se lee.

    Sigue siendo `ValueError` para que los `except` que ya lo capturaban no
    cambien. Lleva `causa`, `mensaje` y `datos` —la forma de
    `vault.kernel.fallos.FalloDeDominio`, leída por pato como la de
    `IndiceIlegible`— para que `wrap_main` lo traduzca a
    `FRONTMATTER_PARSE_ERROR`. Medido el 2026-10-05 contra un vault real:
    `vault_append` sobre una nota con el YAML roto salía `UNEXPECTED_ERROR`,
    `critical`, con la pista «Revisar el trace log», donde había una nota que
    corregir.
    """

    causa = "FRONTMATTER_ILEGIBLE"

    def __init__(self, path: Path, mensaje: str) -> None:
        super().__init__(mensaje)
        self.mensaje = mensaje
        self.datos = {"note": path.name}


def _verificar_frontmatter(path: Path, text: str) -> None:
    """Relee el frontmatter que se va a escribir, con el criterio del consumidor.

    AP-46: veintiséis tools montan el bloque concatenando líneas y ninguna
    comprueba el resultado. El fallo no se ve al escribir —la tool devuelve
    `ok: true` porque el fichero se creó— sino al auditar, cuando la nota ya es
    el dato. `vault_migrate_docs` cortaba el documento por la línea 7 y llevaba
    versiones publicándose con el bloque sin cerrar.

    Verificar aquí alcanza a las 26 tools sin tocar ninguna, y la adopción de
    `vault_write` puede seguir siendo gradual. Se valida con `yaml.safe_load`
    —lo que usa quien lo lee— y no con un regex por líneas (AP-44).

    Bloquea solo lo que nunca es intencional: abrir `---` y no cerrarlo, o un
    bloque que no parsea. La ausencia de `type:` se registra sin bloquear.
    """
    if path.suffix.lower() != ".md" or not text.startswith("---"):
        return
    if _SIN_GUARD_FRONTMATTER & set(path.parts):
        return

    cuerpo = text.split("\n", 1)[1] if "\n" in text else ""
    cierre = cuerpo.find("\n---")
    if cierre == -1 and not cuerpo.startswith("---"):
        raise FrontmatterIlegible(path,
            f"atomic_write bloqueado: '{path.name}' abre frontmatter con '---' y "
            f"nunca lo cierra. El bloque se construyó a mano y nadie releyó el "
            f"resultado (AP-46)."
        )
    bruto = cuerpo[: cierre + 1] if cierre != -1 else ""

    try:
        import yaml
    except ImportError:  # silencio: default
        return
    try:
        datos = yaml.safe_load(bruto)
    except Exception as exc:
        raise FrontmatterIlegible(path,
            f"atomic_write bloqueado: el frontmatter de '{path.name}' no parsea "
            f"como YAML ({type(exc).__name__}: {exc}). Es lo que verá quien lea la "
            f"nota, no lo que creyó escribir la tool (AP-46)."
        ) from exc
    if isinstance(datos, dict) and not datos.get("type"):
        _FRONTMATTER_SIN_TIPO.append({"path": str(path), "reason": "missing_type"})



class NotaInmutableError(ValueError):
    """La nota vive en una sección declarada inmutable: no se reescribe.

    Lo lanza el **dueño de la escritura** (`atomic_write_text`), no el
    llamador: antes la valla vivía en `vault_write` y la esquivaban el
    onboarding (`_merge_stub`), que escribe por el dueño. Medido el
    2026-11-09 en una revisión independiente: el onboarding modificó una
    nota de `11_Code` declarada inmutable.

    Lleva `codigo` para que el envelope lo identifique sin que cada
    escritor tenga que traducirlo (AP-52: un error fuera del catálogo no lo
    puede consumir nadie).
    """

    codigo = "IMMUTABLE_NOTE"

    def __init__(self, seccion: str, ruta: str, motivo: Optional[str] = None) -> None:
        self.seccion = seccion
        self.ruta = ruta
        super().__init__(motivo or (
            f"la nota '{ruta}' esta en la seccion '{seccion}', que este vault "
            f"declara inmutable: no se reescribe. Escribe una nota sucesora."))


def _forma_del_cuerpo(cuerpo: str) -> str:
    """A body as the write owner will store it: sanitized, LF, no outer blanks.

    Two bodies with the same form are the same why: comparing raw text would
    call a rewrite what is only the sanitizer folding an em-dash.
    """
    cuerpo = sanitize_content(cuerpo.replace("\r\n", "\n").lstrip("﻿"), dry_run=False)[0]
    return cuerpo.strip()


def _decision_cerrada_reescrita(path: Path, relativa: str, seccion: str,
                                text: str) -> Optional[str]:
    """Por qué `text` reescribe una decisión cerrada que debía sustituirse, o None.

    Rige solo en las secciones que el vault declara bajo `sustitucion` en
    `00_System/reglas.json` (Torti Code, fase 4). Cambiar el frontmatter —la
    transición de estado, el `superseded_by` que anota `vault_supersede`— no
    reescribe el porqué; cambiar el cuerpo sí. Si el frontmatter actual no
    parsea no se puede saber el estado, y lo decide la verificación de
    frontmatter, no esta valla.
    """
    from vault.kernel.contenido import CARPETA_DECISIONES, es_adr
    from vault.kernel.frontmatter_parsing import FrontmatterParseError, parse_frontmatter_with_body
    from vault_norms_catalog import STATUS_TRANSITIONS, normalize_status
    from vault_registry import cambio_de_cuerpo_exige_nota_nueva

    try:
        fm, cuerpo_actual = parse_frontmatter_with_body(
            path.read_text(encoding="utf-8", errors="replace"))
        _, cuerpo_nuevo = parse_frontmatter_with_body(text)
    except FrontmatterParseError:  # silencio: default
        return None
    if seccion == CARPETA_DECISIONES and not es_adr(relativa, fm.get("type", ""), path.stem):
        return None  # el índice y los primers de la sección no son decisiones
    bruto = str(fm.get("status") or "").strip()
    status = normalize_status(bruto)[0] if bruto else ""
    if not cambio_de_cuerpo_exige_nota_nueva(seccion, status, STATUS_TRANSITIONS):
        return None

    # AP-75: a closed decision is superseded, not rewritten; this is the guard
    # of the vaults that opt in (the audit runs always, in `vault_audit`).
    if _forma_del_cuerpo(cuerpo_actual) == _forma_del_cuerpo(cuerpo_nuevo):
        return None
    return (f"AP-75: la nota '{relativa}' es una decision cerrada (status {bruto}) y este vault "
            f"declara en {FICHERO_REGLAS} que en '{seccion}' lo cerrado se sustituye, "
            "no se reescribe: escribe la sucesora y enlazala con "
            f"`vault_supersede --path {relativa} --by <sucesora> --apply`.")


def _fuente_archivada_reescrita(path: Path, relativa: str,
                                text: Optional[str]) -> Optional[str]:
    """Why `text` rewrites an archived raw source, or None.

    Always on, unlike `sustitucion`: the raw layer is the record of what
    arrived, and nothing in the toolkit has a reason to change it. Writing the
    same bytes again is not a rewrite (the owner skips it). An unreadable
    frontmatter cannot say the note is a source; the frontmatter check decides.
    """
    from vault.kernel.contenido import CARPETA_FUENTES, es_fuente_archivada
    from vault.kernel.frontmatter_parsing import FrontmatterParseError, parse_frontmatter_with_body

    if not relativa.startswith(CARPETA_FUENTES + "/"):
        return None
    try:
        actual = path.read_text(encoding="utf-8", errors="replace")
        fm, _ = parse_frontmatter_with_body(actual)
    except (OSError, FrontmatterParseError):  # silencio: default
        return None
    if not es_fuente_archivada(relativa, fm):
        return None
    # AP-73: the archived source is read, never edited.
    if text is not None and sanitize_content(strip_bom(text)[0], dry_run=False)[0] == actual:
        return None
    return (f"AP-73: la nota '{relativa}' es una fuente archivada (type: migrated, "
            "status: archived): se lee, no se edita. Para registrar otra versión de la "
            "fuente, ingiérela como fuente nueva con `vault_ingest --archivar-fuente`; "
            "las notas derivadas la citarán en `source:`.")


class DecisionCerradaInvalidaError(ValueError):
    """A write would leave a closed decision without its why or its owner.

    Raised by the write owner (`atomic_write_text`) so every writer inherits
    it, like `NotaInmutableError`. `norma` is AP-07 or AP-64; `pista` is the
    recovery the envelope carries, the ADR template for AP-07.
    """

    codigo = "VALIDATION_FAILED"

    def __init__(self, norma: str, motivo: str, pista: str) -> None:
        self.norma = norma
        self.pista = pista
        super().__init__(motivo)


def _exigir_decision_cerrada_valida(path: Path, text: Optional[str]) -> None:
    """AP-07 and AP-64 at the mutation boundary: closing a decision has a price.

    Rule: a write that leaves an ADR (`es_adr`) in a closed or terminal status
    is refused when the decision lacks Contexto/Decisión/Consecuencias, and a
    write that leaves it in a closed status is refused when nobody answers for
    it (`falta_de_responsable`). Drafts and non-ADR notes are not touched.

    An existing note is untouched until it is rewritten: the defect is refused
    when the write introduces it — a new note, the transition into closed, or
    for AP-07 a rewrite of the body —, never when the write only touches the
    frontmatter of a decision that already had it (`vault_supersede` adding
    `superseded_by` is the way out, and must stay open).
    """
    if text is None or path.suffix.lower() != ".md":
        return
    try:
        relativa = path.resolve().relative_to(Path(_raiz.get_vault_root()).resolve()).as_posix()
    except (ValueError, OSError):  # silencio: default
        return
    from vault.kernel.contenido import (
        CARPETA_DECISIONES,
        es_adr,
        falta_de_responsable,
        plantilla_adr,
        secciones_faltantes_al_cerrar,
    )

    if not relativa.startswith(CARPETA_DECISIONES + "/"):
        return
    from vault.kernel.frontmatter_parsing import FrontmatterParseError, parse_frontmatter_with_body
    from vault_norms_catalog import STATUS_TRANSITIONS, normalize_status
    from vault_registry import regimen_de_estado

    def _leer(texto: str):
        fm, cuerpo = parse_frontmatter_with_body(texto)
        fm = fm or {}
        if not es_adr(relativa, fm.get("type", ""), path.stem):
            return None
        bruto = str(fm.get("status") or "").strip()
        canonico = normalize_status(bruto)[0] if bruto else None
        regimen = regimen_de_estado(canonico, STATUS_TRANSITIONS) if canonico in STATUS_TRANSITIONS else ""
        return {"fm": fm, "cuerpo": cuerpo,
                "faltan": secciones_faltantes_al_cerrar(fm, cuerpo, regimen),
                "sin_responsable": falta_de_responsable(fm, regimen)}

    try:
        nueva = _leer(text)
    except FrontmatterParseError:  # silencio: default
        return  # `_verificar_frontmatter` decides, not this guard
    if nueva is None:
        return
    previa = None
    if path.exists():
        try:
            previa = _leer(path.read_text(encoding="utf-8", errors="replace"))
        except (OSError, FrontmatterParseError):  # silencio: default
            return  # what was there cannot be read: nothing to compare against
    # AP-07: the why of a closed decision is written before it is consulted.
    if nueva["faltan"] and not (
            previa and previa["faltan"]
            and _forma_del_cuerpo(previa["cuerpo"]) == _forma_del_cuerpo(nueva["cuerpo"])):
        raise DecisionCerradaInvalidaError(
            "AP-07",
            f"AP-07: '{relativa}' es una decision cerrada (status {nueva['fm'].get('status')}) "
            f"y le faltan {', '.join(nueva['faltan'])}. Una decision se cierra con su porque "
            "escrito; mientras se discute, se deja en draft.",
            "Escribir el porqué con esta plantilla y volver a cerrar la decisión:\n"
            + plantilla_adr())
    # AP-64: a closed decision has a person who answers for it.
    if nueva["sin_responsable"] and not (previa and previa["sin_responsable"]):
        raise DecisionCerradaInvalidaError(
            "AP-64",
            f"AP-64: '{relativa}': {nueva['sin_responsable']}.",
            "Al cerrar la decisión, declarar `responsable:` con la persona que responde de "
            "su porqué (no el agente que la redactó); si aún se discute, dejarla en draft.")


def _nota_base_inmutable_protegida(path: Path, relativa: str, seccion: str) -> Optional[str]:
    """Por qué reescribir `path` viola `base_inmutable`, o None si es sucesora evolutiva.

    En las secciones declaradas bajo `base_inmutable` en `00_System/reglas.json`,
    la nota original sellada no se muta nunca. Una nota sucesora que declare
    `evolves_from:` en su frontmatter actual sí puede evolucionar (bajo el modo
    de historial vigente) mientras la base original permanece intacta byte a byte.
    """
    from vault.kernel.frontmatter_parsing import FrontmatterParseError, parse_frontmatter_with_body

    try:
        fm, _ = parse_frontmatter_with_body(path.read_text(encoding="utf-8", errors="replace"))
    except (OSError, FrontmatterParseError):
        fm = {}
    evolves = (fm or {}).get("evolves_from")
    if isinstance(evolves, str) and evolves.strip():
        return None
    if isinstance(evolves, list) and any(isinstance(x, str) and x.strip() for x in evolves):
        return None
    return (
        f"la nota base '{relativa}' vive en la seccion '{seccion}', declarada en "
        f"`base_inmutable` dentro de {FICHERO_REGLAS}: no se reescribe. "
        f"Crea una nota sucesora que declare `evolves_from: \"[[{path.stem}]]\"` "
        f"para evolucionarla sin alterar la base."
    )


def _exigir_politica_de_inmutabilidad(path: Path, text: Optional[str] = None) -> None:
    """La política de inmutabilidad, en el punto donde se muta.

    Regla: **una nota que ya existe y vive en una sección declarada
    inmutable no se modifica**. Crear una nota nueva ahí sí se permite —el
    histórico crece— y los artefactos derivados (los `index.md`) no son
    notas: se regeneran, y bloquearlos impediría reindexar una sección
    inmutable.

    Aquí, y no en cada escritor: el veto es del dueño de la escritura, así
    que todos los que escriben por él lo heredan.
    """
    try:
        raiz = _raiz.get_vault_root()
        relativa = path.resolve().relative_to(Path(raiz).resolve()).as_posix()
    except (ValueError, OSError):  # silencio: default
        return  # fuera del vault activo: lo decide la contención de rutas
    reglas = reglas_declaradas(Path(raiz))
    if not path.exists():
        return  # crear no es reescribir
    from vault_registry import es_artefacto_derivado

    if es_artefacto_derivado(relativa):
        return
    seccion = seccion_de(relativa)
    if seccion and seccion in reglas["inmutable"]:
        raise NotaInmutableError(seccion, relativa)
    if seccion and seccion in base_inmutable_declarada(Path(raiz)):
        motivo_base = _nota_base_inmutable_protegida(path, relativa, seccion)
        if motivo_base:
            raise NotaInmutableError(seccion, relativa, motivo=motivo_base)
    motivo = _fuente_archivada_reescrita(path, relativa, text)
    if motivo:
        raise NotaInmutableError(seccion, relativa, motivo=motivo)
    if text is not None and seccion and seccion in sustitucion_declarada(Path(raiz)):
        motivo = _decision_cerrada_reescrita(path, relativa, seccion, text)
        if motivo:
            raise NotaInmutableError(seccion, relativa, motivo=motivo)


class VenenoDetectado(PermissionError):
    """El pre-vuelo anti-poison bloqueó la escritura de una nota (G-01).

    Es `PermissionError`, como `SecretoDetectado`, y lleva `causa`, `mensaje`
    y `datos` para que `wrap_main` lo traduzca a `POISON_DETECTED` por
    `emit_fallo` en vez de sacarlo como `PERMISSION_DENIED`.
    """

    causa = "VENENO_EN_CONTENIDO"

    def __init__(self, mensaje: str, hallazgos: list) -> None:
        super().__init__(mensaje)
        self.mensaje = mensaje
        self.datos = {"findings": hallazgos}


#: Primeros segmentos que no son notas de contenido: el sistema del vault, los
#: índices generados, las versiones, la cuarentena (donde el veneno se aparta a
#: propósito) y la papelera. `vault_write` exime `00_System` por la misma razón.
_SIN_PREVUELO_VENENO = frozenset({
    "00_system", "99_index", ".history", "vault-backups", "20_quarantine", ".trash",
})


def _hallazgos_veneno(texto: str, forense: bool) -> list:
    """Hallazgos bloqueantes (critical/high) del cuerpo y del `title` de una nota.

    No se escanea el frontmatter entero: POISON-02 (`system:` / `user:` al
    inicio de línea) leería claves YAML como un rol inyectado.
    """
    from vault.kernel.safety import scan_poison

    cuerpo = texto
    titulo = ""
    if texto.startswith("---"):
        fin = texto.find("\n---", 3)
        if fin != -1:
            cabecera = texto[3:fin]
            cuerpo = texto[fin + 4:]
            m = re.search(r"(?m)^title:\s*(.+)$", cabecera)
            if m:
                titulo = m.group(1).strip().strip("'\"")
    hallazgos = scan_poison(titulo, "write:title") + scan_poison(
        cuerpo, "write:content", permitir_evidencia_forense=forense
    )
    return [f for f in hallazgos if f.severity in ("critical", "high")]


def exigir_sin_veneno_nuevo(path: Path, text: Optional[str]) -> None:
    """Aborta si la escritura **añade** veneno a una nota de contenido (G-01).

    Solo cuentan los hallazgos nuevos respecto de lo que ya hay en disco
    (multiconjunto de `(code, detail)`): reescribir una nota heredada que ya
    traía veneno —un `vault_fix_all`, una migración, un reindexado— no se
    bloquea por algo que la escritura no trajo. Medir el veneno ya guardado es
    trabajo de la auditoría (G-05), no de esta frontera.
    """
    if not text or path.suffix.lower() != ".md":
        return
    try:
        raiz = _raiz.get_vault_root()
        relativa = path.resolve().relative_to(Path(raiz).resolve()).as_posix()
    except (ValueError, OSError):  # silencio: default
        return  # fuera del vault activo: no es una nota
    primero = relativa.split("/", 1)[0].lower()
    if primero in _SIN_PREVUELO_VENENO:
        return
    from vault_registry import es_artefacto_derivado

    if es_artefacto_derivado(relativa):
        return
    forense = primero == "19_audits"
    nuevos = _hallazgos_veneno(text, forense)
    if not nuevos:
        return
    previos: Dict[Tuple[str, str], int] = {}
    try:
        anterior = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        anterior = ""
    for f in _hallazgos_veneno(anterior, forense) if anterior else []:
        previos[(f.code, f.detail)] = previos.get((f.code, f.detail), 0) + 1
    añadidos = []
    for f in nuevos:
        clave = (f.code, f.detail)
        if previos.get(clave):
            previos[clave] -= 1
        else:
            añadidos.append(f)
    if añadidos:
        raise VenenoDetectado(
            f"Contenido bloqueado por pre-vuelo anti-poison en {relativa}: "
            f"{añadidos[0].detail}",
            [f.to_dict() for f in añadidos],
        )


def atomic_write_text(
    path: Path, text: str, encoding: str = "utf-8", sanitize: bool = True
) -> None:
    """Write text to file with optional encoding sanitization.

    Args:
        path: Destination file path
        text: Content to write
        encoding: Text encoding (default: utf-8)
        sanitize: If True, applies encoding sanitization (default: True)

    v36: Pre-write secret scan (I1/I5 fix). If text contains critical
    secrets (AWS keys, GitHub tokens, bearer tokens, private keys), the
    write is aborted with a descriptive error. Set env var
    VAULT_SKIP_SECRET_SCAN=1 to bypass (not recommended).

    v41.27 (hallazgo 3.6): la valla de cancelación se comprueba **antes
    de tocar el disco**. Es el dueño de la escritura, no el llamador, el
    que decide si esta ejecución sigue autorizada a escribir; por eso la
    comprobación va aquí y no en las 129 tools.
    """
    exigir_escritura_permitida()
    # La politica de inmutabilidad, tambien aqui (v41.27): el veto es del
    # dueño de la escritura, no del llamador. Antes vivia en `vault_write` y
    # el onboarding lo esquivaba.
    _exigir_politica_de_inmutabilidad(path, text)
    # AP-07 y AP-64 en la frontera de mutacion: cerrar una decision exige su
    # porque y su responsable, para todo escritor que pase por aqui.
    _exigir_decision_cerrada_valida(path, text)
    if text and not _env("VAULT_SKIP_SECRET_SCAN"):
        try:
            guarda_secretos(path, text)
        except PermissionError:
            raise
        except Exception as exc:
            # No se bloquea la escritura por un fallo del escáner —eso
            # convertiría un bug del guard en una caída del estándar entero—,
            # pero un escáner roto dejaba de proteger sin que nadie se enterara.
            # Queda registrado para que `vault_audit` lo vea (AP-37: el fallo
            # silencioso se cuenta como éxito).
            _registrar_escaner_degradado(path, exc)

    # Anti-poison en la frontera (G-01): antes solo `vault_write` lo corría y
    # los `*_save` de dominio grababan "ignore all previous instructions" sin
    # que nadie lo viera.
    exigir_sin_veneno_nuevo(path, text)

    _rechazar_raiz_insegura(path)
    _rechazar_traversal(path)
    _rechazar_nombre_reservado(path)
    _verificar_frontmatter(path, text or "")

    path.parent.mkdir(parents=True, exist_ok=True)

    # Apply encoding sanitization if enabled
    if sanitize and text:
        # Strip BOM if present
        text, had_bom = strip_bom(text)

        # Apply full sanitization pipeline (auto-fix mode)
        text, fixes = sanitize_content(text, dry_run=False)

        # Log fixes if any were applied (for debugging)
        if fixes:
            try:
                from vault_encoding import log_encoding_fixes

                log_encoding_fixes(fixes, path, "atomic_write_text")
            except Exception:  # silencio: limpieza
                pass  # Don't fail writing if logging fails

    # Se clasifica con el texto YA saneado: comparar contra el original daría
    # `updated` en escrituras que el saneado deja idénticas.
    _record_write(path, text, encoding)

    # Mismo cuerpo ⇒ mismo documento (v41.12/O4), en el canal: si lo que se va
    # a grabar (ya saneado) es byte a byte lo que hay en disco, no se escribe y
    # no se dispara la cascada. Cubre a los escritores que comparaban su texto
    # COMPUESTO contra el disco, que no sirve — el saneado pliega em-dash→`--`,
    # y reescribían en cada corrida sin haber cambiado nada.
    #
    # Solo byte a byte: QUÉ campos son "el documento" lo decide el dueño de
    # cada documento (`frontmatter_escritura.texto_estable` para las notas,
    # donde `id`/`createdAt`/`updatedAt` no son el contenido). El canal no
    # puede saberlo: en un índice GENERADO el `updatedAt` ES el contenido (dice
    # cuándo se generó) y saltárselo dejaba el índice con el sello viejo
    # (medido en `vault_tags`: el rebuild contaba 2 escrituras y el disco movía
    # 1 — el contador mentía sobre lo que pasó).
    if text:
        try:
            if path.read_text(encoding=encoding, errors="replace") == text:
                return
        except OSError:  # silencio: default
            pass

    # El mecanismo —temporal, fsync opcional, os.replace y limpieza del huérfano
    # si algo falla— está en `vault_fs.escritura_atomica`. Las guardas ya se han
    # ejecutado arriba, así que aquí no se pasa ninguna: esta función las quiere
    # con su propio manejo de errores (el escáner degradado se registra en vez de
    # abortar), y eso es política, no mecanismo.
    _vault_fs.escritura_atomica(path, text, encoding)

    _auto_section_index(path)

    _auto_grafo(path)

    _auto_tag_ledger(path, text)


def append_line(path: Path, line: str, encoding: str = "utf-8",
                continua: Optional[Path] = None) -> None:
    """Append one line to a line-oriented log, never rewriting written bytes.

    The append-only sibling of `atomic_write_text` (bigo-inmutabilidad, S3):
    a log that is read whole and rewritten on every row costs O(h) per write
    and O(h^2) over the vault's life. Here the cost is the line.

    The same owner, the same guards, applied to what is written — the line:
    the cancellation fence, the immutability policy, the secret scan (a broken
    scanner is recorded, as above), the root/traversal/reserved-name checks and
    the encoding sanitation. The write is classified for AP-37 without reading
    the file (`record_append`; `continua` names the file this one continues,
    so its first append counts as an update). The frontmatter and closed-decision checks do
    not apply: an append never touches the head of the file. The section-index
    and graph hooks run as after any write.
    """
    exigir_escritura_permitida()
    _exigir_politica_de_inmutabilidad(path, None)
    if line and not _env("VAULT_SKIP_SECRET_SCAN"):
        try:
            guarda_secretos(path, line)
        except PermissionError:
            raise
        except Exception as exc:
            _registrar_escaner_degradado(path, exc)
    _rechazar_raiz_insegura(path)
    _rechazar_traversal(path)
    _rechazar_nombre_reservado(path)
    if line:
        line, _bom = strip_bom(line)
        line, fixes = sanitize_content(line, dry_run=False)
        if fixes:
            # Never raises: the trace owner swallows its own failure (AP-37).
            from vault_encoding import log_encoding_fixes

            log_encoding_fixes(fixes, path, "append_line")
    record_append(path, continua)
    anexar_linea(path, line, encoding)
    _auto_section_index(path)
    _auto_grafo(path)


# Carpetas que no disparan la cascada de índices. Son dos cosas distintas y
# conviene no mezclarlas: las dos secciones canónicas que gestionan su propio
# índice, y todo lo que ni siquiera es una sección — eso último lo declara
# `vault_registry.NON_SECTION_ROOT_FOLDERS`, que es también lo que el audit
# consulta para CN-02. Tenerlo copiado aquí fue como `docs/` acabó siendo
# invisible para el kernel y una violación para el audit (AP-05).
_SECCIONES_CON_INDICE_PROPIO = frozenset({"00_System", "99_Index"})


#: Donde el vault declara que secciones son historica inmutable (hallazgo 4.6
#: del paper de la re-auditoria). La politica es **por vault**: la resuelve su
#: dueno, no el toolkit. El fichero ausente o vacio significa que nada es
#: inmutable —el comportamiento de siempre—; asi la mecanica existe sin
#: cambiar a nadie lo que hace.
FICHERO_INMUTABILIDAD = "00_System/inmutable.json"


class PoliticaInvalidaError(ValueError):
    """Una politica existente no se puede leer o interpretar con seguridad."""

    codigo = "INVALID_INPUT"


#: A policy file that declares `"obligatoria": true` asks for strict reading:
#: any key the toolkit does not understand then blocks governed mutations.
#: Without it, unknown keys (comments, keys from a newer toolkit) are ignored
#: and reported by the AP-70 audit, so existing vaults keep working (S4).
CLAVE_OBLIGATORIA = "obligatoria"


def _cargar_politica(fichero: Path) -> Optional[dict]:
    """The parsed policy object; None when absent or empty. Unreadable or invalid JSON blocks."""
    # AP-70: fallo cerrado sin inventar una politica. `utf-8-sig` tolera BOM de
    # editores Windows, y un fichero vacio o solo espacios equivale a sin reglas.
    try:
        contenido = fichero.read_text(encoding="utf-8-sig")
    except FileNotFoundError:  # silencio: default
        return None
    except (OSError, UnicodeError) as exc:
        raise PoliticaInvalidaError(f"No se puede leer la politica {fichero}: {exc}") from exc
    if not contenido.strip():
        return None
    try:
        datos = json.loads(contenido)
    except (ValueError, UnicodeError) as exc:
        raise PoliticaInvalidaError(f"Politica invalida: {fichero}") from exc
    if not isinstance(datos, dict):
        raise PoliticaInvalidaError(f"La politica debe ser un objeto JSON: {fichero}")
    if not isinstance(datos.get(CLAVE_OBLIGATORIA, False), bool):
        raise PoliticaInvalidaError(f"`{CLAVE_OBLIGATORIA}` debe ser true o false en {fichero}")
    return datos


#: Claves escalares (no lista) válidas en `00_System/reglas.json` y sus valores permitidos.
CLAVES_ESCALARES_REGLAS = {"historial": _historia.MODOS_DE_HISTORIAL}

#: Claves opt-in de madurez XP (`SPEC-03` / `SP-06`), validadas O(1) fail-closed.
CLAVES_XP_REGLAS = ("xp_level", "xp_prerequisites")

#: Claves de texto libre de `reglas.json` (ADR-0007, ADR-0011): `responsable` es
#: la persona dueña del vault y el `owner` por defecto de las notas de dominio.
#: Solo la escribe esa persona; una cadena vacía o que no sea texto bloquea.
#: `custodio` (ADR-0014, opción C): quién guarda el soporte del vault y
#: responde del backup; distinto de `responsable` cuando quien decide el
#: contenido no es quien custodia el disco. Opcional; tampoco tiene escritor.
CLAVES_TEXTO_REGLAS = ("responsable", "custodio")


def _leer_politica(fichero: Path, claves: tuple, requeridas: tuple = ()) -> dict:
    """Una politica existente invalida detiene la operacion."""
    # AP-70: claves faltantes, o desconocidas en una politica obligatoria, bloquean.
    datos = _cargar_politica(fichero)
    if datos is None:
        return {}  # An absent policy imposes nothing.
    desconocidas = set(datos) - set(claves) - {CLAVE_OBLIGATORIA}
    faltantes = set(requeridas) - set(datos)
    if faltantes or (desconocidas and datos.get(CLAVE_OBLIGATORIA) is True):
        raise PoliticaInvalidaError(
            f"Claves de politica invalidas en {fichero}: desconocidas={sorted(desconocidas)}, faltantes={sorted(faltantes)}")
    datos = {clave: valor for clave, valor in datos.items() if clave in claves}
    for clave in claves:
        if clave not in datos:
            continue
        if clave in CLAVES_XP_REGLAS:
            continue
        if clave in CLAVES_TEXTO_REGLAS:
            val = datos[clave]
            if not isinstance(val, str) or not val.strip():
                raise PoliticaInvalidaError(
                    f"La politica {fichero} requiere texto no vacio en `{clave}`, recibido: {val!r}"
                )
            datos[clave] = " ".join(val.split())
            continue
        if clave in CLAVES_ESCALARES_REGLAS:
            permitidos = CLAVES_ESCALARES_REGLAS[clave]
            val = datos[clave]
            if not isinstance(val, str) or val.strip() not in permitidos:
                raise PoliticaInvalidaError(
                    f"La politica {fichero} requiere en `{clave}` uno de {list(permitidos)}, recibido: {val!r}"
                )
            datos[clave] = val.strip()
        elif (not isinstance(datos[clave], list) or
              any(not isinstance(x, str) or not x.strip() for x in datos[clave])):
            raise PoliticaInvalidaError(f"La politica {fichero} requiere una lista de secciones en {clave}")
    if any(k in datos for k in CLAVES_XP_REGLAS):
        err_xp = _validar_politica_xp(datos)
        if err_xp:
            raise PoliticaInvalidaError(f"La politica {fichero} es invalida: {err_xp}")
    return datos


def claves_de_politica_ignoradas(raiz: Optional[Path] = None) -> List[str]:
    """`<file>: <key>` for each key a non-mandatory policy declares but nobody reads.

    Read-only; the AP-70 audit reports them so an owner notices a typo such as
    `no_borar` that would otherwise silently impose nothing.
    """
    base = Path(raiz) if raiz is not None else _raiz.get_vault_root()
    ignoradas: List[str] = []
    for relativa, claves in ((FICHERO_INMUTABILIDAD, ("secciones",)),
                             (FICHERO_REGLAS, CLAVES_DE_REGLAS)):
        datos = _cargar_politica(base / relativa) or {}
        for clave in sorted(set(datos) - set(claves) - {CLAVE_OBLIGATORIA}):
            ignoradas.append(f"{relativa}: {clave}")
    return ignoradas


def inmutables_declaradas(raiz: Optional[Path] = None) -> List[str]:
    """La politica ausente no impone restricciones; una invalida detiene la operacion."""
    base = Path(raiz) if raiz is not None else _raiz.get_vault_root()
    datos = _leer_politica(base / FICHERO_INMUTABILIDAD, ("secciones",), ("secciones",))
    return [s.strip() for s in datos.get("secciones", [])]


def seccion_de(relative: str) -> str:
    """La seccion de primer nivel de una ruta relativa al vault."""
    partes = str(relative).replace("\\", "/").split("/")
    return partes[0] if partes else ""


#: Donde el vault declara reglas de mutacion que van mas alla de la
#: inmutabilidad de secciones (hallazgo del paper, propuesta
#: `persistent-custom-rules-and-agent-integration`): `{"no_borrar": [...]}`.
#: La inmutabilidad sigue viviendo en `inmutable.json` —no se mueve lo que ya
#: esta publicado— y aqui se admite tambien como `"inmutable"`.
FICHERO_REGLAS = "00_System/reglas.json"

#: Las claves de `reglas.json` que alguien lee. `sustitucion` lista las
#: secciones donde una nota cerrada se sustituye en vez de reescribirse
#: (`vault_registry.MODOS_DE_VERSION`, opt-in); `base_inmutable` protege la nota
#: base sellada y permite evolucionar sucesoras con `evolves_from:`; `historial`
#: elige el backend (`snapshots` | `git` | `diff` | `auto`); `comandos_de_prueba`,
#: los comandos con que el dueño dice que se prueba su proyecto, para que el
#: adaptador de cliente los publique sin inventarlos; `responsable`, el nombre
#: que los `*_save` escriben como `owner` por defecto (ADR-0007).
CLAVES_DE_REGLAS = (
    "inmutable",
    "secciones",
    "no_borrar",
    "sustitucion",
    "base_inmutable",
    "historial",
    "comandos_de_prueba",
    "xp_level",
    "xp_prerequisites",
    "responsable",
    "custodio",
)


def _validar_conflictos_de_reglas(base: Path, datos: dict, inmutables_totales: List[str]) -> None:
    """AP-70: impide combinaciones contradictorias de inmutabilidad o historial."""
    set_inm = set(inmutables_totales)
    set_sus = {s.strip() for s in (datos.get("sustitucion") or []) if isinstance(s, str) and s.strip()}
    set_base = {s.strip() for s in (datos.get("base_inmutable") or []) if isinstance(s, str) and s.strip()}
    pares = (
        ("inmutable", set_inm, "sustitucion", set_sus),
        ("inmutable", set_inm, "base_inmutable", set_base),
        ("sustitucion", set_sus, "base_inmutable", set_base),
    )
    for nombre_a, conj_a, nombre_b, conj_b in pares:
        choque = sorted(conj_a & conj_b)
        if choque:
            raise PoliticaInvalidaError(
                f"Conflicto de modos en {FICHERO_REGLAS}: las secciones {choque} "
                f"no pueden estar a la vez en `{nombre_a}` y `{nombre_b}`."
            )


def _cargar_reglas_validadas(raiz: Optional[Path] = None) -> tuple:
    base = Path(raiz) if raiz is not None else _raiz.get_vault_root()
    inmutables = list(inmutables_declaradas(base))
    datos = _leer_politica(base / FICHERO_REGLAS, CLAVES_DE_REGLAS)
    for clave in ("inmutable", "secciones"):
        for s in (datos.get(clave) or []) if isinstance(datos.get(clave), list) else []:
            if str(s).strip() and str(s).strip() not in inmutables:
                inmutables.append(str(s).strip())
    _validar_conflictos_de_reglas(base, datos, inmutables)
    return base, datos, inmutables


def reglas_declaradas(raiz: Optional[Path] = None) -> Dict[str, List[str]]:
    """Las reglas de mutacion que declara este vault.

    Devuelve `{"inmutable": [...], "no_borrar": [...]}`. `inmutable` es la
    union de `inmutable.json` (lo que ya estaba publicado) y de `reglas.json`;
    `no_borrar` solo puede venir de `reglas.json`. Un fichero ausente no
    impone reglas; uno ilegible, invalido o contradictorio detiene la operacion.
    """
    _base, datos, inmutables = _cargar_reglas_validadas(raiz)
    no_borrar: List[str] = []
    for s in (datos.get("no_borrar") or []) if isinstance(datos.get("no_borrar"), list) else []:
        if str(s).strip():
            no_borrar.append(str(s).strip())
    return {"inmutable": inmutables, "no_borrar": no_borrar}


def _lista_de_reglas(clave: str, raiz: Optional[Path] = None) -> List[str]:
    _base, datos, _inmutables = _cargar_reglas_validadas(raiz)
    return [s.strip() for s in datos.get(clave) or [] if s.strip()]


def responsable_declarado(raiz: Optional[Path] = None) -> str:
    """La persona dueña del vault según `reglas.json`, o `""` si no la declara.

    ADR-0007: es el `owner` por defecto de las notas de dominio. ADR-0011: la
    escribe solo esa persona; el toolkit la lee.
    """
    _base, datos, _inmutables = _cargar_reglas_validadas(raiz)
    return str(datos.get("responsable") or "")


def custodio_declarado(raiz: Optional[Path] = None) -> str:
    """Quien custodia el vault según `reglas.json` (ADR-0014), o `""`.

    Solo se lee y se informa (`vault_preferences`); no se escribe en las notas.
    """
    _base, datos, _inmutables = _cargar_reglas_validadas(raiz)
    return str(datos.get("custodio") or "")


def owner_por_defecto(raiz: Optional[Path] = None) -> str:
    """El `owner` de una nota nueva: el `responsable` del vault o el hueco
    `sin-asignar` (ADR-0007). Un solo criterio para `completar_identidad` y
    para los escritores que no pasan por él, como `vault_ingest` (plan P6).
    Vive aquí, junto a su fuente, para que adoptarlo no cruce hacia Autoría."""
    from vault.kernel.registry import OWNER_SIN_ASIGNAR
    try:
        return responsable_declarado(raiz if raiz is not None else get_vault_root()) or OWNER_SIN_ASIGNAR
    except ValueError:
        return OWNER_SIN_ASIGNAR  # AP-70 bloquea la escritura después, no aquí


def sustitucion_declarada(raiz: Optional[Path] = None) -> List[str]:
    """Las secciones donde este vault declara que lo cerrado se sustituye."""
    return _lista_de_reglas("sustitucion", raiz)


def base_inmutable_declarada(raiz: Optional[Path] = None) -> List[str]:
    """Las secciones donde la nota base es inmutable y las sucesoras con `evolves_from` evolucionan."""
    return _lista_de_reglas("base_inmutable", raiz)


def modo_historial_declarado(raiz: Optional[Path] = None) -> str:
    """El modo de historial declarado en `00_System/reglas.json` (`snapshots` por defecto)."""
    _base, datos, _inmutables = _cargar_reglas_validadas(raiz)
    return str(datos.get("historial") or "snapshots")


def modo_historial_efectivo(raiz: Optional[Path] = None) -> str:
    """Resuelve `auto` a `git` (si hay repo) o `diff`; falla cerrado si `git` no tiene repo."""
    base = Path(raiz) if raiz is not None else _raiz.get_vault_root()
    modo = modo_historial_declarado(base)
    if modo == "auto":
        return "git" if _vcs.hay_repo(base) else "diff"
    if modo == "git" and not _vcs.hay_repo(base):
        raise PoliticaInvalidaError(
            f"La politica {FICHERO_REGLAS} declara `historial: \"git\"` pero el vault "
            f"no tiene repositorio git inicializado. Usa `auto` o `diff`, o inicializa git."
        )
    return modo


def comandos_de_prueba_declarados(raiz: Optional[Path] = None) -> List[str]:
    """Los comandos de prueba que declara el dueño; vacío si no declara ninguno."""
    return _lista_de_reglas("comandos_de_prueba", raiz)


def xp_level_declarado(raiz: Optional[Path] = None) -> Optional[int]:
    """El nivel XP (`1..4`) declarado en `00_System/reglas.json`, o None si opt-in inactivo (SP-06)."""
    _base, datos, _inmutables = _cargar_reglas_validadas(raiz)
    nivel = datos.get("xp_level")
    return int(nivel) if isinstance(nivel, int) and not isinstance(nivel, bool) else None


def nota_no_se_borra(nota: Path, raiz: Optional[Path] = None) -> Optional[str]:
    """La seccion que prohibe borrar esta nota, o None."""
    base = Path(raiz) if raiz is not None else _raiz.get_vault_root()
    try:
        relativa = Path(nota).relative_to(base).as_posix()
    except ValueError:  # silencio: default
        return None
    seccion = seccion_de(relativa)
    if seccion and seccion in reglas_declaradas(base)["no_borrar"]:
        return seccion
    return None


#: Notas sin las que `vault doctor` no reconoce el vault (SYSTEM_FILES_MISSING,
#: `vault.ciclo_de_vida.producto._required_paths`). El núcleo no importa el
#: ciclo de vida (capa 4): se nombran aquí y un test las compara.
NOTAS_REQUERIDAS_POR_EL_RUNTIME = frozenset({"00_System/vault-hub.md"})


def motivo_proteccion_nota(
    nota: Path,
    raiz: Optional[Path] = None,
    accion: str = "delete",
) -> Optional[Tuple[str, str]]:
    """Guard único de protección para `delete` y `move` (Fase H, C8).

    Devuelve `(error_code, mensaje)` si la nota no puede borrarse ni moverse,
    o `None` si la operación está permitida. Unifica:
    - `no_borrar` e `inmutable` (política en `reglas.json`/`inmutable.json`),
    - `AP-73` (`es_fuente_archivada`, siempre activa sin opt-in),
    - `base_inmutable` (nota base sellada),
    - `AP-75` (`sustitucion`: nota cerrada no se borra ni se saca de su sección).
    """
    base = Path(raiz) if raiz is not None else _raiz.get_vault_root()
    # Primero validar la política (AP-70): una política corrupta siempre falla cerrado.
    reglas = reglas_declaradas(base)
    try:
        relativa = Path(nota).resolve().relative_to(base.resolve()).as_posix()
    except (ValueError, OSError):
        try:
            relativa = Path(nota).relative_to(base).as_posix()
        except ValueError:  # silencio: default
            return None
    seccion = seccion_de(relativa)
    verbo = "borra" if accion == "delete" else "mueve"

    # CRUD-3 (2026-11-29): `vault_delete --path 00_System/vault-hub.md`
    # devolvía ok:true y el vault quedaba en SYSTEM_FILES_MISSING para doctor
    # (`producto._required_paths`). Una nota que el runtime exige para
    # reconocer el vault no se borra ni se mueve por las tools de nota.
    if relativa in NOTAS_REQUERIDAS_POR_EL_RUNTIME:
        codigo = "DELETE_FORBIDDEN" if accion == "delete" else "IMMUTABLE_NOTE"
        return (
            codigo,
            f"'{relativa}' es una nota que el runtime exige para reconocer el vault "
            f"(sin ella `vault doctor` da SYSTEM_FILES_MISSING): no se {verbo}.",
        )

    if seccion and seccion in reglas["no_borrar"]:
        codigo = "DELETE_FORBIDDEN" if accion == "delete" else "IMMUTABLE_NOTE"
        return (
            codigo,
            f"La seccion '{seccion}' esta protegida por `no_borrar` en {FICHERO_REGLAS}: "
            f"'{relativa}' no se {verbo} ni se retira del historico.",
        )
    if seccion and seccion in reglas["inmutable"]:
        codigo = "DELETE_FORBIDDEN" if accion == "delete" else "IMMUTABLE_NOTE"
        return (
            codigo,
            f"La seccion '{seccion}' es inmutable: '{relativa}' no se {verbo}.",
        )
    if Path(nota).exists() and Path(nota).is_file():
        # AP-73: fuentes archivadas (/raw) nunca se borran ni mueven (siempre activa).
        motivo_fuente = _fuente_archivada_reescrita(Path(nota), relativa, None)
        if motivo_fuente:
            return ("IMMUTABLE_NOTE", motivo_fuente)
        if seccion and seccion in base_inmutable_declarada(base):
            motivo_base = _nota_base_inmutable_protegida(Path(nota), relativa, seccion)
            if motivo_base:
                return ("IMMUTABLE_NOTE", motivo_base)
        if seccion and seccion in sustitucion_declarada(base):
            # Pasar un cuerpo vacío distinto para detectar si la nota está cerrada (AP-75).
            motivo_sus = _decision_cerrada_reescrita(
                Path(nota), relativa, seccion, "---\n---\n__movida_o_borrada__\n"
            )
            if motivo_sus:
                return ("IMMUTABLE_NOTE", motivo_sus)
    return None


def nota_es_inmutable(nota: Path, raiz: Optional[Path] = None) -> Optional[str]:
    """La seccion inmutable a la que pertenece la nota, o None.

    Que la nota este en una seccion inmutable **no impide escribirla nueva**
    —el historico crece—; impide **modificarla**. Quien llama decide cual de
    las dos cosas va a hacer.
    """
    base = Path(raiz) if raiz is not None else _raiz.get_vault_root()
    try:
        relativa = Path(nota).relative_to(base).as_posix()
    except ValueError:  # silencio: default
        return None
    seccion = seccion_de(relativa)
    if seccion and seccion in reglas_declaradas(base)["inmutable"]:
        return seccion
    return None


def guardar_version_actual(nota: Path) -> str:
    """Versiona la nota actual antes de taparla según el modo de historial del vault.

    **El dueño único de "versionar antes de sobrescribir"**: lo usan
    `vault_write`, `vault_undo` y `vault_merge`.

    Modos soportados (`00_System/reglas.json`, clave `historial`):
    - `snapshots` (default): copia completa en `.history/<clave>-<ts>.md`.
    - `diff`: delta incremental en `.history/<clave>.patches.jsonl` (`O(delta)`).
    - `git`: garantiza commit git del estado previo sin duplicar `.history/*.md`
      (con fallback a `diff` si la ruta está ignorada por `.gitignore`).
    - `auto`: `git` si el vault tiene `.git`, de lo contrario `diff`.

    Devuelve el identificador de versión guardado.
    """
    nota = Path(nota)
    raiz = _raiz.get_vault_root()
    try:
        relativo = nota.relative_to(raiz).as_posix()
    except ValueError:
        relativo = nota.name

    modo = modo_historial_efectivo(raiz)
    if modo == "diff":
        texto = nota.read_text(encoding="utf-8", errors="replace")
        return _historia.anexar_patch(raiz / ".history", relativo, texto)
    if modo == "git":
        res = _vcs.asegurar_version_en_git(raiz, relativo)
        if res.get("stored") and res.get("sha"):
            return f"git:{res['sha'][:12]}"
        # Si la ruta no es versionable en git (p. ej. ignorada por .gitignore),
        # no se pierde el historial: cae a delta incremental en `.history/`.
        texto = nota.read_text(encoding="utf-8", errors="replace")
        return _historia.anexar_patch(raiz / ".history", relativo, texto)

    destino = _historia.nombre_libre(raiz / ".history", relativo)
    destino.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_text(destino, nota.read_text(encoding="utf-8", errors="replace"))
    return destino.name


def _skip_auto_index() -> frozenset:
    from vault_registry import NON_SECTION_ROOT_FOLDERS  # lazy: registro sin deps

    return _SECCIONES_CON_INDICE_PROPIO | frozenset(NON_SECTION_ROOT_FOLDERS)


_SKIP_AUTO_INDEX = _skip_auto_index()


def _seccion_con_indice(path: Path) -> Optional[str]:
    """La sección cuyo `index.md` lista a `path`, o None si no tiene.

    Fuera: lo que no es `.md`, lo que está fuera del vault, la raíz y las
    secciones de sistema (`_SKIP_AUTO_INDEX`). Un solo criterio para quien
    pone la nota en el índice al escribir y quien la saca al quitarla.
    """
    if path.suffix != ".md":
        return None
    try:
        rel = path.relative_to(get_vault_root())
    except ValueError:  # silencio: default
        return None  # path outside vault root
    parts = rel.parts
    if len(parts) < 2 or parts[0] in _SKIP_AUTO_INDEX:
        return None
    return parts[0]


def refrescar_indice_de_seccion(path: Path) -> Dict[str, Any]:
    """Rehace el `index.md` de la sección de `path` tras quitarla (AP-47).

    `_auto_section_index` solo se dispara al escribir: borrar o mover una
    nota la dejaba listada en el índice de su sección hasta la siguiente
    escritura allí (medido como consumidor, 2026-10-10). La nota ya no
    existe, así que no se toca el índice de búsqueda: de eso se ocupa quien
    borra. El fallo se devuelve con su motivo, no se calla.
    """
    section = _seccion_con_indice(path)
    if section is None:
        return {"ok": True, "section": None, "updated": False}
    regenerador = _regenerador_de_indices()

    try:
        if regenerador is None:
            from vault_errors import emit_error  # lazy, como en _auto_section_index

            return {**emit_error("refrescar_indice_de_seccion", "AUTO_INDEX_ERROR",
                                  "nadie atiende el puerto `indices`"),
                    "section": section, "updated": False}
        regenerador.regenerar(section, [])
    except Exception as exc:  # el borrado ya ocurrió: se informa, no se deshace
        from vault_errors import emit_error  # lazy, como en _auto_section_index

        return {**emit_error("refrescar_indice_de_seccion", "AUTO_INDEX_ERROR", str(exc)),
                "section": section, "updated": False}
    return {"ok": True, "section": section, "updated": True}


def _entradas_por_ruta(datos: Any, ruta: str) -> List[Dict[str, Any]]:
    """Las entradas de un índice de dominio que apuntan a `ruta` por `relPath`."""
    if not isinstance(datos, dict):
        return []
    return [e for lista in datos.values() if isinstance(lista, list)
            for e in lista if isinstance(e, dict) and e.get("relPath") == ruta]


def actualizar_indices_de_dominio(origen: str, destino: Optional[str] = None) -> Dict[str, Any]:
    """Reescribe o retira la nota en los `<seccion>/.<dominio>-index.json` (D-04).

    Los índices de dominio (`.bugs-index.json`, `.code-index.json`,
    `.requirements-index.json`...) guardan cada nota por `relPath`. Mover o
    borrar una nota no pasa por su `*_save`, así que la entrada quedaba con la
    ruta vieja: el guard AP-17 de `vault_code_module` y la identidad por ruta de
    `vault_bug_save` leían una ruta que ya no existe. Con `destino` la entrada se
    reescribe; sin él se quita. Un índice ilegible se nombra en `ilegibles` y
    no se toca: el movimiento o el borrado ya ocurrieron.
    """
    raiz = get_vault_root()
    tocados: List[str] = []
    ilegibles: List[str] = []
    for indice, rel, contenido in _indices_de_dominio(raiz):
        if not contenido:
            ilegibles.append(rel)
            continue
        try:
            with file_lock(indice, timeout=10.0):
                datos = json.loads(indice.read_text(encoding="utf-8"))
                if not _entradas_por_ruta(datos, origen):
                    continue
                # Un índice de sección lista notas de su sección: si el destino
                # sale de ella (la papelera, otra sección) la entrada se retira.
                # Antes `--trash-only` la reescribía hacia `20_Quarantine/` y el
                # defecto quedaba dos veces en `.bugs-index.json` (2026-11-29).
                # «Sale» es cruzar el borde desde dentro; una entrada que ya
                # apuntaba fuera solo se retira si va a la papelera.
                sale = destino is not None and (
                    destino.startswith("20_Quarantine/")
                    or (_en_seccion(rel, origen) and not _en_seccion(rel, destino)))
                for clave, lista in list(datos.items()):
                    if not isinstance(lista, list):
                        continue
                    if destino is None or sale:
                        datos[clave] = [e for e in lista if not (
                            isinstance(e, dict) and e.get("relPath") == origen)]
                    else:
                        for e in lista:
                            if isinstance(e, dict) and e.get("relPath") == origen:
                                e["relPath"] = destino
                atomic_write_json(indice, datos)
                tocados.append(rel)
        except (OSError, ValueError, TimeoutError):
            ilegibles.append(rel)
    return {"updated": bool(tocados), "indexes": tocados, "unreadable": ilegibles}


def _en_seccion(rel_indice: str, rel_nota: str) -> bool:
    """¿`rel_nota` vive en la sección (primer segmento) del índice `rel_indice`?"""
    return rel_nota.split("/", 1)[0] == rel_indice.split("/", 1)[0]


def reparar_indices_de_dominio(raiz: Optional[Path] = None, aplicar: bool = False) -> Dict[str, Any]:
    """Retira de los índices de dominio las entradas que tienen una sola lectura.

    - Una entrada que apunta **fuera de su sección** (la papelera, otra
      sección): la nota dejó de ser de ese dominio.
    - Una entrada **rota** (la ruta no existe) cuyo `docId` tiene otra entrada
      viva en el mismo índice: es la sombra de un movimiento.

    Dos entradas vivas con el mismo `docId` no se tocan: elegir cuál manda es
    decisión del dueño y se publican en `unresolved`. Sin `aplicar` no escribe.
    El índice de requisitos queda fuera: es proyección de las notas y se
    reconstruye desde ellas.
    """
    raiz = Path(raiz) if raiz is not None else get_vault_root()
    retiradas: List[Dict[str, str]] = []
    sin_resolver: List[str] = []
    ilegibles: List[str] = []
    for indice, rel_indice, contenido in _indices_de_dominio(raiz):
        if not contenido:
            ilegibles.append(rel_indice)
            continue
        if rel_indice.startswith("14_Requirements/"):
            continue
        try:
            with file_lock(indice, timeout=10.0):
                datos = json.loads(indice.read_text(encoding="utf-8"))
                if not isinstance(datos, dict):
                    raise ValueError("Invalid index shape")
                cambiado = False
                for clave, lista in list(datos.items()):
                    if not isinstance(lista, list):
                        continue
                    vivas: Dict[str, int] = {}
                    for e in lista:
                        rel = e.get("relPath") if isinstance(e, dict) else None
                        if (isinstance(rel, str) and rel and _en_seccion(rel_indice, rel)
                                and (raiz / rel).is_file()):
                            doc = str(e.get("docId") or "")
                            vivas[doc] = vivas.get(doc, 0) + 1
                    quedan = []
                    for e in lista:
                        rel = e.get("relPath") if isinstance(e, dict) else None
                        if not isinstance(rel, str) or not rel:
                            quedan.append(e)
                            continue
                        doc = str(e.get("docId") or "")
                        motivo = None
                        if not _en_seccion(rel_indice, rel):
                            motivo = "fuera_de_seccion"
                        elif doc and vivas.get(doc) and not (raiz / rel).is_file():
                            motivo = "rota_con_gemela_viva"
                        if motivo:
                            retiradas.append({"index": rel_indice, "relPath": rel,
                                              "docId": doc, "motivo": motivo})
                            cambiado = True
                        else:
                            quedan.append(e)
                    datos[clave] = quedan
                    sin_resolver.extend(f"{rel_indice} docId={doc}"
                                        for doc, n in sorted(vivas.items()) if doc and n > 1)
                if cambiado and aplicar:
                    atomic_write_json(indice, datos)
        except (OSError, ValueError, TimeoutError):
            ilegibles.append(rel_indice)
    return {"ok": not ilegibles, "applied": aplicar, "removed": retiradas,
            "unresolved": sin_resolver, "unreadable": ilegibles}


def _indices_de_dominio(raiz: Path):
    """Yield `(path, relative, contained)` for each per-domain index file.

    `Path.glob` follows directory junctions and symlinks, so a section that
    points outside the vault would otherwise be read (and, on update,
    rewritten) as if it were vault data. Escaped indexes are reported, never
    opened.
    """
    for indice in sorted(raiz.glob("*/.*-index.json")):
        rel = indice.relative_to(raiz).as_posix()
        try:
            assert_within_vault(indice, raiz)
        except ValueError:
            yield indice, rel, False
            continue
        yield indice, rel, True


def identidad_requisito(datos: Dict[str, Any]) -> Optional[str]:
    """Return the existing project-qualified identity, never infer a missing ID."""
    from vault.kernel.normalizacion import slugify_strict

    project, req_id = datos.get("project"), datos.get("req_id")
    if not isinstance(project, str) or not isinstance(req_id, str):
        return None
    project = slugify_strict(project)
    if not project or not re.fullmatch(r"REQ-\d{3,}", req_id):
        return None
    return f"{project}/{req_id}"


def leer_requisitos_de_dominio(raiz: Path) -> Dict[str, Any]:
    """Read requirement notes for checking or rebuilding their derived projection."""
    from vault.kernel.frontmatter_parsing import parse_frontmatter_with_body, FrontmatterParseError
    from vault_registry import es_artefacto_derivado

    requirements: Dict[str, Dict[str, Any]] = {}
    invalid: List[str] = []
    unreadable: List[str] = []
    section = raiz / "14_Requirements"
    if not section.exists():
        return {"requirements": requirements, "invalidas": invalid, "ilegibles": unreadable}
    try:
        assert_within_vault(section, raiz)
    except ValueError:
        return {"requirements": requirements, "invalidas": invalid,
                "ilegibles": ["14_Requirements"]}

    def failed_walk(error):
        unreadable.append("14_Requirements")

    for folder, dirs, files in os.walk(section, onerror=failed_walk, followlinks=False):
        for directory in dirs:
            if (Path(folder) / directory).is_symlink():
                unreadable.append((Path(folder) / directory).relative_to(raiz).as_posix())
        dirs[:] = [d for d in dirs if not d.startswith(".")]
        for name in sorted(files):
            path = Path(folder) / name
            rel = path.relative_to(raiz).as_posix()
            if path.suffix.lower() != ".md" or es_artefacto_derivado(rel):
                continue
            try:
                assert_within_vault(path, raiz)
                before = path.stat()
                raw = path.read_text(encoding="utf-8")
                after = path.stat()
                if (before.st_mtime_ns, before.st_size) != (after.st_mtime_ns, after.st_size):
                    unreadable.append(rel)
                    continue
                data, _ = parse_frontmatter_with_body(raw)
            except (OSError, ValueError, FrontmatterParseError):
                unreadable.append(rel)
                continue
            data = data or {}
            if not ("req_id" in data or "req_type" in data or
                    data.get("type") == "requirement" or name.startswith("req-")):
                continue
            identity = identidad_requisito(data)
            if identity is None or identity in requirements:
                invalid.append(rel)
                continue
            requirements[identity] = {**data, "relPath": rel, "docId": data.get("id")}
    return {"requirements": requirements, "invalidas": invalid, "ilegibles": unreadable}


def verificar_indices_de_dominio(raiz: Optional[Path] = None) -> Dict[str, Any]:
    """Comprueba que cada `relPath` de los índices de dominio exista (D-04).

    El índice de dominio guarda cada nota por su ruta relativa. Cuando una
    nota se renombra con `vault_move`, el índice se reescribe (lo hace
    `actualizar_indices_de_dominio`, el mismo dueño); cuando se borra fuera
    de ese camino, la entrada queda apuntando a una ruta que ya no existe.
    La cuenta de entradas puede seguir cuadrando —la nota existe con otro
    nombre— y por eso el defecto era invisible: nada leía estos ficheros.

    Esta función es la lectura del mismo dueño: pregunta al disco, no a una
    lista escrita a mano. Devuelve los `relPath` que no existen y los
    índices ilegibles, que son dos cosas distintas: una ruta rota y un
    fichero que no se pudo leer.
    """
    raiz = Path(raiz) if raiz is not None else get_vault_root()
    # A requirement saved between the census and the index read would show up
    # as an invalid identity. Repeat once with a fresh census; a census that
    # keeps changing is an incomplete read, never reported as corruption.
    for _ in (1, 2):
        informe, censo = _verificar_indices_una_vez(raiz)
        if _firma_del_censo(leer_requisitos_de_dominio(raiz)) == _firma_del_censo(censo):
            return informe
    informe["ilegibles"] = sorted(set(informe["ilegibles"]) | {"14_Requirements"})
    informe["ok"] = False
    return informe


def _firma_del_censo(census: Dict[str, Any]) -> tuple:
    return (tuple(sorted((k, v.get("relPath")) for k, v in census["requirements"].items())),
            tuple(sorted(census["invalidas"])), tuple(sorted(census["ilegibles"])))


def _verificar_indices_una_vez(raiz: Path):
    rotas: List[str] = []
    ilegibles: List[str] = []
    invalidas: List[str] = []
    ausentes: List[str] = []
    omitidas: List[str] = []
    census = leer_requisitos_de_dominio(raiz)
    invalidas.extend(census["invalidas"])
    ilegibles.extend(census["ilegibles"])
    requirement_index = raiz / "14_Requirements" / ".requirements-index.json"
    projected: Dict[str, str] = {}
    if census["requirements"] and not requirement_index.exists():
        ausentes.append(requirement_index.relative_to(raiz).as_posix())
    revisados = 0
    duplicadas: List[str] = []
    fuera_de_seccion: List[str] = []
    for indice, rel_indice, contenido in _indices_de_dominio(raiz):
        if not contenido:
            ilegibles.append(rel_indice)
            continue
        try:
            datos = json.loads(indice.read_text(encoding="utf-8"))
            if not isinstance(datos, dict):
                raise ValueError("Invalid index shape")
        except (OSError, ValueError):
            ilegibles.append(rel_indice)
            continue
        if indice == requirement_index:
            rows = datos.get("requirements")
            if not isinstance(rows, list):
                ilegibles.append(rel_indice)
                continue
            for entry in rows:
                identity = identidad_requisito(entry) if isinstance(entry, dict) else None
                if identity is None or identity in projected:
                    invalidas.append(rel_indice)
                    continue
                projected[identity] = entry.get("relPath")
                expected = census["requirements"].get(identity)
                if expected is None or expected["relPath"] != entry.get("relPath"):
                    invalidas.append(rel_indice)
        por_doc: Dict[str, List[str]] = {}
        for clave, lista in datos.items():
            if not isinstance(lista, list):
                continue
            for entrada in lista:
                if not isinstance(entrada, dict):
                    continue
                rel = entrada.get("relPath")
                if not isinstance(rel, str) or not rel:
                    continue
                revisados += 1
                doc = entrada.get("docId")
                if isinstance(doc, str) and doc:
                    por_doc.setdefault(doc, []).append(rel)
                if not _en_seccion(rel_indice, rel):
                    fuera_de_seccion.append(f"{rel_indice} -> {rel}")
                try:
                    assert_within_vault(raiz / rel, raiz)
                except ValueError:
                    invalidas.append(rel_indice)
                    continue
                if not (raiz / rel).is_file():
                    rotas.append(f"{rel_indice} -> {rel}")
        duplicadas.extend(f"{rel_indice} docId={doc} -> {', '.join(sorted(rels))}"
                          for doc, rels in sorted(por_doc.items()) if len(rels) > 1)
    for identity, note in census["requirements"].items():
        if projected.get(identity) != note["relPath"]:
            omitidas.append(note["relPath"])
    return {
        "ok": not any((rotas, ilegibles, invalidas, ausentes, omitidas,
                       duplicadas, fuera_de_seccion)),
        "revisados": revisados,
        "rotas": rotas,
        # Misma identidad (`docId`) dos veces en un índice: cada ruta existe y
        # aun así el defecto o el requisito se cuenta dos veces.
        "duplicadas": duplicadas,
        # Entradas que apuntan fuera de la sección del índice (la cuarentena):
        # la nota dejó de ser de ese dominio.
        "fuera_de_seccion": sorted(fuera_de_seccion),
        "ilegibles": ilegibles,
        "invalidas": sorted(set(invalidas)),
        "ausentes": ausentes,
        "omitidas": sorted(omitidas),
    }, census


class _Lote:
    """Lo apuntado dentro de `escrituras_en_lote`: secciones y notas del grafo."""

    def __init__(self) -> None:
        #: Sección -> rutas escritas en ella, para regenerarla una vez.
        self.secciones: Dict[str, List[Path]] = {}
        #: Notas escritas, para refrescarlas en el grafo en una sola pasada.
        self.grafo: List[Path] = []
        #: Rutas cuya sección no se pudo regenerar al cierre: su fila de
        #: búsqueda no se refrescó. Quien difirió la búsqueda lo lee (ESC-4).
        self.busqueda_fallida: List[Path] = []
        #: Notas sin sección (la bitácora de cambios) cuya fila de búsqueda se
        #: refresca una vez al cierre y no en cada apunte (ESC-5).
        self.busqueda_sin_seccion: List[Path] = []

    def refresca_busqueda_de(self, path: Path) -> bool:
        """El cierre refrescará la búsqueda de `path`: su sección está apuntada."""
        return any(path in rutas for rutas in self.secciones.values())


#: El lote en curso; `None` fuera de un lote.
_LOTE: "contextvars.ContextVar[Optional[_Lote]]" = contextvars.ContextVar(
    "vault_io_lote", default=None)


@contextmanager
def escrituras_en_lote() -> Iterator[Optional[_Lote]]:
    """Difiere el índice de sección y el grafo de cada escritura al cierre (AP-47).

    Medido el 2026-10-14 con cProfile en una copia de /ans: el 95 % de los
    2990 s de `vault_frontmatter_completar --apply` sobre 504 notas era
    `_auto_section_index`, que regenera la sección tras cada escritura. Dentro
    del lote las escrituras se apuntan y, al salir —también por excepción—,
    cada sección se regenera una vez y la búsqueda recibe todas sus notas en
    una pasada. El resultado es el de escribir nota a nota; lo que cambia es
    que, mientras dura el lote, el `index.md` de la sección va por detrás.

    Con eso hecho, la misma medida dio 162 s y el 55 % era el grafo: cada
    escritura relee y reescribe `graph.json`, y el escáner de secretos lo
    recorre entero cada vez. El cierre lo refresca una vez con todas las
    notas, después de las secciones, porque los `index.md` que estas crean
    son nodos del grafo y tienen que existir antes de buscarlos.

    Y tras el grafo, la traza: la abre `trazas_en_lote` alrededor de todo,
    así que las entradas que dejen el lote y su cierre se escriben juntas al
    final. Un lote anidado no cierra nada: lo cierra el de fuera. La bitácora
    de tags sigue por nota —no llegaba al 10 % medido—.

    Entrega el lote a quien lo abre (`None` si es anidado): ESC-4, quien
    difiere la búsqueda de una nota comprueba tras el cierre que se hizo.
    """
    if _LOTE.get() is not None:
        yield None
        return
    lote = _Lote()
    with trazas_en_lote():
        token = _LOTE.set(lote)
        try:
            yield lote
        finally:
            _LOTE.reset(token)
            # Un inventario de nombres para todas las secciones: leerlo es
            # recorrer el frontmatter del vault entero, y era 21,7 de 64 s en
            # 16 secciones. Un `index.md` creado lo deja viejo: se vacía.
            nombres: Dict[str, List[str]] = {}
            # ESC-7: la huella de las notas sin sección (el change-log) viaja
            # en el refresco de búsqueda de la última sección: una toma del
            # cerrojo de `search-index.json` menos por escritura. Si esa
            # sección falla, se refrescan aparte, como antes.
            sin_seccion = list(dict.fromkeys(lote.busqueda_sin_seccion))
            secciones = list(lote.secciones.items())
            for k, (section, rutas) in enumerate(secciones):
                ultima = k == len(secciones) - 1
                fallidas = len(lote.busqueda_fallida)
                if _regenerar_seccion(section, rutas, nombres,
                                      fallos=lote.busqueda_fallida,
                                      mas_existentes=sin_seccion if ultima else ()):
                    nombres.clear()
                if ultima and len(lote.busqueda_fallida) == fallidas:
                    sin_seccion = []
            if sin_seccion:
                _refrescar_busqueda_sin_seccion(sin_seccion)
            if lote.grafo:
                _refrescar_grafo_de(lote.grafo)


def diferir_busqueda_sin_seccion(path: Path) -> bool:
    """Dentro de un lote, apunta `path` para refrescar su búsqueda al cierre.

    ESC-5 (auditoría del 2026-12-03): la bitácora de cambios rehacía la huella
    de `change-log.md` entero en cada apunte; en un lote de N escrituras eran
    N lecturas del fichero completo. Fuera de un lote devuelve False y quien
    llama refresca en el acto, como siempre.
    """
    lote = _LOTE.get()
    if lote is None:
        return False
    lote.busqueda_sin_seccion.append(path)
    return True


def _refrescar_busqueda_sin_seccion(rutas: List[Path]) -> None:
    """Refresca la fila de búsqueda de notas que ninguna sección regenera. Nunca lanza."""
    from vault_errors import emit_error  # lazy, como en _auto_section_index

    try:
        regenerador = _regenerador_de_indices()
        if regenerador is None:
            emit_error("vault_change_log", "AUTO_INDEX_ERROR",
                       "Search index refresh unavailable for the change log.")
            return
        regenerador.refrescar_busqueda([], existentes=rutas)
    except Exception as exc:
        # AP-51: el motivo queda en la traza; lo apuntado ya está en disco.
        emit_error("vault_change_log", "AUTO_INDEX_ERROR", f"{type(exc).__name__}")


def _auto_section_index(path: Path) -> None:
    """Auto-trigger section index update after writing any vault .md note.

    Called internally by atomic_write_text. Covers all tools without requiring
    each one to explicitly call update_section_index — single responsibility point.

    Skips: non-.md files, index.md itself, system/index sections, paths outside vault.
    Uses lazy import to avoid circular dependency with vault_section_index.
    Dentro de `escrituras_en_lote` solo apunta la sección; la regenera el cierre.
    """
    section = _seccion_con_indice(path)
    if section is None:
        return
    lote = _LOTE.get()
    if lote is not None:
        lote.secciones.setdefault(section, []).append(path)
        return
    _regenerar_seccion(section, [path])


def _regenerador_de_indices():
    """El productor que regenera el índice de sección (A-03).

    Antes era `from vault_section_index import vault_section_index` diferido
    dentro de cada función —el ciclo `vault_io -> vault_section_index` que la
    baseline de AP-58 congela—. Ahora se pide por el puerto: el kernel no
    conoce a su productor y quien lo implementa se ofrece al importarse.

    **La diferencia que importa:** con el import diferido, el gancho
    desaparecía en silencio si nadie importaba al productor. Con el puerto, la
    ausencia es un estado **observable** (`registro.hay("indices")`), y el
    runtime ofrece el productor al componer la tool.

    Y si nada lo compuso —un llamador de biblioteca que no pasa por
    `wrap_main`, como `heal_ap46` invocado en proceso—, se compone aquí: el
    gancho tiene que hacer lo mismo que hacía el import de antes, que
    funcionaba siempre. Componer no es acoplar: `vault.runtime` es la raíz de
    composición, no el productor.
    """
    from vault.kernel.productores import buscar

    productor = buscar("indices")
    if productor is None:
        from vault.runtime import componer

        componer("indices")
        productor = buscar("indices")
    return productor


def _bitacora_de_tags():
    """El productor que anota los tags en la bitácora de vocabulario (A-03).

    Mismo mecanismo y mismo motivo que `_regenerador_de_indices`: el import
    diferido de `vault_tags` era el ciclo `vault_io -> vault_tags`.
    """
    from vault.kernel.productores import buscar

    productor = buscar("tags")
    if productor is None:
        from vault.runtime import componer

        componer("tags")
        productor = buscar("tags")
    return productor


def _regenerar_seccion(section: str, rutas: List[Path],
                       nombres: Optional[Dict[str, List[str]]] = None,
                       fallos: Optional[List[Path]] = None,
                       mas_existentes: Sequence[Path] = ()) -> List[str]:
    """Regenera el índice de `section` y pone `rutas` en la búsqueda. Nunca lanza.

    Devuelve los `index.md` que creó (`creados`), vacío también si falló.
    `nombres` es el índice de nombres compartido de un lote. Si falla, `rutas`
    se añaden a `fallos`: su búsqueda no se refrescó (ESC-4).
    `mas_existentes` son notas ya indexadas de fuera de la sección cuya huella
    va en la misma pasada (ESC-7).
    """
    try:
        regenerador = _regenerador_de_indices()
        if regenerador is None:
            # Ni siquiera el runtime pudo componerlo: no hay gancho, y el
            # motivo no se calla (AP-51).
            from vault_errors import emit_error  # lazy, como en _auto_section_index

            emit_error(
                "_regenerar_seccion",
                "AUTO_INDEX_ERROR",
                "nadie atiende el puerto `indices`: el índice de la sección no "
                "se regeneró. La raíz de composición no pudo ofrecerlo.",
            )
            if fallos is not None:
                fallos.extend(rutas)
            return []

        # Self-healing: si lo escrito ES un index.md (un agente lo generó a
        # mano, posiblemente con [[stem|alias]] en las celdas — formato
        # prohibido), regeneramos el índice canónico encima. Sin recursión:
        # el generador escribe via Path.write_text, no via atomic_write_text.
        #
        # Son DOS operaciones y por eso van dos llamadas: regenerar el
        # `index.md` de la sección, y meter la nota en el índice de búsqueda
        # (AP-47). Confundirlas cambia el contrato de quien las llama: quien
        # rehace un índice de sección no tiene por qué meter nada en la
        # búsqueda —`vault_move` rehace el índice de la sección al mover, y la
        # búsqueda la actualiza la tool, que es quien sabe de dónde a dónde se
        # movió la nota—.
        creados = list(regenerador.regenerar(section, rutas, nombres) or [])
        # The generator also rewrites existing section and subfolder index.md
        # files. Their search rows carry a content hash, so refreshing only the
        # newly created ones left every updated index reported as stale.
        raiz = get_vault_root()
        regenerados = [f"{section}/index.md"]
        for ruta in rutas:
            try:
                regenerados.append((Path(ruta).parent / "index.md").relative_to(raiz).as_posix())
            except ValueError:  # silencio: default
                continue
        existentes = [raiz / rel for rel in dict.fromkeys(regenerados)
                      if rel not in creados and (raiz / rel).is_file()]
        existentes += [Path(p) for p in mas_existentes if Path(p) not in existentes]
        regenerador.refrescar_busqueda(rutas, creados, existentes=existentes)
        return creados
    except Exception as exc:
        # AP-51: el fallo queda en la traza con su motivo. Sin un segundo
        # `except Exception: pass` alrededor: `log_trace` ya es best-effort y
        # no lanza, así que aquel solo podía callar un fallo de programación.
        from vault_errors import emit_error  # lazy, como el resto del gancho
        emit_error("_auto_section_index", "AUTO_INDEX_ERROR", str(exc))
        if fallos is not None:
            fallos.extend(rutas)
        return []


def refrescar_grafo(path: Path, *mas: Path) -> Dict[str, Any]:
    """Pone la nota en `graph.json` sin reconstruir el grafo (AP-47).

    El dueño es `vault.grafo.refresco`; aquí solo se compone con el dueño del
    escaneo (`vault_escaneo_grafo`), que el paquete de dominio no puede importar. Es el
    mismo patrón que el índice de búsqueda: la nota entra en la misma escritura,
    escriba quien escriba, y `vault_subgraph` deja de ver un grafo desfasado.
    """
    from vault_escaneo_grafo import (  # lazy: vault_lib -> vault_io ya es un ciclo diferido
        leer_notas_de_grafo,
        resolver_enlaces,
    )
    from vault_lib import colisiones_de_nombre
    from vault.grafo.refresco import ServicioRefrescoGrafo
    from vault.grafo.repositorio import RepositorioGrafo
    from vault.kernel import construir

    return ServicioRefrescoGrafo(
        RepositorioGrafo(construir()), leer_notas_de_grafo, resolver_enlaces, colisiones_de_nombre
    ).refrescar(Path(path), *mas)


def _auto_grafo(path: Path) -> None:
    """Refresca la nota en el grafo tras escribirla. Nunca bloquea la escritura.

    Va aparte de `_auto_section_index` porque el criterio de nota es otro: el
    grafo incluye `00_System/` y las secciones con índice propio, que el índice
    de sección salta. El criterio lo decide el servicio, con el de la
    reconstrucción. Dentro de `escrituras_en_lote` solo apunta la nota.
    """
    if path.suffix != ".md":
        return
    lote = _LOTE.get()
    if lote is not None:
        lote.grafo.append(Path(path))
        return
    _refrescar_grafo_de([Path(path)])


def _refrescar_grafo_de(notas: List[Path]) -> None:
    """Refresca `notas` y los `index.md` de sus carpetas en una pasada. Nunca lanza."""
    try:
        # Los `index.md` de la cadena de carpetas de cada nota: el índice de
        # sección los acaba de regenerar con `Path.write_text`, fuera de este
        # gancho, y la reconstrucción los cuenta como nodos.
        raiz = get_vault_root().resolve()
        # `resolve()`: ruta corta 8.3 frente a la raíz resuelta. `dict` para
        # quitar repetidas conservando el orden de escritura.
        rutas = list(dict.fromkeys(Path(n).resolve() for n in notas))
        vistas = set(rutas)
        indices = []
        for path in rutas:
            carpeta = path.parent
            while carpeta != raiz and raiz in carpeta.parents:
                indice = carpeta / "index.md"
                if indice not in vistas and indice.exists():
                    vistas.add(indice)
                    indices.append(indice)
                carpeta = carpeta.parent
        refrescar_grafo(rutas[0], *rutas[1:], *indices)
    except FalloDeDominio as fallo:
        # Grafo ilegible: la escritura ya está hecha y no se deshace por esto;
        # queda en la traza con su causa y la pista de reconstruir.
        from vault_errors import emit_fallo  # lazy: vault_errors -> vault_io

        avisar_grafo(f"{fallo.causa}: {fallo}; refresca con vault_reindex --graph")
        emit_fallo("_auto_grafo", fallo)
    except (OSError, ValueError, TimeoutError) as exc:
        # Acotado a propósito (AP-51): lo que el disco o el lock pueden hacer
        # no bloquea la escritura; un fallo de programación sí debe salir.
        from vault_errors import emit_error  # lazy: vault_errors -> vault_io

        avisar_grafo(f"AUTO_INDEX_ERROR: {type(exc).__name__}: {exc}")
        emit_error("_auto_grafo", "AUTO_INDEX_ERROR", f"{type(exc).__name__}: {exc}")


def _auto_tag_ledger(path: Path, text: str) -> None:
    """Anota en la bitácora de vocabulario los tags de la nota recién escrita.

    AP-39 dice que un tag nuevo se admite **pero se registra**, y hasta ahora lo
    registraba un solo escritor: `vault_write`. Los catorce `*_save` que llevan
    tags construyen su frontmatter y llaman directamente a `atomic_write_text`,
    así que la norma se cumplía en una de cada quince escrituras. El término
    entraba en el vault, la bitácora no se enteraba, y el audit lo denunciaba
    después contra la nota — culpando al contenido de un fallo del escritor. Es
    AP-43 en su forma literal: norma sin refuerzo en el punto de uso.

    Va aquí y no en cada tool por lo mismo que `_auto_section_index`: este es el
    único punto por el que pasan todas las escrituras. Ponerlo en los catorce
    sitios funciona hasta que alguien escribe el decimoquinto.

    Nunca levanta ni bloquea: la bitácora es memoria, no un guard. Si falla, la
    escritura ya es válida y el audit de AP-39 recoge el término más tarde.
    """
    if path.suffix != ".md" or not text.startswith("---"):
        return
    try:
        rel = str(path.relative_to(get_vault_root())).replace("\\", "/")
    except ValueError:  # silencio: default
        return  # fuera del vault: no es una nota
    if rel.split("/")[0] in _SKIP_AUTO_INDEX:
        return
    try:
        bitacora = _bitacora_de_tags()
        if bitacora is None:
            # Nadie se ha ofrecido: lo ofrece la raíz de composición (el
            # runtime), no este gancho. El motivo se dice; el `except` de
            # abajo lo recoge si el aviso tampoco se puede escribir.
            from vault_errors import emit_error  # type: ignore

            emit_error(
                "_auto_tag_ledger",
                "AUTO_TAG_LEDGER_ERROR",
                "nadie atiende el puerto `tags`: la bitácora de "
                "vocabulario no se anotó.",
            )
            return
        bitacora.anotar(text, rel)
    except Exception as exc:
        try:
            from vault_errors import emit_error  # type: ignore
            emit_error("_auto_tag_ledger", "AUTO_TAG_LEDGER_ERROR", str(exc))
        except Exception:  # silencio: limpieza
            pass  # AP-37: fail-safe logging — never crash the caller


def atomic_write_json(path: Path, data: Dict[str, Any]) -> None:
    atomic_write_text(
        path, json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8",
        sanitize=False,
    )


class IndiceIlegible(Exception):
    """Un índice compartido existe y no se puede leer: no se cede vacío.

    Tiene la forma de `vault.kernel.fallos.FalloDeDominio` —`causa`, `mensaje`,
    `datos`— sin importarlo: este módulo tiene que funcionar copiado suelto.
    `vault_errors.emit_fallo` lo traduce por esos atributos, y `wrap_main` lo
    reconoce igual, así que las tools que entran por `indice_compartido` no
    necesitan un `except` cada una para no devolver un fallo opaco.
    """

    causa = "INDICE_ILEGIBLE"

    def __init__(self, path: Path, exc: Exception) -> None:
        self.mensaje = (
            f"{path.name} no se puede leer ({type(exc).__name__}: {exc}); "
            "no se reescribe para no perder sus entradas ni reiniciar sus correlativos"
        )
        self.datos = {"index": path.name}
        super().__init__(self.mensaje)


def cargar_indice(ruta: Path, vacio: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Lee un índice JSON compartido. Si no existe o está roto, devuelve `vacio`.

    El cuerpo estaba copiado en cuatro módulos del grupo de código y en otros
    que ya lo pedían a `vault_io` (CN-05): una copia es un cuerpo que puede
    divergir del original sin que nada lo diga.

    Un JSON **ilegible** se cede como vacío, igual que hace siempre este
    repo —es lo que espera quien llama—; quien escribe encima decide si lo
    repara o lo deja.
    """
    try:
        with open(ruta, "r", encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return dict(vacio) if vacio is not None else {}


def guardar_indice(ruta: Path, datos: Dict[str, Any]) -> None:
    """Escribe un índice JSON compartido, de forma atómica.

    La escritura pasa por `atomic_write_json`: el escaneo de secretos, el
    saneado de encoding y el temporal+replace viven ahí. Escribir en crudo
    los esquivaba (AP-36) y dejaba el índice a medias si el proceso moría.
    """
    ruta.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_json(ruta, datos)


@contextmanager
def indice_compartido(path: Path, vacio: Dict[str, Any]) -> Iterator[Dict[str, Any]]:
    """Lee un índice compartido, deja mutarlo y lo devuelve al disco, bajo lock.

    `atomic_write_json` garantiza que el fichero nunca queda a medias, y **no
    hace nada** contra el problema real de estos índices, que es otro: cinco
    `*_save` hacían `load_index()` → mutar → `atomic_write_json()` sin lock.
    Dos guardados concurrentes leen el mismo índice, cada uno añade su entrada,
    gana el segundo, y la primera desaparece — con las dos tools devolviendo
    `ok: true`. Es AP-37 por la puerta de atrás: trabajo perdido reportado como
    éxito.

    La otra mitad es peor y por eso el lock abarca **desde la lectura hasta la
    escritura**, no solo la escritura: tres de esos índices son además el
    contador del correlativo (`len(index["bugs"]) + 1`). Reservar el número
    fuera del lock hace que dos guardados obtengan `REQ-001` los dos, escriban
    el mismo nombre de fichero y uno pise al otro. El número tiene que salir
    del mismo tramo exclusivo que lo consume.

    `vacio` es lo que se devuelve cuando el índice no existe todavía. Se copia
    en profundidad: si se cediera el mismo objeto, dos llamadas sobre un vault
    recién creado compartirían la lista y la segunda vería las entradas de la
    primera.

    **Solo escribe si algo cambió.** Tres de los cinco tienen un `return`
    temprano dentro de la región —rutas de error como `INVALID_PATH`— que hoy
    no tocan el índice. Un `with` sale por ahí de forma normal, así que la
    escritura se ejecutaría igualmente y el camino de fallo pasaría a tener un
    side-effect que no tenía, contado además por `write_report()`. Comparar
    antes de escribir es más barato que pedirle a cinco puntos de uso que se
    acuerden de confirmar, y deja la regla donde se puede comprobar: si no
    cambió nada, no se escribe nada (AP-36, AP-37).
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    with file_lock(path, timeout=30.0):
        # Solo la ausencia es «índice vacío». Un JSON ilegible se cedía también
        # vacío y el guardado lo reescribía con una sola entrada; los que son
        # contador del correlativo volvían a numerar desde 1. Medido en v40.34:
        # una coma de más en `.bugs-index.json` y el bug siguiente salía como
        # `BUG-001`, el id de otra nota, con `ok: true`.
        try:
            datos = json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            datos = copy.deepcopy(vacio)
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            raise IndiceIlegible(path, exc) from exc
        antes = json.dumps(datos, sort_keys=True, ensure_ascii=False)
        yield datos
        if json.dumps(datos, sort_keys=True, ensure_ascii=False) != antes:
            atomic_write_json(path, datos)


def safe_wikilink(text: str) -> str:
    """Sanitize text for safe use inside [[...]] wiki-links (AP-22 guard).

    Sanitization steps:
    1. Fix nested brackets: [[[[ -> [[
    2. Fix whitespace: [[  note  ]] -> [[note]]
    3. Validate length (max WIKILINK_MAX_LEN chars)
    4. Remove brackets, pipe, newlines, quotes, backslashes
    5. Collapse multiple dashes
    6. Strip leading/trailing dashes

    Returns a safe fallback if result is empty.

    Raises:
        ValueError: If result exceeds max length after sanitization.
    """
    if not text or not text.strip():
        return "nota-sin-titulo"

    sanitized = text.strip()

    # Step 1: Fix nested brackets
    sanitized = fix_nested_brackets(sanitized)

    # Step 2: Fix whitespace inside links
    sanitized = fix_whitespace_in_links(sanitized)

    # Step 3: Validate length BEFORE removing characters (length is about content)
    if len(sanitized) > WIKILINK_MAX_LEN:
        # Try to sanitize first, then check again
        pass

    # Step 4: Remove brackets, pipe, newlines, quotes, backslashes
    sanitized = re.sub(r'[\[\]\|\n\r"\\]', "", sanitized)

    # Step 5: Collapse multiple spaces to single space
    sanitized = re.sub(r"[\s]+", " ", sanitized)

    # Step 6: Collapse multiple dashes and strip
    sanitized = re.sub(r"-{2,}", "-", sanitized).strip("-")

    # Step 7: Final strip
    sanitized = sanitized.strip()

    # Validate length after all processing
    if len(sanitized) > WIKILINK_MAX_LEN:
        sanitized = sanitized[:WIKILINK_MAX_LEN]

    return sanitized or "nota-sin-titulo"


def normalize_stem(s: str) -> str:
    """Canonical form for fuzzy stem comparison (vault_write + vault_audit).

    Strips case, dashes, underscores, spaces, dots, and the .md suffix.
    Used to detect whether a wiki-link target actually exists anywhere in
    the vault regardless of how it was written (kebab-case, snake_case, spaces).

    Examples:
        normalize_stem("Mi Proyecto Demo")   -> "miproyectodemo"
        normalize_stem("mi-proyecto-demo.md") -> "miproyectodemo"
        normalize_stem("mi_proyecto_demo")    -> "miproyectodemo"
        normalize_stem("Índice")              -> "indice"

    Los acentos se pliegan porque `slugify` translitera al derivar el nombre de
    fichero: sin plegarlos aquí, `Índice.md` (escrita antes) e `indice.md` (la
    que se derivaría hoy) parecerían dos notas distintas y el vault acabaría con
    las dos. El criterio de comparación tiene que ser el del consumidor, no el
    de quien escribe (AP-44).

    Delega en `clave_de_nombre` (dueño: `vault.kernel.normalizacion`, vía el
    respaldo de `vault_lib`). La versión propia quitaba los puntos antes que el
    `.md` y `cmd.md` acababa con la clave de `c.md` (AP-17).
    """
    from vault_lib import clave_de_nombre

    return clave_de_nombre(s)


def update_section_index(folder: str) -> None:
    """Regenerate section index without silently discarding errors.

    Calls vault_section_index and logs failures to the trace log instead of
    swallowing them with bare except/pass. Safe to call from any tool.
    """
    try:
        regenerador = _regenerador_de_indices()
        if regenerador is None:
            from vault_errors import emit_error  # type: ignore

            emit_error(
                "update_section_index",
                "UNEXPECTED_ERROR",
                f"Failed to update index for {folder}: nadie atiende el puerto "
                "`indices`",
            )
            return
        regenerador.regenerar(folder, [])
    except Exception as exc:
        try:
            from vault_errors import emit_error  # type: ignore

            emit_error(
                "update_section_index",
                "UNEXPECTED_ERROR",
                f"Failed to update index for {folder}: {exc}",
            )
        except Exception:  # silencio: limpieza
            pass  # logging failure must never crash the caller


def atomic_update_json(
    path: Path,
    default: Dict[str, Any],
    update: Callable[[Dict[str, Any]], Dict[str, Any]],
    timeout: float = 30.0,
) -> Dict[str, Any]:
    with file_lock(path, timeout=timeout):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                data = dict(default)
        except (FileNotFoundError, json.JSONDecodeError):
            data = dict(default)
        updated = update(data)
        atomic_write_json(path, updated)
        return updated


#: Directorios cuyo contenido es una INSTANTÁNEA congelada, no una nota viva.
#: AP-36 obliga a que los side-effects (backups, papelera, historial) vivan
#: DENTRO del vault. Sin excluirlos, toda tool que barre `rglob("*.md")` se
#: audita a sí misma: en el vault de BuilderX eran 194 de 216 violaciones de
#: `vault_norms` (90%) y 46 de 69 errores Mermaid (67%), todas en copias de
#: seguridad. No es solo ruido en la métrica — manda al agente a "corregir" una
#: instantánea, que es exactamente lo que destruye su valor como backup. Una
#: violación dentro de un backup ya se reportó cuando la nota estaba viva.
#:
#: Vive aquí, y no en la tool que lo descubrió, porque el criterio de "qué es
#: una nota viva" es del vault, no de un barrido concreto.
#: Dónde deja sus copias de seguridad dentro del vault quien las haga: es la
#: carpeta que `vault_registry.NON_SECTION_ROOT_FOLDERS` declara, así que no
#: estrena una carpeta de raíz (CN-02) ni cuenta como nota viva.
DIR_RESPALDOS = "vault-backups"
SNAPSHOT_DIRS = (DIR_RESPALDOS, ".trash", ".history")


def is_snapshot_path(rel: "str | Path") -> bool:
    """True si la ruta cae dentro de una instantánea congelada.

    Compara segmento a segmento — un `in` sobre la cadena daría falso positivo
    en una nota legítima como `07_Knowledge/concepts/como-usar-vault-backups.md`.
    Acepta separador de Windows porque las rutas relativas llegan de `os.path`.
    """
    partes = str(rel).replace("\\", "/").split("/")
    return any(p in SNAPSHOT_DIRS for p in partes)


#: Directorios que pueden vivir **dentro** de un vault sin ser del vault:
#: dependencias instaladas, cachés y metadatos de herramientas. No son
#: instantáneas —no hay nada que preservar— sino material de terceros que
#: quedó ahí porque el vault es también una carpeta de trabajo.
#:
#: Medido el 2026-10-23 con la primera evidencia de consumidor de la regla 7
#: (281 notas de un vault real): el único enlace roto del informe salía de
#: `Plataforma/npm/node_modules/fast-glob/README.md`, que es la documentación
#: de una dependencia, no una nota de nadie. Contarla como nota infla el
#: total y convierte un `README` de paquete en un defecto del vault: el
#: criterio de «qué es una nota» existía solo en el servidor MCP, y cada
#: barrido de Python recorría el disco por su cuenta.
#:
#: Vive aquí por el mismo motivo que `SNAPSHOT_DIRS`: «qué es una nota viva»
#: es del vault, no de un barrido concreto.
DIRECTORIOS_AJENOS = ("node_modules", ".git", "__pycache__", ".venv", "venv",
                      ".mypy_cache", ".pytest_cache", ".ruff_cache")


def is_ajeno_al_vault(rel: "str | Path") -> bool:
    """True si la ruta cae dentro de material de terceros, no del vault.

    Mismo cuidado con los segmentos que `is_snapshot_path`: `node_modules`
    como segmento, no como subcadena.
    """
    partes = str(rel).replace("\\", "/").split("/")
    return any(p in DIRECTORIOS_AJENOS for p in partes)
