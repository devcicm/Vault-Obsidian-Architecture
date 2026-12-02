"""RDD-13 / ADR-0006: `vault_test_save --coverage` escribe la cobertura que
mide quien llama; sin dato no inventa ninguna."""

import pytest

from vault_io import reset_vault_root, set_vault_root
from vault_test_save import vault_test_save

from vault.kernel.registry import prometido_saldado, prometido_sin_escritor


@pytest.fixture()
def vault(tmp_path, monkeypatch):
    (tmp_path / "01_Projects" / "mi-api").mkdir(parents=True)
    set_vault_root(tmp_path)
    monkeypatch.setenv("VAULT_ROOT", str(tmp_path))
    monkeypatch.setenv("VAULT_AGENT", "test-coverage")
    yield tmp_path
    reset_vault_root()


def _bloque(vault, res):
    return (vault / res["path"]).read_text(encoding="utf-8").split("---")[1]


def test_coverage_se_escribe_si_se_da(vault):
    res = vault_test_save(project="mi-api", title="Login", test_type="unit",
                          description="entra", coverage=87.456)
    assert res["ok"], res
    assert "coverage: 87.46" in _bloque(vault, res)


def test_sin_coverage_no_hay_campo(vault):
    res = vault_test_save(project="mi-api", title="Logout", test_type="unit",
                          description="sale")
    assert res["ok"], res
    assert "coverage" not in _bloque(vault, res)


@pytest.mark.parametrize("valor", [-1, 100.5, "mucho"])
def test_coverage_fuera_de_rango(vault, valor):
    res = vault_test_save(project="mi-api", title="Malo", test_type="unit",
                          description="x", coverage=valor)
    assert not res["ok"]
    assert res["error_code"] == "INVALID_VALUE"


def test_la_promesa_queda_saldada():
    assert prometido_saldado("Test")["coverage"].startswith("si_se_da:")
    assert "coverage" not in prometido_sin_escritor("Test")
