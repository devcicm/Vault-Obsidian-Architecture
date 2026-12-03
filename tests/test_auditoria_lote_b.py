"""Lote B de la auditoría del 2026-12-03: correctitud en el kernel.

MP-1  la trazabilidad leía mal el frontmatter con BOM; `vault_clones` eximía
      respaldos cuya rama `except ImportError` no podía ejecutarse.
MP-4  un solo lector de JSON tolerante, y CN-05 también mira métodos.
MP-6  el reanclaje de AP-49 no alcanzaba a `vault.kernel.raiz` sin su alias, y
      un módulo con alias se reanclaba dos veces.
"""

import ast
import json
import sys
from pathlib import Path

import pytest

import vault_clones
from vault.kernel import raiz as vault_raiz
from vault.kernel.escritura import leer_json_dict
from vault.kernel.trazabilidad_codigo import _parse_frontmatter_and_body


# ── MP-1 ─────────────────────────────────────────────────────────────────────

def test_trazabilidad_lee_el_frontmatter_de_una_nota_con_bom():
    texto = "﻿---\nreq_id: REQ-001\ntitle: Algo\n---\n# Algo\n\ncuerpo\n"

    fm, cuerpo = _parse_frontmatter_and_body(texto)

    assert fm.get("req_id") == "REQ-001"
    assert cuerpo.lstrip().startswith("# Algo")


def test_trazabilidad_sin_frontmatter_devuelve_el_texto():
    fm, cuerpo = _parse_frontmatter_and_body("# Sin bloque\n")
    assert fm == {} and cuerpo == "# Sin bloque\n"


def _respaldos(fuente: str):
    return vault_clones._respaldo(ast.parse(fuente))


def test_respaldo_inalcanzable_no_se_exime():
    """El paquete ya se importa sin condición: el `except` no puede correr."""
    fuente = (
        "from vault.kernel import otra\n"
        "try:\n"
        "    from vault.kernel.normalizacion import slugify\n"
        "except ImportError:\n"
        "    def slugify(t):\n"
        "        return t\n"
    )
    assert "slugify" not in _respaldos(fuente)


def test_respaldo_alcanzable_sigue_exento():
    fuente = (
        "try:\n"
        "    from vault.kernel.normalizacion import slugify\n"
        "except ImportError:\n"
        "    def slugify(t):\n"
        "        return t\n"
    )
    assert "slugify" in _respaldos(fuente)


# ── MP-4 ─────────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("contenido,esperado", [
    (None, {}),
    ("{roto", {}),
    ("[1, 2]", {}),
    ('{"a": 1}', {"a": 1}),
])
def test_leer_json_dict(tmp_path, contenido, esperado):
    ruta = tmp_path / "x.json"
    if contenido is not None:
        ruta.write_text(contenido, encoding="utf-8")
    assert leer_json_dict(ruta) == esperado


def test_leer_json_dict_sobre_un_directorio(tmp_path):
    assert leer_json_dict(tmp_path) == {}


def _arbol(tmp_path: Path, ficheros: dict) -> Path:
    for rel, texto in ficheros.items():
        p = tmp_path / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(texto, encoding="utf-8")
    return tmp_path


_METODO = (
    "class {c}:\n"
    "    def leer(self, ruta):\n"
    "        datos = abrir(ruta)\n"
    "        return datos if datos else {{}}\n"
)
_DELEGA = (
    "class {c}:\n"
    "    def grafo(self):\n"
    "        \"\"\"Pregunta al dueño.\"\"\"\n"
    "        from dueno import Repo\n"
    "\n"
    "        return Repo(self).grafo\n"
)


def test_clones_ve_metodos_copiados_entre_modulos(tmp_path):
    raiz = _arbol(tmp_path, {
        "scripts/a.py": _METODO.format(c="A"),
        "scripts/b.py": _METODO.format(c="B"),
    })
    r = vault_clones.medir(raiz)
    assert [g["sitios"] for g in r["grupos"]] == [["scripts/a.py::A.leer", "scripts/b.py::B.leer"]]


