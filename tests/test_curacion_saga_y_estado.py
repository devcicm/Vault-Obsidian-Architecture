"""PR-01 / PR-04: la curación batch (`SP-05`) compensa un lote cortado y no miente.

Antes, `aplicar_curacion`:

- descartaba el resultado de `actualizar_estado_bandera`: si la transición
  fallaba tras anexar, la nota ya llevaba el bloque y la bandera seguía
  `open`, así que el siguiente `--curate-apply` lo anexaba otra vez;
- callaba el fallo del change-log (`change_log: None` sin `degraded[]`);
- no compensaba nada si el lote se cortaba a mitad, aunque
  `vault.kernel.ciclo_ejecucion.SagaPreSha` existía para eso y nadie la
  llamaba.
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest
import vault_io
import vault_ronda
import vault_write

from vault.ciclo_de_vida import curacion


def _vault(tmp_path: Path) -> Path:
    raiz = tmp_path / "vault-cur"
    for d in ("00_System", "08_Runbooks", "19_Audits/curation", "99_Index"):
        (raiz / d).mkdir(parents=True, exist_ok=True)
    return raiz


def _git(repo: Path, *argv: str) -> None:
    env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t",
               GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t")
    subprocess.run(["git", *argv], cwd=str(repo), env=env, check=True, capture_output=True)


@pytest.fixture
def vault_con_dos_banderas(tmp_path, monkeypatch):
    raiz = _vault(tmp_path)
    monkeypatch.setenv("VAULT_AGENT", "ejecutor-1")
    prev = vault_io.set_vault_root(raiz)
    try:
        notas = []
        for titulo, columna in (("Reporte Ventas", "total_amount"), ("Reporte Compras", "cost_amount")):
            w = vault_write.vault_write(
                "08_Runbooks", titulo,
                f"# {titulo}\n\nConsultar la columna {columna}.\n"
                "Agrupar por sucursal y por mes.\n"
                "Exportar el resultado a CSV para finanzas.\n",
                tags=["runbook"],
            )
            assert w["ok"] is True, w
            notas.append(w["path"])
        for nota, nueva in zip(notas, ("net_total_mxn", "net_cost_mxn")):
            f = vault_ronda.levantar_senal(
                kind="schema_drift", observed=f"columna renombrada a {nueva}",
                proposed_fix=f"Usar {nueva} en las consultas.", target_note=nota,
                agent="ejecutor-1",
            )
            assert f["ok"] is True, f
            # M-P2-5: solo se cura lo triado.
            assert curacion.actualizar_estado_bandera(
                raiz, f["flag"]["flag_id"], "triaged", agent="curator")["ok"]
        yield raiz, notas
    finally:
        vault_io.set_vault_root(prev)


def _bytes(raiz: Path, notas):
    return {n: (raiz / n).read_bytes() for n in notas}


def _estados(raiz: Path):
    return {f["flag_id"]: f["status"] for f in curacion.listar_banderas(raiz)["flags"]}


def test_estado_que_no_transiciona_deshace_su_anexo_y_no_duplica(vault_con_dos_banderas, monkeypatch):
    raiz, notas = vault_con_dos_banderas
    antes = _bytes(raiz, notas)
    real = curacion.actualizar_estado_bandera

    def falla_la_primera(r, fid, *a, **k):
        if fid == "FLAG-001":
            return {"ok": False, "error_code": "NOTE_LOCKED", "message": "Lock ocupado sobre .flags.jsonl."}
        return real(r, fid, *a, **k)

    monkeypatch.setattr(curacion, "actualizar_estado_bandera", falla_la_primera)
    app = curacion.aplicar_curacion(raiz, agent="curator")
    assert app["ok"] is True
    assert [a["flag_id"] for a in app["applied"]] == ["FLAG-002"]
    assert any(o["flag_id"] == "FLAG-001" and "anexo deshecho" in o["reason"] for o in app["skipped"])
    assert any(d["step"] == "flag_status" and d["error_code"] == "NOTE_LOCKED" for d in app["degraded"])
    assert (raiz / notas[0]).read_bytes() == antes[notas[0]], "el anexo de FLAG-001 se deshace"
    assert _estados(raiz)["FLAG-001"] == "triaged"
    assert app["change_log"]["action"] == "curated" and app["change_log"]["id"]

    # Reintentar ya sin fallo aplica FLAG-001 una sola vez.
    monkeypatch.setattr(curacion, "actualizar_estado_bandera", real)
    otra = curacion.aplicar_curacion(raiz, agent="curator")
    assert [a["flag_id"] for a in otra["applied"]] == ["FLAG-001"]
    assert (raiz / notas[0]).read_text(encoding="utf-8").count("net_total_mxn en las consultas") == 1


def _cortar_en_la_segunda(monkeypatch):
    real = curacion.actualizar_estado_bandera

    def corta(r, fid, *a, **k):
        if fid == "FLAG-002":
            raise RuntimeError("se fue la luz")
        return real(r, fid, *a, **k)

    monkeypatch.setattr(curacion, "actualizar_estado_bandera", corta)


def test_lote_cortado_sin_git_se_compensa_con_los_bytes_previos(vault_con_dos_banderas, monkeypatch):
    raiz, notas = vault_con_dos_banderas
    antes = _bytes(raiz, notas)
    _cortar_en_la_segunda(monkeypatch)

    app = curacion.aplicar_curacion(raiz, agent="curator")
    assert app["ok"] is False and app["error_code"] == "FILE_WRITE_ERROR"
    assert app["compensation"]["ok"] is True
    assert app["compensation"]["mechanism"] == "snapshots_en_memoria"
    assert app["applied_before_failure"] == ["FLAG-001"]
    assert app["compensation"]["change_log"] is not None, app["compensation"]
    assert _bytes(raiz, notas) == antes
    # FLAG-001 llegó a `applied` antes del corte; la cola vuelve a como estaba.
    assert _estados(raiz) == {"FLAG-001": "triaged", "FLAG-002": "triaged"}


def test_lote_cortado_con_git_lo_compensa_la_saga(vault_con_dos_banderas, monkeypatch):
    raiz, notas = vault_con_dos_banderas
    _git(raiz, "init", "-q")
    _git(raiz, "add", "-A")
    _git(raiz, "commit", "-q", "-m", "base")
    antes = _bytes(raiz, notas)
    _cortar_en_la_segunda(monkeypatch)

    app = curacion.aplicar_curacion(raiz, agent="curator")
    assert app["ok"] is False
    comp = app["compensation"]
    assert comp["mechanism"] == "saga_pre_sha" and comp["ok"] is True, comp
    assert notas[0] in comp["saga"]["restored"]
    assert _bytes(raiz, notas) == antes
    assert _estados(raiz) == {"FLAG-001": "triaged", "FLAG-002": "triaged"}


def test_fallo_del_change_log_va_a_degraded(vault_con_dos_banderas, monkeypatch):
    raiz, _ = vault_con_dos_banderas
    real = curacion.bitacora_de_cambios()

    class SinLog:
        def anexar(self, *a, **k):
            return real.anexar(*a, **k)

        def anotar(self, *a, **k):
            return {"ok": False, "error_code": "FILE_WRITE_ERROR", "message": "disco lleno"}

    monkeypatch.setattr(curacion, "bitacora_de_cambios", lambda: SinLog())
    app = curacion.aplicar_curacion(raiz, agent="curator")
    assert app["ok"] is True and app["applied_count"] == 2
    assert app["change_log"] is None
    assert any(d["step"] == "change_log" and d["message"] == "disco lleno" for d in app["degraded"])


# --- M-P2-5 (revisión adversarial 2026-11-30) --------------------------------

def test_m_p2_5_una_bandera_open_no_se_aplica(tmp_path, monkeypatch):
    raiz = _vault(tmp_path)
    monkeypatch.setenv("VAULT_AGENT", "ejecutor-1")
    prev = vault_io.set_vault_root(raiz)
    try:
        w = vault_write.vault_write(
            "08_Runbooks", "Reporte de ventas",
            "# Reporte de ventas\n\nConsultar la columna net_total.\n"
            "Agrupar por sucursal y por mes.\n"
            "Exportar el resultado a CSV para finanzas.\n",
            tags=["runbook"],
        )
        assert w["ok"] is True, w
        f = vault_ronda.levantar_senal(kind="schema_drift", observed="cambio",
                                       proposed_fix="Usar otra columna.", target_note=w["path"],
                                       agent="ejecutor-1")
        app = curacion.aplicar_curacion(raiz, agent="curator")
        assert app["applied_count"] == 0
        assert "triage" in app["skipped"][0]["reason"], app
        assert _estados(raiz)[f["flag"]["flag_id"]] == "open"
    finally:
        vault_io.set_vault_root(prev)


def test_m_p2_5_un_anexo_que_lanza_no_tumba_el_lote(vault_con_dos_banderas, monkeypatch):
    raiz, notas = vault_con_dos_banderas
    real = curacion.bitacora_de_cambios()

    class YamlRoto:
        def anexar(self, target, *a, **k):
            if target == notas[0]:
                raise ValueError("YAML ilegible")
            return real.anexar(target, *a, **k)

        def anotar(self, *a, **k):
            return real.anotar(*a, **k)

    monkeypatch.setattr(curacion, "bitacora_de_cambios", lambda: YamlRoto())
    antes = (raiz / notas[0]).read_bytes()
    app = curacion.aplicar_curacion(raiz, agent="curator")
    assert [a["flag_id"] for a in app["applied"]] == ["FLAG-002"], app
    assert "YAML ilegible" in app["skipped"][0]["reason"]
    assert (raiz / notas[0]).read_bytes() == antes


def test_m_p2_5_proposed_fix_no_abre_secciones_ni_enlaces():
    bloque = curacion._neutralizar("arreglo\n## Seccion falsa\n[[Otra]] [x](http://e)")
    assert "\n" not in bloque and "[[" not in bloque and "[x](" not in bloque


def test_m_p2_5_target_note_de_sistema_se_rechaza(tmp_path, monkeypatch):
    raiz = _vault(tmp_path)
    prev = vault_io.set_vault_root(raiz)
    try:
        for destino in ("00_System/.flags.jsonl", "00_System/tool-spec.json", "07_Knowledge/x.txt"):
            r = vault_ronda.levantar_senal(kind="schema_drift", observed="x",
                                           target_note=destino, agent="ejecutor-1")
            assert r["ok"] is False and r["error_code"] == "INVALID_PATH", (destino, r)
    finally:
        vault_io.set_vault_root(prev)


#: Test de cierre del proceso P-04 del inventario de procesos (ADR-0016, B).
PROCESOS = ("P-04",)
