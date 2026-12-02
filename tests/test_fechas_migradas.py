"""Los seis escritores de fecha migrados el 2026-12-02 usan `vault.kernel.tiempo`.

`vault_move` (`moved_at`) se queda con `isoformat()` a propósito: ver el
docstring de `vault/kernel/tiempo.py`.
"""

from __future__ import annotations

import re

from apoyo import ROOT

MIGRADOS = (
    "vault/kernel/historia.py",
    "vault/install.py",
    "vault/indices/carpetas.py",
    "vault/indices/reconstruccion.py",
    "vault/autoria/listar.py",
    "vault/autoria/merge.py",
)


def test_los_migrados_no_escriben_isoformat():
    for rel in MIGRADOS:
        texto = (ROOT / rel).read_text(encoding="utf-8")
        assert not re.search(r"(?<!from)\.isoformat\(\)", texto), rel
        assert "_tiempo." in texto, rel


def test_el_movimiento_conserva_su_precision():
    texto = (ROOT / "scripts/vault_move.py").read_text(encoding="utf-8")
    assert "instante = datetime.now(timezone.utc).isoformat()" in texto


def test_la_forma_nueva_se_lee():
    from vault.kernel import tiempo

    for valor in ("2026-12-02T09:02:29Z", "2026-12-02T09:02:29.123456+00:00"):
        assert tiempo.leer(valor) is not None
