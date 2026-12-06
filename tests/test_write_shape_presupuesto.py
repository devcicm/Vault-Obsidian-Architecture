"""PAT-12 guard: `vault_write --shape` rechaza notas bajo el mínimo de su forma.

El content gate genérico (3 líneas / 10 palabras) aplica siempre; este piso
es específico de la forma elegida. Con `--shape auditoria` el mínimo es de
20 líneas / 150 palabras.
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


def _cuerpo_corto():
    lineas = [f"línea {i} con contenido suficiente para el gate genérico." for i in range(5)]
    return "\n".join(["# Auditoria", "", "## Alcance", ""] + lineas + [""])


def _cuerpo_completo():
    p = ESPECIFICACIONES_FORMA["auditoria"]["presupuesto"]
    lineas = [f"línea {i} con contenido real del vault." for i in range(p["min_lineas"] + 2)]
    partes = [
        "# Auditoria de seguridad",
        "",
        "## Alcance",
        "",
        *lineas,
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
    ]
    return "\n".join(partes)


def test_bajo_el_minimo_de_la_forma_se_rechaza(tmp_path):
    (tmp_path / "00_System").mkdir(parents=True)
    (tmp_path / "19_Audits").mkdir()
    rc, r = _write(tmp_path, "auditoria-corta", _cuerpo_corto(), shape="auditoria")
    assert rc != 0
    assert r["ok"] is False
    assert r["error_code"] == "CONTENT_TOO_SHORT"
    assert not (tmp_path / "19_Audits" / "auditoria-corta.md").exists()


def test_dentro_del_minimo_pasa(tmp_path):
    (tmp_path / "00_System").mkdir(parents=True)
    (tmp_path / "19_Audits").mkdir()
    rc, r = _write(tmp_path, "auditoria-completa", _cuerpo_completo(), shape="auditoria")
    assert rc == 0, (r.get("error_code"), r.get("message", "")[:200])
    assert r["ok"] is True
    assert r["shape_review"]["presupuesto"]["estado"] == "en_rango"


def test_sin_forma_el_piso_generico_aplica(tmp_path):
    (tmp_path / "00_System").mkdir(parents=True)
    (tmp_path / "19_Audits").mkdir()
    cuerpo = "\n".join([
        "# Nota sin forma",
        "",
        "Cuerpo con suficientes palabras y líneas.",
        "Segunda línea de contenido.",
        "Tercera línea.",
        "Cuarta línea.",
        "Quinta línea.",
    ])
    rc, r = _write(tmp_path, "sin-forma", cuerpo)
    assert rc == 0 and r["ok"] is True
