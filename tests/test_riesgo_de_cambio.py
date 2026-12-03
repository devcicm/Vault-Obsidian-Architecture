"""RSC-4: la profundidad de revisión la fija la ruta, nunca el autor (plan 2026-11-30)."""

import subprocess

import pytest

from apoyo import correr_en_proceso as _correr
from vault.kernel import riesgo_de_cambio as rc


@pytest.mark.parametrize("ruta,esperada,motivo", [
    ("README.md", 0, "texto"),
    ("docs/guia/uso.rst", 0, "texto"),
    ("LICENSE", 0, "texto"),
    ("src/app.py", 1, "codigo"),
    ("tests/test_app.py", 1, "codigo"),
    ("src/auth/login.py", 3, "seguridad"),
    ("cli/safety.py", 3, "seguridad"),
    ("db/migrations/0003_add.py", 3, "datos"),
    ("vault/kernel/io.py", 3, "nucleo"),
    ("app/payments/stripe.py", 3, "pagos"),
    (".github/workflows/ci.yml", 3, "despliegue"),
    ("Dockerfile", 3, "despliegue"),
    ("requirements-dev.txt", 3, "dependencias"),
    ("package-lock.json", 3, "dependencias"),
    # La documentación de un módulo sensible se revisa como el módulo.
    ("src/auth/README.md", 3, "seguridad"),
    # Separador de Windows: misma respuesta.
    ("src\\auth\\login.py", 3, "seguridad"),
])
def test_cada_ruta_tiene_su_profundidad(ruta, esperada, motivo):
    assert rc.profundidad_de_ruta(ruta) == (esperada, motivo)


def test_nombres_parecidos_no_suben_la_profundidad():
    for ruta in ("src/author_card.py", "src/coreografia.py", "docs_builder.py",
                 "src/payload_parser.py"):
        assert rc.profundidad_de_ruta(ruta)[0] == 1, ruta


def test_el_cambio_toma_la_maxima_y_dice_quien_la_fija():
    r = rc.profundidad_de_cambio(["README.md", "src/app.py", "src/auth/token.py"])
    assert (r["level"], r["name"], r["decided_by"]) == (3, "profunda", "path")
    assert r["drivers"] == ["src/auth/token.py"]
    assert rc.profundidad_de_cambio(["README.md"])["level"] == 0
    assert rc.profundidad_de_cambio([])["level"] == 0


@pytest.fixture
def repo(tmp_path):
    proj = tmp_path / "proj"
    (proj / "auth").mkdir(parents=True)
    (proj / "app.py").write_text("def main():\n    return 1\n", encoding="utf-8")
    (proj / "auth" / "token.py").write_text("def firmar(x):\n    return x\n", encoding="utf-8")
    (proj / "README.md").write_text("# P\n", encoding="utf-8")
    subprocess.run(["git", "init", "-q"], cwd=proj, check=True)
    vault = tmp_path / "v"
    vault.mkdir()
    assert _correr("vault_init", vault=vault, agente="pytest").codigo == 0
    return proj, vault


@pytest.mark.parametrize("ficheros,nivel", [
    (["README.md"], 0), (["app.py"], 1), (["app.py", "auth/token.py"], 3)])
def test_vault_code_review_publica_la_profundidad(repo, ficheros, nivel):
    proj, vault = repo
    r = _correr("vault_code_review", "--path", str(proj), "--files", *ficheros,
                vault=vault, agente="pytest")
    assert r.codigo == 0, r.envelope
    assert r.envelope["review_depth"]["level"] == nivel
    # L0 (2026-11-30): el campo se añade; el veredicto y el resumen siguen.
    assert {"verdict", "summary", "findings", "vault_impact"} <= set(r.envelope)


def test_el_autor_no_puede_elegir_la_profundidad():
    """Ningún parámetro de la tool fija la profundidad: solo la tabla."""
    from pathlib import Path
    fuente = (Path(__file__).resolve().parents[1] / "scripts" / "vault_code_review.py"
              ).read_text(encoding="utf-8")
    assert "--depth" not in fuente and "--review-depth" not in fuente
