"""S-01: `vault_init` escribe el registro maestro (`<VAULT_MASTER>/registry.json`).

Antes el registro solo se leía (`listar_ecosistema_baules`): nada en
producción llamaba a `registrar_baul_maestro`, así que un vault en ruta
propia no aparecía nunca en `vault_init --list` ni existía para el acceso
cruzado. Ahora:

- `--name` registra siempre (el vault ya vive en la casa);
- en ruta propia, `--register` lo registra como `external` (opt-in: escribe
  fuera del vault);
- sin ninguno de los dos, no se toca la casa;
- un conflicto de identidad no tumba el init, va a `degraded[]`.
"""

import json
from pathlib import Path

from apoyo import correr_tool, entorno


def _init(env, *args):
    proc = correr_tool("vault_init", "--no-audit", *args, env=env)
    lineas = [l for l in (proc.stdout or "").strip().splitlines() if l.strip()]
    texto = "\n".join(lineas)
    inicio = texto.find("{")
    assert proc.returncode == 0, (proc.stdout or "")[-600:] + (proc.stderr or "")[-600:]
    return json.loads(texto[inicio:])


def _env(tmp_path, vault=None):
    env = entorno(vault, quitar=() if vault else ("VAULT_ROOT", "VAULT_STRICT_ROOT"))
    env["VAULT_MASTER"] = str(tmp_path / "casa")
    return env


def _registro(tmp_path):
    return json.loads((tmp_path / "casa" / "registry.json").read_text(encoding="utf-8"))


def test_ruta_propia_con_register_queda_como_externo_y_se_lista(tmp_path):
    vault = tmp_path / "mi-vault"
    vault.mkdir()
    env = _env(tmp_path, vault)

    sobre = _init(env, "--register", "--no-git")
    assert sobre["registry"]["ok"] is True, sobre.get("registry")
    assert sobre["registry"]["origin"] == "external"

    entradas = _registro(tmp_path)["vaults"]
    assert [(e["name"], e["origin"]) for e in entradas] == [("mi-vault", "external")]
    assert Path(entradas[0]["path"]) == vault.resolve()

    # Idempotente: registrar dos veces no duplica ni falla.
    otra = _init(env, "--register", "--no-git")
    assert otra["registry"]["ok"] is True
    assert len(_registro(tmp_path)["vaults"]) == 1

    lista = _init(env, "--list")
    assert [v["name"] for v in lista["external_vaults"]] == ["mi-vault"]


def test_sin_register_no_se_toca_la_casa(tmp_path):
    vault = tmp_path / "suelto"
    vault.mkdir()
    sobre = _init(_env(tmp_path, vault), "--no-git")
    assert "registry" not in sobre
    assert not (tmp_path / "casa" / "registry.json").exists()


def test_name_registra_en_la_casa_como_master(tmp_path):
    sobre = _init(_env(tmp_path), "--name", "agente", "--no-git")
    assert sobre["registry"]["ok"] is True, sobre.get("registry")
    assert sobre["registry"]["origin"] == "master"
    assert [e["name"] for e in _registro(tmp_path)["vaults"]] == ["agente"]


def test_conflicto_de_identidad_va_a_degraded_sin_tumbar_el_init(tmp_path):
    from vault.kernel.acceso_baules import registrar_baul_maestro

    otro = tmp_path / "otro-sitio"
    otro.mkdir()
    registrar_baul_maestro("mi-vault", otro, casa=tmp_path / "casa")

    vault = tmp_path / "mi-vault"
    vault.mkdir()
    sobre = _init(_env(tmp_path, vault), "--register", "--no-git")
    assert sobre["ok"] is True
    assert sobre["registry"]["ok"] is False
    assert sobre["registry"]["error_code"] == "INVALID_INPUT"
    assert "Conflicto de identidad" in sobre["registry"]["message"]
    assert any(d["step"] == "registro_maestro" for d in sobre["degraded"])
    # El registro previo queda intacto.
    entradas = _registro(tmp_path)["vaults"]
    assert len(entradas) == 1 and Path(entradas[0]["path"]) == otro.resolve()
