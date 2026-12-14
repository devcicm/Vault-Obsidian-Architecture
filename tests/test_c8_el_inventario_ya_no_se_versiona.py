# -*- coding: utf-8 -*-
"""C-8, segunda parte: el inventario maestro deja de versionarse.

S-5 del inventario de slop: `audits/architecture/inventario-maestro.yaml`
(1,3 MB) y su grafo eran la foto de un árbol de 663 commits atrás. Versionarlos
cuestaba 1,5 MB por una foto rancia que además daba verde por construcción:
los tests que los miden leían ese artefacto rancio.

La salida: el inventario y el grafo se generan (su dueño es
`generar_inventario.py`, ~20 s), los tests que los miden generan los suyos, y
el informe que los deriva los genera si no están. Nada depende de un
artefacto que no se versiona.
"""

import importlib.util
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
INVENTARIO = "audits/architecture/inventario-maestro.yaml"
GRAFO = "audits/architecture/grafo-trazabilidad.json"


def _versionado(ruta: str) -> bool:
    p = subprocess.run(["git", "ls-files", "--error-unmatch", ruta],
                       cwd=str(ROOT), capture_output=True, text=True,
                       encoding="utf-8")
    if p.returncode not in (0, 1):
        pytest.skip("git no disponible en este entorno")
    return p.returncode == 0


def test_el_inventario_ya_no_se_versiona():
    assert not _versionado(INVENTARIO), (
        "el inventario maestro sigue versionado: es la foto de un árbol rancio "
        "y pesa 1,3 MB (C-8)"
    )


def test_el_grafo_ya_no_se_versiona():
    assert not _versionado(GRAFO), (
        "el grafo de trazabilidad es hermano del inventario y deja de "
        "versionarse con él (C-8)"
    )


def test_el_informe_genera_las_fuentes_que_faltan(tmp_path, monkeypatch):
    """`generar_informe.py` deriva del inventario: si no está, su dueño lo
    genera. En un clon limpio el informe se puede construir."""
    spec = importlib.util.spec_from_file_location(
        "generar_informe_c8", ROOT / "audits" / "architecture" / "generar_informe.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    # BASE en un tmp: las fuentes "faltan" y el generador debe crearlas.
    monkeypatch.setattr(mod, "BASE", tmp_path)
    generador = tmp_path / "generar_inventario.py"
    generador.write_text(
        "import json, sys\n"
        "from pathlib import Path\n"
        "salida = Path(sys.argv[sys.argv.index('--salida-dir') + 1])\n"
        "salida.mkdir(parents=True, exist_ok=True)\n"
        "(salida / 'inventario-maestro.yaml').write_text('recursos: []\\n')\n"
        "(salida / 'grafo-trazabilidad.json').write_text('{\"relaciones\": []}\\n')\n"
        "print('{}')\n",
        encoding="utf-8")
    mod._asegurar_fuentes_generadas()
    assert (tmp_path / "inventario-maestro.yaml").is_file()
    assert (tmp_path / "grafo-trazabilidad.json").is_file()


def test_el_inventario_ignorado_por_git():
    ignorar = (ROOT / ".gitignore").read_text(encoding="utf-8")
    assert INVENTARIO in ignorar, "el inventario tiene que estar en .gitignore"
    assert GRAFO in ignorar, "el grafo tiene que estar en .gitignore"


@pytest.mark.parametrize("derivado", [
    "audits/architecture/divergencias-archify.md",
    "audits/architecture/hallazgos-qg02.md",
    "audits/architecture/trazabilidad-qg.md",
    "audits/architecture/deuda-inconsistencias.md",
    "audits/architecture/estado-y-trazabilidad.md",
])
def test_el_informe_derivado_tampoco_se_versiona(derivado):
    """Los .md que deriva `generar_informe.py` del inventario son tan
    derivados como él: versionarlos congelaba un informe rancia."""
    assert not _versionado(derivado), (
        f"{derivado} es derivado del inventario y no se versiona (C-8)"
    )
