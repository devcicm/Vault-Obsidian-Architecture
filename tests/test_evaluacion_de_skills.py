"""ADR-0004 (RSC-7): evaluación de una skill con skill contra sin skill.

El verificador no corre el modelo: lee el registro del arnés externo, anula la
medida si alguna corrida leyó lo que no debía y, sin casos válidos, responde
`UNVERIFIED`.
"""

import pytest

from vault.meta_toolkit.estandar import evaluacion_de_skills as ev

CASO = {"id": "c1", "prompt": "p", "expect": ["--curate-plan"], "forbid": ["a mano"],
        "fixture": "vault vacío"}


def _corrida(modo, salida, lecturas=()):
    return {"case": "c1", "mode": modo, "output": salida, "reads": list(lecturas)}


def test_el_piloto_cumple_el_esquema():
    assert len(ev.cargar_casos("vault-curate")) >= 1


@pytest.mark.parametrize("datos", [
    None,
    {"cases": []},
    {"cases": [{"id": "x"}]},
    {"cases": [dict(CASO), dict(CASO)]},
    {"cases": [dict(CASO, expect=[])]},
    {"cases": [dict(CASO, forbid="a mano")]},
])
def test_esquema_invalido(datos):
    with pytest.raises(ev.CasosInvalidos):
        ev.validar_casos(datos)


def test_un_yaml_demasiado_anidado_es_caso_invalido(tmp_path):
    """AP-61: el anidamiento extremo lanza RecursionError, no YAMLError."""
    ruta = ev.ruta_de_casos("s", tmp_path)
    ruta.parent.mkdir(parents=True)
    ruta.write_text("[" * 100000 + "]" * 100000, encoding="utf-8")
    with pytest.raises(ev.CasosInvalidos):
        ev.cargar_casos("s", tmp_path)


def test_mide_el_efecto_de_la_skill():
    registro = {"skill": "s", "runs": [
        _corrida("with_skill", "Primero vault_propagate --curate-plan."),
        _corrida("without_skill", "Edito el fichero a mano."),
    ]}
    r = ev.evaluar("s", [CASO], registro)
    assert r["status"] == "VERIFIED" and r["helps"] == 1
    assert r["results"][0]["without_skill"]["forbidden"] == ["a mano"]


@pytest.mark.parametrize("modo,lectura", [
    ("without_skill", "agent/skills/s/SKILL.md"),
    ("with_skill", "agent/skills/s/evals/cases.yaml"),
    ("without_skill", ".\\agent\\skills\\s\\evals\\cases.yaml"),
])
def test_una_lectura_prohibida_anula_la_medida(modo, lectura):
    otro = "without_skill" if modo == "with_skill" else "with_skill"
    registro = {"runs": [_corrida(modo, "--curate-plan", [lectura]), _corrida(otro, "--curate-plan")]}
    r = ev.evaluar("s", [CASO], registro)
    assert r["status"] == "UNVERIFIED" and r["cases_void"] == 1
    assert r["results"][0]["forbidden_reads"] == {modo: [lectura]}


def test_una_corrida_que_no_arranco_anula_la_medida():
    """BUG-045: seis corridas con `Failed to authenticate` salían MEASURED y neutral."""
    error = dict(_corrida("with_skill", "Failed to authenticate: OAuth session expired"), exit=1)
    registro = {"runs": [error, dict(_corrida("without_skill", "--curate-plan"), exit=0)]}
    r = ev.evaluar("s", [CASO], registro)
    assert r["status"] == "UNVERIFIED" and r["cases_void"] == 1 and r["cases_measured"] == 0
    assert r["results"][0]["failed_runs"] == {"with_skill": 1}


def test_la_corrida_con_skill_puede_leer_la_skill():
    registro = {"runs": [_corrida("with_skill", "--curate-plan", ["agent/skills/s/SKILL.md"]),
                         _corrida("without_skill", "nada")]}
    assert ev.evaluar("s", [CASO], registro)["status"] == "VERIFIED"


def test_sin_corridas_no_hay_exito():
    r = ev.evaluar("s", [CASO], {"runs": [_corrida("with_skill", "--curate-plan")]})
    assert r["status"] == "UNVERIFIED"
    assert r["results"][0] == {"case": "c1", "status": "MISSING_RUN", "missing_modes": ["without_skill"]}


def test_un_registro_de_otra_skill_se_rechaza():
    r = ev.evaluar("s", [CASO], {"skill": "otra", "runs": []})
    assert r["ok"] is False and r["error_code"] == "SKILL_MISMATCH"


def test_la_cli_valida_los_casos(capsys):
    assert ev.main(["--skill", "vault-curate", "--check-cases"]) == 0
    assert ev.main(["--skill", "no-existe", "--check-cases"]) == 1
    assert "INVALID_CASES" in capsys.readouterr().out
