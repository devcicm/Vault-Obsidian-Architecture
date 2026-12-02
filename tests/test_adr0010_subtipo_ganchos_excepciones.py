"""ADR-0010: catálogo de subtipo (B8), registro de ganchos (B10) y
excepción declarada en la nota (B13)."""

from __future__ import annotations

import ast

from apoyo import ROOT

from vault.kernel.ganchos import PUNTOS_DE_GANCHO
from vault.kernel.normativa.excepciones import (
    errores_de_excepciones,
    excepciones_declaradas,
)
from vault.kernel.registry import CAMPO_DE_SUBTIPO, SCHEMA_POR_TIPO, medir_brechas, subtipo_de


# --- B8 ---------------------------------------------------------------------

def test_cada_tipo_con_subtipo_lo_escribe():
    for tipo, campo in CAMPO_DE_SUBTIPO.items():
        assert campo in SCHEMA_POR_TIPO[tipo]["escribe"], (tipo, campo)


def test_subtipo_de_lee_el_campo_del_tipo():
    assert subtipo_de({"type": "SLO", "slo_type": "latency"}) == ("slo_type", "latency")
    assert subtipo_de({"type": "Decision"}) is None
    assert subtipo_de({"req_type": "  "}) is None


def test_b8_queda_en_cero():
    assert medir_brechas()["B8"] == 0


# --- B10 --------------------------------------------------------------------

def _llamadas_en(fichero, funcion):
    arbol = ast.parse((ROOT / fichero).read_text(encoding="utf-8"))
    for nodo in ast.walk(arbol):
        if isinstance(nodo, ast.FunctionDef) and nodo.name == funcion:
            nombres = set()
            for sub in ast.walk(nodo):
                if isinstance(sub, ast.Call):
                    f = sub.func
                    nombres.add(f.attr if isinstance(f, ast.Attribute) else getattr(f, "id", ""))
            return nombres
    raise AssertionError(f"{funcion} no está en {fichero}")


def test_cada_guard_declarado_se_llama_en_su_punto():
    assert set(PUNTOS_DE_GANCHO) == {"pre-escritura", "pre-borrado", "pre-commit"}
    for punto, (fichero, funcion, guards) in PUNTOS_DE_GANCHO.items():
        assert guards, punto
        if funcion:
            faltan = set(guards) - _llamadas_en(fichero, funcion)
            assert not faltan, (punto, faltan)
        else:
            texto = (ROOT / fichero).read_text(encoding="utf-8")
            for guard in guards:
                assert guard in texto, (punto, guard)


# --- B13 --------------------------------------------------------------------

def test_excepcion_bien_escrita():
    fm = {"exceptions": [{"norma": "AP-26", "motivo": "nota externa", "owner": "Ana Pérez"}]}
    assert errores_de_excepciones(fm) == []
    assert excepciones_declaradas(fm) == [
        {"norma": "AP-26", "motivo": "nota externa", "owner": "Ana Pérez"}
    ]


def test_excepcion_mal_escrita():
    assert errores_de_excepciones({}) == []
    assert errores_de_excepciones({"exceptions": "AP-26"})
    errores = errores_de_excepciones(
        {"exceptions": [{"norma": "ap26", "owner": "sin-asignar"}, "x"]}
    )
    assert len(errores) == 4
    assert excepciones_declaradas({"exceptions": [{"norma": "AP-26", "owner": "claude", "motivo": "m"}]}) == []


# --- B13 en `vault_audit` (adenda 2026-12-02) ---------------------------------

def test_vault_audit_descuenta_la_excepcion_bien_escrita_y_la_deja_a_la_vista(tmp_path):
    from apoyo import correr_tool, escribir_nota

    vault = tmp_path / "vault"
    vault.mkdir()
    assert correr_tool("vault_init", vault=vault).envelope["ok"]
    assert correr_tool("vault_project", "--add", "demo", vault=vault).envelope["ok"]
    base = {"type": "pattern", "status": "draft", "project": "demo", "agent": "pytest",
            "createdAt": "2026-12-02T00:00:00Z", "updatedAt": "2026-12-02T00:00:00Z"}
    cuerpo = "# Patron\n\nUn patron de prueba con cuerpo suficiente.\n"
    escribir_nota(vault, "05_Patterns/code/demo-exenta.md", {
        **base, "title": "Exenta",
        "exceptions": [{"norma": "AP-26", "motivo": "nota externa", "owner": "Ana Pérez"}],
    }, cuerpo)
    escribir_nota(vault, "05_Patterns/code/demo-mal-exenta.md", {
        **base, "title": "Mal exenta",
        "exceptions": [{"norma": "AP-26", "motivo": "nota externa", "owner": "sin-asignar"}],
    }, cuerpo)

    issues = correr_tool("vault_audit", vault=vault).envelope["issues"]
    sin_tags = {h["path"] for h in issues["missingTags"]}
    assert "05_Patterns/code/demo-exenta.md" not in sin_tags
    assert "05_Patterns/code/demo-mal-exenta.md" in sin_tags  # owner no es persona
    assert issues["exempted"] == [{
        "path": "05_Patterns/code/demo-exenta.md", "norma": "AP-26",
        "categoria": "missing_tags", "motivo": "nota externa", "owner": "Ana Pérez",
    }]


def test_vault_norms_scan_saca_la_norma_exenta_y_la_publica(tmp_path):
    """FLAG-007: `vault_norms_scan` respeta `exceptions:` como `vault_audit`."""
    from apoyo import correr_tool, escribir_nota

    vault = tmp_path / "vault"
    vault.mkdir()
    assert correr_tool("vault_init", vault=vault).envelope["ok"]
    base = {"type": "pattern", "status": "draft", "title": "Sin agente",
            "createdAt": "2026-12-02T00:00:00Z", "updatedAt": "2026-12-02T00:00:00Z"}
    cuerpo = "# Patron\n\nPrimera linea real.\nSegunda linea real.\nTercera con [[no-existe]].\n"
    exencion = [{"norma": "AP-16", "motivo": "importada", "owner": "Ana Pérez"},
                {"norma": "AP-14", "motivo": "no vale", "owner": "Ana Pérez"}]
    escribir_nota(vault, "05_Patterns/code/exenta.md", {**base, "id": "x1", "exceptions": exencion}, cuerpo)
    escribir_nota(vault, "05_Patterns/code/mal.md", {**base, "id": "x2", "exceptions": [
        {"norma": "AP-16", "motivo": "importada", "owner": "claude"}]}, cuerpo)

    sal = correr_tool("vault_norms", "--scan", "--path", "05_Patterns/code/exenta.md", vault=vault).envelope
    codigos = {a["code"] for a in sal["applicable_norms"]}
    assert "AP-16" not in codigos
    assert "AP-14" in codigos  # un enlace roto no se exime
    assert [(e["code"], e["owner"]) for e in sal["exempted"]] == [("AP-16", "Ana Pérez")]

    mal = correr_tool("vault_norms", "--scan", "--path", "05_Patterns/code/mal.md", vault=vault).envelope
    assert "AP-16" in {a["code"] for a in mal["applicable_norms"]}
    assert "exempted" not in mal
