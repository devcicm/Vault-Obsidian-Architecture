# -*- coding: utf-8 -*-
"""Ninguna norma declara en `distinguido_de` una norma que no existe.

C-12 (2026-12-13): el criterio estaba copiado en 12 paquetes (AP-68 a AP-77,
PAT-8, PAT-9 y PAT-10) —el mismo test, byte a byte salvo el código de la
norma—. El criterio no es de esas doce normas: es de todas. Ahora es un
parametrizado sobre el catálogo entero, y las copias desaparecieron.
"""

import pytest

from vault_norms_catalog import NORM_CATALOG


@pytest.mark.parametrize("codigo", sorted(n["code"] for n in NORM_CATALOG))
def test_ninguna_norma_declara_una_herencia_imposible(codigo):
    """`distinguido_de` que nombra una norma que no existe es ruido."""
    norma = next(n for n in NORM_CATALOG if n["code"] == codigo)
    conocidos = {n["code"] for n in NORM_CATALOG}
    for code in norma.get("distinguido_de", {}):
        assert code in conocidos, (codigo, code)
