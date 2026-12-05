"""La guarda de secretos de la traza mira las entradas nuevas, no el fichero entero.

Hasta el 2026-12-03 `_append_trace_entry` pasaba el escáner por el texto
completo reescrito: con la traza llena (500 entradas, ~3,8 MB) eran ~1,9 s por
llamada (audits/rendimiento/evidencias/traza-2026-12-03). Lo que ya está en
disco pasó la guarda al escribirse y la rotación solo quita entradas, así que
basta con escanear lo nuevo. Estos tests fijan las dos mitades: lo nuevo se
sigue bloqueando y lo viejo ya no se reescanea.
"""
import json

import pytest

import vault_io
from vault.kernel import errors_trace
from vault.kernel.fs import SecretoDetectado

CLAVE = "AKIAIOSFODNN7EXAMPLE"


@pytest.fixture
def traza(tmp_path, monkeypatch):
    raiz = tmp_path / "vault"
    (raiz / "00_System").mkdir(parents=True)
    monkeypatch.setenv("VAULT_ROOT", str(raiz))
    monkeypatch.delenv("VAULT_SKIP_SECRET_SCAN", raising=False)
    vault_io.set_vault_root(raiz)
    fichero = errors_trace.trace_file()
    previas = [{"tool": "previa", "n": i, "ok": True} for i in range(300)]
    fichero.write_text("".join(json.dumps(p, ensure_ascii=False) + "\n" for p in previas),
                     encoding="utf-8")
    return fichero


def test_una_entrada_nueva_con_secreto_no_se_escribe(traza):
    antes = traza.read_bytes()
    with pytest.raises(SecretoDetectado):
        errors_trace._append_trace_entry([{"tool": "t", "clave": CLAVE}], use_atomic=True)
    assert traza.read_bytes() == antes, "la guarda salta antes de escribir"


def test_el_escaner_solo_recibe_las_entradas_nuevas(traza, monkeypatch):
    import vault_secret_scan

    vistos = []
    original = vault_secret_scan.vault_write_hook
    monkeypatch.setattr(vault_secret_scan, "vault_write_hook",
                        lambda texto: (vistos.append(texto), original(texto))[1])

    errors_trace._append_trace_entry([{"tool": "nueva", "ok": True}], use_atomic=True)

    assert len(vistos) == 1
    assert '"nueva"' in vistos[0]
    assert '"previa"' not in vistos[0], "volvió a escanear el fichero entero"
    entradas = errors_trace._leer_jsonl(traza)
    assert len(entradas) == 301 and entradas[-1]["tool"] == "nueva"


def test_un_secreto_puesto_a_mano_en_disco_ya_no_bloquea_lo_siguiente(traza):
    """El cambio de comportamiento que se acepta, escrito para que no sorprenda.

    Antes, un secreto metido a mano en el fichero bloqueaba TODAS las trazas
    siguientes (y `log_trace` las descartaba en silencio). Ahora la traza sigue
    funcionando; encontrar el secreto en disco es trabajo del auditor.
    """
    entradas = errors_trace._leer_jsonl(traza)
    entradas.append({"tool": "a_mano", "clave": CLAVE})
    traza.write_text("".join(json.dumps(e, ensure_ascii=False) + "\n" for e in entradas),
                     encoding="utf-8")

    errors_trace._append_trace_entry([{"tool": "nueva", "ok": True}], use_atomic=True)

    assert errors_trace._leer_jsonl(traza)[-1]["tool"] == "nueva"
