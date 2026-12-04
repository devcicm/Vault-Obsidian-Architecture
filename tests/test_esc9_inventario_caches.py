"""El inventario de cachés de ADR-0023 no puede pudrirse.

Regla del responsable (2026-12-03): toda caché o reserva de arranque está
gestionada y presente, no olvidada. Cada fila del inventario nombra un
fichero y un símbolo; si el código los quita o los mueve, este test falla
hasta que el inventario se ponga al día.
"""

import re
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
ADR = REPO / "docs" / "adr" / "0023-calentamiento-que-cambia-garantias.md"


def _filas():
    texto = ADR.read_text(encoding="utf-8")
    seccion = texto.split("## Inventario de cachés y reservas de arranque", 1)[1].split("\n## ", 1)[0]
    filas = []
    for linea in seccion.splitlines():
        celdas = [c.strip() for c in linea.strip().strip("|").split("|")]
        if len(celdas) == 6 and celdas[1].startswith("`"):
            filas.append((celdas[0], celdas[1].strip("`"), celdas[2].strip("`")))
    return filas


def test_el_inventario_tiene_filas():
    assert len(_filas()) >= 5


def test_cada_cache_inventariada_existe_en_su_fichero():
    faltan = []
    for nombre, fichero, simbolo in _filas():
        ruta = REPO / fichero
        if not ruta.is_file() or not re.search(rf"\b{re.escape(simbolo)}\b", ruta.read_text(encoding="utf-8")):
            faltan.append(f"{nombre}: {simbolo} en {fichero}")
    assert not faltan, faltan
