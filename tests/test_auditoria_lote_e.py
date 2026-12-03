"""Lote E de la auditoría del 2026-12-03: deuda estructural decidida por el responsable.

ESC-1  la búsqueda por MCP (modo vivo) parseaba YAML + BM25 de cada nota en
       cada consulta. Ahora reutiliza la fila del índice cuando los bytes de la
       nota coinciden con su huella; el inventario sigue siendo el disco.
"""

import json

import pytest

import vault_search as search


def _vault(tmp_path):
    from vault.indices.reconstruccion import ServicioReindex
    from vault.indices.repositorio import RepositorioIndices
    from vault.kernel import construir
    from vault_lib import parse_frontmatter

    (tmp_path / "07_Knowledge").mkdir()
    (tmp_path / "99_Index").mkdir()
    for i in range(3):
        (tmp_path / "07_Knowledge" / f"n{i}.md").write_text(
            f"---\ntitle: espectro {i}\ntags: [t]\ntopic: ciencia\n---\nCuerpo espectro número {i}\n",
            encoding="utf-8")
    ServicioReindex(RepositorioIndices(construir(tmp_path)), parse_frontmatter).reconstruir()
    (tmp_path / "RAIZ.md").write_text("---\ntitle: espectro raíz\n---\nsin indexar\n", encoding="utf-8")
    return tmp_path


@pytest.fixture
def vivo(tmp_path, monkeypatch):
    raiz = _vault(tmp_path)
    monkeypatch.setattr(search, "_raiz", lambda: raiz)
    monkeypatch.setattr(search, "_index_file", lambda: raiz / "99_Index" / "search-index.json")
    monkeypatch.setenv("VAULT_MCP_LIVE_SEARCH", "1")
    return raiz


def _parseos(monkeypatch):
    cuenta = []
    original = search.parse_frontmatter
    monkeypatch.setattr(search, "parse_frontmatter",
                        lambda texto: (cuenta.append(1), original(texto))[1])
    return cuenta


def _sin_reuso(monkeypatch):
    monkeypatch.setattr(search, "_filas_indexadas", lambda root: {})


def test_las_notas_sin_cambios_no_se_vuelven_a_parsear(vivo, monkeypatch):
    parseos = _parseos(monkeypatch)

    r = search.vault_search("espectro")

    assert r["ok"] and r["source"] == "live_visible_markdown"
    assert r["reused_index_rows"] == 3
    assert len(parseos) == 1  # solo RAIZ.md, que no está en el índice


def test_el_resultado_es_el_mismo_que_parseando_todo(vivo, monkeypatch):
    for consulta, extra in (("espectro", {}), ("espectro", {"topic": "ciencia"}),
                            ("raíz", {}), ("número", {"ranking": "bm25"})):
        reusado = search.vault_search(consulta, **extra)
        with monkeypatch.context() as m:
            _sin_reuso(m)
            completo = search.vault_search(consulta, **extra)
        assert reusado["results"] == completo["results"], consulta


def test_una_nota_cambiada_tras_indexar_se_lee_del_disco(vivo):
    nota = vivo / "07_Knowledge" / "n1.md"
    nota.write_text("---\ntitle: otra cosa\n---\nfotón\n", encoding="utf-8")

    r = search.vault_search("fotón")

    assert r["reused_index_rows"] == 2
    assert [n["path"] for n in r["results"]] == ["07_Knowledge/n1.md"]
    assert search.vault_search("espectro 1")["results"][0]["path"] != "07_Knowledge/n1.md"


def test_una_nota_borrada_tras_indexar_no_sale(vivo):
    (vivo / "07_Knowledge" / "n2.md").unlink()

    rutas = {n["path"] for n in search.vault_search("espectro")["results"]}

    assert "07_Knowledge/n2.md" not in rutas


def test_un_indice_roto_no_rompe_la_busqueda_viva(vivo):
    (vivo / "99_Index" / "search-index.json").write_text("{roto", encoding="utf-8")

    r = search.vault_search("espectro")

    assert r["ok"] and r["reused_index_rows"] == 0 and len(r["results"]) == 4


def test_una_fila_sin_huella_no_se_reutiliza(vivo):
    indice = vivo / "99_Index" / "search-index.json"
    datos = json.loads(indice.read_text(encoding="utf-8"))
    for fila in datos["notes"]:
        fila["content_hash"] = None
    indice.write_text(json.dumps(datos), encoding="utf-8")

    assert search.vault_search("espectro")["reused_index_rows"] == 0


# ── ESC-5: rotación de `change-log.md` por tamaño ───────────────────────────

@pytest.fixture
def bitacora(tmp_path, monkeypatch):
    import vault_io

    for carpeta in ("00_System", "07_Knowledge", "99_Index"):
        (tmp_path / carpeta).mkdir()
    monkeypatch.setenv("VAULT_ROOT", str(tmp_path))
    monkeypatch.setenv("VAULT_AGENT", "test")
    vault_io.set_vault_root(tmp_path)
    return tmp_path


