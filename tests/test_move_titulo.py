# -*- coding: utf-8 -*-
"""P1 — `vault_move --title` retitula una nota sin editarla a mano.

Hasta 2026-12-10 cambiar el título de una nota ya escrita exigía `vault_move`
más una edición quirúrgica del `title:` y del H1: dos escrituras fuera del
dueño del bloque y sin fila en el change-log. Medido sobre el onboarding de
`rea`: las notas de esqueleto conservaban el título viejo tras el movimiento,
y P7 no tenía con qué migrarlas.
"""

from pathlib import Path

from apoyo import correr_tool  # noqa: E402

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "vault_move.py"


def _run(raiz: Path, *args: str) -> dict:
    return correr_tool("vault_move", *args, "--json", vault=raiz).envelope


def _nota(ruta: Path, titulo: str, cuerpo: str = "Cuerpo.") -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(
        "---\n"
        f"title: {titulo}\n"
        "status: draft\n"
        "type: knowledge\n"
        "updatedAt: 2020-01-01T00:00:00.000Z\n"
        "---\n"
        f"# {titulo}\n\n{cuerpo}\n",
        encoding="utf-8",
    )


def test_retitula_en_sitio_y_refresca_el_h1(tmp_path):
    raiz = tmp_path / "vault"
    (raiz / "00_System").mkdir(parents=True)
    nota = raiz / "07_Knowledge" / "nota.md"
    _nota(nota, "Título viejo")

    sobre = _run(raiz, "--from", "07_Knowledge/nota.md", "--title", "Título nuevo")

    assert sobre["ok"] is True, sobre
    assert sobre["title"] == {"from": "Título viejo", "to": "Título nuevo", "h1": True}
    assert sobre["change_log"]["action"] == "curated"
    texto = nota.read_text(encoding="utf-8")
    assert "title: Título nuevo" in texto
    assert "# Título nuevo" in texto
    assert "Título viejo" not in texto
    assert "updatedAt: 2020-01-01" not in texto, "AP-13: updatedAt no se refrescó"


def test_no_toca_un_h1_que_no_era_el_titulo(tmp_path):
    # El H1 es contenido cuando dice otra cosa; reescribirlo sería decidir
    # por quien escribió la nota.
    raiz = tmp_path / "vault"
    (raiz / "00_System").mkdir(parents=True)
    nota = raiz / "07_Knowledge" / "nota.md"
    nota.parent.mkdir(parents=True)
    nota.write_text(
        "---\ntitle: Título viejo\ntype: knowledge\n---\n"
        "# Cómo funciona el sistema\n\nCuerpo.\n",
        encoding="utf-8",
    )

    sobre = _run(raiz, "--from", "07_Knowledge/nota.md", "--title", "Título nuevo")

    assert sobre["ok"] is True, sobre
    assert sobre["title"]["h1"] is False
    texto = nota.read_text(encoding="utf-8")
    assert "title: Título nuevo" in texto
    assert "# Cómo funciona el sistema" in texto


def test_mueve_y_retitula_en_la_misma_operacion(tmp_path):
    raiz = tmp_path / "vault"
    (raiz / "00_System").mkdir(parents=True)
    origen = raiz / "07_Knowledge" / "vieja.md"
    _nota(origen, "Vieja")
    apunta = raiz / "07_Knowledge" / "apunta.md"
    _nota(apunta, "Apunta", "Ver [[vieja]].")

    sobre = _run(raiz, "--from", "07_Knowledge/vieja.md",
                 "--to", "07_Knowledge/nueva.md", "--title", "Nueva")

    assert sobre["ok"] is True, sobre
    assert sobre["title_change"] == {"from": "Vieja", "to": "Nueva", "h1": True}
    assert sobre["title_change_log"]["action"] == "curated"
    destino = raiz / "07_Knowledge" / "nueva.md"
    assert "# Nueva" in destino.read_text(encoding="utf-8")
    # Mover sigue reescribiendo los enlaces entrantes (AP-14).
    assert "[[nueva]]" in apunta.read_text(encoding="utf-8")
    assert not origen.exists()


def test_dry_run_informa_sin_escribir(tmp_path):
    raiz = tmp_path / "vault"
    (raiz / "00_System").mkdir(parents=True)
    nota = raiz / "07_Knowledge" / "nota.md"
    _nota(nota, "Título viejo")
    antes = nota.read_bytes()

    sobre = _run(raiz, "--from", "07_Knowledge/nota.md",
                 "--title", "Título nuevo", "--dry-run")

    assert sobre["ok"] is True, sobre
    assert sobre["changed"] is True
    assert sobre["change_log"] is None
    assert nota.read_bytes() == antes


def test_title_vacio_es_invalido(tmp_path):
    raiz = tmp_path / "vault"
    (raiz / "00_System").mkdir(parents=True)
    _nota(raiz / "07_Knowledge" / "nota.md", "Título viejo")

    sobre = _run(raiz, "--from", "07_Knowledge/nota.md", "--title", "   ")

    assert sobre["ok"] is False, sobre
    assert sobre["error_code"] == "INVALID_INPUT"
