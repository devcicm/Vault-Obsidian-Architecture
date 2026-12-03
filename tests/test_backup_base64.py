"""Las dos tools que solo existen en Node, ejercidas por el camino que las sirve.

`vault_backup_base64` y `vault_restore_base64` son las únicas dos del catálogo
sin fichero en `scripts/`: su implementación entera vive en el servidor MCP. Eso
las dejaba fuera de todo — `vault_smoke` recorre el catálogo pero ejecuta el
`.py`, y la CLI de Python las rechaza con un `TOOL-RUNTIME` explícito. Resultado:
la tool cuyo trabajo es que no se pierda nada no tenía una sola comprobación.

Lo que salió al escribir estos tests, y no antes:

- de los cuatro campos que declara su contrato, la implementación devolvía uno;
- las lecturas fallidas se tragaban con `catch (_) {}`, así que un backup
  incompleto salía con `ok: true`;
- el restore escribía **fuera del vault** (AP-36) y montaba `entry.path` del
  fichero de backup sin validar traversal, teniendo `assertWithinVault` en el
  mismo módulo.
"""

import contextlib
import getpass
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import zlib
from base64 import b64decode, b64encode
from pathlib import Path

import pytest

from sandbox_fixture import copiar_vault

REPO_ROOT = Path(__file__).resolve().parent.parent


