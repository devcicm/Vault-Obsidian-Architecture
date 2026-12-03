#!/usr/bin/env python3
"""vault_blame_audit — AP-51: la tool no acusa al dato de su propio fallo.

El síntoma que originó esta norma salió al ejecutar contra un vault ajeno al
estándar (regla 7): tres tools declaraban notas "inválidas" que Obsidian leía
sin problema. La nota estaba bien. Lo que estaba mal era el criterio con el que
se la medía — frontmatter por regex línea a línea en vez de `yaml.safe_load`, y
wikilinks resueltos por `title:`, que Obsidian no mira. La tool falló, y el
veredicto que emitió señalaba al dato.

AP-44 cubre la mitad de arriba: verificar con el criterio del consumidor. Esta
norma cubre la de abajo, que es cómo el fallo llega a parecer un dato malo:

    try:
        fm = read_frontmatter(p) or {}
    except Exception:
        return []          # <- "esta nota no tiene aliases"

El llamante no puede distinguir ese `[]` de una nota que legítimamente no tiene
aliases. Un fallo de lectura se ha convertido en un hecho sobre el vault, y el
informe que lo agregue dirá que N notas carecen de aliases sin que eso sea
cierto. **No es lo mismo "no hay" que "no pude mirar".**

Lo que la norma NO prohíbe: capturar amplio y **exponer** el fallo.
`return {"ok": False, "error": ...}` es correcto — el llamante recibe la mala
noticia y decide. Lo que se prohíbe es devolver un vacío indistinguible de un
resultado legítimo.

    python scripts/vault_blame_audit.py --check    # sitios que se tragan el fallo
    python scripts/vault_blame_audit.py --strict   # exit 1 si la deuda CRECIÓ
    python scripts/vault_blame_audit.py --freeze   # recongela la baseline

## Por qué nace con baseline y no como guard duro

101 sitios en 48 módulos. Un guard que falla en 101 sitios se desactiva el
primer día, que es como mueren los guards — lo mismo que le pasó a AP-37, que
nació con 55 y llegó a 0. La baseline congela la deuda conocida y **solo puede
encoger**: `--strict` falla si aparece un sitio nuevo, no por los que ya había.

## Por qué se mide por AST y no por texto

Un detector que buscara la cadena `except Exception` contaría también los que
están en un comentario o en un docstring, y no vería la diferencia entre un
handler que devuelve `[]` y uno que devuelve `{"ok": False}` — que es justo la
distinción que la norma sostiene. Es el mismo error que AP-44 describe, cometido
en el guard: medir con el criterio propio en vez de con el del consumidor.
"""

import argparse
import ast
import json
import re
import sys
from pathlib import Path
from typing import Dict, List

sys.path.insert(0, str(Path(__file__).parent))

