"""El límite de longitud del slug es parte de la fuente única (BUG-040, BUG-004).

Hasta 2026-12-02 cada tool truncaba el slug por su cuenta: bug, incident, ncr,
risk, privacy y bibliography a 60; code_review a 32; write y read a 200; slo y
release no truncaban. Nada decía cuál era el límite de quién, y code_review
cortaba sin quitar el guion que quedaba colgando (BUG-004).

Ahora el límite vive en `vault_lib.LIMITE_SLUG` y se aplica con `slug_acotado`.
Cada familia conserva el límite que ya usaba: cambiarlo renombraría notas ya
escritas y re-guardarlas las duplicaría.
"""

import re
from pathlib import Path

import pytest

from vault_lib import LIMITE_SLUG, slug_acotado, slugify_strict

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"

TITULO_LARGO = "Una palabra " * 40


@pytest.mark.parametrize("familia,limite", [
    ("dominio", 60), ("revision", 32), ("nota", 200), ("registro", None),
])
def test_cada_familia_conserva_su_limite(familia, limite):
    """Cambiar un valor renombra las notas de esa familia: es un contrato."""
    assert LIMITE_SLUG[familia] == limite
    slug = slug_acotado(TITULO_LARGO, familia)
    if limite is None:
        assert slug == slugify_strict(TITULO_LARGO)
    else:
        assert 0 < len(slug) <= limite


def test_el_corte_no_deja_guion_colgando():
    """BUG-004: `[:32]` tras el slug estricto podía cortar justo tras un guion."""
    titulo = "a" * 31 + " bcd"  # el carácter 32 es el guion
    assert slugify_strict(titulo)[:32].endswith("-")
    assert slug_acotado(titulo, "revision") == "a" * 31


def test_un_titulo_corto_no_cambia():
    for familia in LIMITE_SLUG:
        assert slug_acotado("Caída del login", familia) == "caida-del-login"


@pytest.mark.parametrize("modulo,familia", [
    ("vault_bug_save", "dominio"), ("vault_incident_save", "dominio"),
    ("vault_ncr_save", "dominio"), ("vault_risk_save", "dominio"),
    ("vault_privacy_save", "dominio"), ("vault_slo_save", "registro"),
    ("vault_release_save", "registro"),
])
def test_cada_save_deriva_el_nombre_con_su_familia(modulo, familia):
    mod = __import__(modulo)
    derivar = getattr(mod, "_slug", None) or getattr(mod, "slugify")
    assert derivar(TITULO_LARGO) == slug_acotado(TITULO_LARGO, familia)


def test_vault_write_usa_el_limite_de_nota():
    import vault_write
    assert vault_write.slugify(TITULO_LARGO) == slug_acotado(TITULO_LARGO, "nota")


#: Excepciones con motivo. `vault_ingest` nombra la fuente archivada por su
#: contenido (`<slug>-<huella>.md`) con el slug no estricto: pasarlo a
#: `slug_acotado` renombraría las fuentes ya archivadas y la siguiente ingesta
#: de la misma fuente la archivaría dos veces.
_TRUNCADO_JUSTIFICADO = {"vault_ingest.py"}


def test_ninguna_tool_trunca_el_slug_por_su_cuenta():
    """Guard anti-drift: el número mágico vuelve a ser una segunda fuente."""
    patron = re.compile(r"slugify(?:_strict)?\([^)]*\)\s*\[\s*:\s*\d+")
    culpables = [
        f"{p.name}:{n}"
        for p in sorted(SCRIPTS.glob("*.py")) if p.name not in _TRUNCADO_JUSTIFICADO
        for n, linea in enumerate(p.read_text(encoding="utf-8").splitlines(), 1)
        if patron.search(linea)
    ]
    assert culpables == [], culpables
