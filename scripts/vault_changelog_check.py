#!/usr/bin/env python3
"""vault_changelog_check — el changelog del manifiesto, contrastado contra git.

El changelog vive dentro de `vault-obsidian-architecture.md` y cada entrada
publica el hash del commit que introdujo la versión:

    ### v40.6 — 2026-08-08 `git: bf8ba6d`

Ese hash y esa fecha se escribían a mano. Nada los contrastaba con git, que es
donde el dato existe de verdad, así que el changelog podía —y podía en cinco
entradas— afirmar una fecha que su propio commit desmiente. Cuatro eran de un
día. La quinta, v39.0, de once: el changelog decía 2026-07-25 y el commit que
cita es de 2026-08-05. Esa entrada arrastra además un commit de fijado que
corrigió el hash (`13bf9ca -> 00731c6`) sin tocar la fecha; sea cual sea el
motivo del cambio de hash, la fecha se quedó atrás y nada podía notarlo. Un dato
con dos fuentes donde solo una se mantiene es AP-05; escrito a mano en
documentación, AP-47. Este guard cierra las dos.

Y cierra también el huevo y la gallina que lo originó. La entrada tiene que
citar el hash del commit que la contiene, y ese hash no existe hasta que el
commit está hecho. La salida fue un ritual de dos commits:

    feat: v40.6 — …                              (changelog con `git: pending`)
    docs: fijar hash del changelog v40.6 (git: pending -> bf8ba6d)

Ocho veces en las últimas veinte entradas del historial, y con dos costes que
nadie había escrito: el segundo commit depende de acordarse —si se olvida, el
`pending` queda publicado y el único guard que existía no lo cazaba hasta la
versión SIGUIENTE—, y el hash publicado apunta a un commit que **no contiene** la
entrada que lo cita, así que el comando que el propio changelog recomienda para
navegar (`git show <hash> -- vault-obsidian-architecture.md`) enseña el manifiesto
sin ella. `--fijar-hash` convierte ese ritual en un comando.

Uso:

    python scripts/vault_changelog_check.py --check --strict   # la puerta
    python scripts/vault_changelog_check.py --list             # tabla de entradas
    python scripts/vault_changelog_check.py --fijar-hash       # cierra la versión
    python scripts/vault_changelog_check.py --freeze           # baseline de fechas

Las cinco divergencias **se corrigieron**, no se anotaron: el preámbulo del
changelog ya permite explícitamente corregir errores factuales —«hashes, rutas,
conteos»— y una fecha equivocada es exactamente eso. La no-derogación prohíbe
reescribir la historia, no prohíbe que la historia diga la verdad.

Queda aun así una **baseline que solo puede encoger** (`--freeze`), por el mismo
motivo que la tienen AP-37, AP-51 y AP-52: el día que aparezca una divergencia
que no se pueda corregir —una entrada cuyo commit ya no exista tras un filtrado
del historial, por ejemplo— la puerta tiene que poder quedarse en verde
anotándola, en vez de vivir en rojo hasta que alguien la desactive. Hoy la
baseline está vacía, que es donde debe estar.

Y desde v41.24, cada entrada publica su **aprobación separada de su
autoría**. El autor de un commit no aprueba nada por ser el autor — una
firma, cuando la hay, acredita identidad, no necesariamente permiso—. La
aprobación vive en el registro canónico de aprobaciones, con su binding
versión↔commit↔alcance y su evidencia tipada; `--list` la publica con
`commit_author` (procedencia, la de siempre) al lado de
`approval_status`/`approved_by`/`approval_evidence`. Sin registro, la
aprobación de una versión es `desconocida`, no «aprobada por quien la
comiteó»: la ausencia de evidencia es un estado, no un silencio que se
rellene con la figura del autor.
"""

import argparse
import json
import re
import subprocess

import vault_baseline
from vault.kernel import procesos_git
from vault.kernel.rutas import ruta_repo
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

sys.path.insert(0, str(Path(__file__).parent))

from vault_errors import emit_error, wrap_main

REPO_ROOT = Path(__file__).resolve().parent.parent
SPEC = REPO_ROOT / "vault-obsidian-architecture.md"
BASELINE = REPO_ROOT / "scripts" / "changelog-baseline.json"

#: El registro canónico de aprobaciones de releases (v41.24). La ruta se
#: pide al dueño del layout — AP-57: el nombre del directorio no se
#: re-enuncia y una ruta nueva no es literal suelto. La tool lo LEE y lo
#: VALIDA; no lo escribe: una aprobación registrada por la misma parte que
#: la publica no es evidencia, es una declaración de la parte interesada.
REGISTRO_DE_APROBACIONES = ruta_repo("docs") / "aprobaciones.json"

