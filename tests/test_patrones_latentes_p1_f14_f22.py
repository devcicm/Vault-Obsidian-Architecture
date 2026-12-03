"""Tests RED -> GREEN para patrones latentes P1 detectados en F14..F22.

Cada caso reproduce un defecto real verificado en codigo vivo:
1. `vault_migrate_rollback`: path traversal (`../`) sin `assert_within_vault` (AP-36) y purga de indice con unlink fallido.
2. `ServicioRestauracion.restaurar`: no verifica integridad del snapshot origen ni hace rollback desde `seguro` si falla copia a mitad.
3. `RepositorioDurabilidad` y `ServicioCuarentena`: RMW destructivo sobrescribe `.backup-registry.json` y `.quarantine-ledger.json` corruptos sin cuarentena.
4. `vault_standard_upgrade`: sella `applied_version` y devuelve `ok: True` pese a `fixes_failed` no vacio.
5. `vault_propagate_clear`: descarta `emit_error` y purga la cola cuando falla limpiar el frontmatter.
6. `vault_tokens --since`: rompe con sufijo `Z` (naive vs aware TypeError / Python 3.10) y descarta `emit_error` ante `--since` invalido.
7. `vault_move`: mueve nota a seccion inmutable y descarta `IMMUTABLE_NOTE` al reclasificar.
8. `vault.kernel.registry`: falla al leer `00_System/secciones.json` con BOM UTF-8.
9. `cli.registry.load_registry`: `@lru_cache` devuelve contrato obsoleto al cambiar `VAULT_ROOT` en el mismo proceso.
"""

import json
import shutil
from pathlib import Path

import pytest


def _crear_vault_minimo(raiz: Path) -> Path:
    for carpeta in ("00_System", "07_Knowledge", "10_Migrated", "19_Audits", "20_Quarantine", "99_Index"):
        (raiz / carpeta).mkdir(parents=True, exist_ok=True)
    return raiz


def _usar_vault(monkeypatch, raiz: Path) -> None:
    import vault_io

    previo = vault_io.get_vault_root()
    vault_io.set_vault_root(raiz)
    monkeypatch.undo  # no-op; usamos teardown via env/restore
    monkeypatch.setenv("VAULT_ROOT", str(raiz))
    from vault.kernel import raiz as _mod_raiz

    monkeypatch.setattr(_mod_raiz, "_ACTIVE_VAULT_ROOT", raiz)
    _ = previo


# ── 1. vault_migrate_rollback: contencion AP-36 y borrado parcial ───────────


def test_p1_migrate_rollback_rechaza_traversal_fuera_del_vault(tmp_path, monkeypatch):
    import vault_io
    import vault_migrate_rollback as vmr

    vault = _crear_vault_minimo(tmp_path / "vault")
    victima = tmp_path / "secreto-fuera.md"
    victima.write_text("# No borrar\n", encoding="utf-8")

    reporte = vault / "10_Migrated" / "reporte-malicioso.md"
    reporte.write_text(
        "\n".join([
            "# Reporte",
            "",
            "## Archivos Distribuidos",
            "",
            "| Origen | Destino | Relevancia |",
            "|---|---|---|",
            "| `x.md` | [[../secreto-fuera.md]] | 1.0 |",
            "",
        ]),
        encoding="utf-8",
    )

    _usar_vault(monkeypatch, vault)
    res = vmr.vault_migrate_rollback("10_Migrated/reporte-malicioso.md", confirm=True)
    assert res["ok"] is False, f"rollback no debe aceptar rutas fuera del vault: {res}"
    assert res["error_code"] == "INVALID_PATH", res
    assert victima.exists(), "archivo fuera del vault fue borrado por path traversal"


# ── 2. ServicioRestauracion: verifica origen y rollback ante fallo a mitad ──