from vault_errors import emit_error, wrap_main
from vault_arch import arboles_medidos, clave_de_modulo
from vault_firma_sitio import (
    cargar_baseline,
    escribir_baseline,
    firmar_todos,
    mapa_de_qualnames,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = Path(__file__).resolve().parent
BASELINE_PATH = SCRIPTS_DIR / "blame-baseline.json"

#: Excepciones cuya captura no dice nada sobre qué salió mal. Capturar
#: `FileNotFoundError` es un criterio: el autor sabe qué está tolerando y por
#: qué. Capturar `Exception` es renunciar a saberlo, y por eso el vacío que se
#: devuelva después no puede sostener ningún veredicto.
AMPLIAS = {"Exception", "BaseException", "bare"}

#: Contenedores que, vacíos, son indistinguibles de un resultado legítimo.
_CONTENEDORES = (ast.List, ast.Dict, ast.Set, ast.Tuple)

#: Constantes con el mismo problema. `True` y `False` entran porque un
#: predicado que responde por el camino de fallo está afirmando algo que no
#: comprobó, en cualquiera de los dos sentidos.
_CONSTANTES = (None, "", 0, False, True)


def _constante_vacia(valor) -> bool:
    """¿Es `valor` una de `_CONSTANTES`, comparando también el tipo?

    `valor in _CONSTANTES` compara con `==`, y en Python `1 == True`: el
    `return 1` de `cli/vault_cli.main` —un código de salida— salía como vacío
    (medido el 2026-10-16). Un número cuenta solo si es cero; un `bool`,
    siempre.
    """
    if valor is None or isinstance(valor, bool):
        return True
    if isinstance(valor, (int, float, complex)):
        return valor == 0
    return valor in _CONSTANTES and isinstance(valor, str)

#: Constructores del envelope de error. Llamarlos y descartar lo que devuelven
#: deja el fallo en la traza y le da al llamante el vacío de siempre: es el
#: caso de `vault_context_pack._must_preferences` (auditoría del 2026-10-15),
#: que el detector no veía porque el handler ya no era solo un `return []`.
#: Hasta v41.9 un `log()` genérico no contaba: cualquier llamada suelta
#: sacaba al handler del detector, y un `log(); return []` que solo escribe en
#: stderr salía en verde. Desde v41.10 el criterio es si el fallo **llega al
#: llamante**, no si deja rastro: una llamada solo cuenta como exposición si
#: muta un contenedor (`_MUTADORES`) o si llama a una función del mismo módulo
#: que lo hace (`expositores`). Medido el 2026-10-17: los únicos sitios que el
#: criterio viejo absolvía y el nuevo no habría visto eran los once de
#: `vault_onboard`, que exponen por `_registrar_degradacion` → `degraded`.
_EMISORES_DE_ERROR = {"emit_error", "emit_fallo", "construir_error"}

#: Métodos que dejan el fallo en un contenedor que el llamante recibe.
_MUTADORES = {"append", "extend", "add", "update", "insert", "setdefault"}


def _vacio(valor) -> bool:
    """¿Este valor devuelto es un vacío? Una tupla de vacíos también lo es:
    `return {}, ""` era el punto ciego de la auditoría del 2026-10-15."""
    if valor is None:
        return True
    if isinstance(valor, ast.Constant) and _constante_vacia(valor.value):
        return True
    if isinstance(valor, _CONTENEDORES):
        elementos = getattr(valor, "elts", None)
        if elementos is None:
            elementos = getattr(valor, "keys", [])
        if not elementos:
            return True
        return isinstance(valor, ast.Tuple) and all(_vacio(e) for e in elementos)
    return False


def _error_descartado(sentencia: ast.stmt) -> bool:
    """`emit_error(...)` como sentencia suelta: el envelope se construye y se tira."""
    if not (isinstance(sentencia, ast.Expr) and isinstance(sentencia.value, ast.Call)):
        return False
    func = sentencia.value.func
    nombre = func.id if isinstance(func, ast.Name) else getattr(func, "attr", "")
    return nombre in _EMISORES_DE_ERROR


def _expone(nodo: ast.AST) -> bool:
    """¿Hay en `nodo` una mutación de contenedor o una asignación por subíndice?"""
    for n in ast.walk(nodo):
        if (isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
                and n.func.attr in _MUTADORES):
            return True
        if isinstance(n, ast.Assign) and any(isinstance(d, ast.Subscript) for d in n.targets):
            return True
    return False


def expositores(arbol: ast.AST) -> frozenset:
    """Funciones del módulo que dejan el fallo donde el llamante lo recibe."""
    return frozenset(f.name for f in ast.walk(arbol)
                     if isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef)) and _expone(f))


def _solo_rastro(sentencia: ast.stmt, expuestos: frozenset) -> bool:
    """Una llamada suelta que deja rastro sin que el fallo llegue al llamante."""
    if not (isinstance(sentencia, ast.Expr) and isinstance(sentencia.value, ast.Call)):
        return False
    func = sentencia.value.func
    if isinstance(func, ast.Attribute) and func.attr in _MUTADORES:
        return False
    return not (isinstance(func, ast.Name) and func.id in expuestos)


def handler_infringe(handler: ast.ExceptHandler, expuestos: frozenset = frozenset()) -> bool:
    """El criterio de AP-51 sobre un handler: el audit y sus tests usan este.

    Amplio, y su única salida es un vacío indistinguible —con o sin un
    `emit_error` descartado o un `log()` antes—. `expuestos` son las funciones
    del módulo que exponen el fallo (`expositores`).
    """
    if not (AMPLIAS & set(_tipos_capturados(handler))) or not handler.body:
        return False
    if not _es_vacio_indistinguible(handler.body[-1]):
        return False
    return all(_es_vacio_indistinguible(s) or _error_descartado(s)
               or _solo_rastro(s, expuestos) for s in handler.body)


