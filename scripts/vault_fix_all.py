#!/usr/bin/env python3
"""vault_fix_all — regenera todos los artefactos derivados en el orden correcto.

## Por qué existe (v40.34)

Los registros canónicos del repo viven en Python; los documentos y JSON que se
derivan de ellos se regeneran con comandos sueltos. Hasta ahora cada uno se
ejecutaba a mano, y el orden importaba: `vault_arch --sync-env` depende de
`vault_entorno`, `vault_blueprint --blueprint` lee las baselines que
`--freeze-fields` acaba de escribir, y `vault_doc_counts --fix` cuenta los
tools del catálogo que `--sync` regenera. Un paso en orden equivocado deja el
repo con derivados stale y una puerta en rojo que no se explica sola.

Esto es infraestructura de mantenimiento, no una puerta más: no mide nada, solo
orquesta. No cambia ninguna regla del vault; cierra el loop de drift que hacía
que los derivados quedaran atrás tras cada cambio.

## El orden (y por qué)

El orden es el de `PASOS` y se lee ahí; aquí van las dependencias que lo
fijan, por nombre y no por número —el «1-7» que este docstring llevó hasta
v41.25 caducó en cuanto entraron `esquemas`, `metricas` y `caras_de_norma`
(AP-47):

- `tools_catalog` va primero: todo lo que cuenta tools o grupos después lee
  `tools-catalog.json`.
- `field_compat` congela la baseline de campos que `blueprint` publica.
- `arquitectura` y `blueprint` regeneran sus planos desde los registros.
- `doc_counts` reescribe las cifras desde los valores vivos, incluidos los
  que los pasos anteriores acaban de escribir.
- `caras_de_norma` va al final: apunta a funciones que el resto ya dejó en
  su sitio.

## Solo lo que cambió (`--staged`, v41.26)

El pre-commit corría los diez pasos en cada commit: unos 32 s medidos el
2026-10-31, más una segunda corrida `--dry-run` que no servía para nada. Y de
los últimos 297 commits, 126 no tocaban código y 45 solo tocaban tests. Cada
paso declara sus `insumos` —prefijos de ruta del repo— y con `--staged` se
omite el que no tiene ninguno en el staging. `None` es «siempre»: lo llevan
los pasos cuyos insumos son el repo entero (`blueprint`, `doc_counts`).

Lo que un paso escribe (`salidas`) cuenta como cambiado para los siguientes,
así que la cadena se propaga sola. Omitir no es certificar: las puertas de
nivel `rapida` del carril `dev` comprueban cada derivado, y un insumo que
falte aquí se ve allí en rojo, no en silencio. Sin git, `--staged` corre todo
y lo dice.

## Uso

    python vault_fix_all.py            # regenera todo
    python vault_fix_all.py --dry-run  # muestra el plan sin ejecutar
    python vault_fix_all.py --step N   # ejecuta solo el paso N de PASOS
    python vault_fix_all.py --staged   # solo los pasos con insumos en el staging

Devuelve un envelope con el resultado de cada paso: `ok` si todos terminaron con
exit 0. Un paso que falla no detiene los siguientes: el reporte lista cuáles
fallaron para que se vean todos de una vez.
"""

from __future__ import annotations

import argparse
from graphlib import CycleError, TopologicalSorter
import json
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
from vault_errors import emit_error
from vault_subproceso import ejecutar

from vault.kernel import procesos_git, rutas
from vault.kernel.ciclo_ejecucion import GestorDispose  # AP-82 / AP-83

REPO_ROOT = Path(__file__).resolve().parent.parent


def _carpeta(nombre: str) -> str:
    """El prefijo `scripts/` de un directorio del layout, pedido a su dueño."""
    return rutas.cita_repo(nombre, "")


