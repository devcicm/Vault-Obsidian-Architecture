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
