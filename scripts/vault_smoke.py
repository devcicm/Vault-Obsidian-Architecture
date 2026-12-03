#!/usr/bin/env python3
"""vault_smoke — AP-42: ninguna tool se publica sin haberse ejecutado nunca.

El síntoma: 84 de 86 tools responden a `--help` y 31 aparecen nombradas en algún
test. Las demás nunca se ejecutan — ni en CI ni en la suite — y aun así se
publican por MCP como superficie disponible. `--help` solo demuestra que el
`argparse` se construye; no que el módulo importe sus dependencias, ni que la
tool emita el JSON que su contrato promete. AP-40 es la prueba de que esa
distancia se llena de defectos silenciosos: la mitad del catálogo publicaba
params que su propia CLI rechazaba, con un guard en verde encima.

Qué comprueba este smoke, deliberadamente poco:

  1. la tool arranca y termina dentro del timeout,
  2. su última línea de stdout es JSON,
  3. ese JSON tiene un campo `ok`.

Lo que **no** comprueba: que la invocación tenga éxito. Un `ok: false` bien
formado es un aprobado — el ejemplo del catálogo apunta a rutas que el sandbox
no tiene, y rechazarlas educadamente es exactamente el contrato. Lo que se
persigue es el fallo mudo: el traceback, el stdout vacío, el cuelgue.

Con una excepción (2026-10-08): si el rechazo es **de la entrada** —el
`error_code` pide `fix_input` en una categoría que juzga el argv, no el estado
del vault—, el ejemplo está roto para quien lo copie, tenga el vault que tenga.
Medido sobre las 123 tools ese día: de 48 `ok: false`, 45 eran del sandbox
(`not_found`, `infrastructure`) y tres de la entrada. Ver `RECHAZOS_DE_ENTRADA`.

La invocación no se escribe a mano: se toma del `example` del catálogo, que es
lo que la documentación le promete al usuario. Si el ejemplo documentado no
corre, el defecto es real aunque la tool funcione con otros argumentos.

Cada tool corre contra una **copia desechable** del vault de pruebas, así que
un ejemplo con escritura no contamina el sandbox ni a la tool siguiente.

    python scripts/vault_smoke.py --check      # corre el smoke y reporta
    python scripts/vault_smoke.py --strict     # exit 1 si la deuda CRECIÓ
    python scripts/vault_smoke.py --freeze     # recongela la baseline
    python scripts/vault_smoke.py --tool vault_write
"""

import argparse
import json
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from vault.kernel import rutas

sys.path.insert(0, str(Path(__file__).parent))

# La configuración se lee del registro único, no con un default por punto
# de uso. Ver `vault_entorno.py`.
from vault_entorno import leer as _env

import vault_baseline
from vault_errors import emit_error, wrap_main
from vault_mcp_catalog import TOOLS_CATALOG

SCRIPTS_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPTS_DIR.parent
BASELINE_PATH = SCRIPTS_DIR / "smoke-baseline.json"
SANDBOX = REPO_ROOT / rutas.SANDBOX
SMOKE_TIMEOUT = _env("VAULT_SMOKE_TIMEOUT")


# Excepciones declaradas, no ocultas: una tool que por diseño no termina no
# tiene invocación de smoke posible. Se nombran aquí con su motivo para que la
# exención sea auditable — omitirlas del barrido en silencio sería el mismo
# fallo que la norma persigue.
SIN_SMOKE = {
    "vault_token_service": "servicio HTTP: no retorna por diseño",
}

#: Lo que la copia del sandbox ignora. Los locks son de `file_lock` (se borran
#: en milisegundos) y los `.tmp.*` son de los escritores atómicos: un temporal
#: que aparece y se renombra mientras se copia aborta la copia (WinError 2 en
#: Windows, FileNotFoundError en Linux). Es el mismo motivo en los dos casos:
#: el sandbox lo puede estar escribiendo otro proceso mientras se copia.
IGNORADOS_AL_COPIAR = (".locks", ".tmp.*")

#: Intentos de copia por fichero antes de rendirse. La ventana en que un
#: fichero está bloqueado dura milisegundos (es el renombrado de un escritor
#: atómico), así que reintentar la resuelve; medir el fallo es de otra cosa.
REINTENTOS_DE_COPIA = 5