#: Cada paso es (nombre, [argv]). La lista de argv se une al intérprete actual
#: y al script que lo ejecuta: `[sys.executable, str(SCRIPTS_DIR / script), *args]`.
#: `insumos` son los prefijos de ruta que, si cambian, obligan a correrlo
#: (`None`: siempre); `salidas`, lo que escribe, que cuenta como cambiado para
#: los pasos que vienen detrás.
PASOS: List[Dict[str, Any]] = [
    {
        "nombre": "tools_catalog",
        "insumos": (_carpeta(rutas.SCRIPTS), _carpeta(rutas.VAULT),
                    _carpeta(rutas.CLI), _carpeta(rutas.MCP),
                    _carpeta(rutas.VAULT_TOOLKIT)),
        "salidas": (rutas.cita_repo(rutas.MCP, "nodejs/tools-catalog.json"),
                    rutas.cita_repo(rutas.VAULT, "meta_toolkit/tools-catalog.json")),
        "script": "vault_mcp_catalog.py",
        "args": ["--sync"],
        "por_que": "regenera tools-catalog.json desde el catálogo Python",
    },
    {
        # v41.26: los adaptadores de `vault_toolkit/operations/` son derivados
        # de la metadata canónica y el fixer no los regeneraba, así que una
        # tool nueva podía quedar sin su adaptador hasta que la suite lo
        # dijera. Va detrás de tools_catalog porque lee el catálogo.
        "nombre": "operations",
        "insumos": (_carpeta(rutas.SCRIPTS), _carpeta(rutas.VAULT_TOOLKIT),
                    _carpeta(rutas.VAULT) + "meta_toolkit/"),
        "salidas": (_carpeta(rutas.VAULT_TOOLKIT),),
        "script": "vault_distribution_sync.py",
        "args": [],
        "por_que": "materializa los adaptadores de vault_toolkit/operations/ "
                   "desde los registros canónicos (y retira los obsoletos)",
    },
    {
        "nombre": "env_table",
        "insumos": (_carpeta(rutas.SCRIPTS), _carpeta(rutas.VAULT), _carpeta(rutas.MCP)),
        "salidas": (rutas.cita_repo(rutas.MCP, "nodejs/env-table.json"),),
        "script": "vault_arch.py",
        "args": ["--sync-env"],
        "por_que": "regenera env-table.json desde vault_entorno",
    },
    {
        "nombre": "field_compat",
        "insumos": (_carpeta(rutas.SCRIPTS), _carpeta(rutas.VAULT), rutas.cita_repo(rutas.SANDBOX, "00_System/")),
        "salidas": (rutas.cita_repo(rutas.SCRIPTS, "field-compat-baseline.json"),),
        "script": "vault_spec_catalog_check.py",
        "args": ["--freeze-fields"],
        "por_que": "congela los campos estables del tool-spec en la baseline",
    },
    {
        "nombre": "esquemas",
        "insumos": (_carpeta(rutas.SCRIPTS), _carpeta(rutas.VAULT), _carpeta(rutas.SCHEMAS)),
        "salidas": (_carpeta(rutas.SCHEMAS),),
        "script": "vault_esquema.py",
        "args": ["--sync"],
        "por_que": "regenera schemas/ desde vault_contrato_nota",
    },
    {
        "nombre": "metricas",
        "insumos": (_carpeta(rutas.SCRIPTS), _carpeta(rutas.VAULT), rutas.cita_repo(rutas.DOCS, "METRICAS.md")),
        "salidas": (rutas.cita_repo(rutas.DOCS, "METRICAS.md"),),
        "script": "vault_metricas.py",
        "args": ["--doc"],
        "por_que": "regenera docs/METRICAS.md desde el registro y el histórico",
    },
    {
        "nombre": "arquitectura",
        "insumos": (_carpeta(rutas.SCRIPTS), _carpeta(rutas.VAULT),
                    _carpeta(rutas.CLI), _carpeta(rutas.MCP),
                    _carpeta(rutas.VAULT_TOOLKIT),
                    rutas.cita_repo(rutas.DOCS, "ARQUITECTURA.md")),
        "salidas": (rutas.cita_repo(rutas.DOCS, "ARQUITECTURA.md"),),
        "script": "vault_arch.py",
        "args": ["--blueprint"],
        "por_que": "regenera docs/ARQUITECTURA.md desde CONTEXTS",
    },
    {
        "nombre": "servicio",
        "insumos": (_carpeta(rutas.SCRIPTS), _carpeta(rutas.VAULT),
                    _carpeta(rutas.NORMAS),
                    rutas.cita_repo(rutas.DOCS, "GOBIERNO.md")),
        "salidas": (rutas.cita_repo(rutas.DOCS, "GOBIERNO.md"),),
        "script": "vault_servicio.py",
        "args": ["--doc"],
        "por_que": "regenera docs/GOBIERNO.md desde los registros de capacidades, naturalezas y normas",
    },
    {
        # DISP-5 (auditoría 2026-12-03): `docs/PUERTAS.md`, `docs/CARRILES.md`
        # y el bloque de puertas de `AGENTS.md` son derivados de
        # `vault_gate.PUERTAS`, pero ningún paso los regeneraba: el pre-commit
        # no los ponía al día y CLAUDE.md decía que sí.
        "nombre": "puertas",
        "insumos": (_carpeta(rutas.SCRIPTS), "AGENTS.md",
                    rutas.cita_repo(rutas.DOCS, "PUERTAS.md"),
                    rutas.cita_repo(rutas.DOCS, "CARRILES.md")),
        "salidas": ("AGENTS.md", rutas.cita_repo(rutas.DOCS, "PUERTAS.md"),
                    rutas.cita_repo(rutas.DOCS, "CARRILES.md")),
        "script": "vault_gate.py",
        "args": ["--fix-doc"],
        "por_que": "regenera docs/PUERTAS.md, docs/CARRILES.md y el checklist de AGENTS.md desde vault_gate",
    },
    {
        # DISP-5: `docs/ENTORNO.md` es la proyección del registro de entorno
        # (`vault/kernel/entorno.py`) y tampoco tenía paso.
        "nombre": "entorno",
        "insumos": (_carpeta(rutas.VAULT), _carpeta(rutas.SCRIPTS),
                    rutas.cita_repo(rutas.DOCS, "ENTORNO.md")),
        "salidas": (rutas.cita_repo(rutas.DOCS, "ENTORNO.md"),),
        "script": "vault_entorno.py",
        "args": ["--doc"],
        "por_que": "regenera docs/ENTORNO.md desde el registro de variables de entorno",
    },
    {
        "nombre": "blueprint",
        "insumos": None,
        "salidas": (rutas.cita_repo(rutas.DOCS, "BLUEPRINT.md"),),
        "script": "vault_blueprint.py",
        "args": ["--blueprint"],
        "por_que": "regenera docs/BLUEPRINT.md desde los registros",
    },
    {
        "nombre": "doc_counts",
        "insumos": None,
        "salidas": (),
        "script": "vault_doc_counts.py",
        "args": ["--fix"],
        "por_que": "reescribe las cifras de la documentación desde los valores vivos",
    },
    {
        "nombre": "doc_sync",
        "insumos": (_carpeta(rutas.SCRIPTS),),
        "salidas": (rutas.cita_repo(rutas.SCRIPTS, "README.md"),),
        "script": "vault_doc_sync.py",
        "args": ["--fix"],
        "por_que": "regenera la tabla de índice de scripts/README.md",
    },
    {
        # FLAG-004 (2026-12-02): `docs/sdd/` es derivado del registro y no
        # tenía paso, así que el pre-commit lo dejaba atrás. `--sync` reescribe
        # solo los documentos con desfase de contenido. `None`: lee el
        # registro entero (como `blueprint`) y la comparación cuesta ~1 s.
        "nombre": "sdd",
        "insumos": None,
        "salidas": (rutas.cita_repo(rutas.DOCS, "sdd/"),),
        "script": "vault_sdd_init.py",
        "args": ["--sync", "--vault-root", "."],
        "por_que": "regenera los documentos de docs/sdd/ que difieren de su generador",
    },
    {
        # v41.21. `guard.py` y `heal.py` de cada paquete de norma son
        # derivados: apuntan a las funciones que nombran la norma en su
        # cuerpo. Su dueño es el motor de normas, y hasta aquí el fixer no lo
        # llamaba — así que cambiar una tool que nombra su norma dejaba la
        # cara desfasada hasta que la suite lo decía (medido el 2026-10-23
        # con `--contrato` en vault_procesos_git: cinco tests en rojo por un
        # artefacto que el fixer decía cerrar).
        "nombre": "caras_de_norma",
        "insumos": (_carpeta(rutas.SCRIPTS), _carpeta(rutas.VAULT), _carpeta(rutas.CLI), _carpeta(rutas.NORMAS)),
        "salidas": (_carpeta(rutas.NORMAS),),
        "modulo": "vault_norms_engine",
        "funcion": "escribir_caras_derivadas",
        "por_que": "regenera normas/*/guard.py y heal.py desde las funciones que "
                   "nombran cada norma (regla 3: doc derivada)",
    },
]


