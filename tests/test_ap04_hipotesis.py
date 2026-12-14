"""AP-04: el hueco que declaró quedó saldado el 2026-12-12, con la hipótesis medida.

La intención —planeada frente a inventada— es lo que separa AP-04 de AP-01.
Se probó si quedaba escrita en la historia del `status`: una nota entregada que
en git tuvo antes un estado planificado. Medido el 2026-10-09 contra la copia
de /ans, la señal fue nula: por eso la norma siguió sin detector y declaró el
hueco en `cobertura_descubierta`.

El 2026-12-12 (C-2 del inventario de curación) el catálogo dejó de prometer
lo que no vigilaba por el otro lado: `enforcement: audit` significaba
«vault_audit la detecta» y ninguna tool la detectaba. Desde entonces
`vault_audit._detect_aspiracional_en_presente` la detecta —nota con `status`
de trabajo no terminado o sin `status` que describe en presente en su
entrada—, informativa y sin peso. El campo `cobertura_descubierta` se retiró:
declarar un hueco y un detector a la vez es decir dos cosas contrarias; el
registro del hueco saldado vive en la historia de este fichero y en
`normas/AP-04/porque.md`.
"""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

from vault_norms_catalog import NORM_CATALOG  # noqa: E402


def _ap04() -> dict:
    return next(n for n in NORM_CATALOG if n["code"] == "AP-04")


def test_ap04_tiene_detector_y_lo_declara():
    norma = _ap04()
    assert norma["tools_detecting"] == ["vault_audit"], norma
    assert "cobertura_descubierta" not in norma, (
        "declarar un hueco y un detector a la vez es decir dos cosas contrarias"
    )
    assert "cobertura_parcial" not in norma


def test_ap04_conserva_la_historia_de_la_hipotesis_medida():
    """La hipótesis del 2026-10-09 (historia del `status`: señal nula en /ans)
    ya no vive en el catálogo — el campo que la portaba se retiró con el
    detector que la saldó — pero la decisión de por qué no era guard sí debe
    seguir contada en el paquete de la norma."""
    porque = (ROOT / "normas" / "AP-04" / "porque.md").read_text(encoding="utf-8")
    assert "historia del `status`" in porque or "historia del status" in porque, (
        "la hipótesis medida del 2026-10-09 salió del paquete"
    )
