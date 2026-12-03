"""El historial de una nota: un solo criterio para escribirlo y leerlo en todos los modos.

Hasta v41.2 lo decidían cuatro sitios a su manera. `vault_undo` filtraba por el
prefijo `carpeta__stem-` y ordenaba por mtime, `vault_read` por una subcadena
del stem, `vault_diff` por prefijo con orden alfabético, y `vault_history_compact`
era el único que lo parseaba.

Forma de snapshots: `{carpeta con / → __}__{stem}-{AAAA-MM-DDTHH-MM-SS}[-{n}].md`.
Forma de deltas (modo `diff`): `{carpeta con / → __}__{stem}.patches.jsonl`,
append-only con base inicial + operaciones exactas (`difflib.SequenceMatcher`)
verificadas por SHA-256.
Forma de git (modo `git` / `auto`): commits de la nota leídos vía `vault.kernel.vcs`.

`linea_temporal` une los tres backends en orden cronológico (más reciente primero)
para que cambiar de modo (`snapshots` ↔ `diff` ↔ `git` ↔ `auto`) nunca pierda
versiones previas ni rompa `vault_diff`, `vault_undo` ni `AP-75`.

Hoja del núcleo: solo stdlib + `vault.kernel.vcs`.
"""

from __future__ import annotations

import difflib
import hashlib
import json
import os
import re
from datetime import datetime, timezone

from . import tiempo as _tiempo
from pathlib import Path, PurePosixPath
from typing import Any, Dict, List, Optional, Tuple

from vault.kernel import vcs

#: Formato del sello de tiempo, sin `:` para que el nombre valga en Windows.
FORMATO = "%Y-%m-%dT%H-%M-%S"

#: Modos de historial declarables en `00_System/reglas.json` (dueño único, AP-57).
MODOS_DE_HISTORIAL: Tuple[str, ...] = ("snapshots", "git", "diff", "auto")

#: El sello y la secuencia opcional al final del nombre sin extensión.
_PATRON = re.compile(r"-(\d{4}-\d{2}-\d{2}T\d{2}-\d{2}-\d{2})(?:-(\d+))?$")

_PRIORIDAD_ORIGEN = {"snapshots": 0, "diff": 1, "git": 2}


def clave_legada(rel: str) -> str:
    """La clave anterior a D-H4: `/` → `__`. No es inyectiva.

    `07_Knowledge/sub/x.md` y `07_Knowledge/sub__x.md` daban las dos
    `07_Knowledge__sub__x`: dos notas compartían historial y `vault_undo` podía
    restaurar en una el texto de la otra.
    """
    p = PurePosixPath(rel.replace("\\", "/"))
    return f"{p.parent.as_posix().replace('/', '__')}__{p.stem}"


def _componentes(rel: str) -> List[str]:
    p = PurePosixPath(rel.replace("\\", "/"))
    return [*p.parent.as_posix().split("/"), p.stem]


def _ambigua(rel: str) -> bool:
    """La clave legada de `rel` podría venir de otra ruta.

    Si ningún componente contiene `__`, empieza o acaba en `_`, ni contiene
    `~`, cada `__` de la clave es un separador y la ruta se recupera entera:
    la clave legada ya es inyectiva para esa ruta y se conserva.
    """
    return any("__" in c or c.startswith("_") or c.endswith("_") or "~" in c
               for c in _componentes(rel))


def clave(rel: str) -> str:
    """El stem con el que se guardan las versiones de la nota `rel` (POSIX).

    D-H4: inyectiva. Las rutas sin ambigüedad (casi todas) conservan la clave
    de siempre, así que su historial no se mueve; las ambiguas llevan
    `~<hash de la ruta>`, y `~` nunca aparece en una clave no ambigua.
    """
    legada = clave_legada(rel)
    if not _ambigua(rel):
        return legada
    ruta = "/".join(_componentes(rel))
    return f"{legada}~{hashlib.sha256(ruta.encode('utf-8')).hexdigest()[:12]}"


