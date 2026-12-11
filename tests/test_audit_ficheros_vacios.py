"""AP-11 extremo: un `.md` de 0 bytes es un residuo, no una nota.

Medido en la curación de `rea` (2026-12): `vault_onboard` dejó dos ficheros de
0 bytes en `12_Bibliography` y el audit no los veía por ningún lado. Pedirles
frontmatter los convertía en deuda de nota y cuarentenarlos los volvía notas;
las dos cosas empeoran el vault. Se reportan como lo que son y se restan de
`notas_del_vault`, pero **no** de `all_notes`: el índice de enlaces sigue
resolviendo como Obsidian, para que una colisión de nombre se vea como AP-21
(criterio del consumidor, AP-44).
"""

from pathlib import Path

import pytest

import vault_audit
import vault_audit_catalog
import vault_io
from apoyo import escribir_nota

CUERPO = (
    "Primera línea con contenido real para el gate.\n"
    "Segunda línea con contenido real para el gate.\n"
    "Tercera línea con contenido real para el gate.\n"
)


@pytest.fixture
def vault(tmp_path):
    previo = vault_io.get_vault_root()
    for seccion in ("00_System", "07_Knowledge", "11_Code", "99_Index"):
        (tmp_path / seccion).mkdir(parents=True, exist_ok=True)
        (tmp_path / seccion / "index.md").write_text("# index\n", encoding="utf-8")
    vault_io.set_vault_root(tmp_path)
    yield tmp_path
    vault_io.set_vault_root(previo)


def test_el_detector_ve_solo_los_de_cero_bytes(vault):
    (vault / "07_Knowledge" / "vacio.md").write_bytes(b"")
    (vault / "07_Knowledge" / "real.md").write_text(CUERPO, encoding="utf-8")

    detectados = vault_audit._detect_empty_files()

    assert [e["path"] for e in detectados] == ["07_Knowledge/vacio.md"]
    assert detectados[0]["norm_code"] == "AP-11"
    assert detectados[0]["bytes"] == 0


def test_el_vacio_no_es_nota_pero_se_publica_y_penaliza(vault):
    (vault / "07_Knowledge" / "vacio.md").write_bytes(b"")

    r = vault_audit.vault_audit()

    assert [e["path"] for e in r["issues"]["emptyFiles"]] == ["07_Knowledge/vacio.md"]
    # No se le piden metadatos ni contrato: no es una nota.
    assert "07_Knowledge/vacio.md" not in [
        n["path"] for n in r["issues"]["missingFrontmatter"]
    ]
    assert "07_Knowledge/vacio.md" not in [
        n["path"] for n in r["issues"]["missingContract"]
    ]
    pena = [p for p in r["penalties"] if p["id"] == "empty_files"]
    assert pena and pena[0]["norm_code"] == "AP-11" and pena[0]["count"] == 1, pena
    blocker = [b for b in r["toReach100"]["blockers"] if b["id"] == "empty_files"]
    assert blocker and "07_Knowledge/vacio.md" in blocker[0]["sample_items"], blocker


def test_el_vacio_sigue_resolviendo_como_obsidian_para_ap21(vault):
    """No se excluye de `all_notes`: si comparte nombre con una nota real, el
    enlace por nombre es ambiguo y AP-21 tiene que verlo."""
    (vault / "07_Knowledge" / "dup.md").write_bytes(b"")
    (vault / "11_Code" / "dup.md").write_text(CUERPO, encoding="utf-8")
    escribir_nota(vault, "07_Knowledge/enlaces.md", {"title": "Enlaces"},
                  f"{CUERPO}[[dup]]")

    r = vault_audit.vault_audit()

    assert [a["link"] for a in r["issues"]["ambiguousLinks"]] == ["dup"]


def test_la_penalizacion_del_residuo_esta_en_el_registro():
    entrada = [p for p in vault_audit_catalog.PENALIZACIONES if p["id"] == "empty_files"]
    assert entrada == [{
        "id": "empty_files",
        "familia": "contenido",
        "norma": "AP-11",
        "por_unidad": 5,
        "tope": 20,
    }]
    assert "empty_files" in vault_audit._GUIA_PENALIZACION


def test_la_salud_resta_cinco_por_fichero_y_satura_a_veinte():
    tres = vault_audit.calcular_salud({"empty_files": 3})
    assert tres["healthScore"] == 85

    nueve = vault_audit.calcular_salud({"empty_files": 9})
    assert nueve["healthScore"] == 80
