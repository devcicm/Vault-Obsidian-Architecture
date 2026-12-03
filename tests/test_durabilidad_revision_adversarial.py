"""Frente de durabilidad de la revisión adversarial del 2026-11-30.

- D-H1: `restaurar` no deja el vault medio borrado si un fichero no se deja
  apartar (abierto en Windows) o si la copia del snapshot falla.
- D-H2: `vault_write` no pisa un cambio hecho por otro escritor entre la
  lectura y el lock (lost update): `CONCURRENT_MODIFICATION`.
- D-H3: una línea corrupta de `.patches.jsonl` queda en cuarentena; la cadena
  no se congela y `vault_diff` lo avisa.
- M-P1-2: `sanitize_content` no reescribe el código (fences e inline) y
  `vault_write` devuelve `content_fixes` en vez de descartarlos.
"""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from apoyo import nota
from vault.durabilidad.restauracion import ServicioRestauracion
from vault.durabilidad.snapshot import ServicioSnapshot
from vault.kernel import construir


def _foto(raiz: Path) -> dict[str, str]:
    return {p.relative_to(raiz).as_posix(): p.read_text(encoding="utf-8")
            for p in raiz.rglob("*.md")
            if not any(parte.startswith(".") or parte == "vault-backups"
                       for parte in p.relative_to(raiz).parts)}


@pytest.fixture
def vault(tmp_path):
    raiz = tmp_path / "vault"
    for carpeta in ("00_System", "07_Knowledge", "18_Bugs", "99_Index"):
        (raiz / carpeta).mkdir(parents=True)
    (raiz / "07_Knowledge" / "base.md").write_text(nota({"title": "Base"}, "Original."),
                                                   encoding="utf-8")
    ctx = construir(raiz)
    snap = ServicioSnapshot(ctx).crear("inicial")
    # Trabajo posterior al snapshot: es lo que no se puede perder.
    (raiz / "18_Bugs" / "nuevo.md").write_text(nota({"title": "Nuevo"}, "Posterior."),
                                               encoding="utf-8")
    return raiz, ctx, snap["name"]


def test_un_fichero_que_no_se_aparta_no_deja_el_vault_a_medias(vault, monkeypatch):
    raiz, ctx, snap = vault
    antes = _foto(raiz)
    renombrar = Path.rename

    def _abierto(self, destino):
        if self.name == "18_Bugs" and Path(destino).parent.name.startswith(".restaurando-"):
            raise PermissionError(13, "fichero abierto por otro proceso (simulado)")
        return renombrar(self, destino)

    monkeypatch.setattr(Path, "rename", _abierto)
    with pytest.raises(PermissionError):
        ServicioRestauracion(ctx).restaurar(snap, confirmado=True)

    assert _foto(raiz) == antes
    assert not list(raiz.glob(".restaurando-*"))


def test_si_la_copia_falla_vuelve_la_reserva(vault, monkeypatch):
    raiz, ctx, snap = vault
    antes = _foto(raiz)
    original = shutil.copytree

    def _falla_en_07(src, dst, *args, **kwargs):
        if Path(src).name == "07_Knowledge" and Path(dst).parent == raiz:
            raise OSError("disco lleno simulado")
        return original(src, dst, *args, **kwargs)

    monkeypatch.setattr(shutil, "copytree", _falla_en_07)
    with pytest.raises(OSError, match="disco lleno simulado"):
        ServicioRestauracion(ctx).restaurar(snap, confirmado=True)

    assert _foto(raiz) == antes
    assert not list(raiz.glob(".restaurando-*"))


def test_la_restauracion_normal_sigue_igual_y_no_deja_reserva(vault):
    raiz, ctx, snap = vault
    env = ServicioRestauracion(ctx).restaurar(snap, confirmado=True)
    assert "reserve_left" not in env
    assert set(_foto(raiz)) == {"07_Knowledge/base.md"}
    assert not list(raiz.glob(".restaurando-*"))


# ── D-H2 ─────────────────────────────────────────────────────────────────────

