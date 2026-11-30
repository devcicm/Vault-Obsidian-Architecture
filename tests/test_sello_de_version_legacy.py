"""Sello `standard-version.json` legacy (`version`, sin `applied_version`).

Medido 2026-11-29 sobre una copia real sellada `{"version": "v27"}`:
`vault doctor` respondía VERSION_READ_ERROR con mensaje "'applied_version'"
y `vault_standard_upgrade --check` la tomaba por v20 (21 migraciones
pendientes). vault_manifest y vault_home ya leían la clave legacy (F4).
"""
import json

from vault.ciclo_de_vida import producto
from vault_io import reset_vault_root, set_vault_root


def _sellar(root, datos):
    (root / "00_System").mkdir(parents=True, exist_ok=True)
    (root / "00_System" / "standard-version.json").write_text(
        json.dumps(datos), encoding="utf-8")


def test_upgrade_lee_la_clave_legacy(tmp_path, monkeypatch):
    import vault_standard_upgrade as up
    _sellar(tmp_path, {"version": "v27", "applied_at": "2026-05-11T12:00:00Z"})
    set_vault_root(tmp_path)
    monkeypatch.setenv("VAULT_ROOT", str(tmp_path))
    try:
        assert up._read_version_file()["applied_version"] == "v27"
    finally:
        reset_vault_root()


def test_doctor_no_filtra_keyerror_con_sello_legacy(tmp_path):
    _sellar(tmp_path, {"version": "v27"})
    r = producto.diagnosticar_runtime(tmp_path)
    assert r["state"] != "STANDARD_VERSION_INVALID", r
    assert r["state"] in ("SYSTEM_FILES_MISSING", "STANDARD_INCOMPATIBLE"), r
