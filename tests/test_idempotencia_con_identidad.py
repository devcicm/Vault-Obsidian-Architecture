"""Re-guardar lo mismo no reescribe nada, también con identidad (ADR-0007).

Regresión medida por la puerta `toolkit_audit` (c3) el 2026-12-02. Desde que
`escribir_nota_de_dominio` completa `owner` y `origin` antes de comparar, los
llamadores que comparaban su texto **sin completar** contra el disco nunca
veían «sin cambio»:

- `vault_bug_save`, `vault_test_save` y `vault_ai_decision` reescribían su
  índice con un `updatedAt` nuevo en cada re-guardado idéntico;
- `vault_bibliography_save` conservaba los sellos antes de completar la
  identidad, así que reescribía la nota y dejaba una versión en `.history/`.

El oráculo es el disco entero: tras la segunda llamada ningún fichero cambia
de bytes ni de mtime, y no aparece ninguno nuevo. El reloj se inyecta: la
segunda llamada ve otro segundo, así que cualquier sello recalculado se nota.
"""

from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from vault.kernel import tiempo
from vault_io import reset_vault_root, set_vault_root


@pytest.fixture()
def vault(tmp_path, monkeypatch):
    for carpeta in ("18_Bugs", "15_Tests", "16_AI_Governance", "12_Bibliography"):
        (tmp_path / carpeta).mkdir(parents=True)
    (tmp_path / "01_Projects" / "mi-api").mkdir(parents=True)  # AP-63
    set_vault_root(tmp_path)
    monkeypatch.setenv("VAULT_ROOT", str(tmp_path))
    monkeypatch.setenv("VAULT_AGENT", "test-idempotencia")
    yield tmp_path
    reset_vault_root()


@pytest.fixture()
def reloj(monkeypatch):
    """Reloj fijo que el test adelanta a mano (en vez de dormir)."""
    marca = {"t": datetime(2026, 12, 2, 10, 0, 0, tzinfo=timezone.utc)}
    monkeypatch.setattr(tiempo, "ahora", lambda: marca["t"])

    def adelantar(segundos):
        marca["t"] += timedelta(seconds=segundos)
    return adelantar


def _foto(raiz: Path):
    return {p.relative_to(raiz).as_posix(): (p.stat().st_mtime_ns, p.read_bytes())
            for p in raiz.rglob("*") if p.is_file()}


def _bug():
    from vault_bug_save import vault_bug_save
    return vault_bug_save(project="mi-api", title="Token numerico",
                          symptom="El literal 0.5 llega como 0.5px",
                          severity="high", agent="claude")


def _test():
    from vault_test_save import vault_test_save
    return vault_test_save(project="mi-api", title="Login", test_type="unit",
                           description="Verifica el login")


def _decision():
    from vault_ai_decision import vault_ai_decision
    return vault_ai_decision(project="mi-api", title="Elegir PostgreSQL",
                             decision_type="architectural",
                             description="Motor de datos del servicio",
                             rationale="Garantias ACID")


def _bibliografia():
    from vault_bibliography_save import vault_bibliography_save
    return vault_bibliography_save(title="Clean Code",
                                   url="https://example.com/clean-code",
                                   summary="Guia de estilo de codigo",
                                   source_type="book")


@pytest.mark.parametrize("guardar", [_bug, _test, _decision, _bibliografia],
                         ids=["bug", "test", "ai_decision", "bibliography"])
def test_re_guardar_lo_mismo_no_toca_el_disco(vault, reloj, guardar):
    primero = guardar()
    assert primero["ok"], primero
    antes = _foto(vault)
    reloj(5)  # otra marca de tiempo, mismo documento
    segundo = guardar()
    assert segundo["ok"], segundo
    despues = _foto(vault)

    assert sorted(set(despues) - set(antes)) == [], "ficheros nuevos al re-guardar"
    cambiados = sorted(r for r in antes if despues.get(r) != antes[r])
    assert cambiados == [], f"re-guardar lo mismo reescribió {cambiados}"
    if "action" in segundo:
        assert segundo["action"] == "unchanged", segundo