def _mcp():
    spec = importlib.util.spec_from_file_location(
        "mr", Path(__file__).resolve().parent / "test_mcp_runner.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture
def vault(tmp_path):
    destino = tmp_path / "vault"
    # La copia del sandbox VIVO puede cogerse en mitad: las pruebas que corren
    # en paralelo toman y sueltan locks, y `.locks/` aparece y desaparece
    # mientras se copia. Medido el 2026-10-26 en la CI (Windows 3.10, run
    # 40349132455): `shutil.Error: ... vault-sandbox/00_System/.locks` — el
    # directorio se borro entre dos ficheros de la copia. El estado de bloqueo
    # es de EJECUCION, no contenido: no se copia (mismo criterio que usa la
    # auditoria del toolkit al copiar el sandbox). El conjunto canonico lo
    # decide UN sitio: sandbox_fixture.copiar_vault.
    copiar_vault(REPO_ROOT / "vault-sandbox", destino)
    return destino


def _llamar(vault, tool, args, env_extra=None):
    mr = _mcp()
    s = mr.SesionMCP(vault, env_extra)
    try:
        return json.loads(s.llamar(tool, args)["result"]["content"][0]["text"])
    finally:
        s.cerrar()


def _contrato(vault, tool):
    entradas = json.loads(
        (vault / "00_System" / "tool-spec.json").read_text(encoding="utf-8")
    )["tools"]
    return set(entradas[tool]["declared_returns"])


def test_el_backup_cumple_su_contrato(vault):
    """De los cuatro campos declarados solo llegaba `ok`."""
    env = _llamar(vault, "vault_backup_base64", {"label": "prueba"})
    faltan = sorted(_contrato(vault, "vault_backup_base64") - set(env))
    assert not faltan, f"el backup no devuelve {faltan}; trae {sorted(env)}"
    assert env["files_included"] > 0
    assert env["size_bytes"] > 0


def test_el_backup_queda_dentro_del_vault(vault):
    """AP-36: el side effect vive bajo el vault, no al lado."""
    env = _llamar(vault, "vault_backup_base64", {"label": "contencion"})
    destino = Path(env["path"]).resolve()
    assert destino.is_file()
    assert vault.resolve() in destino.parents, destino


def test_las_lecturas_fallidas_se_declaran(vault):
    """Un backup incompleto con `ok: true` es el peor fallo de un backup.

    No se puede provocar un fichero ilegible de forma portable, así que se fija
    el contrato: el campo existe siempre, y una ejecución sana lo trae vacío.
    Sin el campo, un backup al que le faltan ficheros es indistinguible de uno
    completo — que es exactamente lo que hacía `catch (_) {}`.
    """
    env = _llamar(vault, "vault_backup_base64", {"label": "degradado"})
    assert env["degraded"] == [], env["degraded"]


def test_ida_y_vuelta(vault):
    """El invariante real: lo que entra al backup sale del restore."""
    marca = vault / "07_Knowledge" / "nota-de-ida-y-vuelta.md"
    marca.parent.mkdir(parents=True, exist_ok=True)
    marca.write_text("# Ida y vuelta\n\nContenido con acentos: cañón.\n", encoding="utf-8")

    backup = _llamar(vault, "vault_backup_base64", {"label": "roundtrip"})
    marca.unlink()

    restore = _llamar(vault, "vault_restore_base64",
                      {"path": backup["path"], "confirm": "true"})
    recuperada = Path(restore["path"]) / "07_Knowledge" / "nota-de-ida-y-vuelta.md"
    assert recuperada.is_file(), sorted(Path(restore["path"]).rglob("*.md"))[:5]
    assert "cañón" in recuperada.read_text(encoding="utf-8")
    assert restore["files_restored"] == backup["files_included"]


def test_el_restore_no_escribe_fuera_del_vault(vault):
    """Escribía en `join(vaultRoot, "..")`: una copia entera del vault, fuera."""
    backup = _llamar(vault, "vault_backup_base64", {"label": "fuera"})
    restore = _llamar(vault, "vault_restore_base64",
                      {"path": backup["path"], "confirm": "true"})
    destino = Path(restore["path"]).resolve()
    assert vault.resolve() in destino.parents, destino
    hermanos = [p.name for p in vault.parent.iterdir() if p.name != vault.name]
    assert not hermanos, f"el restore dejó cosas al lado del vault: {hermanos}"


def test_el_restore_sin_confirmar_no_escribe(vault):
    backup = _llamar(vault, "vault_backup_base64", {"label": "sin-confirmar"})
    antes = {p for p in vault.rglob("*")}
    env = _llamar(vault, "vault_restore_base64", {"path": backup["path"]})
    assert env["ok"] is False and env.get("need_confirm") is True
    assert {p for p in vault.rglob("*")} == antes


def test_una_ruta_con_traversal_se_rechaza(vault):
    """`entry.path` sale del fichero de backup, que es entrada no confiable.

    Se fabrica un backup con una entrada que escapa del directorio de restore.
    Antes escribía donde dijera la ruta; ahora la rechaza y lo declara.
    """
    backup = _llamar(vault, "vault_backup_base64", {"label": "traversal"})
    ruta = Path(backup["path"])
    envoltorio = json.loads(ruta.read_text(encoding="utf-8"))
    contenido = json.loads(zlib.decompress(b64decode(envoltorio["b64_data"])).decode("utf-8"))
    contenido["entries"].append({
        "path": "../../escapada.md",
        "content": b64encode(b"no deberia existir\n").decode("ascii"),
    })
    envoltorio["b64_data"] = b64encode(
        zlib.compress(json.dumps(contenido).encode("utf-8"))
    ).decode("ascii")
    ruta.write_text(json.dumps(envoltorio), encoding="utf-8")

    env = _llamar(vault, "vault_restore_base64", {"path": str(ruta), "confirm": "true"})
    assert env["ok"] is True
    assert [r["path"] for r in env["rejected"]] == ["../../escapada.md"], env["rejected"]
    assert not (vault.parent.parent / "escapada.md").exists()
    assert not (Path(env["path"]).parent.parent / "escapada.md").exists()


def _reempaquetar(ruta, contenido):
    envoltorio = json.loads(ruta.read_text(encoding="utf-8"))
    envoltorio["b64_data"] = b64encode(
        zlib.compress(json.dumps(contenido).encode("utf-8"))
    ).decode("ascii")
    ruta.write_text(json.dumps(envoltorio), encoding="utf-8")


def test_ap36_el_restore_no_lee_un_backup_fuera_del_vault(vault):
    """`path` se leía tal cual: cualquier JSON del disco, y el mensaje decía si
    el fichero existía."""
    ajeno = vault.parent / "ajeno.b64zip.json"
    ajeno.write_text('{"b64_data": "x"}', encoding="utf-8")
    env = _llamar(vault, "vault_restore_base64", {"path": str(ajeno), "confirm": "true"})
    assert env["ok"] is False and env["error_code"] == "INVALID_PATH", env
    assert str(vault.parent) not in json.dumps(env)


def test_ap52_un_backup_que_no_existe_no_filtra_la_ruta(vault):
    env = _llamar(vault, "vault_restore_base64", {"path": "vault-backups/no-existe.b64zip.json"})
    assert env["error_code"] == "BACKUP_NOT_FOUND", env
    assert env["recovery"]["tool"] == "vault_backup_list"
    assert str(vault) not in json.dumps(env)


def test_el_restore_no_descomprime_sin_tope(vault):
    """`inflateSync` sin `maxOutputLength`: unos KB de base64 podían pedir gigas."""
    backup = _llamar(vault, "vault_backup_base64", {"label": "bomba"})
    env = _llamar(vault, "vault_restore_base64", {"path": backup["path"], "confirm": "true"},
                  {"VAULT_RESTORE_MAX_BYTES": "1024"})
    assert env["ok"] is False and env["error_code"] == "SOURCE_TOO_LARGE", env


def test_un_manifiesto_sin_fecha_es_un_backup_invalido(vault):
    """Sin `created_at` el restore moría con un TypeError del transporte."""
    backup = _llamar(vault, "vault_backup_base64", {"label": "sin-fecha"})
    ruta = Path(backup["path"])
    envoltorio = json.loads(ruta.read_text(encoding="utf-8"))
    contenido = json.loads(zlib.decompress(b64decode(envoltorio["b64_data"])).decode("utf-8"))
    del contenido["manifest"]["created_at"]
    _reempaquetar(ruta, contenido)
    env = _llamar(vault, "vault_restore_base64", {"path": str(ruta), "confirm": "true"})
    assert env["ok"] is False and env["error_code"] == "BACKUP_MANIFEST_INVALID", env
    assert env["causa"] == "sin_manifiesto"


def test_un_sello_de_version_ilegible_no_sale_como_desconocido(vault):
    """AP-51. `standard-version.json` se leía en tres sitios del `.mjs` con
    `catch (_) {}`: ausente y corrupto salían los dos `unknown`, y el manifiesto
    de un backup no distinguía un vault sin sellar de un sello roto."""
    (vault / "00_System" / "standard-version.json").write_text("{roto", encoding="utf-8")
    env = _llamar(vault, "vault_backup_base64", {"label": "sello"})
    assert env["manifest"]["version"] == "unreadable", env["manifest"]


def test_el_sello_de_version_tiene_un_solo_lector_en_el_servidor():
    """Tres copias del mismo criterio son AP-57: se arreglaría una y las otras
    dos seguirían diciendo `unknown`."""
    texto = (REPO_ROOT / "mcp" / "nodejs" / "vault-mcp-server.mjs").read_text(encoding="utf-8")
    assert texto.count('"standard-version.json"') == 1, texto.count('"standard-version.json"')


@contextlib.contextmanager
def _ilegible(directorio: Path):
    """El directorio deja de poder listarse, de verdad, y se restaura al salir.

    Windows: `icacls /deny <usuario>:(RD)`; POSIX: `chmod 000`. Si el sistema
    no lo permite —root, un FS sin ACL— el test se salta en vez de mentir.
    """
    if sys.platform == "win32":
        usuario = getpass.getuser()
        subprocess.run(["icacls", str(directorio), "/deny", f"{usuario}:(RD)"],
                       capture_output=True, check=False)
        restaurar = lambda: subprocess.run(  # noqa: E731
            ["icacls", str(directorio), "/remove:d", usuario], capture_output=True, check=False)
    else:
        os.chmod(directorio, 0)
        restaurar = lambda: os.chmod(directorio, 0o755)  # noqa: E731
    try:
        try:
            os.listdir(directorio)
        except PermissionError:
            yield
        else:
            pytest.skip("no se pudo hacer ilegible el directorio en este sistema")
    finally:
        restaurar()


def test_un_directorio_ilegible_se_declara_en_el_backup(vault):
    """AP-51. `collectAllFiles` se tragaba el fallo de `readdir` con
    `catch (_) {}`: un directorio que no se podía listar desaparecía del backup
    y el envelope salía con `degraded: []`. Es el mismo arreglo que el backup ya
    hacía para un fichero ilegible, que no llegaba a los directorios."""
    cerrado = vault / "07_Knowledge" / "cerrado"
    cerrado.mkdir(parents=True, exist_ok=True)
    (cerrado / "dentro.md").write_text("# Dentro\n", encoding="utf-8")
    with _ilegible(cerrado):
        env = _llamar(vault, "vault_backup_base64", {"label": "dir-ilegible"})
    rutas = [d["path"] for d in env["degraded"]]
    assert "07_Knowledge/cerrado" in rutas, env["degraded"]


def _enlace_a(destino, objetivo):
    """Symlink, o junction en Windows sin privilegio de symlink; None si ninguno."""
    try:
        os.symlink(objetivo, destino, target_is_directory=True)
        return True
    except (OSError, NotImplementedError):
        pass
    if os.name == "nt":
        p = subprocess.run(["cmd", "/c", "mklink", "/J", str(destino), str(objetivo)],
                           capture_output=True)
        return p.returncode == 0
    return False


def test_el_restore_no_sale_del_vault_por_un_enlace(vault, tmp_path):
    """`assertWithinVault` era léxico: un enlace/junction dentro del vault que
    apunta fuera pasaba la comprobación y el restore escribía en el destino."""
    backup = _llamar(vault, "vault_backup_base64", {"label": "enlace"})
    ruta = Path(backup["path"])
    envoltorio = json.loads(ruta.read_text(encoding="utf-8"))
    contenido = json.loads(zlib.decompress(b64decode(envoltorio["b64_data"])).decode("utf-8"))
    fuera = tmp_path / "fuera"
    fuera.mkdir()
    nombre = "restore-" + contenido["manifest"]["created_at"].replace(":", "-").replace(".", "-")
    if not _enlace_a(vault / "vault-backups" / nombre, fuera):
        pytest.skip("este entorno no permite crear symlink ni junction")

    env = _llamar(vault, "vault_restore_base64", {"path": str(ruta), "confirm": "true"})
    assert not any(fuera.iterdir()), f"el restore escribió fuera del vault: {list(fuera.iterdir())[:3]}"
    assert env.get("ok") is False or env.get("rejected"), env


#: Test de cierre del proceso P-14 del inventario de procesos (ADR-0016, B).
PROCESOS = ("P-14",)
