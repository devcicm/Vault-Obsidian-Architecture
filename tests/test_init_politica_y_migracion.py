"""S-08: la política de acceso entre baúles y la migración verificada, con entrada.

`vault.kernel.acceso_baules` evaluaba la política fail-closed (y el MCP con
su paridad JS), pero crearla, concederla o revocarla exigía editar
`00_System/access-policy.json` a mano, y `verificar_migracion_baul` no tenía
llamador. Ahora las dos cosas entran por `vault_init`:

- `--access-policy show|init|validate|grant|revoke` sobre la política del
  vault propio; toda escritura se valida antes de tocar disco;
- `--migrate-to DEST [--execute]`: plan o copia verificada por SHA-256 que
  actualiza el registro maestro y no borra el origen.
"""

import json
from pathlib import Path

from apoyo import correr_tool, entorno

POLITICA = "00_System/access-policy.json"


def _vault(tmp_path, nombre="destino"):
    v = tmp_path / nombre
    (v / "00_System").mkdir(parents=True)
    (v / "99_Index").mkdir()
    (v / "03_Decisions").mkdir()
    (v / "03_Decisions" / "adr-001.md").write_text(
        "---\ntitle: ADR 1\ncia_sensitivity: internal\n---\nDecidimos algo.\n", encoding="utf-8")
    return v


def _init(tmp_path, vault, *args, codigo=0):
    env = entorno(vault)
    env["VAULT_MASTER"] = str(tmp_path / "casa")
    proc = correr_tool("vault_init", *args, env=env)
    texto = (proc.stdout or "").strip()
    assert proc.returncode == codigo, texto[-800:] + (proc.stderr or "")[-600:]
    return json.loads(texto[texto.find("{"):])


def test_politica_de_ida_y_vuelta_la_respeta_el_motor(tmp_path):
    from vault.kernel.acceso_baules import Principal, evaluar_acceso_cruzado

    v = _vault(tmp_path)
    show = _init(tmp_path, v, "--access-policy", "show")
    assert show["exists"] is False and show["effective_default"] == "deny"

    hecho = _init(tmp_path, v, "--access-policy", "init")
    assert hecho["written"] == 1
    assert json.loads((v / POLITICA).read_text(encoding="utf-8"))["default"] == "deny"
    # init no pisa
    assert _init(tmp_path, v, "--access-policy", "init")["already_exists"] is True

    grant = json.dumps({"principal": {"vault": "origen", "roles": ["lector"]},
                        "max_sensitivity": "internal", "allowed_sections": ["03_Decisions"]})
    g = _init(tmp_path, v, "--access-policy", "grant", "--grant", grant)
    assert g["written"] == 1 and g["grants"] == 1
    # El mismo vault sustituye su grant, no lo duplica.
    assert _init(tmp_path, v, "--access-policy", "grant", "--grant", grant)["grants"] == 1
    assert _init(tmp_path, v, "--access-policy", "validate")["valid"] is True

    quien = Principal(vault="origen", role="lector")
    si = evaluar_acceso_cruzado(quien, v, ruta_nota="03_Decisions/adr-001.md")
    assert si["allowed"] is True and si["reason"] == "grant_matched"
    no = evaluar_acceso_cruzado(quien, v, ruta_nota="00_System/x.md")
    assert no["allowed"] is False

    r = _init(tmp_path, v, "--access-policy", "revoke", "--revoke-vault", "origen")
    assert r["revoked"] is True and r["grants"] == 0
    tras = evaluar_acceso_cruzado(quien, v, ruta_nota="03_Decisions/adr-001.md")
    assert tras["allowed"] is False


def test_grant_invalido_no_llega_a_disco(tmp_path):
    v = _vault(tmp_path)
    comodin = json.dumps({"principal": {"vault": "*", "roles": ["lector"]}})
    fallo = _init(tmp_path, v, "--access-policy", "grant", "--grant", comodin, codigo=1)
    assert fallo["ok"] is False and "wildcard" in json.dumps(fallo, ensure_ascii=False)
    escritura = json.dumps({"principal": {"vault": "otro", "roles": ["lector"]}, "mode": "read_write"})
    _init(tmp_path, v, "--access-policy", "grant", "--grant", escritura, codigo=1)
    a_si_mismo = json.dumps({"principal": {"vault": v.name, "roles": ["lector"]}})
    _init(tmp_path, v, "--access-policy", "grant", "--grant", a_si_mismo, codigo=1)
    _init(tmp_path, v, "--access-policy", "grant", "--grant", "{no es json", codigo=1)
    assert not (v / POLITICA).exists()


def test_validate_denuncia_una_politica_editada_a_mano(tmp_path):
    v = _vault(tmp_path)
    (v / POLITICA).write_text(json.dumps({"schema_version": 1, "default": "allow", "grants": []}),
                              encoding="utf-8")
    sobre = _init(tmp_path, v, "--access-policy", "validate", codigo=1)
    assert sobre["valid"] is False and any("deny" in e for e in sobre["errors"])
    # Y no se modifica encima de una inválida.
    grant = json.dumps({"principal": {"vault": "otro", "roles": ["lector"]}})
    _init(tmp_path, v, "--access-policy", "grant", "--grant", grant, codigo=1)
    assert json.loads((v / POLITICA).read_text(encoding="utf-8"))["default"] == "allow"


def test_migracion_planifica_copia_verifica_y_registra_sin_borrar(tmp_path):
    v = _vault(tmp_path, "viejo")
    nuevo = tmp_path / "nuevo-sitio" / "viejo"

    plan = _init(tmp_path, v, "--migrate-to", str(nuevo))
    assert plan["executed"] is False and plan["files_count"] >= 1
    assert not nuevo.exists()

    hecho = _init(tmp_path, v, "--migrate-to", str(nuevo), "--execute")
    assert hecho["verified"] is True and hecho["registry_updated"] is True
    assert (nuevo / "03_Decisions" / "adr-001.md").is_file()
    assert (v / "03_Decisions" / "adr-001.md").is_file(), "el origen no se borra"

    registro = json.loads((tmp_path / "casa" / "registry.json").read_text(encoding="utf-8"))
    entrada = registro["vaults"][0]
    assert Path(entrada["path"]) == nuevo.resolve()
    assert Path(entrada["previous_path"]) == v.resolve()

    # Un destino ya poblado se rechaza.
    otra = _init(tmp_path, v, "--migrate-to", str(nuevo), codigo=1)
    assert otra["error_code"] == "VAULT_EXISTS", otra


#: Test de cierre del proceso P-16 del inventario de procesos (ADR-0016, B).
PROCESOS = ("P-16",)
