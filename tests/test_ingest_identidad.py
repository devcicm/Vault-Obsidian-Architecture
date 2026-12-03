"""RDD-3 / ADR-0007 (plan de cierre P6): una nota ingerida declara su
identidad. `origin: ingest` dice cómo nació; `ingest_origin` sigue diciendo
de qué tipo era la fuente y `source` de dónde vino."""

import yaml

from apoyo import correr_tool, entorno
from vault_lib import separar_frontmatter

from vault.kernel.registry import ORIGENES_DE_NOTA


def test_la_nota_ingerida_lleva_origin_y_owner(tmp_path):
    v = tmp_path / "vault"
    v.mkdir()
    env = entorno(v, VAULT_TOOL_TIMEOUT="600")
    assert correr_tool("vault_init", "--no-audit", env=env, timeout=600).codigo == 0
    texto = ("# Puertos\n\nLa api publica de pedidos escucha en el 8080 y la base de "
             "datos principal en el 5432; la cache de sesiones vive en el 6379.\n")
    r = correr_tool("vault_ingest", "--text", texto, "--section", "07_Knowledge",
                    "--commit", env=env)
    assert r.envelope.get("ok"), r.stdout + r.stderr
    notas = [n for n in (v / "07_Knowledge").glob("*.md")
             if n.stem != "index" and not n.stem.startswith("00-")]
    assert len(notas) == 1, notas
    fm = yaml.safe_load(separar_frontmatter(notas[0].read_text(encoding="utf-8"))[0])
    assert fm["origin"] == "ingest" and "ingest" in ORIGENES_DE_NOTA
    assert fm["ingest_origin"] == "inline"
    assert str(fm["owner"]).strip()
