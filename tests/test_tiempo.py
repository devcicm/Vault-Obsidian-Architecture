"""`vault/kernel/tiempo.py`: un dueño para las cinco formas de un instante.

Las formas no cambian (están persistidas); el test fija cada una y comprueba
que los antiguos `utcnow*` de `vault_lib` siguen dando exactamente lo mismo.
"""

import re
from datetime import date, datetime, timedelta, timezone

import pytest

from vault.kernel import tiempo

MOMENTO = datetime(2026, 12, 2, 9, 2, 29, 123456, tzinfo=timezone.utc)


@pytest.mark.parametrize("funcion, esperado", [
    (tiempo.instante, "2026-12-02T09:02:29.000Z"),
    (tiempo.instante_s, "2026-12-02T09:02:29Z"),
    (tiempo.fecha, "2026-12-02"),
    (tiempo.para_fichero, "2026-12-02-090229"),
    (tiempo.compacto, "20261202-090229"),
])
def test_cada_forma_es_fija(funcion, esperado):
    assert funcion(MOMENTO) == esperado


def test_un_desfase_se_pasa_a_utc():
    madrid = MOMENTO.astimezone(timezone(timedelta(hours=1)))
    assert tiempo.instante_s(madrid) == "2026-12-02T09:02:29Z"


def test_instante_s_es_la_forma_isoformat_recortada():
    # Los sitios migrados escribían `isoformat()[:19] + "Z"`; debe coincidir.
    assert tiempo.instante_s(MOMENTO) == MOMENTO.isoformat()[:19] + "Z"


@pytest.mark.parametrize("texto", [
    "2026-12-02T09:02:29Z", "2026-12-02T09:02:29.000Z", "2026-12-02T09:02:29+00:00",
    "2026-12-02T10:02:29+01:00", "2026-12-02T09:02:29",
])
def test_leer_acepta_todas_las_formas(texto):
    assert tiempo.leer(texto) == MOMENTO.replace(microsecond=0)


def test_leer_fecha_y_basura():
    assert tiempo.leer("2026-12-02") == datetime(2026, 12, 2, tzinfo=timezone.utc)
    assert tiempo.leer(date(2026, 12, 2)) == datetime(2026, 12, 2, tzinfo=timezone.utc)
    assert tiempo.leer("ayer") is None and tiempo.leer("") is None and tiempo.leer(None) is None


def test_vault_lib_delega_sin_cambiar_formas():
    import vault_lib
    assert re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.000Z", vault_lib.utcnow())
    assert re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", vault_lib.utcnow_iso())
    assert re.fullmatch(r"\d{8}-\d{6}", vault_lib.utcnow_compact())
    assert re.fullmatch(r"\d{4}-\d\d-\d\d-\d{6}", vault_lib.utcnow_filename())
    assert re.fullmatch(r"\d{4}-\d\d-\d\d", vault_lib.utcnow_date())
