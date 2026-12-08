"""`vault_onboard --esqueleto` (Fase 3 del plan de redaccion).

El gate AP-45 deja secciones enteras sin notas cuando el proyecto es pobre y
el onboard "no genera nada". El esqueleto es la salida opt-in: una nota stub
por seccion vacia que declara para que existe (registro), lo que el escaneo
si sabe, quien la puebla (`tool_hint`) y el plazo (`expand_by`).

**Criterio del consumidor (AP-44):** se afirma sobre el vault resultante -
cada seccion acaba con contenido del proyecto (builder o esqueleto), el
andamio de init (index.md, primers) no cuenta como contenido, y sin el flag
no aparece ningun esqueleto.
"""

import json
import os
import sys
from pathlib import Path

import pytest

import vault_subproceso  # noqa: E402
from vault_registry import ORDERED_SECTIONS  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = REPO_ROOT / "scripts"

SECCIONES_ANDAMIO = {"99_Index", "14_Requirements"}  # dueno estricto, sin esqueleto


def _py(path: Path, lineas: int = 6) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(f"x{i} = {i}\n" for i in range(lineas)), encoding="utf-8")


def _con_contenido(vault: Path, folder: str) -> bool:
    """Contenido del proyecto: nota .md que no sea index.md ni primer."""
    d = vault / folder
    if not d.is_dir():
        return False
    return any(
        p.name.lower() != "index.md" and not (len(p.stem) > 5 and p.stem.startswith("00-"))
        for p in d.rglob("*.md")
    )


@pytest.fixture(scope="module")
def proyecto(tmp_path_factory):
    p = tmp_path_factory.mktemp("esq-proj")
    _py(p / "main.py")
    _py(p / "src" / "util.py", 40)
    (p / "README.md").write_text(
        "# demo-esq\n\nProyecto de prueba del esqueleto.\n\n## Uso\n\npython main.py\n",
        encoding="utf-8",
    )
    return p


def _init(vault: Path) -> None:
    env = {
        **os.environ,
        "VAULT_ROOT": str(vault),
        "PYTHONIOENCODING": "utf-8",
        "VAULT_TOOL_TIMEOUT": "600",
    }
    vault.mkdir(parents=True, exist_ok=True)
    r = vault_subproceso.ejecutar(
        [sys.executable, str(SCRIPTS / "vault_init.py")],
        env=env, capture_output=True, timeout=600,
    )
    assert json.loads(r.stdout).get("ok"), r.stdout[-400:]


def _onboard(vault: Path, proyecto: Path, *extra: str) -> dict:
    env = {
        **os.environ,
        "VAULT_ROOT": str(vault),
        "PYTHONIOENCODING": "utf-8",
        "VAULT_TOOL_TIMEOUT": "600",
    }
    r = vault_subproceso.ejecutar(
        [sys.executable, str(SCRIPTS / "vault_onboard.py"),
         "--project", "demo-esq", "--path", str(proyecto),
         "--no-git", *extra],
        env=env, capture_output=True, timeout=600,
    )
    salida = json.loads(r.stdout)
    assert salida.get("ok"), salida
    return salida


def _init_y_onboard(vault: Path, proyecto: Path, *extra: str) -> dict:
    _init(vault)
    return _onboard(vault, proyecto, *extra)


@pytest.fixture(scope="module")
def vault_esq(tmp_path_factory, proyecto):
    v = tmp_path_factory.mktemp("vault-esq")
    salida = _init_y_onboard(v, proyecto, "--esqueleto")
    return v, salida


@pytest.fixture(scope="module")
def vault_std(tmp_path_factory, proyecto):
    v = tmp_path_factory.mktemp("vault-std")
    salida = _init_y_onboard(v, proyecto)
    return v, salida


def test_toda_seccion_queda_con_contenido_del_proyecto(vault_esq):
    vault, salida = vault_esq
    for folder in ORDERED_SECTIONS:
        if folder in SECCIONES_ANDAMIO:
            continue
        assert _con_contenido(vault, folder), (
            f"{folder} quedo sin contenido: ni builder ni esqueleto"
        )


def test_99_index_se_declara_a_su_dueno_y_no_recibe_esqueleto(vault_esq):
    vault, salida = vault_esq
    esq = salida["created"]["esqueleto"]
    assert "99_Index" in esq["pendientes_por_dueno"]
    assert "vault_reindex" in esq["pendientes_por_dueno"]["99_Index"]
    assert not (vault / "99_Index" / "demo-esq-esqueleto.md").exists()


def test_14_requirements_no_recibe_esqueleto_por_su_censo_estricto(vault_esq):
    """El placeholder sin contrato rompia el censo de requisitos (INDEX_STALE).

    Hallado en la prueba real contra morluto/rea: el esqueleto aterrizaba en
    14_Requirements y vault_requirement_save dejaba de funcionar en un vault
    recien creado. Ahora la seccion va a pendientes_por_dueno y el esqueleto
    no aterriza.
    """
    vault, salida = vault_esq
    esq = salida["created"]["esqueleto"]
    assert "14_Requirements" in esq["pendientes_por_dueno"]
    assert "vault_requirement_save" in esq["pendientes_por_dueno"]["14_Requirements"]
    assert not (vault / "14_Requirements" / "demo-esq-esqueleto.md").exists()


