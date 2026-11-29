"""AP-51 en dos correcciones F14..F22 (auditoría 2026-11-29, hallazgos A-3 y A-4).

A-3  `vault_tokens._load_entries` emitía `DATA_FILE_CORRUPT` y descartaba el
     envelope: devolvía `[]` y la tool contestaba `ok: True, action: empty`
     («no hay datos») sobre un log que existía y estaba roto.
A-4  `vault_standard_upgrade` no sella `applied_version` si falla un fix, pero
     tampoco extiende `migrations_applied`: el reintento vuelve a correr las
     migraciones. Aquí se fija que repetir es seguro y que el código de error
     dice lo que pasó (`UPGRADE_INCOMPLETE`, no `FILE_WRITE_ERROR`).
"""

from __future__ import annotations

import copy

import pytest


def _apuntar(root):
    import vault_io

    anterior = vault_io.get_vault_root()
    vault_io.set_vault_root(root)
    return anterior


@pytest.fixture
def raiz_temporal(tmp_path):
    import vault_io

    root = tmp_path / "vault"
    (root / "00_System").mkdir(parents=True)
    anterior = vault_io.get_vault_root()
    vault_io.set_vault_root(root)
    try:
        yield root
    finally:
        vault_io.set_vault_root(anterior)


# ── A-3 ──────────────────────────────────────────────────────────────────────


@pytest.mark.parametrize("contenido", ["{no es json", '{"tool": "x"}'])
def test_a3_token_log_corrupto_no_se_reporta_como_vacio(raiz_temporal, contenido):
    import vault_tokens

    fichero = vault_tokens._tokens_file()
    fichero.parent.mkdir(parents=True, exist_ok=True)
    fichero.write_text(contenido, encoding="utf-8")

    r = vault_tokens.vault_tokens(summary=True)

    assert r["ok"] is False, r
    assert r["error_code"] == "DATA_FILE_CORRUPT", r
    assert r.get("action") != "empty", r


def test_a3_token_log_ausente_sigue_siendo_vacio(raiz_temporal):
    import vault_tokens

    assert not vault_tokens._tokens_file().exists()
    r = vault_tokens.vault_tokens(summary=True)
    assert r["ok"] is True and r["action"] == "empty", r


# ── A-4 ──────────────────────────────────────────────────────────────────────


def _carpetas(root):
    return sorted(p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_dir())


@pytest.fixture
def vault_inicializado(tmp_path):
    import vault_io
    from vault.ciclo_de_vida import producto

    root = tmp_path / "vault"
    anterior = _apuntar(root)
    try:
        assert producto.inicializar_runtime(root)["ok"]
        yield root
    finally:
        vault_io.set_vault_root(anterior)


def test_a4_reintentar_un_upgrade_incompleto_es_idempotente(vault_inicializado, monkeypatch):
    import vault_standard_upgrade as vsu

    root = vault_inicializado
    (root / "21_QA").rmdir()
    vsu._write_version_file({"applied_version": "v34.1", "migrations_applied": []})

    pendientes = vsu._pending_migrations("v34.1", vsu.CURRENT_VERSION)
    assert pendientes, "sin migraciones pendientes: el test no prueba nada"
    ultima = pendientes[-1]

    migraciones = copy.deepcopy(vsu.MIGRATIONS)
    migraciones[ultima]["fixes"] = list(migraciones[ultima].get("fixes", [])) + ["fix_roto"]
    monkeypatch.setattr(vsu, "MIGRATIONS", migraciones)
    monkeypatch.setitem(vsu.FIX_TYPES, "fix_roto",
                        {"tool": "vault_fix_que_no_existe", "description": "fix de prueba"})

    primera = vsu.vault_standard_upgrade(to_version=vsu.CURRENT_VERSION)
    assert primera["ok"] is False, primera
    assert primera["error_code"] == "UPGRADE_INCOMPLETE", primera
    assert primera["action"] == "upgrade_incomplete", primera
    assert any(f["type"] == "fix_roto" for f in primera["fixes_failed"]), primera
    estado = vsu._read_version_file()
    assert estado["applied_version"] == "v34.1", estado
    assert estado["migrations_applied"] == [], estado
    estructura = _carpetas(root)

    segunda = vsu.vault_standard_upgrade(to_version=vsu.CURRENT_VERSION)
    assert segunda["ok"] is False and segunda["error_code"] == "UPGRADE_INCOMPLETE", segunda
    assert segunda["folders_created"] == [], segunda
    assert _carpetas(root) == estructura
    assert vsu._read_version_file()["migrations_applied"] == []

    # Resuelta la causa, el reintento sella y no duplica nada.
    monkeypatch.setattr(vsu, "MIGRATIONS", vsu.MIGRATIONS | {ultima: {
        **migraciones[ultima],
        "fixes": [f for f in migraciones[ultima]["fixes"] if f != "fix_roto"],
    }})
    final = vsu.vault_standard_upgrade(to_version=vsu.CURRENT_VERSION)
    assert final["ok"] is True, final
    estado = vsu._read_version_file()
    assert estado["applied_version"] == vsu.CURRENT_VERSION, estado
    assert estado["migrations_applied"] == pendientes, estado
    assert estado["fixes_failed"] == [], estado
    assert _carpetas(root) == estructura


def test_a4_el_codigo_nuevo_esta_en_el_catalogo():
    from vault.kernel.errores import ERROR_CATALOG

    entrada = ERROR_CATALOG["UPGRADE_INCOMPLETE"]
    assert entrada["recovery"]["tool"] == "vault_standard_upgrade"
