#!/usr/bin/env python3
"""vault_errors_trace — Trace log + token usage logging for vault tools.

Importado por vault_errors.py. No debe importar vault_errors (circular).
"""

import contextvars
import json
import re as _re
from contextlib import contextmanager
from datetime import datetime, timezone
from vault.kernel import tiempo as _tiempo  # noqa: E402
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional, Tuple

# v40.17 — se pide el mecanismo a las hojas, no el módulo de IO entero.
#
# Este fichero declara desde siempre «no debe importar vault_errors (circular)»,
# y sin embargo cerraba el ciclo por el otro lado: `vault_io` importa
# `vault_encoding`, que llama a `vault_errors.log_trace`, que importa este
# módulo. El aviso del docstring señalaba la arista visible y no la que había.
#
# `escritura_atomica` con `guarda_secretos` conserva exactamente lo que hacía
# `atomic_write_text(..., sanitize=False)` sobre este fichero: el escaneo de
# secretos sigue corriendo. Lo que se deja fuera —saneado de codificación,
# ledger, índice de sección, vocabulario de tags— no aplicaba a un JSON generado
# aquí mismo dentro de `00_System/`, y era justamente lo que arrastraba el ciclo.
from vault_fs import file_lock, guarda_secretos
from vault_raiz import RaizNoIdentificada, escritura_admitida, get_vault_root

from .escritura import apartar_ilegible


# AP-36: los paths se resuelven LAZY vía get_vault_root() en cada llamada, para
# que un tool ejecutado con --root (que llama vault_io.set_vault_root) escriba
# sus traces en el vault objetivo y no en el VAULT_ROOT detectado en import.
def legacy_trace_file() -> Path:
    """La traza JSON anterior a D3-A; se lee mientras exista, no se reescribe."""
    return get_vault_root() / "00_System" / ".tool-trace.json"


#: D3-A (ADR-0024): la traza nueva es append-only y rota por tamaño, no por
#: número de entradas. El JSON legado sigue siendo legible durante la
#: migración; `query_trace` lee los dos formatos.
TRACE_JSONL = "errors-trace.jsonl"


def trace_file() -> Path:
    return get_vault_root() / "00_System" / TRACE_JSONL


#: El contador de tokens es del kernel: aquí se anota y aquí se reinicia (deuda
#: #3, residuo, 2026-10-08). Hasta esa fecha lo declaraba Consulta, que solo lo
#: lee y lo reiniciaba; `vault.consulta.repositorio.FICHERO_TOKENS` lo reexporta.
FICHERO_TOKENS = ".tool-tokens.json"


def tokens_file() -> Path:
    return get_vault_root() / "00_System" / FICHERO_TOKENS


def reiniciar_tokens() -> bool:
    """Borra el contador; True si había uno. Lo pide `vault_tokens --reset`."""
    tkf = tokens_file()
    if not tkf.exists():
        return False
    tkf.unlink()
    return True


def rutas_locales() -> List[Tuple[str, str]]:
    """(prefix, marker) pairs to reduce, longest first.

    The vault root goes before the home because it usually hangs from it. Only
    absolute paths are used: with `VAULT_ROOT=vault` replacing the raw text
    would erase the word «vault» from any message. Moved here from
    `vault_errors` (2026-11-17) so the trace owner can apply it to every entry;
    `vault_errors._rutas_locales` is kept as an alias.
    """
    from .entorno import leer as _env

    pares = []
    raices = []
    raiz = _env("VAULT_ROOT")
    if raiz and Path(raiz).is_absolute():
        raices.append(Path(raiz))
    try:
        raices.append(get_vault_root())
    except RaizNoIdentificada:  # no vault identified yet: only the env root and home apply  # silencio: default
        pass
    for r in raices:
        if r.is_absolute():
            for p in {r, r.resolve()}:
                pares.append((p, "<vault>"))
    try:
        home = Path.home()
    except RuntimeError:
        home = None
    if home is not None:
        for p in {home, home.resolve()}:
            pares.append((p, "~"))
    salida = set()
    for ruta, marcador in pares:
        if len(ruta.parts) < 2:  # `/` or `C:\` as home: reducing it would erase everything
            continue
        for forma in {str(ruta), ruta.as_posix()}:
            salida.add((forma, marcador))
    return sorted(salida, key=lambda par: len(par[0]), reverse=True)


