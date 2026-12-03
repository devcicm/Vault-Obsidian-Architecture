"""G4 y H3 de `docs/sdd/gaps.md` (2026-11-30).

G4: `vault_backup --keep N` rota las copias. Sin `--apply` es un ensayo; con
`--apply` borra las copias del registro más antiguas que las N últimas. Lo que
el registro no conoce no se toca.

H3: cualquier tool acepta `--quiet`. Con éxito no imprime nada; un fallo se
imprime siempre.
"""

import json

import pytest

from apoyo import correr_en_proceso as _correr


@pytest.fixture
def vault(tmp_path):
    v = tmp_path / "v"
    v.mkdir()
    assert _correr("vault_init", vault=v, agente="pytest").codigo == 0
    return v


def _tres_copias(vault):
    nota = vault / "07_Knowledge" / "nota.md"
    nota.parent.mkdir(parents=True, exist_ok=True)
    nombres = []
    for etiqueta in ("a", "b", "c"):
        nota.write_text(f"---\ntitle: Nota\n---\n\n{etiqueta}\n", encoding="utf-8")
        r = _correr("vault_backup", "--label", etiqueta, vault=vault, agente="pytest")
        assert r.codigo == 0 and not r.envelope.get("unchanged"), r.envelope
        nombres.append(r.envelope["name"])
    return nombres


def _registro(vault):
    datos = json.loads((vault / "vault-backups" / ".backup-registry.json")
                       .read_text(encoding="utf-8"))
    return [b["name"] for b in datos["backups"]]


def test_el_ensayo_no_borra_y_apply_borra_solo_las_viejas(vault):
    a, b, c = _tres_copias(vault)
    ajena = vault / "vault-backups" / "copia-a-mano"
    ajena.mkdir()

    r = _correr("vault_backup", "--keep", "2", vault=vault, agente="pytest")
    assert r.codigo == 0, r.envelope
    assert r.envelope["would_remove"] == [a] and r.envelope["applied"] is False
    assert (vault / "vault-backups" / a).is_dir() and len(_registro(vault)) == 3

    r = _correr("vault_backup", "--keep", "2", "--apply", vault=vault, agente="pytest")
    assert r.codigo == 0, r.envelope
    assert r.envelope["removed"] == [a]
    assert not (vault / "vault-backups" / a).exists()
    assert (vault / "vault-backups" / b).is_dir() and (vault / "vault-backups" / c).is_dir()
    assert set(_registro(vault)) == {b, c}
    assert ajena.is_dir(), "lo que el registro no conoce no se borra"


@pytest.mark.parametrize("argv", [
    ("--keep", "0"),
    ("--apply",),
])
def test_usos_invalidos_de_la_rotacion(vault, argv):
    assert _correr("vault_backup", *argv, vault=vault, agente="pytest").codigo != 0


def test_keep_no_se_combina_con_verify(vault):
    r = _correr("vault_backup", "--keep", "1", "--verify", "x", vault=vault, agente="pytest")
    assert r.codigo != 0 and r.envelope["error_code"] == "CONFLICTING_ARGS"


def test_quiet_calla_el_exito_y_no_el_fallo(vault):
    r = _correr("vault_backup", "--keep", "3", "--quiet", vault=vault, agente="pytest")
    assert r.codigo == 0 and r.stdout.strip() == ""

    r = _correr("vault_backup", "--verify", "no-existe", "--quiet", vault=vault, agente="pytest")
    assert r.codigo != 0
    assert r.envelope["ok"] is False
