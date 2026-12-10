"""P12, P13 y P14 — el onboarding lee el repo de verdad y lo declara.

Tres propuestas del mismo hallazgo: **el onboarding miraba el repo a través de
un patrón, no de su estructura, y callaba lo que no miraba.**

- **P12** — los workflows de CI se leen por estructura: `on:` da los
  disparadores y `jobs:` da los jobs. Antes se contaban las claves de dos
  espacios, así que `on:` y `jobs:` salían mezclados en la misma lista y un
  workflow con `workflow_run` o `workflow_call` no declaraba ningún
  disparador: el patrón solo conocía cinco.
- **P13** — el envelope declara `sources_not_read[]`: qué del repo no se leyó,
  de qué clase es y por qué. Un informe que calla lo que no miró parece un
  informe completo.
- **P14** — `AGENTS.md`/`CLAUDE.md` del repo son requisitos: sus reglas
  normativas llegan como notas de requisito **del dueño** (`req_id` y
  `project` válidos), no como notas huérfanas que la auditoría marca inválidas.

Los tests afirman sobre **el vault resultante**, no sobre `ok: true` (AP-44):
un `ok: true` solo dice que la tool terminó.
"""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
from apoyo import correr_python

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = REPO_ROOT / "scripts"

WORKFLOW = """name: CI
on:
  push:
    branches: [main]
  workflow_dispatch:
  workflow_call:
    inputs:
      source_sha:
        required: true
        type: string
permissions:
  contents: read
jobs:
  build:
    runs-on: ubuntu-latest
  test:
    runs-on: ubuntu-latest
"""

AGENTS = """# AGENTS

Reglas del repo para los agentes.

## Reglas

- Nunca se commitea un secreto: usa el gestor de secretos del CI.
- Always run the verification suite before pushing.
- Do not edit the generated catalog by hand.
- La documentación se escribe en español.

## Contexto

El repo es un proyecto de demostración.
"""


def _git(cwd, *args):
    subprocess.run(
        ["git", *args], cwd=cwd, check=True, capture_output=True,
        env={**os.environ, "GIT_TERMINAL_PROMPT": "0"},
    )


@pytest.fixture(scope="module")
def proyecto(tmp_path_factory):
    """Un repo de verdad, con las fuentes que el onboarding debe leer y declarar."""
    p = tmp_path_factory.mktemp("proyecto-lectura")
    (p / "src").mkdir()
    (p / "src" / "app.ts").write_text(
        "import { helper } from './util.js';\n\nexport const app = helper();\n",
        encoding="utf-8")
    (p / "src" / "util.ts").write_text("export const helper = () => 1;\n", encoding="utf-8")
    (p / "package.json").write_text(json.dumps({
        "name": "demo-lectura",
        "version": "1.0.0",
        "description": "Demo para la lectura del repo",
    }), encoding="utf-8")
    (p / "README.md").write_text(
        "# demo-lectura\n\nUn proyecto de demostración.\n\n"
        "## Features\n\n- Exporta un helper\n\n## Instalación\n\nnpm i\n",
        encoding="utf-8")
    (p / ".github" / "workflows").mkdir(parents=True)
    (p / ".github" / "workflows" / "ci.yml").write_text(WORKFLOW, encoding="utf-8")
    (p / "AGENTS.md").write_text(AGENTS, encoding="utf-8")
    (p / "SECURITY.md").write_text("# Seguridad\n\nReporta vulnerabilidades.\n",
                                   encoding="utf-8")
    (p / "CHANGELOG.md").write_text("# Changelog\n\n## 1.0.0\n\nPrimera versión.\n",
                                    encoding="utf-8")
    (p / "docs" / "development").mkdir(parents=True)
    (p / "docs" / "development" / "guia.md").write_text(
        "# Guía de desarrollo\n\nCómo se hace una cosa en este repo.\n\n"
        "## Antes de empezar\n\nHay que leer el AGENTS.md.\n\n"
        "## Pasos\n\nUno, dos y tres.\n", encoding="utf-8")
    (p / "docs" / "reference").mkdir(parents=True)
    (p / "docs" / "reference" / "contrato.md").write_text(
        "# Contrato de referencia\n\nLos límites del runtime.\n\n"
        "## Límites\n\nEl presupuesto de agentes es fijo.\n", encoding="utf-8")
    (p / "docs" / "otro.md").write_text("# Otro\n\nSin leer.\n", encoding="utf-8")
    (p / "bridge").mkdir()
    (p / "bridge" / "puente.py").write_text("def puente():\n    return 1\n", encoding="utf-8")
    (p / "licenses").mkdir()
    (p / "licenses" / "MIT.txt").write_text("MIT\n", encoding="utf-8")

    _git(p, "init", "-b", "main")
    _git(p, "config", "user.email", "t@example.com")
    _git(p, "config", "user.name", "Tester")
    _git(p, "add", "-A")
    _git(p, "commit", "-m", "feat: proyecto de lectura")
    return p


