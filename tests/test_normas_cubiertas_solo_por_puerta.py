"""RDD-14 (P7b): cuatro normas solo las cubría una puerta, sin test que las nombre.

Medido el 2026-12-02 con `vault_blueprint.cobertura_de_normas`: 106 normas, las
106 cubiertas, pero AP-06, AP-23, AP-66 y CN-05 solo por puerta (`framework`,
`arquitectura`, `clones`). RDD-14 pide «guard ejecutable y test que falla y
pasa»: aquí cada norma tiene un caso que la dispara y otro que no, contra su
detector real.
"""

import ast
import textwrap

import pytest

import vault_io


@pytest.fixture
def vault(tmp_path):
    raiz = tmp_path / "v"
    for s in ("00_System", "07_Knowledge", "11_Templates"):
        (raiz / s).mkdir(parents=True)
    previo = vault_io.get_vault_root()
    vault_io.set_vault_root(raiz)
    yield raiz
    vault_io.set_vault_root(previo)


def _escribe(raiz, rel, fm, cuerpo):
    (raiz / rel).write_text(f"---\n{fm}\n---\n{cuerpo}", encoding="utf-8")


def _marcadas(raiz, norma):
    from vault.gobernanza.auditoria_runtime import auditar_runtime
    return {v["path"] for v in auditar_runtime(raiz)["violations"] if v["norm"] == norma}


def test_ap06_un_template_sin_instancias_se_marca_y_uno_usado_no(vault):
    _escribe(vault, "11_Templates/slo-huerfano.md", "title: SLO\ntype: template", "# SLO\n")
    _escribe(vault, "11_Templates/adr-usado.md", "title: ADR\ntype: template", "# ADR\n")
    _escribe(vault, "07_Knowledge/uso.md", "title: Uso\ntype: concept",
             "# Uso\n\nInstancia de [[adr-usado]].\n")
    assert _marcadas(vault, "AP-06") == {"11_Templates/slo-huerfano.md"}


def test_ap23_una_nota_de_mas_de_500_lineas_avisa_y_una_corta_no(tmp_path, monkeypatch):
    for s in ("00_System", "07_Knowledge"):
        (tmp_path / s).mkdir()
    monkeypatch.setenv("VAULT_ROOT", str(tmp_path))
    vault_io.set_vault_root(tmp_path)
    try:
        from vault_write import vault_write
        larga = vault_write(folder="07_Knowledge", title="Larga",
                            content="\n".join(f"La linea numero {i} del texto." for i in range(501)),
                            tags=["prueba"], meta={"agent": "test"})
        corta = vault_write(folder="07_Knowledge", title="Corta",
                            content=("La primera linea dice algo concreto.\n"
                                     "La segunda linea añade otro dato.\n"
                                     "La tercera cierra la nota corta.\n"),
                            tags=["prueba"], meta={"agent": "test"})
    finally:
        vault_io.reset_vault_root()
    assert larga["ok"] and corta["ok"], (larga, corta)
    assert larga["ap23_warning"].startswith("AP-23:")
    assert "ap23_warning" not in corta


def test_ap66_el_detector_marca_el_coste_que_crece_y_no_el_lineal():
    import vault_arch
    crece = ast.parse(textwrap.dedent("""
        def f():
            out = subprocess.check_output(["git", "rev-list", "HEAD"])
            for c in out.split():
                subprocess.run(["git", "show", c])
    """))
    lineal = ast.parse(textwrap.dedent("""
        def f(objetivos):
            for t in objetivos:
                subprocess.run(["pytest", t])
    """))
    assert [h["kind"] for h in vault_arch.costes_que_crecen_en(crece)] == [
        "proceso_por_linea_de_proceso"], "AP-66 no vio el git show por commit"
    assert vault_arch.costes_que_crecen_en(lineal) == [], "AP-66 marcó trabajo lineal"


def test_cn05_dos_cuerpos_iguales_en_dos_modulos_rompen_el_guard(tmp_path):
    import vault_clones
    cuerpo = textwrap.dedent("""
        def normalizar(texto):
            limpio = texto.strip().lower()
            return limpio.replace(" ", "-")
    """)
    (tmp_path / "scripts").mkdir()
    (tmp_path / "scripts" / "uno.py").write_text(cuerpo, encoding="utf-8")
    (tmp_path / "scripts" / "dos.py").write_text(cuerpo, encoding="utf-8")
    vacia = tmp_path / "baseline.json"
    vacia.write_text('{"sitios": [], "motivos": {}}', encoding="utf-8")

    r = vault_clones.check(raiz=tmp_path, baseline=vacia)
    assert r["norm"] == "CN-05"
    assert r["ok"] is False and r["new_clones"], r

    (tmp_path / "scripts" / "dos.py").write_text(
        "from uno import normalizar\n", encoding="utf-8")
    assert vault_clones.check(raiz=tmp_path, baseline=vacia)["ok"] is True
