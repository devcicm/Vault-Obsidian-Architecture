# -*- coding: utf-8 -*-
"""G-5/C-6 (2026-12-12): `assert_folder_owner` vive y el registro dice la verdad.

Dos defectos medidos el 2026-12-12 y saldados aquí:

1. `assert_folder_owner` (vault/kernel/registry.py) no se invocaba NUNCA:
   código muerto que prometía detectar colisiones de escritura entre tools
   y no las detectaba. Hoy lo invocan `vault_runbook_save` (por categoría),
   `vault_release_save`, `vault_onboard` (en su `_write` genérico),
   `vault_migrate_docs` (en el destino real de distribución) y las cinco
   `*_save` con constante `FOLDER` — en import time, como prescribe su
   docstring. El test 3 impide que vuelva a quedar muerto.

2. Subcarpetas escritas por tools sin entrada en `SUBFOLDERS`: las 7
   categorías de runbook del manifiesto, `02_Observability/issues`,
   `15_Tests/qa` y las tres de `10_Migrated/`. Hoy el registro las declara
   con su dueño real — o con `owner: None` cuando son compartidas, y la
   description nombra a los dos escritores. La colisión REAL que el registro
   tenía (`08_Runbooks/deploy` reclamada por `vault_release_save` mientras
   `vault_runbook_save --category deploy` también escribe ahí) se saldó
   declarando la carpeta compartida, no mintiendo por una de las dos.
"""

import ast
import re
from pathlib import Path

import pytest
import vault_grafo_import
from vault.kernel.registry import (
    SUBFOLDERS,
    assert_folder_owner,
    check_folder_collisions,
    folder_owner,
)

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"

#: La carpeta exclusiva de otro tool: el caso que el guard existe para.
CARPETA_AJENA = "02_Observability/errors"
DUEÑO_AJENO = "vault_log_error"


# ── 1. El guard funciona ────────────────────────────────────────────────────


def test_lanza_ante_el_dueno_ajeno():
    with pytest.raises(ValueError, match=DUEÑO_AJENO):
        assert_folder_owner("vault_runbook_save", CARPETA_AJENA)


def test_no_lanza_para_el_propio_dueno():
    assert_folder_owner(DUEÑO_AJENO, CARPETA_AJENA)


def test_no_lanza_para_una_carpeta_compartida():
    # `08_Runbooks/deploy` tiene dos escritores reales: el registro la declara
    # con owner None y el guard no puede reclamar exclusividad para nadie.
    assert folder_owner("08_Runbooks/deploy") is None
    assert_folder_owner("vault_release_save", "08_Runbooks/deploy")
    assert_folder_owner("vault_runbook_save", "08_Runbooks/deploy")


def test_no_lanza_para_una_carpeta_sin_registro():
    assert folder_owner("08_Runbooks/no-existe") is None
    assert_folder_owner("vault_runbook_save", "08_Runbooks/no-existe")


def test_el_registro_no_tiene_colisiones_internas():
    assert check_folder_collisions() == []


# ── 2. El registro dice la verdad sobre lo que las tools escriben ──────────


def _categorias_de_runbook_save():
    # La ruta del script se pide a su dueño (AP-44, deuda #12): seguir al
    # alias, no leer por ruta directa.
    texto = vault_grafo_import.fuente_de("vault_runbook_save").read_text(encoding="utf-8")
    m = re.search(r"CATEGORIES\s*=\s*\[(.*?)\]", texto, re.S)
    assert m, "vault_runbook_save ya no declara CATEGORIES"
    return re.findall(r"[\"']([\w-]+)[\"']", m.group(1))


def test_toda_categoria_de_runbook_esta_en_el_registro():
    """El script y el registro no divergen: la carpeta que cada categoría
    escribe tiene entrada en `SUBFOLDERS`, con el dueño exclusivo o con
    `owner: None` si es compartida."""
    for categoria in _categorias_de_runbook_save():
        ruta = f"08_Runbooks/{categoria}"
        assert ruta in SUBFOLDERS, (
            f"{ruta} la escribe vault_runbook_save y el registro no la declara"
        )


def test_las_subcarpetas_del_onboarding_estan_en_el_registro():
    for ruta in ("02_Observability/issues", "15_Tests/qa"):
        assert ruta in SUBFOLDERS, (
            f"{ruta} la escribe vault_onboard y el registro no la declara"
        )
        assert SUBFOLDERS[ruta]["owner"] == "vault_onboard"


def test_las_subcarpetas_de_la_migracion_estan_en_el_registro():
    for ruta in ("10_Migrated/direct", "10_Migrated/indirect", "10_Migrated/excluded"):
        assert ruta in SUBFOLDERS, (
            f"{ruta} la escribe vault_migrate_docs y el registro no la declara"
        )
        assert SUBFOLDERS[ruta]["owner"] == "vault_migrate_docs"


def test_lo_que_el_registro_reclama_en_exclusiva_lo_escribe_su_dueno():
    """Las subcarpetas de runbook con owner exclusivo solo las escribe
    `vault_runbook_save`; si el manifiesto añade un segundo escritor real,
    la carpeta pasa a compartida (owner None) y este test lo pide."""
    for categoria in _categorias_de_runbook_save():
        dueño = folder_owner(f"08_Runbooks/{categoria}")
        assert dueño in (None, "vault_runbook_save"), (
            f"08_Runbooks/{categoria} la escribe vault_runbook_save y el "
            f"registro la reclama {dueño!r}: o es compartida (owner None con "
            "los dos escritores en la description) o la exclusividad es falsa"
        )


# ── 3. El guard no vuelve a quedar muerto ──────────────────────────────────

#: Los módulos que invocan el guard y el argumento de tool que les exige el
#: registro. Un módulo nuevo que escriba subcarpetas entra aquí con su línea;
#: quitar la llamada de uno de estos hace fallar el test.
MODULOS_QUE_INVOCAN = {
    "vault_runbook_save": "vault_runbook_save",
    "vault_release_save": "vault_release_save",
    "vault_onboard": "vault_onboard",
    "vault_migrate_docs": "vault_migrate_docs",
    "vault_incident_save": "vault_incident_save",
    "vault_ncr_save": "vault_ncr_save",
    "vault_privacy_save": "vault_privacy_save",
    "vault_risk_save": "vault_risk_save",
    "vault_slo_save": "vault_slo_save",
}


def _llama_al_guard(ruta: Path) -> bool:
    tree = ast.parse(ruta.read_text(encoding="utf-8"))
    for nodo in ast.walk(tree):
        if (isinstance(nodo, ast.Call) and isinstance(nodo.func, ast.Name)
                and nodo.func.id == "assert_folder_owner"):
            return True
    return False


@pytest.mark.parametrize("modulo", sorted(MODULOS_QUE_INVOCAN))
def test_el_modulo_invoca_el_guard_de_ownership(modulo):
    assert _llama_al_guard(SCRIPTS / f"{modulo}.py"), (
        f"{modulo} deja de invocar assert_folder_owner: el guard de ownership "
        "vuelve a ser código muerto. O restaura la llamada o quita el módulo "
        "de MODULOS_QUE_INVOCAN con el motivo."
    )
