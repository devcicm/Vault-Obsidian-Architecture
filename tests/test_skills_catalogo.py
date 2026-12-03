"""La capa de skills tiene contrato ejecutable, y el SDD no envejece en silencio.

Dos huecos que las seis puertas del checklist no miraban:

1. **La skill estaba fuera del catálogo.** Cuatro versiones con `vault-sdd-init`
   documentada en `docs/SKILLS.md`, con tests de contrato propios, y sin entrada
   ni en `tools-catalog.json` ni en `00_System/tool-spec.json`. `--check-contracts`
   verifica catálogo → contrato, así que lo que no está en ninguno de los dos no
   lo echa en falta nadie: AP-42 sobre la puerta de entrada de los agentes.

2. **El SDD generado se quedó atrás.** El rango de antipatrones se deriva de
   `NORM_CATALOG` en cada ejecución, así que el fichero recién escrito nunca
   miente. Lo que envejece es el de la ejecución anterior: se commiteó y se quedó
   quieto un mes mientras el registro pasaba de AP-35 a AP-47. Es AP-47 —artefacto
   derivado desfasado— aplicado a la documentación del propio estándar.
"""

import json
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = REPO_ROOT / "scripts"

import vault_sdd_init as sdd  # noqa: E402
from vault_mcp_catalog import GROUPS, TOOLS_CATALOG  # noqa: E402


# ── La skill está publicada ───────────────────────────────────────────────────

import vault_grafo_import as gi  # noqa: E402

def _entry_points_de_skills():
    """Entry point de cada `agent/skills/<x>/SKILL.md`: el que declara
    `entry-point:`, o por convención de nombre. Una skill que orquesta varias
    tools (`entry-point: none`) no añade una tool propia: MCP ve cada una de
    las que enseña, y test_skills_contract valida sus comandos (F18)."""
    from apoyo import script_de_skill

    return {
        script.stem
        for p in (REPO_ROOT / "agent" / "skills").glob("*/SKILL.md")
        if (script := script_de_skill(p)) is not None
    }


def test_toda_skill_tiene_entrada_en_el_catalogo():
    """Una skill fuera del catálogo es una capacidad que MCP no ve (AP-42)."""
    fuera = sorted(_entry_points_de_skills() - set(TOOLS_CATALOG))
    assert not fuera, (
        f"skills sin entrada en TOOLS_CATALOG: {fuera}. La definición la descubre "
        f"un agente por ruta, pero la capa MCP solo ve el catálogo."
    )


def test_toda_skill_tiene_contrato_en_el_tool_spec():
    spec = json.loads(
        (REPO_ROOT / "vault-sandbox" / "00_System" / "tool-spec.json")
        .read_text(encoding="utf-8")
    )
    fuera = sorted(_entry_points_de_skills() - set(spec["tools"]))
    assert not fuera, f"skills sin contrato en tool-spec.json: {fuera}"


def test_el_grupo_skills_existe_y_no_esta_vacio():
    assert GROUPS.get("Skills"), "el grupo Skills desapareció del catálogo"


def test_el_catalogo_declara_que_sanacion_no_escribe():
    """El `side_effects: []` es el contrato, no un descuido de relleno."""
    entrada = TOOLS_CATALOG["vault_sanacion"]
    assert entrada["side_effects"] == [], (
        "vault_sanacion declaró side effects: si escribe, deja de ser diagnóstico"
    )


# ── AP-47 sobre el SDD ────────────────────────────────────────────────────────

def _sdd(tmp_path, contenidos):
    """Un `docs/sdd/` con los 14 ficheros, diciendo lo que se le pida."""
    sdd_dir = tmp_path / "docs" / "sdd"
    sdd_dir.mkdir(parents=True)
    for fname in sdd.EXPECTED_OUTPUTS:
        (sdd_dir / fname).write_text(
            contenidos.get(fname, "sin rango declarado\n"), encoding="utf-8"
        )
    return tmp_path


def test_sin_directorio_es_sdd_missing(tmp_path):
    envelope = sdd.sdd_coherence(tmp_path)
    assert envelope["status"] == "sdd_missing"
    assert envelope["ok"] is False


def test_rango_al_dia_pasa(tmp_path):
    vigente = sdd.ap_range_label()
    envelope = sdd.sdd_coherence(
        _sdd(tmp_path, {"04-antipatterns.md": f"Catálogo {vigente}\n"})
    )
    assert envelope["status"] == "sdd_ok"
    assert envelope["ok"] is True
    assert envelope["found_ranges"] == [vigente]


