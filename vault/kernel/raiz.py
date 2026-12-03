#!/usr/bin/env python3
"""vault_raiz — dónde está el vault. Módulo hoja, y esa es toda su razón de ser.

Aquí vive el estado de «cuál es el vault activo»: la autodetección, el override
de `set_vault_root()` y el reanclaje de las constantes que otros módulos
derivaron de la raíz anterior. Nada más.

**Por qué existe (v40.17).** Este código estaba dentro de `vault_io`, que además
sabe de saneado de codificación, escaneo de secretos, ledger de escrituras,
índices de sección y wikilinks. Medido sobre el grafo de imports, eso ponía a
`vault_io` dentro de un componente fuertemente conexo de 15 módulos —el núcleo
entero era un nudo mutuamente recursivo— y el nudo se sostenía con 92 imports
diferidos dentro de funciones: un rompe-ciclos aplicado a mano, módulo a módulo.

La inversión que lo deshace es la de siempre: quien está abajo no puede depender
de quien está arriba. `vault_errors_trace` necesita saber *dónde escribir*, y
para eso pedía el módulo entero de IO, que a su vez necesita emitir errores, que
necesita trazarlos. Extraído el dato a una hoja, la arista desaparece en vez de
esquivarse.

**Este módulo no importa ningún `vault_*` salvo `vault_entorno`** (el registro de
variables de entorno, hoja también) **y `vault_grafo_import`**, otra hoja de solo
biblioteca estándar, de la que toma una ruta y nada más: el directorio del
programa (ver `_detect_vault_root`). Si alguna vez necesita importar otro, el
corte se ha perdido y `vault_ciclos` lo dirá.

Compatibilidad: `vault_io` reexporta todo lo público de aquí, así que los
módulos que hacen `from vault_io import VAULT_ROOT, get_vault_root` siguen
funcionando sin tocarse (no-derogación).
"""

import os
from pathlib import Path
from typing import List, Optional

import vault_grafo_import
from vault_entorno import leer as _env


#: Origen de la detección del vault root — lo fija _detect_vault_root() y lo
#: consulta el guard AP-36. `repo_root_fallback` es el único valor de baja
#: confianza: significa que NO se encontró ningún vault y se está usando la raíz
#: del repo como si lo fuera (v39: causa histórica de 00_System/ y 99_Index/
#: generados fuera de todo vault-*).
_VAULT_ROOT_ORIGIN: str = "unknown"

#: Valores de _VAULT_ROOT_ORIGIN que NO identifican un vault real.
#:
#: `env_inexistente` (v40.34): `VAULT_ROOT` apunta a algo que no es un
#: directorio. Medido con `VAULT_ROOT=%V%` —una variable de Windows sin
#: expandir, lo que un cliente MCP pasa tal cual—: `vault_write` devolvía
#: `ok: true` y sembraba `00_System/`, `99_Index/`, `19_Audits/` y la nota en
#: `<cwd>/%V%`, un vault fantasma que nadie abre. Una raíz explícita que no
#: existe no es una orden de crearla —`vault_init` tampoco lo hace—, es un
#: error de configuración, y su sitio es el mismo que el del fallback.
#:
#: `env_repo_del_estandar` (v41.25, A-11): `VAULT_ROOT` apunta al propio repo
#: del estándar. Es un directorio y es explícito, así que hasta v41.25 salía
#: `env`, confiado, y `vault_audit` sembraba `00_System/` en la raíz del repo
#: que la regla 1 de AGENTS.md reserva. Explícito no es lo mismo que vault.
LOW_CONFIDENCE_ORIGINS = frozenset({"repo_root_fallback", "env_inexistente",
                                    "env_repo_del_estandar"})
#: Los origenes que esta deteccion puede producir. Declarados aqui, en el
#: dueno, porque un test que reescriba la lista a mano se queda viejo en
#: silencio: el 2026-10-23 la suite fallo en paralelo porque el test
#: conocia 6 de estos 8 y el detector devolvio `client_cwd`. Preguntar al
#: dueno (AP-57) es lo que evita que la copia se pudra.
ORIGENES_CONOCIDOS = frozenset({
    "env",
    "env_inexistente",
    "env_repo_del_estandar",
    "sibling_vault_dir",
    "sibling_vault_dir_fresh",
    "scripts_inside_vault",
    "spec_repo_sandbox",
    "repo_root_fallback",
    "client_cwd",
    "puntero_repo",
})


