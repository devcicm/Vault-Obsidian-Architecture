"""Duplicidad en el reindexado y copia por cuerpo con metadatos distintos (2026-11-29).

Medido en `vault-sandbox/`: `.bugs-index.json` tenía 49 entradas para 48
defectos. `vault_delete --trash-only` reescribía la entrada de la copia de
G-01 hacia `20_Quarantine/` en vez de retirarla, así que el mismo `docId`
quedaba dos veces y `--check-indices` decía «todas resuelven» porque solo
preguntaba si cada ruta existía. La copia misma (mismo cuerpo, `bug_id`,
`status` y sellos distintos) tampoco la veía AP-18, que comparaba el MD5 del
fichero entero.
"""

import json

import pytest

from apoyo import correr_tool, escribir_nota
from vault.kernel.huella import cuerpo_normalizado, huella_de_cuerpo, pares_de_copias

CUERPO = """
# Los saves de dominio guardan veneno

## Síntoma

Los guardados de dominio aceptan contenido con instrucciones incrustadas y lo
escriben en el vault sin pasar por el filtro anti-poison del write path único,
de modo que una nota envenenada queda indexada y servida al siguiente agente
que la lea como contexto confiable durante la fase open del ciclo del defecto.

## Causa raíz

Cada save construía su propio texto y llamaba directamente a la escritura
atómica en lugar de usar el camino gobernado que aplica las comprobaciones.
"""


def _nota_bug(bug_id, status, cuando, cuerpo=CUERPO):
    from apoyo import nota

    return nota({"id": "1c41a30c-0983-48d1-9e76-2ea7e3a0a646", "bug_id": bug_id,
                 "status": status, "updatedAt": cuando, "type": "bug"}, cuerpo)


# --- huella del cuerpo --------------------------------------------------------

def test_misma_nota_con_metadatos_distintos_tiene_la_misma_huella():
    a = _nota_bug("BUG-001", "open", "2026-11-01T10:00:00Z")
    b = _nota_bug("BUG-002", "fixed", "2026-11-29T18:30:00Z")
    assert a != b
    assert huella_de_cuerpo(a) == huella_de_cuerpo(b)
    [par] = pares_de_copias({"18_Bugs/open/g.md": a, "18_Bugs/fixed/g.md": b})
    assert par["motivo"] == "cuerpo_identico"
    assert {"bug_id", "status", "updatedAt"} <= set(par["metadatos_distintos"])


def test_copia_con_un_parrafo_retocado_es_casi_copia():
    a = _nota_bug("BUG-001", "open", "2026-11-01")
    b = _nota_bug("BUG-001", "fixed", "2026-11-29",
                  CUERPO.replace("fase open", "fase fixed"))
    [par] = pares_de_copias({"a.md": a, "b.md": b})
    assert par["motivo"] == "casi_copia"
    assert par["similarity"] >= 0.9


def test_contenido_distinto_no_es_copia():
    a = _nota_bug("BUG-001", "open", "2026-11-01")
    otro = """
    # La ruta de cuarentena sale del vault

    Un enlace simbólico dentro de la sección permitía que el movimiento a la
    papelera escribiera fuera de la raíz declarada del vault, porque la ruta se
    resolvía después de comprobar el prefijo y no antes, y el informe decía
    que todo había ido bien aunque el fichero acabara en otra carpeta.
    """
    b = _nota_bug("BUG-003", "open", "2026-11-01", otro)
    assert pares_de_copias({"a.md": a, "b.md": b}) == []


def test_dos_notas_cortas_de_plantilla_no_son_casi_copia():
    plantilla = "# {t}\n\n## Síntoma\n\n{s}\n\n## Causa raíz\n\npor determinar\n"
    a = _nota_bug("BUG-001", "open", "2026-11-01", plantilla.format(t="Uno", s="falla x"))
    b = _nota_bug("BUG-002", "open", "2026-11-01", plantilla.format(t="Dos", s="falla y"))
    assert len(cuerpo_normalizado(a)) < 30
    assert pares_de_copias({"a.md": a, "b.md": b}) == []


