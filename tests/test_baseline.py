"""El dueño único del fichero de baseline (v40.24).

Hasta v40.23 había trece entradas de baseline en doce ficheros y ocho guards
reimplementaban carga y congelado — tres de ellos con el cuerpo literalmente
idéntico. Estos tests fijan las cuatro cosas que ese dueño tiene que garantizar
y que ninguna de las ocho copias garantizaba a la vez: que una baseline ilegible
no se lea como vacía, que reescribirla no borre lo que el módulo no entiende,
que un `objetivo` a medias no cuente como objetivo, y que la pendiente salga de
git en vez de estar escrita.
"""

import json
from datetime import date
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent

import vault_baseline as B  # noqa: E402
import vault_grafo_import as gi  # noqa: E402


# ── Carga ────────────────────────────────────────────────────────────────────

def test_ausente_no_es_lo_mismo_que_corrupta(tmp_path):
    """La distinción entera de AP-51, en dos líneas.

    Ausente es legítimo: una norma recién nacida sin deuda congelada. Corrupta
    no lo es nunca, y leerla como vacía estrena la deuda entera como nueva —
    o peor, la congela en el `--freeze` siguiente sin que nadie la vea pasar.
    """
    assert B.cargar(tmp_path / "no-existe.json", "sitios", "AP-XX") == []
    rota = tmp_path / "rota.json"
    rota.write_text("{no es json", encoding="utf-8")
    with pytest.raises(B.BaselineIlegible, match="corrupta"):
        B.cargar(rota, "sitios", "AP-XX")


def test_una_raiz_que_no_es_objeto_tampoco_se_lee_como_vacia(tmp_path):
    p = tmp_path / "b.json"
    p.write_text('["a", "b"]', encoding="utf-8")
    with pytest.raises(B.BaselineIlegible):
        B.cargar(p, "sitios", "AP-XX")


def test_la_clave_con_otro_tipo_no_pasa_por_lista_vacia(tmp_path):
    """El fallo que v40.23 dejó vivo en `vault_excepcion_declarada` sin verlo:
    la baseline escribía `sitios` y el lector leía `sites`. Nació vacía, así que
    el desajuste no dio la cara — y habría dado como «nuevo» todo lo congelado
    en la primera ejecución tras el primer `--freeze`."""
    p = tmp_path / "b.json"
    p.write_text('{"sitios": {"a": 1}}', encoding="utf-8")
    with pytest.raises(B.BaselineIlegible, match="se esperaba lista"):
        B.cargar(p, "sitios", "AP-XX")


def test_las_trece_baselines_del_repo_se_leen_con_el_dueno():
    """Contraste contra el material real, no contra un fixture.

    Se recorren las entradas que declara el plano: si una deja de poder leerse
    con el contrato, aquí se ve antes que en la puerta.
    """
    import vault_blueprint as BP
    leidas = 0
    for fichero, clave, norma in BP._BASELINES:
        ruta = BP.SCRIPTS_DIR / fichero
        if not ruta.exists():
            continue
        datos = B.cargar_datos(ruta, norma)
        assert clave in datos, f"{fichero}: sin la clave `{clave}` que el plano declara"
        assert B.tamano_congelado(datos[clave]) >= 0
        leidas += 1
    assert leidas >= 12, "el plano dejó de listar las baselines del repo"


# ── Escritura ────────────────────────────────────────────────────────────────

def test_reescribir_no_borra_lo_que_el_modulo_no_entiende(tmp_path):
    """No-derogación. Ahí viven `sites_v1_superseded` y `off_port_crossings`.

    Borrarlas al reescribir sería derogar por descuido — que es como la
    anotación de la migración v1 se perdió una vez, dentro del código escrito
    para conservarla.
    """
    p = tmp_path / "b.json"
    p.write_text(json.dumps({
        "sitios": ["viejo"],
        "sites_v1_superseded": {"reason": "…", "sites": ["a:1"]},
        "otra_lista": [1, 2],
    }), encoding="utf-8")
    B.escribir(p, "sitios", "AP-XX", "nueva descripción", ["nuevo"])
    d = json.loads(p.read_text(encoding="utf-8"))
    assert d["sitios"] == ["nuevo"]
    assert d["description"] == "nueva descripción"
    assert d["sites_v1_superseded"]["sites"] == ["a:1"]
    assert d["otra_lista"] == [1, 2]


