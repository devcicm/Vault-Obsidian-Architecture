#!/usr/bin/env python3
"""
Vault MCP Catalog — Catálogo canónico de tools del vault.

Contiene la definición de todas las tools (cuántas, `len(TOOLS_CATALOG)`) con sus:
- Propósito
- Parámetros
- Validadores
- Guards
- Efectos secundarios
- Ejemplos
- Tools relacionadas

Este catálogo es la fuente de verdad para el orquestador MCP.
"""

import argparse
import json
import re
import sys
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional

import vault_grafo_import
from vault_version import CURRENT_VERSION
from vault_registry import runtime_seed_projection
from vault.kernel import rutas

#: Raíz del repo — el guard de `js_native_tools` cruza a `mcp/nodejs/`.
REPO_ROOT = Path(__file__).resolve().parent.parent

# --- Catalogo: el dato vive en su hoja del nucleo (2026-12-04) -------------
# El motor y la CLI se quedan aqui; el catalogo se mudo a
# `vault/kernel/tools_catalog.py` porque dos contextos entraban por esta
# tool solo para leer una tabla constante. Se reexporta para no romper a
# quien ya importaba `vault_mcp_catalog.TOOLS_CATALOG` (no-derogacion).
from vault_tools_catalog import (  # noqa: E402
    BASELINE_DE_CLONES,
    GROUPS,
    NATIVE_JS_TOOLS,
    SERVICIOS_DE_PROCESO_LARGO,
    TOOLS_CATALOG,
    VALIDATORS,
)


def _product_catalog_path() -> Path:
    """Ruta física de la proyección empaquetada del catálogo canónico.

    ``REPO_ROOT`` es deliberadamente sustituible en pruebas de la frontera
    JS-native: representa el árbol que se quiere inspeccionar para el `.mjs`.
    La proyección de producto, en cambio, pertenece a esta fuente canónica y
    no debe desaparecer cuando el fixture hace ese árbol hostil.
    """
    return Path(__file__).resolve().parent.parent / "vault" / "meta_toolkit" / "tools-catalog.json"


def _runtime_seed_path() -> Path:
    """Ruta de la semilla que `vault init` lee desde el paquete instalado."""
    return Path(__file__).resolve().parent.parent / "vault" / "ciclo_de_vida" / "runtime-seed.json"


def _runtime_seed_text() -> str:
    """La semilla tal como debe estar, derivada de `vault_registry`.

    Es la otra proyección empaquetada que lleva la versión. En v40.35 el bump
    la dejó en v40.34 porque nadie la escribía ni la comparaba: `vault init`
    sellaba runtimes que `vault doctor` rechazaba como STANDARD_INCOMPATIBLE,
    y solo un test de la suite lo veía. Ahora viaja con el catálogo: `--sync`
    la escribe y `--check`, que es puerta, falla si envejece.
    """
    return json.dumps(runtime_seed_projection(), indent=2, ensure_ascii=False) + "\n"



def get_tool(name: str) -> Optional[Dict[str, Any]]:
    """Retorna la definición de una tool por nombre."""
    return TOOLS_CATALOG.get(name)


@lru_cache(maxsize=1)
def distribution_metadata():
    """Proyección de distribución de los registros canónicos.

    El catálogo ya es el puerto que consume la CLI. Exponer aquí esta lectura
    evita que el adaptador de transporte abra un segundo cruce hacia el registro
    de naturalezas; la lógica de clasificación sigue viviendo en el módulo
    estable ``vault.meta_toolkit.distribucion``.
    """
    from vault.meta_toolkit.distribucion import derivar_distribucion
    from vault.meta_toolkit.naturalezas import NATURALEZAS

    return derivar_distribucion(TOOLS_CATALOG, NATURALEZAS)


def get_group_tools(group: str) -> List[Dict[str, Any]]:
    """Retorna todas las tools de un grupo."""
    tool_names = GROUPS.get(group, [])
    return [TOOLS_CATALOG.get(name) for name in tool_names if name in TOOLS_CATALOG]


def get_all_groups() -> List[str]:
    """Retorna lista de todos los grupos."""
    return list(GROUPS.keys())


def find_tools_by_purpose(query: str) -> List[Dict[str, Any]]:
    """Busca tools por propósito o palabra clave."""
    query = query.lower()
    results = []
    for name, tool in TOOLS_CATALOG.items():
        if query in tool["purpose"].lower() or query in name.lower():
            results.append(tool)
    return results


def get_related_tools(name: str) -> List[Dict[str, Any]]:
    """Retorna tools relacionadas."""
    tool = TOOLS_CATALOG.get(name)
    if not tool:
        return []
    related_names = tool.get("related", [])
    return [TOOLS_CATALOG.get(n) for n in related_names if n in TOOLS_CATALOG]


# ── Conciliación con argparse (AP-40) ────────────────────────────────────────
#
# El contrato de argumentos de una tool no lo decide el catálogo: lo decide su
# `argparse`. El servidor MCP compone `--<param>` literalmente, así que un param
# que la CLI no declara produce `unrecognized arguments` — la tool aparece en
# `tools/list`, se puede invocar, y falla siempre.
#
# Medido antes de este cambio: **43 de las 86 tools** publicaban al menos un
# param inexistente (`vault_impact` ofrecía `path`/`depth` cuando la CLI tiene
# `--changed`/`--max-hops`; `vault_test_save` ofrecía `name`/`type`/`coverage`
# cuando pide `--title`/`--test_type`). La mitad de la superficie MCP era
# inaccesible y ningún guard lo veía, porque el `--check` solo comparaba el JSON
# contra el Python: dos copias de la misma equivocación coinciden perfectamente.
#
# Por eso los params se derivan del script y la descripción escrita a mano se
# conserva cuando el nombre coincide: el catálogo aporta la prosa, argparse
# aporta la verdad.


@lru_cache(maxsize=None)
def posicionales_obligatorios(script: str) -> List[str]:
    """Posicionales sin `nargs="?"` de un script.

    Un posicional **no se puede publicar** en el `inputSchema`: MCP invoca con
    flags. Así que un posicional obligatorio no es un detalle de estilo — es
    una entrada que ningún consumidor MCP puede rellenar, y la tool queda
    inalcanzable. `check_params` solo miraba `publicado ⊆ argparse`, que es la
    dirección que no ve este caso: no sobraba nada, faltaba todo.
    """
    import ast

    ruta = Path(__file__).resolve().parent / script
    if not script or not ruta.is_file():
        return []
    try:
        arbol = ast.parse(ruta.read_text(encoding="utf-8"))
    except (OSError, SyntaxError):  # silencio: default
        return []

    fuera: List[str] = []
    for nodo in ast.walk(arbol):
        if not (isinstance(nodo, ast.Call) and getattr(nodo.func, "attr", "") == "add_argument"):
            continue
        nombres = [a.value for a in nodo.args
                   if isinstance(a, ast.Constant) and isinstance(a.value, str)]
        if not nombres or nombres[0].startswith("-"):
            continue
        kw = {k.arg: k.value for k in nodo.keywords}
        nargs = kw.get("nargs")
        if isinstance(nargs, ast.Constant) and nargs.value in ("?", "*"):
            continue
        fuera.append(nombres[0])
    return sorted(set(fuera))


#: Conversor de argparse → tipo JSON Schema. Uno que no está aquí (`str`, una
#: función propia como `proyecto_registrado`) se publica como `string`, que es
#: lo que argparse recibe antes de convertirlo.
_TIPO_DE_CONVERSOR = {"int": "integer", "float": "number", "json.loads": "object"}


#: Obligatorios que argparse no conoce porque los exige la función: la CLI
#: acepta la llamada y es el código quien la rechaza. Cada alternativa es un
#: conjunto de params que, juntos, bastan. `test_mcp_requisitos_alternativos`
#: ejecuta la CLI sin ninguna alternativa y comprueba que la rechaza: una
#: entrada que la CLI no exige no puede quedarse aquí.
REQUISITOS_EN_CODIGO: Dict[str, List[List[str]]] = {
    # Sin `content`: reescribir solo el frontmatter de una nota existente
    # conserva su cuerpo (CRUD-4); la CLI lo admite y el MCP no debe negarlo.
    "vault_write": [["title"], ["scan-path"]],
    "vault_knowledge_save": [["title", "content"], ["scan-path"]],
}


