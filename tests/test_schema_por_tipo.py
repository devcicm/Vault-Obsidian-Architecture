"""El schema por tipo del SDD 06 sale de lo que los escritores escriben.

La tabla «Schema canónico por tipo (regla dura)» estaba escrita a mano y no
tenía registro detrás. Medido en v41.2 con `yaml.safe_load` sobre la nota que
deja cada escritor (AP-44: el criterio del consumidor): ocho de sus campos
obligatorios no los escribe nadie —`lifecycle_state` en Pattern, `coverage` en
Test, `last_run` en Runbook, `date` en ADR y Session, `duration` en Session,
`sli_type` y `status` en SLO; `status` ya lo escribe desde c37787cd—. Se conservan como prometidos (no-derogación) y
el SDD los publica marcados como «prometido sin escritor».

Lo que escribe cada `*_save` se contrasta contra sus dorados
(`tests/dorados/saves/`), que la caracterización comprueba byte a byte en cada
corrida. ADR y Session no tienen escritor propio: los escribe `vault_write`, y
se ejecuta aquí.
"""

import json
import os
from pathlib import Path

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent

import vault_registry as reg  # noqa: E402
from apoyo import correr_tool  # noqa: E402
import vault_sdd_init  # noqa: E402
from vault_mcp_catalog import TOOLS_CATALOG  # noqa: E402

DORADOS = Path(__file__).parent / "dorados" / "saves"
CUERPO = ("Contexto de la decision con palabras reales.\n"
          "Segunda linea con varias palabras reales.\n"
          "Tercera linea con mas palabras reales.\n")


def _frontmatter(nota: str) -> dict:
    return yaml.safe_load(nota.split("---", 2)[1])


@pytest.fixture(scope="module")
def vault(tmp_path_factory):
    raiz = tmp_path_factory.mktemp("schema")
    env = dict(os.environ, VAULT_ROOT=str(raiz), PYTHONIOENCODING="utf-8")
    r = correr_tool("vault_init", env=env)
    assert r.returncode == 0, r.stdout + r.stderr
    # D8: con un único proyecto registrado, ADR y Session derivan `project`.
    (raiz / "01_Projects" / "medida").mkdir(parents=True, exist_ok=True)
    return raiz, env


def test_todo_tipo_declara_escritor_vivo_y_lo_prometido():
    assert list(reg.SCHEMA_POR_TIPO) == ["Pattern", "Requirement", "Test", "Runbook", "ADR",
                                         "Incident", "Session", "SLO", "NCR", "Risk"]
    for tipo, s in reg.SCHEMA_POR_TIPO.items():
        assert s["escritor"] in TOOLS_CATALOG, tipo
        assert s["prometido"] and s["escribe"], tipo


@pytest.mark.parametrize("tipo", [t for t, s in reg.SCHEMA_POR_TIPO.items()
                                  if s["escritor"] != "vault_write"])
def test_lo_que_escribe_un_save_es_su_dorado(tipo):
    escritor = reg.SCHEMA_POR_TIPO[tipo]["escritor"]
    dorado = json.loads((DORADOS / f"{escritor}.json").read_text(encoding="utf-8"))
    assert tuple(sorted(_frontmatter(dorado["nota"]))) == reg.SCHEMA_POR_TIPO[tipo]["escribe"]
    # FLAG-009: el `type:` escrito es el que declara el registro.
    assert _frontmatter(dorado["nota"])["type"] == reg.SCHEMA_POR_TIPO[tipo]["type"]


#: P2b (RDD-8): el ADR se apoya en otro (`depends_on`) y la Session ejecuta
#: una decisión (`decided_by`); `vault_write` las escribe desde su CLI.
@pytest.mark.parametrize("tipo, carpeta, relacion", [
    ("ADR", "03_Decisions", ("--depends_on", "adr-0001-base")),
    ("Session", "04_Sessions", ("--decided_by", "adr-0001-base")),
])
def test_lo_que_escribe_vault_write_se_mide_ejecutandolo(vault, tipo, carpeta, relacion):
    raiz, env = vault
    r = correr_tool("vault_write", "--folder", carpeta, "--title", f"Medida {tipo}",
                    "--content", CUERPO, "--tags", "medida", "--agent", "medida",
                    *relacion, env=env)
    assert r.returncode == 0, r.stdout[-600:] + r.stderr[-600:]
    ruta = json.loads(r.stdout.strip().splitlines()[-1])["path"]
    nota = (raiz / ruta).read_text(encoding="utf-8")
    assert tuple(sorted(_frontmatter(nota))) == reg.SCHEMA_POR_TIPO[tipo]["escribe"]
    assert _frontmatter(nota)["type"] == reg.SCHEMA_POR_TIPO[tipo]["type"]