def test_se_escribe_con_lf_aunque_el_sistema_sea_windows(tmp_path):
    """El default de Windows traduce a CRLF y mete la baseline entera en el
    diff cada vez que se recongela, escondiendo qué firma entró o salió."""
    p = tmp_path / "b.json"
    B.escribir(p, "sitios", "AP-XX", "d", ["a"])
    assert b"\r\n" not in p.read_bytes()


@pytest.mark.parametrize("sangria", [1, 2, 4])
def test_recongelar_conserva_la_sangria_del_fichero(tmp_path, sangria):
    """Diez de las catorce baselines van con sangría 2 y `escribir` las
    reescribía con 1: un `--freeze` de una sola firma sacaba el fichero entero
    en el diff, que es el ruido que el LF de arriba existe para quitar.
    Medido al congelar `system_writes` en `arch-baseline.json` (820bab7)."""
    p = tmp_path / "b.json"
    previo = {"note": "d", "sitios": ["a"], "otra": {"x": [1, 2]}}
    p.write_bytes((json.dumps(previo, ensure_ascii=False, indent=sangria) + "\n").encode("utf-8"))
    B.escribir(p, "sitios", "AP-XX", "d", ["a", "b"], campo_descripcion="note")
    esperado = dict(previo, sitios=["a", "b"])
    assert p.read_text(encoding="utf-8") == json.dumps(
        esperado, ensure_ascii=False, indent=sangria) + "\n"


def test_una_baseline_nueva_se_escribe_con_la_sangria_de_siempre(tmp_path):
    p = tmp_path / "nueva.json"
    B.escribir(p, "sitios", "AP-XX", "d", ["a"])
    assert p.read_text(encoding="utf-8").startswith('{\n "')


# ── La negativa a crecer ─────────────────────────────────────────────────────

def test_la_negativa_lista_siempre_los_nuevos():
    """Congelar deuda nueva es posible; hacerlo en silencio no.

    Es lo único que el envelope garantiza, y estaba escrito ocho veces con
    mensajes distintos.
    """
    e = B.negativa("t", "freeze", "new_sites", ["a::b", "c::d"], "arréglalo")
    assert e["ok"] is False
    assert e["error_code"] == "DEBT_WOULD_GROW"
    assert e["new_sites"] == ["a::b", "c::d"]
    assert e["recovery"] == "arréglalo"


def test_comparar_devuelve_nuevos_y_resueltos_ordenados():
    assert B.comparar({"b", "a"}, {"b", "z"}) == (["a"], ["z"])


# ── El contrato de `objetivo` ────────────────────────────────────────────────

def test_un_numero_suelto_no_es_un_objetivo():
    """La precondición que la propia deuda declaraba: un `objetivo` sin quién lo
    revisa es una cifra a mano más (AP-47)."""
    assert B.validar_objetivo(12)
    assert B.validar_objetivo({"tamano": 0})
    completo = {"tamano": 0, "fecha_limite": "2027-06-30",
                "cadencia_dias": 180, "dueno": "gobernanza"}
    assert B.validar_objetivo(completo) == []
    assert B.validar_objetivo({**completo, "tamano": -1})
    assert B.validar_objetivo({**completo, "cadencia_dias": 0})
    assert B.validar_objetivo({**completo, "fecha_limite": "junio"})
    assert B.validar_objetivo({**completo, "dueno": " "})


def test_sin_objetivo_no_se_confunde_con_cumplido(tmp_path):
    """No comprometerse no puede salir más barato que comprometerse."""
    p = tmp_path / "b.json"
    p.write_text('{"sitios": ["a", "b"]}', encoding="utf-8")
    assert B.estado_objetivo(p, "sitios", "AP-XX")["estado"] == "sin_objetivo"