def _rutas_con_clave_legada(legada: str, limite: int = 12) -> List[str]:
    """Todas las rutas `.md` cuya clave legada es `legada` (para atribuir dueño)."""
    huecos = [i for i in range(len(legada) - 1) if legada[i:i + 2] == "__"]
    if not huecos or len(huecos) > limite:
        return []
    rutas = set()
    for mascara in range(1, 1 << len(huecos)):
        elegidos = [huecos[k] for k in range(len(huecos)) if mascara >> k & 1]
        if any(b - a < 2 for a, b in zip(elegidos, elegidos[1:])):
            continue  # separadores solapados (`___`)
        partes, desde = [], 0
        for i in elegidos:
            partes.append(legada[desde:i])
            desde = i + 2
        partes.append(legada[desde:])
        if any(not p for p in partes):
            continue
        carpeta = "/".join(partes[:-1])
        rutas.add(f"{partes[-1]}.md" if carpeta == "." else f"{carpeta}/{partes[-1]}.md")
    return sorted(rutas)


def clave_legada_propia(dir_historial: Path, rel: str) -> Optional[str]:
    """La clave legada de `rel` si sus ficheros le pertenecen sin duda; si no, None.

    Solo aplica a rutas ambiguas (las demás no cambiaron de clave). Los ficheros
    con la clave vieja son de `rel` si ninguna otra ruta que produce esa misma
    clave existe como nota. Si existe otra, no se pueden atribuir y se dejan
    donde están: mezclarlas es justo el defecto que corrige D-H4.
    """
    if not _ambigua(rel):
        return None
    legada = clave_legada(rel)
    raiz = Path(dir_historial).parent
    propia = "/".join(_componentes(rel)).lstrip("./") + ".md"
    otras = [r for r in _rutas_con_clave_legada(legada) if r != propia]
    if any((raiz / r).is_file() for r in otras):
        return None
    return legada


def migrar_clave_legada(dir_historial: Path, rel: str) -> List[str]:
    """Renombra a la clave nueva las versiones legadas que son de `rel` (D-H4).

    Se llama desde las rutas de escritura, bajo el lock de la nota. Devuelve
    los nombres nuevos; no pisa nada que ya exista con la clave nueva.
    """
    dir_historial = Path(dir_historial)
    legada = clave_legada_propia(dir_historial, rel)
    if legada is None or not dir_historial.is_dir():
        return []
    nueva = clave(rel)
    movidos: List[str] = []
    patches = dir_historial / f"{legada}.patches.jsonl"
    destino = dir_historial / f"{nueva}.patches.jsonl"
    if patches.is_file() and not destino.exists():
        os.replace(patches, destino)
        movidos.append(destino.name)
    for f in sorted(dir_historial.iterdir()):
        if not f.is_file() or not f.name.endswith(".md"):
            continue
        meta = parsear(f.name)
        if meta["stem"] != legada or meta["timestamp"] is None:
            continue
        nuevo = dir_historial / (nueva + f.name[len(legada):])
        if not nuevo.exists():
            os.replace(f, nuevo)
            movidos.append(nuevo.name)
    return movidos


def archivo_patches(dir_historial: Path, rel: str) -> Path:
    """Ruta del registro incremental `.patches.jsonl` para la nota `rel`."""
    return Path(dir_historial) / f"{clave(rel)}.patches.jsonl"


def parsear(nombre: str) -> Dict[str, Any]:
    """`{stem, timestamp, timestamp_str, secuencia}` de un nombre de `.history/`.

    Un nombre sin sello sale con `timestamp: None` y el nombre entero como stem:
    no es una versión de ninguna nota con sello, y fingirle uno sería inventar.
    """
    sin_ext = nombre[:-3] if nombre.endswith(".md") else nombre
    m = _PATRON.search(sin_ext)
    if m:
        try:
            ts: Optional[datetime] = datetime.strptime(
                m.group(1), FORMATO).replace(tzinfo=timezone.utc)
        except ValueError:
            ts = None
        return {"stem": sin_ext[:m.start()], "timestamp": ts,
                "timestamp_str": m.group(1), "secuencia": int(m.group(2) or 0)}
    return {"stem": sin_ext, "timestamp": None, "timestamp_str": "", "secuencia": 0}


def nombre_libre(dir_historial: Path, rel: str,
                 ahora: Optional[datetime] = None) -> Path:
    """La ruta donde guardar ahora una versión de `rel` sin pisar otra."""
    migrar_clave_legada(dir_historial, rel)
    sello = (ahora or datetime.now(timezone.utc)).strftime(FORMATO)
    base = f"{clave(rel)}-{sello}"
    destino = dir_historial / f"{base}.md"
    n = 1
    while destino.exists():
        destino = dir_historial / f"{base}-{n}.md"
        n += 1
    return destino


