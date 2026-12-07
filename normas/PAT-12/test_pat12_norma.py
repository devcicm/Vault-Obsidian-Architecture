"""PAT-12 desde su paquete: la entrada que sirve el catálogo es la de aquí.

Sin fixtures: lo ejecuta `tests/test_normas_paquete.py`, que es lo que corren
la CI y el `Makefile`, y también `pytest normas/`.
"""

import ast
import json
import os
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
for _ruta in (RAIZ / "scripts", RAIZ):
    if str(_ruta) not in sys.path:
        sys.path.insert(0, str(_ruta))


def _norma():
    arbol = ast.parse((Path(__file__).parent / "norma.py").read_text(encoding="utf-8"))
    return next(ast.literal_eval(n.value) for n in arbol.body
                if isinstance(n, ast.Assign) and n.targets[0].id == "NORMA")


def test_pat12_el_catalogo_sirve_la_entrada_del_paquete():
    import vault_norms_catalog

    assert vault_norms_catalog.norma_por_codigo("PAT-12") == _norma()


def test_pat12_las_tools_que_declara_existen():
    import vault_grafo_import

    norma = _norma()
    for campo in ("tools_enforcing", "tools_detecting", "tools_del_patron"):
        for tool in norma.get(campo, []):
            modulo = tool.split()[0].split(".")[0]
            assert vault_grafo_import.fuente_de(modulo).is_file(), tool


def test_pat12_no_declara_una_herencia_imposible():
    """`distinguido_de` que nombra una norma que no existe es ruido."""
    from vault_norms_catalog import NORM_CATALOG

    norma = _norma()
    conocidos = {n["code"] for n in NORM_CATALOG}
    for code in norma.get("distinguido_de", {}):
        assert code in conocidos, code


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
        env = {**os.environ, "VAULT_ROOT": str(raiz), "VAULT_STRICT_ROOT": "1",
               "PYTHONIOENCODING": "utf-8"}
        p = subprocess.run(
            [sys.executable, str(RAIZ / "scripts" / "vault_write.py"),
             "--folder", "19_Audits", "--title", "auditoria-corta",
             "--content", cuerpo, "--tags", "prueba", "--agent", "test",
             "--shape", "auditoria"],
            env=env, cwd=str(RAIZ / "scripts"), capture_output=True,
            text=True, encoding="utf-8", timeout=300,
        )
        texto = p.stdout.strip()
        salida = json.loads(texto[texto.index("{"):]) if "{" in texto else {}
        assert salida.get("ok") is True, salida
        presupuesto = salida.get("shape_review", {}).get("presupuesto", {})
        assert presupuesto.get("estado") == "bajo", presupuesto