_CUERPO = "\n".join(["{}: primera línea con contenido real.",
                     "Segunda línea que explica el cambio.",
                     "Tercera línea para pasar la puerta AP-11."])

@pytest.fixture
def compartida(tmp_path, monkeypatch):
    """Vault con una nota existente y la raíz fijada en este proceso.

    En proceso a propósito: `wrap_main` corre la tool en un proceso aislado y
    ahí no llega el monkeypatch que simula al otro escritor.
    """
    import vault_io
    import vault_write as modulo

    from apoyo import escribir_nota

    raiz = tmp_path / "v"
    for carpeta in ("00_System", "07_Knowledge", "99_Index"):
        (raiz / carpeta).mkdir(parents=True)
    escribir_nota(raiz, "07_Knowledge/compartida.md",
                  {"title": "Compartida", "type": "knowledge", "status": "active",
                   "id": "00000000-0000-4000-8000-000000000001"},
                  _CUERPO.format("Versión inicial"))
    monkeypatch.setenv("VAULT_AGENT", "prueba")
    anterior = vault_io.get_vault_root()
    vault_io.set_vault_root(raiz)
    try:
        yield modulo, vault_io.get_vault_root() / "07_Knowledge" / "compartida.md"
    finally:
        vault_io.set_vault_root(anterior)


def _escribir(modulo, texto):
    return modulo.vault_write("07_Knowledge", "Compartida", _CUERPO.format(texto),
                              ["prueba"], None)


def test_vault_write_no_pisa_un_cambio_concurrente(compartida, monkeypatch):
    """Otro escritor cambia la nota entre la lectura y el lock: se rechaza."""
    from contextlib import contextmanager

    modulo, ruta = compartida
    ajeno = ruta.read_text(encoding="utf-8").replace("Versión inicial", "Cambio del otro agente")
    lock_real = modulo.file_lock

    @contextmanager
    def _lock_tras_carrera(path, *args, **kwargs):
        if Path(path).name == ruta.name:
            ruta.write_text(ajeno, encoding="utf-8")  # el otro escritor gana la carrera
        with lock_real(path, *args, **kwargs) as lock:
            yield lock

    monkeypatch.setattr(modulo, "file_lock", _lock_tras_carrera)
    env = _escribir(modulo, "Mi versión, preparada sobre la lectura vieja")
    assert env["ok"] is False and env["error_code"] == "CONCURRENT_MODIFICATION", env
    assert ruta.read_text(encoding="utf-8") == ajeno


def test_sin_carrera_vault_write_actualiza(compartida):
    modulo, ruta = compartida
    env = _escribir(modulo, "Segunda versión")
    assert env["ok"] is True and env["created"] is False, env
    assert "Segunda versión" in ruta.read_text(encoding="utf-8")


# ── D-H3 ─────────────────────────────────────────────────────────────────────

_REL = "07_Knowledge/n.md"


def _corromper(fichero: Path, indice: int) -> None:
    """Estropea el sha256 de la línea `indice` (0-based) del registro."""
    import json

    lineas = fichero.read_text(encoding="utf-8").splitlines()
    obj = json.loads(lineas[indice])
    obj["sha256"] = "0" * 64
    lineas[indice] = json.dumps(obj, ensure_ascii=False)
    fichero.write_text("".join(f"{linea}\n" for linea in lineas), encoding="utf-8")


def _contenidos(hist: Path) -> list[str]:
    from vault.kernel import historia

    return [v["_content"] for v in historia.versiones_diff(hist, _REL)]


