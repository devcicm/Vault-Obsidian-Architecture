"""Las notas de los `*_save` cumplen el contrato que `vault_validate` exige (2026-11-30).

Medido en la copia temporal de SMART POS CR con la wheel instalada: tras un
plan por familias, `vault_validate` reprobaba 8 notas escritas por las propias
tools —incident, ncr, slo y qa sin `type`; slo y diagram sin `status`; infra sin
`tags`/`status`; el ERD de `vault_relation_add` y `infra-map.md` sin nueve
campos— y la salud de `vault_audit` caía de 100 a 54. Notas suspendidas por el
auditor de al lado (AP-44). La corrección vive en un punto:
`escribir_nota_de_dominio` completa el contrato antes de escribir; el ERD, que
es de Grafo y no pasa por Autoría, lo declara entero con valores del núcleo.
"""

import pytest

from apoyo import correr_tool

INVOCACIONES = {
    "incident": ("vault_incident_save", "--project", "demo", "--title", "Caída del índice"),
    "ncr": ("vault_ncr_save", "--project", "demo", "--title", "Serie con hueco",
            "--ncr_type", "process", "--severity", "major", "--detected_by", "internal",
            "--description", "Consecutivo saltado"),
    "slo": ("vault_slo_save", "--project", "demo", "--service", "api", "--slo_type", "latency",
            "--target", "300", "--unit", "ms", "--window", "30d"),
    "qa": ("vault_qa_save", "--project", "demo", "--title", "Plan QA", "--type", "test-plan",
           "--description", "Cobertura del modo offline"),
    "infra": ("vault_infra_save", "--name", "postgres", "--type", "database",
              "--description", "Base de ventas", "--config", '{"version": "16"}', "--project", "demo"),
    "erd": ("vault_relation_add", "--project", "demo", "--from", "Venta", "--to", "Comprobante",
            "--relation_type", "has_one", "--description", "Cada venta emite uno"),
    "env": ("vault_env_save", "--project", "demo", "--environment", "staging",
            "--vars", '[{"name": "API_URL", "description": "Base del API"}]'),
    "release": ("vault_release_save", "--project", "demo", "--version", "1.0.0",
                "--changes", '["Primera versión"]'),
    "release2": ("vault_release_save", "--project", "demo", "--version", "1.1.0",
                 "--changes", '["Modo offline"]'),
}


@pytest.fixture(scope="module")
def vault(tmp_path_factory):
    raiz = tmp_path_factory.mktemp("contrato-dominio")
    for argv in (("vault_init",), ("vault_project", "--add", "demo")):
        r = correr_tool(*argv, vault=raiz)
        assert r.returncode == 0, r.stdout + r.stderr
    for argv in INVOCACIONES.values():
        r = correr_tool(*argv, vault=raiz)
        assert r.envelope.get("ok") is True, r.stdout[-800:] + r.stderr[-800:]
    return raiz


def test_validate_no_reprueba_ninguna_nota_escrita_por_un_save(vault):
    env = correr_tool("vault_validate", vault=vault).envelope
    invalidas = env.get("invalid") or []
    assert invalidas == [], invalidas


def test_el_erd_conserva_id_y_createdAt_al_anadir_otra_relacion(vault):
    from vault_lib import read_frontmatter

    erd = vault / "06_Diagrams" / "entity" / "demo-erd.md"
    antes = read_frontmatter(erd)
    assert antes["type"] and antes["status"] and antes["tags"] and antes["cia_sensitivity"]
    r = correr_tool("vault_relation_add", "--project", "demo", "--from", "Venta", "--to", "Cliente",
                    "--relation_type", "belongs_to", "--description", "La venta es de un cliente",
                    vault=vault)
    assert r.envelope.get("ok") is True, r.stderr[-800:]
    despues = read_frontmatter(erd)
    assert (despues["id"], despues["createdAt"]) == (antes["id"], antes["createdAt"])


def _lapidas(raiz):
    import json

    grafo = json.loads((raiz / "99_Index" / "graph.json").read_text(encoding="utf-8"))
    return sorted(e["from"] for e in grafo["edges"] if e.get("type") == "deleted-node")


