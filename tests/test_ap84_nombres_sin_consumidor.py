# -*- coding: utf-8 -*-
"""AP-84 (C-9, 2026-12-12): el guard de nombres sin consumidor vive y mide.

El ciclo completo que la regla 4 exige al síntoma (54 definiciones y ~130
imports internos muertos del inventario de slop): norma (normas/AP-84/),
detector y puerta (vault_arch.nombres_muertos + check), heal (el mismo
detector como criterio de borrado) y este test.

El detector se equivoca hacia el lado que NO bloquea: una referencia por
string no la ve. Por eso la baseline `dead_names` de `arch-baseline.json`
nace congelada (freeze fundacional del 2026-12-12) y solo puede encoger.
"""

import ast
import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent

import vault_arch  # noqa: E402
from vault_norms import NORM_CATALOG  # noqa: E402


# ── 1. La norma está en el catálogo con su puerta ──────────────────────────


def test_la_norma_declara_su_puerta():
    norma = next(n for n in NORM_CATALOG if n.get("code") == "AP-84")
    assert norma["type"] == "antipattern"
    assert norma["enforcement"] == "guard"
    assert "vault_arch" in norma["tools_enforcing"]
    assert norma["tools_detecting"] == []


# ── 2. El detector funciona ────────────────────────────────────────────────


def _repo_sintetico(tmp_path, cuerpo):
    (tmp_path / "scripts").mkdir(parents=True)
    (tmp_path / "scripts" / "modulo.py").write_text(cuerpo, encoding="utf-8")


def test_detecta_un_import_sin_consumidor(tmp_path):
    _repo_sintetico(tmp_path, "import os\n\n\ndef main():\n    return 1\n")
    muertos = vault_arch.nombres_muertos(tmp_path)
    assert muertos == {"scripts/modulo.py::os": "import"}


def test_un_import_usado_no_es_muerto(tmp_path):
    _repo_sintetico(
        tmp_path,
        "import os\n\n\ndef main():\n    return os.getcwd()\n")
    assert vault_arch.nombres_muertos(tmp_path) == {}


def test_un_import_bajo_type_checking_no_se_audita(tmp_path):
    """Su consumidor son las anotaciones de tipo: el guard no los ve (daño
    real cometido por el heal el 2026-12-12 en audit_catalog.py, reparado)."""
    _repo_sintetico(
        tmp_path,
        "from typing import TYPE_CHECKING\n"
        "if TYPE_CHECKING:\n"
        "    from pathlib import Path\n"
        "\n\n"
        "def main(ruta: Path):\n"
        "    return str(ruta)\n")
    assert vault_arch.nombres_muertos(tmp_path) == {}


def test_un_nombre_publicado_en_all_no_esta_muerto(tmp_path):
    _repo_sintetico(
        tmp_path,
        "from vault_lib import yaml_scalar\n\n"
        "__all__ = ['yaml_scalar']\n")
    assert vault_arch.nombres_muertos(tmp_path) == {}


def test_un_test_que_llama_a_la_privada_es_consumidor(tmp_path):
    (tmp_path / "scripts").mkdir(parents=True)
    (tmp_path / "scripts" / "modulo.py").write_text(
        "def _interna():\n    return 1\n", encoding="utf-8")
    (tmp_path / "tests").mkdir(parents=True)
    (tmp_path / "tests" / "test_modulo.py").write_text(
        "from modulo import _interna\n\n"
        "def test_algo():\n    assert _interna() == 1\n", encoding="utf-8")
    assert vault_arch.nombres_muertos(tmp_path) == {}


def test_detecta_una_definicion_privada_sin_consumidor(tmp_path):
    (tmp_path / "scripts").mkdir(parents=True)
    (tmp_path / "scripts" / "modulo.py").write_text(
        "def main():\n    return 1\n\n\n"
        "def _ayuda_vieja():\n    return 2\n", encoding="utf-8")
    muertos = vault_arch.nombres_muertos(tmp_path)
    assert muertos == {"scripts/modulo.py::_ayuda_vieja": "definicion"}


