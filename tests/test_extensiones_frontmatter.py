"""J7 (ADR-0005): un vault declara reglas de frontmatter propias como datos.

Ver `vault/kernel/extensiones_frontmatter.py`.
"""

import pytest

import vault_validate
from vault.kernel.extensiones_frontmatter import (
    RUTA, ExtensionInvalida, errores, validar_reglas)
from vault_registry import ORDERED_SECTIONS

NOTA = """---
id: n1
title: Nota
createdAt: 2026-08-06T00:00:00Z
updatedAt: 2026-08-06T00:00:00Z
tags: ["x"]
agent: claude
cia_integrity: high
cia_availability: high
cia_sensitivity: internal
type: knowledge
status: draft
{extra}---

Cuerpo.
"""

REGLAS = """version: 1
reglas:
  - id: EXT-FM-01
    porque: cada nota de conocimiento tiene un equipo dueño
    seccion: 07_Knowledge
    campo: owner
    obligatorio: true
    valores: [plataforma, datos]
"""


def _regla(**extra):
    base = {"id": "EXT-FM-01", "porque": "x", "campo": "owner", "obligatorio": True}
    base.update(extra)
    return {"version": 1, "reglas": [base]}


@pytest.mark.parametrize("datos", [
    {"version": 2, "reglas": []},
    {"version": 1, "otra": 1},
    {"version": 1, "reglas": [{"id": "EXT-1", "porque": "x", "campo": "a"}]},  # no exige nada
    _regla(id="FM-01"),
    _regla(desconocida=1),
    _regla(obligatorio="si"),
    _regla(patron="(a+)+"),
    _regla(patron="x" * 201),
    _regla(patron="(sin cerrar"),
    _regla(valores=[]),
    {"version": 1, "reglas": [_regla()["reglas"][0], _regla()["reglas"][0]]},
])
def test_el_esquema_rechaza_lo_que_no_entiende(datos):
    with pytest.raises(ExtensionInvalida):
        validar_reglas(datos)


def test_sin_fichero_no_hay_reglas():
    assert validar_reglas(None) == []


def test_errores_aplica_seccion_tipo_patron_y_valores():
    reglas = validar_reglas({"version": 1, "reglas": [
        {"id": "EXT-A", "porque": "x", "campo": "owner", "obligatorio": True,
         "seccion": "07_Knowledge", "tipo": "knowledge"},
        {"id": "EXT-B", "porque": "x", "campo": "ticket", "patron": r"[A-Z]+-\d+"},
        {"id": "EXT-C", "porque": "x", "campo": "tags", "valores": ["x", "y"]},
    ]})
    datos = {"type": "knowledge", "ticket": "abc", "tags": ["x", "z"]}
    salida = errores(reglas, "07_Knowledge/n.md", datos)
    assert [e.split(":")[0] for e in salida] == ["EXT-A", "EXT-B", "EXT-C"]
    # Fuera de la sección, o con otro tipo, EXT-A no aplica.
    assert not any(e.startswith("EXT-A") for e in errores(reglas, "01_Projects/n.md", datos))
    assert not any(e.startswith("EXT-A") for e in errores(reglas, "07_Knowledge/n.md",
                                                           {**datos, "type": "concept"}))
    # Un campo opcional ausente no se mide.
    assert errores(reglas, "01_Projects/n.md", {}) == []


@pytest.fixture
def vault(tmp_path, monkeypatch):
    for seccion in ORDERED_SECTIONS:
        (tmp_path / seccion).mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(vault_validate, "_raiz", lambda: tmp_path)
    return tmp_path


def _nota(vault, extra=""):
    nota = vault / "07_Knowledge" / "n.md"
    nota.write_text(NOTA.format(extra=extra), encoding="utf-8")
    return nota


def test_sin_extensiones_la_nota_valida_sigue_valida(vault):
    assert vault_validate.validate_frontmatter(_nota(vault))["valid"]


def test_la_regla_propia_endurece_validate(vault):
    (vault / RUTA).parent.mkdir(parents=True)
    (vault / RUTA).write_text(REGLAS, encoding="utf-8")

    r = vault_validate.validate_frontmatter(_nota(vault))
    assert r["valid"] is False and r["extension_errors"] == ["EXT-FM-01: falta `owner`"]

    r = vault_validate.validate_frontmatter(_nota(vault, "owner: marketing\n"))
    assert r["valid"] is False and "fuera de los valores" in r["error"]

    assert vault_validate.validate_frontmatter(_nota(vault, "owner: datos\n"))["valid"]


def test_un_fichero_de_extensiones_roto_no_se_ignora(vault):
    (vault / RUTA).parent.mkdir(parents=True)
    (vault / RUTA).write_text("version: 1\nreglas: [{id: X}]\n", encoding="utf-8")
    r = vault_validate.validate_frontmatter(_nota(vault))
    assert r["valid"] is False and r["extension_invalid"] is True