def _es_vacio_indistinguible(sentencia: ast.stmt) -> bool:
    """¿Esta salida del handler es indistinguible de un resultado legítimo?"""
    if isinstance(sentencia, (ast.Pass, ast.Continue)):
        return True
    if not isinstance(sentencia, ast.Return):
        return False
    valor = sentencia.value
    return _vacio(valor)


def _tipos_capturados(handler: ast.ExceptHandler) -> List[str]:
    tipo = handler.type
    if tipo is None:
        return ["bare"]
    if isinstance(tipo, ast.Name):
        return [tipo.id]
    if isinstance(tipo, ast.Tuple):
        return [e.id for e in tipo.elts if isinstance(e, ast.Name)]
    return []


DESCRIPCION = (
    "Deuda conocida de handlers amplios que se tragan el fallo propio y "
    "devuelven un vacío indistinguible de un resultado legítimo. Indexada por "
    "firma de sitio (módulo::función::hash del código normalizado), no por "
    "línea: desplazar el sitio no lo convierte en deuda nueva. Esta lista solo "
    "puede ENCOGER."
)


def offenders() -> List[Dict]:
    """Handlers amplios cuya única salida es un vacío indistinguible.

    La clave es la **firma** del sitio y no un contador por módulo: una baseline
    por conteo se puede "saldar" arreglando un sitio y estrenando otro, que es
    exactamente la regresión que este audit existe para ver. `line` se conserva
    como dato informativo —sirve para ir al sitio— pero ya no es la identidad.
    """
    fuera = []
    for path in arboles_medidos():
        nombre = clave_de_modulo(path)
        if path.name == "vault_blame_audit.py":
            continue
        try:
            arbol = ast.parse(path.read_text(encoding="utf-8", errors="replace"))
        except SyntaxError:  # silencio: default
            continue
        qualnames = mapa_de_qualnames(arbol)
        expuestos = expositores(arbol)
        encontrados = []
        for handler in [n for n in ast.walk(arbol)
                        if isinstance(n, ast.ExceptHandler)]:
            if handler_infringe(handler, expuestos):
                encontrados.append((handler, _tipos_capturados(handler)))
        encontrados.sort(key=lambda par: par[0].lineno)
        firmas = firmar_todos(
            (nombre, qualnames.get(id(h), ""), h) for h, _ in encontrados
        )
        for (handler, tipos), firma in zip(encontrados, firmas):
            fuera.append({
                "firma": firma,
                "module": nombre,
                "line": handler.lineno,
                "site": f"{nombre}:{handler.lineno}",  # informativo
                "catches": ",".join(tipos),
            })
    return fuera


#: Un `catch` cuyo cuerpo solo tiene blancos o comentarios: en JS es el
#: `except Exception: pass` de arriba, y el AST de Python no lo ve.
_CATCH_JS = re.compile(
    r"catch\s*(?:\([^)]*\))?\s*\{((?:\s|/\*.*?\*/|//[^\n]*)*)\}", re.S)

#: Ficheros JS del repo que el detector mide. Lo que no es código del repo
#: —dependencias, artefactos de build, directorios ocultos— queda fuera.
_JS_SUFIJOS = {".mjs", ".js", ".cjs"}
_JS_FUERA = {"node_modules", "build", "dist"}


#: Literales de cadena JS (comillas simples, dobles y plantillas de una
#: línea) con escapes. G-6: un `"http://..."` antes del `catch` en la misma
#: línea se leía como comentario y el catch silencioso escapaba al guard.
_LITERAL_JS = re.compile(r"""'(?:[^'\\\n]|\\.)*'|"(?:[^"\\\n]|\\.)*"|`(?:[^`\\\n]|\\.)*`""")


def _sin_literales_js(prefijo: str) -> str:
    """El prefijo de línea con los literales de cadena vaciados."""
    return _LITERAL_JS.sub('""', prefijo)


