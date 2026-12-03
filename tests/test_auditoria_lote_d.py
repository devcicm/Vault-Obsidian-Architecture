"""Lote D de la auditoría del 2026-12-03: coste O(N) en cada lectura.

ESC-10  el mapa de stems del servidor MCP recorría `vault-backups/`, `.trash`
        y `.history`, y daba por bueno un `[[enlace]]` que solo existía en una
        copia congelada. Python (`vault_io.SNAPSHOT_DIRS`) ya las excluía.
"""

import pytest

from test_mcp_runner import SesionMCP, _init_vault

_CONTENIDO = (
    "Primera línea de contenido real para el guard de longitud.\n"
    "Segunda línea que enlaza a [[destino-congelado]] dentro del vault.\n"
    "Tercera línea para que la nota no parezca un esqueleto vacío.\n"
)


def _escribir(vault):
    s = SesionMCP(vault)
    try:
        r = s.llamar("vault_write", {
            "title": "Nota que enlaza", "folder": "07_Knowledge", "content": _CONTENIDO,
            "tags": ["prueba"], "agent": "pytest",
        })
    finally:
        s.cerrar()
    return r["result"]["content"][0]["text"]


@pytest.mark.parametrize("copia", [
    "vault-backups/2026-12-01/07_Knowledge",
    ".trash",
    ".history/07_Knowledge",
])
def test_un_enlace_que_solo_vive_en_una_instantanea_no_resuelve(tmp_path, copia):
    vault = _init_vault(tmp_path / "vault")
    (vault / copia).mkdir(parents=True)
    (vault / copia / "destino-congelado.md").write_text("# Copia\n", encoding="utf-8")

    texto = _escribir(vault)

    assert "note_not_found" in texto, texto


# ── ESC-2/9 ──────────────────────────────────────────────────────────────────

def _indice(tmp_path):
    from vault.indices.reconstruccion import ServicioReindex
    from vault.indices.repositorio import RepositorioIndices
    from vault.kernel import construir

    raiz = tmp_path / "vault"
    (raiz / "07_Knowledge").mkdir(parents=True)
    (raiz / "99_Index").mkdir()
    nota = raiz / "07_Knowledge" / "nota.md"
    nota.write_text("original", encoding="utf-8")
    repo = RepositorioIndices(construir(raiz))
    ServicioReindex(repo, lambda _: {}).reconstruir()
    return repo, nota


def _contar_lecturas(monkeypatch, nota):
    lecturas = []
    original = type(nota).read_bytes

    def contada(ruta, *a, **kw):
        if ruta == nota:
            lecturas.append(ruta)
        return original(ruta, *a, **kw)

    monkeypatch.setattr(type(nota), "read_bytes", contada)
    return lecturas


def test_una_segunda_consulta_no_vuelve_a_hashear_lo_que_no_cambio(tmp_path, monkeypatch):
    from vault.indices.coherencia import coherencia_indice

    repo, nota = _indice(tmp_path)
    lecturas = _contar_lecturas(monkeypatch, nota)

    assert coherencia_indice(repo)["status"] == "index_ok"
    assert coherencia_indice(repo)["status"] == "index_ok"

    assert len(lecturas) == 1


def test_una_nota_reescrita_invalida_la_huella_guardada(tmp_path):
    from vault.indices.coherencia import coherencia_indice

    repo, nota = _indice(tmp_path)
    assert coherencia_indice(repo)["status"] == "index_ok"

    nota.write_text("otro contenido", encoding="utf-8")

    r = coherencia_indice(repo)
    assert r["status"] == "index_stale" and r["modified_in_index"] == ["07_Knowledge/nota.md"]
