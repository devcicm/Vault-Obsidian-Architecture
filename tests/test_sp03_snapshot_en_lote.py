"""G-09 / SP-03: las operaciones en lote toman el snapshot `vault_delta` antes de escribir.

Antes de PR-G6 ninguna op masiva lo llamaba y la norma solo existía en el
protocolo: después de un `vault_tags --rename` no había línea base con la que
`vault_delta` pudiera decir qué cambió la tanda.
"""
import json

import vault_delta
import vault_io
import vault_tags
from apoyo import nota


def _vault(tmp_path):
    root = tmp_path / "vault"
    (root / "07_Knowledge").mkdir(parents=True)
    (root / "00_System").mkdir()
    vault_io.set_vault_root(root)
    return root


def test_rename_de_tags_toma_el_snapshot_antes_de_escribir(tmp_path):
    root = _vault(tmp_path)
    ruta = root / "07_Knowledge" / "a.md"
    ruta.write_text(nota({"title": "a", "tags": ["viejo"]}, "# A\n"), encoding="utf-8")
    original = ruta.read_text(encoding="utf-8")

    res = vault_tags.vault_tags_rename("viejo", "nuevo")

    assert res["updated_count"] == 1
    snap = res["sp03_snapshot"]
    assert snap["taken"] is True and snap["notes_hashed"] >= 1
    indice = json.loads((root / snap["hash_index"]).read_text(encoding="utf-8"))
    # El hash guardado es el de ANTES del rename: es la línea base, no el resultado.
    assert indice["notes"]["07_Knowledge/a.md"]["hash"] == vault_delta._sha256(original)


def test_el_dry_run_no_toma_snapshot(tmp_path):
    root = _vault(tmp_path)
    (root / "07_Knowledge" / "a.md").write_text(
        nota({"title": "a", "tags": ["viejo"]}, "# A\n"), encoding="utf-8")
    res = vault_tags.vault_tags_rename("viejo", "nuevo", dry_run=True)
    assert "sp03_snapshot" not in res
    assert not (root / "00_System" / "delta-snapshot.json").exists()


def test_un_snapshot_fallido_se_informa_y_no_bloquea(tmp_path, monkeypatch):
    _vault(tmp_path)

    def _rompe(**_):
        raise OSError("disco lleno")

    monkeypatch.setattr(vault_delta, "vault_delta", _rompe)
    snap = vault_delta.instantanea_previa("vault_tags")
    assert snap == {"norma": "SP-03", "tool": "vault_tags", "taken": False,
                    "reason": "OSError: disco lleno"}
