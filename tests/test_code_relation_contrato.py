"""P2 — la nota que escribe `vault_code_relation` cumple el contrato de nota.

Medido en la curación de `rea` (2026-12-08): la tool escribe
`11_Code/<slug>/code-map.md` con cuatro campos (`title`, `project`, `type`,
`updatedAt`) y el audit la cuenta con seis bloqueos: `missing_id`,
`missing_created`, `missing_status`, `missing_agent`, `missing_cia` y
`missing_tags`. El mapa es una nota del vault, no un artefacto suelto: su
bloque base lo escribe su dueño en el núcleo (AP-57) y regenerarlo lo edita,
no crea otra nota (su `id` y su `createdAt` se conservan).

El criterio es el del consumidor: `contrato_nota.faltantes`, el mismo lector
que usa `vault_validate` (AP-44).
"""

import pytest

from vault_io import reset_vault_root, set_vault_root
from vault.kernel.normativa.contrato_nota import clase_de_nota, faltantes


@pytest.fixture()
def vault(tmp_path, monkeypatch):
    for carpeta in ("11_Code", "07_Knowledge", "01_Projects"):
        (tmp_path / carpeta).mkdir(parents=True)
    (tmp_path / "01_Projects" / "mi-api").mkdir(parents=True)  # AP-63: proyecto registrado
    set_vault_root(tmp_path)
    monkeypatch.setenv("VAULT_ROOT", str(tmp_path))
    monkeypatch.setenv("VAULT_AGENT", "test-p2")
    yield tmp_path
    reset_vault_root()


def _mapa(vault):
    from vault.kernel.frontmatter_parsing import parse_frontmatter

    ruta = vault / "11_Code" / "mi-api" / "code-map.md"
    return ruta, parse_frontmatter(ruta.read_text(encoding="utf-8"))


def test_el_mapa_que_escribe_la_tool_cumple_el_contrato(vault):
    from vault_code_relation import vault_code_relation

    r = vault_code_relation(project="mi-api", from_file="src/User.ts",
                            to_file="src/Order.ts", relation_type="imports",
                            cardinality="1:N")
    assert r["ok"], r

    ruta, fm = _mapa(vault)
    rel = "11_Code/mi-api/code-map.md"
    assert clase_de_nota(rel, vault) != "derivada", rel
    faltan = faltantes(fm, rel, raiz=vault)
    assert faltan == [], (faltan, fm)


def test_regenerar_el_mapa_no_cambia_su_identidad(vault):
    from vault_code_relation import vault_code_relation

    vault_code_relation(project="mi-api", from_file="src/User.ts",
                        to_file="src/Order.ts", relation_type="imports",
                        cardinality="1:N")
    _, primero = _mapa(vault)

    vault_code_relation(project="mi-api", from_file="src/User.ts",
                        to_file="src/Order.ts", relation_type="calls",
                        cardinality="1:1")
    _, segundo = _mapa(vault)

    assert segundo["id"] == primero["id"]
    assert segundo["createdAt"] == primero["createdAt"]
    assert segundo["updatedAt"] >= primero["updatedAt"]