def sin_rutas_locales(texto: Optional[str]) -> Optional[str]:
    """AP-36 applied to output: text does not publish the local disk.

    The vault root becomes `<vault>` (the relative part stays useful) and the
    user's home becomes `~`.
    """
    if not texto:
        return texto
    import os

    bandera = _re.IGNORECASE if os.name == "nt" else 0
    for forma, marcador in rutas_locales():
        texto = _re.sub(_re.escape(forma), lambda _m, m=marcador: m, texto, flags=bandera)
    return texto


#: Un texto de la traza más largo que esto es texto libre (un cuerpo, un
#: impacto, una causa raíz), no un diagnóstico: se guarda su huella.
TRACE_TEXTO_MAX = 500


def _resumir_texto_libre(texto: Optional[str]) -> Optional[str]:
    """G-12: la traza no guarda texto libre ni veneno; guarda hash + longitud.

    La auditoría de gobierno reprodujo que, tras sobrescribir un incidente
    envenenado, el único fichero del vault con el texto era
    `00_System/.tool-trace.json`: la traza copiaba el envelope entero. Un texto
    con hallazgos anti-poison critical/high, o más largo que `TRACE_TEXTO_MAX`,
    se sustituye por `<texto len=N sha256=…>`. La huella basta para correlacionar
    dos entradas y no publica el contenido, tampoco el sensible.
    """
    if not texto or len(texto) < 16:
        return texto
    largo = len(texto) > TRACE_TEXTO_MAX
    if not largo:
        try:
            from vault.kernel.safety import scan_poison
            if not any(f.severity in ("critical", "high") for f in scan_poison(texto)):
                return texto
        except Exception:  # noqa: BLE001 — AP-37: la traza nunca se cae por el escáner
            return texto
    import hashlib
    huella = hashlib.sha256(texto.encode("utf-8", "surrogatepass")).hexdigest()[:16]
    return f"<texto len={len(texto)} sha256={huella}>"


def _reducir_rutas(valor: Any) -> Any:
    """`sin_rutas_locales` over every string of a trace entry.

    The trace lives inside the vault, which is meant to be shared or
    committed; until 2026-11-17 `vault_init`'s own entry stored
    `"vault_root": "C:/Users/<user>/..."` (QA-PORT-02 class).
    """
    if isinstance(valor, str):
        return _resumir_texto_libre(sin_rutas_locales(valor))
    if isinstance(valor, dict):
        # `traceback` solo viaja con VAULT_DEBUG=1 y es para depurar: se le
        # quitan las rutas, no se resume.
        return {k: (sin_rutas_locales(v) if k == "traceback" and isinstance(v, str)
                    else _reducir_rutas(v)) for k, v in valor.items()}
    if isinstance(valor, (list, tuple)):
        return [_reducir_rutas(v) for v in valor]
    return valor


TRACE_MAX_ENTRIES = 500
#: D3-A (ADR-0024): el JSONL rota por bytes. Un segmento lleno se aparta a
#: `errors-trace.N.jsonl`; el número de segmentos conservados se declara aquí.
TRACE_MAX_BYTES = 1024 * 1024
TRACE_MAX_SEGMENTOS = 3
TOKENS_MAX_ENTRIES = 2000


#: Entradas acumuladas dentro de `trazas_en_lote`; `None` fuera de un lote.
_LOTE: "contextvars.ContextVar[Optional[List[Dict[str, Any]]]]" = contextvars.ContextVar(
    "errors_trace_lote", default=None)


@contextmanager
def trazas_en_lote() -> Iterator[None]:
    """Acumula las entradas de `log_trace` y las escribe una vez al salir (AP-47).

    Medido el 2026-10-14 con cProfile en una copia de /ans: tras poner en lote
    el índice de sección y el grafo, 47,6 de los 103 s de
    `vault_frontmatter_completar --apply` eran 191 llamadas a `log_trace`
    —las de `log_encoding_fixes`—: cada una relee hasta `TRACE_MAX_ENTRIES`,
    reescribe el fichero entero y le pasa el escáner de secretos. Al salir
    —también por excepción— las entradas se añaden en una sola escritura con
    la misma rotación. Mientras dura el lote, `query_trace` no las ve todavía.

    Un lote anidado no escribe nada: lo cierra el de fuera.
    """
    if _LOTE.get() is not None:
        yield
        return
    pendientes: List[Dict[str, Any]] = []
    token = _LOTE.set(pendientes)
    try:
        yield
    finally:
        _LOTE.reset(token)
        if pendientes:
            log_trace(*pendientes)