#: `### v40.6 — 2026-08-08 `git: bf8ba6d``
#: El separador es una raya larga, no un guion: escribirlo como `-` hace que el
#: guard no vea ninguna entrada y salga verde por no mirar, que es AP-44.
RE_ENTRADA = re.compile(
    r"^### (v[\d.]+) — (\d{4}-\d{2}-\d{2}) `git: ([^`]+)`", re.MULTILINE
)

#: Hashes que no son hashes. `—` es el histórico anterior a git; `pending`, la
#: versión en curso, cuyo commit todavía no existe.
NO_HASH = ("—", "-", "pending")


# ─────────────────────────────────────────────────────────────────────────────
# Lectura
# ─────────────────────────────────────────────────────────────────────────────


def _changelog(texto: Optional[str] = None) -> str:
    """El cuerpo del changelog, sin el resto del manifiesto."""
    texto = texto if texto is not None else SPEC.read_text(encoding="utf-8")
    marca = "\n## Changelog"
    if marca not in texto:
        return ""
    return texto[texto.index(marca):]


def entradas(texto: Optional[str] = None) -> List[Dict[str, str]]:
    """Todas las entradas del changelog, en el orden en que aparecen."""
    return [
        {"version": v, "fecha": f, "hash": h}
        for v, f, h in RE_ENTRADA.findall(_changelog(texto))
    ]


def _git(*args: str) -> Optional[str]:
    """Ejecuta git y devuelve stdout, o None si el comando falla.

    Devolver None y no cadena vacía es deliberado (AP-51): «git no pudo
    responder» y «git respondió vacío» son cosas distintas, y quien llama
    decide. Un `except` que las fundiera haría pasar el fallo del guard por
    ausencia en el dato.

    Desde AP-68 pasa por `vault.kernel.procesos_git.ejecutar_git`: el verbo
    tiene que estar en la lista de lectura del dueño, y el hash —que aquí
    sale del changelog, o sea de un fichero— se valida antes de entrar al
    argv.
    """
    try:
        r = procesos_git.ejecutar_git(
            REPO_ROOT, list(args),
            capture_output=True, timeout=30,
        )
    except (OSError, subprocess.SubprocessError, procesos_git.GitProhibido):  # silencio: default
        return None
    if r.returncode != 0:
        return None
    return r.stdout.strip()


def _hashes_validos(hashes: List[str]) -> List[str]:
    """Los hashes del changelog que pueden entrar al argv, y solo ellos.

    Un changelog es un fichero que cualquiera puede editar a mano; un hash
    ahí puede ser `pending`, un guion o algo que empiece por `--`. Antes de
    pasárselo a git, `asegurar_hash` decide (AP-68): lo que no tiene forma
    de hash no se le pregunta a git, se declara que no se le puede preguntar.
    """
    validos: List[str] = []
    for h in hashes:
        try:
            validos.append(procesos_git.asegurar_hash(h, campo="changelog.hash"))
        except procesos_git.RefInvalida:  # silencio: default
            continue
    return validos


def _tipos_de_hashes(hashes: List[str]) -> Dict[str, str]:
    """Tipos de objeto git para muchos hashes en un solo subprocess (v40.34).

    Antes `comprobar()` llamaba `git cat-file -t` por cada entrada del
    changelog (~40 subprocess). `git cat-file --batch-check` lee los hashes por
    stdin y devuelve `%(objectname) %(objecttype)` en una sola pasada.

    `--batch-check` devuelve el hash **completo** aunque la entrada sea corta
    (como la del changelog, `rev-parse --short`). El resultado se mapea por
    prefijo: la clave de entrada corta se resuelve contra el hash completo que
    git devuelve, y también se registra el hash completo. Los hashes que git no
    conoce quedan ausentes, igual que devolvería `None` la llamada individual.
    """
    if not hashes:
        return {}
    validos = _hashes_validos(hashes)
    if not validos:
        return {}
    try:
        r = procesos_git.ejecutar_git(
            REPO_ROOT, ["cat-file", "--batch-check=%(objectname) %(objecttype)"],
            input="\n".join(validos) + "\n",
            capture_output=True, timeout=30,
        )
    except (OSError, subprocess.SubprocessError, procesos_git.GitProhibido):  # silencio: default
        return {}
    if r.returncode != 0:
        return {}
    tipos: Dict[str, str] = {}
    for linea in r.stdout.splitlines():
        partes = linea.split(" ")
        if len(partes) != 2 or partes[1] != "commit":
            continue
        completo = partes[0]
        tipos[completo] = "commit"
        for h in hashes:
            if completo.startswith(h):
                tipos[h] = "commit"
    return tipos