@pytest.fixture(scope="module")
def vault(tmp_path_factory, proyecto):
    """`vault_init` + `vault_onboard` sobre el repo de arriba."""
    v = tmp_path_factory.mktemp("vault-lectura")
    env = {
        **os.environ,
        "VAULT_ROOT": str(v),
        "PYTHONIOENCODING": "utf-8",
        "VAULT_TOOL_TIMEOUT": "600",
    }
    correr_python(str(SCRIPTS / "vault_init.py"), env=env, modo="bytes", timeout=600)
    import vault_subproceso

    r = vault_subproceso.ejecutar(
        [sys.executable, str(SCRIPTS / "vault_onboard.py"),
         "--project", "demo-lectura", "--path", str(proyecto)],
        env=env, capture_output=True, timeout=600,
    )
    salida = json.loads(r.stdout)
    assert salida.get("ok"), salida
    return v, salida


def _nota(vault_root: Path, *partes: str) -> str:
    return (vault_root.joinpath(*partes)).read_text(encoding="utf-8")


# ── P12 ──────────────────────────────────────────────────────────────────────


def test_los_disparadores_y_los_jobs_se_leen_por_estructura(vault):
    v, _ = vault
    texto = _nota(v, "13_Flows", "pipeline", "demo-lectura-ci.md")

    trigger = next(linea for linea in texto.splitlines() if linea.startswith("**Trigger:**"))
    assert "workflow_call" in trigger, trigger
    assert "workflow_dispatch" in trigger, trigger
    assert "push" in trigger, trigger

    jobs = texto.split("## Jobs detectados", 1)[1]
    assert "`build`" in jobs, jobs
    assert "`test`" in jobs, jobs
    # Un disparador no es un job: `on:` y `jobs:` no se mezclan.
    assert "`push`" not in jobs, jobs
    assert "`workflow_call`" not in jobs, jobs


# ── P13 ──────────────────────────────────────────────────────────────────────


def test_el_envelope_declara_las_fuentes_que_no_leyo(vault):
    _, salida = vault
    fuentes = salida.get("sources_not_read")
    assert fuentes, "el envelope no declara lo que no leyó"

    for entrada in fuentes:
        assert set(entrada) >= {"path", "kind", "files", "reason"}, entrada
        assert entrada["reason"].strip(), entrada

    caminos = {e["path"] for e in fuentes}
    assert "SECURITY.md" in caminos, caminos
    assert "CHANGELOG.md" in caminos, caminos
    assert "licenses/" in caminos, caminos
    assert "bridge/" in caminos, caminos

    seguridad = next(e for e in fuentes if e["path"] == "SECURITY.md")
    assert seguridad["files"] == ["SECURITY.md"], seguridad


# ── P14 ──────────────────────────────────────────────────────────────────────


def test_las_reglas_del_agents_llegan_como_requisitos_validos(vault):
    v, _ = vault
    import vault_io

    censo = vault_io.leer_requisitos_de_dominio(v)
    assert censo["invalidas"] == [], censo["invalidas"]
    assert censo["requirements"], censo

    tipos = {str(r.get("req_type")) for r in censo["requirements"].values()}
    assert "constraint" in tipos, tipos

    # La cita dice de dónde sale la regla: una norma sin fuente es una
    # opinión con formato de norma.
    citas = []
    for datos in censo["requirements"].values():
        texto = (v / datos["relPath"]).read_text(encoding="utf-8")
        citas.append(texto)
    assert any("AGENTS.md" in t for t in citas), "ningún requisito cita su fuente"


def test_leer_las_reglas_saca_el_agents_de_las_fuentes_no_leidas(vault):
    _, salida = vault
    caminos = {e["path"] for e in salida.get("sources_not_read", [])}
    assert "AGENTS.md" not in caminos, caminos


# ── P15 ──────────────────────────────────────────────────────────────────────


