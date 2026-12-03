#!/usr/bin/env python3
"""vault_silencio — nada se omite sin un campo que lo diga (RDD-23, ADR-0019).

## De dónde sale

RDD-23 pide que ninguna tool resuelva, omita ni oculte algo en silencio. El
barrido que lo midió (2026-12-03) contó 308 `except` cuyo cuerpo solo hace
`pass`, `continue` o `return` vacío. Seis eran opacos de verdad:
`vault_move --impact` contaba de menos los enlaces entrantes al saltar una nota
ilegible, `vault_context_pack` perdía alias y `contradicts`, `vault_ingest`
tiraba citas del paquete. Los seis se corrigieron con un campo
(`unreadable_notes`, `pack_notes_dropped`, `ap25_warning`…). Este guard
impide que entre un séptimo.

## Qué se mide, exactamente

Un handler es **silencioso** cuando todo su cuerpo es `pass`, `continue`,
`break` o un `return` de nada (`None`, `False`, `""`, `0`, `[]`, `{}`, `()`).
Hay dos salidas:

1. El handler deja rastro: añade a una lista, escribe un campo del sobre o
   avisa. Entonces su cuerpo ya no es vacío y el guard no lo ve.
2. El silencio es legítimo y se declara en la línea del `except` (o en la del
   cuerpo) con `# silencio: <motivo>`. Motivos: los de `MOTIVOS`.

Lo que no sale por ninguna de las dos se compara contra la baseline, que solo
puede encoger.

## Qué NO demuestra el verde

Que el campo escrito sea el correcto, o que el motivo declarado sea verdad: un
`# silencio: default` sobre un opaco real se ve en revisión, no aquí. Tampoco
ve un silencio escrito de otra forma (un `except` que asigna un valor por
defecto y sigue). Mide la forma más común del hueco, no todas.

    python scripts/vault_silencio.py --check --strict
    python scripts/vault_silencio.py --freeze     # solo puede encoger
"""

import argparse
import ast
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List

sys.path.insert(0, str(Path(__file__).parent))

import vault_baseline
from vault_arch import arboles_medidos, clave_de_modulo
from vault_errors import emit_error, wrap_main
from vault_firma_sitio import firmar_todos, mapa_de_qualnames

BASELINE = Path(__file__).parent / "silencio-baseline.json"
NORMA = "AP-37"

#: Motivos con los que un silencio es legítimo. `limpieza`: el fallo no toca
#: el resultado (cerrar, borrar un temporal, soltar un lock). `default`: la
#: ausencia es el valor esperado y el sobre ya lo refleja (un fichero opcional
#: que no existe). Un motivo nuevo es una fila aquí, con su porqué en el ADR.
MOTIVOS = ("limpieza", "default")

_RE_DECLARADO = re.compile(r"#\s*silencio:\s*([\w-]+)")
_VACIOS = (None, False, "", 0)


def _vacio(nodo: ast.stmt) -> bool:
    if isinstance(nodo, (ast.Pass, ast.Continue, ast.Break)):
        return True
    if isinstance(nodo, ast.Expr) and isinstance(nodo.value, ast.Constant):
        return True  # un docstring o `...` no deja rastro
    if isinstance(nodo, ast.Return):
        v = nodo.value
        if v is None:
            return True
        if isinstance(v, ast.Constant):
            return v.value in _VACIOS  # `True` no: vale 1
        if isinstance(v, (ast.List, ast.Tuple, ast.Set)):
            return not v.elts
        if isinstance(v, ast.Dict):
            return not v.keys
    return False


def silencioso(handler: ast.ExceptHandler) -> bool:
    """Todo el cuerpo del handler calla: no deja rastro en ninguna parte."""
    return all(_vacio(s) for s in handler.body)


def motivo(handler: ast.ExceptHandler, lineas: List[str]) -> str:
    """El motivo declarado con `# silencio:`, o `""` si no hay."""
    fin = max(getattr(s, "end_lineno", s.lineno) for s in handler.body)
    for n in range(handler.lineno, fin + 1):
        m = _RE_DECLARADO.search(lineas[n - 1]) if n - 1 < len(lineas) else None
        if m:
            return m.group(1)
    return ""


def _medidos() -> List[Path]:
    """Los árboles de `vault_arch`, sin el meta-toolkit (ADR-0019, alcance)."""
    return [p for p in arboles_medidos() if "meta_toolkit" not in p.parts]