def _leer_registro(path: Path) -> List[Dict[str, Any]]:
    """Las entradas de un registro de efecto lateral; si no se lee, se aparta.

    Hasta el 2026-10-15 un JSON corrupto se leía como `[]` y se pisaba con la
    entrada nueva: lo que había desaparecía sin aviso (AP-51). La traza y el
    contador no deben tumbar a la tool que anotan —no se puede llamar a
    `emit_error` desde aquí, es circular—, así que el fichero ilegible se
    conserva aparte (`apartar_ilegible`) y el registro sigue desde cero.
    """
    try:
        entries = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        entries = None
    if isinstance(entries, list):
        return entries
    try:
        apartar_ilegible(path)
    except OSError:  # silencio: limpieza
        pass  # AP-37: fail-safe — si ni se puede apartar, la escritura dirá
    return []


def _lineas_jsonl(nuevas: List[Dict[str, Any]]) -> str:
    """Una entrada por línea, compacta: append O(1) y lectura por líneas."""
    return "".join(
        json.dumps(entrada, ensure_ascii=False, separators=(",", ":")) + "\n"
        for entrada in nuevas
    )


def _segmento(tf: Path, i: int) -> Path:
    """`errors-trace.N.jsonl`: el segmento i (1 = el más reciente rotado)."""
    return tf.with_name(f"{tf.stem}.{i}{tf.suffix}")


def _rotar_si_hace_falta(tf: Path, nuevos_bytes: int) -> None:
    """Rota por tamaño conservando `TRACE_MAX_SEGMENTOS` segmentos.

    El JSON anterior rotaba por número de entradas; con entradas grandes el
    fichero crecía sin límite en bytes (medido: 2,0 MB con 500 entradas). Aquí
    el corte es por bytes y el coste de rotar se paga una vez cada ~1 MB, no en
    cada escritura.
    """
    try:
        actual = tf.stat().st_size
    except OSError:  # silencio: default — aún no existe
        return
    if actual + nuevos_bytes <= TRACE_MAX_BYTES:
        return
    viejo = _segmento(tf, TRACE_MAX_SEGMENTOS)
    if viejo.exists():
        viejo.unlink()
    for i in range(TRACE_MAX_SEGMENTOS - 1, 0, -1):
        origen = _segmento(tf, i)
        if origen.exists():
            origen.replace(_segmento(tf, i + 1))
    if tf.exists():
        tf.replace(_segmento(tf, 1))


def _append_trace_entry(nuevas: List[Dict[str, Any]], use_atomic: bool) -> None:
    """Añade `nuevas` al JSONL; el llamador sostiene el lock de la traza.

    `use_atomic` conserva el nombre del contrato anterior: el escáner de
    secretos mira solo las entradas nuevas. La escritura ya no reescribe el
    fichero entero: es un append, y la rotación ocurre solo al cruzar el
    umbral de tamaño.
    """
    tf = trace_file()
    tf.parent.mkdir(parents=True, exist_ok=True)
    payload = _lineas_jsonl(nuevas)
    if use_atomic:
        # Mismo contrato que la guarda de `escritura_atomica`: el escáner mira
        # lo que se va a escribir, no todo el histórico.
        guarda_secretos(tf, payload)
    _rotar_si_hace_falta(tf, len(payload.encode("utf-8")))
    with tf.open("a", encoding="utf-8", newline="\n") as f:
        f.write(payload)


def _leer_jsonl(path: Path) -> List[Dict[str, Any]]:
    """Entradas válidas de un segmento; una línea a medias no invalida el resto.

    La traza es observabilidad best-effort: un corte de proceso puede dejar la
    última línea incompleta. Se descarta esa línea y se conservan las demás.
    """
    if not path.is_file():
        return []
    try:
        lineas = path.read_text(encoding="utf-8").splitlines()
    except OSError:  # silencio: default — traza best-effort
        return []
    entradas: List[Dict[str, Any]] = []
    for linea in lineas:
        if not linea.strip():
            continue
        try:
            entrada = json.loads(linea)
        except ValueError:  # silencio: default — línea a medias
            continue
        if isinstance(entrada, dict):
            entradas.append(entrada)
    return entradas


def _leer_traza_completa() -> List[Dict[str, Any]]:
    """JSON legado primero, luego segmentos del más viejo al actual.

    Es el orden cronológico de la migración: lo que estaba en `.tool-trace.json`
    es anterior a lo que se appendió en `errors-trace.jsonl`.
    """
    entradas: List[Dict[str, Any]] = []
    legacy = legacy_trace_file()
    if legacy.exists():
        entradas.extend(_leer_registro(legacy))
    tf = trace_file()
    for i in range(TRACE_MAX_SEGMENTOS, 0, -1):
        entradas.extend(_leer_jsonl(_segmento(tf, i)))
    entradas.extend(_leer_jsonl(tf))
    return entradas