def versiones(dir_historial: Path, rel: str) -> List[Dict[str, Any]]:
    """Las versiones snapshot (`.history/*.md`) de `rel`, de la más reciente a la más vieja.

    Se compara el stem parseado entero, no un prefijo, y se ordena por el sello
    del nombre y no por mtime: copiar `.history/` a otra máquina conserva el
    nombre pero no siempre la fecha del fichero.
    """
    if not dir_historial.is_dir():
        return []
    # D-H4: también las versiones con la clave legada si son de `rel` sin duda
    # (aún no migradas: la migración solo ocurre al escribir).
    buscadas = {clave(rel), clave_legada_propia(dir_historial, rel)} - {None}
    salida: List[Dict[str, Any]] = []
    for f in dir_historial.iterdir():
        if not f.is_file() or not f.name.endswith(".md"):
            continue
        meta = parsear(f.name)
        if meta["stem"] not in buscadas or meta["timestamp"] is None:
            continue
        salida.append({"filename": f.name, "path": f, "origen": "snapshots", **meta})
    salida.sort(key=lambda v: (v["timestamp"], v["secuencia"]), reverse=True)
    return salida


# ── Backend incremental `diff` (.history/<clave>.patches.jsonl) ──────────────

def _sha256(texto: str) -> str:
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()


def _calcular_ops(previo: str, nuevo: str) -> List[List[Any]]:
    """Operaciones exactas (`e` = slice igual de `previo`, `i` = líneas nuevas)."""
    a = previo.splitlines(keepends=True)
    b = nuevo.splitlines(keepends=True)
    ops: List[List[Any]] = []
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if tag == "equal":
            ops.append(["e", i1, i2])
        elif tag in ("replace", "insert"):
            ops.append(["i", b[j1:j2]])
    return ops


def _aplicar_ops(previo: str, ops: List[List[Any]]) -> str:
    a = previo.splitlines(keepends=True)
    out: List[str] = []
    for op in ops:
        if not op:
            continue
        if op[0] == "e":
            out.extend(a[op[1]:op[2]])
        elif op[0] == "i":
            out.extend(op[1])
    return "".join(out)


def _leer_cadena(fichero: Path) -> Dict[str, Any]:
    """Lee `.patches.jsonl` sin dejar que una línea mala congele la cadena (D-H3).

    Una línea que no parsea, con `ops` inválidas o cuyo SHA-256 no cuadra queda
    en cuarentena: no se usa para reconstruir y se anota en `incidencias`. Los
    `patch` siguientes dependen de ella, así que también se apartan hasta la
    próxima `base`, donde la cadena se reengancha. El fichero no se reescribe:
    es append-only y la línea queda ahí como prueba.

    Devuelve `{entradas, incidencias, rota, ultimo_seq}`; `rota` indica que la
    cadena sigue rota al final, y entonces el próximo anexo debe ser una `base`.
    """
    vacio: Dict[str, Any] = {"entradas": [], "incidencias": [], "rota": False, "ultimo_seq": -1}
    if not fichero.is_file():
        return vacio
    try:
        lineas = fichero.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return vacio
    reconstruidas: List[Dict[str, Any]] = []
    incidencias: List[Dict[str, Any]] = []
    texto_actual = ""
    rota = False
    ultimo_seq = -1

    def _apartar(n: int, motivo: str) -> None:
        incidencias.append({"line": n, "reason": motivo})

    for n, linea in enumerate(lineas, start=1):
        if not linea.strip():
            continue
        try:
            obj = json.loads(linea)
        except ValueError:
            obj = None
        if not isinstance(obj, dict):
            _apartar(n, "no es un objeto JSON legible")
            rota = True
            continue
        try:
            ultimo_seq = max(ultimo_seq, int(obj.get("seq", -1)))
        except (TypeError, ValueError):  # silencio: default
            pass
        kind = obj.get("kind")
        if kind == "base":
            texto = str(obj.get("text") or "")
        elif kind == "patch":
            if rota:
                _apartar(n, "patch posterior a una línea en cuarentena (sin base sobre la que aplicarse)")
                continue
            ops = obj.get("ops")
            if not isinstance(ops, list):
                _apartar(n, "patch sin lista de ops")
                rota = True
                continue
            try:
                texto = _aplicar_ops(texto_actual, ops)
            except (TypeError, IndexError, ValueError):
                _apartar(n, "ops que no se pueden aplicar")
                rota = True
                continue
        else:
            _apartar(n, f"kind desconocido: {kind!r}")
            continue
        esperado = obj.get("sha256")
        if isinstance(esperado, str) and esperado and _sha256(texto) != esperado:
            # No inventar contenido: la línea queda fuera, pero la cadena sigue.
            _apartar(n, "sha256 no coincide con el texto reconstruido")
            rota = True
            continue
        rota = False
        texto_actual = texto
        ts_str = str(obj.get("timestamp") or "")
        try:
            # Python 3.10: `fromisoformat` no acepta sufijo literal `Z` (añadido en 3.11).
            ts_norm = f"{ts_str[:-1]}+00:00" if ts_str.endswith("Z") else ts_str
            ts = datetime.fromisoformat(ts_norm).astimezone(timezone.utc) if ts_norm else None
        except ValueError:
            ts = None
        reconstruidas.append({
            "seq": int(obj.get("seq", len(reconstruidas))),
            "timestamp": ts,
            "timestamp_str": ts_str,
            "sha256": _sha256(texto),
            "content": texto,
        })
    return {"entradas": reconstruidas, "incidencias": incidencias, "rota": rota,
            "ultimo_seq": ultimo_seq}