def _apuntar(n, desde=0):
    import vault_change_log

    for i in range(desde, desde + n):
        assert vault_change_log.vault_change_log_add(
            "updated", f"07_Knowledge/n{i}.md", f"motivo {i}", agent="test")["ok"]


def _filas(ruta):
    return [f for f in ruta.read_text(encoding="utf-8").split("\n")
            if f.startswith("| 2") or f.startswith("| sin")]


def test_bajo_el_umbral_no_se_rota(bitacora):
    _apuntar(5)
    assert not (bitacora / "00_System" / "change-log-archivo").exists()
    assert len(_filas(bitacora / "00_System" / "change-log.md")) == 5


def test_pasado_el_umbral_las_filas_viejas_van_al_archivo_y_ninguna_se_pierde(bitacora, monkeypatch):
    import vault_change_log

    monkeypatch.setattr(vault_change_log, "MD_ROTAR_BYTES", 600)
    monkeypatch.setattr(vault_change_log, "MD_CONSERVAR_FILAS", 3)

    _apuntar(10)

    log = bitacora / "00_System" / "change-log.md"
    archivo = bitacora / "00_System" / "change-log-archivo"
    recientes = _filas(log)
    archivadas = [f for p in sorted(archivo.glob("*.md")) for f in _filas(p)]
    assert len(recientes) <= 4 and "n9.md" in recientes[-1]
    assert len(archivadas) + len(recientes) == 10
    assert len(set(archivadas) | set(recientes)) == 10
    assert log.read_text(encoding="utf-8").startswith(vault_change_log.MD_HEADER)
    # La JSONL, fuente de consulta, no se toca.
    assert len(vault_change_log.leer_historial_completo()) == 10


def test_una_rotacion_interrumpida_no_duplica_filas_en_el_archivo(bitacora, monkeypatch):
    import vault_change_log

    _apuntar(6)
    log = bitacora / "00_System" / "change-log.md"
    antes = log.read_text(encoding="utf-8")
    # Primera rotación: el archivo se escribe y el log no llega a reescribirse.
    original = vault_change_log.atomic_write_text
    monkeypatch.setattr(vault_change_log, "atomic_write_text",
                        lambda ruta, texto: None if ruta == log else original(ruta, texto))
    vault_change_log.rotar_md_si_excede(limite=0, conservar=2)
    assert log.read_text(encoding="utf-8") == antes
    monkeypatch.setattr(vault_change_log, "atomic_write_text", original)

    vault_change_log.rotar_md_si_excede(limite=0, conservar=2)

    archivadas = [f for p in (bitacora / "00_System" / "change-log-archivo").glob("*.md")
                  for f in _filas(p)]
    assert len(archivadas) == 4 == len(set(archivadas))
    assert len(_filas(log)) == 2


def test_el_archivo_entra_en_el_indice_de_busqueda(bitacora, monkeypatch):
    import vault_change_log

    monkeypatch.setattr(vault_change_log, "MD_ROTAR_BYTES", 600)
    monkeypatch.setattr(vault_change_log, "MD_CONSERVAR_FILAS", 3)
    _apuntar(10)

    indice = json.loads((bitacora / "99_Index" / "search-index.json").read_text(encoding="utf-8"))
    rutas = {n["path"] for n in indice["notes"]}
    assert any(r.startswith("00_System/change-log-archivo/") for r in rutas)


def test_mes_de_fila():
    import vault_change_log as cl

    assert cl._mes_de_fila("| 2026-12-03T10:00:00 | `x` |") == "2026-12"
    assert cl._mes_de_fila("| basura | `x` |") == "sin-fecha"


# ── ESC-7: tomas del cerrojo de `search-index.json` por escritura ────────────

def _reindexar(raiz):
    from vault.indices.reconstruccion import ServicioReindex
    from vault.indices.repositorio import RepositorioIndices
    from vault.kernel import construir
    from vault_lib import parse_frontmatter

    ServicioReindex(RepositorioIndices(construir(raiz)), parse_frontmatter).reconstruir()


def _tomas_del_indice(monkeypatch):
    import contextlib

    import vault_io

    tomas = []
    original = vault_io.file_lock

    @contextlib.contextmanager
    def contada(ruta, *a, **kw):
        if str(ruta).endswith("search-index.json"):
            tomas.append(1)
        with original(ruta, *a, **kw) as x:
            yield x

    monkeypatch.setattr(vault_io, "file_lock", contada)
    return tomas


def test_la_huella_del_change_log_viaja_con_la_seccion(bitacora, monkeypatch):
    import hashlib

    import vault_write

    cuerpo = ("Cuerpo suficiente para el control de calidad de la nota.\n"
              "Segunda línea con contenido real.\nTercera línea con detalle.\n")
    assert vault_write.vault_write("07_Knowledge", "Primera", cuerpo, tags=["t"])["ok"]
    _reindexar(bitacora)  # el change-log entra en el índice, como en un vault iniciado
    tomas = _tomas_del_indice(monkeypatch)

    assert vault_write.vault_write("07_Knowledge", "Segunda", cuerpo, tags=["t"])["ok"]

    assert len(tomas) == 2  # la fila de la nota y el cierre; antes 3
    indice = json.loads((bitacora / "99_Index" / "search-index.json").read_text(encoding="utf-8"))
    log = bitacora / "00_System" / "change-log.md"
    fila = next(n for n in indice["notes"] if n["path"] == "00_System/change-log.md")
    assert fila["content_hash"] == hashlib.sha256(log.read_bytes()).hexdigest()


