"""ADR-0016, opción B (RDD-20): cada proceso del inventario tiene su test de cierre.

`docs/INVENTARIO-DE-PROCESOS.md` sigue siendo manual, pero un veredicto ya no
puede quedar sin medida: cada fila `P-NN` tiene al menos un módulo de tests que
lo declara con `PROCESOS = ("P-NN",)` y contiene tests. Un proceso nuevo sin
test de cierre, o un módulo que declara un proceso que el inventario no tiene,
rompe aquí.

La declaración se lee con `ast`, no con una búsqueda de texto: «P-11» también
nombra otras cosas en el repo (la recurrencia de bugs, por ejemplo).
"""

import ast
import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
INVENTARIO = RAIZ / "docs" / "INVENTARIO-DE-PROCESOS.md"
FILA = re.compile(r"^\|\s*(P-\d{2})\s*\|", re.M)


def procesos_del_inventario(texto: str) -> set:
    return set(FILA.findall(texto))


def procesos_declarados(carpeta: Path) -> dict:
    """{P-NN: [módulos]} de los módulos con `PROCESOS` y al menos un test."""
    salida: dict = {}
    for ruta in sorted(carpeta.glob("test_*.py")):
        arbol = ast.parse(ruta.read_text(encoding="utf-8"))
        tiene_tests = any(isinstance(n, ast.FunctionDef) and n.name.startswith("test_")
                          for n in arbol.body)
        for nodo in arbol.body:
            if (isinstance(nodo, ast.Assign) and tiene_tests
                    and any(isinstance(t, ast.Name) and t.id == "PROCESOS" for t in nodo.targets)):
                for p in ast.literal_eval(nodo.value):
                    salida.setdefault(p, []).append(ruta.name)
    return salida


def test_cada_proceso_del_inventario_tiene_su_test_de_cierre():
    inventario = procesos_del_inventario(INVENTARIO.read_text(encoding="utf-8"))
    assert len(inventario) >= 18, "el inventario no se pudo leer"
    declarados = procesos_declarados(Path(__file__).resolve().parent)
    assert sorted(inventario - set(declarados)) == [], "procesos sin test de cierre"
    assert sorted(set(declarados) - inventario) == [], "tests de un proceso que no existe"


def test_el_guard_ve_el_hueco_y_el_fantasma(tmp_path):
    (tmp_path / "test_a.py").write_text(
        'def test_x():\n    pass\n\nPROCESOS = ("P-01",)\n', encoding="utf-8")
    (tmp_path / "test_vacio.py").write_text('PROCESOS = ("P-02",)\n', encoding="utf-8")
    declarados = procesos_declarados(tmp_path)
    assert declarados == {"P-01": ["test_a.py"]}, "un módulo sin tests no cierra nada"
    inventario = procesos_del_inventario("| P-01 | a |\n| P-02 | b |\n")
    assert inventario - set(declarados) == {"P-02"}
