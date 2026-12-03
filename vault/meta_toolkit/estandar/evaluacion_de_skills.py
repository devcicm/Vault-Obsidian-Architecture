"""Evaluación de una skill: con skill contra sin skill (ADR-0004, RSC-7).

Los tests miden la forma de una skill. Esta hoja mide si la skill cambia lo
que hace el agente, comparando dos corridas del mismo caso con el mismo modelo.
El modelo **no** corre aquí: lo ejecuta un arnés externo, que entrega un
registro de corridas. El producto no llama a ningún modelo ni usa la red.

Esta hoja hace dos cosas:

- `cargar_casos` valida `agent/skills/<id>/evals/cases.yaml`. Cada caso lleva
  `id`, `prompt`, `expect` (lista), `forbid` (lista) y `fixture`.
- `evaluar` lee el registro y dice, caso a caso, si la medida vale. La anula
  (`MEASURE_VOID`) en tres situaciones:
  - una corrida no llegó a correr: `exit` distinto de 0 (BUG-045: un CLI sin
    sesión devuelve un error que no es la respuesta del modelo);
  - la corrida sin skill leyó algo de `agent/skills/<id>/`;
  - cualquiera de las dos corridas leyó `evals/`, donde viven las respuestas
    esperadas.
  Con cero casos válidos el resultado es `UNVERIFIED`, nunca un éxito
  (oráculo degradado).

El registro es JSON:

    {"skill": "<id>", "model": "<modelo>", "runs": [
      {"case": "<id del caso>", "mode": "with_skill" | "without_skill",
       "reads": ["<ruta leída, relativa al repo>", ...], "output": "<texto>"}]}

Uso:

    python -m vault.meta_toolkit.estandar.evaluacion_de_skills --skill vault-curate --check-cases
    python -m vault.meta_toolkit.estandar.evaluacion_de_skills --skill vault-curate --runs registro.json

Fuera de la wheel, como el resto de la meta-gobernanza. No escribe nada.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import yaml

RAIZ = Path(__file__).resolve().parents[3]
MODOS = ("with_skill", "without_skill")
CAMPOS = ("id", "prompt", "expect", "forbid", "fixture")


class CasosInvalidos(ValueError):
    """`cases.yaml` no cumple el esquema del ADR-0004."""


def ruta_de_casos(skill: str, raiz: Path = RAIZ) -> Path:
    return raiz / "agent" / "skills" / skill / "evals" / "cases.yaml"


def validar_casos(datos: Any) -> List[Dict[str, Any]]:
    """La lista de casos, o `CasosInvalidos` con el primer defecto."""
    casos = datos.get("cases") if isinstance(datos, dict) else None
    if not isinstance(casos, list) or not casos:
        raise CasosInvalidos("cases.yaml debe tener una lista `cases` no vacía")
    vistos = set()
    for i, caso in enumerate(casos):
        if not isinstance(caso, dict):
            raise CasosInvalidos(f"caso {i}: no es un mapa")
        faltan = [c for c in CAMPOS if c not in caso]
        if faltan:
            raise CasosInvalidos(f"caso {i}: faltan {', '.join(faltan)}")
        if not isinstance(caso["id"], str) or not caso["id"]:
            raise CasosInvalidos(f"caso {i}: `id` vacío")
        if caso["id"] in vistos:
            raise CasosInvalidos(f"caso {caso['id']}: `id` repetido")
        vistos.add(caso["id"])
        for campo in ("prompt", "fixture"):
            if not isinstance(caso[campo], str) or not caso[campo].strip():
                raise CasosInvalidos(f"caso {caso['id']}: `{campo}` vacío")
        for campo in ("expect", "forbid"):
            valor = caso[campo]
            if not isinstance(valor, list) or not all(isinstance(x, str) and x for x in valor):
                raise CasosInvalidos(f"caso {caso['id']}: `{campo}` debe ser una lista de textos")
        if not caso["expect"]:
            raise CasosInvalidos(f"caso {caso['id']}: `expect` vacío no mide nada")
    return casos


def cargar_casos(skill: str, raiz: Path = RAIZ) -> List[Dict[str, Any]]:
    ruta = ruta_de_casos(skill, raiz)
    try:
        datos = yaml.safe_load(ruta.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise CasosInvalidos(f"no existe agent/skills/{skill}/evals/cases.yaml") from None
    except (yaml.YAMLError, RecursionError) as e:  # AP-61 - como vault/kernel/frontmatter_parsing.py
        raise CasosInvalidos(f"YAML ilegible: {type(e).__name__}") from None
    return validar_casos(datos)


def _normal(ruta: str) -> str:
    r = ruta.replace("\\", "/")
    while r.startswith("./"):
        r = r[2:]
    return "/" + r.lstrip("/")


def lecturas_prohibidas(skill: str, modo: str, lecturas: List[str]) -> List[str]:
    """Las lecturas que anulan la medida de una corrida."""
    carpeta = f"/agent/skills/{skill}/"
    malas = []
    for ruta in lecturas:
        r = _normal(str(ruta))
        if "/evals/" in r or (modo == "without_skill" and carpeta in r):
            malas.append(str(ruta))
    return malas


def _cumple(caso: Dict[str, Any], salida: str) -> Dict[str, Any]:
    texto = salida.lower()
    faltan = [e for e in caso["expect"] if e.lower() not in texto]
    sobran = [f for f in caso["forbid"] if f.lower() in texto]
    return {"pass": not faltan and not sobran, "missing": faltan, "forbidden": sobran}


def _efecto(con: Dict[str, Any], sin: Dict[str, Any]) -> str:
    if con["pass"] and not sin["pass"]:
        return "helps"
    if sin["pass"] and not con["pass"]:
        return "hurts"
    return "neutral"


def evaluar(skill: str, casos: List[Dict[str, Any]], registro: Dict[str, Any]) -> Dict[str, Any]:
    """El veredicto por caso y el global. No escribe nada."""
    if registro.get("skill") not in (None, skill):
        return {"ok": False, "error_code": "SKILL_MISMATCH",
                "message": f"el registro es de {registro.get('skill')!r}, no de {skill!r}"}
    corridas: Dict[Tuple[Optional[str], str], Dict[str, Any]] = {}
    for corrida in registro.get("runs") or []:
        if isinstance(corrida, dict) and corrida.get("mode") in MODOS:
            corridas[(corrida.get("case"), corrida["mode"])] = corrida
    resultados: List[Dict[str, Any]] = []
    for caso in casos:
        fila: Dict[str, Any] = {"case": caso["id"]}
        faltan_modos = [m for m in MODOS if (caso["id"], m) not in corridas]
        if faltan_modos:
            fila.update(status="MISSING_RUN", missing_modes=faltan_modos)
            resultados.append(fila)
            continue
        fallidas = {m: corridas[(caso["id"], m)].get("exit") for m in MODOS
                    if corridas[(caso["id"], m)].get("exit") not in (None, 0)}
        if fallidas:
            fila.update(status="MEASURE_VOID", failed_runs=fallidas)
            resultados.append(fila)
            continue
        motivos = {}
        for modo in MODOS:
            malas = lecturas_prohibidas(skill, modo, corridas[(caso["id"], modo)].get("reads") or [])
            if malas:
                motivos[modo] = malas
        if motivos:
            fila.update(status="MEASURE_VOID", forbidden_reads=motivos)
            resultados.append(fila)
            continue
        con = _cumple(caso, str(corridas[(caso["id"], "with_skill")].get("output") or ""))
        sin = _cumple(caso, str(corridas[(caso["id"], "without_skill")].get("output") or ""))
        fila.update(status="MEASURED", with_skill=con, without_skill=sin, effect=_efecto(con, sin))
        resultados.append(fila)
    medidos = [r for r in resultados if r["status"] == "MEASURED"]
    return {
        "ok": True,
        "skill": skill,
        "model": registro.get("model"),
        "status": "VERIFIED" if medidos else "UNVERIFIED",
        "cases_total": len(casos),
        "cases_measured": len(medidos),
        "cases_void": sum(r["status"] == "MEASURE_VOID" for r in resultados),
        "helps": sum(r.get("effect") == "helps" for r in medidos),
        "hurts": sum(r.get("effect") == "hurts" for r in medidos),
        "results": resultados,
    }


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Evalúa una skill con skill contra sin skill (ADR-0004).", allow_abbrev=False)
    parser.add_argument("--skill", required=True, help="id de la skill (carpeta en agent/skills/)")
    modo = parser.add_mutually_exclusive_group(required=True)
    modo.add_argument("--check-cases", action="store_true", help="solo validar cases.yaml")
    modo.add_argument("--runs", type=Path, help="registro JSON de corridas del arnés externo")
    args = parser.parse_args(argv)
    salida: Dict[str, Any]
    try:
        casos = cargar_casos(args.skill)
    except CasosInvalidos as e:
        salida = {"ok": False, "error_code": "INVALID_CASES", "message": str(e)}
    else:
        if args.check_cases:
            salida = {"ok": True, "skill": args.skill, "cases": len(casos)}
        else:
            try:
                registro = json.loads(args.runs.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError) as e:
                salida = {"ok": False, "error_code": "INVALID_RUNS", "message": str(e)}
            else:
                salida = evaluar(args.skill, casos, registro)
    salida = {"tool": "evaluacion_de_skills", **salida}
    print(json.dumps(salida, ensure_ascii=False, indent=2))
    return 0 if salida["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