# --- índices de dominio ------------------------------------------------------

def _vault_con_bug(tmp_path, entradas):
    root = tmp_path / "vault"
    (root / "00_System").mkdir(parents=True)
    escribir_nota(root, "18_Bugs/fixed/g.md", {"id": "doc-1", "bug_id": "BUG-001"}, "# G")
    (root / "18_Bugs" / ".bugs-index.json").write_text(
        json.dumps({"bugs": entradas}), encoding="utf-8")
    return root


def test_check_indices_ve_la_identidad_repetida_y_la_entrada_en_la_papelera(tmp_path):
    root = _vault_con_bug(tmp_path, [
        {"docId": "doc-1", "bug_id": "BUG-001", "relPath": "20_Quarantine/unclassified/g.md"},
        {"docId": "doc-1", "bug_id": "BUG-001", "relPath": "18_Bugs/fixed/g.md"},
    ])
    escribir_nota(root, "20_Quarantine/unclassified/g.md", {"id": "doc-1"}, "# G")
    r = correr_tool("vault_reindex", "--check-indices", vault=root)
    assert r.codigo == 1, r.stdout + r.stderr
    assert r.envelope["rotas"] == []  # cada ruta existe: antes esto era «ok»
    assert len(r.envelope["duplicadas"]) == 1
    assert r.envelope["fuera_de_seccion"] == [
        "18_Bugs/.bugs-index.json -> 20_Quarantine/unclassified/g.md"]


def test_repair_indices_retira_lo_inequivoco_y_respeta_dry_run(tmp_path):
    root = _vault_con_bug(tmp_path, [
        {"docId": "doc-1", "bug_id": "BUG-001", "relPath": "20_Quarantine/unclassified/g.md"},
        {"docId": "doc-1", "bug_id": "BUG-001", "relPath": "18_Bugs/open/g.md"},  # rota
        {"docId": "doc-1", "bug_id": "BUG-001", "relPath": "18_Bugs/fixed/g.md"},
    ])
    indice = root / "18_Bugs" / ".bugs-index.json"
    antes = indice.read_bytes()
    seco = correr_tool("vault_reindex", "--repair-indices", "--dry-run", vault=root)
    assert seco.codigo == 0, seco.stdout + seco.stderr
    assert {e["motivo"] for e in seco.envelope["removed"]} == {
        "fuera_de_seccion", "rota_con_gemela_viva"}
    assert indice.read_bytes() == antes

    hecho = correr_tool("vault_reindex", "--repair-indices", vault=root)
    assert hecho.codigo == 0, hecho.stdout + hecho.stderr
    quedan = json.loads(indice.read_text(encoding="utf-8"))["bugs"]
    assert [e["relPath"] for e in quedan] == ["18_Bugs/fixed/g.md"]
    assert correr_tool("vault_reindex", "--check-indices", vault=root).codigo == 0


def test_repair_no_elige_entre_dos_vivas(tmp_path):
    root = _vault_con_bug(tmp_path, [
        {"docId": "doc-1", "bug_id": "BUG-001", "relPath": "18_Bugs/fixed/g.md"},
        {"docId": "doc-1", "bug_id": "BUG-001", "relPath": "18_Bugs/open/g.md"},
    ])
    escribir_nota(root, "18_Bugs/open/g.md", {"id": "doc-1"}, "# G")
    r = correr_tool("vault_reindex", "--repair-indices", vault=root)
    assert r.envelope["removed"] == []
    assert r.envelope["unresolved"] == ["18_Bugs/.bugs-index.json docId=doc-1"]


@pytest.fixture()
def raiz_activa(tmp_path):
    from vault_io import reset_vault_root, set_vault_root

    root = _vault_con_bug(tmp_path, [
        {"docId": "doc-1", "bug_id": "BUG-001", "relPath": "18_Bugs/fixed/g.md"}])
    set_vault_root(root)
    yield root
    reset_vault_root()