def offenders() -> List[Dict[str, Any]]:
    """Handlers silenciosos sin un motivo válido declarado."""
    fuera: List[Dict[str, Any]] = []
    for path in _medidos():
        texto = path.read_text(encoding="utf-8", errors="replace")
        try:
            arbol = ast.parse(texto)
        except SyntaxError:  # silencio: default
            continue
        lineas = texto.splitlines()
        nombre = clave_de_modulo(path)
        qualnames = mapa_de_qualnames(arbol)
        encontrados = []
        for nodo in ast.walk(arbol):
            if isinstance(nodo, ast.ExceptHandler) and silencioso(nodo):
                declarado = motivo(nodo, lineas)
                if declarado not in MOTIVOS:
                    encontrados.append((nodo, declarado))
        encontrados.sort(key=lambda par: par[0].lineno)
        firmas = firmar_todos((nombre, qualnames.get(id(h), ""), h) for h, _ in encontrados)
        for (handler, declarado), firma in zip(encontrados, firmas):
            fila = {
                "firma": firma,
                "module": nombre,
                "line": handler.lineno,
                "site": f"{nombre}:{handler.lineno}",  # informativo
                "catches": ast.unparse(handler.type) if handler.type else "bare",
            }
            if declarado:
                fila["unknown_reason"] = declarado
            fuera.append(fila)
    return fuera


DESCRIPCION = (
    "Handlers `except` cuyo cuerpo solo hace pass/continue/break/return vacío "
    "y no declaran `# silencio: <motivo>` (RDD-23, ADR-0019). Indexada por "
    "firma de sitio, no por línea. Esta lista solo puede ENCOGER: cada revisión "
    "corrige el opaco con un campo del sobre o declara el motivo legítimo."
)


def check() -> Dict[str, Any]:
    actuales = offenders()
    firmas = {o["firma"] for o in actuales}
    base = vault_baseline.firmas(BASELINE, "sitios", NORMA)
    nuevos, resueltos = vault_baseline.comparar(firmas, base)
    por_firma = {o["firma"]: o for o in actuales}
    return {
        "ok": not nuevos,
        "tool": "vault_silencio",
        "norm": NORMA,
        "action": "check",
        "reasons_allowed": list(MOTIVOS),
        "sites_total": len(actuales),
        "baseline_size": len(base),
        "new_sites": [por_firma[f]["site"] for f in nuevos],
        "new_signatures": nuevos,
        "unknown_reasons": sorted({o["site"] + " → " + o["unknown_reason"]
                                   for o in actuales if "unknown_reason" in o}),
        "resolved_since_baseline": resueltos,
        "hint": (
            "Un except silencioso nuevo se salda de dos formas: que deje rastro "
            "(un campo del sobre como unreadable_notes, skipped, incomplete, "
            "<norma>_warning o un aviso en warnings) o que declare en su línea "
            "`# silencio: limpieza` o `# silencio: default`. Verde aquí no prueba "
            "que el motivo sea cierto: eso se revisa."
        ),
    }


def freeze(admitir_nuevos: bool = False) -> Dict[str, Any]:
    firmas = sorted({o["firma"] for o in offenders()})
    base = vault_baseline.firmas(BASELINE, "sitios", NORMA)
    nuevos = sorted(set(firmas) - base)
    if nuevos and not admitir_nuevos:
        return vault_baseline.negativa(
            "vault_silencio", "freeze", "new_sites", nuevos,
            "Deja rastro en el sobre o declara `# silencio: <motivo>`. Si de "
            "verdad hay que congelar deuda nueva, `--freeze --admitir-nuevos` "
            "la lista aquí.")
    vault_baseline.escribir(BASELINE, "sitios", NORMA, DESCRIPCION, firmas,
                            extra={"schema": 2})
    return {"ok": True, "tool": "vault_silencio", "action": "freeze",
            "frozen": len(firmas),
            "admitted_new": nuevos if admitir_nuevos else []}


def main() -> int:
    ap = argparse.ArgumentParser(
        description="vault_silencio — except que omite sin decirlo (RDD-23)", allow_abbrev=False)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--strict", action="store_true")
    ap.add_argument("--freeze", action="store_true")
    ap.add_argument("--admitir-nuevos", action="store_true")
    args = ap.parse_args()

    if args.freeze and args.check:
        env = emit_error("vault_silencio", "CONFLICTING_ARGS",
                         "--freeze y --check piden cosas distintas: o mide o congela",
                         pista="elige uno")
        print(json.dumps(env, ensure_ascii=False))
        return 1

    r = freeze(args.admitir_nuevos) if args.freeze else check()
    print(json.dumps(r, ensure_ascii=False))
    return 1 if args.strict and not r["ok"] else 0


if __name__ == "__main__":
    sys.exit(wrap_main(main, "vault_silencio"))
