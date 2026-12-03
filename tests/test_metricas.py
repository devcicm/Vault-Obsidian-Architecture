"""Métricas de desarrollo y de producto con objetivo, dueño y tendencia.

Hasta 2026-10-14 el repo medía su deuda —quince baselines con objetivo— pero
no su proceso ni su producto: cuánto tarda la suite, cuántos fallos destapa
cada ronda, qué tal le va al agente del banco. Esas cifras se ejecutaban, se
leían en un log y se perdían. `vault_metricas` las registra con el mismo
contrato de plazo que las baselines (`vault_baseline.validar_plazo`) y guarda
cada observación con el commit que la produjo, para que la tendencia no
dependa de la memoria de nadie.
"""

import json
from datetime import date
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent

import vault_gate as gate  # noqa: E402
import vault_metricas as vm  # noqa: E402


def test_toda_metrica_declara_tipo_sentido_origen_y_compromiso():
    ids = [m["id"] for m in vm.METRICAS]
    assert len(ids) == len(set(ids))
    for m in vm.METRICAS:
        assert m["tipo"] in vm.TIPOS, m["id"]
        assert m["sentido"] in vm.SENTIDOS, m["id"]
        assert m["origen"] in vm.ORIGENES, m["id"]
        assert m["que"] and m["fuente"], m["id"]
        assert vm.problemas_de_registro(m) == [], m["id"]


def test_hay_metricas_de_desarrollo_y_de_producto():
    tipos = {m["tipo"] for m in vm.METRICAS}
    assert tipos == set(vm.TIPOS)


def test_cada_calculada_tiene_calculo_y_devuelve_un_numero():
    for m in vm.METRICAS:
        if m["origen"] != "calculada":
            continue
        valor = vm.CALCULOS[m["id"]]()
        assert isinstance(valor, (int, float)), m["id"]


def test_el_check_del_repo_sale_verde():
    r = vm.check()
    assert r["ok"], r["problems"]


def test_un_objetivo_sin_dueno_es_un_problema_de_registro():
    m = {"id": "x", "tipo": "desarrollo", "sentido": "menor", "origen": "observada",
         "que": "q", "fuente": "f", "unidad": "u",
         "objetivo": {"valor": 0, "fecha_limite": "2027-01-01", "cadencia_dias": 30}}
    assert any("dueno" in p for p in vm.problemas_de_registro(m))


def test_sin_objetivo_ni_motivo_es_un_problema():
    m = {"id": "x", "tipo": "desarrollo", "sentido": "menor", "origen": "observada",
         "que": "q", "fuente": "f", "unidad": "u"}
    assert vm.problemas_de_registro(m)


@pytest.mark.parametrize("sentido,valor,meta,esperado", [
    ("menor", 3, 5, "cumple"), ("menor", 6, 5, "en_plazo"),
    ("mayor", 0.95, 0.9, "cumple"), ("mayor", 0.8, 0.9, "en_plazo"),
])
def test_el_estado_respeta_el_sentido(sentido, valor, meta, esperado):
    m = {"sentido": sentido, "objetivo": {"valor": meta, "fecha_limite": "2027-01-01",
                                          "cadencia_dias": 30, "dueno": "d"}}
    assert vm.estado(m, valor, hoy=date(2026, 10, 14))["estado"] == esperado


def test_fuera_de_fecha_y_sin_cumplir_es_vencido():
    m = {"sentido": "menor", "objetivo": {"valor": 0, "fecha_limite": "2026-01-01",
                                          "cadencia_dias": 30, "dueno": "d"}}
    assert vm.estado(m, 2, hoy=date(2026, 10, 14))["estado"] == "vencido"


def test_sin_observaciones_no_sale_como_cumplida():
    m = {"sentido": "menor", "objetivo": {"valor": 0, "fecha_limite": "2027-01-01",
                                          "cadencia_dias": 30, "dueno": "d"}}
    assert vm.estado(m, None)["estado"] == "sin_observar"