def test_p1_restore_rechaza_snapshot_origen_corrupto_sin_borrar_vault(tmp_path):
    import vault_restore as vr
    from vault.durabilidad.snapshot import ServicioSnapshot
    from vault.kernel import construir

    raiz = _crear_vault_minimo(tmp_path / "vault")
    nota_base = raiz / "07_Knowledge" / "base.md"
    nota_base.write_text("---\ntitle: Base\n---\n\nContenido original.\n", encoding="utf-8")

    ctx = construir(raiz)
    b0 = ServicioSnapshot(ctx).crear("inicial")

    # Corromper el archivo dentro del snapshot origen despues de sellarlo
    copia_nota = raiz / "vault-backups" / b0["name"] / "07_Knowledge" / "base.md"
    copia_nota.write_text("---\ntitle: Base\n---\n\nCORRUPTO.\n", encoding="utf-8")

    nota_viva = raiz / "07_Knowledge" / "trabajo-actual.md"
    nota_viva.write_text("---\ntitle: Actual\n---\n\nNo perder.\n", encoding="utf-8")

    res = vr.vault_restore(b0["name"], confirm=True, root=raiz)
    assert res["ok"] is False, f"restore no debe borrar vault para restaurar snapshot corrupto: {res}"
    assert nota_viva.exists(), "trabajo vivo fue borrado pese a que el snapshot origen estaba corrupto"


def test_p1_restore_hace_rollback_si_copia_falla_a_mitad(tmp_path, monkeypatch):
    from vault.durabilidad.restauracion import ServicioRestauracion
    from vault.durabilidad.snapshot import ServicioSnapshot
    from vault.kernel import construir

    raiz = _crear_vault_minimo(tmp_path / "vault")
    (raiz / "07_Knowledge" / "base.md").write_text("---\ntitle: Base\n---\n\nOriginal.\n", encoding="utf-8")

    ctx = construir(raiz)
    b0 = ServicioSnapshot(ctx).crear("inicial")

    nota_viva = raiz / "07_Knowledge" / "trabajo-nuevo.md"
    nota_viva.write_text("---\ntitle: Nuevo\n---\n\nDebe sobrevivir al fallo.\n", encoding="utf-8")

    orig_copytree = shutil.copytree

    def _copytree_falla_en_restore(src, dst, *args, **kwargs):
        if b0["name"] in str(src) and "07_Knowledge" in str(src):
            raise OSError("disco lleno simulado en mitad del restore")
        return orig_copytree(src, dst, *args, **kwargs)

    monkeypatch.setattr(shutil, "copytree", _copytree_falla_en_restore)

    with pytest.raises(OSError):
        ServicioRestauracion(ctx).restaurar(b0["name"], confirmado=True)

    assert nota_viva.exists(), "el fallo a mitad de restore dejo el vault destruido sin rollback desde seguro"
    assert "Debe sobrevivir al fallo." in nota_viva.read_text(encoding="utf-8")


# ── 3. RMW defensivo sobre JSON de durabilidad corruptos ────────────────────


def test_p1_backup_registry_y_quarantine_ledger_corruptos_se_apartan_antes_de_reescribir(tmp_path):
    from vault.durabilidad.cuarentena import ServicioCuarentena
    from vault.durabilidad.snapshot import ServicioSnapshot
    from vault.kernel import construir

    raiz = _crear_vault_minimo(tmp_path / "vault")
    (raiz / "07_Knowledge" / "nota.md").write_text("---\ntitle: Nota\n---\n\nCuerpo.\n", encoding="utf-8")

    # 1) .backup-registry.json corrupto
    reg = raiz / "vault-backups" / ".backup-registry.json"
    reg.parent.mkdir(parents=True, exist_ok=True)
    reg.write_text("{corrupto-backup-registry", encoding="utf-8")

    ctx = construir(raiz)
    ServicioSnapshot(ctx).crear("nuevo")
    apartados_reg = list(reg.parent.glob(".backup-registry.json.ilegible-*"))
    assert apartados_reg, "el registro de backups corrupto fue pisado sin apartar copia forense"
    assert apartados_reg[0].read_text(encoding="utf-8") == "{corrupto-backup-registry"

    # 2) .quarantine-ledger.json corrupto
    ledger = raiz / "20_Quarantine" / ".quarantine-ledger.json"
    ledger.write_text("{corrupto-quarantine-ledger", encoding="utf-8")

    ServicioCuarentena(ctx).retener(
        "07_Knowledge/nota.md", razon="prueba cuarentena", agente="pytest", conservar_bytes=True
    )
    apartados_ledger = list(ledger.parent.glob(".quarantine-ledger.json.ilegible-*"))
    assert apartados_ledger, "el ledger de cuarentena corrupto fue pisado sin apartar copia forense"
    assert apartados_ledger[0].read_text(encoding="utf-8") == "{corrupto-quarantine-ledger"


