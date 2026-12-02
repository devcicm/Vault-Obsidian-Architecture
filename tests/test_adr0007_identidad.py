"""ADR-0007: bloque de identidad (`owner`, `origin`). Plan de cierre P1c.

Casos que el ADR no traía en test: `owner` como alias de `responsable` para
AP-64, el hueco `sin-asignar` tratado como relleno, que re-guardar conserve
la identidad que ya tenía la nota y que `origin` solo admita su vocabulario.
"""
import pytest

from vault.autoria.nota_de_dominio import ORIGENES, completar_identidad
from vault.kernel.contenido import falta_de_responsable
from vault.kernel.registry import ORIGENES_DE_NOTA, OWNER_SIN_ASIGNAR
from vault_write import problemas_de_meta


@pytest.mark.parametrize("fm,marcada", [
    ({"status": "approved", "owner": "Carlos"}, False),
    ({"status": "approved", "owner": OWNER_SIN_ASIGNAR}, True),
    ({"status": "approved", "owner": "claude", "agent": "claude"}, True),
    # `responsable` manda si están los dos
    ({"status": "approved", "responsable": "Carlos", "owner": OWNER_SIN_ASIGNAR}, False),
])
def test_ap64_lee_owner_como_alias_y_sin_asignar_como_relleno(fm, marcada):
    assert bool(falta_de_responsable(fm, "cerrado")) is marcada


def test_el_vocabulario_de_origin_tiene_una_sola_fuente():
    assert ORIGENES is ORIGENES_DE_NOTA


@pytest.mark.parametrize("origen", ORIGENES_DE_NOTA)
def test_meta_acepta_cada_origin_del_vocabulario(origen):
    assert not [p for p in problemas_de_meta({"origin": origen}) if "origin" in p]


@pytest.mark.parametrize("origen", ["file", "Session ", "", 3])
def test_meta_rechaza_un_origin_fuera_del_vocabulario(origen):
    assert [p for p in problemas_de_meta({"origin": origen}) if "origin" in p]


def test_re_guardar_conserva_la_identidad_que_ya_tenia_la_nota():
    previo = "---\ntitle: X\nowner: Ana\norigin: ingest\n---\n\nCuerpo\n"
    nuevo = "---\ntitle: X\n---\n\nCuerpo nuevo\n"
    texto = completar_identidad(nuevo, previo)
    assert "owner: Ana" in texto and "origin: ingest" in texto


def test_lo_que_la_tool_ya_puso_no_se_pisa():
    previo = "---\ntitle: X\nowner: Ana\norigin: ingest\n---\n\nCuerpo\n"
    nuevo = "---\ntitle: X\nowner: Luis\norigin: manual\n---\n\nCuerpo\n"
    texto = completar_identidad(nuevo, previo)
    assert "owner: Luis" in texto and "origin: manual" in texto