def test_lo_prometido_sin_escritor_se_deriva_y_no_se_borra():
    """RDD-13 (ADR-0006): lo prometido que nadie escribe queda saldado con motivo.

    La promesa no se borra (no-derogación): `prometido` sigue igual y el saldo
    dice quién lo escribe después, qué campo lo sustituye o que no hay fuente.
    """
    sin = {t: reg.prometido_sin_escritor(t) for t in reg.SCHEMA_POR_TIPO}
    assert all(v == () for v in sin.values()), sin
    assert reg.SCHEMA_POR_TIPO["Pattern"]["prometido"][-1] == "lifecycle_state"
    assert reg.prometido_saldado("Pattern") == {"lifecycle_state": "superseded_by: pattern_state"}
    assert reg.prometido_saldado("Runbook") == {"last_run": "escrito_despues: vault_runbook_log"}
    for tipo, s in reg.SCHEMA_POR_TIPO.items():
        pendiente = set(s["prometido"]) - set(s["escribe"])
        assert pendiente == set(reg.prometido_saldado(tipo)), tipo
        for forma in reg.PROMETIDO_SALDADO.get(tipo, {}):
            assert forma in {"escrito_despues", "superseded_by", "sin_fuente", "si_se_da"}, forma
        for campo, destino in reg.PROMETIDO_SALDADO.get(tipo, {}).get("superseded_by", {}).items():
            assert destino in s["escribe"], (tipo, campo, destino)


def test_el_sdd_publica_la_tabla_derivada():
    texto = vault_sdd_init.generate_methodology(REPO_ROOT, {})
    assert "{SCHEMA_POR_TIPO}" not in texto
    assert "Fuente: `vault_registry.SCHEMA_POR_TIPO`" in texto
    for tipo, s in reg.SCHEMA_POR_TIPO.items():
        fila = [linea for linea in texto.splitlines() if linea.startswith(f"| {tipo} |")]
        assert len(fila) == 1, tipo
        assert s["escritor"] in fila[0], tipo
        for campo in reg.prometido_sin_escritor(tipo):
            assert f"`{campo}`" in fila[0].rsplit("|", 2)[-2], (tipo, campo)


#: RDD-18: el techo vive en el registro (P5); el test lo lee, no lo copia.
TECHO_DE_BRECHAS = reg.TECHO_DE_BRECHAS


def test_rdd18_cada_brecha_tiene_un_contador_que_solo_encoge():
    medidas = reg.medir_brechas()
    assert list(medidas) == [f"B{n}" for n in range(1, 14)]
    for brecha, techo in TECHO_DE_BRECHAS.items():
        assert medidas[brecha] is not None, brecha
        assert medidas[brecha] <= techo, f"{brecha} creció: {medidas[brecha]} > {techo}"
    sin_medida = {b for b, v in medidas.items() if v is None}
    assert sin_medida == set(reg.BRECHAS_SIN_MEDIDA)
    assert sin_medida.isdisjoint(TECHO_DE_BRECHAS)


def test_flag009_el_type_declarado_es_de_la_seccion_de_su_escritor():
    """La clave de `SCHEMA_POR_TIPO` no es el `type:` de la nota: `type` lo es,
    y tiene que ser uno de los que admite alguna sección del vault."""
    admitidos = {v for tipos in reg.SECTION_TYPES.values() for v in tipos}
    for tipo, s in reg.SCHEMA_POR_TIPO.items():
        assert s["type"] in admitidos, (tipo, s["type"])


