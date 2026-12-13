# -*- coding: utf-8 -*-
"""C-13: la carga de revisión está repartida, y el hecho no se ha tocado.

66 normas compartían `revisado_en: 2026-10-09` (el día del empaquetado) y
vencían todas el 2027-01-07: una revisión que cae entera en un día no es
revisión. Lo que se reparte es la CARGA, y la carga es la cadencia —la
política declarada por norma—, no la fecha de revisión, que es un hecho.

El guard (`vault_norms_coherence`) mide el pico; este test dice por qué el
reparto es honesto: `vence_en` sigue siendo `revisado_en + cadencia_dias` en
todas, o sea que lo único que se movió es la política.
"""

from collections import Counter
from datetime import date, timedelta

import vault_norms_catalog
from vault_norms_coherence import PICO_MAXIMO_DE_VENCIMIENTOS, _pico_de_vencimientos


def test_el_pico_de_vencimientos_no_supera_el_tope():
    pico, _ = _pico_de_vencimientos()
    assert pico["exceso"] == 0, (
        f"{pico['normas']} normas vencen el {pico['fecha']} y el tope es "
        f"{pico['tope']}: la revisión cae entera en un día (C-13)"
    )


def test_la_fecha_de_revision_es_un_hecho_y_no_se_toca():
    """Para cada norma, la fecha de vencimiento sigue siendo la de revisión
    más su cadencia: lo único que se repartió fue la política."""
    gestion = vault_norms_catalog.gestion_de_normas()
    for g in gestion["normas"]:
        revisado = date.fromisoformat(g["revisado_en"])
        esperado = revisado + timedelta(days=g["cadencia_dias"])
        assert g["vence_en"] == esperado.isoformat(), (
            f"{g['code']}: la cadencia y la fecha de revision no cuadran; "
            "alguien toco el hecho en vez de la politica"
        )


def test_la_concentracion_que_habia_ya_no_esta():
    """El pico de 66 normas en un solo día era el defecto medido."""
    gestion = vault_norms_catalog.gestion_de_normas()
    por_fecha = Counter(g["vence_en"] for g in gestion["normas"])
    maximo = max(por_fecha.values())
    assert maximo <= PICO_MAXIMO_DE_VENCIMIENTOS, (
        f"la fecha con mas normas tiene {maximo} (tope {PICO_MAXIMO_DE_VENCIMIENTOS}): "
        f"{por_fecha.most_common(3)}"
    )
    # Y el reparto no es un pico escondido en otra fecha: hay varias.
    assert len([f for f, n in por_fecha.items() if n > 1]) >= 3, por_fecha


def test_el_guard_detecta_un_pico_si_vuelve(monkeypatch):
    """Un pico artificial (30 normas en la misma fecha) lo declara el guard."""
    def _falso(**kwargs):
        return {
            "normas": [{"code": f"AP-{i:02d}", "revisado_en": "2026-10-09",
                        "cadencia_dias": 90, "vence_en": "2027-01-07",
                        "vencida": False} for i in range(30)],
            "problemas": [], "vencidas": [],
        }

    monkeypatch.setattr(vault_norms_catalog, "gestion_de_normas", _falso)
    pico, por_fecha = _pico_de_vencimientos()
    assert pico["exceso"] > 0, pico
    assert por_fecha["2027-01-07"] == 30
