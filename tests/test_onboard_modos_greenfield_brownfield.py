"""Greenfield y brownfield: el modo explica por qué y cada uno trae su guía.

Antes `resolved_mode` solo decidía si salía `greenfield_checklist`: brownfield
no tenía guía, `auto` no decía qué evidencia lo decidió y un `--mode` forzado
que contradecía al proyecto se aceptaba sin aviso.
"""

from __future__ import annotations

from pathlib import Path

import pytest

import vault_io
import vault_onboard


@pytest.fixture
def vault(tmp_path):
    raiz = tmp_path / "vault"
    (raiz / "00_System").mkdir(parents=True)
    previa = vault_io.set_vault_root(raiz)
    yield raiz
    vault_io.set_vault_root(previa)


def _vacio(tmp_path: Path) -> Path:
    repo = tmp_path / "nuevo"
    repo.mkdir()
    (repo / "README.md").write_text("# Nuevo\n\nArranque limpio.\n", encoding="utf-8")
    return repo


def _con_codigo(tmp_path: Path) -> Path:
    repo = tmp_path / "existente"
    (repo / "src").mkdir(parents=True)
    (repo / "src" / "core.py").write_text(
        '"""Nucleo."""\n\n\ndef arrancar():\n    return 1\n', encoding="utf-8")
    (repo / "README.md").write_text("# Existente\n\nUn modulo `core`.\n", encoding="utf-8")
    return repo


def _onboard(repo: Path, **kw):
    return vault_onboard.vault_onboard(project="demo", path=str(repo), no_git=True,
                                       lang_hint="python", **kw)


def test_auto_greenfield_explica_la_evidencia(vault, tmp_path):
    r = _onboard(_vacio(tmp_path))
    res = r["mode_resolution"]
    assert r["onboarding_mode"] == res["resolved"] == "greenfield", res
    assert res["forced"] is False and res["contradicts_evidence"] is False
    assert res["evidence"]["modules_mapped"] == 0
    assert r["greenfield_checklist"] and r["brownfield_checklist"] == []


def test_auto_brownfield_trae_su_propia_guia(vault, tmp_path):
    r = _onboard(_con_codigo(tmp_path))
    res = r["mode_resolution"]
    assert res["resolved"] == "brownfield", res
    assert "módulo" in res["reason"], res
    assert r["greenfield_checklist"] == []
    capas = [p["layer"] for p in r["brownfield_checklist"]]
    assert len(capas) == 5 and capas[0].startswith("0."), capas
    # Sin --deep-ast la guía lo pide; los ADR citan las fases que se reconstruyeron
    # (sin git salen de las fechas de los ficheros).
    texto = " ".join(p["action"] for p in r["brownfield_checklist"])
    assert "--deep-ast" in texto, texto
    fases = r["git_history"]["phases_detected"]
    assert f"Se reconstruyeron {fases} fase(s)" in r["brownfield_checklist"][2]["action"] if fases \
        else "Sin fases reconstruidas" in r["brownfield_checklist"][2]["action"]


def test_la_guia_brownfield_no_pide_lo_que_ya_se_hizo(vault, tmp_path):
    r = _onboard(_con_codigo(tmp_path), deep_ast=True)
    pat10 = r["brownfield_checklist"][1]["action"]
    assert "Repetir con `--deep-ast`" not in pat10, pat10


def test_brownfield_con_overview_previo_sugiere_sanacion(vault, tmp_path):
    repo = _con_codigo(tmp_path)
    _onboard(repo)
    r = _onboard(repo)
    assert r["mode_resolution"]["evidence"]["prior_overview"] is True
    assert "vault_sanacion" in r["brownfield_checklist"][3]["action"]


def test_modo_forzado_que_contradice_la_evidencia_avisa(vault, tmp_path):
    r = _onboard(_con_codigo(tmp_path), mode="greenfield")
    res = r["mode_resolution"]
    assert res["resolved"] == "greenfield" and res["suggested_by_evidence"] == "brownfield", res
    assert res["contradicts_evidence"] is True
    assert any("contradice la evidencia" in w for w in r["warnings"]), r["warnings"]


def test_next_steps_no_lleva_placeholders_sin_proyecto(vault, tmp_path):
    r = _onboard(_con_codigo(tmp_path))
    assert not any("--project ..." in paso for paso in r["next_steps"]), r["next_steps"]


# ── Onboard ↔ sanación ───────────────────────────────────────────────────────


def test_sin_notas_previas_no_mide_sanacion_y_dice_por_que(vault, tmp_path):
    r = _onboard(_con_codigo(tmp_path))
    plan = r["sanacion_plan"]
    assert plan["ran"] is False and "notas previas" in plan["reason"], plan


def test_greenfield_no_mide_sanacion(vault, tmp_path):
    r = _onboard(_vacio(tmp_path))
    assert r["sanacion_plan"] == {"ran": False, "reason": "solo se mide en brownfield"}


def test_con_notas_previas_integra_el_plan_medido(vault, tmp_path):
    repo = _con_codigo(tmp_path)
    _onboard(repo)
    r = _onboard(repo)
    plan = r["sanacion_plan"]
    assert plan["ran"] is True and plan["writes"] is False, plan
    # La 12 (re-audit) aplica siempre: el plan no puede salir vacío.
    assert 12 in plan["phases_apply"], plan
    assert all(f["verdict"] in ("applies", "unknown") for f in plan["phases"]), plan
    capa3 = r["brownfield_checklist"][3]["action"]
    assert "sanacion_plan" in capa3 and "aplican las fases" in capa3, capa3
    # El plan es read-only y devuelve la raíz del proceso donde estaba.
    assert vault_io.get_vault_root() == vault


def test_un_plan_que_falla_va_a_degraded_y_no_se_traga(vault, tmp_path, monkeypatch):
    from vault.ciclo_de_vida import sanacion

    repo = _con_codigo(tmp_path)
    _onboard(repo)

    def _rompe(root=None):
        raise RuntimeError("medida rota")

    monkeypatch.setattr(sanacion, "plan_de_sanacion", _rompe)
    r = _onboard(repo)
    assert r["sanacion_plan"]["ran"] is False and "medida rota" in r["sanacion_plan"]["error"]
    assert any(d["step"] == "sanacion_plan" for d in r["degraded"]), r["degraded"]


#: Test de cierre del proceso P-09 del inventario de procesos (ADR-0016, B).
PROCESOS = ("P-09",)
