"""RDD-22 (ADR-0018): la dirección de memoria, zona › estante › nota › sección › rango.

Como un artículo en un rack (5S/Seiton): una consulta devuelve dónde está lo
buscado, se lee solo esa sección, y una dirección vieja se resuelve por la
cadena de movimientos. Sin embeddings y sin índice nuevo: la dirección se
deriva de la ruta y de los encabezados.
"""

import json

import pytest

from apoyo import escribir_nota
from vault.kernel.direccion import (
    buscar_seccion, direccion, partir_direccion, resolver_movida, secciones, texto_de_bloque)

NOTA = (
    "---\ntitle: Almacén\n---\n"
    "Preámbulo de la nota.\n"
    "\n"
    "# Recepción\n"
    "Llega la mercancía.\n"
    "```bash\n"
    "# esto es un comentario, no un encabezado\n"
    "```\n"
    "## Ubicación\n"
    "El quetzal se guarda en el rack tres.\n"
    "### Decisión\n"
    "Nivel dos, hueco cuatro.\n"
    "# Despacho\n"
    "Sale por la puerta norte.\n"
)


def test_las_secciones_respetan_el_codigo_y_cuentan_lineas_de_archivo():
    lista = secciones(NOTA)

    assert [s.ruta for s in lista] == [
        (), ("Recepción",), ("Recepción", "Ubicación"),
        ("Recepción", "Ubicación", "Decisión"), ("Despacho",)]
    ubicacion = lista[2]
    assert (ubicacion.inicio, ubicacion.fin) == (11, 12)
    assert NOTA.split("\n")[ubicacion.inicio - 1] == "## Ubicación"
    assert ubicacion.fin_bloque == 14, "el bloque del ancla incluye sus subsecciones"
    assert ubicacion.niveles == (1, 2)


def test_el_ancla_se_resuelve_como_en_obsidian_sin_acentos_ni_caja():
    lista = secciones(NOTA)

    assert buscar_seccion(lista, "Ubicación").ruta[-1] == "Ubicación"
    assert buscar_seccion(lista, "ubicacion").ruta[-1] == "Ubicación"
    assert buscar_seccion(lista, "Ubicación#Decisión").ruta[-1] == "Decisión"
    assert buscar_seccion(lista, "no-existe") is None
    bloque = texto_de_bloque(NOTA, buscar_seccion(lista, "Ubicación"))
    assert bloque.startswith("## Ubicación") and "hueco cuatro" in bloque
    assert "Despacho" not in bloque


def test_la_direccion_va_de_la_zona_al_rango():
    seccion = buscar_seccion(secciones(NOTA), "Decisión")
    d = direccion("07_Knowledge/almacen/racks/nota.md", seccion)

    assert d["zona"] == "07_Knowledge" and d["estante"] == ["almacen", "racks"]
    assert d["enlace"] == "[[07_Knowledge/almacen/racks/nota#Recepción#Ubicación#Decisión]]"
    assert d["texto"] == ("07_Knowledge › almacen › racks › nota.md › # Recepción › "
                          "## Ubicación › ### Decisión · L13–14")
    assert partir_direccion("a/b.md#Decisión") == ("a/b.md", "Decisión")
    assert partir_direccion("a/b.md") == ("a/b.md", None)


def test_la_cadena_de_movimientos_lleva_a_la_nota_actual_y_no_cuelga_en_un_ciclo():
    movs = [{"from": "a.md", "to": "b.md"}, {"from": "b.md", "to": "c.md"},
            {"from": "x.md", "to": "y.md"}, {"from": "y.md", "to": "x.md"}]

    assert resolver_movida("a.md", movs, {"c.md"}.__contains__) == ("c.md", ["a.md", "b.md", "c.md"])
    assert resolver_movida("x.md", movs, lambda r: False)[0] is None
    assert resolver_movida("z.md", movs, lambda r: True) == (None, ["z.md"])


@pytest.fixture
def vault(tmp_path):
    import vault_io

    raiz = tmp_path / "vault"
    for sec in ("00_System", "07_Knowledge", "99_Index"):
        (raiz / sec).mkdir(parents=True)
    escribir_nota(raiz, "07_Knowledge/almacen/nota.md", {"title": "Almacén"},
                  NOTA.split("---\n", 2)[2])
    escribir_nota(raiz, "07_Knowledge/otra.md", {"title": "Otra"}, "# Otra\n\nNada de aves.\n")
    (raiz / "00_System" / "move-log.json").write_text(json.dumps(
        [{"from": "07_Knowledge/vieja.md", "to": "07_Knowledge/almacen/nota.md"}]), encoding="utf-8")
    previa = vault_io.set_vault_root(raiz)
    import vault_reindex

    assert vault_reindex.vault_reindex()["ok"]
    yield raiz
    vault_io.set_vault_root(previa)


