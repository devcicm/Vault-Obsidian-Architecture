"""RSC-1: el ensayo y la ejecución de `vault_onboard` hablan del mismo plan.

`--dry-run` publica `plan_id`; `--accept-plan <id>` recalcula el plan y solo
escribe si coincide. Si el vault cambió entre el ensayo y la ejecución, no se
escribe nada y la respuesta es `PLAN_CHANGED`.
"""

import subprocess
from pathlib import Path

import pytest

from apoyo import correr_en_proceso as _correr
from vault.kernel import huella_de_plan as hp


def correr(nombre, *argv, vault):
    return _correr(nombre, *argv, vault=vault, agente="pytest")


# --- hoja del núcleo -------------------------------------------------------

NOTA = ("---\ntitle: n\nid: {id}\ncreatedAt: {t}\nupdatedAt: {t}\n"
        "expand_by: {t}\ntype: project\n---\n# n\n\nGenerado el {t}.\n")


def test_lo_volatil_no_cambia_la_huella():
    a = NOTA.format(id="aaa", t="2026-11-30T10:00:00.000Z")
    b = NOTA.format(id="bbb", t="2026-12-01T11:22:33Z").replace("\n", "\r\n")
    assert hp.huella_de_plan([("x.md", None, a)]) == hp.huella_de_plan([("x.md", None, b)])


def test_el_contenido_estable_si_cambia_la_huella():
    a = NOTA.format(id="a", t="2026-11-30T10:00:00Z")
    b = a.replace("type: project", "type: knowledge")
    assert hp.huella_de_plan([("x.md", None, a)]) != hp.huella_de_plan([("x.md", None, b)])


def test_ruta_orden_y_estado_en_disco():
    e1, e2 = ("01_Projects\\p.md", None, "uno"), ("02_Areas/a.md", "f" * 64, "dos")
    base = hp.huella_de_plan([e1, e2])
    # El separador y el orden de producción no cuentan.
    assert hp.huella_de_plan([e2, ("01_Projects/p.md", None, "uno")]) == base
    # Que la nota exista ya en disco, sí.
    assert hp.huella_de_plan([("01_Projects/p.md", "0" * 64, "uno"), e2]) != base
    assert len(base) == hp.LONGITUD


# --- vault_onboard ---------------------------------------------------------

@pytest.fixture
def escena(tmp_path):
    proj = tmp_path / "proj"
    proj.mkdir()
    (proj / "app.py").write_text("def main():\n    return 1\n", encoding="utf-8")
    (proj / "README.md").write_text("# Proj\n\nDemo.\n", encoding="utf-8")
    subprocess.run(["git", "init", "-q"], cwd=proj, check=True)
    vault = tmp_path / "v"
    vault.mkdir()
    assert correr("vault_init", vault=vault).codigo == 0
    return proj, vault


def _foto(root: Path):
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*.md")
            if not p.relative_to(root).parts[0].startswith((".", "99_Index", "00_System"))}


def _base(proj):
    return ["--project", "demo", "--path", str(proj), "--no-git"]


def test_el_ensayo_publica_una_huella_estable(escena):
    proj, vault = escena
    antes = _foto(vault)
    r1 = correr("vault_onboard", *_base(proj), "--dry-run", vault=vault)
    r2 = correr("vault_onboard", *_base(proj), "--dry-run", vault=vault)
    assert r1.codigo == 0, r1.envelope
    assert r1.envelope["plan_id"] == r2.envelope["plan_id"]
    assert r1.envelope["plan_size"] > 0
    assert _foto(vault) == antes


def test_aceptar_el_plan_vigente_escribe(escena):
    proj, vault = escena
    plan = correr("vault_onboard", *_base(proj), "--dry-run", vault=vault).envelope["plan_id"]
    r = correr("vault_onboard", *_base(proj), "--accept-plan", plan, vault=vault)
    assert r.codigo == 0, r.envelope
    assert r.envelope["plan_accepted"] == plan
    assert r.envelope["created"]


def test_un_plan_obsoleto_no_escribe_nada(escena):
    proj, vault = escena
    plan = correr("vault_onboard", *_base(proj), "--dry-run", vault=vault).envelope["plan_id"]
    # Otra sesión cambia el proyecto entre el ensayo y la ejecución.
    (proj / "extra.py").write_text("def otra():\n    return 2\n", encoding="utf-8")
    (proj / "sub").mkdir()
    (proj / "sub" / "m.py").write_text("X = 1\n", encoding="utf-8")
    antes = _foto(vault)
    r = correr("vault_onboard", *_base(proj), "--accept-plan", plan, vault=vault)
    assert r.codigo != 0
    assert r.envelope["error_code"] == "PLAN_CHANGED", r.envelope
    assert r.envelope["plan_expected"] == plan and r.envelope["plan_id"] != plan
    assert _foto(vault) == antes


def test_un_id_inventado_no_escribe_nada(escena):
    proj, vault = escena
    antes = _foto(vault)
    r = correr("vault_onboard", *_base(proj), "--accept-plan", "0" * 16, vault=vault)
    assert r.envelope["error_code"] == "PLAN_CHANGED"
    assert _foto(vault) == antes


def test_aceptar_y_ensayar_a_la_vez_se_rechaza(escena):
    proj, vault = escena
    r = correr("vault_onboard", *_base(proj), "--dry-run", "--accept-plan", "0" * 16,
               vault=vault)
    assert r.codigo != 0
    assert r.envelope["error_code"] == "INVALID_ARGS"


def test_el_ensayo_conserva_las_claves_del_golden_master(escena):
    """L0 (2026-11-30): la huella se añade; ninguna clave anterior desaparece."""
    proj, vault = escena
    claves = set(correr("vault_onboard", *_base(proj), "--dry-run", vault=vault).envelope)
    golden = {"ast_summary", "brownfield_checklist", "created", "deep_ast", "degraded",
              "discovered", "dry_run", "git_history", "greenfield_checklist",
              "merge_stats", "mode_resolution", "module_scan", "next_steps", "ok",
              "omitidas_por_politica", "onboarding_mode", "onboarding_mode_requested",
              "path_scanned", "post_check", "project", "project_link", "sanacion_plan",
              "sections_left_empty_by_design", "sections_report", "skipped_no_evidence",
              "timestamp", "tool", "unchanged", "vault_says", "warnings"}
    assert golden <= claves, golden - claves
    assert {"plan_id", "plan_size"} <= claves