def catch_silenciosos_js(raiz: Path = REPO_ROOT) -> List[Dict]:
    """AP-51 en la frontera JS: `catch` que se traga el fallo sin decir por qué.

    Hasta v41.2 el servidor MCP tenía once `catch (_) {}` y ningún guard los
    medía, porque `offenders()` solo lee Python. Aquí no hay baseline: la deuda
    se saldó entera antes de nacer el detector, así que **tolerancia cero**.

    Un `catch` vacío o con solo comentarios es legítimo cuando dice por qué con
    `AP-51:` en el comentario —caer a un error declarado, probar el siguiente
    candidato—. Lo que no se admite es el silencio sin motivo. Alcance
    declarado: es un detector por texto, así que salta las menciones en
    comentarios `//` de la misma línea pero no ve un `catch` que devuelva
    `[]` con cuerpo no vacío; eso sigue siendo cosa de revisión.
    """
    fuera: List[Dict] = []
    for path in sorted(raiz.rglob("*")):
        if path.suffix not in _JS_SUFIJOS or not path.is_file():
            continue
        relativa = path.relative_to(raiz)
        if any(p in _JS_FUERA or p.startswith(".") for p in relativa.parts[:-1]):
            continue
        texto = path.read_text(encoding="utf-8", errors="replace")
        for m in _CATCH_JS.finditer(texto):
            inicio_linea = texto.rfind("\n", 0, m.start()) + 1
            if "//" in _sin_literales_js(texto[inicio_linea:m.start()]):
                continue  # una mención en un comentario, no código
            if "AP-51:" in m.group(1):
                continue
            fuera.append({
                "file": relativa.as_posix(),
                "line": texto.count("\n", 0, m.start()) + 1,
                "code": m.group(0)[:80],
            })
    return fuera


def load_baseline() -> List[str]:
    """Las claves congeladas, ordenadas.

    superseded_by: `vault_firma_sitio.cargar_baseline`, que además devuelve el
    esquema y los datos crudos. Se conserva —no-derogación— porque su contrato
    (una lista de claves comparable con los sitios vivos) sigue siendo válido y
    hay consumidores que solo necesitan eso. Lo que cambió es qué **es** una
    clave: antes `módulo:línea`, ahora la firma del sitio.
    """
    firmas, _, _ = cargar_baseline(BASELINE_PATH)
    return sorted(firmas)


def scan() -> Dict:
    actuales = offenders()
    firmas = {o["firma"] for o in actuales}
    baseline, esquema, _ = cargar_baseline(BASELINE_PATH)

    if esquema < 2:
        return emit_error(
            "vault_blame_audit", "MIGRATION_REQUIRED",
            "La baseline está indexada por línea (esquema 1). Migra con "
            "`python scripts/vault_blame_audit.py --migrate` antes de auditar: "
            "leerla como vacía estrenaría la deuda entera como nueva.",
        )

    nuevos = sorted(firmas - baseline)      # deuda que CRECIÓ: es un fallo
    resueltos = sorted(baseline - firmas)   # deuda saldada: hay que recongelar
    js = catch_silenciosos_js()

    return {
        # `ok` solo mira los nuevos: la deuda histórica no bloquea, pero no crece.
        # La frontera JS no tiene baseline: cualquier sitio es un fallo.
        "ok": not nuevos and not js,
        "js_silent_catches": js,
        "tool": "vault_blame_audit",
        "norm": "AP-51",
        "schema": esquema,
        "offenders_total": len(actuales),
        "baseline_size": len(baseline),
        "modules_affected": len({o["module"] for o in actuales}),
        "new_offenders": nuevos,
        "resolved_since_baseline": resueltos,
        "offenders": actuales,
    }