def test_search_con_direcciones_senala_la_seccion_y_sin_bandera_no_cambia(vault):
    import vault_search

    con = vault_search.vault_search("quetzal rack", ranking="bm25", direcciones=True)
    sin = vault_search.vault_search("quetzal rack", ranking="bm25")

    assert con["ok"] and [r["path"] for r in con["results"]] == ["07_Knowledge/almacen/nota.md"]
    primera = con["results"][0]["secciones"][0]
    assert primera["ancla"] == "Recepción#Ubicación"
    assert primera["enlace"] == "[[07_Knowledge/almacen/nota#Recepción#Ubicación]]"
    assert "rack tres" in primera["extracto"]
    assert con["results"][0]["direccion"]["zona"] == "07_Knowledge"
    assert "secciones" not in sin["results"][0] and "direccion" not in sin["results"][0]


def test_search_dice_por_que_no_localizo_una_nota(vault, monkeypatch):
    """RDD-23: una nota que no se pudo partir en secciones no se omite en silencio."""
    import vault_search
    from pathlib import Path

    leer = Path.read_text

    def falla(self, *a, **k):
        if self.name == "nota.md":
            raise PermissionError("bloqueada")
        return leer(self, *a, **k)

    monkeypatch.setattr(Path, "read_text", falla)
    res = [{"path": "07_Knowledge/almacen/nota.md"}]
    vault_search._localizar("quetzal", res)
    assert res[0]["secciones_error"] == "nota ilegible: PermissionError"
    assert "secciones" not in res[0]


def test_read_con_ancla_devuelve_solo_esa_seccion(vault):
    import vault_read

    r = vault_read.vault_read("07_Knowledge/almacen/nota.md#Ubicación")

    assert r["ok"], r
    assert r["body"].startswith("## Ubicación") and "Despacho" not in r["body"]
    assert r["direccion"]["lineas"][0] > 3, "las líneas cuentan el frontmatter"
    falta = vault_read.vault_read("07_Knowledge/almacen/nota.md#Inexistente")
    assert not falta["ok"] and falta["error_code"] == "NOTE_NOT_FOUND"
    assert "Recepción#Ubicación" in falta["sections"]


def test_read_de_una_ruta_movida_la_resuelve_y_dice_por_donde(vault):
    import vault_read

    r = vault_read.vault_read("07_Knowledge/vieja.md#Decisión")

    assert r["ok"], r
    assert r["path"] == "07_Knowledge/almacen/nota.md"
    assert r["resuelta_por"] == {"moves": ["07_Knowledge/vieja.md", "07_Knowledge/almacen/nota.md"]}
    assert "hueco cuatro" in r["body"]


def test_una_nota_sustituida_se_lee_y_dice_donde_esta_la_vigente(vault):
    import vault_read

    escribir_nota(vault, "07_Knowledge/antigua.md",
                  {"title": "Antigua", "superseded_by": "[[07_Knowledge/almacen/nota]]"}, "# Vieja\n")
    r = vault_read.vault_read("07_Knowledge/antigua.md")

    assert r["ok"] and r["path"] == "07_Knowledge/antigua.md"
    assert r["vigente_en"] == "07_Knowledge/almacen/nota.md"
    assert "vigente_en" not in vault_read.vault_read("07_Knowledge/otra.md")


def test_subgraph_acepta_una_direccion_como_semilla():
    from vault.consulta.subgraph import _resolve_seed

    nodos = {"07_Knowledge/almacen/nota.md": {"title": "Almacén"}}
    assert _resolve_seed("07_Knowledge/almacen/nota.md#Ubicación", nodos) == "07_Knowledge/almacen/nota.md"
    assert _resolve_seed("[[nota#Ubicación|alias]]", nodos) == "07_Knowledge/almacen/nota.md"
    assert _resolve_seed("[[07_Knowledge/almacen/nota#Ubicación]]", nodos) == "07_Knowledge/almacen/nota.md"