def test_el_grafo_no_entierra_una_nota_que_solo_cambio_de_carpeta(tmp_path):
    """El bug que pasa de `open/` a `root-causes/` no es un nodo borrado; uno borrado sí."""
    from apoyo import escribir_nota

    raiz = tmp_path
    assert correr_tool("vault_init", vault=raiz).returncode == 0
    fm = {"type": "bug", "status": "open", "tags": ["bug"]}
    escribir_nota(raiz, "18_Bugs/open/cola-duplica.md", fm, "# Cola duplica\n\nCuerpo.\n")
    escribir_nota(raiz, "07_Knowledge/efimera.md", {"type": "concept", "tags": ["x"]}, "# Efímera\n")
    escribir_nota(raiz, "07_Knowledge/enlaza.md", {"type": "concept", "tags": ["x"]},
                  "# Enlaza\n\nVer [[cola-duplica]] y [[efimera]].\n")
    assert correr_tool("vault_graph", vault=raiz).envelope.get("ok") is True

    (raiz / "18_Bugs" / "root-causes").mkdir(parents=True, exist_ok=True)
    (raiz / "18_Bugs/open/cola-duplica.md").replace(raiz / "18_Bugs/root-causes/cola-duplica.md")
    (raiz / "07_Knowledge/efimera.md").unlink()
    assert correr_tool("vault_graph", vault=raiz).envelope.get("ok") is True

    assert _lapidas(raiz) == ["07_Knowledge/efimera.md"]


def test_los_hallazgos_del_escaner_tienen_titulo_propio_tags_y_contrato(tmp_path):
    """Medido en SMART POS CR (2026-11-30): todos los hallazgos de una regla se
    titulaban igual (`A003 - auth`), sin `project` ni `tags`, y daban 390 pares
    AP-17. Dos ubicaciones de la misma regla son dos notas distintas."""
    from vault_lib import read_frontmatter

    raiz = tmp_path / "v"
    raiz.mkdir()
    for argv in (("vault_init",), ("vault_project", "--add", "demo")):
        assert correr_tool(*argv, vault=raiz).returncode == 0
    src = tmp_path / "src"
    src.mkdir()
    for nombre in ("a.js", "b.js"):
        (src / nombre).write_text("exec(req.query.cmd);\n", encoding="utf-8")
    env = correr_tool("vault_security_scan", "--path", str(src), "--project", "demo",
                      vault=raiz).envelope
    assert env.get("ok") is True, env

    notas = [p for p in raiz.rglob("*.md")
             if str(read_frontmatter(p).get("title", "")).startswith("C001 - ")]
    titulos = sorted(read_frontmatter(p)["title"] for p in notas)
    assert len(titulos) == 2 and len(set(titulos)) == 2, titulos
    for p in notas:
        fm = read_frontmatter(p)
        assert fm["project"] == "demo" and "security" in fm["tags"] and "demo" in fm["tags"]

    # Re-escanear lo mismo no reescribe ni el informe ni los hallazgos.
    antes = {p: p.read_bytes() for p in notas}
    assert correr_tool("vault_security_scan", "--path", str(src), "--project", "demo",
                       vault=raiz).envelope.get("ok") is True
    assert {p: p.read_bytes() for p in notas} == antes

    assert (correr_tool("vault_validate", vault=raiz).envelope.get("invalid") or []) == []
    audit = correr_tool("vault_audit", vault=raiz).envelope
    pares = [str(x) for x in (audit.get("canonicalShadow") or audit.get("canonical_shadow") or [])]
    assert not any("C001" in x for x in pares), pares


def test_infra_sin_tags_declarados_lleva_etiquetas_por_defecto(vault):
    from vault_lib import read_frontmatter

    notas = list((vault / "09_Infrastructure").rglob("*.md"))
    notas = [p for p in notas if p.name != "index.md"]
    mapa = [p for p in notas if p.name == "infra-map.md"]
    assert len(notas) >= 2 and mapa, notas
    for p in notas:
        assert read_frontmatter(p).get("tags"), p