def _copiar_con_reintento(src, dst, **kwargs):
    """Copia un fichero reintentando si está bloqueado por otro proceso.

    En Windows, un fichero que otro proceso está reescribiendo da Permission
    denied al abrirlo: no es un defecto del fichero ni de la copia, es una
    ventana. Medido el 2026-11-04 en la CI del candidato (v41.26): el smoke
    copiaba el sandbox mientras otro worker de xdist regeneraba
    `15_Tests/index.md`, y la copia abortaba con `[Errno 13]`.
    """
    ultimo = None
    for intento in range(REINTENTOS_DE_COPIA):
        try:
            return shutil.copy2(src, dst, **kwargs)
        except PermissionError as exc:
            ultimo = exc
            if intento + 1 < REINTENTOS_DE_COPIA:
                time.sleep(0.05 * (intento + 1))
    raise ultimo


#: Categorías cuyo `fix_input` juzga el argv: `validation` (un valor fuera de
#: vocabulario, un argumento que falta) y `governance` (el contenido pasado
#: incumple una norma, p. ej. AP-11). `not_found` e `infrastructure` también
#: piden `fix_input` a veces, pero dependen del vault: `mi-api` no está dado de
#: alta en el sandbox y en el vault de quien copia el ejemplo sí.
_CATEGORIAS_DE_ENTRADA = ("validation", "governance")

#: Códigos de esas categorías que son el **veredicto** de la tool, no un
#: rechazo de su entrada. Declarados con su motivo, como `SIN_SMOKE`.
VEREDICTOS = {
    "VALIDATION_FAILED": "es el resultado de vault_validate sobre la nota: "
                         "la tool hizo su trabajo y encontró problemas",
}


def _rechazos_de_entrada() -> frozenset:
    """AP-42: los códigos con los que una tool rechaza el ejemplo que la documenta.

    Se derivan de `ERROR_CATALOG` y no se escriben a mano: un código nuevo de
    validación entra solo.
    """
    from vault_errors import ERROR_CATALOG

    return frozenset(
        codigo for codigo, d in ERROR_CATALOG.items()
        if d.get("category") in _CATEGORIAS_DE_ENTRADA
        and (d.get("recovery") or {}).get("action") == "fix_input"
        and codigo not in VEREDICTOS
    )


RECHAZOS_DE_ENTRADA = _rechazos_de_entrada()


def _argv_de_linea(script: str, linea: str) -> Optional[List[str]]:
    """Una línea `python …` del `example` como argv, o None si no se deja partir."""
    try:
        partes = shlex.split(linea, posix=False)
    except ValueError:  # silencio: default
        return None
    # `posix=False` conserva las comillas de los valores: hay que quitarlas
    # a mano, porque en POSIX el ejemplo con `\n` embebido se destroza.
    # Las simples también: es como se escribe un JSON en una shell, y hasta
    # 2026-10-08 le llegaban a la tool pegadas al valor.
    partes = [p[1:-1] if len(p) > 1 and p[0] == p[-1] and p[0] in "\"'" else p
              for p in partes]
    return _con_json(script, [sys.executable, str(SCRIPTS_DIR / script)] + partes[2:])


def _lineas_python(tool: str) -> Tuple[Optional[str], List[str]]:
    entrada = TOOLS_CATALOG.get(tool) or {}
    script = entrada.get("script")
    if not script or not (SCRIPTS_DIR / script).is_file():
        return None, []
    lineas = [linea.strip() for linea in (entrada.get("example") or "").splitlines()]
    return script, [linea for linea in lineas if linea.startswith("python ")]


def invocation(tool: str) -> Optional[List[str]]:
    """Primera línea del `example` del catálogo, como argv ejecutable."""
    script, lineas = _lineas_python(tool)
    if script is None:
        return None
    if lineas:
        return _argv_de_linea(script, lineas[0])
    return [sys.executable, str(SCRIPTS_DIR / script), "--help"]


def invocations(tool: str) -> List[List[str]]:
    """Cada línea `python …` del `example`, como argv, en el orden documentado.

    El smoke ejecuta la primera, que casi siempre es la de lectura (`--list`,
    `--check`, el dry-run). `vault_noop_audit --ejecutado` las ejecuta todas,
    porque la de escritura suele venir después y es la que AP-37 mide
    (2026-10-17). Una línea que no se deja partir no se lista: la primera ya
    la denuncia el smoke como AP-42.
    """
    script, lineas = _lineas_python(tool)
    if script is None:
        return []
    return [argv for argv in (_argv_de_linea(script, linea) for linea in lineas) if argv]


