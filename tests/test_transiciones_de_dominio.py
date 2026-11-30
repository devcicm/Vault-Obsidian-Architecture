"""PR-G2: transiciones de estado de dominio (G-02) y campos conservados (G-03).

La auditoría de gobierno midió que los `*_save` con estado validaban solo el
vocabulario: `vault_incident_save --status closed` seguido de `--status
detected` se aceptaba. Y que re-guardar sin `--impact` borraba el impacto que
la nota ya tenía. Aquí se mide cada contrato por la tool, como la usa un agente:

- Una transición que la tabla `DOMAIN_STATUS_TRANSITIONS` no permite se
  rechaza con `illegal_status_transition` (AP-41) y no escribe nada.
- Reabrir lo cerrado es legal solo con `--reopen_reason`.
- Sin `--status`, la nota conserva su estado previo.
- Un campo no pasado conserva el valor previo; pasarlo vacío lo borra.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from apoyo import correr_tool, entorno


@pytest.fixture()
def vault(tmp_path):
    raiz = tmp_path / "vault"
    raiz.mkdir()
    env = _env(raiz, tmp_path)
    assert correr_tool("vault_init", env=env).codigo == 0
    alta = correr_tool("vault_project", "--add", "demo", env=env)
    assert alta.codigo == 0, alta.stdout + alta.stderr
    return raiz


def _env(raiz: Path, tmp: Path):
    # El registro maestro va a tmp: un test no escribe el `~/.vault-master` real.
    return entorno(raiz, VAULT_MASTER=tmp / "master", VAULT_AGENT="pytest")


def _tool(vault: Path, nombre: str, *argv) -> dict:
    return correr_tool(nombre, *argv, env=_env(vault, vault.parent)).envelope


def _nota(vault: Path, envelope: dict) -> str:
    return (vault / envelope["path"]).read_text(encoding="utf-8")


# ── Casos por tool: (tool, argumentos fijos, camino legal, paso ilegal) ──────

CASOS = [
    ("vault_incident_save", ["--project", "demo", "--title", "Caída del índice"],
     ["investigating", "resolved", "closed"], "detected"),
    ("vault_ncr_save", ["--project", "demo", "--title", "Falta el responsable"],
     ["in_progress", "pending_verification", "closed"], "open"),
    ("vault_risk_save", ["--project", "demo", "--title", "Fuga de credenciales"],
     ["in_treatment", "closed"], "accepted"),
    ("vault_release_save", ["--project", "demo", "--version", "1.2.0"],
     ["in_progress", "deployed"], "planned"),
    ("vault_privacy_save", ["--project", "demo", "--title", "Correo de clientes",
                             "--purpose", "Avisos de pedido", "--legal_basis", "contract"],
     ["under_review", "closed"], "deprecated"),
    ("vault_bug_save", ["--project", "demo", "--title", "El buscador ignora acentos",
                         "--symptom", "Buscar «camión» no encuentra «camion»."],
     ["in_fix", "fixed"], "confirmed"),
]


def _ir_a(vault, tool, fijos, *estados):
    for estado in estados:
        env = _tool(vault, tool, *fijos, "--status", estado)
        assert env["ok"] is True, env
    return env


@pytest.mark.parametrize("tool,fijos,camino,ilegal", CASOS, ids=[c[0] for c in CASOS])
def test_una_transicion_ilegal_se_rechaza_sin_escribir(vault, tool, fijos, camino, ilegal):
    env = _ir_a(vault, tool, fijos, *camino)
    antes = _nota(vault, env)

    rechazo = _tool(vault, tool, *fijos, "--status", ilegal)
    assert rechazo["ok"] is False, rechazo
    assert rechazo["error"] == "illegal_status_transition"
    assert rechazo["norm_code"] == "AP-41"
    assert rechazo["from_status"] == camino[-1] and rechazo["to_status"] == ilegal
    assert ilegal not in rechazo["allowed"]
    assert _nota(vault, env) == antes


@pytest.mark.parametrize("tool,fijos,camino,ilegal", CASOS, ids=[c[0] for c in CASOS])
def test_sin_status_se_conserva_el_estado_previo(vault, tool, fijos, camino, ilegal):
    _ir_a(vault, tool, fijos, camino[0])
    env = _tool(vault, tool, *fijos)
    assert env["ok"] is True, env
    assert env["status"] == camino[0]


def test_reabrir_un_incidente_cerrado_exige_motivo(vault):
    fijos = ["--project", "demo", "--title", "Caída del índice"]
    _ir_a(vault, "vault_incident_save", fijos, "resolved", "closed")

    sin_motivo = _tool(vault, "vault_incident_save", *fijos, "--status", "investigating")
    assert sin_motivo["ok"] is False
    assert sin_motivo["requires_reason"] is True

    con_motivo = _tool(vault, "vault_incident_save", *fijos, "--status", "investigating",
                       "--reopen_reason", "Volvió a caer tras el despliegue")
    assert con_motivo["ok"] is True, con_motivo
    assert "reopen_reason: " in _nota(vault, con_motivo)


def test_re_guardar_sin_impact_conserva_el_impacto(vault):
    fijos = ["--project", "demo", "--title", "Caída del índice"]
    primera = _tool(vault, "vault_incident_save", *fijos,
                    "--impact", "Búsqueda caída veinte minutos.",
                    "--detected_at", "2026-06-01T14:30:00Z")
    assert primera["ok"] is True, primera

    segunda = _tool(vault, "vault_incident_save", *fijos, "--status", "investigating")
    assert segunda["ok"] is True, segunda
    assert segunda["path"] == primera["path"], "sin --detected_at se actualiza la previa"
    texto = _nota(vault, segunda)
    assert "Búsqueda caída veinte minutos." in texto
    assert "detected_at: 2026-06-01T14:30:00Z" in texto


def test_pasar_vacio_borra_el_campo(vault):
    fijos = ["--project", "demo", "--title", "Caída del índice"]
    _tool(vault, "vault_incident_save", *fijos, "--impact", "Búsqueda caída.")
    env = _tool(vault, "vault_incident_save", *fijos, "--impact", "")
    assert env["ok"] is True, env
    texto = _nota(vault, env)
    assert "Búsqueda caída." not in texto
    assert "_Pendiente de documentar el impacto" in texto


def test_el_historial_de_la_ncr_crece_con_cada_cambio_de_estado(vault):
    fijos = ["--project", "demo", "--title", "Falta el responsable",
             "--description", "Nadie firma el cierre."]
    _tool(vault, "vault_ncr_save", *fijos)
    env = _tool(vault, "vault_ncr_save", "--project", "demo",
                "--title", "Falta el responsable", "--status", "in_progress")
    assert env["ok"] is True, env
    texto = _nota(vault, env)
    assert "open → in_progress" in texto
    assert "Nadie firma el cierre." in texto
