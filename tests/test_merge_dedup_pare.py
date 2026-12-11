# -*- coding: utf-8 -*-
"""P5 — `vault_merge --action dedup-pare` fusiona dos notas nombradas.

`dedup` agrupa por stem y elige la más reciente: sirve para duplicados
accidentales, no para decidir que dos notas distintas son la misma y que una
de ellas conserva la identidad. `dedup-pare` recibe las dos rutas, une tags y
`relations:`, añade las secciones que faltan y borra el perdedor reescribiendo
sus enlaces al ganador. Si una sección existe en ambas con contenido distinto,
aborta con el informe; `--force` conserva la del ganador y adjunta la del
perdedor en `## Aportes de <nota>`.
"""

from pathlib import Path

from apoyo import correr_tool  # noqa: E402

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "vault_merge.py"


def _run(raiz: Path, *args: str) -> dict:
    return correr_tool("vault_merge", *args, vault=raiz).envelope


def _nota(titulo: str, tags, relaciones, cuerpo: str) -> str:
    lineas = ["---", f"title: {titulo}", "status: draft", "type: knowledge"]
    if tags:
        lineas.append("tags: [" + ", ".join(f'"{t}"' for t in tags) + "]")
    if relaciones:
        lineas.append("relations:")
        for tipo, destinos in relaciones.items():
            lineas.append(f"  {tipo}: [" + ", ".join(f'"{d}"' for d in destinos) + "]")
    lineas += ["---", f"# {titulo}", "", cuerpo, ""]
    return "\n".join(lineas)


def _vault(tmp_path):
    raiz = tmp_path / "vault"
    (raiz / "00_System").mkdir(parents=True)
    k = raiz / "07_Knowledge"
    k.mkdir()
    (k / "a.md").write_text(
        _nota("A", ["uno"], {"depends_on": ["[[a-destino]]"]},
              "## Sección común\n\ntexto de A\n\n## Solo en A\n\ncontenido A"),
        encoding="utf-8")
    (k / "b.md").write_text(
        _nota("B", ["dos"], {"depends_on": ["[[b-destino]]"], "uses": ["[[c]]"]},
              "## Solo en B\n\ncontenido B"),
        encoding="utf-8")
    (k / "apunta.md").write_text(
        _nota("Apunta", [], {}, "Ver [[b]] y [[07_Knowledge/b.md#Solo en B|la B]]."),
        encoding="utf-8")
    (k / "a-destino.md").write_text(_nota("a-destino", [], {}, "x"), encoding="utf-8")
    (k / "b-destino.md").write_text(_nota("b-destino", [], {}, "x"), encoding="utf-8")
    (k / "c.md").write_text(_nota("c", [], {}, "x"), encoding="utf-8")
    return raiz, k


def test_fusion_limpia_une_secciones_tags_relaciones_y_borra_el_perdedor(tmp_path):
    raiz, k = _vault(tmp_path)
    sobre = _run(raiz, "--action", "dedup-pare",
                 "--pare", "07_Knowledge/a.md", "07_Knowledge/b.md")

    assert sobre["ok"] is True, sobre
    assert sobre["keep"] == "07_Knowledge/a.md"
    assert sobre["remove"] == "07_Knowledge/b.md"
    texto = (k / "a.md").read_text(encoding="utf-8")
    assert "title: A" in texto
    assert "## Sección común" in texto and "## Solo en A" in texto
    assert "## Solo en B" in texto and "contenido B" in texto
    assert '"uno"' in texto and '"dos"' in texto
    assert "[[a-destino]]" in texto and "[[b-destino]]" in texto
    assert "[[c]]" in texto
    assert not (k / "b.md").exists()
    apunta = (k / "apunta.md").read_text(encoding="utf-8")
    assert "[[a]]" in apunta  # desnudo sigue desnudo
    assert "[[07_Knowledge/a.md#Solo en B|la B]]" in apunta  # con carpeta sigue con carpeta
    assert "[[b]]" not in apunta


def test_conflicto_de_seccion_aborta_sin_tocar_nada(tmp_path):
    raiz, k = _vault(tmp_path)
    (k / "b.md").write_text(
        _nota("B", [], {}, "## Sección común\n\ntexto DISTINTO de B"),
        encoding="utf-8")
    antes_a = (k / "a.md").read_bytes()
    antes_b = (k / "b.md").read_bytes()

    sobre = _run(raiz, "--action", "dedup-pare",
                 "--pare", "07_Knowledge/a.md", "07_Knowledge/b.md")

    assert sobre["ok"] is False, sobre
    assert sobre["error_code"] == "CONFLICT"
    assert sobre["conflicts"] == ["## Sección común"], sobre
    assert (k / "a.md").read_bytes() == antes_a
    assert (k / "b.md").read_bytes() == antes_b


def test_force_conserva_la_del_ganador_y_adjunta_la_del_perdedor(tmp_path):
    raiz, k = _vault(tmp_path)
    (k / "b.md").write_text(
        _nota("B", [], {}, "## Sección común\n\ntexto DISTINTO de B"),
        encoding="utf-8")

    sobre = _run(raiz, "--action", "dedup-pare",
                 "--pare", "07_Knowledge/a.md", "07_Knowledge/b.md", "--force")

    assert sobre["ok"] is True, sobre
    texto = (k / "a.md").read_text(encoding="utf-8")
    assert "texto de A" in texto
    assert "## Aportes de b" in texto
    assert "texto DISTINTO de B" in texto
    assert not (k / "b.md").exists()


def test_keep_b_conserva_la_identidad_de_b(tmp_path):
    raiz, k = _vault(tmp_path)

    sobre = _run(raiz, "--action", "dedup-pare",
                 "--pare", "07_Knowledge/a.md", "07_Knowledge/b.md", "--keep", "B")

    assert sobre["ok"] is True, sobre
    assert sobre["keep"] == "07_Knowledge/b.md"
    texto = (k / "b.md").read_text(encoding="utf-8")
    assert "title: B" in texto
    assert "## Solo en A" in texto and "contenido A" in texto
    assert not (k / "a.md").exists()


def test_dry_run_devuelve_el_plan_sin_escribir(tmp_path):
    raiz, k = _vault(tmp_path)
    antes_a = (k / "a.md").read_bytes()
    antes_b = (k / "b.md").read_bytes()

    sobre = _run(raiz, "--action", "dedup-pare",
                 "--pare", "07_Knowledge/a.md", "07_Knowledge/b.md", "--dry-run")

    assert sobre["ok"] is True, sobre
    assert sobre["dry_run"] is True
    assert "## Solo en B" in sobre["sections_added"]
    assert sobre["would_delete"] == "07_Knowledge/b.md"
    assert (k / "a.md").read_bytes() == antes_a
    assert (k / "b.md").read_bytes() == antes_b
