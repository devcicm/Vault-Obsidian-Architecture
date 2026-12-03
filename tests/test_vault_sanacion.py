"""El plan de sanación mide, y lo que no pudo medir lo dice.

`docs/MODO-AGENTICO-SANACION.md` describe 12 fases; hasta ahora se ejecutaban
leyendo el documento, y la decisión de qué fase aplicaba no quedaba escrita en
ningún sitio. Lo que estos tests fijan es lo que hace que un plan valga: que
**discrimine** —si todas las fases aplican siempre, no mide nada—, que
`unknown` no se confunda con `clean`, y que la tool no escriba jamás.
"""

from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = REPO_ROOT / "scripts"

import vault_sanacion as san  # noqa: E402


@pytest.fixture
def plan_sandbox():
    return san.plan_de_sanacion(REPO_ROOT / "vault-sandbox")


def test_las_doce_fases_estan_y_en_orden(plan_sandbox):
    assert [f["phase"] for f in plan_sandbox["phases"]] == list(range(1, 13))


def test_cada_fase_trae_evidencia(plan_sandbox):
    """Un veredicto sin evidencia es una opinión: no dirige ninguna decisión."""
    for fase in plan_sandbox["phases"]:
        assert fase["evidence"].strip(), f"fase {fase['phase']} sin evidencia"
        assert fase["verdict"] in {"applies", "clean", "unknown"}


def test_el_plan_discrimina(plan_sandbox):
    """Si todas las fases aplican siempre, la tool no está midiendo nada."""
    veredictos = {f["verdict"] for f in plan_sandbox["phases"]}
    assert "clean" in veredictos, (
        "ninguna fase salió limpia sobre vault-sandbox: el plan no discrimina"
    )
    assert "applies" in veredictos


def test_unknown_no_se_confunde_con_clean(plan_sandbox):
    """El fallo original: siete fases en `unknown` y el plan las daba por buenas.

    `issues.*` del audit son listas de hallazgos, no cifras. El primer intento
    exigía `int` y devolvía `None`, así que medio plan quedó ciego sin que nada
    fallara. `phases_unknown` existe para que eso no pueda volver a pasar en
    silencio: una fase que no se pudo medir es una fase que sigues debiendo.
    """
    unknown = {f["phase"] for f in plan_sandbox["phases"]
               if f["verdict"] == "unknown"}
    assert set(plan_sandbox["phases_unknown"]) == unknown
    assert unknown.isdisjoint(set(plan_sandbox["phases_apply"]))


def test_la_fase_1_siempre_aplica(plan_sandbox):
    """Ninguna medida confirma que copiaste el vault antes de tocarlo."""
    fase1 = plan_sandbox["phases"][0]
    assert fase1["verdict"] == "applies"
    assert "copia" in fase1["evidence"].lower()


def test_cada_fase_nombra_quien_escribe(plan_sandbox):
    """La tool propone; el que escribe es otro, y tiene que estar nombrado."""
    for fase in plan_sandbox["phases"]:
        if fase["phase"] == 1:
            continue  # copiar el vault no es trabajo de ninguna tool
        assert fase["tool"], f"fase {fase['phase']} sin tool que la ejecute"


def test_el_envelope_declara_que_no_escribe(plan_sandbox):
    assert plan_sandbox["writes"] is False
    assert plan_sandbox["ok"] is True


def test_no_escribe_nada(tmp_path):
    """El contrato duro, comprobado por comportamiento y no por promesa."""
    import vault_init
    import vault_io

    vault_io.set_vault_root(tmp_path)
    vault_init.vault_init()
    antes = {p: p.stat().st_mtime_ns for p in tmp_path.rglob("*") if p.is_file()}

    san.plan_de_sanacion(tmp_path)

    despues = {p: p.stat().st_mtime_ns for p in tmp_path.rglob("*") if p.is_file()}
    assert set(antes) == set(despues), (
        f"aparecieron o desaparecieron ficheros: "
        f"{set(antes) ^ set(despues)}"
    )
    tocados = [p.name for p in antes if antes[p] != despues[p]]
    assert not tocados, f"vault_sanacion modificó {tocados}"