# ── 4. vault_standard_upgrade no sella version si fallaron fixes ────────────


def test_p1_standard_upgrade_no_sella_version_ni_devuelve_ok_si_hay_fixes_failed(tmp_path, monkeypatch):
    import vault_io
    import vault_standard_upgrade as vsu

    raiz = _crear_vault_minimo(tmp_path / "vault")
    _usar_vault(monkeypatch, raiz)
    monkeypatch.setattr(
        vsu,
        "_apply_migration",
        lambda version, dry_run=False, fixes_only=False: {
            "version": version,
            "folders_created": [],
            "fixes_applied": [],
            "fixes_failed": [{"fix": "fix_critico", "error": "fallo simulado"}],
        },
    )

    res = vsu.vault_standard_upgrade(to_version=vsu.VERSION_ORDER[-1], dry_run=False)
    assert res["ok"] is False, f"upgrade no debe devolver ok=True con fixes_failed: {res}"
    estado = vsu._read_version_file()
    assert estado.get("applied_version") != vsu.VERSION_ORDER[-1], (
        f"no debe sellar applied_version cuando fallaron fixes: {estado}"
    )


# ── 5. vault_propagate_clear no purga cola si falla limpiar frontmatter ─────


def test_p1_propagate_clear_no_purga_cola_si_falla_limpiar_frontmatter(tmp_path, monkeypatch):
    import vault_io
    import vault_propagate as vp

    raiz = _crear_vault_minimo(tmp_path / "vault")
    nota = raiz / "07_Knowledge" / "pendiente.md"
    nota.write_text(
        "\n".join(["---", "title: Pendiente", "propagation_pending: true", "---", "", "Texto.", ""]),
        encoding="utf-8",
    )
    cola = raiz / "00_System" / "propagation-queue.json"
    cola.write_text(json.dumps({"pending": [{"path": "07_Knowledge/pendiente.md"}]}), encoding="utf-8")

    _usar_vault(monkeypatch, raiz)
    monkeypatch.setattr(
        vp,
        "atomic_write_text",
        lambda *a, **kw: (_ for _ in ()).throw(PermissionError("no se puede escribir")),
    )

    res = vp.vault_propagate_clear("07_Knowledge/pendiente.md")
    assert res["ok"] is False, f"debe fallar en voz alta si no pudo limpiar el frontmatter: {res}"
    cola_despues = json.loads(cola.read_text(encoding="utf-8"))
    assert len(cola_despues["pending"]) == 1, "purgo la cola pese a que fallo limpiar el frontmatter"


# ── 6. vault_tokens --since con sufijo Z e invalido ─────────────────────────


