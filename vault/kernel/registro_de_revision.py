"""Registro de rondas de una revisión de código (RSC-2, plan 2026-11-30).

`vault_code_review` no recordaba nada entre rondas: la segunda revisión del
mismo cambio volvía a publicar los hallazgos de la primera, y nada cortaba un
bucle de revisiones que solo persiguen ruido. Con `--ledger <clave>`, cada
ronda se anota en `00_System/.review-ledger.jsonl` (solo añadir, con lock):

- como mucho `MAX_RONDAS` rondas por clave; la siguiente se rechaza con
  `REVIEW_ROUNDS_EXCEEDED` y no se anota;
- un hallazgo ya visto (en esta ronda o en una anterior) no se publica dos
  veces. Es el mismo si coincide el fichero, el código y la mayor parte de las
  palabras del mensaje (`UMBRAL_DE_SOLAPE`). La línea no cuenta: un cambio
  arriba en el fichero mueve el defecto sin cambiarlo. Dos defectos distintos
  del mismo código en el mismo fichero siguen siendo dos, porque su mensaje
  nombra cosas distintas;
- los hallazgos graves (`blocker`) llevan `verify: true`: antes de actuar
  sobre ellos, un agente nuevo intenta refutarlos (skill `vault-code-review`).

Usa las primitivas de `banderas.py`: lock por fichero y escritura atómica.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Set

from .escritura import escritura_atomica
from .fs import tomar_lock

__all__ = ["FICHERO", "MAX_RONDAS", "UMBRAL_DE_SOLAPE", "GRAVES", "palabras",
           "es_el_mismo", "consolidar", "registrar_ronda", "RondasAgotadas",
           "RegistroBloqueado"]

FICHERO = ".review-ledger.jsonl"
MAX_RONDAS = 3
#: Fracción de palabras compartidas (Jaccard) a partir de la cual dos mensajes
#: del mismo fichero y código describen el mismo defecto.
UMBRAL_DE_SOLAPE = 0.6
GRAVES = frozenset({"blocker"})
_LOCK_TIMEOUT = 10.0
_RE_PALABRA = re.compile(r"[^\W\d_]{3,}", re.UNICODE)


class RondasAgotadas(Exception):
    """La clave ya tiene `MAX_RONDAS` rondas."""


class RegistroBloqueado(Exception):
    """Otra ronda tiene el registro bloqueado."""


def palabras(texto: str) -> Set[str]:
    """Palabras de 3+ letras, en minúsculas. Los números (líneas) no cuentan."""
    return {p.lower() for p in _RE_PALABRA.findall(texto or "")}


def _huella(h: Dict[str, Any]) -> Dict[str, Any]:
    return {"file": str(h.get("file") or "").replace("\\", "/"),
            "code": str(h.get("code") or ""),
            "words": palabras(str(h.get("message") or ""))}


def es_el_mismo(a: Dict[str, Any], b: Dict[str, Any]) -> bool:
    ha, hb = _huella(a), _huella(b)
    if ha["file"] != hb["file"] or ha["code"] != hb["code"]:
        return False
    union = ha["words"] | hb["words"]
    if not union:
        return True
    return len(ha["words"] & hb["words"]) / len(union) >= UMBRAL_DE_SOLAPE


def consolidar(hallazgos: Iterable[Dict[str, Any]],
               vistos: Iterable[Dict[str, Any]] = ()) -> Dict[str, Any]:
    """Separa los hallazgos nuevos de los repetidos y marca los graves.

    Devuelve `{"new": [...], "repeated": n}`. Cada nuevo lleva `verify`.
    """
    previos: List[Dict[str, Any]] = list(vistos)
    nuevos: List[Dict[str, Any]] = []
    repetidos = 0
    for h in hallazgos:
        if any(es_el_mismo(h, v) for v in previos + nuevos):
            repetidos += 1
            continue
        nuevos.append({**h, "verify": h.get("severity") in GRAVES})
    return {"new": nuevos, "repeated": repetidos}


def _leer(ruta: Path) -> List[Dict[str, Any]]:
    if not ruta.is_file():
        return []
    filas = []
    for linea in ruta.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            obj = json.loads(linea)
        except json.JSONDecodeError:
            continue
        if isinstance(obj, dict) and obj.get("ledger"):
            filas.append(obj)
    return filas


def registrar_ronda(raiz: Path, clave: str, hallazgos: List[Dict[str, Any]],
                    *, cuando: str, agente: Optional[str] = None) -> Dict[str, Any]:
    """Anota una ronda de `clave` y devuelve lo que publica.

    Lanza `RondasAgotadas` si la clave ya tiene `MAX_RONDAS` rondas y
    `RegistroBloqueado` si no consigue el lock; en los dos casos no escribe.
    """
    ruta = raiz / "00_System" / FICHERO
    ruta.parent.mkdir(parents=True, exist_ok=True)
    lock = tomar_lock(ruta, _LOCK_TIMEOUT)
    if lock is None:
        raise RegistroBloqueado(str(ruta))
    with lock:
        previas = [f for f in _leer(ruta) if f["ledger"] == clave]
        if len(previas) >= MAX_RONDAS:
            raise RondasAgotadas(clave)
        vistos = [h for f in previas for h in f.get("findings", [])]
        res = consolidar(hallazgos, vistos)
        ronda = len(previas) + 1
        fila = {"ledger": clave, "round": ronda, "at": cuando, "agent": agente,
                "findings": [{k: h.get(k) for k in ("code", "severity", "file", "line",
                                                    "symbol", "message", "verify")}
                             for h in res["new"]],
                "repeated": res["repeated"]}
        prev = ruta.read_text(encoding="utf-8") if ruta.is_file() else ""
        if prev and not prev.endswith("\n"):
            prev += "\n"
        escritura_atomica(ruta, prev + json.dumps(fila, ensure_ascii=False) + "\n")
    return {"ledger": clave, "round": ronda, "max_rounds": MAX_RONDAS,
            "new": res["new"], "repeated": res["repeated"],
            "to_verify": sum(1 for h in res["new"] if h["verify"])}
