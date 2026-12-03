"""Regresiones de la auditoría de copias y el onboarding de BuilderX (2026-11-30).

  - H-BX-1: `vault_move --dry-run` respondía `ok` a un movimiento que el real
    rechazaba (CN-02, AP-36, destino ocupado): el ensayo no ensayaba nada.
  - H-BX-2: `--steps '["leer"]'` es JSON válido y terminaba en
    UNEXPECTED_ERROR (`'str' object has no attribute 'get'`).
  - H-BX-3: sin el oráculo de Mermaid (fuera de la wheel), la heurística daba
    por bueno `A -->` y un `[` sin cerrar si el desbalance global era par.
  - H-BX-5: `vault_quarantine --restore` con la ruta de origen —la que
    devuelve `vault_delete --trash-only`— respondía NOT_QUARANTINED.
"""

import json
import textwrap
from pathlib import Path

import pytest

import vault_registry as reg  # noqa: E402

ANTES = "2026-01-01T00:00:00.000Z"


def _nota(tipo):
    return "\n".join(["---", "title: n", "id: x", f"createdAt: {ANTES}",
                      f"updatedAt: {ANTES}", f"type: {tipo}", "---", "# n", "",
                      "cuerpo", ""])


@pytest.fixture
def vault(tmp_path):
    import vault_io

    root = tmp_path / "v"
    for s in ("00_System", "03_Decisions", "07_Knowledge", "99_Index"):
        (root / s).mkdir(parents=True)
    (root / reg.SECCIONES_PROPIAS_RUTA).write_text(
        json.dumps({"schema": 1, "secciones": []}), encoding="utf-8")
    (root / "03_Decisions" / "d.md").write_text(_nota("decision"), encoding="utf-8")
    (root / "07_Knowledge" / "k.md").write_text(_nota("knowledge"), encoding="utf-8")
    vault_io.set_vault_root(root)
    return root


# ── H-BX-1 ───────────────────────────────────────────────────────────────────

def test_dry_run_rechaza_lo_que_el_movimiento_real_rechaza(vault):
    import vault_move

    r = vault_move.check_move_impact("03_Decisions/d.md", "07_Knowledge/d.md")
    assert r["ok"] is False and r["error_code"] == "INVALID_INPUT", r

    r = vault_move.check_move_impact("03_Decisions/d.md", "03_Decisions/d.txt")
    assert r["ok"] is False and "AP-36" in json.dumps(r, ensure_ascii=False), r

    r = vault_move.check_move_impact("03_Decisions/d.md", "07_Knowledge/k.md")
    assert r["ok"] is False, r
    # Nada se tocó: es un ensayo.
    assert (vault / "03_Decisions" / "d.md").is_file()
    assert not (vault / "07_Knowledge" / "d.md").exists()


def test_dry_run_con_type_explicito_si_pasa(vault):
    import vault_move

    r = vault_move.check_move_impact("03_Decisions/d.md", "07_Knowledge/d.md",
                                     note_type="knowledge")
    assert r["ok"] is True, r
    assert (vault / "03_Decisions" / "d.md").is_file()


# ── H-BX-2 ───────────────────────────────────────────────────────────────────

def test_pasos_de_texto_se_normalizan_y_los_ajenos_se_rechazan():
    from vault_flow_save import normalizar_pasos

    pasos, motivo = normalizar_pasos(["leer", {"step": 2, "name": "emitir"}])
    assert motivo is None
    assert pasos == [{"step": 1, "name": "leer"}, {"step": 2, "name": "emitir"}]

    for malo in ({"a": 1}, "leer", [1], [["x"]]):
        pasos, motivo = normalizar_pasos(malo)
        assert pasos is None and motivo.startswith("--steps"), malo


# ── H-BX-3 ───────────────────────────────────────────────────────────────────

def _tipos(codigo):
    from vault.kernel.normativa.mermaid_reglas import validate_mermaid

    return {e["type"] for e in validate_mermaid(codigo)}