def test_ninguna_nota_de_un_save_queda_con_tags_vacios(vault):
    """`envs.md` y `changelog.md` salían con `tags: []` en SMART POS CR
    (2026-11-30): cumplían el contrato y el auditor los penalizaba (AP-26)."""
    from vault_lib import read_frontmatter

    for rel in ("01_Projects/demo/envs.md", "01_Projects/demo/changelog.md"):
        p = vault / rel
        if not p.is_file():
            p = next(vault.rglob(p.name))
        assert read_frontmatter(p).get("tags"), rel


def test_el_changelog_conserva_frontmatter_y_titulo_al_anadir_versiones(vault):
    """La segunda versión entraba entre el bloque `---` y el `# título`."""
    from vault_lib import read_frontmatter

    p = next(vault.rglob("changelog.md"))
    texto = p.read_text(encoding="utf-8")
    assert texto.startswith("---\n") and read_frontmatter(p).get("title"), texto[:300]
    cuerpo = texto.split("\n---\n", 1)[1]
    titulo, v11, v10 = (cuerpo.find("\n# "), cuerpo.find("1.1.0"), cuerpo.find("1.0.0"))
    assert -1 < titulo < v11 < v10, cuerpo[:600]


def test_el_escaneo_sin_proyecto_no_deja_enlaces_rotos_en_el_indice(tmp_path):
    """Sin `--project` el informe se llamaba `security-scan--fecha.md` y el
    índice enlazaba `[[security-scan-fecha]]`: dos enlaces rotos y una huérfana
    en SMART POS CR (2026-11-30)."""
    import re

    from vault_lib import read_frontmatter

    raiz = tmp_path / "v"
    raiz.mkdir()
    assert correr_tool("vault_init", vault=raiz).returncode == 0
    src = tmp_path / "src"
    src.mkdir()
    (src / "a.js").write_text("exec(req.query.cmd);\n", encoding="utf-8")
    assert correr_tool("vault_security_scan", "--path", str(src), vault=raiz).envelope.get("ok") is True
    assert correr_tool("vault_reindex", vault=raiz).returncode == 0

    informes = list(raiz.rglob("security-scan*.md"))
    assert informes and not any("--" in p.name for p in informes), informes
    assert not str(read_frontmatter(informes[0])["title"]).rstrip().endswith("-")
    stems = {p.stem for p in raiz.rglob("*.md")}
    for indice in raiz.rglob("index.md"):
        for destino in re.findall(r"\[\[([^\]|#]+)", indice.read_text(encoding="utf-8")):
            nombre = destino.rsplit("/", 1)[-1]
            if nombre.startswith("security-scan"):
                assert nombre in stems, (indice, destino)


def test_el_indice_enlaza_el_nombre_real_de_un_fichero_con_guiones_dobles():
    """Un nombre de fichero seguro se enlaza tal cual; uno con `|` o `]` sigue
    pasando por el saneado (AP-22)."""
    from vault.indices.seccion import RenderizadorDeIndice
    from vault_io import safe_wikilink

    r = RenderizadorDeIndice(str, str, safe_wikilink)
    assert r._a_fichero("informe--2026-11-30") == "informe--2026-11-30"
    assert r._a_fichero("a|b]]c") == safe_wikilink("a|b]]c")


def test_relation_add_avisa_de_las_entidades_sin_nota(vault):
    """AP-34: la relación se guarda, pero el envelope nombra los extremos que no
    son notas; antes solo lo decía `vault_audit` después (SMART POS CR, 2026-11-30)."""
    from apoyo import escribir_nota

    escribir_nota(vault, "07_Knowledge/producto.md",
                  {"type": "concept", "tags": ["x"], "aliases": ["Articulo"]}, "# Producto\n")
    r = correr_tool("vault_relation_add", "--project", "demo", "--from", "Articulo", "--to", "Bodega",
                    "--relation_type", "belongs_to", vault=vault)
    env = r.envelope
    assert env.get("ok") is True, r.stderr[-800:]
    assert env["entitiesWithoutNote"] == ["Bodega"], env
    assert any("AP-34" in a for a in env.get("nextActions", [])), env