def _autores_de_hashes(hashes: List[str]) -> Dict[str, str]:
    """Autor (`%an`) de muchos hashes en un solo subprocess (v41.22).

    Procedencia, no aprobación (v41.24): el autor de un commit queda
    identificado como quedaría en cualquier traza — es decir, como dato de
    origen, con el campo `commit_author` — y la aprobación de la versión se
    publica por otra vía: el registro canónico de aprobaciones. Publicarlo
    aquí con otro nombre fue presentar identidad de autoría como evidencia
    de autorización, y ese equívoco es lo que v41.24 retira. Misma mecánica
    que `_fechas_de_hashes`, a la que acompaña.
    """
    if not hashes:
        return {}
    validos = _hashes_validos(hashes)
    if not validos:
        return {}
    try:
        r = procesos_git.ejecutar_git(
            REPO_ROOT, ["show", "-s", "--format=%H %an", *validos],
            capture_output=True, timeout=30,
        )
    except (OSError, subprocess.SubprocessError, procesos_git.GitProhibido):  # silencio: default
        return {}
    if r.returncode != 0:
        return {}
    autores: Dict[str, str] = {}
    for linea in r.stdout.splitlines():
        partes = linea.split(" ", 1)
        if len(partes) != 2:
            continue
        completo = partes[0]
        autores[completo] = partes[1]
        for h in hashes:
            if completo.startswith(h):
                autores[h] = partes[1]
    return autores


def _fechas_de_hashes(hashes: List[str]) -> Dict[str, str]:
    """Fecha de autoría (`%as`) de muchos hashes en un solo subprocess (v40.34).

    `git show -s --format="%H %as"` acepta varios hashes y emite una línea por
    cada uno con su hash delante, así que la fecha de cada commit se resuelve en
    una sola pasada en vez de un `git show` por entrada.
    """
    if not hashes:
        return {}
    validos = _hashes_validos(hashes)
    if not validos:
        return {}
    try:
        r = procesos_git.ejecutar_git(
            REPO_ROOT, ["show", "-s", "--format=%H %as", *validos],
            capture_output=True, timeout=30,
        )
    except (OSError, subprocess.SubprocessError, procesos_git.GitProhibido):  # silencio: default
        return {}
    if r.returncode != 0:
        return {}
    fechas: Dict[str, str] = {}
    for linea in r.stdout.splitlines():
        partes = linea.split(" ", 1)
        if len(partes) != 2:
            continue
        completo = partes[0]
        fechas[completo] = partes[1]
        for h in hashes:
            if completo.startswith(h):
                fechas[h] = partes[1]
    return fechas


#: Se usa la fecha de AUTORÍA (`%as`), no la de commit (`%cs`). Un rebase
#: reescribe la segunda y conserva la primera, así que `%cs` haría que reordenar
#: el historial estrenara divergencias falsas. En las cinco entradas que este
#: guard destapó las dos coinciden —el desfase no venía de un rebase, las fechas
#: estaban mal escritas— pero el criterio se elige por lo que aguanta, no por lo
#: que da igual hoy.


def hay_git() -> bool:
    return _git("rev-parse", "--git-dir") is not None


# ─────────────────────────────────────────────────────────────────────────────
# Aprobación de releases: separada de la autoría (v41.24)
# ─────────────────────────────────────────────────────────────────────────────
#
# AUTORÍA (git, `%an` — `commit_author`): procedencia, se conserva.
# RESPONSABILIDAD: el banner del manifiesto y el `Responsable:` de cada ADR.
# APROBACIÓN: el registro canónico — versión↔commit↔alcance↔evidencia.
# PUBLICACIÓN: el ritual de release. Ningún campo de git acredita la
# tercera: da igual que el commit lo hiciera una persona o un agente, y un
# registro sin evidencia verificable tampoco acredita. Los estados:
#
# - `acreditada`  — registro cuya evidencia se verifica (`firma_git` válida
#                   y firmante == aprobante declarado).
# - `declarada`   — registro presente, evidencia ausente o no verificable.
# - `denegada`    — registro con `no_aprobada: true` y ninguno afirmativo.
# - `desconocida` — sin registro. La ausencia se declara como tal: nunca se
#                   re-enlaza a la figura del autor.