#: Grafo acíclico dirigido (DAG, SPEC-05 Etapa 2 P3) de dependencias entre pasos
#: de `PASOS`. Validado con `graphlib.TopologicalSorter` (stdlib) para detectar
#: ciclos y garantizar que todo paso corre después de los artefactos que consume.
DEPENDENCIAS_PASOS: Dict[str, Tuple[str, ...]] = {
    "tools_catalog": (),
    "operations": ("tools_catalog",),
    "env_table": (),
    "field_compat": ("tools_catalog",),
    "esquemas": (),
    "metricas": (),
    "arquitectura": ("tools_catalog", "env_table"),
    "servicio": ("tools_catalog",),
    "puertas": (),
    "entorno": (),
    "blueprint": ("tools_catalog", "field_compat", "arquitectura", "servicio"),
    "doc_counts": ("tools_catalog", "operations", "arquitectura", "servicio", "blueprint",
                   "puertas", "entorno"),
    "doc_sync": ("tools_catalog",),
    "sdd": ("tools_catalog", "metricas", "blueprint", "doc_counts"),
    "caras_de_norma": ("tools_catalog", "blueprint", "doc_counts", "doc_sync"),
}


def orden_topologico_pasos() -> List[Dict[str, Any]]:
    """Valida el DAG `DEPENDENCIAS_PASOS` y devuelve `PASOS` en orden topológico determinista."""
    import heapq

    por_nombre = {p["nombre"]: p for p in PASOS}
    ts: TopologicalSorter[str] = TopologicalSorter()
    for p in PASOS:
        nombre = p["nombre"]
        deps = DEPENDENCIAS_PASOS.get(nombre, ())
        ts.add(nombre, *deps)
    # Comprueba aciclicidad real; un min-heap por `orden_canonico` libera siempre
    # el paso de menor índice disponible, preservando el orden canónico de PASOS
    # cuando no hay dependencia que lo contradiga.
    ts.prepare()
    orden_canonico = {p["nombre"]: idx for idx, p in enumerate(PASOS)}
    resueltos: List[Dict[str, Any]] = []
    cola: List[Tuple[int, str]] = []
    for n in ts.get_ready():
        heapq.heappush(cola, (orden_canonico.get(n, 999), n))
    while cola:
        _, nombre = heapq.heappop(cola)
        resueltos.append(por_nombre[nombre])
        ts.done(nombre)
        for n in ts.get_ready():
            heapq.heappush(cola, (orden_canonico.get(n, 999), n))
    return resueltos


