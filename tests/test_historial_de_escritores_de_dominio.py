"""RDD-7: toda escritura de dominio deja una fila en el historial (BUG-041).

Hasta el 2026-12-02 solo `vault_write`, la ingesta, `supersede`, la curación y
la auditoría anotaban en `00_System/.change-log.jsonl`. Los 18 escritores que
pasan por `escribir_nota_de_dominio` escribían la nota sin fila, así que el
historial no decía quién creó un bug, un riesgo o un requisito.

El oráculo es el propio `.change-log.jsonl`: una fila `created` al crear, una
`updated` al cambiar y ninguna al re-guardar lo mismo (BUG-037).
"""

import json
from pathlib import Path

import pytest

from vault.autoria import nota_de_dominio
from vault_io import reset_vault_root, set_vault_root


@pytest.fixture()
def vault(tmp_path, monkeypatch):
    for carpeta in ("00_System", "18_Bugs", "15_Tests", "16_AI_Governance", "12_Bibliography"):
        (tmp_path / carpeta).mkdir(parents=True)
    (tmp_path / "01_Projects" / "mi-api").mkdir(parents=True)  # AP-63
    set_vault_root(tmp_path)
    monkeypatch.setenv("VAULT_ROOT", str(tmp_path))
    monkeypatch.setenv("VAULT_AGENT", "test-historial")
    yield tmp_path
    reset_vault_root()


def _filas(raiz: Path):
    log = raiz / "00_System" / ".change-log.jsonl"
    if not log.exists():
        return []
    return [json.loads(linea) for linea in log.read_text(encoding="utf-8").splitlines() if linea.strip()]


_NOTA = "---\ntype: risk\nagent: claude\nproject: mi-api\n---\n\n# Riesgo\n\n{cuerpo}\n"


def test_crear_cambiar_y_repetir(vault):
    ruta = vault / "18_Bugs" / "riesgo.md"

    nota_de_dominio.escribir_nota_de_dominio(ruta, _NOTA.format(cuerpo="Primera version"))
    filas = _filas(vault)
    assert [f["action"] for f in filas] == ["created"]
    assert filas[0]["path"] == "18_Bugs/riesgo.md"
    assert filas[0]["agent"] == "claude"
    assert filas[0]["reason"] == "risk: nota de dominio creada"
    assert nota_de_dominio.constancia_de_la_ultima_escritura()["change_log"]["action"] == "created"

    nota_de_dominio.escribir_nota_de_dominio(ruta, ruta.read_text(encoding="utf-8"))
    assert len(_filas(vault)) == 1, "re-guardar lo mismo no es una operación"
    assert nota_de_dominio.constancia_de_la_ultima_escritura() == {}

    nota_de_dominio.escribir_nota_de_dominio(ruta, _NOTA.format(cuerpo="Segunda version"))
    assert [f["action"] for f in _filas(vault)] == ["created", "updated"]


def test_sin_agente_en_la_nota_usa_el_del_entorno(vault):
    ruta = vault / "18_Bugs" / "sin-agente.md"
    nota_de_dominio.escribir_nota_de_dominio(ruta, "---\ntype: bug\n---\n\n# Bug\n\nTexto\n")
    assert _filas(vault)[0]["agent"] == "test-historial"


def test_un_historial_que_falla_no_tumba_la_escritura(vault, monkeypatch, capsys):
    import vault_change_log

    def rota(*_a, **_k):
        raise OSError("disco lleno")
    monkeypatch.setattr(vault_change_log, "vault_change_log_add", rota)
    ruta = vault / "18_Bugs" / "falla.md"
    nota_de_dominio.escribir_nota_de_dominio(ruta, _NOTA.format(cuerpo="Texto"))

    assert ruta.exists()
    assert nota_de_dominio.constancia_de_la_ultima_escritura() == {
        "change_log_error": "bitacora_cambios: OSError"}
    assert "sin fila en el historial" in capsys.readouterr().err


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
def test_cada_escritor_deja_su_fila_una_vez(vault, guardar):
    primero = guardar()
    assert primero["ok"], primero
    creadas = [f for f in _filas(vault) if f["action"] == "created"]
    assert len(creadas) == 1, _filas(vault)
    assert (vault / creadas[0]["path"]).is_file()

    antes = len(_filas(vault))
    assert guardar()["ok"]
    assert len(_filas(vault)) == antes, "re-guardar lo mismo dejó otra fila"
