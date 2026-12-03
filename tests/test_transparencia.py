"""RDD-23: ninguna tool resuelve, omite ni oculta algo sin un campo que lo diga.

Cada test provoca la omisión (una nota ilegible, un validador ausente, una
cita fuera del vault) y comprueba que el sobre la nombra.
"""

import builtins
from pathlib import Path

import pytest

from apoyo import escribir_nota


@pytest.fixture
def vault(tmp_path, monkeypatch):
    import vault_io

    raiz = tmp_path / "vault"
    for sec in ("00_System", "07_Knowledge", "99_Index"):
        (raiz / sec).mkdir(parents=True)
    escribir_nota(raiz, "07_Knowledge/destino.md", {"title": "Destino"}, "# Destino\n\nEl quetzal anida.\n")
    escribir_nota(raiz, "07_Knowledge/fuente.md", {"title": "Fuente"}, "Ver [[destino]].\n")
    escribir_nota(raiz, "07_Knowledge/bloqueada.md", {"title": "Bloqueada"}, "Ver [[destino]].\n")
    monkeypatch.setenv("VAULT_ROOT", str(raiz))
    previa = vault_io.set_vault_root(raiz)
    yield raiz
    vault_io.set_vault_root(previa)


@pytest.fixture
def bloqueada(monkeypatch):
    """`bloqueada.md` no se puede leer, como un archivo con el permiso quitado."""
    leer = Path.read_text

    def falla(self, *a, **k):
        if self.name == "bloqueada.md":
            raise PermissionError("bloqueada")
        return leer(self, *a, **k)

    monkeypatch.setattr(Path, "read_text", falla)


def test_impacto_de_mover_nombra_las_notas_que_no_pudo_leer(vault, bloqueada):
    import vault_move

    r = vault_move.check_move_impact("07_Knowledge/destino.md", "07_Knowledge/movida.md")

    assert r["ok"], r
    assert r["unreadable_notes"] == ["07_Knowledge/bloqueada.md"]


def test_borrar_nombra_las_notas_que_no_pudo_leer(vault, bloqueada):
    import vault_delete

    r = vault_delete.vault_delete("07_Knowledge/destino.md", reason="prueba", dry_run=True)

    assert r["unreadable_notes"] == ["07_Knowledge/bloqueada.md"], r
    assert "07_Knowledge/fuente.md" in str(r["inbound_links"])


def test_sin_notas_ilegibles_el_sobre_no_cambia(vault):
    import vault_move

    assert "unreadable_notes" not in vault_move.check_move_impact(
        "07_Knowledge/destino.md", "07_Knowledge/movida.md")


def test_context_pack_avisa_de_las_notas_que_no_entraron_al_censo(vault, bloqueada):
    import vault_context_pack

    r = vault_context_pack.vault_context_pack("quetzal", include_preferences=False)

    assert r["ok"], r
    assert any("07_Knowledge/bloqueada.md" in w and "ilegibles" in w for w in r["warnings"]), r["warnings"]


def test_ingest_nombra_ilegibles_y_citas_del_paquete_descartadas(vault, bloqueada):
    import vault_ingest

    pack = {"ok": True, "query": "q", "included": [
        {"path": "07_Knowledge/destino.md"}, {"path": "07_Knowledge/no-existe.md"},
        {"path": "../fuera.md"}]}
    r = vault_ingest.vault_ingest("El quetzal anida en el destino.", section="07_Knowledge",
                                  source="prueba", origin="manual", pack=pack,
                                  agent="pytest")

    assert r["ok"], r
    assert sorted(r["pack_notes_dropped"]) == ["../fuera.md", "07_Knowledge/no-existe.md"]
    assert r["unreadable_notes"] == ["07_Knowledge/bloqueada.md"]


