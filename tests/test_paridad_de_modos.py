"""Paridad de modos: el ensayo no acepta lo que el modo real rechaza (F4, FLAG-001).

La ronda BuilderX (2026-11-30) encontró tres veces el mismo defecto: un modo
secundario de una tool no compartía el contrato del modo principal.

  - BUG-017 (H-BX-1): `vault_move --impact` respondía `ok` a un movimiento que
    el real rechazaba por CN-02.
  - BUG-020 (H-BX-5): `vault_quarantine --list` publicaba la ruta de origen y
    `--restore` no la aceptaba.
  - BUG-021 (H-BX-6): `vault_mermaid_check --path` daba rc 0 sobre un archivo
    roto que el modo árbol rechazaba.

Con tres casos la familia escala (skill vault-mejora-continua, etapa 3): este
test fija la regla para cada tool que expone un modo de ensayo. Cada caso es
una entrada que el modo real rechaza; todos los modos deben rechazarla con el
mismo `error_code`, y los modos de ensayo no deben tocar el disco.
"""

import json
from pathlib import Path

import pytest

from apoyo import correr_en_proceso as _correr


def correr_en_proceso(nombre, *argv, vault):
    return _correr(nombre, *argv, vault=vault, agente="pytest")

ANTES = "2026-01-01T00:00:00.000Z"


def _nota(tipo, cuerpo="cuerpo"):
    return "\n".join(["---", "title: n", "id: x", f"createdAt: {ANTES}",
                      f"updatedAt: {ANTES}", f"type: {tipo}", "---", "# n", "",
                      cuerpo, ""])


@pytest.fixture
def vault(tmp_path):
    root = tmp_path / "v"
    root.mkdir()
    assert correr_en_proceso("vault_init", vault=root).codigo == 0
    (root / "03_Decisions" / "d.md").write_text(_nota("decision"), encoding="utf-8")
    return root


def _foto(root: Path):
    """Contenido de las notas del usuario: lo que un ensayo no puede cambiar."""
    return {p.relative_to(root).as_posix(): p.read_bytes()
            for p in root.rglob("*.md")
            if not p.relative_to(root).parts[0].startswith((".", "99_Index", "00_System"))}


#: (tool, argv del modo real, [argv de cada modo de ensayo]).
#: Todos los argv describen una operación que el modo real rechaza.
CASOS = {
    # CN-02: mover una decisión a 07_Knowledge sin --type cambia su tipo.
    "move_cn02": ("vault_move",
                  ["--from", "03_Decisions/d.md", "--to", "07_Knowledge/d.md", "--json"],
                  [["--dry-run"], ["--impact"], ["--impact", "--dry-run"]]),
    # Borrar una nota que no existe.
    "delete_inexistente": ("vault_delete",
                           ["--path", "07_Knowledge/no-existe.md", "--reason", "paridad"],
                           [["--dry-run"]]),
}


@pytest.mark.parametrize("caso", sorted(CASOS))
def test_el_ensayo_rechaza_lo_que_el_modo_real_rechaza(vault, caso):
    tool, argv, ensayos = CASOS[caso]

    antes = _foto(vault)
    simulados = []
    for extra in ensayos:
        r = correr_en_proceso(tool, *argv, *extra, vault=vault)
        simulados.append((extra, r))
        assert _foto(vault) == antes, f"{tool} {extra} tocó el disco en un ensayo"

    real = correr_en_proceso(tool, *argv, vault=vault)
    assert real.envelope.get("ok") is False, (caso, real.envelope)
    assert real.codigo != 0, (caso, real.envelope)
    esperado = real.envelope.get("error_code")
    assert esperado, real.envelope
    # Un argv que argparse rechaza da el mismo código en todos los modos y deja
    # el test en verde sin haber probado el contrato (falso verde F10, 2026-11-30:
    # el caso CN-02 usaba `--source/--dest`, que `vault_move` no acepta).
    assert esperado != "INVALID_ARGS", f"{caso}: el argv no llega al contrato: {real.envelope}"

    for extra, r in simulados:
        env = r.envelope
        assert env.get("ok") is False, f"{tool} {extra} aceptó lo que el real rechaza: {env}"
        assert env.get("error_code") == esperado, (
            f"{tool} {extra} rechaza con {env.get('error_code')!r}; el real con {esperado!r}")
        assert r.codigo != 0, (tool, extra, env)


def test_mermaid_modo_archivo_y_modo_arbol_dan_el_mismo_veredicto(vault):
    roto = "```mermaid\nflowchart TD\n    A -->\n```\n"
    (vault / "06_Diagrams").mkdir(exist_ok=True)
    (vault / "06_Diagrams" / "roto.md").write_text(_nota("diagram", roto), encoding="utf-8")

    arbol = correr_en_proceso("vault_mermaid_check", "--json", vault=vault)
    archivo = correr_en_proceso("vault_mermaid_check", "--path", "06_Diagrams/roto.md", "--json",
                                vault=vault)
    for modo, r in (("árbol", arbol), ("--path", archivo)):
        assert r.envelope.get("ok") is False, (modo, r.envelope)
        assert r.codigo != 0, (modo, r.envelope)
        assert (r.envelope.get("total_errors") or 0) >= 1, (modo, r.envelope)


def test_toda_ruta_que_publica_list_la_acepta_restore(vault):
    """Lo que un modo publica como identidad, el otro lo acepta (BUG-020)."""
    (vault / "07_Knowledge").mkdir(exist_ok=True)
    for nombre in ("a", "b"):
        (vault / "07_Knowledge" / f"{nombre}.md").write_text(_nota("knowledge"), encoding="utf-8")
        add = correr_en_proceso("vault_quarantine", "--add", f"07_Knowledge/{nombre}.md",
                                "--reason", "paridad", vault=vault)
        assert add.envelope.get("ok"), add.envelope

    entradas = correr_en_proceso("vault_quarantine", "--list", vault=vault).envelope["entries"]
    assert len(entradas) == 2
    # `a` se devuelve por su ruta en cuarentena; `b`, por la de origen.
    for entrada, clave in zip(sorted(entradas, key=lambda e: e["origin"]), ("path", "origin")):
        r = correr_en_proceso("vault_quarantine", "--restore", entrada[clave], vault=vault)
        assert r.envelope.get("ok") is True, (clave, json.dumps(r.envelope, ensure_ascii=False))
        assert (vault / entrada["origin"]).is_file()