def test_una_linea_corrupta_no_congela_la_cadena(tmp_path):
    from vault.kernel import historia

    hist = tmp_path / ".history"
    for texto in ("v1\n", "v1\nv2\n", "v1\nv2\nv3\n"):
        historia.anexar_patch(hist, _REL, texto)
    fichero = historia.archivo_patches(hist, _REL)
    _corromper(fichero, 1)

    incidencias = historia.incidencias_diff(hist, _REL)
    assert [i["line"] for i in incidencias] == [2, 3], incidencias

    # Antes, todo lo anexado tras la línea mala quedaba invisible para siempre.
    historia.anexar_patch(hist, _REL, "v4\n")
    historia.anexar_patch(hist, _REL, "v4\nv5\n")
    assert _contenidos(hist) == ["v4\nv5\n", "v4\n", "v1\n"]
    seqs = [v["seq"] for v in historia.versiones_diff(hist, _REL)]
    assert len(set(seqs)) == len(seqs), seqs


def test_una_linea_ilegible_tambien_va_a_cuarentena(tmp_path):
    from vault.kernel import historia

    hist = tmp_path / ".history"
    historia.anexar_patch(hist, _REL, "v1\n")
    fichero = historia.archivo_patches(hist, _REL)
    with fichero.open("a", encoding="utf-8") as f:
        f.write("{esto no es json\n")
    historia.anexar_patch(hist, _REL, "v1\nv2\n")
    assert _contenidos(hist) == ["v1\nv2\n", "v1\n"]
    assert [i["line"] for i in historia.incidencias_diff(hist, _REL)] == [2]


def test_vault_diff_avisa_de_la_cuarentena(tmp_path):
    from apoyo import correr_tool, entorno
    from vault.kernel import historia

    raiz = tmp_path / "v"
    for carpeta in ("00_System", "07_Knowledge", "99_Index"):
        (raiz / carpeta).mkdir(parents=True)
    (raiz / _REL).write_text("v1\nv2\nv3\n", encoding="utf-8")
    hist = raiz / ".history"
    for texto in ("v1\n", "v1\nv2\n"):
        historia.anexar_patch(hist, _REL, texto)
    _corromper(historia.archivo_patches(hist, _REL), 1)

    env = correr_tool("vault_diff", "--path", _REL, env=entorno(raiz)).envelope
    assert env["ok"] is True, env
    avisos = env.get("history_warnings") or []
    assert [(a["code"], a["line"]) for a in avisos] == [("HISTORY_LINE_QUARANTINED", 2)], env


def test_cadena_sana_no_lleva_avisos(tmp_path):
    from vault.kernel import historia

    hist = tmp_path / ".history"
    for texto in ("a\n", "a\nb\n"):
        historia.anexar_patch(hist, _REL, texto)
    assert historia.incidencias_diff(hist, _REL) == []
    assert _contenidos(hist) == ["a\nb\n", "a\n"]


# ── M-P1-2 ───────────────────────────────────────────────────────────────────

_FENCE = "```python\nsaludo = “hola”  # a — b\nx​ = 1\n```\n"
_PROSA = "Texto con “comillas” y un guion — largo, y `código “inline”`.\n"


def test_sanitize_preserva_fences_y_codigo_inline():
    from vault_encoding import sanitize_content, tramos_de_codigo

    texto = f"{_PROSA}\n{_FENCE}\nFin — ya.\n"
    assert "".join(t for _, t in tramos_de_codigo(texto)) == texto

    limpio, fixes = sanitize_content(texto, preserve_code=True)
    assert _FENCE in limpio                       # bytes del fence intactos
    assert "`código “inline”`" in limpio
    assert 'Texto con "comillas" y un guion -- largo' in limpio
    assert "Fin -- ya." in limpio
    pasos = {f["step"] for f in fixes}
    assert {"normalize_quotes", "normalize_dashes"} <= pasos
    rayas = [f for f in fixes if f["step"] == "normalize_dashes" and f["from"] == "—"]
    assert rayas and rayas[0]["count"] == 2       # prosa de arriba + la de abajo


def test_con_preserve_code_false_se_sanea_todo():
    from vault_encoding import sanitize_content

    limpio, _ = sanitize_content(_FENCE, preserve_code=False)
    assert '"hola"' in limpio and "​" not in limpio