def es_paquete_python(directorio) -> bool:
    """Un paquete Python no es un vault, aunque se llame `vault/` (AP-44).

    Dueño del criterio: lo usa la autodetección para descartar candidatos y
    `raiz_es_el_programa()` para reconocer la raíz adivinada que es el toolkit.
    """
    return (Path(directorio) / "__init__.py").exists()


#: Marcadores de contenido de vault: los escribe una persona o `vault_init`, no
#: la capa de observabilidad. `00_System/` y `99_Index/` no cuentan, porque los
#: siembra cualquier tool al correr y uno suelto bastaría para que un sitio
#: equivocado pareciera vault para siempre.
MARCADORES_DE_CONTENIDO = frozenset({"01_Projects", "02_Observability", "03_Decisions", ".obsidian"})


def es_repo_del_estandar(directorio) -> bool:
    """`directorio` es un checkout de este repo, no un vault (A-11, regla 1).

    Firma doble: el manifiesto **y** el núcleo del toolkit (`vault/kernel/`),
    sin contenido de vault. El manifiesto solo no basta, porque un consumidor
    lo conserva como documento de referencia (no-derogación), y eso es lo que
    hizo que la rama `spec_repo_sandbox` mandara vaults reales al sandbox.
    Dueño del criterio: lo consultan la detección, la confianza y el rechazo
    previo de `vault_errors.wrap_main`.
    """
    d = Path(directorio)
    try:
        return ((d / "vault-obsidian-architecture.md").is_file()
                and (d / "vault" / "kernel").is_dir()
                and not any((d / m).exists() for m in MARCADORES_DE_CONTENIDO))
    except OSError:
        return False


def client_cwd() -> Path:
    """Directorio desde el que el usuario invocó, no desde el que corre Python.

    Vive aquí, en la hoja, porque lo leen `vault_io` (rutas de entrada) y
    `vault_errors` (la pista del rechazo por raíz), y este último no puede
    importar `vault_io` sin cerrar un ciclo (AP-58). El runner MCP lo
    publica en `VAULT_CLIENT_CWD`. Sin esa variable —CLI directa— el CWD del
    proceso sí es el del usuario y vale.
    """
    declarado = _env("VAULT_CLIENT_CWD")
    if declarado:
        candidato = Path(declarado)
        if candidato.is_dir():
            return candidato.resolve()
    return Path.cwd()


#: El fichero que declara, dentro de un repositorio, donde vive su vault
#: (v41.15). Lo escribe la persona: una tool que escribiera fuera del vault
#: romperia la contencion de AP-36. Las tools solo lo leen.
PUNTER_VAULT = ".vault-path"


def leer_puntero(directorio: "str | Path") -> Optional[Path]:
    """La ruta del vault declarada en `<directorio>/.vault-path`, o `None`.

    Una linea, con o sin BOM. Una ruta **relativa** se resuelve contra el
    directorio que guarda el puntero, no contra el directorio de trabajo: asi
    el puntero puede viajar en el repositorio sin llevar la ruta de una
    maquina dentro. Se devuelve aunque el vault todavia no exista: quien lo
    declaro puede apuntar a uno que aun no se ha creado.
    """
    fichero = Path(directorio) / PUNTER_VAULT
    try:
        texto = fichero.read_text(encoding="utf-8-sig").strip()
    except (OSError, UnicodeDecodeError):
        return None
    if not texto or texto.startswith("#"):
        return None
    ruta = Path(texto).expanduser()
    if not ruta.is_absolute():
        ruta = Path(directorio) / ruta
    # Normalizada: `proyecto/../casa/agente` y `casa/agente` son el mismo sitio,
    # y quien compara punteros (o los guarda) los compara como rutas.
    try:
        return ruta.resolve()
    except OSError:
        return ruta