def _con_json(script: str, argv: List[str]) -> List[str]:
    """Una tool con `--json` habla en JSON solo si se lo piden.

    Su modo por defecto es texto para una persona, y eso es legítimo: lo que
    AP-42 mide es el contrato de máquina, que es el que consume el servidor MCP.
    El criterio es del catálogo, que es también quien se lo dice al servidor.
    """
    from vault_mcp_catalog import acepta_modo_json

    if "--json" not in argv and acepta_modo_json(script):
        return argv + ["--json"]
    return argv


def _arbol(raiz: Path) -> Dict[str, str]:
    """Hash de cada fichero del vault salvo lo que no es trabajo.

    Qué no cuenta como trabajo lo decide el kernel (`_NO_ES_TRABAJO`, los
    nombres de `vault.kernel.ledger.FICHEROS_AMBIENTALES`: la traza y el
    contador de la voz), no esta función (AP-57); `.locks/` son candados
    efímeros.
    """
    import hashlib

    from vault.kernel.ledger import _NO_ES_TRABAJO

    out: Dict[str, str] = {}
    for p in raiz.rglob("*"):
        if p.is_file() and ".locks" not in p.parts and p.name not in _NO_ES_TRABAJO:
            out[p.relative_to(raiz).as_posix()] = hashlib.sha256(p.read_bytes()).hexdigest()
    return out