def test_los_docs_del_repo_llegan_como_conocimiento_con_su_fuente(vault):
    v, _ = vault
    import yaml

    encontradas = {}
    for nota in (v / "07_Knowledge").rglob("*.md"):
        if nota.name == "index.md":
            continue  # el índice cita las notas; no es una nota de conocimiento
        texto = nota.read_text(encoding="utf-8")
        for origen in ("docs/development/guia.md", "docs/reference/contrato.md"):
            if origen in texto:
                encontradas[origen] = (nota, texto)
    assert set(encontradas) == {"docs/development/guia.md", "docs/reference/contrato.md"}, \
        set(encontradas)

    for origen, (nota, texto) in encontradas.items():
        assert "## Fuentes" in texto, nota
        assert "## Contexto" in texto, nota
        assert "## Detalle" in texto, nota
        datos = yaml.safe_load(texto.split("---", 2)[1]) or {}
        assert datos.get("project") == "demo-lectura", datos


def test_lo_que_no_se_onboardea_sigue_declarado_como_no_leido(vault):
    _, salida = vault
    docs = next(e for e in salida["sources_not_read"] if e["path"] == "docs/")
    # `docs/development` y `docs/reference` sí se leyeron; el resto, no.
    assert docs["files"] == ["docs/otro.md"], docs


# ── P16 ──────────────────────────────────────────────────────────────────────


def test_las_notas_del_repo_declaran_su_fuente_y_alcanzan_el_nivel_3(vault):
    """El nivel 3 es lead + `## Contexto`/`## Detalle` + `## Fuentes`.

    `profundidad_de_nota` es el criterio del núcleo (AP-79): una nota que
    afirma sin decir de dónde no está escalonada, por muy bien escrita que
    esté.
    """
    v, _ = vault
    from vault.kernel.contenido import profundidad_de_nota

    niveles = []
    for nota in (v / "07_Knowledge").rglob("*.md"):
        if nota.name == "index.md":
            continue
        texto = nota.read_text(encoding="utf-8")
        if "## Fuentes" not in texto:
            continue
        # El criterio mide el CUERPO: el frontmatter no es prosa (AP-79).
        cuerpo = texto.split("---", 2)[2] if texto.startswith("---") else texto
        niveles.append((nota, profundidad_de_nota(cuerpo)["nivel"]))
    assert niveles, "no hay notas con `## Fuentes`"
    assert max(n for _, n in niveles) == 3, niveles


def test_el_requisito_tambien_declara_su_fuente(vault):
    """La capa es la del estándar: `## Fuentes`, en plural."""
    v, _ = vault
    import vault_io

    censo = vault_io.leer_requisitos_de_dominio(v)
    assert censo["requirements"], censo
    for datos in censo["requirements"].values():
        texto = (v / datos["relPath"]).read_text(encoding="utf-8")
        assert "## Fuentes" in texto, datos["relPath"]


# ── P3 ──────────────────────────────────────────────────────────────────────


def test_las_relaciones_del_repo_llegan_al_indice_de_codigo(vault):
    """Los módulos y los imports reales se registran en el índice de código.

    Sin esto, las notas de módulo son islas: el mapa de código no tiene
    nodos y el grafo no tiene aristas entre los módulos que el vault dice
    conocer.
    """
    v, _ = vault
    indice = v / "11_Code" / ".code-index.json"
    assert indice.is_file(), "el índice de código no se escribió"
    datos = json.loads(indice.read_text(encoding="utf-8"))

    assert datos["modules"], datos
    assert datos["relations"], datos

    pares = {(r["from"], r["to"], r["type"]) for r in datos["relations"]}
    assert ("src/app.ts", "src/util.ts", "imports") in pares, pares
    # La relación sale del fichero real, no de una regla sobre el nombre.
    modulos = {m["filePath"] for m in datos["modules"]}
    assert {"src/app.ts", "src/util.ts"} <= modulos, modulos


def test_el_proyecto_declara_sus_modulos_en_el_registro_de_entidades(vault):
    v, _ = vault
    registro = v / "06_Diagrams" / "entity" / "demo-lectura-relations.json"
    assert registro.is_file(), "el registro de entidades no se escribió"
    datos = json.loads(registro.read_text(encoding="utf-8"))
    owns = [r for r in datos["relations"] if r.get("relationType") == "owns"]
    assert owns, datos
    assert {r["fromEntity"] for r in owns} == {"demo-lectura-overview"}, owns