def test_matriz_rdd_nombra_notas_y_fuentes_que_no_pudo_leer(vault, bloqueada, tmp_path, monkeypatch):
    from vault.kernel import trazabilidad_codigo

    fuentes = tmp_path / "src"
    fuentes.mkdir()
    (fuentes / "ok.py").write_text("# @vault: REQ-001\n", encoding="utf-8")
    (fuentes / "cerrado.py").write_text("x = 1\n", encoding="utf-8")
    leer = Path.read_text

    def falla(self, *a, **k):
        if self.name == "cerrado.py":
            raise PermissionError("cerrado")
        return leer(self, *a, **k)

    monkeypatch.setattr(Path, "read_text", falla)
    m = trazabilidad_codigo.construir_matriz_rdd(vault, [fuentes])

    assert m["unreadable_notes"] == ["07_Knowledge/bloqueada.md"]
    assert [Path(p).name for p in m["unreadable_sources"]] == ["cerrado.py"]


def test_matriz_rdd_sin_ilegibles_no_cambia(vault, tmp_path):
    from vault.kernel import trazabilidad_codigo

    m = trazabilidad_codigo.construir_matriz_rdd(vault, [tmp_path])

    assert "unreadable_notes" not in m and "unreadable_sources" not in m


def test_drift_sin_git_dice_que_la_lista_puede_estar_corta(tmp_path, monkeypatch):
    import subprocess

    import vault_drift_detect

    def cuelga(*a, **k):
        raise subprocess.TimeoutExpired("git", 10)

    monkeypatch.setattr(vault_drift_detect.procesos_git, "ejecutar_git", cuelga)
    r = vault_drift_detect._git_changed_since(tmp_path, None)

    assert r["incomplete"] and "TimeoutExpired" in r["incomplete_reason"]
    assert r["added"] == r["modified"] == r["deleted"] == []


def test_grafo_nombra_las_notas_que_no_pudo_leer(vault, monkeypatch):
    import vault_graph

    abrir = builtins.open

    def falla(ruta, *a, **k):
        if str(ruta).endswith("bloqueada.md"):
            raise PermissionError("bloqueada")
        return abrir(ruta, *a, **k)

    monkeypatch.setattr(builtins, "open", falla)
    r = vault_graph.vault_graph()

    assert r["ok"], r
    assert r["unreadable_notes"] == ["07_Knowledge/bloqueada.md"]


def test_grafo_sin_ilegibles_no_cambia(vault):
    import vault_graph

    assert "unreadable_notes" not in vault_graph.vault_graph()


def test_indice_de_seccion_nombra_las_notas_que_no_pudo_leer(vault, bloqueada):
    import vault_section_index

    r = vault_section_index.vault_section_index("07_Knowledge")

    assert r["ok"], r
    assert r["unreadable_notes"] == ["07_Knowledge/bloqueada.md"]
    assert r["noteCount"] == 2


def test_indice_de_seccion_sin_ilegibles_no_cambia(vault):
    import vault_section_index

    assert "unreadable_notes" not in vault_section_index.vault_section_index("07_Knowledge")


def test_write_avisa_si_no_pudo_validar_mermaid(vault, monkeypatch):
    import vault_write

    monkeypatch.setenv("VAULT_AGENT", "pytest")
    importar = builtins.__import__

    def sin_validador(nombre, *a, **k):
        if nombre == "vault_mermaid_reglas":
            raise ImportError(nombre)
        return importar(nombre, *a, **k)

    monkeypatch.setattr(builtins, "__import__", sin_validador)
    r = vault_write.vault_write("07_Knowledge", "Con diagrama",
                                "# Diagrama\n\nEl quetzal anida en el bosque nuboso; este diagrama "
                                "muestra su ciclo de cría completo.\n\n"
                                "```mermaid\ngraph TD\n  A-->B\n```\n", tags=["aves"])

    assert r["ok"], r
    assert "1 bloque(s) sin validar" in r["ap25_warning"]


def test_trazabilidad_de_metricas_nombra_las_notas_que_no_pudo_leer(vault, bloqueada):
    import vault_metricas

    r = vault_metricas.trazabilidad(str(vault))

    assert r["ok"], r
    assert r["unreadable_notes"] == ["07_Knowledge/bloqueada.md"]


def test_trazabilidad_de_metricas_sin_ilegibles_no_cambia(vault):
    import vault_metricas

    assert "unreadable_notes" not in vault_metricas.trazabilidad(str(vault))
