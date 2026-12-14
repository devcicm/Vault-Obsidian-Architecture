# -*- coding: utf-8 -*-
"""P9 — `vault_delete --rewrite-links` no deja enlaces rotos al borrar.

Hasta 2026-12-10 `vault_delete` avisaba de los enlaces entrantes
(`inbound_links`) pero solo sabía borrar: quien quería fusionar dos notas
tenía que reescribir los enlaces a mano o mover la nota antes de borrarla.
Con `--to`, los enlaces se reapuntan al destino; sin `--to`, se desenlazan
conservando el texto visible. Los ambiguos no se tocan —elegir uno sería
inventar la identidad (AP-17)— y se reportan.
"""

from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"
BS = chr(92)

from apoyo import correr_tool  # noqa: E402

FORMAS = [
    ("[[objetivo]]", "objetivo"),
    ("[[objetivo|alias]]", "alias"),
    ("[[objetivo#Sección]]", "objetivo > Sección"),
    ("[[07_Knowledge/objetivo.md]]", "objetivo"),
    ("![[objetivo]]", "objetivo"),
    ("[texto](objetivo.md)", "texto"),
    ("| [[objetivo" + BS + "|alias]] |", "| alias |"),
]


def _run(raiz: Path, *args: str) -> dict:
    return correr_tool("vault_delete", *args, vault=raiz).envelope


def _nota(titulo: str, cuerpo: str) -> str:
    return f"---\ntitle: {titulo}\nstatus: draft\ntype: knowledge\n---\n# {titulo}\n\n{cuerpo}\n"


@pytest.fixture
def raiz(tmp_path):
    r = tmp_path / "vault"
    (r / "00_System").mkdir(parents=True)
    k = r / "07_Knowledge"
    k.mkdir()
    (k / "objetivo.md").write_text(_nota("objetivo", "sin enlaces"), encoding="utf-8")
    (k / "destino.md").write_text(_nota("destino", "la que queda"), encoding="utf-8")
    (k / "apunta.md").write_text(
        _nota("apunta", "\n".join(f for f, _ in FORMAS)), encoding="utf-8")
    (k / "ajena.md").write_text(_nota("ajena", "ver [[otra]]"), encoding="utf-8")
    return r


def test_rewrite_links_con_to_reapunta_al_destino(raiz):
    sobre = _run(raiz, "--path", "07_Knowledge/objetivo.md", "--reason", "fusionada",
                 "--rewrite-links", "--to", "07_Knowledge/destino.md")

    assert sobre["ok"] is True, sobre
    assert sobre["links_rewritten"] == 1, sobre
    assert sobre["links_rewrite_mode"] == "to"
    assert not (raiz / "07_Knowledge" / "objetivo.md").exists()
    texto = (raiz / "07_Knowledge" / "apunta.md").read_text(encoding="utf-8")
    assert "[[destino]]" in texto
    assert "[[destino|alias]]" in texto
    assert "[[destino#Sección]]" in texto
    assert "[[07_Knowledge/destino.md]]" in texto
    assert "![[destino]]" in texto
    assert "[texto](destino.md)" in texto
    assert "[[objetivo" not in texto
    assert (raiz / "07_Knowledge" / "ajena.md").read_text(
        encoding="utf-8").count("[[otra]]") == 1


def test_rewrite_links_sin_to_desenlaza_conservando_el_texto(raiz):
    sobre = _run(raiz, "--path", "07_Knowledge/objetivo.md", "--reason", "fusionada",
                 "--rewrite-links")

    assert sobre["ok"] is True, sobre
    assert sobre["links_rewrite_mode"] == "unlink"
    assert sobre["links_rewritten"] == 1, sobre
    lineas = (raiz / "07_Knowledge" / "apunta.md").read_text(
        encoding="utf-8").splitlines()
    for escrita, visible in FORMAS:
        assert visible in lineas, f"{escrita!r} no dejó {visible!r}"
        assert escrita not in lineas, f"{escrita!r} sobrevivió al desenlace"
    assert not (raiz / "07_Knowledge" / "objetivo.md").exists()


def test_rewrite_links_no_toca_un_enlace_ambiguo(raiz):
    # Dos notas responden a `objetivo` sin ruta: elegir una sería inventarla.
    (raiz / "08_Runbooks").mkdir()
    (raiz / "08_Runbooks" / "objetivo.md").write_text(
        _nota("objetivo", "homónima"), encoding="utf-8")

    sobre = _run(raiz, "--path", "07_Knowledge/objetivo.md", "--reason", "prueba",
                 "--rewrite-links")

    assert sobre["ok"] is True, sobre
    texto = (raiz / "07_Knowledge" / "apunta.md").read_text(encoding="utf-8")
    assert "[[objetivo]]" in texto
    assert "07_Knowledge/apunta.md" in sobre["rewrite_ambiguous"], sobre


def test_rewrite_links_y_refuse_if_linked_son_incompatibles(raiz):
    sobre = _run(raiz, "--path", "07_Knowledge/objetivo.md", "--reason", "prueba",
                 "--rewrite-links", "--refuse-if-linked")

    assert sobre["ok"] is False, sobre
    assert sobre["error_code"] == "INVALID_INPUT"
    assert (raiz / "07_Knowledge" / "objetivo.md").is_file()


def test_to_tiene_que_existir(raiz):
    sobre = _run(raiz, "--path", "07_Knowledge/objetivo.md", "--reason", "prueba",
                 "--rewrite-links", "--to", "07_Knowledge/no-existe.md")

    assert sobre["ok"] is False, sobre
    assert sobre["error_code"] == "FILE_NOT_FOUND"
    assert (raiz / "07_Knowledge" / "objetivo.md").is_file()


def test_dry_run_informa_sin_reescribir_ni_borrar(raiz):
    antes = (raiz / "07_Knowledge" / "apunta.md").read_bytes()

    sobre = _run(raiz, "--path", "07_Knowledge/objetivo.md", "--reason", "prueba",
                 "--rewrite-links", "--to", "07_Knowledge/destino.md", "--dry-run")

    assert sobre["ok"] is True, sobre
    assert sobre["would_rewrite_links"] == 1, sobre
    assert (raiz / "07_Knowledge" / "objetivo.md").is_file()
    assert (raiz / "07_Knowledge" / "apunta.md").read_bytes() == antes
