"""P-10: `vault_sanacion --baseline` cierra la fase 12 con deltas, no con un recordatorio."""
import vault_sanacion as san


def _plan(medidas):
    fases = [san._fase(n, "applies" if m else "clean", "x", m) for n, m in medidas.items()]
    fases.append(san._fase(12, "applies", "pendiente"))
    return {"ok": True, "phases": fases,
            "phases_apply": [f["phase"] for f in fases if f["verdict"] == "applies"]}


def _f12(plan):
    return next(f for f in plan["phases"] if f["phase"] == 12)


def test_sin_regresiones_la_fase_12_queda_limpia():
    antes = _plan({2: 10, 8: 4, 10: 3})
    despues = _plan({2: 10, 8: 0, 10: 3})
    r = san.contrastar_con_baseline(despues, antes)
    f12 = _f12(r)
    assert f12["verdict"] == "clean"
    cambios = {d["phase"]: d["change"] for d in f12["baseline_deltas"]}
    assert cambios == {2: "igual", 8: "avance", 10: "igual"}
    assert 12 not in r["phases_apply"]


def test_una_regresion_o_una_nota_perdida_la_dejan_abierta():
    antes = _plan({2: 10, 8: 1})
    despues = _plan({2: 9, 8: 3})
    f12 = _f12(san.contrastar_con_baseline(despues, antes))
    assert f12["verdict"] == "applies" and f12["measured"] == 2
    assert "fase 2 10→9" in f12["evidence"] and "fase 8 1→3" in f12["evidence"]


def test_lo_que_no_se_midio_no_cuenta_como_avance():
    antes = _plan({8: None})
    despues = _plan({8: 0})
    f12 = _f12(san.contrastar_con_baseline(despues, antes))
    assert f12["baseline_deltas"] == [
        {"phase": 8, "before": None, "after": 0, "change": "sin_medida"}]


#: Test de cierre del proceso P-10 del inventario de procesos (ADR-0016, B).
PROCESOS = ("P-10",)