def test_la_tipografia_deliberada_no_cuenta_como_dano():
    """Contar em-dash como mojibake daba 106 notas «afectadas» de 111.

    La fase 5 es encoding roto, no normalización tipográfica: una fase que
    siempre aplica es una fase que nadie lee.
    """
    assert "smart_quotes" not in san._ENCODING_DANINO
    assert "unicode_dash" not in san._ENCODING_DANINO
    assert "nfd_char" not in san._ENCODING_DANINO
    assert "invisible_char" in san._ENCODING_DANINO
    assert "bom" in san._ENCODING_DANINO


def test_las_fases_salen_del_documento_que_las_define():
    """El registro es `docs/MODO-AGENTICO-SANACION.md`; aquí no se reinventa.

    Se contrasta el título de cada fase contra la tabla del documento: si
    alguien renumera allí y no aquí, el plan dirige hacia otra cosa con el
    nombre correcto, que es peor que fallar.
    """
    # El documento marca las tools con backticks dentro del propio título
    # ("pasada de `vault_norms --audit`"); se quitan para comparar la frase,
    # no su formato.
    doc = (REPO_ROOT / "docs" / "MODO-AGENTICO-SANACION.md").read_text(
        encoding="utf-8"
    ).replace("`", "")
    for numero, titulo, _tool, _decision in san.FASES:
        assert titulo in doc, (
            f"la fase {numero} '{titulo}' no aparece en MODO-AGENTICO-SANACION.md"
        )


def test_una_fase_fuera_de_rango_no_inventa_nada(plan_sandbox):
    assert not [f for f in plan_sandbox["phases"] if f["phase"] > 12]


_USAR_AUDIT_REAL = object()


def _plan_con_normas(monkeypatch, resultado=_USAR_AUDIT_REAL):
    if resultado is not _USAR_AUDIT_REAL:
        monkeypatch.setattr(san, "auditar_runtime", lambda root: resultado)
    # Una nota comprobada y nada fuera de estructura: con cero, todo `clean`
    # se publica `unknown` (oráculo degradado, OPEN-07).
    monkeypatch.setattr(san, "_medir_audit", lambda root: {"stats": {"total": 1}, "issues": {}})
    monkeypatch.setattr(san, "_medir_fuera_de_estructura",
                        lambda root: {"on_disk": 1, "outside": 0, "sample": []})
    monkeypatch.setattr(san, "_medir_indice", lambda root: {"ok": True, "indexed": 0})
    monkeypatch.setattr(san, "_secciones_ausentes", lambda root: [])
    monkeypatch.setattr(san, "_medir_encoding", lambda root: 0)
    return san.plan_de_sanacion(Path.cwd())


def test_fase_6_runtime_limpio_conserva_el_contrato(monkeypatch):
    plan = _plan_con_normas(monkeypatch, {"ok": True, "violations": []})
    fase = plan["phases"][5]

    assert fase["verdict"] == "clean"
    assert fase["measured"] == 0
    assert 6 not in plan["phases_unknown"]


def test_fase_6_cuenta_violaciones_del_runtime(monkeypatch):
    plan = _plan_con_normas(
        monkeypatch,
        {"ok": True, "violations": [{"norm": "AP-46"}, {"norm": "CN-03"}]},
    )
    fase = plan["phases"][5]

    assert fase["verdict"] == "applies"
    assert fase["measured"] == 2
    assert 6 in plan["phases_apply"]


def test_fase_6_fallo_de_medida_es_unknown(monkeypatch):
    def falla(root):
        raise RuntimeError("audit unavailable")

    monkeypatch.setattr(san, "auditar_runtime", falla)
    plan = _plan_con_normas(monkeypatch)
    fase = plan["phases"][5]

    assert fase["verdict"] == "unknown"
    assert 6 in plan["phases_unknown"]