def test_el_resumen_de_pytest_se_lee_con_fallos_y_duracion():
    linea = "================= 3 failed, 5507 passed in 4133.59s (1:08:53) ================="
    assert vm.leer_resumen_pytest(linea) == {
        "suite_fallos": 3, "suite_tests": 5510, "suite_duracion_s": 4133.59}
    verde = "====================== 5530 passed in 4338.98s (1:12:18) ======================"
    assert vm.leer_resumen_pytest(verde)["suite_fallos"] == 0


def test_un_log_sin_resumen_no_se_lee_como_cero_fallos():
    with pytest.raises(ValueError):
        vm.leer_resumen_pytest("rc=0\n")


def test_una_observacion_con_commit_inexistente_es_un_problema(monkeypatch):
    monkeypatch.setattr(vm, "_observaciones", lambda: [
        {"metrica": "suite_fallos", "valor": 0, "commit": "0000000", "fecha": "2026-10-14",
         "fuente": "test"}])
    kinds = {p["kind"] for p in vm.check()["problems"]}
    assert "observacion_sin_commit" in kinds


def test_una_observacion_borrada_respecto_de_head_es_un_problema(monkeypatch):
    previa = {"metrica": "suite_fallos", "valor": 0, "commit": "df0ff4d",
              "fecha": "2026-10-14", "fuente": "test"}
    monkeypatch.setattr(vm, "_observaciones_en_head", lambda: [previa])
    monkeypatch.setattr(vm, "_observaciones", lambda: [])
    kinds = {p["kind"] for p in vm.check()["problems"]}
    assert "observacion_borrada" in kinds


def test_una_observacion_de_metrica_desconocida_es_un_problema(monkeypatch):
    monkeypatch.setattr(vm, "_observaciones", lambda: [
        {"metrica": "no_existe", "valor": 1, "commit": "df0ff4d", "fecha": "2026-10-14",
         "fuente": "test"}])
    kinds = {p["kind"] for p in vm.check()["problems"]}
    assert "observacion_de_metrica_desconocida" in kinds


def test_registrar_escribe_y_lo_dice(tmp_path, monkeypatch):
    destino = tmp_path / "obs.json"
    monkeypatch.setattr(vm, "OBSERVACIONES", destino)
    r = vm.registrar([{"metrica": "suite_fallos", "valor": 0}], commit="df0ff4d",
                     fuente="test", hoy=date(2026, 10, 14))
    assert r["ok"] and r["registradas"] == 1
    datos = json.loads(destino.read_text(encoding="utf-8"))
    assert datos["observaciones"][0]["commit"] == "df0ff4d"


def test_registrar_rechaza_una_metrica_calculada():
    calculada = next(m["id"] for m in vm.METRICAS if m["origen"] == "calculada")
    r = vm.registrar([{"metrica": calculada, "valor": 1}], commit="df0ff4d", fuente="t")
    assert r["ok"] is False


def test_el_documento_es_derivado():
    assert vm.check_doc()["ok"], "python scripts/vault_metricas.py --doc"


def test_la_puerta_esta_en_el_registro():
    assert any(p["id"] == "metricas" for p in gate.PUERTAS)


def test_una_version_en_curso_no_rompe_las_metricas_de_version(monkeypatch):
    """Mientras dura un bump, la última entrada del changelog lleva `git: pending`.

    Las métricas de versión miden las dos últimas versiones **cerradas**: con
    `pending` en la cabeza, `git rev-list` no resolvía el rango y la puerta
    `metricas` quedaba en rojo justo en el commit que sube la versión.
    """
    import vault_changelog_check

    reales = vault_changelog_check.entradas()
    cerradas = [e for e in reales if e["hash"] != "pending"]
    en_curso = {"version": "v99.0", "fecha": date.today().isoformat(), "hash": "pending"}
    monkeypatch.setattr(vault_changelog_check, "entradas", lambda: [en_curso] + cerradas)
    con_pending = (vm._commits_ultima_version(), vm._dias_entre_versiones())
    monkeypatch.setattr(vault_changelog_check, "entradas", lambda: cerradas)
    assert con_pending == (vm._commits_ultima_version(), vm._dias_entre_versiones())