def test_fence_sin_cerrar_se_trata_como_codigo_hasta_el_final():
    from vault_encoding import tramos_de_codigo

    texto = "antes —\n~~~\nresto “literal”\n"
    tramos = tramos_de_codigo(texto)
    assert tramos[-1] == (True, "~~~\nresto “literal”\n")


def test_vault_write_conserva_el_fence_y_devuelve_content_fixes(tmp_path):
    from apoyo import correr_tool, entorno

    # El U+200B lo para antes el anti-poison (fallo cerrado), así que aquí no va.
    fence = _FENCE.replace("​", "")
    raiz = tmp_path / "v"
    for carpeta in ("00_System", "07_Knowledge", "99_Index"):
        (raiz / carpeta).mkdir(parents=True)
    cuerpo = ("Primera línea con un guion — de prosa.\n"
              "Segunda línea que explica el ejemplo.\n"
              f"Tercera línea antes del código.\n\n{fence}")
    corrida = correr_tool("vault_write", "--folder", "07_Knowledge", "--title", "Con codigo",
                          "--content", cuerpo, "--tags", "prueba",
                          env=entorno(raiz, VAULT_AGENT="prueba"))
    env = corrida.envelope
    assert env["ok"] is True, env
    escrita = (raiz / env["path"]).read_text(encoding="utf-8")
    assert fence in escrita
    assert "guion -- de prosa" in escrita
    assert any(f["step"] == "normalize_dashes" for f in env.get("content_fixes", [])), env


# --- P2: D-H4 (clave inyectiva) ---------------------------------------------

from vault.kernel import bloqueo, historia  # noqa: E402

CHOCAN = ("07_Knowledge/sub/x.md", "07_Knowledge/sub__x.md")


def test_dos_rutas_ya_no_comparten_clave():
    assert historia.clave_legada(CHOCAN[0]) == historia.clave_legada(CHOCAN[1])
    assert historia.clave(CHOCAN[0]) != historia.clave(CHOCAN[1])


@pytest.mark.parametrize("rel", ["07_Knowledge/nota.md", "01_Projects/ans/status.md",
                                 "a_b/c-d.md", "raiz.md"])
def test_las_rutas_sin_ambiguedad_conservan_su_clave(rel):
    assert historia.clave(rel) == historia.clave_legada(rel)


@pytest.mark.parametrize("rel", ["a/b__c.md", "a__b/c.md", "a/_b.md", "a_/b.md", "a/b~c.md"])
def test_las_rutas_ambiguas_llevan_sufijo(rel):
    assert "~" in historia.clave(rel)


def test_el_historial_de_una_nota_no_trae_el_de_otra(tmp_path):
    raiz = tmp_path / "v"
    hist = raiz / ".history"
    hist.mkdir(parents=True)
    for rel in CHOCAN:
        (raiz / rel).parent.mkdir(parents=True, exist_ok=True)
        (raiz / rel).write_text(rel, encoding="utf-8")
        historia.nombre_libre(hist, rel).write_text(f"version de {rel}", encoding="utf-8")
        historia.anexar_patch(hist, rel, f"delta de {rel}")
    for rel in CHOCAN:
        textos = [historia.contenido_de_version(raiz, rel, v)
                  for v in historia.linea_temporal(raiz, rel)]
        assert sorted(textos) == sorted([f"version de {rel}", f"delta de {rel}"]), rel


def test_las_claves_legadas_se_adoptan_si_son_de_la_nota(tmp_path):
    raiz = tmp_path / "v"
    hist = raiz / ".history"
    hist.mkdir(parents=True)
    rel = CHOCAN[1]
    (raiz / rel).parent.mkdir(parents=True)
    (raiz / rel).write_text("actual", encoding="utf-8")
    legada = historia.clave_legada(rel)
    (hist / f"{legada}-2026-01-01T00-00-00.md").write_text("vieja", encoding="utf-8")
    # Lectura: se ve sin moverla.
    assert [historia.contenido_de_version(raiz, rel, v)
            for v in historia.versiones(hist, rel)] == ["vieja"]
    # Escritura: se migra a la clave nueva.
    historia.nombre_libre(hist, rel)
    assert not (hist / f"{legada}-2026-01-01T00-00-00.md").exists()
    assert (hist / f"{historia.clave(rel)}-2026-01-01T00-00-00.md").is_file()