#: La única evidencia que este repo puede verificar a máquina hoy. Que
#: ninguna versión la tenga mientras no haya commits firmados es un dato
#: honesto del repo, no un hueco del mecanismo.
EVIDENCIA_VERIFICABLE = "firma_git"


def _leer_aprobaciones() -> List[Dict[str, Any]]:
    """Los registros de aprobación, tal como el repo los declara.

    Ausente → `[]` (hoy: ninguna versión acreditada). Ilegible → `ValueError`
    con el motivo: AP-51 — un registro corrupto NO se lee como vacío, porque
    «no hay aprobaciones» y «no sé qué hay aprobado» son cosas distintas, y
    la segunda corta en la puerta en vez de colarse como un verde.
    """
    if not REGISTRO_DE_APROBACIONES.is_file():
        return []
    try:
        datos = json.loads(
            REGISTRO_DE_APROBACIONES.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise ValueError(
            "el registro de aprobaciones del repo no se puede leer: "
            f"{exc}"
        ) from exc
    if not isinstance(datos, dict):
        raise ValueError(
            "el registro de aprobaciones del repo no se puede leer como "
            "JSON de mapeo"
        )
    aprobaciones = datos.get("aprobaciones", [])
    if not isinstance(aprobaciones, list):
        raise ValueError(
            "el registro de aprobaciones del repo no se puede leer como "
            "JSON de lista: la clave 'aprobaciones' no es una lista"
        )
    return list(aprobaciones)


def _firma_de_hash(h: str) -> tuple:
    """`(verificada, firmante)` de un commit, por `%G?`/`%GS`.

    La firma acredita identidad —quién firmó—, no autorización: el
    clasificador solo la cuenta cuando el registro nombra al mismo aprobante
    que la firma revela. Sin firma disponible → `(False, None)`.
    """
    r = _git("show", "-s", "--format=%G? %GS", h)
    if not r or " " not in r:
        return (False, None)
    verificado, firmante = r.split(" ", 1)
    return (verificado == "G", firmante.strip() or None)


def _estado_de_aprobacion(version: str, hash_: str,
                          registros: List[Dict[str, Any]]) -> str:
    """Clasifica la aprobación de UNA versión contra el registro.

    `acreditada` solo con evidencia `firma_git` que se verifique y que
    nombre al aprobante que el registro declara. Evidencia declarada y no
    verificable → `declarada`. `no_aprobada` y ningún registro afirmativo →
    `denegada`. Sin registro → `desconocida`. La firma de otro (o sin
    firma) nunca acredita, y cualquiera de estos estados se deriva del
    registro y la evidencia — nunca del autor del commit.
    """
    propios = [r for r in registros if r.get("version") == version]
    if not propios:
        return "desconocida"
    afirmativos = [r for r in propios if not r.get("no_aprobada")]
    if not afirmativos:
        return "denegada"
    for r in afirmativos:
        for ev in (r.get("evidencia") or []):
            if not isinstance(ev, dict) or ev.get("tipo") != EVIDENCIA_VERIFICABLE:
                continue
            verificada, firmante = _firma_de_hash(hash_)
            if verificada and firmante and firmante == r.get("aprobante"):
                return "acreditada"
    return "declarada"


def _problemas_de_aprobaciones(
    todas: List[Dict[str, str]],
    registros: List[Dict[str, Any]],
) -> List[Dict[str, str]]:
    """Lo que la puerta puede RECHAZAR del registro.

    La ausencia de registros no es un problema — es `desconocida` (ver
    `_estado_de_aprobacion`). Lo que sí corta: un registro que nombra otra
    versión, otro commit o una versión que todavía no tiene hash sellado.
    Una aprobación de otro commit no es reutilizable, y la manera de
    decirlo es un problema de la puerta que la emite.
    """
    problemas: List[Dict[str, str]] = []
    por_version = {e["version"]: e for e in todas}
    for r in registros:
        v = r.get("version")
        e = por_version.get(str(v or ""))
        if e is None:
            problemas.append({
                "version": str(v or "—"),
                "problema": "aprobacion_version_desconocida",
                "detalle": (
                    "el registro de aprobaciones nombra una versión que el "
                    "changelog no conoce"
                ),
            })
            continue
        if e["hash"] in NO_HASH:
            problemas.append({
                "version": e["version"],
                "problema": "aprobacion_sin_commit",
                "detalle": (
                    f"{e['version']} no tiene commit sellado (`git: "
                    f"{e['hash']}`), así que una aprobación no puede ligarse "
                    "a él todavía"
                ),
            })
            continue
        commit = str(r.get("commit") or "")
        if not commit or not e["hash"].startswith(commit):
            problemas.append({
                "version": e["version"],
                "problema": "aprobacion_desviada",
                "detalle": (
                    f"el registro liga {e['version']} al commit `{commit}` "
                    f"y el changelog la selló con `{e['hash']}`: la aprobación "
                    "de otro commit no es reutilizable"
                ),
            })
    return problemas


# ─────────────────────────────────────────────────────────────────────────────
# Baseline de fechas ya divergentes
# ─────────────────────────────────────────────────────────────────────────────


def _cargar_baseline() -> Dict[str, str]:
    # El dueño del fichero es `vault_baseline` (AP-57): ausente es `{}`, pero
    # ilegible lanza `BaselineIlegible` en vez de leerse como vacía (AP-51).
    return vault_baseline.cargar_datos(BASELINE, "AP-53").get("fechas_divergentes", {})


# ─────────────────────────────────────────────────────────────────────────────
# La comprobación
# ─────────────────────────────────────────────────────────────────────────────


def comprobar(version_en_curso: Optional[str] = None) -> Dict[str, Any]:
    """Contrasta cada entrada con hash real contra el commit que cita.

    **AP-53** entera vive aquí: la documentación afirma un hecho del historial
    —qué commit introdujo una versión y en qué fecha— y ese hecho existe de
    verdad en git. Detectar es preguntárselo a git; aplicar es `--fijar-hash`,
    que sustituye el `git: pending` por el hash real en vez de dejar que se
    escriba a mano. La fecha se toma de la **autoría**, no del commit: un
    rebase reescribe la segunda y desincronizaría la afirmación sin que nadie
    hubiera tocado el changelog.
    """
    todas = entradas()
    if not todas:
        return emit_error(
            "vault_changelog_check", "PARSE_FAILED",
            "No se reconoció ninguna entrada de changelog en el manifiesto",
        )

    if version_en_curso is None:
        try:
            from vault_version import CURRENT_VERSION
            version_en_curso = CURRENT_VERSION
        except ImportError:
            version_en_curso = None

    baseline = _cargar_baseline()
    problemas: List[Dict[str, str]] = []
    saldadas: List[str] = []
    con_hash = [e for e in todas if e["hash"] not in NO_HASH]
    pendientes = [e["version"] for e in todas if e["hash"] == "pending"]

    # (a) `pending` de una versión ya cerrada. El guard viejo vivía suelto en la
    #     suite y solo miraba esto; aquí es una comprobación más de la puerta.
    for v in pendientes:
        if v != version_en_curso:
            problemas.append({
                "version": v,
                "problema": "hash_sin_fijar",
                "detalle": (
                    f"{v} no es la versión en curso ({version_en_curso}) y "
                    "sigue publicando `git: pending`"
                ),
            })

    # (b) Orden cronológico. Una entrada intercalada ya pasó una vez.
    numeros = [
        tuple(int(p) for p in (e["version"].lstrip("v").split(".") + ["0"])[:2])
        for e in todas
    ]
    if numeros != sorted(numeros, reverse=True):
        problemas.append({
            "version": "—",
            "problema": "fuera_de_orden",
            "detalle": "las entradas no están en orden decreciente de versión",
        })

    git_disponible = hay_git()
    if git_disponible:
        # Los hashes a contrastar: los del changelog y los de la baseline (una
        # entrada anotada puede citar un commit que ya no está en el changelog).
        hashes_a_mirar = {e["hash"] for e in con_hash}
        hashes_a_mirar.update(e["hash"] for e in con_hash
                              if e["hash"] in baseline.values())
        tipos = _tipos_de_hashes(sorted(hashes_a_mirar))
        fechas = _fechas_de_hashes(sorted(hashes_a_mirar))

    for e in con_hash:
        if not git_disponible:
            break
        # (c) El hash existe y es un commit.
        tipo = tipos.get(e["hash"]) if git_disponible else None
        if tipo != "commit":
            problemas.append({
                "version": e["version"],
                "problema": "hash_inexistente",
                "detalle": (
                    f"`{e['hash']}` no es un commit de este repositorio"
                    + ("" if tipo is None else f" (git dice: {tipo})")
                ),
            })
            continue
        # (d) La fecha coincide con la del commit citado.
        fecha_commit = fechas.get(e["hash"]) if git_disponible else None
        if fecha_commit and fecha_commit != e["fecha"]:
            detalle = (
                f"el changelog dice {e['fecha']} y el commit `{e['hash']}` "
                f"es de {fecha_commit}"
            )
            if baseline.get(e["version"]) == fecha_commit:
                continue  # divergencia conocida, ya anotada
            problemas.append({
                "version": e["version"],
                "problema": "fecha_divergente",
                "detalle": detalle,
            })

    # La baseline solo puede encoger: una entrada anotada que ya no diverge se
    # reporta como saldada, para que `--freeze` la saque.
    if git_disponible:
        vivas = {e["version"]: e for e in con_hash}
        for version, fecha_commit in baseline.items():
            e = vivas.get(version)
            if e is None or fechas.get(e["hash"]) == e["fecha"]:
                saldadas.append(version)

    # (e) Aprobaciones: cada registro debe ligar la versión que nombra al
    #     commit que esa versión tiene en el changelog. La aprobación de otro
    #     commit no es reutilizable; un registro ilegible no se lee como
    #     vacío (AP-51). La AUSENCIA de registro no es un problema: es el
    #     estado `desconocida` — nunca se atribuye aprobación retrospectiva
    #     poniendo a quien hizo el commit.
    estados_de_aprobacion: Dict[str, str] = {}
    registros_aprobacion: List[Dict[str, Any]] = []
    try:
        registros_aprobacion = _leer_aprobaciones()
    except ValueError as exc:
        problemas.append({
            "version": "—",
            "problema": "registro_ilegible",
            "detalle": str(exc),
        })
    else:
        problemas.extend(_problemas_de_aprobaciones(
            todas, registros_aprobacion))
        for e in con_hash:
            estados_de_aprobacion[e["version"]] = _estado_de_aprobacion(
                e["version"], e["hash"], registros_aprobacion)

    return {
        "ok": not problemas,
        "tool": "vault_changelog_check",
        "entries_total": len(todas),
        "entries_with_hash": len(con_hash),
        "current_version": version_en_curso,
        "pending": pendientes,
        "git_available": git_disponible,
        "baseline_size": len(baseline),
        "problems": problemas,
        "settled": saldadas,
        "aprobaciones_registro": len(registros_aprobacion),
        "aprobaciones": estados_de_aprobacion,
        "hint": (
            "python scripts/vault_changelog_check.py --fijar-hash  (cierra la "
            "versión en curso)  |  --freeze  (anota una divergencia histórica)"
        ),
    }


# ─────────────────────────────────────────────────────────────────────────────
# Fijar el hash — el segundo commit del ritual, hecho por la tool
# ─────────────────────────────────────────────────────────────────────────────


def fijar_hash(hash_objetivo: Optional[str] = None,
               dry_run: bool = False) -> Dict[str, Any]:
    """Sustituye el `pending` de la versión en curso por un hash real.

    Por defecto usa `HEAD`, que es el commit que acaba de introducir la versión.
    No hace el commit: deja el manifiesto escrito y dice qué commitear. Que una
    tool de gobernanza commitee por su cuenta convertiría un guard en una
    escritura sobre el historial, y eso no se decide desde aquí.
    """
    if not hay_git():
        return emit_error(
            "vault_changelog_check", "GIT_UNAVAILABLE",
            "No hay repositorio git: no se puede resolver ningún hash",
        )
    try:
        from vault_version import CURRENT_VERSION
    except ImportError:
        return emit_error(
            "vault_changelog_check", "REGISTRY_UNAVAILABLE",
            "No se pudo leer CURRENT_VERSION de vault_standard_upgrade",
        )

    objetivo = hash_objetivo or _git("rev-parse", "--short", "HEAD")
    if not objetivo:
        return emit_error(
            "vault_changelog_check", "GIT_UNAVAILABLE",
            "git no devolvió el hash de HEAD",
        )
    if _git("cat-file", "-t", objetivo) != "commit":
        return emit_error(
            "vault_changelog_check", "INVALID_INPUT",
            f"`{objetivo}` no es un commit de este repositorio",
        )

    texto = SPEC.read_text(encoding="utf-8")
    fecha_commit = _git("show", "-s", "--format=%as", objetivo)
    viejo = re.compile(
        r"^(### " + re.escape(CURRENT_VERSION) + r" — )(\d{4}-\d{2}-\d{2})"
        r"( `git: )pending(`)",
        re.MULTILINE,
    )
    encontrado = viejo.search(texto)
    if not encontrado:
        # Dos casos que antes se confundían en un mismo error:
        #
        # 1. La versión en curso **ya está sellada**. Sellar dos veces no
        #    es un fallo: es la idempotencia de la operación, y el ritual de
        #    release la ejecuta así en el segundo commit. Se responde con
        #    un no-op explícito —no con un error, y no en silencio: se dice
        #    qué versión es y que no hay nada que hacer.
        # 2. La versión en curso **no tiene entrada** en el changelog. Eso
        #    sí es deriva: se subió el número sin escribir su fila.
        #
        # El ejemplo documentado de la tool es `--fijar-hash --dry-run`, y
        # entre releases no hay nada pendiente: un ejemplo que solo funciona
        # en un instante concreto es un ejemplo que el auditor de tools
        # marca como roto la mitad de las veces (AP-42).
        entrada = re.search(
            r"^### " + re.escape(CURRENT_VERSION) + r" — ", texto, re.MULTILINE
        )
        if entrada:
            # Si el caller pedía un hash concreto y el publicado es otro,
            # eso no es 'no hay nada que hacer': es un intento de cambiar lo
            # que ya está sellado. Se dice, no se calla.
            publicado = re.search(
                r"^### " + re.escape(CURRENT_VERSION) + r" — .*?`git: ([0-9a-f]+)`",
                texto, re.MULTILINE)
            if hash_objetivo and publicado and publicado.group(1) != hash_objetivo:
                return emit_error(
                    "vault_changelog_check", "CONFLICTING_ARGS",
                    f"{CURRENT_VERSION} ya está sellada con "
                    f"`{publicado.group(1)}` y se pidió sellarla con "
                    f"`{hash_objetivo}`",
                    pista=(
                        "una versión sellada no se re-sella: si el hash "
                        "publicado no es el que creías, el problema está "
                        "en el changelog, no en esta llamada"
                    ),
                )
            return {
                "ok": True,
                "tool": "vault_changelog_check",
                "action": "fijar_hash",
                "sealed": False,
                "already_sealed": True,
                "version": CURRENT_VERSION,
                "detalle": (
                    f"{CURRENT_VERSION} ya está sellada: no hay nada que "
                    "sellar. Volver a sellar no es un fallo, es la "
                    "idempotencia del ritual de release."
                ),
            }
        return emit_error(
            "vault_changelog_check", "NOTHING_TO_FIX",
            f"No hay una entrada `### {CURRENT_VERSION} — … `git: pending`` "
            "en el changelog",
            pista=(
                "Escribe primero la entrada de la versión con `git: pending`, "
                "o comprueba que CURRENT_VERSION es la que crees"
            ),
        )

    fecha_vieja = encontrado.group(2)
    # La fecha se toma del commit, no se conserva la escrita a mano: es
    # exactamente el dato que se desincronizó en v39.0.
    nuevo_texto = viejo.sub(
        lambda m: m.group(1) + (fecha_commit or fecha_vieja) + m.group(3)
        + objetivo + m.group(4),
        texto, count=1,
    )
    cambios = {
        "version": CURRENT_VERSION,
        "hash": objetivo,
        "date_before": fecha_vieja,
        "date_after": fecha_commit or fecha_vieja,
        "date_corrected": bool(fecha_commit and fecha_commit != fecha_vieja),
    }
    if not dry_run:
        # Por bytes: `write_text` traduce a CRLF en Windows y dejaba el
        # manifiesto entero en CRLF en un repo con eol=lf (v40.36).
        SPEC.write_bytes(nuevo_texto.encode("utf-8"))
    return {
        "ok": True,
        "tool": "vault_changelog_check",
        "dry_run": dry_run,
        "fixed": 1,
        "changes": cambios,
        "commit_message": (
            f"docs: fijar hash del changelog {CURRENT_VERSION} "
            f"(git: pending -> {objetivo})"
        ),
        "hint": "Revisa el diff del manifiesto y haz el commit de documentación.",
    }


def congelar() -> Dict[str, Any]:
    """Anota las divergencias de fecha vivas. La baseline solo puede encoger."""
    if not hay_git():
        return emit_error(
            "vault_changelog_check", "GIT_UNAVAILABLE",
            "No hay repositorio git: no se puede construir la baseline",
        )
    previa = _cargar_baseline()
    nueva: Dict[str, str] = {}
    for e in entradas():
        if e["hash"] in NO_HASH:
            continue
        if _git("cat-file", "-t", e["hash"]) != "commit":
            continue
        fecha_commit = _git("show", "-s", "--format=%as", e["hash"])
        if fecha_commit and fecha_commit != e["fecha"]:
            nueva[e["version"]] = fecha_commit

    estrenadas = sorted(set(nueva) - set(previa))
    if estrenadas:
        return {
            "ok": False,
            "tool": "vault_changelog_check",
            "error_code": "DEBT_WOULD_GROW",
            "error": (
                "Congelar ahora aumentaría la deuda: hay entradas con la fecha "
                f"recién divergente: {estrenadas}"
            ),
            "recovery": (
                "Corrige la fecha de esas entradas contra su commit; la baseline "
                "es para historia que ya estaba mal, no para estrenar deuda"
            ),
        }
    vault_baseline.escribir(
        BASELINE, "fechas_divergentes", "AP-53",
        "Entradas del changelog cuya fecha no coincide con la del commit que "
        "citan. Historia, no permiso: la lista solo puede encoger. "
        "version -> fecha real del commit.",
        nueva,
    )
    return {
        "ok": True,
        "tool": "vault_changelog_check",
        "frozen": len(nueva),
        "settled": sorted(set(previa) - set(nueva)),
        "entries": dict(sorted(nueva.items())),
    }


def listar() -> Dict[str, Any]:
    """La tabla de entradas, con AUTORÍA y APROBACIÓN por separado.

    - `commit_author` — el autor del commit citado (`%an`): procedencia.
    - `approval_status` — `acreditada` | `declarada` | `denegada` |
      `desconocida`, derivado del registro canónico de aprobaciones. Nada
      se infiere del autor del commit (v41.24): un commit sin aprobación
      acreditada no aparece aprobado, aunque lo firmara el titular.
    - `approval_evidence` — la evidencia que el registro declara (verificada
      o no, con el estado delante para saberlo). `None` sin registro.
    - `approved_by` y la clave previa `aprobado_por` — el aprobante que el
      registro nombra, SOLO cuando el estado es `acreditada`; `None` en los
      demás: el nombre de un aprobante sin evidencia no se publica como
      aprobación.
    """
    todas = entradas()
    filas = []
    disponible = hay_git()
    try:
        registros = _leer_aprobaciones()
        registro_ilegible: Optional[str] = None
    except ValueError as exc:
        registros = []
        registro_ilegible = str(exc)
    for e in todas:
        fila = dict(e)
        autores = _autores_de_hashes([e["hash"]])
        if disponible and e["hash"] not in NO_HASH:
            fila["commit_date"] = _git("show", "-s", "--format=%as", e["hash"])
            fila["exists"] = _git("cat-file", "-t", e["hash"]) == "commit"
            fila["commit_author"] = autores.get(e["hash"])
            propio = next(
                (r for r in registros if r.get("version") == e["version"]),
                None,
            )
            estado = _estado_de_aprobacion(
                e["version"], e["hash"], registros)
            acreditado = estado == "acreditada"
            fila["approval_status"] = estado
            fila["approval_evidence"] = (
                propio.get("evidencia") if propio and estado != "denegada"
                else None
            )
            fila["approved_by"] = (
                propio.get("aprobante") if acreditado else None
            )
        else:
            fila["approval_status"] = "desconocida"
            fila["approval_evidence"] = None
            fila["approved_by"] = None
        fila["aprobado_por"] = fila["approved_by"]
        filas.append(fila)
    return {
        "ok": registro_ilegible is None,
        "tool": "vault_changelog_check",
        "entries_total": len(todas),
        "entries": filas,
        **({"problems": [{"problema": "registro_ilegible",
                          "detalle": registro_ilegible}]}
           if registro_ilegible else {}),
    }


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0], allow_abbrev=False)
    p.add_argument("--check", action="store_true",
                   help="contrasta el changelog contra git")
    p.add_argument("--strict", action="store_true",
                   help="con --check, sale 1 si hay problemas")
    p.add_argument("--list", action="store_true", dest="listar",
                   help="tabla de entradas con su commit")
    p.add_argument("--fijar-hash", action="store_true", dest="fijar",
                   help="sustituye el `pending` de la versión en curso")
    p.add_argument("--hash", default=None,
                   help="con --fijar-hash, el commit a citar (por defecto HEAD)")
    p.add_argument("--dry-run", action="store_true",
                   help="con --fijar-hash, no escribe el manifiesto")
    p.add_argument("--freeze", action="store_true",
                   help="anota las divergencias de fecha vivas")
    args = p.parse_args()

    if args.fijar:
        r = fijar_hash(args.hash, dry_run=args.dry_run)
    elif args.freeze:
        r = congelar()
    elif args.listar:
        r = listar()
    else:
        r = comprobar()

    print(json.dumps(r, indent=2, ensure_ascii=False))
    if args.strict and not r.get("ok"):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(wrap_main(main, "vault_changelog_check"))