def test_las_secciones_dirigidas_por_eventos_reciben_esqueleto(vault_esq):
    vault, salida = vault_esq
    escritas = set(salida["created"]["esqueleto"]["escritas"])
    for folder in ("10_Migrated", "12_Bibliography", "18_Bugs", "19_Audits",
                   "20_Quarantine", "21_QA"):
        assert f"{folder}/demo-esq-esqueleto.md" in escritas, folder


def test_la_nota_esqueleto_declara_su_estado(vault_esq):
    vault, _ = vault_esq
    texto = (vault / "18_Bugs" / "demo-esq-esqueleto.md").read_text(encoding="utf-8")
    assert "status: stub" in texto
    assert "document_shape: esquema" in texto
    assert "esqueleto: pendiente_de_enriquecer" in texto
    assert "expand_by:" in texto
    assert "confidence: media" in texto
    assert "owner:" in texto
    for fragmento in (
        "Defectos con ciclo de vida propio",          # descripcion del registro
        "vault_bug_save",                             # herramienta duena
        "demo-esq",                                   # proyecto real
        "[[demo-esq-overview]]",                      # enlace al overview
        "Lenguaje detectado: python",                 # hecho del escaneo
    ):
        assert fragmento in texto, fragmento


def test_el_titulo_lleva_el_codigo_de_seccion_para_ap17(vault_esq):
    """Dos esqueletos del mismo proyecto no son sombra canónica (AP-17).

    El título anterior («demo-esq - Esqueleto de Bugs») no distinguía la
    sección: `_separar_sufijo_seccion` solo reconoce el sufijo `NN_Nombre`.
    Con el código al final, «18_Bugs» y «21_QA» sí se distinguen.
    """
    import vault_audit

    vault, _ = vault_esq
    for folder in ("18_Bugs", "21_QA"):
        texto = (vault / folder / "demo-esq-esqueleto.md").read_text(encoding="utf-8")
        assert f"title: demo-esq - Esqueleto - {folder}" in texto, folder
    assert vault_audit._distintos_por_convencion(
        "demo-esq - Esqueleto - 18_Bugs",
        "demo-esq - Esqueleto - 21_QA",
    ) is not None


def test_sin_el_flag_no_hay_esqueletos(vault_std):
    vault, salida = vault_std
    assert "esqueleto" not in salida.get("created", {})
    restos = [p for p in vault.rglob("*-esqueleto.md")]
    assert restos == [], restos


def test_dry_run_planifica_sin_escribir(tmp_path_factory, proyecto):
    v = tmp_path_factory.mktemp("vault-dry")
    salida = _init_y_onboard(v, proyecto, "--esqueleto", "--dry-run")
    esq = salida["created"]["esqueleto"]
    assert esq["escritas"], "el dry-run debe publicar lo que tocara"
    assert not list(v.rglob("*-esqueleto.md")), "el dry-run no escribe"


def test_segunda_corrida_no_reescribe_ni_duplica(vault_esq, proyecto):
    vault, _ = vault_esq
    nota = vault / "18_Bugs" / "demo-esq-esqueleto.md"
    antes = nota.read_text(encoding="utf-8")
    env = {
        **os.environ,
        "VAULT_ROOT": str(vault),
        "PYTHONIOENCODING": "utf-8",
        "VAULT_TOOL_TIMEOUT": "600",
    }
    r = vault_subproceso.ejecutar(
        [sys.executable, str(SCRIPTS / "vault_onboard.py"),
         "--project", "demo-esq", "--path", str(proyecto),
         "--no-git", "--esqueleto"],
        env=env, capture_output=True, timeout=600,
    )
    salida = json.loads(r.stdout)
    assert salida.get("ok"), salida
    assert nota.read_text(encoding="utf-8") == antes
    duplicados = [p for p in (vault / "18_Bugs").glob("*esqueleto*")]
    assert duplicados == [nota]


def test_una_seccion_propia_tambien_recibe_esqueleto(tmp_path_factory, proyecto):
    """AP-57: el esqueleto cubre las secciones de ESTE vault, no la lista fija.

    Un vault con secciones propias (CN-02) deja sus carpetas fuera del
    recorrido si el onboard pregunta por `ORDERED_SECTIONS`; con
    `secciones_activas_del_vault(raiz)` la propia recibe esqueleto y su
    descripcion sale de lo que el vault declaro, no de un fallback.
    """
    import vault_section

    v = tmp_path_factory.mktemp("vault-propia")
    _init(v)
    alta = vault_section.anadir(
        "22_Notas", "guia",
        description="Notas de trabajo que no encajan en el estandar",
        raiz=v,
    )
    assert alta.get("ok", True), alta
    salida = _onboard(v, proyecto, "--esqueleto")
    esq = salida["created"]["esqueleto"]
    assert "22_Notas/demo-esq-esqueleto.md" in esq["escritas"], esq["escritas"]
    texto = (v / "22_Notas" / "demo-esq-esqueleto.md").read_text(encoding="utf-8")
    assert "Notas de trabajo que no encajan en el estandar" in texto