@pytest.mark.parametrize("tamano,hoy,esperado", [
    (0, date(2026, 8, 14), "cumple"),
    (3, date(2026, 8, 14), "en_plazo"),
    (3, date(2028, 1, 1), "vencido"),
])
def test_los_tres_estados_de_un_objetivo_vivo(tmp_path, tamano, hoy, esperado):
    p = tmp_path / "b.json"
    p.write_text(json.dumps({
        "sitios": ["x"] * tamano,
        "objetivo": {"tamano": 0, "fecha_limite": "2027-06-30",
                     "cadencia_dias": 180, "dueno": "gobernanza"},
    }), encoding="utf-8")
    assert B.estado_objetivo(p, "sitios", "AP-XX", hoy=hoy)["estado"] == esperado


def test_un_objetivo_a_medias_se_publica_como_invalido_y_no_como_cumplido(tmp_path):
    p = tmp_path / "b.json"
    p.write_text('{"sitios": [], "objetivo": {"tamano": 0}}', encoding="utf-8")
    e = B.estado_objetivo(p, "sitios", "AP-XX")
    assert e["estado"] == "objetivo_invalido" and e["problemas"]


_COMPLETO = {"tamano": 0, "fecha_limite": "2027-06-30",
             "cadencia_dias": 180, "dueno": "meta_toolkit"}


def test_dos_baselines_en_un_fichero_tienen_cada_una_su_objetivo(tmp_path):
    """`arch-baseline.json` congela `crossings` y `off_port_crossings`: un solo
    `objetivo` por fichero les obligaba a compartir meta, y entonces una de las
    dos llevaría un compromiso que nadie decidió para ella."""
    p = tmp_path / "b.json"
    p.write_text(json.dumps({
        "a": ["x"] * 5, "b": ["y"] * 2,
        "objetivos_por_clave": {"a": {**_COMPLETO, "tamano": 3},
                                "b": {**_COMPLETO, "tamano": 2}},
    }), encoding="utf-8")
    hoy = date(2026, 10, 9)
    assert B.estado_objetivo(p, "a", "X", hoy=hoy)["estado"] == "en_plazo"
    assert B.estado_objetivo(p, "b", "X", hoy=hoy)["estado"] == "cumple"
    assert B.objetivo_de(p, "X", clave="a")["tamano"] == 3


def test_una_baseline_que_no_es_deuda_lo_declara_con_motivo(tmp_path):
    """El contrato de campos crece por diseño: un objetivo de encoger sería
    falso, y `sin objetivo` lo publicaría como compromiso pendiente."""
    p = tmp_path / "b.json"
    p.write_text(json.dumps({"stable": {"t": ["f"]},
                             "sin_objetivo_porque": "es el contrato, crece"}),
                 encoding="utf-8")
    e = B.estado_objetivo(p, "stable", "X")
    assert e["estado"] == "no_aplica" and e["motivo"] == "es el contrato, crece"
    p.write_text(json.dumps({"stable": {}, "sin_objetivo_porque": "  "}), encoding="utf-8")
    assert B.estado_objetivo(p, "stable", "X")["estado"] == "objetivo_invalido"


def test_los_objetivos_declarados_en_el_repo_son_validos():
    """Contraste contra el material real: un objetivo inválido en el repo sería
    peor que ninguno, porque el plano lo publicaría como declarado."""
    import vault_blueprint as BP
    for fichero, _clave, norma in BP._BASELINES:
        ruta = BP.SCRIPTS_DIR / fichero
        if not ruta.exists():
            continue
        objetivo = B.objetivo_de(ruta, norma, clave=_clave)
        if objetivo is not None:
            assert B.validar_objetivo(objetivo) == [], fichero


# ── La pendiente ─────────────────────────────────────────────────────────────

def test_la_pendiente_no_esta_escrita_en_ningun_fichero():
    """Escribirla sería afirmar sobre la historia sin que git la respalde
    (AP-53). Sale de `git log` cada vez, y por eso no puede envejecer."""
    import vault_blueprint as BP
    for fichero, _clave, norma in BP._BASELINES:
        ruta = BP.SCRIPTS_DIR / fichero
        if not ruta.exists():
            continue
        datos = B.cargar_datos(ruta, norma)
        assert "pendiente" not in datos, fichero
        assert "slope" not in datos, fichero


