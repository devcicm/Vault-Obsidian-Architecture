"""PAT-9/PAT-12: el presupuesto por forma se reporta en `shape_review`.

El presupuesto es informativo (enforcement `recommended`): no bloquea la
escritura pero el `shape_review` dice en qué estado está la nota respecto al
presupuesto de su forma (`bajo`, `en_rango`, `alto`) y sugiere acciones.
"""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = REPO_ROOT / "scripts"

from vault.kernel.redaccion import ESPECIFICACIONES_FORMA  # noqa: E402


def _write(raiz: Path, titulo: str, content: str, shape: str = None, folder: str = "19_Audits"):
    env = dict(os.environ, VAULT_ROOT=str(raiz), VAULT_STRICT_ROOT="1",
               PYTHONIOENCODING="utf-8")
    cmd = [sys.executable, str(SCRIPTS / "vault_write.py"),
           "--folder", folder, "--title", titulo, "--content", content,
           "--tags", "prueba", "--agent", "test"]
    if shape:
        cmd += ["--shape", shape]
    p = subprocess.run(cmd, env=env, cwd=str(SCRIPTS), capture_output=True,
                       text=True, encoding="utf-8", timeout=300)
    texto = p.stdout.strip()
    return p.returncode, (json.loads(texto[texto.index("{"):]) if "{" in texto else {"ok": False})


def test_shape_review_trae_presupuesto(tmp_path):
    (tmp_path / "00_System").mkdir(parents=True)
    (tmp_path / "19_Audits").mkdir()
    cuerpo = "\n".join([
        "# Auditoria de seguridad",
        "",
        "## Alcance",
        "",
        "Se revisó el vault completo.",
        "",
        "## Hallazgos",
        "",
        "**Observado:** sin hallazgos críticos.",
        "",
        "## Evidencia",
        "",
        "`vault_audit --check --strict`",
        "",
        "## Riesgos y remediacion",
        "",
        "Sin riesgos pendientes.",
    ])
    rc, r = _write(tmp_path, "auditoria-test", cuerpo, shape="auditoria")
    assert rc == 0, r
    review = r.get("shape_review")
    assert review is not None, "vault_write --shape debe devolver shape_review"
    assert review["forma"] == "auditoria"
    pres = review["presupuesto"]
    assert pres["lineas"] > 0
    assert pres["min_lineas"] > 0
    assert pres["estado"] in ("bajo", "en_rango", "alto"), (
        "PAT-12: el presupuesto informa su estado, nunca bloquea la escritura"
    )
    assert r.get("error_code") is None, (
        "PAT-12: bajo el minimo la tool informa; el rechazo CONTENT_TOO_SHORT "
        "se retiro porque castigaba contenido legitimo del corpus"
    )


def test_shape_review_sin_forma_no_trae_presupuesto(tmp_path):
    (tmp_path / "00_System").mkdir(parents=True)
    (tmp_path / "19_Audits").mkdir()
    cuerpo = "\n".join([
        "# Nota",
        "",
        "Contenido con suficientes palabras y líneas para el gate genérico.",
        "Segunda línea con más contenido para verificar el piso.",
        "Tercera línea de contenido del vault.",
        "Cuarta línea de relleno.",
        "Quinta línea para asegurar el mínimo.",
    ])
    rc, r = _write(tmp_path, "sin-shape", cuerpo)
    assert rc == 0 and r["ok"] is True
    assert "shape_review" not in r, "sin --shape no debe haber shape_review"


def test_todas_las_formas_tienen_presupuesto_coherente():
    for forma in ESPECIFICACIONES_FORMA:
        p = ESPECIFICACIONES_FORMA[forma]["presupuesto"]
        assert p["min_lineas"] < p["nominal_lineas"] < p["max_lineas"], forma
        assert p["min_palabras"] < p["nominal_palabras"] < p["max_palabras"], forma