def run_one(tool: str, arbol: bool = False, argv: Optional[List[str]] = None,
            preparar: Optional[Callable[[Path, Path], Optional[Path]]] = None,
            origen: Optional[Path] = None) -> Dict[str, Any]:
    """Ejecuta una tool contra una copia desechable del sandbox.

    Con `arbol`, el resultado trae `cambiadas`: las rutas del vault que la
    ejecución creó, cambió o borró. Es lo que `vault_noop_audit --ejecutado`
    contrasta con el envelope (AP-37 con el criterio del consumidor).

    El banco de AP-37 pasa además `argv` (otra línea del ejemplo), `origen`
    (un sandbox con el proyecto del ejemplo dado de alta) y `preparar`, que
    recibe la copia y su directorio desechable, crea lo que el ejemplo da por
    existente y devuelve el directorio desde el que se ejecuta, o None para
    `scripts/`. Lo que prepara queda antes de la foto del árbol: no cuenta
    como trabajo de la tool.
    """
    if tool in SIN_SMOKE:
        return {"tool": tool, "ok": True, "skipped": SIN_SMOKE[tool]}
    if argv is None:
        argv = invocation(tool)
    if argv is None:
        entrada = TOOLS_CATALOG.get(tool) or {}
        if entrada.get("runtime") == "node":
            # Implementada nativa en el servidor MCP. AP-42 mide el smoke de la
            # CLI Python; su equivalente aquí es que el .mjs la despache, y eso
            # lo comprueba test_source_hygiene, no este barrido.
            return {"tool": tool, "ok": True, "skipped": "runtime node (vault-mcp-server.mjs)"}
        if not entrada.get("script") or not (SCRIPTS_DIR / entrada["script"]).is_file():
            return {"tool": tool, "ok": True, "skipped": "sin script en el repo"}
        # El ejemplo existe pero no se deja convertir en argv (comillas sin
        # cerrar, típicamente). Es un fallo, no una exención: un ejemplo que no
        # se puede ejecutar tampoco lo puede copiar un usuario.
        return {"tool": tool, "ok": False, "problem": "el `example` no es una invocación válida",
                "detail": (entrada.get("example") or "").splitlines()[:1]}

    destino = Path(tempfile.mkdtemp(prefix="vault-smoke-"))
    vault = destino / "vault"
    origen = SANDBOX if origen is None else origen
    try:
        if origen.is_dir():
            # `.locks/` no se copia. Son directorios que `file_lock` crea y
            # bora en milisegundos: si otra cosa está escribiendo en el
            # sandbox mientras copiamos, `copytree` ve el lock al listar y ya
            # no está al abrirlo, y aborta con WinError 3. Copiar un candado
            # ajeno tampoco tendría sentido — el vault de destino es nuevo y
            # nadie lo tiene tomado.
            #
            # O1b (v41.17): y `.tmp.*` tampoco — los escritores atómicos
            # crean esos ficheros temporales y los renombran; copiar el
            # árbol entre los dos pasos aborta con WinError 2, veces que en
            # `-n auto` cayó no sobre la tool sino sobre el test que copia.
            #
            # Y el fichero DESTINO puede estar bloqueado en la ventana en que
            # otro proceso lo reescribe: en Windows eso es Permission denied
            # (medido el 2026-11-04 en la CI: `15_Tests/index.md`, reescrito
            # por otro worker de xdist mientras esta copia lo leía). La
            # ventana dura milisegundos, así que se reintenta.
            shutil.copytree(origen, vault,
                            ignore=shutil.ignore_patterns(*IGNORADOS_AL_COPIAR),
                            copy_function=_copiar_con_reintento)
        else:
            vault.mkdir(parents=True)
        cwd = (preparar(vault, destino) if preparar else None) or SCRIPTS_DIR
        antes = _arbol(vault) if arbol else {}
        env = dict(os.environ)
        env.update({
            "VAULT_ROOT": str(vault),
            "VAULT_AGENT": "vault-smoke",
            "PYTHONIOENCODING": "utf-8",
            "VAULT_VOICE": "0",  # el refuerzo AP-43 no es lo que se mide aquí
            # O1b (v41.17): el ejemplo de `vault_init --name X` escribe en la
            # casa (VAULT_MASTER), no en VAULT_ROOT — sin esta variable el
            # smoke de un ejemplo como el del propio `vault_init` creaba un
            # vault en `%USERPROFILE%\.vault-master` del usuario real:
            # medido 2026-10-21, el `mi-vault` de la casa nació aquí.
            "VAULT_MASTER": str(destino / ".casa"),
        })
        import vault_baseline

        try:
            # Meta-toolkit examples such as `--freeze` write the repository's
            # own baselines, which no disposable vault copy isolates: they are
            # restored so an audit run never changes tracked files.
            with vault_baseline.baselines_intactas(SCRIPTS_DIR):
                proc = subprocess.run(argv, capture_output=True, text=True, env=env,
                                      encoding="utf-8", errors="replace",
                                      timeout=SMOKE_TIMEOUT, cwd=str(cwd))
        except subprocess.TimeoutExpired:
            return {"tool": tool, "ok": False, "problem": "timeout",
                    "detail": f"no terminó en {SMOKE_TIMEOUT}s"}
        if arbol:
            despues = _arbol(vault)
            cambiadas = sorted(r for r in set(antes) | set(despues)
                               if antes.get(r) != despues.get(r))
    finally:
        shutil.rmtree(destino, ignore_errors=True)

    salida = (proc.stdout or "").strip()
    if not salida:
        cola = (proc.stderr or "").strip().splitlines()[-1:] or ["(sin stderr)"]
        return {"tool": tool, "ok": False, "problem": "sin salida",
                "detail": cola[0][:300], "exit_code": proc.returncode}
    # Las tools emiten unas el JSON compacto en una línea y otras con indent=2:
    # se intenta el bloque completo antes de caer a la última línea.
    datos = None
    for candidato in (salida, salida.splitlines()[-1]):
        try:
            datos = json.loads(candidato)
            break
        except ValueError:  # silencio: default
            continue
    if datos is None:
        return {"tool": tool, "ok": False, "problem": "la salida no es JSON",
                "detail": salida.splitlines()[-1][:300], "exit_code": proc.returncode}
    if not isinstance(datos, dict) or "ok" not in datos:
        return {"tool": tool, "ok": False, "problem": "JSON sin campo `ok`",
                "detail": str(sorted(datos)[:8]) if isinstance(datos, dict) else type(datos).__name__}
    codigo = datos.get("error_code")
    if datos["ok"] is False and codigo in RECHAZOS_DE_ENTRADA:
        # AP-42: la propia tool rechaza el ejemplo que la documenta.
        return {"tool": tool, "ok": False, "problem": "el ejemplo lo rechaza la propia tool",
                "error_code": codigo,
                "detail": str(datos.get("message") or datos.get("error") or "")[:300],
                "exit_code": proc.returncode}
    # Los campos devueltos viajan con el resultado para que `--contract` pueda
    # contrastarlos sin volver a ejecutar las 91 tools.
    resultado = {"tool": tool, "ok": True, "tool_ok": datos["ok"], "error_code": codigo,
                 "returned": sorted(datos), "exit_code": proc.returncode,
                 # El envelope completo viaja para que los consumidores del
                 # banco (AP-37, QA-R20-CI-01) puedan comprobar los valores de
                 # los indicadores de trabajo, no solo sus nombres.
                 "datos": datos}
    if arbol:
        resultado["cambiadas"] = cambiadas
    return resultado