def test_las_claves_legadas_ambiguas_no_se_atribuyen(tmp_path):
    raiz = tmp_path / "v"
    hist = raiz / ".history"
    hist.mkdir(parents=True)
    for rel in CHOCAN:
        (raiz / rel).parent.mkdir(parents=True, exist_ok=True)
        (raiz / rel).write_text(rel, encoding="utf-8")
    vieja = hist / f"{historia.clave_legada(CHOCAN[0])}-2026-01-01T00-00-00.md"
    vieja.write_text("¿de cuál?", encoding="utf-8")
    assert historia.versiones(hist, CHOCAN[1]) == []
    historia.nombre_libre(hist, CHOCAN[1])
    assert vieja.is_file(), "no se mueve lo que no se sabe de quién es"


# --- P2: D-H5 / D-H6 (bloqueo) -----------------------------------------------

def test_sin_carpeta_de_locks_el_plazo_manda(tmp_path, monkeypatch):
    objetivo = tmp_path / "v" / "nota.md"
    objetivo.parent.mkdir()
    monkeypatch.setattr(bloqueo, "crear_carpeta_de_locks", lambda raiz: None)
    with pytest.raises(TimeoutError):
        bloqueo.adquirir(objetivo, timeout=0.3)


def test_el_robo_devuelve_una_toma_nueva(tmp_path):
    raiz = tmp_path / ".locks"
    lock_dir = raiz / "n.lock"
    lock_dir.mkdir(parents=True)
    (lock_dir / "owner.json").write_text('{"token": "vivo"}', encoding="utf-8")
    robado = raiz / "n.lock.stale.x"
    assert bloqueo._robar(lock_dir, robado, token_visto="muerto") is False
    assert (lock_dir / "owner.json").read_text(encoding="utf-8") == '{"token": "vivo"}'
    assert not robado.exists()


def test_el_robo_del_huerfano_evaluado_procede(tmp_path):
    raiz = tmp_path / ".locks"
    lock_dir = raiz / "n.lock"
    lock_dir.mkdir(parents=True)
    (lock_dir / "owner.json").write_text('{"token": "muerto"}', encoding="utf-8")
    robado = raiz / "n.lock.stale.x"
    assert bloqueo._robar(lock_dir, robado, token_visto="muerto") is True
    assert not lock_dir.exists() and robado.is_dir()


# --- P2: D-H7 (history_compact) ----------------------------------------------

@pytest.fixture
def compactable(tmp_path):
    import vault_io
    raiz = tmp_path / "v"
    hist = raiz / ".history"
    hist.mkdir(parents=True)
    for i in range(3):
        (hist / f"07_Knowledge__n-2026-01-0{i + 1}T00-00-00.md").write_text(str(i), encoding="utf-8")
    previa = vault_io.set_vault_root(raiz)
    yield hist
    vault_io.set_vault_root(previa)


@pytest.mark.parametrize("keep", [0, -1, True])
def test_keep_menor_que_uno_se_rechaza(compactable, keep):
    from vault.ciclo_de_vida.history_compact import vault_history_compact
    r = vault_history_compact(keep=keep, apply=True)
    assert r["ok"] is False and r["error_code"] == "INVALID_VALUE", r
    assert len(list(compactable.iterdir())) == 3


def test_un_borrado_fallido_no_se_reporta_como_hecho(compactable, monkeypatch):
    from vault.ciclo_de_vida.history_compact import vault_history_compact

    def falla(self, *a, **k):
        raise PermissionError("abierto por otro proceso")

    monkeypatch.setattr(Path, "unlink", falla)
    r = vault_history_compact(keep=1, apply=True)
    assert r["ok"] is False and r["error_code"] == "FILE_WRITE_ERROR", r
    assert len(r["failed_files"]) == 2