def freeze(admitir_nuevos: bool = False) -> Dict:
    """Recongela. Se niega a congelar deuda nueva salvo que se le exija.

    Es la mitad que faltaba. Con el índice por línea, `--freeze` legítimo y
    `--freeze` que esconde deuda recién estrenada se tecleaban igual, y lo único
    que los separaba era que alguien verificase tres condiciones a mano. Ahora
    el desplazamiento ya no genera falsos nuevos, así que **un sitio nuevo es un
    sitio nuevo** y congelarlo exige decirlo en voz alta.
    """
    actuales = offenders()
    baseline, esquema, previos = cargar_baseline(BASELINE_PATH)
    firmas = {o["firma"] for o in actuales}
    nuevos = sorted(firmas - baseline)

    if nuevos and not admitir_nuevos and esquema >= 2:
        return emit_error(
            "vault_blame_audit", "DEBT_WOULD_GROW",
            f"{len(nuevos)} sitio(s) sin precedente en la baseline: congelarlos "
            f"aumentaría la deuda en silencio. Si es deliberado, "
            f"`--freeze --admitir-nuevos`. Sitios: {nuevos}",
        )

    sitios = [{"firma": o["firma"], "visto_en": o["site"]} for o in actuales]
    escribir_baseline(BASELINE_PATH, "AP-51", DESCRIPCION, sitios, previos)
    return {
        "ok": True,
        "tool": "vault_blame_audit",
        "frozen": len(sitios),
        "admitted_new": nuevos if admitir_nuevos else [],
        "path": str(BASELINE_PATH),
    }


def migrate() -> Dict:
    """Traduce la baseline v1 (por línea) a v2 (por firma), sin cambiar la deuda.

    Se niega si el conjunto de `módulo:línea` que ve ahora no coincide **exacto**
    con el congelado. Migrar sobre un árbol que ya divergía convertiría la
    traducción en una amnistía: la deuda nueva entraría en la v2 como si
    siempre hubiera estado ahí, y nadie podría distinguirlo después.
    """
    _, esquema, previos = cargar_baseline(BASELINE_PATH)
    if esquema >= 2:
        return {"ok": True, "tool": "vault_blame_audit",
                "already": True, "schema": esquema}

    actuales = offenders()
    v1_previa = sorted(s for s in previos.get("sites", []) if isinstance(s, str))
    v1_actual = sorted(o["site"] for o in actuales)
    if v1_previa != sorted(set(v1_actual)):
        return emit_error(
            "vault_blame_audit", "MIGRATION_MISMATCH",
            "La baseline v1 no coincide con lo que se mide ahora: "
            f"{len(v1_previa)} congelados vs {len(set(v1_actual))} actuales. "
            "Deja el árbol en verde con la v1 antes de migrar.",
        )

    sitios = [{"firma": o["firma"], "visto_en": o["site"]} for o in actuales]
    escribir_baseline(BASELINE_PATH, "AP-51", DESCRIPCION, sitios, previos)
    return {
        "ok": True, "tool": "vault_blame_audit", "migrated": len(sitios),
        "from_schema": esquema, "to_schema": 2, "path": str(BASELINE_PATH),
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="vault_blame_audit — AP-51: la tool culpa al dato de su propio fallo",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Ejemplos:

  python scripts/vault_blame_audit.py --check
  python scripts/vault_blame_audit.py --check --strict
  python scripts/vault_blame_audit.py --freeze     # tras saldar deuda

Qué cuenta como infracción:

  except Exception:      -> SI. El llamante no distingue ese [] de una nota
      return []             que legitimamente no tiene nada.

  except Exception as e: -> NO. Expone el fallo; el llamante decide.
      return {"ok": False, "error": str(e)}

  except FileNotFoundError:  -> NO. Es un criterio, no una renuncia a saber.
      return []
""",
        allow_abbrev=False,
    )
    parser.add_argument("--check", action="store_true",
                        help="Reporta el estado de la deuda")
    parser.add_argument("--strict", action="store_true",
                        help="Exit 1 si la deuda creció")
    parser.add_argument("--freeze", action="store_true",
                        help="Recongela la baseline tras saldar deuda")
    parser.add_argument("--admitir-nuevos", action="store_true",
                        help="Con --freeze: congela también sitios sin precedente")
    parser.add_argument("--migrate", action="store_true",
                        help="Traduce una baseline v1 (por línea) a v2 (por firma)")
    args = parser.parse_args()

    if args.migrate:
        resultado = migrate()
        print(json.dumps(resultado, ensure_ascii=False))
        return 0 if resultado.get("ok") else 1

    if args.freeze:
        resultado = freeze(admitir_nuevos=args.admitir_nuevos)
        print(json.dumps(resultado, ensure_ascii=False))
        return 0 if resultado.get("ok") else 1

    result = scan()
    print(json.dumps(result, ensure_ascii=False))
    if args.strict and not result["ok"]:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(wrap_main(main, "vault_blame_audit"))
