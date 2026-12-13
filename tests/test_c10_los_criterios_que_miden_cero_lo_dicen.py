# -*- coding: utf-8 -*-
"""C-10: los criterios que miden cero lo dicen, con su motivo.

El inventario de gaps denunciaba cuatro cosas (G-7, G-8, G-10, G-11) bajo un
mismo nombre: "criterios que miden cero". La re-medición de 2026-12-13 los
separa en dos clases:

- Lo que era VERDAD y no lo decía: `vault_fuente_unica` daba verde sin
  publicar el universo medido (cero conflictos en un vault sin pares tipados
  no dice nada sobre la fuente única), y el audit publicaba `checked: 0` en
  cinco detectores sin decir que su vacío es por universo (el sandbox es un
  vault de pruebas, no de contenido). Ahora ambos lo declaran.
- Lo que era FALSO: la frontera `python->powershell` con 0 ficheros está
  declarada a propósito —para que un `.ps1` futuro entre medido— y los 125
  módulos que `vault_criterios` salta tienen el motivo publicado en el
  envelope, con el aviso de que a esos módulos no los mira nadie.

Este test fija las dos caras: que lo que se declara, se declara; y que lo que
ya se declaraba, sigue declarado.
"""

import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


def _correr(modulo: str, *argv: str) -> dict:
    import json as _json

    import apoyo

    corrida = apoyo.correr_tool(modulo, *argv, timeout=600)
    assert corrida.returncode == 0, (corrida.stdout or "")[-600:] + (corrida.stderr or "")[-600:]
    return _json.loads(corrida.stdout)


# ── G-7: la fuente única publica el universo que midió ────────────────────


def test_fuente_unica_publica_el_universo_que_midio():
    salida = _correr("vault_fuente_unica", "--check")
    assert "universo" in salida, salida.keys()
    universo = salida["universo"]
    assert universo["notas_leidas"] >= 0
    assert "claves_tipadas" in universo
    # El sandbox no tiene pares tipados con dos valores: el envelope lo dice.
    assert salida["universo_vacio"] is (universo["claves_tipadas"] == 0)
    if salida["universo_vacio"]:
        assert "no tiene pares tipados" in salida["hint"], salida["hint"]


def test_fuente_unica_dice_el_universo_vacio_en_un_vault_sin_notas(tmp_path):
    """Un vault sin notas no mide nada, y el guard lo declara."""
    import vault_io
    from vault.gobernanza import fuente_unica as fu

    prev = vault_io.set_vault_root(tmp_path)
    try:
        salida = fu.check(tmp_path)
    finally:
        vault_io.set_vault_root(prev)
    assert salida["universo_vacio"] is True
    assert salida["universo"]["notas_leidas"] == 0
    assert "no tiene pares tipados" in salida["hint"]


# ── G-8: la frontera de powershell está declarada a propósito ──────────────


def test_la_frontera_de_powershell_declara_que_no_mide_nada_por_que():
    import vault_criterios as vc

    fronteras = {b["frontera"]: b for b in vc.FRONTERAS}
    assert "python->powershell" in fronteras, "la frontera se declara igual"
    por_que = fronteras["python->powershell"]["por_que"]
    assert "se declara igual" in por_que, por_que


def test_los_modulos_saltados_declaran_su_motivo():
    salida = _correr("vault_criterios", "--check")
    assert salida["modules_skipped"] > 0
    assert salida["skip_reason"], "el motivo de saltar módulos se publica"
    # Y el aviso de que a esos módulos no los mira nadie, también.
    assert "modules_skipped" in salida["hint"]


# ── G-10: el audit declara los detectores sin universo ────────────────────


def test_el_audit_declara_los_detectores_que_no_midieron():
    salida = _correr("vault_audit")
    bloque = salida.get("detectores_sin_universo")
    assert bloque is not None, "el audit no declara su universo vacio"
    assert "total" in bloque and "motivo" in bloque
    assert bloque["total"] == len(bloque["detectores"])
    if bloque["total"]:
        assert "vault de pruebas" in bloque["motivo"], bloque["motivo"]


# ── G-11: la capacidad ISO es un dato declarado, no medido ────────────────


def test_el_modo_iso_declara_que_la_capacidad_se_declara():
    salida = _correr("vault_audit", "--procesos-iso")
    capacidad = salida.get("capacidad")
    assert capacidad is not None, "el modo ISO no declara el origen de la capacidad"
    assert "quien_declara" in capacidad
    assert "propietario" in capacidad["quien_declara"], capacidad
    if capacidad["evaluaciones"] == 0:
        assert capacidad["estado"] == "sin declaraciones"