def test_clones_no_cuenta_la_delegacion_al_dueno(tmp_path):
    raiz = _arbol(tmp_path, {
        "scripts/a.py": _DELEGA.format(c="A"),
        "scripts/b.py": _DELEGA.format(c="B"),
    })
    assert vault_clones.medir(raiz)["grupos"] == []


def test_los_repositorios_delegan_en_el_lector_del_kernel(tmp_path):
    from vault.consulta.repositorio import RepositorioConsulta
    from vault.kernel import construir

    (tmp_path / "00_System").mkdir()
    ruta = tmp_path / "x.json"
    ruta.write_text(json.dumps({"k": 1}), encoding="utf-8")
    repo = RepositorioConsulta(construir(tmp_path))

    assert repo.leer_json(ruta) == {"k": 1}
    assert repo.leer_json(tmp_path / "falta.json") == {}


# ── MP-6 ─────────────────────────────────────────────────────────────────────

@pytest.fixture
def _raiz_restaurada():
    yield
    vault_raiz.reset_vault_root()


def test_reanclaje_alcanza_al_dueno_sin_su_alias(tmp_path, monkeypatch, _raiz_restaurada):
    monkeypatch.delitem(sys.modules, "vault_raiz", raising=False)
    nueva = tmp_path / "nuevo"
    nueva.mkdir()

    vault_raiz.set_vault_root(nueva)

    assert vault_raiz.VAULT_ROOT == nueva.resolve()
    assert "vault.kernel.raiz.VAULT_ROOT" in vault_raiz.rebound_constants()


def test_reanclaje_no_toca_rutas_del_repo_en_el_paquete(tmp_path, monkeypatch, _raiz_restaurada):
    """Raíz anterior = repo (`repo_root_fallback`): `REPO_ROOT` no se va al vault."""
    import types

    anterior = tmp_path / "repo"
    falso = types.ModuleType("vault._falso_lote_b")
    falso.REPO_ROOT = anterior
    falso.VAULT_ROOT = anterior
    monkeypatch.setitem(sys.modules, "vault._falso_lote_b", falso)

    tocados = vault_raiz._reanclar_constantes(anterior, tmp_path / "otro")

    assert falso.REPO_ROOT == anterior
    assert falso.VAULT_ROOT == tmp_path / "otro"
    assert "vault._falso_lote_b.REPO_ROOT" not in tocados


def test_reanclaje_no_reancla_dos_veces_un_modulo_con_alias(tmp_path, monkeypatch):
    """Raíz nueva dentro de la anterior: un segundo pase anidaba la ruta."""
    import types

    anterior = tmp_path / "repo"
    nueva = anterior / "vault-sandbox"
    mod = types.ModuleType("vault_falso_lote_b")
    mod.INDICE = anterior / "99_Index" / "x.json"
    monkeypatch.setitem(sys.modules, "vault_falso_lote_b", mod)
    monkeypatch.setitem(sys.modules, "vault_falso_lote_b_alias", mod)

    vault_raiz._reanclar_constantes(anterior, nueva)

    assert mod.INDICE == nueva / "99_Index" / "x.json"


def test_reanclaje_no_mueve_el_directorio_de_codigo_del_modulo(tmp_path, monkeypatch):
    """Raíz anterior = el repo: `scripts/` es código, no vault (CI del PR #8)."""
    import types

    anterior = tmp_path / "repo"
    codigo = anterior / "scripts"
    codigo.mkdir(parents=True)
    mod = types.ModuleType("vault_falso_codigo")
    mod.__file__ = str(codigo / "vault_falso_codigo.py")
    mod.DIRECTORIO = codigo
    mod.DATOS = anterior / "00_System" / "x.json"
    monkeypatch.setitem(sys.modules, "vault_falso_codigo", mod)

    vault_raiz._reanclar_constantes(anterior, tmp_path / "otro")

    assert mod.DIRECTORIO == codigo
    assert mod.DATOS == tmp_path / "otro" / "00_System" / "x.json"
