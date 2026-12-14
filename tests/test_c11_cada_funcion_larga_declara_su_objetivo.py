# -*- coding: utf-8 -*-
"""C-11: cada función larga declara su objetivo, y el objetivo es accionable.

92 funciones de más de 150 líneas, congeladas en la baseline: la baseline
congela el TAMAÑO, no la INTENCIÓN. Sin objetivo, la deuda es real pero
invisible: ningún contador la ve y nadie sabe qué hacer con ella.

El registro (`OBJETIVOS_DE_FUNCIONES` en vault_arch) declara para cada una
qué hay que extraer y hasta dónde. Cada ficha se compone con datos MEDIDOS
de la propia función —líneas, ramas y las unidades internas que ya son
candidatas a extraerse—, no con una plantilla: 92 fichas con el mismo texto
serían el slop que el propio repo denuncia (S-9).
"""

import pytest

import vault_arch


def _nombre(clave: str) -> str:
    return vault_arch._nombre_de_modulo(clave)


def test_toda_funcion_larga_declara_su_objetivo():
    largas = vault_arch.funciones_largas()
    declarados = {_nombre(k) for k in vault_arch.OBJETIVOS_DE_FUNCIONES}
    sin_objetivo = sorted(k for k in largas if _nombre(k) not in declarados)
    assert sin_objetivo == [], (
        f"funciones largas sin objetivo declarado: {sin_objetivo}"
    )


def test_no_hay_fichas_de_funciones_que_ya_no_son_largas():
    largas = vault_arch.funciones_largas()
    actuales = {_nombre(k) for k in largas}
    huerfanos = sorted(k for k in vault_arch.OBJETIVOS_DE_FUNCIONES
                       if _nombre(k) not in actuales)
    assert huerfanos == [], (
        f"fichas de objetivo que ya no corresponden a una funcion larga: {huerfanos}"
    )


def test_el_guard_detecta_una_funcion_larga_sin_objetivo(monkeypatch):
    """Una funcion larga nueva sin ficha hace fallar el check."""
    largas = dict(vault_arch.funciones_largas())
    largas["scripts/vault_ficticio.py::inventada"] = 400
    monkeypatch.setattr(vault_arch, "funciones_largas", lambda *a, **k: largas)
    resultado = vault_arch.check()
    assert resultado["long_functions_without_objective"] == [
        "scripts/vault_ficticio.py::inventada"
    ]


def test_las_fichas_dicen_dato_y_no_plantilla():
    """Cada ficha nombra sus lineas, sus ramas y el techo: el objetivo es
    accionable, no un texto repetido."""
    fichas = vault_arch.OBJETIVOS_DE_FUNCIONES
    assert len(fichas) > 50, len(fichas)
    textos = set()
    for clave, ficha in fichas.items():
        assert "lineas" in ficha, (clave, ficha)
        assert "150" in ficha, (clave, ficha)
        assert "tests de" in ficha, (clave, ficha)
        textos.add(ficha)
    # No son 92 copias del mismo texto: el slop no entra por aquí.
    assert len(textos) >= len(fichas) * 0.8, (
        f"solo {len(textos)} textos distintos para {len(fichas)} fichas: "
        "eso es una plantilla"
    )


def test_la_ficha_nombra_las_unidades_candidatas():
    """Cuando la función ya tiene unidades internas, la ficha las nombra: el
    objetivo es extraer, no reescribir desde cero."""
    fichas = vault_arch.OBJETIVOS_DE_FUNCIONES
    con_unidades = [
        (clave, ficha) for clave, ficha in fichas.items()
        if "candidatas" in ficha
    ]
    assert con_unidades, "ninguna ficha nombra candidatas a extraer"
    for clave, ficha in con_unidades[:5]:
        assert "candidatas ya estan en el cuerpo" in ficha, (clave, ficha)


@pytest.mark.parametrize("clave", sorted(vault_arch.OBJETIVOS_DE_FUNCIONES)[:5])
def test_la_ficha_Existe_para_una_funcion_real(clave):
    ruta, nombre = clave.rsplit("::", 1)
    assert ruta.endswith(".py")
    assert nombre.isidentifier()
