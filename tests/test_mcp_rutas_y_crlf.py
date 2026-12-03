"""Tres arreglos del servidor MCP medidos el 2026-12-02.

- `assertWithinVault` comparaba rutas distinguiendo mayúsculas y con
  `raiz + sep`: en Windows bloqueaba `b:/vault` bajo `B:/Vault` y todo lo
  que colgara de una raíz de unidad (`B:/`).
- `vault_backup_base64` usaba la `label` como ruta: `../x` sacaba el backup
  del vault (AP-36).
- `buildStemPathMap` no casaba CRLF: de un bloque `aliases:` escrito en
  Windows solo indexaba el primer alias.
"""

import json
import re
import subprocess
from pathlib import Path

from test_backup_base64 import _llamar, vault  # noqa: F401  (fixture)
from test_mcp_guard_enlaces import _escribir
from test_mcp_runner import _init_vault

SERVIDOR = Path(__file__).resolve().parents[1] / "mcp" / "nodejs" / "vault-mcp-server.mjs"
BS = "\\"


def _dentro_de(casos, plataforma):
    fuente = SERVIDOR.read_text(encoding="utf-8")
    funcion = re.search(r"^function dentroDe\(.*?^}\n", fuente, re.S | re.M).group(0)
    sep = json.dumps(BS if plataforma == "win32" else "/")
    codigo = (f"const sep = {sep};\n"
              f"Object.defineProperty(process, 'platform', {{value: '{plataforma}'}});\n"
              f"{funcion}\nconsole.log(JSON.stringify({json.dumps(casos)}"
              ".map(([r, b]) => dentroDe(r, b))));")
    salida = subprocess.run(["node", "-e", codigo], capture_output=True, text=True,
                            encoding="utf-8", check=True)
    return json.loads(salida.stdout)


def _w(ruta):
    return ruta.replace("/", BS)


def test_dentro_de_en_windows_ignora_mayusculas_y_acepta_raiz_de_unidad():
    casos = [[_w("b:/vault/x.md"), _w("B:/Vault")], [_w("B:/x"), _w("B:/")],
             [_w("B:/Vault"), _w("B:/Vault")], [_w("B:/Vault2/x"), _w("B:/Vault")],
             [_w("C:/Vault/x"), _w("B:/Vault")]]
    assert _dentro_de(casos, "win32") == [True, True, True, False, False]


def test_dentro_de_en_posix_sigue_distinguiendo_mayusculas():
    casos = [["/v/x", "/v"], ["/V/x", "/v"], ["/x", "/"], ["/vv/x", "/v"]]
    assert _dentro_de(casos, "linux") == [True, False, True, False]


def test_una_label_con_ruta_no_saca_el_backup_del_vault(vault):  # noqa: F811
    env = _llamar(vault, "vault_backup_base64", {"label": "../../fuera"})
    assert env.get("ok") is not True, env
    assert not list(vault.parent.glob("**/fuera.b64zip.json"))
    assert not list(vault.parent.parent.glob("fuera.b64zip.json"))


def test_alias_en_bloque_con_crlf_se_indexan_todos(tmp_path):
    raiz = _init_vault(tmp_path / "vault")
    destino = raiz / "07_Knowledge" / "destino-real.md"
    destino.write_bytes(b"---\r\ntitle: Destino\r\naliases:\r\n  - primero\r\n"
                        b"  - segundo\r\n---\r\n# Destino\r\n")
    texto = _escribir(raiz, "Primera linea con contenido real para el guard.\n"
                            "Segunda linea que enlaza a [[segundo]] dentro del vault.\n"
                            "Tercera linea para que la nota no parezca vacia.\n")
    assert "note_not_found" not in texto, texto