def grupos_obligatorios(script: str) -> List[List[List[str]]]:
    """Grupos `add_mutually_exclusive_group(required=True)` de un script.

    Hasta v40.35 el esquema no los publicaba: `vault_preferences`,
    `vault_project`, `vault_undo`… salían sin un solo obligatorio y la llamada
    vacía llegaba a argparse. Cada grupo es una restricción cuyas alternativas
    son sus flags, uno a uno.
    """
    import ast

    ruta = Path(__file__).resolve().parent / script
    if not script or not ruta.is_file():
        return []
    arbol = ast.parse(ruta.read_text(encoding="utf-8"))
    grupos: Dict[str, List[List[str]]] = {}
    for nodo in ast.walk(arbol):
        if (isinstance(nodo, ast.Assign) and isinstance(nodo.value, ast.Call)
                and getattr(nodo.value.func, "attr", "") == "add_mutually_exclusive_group"
                and any(k.arg == "required" and isinstance(k.value, ast.Constant)
                        and k.value.value is True for k in nodo.value.keywords)):
            for destino in nodo.targets:
                if isinstance(destino, ast.Name):
                    grupos[destino.id] = []
    for nodo in ast.walk(arbol):
        if not (isinstance(nodo, ast.Call) and getattr(nodo.func, "attr", "") == "add_argument"
                and isinstance(nodo.func.value, ast.Name) and nodo.func.value.id in grupos):
            continue
        largos = [a.value for a in nodo.args
                  if isinstance(a, ast.Constant) and isinstance(a.value, str) and a.value.startswith("--")]
        if largos:
            grupos[nodo.func.value.id].append([largos[0][2:]])
    return [alternativas for alternativas in grupos.values() if alternativas]


def alternativas_obligatorias(py_tool: Dict[str, Any]) -> List[List[List[str]]]:
    """Restricciones «al menos una de estas alternativas» de una tool.

    No van como `anyOf` dentro del `inputSchema`: la API de Claude rechaza un
    esquema de entrada con `anyOf`/`oneOf`/`allOf` en el nivel superior, así que
    publicarlo ahí dejaría la tool inservible para el cliente más común. Viajan
    como `requires_one_of` junto al esquema, el servidor las hace cumplir antes
    de lanzar el proceso, y la descripción de cada param las anuncia.
    """
    restricciones = grupos_obligatorios(py_tool.get("script") or "")
    codigo = REQUISITOS_EN_CODIGO.get(py_tool.get("name", ""))
    if codigo:
        restricciones.append(codigo)
    return restricciones


def _elecciones_del_modulo(script: str, expresion: Any) -> List[str]:
    """Valores de un `choices=` que no es una lista literal (AP-44).

    Hasta v40.35 solo se publicaban los `choices=[...]` escritos en la llamada:
    35 de 50 eran un nombre —`CATEGORIES`, `list(TYPE_FOLDERS.keys())`,
    `_opciones("severidad")`— y salían al esquema MCP sin `enum`, así que un
    cliente que validaba contra el esquema aceptaba cualquier cadena y se
    enteraba por el exit 2 de argparse. Los valores se leen con el criterio del
    consumidor: la misma expresión, evaluada en el módulo que se la da a
    argparse. Sin `except`: un script que no se importa es un fallo de la
    sincronización, no un enum vacío que la haga pasar en verde.
    """
    return [str(v) for v in _evaluar_en_el_modulo(script, expresion)]


def _evaluar_en_el_modulo(script: str, expresion: Any) -> Any:
    """Valor de una expresión de `add_argument` en el módulo que la escribe.

    Un solo sitio para los dos campos que se calculan: `choices=` y `help=`.
    """
    import ast
    import importlib

    modulo = importlib.import_module(Path(script).stem)
    return eval(compile(ast.Expression(expresion), script, "eval"), vars(modulo))


def argparse_params(script: str) -> Dict[str, Dict[str, Any]]:
    """Params reales de un script, leídos de sus `add_argument` largos.

    Las llamadas las lee `vault.meta_toolkit.flags_cli`, el extractor único
    que comparten `vault_manifest`, `vault_spec_validate`, `vault_spec_memory`
    y `vault_doc_sync` (v41.9); aquí solo se evalúa lo que no es literal.
    """
    import ast
    from vault.meta_toolkit import flags_cli

    ruta = Path(__file__).resolve().parent / script
    if not script or not ruta.is_file():
        return {}
    # Tras la deuda #12 `scripts/<tool>.py` puede ser un alias sin un solo
    # `add_argument`: leerlo publicaba un esquema vacío. Se sigue el alias con
    # `fuente_de`, el criterio del import (AP-44).
    ruta = vault_grafo_import.fuente_de(ruta.stem)
    try:
        fuente = ruta.read_text(encoding="utf-8")
        llamadas = flags_cli.declaraciones(fuente)
    except (OSError, SyntaxError):  # silencio: default
        return {}

    params: Dict[str, Dict[str, Any]] = {}
    for llamada in llamadas:
        largos = [n for n in llamada.nombres if n.startswith("--")]
        if not largos:
            continue  # posicional o flag corto: no se publica por MCP
        kw, _const = llamada.kw, llamada.constante
        accion, nargs = llamada.accion, _const("nargs")
        # El `type=` de argparse es el contrato real del valor: hasta v40.34 se
        # ignoraba y `limit`, `budget`, `hops`… salían como `string`, así que un
        # cliente que validaba contra el esquema mandaba `"diez"` y solo se
        # enteraba por el texto de uso de argparse, y `--meta` (`json.loads`)
        # se publicaba como texto en vez de como objeto.
        convierte = kw.get("type")
        if isinstance(convierte, ast.Name):
            convierte = convierte.id
        elif isinstance(convierte, ast.Attribute):
            convierte = ast.unparse(convierte)
        else:
            convierte = None
        escalar = _TIPO_DE_CONVERSOR.get(convierte, "string")
        items = None
        # `negable` es `BooleanOptionalAction`: hasta v41.8 su `action=` no era
        # literal, no se leía, y `--reversible` se publicaba como texto.
        if accion in ("store_true", "store_false", "negable"):
            tipo = "boolean"
        elif nargs in ("*", "+") or isinstance(nargs, int) or accion == "append":
            # T-P3-8: `action="append"` también es una lista (`--only a --only
            # b`); publicada como `string`, el agente solo podía pasar uno.
            tipo = "array"
            items = escalar if escalar in ("integer", "number") else "string"
        else:
            tipo = escalar

        opciones = []
        elecciones = kw.get("choices")
        if isinstance(elecciones, (ast.List, ast.Tuple)) and all(
                isinstance(e, ast.Constant) for e in elecciones.elts):
            # E-28: `choices=["", *TIPOS_BANDERA]` es una lista con un
            # desempaquetado; tomarla por literal dejaba solo `""` y el
            # esquema MCP rechazaba `--kind gap`. Si algún elemento no es
            # constante, se evalúa la lista entera en el módulo (rama de abajo).
            # También los enteros: `--likelihood choices=[1, 2, 3, 4, 5]` se
            # descartaba por no ser texto y salía sin enum.
            opciones = [
                str(e.value) for e in elecciones.elts
                if isinstance(e, ast.Constant) and isinstance(e.value, (str, int, float))
            ]
        elif elecciones is not None:
            opciones = _elecciones_del_modulo(script, elecciones)

        # Una ayuda calculada —`f"Tope de nodos (default: {DEFAULT_MAX_NODES})"`—
        # salía como `""` hasta v41.3: 21 params publicados sin descripción,
        # justo los que llevan el default o el vocabulario del registro. Se
        # evalúa como `choices`, con el mismo criterio del consumidor.
        ayuda = kw.get("help")
        if ayuda is not None and not isinstance(ayuda, ast.Constant):
            ayuda = str(_evaluar_en_el_modulo(script, ayuda))
        else:
            ayuda = _const("help") or ""

        params[largos[0][2:]] = {
            "type": tipo,
            "required": _const("required") is True,
            "description": ayuda,
            "validators": [f"enum:{','.join(opciones)}"] if opciones else [],
        }
        if items:
            params[largos[0][2:]]["items"] = items
        if accion == "negable":
            params[largos[0][2:]]["negable"] = True
        if accion == "append":
            params[largos[0][2:]]["repetible"] = True
    # Un CLI con subcomandos publica el subcomando como parámetro: sin él, el
    # esquema MCP da los flags del subcomando sin el subcomando y el argv que
    # compone el servidor MCP no lo acepta ningún parser (G-1).
    subcomandos = flags_cli.subcomandos(fuente)
    if subcomandos:
        params["command"] = {
            "type": "string",
            "required": True,
            "description": (
                "Subcomando del CLI: " + ", ".join(subcomandos)
            ),
            "validators": [f"enum:{','.join(subcomandos)}"],
        }
    return params


