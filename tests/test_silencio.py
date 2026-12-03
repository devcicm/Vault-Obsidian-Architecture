"""RDD-23 (ADR-0019 C): un `except` que omite en silencio deja rastro o declara su motivo."""

import ast

import pytest

import vault_silencio


def _handlers(codigo):
    lineas = codigo.splitlines()
    return [(h, lineas) for h in ast.walk(ast.parse(codigo)) if isinstance(h, ast.ExceptHandler)]


@pytest.mark.parametrize("cuerpo", [
    "pass", "continue", "return", "return None", "return []", "return {}", "return ''", "...",
])
def test_un_cuerpo_vacio_es_silencioso(cuerpo):
    codigo = (f"def g():\n    for x in y:\n        try:\n            f()\n"
              f"        except OSError:\n            {cuerpo}\n")
    (h, _), = _handlers(codigo)
    assert vault_silencio.silencioso(h)


@pytest.mark.parametrize("cuerpo", [
    "ilegibles.append(x)", "return True", "raise", "avisos.append('x')", "return {'ok': False}",
])
def test_un_handler_que_deja_rastro_no_es_silencioso(cuerpo):
    codigo = (f"def g():\n    for x in y:\n        try:\n            f()\n"
              f"        except OSError:\n            {cuerpo}\n")
    (h, _), = _handlers(codigo)
    assert not vault_silencio.silencioso(h)


def test_el_motivo_se_declara_en_la_linea_del_except_o_del_cuerpo():
    en_except = "try:\n    f()\nexcept OSError:  # silencio: limpieza\n    pass\n"
    en_cuerpo = "try:\n    f()\nexcept OSError:\n    pass  # silencio: default\n"
    sin = "try:\n    f()\nexcept OSError:\n    pass\n"

    assert vault_silencio.motivo(*_handlers(en_except)[0]) == "limpieza"
    assert vault_silencio.motivo(*_handlers(en_cuerpo)[0]) == "default"
    assert vault_silencio.motivo(*_handlers(sin)[0]) == ""


def test_solo_exime_un_motivo_conocido_y_el_desconocido_se_reporta(tmp_path, monkeypatch):
    modulo = tmp_path / "modulo.py"
    modulo.write_text(
        "try:\n    f()\nexcept OSError:  # silencio: limpieza\n    pass\n"
        "try:\n    f()\nexcept KeyError:  # silencio: porque-si\n    pass\n"
        "try:\n    f()\nexcept ValueError:\n    pass\n"
        "try:\n    f()\nexcept TypeError:\n    avisos.append('x')\n", encoding="utf-8")
    monkeypatch.setattr(vault_silencio, "_medidos", lambda: [modulo])
    monkeypatch.setattr(vault_silencio, "clave_de_modulo", lambda p: "modulo")

    filas = vault_silencio.offenders()

    assert [f["catches"] for f in filas] == ["KeyError", "ValueError"]
    assert filas[0]["unknown_reason"] == "porque-si"
    assert "unknown_reason" not in filas[1]


def test_un_silencio_nuevo_no_pasa_y_congelarlo_exige_admitirlo(tmp_path, monkeypatch):
    modulo = tmp_path / "modulo.py"
    modulo.write_text("try:\n    f()\nexcept OSError:\n    pass\n", encoding="utf-8")
    monkeypatch.setattr(vault_silencio, "_medidos", lambda: [modulo])
    monkeypatch.setattr(vault_silencio, "clave_de_modulo", lambda p: "modulo")
    monkeypatch.setattr(vault_silencio, "BASELINE", tmp_path / "base.json")

    r = vault_silencio.check()
    assert not r["ok"] and r["new_sites"] == ["modulo:3"]
    assert not vault_silencio.freeze()["ok"]
    assert vault_silencio.freeze(admitir_nuevos=True)["frozen"] == 1
    assert vault_silencio.check()["ok"]

    modulo.write_text("try:\n    f()\nexcept OSError:  # silencio: limpieza\n    pass\n", encoding="utf-8")
    r = vault_silencio.check()
    assert r["ok"] and r["sites_total"] == 0 and len(r["resolved_since_baseline"]) == 1


def test_el_repo_no_tiene_silencios_nuevos_frente_a_la_baseline():
    r = vault_silencio.check()
    assert r["ok"], r["new_sites"]
    assert not r["unknown_reasons"], r["unknown_reasons"]



def test_freeze_y_check_a_la_vez_es_un_conflicto():
    from apoyo import correr_tool

    r = correr_tool("vault_silencio", "--freeze", "--check")
    assert r.codigo == 1
    assert r.envelope["error_code"] == "CONFLICTING_ARGS"
