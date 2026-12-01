"""RSC-2: registro de rondas de revisión (plan 2026-11-30).

Máximo tres rondas por clave; un hallazgo ya visto no se publica dos veces;
los graves llevan `verify: true` para que un agente nuevo intente refutarlos.
"""

import json
import subprocess

import pytest

from apoyo import correr_en_proceso as _correr
from vault.kernel import registro_de_revision as rr

T = "2026-11-30T00:00:00.000Z"


def _h(file="app.py", code="AP-72", line=10, message="Referencia `@vault: REQ-001` no resuelve (missing).",
       severity="blocker"):
    return {"file": file, "code": code, "line": line, "message": message, "severity": severity}


def test_la_linea_no_cuenta_y_el_mensaje_si():
    assert rr.es_el_mismo(_h(line=10), _h(line=42))
    assert not rr.es_el_mismo(_h(), _h(file="otro.py"))
    assert not rr.es_el_mismo(_h(), _h(code="STALE_VAULT_REF"))


def test_dos_defectos_distintos_del_mismo_codigo_siguen_siendo_dos():
    """Caso negativo: misma clase y fichero, cosas distintas."""
    a = _h(message="Referencia `@vault: REQ-001` no resuelve (missing).")
    b = _h(message="Función `cobrar` sin test que cubra el caso de saldo negativo.", line=11)
    res = rr.consolidar([a, b])
    assert len(res["new"]) == 2 and res["repeated"] == 0


def test_consolidar_junta_duplicados_y_marca_los_graves():
    res = rr.consolidar([_h(line=1), _h(line=2), _h(file="b.py", severity="warning")])
    assert res["repeated"] == 1
    assert [h["verify"] for h in res["new"]] == [True, False]


def test_tres_rondas_y_la_cuarta_se_rechaza_sin_escribir(tmp_path):
    r1 = rr.registrar_ronda(tmp_path, "pr-7", [_h()], cuando=T)
    assert (r1["round"], len(r1["new"]), r1["to_verify"]) == (1, 1, 1)
    r2 = rr.registrar_ronda(tmp_path, "pr-7", [_h(line=99), _h(file="b.py")], cuando=T)
    assert (r2["round"], r2["repeated"], [h["file"] for h in r2["new"]]) == (2, 1, ["b.py"])
    assert rr.registrar_ronda(tmp_path, "pr-7", [], cuando=T)["round"] == 3
    ledger = tmp_path / "00_System" / rr.FICHERO
    antes = ledger.read_bytes()
    with pytest.raises(rr.RondasAgotadas):
        rr.registrar_ronda(tmp_path, "pr-7", [_h(file="c.py")], cuando=T)
    assert ledger.read_bytes() == antes
    # Otra clave tiene sus propias rondas.
    assert rr.registrar_ronda(tmp_path, "pr-8", [_h()], cuando=T)["round"] == 1
    filas = [json.loads(x) for x in ledger.read_text(encoding="utf-8").splitlines()]
    assert [(f["ledger"], f["round"]) for f in filas] == [
        ("pr-7", 1), ("pr-7", 2), ("pr-7", 3), ("pr-8", 1)]


@pytest.fixture
def repo(tmp_path):
    proj = tmp_path / "proj"
    proj.mkdir()
    (proj / "app.py").write_text(
        "# @vault: REQ-999\ndef main():\n    try:\n        return 1\n    except:\n        pass\n",
        encoding="utf-8")
    subprocess.run(["git", "init", "-q"], cwd=proj, check=True)
    vault = tmp_path / "v"
    vault.mkdir()
    assert _correr("vault_init", vault=vault, agente="pytest").codigo == 0
    return proj, vault


def _review(proj, vault, *extra):
    return _correr("vault_code_review", "--path", str(proj), "--files", "app.py", *extra,
                   vault=vault, agente="pytest")


def test_sin_ledger_el_sobre_no_cambia(repo):
    proj, vault = repo
    r = _review(proj, vault)
    assert r.codigo == 0 and "review_ledger" not in r.envelope
    assert not (vault / "00_System" / rr.FICHERO).exists()


def test_la_tool_publica_solo_lo_nuevo_y_corta_en_la_cuarta(repo):
    proj, vault = repo
    r1 = _review(proj, vault, "--ledger", "rama/x")
    assert r1.codigo == 0, r1.envelope
    assert r1.envelope["findings"], "el fixture debe producir hallazgos"
    assert len(r1.envelope["review_ledger"]["new"]) >= 1
    r2 = _review(proj, vault, "--ledger", "rama/x")
    assert r2.envelope["review_ledger"]["new"] == []
    assert r2.envelope["review_ledger"]["repeated"] >= 1
    # `findings` sigue completo (L0): lo nuevo vive en `review_ledger`.
    assert len(r2.envelope["findings"]) == len(r1.envelope["findings"])
    _review(proj, vault, "--ledger", "rama/x")
    r4 = _review(proj, vault, "--ledger", "rama/x")
    assert r4.codigo != 0
    assert r4.envelope["error_code"] == "REVIEW_ROUNDS_EXCEEDED"


def test_una_clave_invalida_se_rechaza(repo):
    proj, vault = repo
    r = _review(proj, vault, "--ledger", "con espacios")
    assert r.codigo != 0 and r.envelope["error_code"] == "INVALID_ARGS"