def _detect_vault_root() -> Path:
    """Auto-detect vault root.

    Priority order:
    1. VAULT_ROOT env var (explicit override)
    2. The vault the client is standing in (v41.15): walk up from the
       client's working directory and take the first directory that has vault
       structure. This is the rule that makes the installed CLI usable: the
       rules below are anchored on the program's directory (site-packages),
       which says nothing about where the user's vault is. `cd` into
       `~/.vault-master/<vault>` and the tools find it.
    3. The pointer of the repository (v41.15): `.vault-path` in the client's
       directory (or the repository it belongs to) names the vault. The
       pointer is written by the person, not by a tool: a tool writing
       outside the vault breaks AP-36's containment. It is read, never
       written.
    4. vault-* subdirectory beside scripts/ (consumer repo layout):
       - First pass: prefer dirs that already have 00_System/, 99_Index/ or .obsidian
       - Second pass: accept any vault-* dir (fresh install, nothing initialized yet)
       vault-backups* AND vault-sandbox* dirs are excluded from both passes
       (vault-sandbox is a side-effect of the spec-repo fallback, not a real vault).
    3. scripts/ parent (scripts-inside-vault layout) IF it has vault structure
       (00_System/01_Projects/etc. directly under it). Previously this fallback
       only triggered when the parent had vault-obsidian-architecture.md, which
       caused a bug: any consumer vault that included the spec as a reference
       doc got misidentified as the spec repo and redirected to vault-sandbox/.
    4. Spec-repo sandbox: if the parent has vault-obsidian-architecture.md
       AND no vault structure markers, treat as spec repo and use vault-sandbox/.
    5. Último recurso: la raíz del repo. Marcada como `repo_root_fallback` —
       ver `vault_root_origin()`. Con VAULT_STRICT_ROOT=1 esto es un error en
       lugar de un silencio, porque es el caso en el que las tools escriben
       artefactos de vault fuera de cualquier vault.

    AP-36: esta función NO crea directorios. Antes hacía `sandbox.mkdir()` en
    la rama 4, y como VAULT_ROOT se evalúa a nivel de módulo, *importar*
    vault_io materializaba `vault-sandbox/` en cualquier repo que tuviera el
    manifiesto como doc de referencia. Los directorios se crean ahora en la
    primera escritura real (atomic_write_* ya hace mkdir del padre).

    El ancla es el padre del directorio del programa,
    `vault_grafo_import.DIRECTORIO`: `scripts/` en el checkout y `_impl/` en la
    wheel. Hasta el 2026-10-16 era el padre del padre de este fichero, que vivía
    en `scripts/`; desde `vault/kernel/` ese padre sería `vault/` y la
    autodetección buscaría vaults dentro del paquete. Pedirle la ruta al puente
    deja la raíz donde estaba sin que este módulo sepa dónde vive.
    """
    global _VAULT_ROOT_ORIGIN
    if env := _env("VAULT_ROOT"):
        raiz = Path(env).resolve()
        _VAULT_ROOT_ORIGIN = (
            ("env_repo_del_estandar" if es_repo_del_estandar(raiz) else "env")
            if raiz.is_dir() else "env_inexistente"
        )
        return raiz
    # v41.15 — el vault donde esta el cliente, y el puntero del repositorio.
    # Las reglas de antes estan ancladas en el directorio del programa, que con
    # la wheel instalada es site-packages: de ahi no se deduce donde esta el
    # vault del usuario. Estas dos si lo saben.
    _MARKERS = {"00_System", "99_Index", ".obsidian"}
    _VAULT_MARKERS = {
        "00_System",
        "01_Projects",
        "02_Observability",
        "03_Decisions",
        "99_Index",
        ".obsidian",
    }

    cliente = Path(_env("VAULT_CLIENT_CWD") or os.getcwd())
    for candidato in (cliente, *cliente.parents):
        try:
            marcadores = sum(1 for m in _VAULT_MARKERS if (candidato / m).exists())
        except OSError:
            continue
        # El repo del estándar acumula `00_System/` y `99_Index/` sueltos de
        # corridas viejas: dos marcadores no lo convierten en vault (A-11).
        if marcadores >= 2 and not es_repo_del_estandar(candidato):
            _VAULT_ROOT_ORIGIN = "client_cwd"
            return candidato

    # El puntero que el repositorio original declara (`.vault-path`). Se lee
    # en el directorio del cliente y en sus padres: un repo puede estar en un
    # subdirectorio de la carpeta de trabajo.
    for candidato in (cliente, *cliente.parents):
        declarado = leer_puntero(candidato)
        if declarado is not None:
            _VAULT_ROOT_ORIGIN = "puntero_repo"
            return declarado

    project_root = vault_grafo_import.DIRECTORIO.parent.resolve()
    # Exclude vault-sandbox and *.bak from candidates — they're side-effects
    # of the spec-repo fallback or backups, not real vaults. Excluding them
    # prevents a chicken-and-egg situation where the old detection created
    # vault-sandbox/ and the new detection picks it as the vault because it
    # has 00_System.
    candidates = [
        s
        for s in sorted(project_root.iterdir())
        if s.is_dir()
        and (s.name.startswith("vault-") or s.name == "vault")
        and not s.name.startswith("vault-backups")
        and s.name != "vault-sandbox"
        and not s.name.endswith(".bak")
        # Un paquete Python no es un vault, aunque se llame `vault/`. La rama
        # "fresh" de abajo acepta un candidato por el NOMBRE, sin exigir un solo
        # marcador, así que crear el paquete `vault/` del refactor bastó para
        # que la autodetección dejara de devolver `vault-sandbox/` y empezara a
        # apuntar al código fuente — con origen `sibling_vault_dir_fresh`, es
        # decir, anunciando confianza. Es AP-44 en el detector: se validaba a sí
        # mismo por convención de nombre en vez de por el criterio del
        # consumidor, que es «¿tiene esto contenido de vault?».
        and not es_paquete_python(s)
    ]
    # Prefer candidates that already have vault content (initialized vault).
    # Con varios candidatos inicializados se selecciona el de mayor madurez:
    # el que más marcadores de estructura tenga. A igualdad, el primero
    # alfabéticamente (candidates ya está sorted).
    best_candidate: Optional[Path] = None
    best_score = 0
    for c in candidates:
        score = sum(1 for m in _MARKERS if (c / m).exists())
        if score > best_score:
            best_score = score
            best_candidate = c
    if best_candidate is not None:
        _VAULT_ROOT_ORIGIN = "sibling_vault_dir"
        return best_candidate
    # Accept any vault-* dir (fresh vault, nothing initialized yet)
    if candidates:
        _VAULT_ROOT_ORIGIN = "sibling_vault_dir_fresh"
        return candidates[0]
    # Check if project_root itself IS a vault (scripts-inside-vault layout).
    # This is the case when the consumer has 00_System/01_Projects/etc. directly
    # under the same dir that contains scripts/ — common when a project ships
    # the spec file as a reference doc and the vault sits at the same level.
    marker_count = sum(1 for m in _VAULT_MARKERS if (project_root / m).exists())
    # 00_System/ and 99_Index/ are auto-created by the observability layer
    # (tool-trace, graph index) as a side-effect of running any tool, so their
    # presence alone must NOT qualify project_root as a vault — that creates a
    # self-reinforcing loop where one stray write makes the repo root the vault
    # forever. Require at least one CONTENT marker authored by a human/init.
    has_content = any((project_root / m).exists() for m in MARCADORES_DE_CONTENIDO)
    if marker_count >= 2 and has_content:
        _VAULT_ROOT_ORIGIN = "scripts_inside_vault"
        return project_root
    # Spec repo fallback: parent has vault-obsidian-architecture.md AND no
    # vault structure (i.e., this IS the spec repo, not a consumer vault).
    # NO se crea el directorio aquí — ver docstring (AP-36).
    if (project_root / "vault-obsidian-architecture.md").exists():
        _VAULT_ROOT_ORIGIN = "spec_repo_sandbox"
        return project_root / "vault-sandbox"
    # Último recurso: no hay vault. Devolvemos la raíz del repo para no romper
    # los ~94 tools que no aceptan --root, pero queda marcado como baja
    # confianza para que el guard AP-36 lo denuncie en vez de silenciarlo.
    _VAULT_ROOT_ORIGIN = "repo_root_fallback"
    if _env("VAULT_STRICT_ROOT"):
        raise RuntimeError(
            f"No se encontró ningún vault desde {project_root}. Con VAULT_STRICT_ROOT=1 "
            "esto es un error: escribir aquí generaría 00_System/, 99_Index/ y demás "
            "artefactos fuera de todo vault. Crea un directorio 'vault-<nombre>/' o "
            "exporta VAULT_ROOT=<ruta del vault>."
        )
    return project_root


