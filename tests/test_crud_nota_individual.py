"""CRUD de una nota individual (auditoría como consumidor, 2026-11-29).

Siete fallos medidos sobre un vault recién creado con `vault_init`:

- CRUD-1: `vault_undo --restore` de una nota borrada, sin `--version`, elegía
  el commit del borrado (sin contenido) y devolvía FILE_READ_ERROR.
- CRUD-2: reescribir con `vault_write` sin `--meta` perdía los campos propios
  del frontmatter (`owner`, CIA...).
- CRUD-3: `vault_delete` borraba `00_System/vault-hub.md` con ok:true.
- CRUD-4: no había actualización solo de frontmatter (`--content` obligatorio).
- CRUD-5: `--trash-only` anotaba `action: deleted` en el change-log.
- CRUD-6: `vault_read "Nota Alfa"` no encontraba la nota que ese título creó.
- CRUD-7: no había forma de negarse a borrar una nota enlazada.
"""

import json
from pathlib import Path

import pytest

from apoyo import correr_en_proceso, correr_tool

N = "07_Knowledge"
ALFA = f"{N}/nota-alfa.md"
_LINEAS = ("Segunda linea con un hecho verificable.", "Tercera linea con otro hecho.")
CUERPO = "".join(f"{x}\n" for x in ("Cuerpo alfa con dato.", *_LINEAS))
CUERPO_V2 = "".join(f"{x}\n" for x in ("Cuerpo v2.", "Cuerpo alfa con dato.", *_LINEAS))
CUERPO_BETA = "".join(f"{x}\n" for x in ("Beta enlaza [[nota-alfa]].", *_LINEAS))


@pytest.fixture
def vault(tmp_path):
    raiz = tmp_path / "vault"
    raiz.mkdir()
    assert correr_tool("vault_init", vault=raiz).codigo == 0
    return raiz


def _tool(vault, nombre, *argv):
    return correr_en_proceso(nombre, *argv, vault=vault, agente="pytest").envelope


def _alfa(vault, *extra):
    return _tool(vault, "vault_write", "--folder", N, "--title", "Nota Alfa",
                 "--tags", "t1", *extra)


def test_null_en_meta_quita_una_propiedad_heredada(vault):
    """Heredar lo propio (CRUD-2) dejaba sin salida un valor equivocado.

    Una nota escrita con `--shape reporte` por error conservaba
    `document_shape: reporte` en cada reescritura: omitirlo lo heredaba y la
    validación rechazaba `null`. Medido en vault-dev-codex el 2026-11-30.
    """
    assert _alfa(vault, "--content", CUERPO, "--shape", "reporte", "--meta",
                 '{"owner": "ivan", "cia_sensitivity": "restricted"}')["ok"]
    assert _alfa(vault, "--content", CUERPO_V2)["ok"]
    assert "document_shape: reporte" in (vault / ALFA).read_text(encoding="utf-8")

    env = _alfa(vault, "--content", CUERPO_V2, "--meta",
                '{"document_shape": null, "cia_sensitivity": null}')
    assert env["ok"], env
    texto = (vault / ALFA).read_text(encoding="utf-8")
    assert "document_shape" not in texto and "cia_sensitivity: restricted" not in texto
    assert "owner: ivan" in texto, "quitar un campo no arrastra a los demás"
    assert "shape_review" not in env

    # Lo que decide el write path no se quita por --meta.
    for campo in ("status", "type", "agent"):
        rechazo = _alfa(vault, "--content", CUERPO_V2, "--meta", json.dumps({campo: None}))
        assert rechazo["ok"] is False, (campo, rechazo)


def test_reescribir_conserva_campos_propios_y_solo_meta_conserva_cuerpo(vault):
    creada = _alfa(vault, "--content", CUERPO, "--meta",
                   '{"owner": "ivan", "cia_sensitivity": "restricted"}')
    assert creada["ok"], creada
    assert _alfa(vault, "--content", CUERPO_V2)["ok"]
    texto = (vault / ALFA).read_text(encoding="utf-8")
    assert "owner: ivan" in texto and "cia_sensitivity: restricted" in texto

    env = _tool(vault, "vault_write", "--folder", N, "--title", "Nota Alfa",
                "--meta", '{"status": "reviewed"}')
    assert env["ok"], env
    texto = (vault / ALFA).read_text(encoding="utf-8")
    assert "status: reviewed" in texto and "Cuerpo v2." in texto and "t1" in texto

    # El MCP publica la misma forma: `title` basta (E-17, medido por MCP).
    publicado = json.loads((Path(__file__).resolve().parents[1] / "mcp" / "nodejs"
                            / "tools-catalog.json").read_text(encoding="utf-8"))
    assert publicado["tools"]["vault_write"]["requires_one_of"] == [[["title"], ["scan-path"]]]

    sin_nota = _tool(vault, "vault_write", "--folder", N, "--title", "No Existe Aun")
    assert sin_nota["error_code"] == "MISSING_REQUIRED_ARG", sin_nota


def test_leer_por_titulo(vault):
    assert _alfa(vault, "--content", CUERPO)["ok"]
    env = _tool(vault, "vault_read", "--path", "Nota Alfa")
    assert env["ok"] and env["path"] == ALFA, env


def test_undo_sin_version_restaura_la_nota_borrada(vault):
    assert _alfa(vault, "--content", CUERPO)["ok"]
    assert _tool(vault, "vault_delete", "--path", ALFA, "--reason", "prueba")["ok"]
    env = _tool(vault, "vault_undo", "--restore", ALFA)
    assert env["ok"], env
    assert "Cuerpo alfa con dato." in (vault / ALFA).read_text(encoding="utf-8")


def test_nota_de_sistema_no_se_borra_ni_se_mueve(vault):
    env = _tool(vault, "vault_delete", "--path", "00_System/vault-hub.md", "--reason", "x")
    assert env["error_code"] == "DELETE_FORBIDDEN", env
    assert (vault / "00_System" / "vault-hub.md").is_file()


def test_papelera_se_anota_como_moved_y_enlazada_se_puede_proteger(vault):
    assert _alfa(vault, "--content", CUERPO)["ok"]
    assert _tool(vault, "vault_write", "--folder", N, "--title", "Nota Beta", "--tags", "t1",
                 "--content", CUERPO_BETA)["ok"]

    negado = _tool(vault, "vault_delete", "--path", ALFA, "--reason", "x", "--refuse-if-linked")
    assert negado["error_code"] == "DELETE_FORBIDDEN" and f"{N}/nota-beta.md" in negado["inbound_links"]
    assert (vault / ALFA).is_file()

    env = _tool(vault, "vault_delete", "--path", f"{N}/nota-beta.md", "--reason", "x", "--trash-only")
    assert env["ok"] and env["change_logged"] is True, env
    bitacora = (vault / "00_System" / ".change-log.jsonl").read_text(encoding="utf-8").splitlines()
    ultima = json.loads(bitacora[-1])
    assert ultima["action"] == "moved" and ultima["new_path"].startswith("20_Quarantine/"), ultima
