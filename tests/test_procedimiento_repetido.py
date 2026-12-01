"""RSC-6, L6: a la tercera vez que un procedimiento se repite a mano, proponer automatizarlo.

El ejecutor levanta `vault_ronda --flag --kind procedimiento`; `--curate-plan`
agrupa por destino y procedimiento y publica `automation_candidates` a partir
de tres registros. Dos registros no bastan.
"""

import pytest

from apoyo import correr_en_proceso as _correr

DESTINO = "07_Knowledge/runbook-etl.md"
PASO = "Regenerar a mano el índice de columnas tras cada carga"


@pytest.fixture
def vault(tmp_path):
    v = tmp_path / "v"
    v.mkdir()
    assert _correr("vault_init", vault=v, agente="pytest").codigo == 0
    nota = v / DESTINO
    nota.parent.mkdir(parents=True, exist_ok=True)
    nota.write_text("---\ntitle: Runbook ETL\n---\n\n# Runbook\n\nPasos.\n", encoding="utf-8")
    return v


def _registrar(vault, observado=PASO, destino=DESTINO):
    r = _correr("vault_ronda", "--flag", "--kind", "procedimiento", "--observed", observado,
                "--target-note", destino, vault=vault, agente="pytest")
    assert r.codigo == 0, r.envelope
    return r.envelope["flag"]["flag_id"]


def _plan(vault):
    r = _correr("vault_propagate", "--curate-plan", vault=vault, agente="pytest")
    assert r.codigo == 0, r.envelope
    return r.envelope


def test_dos_registros_no_son_candidato(vault):
    _registrar(vault)
    _registrar(vault, PASO.upper() + "  ")
    plan = _plan(vault)
    assert plan["automation_candidates"] == []
    assert plan["summary"]["automation_candidates"] == 0


def test_tres_registros_del_mismo_procedimiento_son_candidato(vault):
    ids = [_registrar(vault), _registrar(vault, "  " + PASO.lower()), _registrar(vault)]
    # Otro procedimiento y otro destino no suman al grupo.
    _registrar(vault, "Otro paso distinto")
    _registrar(vault, destino="07_Knowledge/otra.md")
    plan = _plan(vault)
    [c] = plan["automation_candidates"]
    assert (c["target_note"], c["count"], c["flag_ids"]) == (DESTINO, 3, ids)
    assert plan["summary"]["automation_candidates"] == 1


def test_un_registro_descartado_no_cuenta(vault):
    ids = [_registrar(vault) for _ in range(3)]
    r = _correr("vault_propagate", "--resolve-flag", ids[0], "--flag-status", "dismissed",
                "--resolution-note", "No era el mismo paso", vault=vault, agente="pytest")
    assert r.codigo == 0, r.envelope
    assert _plan(vault)["automation_candidates"] == []