def test_la_duracion_de_las_puertas_se_lee_de_vault_gate():
    """Cada commit pasa por las puertas; la suite, solo por ronda. Sin esta
    métrica, que la puerta crezca hasta molestar no lo vería nadie (AP-66)."""
    m = next(x for x in vm.METRICAS if x["id"] == "puertas_duracion_s")
    assert (m["origen"], m["sentido"], m["unidad"]) == ("observada", "menor", "s")
    salida = {"ok": True, "tool": "vault_gate", "gates_total": 24, "passing": 24,
              "failing": 0, "seconds": 86.77}
    assert vm.leer_salida_puertas(salida) == [
        {"metrica": "puertas_duracion_s", "valor": 86.77}]
    # Una salida sin `seconds` no se registra como cero segundos.
    with pytest.raises(ValueError):
        vm.leer_salida_puertas({"ok": True, "tool": "vault_gate"})
    # Una ronda en rojo no mide lo mismo: la puerta que falla puede caer
    # antes de hacer su trabajo y abaratar la cifra.
    with pytest.raises(ValueError):
        vm.leer_salida_puertas({**salida, "ok": False, "failing": 1})


def test_cada_nivel_de_puertas_va_a_su_metrica():
    """Una ronda `rapida` registrada como completa bajaría la cifra sin que
    nada se hubiera acelerado."""
    salida = {"ok": True, "tool": "vault_gate", "failing": 0, "seconds": 80.0}
    assert vm.leer_salida_puertas({**salida, "nivel": "rapida"}) == [
        {"metrica": "puertas_rapidas_duracion_s", "valor": 80.0}]
    assert vm.leer_salida_puertas({**salida, "nivel": "todas"}) == [
        {"metrica": "puertas_duracion_s", "valor": 80.0}]
    with pytest.raises(ValueError):
        vm.leer_salida_puertas({**salida, "nivel": "release"})


def test_la_suite_se_compromete_a_20_minutos_con_cuatro_workers():
    m = next(x for x in vm.METRICAS if x["id"] == "suite_duracion_s")
    assert m["objetivo"]["valor"] == 1200
    assert "-n 4" in m["que"]


def test_las_brechas_del_glosario_se_miden_desde_el_registro():
    """P5: cada brecha medible tiene su métrica calculada y cuenta lo mismo
    que `medir_brechas()`; el techo lo lee el test desde el registro."""
    import vault_metricas as vm
    from vault_registry import TECHO_DE_BRECHAS, medir_brechas
    medidas = medir_brechas()
    for b in ("B1", "B3", "B4", "B5", "B7"):
        mid = f"brecha_{b}"
        assert any(m["id"] == mid for m in vm.METRICAS), mid
        assert vm.CALCULOS[mid]() == medidas[b]
        assert vm.CALCULOS[mid]() <= TECHO_DE_BRECHAS[b]


def test_los_huerfanos_se_miden_sobre_un_vault_en_disco(tmp_path):
    """RDD-17: el cuarto contador. Una nota sin enlaces es huérfana; dos que se
    enlazan no. `dry_run` mide de verdad y no toca el registro."""
    vault = tmp_path / "vault"
    (vault / "07_Knowledge").mkdir(parents=True)
    (vault / "07_Knowledge" / "sola.md").write_text("# Sola\n\nSin enlaces.\n", encoding="utf-8")
    (vault / "07_Knowledge" / "a.md").write_text("# A\n\nVer [[b]].\n", encoding="utf-8")
    (vault / "07_Knowledge" / "b.md").write_text("# B\n\nCuerpo.\n", encoding="utf-8")
    r = vm.registrar_huerfanos(str(vault), dry_run=True)
    assert r["ok"] and r["dry_run"], r
    assert r["huerfanos"] == 1
    assert any(m["id"] == "huerfanos" and m["origen"] == "observada" for m in vm.METRICAS)


def test_los_huerfanos_de_un_vault_inexistente_son_error(tmp_path):
    r = vm.registrar_huerfanos(str(tmp_path / "no-esta"), dry_run=True)
    assert not r["ok"] and r["error_code"] == "VAULT_NOT_FOUND"
