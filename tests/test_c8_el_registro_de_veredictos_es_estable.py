# -*- coding: utf-8 -*-
"""C-8: el veredicto de cada tool vive en un REGISTRO estable, no en la corrida.

El inventario de slop (S-6) denunciaba `scripts/toolkit-audit-last.json`
versionado: 165 KB que se reescriben en cada auditoría («370 líneas de ruido
por audit»). Desversionarlo exigía decidir de dónde salía la columna «Ejemplo
verificado» de `docs/DISPONIBILIDAD-DE-TOOLS.md`, porque leía el last-run: sin
él, un clon limpio generaría un documento distinto y la puerta `doc_sync`
caería en `disponibilidad_desincronizada`.

La salida: un registro estable (`scripts/toolkit-audit-verificados.json`) que
el dueño escribe SOLO cuando un veredicto cambia. El documento derivado sale
de ahí y el last-run queda como artefacto local, sin versionar.
"""

import json
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
REGISTRO = ROOT / "scripts" / "toolkit-audit-verificados.json"
LAST_RUN = ROOT / "scripts" / "toolkit-audit-last.json"

import vault_doc_sync as vds  # noqa: E402
import vault_toolkit_audit as vta  # noqa: E402


# ── 1. El documento derivado sale del registro, no de la corrida ───────────


def test_el_documento_derivado_no_depende_del_last_run(tmp_path, monkeypatch):
    """Con el last-run ausente (un clon limpio), el documento se genera igual:
    la columna de veredictos viene del registro."""
    monkeypatch.setattr(vds, "AUDITORIA", REGISTRO)
    texto = vds.disponibilidad_texto()
    assert "| Tool | Grupo | MCP | Escribe | Ejemplo verificado |" in texto
    assert "OK" in texto
    # Y con el registro ausente tampoco revienta: degrada sin veredictos.
    monkeypatch.setattr(vds, "AUDITORIA", tmp_path / "no-existe.json")
    assert "Ejemplo verificado" in vds.disponibilidad_texto()


def test_el_registro_tiene_los_veredictos_del_catalogo():
    datos = json.loads(REGISTRO.read_text(encoding="utf-8"))
    verificados = datos["verificados"]
    assert verificados, "el registro está vacío"
    for tool, info in verificados.items():
        assert info["veredicto"] in ("OK", "MEJORA", "DEFECTO", "NO-VERIFICABLE"), (tool, info)
        assert isinstance(info["motivos"], list), (tool, info)


# ── 2. El registro solo cambia cuando un veredicto cambia ─────────────────


def test_el_registro_no_se_reescribe_si_nada_cambia(tmp_path, monkeypatch):
    destino = tmp_path / "verificados.json"
    monkeypatch.setattr(vta, "VERIFICADOS_PATH", destino)
    resultados = [{"tool": "vault_write", "veredicto": "OK", "motivos": []}]
    assert vta._publicar_registro_de_verificados(resultados, True) is True
    antes = destino.read_text(encoding="utf-8")
    # La misma corrida: el registro NO se toca (el árbol queda limpio).
    assert vta._publicar_registro_de_verificados(resultados, True) is False
    assert destino.read_text(encoding="utf-8") == antes
    # Un veredicto distinto: el registro cambia.
    resultados[0]["veredicto"] = "DEFECTO"
    resultados[0]["motivos"] = ["el ejemplo no ejercita lo declarado"]
    assert vta._publicar_registro_de_verificados(resultados, True) is True
    assert "DEFECTO" in destino.read_text(encoding="utf-8")


def test_una_corrida_acotada_no_toca_el_registro(tmp_path, monkeypatch):
    """Las tools que no corrieron no pueden perder su veredicto porque nadie
    las miró."""
    destino = tmp_path / "verificados.json"
    monkeypatch.setattr(vta, "VERIFICADOS_PATH", destino)
    assert vta._publicar_registro_de_verificados(
        [{"tool": "vault_write", "veredicto": "OK", "motivos": []}], False) is False
    assert not destino.exists()


# ── 3. El last-run ya no se versiona ──────────────────────────────────────


def test_el_last_run_no_esta_versionado():
    p = subprocess.run(
        ["git", "ls-files", "--error-unmatch", "scripts/toolkit-audit-last.json"],
        cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8")
    if p.returncode not in (0, 1):
        pytest.skip("git no disponible en este entorno")
    assert p.returncode != 0, (
        "el last-run sigue versionado: se reescribe en cada auditoría y "
        "ensucia el árbol (C-8)"
    )


def test_el_registro_si_se_versiona():
    p = subprocess.run(
        ["git", "ls-files", "--error-unmatch", "scripts/toolkit-audit-verificados.json"],
        cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8")
    if p.returncode not in (0, 1):
        pytest.skip("git no disponible en este entorno")
    assert p.returncode == 0, (
        "el registro de veredictos es el dato estable y tiene que versionarse"
    )