def _leer_entradas_patches(fichero: Path) -> List[Dict[str, Any]]:
    """Reconstruye en orden cronológico (más vieja → más nueva) las versiones de `.patches.jsonl`."""
    return _leer_cadena(fichero)["entradas"]


def incidencias_diff(dir_historial: Path, rel: str) -> List[Dict[str, Any]]:
    """Las líneas de `.patches.jsonl` de `rel` en cuarentena (D-H3); vacío si está sana."""
    return _leer_cadena(archivo_patches(Path(dir_historial), rel))["incidencias"]


def anexar_patch(
    dir_historial: Path,
    rel: str,
    contenido: str,
    ahora: Optional[datetime] = None,
) -> str:
    """Anexa `contenido` al registro incremental `.patches.jsonl` y devuelve su ID.

    Si es la primera versión, almacena una entrada `base`; las siguientes almacenan
    solo el delta (`ops`) contra la última versión registrada, reduciendo el coste
    de almacenamiento de O(versiones × tamaño) a O(tamaño + Σ deltas).
    """
    dir_historial = Path(dir_historial)
    dir_historial.mkdir(parents=True, exist_ok=True)
    migrar_clave_legada(dir_historial, rel)
    fichero = archivo_patches(dir_historial, rel)
    cadena = _leer_cadena(fichero)
    previas = cadena["entradas"]
    digest = _sha256(contenido)
    key = clave(rel)

    if previas and previas[-1]["sha256"] == digest and not cadena["rota"]:
        return f"diff:{key}#{previas[-1]['seq']}"

    # Forma `instante_s()` desde el 2026-12-02. Las entradas viejas con
    # `+00:00` y microsegundos se siguen leyendo (`_leer_cadena`), y el orden
    # de `linea_temporal` ya truncaba a segundos.
    ts = _tiempo.instante_s(ahora)
    seq = max(cadena["ultimo_seq"], previas[-1]["seq"] if previas else -1) + 1
    # D-H3: con la cadena rota, un delta contra la última versión sana no se
    # podría leer nunca; se ancla una `base` nueva y la cadena vuelve a crecer.
    if not previas or cadena["rota"]:
        entrada: Dict[str, Any] = {
            "seq": seq,
            "kind": "base",
            "timestamp": ts,
            "sha256": digest,
            "text": contenido,
        }
    else:
        ops = _calcular_ops(previas[-1]["content"], contenido)
        entrada = {
            "seq": seq,
            "kind": "patch",
            "timestamp": ts,
            "sha256": digest,
            "ops": ops,
        }

    linea = json.dumps(entrada, ensure_ascii=False) + "\n"
    fd = os.open(str(fichero), os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o666)
    try:
        os.write(fd, linea.encode("utf-8"))
    finally:
        os.close(fd)
    return f"diff:{key}#{seq}"


