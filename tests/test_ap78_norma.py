"""AP-78 desde su paquete: la entrada que sirve el catálogo es la de aquí.

Sin fixtures: lo ejecuta `tests/test_normas_paquete.py`, que es lo que corren
la CI y el `Makefile`, y también `pytest normas/`.
"""

import ast
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent


def _norma():
    arbol = ast.parse((RAIZ / "normas" / "AP-78" / "norma.py").read_text(encoding="utf-8"))
    return next(ast.literal_eval(n.value) for n in arbol.body
                if isinstance(n, ast.Assign) and n.targets[0].id == "NORMA")








def test_ap78_la_distincion_con_ap65_es_simetrica():
    from vault_norms_catalog import norma_por_codigo

    assert "AP-65" in _norma()["distinguido_de"]
    assert "AP-78" in norma_por_codigo("AP-65")["distinguido_de"]