def test_flag006_ningun_escritor_dorado_sale_sin_owner_ni_origin():
    """B1 y B3 sobre lo escrito: cada dorado de `tests/dorados/saves/`,
    también los de escritores fuera de `SCHEMA_POR_TIPO` (BUG-029)."""
    fms = {p.stem: _frontmatter(json.loads(p.read_text(encoding="utf-8"))["nota"])
           for p in sorted(DORADOS.glob("*.json"))}
    assert len(fms) >= 17
    assert reg.escritores_sin_identidad(fms) == {"B1": [], "B3": []}
    assert reg.escritores_sin_identidad({"x": {"title": "t"}}) == {"B1": ["x"], "B3": ["x"]}


def _escribir(raiz, env, carpeta, titulo, *extra):
    r = correr_tool("vault_write", "--folder", carpeta, "--title", titulo, "--content", CUERPO,
                    "--tags", "medida", "--agent", "medida", *extra, env=env)
    sobre = json.loads(r.stdout.strip().splitlines()[-1])
    nota = (raiz / sobre["path"]).read_text(encoding="utf-8") if sobre.get("ok") else None
    return sobre, (_frontmatter(nota) if nota else None)


def test_d8_project_explicito_se_valida_y_se_escribe(vault):
    raiz, env = vault
    sobre, fm = _escribir(raiz, env, "04_Sessions", "D8 explicita", "--project", "Medida")
    assert sobre["ok"], sobre
    assert fm["project"] == "medida"
    sobre, _ = _escribir(raiz, env, "04_Sessions", "D8 fantasma", "--project", "no-existe")
    assert not sobre["ok"] and sobre["error_code"] == "PROJECT_NOT_FOUND"


def test_d8_project_explicito_fuera_de_adr_y_session_se_rechaza(vault):
    raiz, env = vault
    sobre, _ = _escribir(raiz, env, "07_Knowledge", "D8 fuera", "--project", "medida")
    assert not sobre["ok"] and sobre["error_code"] == "INVALID_INPUT"


def test_d8_sin_proyecto_unico_no_se_deriva(tmp_path):
    env = dict(os.environ, VAULT_ROOT=str(tmp_path), PYTHONIOENCODING="utf-8")
    assert correr_tool("vault_init", env=env).returncode == 0
    for slug in ("uno", "dos"):
        (tmp_path / "01_Projects" / slug).mkdir(parents=True, exist_ok=True)
    sobre, fm = _escribir(tmp_path, env, "03_Decisions", "D8 dos proyectos")
    assert sobre["ok"], sobre
    assert "project" not in fm


def test_p2b_un_reguardado_sin_decided_by_conserva_la_relacion(vault):
    """P2b: re-guardar un incidente sin `--decided_by` no borra la relación previa."""
    raiz, env = vault
    comunes = ("--project", "medida", "--title", "Caida conservada",
               "--detected_at", "2026-12-01T10:00:00Z")
    r = correr_tool("vault_incident_save", *comunes, "--decided_by", "adr-0007-indices", env=env)
    assert r.returncode == 0, r.stdout[-600:] + r.stderr[-600:]
    r = correr_tool("vault_incident_save", *comunes, "--status", "resolved", env=env)
    assert r.returncode == 0, r.stdout[-600:] + r.stderr[-600:]
    ruta = json.loads(r.stdout.strip().splitlines()[-1])["path"]
    fm = _frontmatter((raiz / ruta).read_text(encoding="utf-8"))
    assert fm["relations"] == {"decided_by": ["[[adr-0007-indices]]"]}


def test_rdd1_created_es_alias_de_createdat_y_todo_tipo_lo_escribe(tmp_path):
    """RDD-1 / ADR-0017: el RDD dice `created`; se escribe `createdAt` y se lee el alias."""
    assert reg.ALIAS_DE_CAMPO == {"created": "createdAt"}
    for tipo, s in reg.SCHEMA_POR_TIPO.items():
        assert "createdAt" in s["escribe"] and "created" not in s["escribe"], tipo
    from vault.autoria.listar import get_note_metadata
    nota = tmp_path / "ajena.md"
    nota.write_text("---\ntitle: Ajena\ncreated: 2026-01-05\n---\n\n# Ajena\n", encoding="utf-8")
    assert str(get_note_metadata(nota)["createdAt"]) == "2026-01-05"