def test_rango_desfasado_se_reporta_con_el_fichero(tmp_path):
    """El defecto real: el cuerpo decía AP-35 con el registro en AP-47."""
    envelope = sdd.sdd_coherence(
        _sdd(tmp_path, {"04-antipatterns.md": "Catálogo completo de AP-01..AP-35\n"})
    )
    assert envelope["status"] == "sdd_stale"
    assert envelope["ok"] is False
    assert envelope["stale_files"] == [
        {"file": "04-antipatterns.md", "found": "AP-01..AP-35"}
    ]
    assert envelope["expected_range"] == sdd.ap_range_label()


def test_cuerpo_e_indice_desfasados_se_reportan_los_dos(tmp_path):
    """Fueron dos ficheros con dos rangos distintos, y ninguno era el vigente."""
    envelope = sdd.sdd_coherence(_sdd(tmp_path, {
        "04-antipatterns.md": "AP-01..AP-35\n",
        "README.md": "| 04 | Antipatterns | Catálogo AP-01..AP-25 |\n",
    }))
    assert {f["file"] for f in envelope["stale_files"]} == {
        "04-antipatterns.md", "README.md"
    }
    assert envelope["found_ranges"] == ["AP-01..AP-25", "AP-01..AP-35"]


def test_fichero_ausente_es_partial_no_stale(tmp_path):
    """Falta un documento y falta un rango son deudas distintas."""
    raiz = _sdd(tmp_path, {})
    (raiz / "docs" / "sdd" / "09-metrics.md").unlink()
    envelope = sdd.sdd_coherence(raiz)
    assert envelope["status"] == "sdd_partial"
    assert envelope["missing_files"] == ["09-metrics.md"]


def test_el_sdd_del_repo_esta_al_dia():
    """La puerta, corriendo sobre el artefacto real que se commitea."""
    envelope = sdd.sdd_coherence(REPO_ROOT)
    assert envelope["ok"], (
        f"docs/sdd/ desfasado: {envelope['stale_files']} — regenera con "
        f"`python scripts/vault_sdd_init.py --bilingual --force --vault-root .`"
    )


def test_el_catalogo_generado_trae_las_cuatro_familias():
    """El filtro era `startswith("AP-")`: PAT y SP nunca llegaron al documento.

    La cabecera anunciaba «catálogo completo» y entregaba una familia de cuatro.
    Se comprueba contra `NORM_CATALOG`, no contra una lista escrita aquí — si
    aparece una familia nueva, este test la exige en el documento en vez de
    quedarse conforme con las que ya conocía.
    """
    from vault_norms import NORM_CATALOG

    doc = (REPO_ROOT / "docs" / "sdd" / "04-antipatterns.md").read_text(encoding="utf-8")
    ausentes = sorted(n["code"] for n in NORM_CATALOG if n["code"] not in doc)
    assert not ausentes, f"normas fuera del catálogo generado: {ausentes}"


#: Generadores que devuelven prosa constante en vez de derivarla del registro.
#: Es deuda declarada y **solo puede encoger**: cada uno que se convierta en
#: derivación real sale de aquí, y ninguno nuevo puede entrar. La baseline se
#: escribe con nombres y no con un número, porque un conteo deja pasar el
#: cambalache de convertir uno y añadir otro.
SDD_CONSTANTES_BASELINE = {
    "generate_appendices",
    "generate_implementation",
    # generate_methodology salió en v41.1: la tabla de clases de documento
    # (Diátaxis) la lee de vault_registry; el resto de su prosa sigue fija.
    "generate_metrics",
    "generate_process_antipatterns",
    "generate_reference_matrix",
    # generate_state_machines salió en v39.6: deriva de vault_norms.LIFECYCLE_REGISTRY.
    "generate_usage",
}


def test_la_prosa_constante_del_sdd_no_crece():
    """`docs/sdd/` se publica como doc derivada; la mitad no derivaba nada.

    Ocho de catorce generadores devolvían un `return "..."` con el texto
    incrustado. Parece generado y no lo es, así que ninguna puerta puede cazar
    su desfase y `--force` lo reescribe idéntico dando sensación de refresco.
    """
    actuales = set(sdd.constant_generators())
    nuevos = sorted(actuales - SDD_CONSTANTES_BASELINE)
    assert not nuevos, (
        f"generadores nuevos con prosa constante: {nuevos}. Un documento de "
        f"docs/sdd/ que no lee el registro no es documentación derivada."
    )
    saldados = sorted(SDD_CONSTANTES_BASELINE - actuales)
    assert not saldados, (
        f"estos ya derivan del registro: {saldados} — sácalos de "
        f"SDD_CONSTANTES_BASELINE para que la deuda no vuelva a subir"
    )


