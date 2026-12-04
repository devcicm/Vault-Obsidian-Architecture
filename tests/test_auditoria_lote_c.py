"""Lote C de la auditoría del 2026-12-03: coste O(N) en cada escritura.

ESC-3  sin enlaces, `_collect_ghost_links` no recorre el vault.
ESC-4  un `vault_write` refrescaba la fila de búsqueda de la nota dos veces (la
       suya y la del cierre de sección): dentro de su propio lote la difiere al
       cierre, y si el cierre falla el envelope lo dice.
ESC-5  la huella de `change-log.md` se rehacía entera en cada apunte; dentro de
       un lote se rehace una vez al cierre.

Se mide con el consumidor (la búsqueda y su huella), no solo con el contador.
"""

import hashlib
import json
from pathlib import Path

import pytest

CUERPO = ("A sufficiently detailed note body for quality checks.\n"
          "A second line with meaningful content.\n"
          "A third line with additional detail.\n")


@pytest.fixture
def vault(tmp_path, monkeypatch):
    import vault_io

    for carpeta in ("00_System", "07_Knowledge", "99_Index"):
        (tmp_path / carpeta).mkdir()
    monkeypatch.setenv("VAULT_ROOT", str(tmp_path))
    monkeypatch.setenv("VAULT_AGENT", "test")
    vault_io.set_vault_root(tmp_path)
    return tmp_path


def _contar_escrituras(monkeypatch):
    import vault_fs

    cuenta = {}
    original = vault_fs.escritura_atomica

    def contada(ruta, *a, **kw):
        nombre = Path(ruta).name
        cuenta[nombre] = cuenta.get(nombre, 0) + 1
        return original(ruta, *a, **kw)

    monkeypatch.setattr(vault_fs, "escritura_atomica", contada)
    return cuenta


def _fila(raiz, titulo):
    indice = json.loads((raiz / "99_Index" / "search-index.json").read_text(encoding="utf-8"))
    return next(n for n in indice["notes"] if n["title"] == titulo)


# ── ESC-3 ────────────────────────────────────────────────────────────────────

def test_sin_enlaces_no_se_recorre_el_vault(monkeypatch):
    import vault_write

    def prohibido():
        raise AssertionError("el inventario no debe correr sin enlaces")

    monkeypatch.setattr(vault_write, "_inventario", prohibido)
    assert vault_write._collect_ghost_links([], Path("07_Knowledge/x.md")) == []


# ── ESC-4 ────────────────────────────────────────────────────────────────────

def test_una_escritura_refresca_la_busqueda_dos_veces_y_no_tres(vault, monkeypatch):
    import vault_write

    assert vault_write.vault_write("07_Knowledge", "Primera", CUERPO, tags=["t"])["ok"]
    cuenta = _contar_escrituras(monkeypatch)

    r = vault_write.vault_write("07_Knowledge", "Segunda", CUERPO, tags=["t"])

    assert r["ok"] and "index_warning" not in r
    # La fila heredada y el cierre de la sección; antes había una tercera.
    assert cuenta.get("search-index.json") == 2
    fila = _fila(vault, "Segunda")
    assert fila["content_hash"] == hashlib.sha256((vault / fila["path"]).read_bytes()).hexdigest()


def test_el_cierre_que_falla_se_dice_en_el_envelope(vault, monkeypatch):
    import vault_io
    import vault_write

    def roto(*a, **kw):
        raise RuntimeError("PRIVADO")

    monkeypatch.setattr(vault_io, "_regenerar_seccion",
                        lambda section, rutas, nombres=None, fallos=None, mas_existentes=():
                        (fallos.extend(rutas) if fallos is not None else None) or [])

    r = vault_write.vault_write("07_Knowledge", "Sin cierre", CUERPO, tags=["t"])

    assert r["ok"] and (vault / r["path"]).exists()
    assert "vault_reindex" in r["index_warning"]


def test_dentro_de_un_lote_ajeno_la_busqueda_no_se_difiere(vault, monkeypatch):
    """Anidado, el cierre es de otro y llega después del envelope: se refresca ya."""
    import vault_io
    import vault_write

    with vault_io.escrituras_en_lote():
        r = vault_write.vault_write("07_Knowledge", "Anidada", CUERPO, tags=["t"])
        assert r["ok"] and "index_warning" not in r
        fila = _fila(vault, "Anidada")
        assert fila["content_hash"] == hashlib.sha256((vault / fila["path"]).read_bytes()).hexdigest()


def test_el_lote_se_entrega_solo_a_quien_lo_abre():
    import vault_io

    with vault_io.escrituras_en_lote() as fuera:
        with vault_io.escrituras_en_lote() as dentro:
            assert fuera is not None and dentro is None


# ── ESC-5 ────────────────────────────────────────────────────────────────────

def test_la_huella_de_la_bitacora_se_rehace_una_vez_por_lote(vault, monkeypatch):
    import vault_change_log
    import vault_io

    refrescos = []
    original = vault_io._refrescar_busqueda_sin_seccion
    monkeypatch.setattr(vault_io, "_refrescar_busqueda_sin_seccion",
                        lambda rutas: (refrescos.append(list(rutas)), original(rutas))[1])

    with vault_io.escrituras_en_lote():
        for i in range(3):
            assert vault_change_log.vault_change_log_add(
                "updated", f"07_Knowledge/n{i}.md", "prueba", agent="test")["ok"]
        assert refrescos == []

    assert len(refrescos) == 1 and len(refrescos[0]) == 1


def test_fuera_de_un_lote_la_bitacora_refresca_en_el_acto(vault, monkeypatch):
    import vault_change_log
    import vault_io

    refrescos = []
    monkeypatch.setattr(vault_io, "_refrescar_busqueda_sin_seccion",
                        lambda rutas: refrescos.append(list(rutas)))

    vault_change_log.vault_change_log_add("updated", "07_Knowledge/n.md", "prueba", agent="test")

    assert len(refrescos) == 1