VAULT_ROOT: Path = _detect_vault_root()

#: El vault detectado al importar, guardado APARTE y nunca reescrito.
#:
#: `set_vault_root()` reancla las constantes de módulo derivadas del vault, y
#: `VAULT_ROOT` es una de ellas: se reapunta a sí misma. Sin esta copia, poner
#: el override a None no volvía al vault detectado —se quedaba en el último
#: destino para siempre— mientras `vault_root_origin()` seguía respondiendo
#: `spec_repo_sandbox`, es decir, anunciando confianza sobre una raíz que ya no
#: era ésa. Es AP-44 en el propio detector: certificaba con su criterio en vez
#: de con el del consumidor.
#: Se guarda como `str` y no como `Path` a propósito: `_reanclar_constantes()`
#: reapunta toda constante en mayúsculas cuyo valor sea un `Path` derivado del
#: vault, y esta copia lo es. Guardada como ruta, el reanclaje se la llevaba por
#: delante y el respaldo apuntaba al mismo sitio del que había que volver.
_VAULT_ROOT_DETECTADO: str = str(VAULT_ROOT)
_ORIGEN_DETECTADO: str = _VAULT_ROOT_ORIGIN


def vault_root_origin() -> str:
    """Qué regla de _detect_vault_root() eligió VAULT_ROOT.

    Valores: env | env_inexistente | env_repo_del_estandar | sibling_vault_dir |
    sibling_vault_dir_fresh | scripts_inside_vault | spec_repo_sandbox |
    repo_root_fallback | explicit_override.

    Con un override activo devuelve `explicit_override`: la raíz ya no la
    eligió ninguna regla de detección, y seguir citando la regla anterior sería
    atribuir a la autodetección una decisión que tomó quien llamó.
    """
    if _ACTIVE_VAULT_ROOT is not None:
        return "explicit_override"
    if _VAULT_ROOT_ORIGIN == "env_inexistente" and _raiz_env_ya_existe():
        return "env"
    return _VAULT_ROOT_ORIGIN


