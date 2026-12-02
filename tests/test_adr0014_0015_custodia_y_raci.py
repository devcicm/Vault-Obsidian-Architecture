"""ADR-0014 (B11, A + C) y ADR-0015 (B12, A), aceptados el 2026-12-02.

- La custodia del vault es la clave opcional `custodio` de `reglas.json`: se
  valida como texto, se lee con `vault_io.custodio_declarado` y no es
  obligatoria.
- `RACI_POR_TIPO` declara R/A/C/I para cada tipo de `SCHEMA_POR_TIPO`; B12
  cuenta los que faltan y su techo es 0.
"""

import json

import pytest

import vault_io
import vault_registry as reg
from vault.kernel import registry as kernel_registry


def _vault(tmp_path, reglas=None):
    (tmp_path / "00_System").mkdir()
    if reglas is not None:
        (tmp_path / "00_System" / "reglas.json").write_text(
            json.dumps(reglas), encoding="utf-8")
    return tmp_path


def test_custodio_ausente_es_cadena_vacia(tmp_path):
    assert vault_io.custodio_declarado(_vault(tmp_path)) == ""
    assert vault_io.custodio_declarado(_vault(tmp_path / "x", {"responsable": "Ana"})) == "" \
        if (tmp_path / "x").mkdir() is None else None


def test_custodio_declarado_se_lee_normalizado(tmp_path):
    raiz = _vault(tmp_path, {"responsable": "Ana", "custodio": "  equipo   de  backup "})
    assert vault_io.custodio_declarado(raiz) == "equipo de backup"
    assert vault_io.responsable_declarado(raiz) == "Ana"


@pytest.mark.parametrize("valor", ["", "   ", 3, ["a"]])
def test_custodio_que_no_es_texto_bloquea(tmp_path, valor):
    raiz = _vault(tmp_path, {"custodio": valor})
    with pytest.raises(vault_io.PoliticaInvalidaError):
        vault_io.custodio_declarado(raiz)


def test_b11_y_b9_cerradas_con_su_adr():
    assert "ADR-0014" in reg.BRECHAS_SIN_MEDIDA["B11"]
    assert "ADR-0013" in reg.BRECHAS_SIN_MEDIDA["B9"]


def test_raci_declara_cada_tipo_y_b12_es_cero():
    assert set(reg.RACI_POR_TIPO) == set(reg.SCHEMA_POR_TIPO)
    assert reg.raci_sin_declarar() == []
    medidas = reg.medir_brechas()
    assert medidas["B12"] == 0
    assert "B12" not in reg.BRECHAS_SIN_MEDIDA
    assert reg.TECHO_DE_BRECHAS["B12"] == 0


def test_raci_adr_aprueba_owner_distinto_del_agente():
    """AP-64: en ADR quien aprueba (A) es `owner`, no el campo del agente (R)."""
    fila = reg.RACI_POR_TIPO["ADR"]
    assert fila["A"] == "owner" and fila["R"] == "agent"


def test_una_fila_incompleta_cuenta_en_b12(monkeypatch):
    tabla = dict(reg.RACI_POR_TIPO)
    tabla["Session"] = {"R": "agent", "A": "owner"}  # sin C ni I
    tabla.pop("Risk")
    monkeypatch.setattr(kernel_registry, "RACI_POR_TIPO", tabla)
    assert sorted(kernel_registry.raci_sin_declarar()) == ["Risk", "Session"]
