"""Presupuesto de líneas/palabras por forma documental (dueño: `redaccion.py`).

Calibrado con percentiles de 418 notas reales del vault consumidor
(`audits/redaccion/`, fase de calibración del plan de redacción): el nominal
sigue el p50 y el máximo el p75-p90 de cada grupo. El mínimo es un piso
editorial; el máximo informa (AP-23), no bloquea.
"""

from pathlib import Path

import pytest

from vault.kernel.redaccion import (
    ESPECIFICACIONES_FORMA,
    FORMAS_DE_DOCUMENTO,
    evaluar_forma,
)

REPO_ROOT = Path(__file__).resolve().parent.parent


def _texto(lineas: int, palabras_por_linea: int) -> str:
    cuerpo = "\n".join(f"linea {i} " + "palabra " * palabras_por_linea
                       for i in range(lineas))
    return f"# Titulo\n\n{cuerpo}\n"


def test_toda_forma_declara_presupuesto_coherente():
    for forma in FORMAS_DE_DOCUMENTO:
        spec = ESPECIFICACIONES_FORMA[forma]
        p = spec["presupuesto"]
        assert p["min_lineas"] < p["nominal_lineas"] < p["max_lineas"], forma
        assert p["min_palabras"] < p["nominal_palabras"] < p["max_palabras"], forma


def test_formas_y_especificaciones_son_biyectivas():
    assert set(FORMAS_DE_DOCUMENTO) == set(ESPECIFICACIONES_FORMA)


def test_bajo_el_minimo_el_estado_es_bajo():
    for forma in FORMAS_DE_DOCUMENTO:
        p = ESPECIFICACIONES_FORMA[forma]["presupuesto"]
        r = evaluar_forma(_texto(1, 2), forma, metricas={"lineas": p["min_lineas"] - 1,
                                                         "palabras": p["min_palabras"] - 1})
        assert r["presupuesto"]["estado"] == "bajo", forma


def test_en_el_nominal_el_estado_es_en_rango():
    for forma in FORMAS_DE_DOCUMENTO:
        p = ESPECIFICACIONES_FORMA[forma]["presupuesto"]
        r = evaluar_forma(_texto(p["nominal_lineas"], 8), forma,
                          metricas={"lineas": p["nominal_lineas"],
                                    "palabras": p["nominal_palabras"]})
        assert r["presupuesto"]["estado"] == "en_rango", forma


def test_sobre_el_maximo_el_estado_es_alto():
    for forma in FORMAS_DE_DOCUMENTO:
        p = ESPECIFICACIONES_FORMA[forma]["presupuesto"]
        r = evaluar_forma(_texto(p["max_lineas"] + 2, 12), forma,
                          metricas={"lineas": p["max_lineas"] + 2,
                                    "palabras": p["max_palabras"] + 40})
        assert r["presupuesto"]["estado"] == "alto", forma


def test_las_metricas_del_dueno_mandan_sobre_el_contador_interno():
    texto = _texto(30, 8)
    r = evaluar_forma(texto, "informe", metricas={"lineas": 999, "palabras": 9999})
    assert r["presupuesto"]["lineas"] == 999
    assert r["presupuesto"]["palabras"] == 9999


def test_sin_metricas_el_contador_interno_aproxima_al_dueno():
    """El contador interno es aproximado: >= al dueño, que descarta marcadores."""
    from vault.kernel.contenido import lineas_reales, palabras_reales

    texto = _texto(40, 6)
    r = evaluar_forma(texto, "referencia")
    assert r["presupuesto"]["lineas"] >= len(lineas_reales(texto))
    assert r["presupuesto"]["palabras"] >= len(palabras_reales(texto))


@pytest.mark.parametrize("forma", [
    "sintesis_ejecutiva", "minuta", "acta", "ensayo", "articulo", "memoria", "esquema",
])
def test_las_formas_nuevas_se_evaluan_con_sus_secciones(forma):
    spec = ESPECIFICACIONES_FORMA[forma]
    cuerpo = "\n".join(f"## {sec}\n\n**Sin verificar:** contenido pendiente."
                       for sec in spec["secciones_recomendadas"])
    texto = f"# {forma}\n\n{cuerpo}\n"

    r = evaluar_forma(texto, forma)

    assert r["secciones_faltantes"] == [], (forma, r["secciones_faltantes"])
    assert "desconocido" in r["marcadores_epistemicos"]
    assert r["presupuesto"]["estado"] in ("bajo", "en_rango")
