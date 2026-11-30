"""G-10: todo detector de norma corre en una puerta o declara que corre a demanda."""
import re
from pathlib import Path

import vault_norms_catalog
from vault.meta_toolkit.naturalezas import DETECTORES_A_DEMANDA

ROOT = Path(__file__).resolve().parent.parent


def _ejecutado_por_puerta():
    texto = "".join(p.read_text(encoding="utf-8") for p in (
        ROOT / "scripts" / "vault_audit.py", ROOT / "scripts" / "vault_gate.py"))
    texto += "".join(p.read_text(encoding="utf-8")
                     for p in sorted((ROOT / ".github" / "workflows").glob("*.y*ml")))
    return texto


def _detectores():
    tools = set()
    for norma in vault_norms_catalog.NORM_CATALOG:
        if norma.get("superseded_by"):
            continue
        tools |= {t.split()[0].split(".")[0] for t in norma.get("tools_detecting", [])}
    return tools


def test_cada_detector_sin_puerta_declara_que_corre_a_demanda():
    corre = _ejecutado_por_puerta()
    sin_puerta = {t for t in _detectores() if not re.search(rf"\b{t}\b", corre)}
    assert sin_puerta == set(DETECTORES_A_DEMANDA), (
        f"sin declarar: {sorted(sin_puerta - set(DETECTORES_A_DEMANDA))}; "
        f"declarados que ya corren en puerta o no detectan: "
        f"{sorted(set(DETECTORES_A_DEMANDA) - sin_puerta)}")


def test_cada_motivo_esta_escrito():
    assert all(m.strip() for m in DETECTORES_A_DEMANDA.values())