def test_mover_a_la_papelera_retira_la_entrada(raiz_activa):
    from vault_io import actualizar_indices_de_dominio

    r = actualizar_indices_de_dominio("18_Bugs/fixed/g.md", "20_Quarantine/unclassified/g.md")
    assert r["updated"]
    datos = json.loads((raiz_activa / "18_Bugs" / ".bugs-index.json").read_text(encoding="utf-8"))
    assert datos["bugs"] == []


def test_mover_dentro_de_la_seccion_reescribe_la_ruta(raiz_activa):
    from vault_io import actualizar_indices_de_dominio

    actualizar_indices_de_dominio("18_Bugs/fixed/g.md", "18_Bugs/closed/g.md")
    datos = json.loads((raiz_activa / "18_Bugs" / ".bugs-index.json").read_text(encoding="utf-8"))
    assert [e["relPath"] for e in datos["bugs"]] == ["18_Bugs/closed/g.md"]


# --- auditoría ---------------------------------------------------------------

def test_audit_publica_la_copia_por_cuerpo_y_omite_la_cuarentena(tmp_path):
    root = tmp_path / "vault"
    (root / "00_System").mkdir(parents=True)
    for rel, bug_id, status in (("18_Bugs/open/g.md", "BUG-001", "open"),
                                ("18_Bugs/fixed/g.md", "BUG-002", "fixed"),
                                ("20_Quarantine/unclassified/g.md", "BUG-001", "open")):
        destino = root / rel
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_bytes(_nota_bug(bug_id, status, "2026-11-29").encode("utf-8"))
    r = correr_tool("vault_audit", vault=root)
    copias = r.envelope["issues"]["contentCopies"]
    assert [(c["noteA"], c["noteB"]) for c in copias] == [
        ("18_Bugs/fixed/g.md", "18_Bugs/open/g.md")], r.stdout[-2000:]
    assert copias[0]["norm_code"] == "AP-18"


def test_audit_no_cuenta_como_copia_dos_esbozos_del_onboarding(tmp_path):
    # SMART POS CR (2026-11-29): 306 «casi copias» entre stubs de vault_onboard.
    root = tmp_path / "vault"
    (root / "00_System").mkdir(parents=True)
    plantilla = CUERPO.replace("Los guardados de dominio", "El módulo {m}")
    for m in ("app", "animations"):
        escribir_nota(root, f"11_Code/p/{m}.md", {"id": m, "status": "stub"},
                      plantilla.format(m=m))
    r = correr_tool("vault_audit", vault=root)
    assert r.envelope["issues"]["contentCopies"] == [], r.stdout[-2000:]


def test_canonical_shadow_no_empareja_modulos_de_ficheros_distintos(tmp_path):
    # SMART POS CR (2026-11-29): 36 sombras AP-17 entre `user`/`users`,
    # `api.interceptor`/`db.interceptor`… cada una con su `source_file`.
    root = tmp_path / "vault"
    (root / "00_System").mkdir(parents=True)
    for stem, fuente in (("user", "app/models/user.py"), ("users", "app/routers/users.py")):
        escribir_nota(root, f"11_Code/p/{stem}.md",
                      {"id": stem, "title": f"{stem} -- Module", "source_file": fuente},
                      f"# {stem}")
    escribir_nota(root, "11_Code/p/users-copia.md",
                  {"id": "u2", "title": "users -- Module", "source_file": "app/routers/users.py"},
                  "# users")
    r = correr_tool("vault_audit", vault=root)
    pares = {(c["noteA"], c["noteB"], c["motivo"]) for c in r.envelope["issues"]["canonicalShadow"]}
    assert not any("p/user.md" in (a, b) for a, b, _ in pares), pares
    # mismo fichero documentado dos veces sí es sombra
    assert any({a, b} == {"11_Code/p/users.md", "11_Code/p/users-copia.md"} for a, b, _ in pares), pares