def _contrato_de(tool: str) -> set:
    """`declared_returns` del tool-spec, o conjunto vacío si no hay contrato."""
    try:
        import vault_io

        ruta = Path(vault_io.resolve_tool_spec())
        entradas = json.loads(ruta.read_text(encoding="utf-8")).get("tools", {})
    except Exception:
        return set()
    return set((entradas.get(tool) or {}).get("declared_returns", []))


#: Campos que aparecen solo cuando la tool falla. Su ausencia en una ejecución
#: correcta no es un incumplimiento del contrato.
_SOLO_EN_ERROR = {"error", "error_code", "message", "traceback", "recovery",
                  "severity", "category", "hint"}


def contract_gap(resultado: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """¿El envelope real cubre algo de lo que su contrato promete? (AP-37)

    El smoke comprobaba que la salida fuese un JSON con `ok`, que es
    literalmente la señal que AP-37 declara insuficiente: `ok: true` sin
    indicador de trabajo. 41 de las 91 tools del catálogo no aparecen en ningún
    test, así que para ellas ese `ok` era **toda** la verificación que existía.

    No se exige el contrato entero: `declared_returns` es la unión sobre todos
    los modos de la tool, y el smoke ejecuta un solo ejemplo, así que faltar
    campos de otro modo es normal. Lo que no es normal es no devolver
    **ninguno** — eso significa que el contrato publicado no describe a esta
    tool por el camino que se acaba de ejecutar, que es AP-42 con el envelope
    en la mano.
    """
    tool = resultado["tool"]
    if resultado.get("skipped") or "returned" not in resultado:
        return None
    # El contrato promete los modos de ÉXITO; un envelope de error promete el
    # contrato de errores (`_SOLO_EN_ERROR`) y nada más. Exigirle campos del
    # contrato de éxito era medir dos veces el mismo rechazo: la corrida ya
    # sale como pérdida si la tool rechazó, y un `ok: false` estructuralmente
    # no puede cubrir `healthIndex` sin fabricar un número que no calculó
    # (AP-37: el indicador inventado es el fallo, no su ausencia).
    if resultado.get("tool_ok") is not True:
        return None
    declarados = _contrato_de(tool) - _SOLO_EN_ERROR
    if not declarados:
        return None
    devueltos = set(resultado["returned"])
    if declarados & devueltos:
        return None
    return {
        "tool": tool,
        "problem": "el envelope no cubre ningún campo de su contrato",
        "declared": sorted(declarados)[:10],
        "returned": sorted(devueltos)[:10],
    }


def load_baseline() -> List[str]:
    if not BASELINE_PATH.is_file():
        return []
    try:
        return list(json.loads(BASELINE_PATH.read_text(encoding="utf-8")).get("failing", []))
    except (OSError, ValueError):  # silencio: default
        return []


def smoke(tools: Optional[List[str]] = None) -> Dict[str, Any]:
    objetivo = tools or sorted(TOOLS_CATALOG)
    resultados = [run_one(t) for t in objetivo]
    fallos = [r for r in resultados if not r["ok"]]
    huecos = [g for g in (contract_gap(r) for r in resultados) if g]
    baseline = load_baseline()
    nuevos = sorted(r["tool"] for r in fallos if r["tool"] not in baseline)
    saldados = sorted(t for t in baseline if t not in {r["tool"] for r in fallos})
    return {
        # Los huecos de contrato son puerta dura, no baseline: medidos sobre las
        # 91 tools salieron dos, y los dos eran arreglables el mismo día
        # (`vault_sdd_init` mezclaba informe humano y envelope en stdout;
        # `vault_change_log` declaraba solo el campo del modo de escritura). Una
        # baseline aquí solo serviría para congelar deuda que no existe.
        "ok": not nuevos and not huecos,
        "tool": "vault_smoke",
        "action": "check",
        "checked": len(resultados),
        "passing": len(resultados) - len(fallos),
        "failing": len(fallos),
        "baseline": len(baseline),
        "new_offenders": nuevos,
        "resolved": saldados,
        "failures": sorted(fallos, key=lambda r: r["tool"]),
        "contract_gaps": sorted(huecos, key=lambda g: g["tool"]),
        "contract_gaps_total": len(huecos),
        "hint": "La baseline solo puede encoger: tras saldar deuda, vault_smoke --freeze.",
    }


def baseline_check() -> Dict[str, Any]:
    """AP-42 en superficie LIGERA (COST-a): lee y verifica, NO ejecuta tools.

    Es lo que el puerto de controles lanza como proceso (DEC-02). Debe dar los
    mismos hallazgos que la composicion pesada de `vault_norms` sin pagar el
    coste de ejecutar el catalogo entero (~149 s medidos en el camino ingenuo).

    Un hallazgo por cada entrada congelada en la baseline y por cada tool con
    `script` cuyo `example` no permite derivar invocacion. No ejecuta nada: la
    equivalencia con el camino pesado la fija `tests/test_puerto_controles.py`.
    """
    baseline = load_baseline()
    problemas: List[Dict[str, str]] = []
    for tool in baseline:
        problemas.append({
            "clave": f"smoke-baseline#{tool}",
            "detalle": (f"{tool} esta congelada como deuda: su ejemplo "
                        "documentado no emite un JSON con `ok`. La baseline "
                        "solo puede encoger."),
        })
    for tool in sorted(TOOLS_CATALOG):
        if tool in SIN_SMOKE:
            continue
        if invocation(tool) is None and (TOOLS_CATALOG[tool] or {}).get("script"):
            problemas.append({
                "clave": f"vault_mcp_catalog.TOOLS_CATALOG#{tool}",
                "detalle": (f"{tool} no tiene un `example` del que derivar "
                            "una invocacion."),
            })
    return {
        "ok": not problemas,
        "tool": "vault_smoke",
        "action": "baseline-check",
        "modo": "ligero",
        "ejecuta_tools": False,
        "tools": len(TOOLS_CATALOG),
        "baseline": len(baseline),
        "hallazgos": len(problemas),
        "problemas": problemas,
    }


def freeze() -> Dict[str, Any]:
    r = smoke()
    fallando = sorted(f["tool"] for f in r["failures"])
    previa = load_baseline()
    if len(fallando) > len(previa) and BASELINE_PATH.is_file():
        return {**emit_error("vault_smoke", "DEBT_WOULD_GROW",
                              f"la baseline no puede crecer: {len(previa)} -> {len(fallando)}; "
                              f"arregla {r['new_offenders']}"),
                "action": "freeze", "frozen": 0}
    vault_baseline.escribir(
        BASELINE_PATH, "failing", "AP-42",
        "Tools cuyo ejemplo documentado no emite un JSON con `ok`. "
        "Esta lista solo puede encoger.",
        fallando, extra={"norm": "AP-42"}, campo_descripcion="note",
    )
    return {"ok": True, "tool": "vault_smoke", "action": "freeze", "frozen": len(fallando),
            "path": str(BASELINE_PATH.relative_to(REPO_ROOT))}


def main() -> int:
    p = argparse.ArgumentParser(description="vault_smoke — AP-42: toda tool se ejecuta al menos una vez", allow_abbrev=False)
    p.add_argument("--check", action="store_true", help="Corre el smoke sobre el catálogo")
    p.add_argument("--strict", action="store_true", help="Exit 1 si la deuda creció")
    p.add_argument("--freeze", action="store_true", help="Recongela la baseline")
    p.add_argument("--tool", help="Ejecuta el smoke de una sola tool")
    p.add_argument("--baseline-check", action="store_true",
                   help="AP-42 en superficie ligera: lee y verifica, no ejecuta tools")
    args = p.parse_args()

    if args.baseline_check:
        r = baseline_check()
        print(json.dumps(r, ensure_ascii=False, indent=2))
        return 0 if r["ok"] else 1

    if args.freeze:
        r = freeze()
    elif args.tool:
        r = smoke([args.tool])
    else:
        r = smoke()
    print(json.dumps(r, ensure_ascii=False, indent=2))
    return 1 if (args.strict and not r["ok"]) else 0


if __name__ == "__main__":
    sys.exit(wrap_main(main, "vault_smoke", timeout=3600))