def test_la_tool_de_cada_fase_es_la_del_documento():
    """El título se contrastaba; la tool no, y la fase 4 nombraba a `vault_write`.

    Hasta v40.36 la fila 4 del documento y `FASES` decían `vault_write`, que crea
    notas pero no completa el frontmatter de una que ya existe. El plan mandaba
    al agente a una tool que no hace la fase.
    """
    filas = {}
    for linea in (REPO_ROOT / "docs" / "MODO-AGENTICO-SANACION.md").read_text(
            encoding="utf-8").splitlines():
        celdas = [c.strip() for c in linea.strip().strip("|").split("|")]
        if len(celdas) == 4 and celdas[0].isdigit():
            filas[int(celdas[0])] = celdas[2].replace("`", "")
    for numero, _titulo, tool, _decision in san.FASES:
        esperado = tool or "—"
        assert filas[numero] == esperado, (
            f"fase {numero}: el documento dice {filas[numero]!r} y FASES {tool!r}")


def test_la_fase_4_la_escribe_quien_completa_el_contrato():
    assert san.FASES[3][2] == "vault_frontmatter_completar"


def test_la_fase_4_mide_con_el_contrato_no_solo_con_type(tmp_path):
    """Una nota con `type:` y sin `id:` la rechaza `vault_validate`.

    La fase 4 contaba solo `missingType` del audit: esa nota salía limpia y el
    plan la daba por sanada. Se mide con el dry-run de quien la completa, cuyo
    criterio es el del contrato (AP-44).
    """
    import vault_init
    import vault_io

    previa = vault_io.get_vault_root()
    try:
        vault_io.set_vault_root(tmp_path)
        vault_init.vault_init()
    finally:
        vault_io.set_vault_root(previa)
    nota = tmp_path / "07_Knowledge" / "jwt.md"
    nota.write_bytes(b"---\ntype: knowledge\n---\n\n# JWT\n")

    fase = san.plan_de_sanacion(tmp_path)["phases"][3]
    assert fase["verdict"] == "applies"
    assert fase["measured"] >= 1
    assert vault_io.get_vault_root() == previa


def _vault_ajeno(tmp_path, sueltas=3):
    """Un vault con estructura y notas sueltas fuera de ella, como obsidian-help."""
    import vault_init
    import vault_io

    previa = vault_io.get_vault_root()
    try:
        vault_io.set_vault_root(tmp_path)
        vault_init.vault_init()
    finally:
        vault_io.set_vault_root(previa)
    for i in range(sueltas):
        carpeta = tmp_path / "Plugins"
        carpeta.mkdir(exist_ok=True)
        (carpeta / f"suelta-{i}.md").write_bytes(f"# Suelta {i}. Texto.".encode())
    (tmp_path / ".obsidian").mkdir()
    (tmp_path / ".obsidian" / "no-cuenta.md").write_bytes(b"# config")
    return tmp_path


def test_la_fase_7_cuenta_lo_que_esta_fuera_de_las_secciones(tmp_path):
    """OPEN-07: contra obsidian-help la fase 7 decía «ninguna nota fuera de estructura».

    Reutilizaba los huérfanos del audit, que solo enumera notas dentro de una
    sección; 181 notas sueltas eran invisibles. Las carpetas ocultas no cuentan.
    """
    plan = san.plan_de_sanacion(_vault_ajeno(tmp_path))
    fase_7 = plan["phases"][6]
    assert fase_7["verdict"] == "applies"
    assert fase_7["measured"] >= 3
    assert all(r.startswith("Plugins/") for r in fase_7["outside_sample"])
    assert plan["phases"][1]["on_disk"] >= 3
    assert "fuera de estructura" in plan["phases"][1]["evidence"]


def test_un_clean_que_no_cubrio_el_vault_es_unknown(tmp_path):
    """Oráculo degradado: «limpio» sobre una parte del vault no es limpio."""
    plan = san.plan_de_sanacion(_vault_ajeno(tmp_path))
    for fase in plan["phases"]:
        if fase["phase"] in san._FASES_ACOTADAS_A_SECCIONES:
            assert fase["verdict"] != "clean", fase
    assert set(plan["phases_unknown"]) & set(san._FASES_ACOTADAS_A_SECCIONES)


def test_sin_notas_sueltas_la_fase_7_sigue_midiendo_huerfanas(tmp_path):
    plan = san.plan_de_sanacion(_vault_ajeno(tmp_path, sueltas=0))
    assert "outside_sample" not in plan["phases"][6]