def _ejecutar_paso(paso: Dict[str, Any], paso_n: int) -> Dict[str, Any]:
    if paso.get("modulo"):
        # Un paso sin CLI: el dueño del artefacto expone una función, no un
        # script. El intérprete imprime su envelope para que el fixer lo
        # registre igual que los demás — un paso que no publica lo que hizo
        # es indistinguible de uno que no corrió (AP-37).
        cmd = [sys.executable, "-c",
               "import json,sys;"
               f"sys.path.insert(0, r'{REPO_ROOT / 'scripts'}');"
               f"import {paso['modulo']} as m;"
               f"print(json.dumps(m.{paso['funcion']}(), ensure_ascii=False))"]
    else:
        cmd = [sys.executable, str(REPO_ROOT / "scripts" / paso["script"]), *paso["args"]]
    try:
        r = ejecutar(
            cmd, cwd=str(REPO_ROOT),
            capture_output=True, timeout=180,
        )
    except (OSError, subprocess.TimeoutExpired) as e:
        # Flow QA 2026-11-17 (QA-FL-12): both were SERVICE_UNAVAILABLE, whose
        # recovery starts the token counter, and `subprocess.run` raises
        # `TimeoutExpired`, not `TimeoutError`, so a slow step crashed the fixer.
        destino = paso.get("script") or paso.get("modulo")
        if isinstance(e, subprocess.TimeoutExpired):
            error = emit_error("vault_fix_all", "TOOL_TIMEOUT",
                               f"{destino} excedió {e.timeout:g} s y se dejó de esperar")
        else:
            error = emit_error(
                "vault_fix_all", "TOOL_EXECUTION_FAILED",
                f"no se pudo ejecutar {destino}: {e}",
                pista=f"Comprobar que el intérprete de Python y {destino} existen en "
                      "este checkout, y repetir con --step para ese paso.")
        return {
            **error,
            "paso": paso_n,
            "nombre": paso["nombre"],
            "por_que": paso["por_que"],
        }
    ok = r.returncode == 0
    salida = r.stdout.strip()
    detalle = None
    if salida:
        try:
            detalle = json.loads(salida)
        except ValueError:
            # No es JSON: se conserva como texto. Se limpia el carácter de
            # reemplazo UTF-8 (`\ufffd`) para que el envelope imprima en
            # consolas cp1252 (Windows) sin reventar.
            detalle = salida.replace("\ufffd", "?").replace("\u00a0", " ")[:300]
    return {
        "paso": paso_n,
        "nombre": paso["nombre"],
        "ok": ok,
        "por_que": paso["por_que"],
        "exit_code": r.returncode,
        "detalle": detalle,
    }


def ficheros_en_staging() -> Optional[List[str]]:
    """Lo que el commit en curso lleva, o `None` si git no lo dice."""
    try:
        r = procesos_git.ejecutar_git(
            REPO_ROOT, ["diff", "--cached", "--name-only", "-z"],
            capture_output=True, timeout=30,
        )
    except (OSError, subprocess.SubprocessError, procesos_git.GitProhibido):  # silencio: default
        return None
    if r.returncode != 0:
        return None
    return [f for f in r.stdout.split("\0") if f]