def log_trace(entry: Dict[str, Any], *mas: Dict[str, Any]) -> None:
    """Añade entradas al JSONL con rotación por tamaño.

    `mas` son entradas que van en la misma escritura: las pasa el cierre de
    `trazas_en_lote`. Dentro de un lote solo se apuntan; las escribe el cierre.
    """
    entry, *mas = [_reducir_rutas(e) for e in (entry, *mas)]
    pendientes = _LOTE.get()
    if pendientes is not None:
        pendientes.extend((entry, *mas))
        return
    entradas = [entry, *mas]
    try:
        tf = trace_file()
        # AP-36: con la raíz adivinada la traza no se deposita. Es observabilidad
        # best-effort y su destino sería el propio paquete instalado.
        if not escritura_admitida(tf):
            return
        # AP-36: sin vault no se deposita. El `mkdir` de abajo creaba la raíz
        # que el propio error decía inexistente (VAULT_NOT_FOUND, 2026-10-16).
        if not get_vault_root().is_dir():
            return
        tf.parent.mkdir(parents=True, exist_ok=True)
        try:
            with file_lock(tf, timeout=5):
                _append_trace_entry(entradas, use_atomic=True)
        except TimeoutError:  # silencio: limpieza
            # Se DESCARTA la entrada. Antes caía a
            # `_append_trace_entry(use_atomic=False)`, que escribe el fichero de
            # trazas sin lock — precisamente mientras quien sí lo tiene lo está
            # reemplazando. Perder una línea de observabilidad best-effort es
            # barato; corromper el fichero donde se investigan los fallos, no.
            #
            # El caso que lo disparaba en masa era la reentrancia del mismo
            # hilo, ya resuelta en `vault_io.file_lock`. Lo que queda aquí es
            # contención real entre hilos, donde descartar es la respuesta
            # correcta y no un parche.
            pass
    except Exception:  # silencio: limpieza
        pass  # AP-37: fail-safe — thread contention, discard is correct


def query_trace(
    tool: Optional[str] = None,
    severity: Optional[str] = None,
    category: Optional[str] = None,
    last: int = 20,
) -> List[Dict[str, Any]]:
    """Consulta la traza nueva y la legada, de la más reciente a la más vieja."""
    entries: List[Dict] = _leer_traza_completa()
    if tool:
        entries = [e for e in entries if e.get("tool") == tool]
    if severity:
        entries = [e for e in entries if e.get("severity") == severity]
    if category:
        entries = [e for e in entries if e.get("category") == category]
    return list(reversed(entries))[:last]


#: Blob de `cl100k_base` que tiktoken descarga si no lo tiene en caché.
_TIKTOKEN_BLOB = "https://openaipublic.blob.core.windows.net/encodings/cl100k_base.tiktoken"


def _tiktoken_en_cache() -> bool:
    """Si tiktoken tiene `cl100k_base` en su caché local (y no tendría que bajarlo).

    Replica la ruta de `tiktoken.load.read_file_cached`: `TIKTOKEN_CACHE_DIR`,
    `DATA_GYM_CACHE_DIR` o `<tmp>/data-gym-cache`, con el SHA-1 del blob como
    nombre. Un `TIKTOKEN_CACHE_DIR` vacío desactiva la caché: no hay copia local.
    """
    import hashlib
    import os
    import tempfile

    from .entorno import leer as _env

    # `None` es «no definida»; una cadena vacía es «caché desactivada».
    carpeta = _env("TIKTOKEN_CACHE_DIR")
    if carpeta is None:
        carpeta = _env("DATA_GYM_CACHE_DIR")
    if carpeta is None:
        carpeta = os.path.join(tempfile.gettempdir(), "data-gym-cache")
    if not carpeta:
        return False
    nombre = hashlib.sha1(_TIKTOKEN_BLOB.encode()).hexdigest()
    return os.path.isfile(os.path.join(carpeta, nombre))


