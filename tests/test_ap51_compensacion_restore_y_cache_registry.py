"""AP-51 en dos correcciones F14..F22 (auditoría 2026-11-29, hallazgos A-1 y A-2).

A-1  `ServicioRestauracion.restaurar`: la compensación desde el snapshot de
     seguridad terminaba en `except Exception: pass`. Si fallaba, el vault vivo
     quedaba vaciado a medias y el llamante solo veía el error de copia.
A-2  `cli.registry._spec_cache_key`: ante un fallo devolvía `None`, la misma
     clave que «no hay spec», y `load_registry()` servía el estado cacheado de
     otro vault en vez de decir que el contrato no se pudo leer.
"""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from apoyo import nota


def _vault(raiz: Path) -> Path:
    for carpeta in ("00_System", "07_Knowledge", "99_Index"):
        (raiz / carpeta).mkdir(parents=True, exist_ok=True)
    return raiz


# ── A-1 ──────────────────────────────────────────────────────────────────────


def test_a1_restore_avisa_si_la_compensacion_tambien_falla(tmp_path, monkeypatch):
    from vault.durabilidad.restauracion import ServicioRestauracion
    from vault.durabilidad.snapshot import ServicioSnapshot
    from vault.kernel import construir
    from vault.kernel.fallos import FalloDeDominio

    raiz = _vault(tmp_path / "vault")
    (raiz / "07_Knowledge" / "base.md").write_text(nota({"title": "Base"}, "Original."), encoding="utf-8")
    ctx = construir(raiz)
    b0 = ServicioSnapshot(ctx).crear("inicial")

    original = shutil.copytree

    def _copytree_siempre_falla_en_07(src, dst, *args, **kwargs):
        if Path(src).name == "07_Knowledge" and Path(dst).parent == raiz:
            raise OSError("disco lleno simulado")
        return original(src, dst, *args, **kwargs)

    monkeypatch.setattr(shutil, "copytree", _copytree_siempre_falla_en_07)
    # D-H1: la primera compensación es devolver la reserva; para llegar al
    # caso «todo falla» también tiene que fallar ese rename de vuelta.
    renombrar = Path.rename

    def _rename_no_vuelve(self, destino):
        if self.parent.name.startswith(".restaurando-"):
            raise OSError("disco lleno simulado al devolver la reserva")
        return renombrar(self, destino)

    monkeypatch.setattr(Path, "rename", _rename_no_vuelve)

    with pytest.raises(FalloDeDominio) as exc:
        ServicioRestauracion(ctx).restaurar(b0["name"], confirmado=True)

    assert exc.value.causa == "RESTAURACION_A_MEDIAS", exc.value
    assert "disco lleno simulado" in exc.value.datos["copy_error"]
    assert "disco lleno simulado" in exc.value.datos["compensation_error"]
    assert exc.value.datos["safety_snapshot_path"], exc.value.datos


def test_a1_la_causa_nueva_tiene_traduccion_al_catalogo():
    from vault.kernel.errores import MAPA_DE_FALLOS
    from vault.kernel.fallos import CAUSAS

    assert "RESTAURACION_A_MEDIAS" in CAUSAS
    assert MAPA_DE_FALLOS["RESTAURACION_A_MEDIAS"] == "BACKUP_ERROR"


# ── A-2 ──────────────────────────────────────────────────────────────────────


def test_a2_fallo_al_resolver_spec_no_reutiliza_la_cache_de_spec_ausente(monkeypatch):
    import vault_io
    from cli import registry as cli_reg

    cli_reg.load_registry.cache_clear()
    monkeypatch.setattr(vault_io, "resolve_tool_spec", lambda: None)
    assert cli_reg.spec_status()["estado"] == "ausente"

    def _ruta_ilegible():
        raise OSError("unidad desconectada")

    monkeypatch.setattr(vault_io, "resolve_tool_spec", _ruta_ilegible)
    estado = cli_reg.spec_status()
    cli_reg.load_registry.cache_clear()
    assert estado["estado"] == "ilegible", estado
    assert "unidad desconectada" in (estado["detail"] or ""), estado
