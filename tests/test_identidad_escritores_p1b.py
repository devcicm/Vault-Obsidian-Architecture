"""P1b: los escritores fuera de `completar_identidad` también escriben
`owner` y `origin` (ADR-0007, 2026-12-02).

`vault_relation_add` (ERD), `vault_code_module`, `vault_migrate_docs` y el
reporte de `curacion.py` montan su frontmatter con `Frontmatter` y no pasan por
Autoría. Quedaban sin dueño ni origen. Ahora llaman a `Frontmatter.identidad`,
que conserva lo que la nota previa tenía.
"""
import ast
from pathlib import Path

import pytest
import yaml

from vault.kernel.frontmatter_escritura import Frontmatter
from vault.kernel.frontmatter_parsing import separar_frontmatter
from vault.kernel.registry import ORIGENES_DE_NOTA, OWNER_SIN_ASIGNAR
from vault_io import reset_vault_root, set_vault_root

RAIZ = Path(__file__).resolve().parent.parent

#: fichero → origen que escribe.
ESCRITORES = {
    "scripts/vault_relation_add.py": "session",
    "scripts/vault_code_module.py": "session",
    "scripts/vault_migrate_docs.py": "migration",
    "vault/ciclo_de_vida/curacion.py": "session",
}


@pytest.fixture()
def vault(tmp_path, monkeypatch):
    for sec in ("00_System", "01_Projects", "06_Diagrams", "09_Infrastructure", "99_Index"):
        (tmp_path / sec).mkdir(parents=True)
    set_vault_root(tmp_path)
    monkeypatch.setenv("VAULT_ROOT", str(tmp_path))
    yield tmp_path
    reset_vault_root()


def _fm(path: Path) -> dict:
    bloque, _ = separar_frontmatter(path.read_text(encoding="utf-8"))
    return yaml.safe_load(bloque.strip().strip("-")) if bloque else {}


def test_identidad_conserva_lo_previo_y_rellena_lo_que_falta():
    nuevo = yaml.safe_load(Frontmatter().identidad("session", "ana").render().strip("-\n"))
    assert (nuevo["owner"], nuevo["origin"]) == ("ana", "session")
    previo = {"owner": "luis", "origin": "ingest"}
    viejo = yaml.safe_load(Frontmatter().identidad("session", "ana", previo=previo).render().strip("-\n"))
    assert (viejo["owner"], viejo["origin"]) == ("luis", "ingest")
    ya = yaml.safe_load(Frontmatter().set("owner", "eva", texto=True)
                        .identidad("session", "ana").render().strip("-\n"))
    assert ya["owner"] == "eva"


def test_identidad_rechaza_un_origen_fuera_del_vocabulario():
    with pytest.raises(ValueError):
        Frontmatter().identidad("inventado", "ana")


@pytest.mark.parametrize("fichero,origen", sorted(ESCRITORES.items()))
def test_cada_escritor_declara_su_origen(fichero, origen):
    """Guard: el escritor llama a `.identidad` con un origen del vocabulario."""
    arbol = ast.parse((RAIZ / fichero).read_text(encoding="utf-8"))
    origenes = [
        n.args[0].value for n in ast.walk(arbol)
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
        and n.func.attr == "identidad" and n.args and isinstance(n.args[0], ast.Constant)
    ]
    assert origenes == [origen]
    assert origen in ORIGENES_DE_NOTA


def test_el_erd_lleva_owner_y_origin_y_los_conserva(vault):
    import vault_relation_add

    assert vault_relation_add.vault_relation_add("mi-api", "a", "b", "depends_on")["ok"]
    [erd] = list(vault.rglob("*-erd.md"))
    fm = _fm(erd)
    assert (fm["owner"], fm["origin"]) == (OWNER_SIN_ASIGNAR, "session")

    texto = erd.read_text(encoding="utf-8").replace(f"owner: {OWNER_SIN_ASIGNAR}", "owner: ana")
    erd.write_text(texto, encoding="utf-8")
    assert vault_relation_add.vault_relation_add("mi-api", "b", "c", "depends_on")["ok"]
    assert _fm(erd)["owner"] == "ana", "añadir una relación cambió el dueño del ERD"


def test_el_modulo_de_codigo_lleva_owner_y_origin(vault):
    import vault_code_module

    assert vault_code_module.vault_code_module("mi-api", "src/main.py", "desc", language="python")["ok"]
    [nota] = [n for n in vault.rglob("*.md") if (_fm(n) or {}).get("type") == "code-module"]
    fm = _fm(nota)
    assert (fm["owner"], fm["origin"]) == (OWNER_SIN_ASIGNAR, "session")
