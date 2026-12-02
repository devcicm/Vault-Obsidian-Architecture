"""El reconciliador de Archify no da por VIGENTE un par que ya no cruza.

Bastaba con que el destino de una dependencia del snapshot fuera un contexto
para marcarla «VIGENTE (par de contextos)», aunque el import se hubiera
retirado (`vault_errors -> vault/autoria`, `vault/gobernanza/tool.py ->
vault/meta_toolkit`). Ahora el par tiene que aparecer en `cruces()` (2026-12-02).
"""

import importlib.util

import pytest

from apoyo import ROOT
from vault.kernel import rutas

_spec = importlib.util.spec_from_file_location(
    "reconciliar_archify", ROOT / rutas.AUDITS / "fase2" / "reconciliar_archify.py")
rec = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(rec)

SNAP = {"_crossings": ["vault_errors -> vault/autoria"]}


@pytest.fixture
def sin_off_port(monkeypatch):
    monkeypatch.setattr(rec.arch, "cruces_fuera_de_puerto", lambda: [])


def _estado(monkeypatch, vivos):
    monkeypatch.setattr(rec.arch, "cruces", lambda: vivos)
    [fila] = rec._dependencias_por_modulo(SNAP)
    return fila["estado"]


def test_sin_cruce_vivo_es_resuelto(monkeypatch, sin_off_port):
    assert _estado(monkeypatch, []) == "RESUELTO (par sin cruce vivo)"


def test_con_cruce_vivo_del_par_sigue_vigente(monkeypatch, sin_off_port):
    vivo = {"from": "vault_otro", "from_context": rec._contexto_de("vault_errors"),
            "to": "vault/autoria", "to_context": "autoria"}
    assert _estado(monkeypatch, [vivo]) == "VIGENTE (par de contextos)"
