"""P8 — todas las tools de save resuelven el vocabulario con el mismo dueño.

Medido en la curación de `rea` (2026-12-08): `vault_test_save` escribía el
tag `not_run` y `vault_write` escribía `not-run` para lo mismo. Dos
vocabularios en el mismo vault; el conflicto lo canceló `vault_tags --rename`
a mano. La regla es del dueño (AP-39, AP-57): el que escribe resuelve el
vocabulario antes de escribir, y todas las tools de save lo hacen igual.
"""

import pytest

from vault_io import reset_vault_root, set_vault_root


@pytest.fixture()
def vault(tmp_path, monkeypatch):
    for carpeta in ("15_Tests", "07_Knowledge", "01_Projects"):
        (tmp_path / carpeta).mkdir(parents=True)
    (tmp_path / "01_Projects" / "mi-api").mkdir(parents=True)  # AP-63: proyecto registrado
    set_vault_root(tmp_path)
    monkeypatch.setenv("VAULT_ROOT", str(tmp_path))
    monkeypatch.setenv("VAULT_AGENT", "test-p8")
    yield tmp_path
    reset_vault_root()


def test_test_save_escribe_el_tag_resuelto_por_el_dueno(vault):
    import vault_test_save

    r = vault_test_save.vault_test_save(
        project="mi-api", title="Mutacion de reverse-tools", test_type="integration",
        description="Prueba de integracion del nucleo.", status="not_run",
    )
    assert r["ok"] is True, r

    texto = (vault / r["path"]).read_text(encoding="utf-8")
    assert '"not-run"' in texto, texto[:400]
    assert '"not_run"' not in texto, texto[:400]


def test_write_y_test_save_escriben_el_mismo_tag(vault):
    import vault_test_save
    import vault_write

    r = vault_test_save.vault_test_save(
        project="mi-api", title="Mutacion de reverse-tools", test_type="integration",
        description="Prueba de integracion del nucleo.", status="not_run",
    )
    assert r["ok"] is True, r
    w = vault_write.vault_write(
        folder="07_Knowledge", title="Nota con tag",
        content=("# Nota con tag\n\nPrimera linea con contenido real para el gate.\n"
                 "Segunda linea con contenido real para el gate.\n"),
        tags=["not_run"],
    )
    assert w["ok"] is True, w

    test = (vault / r["path"]).read_text(encoding="utf-8")
    nota = (vault / w["path"]).read_text(encoding="utf-8")
    assert '"not-run"' in test and '"not-run"' in nota
    assert '"not_run"' not in test and '"not_run"' not in nota
