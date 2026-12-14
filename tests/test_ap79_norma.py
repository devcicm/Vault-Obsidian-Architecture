"""AP-79 desde su paquete: la entrada que sirve el catálogo es la de aquí.

Sin fixtures: lo ejecuta `tests/test_normas_paquete.py`, que es lo que corren
la CI y el `Makefile`, y también `pytest normas/`.
"""

import ast
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent


def _norma():
    arbol = ast.parse((RAIZ / "normas" / "AP-79" / "norma.py").read_text(encoding="utf-8"))
    return next(ast.literal_eval(n.value) for n in arbol.body
                if isinstance(n, ast.Assign) and n.targets[0].id == "NORMA")








def test_ap79_la_distincion_es_simetrica():
    from vault_norms_catalog import norma_por_codigo

    for code in ("AP-45", "AP-03", "CN-04"):
        assert code in _norma()["distinguido_de"], code
        assert "AP-79" in norma_por_codigo(code)["distinguido_de"], code


def test_ap79_es_audit_sin_penalizacion():
    """AP-79 reports notes to raise; it never weighs in the healthScore."""
    from vault_audit_catalog import PENALIZACIONES

    norma = _norma()
    assert norma["enforcement"] == "audit"
    assert norma["tools_enforcing"] == []
    assert all(p["norma"] != "AP-79" for p in PENALIZACIONES)
