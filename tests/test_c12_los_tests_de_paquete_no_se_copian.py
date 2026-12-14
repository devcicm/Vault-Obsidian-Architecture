# -*- coding: utf-8 -*-
"""C-12: los tests de paquete no se copian: uno parametrizado los recorre.

79 de los 108 paquetes de norma tenían el MISMO test copiado (los dos
canónicos: «el catálogo sirve la entrada del paquete» y «las tools que
declara existen»), y todos menos 29 eran eso y nada más: 98,7 KB de
repetición sobre 145 KB. Copiar un test para no escribir un parametrizado es
la forma de tener cobertura aparente y ninguna: el contenido no distinguía
una norma de otra.

Aquí está el parametrizado: recorre TODOS los paquetes y comprueba, para
cada uno, lo que la copia comprobaba. La cobertura no baja (los 108
paquetes se miden igual, y ahora también los que la plantilla no distinguía
de su vecino); lo que baja es la repetición: 79 ficheros y 98,7 KB menos.

El `test_*.py` del paquete deja de ser obligatorio: lo ejecuta este
parametrizado (y `tests/test_normas_paquete.py` para los que tienen tests
propios). Exigirlo obligaba a copiar la plantilla 79 veces.
"""

import ast
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
NORMAS = ROOT / "normas"

import vault_norms_catalog as cat  # noqa: E402
import vault_grafo_import as gi  # noqa: E402


def _paquetes():
    return sorted(p for p in NORMAS.iterdir()
                  if p.is_dir() and not p.name.startswith(("_", ".")))


def _entrada_del_paquete(paquete: Path) -> dict:
    arbol = ast.parse((paquete / "norma.py").read_text(encoding="utf-8"))
    return next(ast.literal_eval(n.value) for n in arbol.body
                if isinstance(n, ast.Assign) and n.targets[0].id == "NORMA")


@pytest.mark.parametrize("paquete", _paquetes(), ids=lambda p: p.name)
def test_el_catalogo_sirve_la_entrada_del_paquete(paquete):
    assert cat.norma_por_codigo(paquete.name) == _entrada_del_paquete(paquete)


@pytest.mark.parametrize("paquete", _paquetes(), ids=lambda p: p.name)
def test_las_tools_que_declara_existen(paquete):
    norma = _entrada_del_paquete(paquete)
    for campo in ("tools_enforcing", "tools_detecting", "tools_del_patron"):
        for tool in norma.get(campo, []):
            # «vault_x (guard …)» o «vault_io.atomic_write_text»: el módulo es
            # el primer token hasta el punto.
            modulo = tool.split()[0].split(".")[0]
            assert gi.fuente_de(modulo).is_file(), (paquete.name, tool)


def test_no_quedan_copias_de_la_plantilla():
    """La regla que evita que vuelva: dos paquetes no pueden tener el mismo
    test (salvo el nombre de la norma)."""
    import re

    firmas = {}
    for paquete in _paquetes():
        for fichero in sorted(paquete.glob("test_*.py")):
            arbol = ast.parse(fichero.read_text(encoding="utf-8"))
            cuerpos = []
            for nodo in ast.walk(arbol):
                if isinstance(nodo, (ast.FunctionDef, ast.AsyncFunctionDef)) \
                        and nodo.name.startswith("test_"):
                    cuerpo = ast.dump(
                        ast.Module(body=nodo.body, type_ignores=[]))
                    # el código de la norma es lo ÚNICO que puede cambiar
                    cuerpos.append(re.sub(r"[A-Z]{2,3}-\d+", "CODE", cuerpo))
            firma = "|".join(cuerpos)
            if firma in firmas:
                pytest.fail(
                    f"{paquete.name}/{fichero.name} repite el test de "
                    f"{firmas[firma]}: la plantilla no vuelve (C-12)")
            firmas[firma] = f"{paquete.name}/{fichero.name}"
