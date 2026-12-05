"""Presupuesto de contexto de los ficheros que un agente lee en cada sesión.

PAT-9 posee el concepto: el esquema del agente tiene un techo de líneas porque
un documento largo se lee en diagonal. `vault_preferences` lo aplica a los
adaptadores que genera para un vault (120 líneas). Este registro aplica el
mismo criterio a los dos ficheros raíz de **este repo**, que se leen en cada
sesión y no se generan desde un vault.

Los límites son datos, no prosa: `vault_doc_counts` los mide en la puerta
`conteos`. El máximo es duro; el mínimo y el nominal se publican como aviso.
Un mínimo duro obligaría a rellenar texto, que es el defecto contrario al que
se quiere evitar.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict

#: Relativo a la raíz del repositorio. `max_palabras` es el corte duro; el
#: nominal orienta la edición, no bloquea.
LIMITES: Dict[str, Dict[str, int]] = {
    "AGENTS.md": {
        "min_lineas": 60,
        "nominal_lineas": 150,
        "max_lineas": 200,
        "max_palabras": 2500,
    },
    "CLAUDE.md": {
        "min_lineas": 30,
        "nominal_lineas": 80,
        "max_lineas": 120,
        "max_palabras": 1600,
    },
}


def medir(raiz: Path) -> Dict[str, Dict[str, int]]:
    """Líneas, palabras y tokens aproximados de cada fichero de contexto."""
    salida: Dict[str, Dict[str, int]] = {}
    for rel in LIMITES:
        ruta = Path(raiz) / rel
        if not ruta.is_file():
            salida[rel] = {"existe": 0, "lineas": 0, "palabras": 0, "tokens": 0}
            continue
        texto = ruta.read_text(encoding="utf-8", errors="replace")
        salida[rel] = {
            "existe": 1,
            "lineas": len(texto.splitlines()),
            "palabras": len(texto.split()),
            "tokens": len(texto) // 4,
        }
    return salida


def evaluar(raiz: Path) -> Dict[str, Any]:
    """PAT-9 aplicado a los ficheros raíz: máximo duro, mínimo/nominal aviso."""
    medidas = medir(raiz)
    violaciones = []
    avisos = []
    for rel, limite in LIMITES.items():
        m = medidas[rel]
        if not m["existe"]:
            violaciones.append({"file": rel, "reason": "missing"})
            continue
        if m["lineas"] > limite["max_lineas"]:
            violaciones.append({
                "file": rel, "reason": "max_lineas",
                "value": m["lineas"], "limit": limite["max_lineas"],
            })
        if m["palabras"] > limite["max_palabras"]:
            violaciones.append({
                "file": rel, "reason": "max_palabras",
                "value": m["palabras"], "limit": limite["max_palabras"],
            })
        if m["lineas"] < limite["min_lineas"]:
            avisos.append({
                "file": rel, "reason": "min_lineas",
                "value": m["lineas"], "limit": limite["min_lineas"],
            })
        elif m["lineas"] > limite["nominal_lineas"]:
            avisos.append({
                "file": rel, "reason": "nominal_lineas",
                "value": m["lineas"], "limit": limite["nominal_lineas"],
            })
    return {
        "ok": not violaciones,
        "patron": "PAT-9",
        "limits": LIMITES,
        "files": medidas,
        "violations": violaciones,
        "warnings": avisos,
    }
