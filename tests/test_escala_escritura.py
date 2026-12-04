"""ESC-12: el coste de un `vault_write` frente al tamaño del vault.

Lo que se fija, con dos vaults pequeños y en serie:

- **La cascada**: por nota escrita, `search-index.json` se reescribe como mucho
  dos veces y `graph.json` una; las lecturas de frontmatter crecen como mucho
  en lineal con el vault (hoy, el inventario de nombres de la sección). Son
  cuentas, no reloj: no dependen de la máquina.
- **El tamaño declarado** (`VAULT_ESCALA_NOTAS`): el tiempo de una escritura,
  extrapolado en lineal desde el vault mayor, cabe en `VAULT_TOOL_TIMEOUT`.
  Medido «mejor de 3»; un coste superlineal lo delata la cascada, que va antes.
"""

import json
import time
from pathlib import Path

import pytest

from vault.kernel import entorno

CUERPO = ("Cuerpo suficiente para el control de calidad de la nota.\n"
          "Segunda línea con contenido real.\nTercera línea con detalle.\n")
PEQUENO, GRANDE = 40, 160


def _vault(raiz: Path, n: int, monkeypatch) -> Path:
    import vault_io
    from vault.indices.reconstruccion import ServicioReindex
    from vault.indices.repositorio import RepositorioIndices
    from vault.kernel import construir
    from vault_lib import parse_frontmatter

    for c in ("00_System", "07_Knowledge", "99_Index"):
        (raiz / c).mkdir(parents=True)
    for i in range(n):
        (raiz / "07_Knowledge" / f"previa-{i}.md").write_text(
            f"---\ntitle: previa {i}\ntags: [t]\n---\n{CUERPO}", encoding="utf-8")
    monkeypatch.setenv("VAULT_ROOT", str(raiz))
    monkeypatch.setenv("VAULT_AGENT", "test")
    vault_io.set_vault_root(raiz)
    ServicioReindex(RepositorioIndices(construir(raiz)), parse_frontmatter).reconstruir()
    return raiz


def _medir(raiz: Path, n: int, monkeypatch, escrituras: int = 3):
    import vault_fs
    import vault_write
    from vault.kernel import frontmatter_parsing

    _vault(raiz, n, monkeypatch)
    assert vault_write.vault_write("07_Knowledge", "Calentar", CUERPO, tags=["t"])["ok"]

    parseos, ficheros = [], {}
    cargar, escribir = frontmatter_parsing._cargar_bloque, vault_fs.escritura_atomica

    def contado_cargar(bloque):
        parseos.append(1)
        return cargar(bloque)

    def contada_escritura(ruta, *a, **kw):
        ficheros[Path(ruta).name] = ficheros.get(Path(ruta).name, 0) + 1
        return escribir(ruta, *a, **kw)

    tiempos = []
    with monkeypatch.context() as m:
        m.setattr(frontmatter_parsing, "_cargar_bloque", contado_cargar)
        m.setattr(vault_fs, "escritura_atomica", contada_escritura)
        for i in range(escrituras):
            t = time.perf_counter()
            assert vault_write.vault_write("07_Knowledge", f"Medida {i}", CUERPO, tags=["t"])["ok"]
            tiempos.append(time.perf_counter() - t)
    return {"parseos": len(parseos) / escrituras,
            "indice": ficheros.get("search-index.json", 0) / escrituras,
            "grafo": ficheros.get("graph.json", 0) / escrituras,
            "segundos": min(tiempos)}


@pytest.fixture(scope="module")
def medidas(tmp_path_factory):
    mp = pytest.MonkeyPatch()
    try:
        return {n: _medir(tmp_path_factory.mktemp(f"escala{n}"), n, mp) for n in (PEQUENO, GRANDE)}
    finally:
        mp.undo()


def test_el_indice_y_el_grafo_se_reescriben_un_numero_fijo_de_veces(medidas):
    for n, m in medidas.items():
        assert m["indice"] <= 2, (n, m)
        assert m["grafo"] <= 1, (n, m)


def test_las_lecturas_de_frontmatter_crecen_como_mucho_en_lineal(medidas):
    p, g = medidas[PEQUENO]["parseos"], medidas[GRANDE]["parseos"]
    assert g <= 2 * GRANDE + 40, medidas
    # La pendiente entre los dos tamaños, no solo el valor: cuadrático la dispara.
    assert (g - p) / (GRANDE - PEQUENO) <= 2.0, medidas


def test_el_tamano_declarado_cabe_en_el_timeout(medidas):
    declarado = entorno.leer("VAULT_ESCALA_NOTAS")
    timeout = entorno.leer("VAULT_TOOL_TIMEOUT")
    m = medidas[GRANDE]
    extrapolado = m["segundos"] / GRANDE * declarado

    assert extrapolado < timeout, json.dumps({**m, "extrapolado": extrapolado,
                                              "declarado": declarado, "timeout": timeout})
