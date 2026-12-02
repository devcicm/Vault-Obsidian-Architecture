"""RSC-1, L3: `--accept-plan` en las tools con ensayo y modo real (plan 2026-11-30).

El ensayo publica `plan_id`. El modo real con `--accept-plan <id>` repite el
ensayo y solo escribe si su huella coincide. Si el vault cambió entre medias,
responde `PLAN_CHANGED` y no escribe nada.
"""

import pytest

from apoyo import correr_en_proceso as _correr
from vault.kernel import huella_de_plan as hp

CUERPO = "\n# Guía\n\nCuerpo.\n"


def test_la_huella_del_resultado_ignora_lo_volatil():
    a = {"ok": True, "timestamp": "2026-11-30T10:00:00Z", "vault_says": {"m": 1},
         "changes": [{"path": "a\\b.md", "at": "2026-11-30T10:00:00Z"}], "plan_id": "x"}
    b = {"changes": [{"at": "2026-12-01T11:00:00Z", "path": "a/b.md"}], "ok": True,
         "vault_says": {"m": 2}}
    assert hp.huella_de_resultado(a) == hp.huella_de_resultado(b)
    # Un UUID recién estrenado por el ensayo no cambia el plan.
    u1 = {"id": "f2192ed3-d3db-4054-99f4-93d17cc879b6"}
    u2 = {"id": "05351514-075f-44f9-af5a-b4bb121e33cf"}
    assert hp.huella_de_resultado(u1) == hp.huella_de_resultado(u2)
    # El orden de una lista de cambios sí es parte del plan.
    c = {"ok": True, "changes": [{"path": "b.md"}, {"path": "a.md"}]}
    d = {"ok": True, "changes": [{"path": "a.md"}, {"path": "b.md"}]}
    assert hp.huella_de_resultado(c) != hp.huella_de_resultado(d)


def test_con_plan_aceptado_no_aplica_si_el_plan_cambio():
    from vault_errors import con_plan_aceptado
    llamadas = []
    ensayo = {"ok": True, "changes": ["a"]}
    bueno = hp.huella_de_resultado(ensayo)

    r = con_plan_aceptado("t", "0" * 16, lambda: ensayo, lambda: llamadas.append(1) or {"ok": True})
    assert r["error_code"] == "PLAN_CHANGED" and r["plan_id"] == bueno and llamadas == []

    r = con_plan_aceptado("t", bueno, lambda: ensayo, lambda: {"ok": True, "written": 1})
    assert r["plan_accepted"] == bueno and r["written"] == 1

    error = {"ok": False, "error_code": "NOTE_NOT_FOUND"}
    assert con_plan_aceptado("t", bueno, lambda: error, lambda: {"ok": True}) is error


@pytest.fixture
def vault(tmp_path):
    v = tmp_path / "v"
    v.mkdir()
    assert _correr("vault_init", vault=v, agente="pytest").codigo == 0
    return v


def _nota(vault, rel, fm):
    p = vault / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(f"---\n{fm}\n---\n{CUERPO}".encode("utf-8"))
    return p


def test_supersede_acepta_su_plan_y_rechaza_uno_viejo(vault):
    _nota(vault, "07_Knowledge/nueva-guia.md", "title: Nueva Guia")
    vieja = _nota(vault, "07_Knowledge/vieja-guia.md", "title: Vieja Guia")
    base = ("--path", "07_Knowledge/vieja-guia.md", "--by", "nueva-guia")

    e1 = _correr("vault_supersede", *base, vault=vault, agente="pytest").envelope
    e2 = _correr("vault_supersede", *base, vault=vault, agente="pytest").envelope
    assert e1["plan_id"] and e1["plan_id"] == e2["plan_id"], "dos ensayos seguidos, mismo plan"

    # Otro plan (un --by distinto) no se acepta con este plan_id, y no escribe.
    _nota(vault, "07_Knowledge/otra-guia.md", "title: Otra Guia")
    antes = vieja.read_bytes()
    r = _correr("vault_supersede", "--path", "07_Knowledge/vieja-guia.md", "--by", "otra-guia",
                "--accept-plan", e1["plan_id"], vault=vault, agente="pytest")
    assert r.codigo != 0 and r.envelope["error_code"] == "PLAN_CHANGED"
    assert vieja.read_bytes() == antes

    r = _correr("vault_supersede", *base, "--accept-plan", e1["plan_id"],
                vault=vault, agente="pytest")
    assert r.codigo == 0, r.envelope
    assert r.envelope["plan_accepted"] == e1["plan_id"]
    assert "superseded_by" in vieja.read_text(encoding="utf-8")