@pytest.mark.parametrize("codigo,esperado", [
    ("flowchart TD\n  A[Inicio] --> B[Fin]\n  B -->\n", "dangling_edge"),
    ("flowchart LR\n  A[Inicio --> B[Fin]\n  C[x --> D[y]\n", "unclosed_bracket"),
])
def test_heuristica_detecta_lo_que_solo_veia_el_oraculo(codigo, esperado):
    assert esperado in _tipos(codigo)


@pytest.mark.parametrize("linea", [
    "A --> B", "A -->|si| B", "A -.-> B", "A ==> B", "A --o B", "A --x B",
    "A <--> B", "A -- texto --> B", 'A["x [1]"] --> B', "A>asimetrico] --> B",
])
def test_aristas_validas_sin_falsos_positivos(linea):
    codigo = f"flowchart TD\n  {linea}\n  classDef c fill:#fff\n  linkStyle 0 stroke:#000\n"
    assert not _tipos(codigo) & {"dangling_edge", "unclosed_bracket"}, linea


# ── H-BX-5 ───────────────────────────────────────────────────────────────────

def test_restore_acepta_la_ruta_de_origen(vault):
    from vault_quarantine import _servicio

    servicio = _servicio(vault)
    r = servicio.retener("07_Knowledge/k.md", "prueba", "unclassified", "bot",
                         conservar_bytes=True)
    assert r["origin"] == "07_Knowledge/k.md"

    d = servicio.devolver("07_Knowledge/k.md", "bot")
    assert d["action"] == "restored" and d["from"] == r["path"], d
    assert (vault / "07_Knowledge" / "k.md").is_file()
    assert not (vault / r["path"]).exists()


def test_restore_por_origen_ambiguo_no_elige(vault):
    from vault_quarantine import _servicio

    servicio = _servicio(vault)
    nota = vault / "07_Knowledge" / "k.md"
    contenido = nota.read_text(encoding="utf-8")
    a = servicio.retener("07_Knowledge/k.md", "uno", "unclassified", "bot")
    nota.write_text(contenido, encoding="utf-8")
    b = servicio.retener("07_Knowledge/k.md", "dos", "unclassified", "bot")

    r = servicio.devolver("07_Knowledge/k.md", "bot")
    assert r["ok"] is False and r["error_code"] == "INVALID_INPUT", r
    assert a["path"] in r["error"] and b["path"] in r["error"]
    assert Path(vault / a["path"]).is_file() and Path(vault / b["path"]).is_file()


# ── H-BX-6 ───────────────────────────────────────────────────────────────────

def _mermaid_check_path(tmp_path, codigo, *extra):
    from apoyo import correr_tool

    vault = tmp_path / "m"
    (vault / "00_System").mkdir(parents=True, exist_ok=True)
    (vault / "06_Diagrams").mkdir(exist_ok=True)
    (vault / "06_Diagrams" / "d.md").write_text(
        "".join([textwrap.dedent("""\
            ---
            title: d
            ---
            ```mermaid
            """), codigo, "```\n"]), encoding="utf-8")
    return correr_tool("vault_mermaid_check", "--path", "06_Diagrams/d.md", *extra,
                       vault=vault, cwd=tmp_path)


def test_mermaid_check_path_no_da_por_bueno_un_archivo_roto(tmp_path):
    texto = _mermaid_check_path(tmp_path, "flowchart LR\n  A -->\n")
    assert texto.codigo == 1 and "Validación exitosa" not in texto.stdout, texto.stdout
    assert "dangling_edge" in texto.stdout

    js = _mermaid_check_path(tmp_path, "flowchart LR\n  A -->\n", "--json")
    r = json.loads(js.stdout[js.stdout.index("{"):])
    assert js.codigo == 1 and r["ok"] is False and r["total_errors"] >= 1


def test_mermaid_check_path_valido_cuenta_su_diagrama(tmp_path):
    p = _mermaid_check_path(tmp_path, "flowchart LR\n  A --> B\n")
    assert p.codigo == 0 and "1 diagramas revisados" in p.stdout, p.stdout
