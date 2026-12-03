"""D7: un vault sellado por un toolkit más nuevo no se re-sella hacia atrás.

Medido el 2026-12-02: con `applied_version: v99.0` y el toolkit en v41.27,
`--check` decía «salto de versión menor pendiente de sellar: v99.0 → v41.27»
—`_version_index` compara solo la mayor— y sin `--check` bajaba el sello y lo
contaba como `version_stamped`.
"""

import pytest

import vault_io
import vault_standard_upgrade as vsu


@pytest.fixture()
def raiz(tmp_path):
    root = tmp_path / "vault"
    (root / "00_System").mkdir(parents=True)
    anterior = vault_io.get_vault_root()
    vault_io.set_vault_root(root)
    try:
        yield root
    finally:
        vault_io.set_vault_root(anterior)


def _mas_nueva():
    mayor, _, menor = vsu.CURRENT_VERSION.lstrip("v").partition(".")
    return f"v{mayor}.{int(menor or 0) + 1}"


# Función pura: la referencia es arbitraria, no la versión corriente (que se
# deriva de `CURRENT_VERSION`, test_version_coherence).
@pytest.mark.parametrize("v, ref, esperado", [
    ("v99.0", "v7.12", True), ("v7.13", "v7.12", True), ("v7.12", "v7.12", False),
    ("v7.3", "v7.12", False), ("v7", "v7.12", False), ("basura", "v7.12", False),
])
def test_la_comparacion_cuenta_la_menor(v, ref, esperado):
    assert vsu._es_mas_nueva(v, ref) is esperado


@pytest.mark.parametrize("opciones", [{}, {"check_only": True}, {"dry_run": True}])
def test_un_vault_mas_nuevo_no_se_sella_hacia_atras(raiz, opciones):
    nueva = _mas_nueva()
    vsu._write_version_file({"applied_version": nueva, "migrations_applied": []})

    r = vsu.vault_standard_upgrade(to_version="latest", **opciones)

    assert r["action"] == "toolkit_behind", r
    assert r["version_stamped"] is False and r["stamp_pending"] is False
    assert r["ok"] is bool(opciones), r  # aplicar falla; preguntar no
    assert vsu._read_version_file()["applied_version"] == nueva  # AP-44: el disco


def test_un_vault_mas_viejo_sigue_sellandose(raiz):
    mayor = vsu.CURRENT_VERSION.split(".")[0]
    vsu._write_version_file({"applied_version": f"{mayor}.0", "migrations_applied": []})
    r = vsu.vault_standard_upgrade(to_version="latest")
    assert r["action"] != "toolkit_behind", r