def _toca(cambiados: Set[str], prefijos: Tuple[str, ...]) -> bool:
    return any(f.startswith(p) for f in cambiados for p in prefijos)


def _seleccionar(pasos: List[Tuple[int, Dict[str, Any]]],
                 cambiados: Optional[List[str]]):
    """Parte `pasos` en los que corren y los omitidos, sin ejecutar nada.

    Lo que escribe un paso que corre cuenta como cambiado para los siguientes,
    así que la selección es la misma con y sin `--dry-run`: el plan publica lo
    que la corrida haría, no una lista distinta.
    """
    if cambiados is None:
        return pasos, []
    vistos = set(cambiados)
    corren: List[Tuple[int, Dict[str, Any]]] = []
    omitidos: List[Dict[str, Any]] = []
    for n, p in pasos:
        if p["insumos"] is not None and not _toca(vistos, p["insumos"]):
            omitidos.append({"paso": n, "nombre": p["nombre"],
                             "why": "ninguno de sus insumos está en el cambio"})
            continue
        corren.append((n, p))
        vistos.update(p["salidas"])
    return corren, omitidos


def fix_all(dry_run: bool = False, solo_paso: int | None = None,
            cambiados: Optional[List[str]] = None) -> Dict[str, Any]:
    """Ejecuta los pasos en orden y devuelve un envelope con el resultado.

    Con `cambiados` (rutas relativas al repo, con `/`) se omite cada paso
    cuyos insumos no aparecen ahí; sin él, corren todos.
    """
    pasos_ordenados = orden_topologico_pasos()
    pasos_a_correr = list(enumerate(pasos_ordenados, start=1))
    if solo_paso is not None:
        pasos_a_correr = [(n, p) for n, p in pasos_a_correr if n == solo_paso]
    pasos_a_correr, omitidos = _seleccionar(pasos_a_correr, cambiados)

    if dry_run:
        return {
            "ok": True,
            "tool": "vault_fix_all",
            "dry_run": True,
            "written": 0,
            "plan": [
                {"paso": n, "nombre": p["nombre"],
                 # Un paso es un script con args o un módulo con función: el
                 # plan publica lo que hay, no lo que el primero de los dos
                 # tenía (v41.21).
                 **({"script": p["script"], "args": p["args"]}
                    if p.get("script") else
                    {"modulo": p["modulo"], "funcion": p["funcion"]})}
                for n, p in pasos_a_correr
            ],
            "omitted": omitidos,
        }

    # AP-82 / AP-83: ejecución bajo ámbito Dispose/RAII con registro real de
    # liberación de estado y orden topológico DAG validado.
    estado_corrida = {"activa": True, "pasos_completados": 0}
    with GestorDispose() as gestor:
        gestor.register("cierre_corrida_fix_all", lambda: estado_corrida.__setitem__("activa", False))
        resultados = []
        for n, p in pasos_a_correr:
            res_paso = _ejecutar_paso(p, n)
            resultados.append(res_paso)
            estado_corrida["pasos_completados"] += 1
    fallidos = [r for r in resultados if not r["ok"]]
    return {
        "ok": not fallidos,
        "tool": "vault_fix_all",
        "omitted": omitidos,
        "written": len(resultados) - len(fallidos),
        "steps_total": len(resultados),
        "steps_ok": len(resultados) - len(fallidos),
        "steps_failed": len(fallidos),
        "results": resultados,
        "failed": [{"paso": r["paso"], "nombre": r["nombre"]} for r in fallidos],
    }


def main() -> int:
    ap = argparse.ArgumentParser(
        description="vault_fix_all — regenera todos los artefactos derivados del registro"
    , allow_abbrev=False)
    ap.add_argument("--dry-run", action="store_true", help="muestra el plan sin ejecutar")
    ap.add_argument("--step", type=int, metavar="N",
                    help=f"ejecuta solo el paso N de PASOS (1-{len(PASOS)})")
    ap.add_argument("--staged", action="store_true",
                    help="omite los pasos sin insumos en el staging (lo usa el pre-commit); "
                         "sin git, corre todos y lo dice")
    args = ap.parse_args()

    cambiados = ficheros_en_staging() if args.staged else None
    result = fix_all(dry_run=args.dry_run, solo_paso=args.step, cambiados=cambiados)
    if args.staged:
        result["staged"] = cambiados is not None
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