def test_si_la_seccion_falla_el_change_log_se_refresca_aparte(bitacora, monkeypatch):
    import vault_io
    import vault_write

    refrescos = []
    monkeypatch.setattr(vault_io, "_refrescar_busqueda_sin_seccion",
                        lambda rutas: refrescos.append(list(rutas)))
    monkeypatch.setattr(vault_io, "_regenerar_seccion",
                        lambda section, rutas, nombres=None, fallos=None, mas_existentes=():
                        (fallos.extend(rutas) if fallos is not None else None) or [])
    cuerpo = ("Cuerpo suficiente para el control de calidad de la nota.\n"
              "Segunda línea con contenido real.\nTercera línea con detalle.\n")

    assert vault_write.vault_write("07_Knowledge", "Sola", cuerpo, tags=["t"])["ok"]

    assert any(p.name == "change-log.md" for r in refrescos for p in r)


# ── ORG-3: la deuda del puente en líneas de lógica ──────────────────────────

def test_org3_una_fachada_cuenta_poco_y_la_logica_cuenta_entera(tmp_path):
    import vault_arch

    fachada = tmp_path / "fachada.py"
    fachada.write_text('"""Fachada.\n\nVarias líneas de doc.\n"""\n'
                       "# comentario\n\nfrom vault.consulta.x import f  # noqa\n"
                       "import os\n\n__all__ = ['f']\n", encoding="utf-8")
    logica = tmp_path / "logica.py"
    logica.write_text('def g(a):\n    """Doc."""\n    if a:\n        # nota\n'
                      "        return [\n            1,\n            2,\n        ]\n"
                      "    return None\n", encoding="utf-8")

    assert vault_arch.lineas_de_logica(fachada) == 1
    # def, if, las 4 líneas del return de lista, el return final.
    assert vault_arch.lineas_de_logica(logica) == 7


def test_org3_el_informe_y_el_blueprint_publican_la_cifra():
    import vault_arch

    r = vault_arch.check()
    por_modulo = vault_arch.logica_en_el_puente()
    assert r["bridge_logic_lines"] == sum(por_modulo.values()) > 0
    assert r["bridge_logic_top"][0][1] == max(por_modulo.values())
    texto = (vault_arch.REPO_ROOT / "docs" / "BLUEPRINT.md").read_text(encoding="utf-8")
    assert f"**Lo que falta por mudar (ORG-3):** {r['bridge_logic_lines']} líneas" in texto


# ── MP-2: funciones largas con baseline que solo encoge ─────────────────────

def _funcion(nombre, lineas, sangria=""):
    cuerpo = "".join(f"{sangria}    x{i} = {i}\n" for i in range(lineas - 1))
    return f"{sangria}def {nombre}():\n{cuerpo}"


def test_mp2_mide_por_nombre_calificado_y_salta_lo_archivado(tmp_path):
    import vault_arch

    (tmp_path / "vault").mkdir()
    (tmp_path / "vault" / "m.py").write_text(
        "".join([_funcion("larga", 12), _funcion("corta", 3),
                 _funcion("metodo", 11, "    ").replace("    def", "class C:\n    def", 1)]),
        encoding="utf-8")
    (tmp_path / "scripts" / "_archived").mkdir(parents=True)
    (tmp_path / "scripts" / "_archived" / "viejo.py").write_text(
        _funcion("vieja", 40), encoding="utf-8")
    (tmp_path / "scripts" / "roto.py").write_text("def (:\n", encoding="utf-8")

    assert vault_arch.funciones_largas(tmp_path, tope=10) == {
        "vault/m.py::C.metodo": 11,
        "vault/m.py::larga": 12,
    }


def test_mp2_una_funcion_nueva_o_que_crece_bloquea(monkeypatch):
    import vault_arch

    base = vault_arch.funciones_largas()
    clave = next(iter(base))
    creciente = dict(base, **{clave: base[clave] + 1, "vault/x.py::nueva": 200})
    monkeypatch.setattr(vault_arch, "funciones_largas", lambda *a, **k: creciente)
    r = vault_arch.check()
    assert r["new_long_functions"] == ["vault/x.py::nueva"]
    assert r["grown_long_functions"] == [clave]
    assert r["ok"] is False


def test_mp2_el_repo_no_supera_su_baseline():
    import vault_arch

    r = vault_arch.check(strict=True)
    assert r["new_long_functions"] == r["grown_long_functions"] == []
    assert r["settled_long_functions"] == [], "baseline sin congelar: vault_arch --freeze"
    assert not any("patrones_diseno" in k for k in vault_arch.funciones_largas())
