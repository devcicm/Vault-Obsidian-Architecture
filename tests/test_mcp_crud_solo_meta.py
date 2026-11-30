"""E-17: actualizar solo el frontmatter por MCP (auditoría como consumidor, 2026-11-29).

`vault_write` sin `content` reescribe el frontmatter de una nota existente y
conserva cuerpo y tags (CRUD-4). La CLI lo admitía; por MCP, primero el
catálogo exigía `title + content` (`INVALID_ARGS`) y después el guard
`tagCompleteness` del servidor exigía `tags` (`GUARD_CHAIN_FAILED`).
Se mide con una sesión JSON-RPC real (AP-44).
"""

import json
import shutil

import pytest

from test_mcp_runner import SesionMCP, _init_vault

CUERPO = "\n".join(f"Línea {i} de una nota con cuerpo suficiente." for i in range(4))

pytestmark = pytest.mark.skipif(
    shutil.which("node") is None, reason="el servidor MCP necesita Node en el PATH"
)


@pytest.fixture(scope="module")
def sesion(tmp_path_factory):
    vault = _init_vault(tmp_path_factory.mktemp("mcpmeta") / "vault")
    s = SesionMCP(vault)
    yield vault, s
    s.cerrar()


def _envelope(respuesta) -> dict:
    return json.loads(respuesta["result"]["content"][0]["text"])


def test_solo_meta_por_mcp_conserva_cuerpo_y_tags(sesion):
    vault, s = sesion
    creada = _envelope(s.llamar("vault_write", {
        "folder": "07_Knowledge", "title": "Nota Meta", "content": CUERPO,
        "tags": ["demo"], "meta": {"agent": "pytest", "owner": "ivan"}}))
    assert creada["ok"], creada

    env = _envelope(s.llamar("vault_write", {
        "folder": "07_Knowledge", "title": "Nota Meta",
        "meta": {"agent": "pytest", "status": "reviewed"}}))
    assert env["ok"], env
    texto = (vault / "07_Knowledge" / "nota-meta.md").read_text(encoding="utf-8")
    assert "status: reviewed" in texto and "owner: ivan" in texto
    assert "Línea 0 de una nota" in texto and "demo" in texto


def test_nota_nueva_sin_content_sigue_rechazada(sesion):
    _, s = sesion
    env = _envelope(s.llamar("vault_write", {
        "folder": "07_Knowledge", "title": "No Existe", "meta": {"agent": "pytest"}}))
    assert env["ok"] is False and env["error_code"] == "MISSING_REQUIRED_ARG", env
