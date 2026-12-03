"""El filtro de las expresiones regulares del estándar.

Las regex de este repo no son detalle de implementación: son el **filtro por el
que pasa el dato ajeno**. `vault_ingest` es la única superficie de escritura, y
lo que entra por ahí lo leen después los extractores de wikilinks, el auditor de
normas y el validador de mermaid. Una regex mala en ese camino no da un
resultado peor: da un resultado *distinto* del que el consumidor espera, o no da
ninguno porque la tool se quedó colgada.

Este fichero barre **todas** las regex literales de `scripts/`, `cli/` y
`vault/` por AST —no por grep, que cuenta las de dentro de docstrings— y les
exige cuatro cosas:

1. **Compilan sin avisos.** `vault_regex.RE_MIXED_BRACKETS` se escribía con los
   ejemplos literales en los comentarios de un patrón `re.VERBOSE`, y el
   compilador leía los corchetes del comentario: `FutureWarning: Possible nested
   set`. El día que Python lo convierta en error, el módulo que valida cada
   wikilink de cada vault deja de importarse.
2. **Ninguna casa la cadena vacía.** Un patrón que acepta el vacío convierte
   «no encontré nada» en «encontré algo vacío», que es la forma de AP-51 que
   vive en las regex: el fallo se presenta como un dato.
3. **Ninguna escala peor que lineal.** Es la propiedad cara. Una línea de
   64.000 espacios tardaba 137 segundos en el detector de marcadores
   pendientes, y una tirada de corchetes ponía el extractor de wikilinks en
   cuadrático limpio. Ambas entradas llegan por `vault_ingest` desde material
   que el estándar no escribió.
4. **Los patrones de ruta entienden los dos separadores.** Un patrón que solo
   contempla `/` mide de menos en Windows, que es donde este repo se desarrolla.

El barrido es un guard, no una lista: una regex nueva entra en él sin que nadie
la registre. Es a propósito — el registro que hay que acordarse de actualizar es
el que se queda atrás.
"""

import ast
import re
import time
import warnings
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent

#: Métodos de `re` cuyo primer argumento posicional es el patrón.
_METODOS_RE = {
    "compile", "match", "search", "fullmatch",
    "findall", "finditer", "sub", "subn", "split",
}

#: Umbral de la comprobación de escala. Los cebos son de 2.000 caracteres; un
#: patrón lineal los resuelve en microsegundos, así que 50 ms ya es un factor
#: enorme. No se afina más: medir tiempos en CI es ruidoso y lo que se busca
#: aquí es la diferencia entre lineal y cuadrático, no una regresión de un 20%.
#:
#: superseded_by v40.35 — con 2.000 caracteres la diferencia no se veía: trece
#: regex cuadráticas tardaban de 3 a 17 ms y solo cruzaban el umbral con la
#: máquina cargada, así que el guard salía verde o rojo según la carga y cada
#: rojo parecía ruido. Los cebos son ahora de `_LARGO` caracteres: un patrón
#: cuadrático tarda cientos de milisegundos y uno lineal, uno o dos. El umbral
#: no se toca; lo que crece es la distancia entre las dos clases.
_UMBRAL_MS = 50.0
_LARGO = 20_000