def test_la_pendiente_de_una_baseline_del_repo_sale_de_git():
    """Sobre una que ya tiene historia. Si git no está, se dice — una serie
    vacía se leería como «esta deuda nunca se movió»."""
    p = RAIZ / "scripts" / "blame-baseline.json"
    r = B.pendiente(p, "sites", "AP-51", ultimos=5)
    assert r["disponible"] is True
    assert r["muestras"] >= 1
    for punto in r["serie"]:
        assert isinstance(punto["tamano"], int)


def test_sin_git_la_pendiente_lo_dice_en_vez_de_devolver_serie_vacia(monkeypatch):
    def revienta(*a, **k):
        raise OSError("git no está")
    monkeypatch.setattr(B.subprocess, "run", revienta)
    r = B.pendiente(RAIZ / "scripts" / "blame-baseline.json", "sites", "AP-51")
    assert r["disponible"] is False and r["serie"] == []


def _repo_con_historia(tmp_path, tamanos):
    import subprocess
    def git(*a):
        subprocess.run(["git", *a], cwd=tmp_path, check=True, capture_output=True)
    git("init", "-q")
    git("config", "user.email", "t@t")
    git("config", "user.name", "t")
    ruta = tmp_path / "b.json"
    for n in tamanos:
        ruta.write_text(json.dumps({"sitios": list(range(n))}), encoding="utf-8")
        git("add", "b.json")
        git("commit", "-q", "-m", f"t{n}")
    return ruta, git


def test_la_pendiente_es_la_misma_antes_y_despues_del_commit(tmp_path, monkeypatch):
    """m166 existió solo para esto: el commit que tocaba una baseline desplazaba
    la ventana de `git log -N` y el plano regenerado antes del commit dejaba de
    estar al día después. Con el cambio en curso contado como un punto, la
    ventana es la misma en los dos lados del commit."""
    ruta, git = _repo_con_historia(tmp_path, [9, 8, 7, 6, 5])
    monkeypatch.setattr(B, "REPO_ROOT", tmp_path)
    ruta.write_text(json.dumps({"sitios": [1, 2]}), encoding="utf-8")
    antes = B.pendiente(ruta, "sitios", "AP-XX", ultimos=4)
    git("add", "b.json")
    git("commit", "-q", "-m", "t2")
    despues = B.pendiente(ruta, "sitios", "AP-XX", ultimos=4)
    assert [x["tamano"] for x in antes["serie"]] == [7, 6, 5, 2]
    assert [x["tamano"] for x in antes["serie"]] == [x["tamano"] for x in despues["serie"]]
    assert antes["delta"] == despues["delta"]
    assert antes["serie"][-1]["commit"] == "en_curso"


def test_sin_cambio_en_curso_no_se_inventa_un_punto(tmp_path, monkeypatch):
    ruta, _git = _repo_con_historia(tmp_path, [3, 2])
    monkeypatch.setattr(B, "REPO_ROOT", tmp_path)
    r = B.pendiente(ruta, "sitios", "AP-XX", ultimos=5)
    assert [x["tamano"] for x in r["serie"]] == [3, 2]
    assert all(x["commit"] != "en_curso" for x in r["serie"])


