"""P-12 / PR-02, PR-03: el doc de orquestación dice qué primitiva corre y cuál no.

`CheckpointLog`, `LeaseHeartbeat` e `instalar_cierre_ordenado` existen en
`vault.kernel.ciclo_ejecucion` pero ningún proceso de producción los llama.
La decisión (2026-11-29) es no cablearlos a ciegas y que el doc lo diga:
«primitiva lista, sin cablear». Esta puerta ata las dos cosas, en los dos
sentidos: el día que una gane llamador de producción, el doc tiene que dejar
de decir «sin cablear» para ella, y mientras no lo tenga, no puede prometerlo.
"""
import re
import signal
from pathlib import Path

import pytest

from vault.kernel.ciclo_ejecucion import GestorDispose, instalar_cierre_ordenado

ROOT = Path(__file__).resolve().parent.parent
DOC = ROOT / "docs" / "MODO-AGENTICO-ORQUESTACION.md"
PRIMITIVAS = ("CheckpointLog", "LeaseHeartbeat", "instalar_cierre_ordenado")
DUENO = ROOT / "vault" / "kernel" / "ciclo_ejecucion.py"


def _llamadores(nombre):
    patron = re.compile(rf"\b{nombre}\b")
    vistos = []
    for carpeta in ("scripts", "vault", "cli"):
        for src in (ROOT / carpeta).rglob("*.py"):
            if src == DUENO or "__pycache__" in src.parts:
                continue
            if patron.search(src.read_text(encoding="utf-8", errors="replace")):
                vistos.append(src.relative_to(ROOT).as_posix())
    return vistos


def _fila_dice_sin_cablear(nombre):
    for linea in DOC.read_text(encoding="utf-8").splitlines():
        if linea.startswith("|") and f"`{nombre}`" in linea:
            return "sin cablear" in linea
    raise AssertionError(f"{nombre} no aparece en la hoja de ruta §5")


@pytest.mark.parametrize("nombre", PRIMITIVAS)
def test_el_doc_dice_sin_cablear_si_y_solo_si_no_hay_llamador(nombre):
    llamadores = _llamadores(nombre)
    assert _fila_dice_sin_cablear(nombre) == (not llamadores), (
        f"{nombre}: llamadores de producción {llamadores}; ajusta §5 del doc")


def test_cierre_ordenado_dispara_dispose_y_devuelve_los_previos():
    liberados, avisos = [], []
    gestor = GestorDispose()
    gestor.register("recurso", lambda: liberados.append("recurso"))
    previos = instalar_cierre_ordenado(gestor, on_signal=avisos.append)
    try:
        assert int(signal.SIGINT) in previos
        handler = signal.getsignal(signal.SIGINT)
        handler(int(signal.SIGINT), None)
        assert liberados == ["recurso"] and avisos == [int(signal.SIGINT)]
    finally:
        for sig, previo in previos.items():
            signal.signal(sig, previo)


#: Test de cierre del proceso P-12 del inventario de procesos (ADR-0016, B).
PROCESOS = ("P-12",)
