"""PAT-12 desde su paquete: la entrada que sirve el catálogo es la de aquí.

Sin fixtures: lo ejecuta `tests/test_normas_paquete.py`, que es lo que corren
la CI y el `Makefile`, y también `pytest normas/`.
"""

import ast
import json
import os
import subprocess
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent


def _norma():
    arbol = ast.parse((RAIZ / "normas" / "PAT-12" / "norma.py").read_text(encoding="utf-8"))
    return next(ast.literal_eval(n.value) for n in arbol.body
                if isinstance(n, ast.Assign) and n.targets[0].id == "NORMA")








def test_pat12_el_presupuesto_vive_en_su_dueno_y_es_coherente():
    """El presupuesto es el de `redaccion.py`: coherente en las formas."""
    from vault.kernel.redaccion import ESPECIFICACIONES_FORMA

    assert len(ESPECIFICACIONES_FORMA) >= 14
    for forma, spec in ESPECIFICACIONES_FORMA.items():
        p = spec["presupuesto"]
        assert p["min_lineas"] < p["nominal_lineas"] < p["max_lineas"], forma
        assert p["min_palabras"] < p["nominal_palabras"] < p["max_palabras"], forma


def test_pat12_el_veredicto_es_informativo():
    """Bajo el mínimo la tool NO rechaza: informa en `shape_review`.

    Sin fixtures a propósito: `tests/test_normas_paquete.py` llama esta
    función sin argumentos y el paquete se ejecuta igual desde ahí que con
    `pytest normas/`.
    """
    import tempfile

    with tempfile.TemporaryDirectory() as tmp:
        raiz = Path(tmp)
        (raiz / "00_System").mkdir(parents=True)
        (raiz / "19_Audits").mkdir()
        cuerpo = "\n".join(
            ["# Auditoria", "", "## Alcance", ""]
            + [f"linea {i} con contenido suficiente para el gate generico."
               for i in range(5)]
        )
        import apoyo

        corrida = apoyo.correr_tool(
            "vault_write",
            "--folder", "19_Audits", "--title", "auditoria-corta",
            "--content", cuerpo, "--tags", "prueba", "--agent", "test",
            "--shape", "auditoria",
            vault=raiz, cwd=str(RAIZ / "scripts"), timeout=300)
        texto = corrida.stdout.strip()
        salida = json.loads(texto[texto.index("{"):]) if "{" in texto else {}
        assert salida.get("ok") is True, salida
        presupuesto = salida.get("shape_review", {}).get("presupuesto", {})
        assert presupuesto.get("estado") == "bajo", presupuesto