def test_p1_vault_tokens_since_soporta_z_y_rechaza_fecha_invalida(tmp_path, monkeypatch):
    import vault_io
    import vault_tokens as vt

    raiz = _crear_vault_minimo(tmp_path / "vault")
    _usar_vault(monkeypatch, raiz)
    log_tokens = vt._tokens_file()
    log_tokens.parent.mkdir(parents=True, exist_ok=True)
    log_tokens.write_text(
        json.dumps([
            {"tool": "vault_audit", "input_tokens": 10, "output_tokens": 5, "total_tokens": 15, "timestamp": "2026-10-01T10:00:00Z"},
            {"tool": "vault_search", "input_tokens": 20, "output_tokens": 10, "total_tokens": 30, "timestamp": "2026-11-28T10:00:00Z"},
        ]),
        encoding="utf-8",
    )

    res_z = vt.vault_tokens(summary=True, since="2026-11-01T00:00:00Z")
    assert res_z["ok"] is True, res_z
    assert res_z["grand"]["calls"] == 1, f"--since con Z no filtro correctamente: {res_z}"

    res_bad = vt.vault_tokens(summary=True, since="no-es-una-fecha")
    assert res_bad["ok"] is False, f"--since invalido no debe devolver ok=True: {res_bad}"
    assert res_bad["error_code"] == "INVALID_VALUE", res_bad


# ── 7. vault_move no mueve a destino inmutable al reclasificar ──────────────


def test_p1_vault_move_no_mueve_si_destino_es_inmutable_al_reclasificar(tmp_path, monkeypatch):
    import vault_io
    import vault_move as vm

    raiz = _crear_vault_minimo(tmp_path / "vault")
    (raiz / "00_System" / "reglas.json").write_text(
        json.dumps({"inmutable": ["19_Audits"]}),
        encoding="utf-8",
    )
    origen = raiz / "07_Knowledge" / "nota-movil.md"
    origen.write_text(
        "\n".join(["---", "title: Movil", "type: concept", "status: draft", "---", "", "Contenido real.", ""]),
        encoding="utf-8",
    )
    _usar_vault(monkeypatch, raiz)

    res = vm.move_note("07_Knowledge/nota-movil.md", "19_Audits/nota-movil.md", note_type="audit")
    assert res["ok"] is False, f"no debe reportar ok=True si destino bloquea escritura de type: {res}"
    assert origen.exists(), "la nota fue movida pese a no poder reclasificarla en destino inmutable"
    assert not (raiz / "19_Audits" / "nota-movil.md").exists()


# ── 8. vault.kernel.registry tolera BOM UTF-8 en secciones.json ─────────────


def test_p1_secciones_json_con_bom_utf8_se_lee_sin_error(tmp_path):
    from vault.kernel.registry import leer_secciones_deshabilitadas

    raiz = _crear_vault_minimo(tmp_path / "vault")
    ruta = raiz / "00_System" / "secciones.json"
    ruta.write_bytes(b"\xef\xbb\xbf" + json.dumps({"disabled_standard": ["12_Bibliography"]}).encode("utf-8"))

    deshab = leer_secciones_deshabilitadas(raiz)
    assert deshab == ["12_Bibliography"]


# ── 9. cli.registry.load_registry no queda obsoleto al cambiar VAULT_ROOT ───


def test_p1_cli_registry_invalida_cache_al_cambiar_vault_root(tmp_path, monkeypatch):
    import vault_io
    from cli import registry as cli_reg

    v1 = _crear_vault_minimo(tmp_path / "v1")
    v2 = _crear_vault_minimo(tmp_path / "v2")
    (v1 / "00_System" / "tool-spec.json").write_text("{corrupto", encoding="utf-8")
    (v2 / "00_System" / "tool-spec.json").write_text(json.dumps({"tools": {}}), encoding="utf-8")

    _usar_vault(monkeypatch, v1)
    cli_reg.load_registry.cache_clear()
    st1 = cli_reg.spec_status()
    assert st1["estado"] == "ilegible", st1

    _usar_vault(monkeypatch, v2)
    st2 = cli_reg.spec_status()
    assert st2["estado"] == "legible", f"cache de cli.registry quedo obsoleto al cambiar VAULT_ROOT: {st2}"