def acepta_modo_json(script: str) -> bool:
    """La tool habla a una persona por defecto y a una máquina con `--json`.

    Dueño único del criterio (AP-57): lo consultan `vault_smoke`, que mide el
    contrato de máquina, y `sync_to_json`, que lo publica como `json_flag` para
    que el servidor MCP pida el JSON. Hasta v40.34 solo el smoke lo pedía, así
    que el smoke probaba un contrato que el agente nunca recibía: por MCP
    `vault_move` y otras cuatro devolvían su texto como `non_json_output`.
    Solo cuenta un `--json` booleano; uno que toma una ruta es otra cosa.
    """
    param = argparse_params(script).get("json")
    return bool(param) and param["type"] == "boolean"


def reconciled_params(py_tool: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    """Params publicables: los que la CLI acepta de verdad.

    La descripción escrita a mano gana sobre el `help=` cuando el nombre existe
    en ambos — es la que explica *para qué* sirve el argumento, no solo qué es.
    """
    reales = argparse_params(py_tool.get("script", ""))
    if not reales:
        # Sin argparse legible (tool archivada, script ausente) no hay nada
        # contra qué conciliar: se publica lo declarado, que es lo único que hay.
        return py_tool.get("params", {})

    declarados = py_tool.get("params", {})
    salida: Dict[str, Dict[str, Any]] = {}
    for nombre, real in reales.items():
        declarado = (
            declarados.get(nombre)
            or declarados.get(nombre.replace("-", "_"))
            or declarados.get(nombre.replace("_", "-"))
        )
        entrada = dict(real)
        if declarado:
            if declarado.get("description"):
                entrada["description"] = declarado["description"]
            # Unos `choices` en la CLI son la verdad sobre los valores: un
            # enum escrito a mano no los sustituye. `vault_fix_brackets`
            # publicaba `nested`, que la CLI rechaza, y un cliente que valida
            # contra el esquema no podía enviar `nested_open`, que sí acepta.
            if declarado.get("validators") and not real.get("validators"):
                entrada["validators"] = declarado["validators"]
            # argparse cannot say where a path lives: only the registry can.
            if "ruta" in declarado:
                entrada["ruta"] = declarado["ruta"]
        salida[nombre] = entrada
    return salida


def params_huerfanos(catalogo: Optional[Dict[str, Dict[str, Any]]] = None) -> Dict[str, List[str]]:
    """AP-40 en el registro: params escritos en `TOOLS_CATALOG` que no son flags.

    `reconciled_params` los descarta al publicar, así que el MCP nunca los
    vio; pero el registro afirmaba un contrato que la CLI no tenía —`decision`
    en `vault_ai_decision`, `probability: low|medium|high` en `vault_risk_save`
    cuando el flag es `--likelihood 1..5`— y ningún guard lo miraba. Hasta
    v41.8 había 81 en 41 tools. Una tool sin argparse legible no cuenta: allí
    lo declarado es lo único que se publica.
    """
    salida: Dict[str, List[str]] = {}
    for nombre, tool in sorted((catalogo or TOOLS_CATALOG).items()):
        reales = argparse_params(tool.get("script", "") or "")
        if not reales:
            continue
        conocidos = {k.replace("-", "_") for k in reales}
        sobran = sorted(p for p in tool.get("params", {}) if p.replace("-", "_") not in conocidos)
        if sobran:
            salida[nombre] = sobran
    return salida


#: Flags que la CLI acepta y MCP no publica: el vault de una llamada MCP lo fija
#: la sesión del servidor (`VAULT_ROOT` del hijo), no el agente. Publicado,
#: `root` dejaba a un agente dirigir `vault_graph_fix` o `vault_section_index`
#: —que escriben— contra cualquier carpeta del disco, y a `vault_fuente_unica`
#: leerla; `vault-root` hacía lo mismo con `vault_sdd_init`, y `vault_root` con
#: `vault_gobernanza`. Se quitan del contrato, no se esconden: el servidor
#: rechaza toda clave que el schema no publique (`additionalProperties: false`).
PARAMS_FIJADOS_POR_LA_SESION = frozenset({"root", "vault-root", "vault_root"})

#: Tipos JSON Schema que el servidor sabe validar y convertir a flags. Uno
#: fuera de aquí se publica como `string`, que es como llega a argparse.
_TIPOS_PUBLICABLES = frozenset({"string", "boolean", "array", "integer", "number", "object"})


def enum_publicado(prop: Dict[str, Any]) -> Optional[List[Any]]:
    """Los valores que el esquema admite para `prop`, o None si no los acota.

    En una lista el enum va en `items`; quien lo lea solo en `prop` no lo ve.
    """
    if prop.get("type") == "array":
        return (prop.get("items") or {}).get("enum")
    return prop.get("enum")


def _convert_to_json_schema(py_tool: Dict[str, Any]) -> Dict[str, Any]:
    """Convierte una entrada de TOOLS_CATALOG al formato inputSchema del JSON.

    AP-40 en las dos direcciones. Hasta v40.34 toda propiedad salía como
    `string` aunque `argparse_params` ya supiera que era `boolean` o `array`: un
    cliente que validaba contra el esquema mandaba `tags: "api demo"` y la nota
    acababa con un solo tag. Y sin `additionalProperties: false` el servidor
    convertía cualquier clave en `--clave`, publicada o no.
    """
    schema = {"type": "object", "properties": {}, "required": [],
              "additionalProperties": False}
    for pname, pinfo in reconciled_params(py_tool).items():
        if pname in PARAMS_FIJADOS_POR_LA_SESION:
            continue
        tipo = pinfo.get("type") if pinfo.get("type") in _TIPOS_PUBLICABLES else "string"
        prop = {"type": tipo, "description": pinfo.get("description", "")}
        if tipo == "array":
            prop["items"] = {"type": pinfo.get("items", "string")}
        if pinfo.get("negable"):
            # `false` tiene flag propio (`--no-<param>`): sin esta marca el
            # servidor solo sabe omitir el flag, y el default de un negable
            # puede ser `True`.
            prop["x-negable"] = True
        if pinfo.get("repetible"):
            # T-P3-8: cada elemento lleva su flag (`--only a --only b`); en un
            # `nargs` van todos tras uno solo.
            prop["x-repetible"] = True
        if "ruta" in pinfo:
            # AP-36 exemption (BF-01): the param takes a path OUTSIDE the
            # vault by design. `vault run` reads this marker from the published
            # schema (consumer constants `vault.gobernanza.base.CLAVE_RUTA` /
            # `RUTA_EXTERNA`, pinned equal to these by
            # tests/test_preflight_rutas_externas.py; imported here they were
            # a new meta_toolkit -> gobernanza crossing). A value other than
            # `externa` is a registry typo that would silently grant nothing.
            if pinfo["ruta"] != "externa":
                raise ValueError(
                    f"{py_tool.get('name')}.{pname}: ruta={pinfo['ruta']!r}; "
                    "the only declaration is 'externa'")
            prop["x-ruta"] = "externa"
        if pinfo.get("required"):
            schema["required"].append(pname)
        if "enum" in str(pinfo.get("validators", [])) or any(v.startswith("enum:") for v in pinfo.get("validators", [])):
            for v in pinfo.get("validators", []):
                if v.startswith("enum:"):
                    # En una lista el enum restringe cada elemento, no la lista:
                    # `{"type": "array", "enum": ["01"]}` solo lo cumple un
                    # valor que sea a la vez lista y "01", o sea ninguno.
                    destino = prop["items"] if tipo == "array" else prop
                    tipo_valor = destino["type"]
                    destino["enum"] = v.replace("enum:", "").split(",")
                    # El enum de un entero son enteros: `["1", "2"]` en un
                    # `integer` es un esquema que ningún valor válido cumple.
                    if tipo_valor in ("integer", "number"):
                        convierte = int if tipo_valor == "integer" else float
                        destino["enum"] = [convierte(e) for e in destino["enum"]]
        schema["properties"][pname] = prop
    for restriccion in alternativas_obligatorias(py_tool):
        texto = " | ".join(" + ".join(alt) for alt in restriccion)
        for alternativa in restriccion:
            for pname in alternativa:
                prop = schema["properties"].get(pname)
                if prop is not None:
                    previa = prop["description"]
                    prop["description"] = f"{previa} " if previa else ""
                    prop["description"] += f"(obligatorio uno de: {texto})"
    if not schema["required"]:
        del schema["required"]
    return schema


#: Lo que puede hacer quien presenta un token del transporte HTTP (A-13) o
#: un rol local `VAULT_MCP_ROL` en `stdio` (Fase H/Q, SP-05):
#: - `lector`: solo ve y ejecuta tools sin `side_effects`.
#: - `ejecutor`: `lector` + señales no bloqueantes (`vault_ronda`, `vault_log_error`)
#:   sin permiso de escritura sobre conocimiento canónico (SPEC-04, SP-05).
#: - `operador`: todas las tools (incluidos curación batch y write path canónico).
PERFILES_DE_TOKEN = ("lector", "ejecutor", "operador")

#: Tools de señal permitidas al perfil intermedio `ejecutor` (nunca mutan notas canónicas).
TOOLS_SENAL_EJECUTOR = frozenset({"vault_ronda", "vault_log_error"})

#: Modos de concurrencia CQRS (lectura/escritura/barrera global).
#: Dueño único compartido por Python (`cli/scheduler.py`) y Node (`tools-catalog.json`):
#: - `read`: sin `side_effects`; ejecutable en paralelo acotado por `VAULT_MCP_MAX_READS`.
#: - `write`: mutación acotada a carpeta/recurso; serializada por carpeta en el coordinador RW.
#: - `global`: toca el vault completo; barrera exclusiva que drena operaciones activas.
ACCESS_MODES = ("read", "write", "global")

GLOBAL_SCOPE_TOOLS = frozenset({
    "vault_backup", "vault_restore", "vault_backup_base64", "vault_restore_base64",
    "vault_reindex", "vault_master_index", "vault_migrate_docs",
    "vault_migrate_rollback", "vault_standard_upgrade", "vault_init",
    "vault_merge", "vault_graph_merge", "vault_propagate", "vault_move",
    "vault_onboard",
})


def access_mode(name: str, py_tool: Dict[str, Any]) -> str:
    """Clasificación CQRS canónica de una tool: `global`, `write` o `read`."""
    if name in GLOBAL_SCOPE_TOOLS:
        return "global"
    return "write" if py_tool.get("side_effects") else "read"


def perfil_minimo(py_tool: Dict[str, Any]) -> str:
    """El perfil de token más bajo que puede llamar a la tool.

    Se deriva de `side_effects` y de `TOOLS_SENAL_EJECUTOR` (SP-05): las tools
    sin side effects son `lector`; las señales acotadas (`vault_ronda`,
    `vault_log_error`) son `ejecutor`; el resto de escritores exige `operador`.
    """
    if not py_tool.get("side_effects"):
        return "lector"
    if py_tool.get("name") in TOOLS_SENAL_EJECUTOR:
        return "ejecutor"
    return "operador"


def errores_para_transporte() -> Dict[str, Any]:
    """La parte de `ERROR_CATALOG` que el servidor MCP necesita para emitir el
    envelope canónico: lo mismo que `construir_error` copia de cada entrada.

    Dueño único de la proyección (AP-57): `sync_to_json` la escribe y
    `check_sync` la compara con esta misma función.
    """
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from vault.kernel.errores import ERROR_CATALOG
    return {
        code: {campo: entrada[campo] for campo in ("category", "severity", "message", "recovery")}
        for code, entrada in sorted(ERROR_CATALOG.items())
    }


def sync_to_json(output_path: Optional[str] = None) -> str:
    """Exporta TOOLS_CATALOG + GROUPS al formato JSON canónico.
    
    Si output_path es None, se guarda junto a este script como tools-catalog.json.
    Retorna la ruta del archivo generado.
    """
    import json, os, sys
    from pathlib import Path

    default_output = output_path is None
    if output_path is None:
        output_path = os.path.join(
            os.path.dirname(__file__), "..", rutas.MCP, "nodejs", "tools-catalog.json"
        )

    # Leer tool-spec.json del vault para obtener status de cada tool.
    # Auto-detecta el vault root (vault-sandbox en este repo).
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import vault_io
    # `resolve_tool_spec()` devuelve None si el vault no tiene contrato:
    # `Path(None)` reventaba aquí (medido el 2026-11-08) antes de que el
    # `if spec_path and ...` de abajo pudiera actuar.
    spec_path = vault_io.resolve_tool_spec()
    spec_data: Dict[str, Any] = {}
    if spec_path and spec_path.exists():
        spec_data = json.loads(spec_path.read_text(encoding="utf-8"))
    spec_tools = spec_data.get("tools", {})

    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from vault.meta_toolkit.naturalezas import NATURALEZAS
    from vault.kernel.protocolo_de_sesion import PERFILES, tools_del_perfil

    # Derivar execution_module sin dependencia circular (AP-58).
    # A2: toda tool runtime con script tiene execution_module derivado.
    # Inline de clasificar_tools para no importar vault_servicio desde vault_mcp_catalog.
    naturaleza_por_tool: Dict[str, str] = {}
    for _nat_key, _nat_entry in NATURALEZAS.items():
        for _t in _nat_entry.get("tools", ()):
            naturaleza_por_tool[_t] = _nat_key

    def _execution_module(tool_name: str, tool_entry: Dict[str, Any]) -> Optional[str]:
        if naturaleza_por_tool.get(tool_name) == "meta_estandar":
            return None
        explicit = tool_entry.get("execution_module")
        if explicit and isinstance(explicit, str) and explicit.strip():
            return explicit
        script = tool_entry.get("script", "")
        if script and script.strip():
            stem = script.removesuffix(".py")
            return f"vault_toolkit.operations.{stem}"
        return None

    # Tools de gobernanza del estándar, internal o archived no se exponen via MCP.
    GRUPOS_NO_EXPUESTOS = set(grupos_no_expuestos())
    STATUS_NO_EXPUESTO = {"internal", "archived", "orphan"}

    tools_json = {}
    for name, tool in sorted(TOOLS_CATALOG.items()):
        spec_entry = spec_tools.get(name, {})
        status = spec_entry.get("status", "active")
        group = tool.get("group", "")
        # exposed_via_mcp: false para tools de gobernanza, internal o archived.
        exposed = (status not in STATUS_NO_EXPUESTO and group not in GRUPOS_NO_EXPUESTOS
                   and name not in SERVICIOS_DE_PROCESO_LARGO)

        tools_json[name] = {
            "name": tool["name"],
            "description": tool["purpose"],
            "group": group,
            "script": tool.get("script", ""),
            "inputSchema": _convert_to_json_schema(tool),
            "guards": tool.get("guards", []),
            "side_effects": tool.get("side_effects", []),
            "perfil_minimo": perfil_minimo(tool),
            "access_mode": access_mode(name, tool),
            "status": status,
            "exposed_via_mcp": exposed,
            # A2: se deriva inline (misma lógica que clasificar_tools, sin ciclo).
            "execution_module": _execution_module(name, tool),
        }
        if tool.get("related"):
            tools_json[name]["related"] = tool["related"]
        if tool.get("write_flags"):
            # S-P2-1: flags que escriben dentro de una tool de lectura. El
            # transporte exige `operador` para ellos (RBAC por flag).
            tools_json[name]["write_flags"] = sorted(tool["write_flags"])
        if acepta_modo_json(tool.get("script", "")):
            # El transporte añade `--json`: sin él la tool contesta en prosa.
            tools_json[name]["json_flag"] = True
        alternativas = alternativas_obligatorias(tool)
        if alternativas:
            tools_json[name]["requires_one_of"] = alternativas

    catalog = {
        "tools": tools_json,
        "groups": GROUPS,
        # v40.17 — dueño único del criterio «esta tool no tiene script Python».
        # Vivía duplicado a los dos lados de la frontera de lenguaje:
        # `cli/registry.NATIVE_JS_TOOLS` y `JS_NATIVE_TOOLS` en el `.mjs`, sin
        # nada que los comparase. Ya divergieron una vez —siete contra el
        # catálogo— y el efecto fue AP-05 en el camino de ejecución: el agente
        # recibía `ok: true` de una implementación JS que no escribía, mientras
        # `vault_smoke` probaba el `.py` que el agente no toca. Ahora sale de
        # aquí y los dos consumidores lo leen; `--check` falla si divergen.
        "js_native_tools": sorted(NATIVE_JS_TOOLS),
        # v40.30 — la versión del estándar, para que el `.mjs` deje de escribirla.
        # El servidor anunciaba `v39.3 (SDD)` en su handshake, en `--version` y
        # en cada evento SSE mientras el estándar iba por v40.29: nueve versiones
        # de desfase en la superficie que ve el agente, que es donde más caro
        # sale. Es AP-47 al otro lado de la frontera de lenguaje, donde el guard
        # de cifras a mano no llega — y por eso viaja por la pasarela que sí la
        # cruza, este JSON, en vez de arreglarse escribiendo el número correcto.
        "standard_version": CURRENT_VERSION,
        # AP-52 al otro lado de la frontera de lenguaje: el servidor construía
        # sus errores como `{ok, error_code, tool, message}`, sin `category`,
        # `severity`, `recovery` ni `timestamp`, y el agente no tenía
        # `recovery.action` por el que decidir justo en los fallos del
        # transporte. El `.mjs` no puede importar `ERROR_CATALOG`; lo lee de
        # aquí, y `--check` falla si la copia envejece.
        "errors": errores_para_transporte(),
        # v41.2 — los perfiles que un cliente MCP puede pedir con
        # `VAULT_MCP_PERFIL`. Por MCP el agente recibía todas las tools
        # `runtime` sin guía de cuáles usa una sesión; el perfil `agente` es la
        # unión de las que nombra `PROTOCOLO_DE_SESION`, y viaja por esta
        # pasarela porque el `.mjs` no puede importar el registro.
        "perfiles": {p: tools_del_perfil(p) for p in sorted(PERFILES)},
        # A-13 — los perfiles de token, de menor a mayor. El `.mjs` no arranca
        # con un `VAULT_MCP_TOKENS` que nombre otro.
        "perfiles_de_token": list(PERFILES_DE_TOKEN),
        # CQRS — conjunto canónico de tools con alcance global de vault.
        "global_scope_tools": sorted(GLOBAL_SCOPE_TOOLS),
    }

    with open(output_path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(catalog, f, indent=2, ensure_ascii=False)
        f.write("\n")

    # La CLI pública consume exactamente la misma proyección derivada que el
    # transporte MCP, pero como recurso del paquete. Sólo la sincronización
    # canónica actualiza ambas copias; el paquete no convierte el JSON en una
    # segunda autoridad editorial.
    if default_output:
        product_output = _product_catalog_path()
        with product_output.open("w", encoding="utf-8", newline="\n") as f:
            json.dump(catalog, f, indent=2, ensure_ascii=False)
            f.write("\n")
        _runtime_seed_path().write_bytes(_runtime_seed_text().encode("utf-8"))

    return output_path



def _js_native_del_servidor():
    """El respaldo literal del `.mjs`, leído para poder contrastarlo.

    El servidor prefiere `js_native_tools` del catálogo, pero conserva un
    literal por si el catálogo falta. Un respaldo que nadie compara vuelve a
    ser la segunda declaración que este guard existe para impedir: si diverge,
    basta con que el catálogo no cargue para que las dos fronteras despachen
    distinto. Devuelve None si no se encuentra — que el fichero no esté no es
    lo mismo que que esté vacío (AP-51).
    """
    ruta = REPO_ROOT / rutas.MCP / "nodejs" / "vault-mcp-server.mjs"
    try:
        texto = ruta.read_text(encoding="utf-8")
    except OSError:  # silencio: default
        return None
    m = re.search(r"JS_NATIVE_TOOLS\s*=\s*new Set\(\[(.*?)\]\)", texto, re.S)
    if not m:
        return None
    return set(re.findall(r'"([^"]+)"', m.group(1)))

def check_sync(json_path: Optional[str] = None) -> Dict[str, Any]:
    """Compara el JSON existente contra TOOLS_CATALOG + GROUPS actuales.
    
    Retorna dict con: {ok: bool, diffs: [str], missing_in_json: [str], missing_in_py: [str]}
    """
    import json, os

    default_json = json_path is None
    if json_path is None:
        json_path = os.path.join(
            os.path.dirname(__file__), "..", rutas.MCP, "nodejs", "tools-catalog.json"
        )

    result = {"ok": True, "diffs": [], "missing_in_json": [], "missing_in_py": []}

    if not os.path.exists(json_path):
        result["ok"] = False
        result["diffs"].append(f"JSON file not found at {json_path}")
        return result

    with open(json_path, "r", encoding="utf-8") as f:
        try:
            existing = json.load(f)
        except json.JSONDecodeError as e:
            result["ok"] = False
            result["diffs"].append(f"Invalid JSON: {e}")
            return result

    existing_tools = set(existing.get("tools", {}).keys())
    py_tools = set(TOOLS_CATALOG.keys())

    result["missing_in_json"] = sorted(py_tools - existing_tools)
    result["missing_in_py"] = sorted(existing_tools - py_tools)

    if result["missing_in_json"]:
        result["ok"] = False
        result["diffs"].append(f"Tools in Python but missing from JSON: {', '.join(result['missing_in_json'])}")
    if result["missing_in_py"]:
        result["ok"] = False
        result["diffs"].append(f"Tools in JSON but missing from Python: {', '.join(result['missing_in_py'])}")

    huerfanos = params_huerfanos()
    if huerfanos:
        result["ok"] = False
        result["params_huerfanos"] = huerfanos
        result["diffs"].append(
            "Params del catálogo que no son flags de argparse (AP-40): "
            + "; ".join(f"{t}: {', '.join(ps)}" for t, ps in huerfanos.items())
            + " — se nombran como el flag real o se quitan")

    # AP-57 — el criterio «esta tool no tiene script Python» tiene un dueño,
    # y aquí se comprueba que nadie lo reescriba. La frontera de lenguaje es lo
    # que lo hacía invisible para `vault_criterios`, que solo mira módulos
    # Python: un criterio copiado en `.mjs` no lo ve ningún guard del repo.
    # Sin esto, el servidor puede despachar como nativo lo que Python cree
    # Python, y el agente recibe `ok: true` de algo que no se ejecutó.
    # La versión viaja por la pasarela, así que la pasarela también se vigila:
    # un JSON con la versión vieja deja al servidor anunciando la vieja, que es
    # el defecto que v40.30 corrigió.
    if existing.get("standard_version") != CURRENT_VERSION:
        result["ok"] = False
        result["diffs"].append(
            f"standard_version divergen: Python={CURRENT_VERSION} "
            f"JSON={existing.get('standard_version')}"
        )

    if existing.get("errors") != errores_para_transporte():
        result["ok"] = False
        result["diffs"].append(
            "errors divergen: el catálogo de errores del JSON no es el de "
            "vault.kernel.errores.ERROR_CATALOG"
        )

    js_en_json = set(existing.get("js_native_tools", []))
    for origen, medido in (("mjs", _js_native_del_servidor()),):
        if medido is not None and medido != set(NATIVE_JS_TOOLS):
            result["ok"] = False
            result["diffs"].append(
                f"js_native_tools divergen ({origen}): "
                f"Python={sorted(NATIVE_JS_TOOLS)} {origen}={sorted(medido)}"
            )
    if js_en_json != set(NATIVE_JS_TOOLS):
        result["ok"] = False
        result["diffs"].append(
            f"js_native_tools divergen: Python={sorted(NATIVE_JS_TOOLS)} "
            f"JSON={sorted(js_en_json)}"
        )

    if existing.get("perfiles_de_token") != list(PERFILES_DE_TOKEN):
        result["ok"] = False
        result["diffs"].append("perfiles_de_token divergen (regenerar con --sync)")
    if existing.get("global_scope_tools") != sorted(GLOBAL_SCOPE_TOOLS):
        result["ok"] = False
        result["diffs"].append("global_scope_tools divergen (regenerar con --sync)")

    existing_groups = set(existing.get("groups", {}).keys())
    py_groups = set(GROUPS.keys())

    missing_groups_json = sorted(py_groups - existing_groups)
    missing_groups_py = sorted(existing_groups - py_groups)

    if missing_groups_json:
        result["ok"] = False
        result["diffs"].append(f"Groups in Python missing from JSON: {', '.join(missing_groups_json)}")
    if missing_groups_py:
        result["ok"] = False
        result["diffs"].append(f"Groups in JSON missing from Python: {', '.join(missing_groups_py)}")

    for name in existing_tools & py_tools:
        py_desc = TOOLS_CATALOG[name]["purpose"]
        js_desc = existing["tools"][name].get("description", "")
        if py_desc != js_desc:
            result["ok"] = False
            result["diffs"].append(f"{name}: description differs")

        py_group = TOOLS_CATALOG[name].get("group", "")
        js_group = existing["tools"][name].get("group", "")
        if py_group != js_group:
            result["ok"] = False
            result["diffs"].append(f"{name}: group differs (py={py_group}, js={js_group})")

        # AP-40 — el esquema es lo que el servidor valida (S2) antes de
        # despachar. Hasta v40.34 esta puerta comparaba nombres, grupo y
        # descripción, y un `required: ["path"]` que la CLI ya no exige
        # pasaba en verde: el servidor habría rechazado la llamada válida.
        if existing["tools"][name].get("inputSchema") != _convert_to_json_schema(TOOLS_CATALOG[name]):
            result["ok"] = False
            result["diffs"].append(f"{name}: inputSchema differs (regenerar con --sync)")
        if existing["tools"][name].get("requires_one_of") != (alternativas_obligatorias(TOOLS_CATALOG[name]) or None):
            result["ok"] = False
            result["diffs"].append(f"{name}: requires_one_of differs (regenerar con --sync)")
        # A-13 — lo que decide qué token puede llamarla; una copia vieja daría
        # a un `lector` una tool que ya escribe.
        if existing["tools"][name].get("perfil_minimo") != perfil_minimo(TOOLS_CATALOG[name]):
            result["ok"] = False
            result["diffs"].append(f"{name}: perfil_minimo differs (regenerar con --sync)")
        # CQRS — lo que decide el carril de concurrencia (`read`/`write`/`global`).
        if existing["tools"][name].get("access_mode") != access_mode(name, TOOLS_CATALOG[name]):
            result["ok"] = False
            result["diffs"].append(f"{name}: access_mode differs (regenerar con --sync)")

        py_guard_count = len(TOOLS_CATALOG[name].get("guards", []))
        js_guard_count = len(existing["tools"][name].get("guards", []))
        if py_guard_count != js_guard_count:
            result["ok"] = False
            result["diffs"].append(f"{name}: guard count differs (py={py_guard_count}, js={js_guard_count})")

    # El recurso instalado es una proyección, no un catálogo independiente.
    # Sólo se contrasta en el camino canónico (sin --json de prueba).
    if default_json:
        product_path = _product_catalog_path()
        if not product_path.is_file():
            result["ok"] = False
            result["diffs"].append(f"product catalog not found at {product_path}")
        else:
            try:
                product_catalog = json.loads(product_path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError) as exc:
                result["ok"] = False
                result["diffs"].append(f"invalid product catalog: {exc}")
            else:
                if product_catalog != existing:
                    result["ok"] = False
                    result["diffs"].append("product catalog differs from canonical JSON projection")
        seed_path = _runtime_seed_path()
        try:
            seed_actual = seed_path.read_text(encoding="utf-8")
        except OSError:
            seed_actual = None
        if seed_actual != _runtime_seed_text():
            result["ok"] = False
            result["diffs"].append(
                f"runtime seed {seed_path.name} differs from vault_registry.runtime_seed_projection() "
                "(regenerar con --sync)"
            )

    return result


def mapa_de_grupos() -> Dict[str, Dict[str, Any]]:
    """`{tool: {"name": grupo, "id": group_id}}` derivado de la fuente única.

    El grupo sale de `GROUPS` y el número de la numeración de
    `scripts/README.md` — exactamente lo que `check_contracts` exige que el
    tool-spec cumpla. Se extrae aquí para que la derivación tenga **un solo
    sitio**: `check_contracts` la verificaba y `vault_manifest._bootstrap_spec`
    la producía, y cada uno la sacaba de un lado distinto —el segundo, de
    `vault_compact_contracts.GROUPS`, que ya es un derivado del tool-spec que
    el propio bootstrap está generando—. El productor y el verificador leyendo
    fuentes diferentes es la forma en que una divergencia se estrena.
    """
    import re
    from pathlib import Path

    readme = (Path(__file__).resolve().parent / "README.md").read_text(
        encoding="utf-8"
    )
    gid_por_grupo = {
        etiqueta: int(numero)
        for numero, etiqueta in re.findall(
            r"^## Grupo (\d+) — (.+?)\s*$", readme, re.M
        )
    }
    return {
        t: {"name": grupo, "id": gid_por_grupo.get(grupo, 0)}
        for grupo, tools in GROUPS.items()
        for t in tools
    }


# Citas retiradas del conjunto de grupos no expuestos (no-derogación).
GRUPOS_NO_EXPUESTOS_RETIRADOS: Dict[str, Dict[str, str]] = {
    "meta": {
        "superseded_by": "grupos_no_expuestos() — CAPACIDADES['gobernanza_del_estandar']",
        "why": (
            "«meta» no es un grupo de GROUPS: solo es el `group` que vault_manifest "
            "pone a seis tools `internal` del tool-spec, que ya se ocultan por su "
            "status. La cita no excluía nada (medido en v41.2)."
        ),
        "since": "v41.3",
    },
}


def grupos_no_expuestos() -> List[str]:
    """Grupos de `GROUPS` que no se exponen a MCP, derivados de la capacidad.

    Son los de `CAPACIDADES['gobernanza_del_estandar']`: miden este repo y no las
    notas de nadie, así que un agente que usa el vault no tiene para qué
    llamarlos. Hasta v41.2 era un conjunto escrito a mano que citaba un grupo
    inexistente; ahora un grupo que entre o salga de la capacidad cambia la
    exposición sin tocar este fichero. Los datos se leen de la hoja
    `vault.meta_toolkit.capacidades` y no de `vault_servicio`, que importa este
    módulo (AP-58).
    """
    raiz = str(Path(__file__).resolve().parent.parent)
    if raiz not in sys.path:
        sys.path.insert(0, raiz)
    from vault.meta_toolkit.capacidades import CAPACIDADES

    ids = set(CAPACIDADES["gobernanza_del_estandar"]["grupos"])
    return sorted({d["name"] for d in mapa_de_grupos().values() if d["id"] in ids})

def check_contracts(spec_path: Optional[str] = None) -> Dict[str, Any]:
    """Guard catálogo ↔ `tool-spec.json`.

    El contrato es el registro que dice qué devuelve cada tool; el catálogo es
    el que dice qué tools existen. Cuando divergen, la tool existe pero nadie
    puede validarla: fue el caso de las 10 que se expusieron por MCP durante
    versiones sin entrada de contrato, y el de las 5 archivadas que seguían
    declarando contrato sin código detrás.

    Tres invariantes:

      1. Toda tool del catálogo tiene entrada en `tool-spec.json`.
      2. Toda entrada que NO está en el catálogo declara por qué sigue ahí —
         `status` en `archived | internal | orphan`. No se borran (no-derogación):
         se anotan.
      3. `group` y `group_id` de cada tool del catálogo se derivan de `GROUPS`
         y de la numeración de `scripts/README.md`, que es la que `vault_doc_sync`
         ya vigila. Sin esto reaparece el cuarto sistema de nombres.
    """
    import json
    import re
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import vault_io

    ruta = Path(spec_path) if spec_path else vault_io.resolve_tool_spec()
    # Una puerta que se cae con traceback no dice nada de lo que debía medir:
    # el spec ausente o ilegible sale como envelope del catálogo (A-02).
    # `resolve_tool_spec()` devuelve None cuando no hay contrato, y
    # `Path(None)` reventaba ANTES de que existiera el envelope: el arreglo
    # estaba puesto, pero debajo del crash (medido el 2026-11-08).
    from vault_errors import emit_error
    if ruta is None:
        return emit_error("vault_mcp_catalog", "FILE_NOT_FOUND",
                          "tool-spec.json no existe en el vault activo",
                          {"spec_path": None})
    ruta = Path(ruta)
    if not ruta.is_file():
        return emit_error("vault_mcp_catalog", "FILE_NOT_FOUND",
                          f"tool-spec.json no existe: {ruta.name}",
                          {"spec_path": str(ruta)})
    try:
        data = json.loads(ruta.read_text(encoding="utf-8"))
    except UnicodeDecodeError as e:
        return emit_error("vault_mcp_catalog", "ENCODING_ERROR",
                          f"tool-spec.json no es UTF-8: {ruta.name}", {"spec_path": str(ruta)}, e)
    except (OSError, ValueError) as e:
        return emit_error("vault_mcp_catalog", "JSON_PARSE_ERROR",
                          f"tool-spec.json ilegible: {ruta.name}", {"spec_path": str(ruta)}, e)
    entradas = data.get("tools", {})

    # La derivación vive en `mapa_de_grupos()`, que es también la que consume
    # el bootstrap del tool-spec: verificador y productor, la misma fuente.
    mapa = mapa_de_grupos()
    pertenencia = {t: d["name"] for t, d in mapa.items()}
    gid_por_grupo = {d["name"]: d["id"] for d in mapa.values()}

    ESTADOS_SIN_CATALOGO = {"archived", "internal", "orphan"}
    result: Dict[str, Any] = {
        "ok": True,
        "tool": "vault_mcp_catalog",
        "action": "check-contracts",
        "spec_path": str(ruta),
        "tools_checked": len(TOOLS_CATALOG),
        "entries_checked": len(entradas),
        "problems": [],
    }

    def problema(kind: str, detail: str) -> None:
        result["ok"] = False
        result["problems"].append({"kind": kind, "detail": detail})

    for nombre in sorted(TOOLS_CATALOG):
        entrada = entradas.get(nombre)
        if entrada is None:
            problema("tool_sin_contrato", nombre)
            continue
        grupo = pertenencia.get(nombre)
        if grupo and entrada.get("group") != grupo:
            problema("group_divergente", f"{nombre}: {entrada.get('group')!r} != {grupo!r}")
        esperado = gid_por_grupo.get(grupo) if grupo else None
        if esperado is not None and entrada.get("group_id") != esperado:
            problema(
                "group_id_divergente",
                f"{nombre}: {entrada.get('group_id')} != {esperado} (Grupo de scripts/README.md)",
            )

    for nombre in sorted(entradas):
        if nombre in TOOLS_CATALOG:
            continue
        estado = entradas[nombre].get("status")
        if estado not in ESTADOS_SIN_CATALOGO:
            problema(
                "entrada_sin_catalogo_ni_estado",
                f"{nombre}: status={estado!r}, se esperaba uno de {sorted(ESTADOS_SIN_CATALOGO)}",
            )

    # Invariante 4 — ningún módulo ejecutable queda sin clasificar.
    #
    # Los tres invariantes de arriba miran del catálogo hacia el contrato y del
    # contrato hacia el catálogo, pero ninguno mira el disco: un script con CLI
    # propia que no aparece en ninguno de los dos registros no incumple nada y no
    # existe para el estándar. Medido: cinco módulos con `ArgumentParser` y
    # `__main__` —`vault_errors`, `vault_mcp`, `vault_mcp_catalog`,
    # `vault_spec_catalog_check`, `vault_spec_generate_catalog`— estaban en ese
    # estado, y uno de ellos es el que ejecuta esta misma comprobación y aparece
    # en el checklist de cierre de `AGENTS.md`.
    #
    # La clasificación se saca del AST y no de una lista escrita a mano, porque
    # una lista a mano es justo la fuente de verdad paralela que AP-05 prohíbe:
    # un módulo que gana CLI mañana entra solo. Las librerías —sin `__main__`—
    # no necesitan entrada: no son un camino de acceso.
    import ast

    scripts_dir = Path(__file__).resolve().parent
    sin_clasificar = []
    for src in sorted(scripts_dir.glob("vault_*.py")):
        texto = src.read_text(encoding="utf-8", errors="replace")
        if "__main__" not in texto or "ArgumentParser" not in texto:
            continue
        try:
            ast.parse(texto)
        except SyntaxError:  # silencio: default
            continue
        if src.stem in TOOLS_CATALOG or src.stem in entradas:
            continue
        sin_clasificar.append(src.stem)
    result["executable_modules_unclassified"] = sin_clasificar
    for nombre in sin_clasificar:
        problema(
            "modulo_ejecutable_sin_clasificar",
            f"{nombre}: tiene CLI propia y no está ni en el catálogo ni en el "
            f"tool-spec — publícalo o anótalo con status internal/archived/orphan",
        )

    # Toda entrada que no se publica dice por qué. `status: internal` sin motivo
    # escrito es una decisión que nadie puede revisar: al inventariarlas, las
    # nueve `internal` iban desde «es una librería con CLI de diagnóstico» hasta
    # «mantiene el toolkit, no el vault», y el registro no distinguía.
    for nombre in sorted(entradas):
        entrada = entradas[nombre]
        if entrada.get("status", "active") == "active":
            continue
        if not (entrada.get("reason") or "").strip():
            problema("estado_sin_motivo",
                     f"{nombre}: status={entrada.get('status')!r} sin campo `reason`")

    # AP-48 — implementación paralela por camino de acceso.
    #
    # El servidor MCP puede resolver una tool con backend nativo en Node en vez
    # de lanzar el script. Eso es legítimo solo cuando **no hay** script: si los
    # dos existen, hay dos implementaciones bajo un nombre y un contrato, y cuál
    # se ejecuta depende de por dónde entre el llamante. Medido en v39.4: siete
    # de las nueve nativas tenían `.py`, ninguna coincidía con su contrato, y la
    # de `vault_graph` devolvía `ok: true` sin escribir el grafo.
    #
    # Hasta v40.17 esto leía el `.mjs` con su propia regex y el comentario decía
    # que una lista en Python «sería el mismo defecto que la norma persigue».
    # Era cierto mientras Python no fuese el dueño: había dos declaraciones y
    # ninguna comparación. Ahora el dueño es `NATIVE_JS_TOOLS`, viaja al `.mjs`
    # por `js_native_tools` del catálogo, y el literal del servidor sobrevive
    # solo como respaldo — que `--check` contrasta. Sigue midiéndose lo que se
    # ejecuta; lo que desaparece es el segundo lector con su propia regex, que
    # es lo que se rompió al cambiar un `const` por un `let`.
    nativas_mjs = _js_native_del_servidor()
    result["js_native"] = []
    if nativas_mjs is None:
        problema("js_native_ilegible", "no se pudo leer JS_NATIVE_TOOLS de vault-mcp-server.mjs")
    else:
        nativas = sorted(nativas_mjs)
        result["js_native"] = nativas
        scripts_dir = Path(__file__).resolve().parent
        for nombre in nativas:
            if (scripts_dir / f"{nombre}.py").is_file():
                problema(
                    "implementacion_paralela",
                    f"{nombre}: backend nativo en el servidor MCP y scripts/{nombre}.py "
                    f"a la vez — dos implementaciones, un contrato (AP-48)",
                )

    return result


def check_params(json_path: Optional[str] = None) -> Dict[str, Any]:
    """AP-40 — ningún param publicado puede ser rechazado por la CLI.

    Lee el JSON ya generado (que es lo que el servidor MCP consume de verdad,
    no el catálogo Python) y comprueba cada propiedad contra el `argparse` del
    script. Comparar Python contra Python no detectaría nada: el defecto vivía
    en las dos copias a la vez.
    """
    ruta = Path(json_path) if json_path else (
        rutas.ruta_repo(rutas.MCP) / "nodejs" / "tools-catalog.json"
    )
    result: Dict[str, Any] = {
        "ok": True, "tool": "vault_mcp_catalog", "action": "check-params",
        "json_path": str(ruta), "tools_checked": 0, "problems": [],
    }
    if not ruta.is_file():
        result["ok"] = False
        result["problems"].append({"tool": "-", "problem": f"no existe {ruta}"})
        result["problemas"] = [
            {"clave": f"tools-catalog#{p.get('tool', '-')}",
             "detalle": str(p.get("problem") or "")}
            for p in result["problems"] if isinstance(p, dict)]
        result["hallazgos"] = len(result["problemas"])
        return result

    catalogo = json.loads(ruta.read_text(encoding="utf-8"))
    tools = catalogo.get("tools", catalogo)
    for nombre, entrada in sorted(tools.items()):
        py = TOOLS_CATALOG.get(nombre, {})
        reales = argparse_params(py.get("script", ""))
        if py.get("runtime") == "node":
            # Las tools JS-native no tienen argparse contra el que comparar: su
            # contrato lo implementa el servidor. Se excluyen por lo que son,
            # no por parecer vacías — que era el efecto de la regla anterior.
            continue
        if py.get("script") is None:
            # Las tools con script=None son invocadas via __module__: no tienen
            # script en scripts/ y argparse_params devuelve {}. No hay contra
            # qué comparar; el MCP las sirve por su execution_module.
            continue
        publicados_pre = (entrada.get("inputSchema") or {}).get("properties", {})
        if not reales and not publicados_pre:
            # Sin argparse y sin nada publicado no hay contra qué comparar. Con
            # algo publicado sí lo hay, y el veredicto es duro: **todo** sobra.
            # Saltar este caso era saltarse el único en que el fallo es total,
            # y es el que tenía `vault_master_index`.
            continue
        result["tools_checked"] += 1
        publicados = (entrada.get("inputSchema") or {}).get("properties", {})
        inalcanzables = posicionales_obligatorios(py.get("script", ""))
        if inalcanzables:
            result["ok"] = False
            result["problems"].append({
                "tool": nombre,
                "problem": ("entrada obligatoria que MCP no puede rellenar "
                            f"(posicional): {', '.join(inalcanzables)}"),
                "fix": ("añade la forma nombrada `--<param>` conservando el "
                        "posicional para la CLI"),
            })
        sobran = [p for p in publicados if p not in reales]
        if sobran:
            result["ok"] = False
            result["problems"].append({
                "tool": nombre,
                "problem": f"params que la CLI rechaza: {', '.join(sorted(sobran))}",
                "fix": "python scripts/vault_mcp_catalog.py --sync",
            })
        # AP-40 también en los valores: un param que la CLI acepta con un enum
        # publicado que ella rechaza falla igual, solo que para ciertos valores.
        for param, prop in sorted(publicados.items()):
            elecciones = [v[len("enum:"):].split(",")
                          for v in (reales.get(param) or {}).get("validators", [])
                          if v.startswith("enum:")]
            enum = enum_publicado(prop)
            if not elecciones or enum is None:
                continue
            ajenos = sorted(set(map(str, enum)) - set(elecciones[0]))
            if ajenos:
                result["ok"] = False
                result["problems"].append({
                    "tool": nombre,
                    "problem": f"--{param}: valores publicados que la CLI rechaza: {', '.join(ajenos)}",
                    "fix": "python scripts/vault_mcp_catalog.py --sync",
                })
    # Contrato del puerto de controles (DEC-02): `problemas` en la forma
    # {clave, detalle} que el nucleo normaliza. `problems` se conserva
    # intacto: es el campo que ya consumen los tests de AP-40.
    result["problemas"] = [
        {"clave": f"tools-catalog#{p.get('tool', '-')}",
         "detalle": str(p.get("problem") or "")}
        for p in result["problems"] if isinstance(p, dict)]
    result["hallazgos"] = len(result["problemas"])
    return result


def main():
    parser = argparse.ArgumentParser(description="Vault MCP Catalog — sincronizar con JSON canónico", allow_abbrev=False)
    parser.add_argument("--sync", action="store_true", help="Generar tools-catalog.json desde PY")
    parser.add_argument("--check", action="store_true", help="Verificar que JSON está en sync con PY")
    parser.add_argument("--stats", action="store_true", help="Mostrar estadísticas del catálogo")
    parser.add_argument("--output", type=str, default=None, help="Ruta de salida para --sync")
    parser.add_argument("--json", type=str, default=None, help="Ruta del JSON para --check y --check-params")
    parser.add_argument("--check-contracts", action="store_true",
                        # Sin flechas Unicode: el help se imprime en la consola
                        # de Windows (cp1252) y un '↔' aquí rompe `--help`.
                        help="Verificar catalogo vs tool-spec.json (contratos, grupo y group_id)")
    parser.add_argument("--spec", type=str, default=None,
                        help="Ruta del tool-spec.json para --check-contracts")
    parser.add_argument("--check-params", action="store_true",
                        help="AP-40: verificar que todo param publicado existe en el argparse del script")
    args = parser.parse_args()

    if args.check_params:
        # `--json` es la ruta del catálogo a medir. Hasta v40.34 no se pasaba:
        # `--check-params --json otro.json` medía en silencio el del repo y
        # salía verde aunque el catálogo señalado estuviera roto (AP-44).
        result = check_params(args.json)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        sys.exit(0 if result["ok"] else 1)

    if args.check_contracts:
        result = check_contracts(args.spec)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        sys.exit(0 if result["ok"] else 1)

    if args.stats:
        print(f"Tools en catálogo Python: {len(TOOLS_CATALOG)}")
        print(f"Grupos: {len(GROUPS)}")
        for grp, names in GROUPS.items():
            print(f"  {grp}: {len(names)} tools")
        sys.exit(0)

    if args.sync:
        path = sync_to_json(args.output)
        print(f"Catálogo JSON generado: {path}")
        print(f"  Tools: {len(TOOLS_CATALOG)}")
        print(f"  Grupos: {len(GROUPS)}")
        sys.exit(0)

    if args.check:
        result = check_sync(args.json)
        if result["ok"]:
            print("OK: El JSON está sincronizado con el catálogo Python.")
            sys.exit(0)
        else:
            print("DESINCRONIZADO:")
            for d in result["diffs"]:
                print(f"  - {d}")
            if result["missing_in_json"]:
                print(f"  Herramientas en Python que faltan en JSON: {', '.join(result['missing_in_json'])}")
            if result["missing_in_py"]:
                print(f"  Herramientas en JSON que faltan en Python: {', '.join(result['missing_in_py'])}")
            sys.exit(1)

    parser.print_help()


def _run_cli():
    """Bound this CLI without changing its legacy output or vault independence.

    The catalog does not spawn descendants. Terminating and reaping its worker
    prevents delayed writes, but cannot undo a sync already started before the
    deadline. Imported callers retain the existing synchronous main function.
    """
    import subprocess
    from vault_entorno import leer

    limit = leer("VAULT_TOOL_TIMEOUT")
    stdout_stream, stderr_stream = sys.stdout, sys.stderr
    worker = (
        # `-c` puts the cwd first on sys.path; drop it before any import so a
        # caller's cwd cannot shadow runpy, json or the toolkit packages.
        "import sys; getattr(sys.flags,'safe_path',False) or sys.path.pop(0); "
        "import runpy; p=sys.argv.pop(1); "
        # A Windows console and a redirected pipe can choose different codecs.
        # Transfer each parent's stream contract, not just interpreter flags.
        f"sys.stdout.reconfigure(encoding={getattr(stdout_stream, 'encoding', None) or 'utf-8'!r},"
        f"errors={getattr(stdout_stream, 'errors', None) or 'strict'!r}); "
        f"sys.stderr.reconfigure(encoding={getattr(stderr_stream, 'encoding', None) or 'utf-8'!r},"
        f"errors={getattr(stderr_stream, 'errors', None) or 'backslashreplace'!r}); "
        "sys.path.insert(0,str(__import__('pathlib').Path(p).parent)); "
        "sys.argv[0]=p; runpy.run_path(p,run_name='__catalog_worker__')"
    )
    command = [sys.executable, "-X", f"utf8={sys.flags.utf8_mode}",
               "-c", worker, str(Path(__file__).resolve()), *sys.argv[1:]]
    process = None
    try:
        process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        stdout, stderr = process.communicate(timeout=limit)
    except (subprocess.TimeoutExpired, KeyboardInterrupt, OSError) as exc:
        if process is not None:
            process.kill()
            process.communicate()
        from vault_errors import emit_error

        interrupted = isinstance(exc, KeyboardInterrupt)
        code = ("INTERRUPTED" if interrupted else "TOOL_TIMEOUT"
                if isinstance(exc, subprocess.TimeoutExpired) else "INTERNAL_ERROR")
        error = emit_error(
            "vault_mcp_catalog", code,
            "Catalog execution did not complete. The worker has stopped; "
            "check any sync output before retrying.",
            args={"timeout_seconds": limit, "reintentar": False},
        )
        print(json.dumps(error, ensure_ascii=True))
        return 130 if interrupted else 1
    # Relay raw bytes: the legacy child owns encoding and newline translation.
    sys.stdout.buffer.write(stdout)
    sys.stdout.buffer.flush()
    sys.stderr.buffer.write(stderr)
    sys.stderr.buffer.flush()
    return process.returncode


if __name__ == "__catalog_worker__":
    main()
elif __name__ == "__main__":
    sys.exit(_run_cli())
