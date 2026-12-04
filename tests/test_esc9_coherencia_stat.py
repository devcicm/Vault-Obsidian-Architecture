"""ESC-9 D2 (ADR-0023): la coherencia del índice no rehashea lo que no cambió.

`vault_search` comprobaba la coherencia en cada consulta y hasheaba todas las
notas (~295 de ~440 ms), porque la caché de huellas solo duraba un proceso. El
índice guarda ahora, junto a `content_hash`, la identidad `stat` con la que se
midió (`content_stat`), y `coherencia_indice` solo lee las notas cuyo `stat`
cambió o es demasiado reciente para fiarse (el «racy git»).
`VAULT_COHERENCIA_ESTRICTA=1` vuelve a rehashear todo.
"""

import os
import time

import pytest

_HACE_UNA_HORA_NS = time.time_ns() - 3600 * 10**9


@pytest.fixture(autouse=True)
def _sin_cache_de_proceso(monkeypatch):
    # La caché `_HUELLAS` del proceso taparía si se leyó o no la nota.
    from vault.indices import coherencia
    monkeypatch.setattr(coherencia, "_HUELLAS", {})
    monkeypatch.delenv("VAULT_COHERENCIA_ESTRICTA", raising=False)


def _indice(tmp_path, antigua=True):
    from vault.indices.reconstruccion import ServicioReindex
    from vault.indices.repositorio import RepositorioIndices
    from vault.kernel import construir

    raiz = tmp_path / "vault"
    (raiz / "07_Knowledge").mkdir(parents=True)
    (raiz / "99_Index").mkdir()
    nota = raiz / "07_Knowledge" / "nota.md"
    nota.write_text("original", encoding="utf-8")
    if antigua:
        os.utime(nota, ns=(_HACE_UNA_HORA_NS, _HACE_UNA_HORA_NS))
    repo = RepositorioIndices(construir(raiz))
    ServicioReindex(repo, lambda _: {}).reconstruir()
    return repo, nota


def _lecturas(monkeypatch, nota):
    lecturas = []
    original = type(nota).read_bytes

    def contada(ruta, *a, **kw):
        if ruta == nota:
            lecturas.append(ruta)
        return original(ruta, *a, **kw)

    monkeypatch.setattr(type(nota), "read_bytes", contada)
    return lecturas


def _fila(repo):
    import json
    return json.loads(repo.indice_busqueda.read_text(encoding="utf-8"))["notes"][0]


def test_el_indice_guarda_la_identidad_stat_de_la_huella(tmp_path):
    from vault.indices.coherencia import identidad_stat

    repo, nota = _indice(tmp_path)
    fila = _fila(repo)
    assert len(fila["content_hash"]) == 64
    assert fila["content_stat"] == list(identidad_stat(nota.stat()))


def test_con_el_mismo_stat_no_lee_la_nota(tmp_path, monkeypatch):
    from vault.indices.coherencia import coherencia_indice

    repo, nota = _indice(tmp_path)
    lecturas = _lecturas(monkeypatch, nota)

    assert coherencia_indice(repo)["status"] == "index_ok"
    assert lecturas == []


def test_el_modo_estricto_rehashea_aunque_el_stat_coincida(tmp_path, monkeypatch):
    from vault.indices.coherencia import coherencia_indice

    repo, nota = _indice(tmp_path)
    lecturas = _lecturas(monkeypatch, nota)
    monkeypatch.setenv("VAULT_COHERENCIA_ESTRICTA", "1")

    assert coherencia_indice(repo)["status"] == "index_ok"
    assert len(lecturas) == 1


def test_una_nota_reescrita_se_detecta(tmp_path):
    from vault.indices.coherencia import coherencia_indice

    repo, nota = _indice(tmp_path)
    nota.write_text("otro contenido", encoding="utf-8")

    r = coherencia_indice(repo)
    assert r["status"] == "index_stale" and r["modified_in_index"] == ["07_Knowledge/nota.md"]


def test_mismo_tamano_y_mtime_restaurado_lo_detecta_el_modo_estricto(tmp_path, monkeypatch):
    """El coste aceptado de D2: una reescritura que conserva el `stat` entero.

    En Linux cambiar los bytes mueve `ctime` y basta el modo normal; en Windows
    `ctime` es la creación y solo el modo estricto lo ve. El test fija lo
    que vale en ambos: el estricto lo detecta siempre.
    """
    from vault.indices.coherencia import coherencia_indice

    repo, nota = _indice(tmp_path)
    nota.write_text("ORIGINAL", encoding="utf-8")  # mismo tamaño
    os.utime(nota, ns=(_HACE_UNA_HORA_NS, _HACE_UNA_HORA_NS))
    monkeypatch.setenv("VAULT_COHERENCIA_ESTRICTA", "1")

    assert coherencia_indice(repo)["status"] == "index_stale"


def test_una_nota_reciente_se_rehashea_aunque_el_stat_coincida(tmp_path, monkeypatch):
    """Racy git: escrita en el mismo tic que el índice, el `stat` no basta."""
    from vault.indices.coherencia import coherencia_indice

    repo, nota = _indice(tmp_path, antigua=False)
    lecturas = _lecturas(monkeypatch, nota)

    assert coherencia_indice(repo)["status"] == "index_ok"
    assert len(lecturas) == 1


def test_un_indice_anterior_sin_content_stat_se_rehashea(tmp_path, monkeypatch):
    import json

    from vault.indices.coherencia import coherencia_indice

    repo, nota = _indice(tmp_path)
    datos = json.loads(repo.indice_busqueda.read_text(encoding="utf-8"))
    for fila in datos["notes"]:
        fila.pop("content_stat")
    repo.indice_busqueda.write_text(json.dumps(datos), encoding="utf-8")
    lecturas = _lecturas(monkeypatch, nota)

    assert coherencia_indice(repo)["status"] == "index_ok"
    assert len(lecturas) == 1