def test_la_pendiente_no_lanza_un_proceso_por_commit(tmp_path, monkeypatch):
    """Auditoría del 2026-10-15: `pendiente` lanzaba un `git show` por commit de
    la ventana, y el plano la pide para cada baseline — 159 procesos y ~9 s por
    `vault_blueprint --check`. El coste no puede crecer con la historia: se
    cuentan los procesos con dos historias de largo distinto y deben coincidir.
    """
    import subprocess
    real = subprocess.run
    def contar(historia, sub):
        ruta, _git = _repo_con_historia(tmp_path / sub, historia)
        monkeypatch.setattr(B, "REPO_ROOT", tmp_path / sub)
        llamadas = []
        def espia(*a, **k):
            llamadas.append(a[0] if a else k.get("args"))
            return real(*a, **k)
        monkeypatch.setattr(subprocess, "run", espia)
        try:
            r = B.pendiente(ruta, "sitios", "AP-XX", ultimos=20)
        finally:
            monkeypatch.setattr(subprocess, "run", real)
        return r, len(llamadas)
    (tmp_path / "corta").mkdir()
    (tmp_path / "larga").mkdir()
    corta, n_corta = contar([3, 2], "corta")
    larga, n_larga = contar([9, 8, 7, 6, 5, 4, 3, 2], "larga")
    assert [x["tamano"] for x in corta["serie"]] == [3, 2]
    assert [x["tamano"] for x in larga["serie"]] == [9, 8, 7, 6, 5, 4, 3, 2]
    assert n_larga == n_corta, (n_corta, n_larga)


def _repo_con_varias(tmp_path, historias):
    """Un repo con una baseline por historia; cada commit toca todas las que
    aún tienen tamaño en ese paso, como un `--freeze` que salda varias."""
    import subprocess
    def git(*a):
        subprocess.run(["git", *a], cwd=tmp_path, check=True, capture_output=True)
    git("init", "-q")
    git("config", "user.email", "t@t")
    git("config", "user.name", "t")
    rutas = [tmp_path / f"b{i}.json" for i in range(len(historias))]
    for paso in range(max(len(h) for h in historias)):
        for ruta, historia in zip(rutas, historias):
            if paso < len(historia):
                ruta.write_text(json.dumps({"sitios": list(range(historia[paso]))}),
                                encoding="utf-8")
                git("add", ruta.name)
        git("commit", "-q", "-m", f"paso {paso}")
    return rutas, git


def test_las_pendientes_de_todas_las_baselines_no_lanzan_procesos_por_baseline(
        tmp_path, monkeypatch):
    """Tras 0238503 quedaban tres procesos de git por baseline (`show` de HEAD,
    `log`, `cat-file`): el plano pide quince y pagaba ~3,5 s de los ~5 s de
    `vault_blueprint --check` (auditoría del 2026-10-15, pendiente c). El
    coste no puede crecer con el número de baselines: se cuentan los procesos
    con una y con tres, y deben coincidir. La serie de cada una, la suya."""
    import subprocess
    real = subprocess.run
    rutas, _git = _repo_con_varias(tmp_path, [[5, 4, 3], [2, 2], [7, 6, 5, 1]])
    monkeypatch.setattr(B, "REPO_ROOT", tmp_path)
    rutas[1].write_text(json.dumps({"sitios": [0]}), encoding="utf-8")  # en curso

    def contar(entradas):
        llamadas = []
        def espia(*a, **k):
            llamadas.append(a[0] if a else k.get("args"))
            return real(*a, **k)
        monkeypatch.setattr(subprocess, "run", espia)
        try:
            r = B.pendientes(entradas, ultimos=20)
        finally:
            monkeypatch.setattr(subprocess, "run", real)
        return r, len(llamadas)

    todas = [(r, "sitios", "AP-XX") for r in rutas]
    (una,), n_una = contar(todas[:1])
    varias, n_varias = contar(todas)
    assert n_varias == n_una, (n_una, n_varias)
    assert [x["tamano"] for x in una["serie"]] == [5, 4, 3]
    assert [[x["tamano"] for x in r["serie"]] for r in varias] == [
        [5, 4, 3], [2, 1], [7, 6, 5, 1]]  # reescribir lo mismo no es un commit del fichero
    assert varias[1]["serie"][-1]["commit"] == "en_curso"
    # Y es lo mismo que pedirlas de una en una.
    assert varias == [B.pendiente(*e, ultimos=20) for e in todas]


