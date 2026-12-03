"""FLAG-003 — reparar un enlace roto entrante sin mover ni renombrar.

Caso real (2026-11-30): una nota con slug heredado (`...-251`) y un enlace que
apuntaba al slug actual (`...-2-5-1`). `vault_write` no renombra y mover la
nota reescribiría todos sus backlinks. `vault_move --relink` reescribe solo el
enlace roto de una nota, conservando ancla y alias.
"""

from apoyo import correr_tool, escribir_nota

BASE = {"type": "pattern", "status": "draft", "agent": "pytest",
        "createdAt": "2026-12-02T00:00:00Z", "updatedAt": "2026-12-02T00:00:00Z"}


def _vault(tmp_path):
    vault = tmp_path / "vault"
    vault.mkdir()
    assert correr_tool("vault_init", vault=vault).envelope["ok"]
    escribir_nota(vault, "19_Audits/auditoria-teseo-251.md",
                  {**BASE, "id": "a", "title": "Auditoria teseo 2.5.1"}, "# A\n\nCuerpo.\n")
    escribir_nota(vault, "04_Sessions/sesion.md", {**BASE, "id": "s", "title": "Sesion"},
                  "# S\n\nVer [[auditoria-teseo-2-5-1#Hallazgos|la auditoria]].\n"
                  "Y [[otra-rota]] sigue igual.\n")
    return vault


def test_relink_reescribe_solo_el_enlace_roto_pedido(tmp_path):
    vault = _vault(tmp_path)
    env = correr_tool("vault_move", "--relink", "--in", "04_Sessions/sesion.md",
                      "--link", "auditoria-teseo-2-5-1", "--to", "19_Audits/auditoria-teseo-251.md",
                      "--json", vault=vault).envelope
    assert env["ok"], env
    assert env["links_changed"] == 1
    texto = (vault / "04_Sessions/sesion.md").read_text(encoding="utf-8")
    assert "[[auditoria-teseo-251#Hallazgos|la auditoria]]" in texto
    assert "[[otra-rota]]" in texto
    assert (vault / "19_Audits/auditoria-teseo-251.md").is_file()  # nada se movió


def test_relink_en_ensayo_no_escribe(tmp_path):
    vault = _vault(tmp_path)
    antes = (vault / "04_Sessions/sesion.md").read_bytes()
    env = correr_tool("vault_move", "--relink", "--dry-run", "--in", "04_Sessions/sesion.md",
                      "--link", "auditoria-teseo-2-5-1", "--to", "19_Audits/auditoria-teseo-251.md",
                      "--json", vault=vault).envelope
    assert env["ok"] and env["links_changed"] == 1 and env["dry_run"]
    assert (vault / "04_Sessions/sesion.md").read_bytes() == antes


def test_relink_sin_enlace_roto_es_error_y_no_escribe(tmp_path):
    vault = _vault(tmp_path)
    antes = (vault / "04_Sessions/sesion.md").read_bytes()
    env = correr_tool("vault_move", "--relink", "--in", "04_Sessions/sesion.md",
                      "--link", "no-esta", "--to", "19_Audits/auditoria-teseo-251.md",
                      "--json", vault=vault).envelope
    assert not env["ok"]
    assert env["error_code"] == "LINK_NOT_FOUND"
    assert (vault / "04_Sessions/sesion.md").read_bytes() == antes


def test_relink_exige_sus_tres_argumentos(tmp_path):
    vault = _vault(tmp_path)
    env = correr_tool("vault_move", "--relink", "--in", "04_Sessions/sesion.md",
                      "--json", vault=vault).envelope
    assert not env["ok"] and env["error_code"] == "INVALID_INPUT"
