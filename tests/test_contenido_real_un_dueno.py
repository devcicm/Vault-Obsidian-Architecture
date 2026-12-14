"""P10 — «contenido real» tiene un dueño: el gate y la profundidad no se separan.

AP-11 (el gate de escritura) y AP-79 (la profundidad que mide el audit) se
apoyan en las mismas dos funciones del núcleo, `lineas_reales` y
`palabras_reales` (`vault.kernel.contenido`). Sus umbrales sí son distintos
y a propósito: el gate bloquea la nota que no tiene contenido (3 líneas y 10
palabras reales), mientras la profundidad informa del nivel de una nota que
ya existe (lead de 2 oraciones y 20 palabras más las capas). Lo que no puede
ser es que las dos medidas diverjan sobre *qué es contenido*: cuando eso
pasa, la puerta y la auditoría dan dos verdades sobre la misma nota (AP-57,
AP-44).

Este test fija ese dueño: si alguien reimplementa el criterio en el gate o en
la profundidad, el test falla.
"""

import pytest

from apoyo import nota
from vault_io import reset_vault_root, set_vault_root

CUERPO_SOLO_PALABRAS = (
    "# Nota\n\npalabra palabra palabra\npalabra palabra palabra\n"
    "palabra palabra\n"
)


@pytest.fixture()
def vault(tmp_path, monkeypatch):
    (tmp_path / "07_Knowledge").mkdir(parents=True)
    set_vault_root(tmp_path)
    monkeypatch.setenv("VAULT_ROOT", str(tmp_path))
    monkeypatch.setenv("VAULT_AGENT", "test-p10")
    yield tmp_path
    reset_vault_root()


def test_el_gate_mide_con_el_dueno_del_contenido_real():
    from vault.kernel.contenido import lineas_reales, palabras_reales
    from vault_write import _check_content_gate, _content_gate_reason

    # 4 líneas reales (el H1 cuenta) pero 9 palabras: el gate lo rechaza por
    # palabras, y el motivo lo dice con el número del dueño.
    assert len(lineas_reales(CUERPO_SOLO_PALABRAS)) == 4
    assert len(palabras_reales(CUERPO_SOLO_PALABRAS)) == 9
    assert _check_content_gate(CUERPO_SOLO_PALABRAS, "07_Knowledge") is False
    motivo = _content_gate_reason(CUERPO_SOLO_PALABRAS, "07_Knowledge") or ""
    assert "9 real word(s)" in motivo, motivo

    # 4 líneas y 10 palabras: el gate lo deja pasar.
    con_diez = "\n".join([CUERPO_SOLO_PALABRAS.rstrip("\n"), "palabra"])
    assert len(palabras_reales(con_diez)) == 10
    assert _check_content_gate(con_diez, "07_Knowledge") is True


def test_la_profundidad_mide_con_el_mismo_dueno():
    from vault.kernel.contenido import (
        LEAD_MIN_ORACIONES,
        LEAD_MIN_PALABRAS,
        palabras_reales,
        profundidad_de_nota,
    )

    cuerpo = (
        "# Nota\n\n"
        "src/ contiene ochenta dominios de analisis con su servicio y su port.\n"
        "Cada dominio se verifica contra fixtures o contra la herramienta real.\n"
        "\n## Contexto\n\nUn parrafo de contexto con contenido real.\n"
    )
    lead = profundidad_de_nota(cuerpo)
    assert lead["nivel"] >= 1, lead
    # El lead se mide con las palabras reales del mismo dueño.
    assert len(palabras_reales(cuerpo.split("## Contexto")[0])) > LEAD_MIN_PALABRAS
    assert LEAD_MIN_ORACIONES == 2


def test_una_nota_sin_lead_no_es_un_bloqueo_del_audit(vault):
    """El gate y la profundidad miden cosas distintas a propósito: la puerta
    bloquea la nota vacía; la profundidad informa del nivel. Una nota que pasa
    el gate puede no tener lead: eso se informa, no se bloquea."""
    import vault_audit

    (vault / "07_Knowledge" / "muro.md").write_text(
        nota({
            "title": "Muro",
            "type": "knowledge",
            "category": "concept",
            "status": "draft",
            "tags": ["rea"],
            "agent": "test",
            "id": "1",
            "createdAt": "2026-12-08T00:00:00.000Z",
            "updatedAt": "2026-12-08T00:00:00.000Z",
            "cia_integrity": "medium",
            "cia_availability": "medium",
            "cia_sensitivity": "internal",
        }, CUERPO_SOLO_PALABRAS),
        encoding="utf-8",
    )

    r = vault_audit.vault_audit()

    blockers = {b["id"] for b in r["toReach100"]["blockers"]}
    assert "notesWithoutLead" not in blockers, blockers
