# -*- coding: utf-8 -*-
"""P7 — `vault_standard_upgrade --upgrade-notes` migra los esqueletos viejos.

El onboard sembró `title: "<project> - Esqueleto de <Sección>"` hasta
2026-12-08; al pasar al nombre estable (`<project> - Esqueleto - <Folder>`)
las notas ya escritas se quedaron con el viejo y el título mentía sobre la
sección. La migración usa el dueño del título (`vault_move.retitle_note`), no
reescribe a mano, y respeta lo que no reconoce: una nota de 0 bytes se nombra
y no se toca.
"""

from pathlib import Path

from apoyo import correr_tool  # noqa: E402

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "vault_standard_upgrade.py"


def _run(raiz: Path, *args: str) -> dict:
    return correr_tool("vault_standard_upgrade", *args, vault=raiz).envelope


def _nota(titulo: str, cuerpo: str = "") -> str:
    return (f"---\ntitle: {titulo}\nstatus: draft\ntype: index\n---\n\n{cuerpo}\n")


def _vault(tmp_path):
    raiz = tmp_path / "vault"
    (raiz / "00_System").mkdir(parents=True)
    for carpeta in ("18_Bugs", "07_Knowledge"):
        (raiz / carpeta).mkdir()
    (raiz / "18_Bugs" / "bugs.md").write_text(
        _nota("rea - Esqueleto de Bugs", "## Pendientes\n\n- uno"), encoding="utf-8")
    (raiz / "18_Bugs" / "ya-estable.md").write_text(
        _nota("rea - Esqueleto - 18_Bugs"), encoding="utf-8")
    (raiz / "07_Knowledge" / "ajena.md").write_text(
        _nota("Cómo funciona el login"), encoding="utf-8")
    (raiz / "07_Knowledge" / "vacia.md").write_text("", encoding="utf-8")
    return raiz


def test_migra_solo_el_titulo_viejo_y_conserva_el_resto(tmp_path):
    raiz = _vault(tmp_path)
    antes_ajena = (raiz / "07_Knowledge" / "ajena.md").read_bytes()

    sobre = _run(raiz, "--upgrade-notes")

    assert sobre["ok"] is True, sobre
    assert [n["path"] for n in sobre["notes_retitled"]] == ["18_Bugs/bugs.md"], sobre
    assert sobre["notes_retitled"][0]["from"] == "rea - Esqueleto de Bugs"
    assert sobre["notes_retitled"][0]["to"] == "rea - Esqueleto - 18_Bugs"
    texto = (raiz / "18_Bugs" / "bugs.md").read_text(encoding="utf-8")
    assert "title: rea - Esqueleto - 18_Bugs" in texto
    assert "## Pendientes" in texto
    assert (raiz / "18_Bugs" / "ya-estable.md").read_text(
        encoding="utf-8").count("Esqueleto") == 1
    assert (raiz / "07_Knowledge" / "ajena.md").read_bytes() == antes_ajena


def test_dry_run_no_escribe_ni_deja_bitacora(tmp_path):
    raiz = _vault(tmp_path)
    antes = (raiz / "18_Bugs" / "bugs.md").read_bytes()

    sobre = _run(raiz, "--upgrade-notes", "--dry-run")

    assert sobre["ok"] is True, sobre
    assert sobre["dry_run"] is True
    assert [n["path"] for n in sobre["notes_retitled"]] == ["18_Bugs/bugs.md"]
    assert (raiz / "18_Bugs" / "bugs.md").read_bytes() == antes


def test_check_informa_sin_escribir(tmp_path):
    raiz = _vault(tmp_path)
    antes = (raiz / "18_Bugs" / "bugs.md").read_bytes()

    sobre = _run(raiz, "--upgrade-notes", "--check")

    assert sobre["ok"] is True, sobre
    assert sobre["dry_run"] is True
    assert (raiz / "18_Bugs" / "bugs.md").read_bytes() == antes


def test_nota_vacia_se_nombra_y_no_se_reescribe(tmp_path):
    raiz = _vault(tmp_path)

    sobre = _run(raiz, "--upgrade-notes")

    assert sobre["ok"] is True, sobre
    assert "07_Knowledge/vacia.md" in sobre["notes_empty"], sobre
    assert (raiz / "07_Knowledge" / "vacia.md").read_bytes() == b""


def test_segunda_pasada_es_idempotente(tmp_path):
    raiz = _vault(tmp_path)
    _run(raiz, "--upgrade-notes")

    sobre = _run(raiz, "--upgrade-notes")

    assert sobre["ok"] is True, sobre
    assert sobre["notes_retitled"] == [], sobre


def test_deja_fila_curated_en_el_change_log(tmp_path):
    raiz = _vault(tmp_path)

    _run(raiz, "--upgrade-notes")

    # El dueño de la bitácora escribe `00_System/change-log.json` (o .jsonl).
    candidatos = list((raiz / "00_System").glob("change-log*"))
    assert candidatos, "no se creó la bitácora del dueño"
    texto = candidatos[0].read_text(encoding="utf-8", errors="replace")
    assert "curated" in texto and "Esqueleto" in texto
