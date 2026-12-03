"""RDD-10 (P8): la matriz requisito → test → ADR sale de `relations:`.

Oráculo: un baúl de juguete con dos requisitos, tres tests y un ADR. Un test
valida por stem, otro por `req_id`, el tercero no valida nada; un wiki-link
en el cuerpo no cuenta como «valida» (ADR-0009).
"""

import json

import pytest

from apoyo import correr_tool
from vault.kernel.normativa.relaciones import matriz_de_trazabilidad

def _notas():
    return [
        ("req-login", {"type": "requirement", "req_id": "REQ-001",
                       "relations": {"decided_by": ["[[adr-0003-oauth]]"]}}),
        ("req-export", {"type": "requirement", "req_id": "REQ-002"}),
        ("test-login", {"type": "test", "relations": {"validates": ["[[req-login]]"]}}),
        ("test-login-2", {"type": "test", "relations": {"validates": "REQ-001"}}),
        ("test-suelto", {"type": "test"}),
        ("adr-0003-oauth", {"type": "adr"}),
    ]


def test_la_cadena_y_los_huecos():
    m = matriz_de_trazabilidad(_notas())
    assert m["requisitos"] == [
        {"requisito": "req-export", "req_id": "REQ-002", "tests": [], "decisiones": []},
        {"requisito": "req-login", "req_id": "REQ-001",
         "tests": ["test-login", "test-login-2"], "decisiones": ["adr-0003-oauth"]},
    ]
    assert m["requisitos_sin_test"] == ["req-export"]
    assert m["requisitos_sin_decision"] == ["req-export"]
    assert m["tests_sin_requisito"] == ["test-suelto"]


def test_un_req_id_repetido_entre_proyectos_no_se_adivina():
    """REQ-NNN es correlativo por proyecto: si dos requisitos lo comparten, no se elige."""
    notas = [
        ("a-req", {"type": "requirement", "req_id": "REQ-001"}),
        ("b-req", {"type": "requirement", "req_id": "REQ-001"}),
        ("t", {"type": "test", "relations": {"validates": ["REQ-001"]}}),
    ]
    m = matriz_de_trazabilidad(notas)
    assert m["tests_sin_requisito"] == ["t"]
    assert m["requisitos_sin_test"] == ["a-req", "b-req"]


@pytest.mark.parametrize("fm", [None, "texto", {"type": "test", "relations": "x"}])
def test_un_frontmatter_raro_no_rompe(fm):
    assert matriz_de_trazabilidad([("n", fm)])["requisitos"] == []


def test_la_cli_lee_un_baul_en_disco(tmp_path):
    for stem, fm in _notas():
        carpeta = tmp_path / ("14_Requirements" if fm.get("type") == "requirement" else "15_Tests")
        carpeta.mkdir(exist_ok=True)
        lineas = ["---", f"type: {fm['type']}"]
        if "req_id" in fm:
            lineas.append(f"req_id: {fm['req_id']}")
        if "relations" in fm:
            lineas.append("relations: " + json.dumps(fm["relations"]))
        (carpeta / f"{stem}.md").write_text("\n".join(lineas + ["---", "", "Ver [[req-export]].", ""]),
                                           encoding="utf-8")
    (tmp_path / "00_System").mkdir()
    (tmp_path / "00_System" / "ruido.md").write_text("---\ntype: test\n---\n", encoding="utf-8")
    proc = correr_tool("vault_metricas", "--trazabilidad", tmp_path, vault=tmp_path)
    assert proc.returncode == 0, proc.stderr
    r = json.loads(proc.stdout)
    assert r["ok"] and r["action"] == "trazabilidad"
    assert r["requisitos_sin_test"] == ["req-export"]
    assert r["tests_sin_requisito"] == ["test-suelto"], "00_System no es contenido"
    assert r["resumen"] == {"requisitos": 2, "con_test": 1, "tests": 3, "tests_sin_requisito": 1}
