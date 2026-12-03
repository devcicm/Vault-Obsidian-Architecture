"""RSC-3: el texto de una skill se audita como prompt (plan 2026-11-30).

Cada regla tiene un caso que falla y otro que pasa: una regla que nunca falla
no protege nada, y una que salta sobre texto sano se acaba eximiendo entera.
"""

from pathlib import Path

import pytest

from vault.meta_toolkit.estandar import auditoria_de_prompts as ap

ROOT = Path(__file__).resolve().parents[1]
EXISTENTES = ["vault-sesion", "vault-curate"]


def _kinds(texto):
    return [h["kind"] for h in ap.auditar_texto(texto, "x/SKILL.md", EXISTENTES)]


@pytest.mark.parametrize("regla,malo,bueno", [
    ("skill_modelo_retirado",
     "Llama a `claude-2.1` para resumir.",
     "Usa el modelo que el usuario tenga configurado; `claude-2-pasos` es un nombre de fase."),
    ("skill_frase_historica",
     "Antes se usaba `--root`; ahora se usa VAULT_ROOT.",
     "Ingest from a previously generated context pack JSON."),
    ("skill_enlace_a_skill_inexistente",
     "Ver `agent/skills/vault-fantasma/SKILL.md`.",
     "Ver `agent/skills/vault-sesion/SKILL.md` y [curar](../vault-curate/SKILL.md)."),
])
def test_cada_regla_falla_y_pasa(regla, malo, bueno):
    assert regla in _kinds(malo)
    assert regla not in _kinds(bueno)


def test_un_bloque_sin_cerrar_se_detecta_y_uno_cerrado_no():
    assert "skill_bloque_sin_cerrar" in _kinds("```bash\nvault_read\n")
    assert "skill_bloque_sin_cerrar" not in _kinds("```bash\nvault_read\n```\n")
    # Una valla indentada (dentro de una lista) no cuenta: se mide la columna 0.
    assert "skill_bloque_sin_cerrar" not in _kinds("- paso\n  ```\n")


def test_la_excepcion_con_motivo_exime_y_sin_motivo_es_un_hallazgo():
    con = "Antes se usaba X. <!-- prompt-audit: allow skill_frase_historica — cita textual del ADR-12 -->"
    sin = "Antes se usaba X. <!-- prompt-audit: allow skill_frase_historica -->"
    assert _kinds(con) == []
    kinds = _kinds(sin)
    assert "skill_excepcion_sin_motivo" in kinds
    # Sin motivo no exime: la frase sigue contando.
    assert "skill_frase_historica" in kinds


def test_la_excepcion_de_una_regla_no_exime_otra():
    linea = "claude-2 antes se usaba <!-- prompt-audit: allow skill_frase_historica — cita -->"
    assert _kinds(linea) == ["skill_modelo_retirado"]


def test_solo_se_audita_la_version_vigente(tmp_path):
    skills = tmp_path / "agent" / "skills"
    (skills / "vault-a").mkdir(parents=True)
    (skills / "vault-a" / "SKILL.md").write_text("# A\n\nRegla vigente.\n", encoding="utf-8")
    # La copia congelada es historia por diseño: no se audita ni se reescribe.
    (skills / "vault-a" / "SKILL-v1.0.md").write_text("Antes se usaba claude-2.\n", encoding="utf-8")
    assert ap.auditar_skills(skills, tmp_path) == []

    (skills / "vault-a" / "SKILL.md").write_text("Usa claude-instant-1.\n", encoding="utf-8")
    hallazgos = ap.auditar_skills(skills, tmp_path)
    assert [h["kind"] for h in hallazgos] == ["skill_modelo_retirado"]
    assert hallazgos[0]["detail"].startswith("agent/skills/vault-a/SKILL.md:1:")


def test_una_raiz_inexistente_no_revienta(tmp_path):
    assert ap.auditar_skills(tmp_path / "no-esta") == []


def test_las_skills_del_repo_estan_limpias():
    hallazgos = ap.auditar_skills(ROOT / "agent" / "skills", ROOT)
    assert hallazgos == [], hallazgos


def test_doc_sync_publica_los_hallazgos_de_la_auditoria():
    """La auditoría vive en la puerta `doc_sync`: si se desengancha, no mide nada."""
    import vault_grafo_import as gi

    fuente = gi.codigo_de(ROOT / "scripts" / "vault_doc_sync.py").read_text(encoding="utf-8")
    assert "auditoria_de_prompts.auditar_skills(" in fuente