#: Entradas hostiles: tiradas del mismo carácter, que es lo que dispara el
#: retroceso cuando un cuantificador goloso puede empezar en cada posición.
#:
#: Hueco declarado: tiradas **alternas** sin cierre (`[a[a[a…`, `(a(a…`). Con
#: ellas `vault_mermaid_reglas._NODE_SHAPES` sigue siendo cuadrática —137 ms
#: con 8.000 caracteres en una sola línea de un bloque mermaid—. La forma
#: lineal evidente (que la etiqueta excluya su apertura) se probó y cambia 13
#: líneas reales de /ans: etiquetas entrecomilladas con corchetes dentro, que
#: hoy se leen bien. Cerrarlo exige tratar las comillas en la etiqueta, no un
#: cebo nuevo; mientras tanto el cebo no está, y este párrafo dice por qué.
_CEBOS = [
    " " * _LARGO,
    "\t" * _LARGO,
    "a" * _LARGO,
    "[" * _LARGO,
    "]" * _LARGO,
    "[[" * (_LARGO // 2),
    "-" * _LARGO,
    "#" * _LARGO,
    "*" * _LARGO,
    "x " * (_LARGO // 2),
]


def _regex_literales():
    """Toda regex escrita como literal en el código, con su ubicación.

    Por AST y no por grep: los ejemplos de dentro de las docstrings —incluido
    el de `vault_error_contract`, que documenta lo que **no** hay que hacer— no
    son código y no deben contarse.
    """
    encontradas = []
    for carpeta in ("scripts", "cli", "vault"):
        raiz = REPO_ROOT / carpeta
        if not raiz.exists():
            continue
        for fichero in sorted(raiz.rglob("*.py")):
            # `_archived/` guarda lo reemplazado por la no-derogación: se
            # conserva por contrato, no se ejecuta. Exigirle propiedades a
            # código que nadie llama convierte el guard en ruido.
            if "_archived" in fichero.parts:
                continue
            try:
                arbol = ast.parse(fichero.read_text(encoding="utf-8"))
            except SyntaxError:
                continue
            for nodo in ast.walk(arbol):
                if not (isinstance(nodo, ast.Call)
                        and isinstance(nodo.func, ast.Attribute)
                        and nodo.func.attr in _METODOS_RE
                        and getattr(nodo.func.value, "id", "") == "re"
                        and nodo.args):
                    continue
                primero = nodo.args[0]
                if isinstance(primero, ast.Constant) and isinstance(
                        primero.value, str):
                    ruta = fichero.relative_to(REPO_ROOT).as_posix()
                    encontradas.append((f"{ruta}:{nodo.lineno}", primero.value))
    return encontradas


REGEX = _regex_literales()


def _regex_en_bucle():
    """Cada `re.<método>(literal)` que vive dentro de un bucle.

    Por AST y no por grep: el patrón tiene que ser **literal** —una variable
    con el patrón ya compilado no se busca en la caché, se usa— y el bucle
    tiene que ser un `for`/`while`, no una comprehension.
    """
    encontradas = []

    def visitar(nodo, en_bucle):
        if isinstance(nodo, (ast.For, ast.AsyncFor, ast.While)):
            en_bucle = True
        if (en_bucle and isinstance(nodo, ast.Call)
                and isinstance(nodo.func, ast.Attribute)
                and nodo.func.attr in _METODOS_RE
                and getattr(nodo.func.value, "id", "") == "re"
                and nodo.args
                and isinstance(nodo.args[0], ast.Constant)
                and isinstance(nodo.args[0].value, str)):
            encontradas.append(
                f"{nodo.lineno}: {nodo.args[0].value[:60]!r}")
        for hijo in ast.iter_child_nodes(nodo):
            visitar(hijo, en_bucle)

    for carpeta in ("scripts", "cli", "vault"):
        raiz = REPO_ROOT / carpeta
        if not raiz.exists():
            continue
        for fichero in sorted(raiz.rglob("*.py")):
            if "_archived" in fichero.parts:
                continue
            try:
                arbol = ast.parse(fichero.read_text(encoding="utf-8"))
            except SyntaxError:
                continue
            visitar(arbol, False)
    return encontradas


def test_el_barrido_encuentra_regex():
    """Si el extractor se rompe, los otros tres tests pasan vacíos.

    Un guard que no encuentra nada no se distingue de uno que ya no tiene nada
    que encontrar. El umbral es holgado a propósito: mide que el AST sigue
    funcionando, no cuántas regex hay —eso sería una cifra a mano, AP-47—.
    """
    assert len(REGEX) > 200, (
        f"el extractor por AST solo encontró {len(REGEX)} regex; el barrido "
        "está midiendo de menos y los demás tests de este fichero no prueban "
        "nada")


def test_ninguna_regex_compila_con_aviso():
    """Compilar con `FutureWarning` es un error diferido, no un aviso.

    El caso real: los comentarios de un patrón `re.VERBOSE` llevaban los
    ejemplos literales (`# ][[`) y el compilador leía esos corchetes.
    """
    culpables = []
    for ubicacion, patron in REGEX:
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            try:
                re.compile(patron)
            except Exception as exc:  # noqa: BLE001 — el tipo va en el informe
                culpables.append(f"{ubicacion}: {type(exc).__name__}: {exc}")
    assert not culpables, "regex que no compilan limpias:\n  " + "\n  ".join(
        culpables)


def test_ninguna_regex_casa_la_cadena_vacia():
    """Un patrón que acepta el vacío devuelve hallazgos que no existen."""
    culpables = [
        f"{ubicacion}: {patron[:60]!r}"
        for ubicacion, patron in REGEX
        if re.compile(patron).match("")
    ]
    assert not culpables, (
        "regex que casan la cadena vacía y por tanto encuentran algo en la "
        "nada:\n  " + "\n  ".join(culpables))


def _mejor_de_tres(compilada, cebo: str) -> float:
    """Milisegundos de `search`, mínimo de tres pasadas.

    En un runner cargado, una sola pasada mide el planificador más que la
    regex. El mínimo de varias es lo que mide «cuánto tarda esto», no «cuánta
    cola había».
    """
    mejor = None
    for _ in range(3):
        inicio = time.perf_counter()
        try:
            compilada.search(cebo)
        except Exception:  # noqa: BLE001 — lo reporta el test de compilación
            pass
        transcurrido = (time.perf_counter() - inicio) * 1000
        mejor = transcurrido if mejor is None else min(mejor, transcurrido)
    return mejor or 0.0


#: BUG-039 (2026-12-02): `_MARCADORES_PENDIENTE` tardó 51 ms contra 50 en un
#: runner Windows de CI y pasó al relanzar. Un umbral absoluto de reloj de
#: pared no separa «lineal y algo lento hoy» de «cuadrático»: lo que los separa
#: es la pendiente. Con el doble de entrada, lo lineal tarda ~2×, lo cuadrático
#: ~4× y lo exponencial no termina. Por encima del umbral se mide la pendiente
#: y solo cuenta como lenta la que crece más que linealmente, o la que es tan
#: lenta que ningún runner la excusa (`_TECHO_MS`).
_PENDIENTE_MAXIMA = 3.0
_TECHO_MS = 10 * _UMBRAL_MS


def _escala_peor_que_lineal(ms_entero: float, ms_mitad: float) -> bool:
    if ms_entero <= _UMBRAL_MS:
        return False
    if ms_entero > _TECHO_MS:
        return True
    return ms_entero / max(ms_mitad, 0.001) > _PENDIENTE_MAXIMA


@pytest.mark.parametrize("entero,mitad,lenta", [
    (10.0, 5.0, False),    # rápida: no se mira la pendiente
    (51.0, 25.0, False),   # BUG-039: lineal rozando el umbral
    (80.0, 20.0, True),    # cuadrática: 4× con el doble de entrada
    (900.0, 450.0, True),  # lineal, pero por encima del techo
])
def test_el_oraculo_mide_la_pendiente_no_el_reloj(entero, mitad, lenta):
    assert _escala_peor_que_lineal(entero, mitad) is lenta


def test_ninguna_regex_escala_peor_que_lineal():
    """La propiedad cara: entrada hostil de `_LARGO` caracteres.

    Las dos que fallaban llegaban desde material ajeno vía `vault_ingest`: una
    línea de espacios en el detector de marcadores pendientes y una tirada de
    corchetes en el extractor de wikilinks.
    """
    lentas = []
    for ubicacion, patron in REGEX:
        try:
            compilada = re.compile(patron)
        except Exception:  # noqa: BLE001 — lo reporta el test de compilación
            continue
        for cebo in _CEBOS:
            entero = _mejor_de_tres(compilada, cebo)
            if entero <= _UMBRAL_MS:
                continue
            mitad = _mejor_de_tres(compilada, cebo[: len(cebo) // 2])
            if _escala_peor_que_lineal(entero, mitad):
                lentas.append(f"{ubicacion}: {entero:.0f} ms (mitad {mitad:.0f} ms)"
                              f" — {patron[:50]!r}")
                break
    assert not lentas, (
        f"regex que con {_LARGO} caracteres hostiles pasan de {_UMBRAL_MS:.0f} ms "
        f"y crecen más que linealmente (o pasan de {_TECHO_MS:.0f} ms); a escala "
        "de una nota real eso es un cuelgue:\n  " + "\n  ".join(lentas))


def test_ninguna_regex_se_busca_en_la_cache_dentro_de_un_bucle():
    """En un bucle, el patrón se busca en la caché de `re` en cada iteración.

    La caché existe —512 patrones—, así que no se recompila: lo que se
    repite es la búsqueda, y se paga por elemento y no por llamada. En un
    bucle sobre las notas de un vault eso son miles de lookups por llamada.

    La forma correcta es compilar una vez, fuera del bucle, y usar el patrón:
    `PATRON.match(x)`. Medido el 2026-10-28: 53 llamadas de esa forma en 23
    ficheros, entre ellas el contador de tokens —que se llama por cada
    fragmento— y el conteo de palabras de cada nota.
    """
    culpables = _regex_en_bucle()
    assert not culpables, (
        "regex literales dentro de un bucle: se buscan en la caché de `re` "
        "por cada elemento. Compila el patrón una vez, fuera del bucle:\n  "
        + "\n  ".join(culpables))


def test_el_extractor_de_wikilinks_tiene_un_solo_dueno():
    """AP-50: la decisión se toma en `vault_regex`, no en nueve módulos.

    Estaba escrito a mano en nueve sitios y las copias divergían: ocho
    extraían `Nota#Sección` como destino —un fichero que no existe— y solo
    `vault_foreign_check`, la tool de la regla 7, resolvía el ancla. Encima
    todas eran cuadráticas. El guard no mira la lentitud (de eso va el test
    anterior) sino la reaparición de la copia.

    Se marca la **forma concreta** que se consolidó —destino capturado más
    rama de alias opcional— y no cualquier patrón que mencione corchetes: el
    detector de enlaces vacíos, la fila de tabla del índice de secciones y el
    anclado a ruta de `cli/safety.py` son decisiones distintas con dueño
    propio, y acusarlas convertiría el guard en ruido que alguien desactiva.
    """
    # Destino capturado con clase negada, seguido de una alternativa opcional:
    # `\[\[([^\]...]+)(?:...)?\]\]`. Es la firma del extractor, no la de
    # cualquier uso de `[[`.
    firma = re.compile(r"\\\[\\\[\(\[\^[^)]*\]\+\)\(\?:")
    #: Dueño desde v40.35: ``vault.kernel.regex`` (AP-50). ``scripts/vault_regex.py``
    #: re-exporta desde ahí.
    DUENOS = ("scripts/vault_regex.py", "vault/kernel/regex.py")
    culpables = [
        f"{ubicacion}: {patron[:50]!r}"
        for ubicacion, patron in REGEX
        if firma.search(patron)
        and not any(ubicacion.startswith(d) for d in DUENOS)
    ]
    assert not culpables, (
        "extractores de wikilink escritos a mano fuera de vault_regex; usa "
        "RE_WIKILINK, RE_WIKILINK_CON_ALIAS o RE_WIKILINK_DESTINO:\n  "
        + "\n  ".join(culpables))


def test_las_tres_variantes_del_dueno_coinciden_donde_deben():
    """Las tres se conservan porque difieren a propósito, no por descuido.

    `RE_WIKILINK_DESTINO` resuelve el ancla de encabezado; las otras dos no.
    Fijar aquí en qué coinciden y en qué no evita que alguien las "unifique"
    creyendo que la diferencia era un despiste.
    """
    from vault_regex import (RE_WIKILINK, RE_WIKILINK_CON_ALIAS,
                             RE_WIKILINK_DESTINO)

    assert RE_WIKILINK.findall("[[Nota|alias]]") == ["Nota"]
    assert RE_WIKILINK_CON_ALIAS.findall("[[Nota|alias]]") == [("Nota", "alias")]
    assert RE_WIKILINK_DESTINO.findall("[[Nota|alias]]") == ["Nota"]

    # La diferencia declarada: el ancla de encabezado.
    assert RE_WIKILINK.findall("[[Nota#Seccion]]") == ["Nota#Seccion"]
    assert RE_WIKILINK_DESTINO.findall("[[Nota#Seccion]]") == ["Nota"]

    # Ninguna inventa un enlace atravesando corchetes rotos. La versión vieja
    # sí lo hacía: sobre el manifiesto extraía "enlaces" de un párrafo entero.
    roto = "texto [[[[nota]] mas texto y luego [[Buena]]"
    for patron in (RE_WIKILINK, RE_WIKILINK_DESTINO):
        assert "Buena" in patron.findall(roto)
        assert not any(" mas texto" in x for x in patron.findall(roto))


def test_ningun_patron_de_ruta_ignora_el_separador_de_windows():
    """Una ruta se escribe con `\\` en la plataforma donde se desarrolla esto.

    Solo se miran los patrones que hablan de rutas —los que citan una carpeta
    del vault o una extensión— para no acusar a cualquier `/` suelto.
    """
    pista = re.compile(r"\d\d_[A-Z]|\\\.md|/\*\*|00_System")
    culpables = [
        f"{ubicacion}: {patron[:60]!r}"
        for ubicacion, patron in REGEX
        if pista.search(patron) and "/" in patron and "\\\\" not in patron
    ]
    assert not culpables, (
        "patrones de ruta que solo contemplan `/` y por tanto miden de menos "
        "en Windows:\n  " + "\n  ".join(culpables))