def raiz_es_el_programa() -> bool:
    """La raíz adivinada es el paquete del propio toolkit, no un vault (AP-36).

    Instalado fuera del repo, el último recurso de `_detect_vault_root()`
    devuelve el directorio del programa (`site-packages/vault_toolkit`). Una
    raíz dudosa se lee y no se escribe; ésta no es dudosa sino equivocada:
    leerla es auditar el código como si fuera el vault del usuario. Un override
    explícito ya dijo cuál es el vault, y la decisión deja de aplicar.
    """
    return (_ACTIVE_VAULT_ROOT is None
            and _VAULT_ROOT_ORIGIN == "repo_root_fallback"
            and es_paquete_python(VAULT_ROOT))


def raiz_es_el_estandar() -> bool:
    """La raíz activa —detectada o fijada con `--root`— es el repo del estándar.

    A diferencia de `raiz_es_el_programa()`, un override no la exime: la regla
    1 de AGENTS.md prohíbe ejecutar contra la raíz del repo por cualquier vía.
    """
    return es_repo_del_estandar(get_vault_root())


def _raiz_env_ya_existe() -> bool:
    """`env_inexistente` se reevalúa: el origen se fija al importar.

    Un proceso que crea el directorio después —un fixture, una sesión MCP
    larga— no puede quedarse bloqueado por lo que vio en el import.
    """
    return Path(_VAULT_ROOT_DETECTADO).is_dir()


def vault_root_is_confident() -> bool:
    """False cuando VAULT_ROOT es una suposición, no un vault identificado."""
    if raiz_es_el_estandar():
        return False
    if _VAULT_ROOT_ORIGIN == "env_repo_del_estandar":
        # La variable apuntaba al repo, pero un override ya dijo otro vault.
        return _ACTIVE_VAULT_ROOT is not None
    if _VAULT_ROOT_ORIGIN == "env_inexistente":
        # Un override explícito ya dice cuál es el vault; la variable rota
        # que se vio al importar deja de importar.
        return _ACTIVE_VAULT_ROOT is not None or _raiz_env_ya_existe()
    return _VAULT_ROOT_ORIGIN not in LOW_CONFIDENCE_ORIGINS