def test_las_pendientes_respetan_la_ventana_de_cada_baseline(tmp_path, monkeypatch):
    rutas, _git = _repo_con_varias(tmp_path, [[9, 8, 7, 6], [3, 2]])
    monkeypatch.setattr(B, "REPO_ROOT", tmp_path)
    r = B.pendientes([(x, "sitios", "AP-XX") for x in rutas], ultimos=3)
    assert [[x["tamano"] for x in p["serie"]] for p in r] == [[8, 7, 6], [3, 2]]


def test_un_commit_con_la_baseline_rota_se_salta_sin_romper_la_lectura(tmp_path, monkeypatch):
    """Leer todos los blobs de una vez no puede convertir uno ilegible en un
    corte de la serie: se salta ese y se siguen leyendo los demás."""
    import subprocess
    ruta, git = _repo_con_historia(tmp_path, [5, 4])
    ruta.write_bytes(b'{"sitios": [1, 2,' + bytes([13, 10]))
    git("add", "b.json")
    git("commit", "-q", "-m", "roto")
    ruta.write_text(json.dumps({"sitios": [1]}), encoding="utf-8")
    git("add", "b.json")
    git("commit", "-q", "-m", "t1")
    monkeypatch.setattr(B, "REPO_ROOT", tmp_path)
    r = B.pendiente(ruta, "sitios", "AP-XX", ultimos=10)
    assert [x["tamano"] for x in r["serie"]] == [5, 4, 1]


# ── La duplicación que esto vino a cerrar ────────────────────────────────────

def test_ningun_guard_conserva_su_propia_carga_de_baseline():
    """AP-57: el cuerpo estaba copiado en cuatro módulos, palabra por palabra.

    Se comprueba por la forma que delataba la copia —leer y parsear el fichero
    de baseline dentro del propio guard—, no por el nombre de la función: los
    `_baseline()` locales siguen existiendo, reducidos a delegación, porque la
    no-derogación conserva el contrato de llamada.
    """
    migrados = ["vault_criterios", "vault_ciclos", "vault_kernel",
                "vault_fuente_unica", "vault_excepcion_declarada"]
    for modulo in migrados:
        fuente = gi.codigo_de(RAIZ / "scripts" / f"{modulo}.py").read_text(encoding="utf-8")
        assert "BASELINE.read_text" not in fuente, modulo
        assert "BASELINE.write_text" not in fuente, modulo
        assert "vault_baseline" in fuente, modulo


def test_el_dueno_no_importa_ninguna_tool():
    """Fan-out cero. Lo consumen guards del meta-toolkit y también tools que
    miden vaults; una dependencia hacia arriba desde aquí invertiría la
    dirección que AP-59 vigila.

    La excepción son las **hojas del kernel**: módulos que no importan ningún
    `vault_*` a su vez, así que depender de ellos no puede crear una dependencia
    hacia arriba ni un ciclo. `vault_subproceso` (v40.30) es una de ellas, y la
    alternativa a importarla era escribir `encoding="utf-8"` a mano en las dos
    llamadas de este fichero — o sea, dos copias más de un criterio que acababa
    de estrenar dueño (AP-57). La lista se escribe a mano a propósito: si crece
    sin que nadie lo note, este test ha dejado de decir algo.

    Creció el 2026-10-16 con `vault_grafo_import`, otra hoja de solo
    biblioteca estándar: al mudarse el dueño a `vault/kernel/`, `REPO_ROOT` ya
    no podía salir de su `__file__` y sale del directorio del programa.
    """
    HOJAS_DEL_KERNEL = {"vault_subproceso", "vault_grafo_import"}
    fuente = gi.codigo_de(RAIZ / "scripts" / "vault_baseline.py").read_text(encoding="utf-8")
    for linea in fuente.splitlines():
        if not linea.startswith(("import ", "from ")):
            continue
        if any(hoja in linea for hoja in HOJAS_DEL_KERNEL):
            continue
        assert "vault_" not in linea, linea

    # Y que la hoja siga siendo hoja: si algún día importa el toolkit, esta
    # exención pasa a tapar justo la dependencia que el test vigila.
    for hoja in HOJAS_DEL_KERNEL:
        cuerpo = gi.codigo_de(RAIZ / "scripts" / f"{hoja}.py").read_text(encoding="utf-8")
        for linea in cuerpo.splitlines():
            if linea.startswith(("import ", "from ")):
                assert "vault_" not in linea, f"{hoja}: {linea}"


