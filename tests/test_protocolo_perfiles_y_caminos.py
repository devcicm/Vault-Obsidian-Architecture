# -*- coding: utf-8 -*-
"""F-1, F-2, F-3 y F-5 — lo que el enjambre halló en el protocolo y el write path.

- **F-1**: el momento `recordar` no nombra una tool que un token `lector` no
  pueda ver, salvo que el paso declare en su `cuando` el rol que requiere.
  El enjambre midió que `vault_ingest` (`perfil_minimo: operador`) estaba
  nombrado sin el aviso: un agente `lector` recibía un paso que nombra una
  tool invisible.
- **F-2**: el desfase que `vault_reindex --check` diagnostica en `inicio`
  tiene camino de reconstrucción nombrado en `recuperar`, con su `recupera`.
- **F-3**: el chequeo de versión declara cuándo decidir la upgrade.
- **F-5**: el fallo del refresco del grafo se declara en el sobre
  (`graph_warning`), simétrico a `index_warning` y `change_log_error` (AP-47).
"""

import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
CATALOGO = json.loads(
    (ROOT / "mcp" / "nodejs" / "tools-catalog.json").read_text(encoding="utf-8"))

from vault.kernel.protocolo_de_sesion import PROTOCOLO_DE_SESION  # noqa: E402
from vault.meta_toolkit.protocolo_de_sesion import tools_del_perfil  # noqa: E402


def _pasos(momento):
    return PROTOCOLO_DE_SESION[momento]["pasos"]


def test_recordar_no_nombra_tools_invisibles_para_lector_sin_declrarlo():
    """F-1: cada paso de `recordar` es visible para un `lector` o declara el rol."""
    for paso in _pasos("recordar"):
        entrada = CATALOGO["tools"].get(paso["tool"])
        assert entrada is not None, paso
        perfil = entrada.get("perfil_minimo", "lector")
        if perfil == "lector":
            continue
        cuando = paso.get("cuando", "")
        assert "operador" in cuando or "rol" in cuando, (
            f"{paso['tool']} requiere perfil `{perfil}` y el paso no declara el "
            f"requisito de rol: un token `lector` recibe un paso que nombra una "
            f"tool invisible (F-1)"
        )


def test_el_desfase_detectado_en_inicio_tiene_camino_en_recuperar():
    """F-2: `vault_reindex --check` diagnostica; `recuperar` reconstruye."""
    pasos = {p["tool"]: p for p in _pasos("recuperar")}
    assert "vault_reindex" in pasos, "el camino de reconstrucción no está nombrado"
    paso = pasos["vault_reindex"]
    assert paso.get("recupera") == ["INDEX_STALE"], paso
    assert "check" in paso.get("cuando", ""), paso


def test_el_chequeo_de_version_declara_cuando_decidir_la_upgrade():
    """F-3: si `--check` reporta salto pendiente, el protocolo dice cuándo."""
    paso = next(p for p in _pasos("inicio") if p["tool"] == "vault_standard_upgrade")
    assert "cuando" in paso and "upgrade" in paso["cuando"], paso


# ── F-5: el fallo del grafo se declara en el sobre ──────────────────────────


def test_write_report_publica_graph_warning_una_vez(tmp_path):
    from vault.kernel import ledger

    ledger.write_ledger_reset()
    ledger.avisar_grafo("INDICE_ILEGIBLE: el grafo no se pudo leer; refresca con vault_reindex --graph")
    sobre = ledger.write_report()
    assert "graph_warning" in sobre, sobre
    assert "vault_reindex" in sobre["graph_warning"], sobre

    # Publicado una vez: el siguiente sobre no arrastra el aviso viejo.
    assert "graph_warning" not in ledger.write_report()
    ledger.write_ledger_reset()


def test_el_fallo_del_refresco_del_grafo_llega_al_sobre(tmp_path, monkeypatch):
    import vault_io
    from vault.kernel.fallos import FalloDeDominio

    prev = vault_io.set_vault_root(tmp_path)
    try:
        monkeypatch.setattr(
            vault_io, "refrescar_grafo",
            lambda *a, **k: (_ for _ in ()).throw(
                FalloDeDominio("INDICE_ILEGIBLE", "el grafo no se pudo leer")),
        )
        nota = tmp_path / "05_Patterns" / "code" / "prueba.md"
        nota.parent.mkdir(parents=True)
        nota.write_text("---\ntitle: prueba\n---\n# prueba\n", encoding="utf-8")
        # Contenido DISTINTO del que ya tiene el disco: idéntico contaría
        # `unchanged` y no dispararía el refresco del grafo que se audita.
        vault_io.atomic_write_text(
            nota, "---\ntitle: prueba\n---\n# prueba\n\ncuerpo nuevo\n")

        sobre = vault_io.write_report()
        assert "graph_warning" in sobre, sobre
        assert "INDICE_ILEGIBLE" in sobre["graph_warning"], sobre
        assert "vault_reindex --graph" in sobre["graph_warning"], sobre
    finally:
        vault_io.set_vault_root(prev)
