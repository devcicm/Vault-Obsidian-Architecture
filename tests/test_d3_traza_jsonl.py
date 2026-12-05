"""D3-A (ADR-0024): la traza es append-only y rota por tamaño.

El JSON anterior releía, parseaba y reescribía el fichero entero en cada
entrada. Con 500 entradas grandes medía 2,0 MB y cada escritura costaba
60–135 ms. El contrato nuevo: una línea por entrada, rotación por bytes y
lectura compatible del JSON legado mientras exista.
"""

import json

import pytest


@pytest.fixture
def traza(tmp_path, monkeypatch):
    import vault.kernel.errors_trace as et

    raiz = tmp_path / "vault"
    (raiz / "00_System").mkdir(parents=True)
    monkeypatch.setattr(et, "get_vault_root", lambda: raiz)
    return raiz / "00_System", et


def _entradas(et):
    """Cronológico: `query_trace` devuelve de la más reciente a la más vieja."""
    return [e.get("n") for e in reversed(et.query_trace(last=100))]


def test_escribe_jsonl_y_no_reescribe_el_json_legado(traza):
    carpeta, et = traza
    legado = carpeta / ".tool-trace.json"
    legado.write_text('[{"tool": "vieja", "n": 0}]', encoding="utf-8")

    et.log_trace({"tool": "nueva", "n": 1})
    et.log_trace({"tool": "nueva", "n": 2})

    lineas = (carpeta / "errors-trace.jsonl").read_text(encoding="utf-8").splitlines()
    assert [json.loads(linea)["n"] for linea in lineas] == [1, 2]
    assert json.loads(legado.read_text(encoding="utf-8")) == [{"tool": "vieja", "n": 0}]
    # El lector ve los dos formatos: el legado es anterior a lo appendido.
    assert _entradas(et) == [0, 1, 2]


def test_rota_por_bytes_y_conserva_los_segmentos_declarados(traza, monkeypatch):
    carpeta, et = traza
    monkeypatch.setattr(et, "TRACE_MAX_BYTES", 1)
    monkeypatch.setattr(et, "TRACE_MAX_SEGMENTOS", 2)

    for n in range(4):
        et.log_trace({"tool": "t", "n": n})

    assert _entradas(et) == [1, 2, 3]
    nombres = sorted(p.name for p in carpeta.glob("errors-trace*"))
    assert nombres == [
        "errors-trace.1.jsonl",
        "errors-trace.2.jsonl",
        "errors-trace.jsonl",
    ]


def test_una_linea_a_medias_no_invalida_el_resto(traza):
    carpeta, et = traza
    (carpeta / "errors-trace.jsonl").write_text(
        '{"tool": "t", "n": 1}\n{"tool": "t", "n": \n', encoding="utf-8"
    )
    assert _entradas(et) == [1]