def test_ninguna_baseline_del_repo_queda_sin_compromiso():
    """Deuda #8: cada baseline declara a cuánto encoge, para cuándo y quién lo
    revisa, o por qué no aplica. Las cifras las aprobó el usuario el 2026-10-09
    sobre una propuesta medida; no se derivan de nada y por eso están escritas."""
    import vault_blueprint as BP
    sin = []
    for fichero, clave, norma in BP._BASELINES:
        ruta = BP.SCRIPTS_DIR / fichero
        if not ruta.exists():
            continue
        e = B.estado_objetivo(ruta, clave, norma)
        if e["estado"] in ("sin_objetivo", "objetivo_invalido"):
            sin.append(f"{fichero}:{clave}")
    assert sin == []


def test_baselines_intactas_restores_rewritten_and_created_files(tmp_path):
    import vault_baseline

    existente = tmp_path / "a-baseline.json"
    existente.write_bytes(b'{"sites": [1, 2]}\n')
    with vault_baseline.baselines_intactas(tmp_path) as reescritas:
        existente.write_bytes(b'{"sites": [1]}\n')
        (tmp_path / "b-baseline.json").write_bytes(b"{}\n")
    assert existente.read_bytes() == b'{"sites": [1, 2]}\n'
    assert not (tmp_path / "b-baseline.json").exists()
    assert sorted(reescritas) == ["a-baseline.json", "b-baseline.json"]


def test_an_audited_freeze_example_never_changes_repository_baselines():
    """The gate runs each documented example; `--freeze` must not rewrite tracked files."""
    import vault_smoke
    from apoyo import SCRIPTS

    antes = {p.name: p.read_bytes() for p in SCRIPTS.glob("*-baseline.json")}
    vault_smoke.run_one("vault_tests_higiene", argv=[
        vault_smoke.sys.executable, str(SCRIPTS / "vault_tests_higiene.py"), "--freeze"])
    assert {p.name: p.read_bytes() for p in SCRIPTS.glob("*-baseline.json")} == antes


def test_una_firma_pegada_a_mano_en_la_baseline_se_ve(tmp_path, monkeypatch):
    """G-2 (revisión adversarial 2026-11-30): pegar en el JSON la firma que el
    envelope rojo lista ponía la puerta en verde. Contra HEAD se ve, y solo una
    admisión con motivo y dueño la deja pasar."""
    ruta, _git = _repo_con_historia(tmp_path, [2])
    monkeypatch.setattr(B, "REPO_ROOT", tmp_path)
    entrada = [(ruta, "sitios", "AP-XX")]
    assert B.crecidas(entrada)["crecidas"] == []

    ruta.write_text(json.dumps({"sitios": [0, 1, "mod::f::abc"]}), encoding="utf-8")
    r = B.crecidas(entrada)
    assert r["disponible"] is True
    assert r["crecidas"][0]["nuevos"] == ["mod::f::abc"]

    sin_dueno = {"sitios": [0, 1, "mod::f::abc"],
                 "admitidos": [{"firma": "mod::f::abc", "por_que": "x"}]}
    ruta.write_text(json.dumps(sin_dueno), encoding="utf-8")
    assert B.crecidas(entrada)["crecidas"], "una admisión sin dueño no vale"

    sin_dueno["admitidos"][0]["dueno"] = "humano"
    ruta.write_text(json.dumps(sin_dueno), encoding="utf-8")
    assert B.crecidas(entrada)["crecidas"] == []


def test_encoger_no_es_crecer(tmp_path, monkeypatch):
    ruta, _git = _repo_con_historia(tmp_path, [3])
    monkeypatch.setattr(B, "REPO_ROOT", tmp_path)
    ruta.write_text(json.dumps({"sitios": [0]}), encoding="utf-8")
    assert B.crecidas([(ruta, "sitios", "AP-XX")])["crecidas"] == []