def _heuristica(text: str) -> int:
    pieces = _re.findall(r"[A-Za-z0-9_]+|[^\sA-Za-z0-9_]", text)
    total = sum(
        max(1, (len(p) + 3) // 4) if _re.match(r"^[A-Za-z0-9_]+$", p) else 1
        for p in pieces
    )
    return max(1, total)


def _count_tokens(text: str) -> Tuple[int, str]:
    """Cuenta tokens con la heurística local; tiktoken solo con opt-in y sin red.

    P-2 (revisión adversarial 2026-11-30): antes se probaba `anthropic` (con una
    clave falsa, una llamada de red) y luego `tiktoken`, que descarga
    `cl100k_base` de un host de OpenAI la primera vez. La cifra dependía de qué
    paquetes hubiera y de si había red: no era reproducible, y el estándar
    promete no hablar con servicios externos. Ahora la heurística es la vía por
    defecto; `VAULT_TOKENIZER=tiktoken` usa tiktoken solo si el vocabulario ya
    está en su caché local.
    """
    if not text:
        return 0, "heuristic"
    from .entorno import leer as _env

    if (_env("VAULT_TOKENIZER") or "").strip().lower() == "tiktoken" and _tiktoken_en_cache():
        try:
            import tiktoken

            enc = tiktoken.get_encoding("cl100k_base")
            return len(enc.encode(text)), "tiktoken"
        except Exception:  # silencio: default
            pass  # AP-37: sin tiktoken utilizable, la heurística

    return _heuristica(text), "heuristic"


def log_token_usage(tool: str, input_text: str, output_text: str) -> None:
    """Record token usage to .tool-tokens.json."""
    try:
        in_tokens, provider = _count_tokens(input_text)
        out_tokens, _ = _count_tokens(output_text)
        entry = {
            "tool": tool,
            "timestamp": _tiempo.instante_s(),
            "input_tokens": in_tokens,
            "output_tokens": out_tokens,
            "total_tokens": in_tokens + out_tokens,
            "provider": provider,
        }
        tkf = tokens_file()
        tkf.parent.mkdir(parents=True, exist_ok=True)
        if tkf.exists():
            entries = _leer_registro(tkf)
        else:
            entries = []
        entries.append(entry)
        if len(entries) > TOKENS_MAX_ENTRIES:
            entries = entries[-TOKENS_MAX_ENTRIES:]
        tkf.write_text(
            json.dumps(entries, indent=2, ensure_ascii=False), encoding="utf-8"
        )
    except Exception:  # silencio: limpieza
        pass  # AP-37: fail-safe — never crash caller on token log write failure


def versionar_operacion(tool_name: str, writes: Dict[str, Any]) -> None:
    """Versiona en git lo que la operación acaba de escribir (v41.26).

    La memoria del agente se versiona como lo que es: cada operación que
    escribe deja un commit en el repo del vault, y volver a como estaba es
    volver a un commit (`vault_undo --to`).

    Vive aquí —y no en `vault_errors`— porque esto ES el registro de la
    operación: este módulo ya escribe la traza de cada llamada, y el commit es
    la misma idea en el historial del vault. Además, `vault_errors` es el
    módulo con más consumidores del núcleo: una dependencia más ahí la
    arrastraban todas las tools (AP-59 lo midió: fan-out 6 contra el umbral 6).

    Es un no-op donde no tiene que ser nada: un vault sin repo (el sandbox del
    repo, los vaults de los tests) no se toca, y una operación que no escribió
    nada no deja commit. Un fallo al versionar no tumba la tool: la operación
    ya está hecha; lo que se pierde es el commit, y eso se dice en la traza.
    """
    try:
        if not isinstance(writes, dict) or not writes.get("written"):
            return
        from vault_vcs import commit_de_operacion, hay_repo

        raiz = get_vault_root()
        if not hay_repo(raiz):
            return
        # The agent has one owner (AP-16): `VAULT_AGENT`, else the historical
        # default. Read raw, an unset variable gave "vault: <tool> por  —".
        from vault.kernel.entorno import agente_por_defecto

        agente = agente_por_defecto()
        resultado = commit_de_operacion(
            raiz,
            f"vault: {tool_name} por {agente} — "
            f"{writes.get('created', 0)} creadas, "
            f"{writes.get('updated', 0)} actualizadas",
        )
        # Lo que el envelope no publica, la traza lo deja escrito: un vault
        # reparado y uno que sigue versionando ficheros ignorados son hechos
        # del repo, no del envelope de la tool que pasó por allí (AP-51).
        if resultado.get("ignore_reparado") or resultado.get("rastreados_ignorados"):
            log_trace({
                "tool": tool_name,
                "event": "git_del_vault",
                "ignore_reparado": resultado.get("ignore_reparado", []),
                "rastreados_ignorados": resultado.get("rastreados_ignorados", []),
                "nota": ("los ya rastreados no se retiran solos: sacarlos del "
                         "índice es una decisión del dueño, no un efecto "
                         "colateral de una operación"),
            })
    except (OSError, ValueError):  # silencio: limpieza
        pass  # versionar no puede tumbar la tool: la operación ya está hecha