def versiones_diff(dir_historial: Path, rel: str) -> List[Dict[str, Any]]:
    """Las versiones almacenadas en `.patches.jsonl` de `rel`, de más reciente a más vieja."""
    fichero = archivo_patches(dir_historial, rel)
    if not fichero.is_file():
        legada = clave_legada_propia(Path(dir_historial), rel)
        if legada is not None:
            fichero = Path(dir_historial) / f"{legada}.patches.jsonl"
    entradas = _leer_entradas_patches(fichero)
    key = clave(rel)
    salida: List[Dict[str, Any]] = []
    for e in reversed(entradas):
        salida.append({
            "filename": f"diff:{key}#{e['seq']}",
            "path": fichero,
            "origen": "diff",
            "stem": key,
            "timestamp": e["timestamp"],
            "timestamp_str": e["timestamp_str"],
            "secuencia": e["seq"],
            "seq": e["seq"],
            "sha256": e["sha256"],
            "size_bytes": len(e["content"].encode("utf-8")),
            "_content": e["content"],
        })
    return salida


def versiones_git(raiz: Path, rel: str, limite: int = 100) -> List[Dict[str, Any]]:
    """Las versiones git de `rel`, de más reciente a más vieja."""
    key = clave(rel)
    brutas = vcs.versiones_de_nota(Path(raiz), rel, limite=limite)
    total = len(brutas)
    salida: List[Dict[str, Any]] = []
    for idx, item in enumerate(brutas):
        sha = item["sha"]
        salida.append({
            "filename": f"git:{sha[:12]}",
            "sha": sha,
            "origen": "git",
            "stem": key,
            "timestamp": item["timestamp"],
            "timestamp_str": item["timestamp_str"],
            "secuencia": total - idx,
            "mensaje": item.get("mensaje", ""),
        })
    return salida


# ── Lector unificado multi-backend ───────────────────────────────────────────

def _clave_orden(entrada: Dict[str, Any]) -> Tuple[datetime, int, int]:
    ts = entrada.get("timestamp")
    if isinstance(ts, datetime):
        ts_sec = ts.astimezone(timezone.utc).replace(microsecond=0)
    else:
        ts_sec = datetime.min.replace(tzinfo=timezone.utc)
    prio = _PRIORIDAD_ORIGEN.get(str(entrada.get("origen") or ""), 0)
    seq = int(entrada.get("secuencia") or 0)
    return (ts_sec, prio, seq)


def linea_temporal(
    raiz: Path,
    rel: str,
    dir_historial: Optional[Path] = None,
    limite_git: int = 100,
) -> List[Dict[str, Any]]:
    """Une snapshots (`.history/*.md`), deltas (`.patches.jsonl`) y commits git.

    Devuelve la línea temporal completa de `rel`, de la versión más reciente a la
    más antigua. Cambiar de modo de historial nunca oculta ni pierde versiones
    escritas bajo otro backend.
    """
    raiz = Path(raiz)
    hist_dir = Path(dir_historial) if dir_historial is not None else (raiz / ".history")
    rel_posix = str(rel).replace("\\", "/").lstrip("./")

    combinadas: List[Dict[str, Any]] = []
    combinadas.extend(versiones(hist_dir, rel_posix))
    combinadas.extend(versiones_diff(hist_dir, rel_posix))
    if vcs.hay_repo(raiz):
        combinadas.extend(versiones_git(raiz, rel_posix, limite=limite_git))

    combinadas.sort(key=_clave_orden, reverse=True)
    return combinadas


def contenido_de_version(
    raiz: Path,
    rel: str,
    entrada: Dict[str, Any],
    dir_historial: Optional[Path] = None,
) -> Optional[str]:
    """Recupera el texto exacto de una entrada devuelta por `linea_temporal`."""
    origen = entrada.get("origen")
    if origen == "diff":
        if "_content" in entrada:
            return str(entrada["_content"])
        hist_dir = Path(dir_historial) if dir_historial is not None else (Path(raiz) / ".history")
        for v in versiones_diff(hist_dir, rel):
            if v["filename"] == entrada.get("filename"):
                return str(v["_content"])
        return None
    if origen == "git":
        sha = str(entrada.get("sha") or "")
        if not sha:
            return None
        return vcs.contenido_en_commit(Path(raiz), sha, rel)
    # snapshots (por defecto)
    ruta = entrada.get("path")
    if ruta is None:
        hist_dir = Path(dir_historial) if dir_historial is not None else (Path(raiz) / ".history")
        ruta = hist_dir / str(entrada.get("filename") or "")
    ruta = Path(ruta)
    if not ruta.is_file():
        return None
    try:
        return ruta.read_text(encoding="utf-8", errors="replace")
    except OSError:  # silencio: default
        return None