def test_frontmatter_completar_no_escribe_si_el_vault_cambio(vault):
    nota = _nota(vault, "07_Knowledge/sin-campos.md", "title: Sin Campos")
    ensayo = _correr("vault_frontmatter_completar", vault=vault, agente="pytest").envelope
    assert ensayo["plan_id"]

    # Entre el ensayo y la ejecución aparece otra nota por completar.
    _nota(vault, "07_Knowledge/otra-sin-campos.md", "title: Otra")
    antes = nota.read_bytes()
    r = _correr("vault_frontmatter_completar", "--accept-plan", ensayo["plan_id"],
                vault=vault, agente="pytest")
    assert r.envelope["error_code"] == "PLAN_CHANGED"
    assert r.envelope["plan_expected"] == ensayo["plan_id"]
    assert nota.read_bytes() == antes

    nuevo = _correr("vault_frontmatter_completar", vault=vault, agente="pytest").envelope
    r = _correr("vault_frontmatter_completar", "--accept-plan", nuevo["plan_id"],
                vault=vault, agente="pytest")
    assert r.codigo == 0 and r.envelope["plan_accepted"] == nuevo["plan_id"], r.envelope
    assert nota.read_bytes() != antes


@pytest.mark.parametrize("tool,argv", [
    ("vault_frontmatter_heal", ()),
    ("vault_history_compact", ()),
    ("vault_project", ("--heal",)),
    ("vault_propagate", ("--curate-plan",)),
])
def test_el_ensayo_publica_plan_id_y_un_id_ajeno_no_escribe(vault, tool, argv):
    ensayo = _correr(tool, *argv, vault=vault, agente="pytest")
    assert ensayo.codigo == 0, ensayo.envelope
    assert len(ensayo.envelope["plan_id"]) == hp.LONGITUD

    real = {"vault_project": ("--heal",), "vault_propagate": ("--curate-apply",)}.get(tool, ())
    r = _correr(tool, *real, "--accept-plan", "0" * hp.LONGITUD, vault=vault, agente="pytest")
    assert r.codigo != 0 and r.envelope["error_code"] == "PLAN_CHANGED", r.envelope
    assert r.envelope["plan_id"] == ensayo.envelope["plan_id"]


@pytest.mark.parametrize("tool,argv", [
    ("vault_frontmatter_heal", ("--check",)),
    ("vault_frontmatter_completar", ("--check",)),
])
def test_aceptar_y_solo_medir_se_contradicen(vault, tool, argv):
    r = _correr(tool, *argv, "--accept-plan", "0" * hp.LONGITUD, vault=vault, agente="pytest")
    assert r.codigo != 0 and r.envelope["error_code"] == "CONFLICTING_ARGS"


@pytest.mark.parametrize("tool,argv", [
    ("vault_project", ("--list",)),
    ("vault_propagate", ("--curate-plan",)),
])
def test_accept_plan_fuera_de_su_modo_es_un_error_de_uso(vault, tool, argv):
    r = _correr(tool, *argv, "--accept-plan", "0" * hp.LONGITUD, vault=vault, agente="pytest")
    assert r.codigo != 0


@pytest.mark.parametrize("tool,argv", [
    ("vault_frontmatter_heal", ()),
    ("vault_frontmatter_completar", ()),
    ("vault_history_compact", ()),
    ("vault_project", ("--heal",)),
    ("vault_propagate", ("--curate-plan",)),
])
def test_dos_ensayos_seguidos_publican_el_mismo_plan_id(vault, tool, argv):
    """Paridad del `plan_id`: sin cambios en el vault, el ensayo es determinista.

    Si la huella dependiera de la hora, del orden de lectura o de un contador,
    ningún `--accept-plan` podría aceptarse nunca: el modo real repite el
    ensayo y compara.
    """
    uno = _correr(tool, *argv, vault=vault, agente="pytest")
    dos = _correr(tool, *argv, vault=vault, agente="pytest")
    assert uno.codigo == 0 and dos.codigo == 0, (uno.envelope, dos.envelope)
    assert uno.envelope["plan_id"] == dos.envelope["plan_id"]