class RaizNoIdentificada(PermissionError):
    """La escritura se rechaza porque no se sabe cuál es el vault (AP-36).

    AP-51: hasta 2026-10-10 salía como un `PermissionError` sin más, y el sobre
    decía PERMISSION_DENIED con la receta de revisar los permisos del disco,
    que no tenían nada que arreglar. La subclase deja que `vault_errors` la
    traduzca a VAULT_NOT_FOUND y sigue siendo `PermissionError` para quien la
    captura así (no-derogación).
    """


def escritura_admitida(path, *, confiada: Optional[bool] = None,
                       raiz: Optional[Path] = None) -> bool:
    """¿Se puede escribir en `path` sin saber de verdad cuál es el vault? (AP-36)

    Dueño de la decisión que hasta 2026-10-10 vivía solo en
    `vault_io._rechazar_raiz_insegura`, que protegía `atomic_write_text` y nada
    más: la traza, el contador de voz y el `mkdir` de una carpeta destino no
    pasan por ahí, y con la wheel instalada sembraban `00_System/` dentro del
    propio paquete. Quien escriba fuera de `atomic_write_text` pregunta aquí.

    Falso solo si la raíz es una suposición, no hay `VAULT_PERMISSIVE_ROOT` y
    `path` cae dentro de esa raíz supuesta: una escritura con `--root` apuntada
    a un vault de verdad no paga porque la autodetección no encontrara nada.
    `confiada` y `raiz` los pasa quien ya los tiene resueltos (la fachada de IO).
    """
    if confiada is None:
        confiada = vault_root_is_confident()
    if confiada or _env("VAULT_PERMISSIVE_ROOT"):
        return True
    try:
        Path(path).resolve().relative_to((raiz or get_vault_root()).resolve())
    except ValueError:
        return True
    return False

# ── Override en runtime (AP-36) ────────────────────────────────────────────────
# Los tools que aceptan --root deben llamar set_vault_root() ANTES de escribir,
# para que la capa de observabilidad (traces, tokens, locks) escriba en el vault
# objetivo y no en el VAULT_ROOT detectado en import. Los writers deben resolver
# la ruta vía get_vault_root() en tiempo de llamada, nunca como constante de módulo.
_ACTIVE_VAULT_ROOT: Optional[Path] = None