def test_el_check_publica_la_deuda_de_prosa_constante():
    """Si no sale en el envelope, no la ve nadie."""
    envelope = sdd.sdd_coherence(REPO_ROOT)
    assert envelope["constant_generators"] == sorted(SDD_CONSTANTES_BASELINE)


def test_gaps_md_no_se_pisa_ni_con_force():
    """`--force` levanta la idempotencia, no el permiso para pisar lo escrito a mano.

    Se comprueba sobre el fuente porque el defecto es de **condición**: el
    `and not args.force` estaba en la línea que decide, y un `--force` para
    refrescar el rango se llevó por delante 85 hallazgos redactados a mano.
    """
    fuente = gi.codigo_de(SCRIPTS / "vault_sdd_init.py").read_text(encoding="utf-8")
    decision = [
        ln for ln in fuente.splitlines()
        if "gaps_path.exists()" in ln and not ln.lstrip().startswith("#")
    ]
    assert len(decision) == 1, decision
    assert "force" not in decision[0], (
        "la preservación de gaps.md volvió a depender de --force"
    )


def test_ap47_el_sdd_del_repo_es_lo_que_el_generador_escribiria():
    """AP-47 sobre el cuerpo entero, no sobre el rango que lo resume.

    CN-04 y la nueva prevención de AP-21 no movían `AP-01..AP-NN`, y
    `04-antipatterns.md` siguió con las versiones viejas con las puertas en verde.
    """
    assert sdd.sdd_desfase_de_contenido(REPO_ROOT) == [], (
        "docs/sdd/ desfasado del registro — regenera con "
        "`python scripts/vault_sdd_init.py --bilingual --force --vault-root .`"
    )


def test_ap47_el_desfase_de_contenido_compara_con_el_criterio_del_que_escribe(
        tmp_path, monkeypatch):
    """El guion largo sale como `--` al escribir; la fecha y el CRLF no cuentan."""
    monkeypatch.setattr(sdd, "GENERATORS", {
        "04-antipatterns.md": lambda r, d: "# A — B\nGenerado: 2026-10-04T01:02:03Z\n",
    })
    monkeypatch.setattr(sdd, "detect_drift", lambda r: {})
    destino = tmp_path / "docs" / "sdd" / "04-antipatterns.md"
    destino.parent.mkdir(parents=True)
    destino.write_bytes(b"# A -- B\r\nGenerado: 2025-01-01T00:00:00Z\r\n")
    assert sdd.sdd_desfase_de_contenido(tmp_path) == []
    destino.write_text("# A -- C\nGenerado: 2025-01-01T00:00:00Z\n", encoding="utf-8")
    assert sdd.sdd_desfase_de_contenido(tmp_path) == ["04-antipatterns.md"]


def test_flag004_sync_reescribe_solo_el_documento_desfasado(tmp_path, monkeypatch, capsys):
    """FLAG-004: el paso `sdd` de vault_fix_all corre `--sync`.

    Reescribe lo que difiere en contenido y deja intacto lo demás, con su
    marca temporal: regenerar los catorce en cada commit sería ruido.
    """
    import json
    import sys as _sys
    monkeypatch.setattr(sdd, "GENERATORS", {
        "04-antipatterns.md": lambda r, d: "# A\nGenerado: 2026-12-02T00:00:00Z\n",
        "05-x.md": lambda r, d: "# X\nGenerado: 2026-12-02T00:00:00Z\n",
    })
    monkeypatch.setattr(sdd, "detect_drift", lambda r: {})
    carpeta = tmp_path / "docs" / "sdd"
    carpeta.mkdir(parents=True)
    (carpeta / "04-antipatterns.md").write_text("# viejo\n", encoding="utf-8")
    intacto = "# X\nGenerado: 2025-01-01T00:00:00Z\n"
    (carpeta / "05-x.md").write_text(intacto, encoding="utf-8")
    monkeypatch.setattr(_sys, "argv", ["vault_sdd_init", "--sync", "--vault-root", str(tmp_path)])
    assert sdd.main() == 0
    env = json.loads(capsys.readouterr().out)
    assert env["ok"] and env["written"] == ["04-antipatterns.md"]
    assert sdd.sdd_desfase_de_contenido(tmp_path) == []
    assert (carpeta / "05-x.md").read_text(encoding="utf-8") == intacto