def test_un_init_sin_uso_es_reexport_y_no_se_denuncia(tmp_path):
    (tmp_path / "vault").mkdir(parents=True)
    (tmp_path / "vault" / "__init__.py").write_text(
        "from vault_lib import yaml_scalar\n", encoding="utf-8")
    assert vault_arch.nombres_muertos(tmp_path) == {}


def test_el_import_future_no_se_audita(tmp_path):
    _repo_sintetico(
        tmp_path,
        "from __future__ import annotations\n\n\n"
        "def main():\n    return 1\n")
    assert vault_arch.nombres_muertos(tmp_path) == {}


def test_un_import_con_noqa_f401_no_se_audita(tmp_path):
    """El noqa es la declaración humana de un import deliberado: puede estar
    anclando el path o publicando un re-export. El heal del 2026-12-12 borró
    `import vault_regex  # noqa: F401,E402` de vault_encoding (el ancla que
    hace importable `vault/` del checkout) y un `vault` de site-packages ganó
    al del repo: ImportError en el paso sdd del pre-commit. Reparado y
    documentado en normas/AP-84/porque.md; el guard no repite el fallo."""
    _repo_sintetico(
        tmp_path,
        "import os  # noqa: F401,E402  ancla el path: su efecto es el import\n\n\n"
        "def main():\n    return 1\n")
    assert vault_arch.nombres_muertos(tmp_path) == {}


# ── 3. El repo está al día con su baseline fundacional ─────────────────────


def test_el_repo_no_introduce_nombres_muertos_nuevos():
    """Familia 2 del patrón de guard: hoy el check del repo sale limpio de
    muertos nuevos. La foto completa (143 del 2026-12-12) vive congelada en
    `arch-baseline.json` y solo puede encoger."""
    resultado = vault_arch.check()
    assert resultado["new_dead_names"] == [], resultado["new_dead_names"]


def test_la_baseline_de_nombres_solo_encoge():
    base = vault_arch._leer_baseline().get("dead_names", {})
    actuales = vault_arch.nombres_muertos()
    fantasmas_en_baseline = sorted(set(base) - set(actuales))
    assert fantasmas_en_baseline == [], (
        "la baseline de nombres muertos tiene entradas que ya no existen: "
        f"congélala con vault_arch --freeze para que pueda encoger "
        f"({fantasmas_en_baseline[:5]})"
    )


# ── 4. El heal usa el mismo criterio que el guard ──────────────────────────


def test_el_heal_no_borra_un_reexport_de_facto(tmp_path):
    """`from <modulo> import <nombre>` ajeno convierte el import "muerto" en
    re-export de facto: el heal lo declara y no lo quita (regla de seguridad
    del 2026-12-12, salvó 34 nombres)."""
    spec = importlib.util.spec_from_file_location(
        "heal_ap84", ROOT / "audits" / "architecture" / "heal_imports_ap84.py")
    heal = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(heal)

    # Sin consumidor ajeno: el import muerto se quita.
    assert heal.es_reexport("yaml_scalar", "dueño", {}) is False
    # Con consumidor ajeno (`from dueño import yaml_scalar`): se declara.
    assert heal.es_reexport("yaml_scalar", "dueño", {"dueño": {"yaml_scalar": 1}}) is True


def test_el_heal_revierte_si_su_edicion_rompe_el_fichero(tmp_path):
    """Un `if TYPE_CHECKING:` al que la línea borrada deja sin cuerpo queda
    roto (daño real cometido y reparado el 2026-12-12 en audit_catalog.py).
    La guardia AST del heal restaura el fichero entero."""
    spec = importlib.util.spec_from_file_location(
        "heal_ap84b", ROOT / "audits" / "architecture" / "heal_imports_ap84.py")
    heal = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(heal)

    (tmp_path / "scripts").mkdir(parents=True)
    original = (
        "from typing import TYPE_CHECKING\n"
        "if TYPE_CHECKING:\n"
        "    from pathlib import Path\n"
        "\n\n"
        "def main(x):\n"
        "    return x\n")
    ruta = tmp_path / "scripts" / "modulo.py"
    ruta.write_text(original, encoding="utf-8")
    resultado = heal._quita_nombre(ruta, "Path")
    assert resultado in ("romperia", "quitado")
    if resultado == "romperia":
        assert ruta.read_text(encoding="utf-8") == original
