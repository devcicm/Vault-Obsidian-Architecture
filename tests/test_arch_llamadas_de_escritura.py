"""Qué cuenta como escribir, medido por AST (deuda #3, primera parte).

`_LLAMADAS_DE_ESCRITURA` era una lista de nombres de método. Incluía `replace`,
que también es `str.replace`, y `write_report`, que lee el ledger de
escrituras y no escribe nada. Las dos guardas que la usan —la frontera del
Meta-toolkit y la escritura sin lock tras un timeout— marcaban como escritura
cualquier `texto.replace("a", "b")`. Antes de decidir qué contexto puede
escribir dónde, la medida de «escribe» tiene que ser cierta.
"""

import ast
from pathlib import Path

import vault_arch  # noqa: E402


def _llamada(codigo: str):
    return vault_arch.llamada_de_escritura(ast.parse(codigo).body[0].value)


def test_str_replace_no_es_escribir():
    assert _llamada('"07_Knowledge/x".replace("x", "y")') is None
    assert _llamada('texto.replace("a", "b", 1)') is None
    # Medido en scripts/: trece de los quince `replace` de un argumento
    # que quedaban eran `datetime.replace(tzinfo=...)`.
    assert _llamada("dt.replace(tzinfo=UTC)") is None
    assert _llamada("tmp.replace(target=destino)") == "replace"


def test_path_replace_y_os_replace_si_lo_son():
    assert _llamada("tmp.replace(destino)") == "replace"
    assert _llamada("os.replace(tmp, destino)") == "replace"


def test_write_report_lee_el_ledger_y_no_escribe():
    assert _llamada("write_report()") is None
    assert _llamada("vault_ledger.write_report()") is None


def test_lo_que_escribe_sigue_contando():
    for codigo, nombre in (("p.write_text(t)", "write_text"),
                           ("atomic_write_text(p, t)", "atomic_write_text"),
                           ("shutil.rmtree(p)", "rmtree"),
                           ("p.mkdir(parents=True)", "mkdir")):
        assert _llamada(codigo) == nombre


def test_la_escritura_atomica_del_kernel_cuenta():
    """`vault.kernel.escritura.escritura_atomica` escribe; sin ella en la lista,
    `.review-ledger.jsonl` y `.tool-trace.json` no se veían (2026-12-02)."""
    assert _llamada("escritura_atomica(p, t)") == "escritura_atomica"
    assert _llamada("_escritura.escritura_atomica(p, t)") == "escritura_atomica"
    assert "escritura_atomica" in vault_arch._ESCRITURAS_POR_ARGUMENTO


def test_las_guardas_usan_el_predicado():
    """Una sola definición: las dos guardas no comparan nombres por su cuenta."""
    fuente = Path(vault_arch.__file__).read_text(encoding="utf-8")
    assert fuente.count("in _LLAMADAS_DE_ESCRITURA") == 1


def test_cli_que_importa_un_contexto_cruza(tmp_path, monkeypatch):
    """`cruces()` mira también el `from vault.<contexto>` de `cli/` (2026-12-02)."""
    falso = tmp_path / "registry.py"
    falso.write_text("from vault.indices import bm25  # noqa\n", encoding="utf-8")
    monkeypatch.setattr(vault_arch, "_modulos_cli", lambda: {"registry": falso})
    encontrados = [c for c in vault_arch.cruces() if c["from"] == "cli/registry"]
    assert {"from": "cli/registry", "from_context": "cli",
            "to": "vault/indices", "to_context": "indices"} in encontrados


def test_propiedades_de_sistema_entra_en_subpaquetes(tmp_path, monkeypatch):
    """Un repositorio en `vault/<ctx>/<sub>/` declara igual que uno de primer nivel."""
    sub = tmp_path / "grafo" / "interno"
    sub.mkdir(parents=True)
    (sub / "repositorio.py").write_text(
        f"CARPETA = {vault_arch.CARPETA_SISTEMA!r}\nFICHERO = 'algo-nuevo.json'\n"
        "class R:\n    def algo_nuevo(self):\n        return self.ctx.ruta(CARPETA, FICHERO)\n",
        encoding="utf-8")
    monkeypatch.setattr(vault_arch, "DOMINIO_DIR", tmp_path)
    props, duenos = vault_arch._propiedades_de_sistema()
    assert props == {"algo_nuevo": "algo-nuevo.json"}
    assert duenos == {"algo-nuevo.json": "grafo"}