def _reanclar_constantes(anterior: Path, nueva: Path) -> List[str]:
    """Reapunta al vault nuevo las constantes de módulo derivadas del viejo.

    El problema que resuelve: los módulos que hacían `from vault_io import
    VAULT_ROOT` derivaban sus rutas EN EL IMPORT (`CODE_DIR = VAULT_ROOT /
    "11_Code"`). Eso congela un `Path` literal, así que `set_vault_root()`
    cambiaba `get_vault_root()` y no cambiaba nada de lo que las tools usan de
    verdad para leer y escribir. Había dos verdades para "cuál es el vault", y
    la API pública de cambiarlo mentía: medido, `get_vault_root()` devolvía el
    vault nuevo mientras `vault_audit.VAULT_ROOT` seguía en el viejo.

    Reanclar es lo único que arregla el caso sin reescribir esos módulos
    —cuáles tocó lo dice `rebound_constants()`, no una cifra escrita aquí—:
    ningún proxy perezoso sobre `VAULT_ROOT` alcanzaría a las constantes ya
    derivadas de él. Se toca solo lo inequívoco —nombres en MAYÚSCULAS de
    módulos `vault_*` cuyo valor es un `Path` DENTRO de la raíz anterior—;
    cualquier otra cosa se deja como está.

    Devuelve los nombres reanclados, en `modulo.CONSTANTE`, para que la
    operación sea auditable en vez de mágica.

    Vive en la hoja y no en `vault_io` porque no necesita nada de IO: recorre
    `sys.modules` y reescribe atributos. Que pareciera código de IO es lo que lo
    mantuvo dentro del módulo-dios.
    """
    import sys as _sys

    # MP-6 (auditoría del 2026-12-03). Dos huecos medidos:
    #  1. El filtro `vault_` dejaba fuera `vault.kernel.raiz`, el dueño de
    #     `VAULT_ROOT`: se reanclaba solo si alguien había importado el alias
    #     `vault_raiz`. En `vault.*` se toca **solo** `VAULT_ROOT`: sus demás
    #     constantes en mayúsculas son rutas del repo (`REPO_ROOT`,
    #     `SCRIPTS_DIR`) o relativas, y si la raíz anterior es el propio repo
    #     (`repo_root_fallback`) reanclarlas mandaría el repo al vault nuevo.
    #  2. Un módulo con alias tiene dos claves en `sys.modules`; recorrerlo dos
    #     veces reanclaba dos veces cuando la raíz nueva cuelga de la anterior.
    tocados: List[str] = []
    vistos: set = set()
    for nombre_mod, modulo in list(_sys.modules.items()):
        if modulo is None or id(modulo) in vistos:
            continue
        de_paquete = nombre_mod.startswith("vault.")
        if not (nombre_mod.startswith("vault_") or de_paquete):
            continue
        vistos.add(id(modulo))
        # Una ruta dentro del directorio de código del propio módulo es código,
        # no vault (`vault_grafo_import.DIRECTORIO` = `scripts/`). Si la raíz
        # anterior era el repo o un ancestro suyo —`--root` al repo y vuelta, o
        # el `/home/runner` de la CI—, reanclarla mandaba `scripts/` al vault y
        # `_puente()` se quedaba sin alias para el resto del proceso.
        fichero = getattr(modulo, "__file__", None)
        codigo = Path(fichero).resolve().parent if fichero else None
        for nombre, valor in list(vars(modulo).items()):
            if modulo is _sys.modules[__name__] and nombre == "_ACTIVE_VAULT_ROOT":
                continue  # estado activo, no una constante derivada del vault
            if not nombre.isupper() or not isinstance(valor, Path):
                continue
            if de_paquete and nombre != "VAULT_ROOT":
                continue
            if nombre == "VAULT_ROOT":
                setattr(modulo, nombre, nueva)
                tocados.append(f"{nombre_mod}.{nombre}")
                continue
            try:
                relativa = valor.relative_to(anterior)
            except ValueError:
                continue  # no colgaba del vault: no es una ruta de vault
            if codigo is not None and codigo in (valor.resolve(), *valor.resolve().parents):
                continue
            setattr(modulo, nombre, nueva / relativa)
            tocados.append(f"{nombre_mod}.{nombre}")
    return tocados


#: Constantes reancladas por el último set_vault_root(). Auditable desde fuera.
_REANCLADAS: List[str] = []


def set_vault_root(path) -> Path:
    """Fija el vault activo para esta ejecución (override de la auto-detección).

    Además de fijar el override, reancla las constantes que los módulos ya
    importados derivaron del vault anterior — ver `_reanclar_constantes()`.
    """
    global _ACTIVE_VAULT_ROOT, _REANCLADAS
    anterior = get_vault_root().resolve()
    nueva = Path(path).resolve()
    _ACTIVE_VAULT_ROOT = nueva
    _REANCLADAS = _reanclar_constantes(anterior, nueva) if nueva != anterior else []
    return _ACTIVE_VAULT_ROOT


def rebound_constants() -> List[str]:
    """Constantes de módulo que el último set_vault_root() reapuntó."""
    return list(_REANCLADAS)


def reset_vault_root() -> Path:
    """Deshace el override y devuelve las constantes al vault detectado.

    Poner `_ACTIVE_VAULT_ROOT = None` a mano NO basta y ésa era la trampa: el
    reanclaje ya había reescrito `VAULT_ROOT` y las constantes de los módulos
    cargados, así que el proceso seguía apuntando al destino temporal. En una
    suite eso se ve como fallos que dependen del orden de los ficheros; en una
    tool, como escribir en el vault de la llamada anterior.
    """
    global _ACTIVE_VAULT_ROOT
    set_vault_root(Path(_VAULT_ROOT_DETECTADO))
    _ACTIVE_VAULT_ROOT = None
    return VAULT_ROOT


def get_vault_root() -> Path:
    """Vault root efectivo: el override de set_vault_root() o el auto-detectado."""
    return _ACTIVE_VAULT_ROOT if _ACTIVE_VAULT_ROOT is not None else VAULT_ROOT
