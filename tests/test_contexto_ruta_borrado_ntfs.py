"""AP-36 y el borrado diferido de NTFS.

En Windows, `Path.resolve()` de un fichero borrado que otro proceso aún tiene
abierto devuelve `X:\\$Extend\\$Deleted\\<id>`. `VaultContext.ruta` lo tomaba por
una salida del vault (CI del 2026-12-03, Windows 3.11). La ruta pedida sigue
dentro: se resuelve el padre. Cualquier otro destino fuera se sigue rechazando.
"""

from pathlib import Path, PureWindowsPath

import pytest

from vault.kernel import contexto


def test_detecta_la_ruta_de_borrado_diferido():
    assert contexto._pendiente_de_borrado_ntfs(
        PureWindowsPath(r"C:\$Extend\$Deleted\000100000015E142047D4F70"))
    assert not contexto._pendiente_de_borrado_ntfs(
        PureWindowsPath(r"C:\vault\00_System\token-service.port"))
    assert not contexto._pendiente_de_borrado_ntfs(PureWindowsPath(r"C:\$Extend"))


def test_ruta_en_borrado_diferido_sigue_dentro_del_vault(tmp_path, monkeypatch):
    raiz = tmp_path / "vault"
    (raiz / "00_System").mkdir(parents=True)
    ctx = contexto.construir(raiz)
    pedida = raiz / "00_System" / "token-service.port"
    original = Path.resolve

    def resolve(self, strict=False):
        if self == pedida:
            return Path(r"C:\$Extend\$Deleted\000100000015E142047D4F70")
        return original(self, strict=strict)

    monkeypatch.setattr(Path, "resolve", resolve)
    monkeypatch.setattr(contexto, "_pendiente_de_borrado_ntfs",
                        lambda r: "$Deleted" in str(r))

    destino = ctx.ruta("00_System", "token-service.port")

    assert destino == original(raiz / "00_System") / "token-service.port"


def test_un_destino_fuera_se_sigue_rechazando(tmp_path):
    raiz = tmp_path / "vault"
    raiz.mkdir()
    ctx = contexto.construir(raiz)

    with pytest.raises(ValueError, match="AP-36"):
        ctx.ruta("..", "fuera.txt")
