"""H2 — `vault_merge --dry-run` devuelve el plan sin escribir nada.

`merge --conflict overwrite` tapa notas y `dedup` borra duplicadas. Hasta el
2026-11-30 ninguna de las dos tenía ensayo: lo único que se podía ver antes de
ejecutar era `--action detect`, que no dice qué nota se queda.
"""

import json

from apoyo import correr_tool, nota


def _foto(raiz):
    # Las notas y su historial. `00_System/.tool-trace.json` lo escribe
    # `wrap_main` en toda ejecución, ensayo incluido: es traza, no contenido.
    return {p.relative_to(raiz).as_posix(): p.read_bytes()
            for p in sorted(raiz.rglob("*")) if p.is_file() and not (p.name == ".tool-trace.json" or p.name.startswith("errors-trace"))}


def _correr(raiz, cwd, *args):
    corrida = correr_tool("vault_merge", *args, vault=raiz, cwd=cwd)
    salida = corrida.stdout.strip()
    assert salida, corrida.stderr
    return json.loads(salida[salida.index("{"):])


def _vault(tmp_path):
    raiz = tmp_path / "vault"
    (raiz / "00_System").mkdir(parents=True)
    (raiz / "07_Knowledge").mkdir()
    (raiz / "07_Knowledge" / "nota.md").write_text(nota({"title": "vieja"}, "viejo\n"), encoding="utf-8")
    (tmp_path / "cwd").mkdir()
    return raiz


def test_merge_en_ensayo_dice_que_haria_y_no_escribe(tmp_path):
    raiz = _vault(tmp_path)
    origen = tmp_path / "origen" / "07_Knowledge"
    origen.mkdir(parents=True)
    (origen / "nota.md").write_text(nota({"title": "nueva"}, "nuevo\n"), encoding="utf-8")
    (origen / "otra.md").write_text(nota({"title": "otra"}, "otra\n"), encoding="utf-8")
    antes = _foto(raiz)

    r = _correr(raiz, tmp_path / "cwd", "--source", str(origen.parent), "--action", "merge",
                "--conflict", "overwrite", "--dry-run")

    assert r["ok"] and r["dry_run"] is True, r
    acciones = {p["from"]: p["action"] for p in r["plan"]}
    assert acciones == {"07_Knowledge/nota.md": "overwrite", "07_Knowledge/otra.md": "create"}
    assert r["merged"] == 2 and r["conflicts"] == 1
    assert _foto(raiz) == antes


def test_merge_en_ensayo_con_skip_no_cuenta_la_omitida(tmp_path):
    raiz = _vault(tmp_path)
    origen = tmp_path / "origen" / "07_Knowledge"
    origen.mkdir(parents=True)
    (origen / "nota.md").write_text(nota({"title": "nueva"}, "nuevo\n"), encoding="utf-8")

    r = _correr(raiz, tmp_path / "cwd", "--source", str(origen.parent), "--action", "merge",
                "--conflict", "skip", "--dry-run")

    assert r["plan"] == [{"from": "07_Knowledge/nota.md", "to": "07_Knowledge/nota.md", "action": "skip"}]
    assert r["merged"] == 0 and r["skipped"] == 1


def test_dedup_en_ensayo_dice_que_queda_y_que_se_borra(tmp_path):
    raiz = _vault(tmp_path)
    (raiz / "00_System" / "Nota.md").write_text(
        nota({"title": "dup", "updatedAt": "2020-01-01T00:00:00Z"}, "dup\n"), encoding="utf-8")
    antes = _foto(raiz)

    r = _correr(raiz, tmp_path / "cwd", "--action", "dedup", "--dry-run")

    assert r["ok"] and r["dry_run"] is True and r["merged"] == 1, r
    (grupo,) = r["plan"]
    assert len(grupo["remove"]) == 1
    assert {grupo["keep"], *grupo["remove"]} == {"07_Knowledge/nota.md", "00_System/Nota.md"}
    assert _foto(raiz) == antes
