#!/usr/bin/env python3
"""El fichero de baseline: un dueño, un contrato, una sola negativa a crecer.

Hasta v40.23 había **trece entradas de baseline en doce ficheros** y, de los
diez guards que las leen, **ocho reimplementaban carga y congelado**. Tres de
esos ocho —`vault_criterios._baseline`, `vault_ciclos._baseline`,
`vault_kernel._baseline`— eran literalmente el mismo cuerpo con el nombre de la
norma cambiado, y sus comentarios se citaban entre sí para justificarlo. La
negativa a congelar deuda nueva estaba escrita ocho veces con mensajes de
`recovery` distintos, y `vault_arch.freeze()` ni siquiera tenía
`--admitir-nuevos`: allí la negativa no existía.

Eso es AP-57 con nombre y apellidos, y en el repo que publica la norma. Lo caro
no es la duplicación en sí: es que **el caso raro decide si se congela deuda
nueva**, y ocho lectores del mismo formato acaban discrepando justo ahí. La
baseline v1 leída como vacía —el fallo que `vault_firma_sitio` documenta— no
habría podido ocurrir ocho veces si hubiera habido un solo lector.

## Qué es de aquí y qué no

De aquí: leer el fichero, escribirlo conservando lo que no entiende, comparar
lo medido con lo congelado y **negarse a crecer**. El contrato de `objetivo`
—cuánto debe encoger esta deuda, para cuándo y quién lo revisa— también, porque
un campo repetido en trece ficheros con nueve formas distintas es la novena
copia del criterio, no un campo.

No es de aquí: **qué se mide**. Cada guard sigue siendo el dueño de su hallazgo
y de su firma. Este módulo no sabe qué es un ciclo, un handler ciego ni un
módulo del núcleo, y no debe llegar a saberlo — el día que lo sepa, será él
quien tenga que partirse.

Tampoco es de aquí la firma de sitio: eso es `vault_firma_sitio`, que se queda
con lo suyo. Este módulo trata la firma como una cadena opaca.

## Fan-out cero, a propósito

No importa ningún `vault_*`. Lo consumen guards del meta-toolkit y también
tools que miden vaults, y una dependencia hacia arriba desde aquí invertiría la
dirección que AP-59 vigila. Devuelve dicts planos; el envelope de error lo
compone quien llama, con su `emit_error` y su `recovery`, que es información
suya y no de este módulo.

## Lo que este módulo NO puede evitar

Que una baseline crezca por `--freeze --admitir-nuevos`. La negativa es un
freno con marcha atrás declarada, no un candado: existe porque a veces hay que
congelar deuda nueva, y lo que importa es que quede **listada en el envelope**
en vez de aparecer en el JSON sin que nadie la viera pasar.
"""

import contextlib
import json
import re
import subprocess

import vault_grafo_import
import vault_subproceso
from vault.kernel import procesos_git
from datetime import date, datetime
from pathlib import Path
from typing import (Any, Dict, Iterable, Iterator, List, Mapping, Optional, Sequence, Set,
                    Tuple, Union)

#: La raíz del repo, donde se le pregunta a git por la baseline congelada.
#: Sale del directorio del programa (`scripts/` en el checkout, `_impl/` en la
#: wheel) y no del fichero de este módulo, que desde el 2026-10-16 vive en
#: `vault/kernel/`: ahí el padre del padre sería `vault/`.
REPO_ROOT = vault_grafo_import.DIRECTORIO.parent.resolve()

#: Claves donde vive la lista, por fichero. No las decide este módulo: las
#: declara cada guard al llamar. Están aquí solo como documentación del zoo que
#: había —`sites`, `sitios`, `tools`, `claims`, `normas`, `crossings`,
#: `failing`, `uncovered_norms`, `stable`— y que no se unifica a la fuerza:
#: renombrar la clave de una baseline la estrenaría entera como deuda nueva.
CLAVES_CONOCIDAS = (
    "sites", "sitios", "tools", "claims", "normas", "crossings",
    "off_port_crossings", "failing", "uncovered_norms", "stable",
)

#: Campos obligatorios de `objetivo`. Un objetivo sin quién lo revisa y cada
#: cuánto es una cifra a mano (AP-47) — es la precondición que la propia deuda
#: declaraba antes de que el campo existiera.
CAMPOS_OBJETIVO = ("tamano", "fecha_limite", "cadencia_dias", "dueno")

_FECHA = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class BaselineIlegible(RuntimeError):
    """La baseline existe pero no se puede leer o no es JSON válido.

    Es una excepción y no un `{}` a propósito (AP-51): una baseline ilegible
    leída como vacía estrena la deuda entera como nueva y, en `--freeze`, la
    congela sin que nadie la vea pasar. El fallo de la herramienta no se
    presenta como ausencia en el dato.
    """


# ── Carga ────────────────────────────────────────────────────────────────────

def cargar_datos(path: Path, norma: str) -> Dict[str, Any]:
    """El JSON entero, o `{}` si el fichero no existe.

    Ausente y corrupta son cosas distintas: la primera es legítima —una norma
    recién nacida sin deuda congelada— y la segunda no lo es nunca.
    """
    if not path.exists():
        return {}
    try:
        crudo = path.read_text(encoding="utf-8")
    except OSError as e:
        raise BaselineIlegible(f"baseline de {norma} ilegible: {path} ({e})") from e
    try:
        datos = json.loads(crudo)
    except json.JSONDecodeError as e:
        raise BaselineIlegible(f"baseline de {norma} corrupta: {path} ({e})") from e
    if not isinstance(datos, dict):
        raise BaselineIlegible(
            f"baseline de {norma} con raíz {type(datos).__name__}, se esperaba objeto: {path}")
    return datos


def cargar(path: Path, clave: str, norma: str) -> List[Any]:
    """La lista congelada. Los ítems se devuelven tal cual estén escritos.

    Unos ficheros guardan strings y otros dicts, y este módulo no los uniforma:
    normalizar aquí cambiaría lo que cada guard compara y estrenaría deuda.
    """
    valor = cargar_datos(path, norma).get(clave, [])
    if valor is None:
        return []
    if not isinstance(valor, list):
        raise BaselineIlegible(
            f"baseline de {norma}: `{clave}` es {type(valor).__name__}, se esperaba lista: {path}")
    return valor


def tamano_congelado(valor: Any) -> int:
    """Cuántos elementos congela una baseline, sea cual sea su forma.

    No todas guardan una lista: `field-compat-baseline.json` indexa por tool y
    su valor es un **dict de listas**, así que congela campos, no tools —
    contar las claves publicaría 111 donde hay más de mil, que es la cifra a
    mano de AP-47 escrita por el propio generador. El criterio vive aquí y no
    en `vault_blueprint` porque lo necesitan los dos y era el mismo `if` en dos
    sitios (AP-57).
    """
    if isinstance(valor, dict):
        if valor and all(isinstance(v, list) for v in valor.values()):
            return sum(len(v) for v in valor.values())
        return len(valor)
    if isinstance(valor, list):
        return len(valor)
    return 0


def firmas(path: Path, clave: str, norma: str) -> Set[str]:
    """El conjunto de firmas, para los guards cuya lista son cadenas."""
    return {x for x in cargar(path, clave, norma) if isinstance(x, str)}


# ── La comparación y la negativa ─────────────────────────────────────────────

def comparar(actuales: Iterable[str], congeladas: Iterable[str]) -> Tuple[List[str], List[str]]:
    """`(nuevos, resueltos)`, ambos ordenados.

    Es la única resta del repo entre lo medido y lo congelado. Estaba escrita
    ocho veces, siempre igual, y por eso mismo nadie la miraba.
    """
    a, b = set(actuales), set(congeladas)
    return sorted(a - b), sorted(b - a)


def negativa(tool: str, accion: str, clave_nuevos: str,
             nuevos: Sequence[str], recovery: str) -> Dict[str, Any]:
    """El envelope de `DEBT_WOULD_GROW`, con los nuevos listados.

    `clave_nuevos` y `recovery` los pone quien llama porque son suyos: el nombre
    con el que esa tool llama a sus hallazgos y cómo se saldan. Lo que es de
    aquí es que **siempre se listen** — congelar deuda nueva en silencio es lo
    que este mecanismo existe para impedir.
    """
    return {
        "ok": False, "tool": tool, "action": accion,
        "error_code": "DEBT_WOULD_GROW",
        clave_nuevos: list(nuevos),
        "recovery": recovery,
    }


# ── Escritura ────────────────────────────────────────────────────────────────

def escribir(path: Path, clave: str, norma: str, descripcion: str,
             elementos: Union[Sequence[Any], Mapping[str, Any]],
             extra: Optional[Dict[str, Any]] = None,
             campo_descripcion: str = "description") -> int:
    """Escribe la baseline conservando todo lo que este módulo no entiende.

    Las claves previas que no sean `clave` ni las del contrato se copian tal
    cual: ahí viven `sites_v1_superseded`, `off_port_crossings` y lo que venga
    después. Borrarlas al reescribir sería derogar por descuido — que es como
    la anotación de la migración v1 se perdió una vez, dentro del código
    escrito para conservarla.
    """
    previo = cargar_datos(path, norma)
    salida: Dict[str, Any] = dict(previo)
    # `vault_arch` y `vault_smoke` la llaman `note`; renombrarla ensuciaría su
    # fichero por lo mismo que `CLAVES_CONOCIDAS` no se unifica a la fuerza.
    salida[campo_descripcion] = descripcion
    # Un dict se guarda como dict: `changelog-baseline.json` indexa por versión
    # (`tamano_congelado` ya contaba esa forma) y `list()` le dejaría las claves.
    salida[clave] = (dict(sorted(elementos.items())) if isinstance(elementos, Mapping)
                     else list(elementos))
    for k, v in (extra or {}).items():
        salida[k] = v
    # `newline="\n"` explícito: en Windows el default traduce a CRLF y la
    # baseline saldría entera en el diff cada vez que se recongela, escondiendo
    # el único dato que importa —qué firma entró o salió— dentro del ruido.
    # Por lo mismo, la sangría es la que el fichero ya tenía.
    path.write_bytes((json.dumps(salida, ensure_ascii=False, indent=_sangria_de(path)) + "\n").encode("utf-8"))
    return len(elementos)


@contextlib.contextmanager
def baselines_intactas(directorio: Path) -> Iterator[List[str]]:
    """Restore every `*-baseline.json` in `directorio` when the block ends.

    The toolkit and no-op audits execute each tool's documented example, and
    the meta-toolkit examples include `--freeze`, which rewrites the
    repository's own baselines (they live next to the scripts, not in the
    disposable vault copy). A gate run must not change tracked files: the
    block yields the list of baselines a run rewrote, created or removed, and
    their previous bytes are put back before the list is read.
    """
    antes = {p: p.read_bytes() for p in sorted(directorio.glob("*-baseline.json"))}
    reescritas: List[str] = []
    try:
        yield reescritas
    finally:
        for path, datos in antes.items():
            try:
                actual = path.read_bytes()
            except OSError:
                actual = None
            if actual != datos:
                path.write_bytes(datos)
                reescritas.append(path.name)
        for path in sorted(directorio.glob("*-baseline.json")):
            if path not in antes:
                path.unlink()
                reescritas.append(path.name)


#: La sangría de una baseline que aún no existe.
SANGRIA_POR_DEFECTO = 1


def _sangria_de(path: Path) -> int:
    """La sangría con la que está escrito `path`, o la de siempre si no existe.

    Hasta 2026-10-09 se reescribía todo con 1, y diez de las catorce baselines del
    repo van con 2: congelar una sola firma sacaba el fichero entero en el
    diff. Se mide en la primera línea indentada, que en un `json.dumps` es
    siempre la del primer nivel.
    """
    try:
        texto = path.read_text(encoding="utf-8")
    except OSError:
        return SANGRIA_POR_DEFECTO
    m = re.search(r"\n( +)\S", texto)
    return len(m.group(1)) if m else SANGRIA_POR_DEFECTO


# ── El contrato de `objetivo` ────────────────────────────────────────────────

def validar_objetivo(objetivo: Any) -> List[str]:
    """Los motivos por los que este `objetivo` no vale. Lista vacía = vale.

    No basta con un número. Un `objetivo: 12` sin fecha ni dueño es una cifra
    escrita a mano en un JSON que nadie vuelve a abrir, y la deuda que declaraba
    este campo lo decía así: *exige decidir la cadencia de revisión antes que el
    campo*.
    """
    if not isinstance(objetivo, dict):
        return [f"`objetivo` es {type(objetivo).__name__}, se esperaba objeto con "
                f"{', '.join(CAMPOS_OBJETIVO)}"]
    problemas = ["falta `tamano`"] if "tamano" not in objetivo else []
    tamano = objetivo.get("tamano")
    if tamano is not None and (not isinstance(tamano, int) or tamano < 0):
        problemas.append("`tamano` debe ser un entero ≥ 0: es el tamaño al que "
                         "esta baseline debe haber encogido")
    return problemas + validar_plazo(objetivo)


#: Lo que todo compromiso con fecha declara, mida lo que mida: para cuándo,
#: cada cuánto se revisa y quién lo revisa.
CAMPOS_PLAZO = ("fecha_limite", "cadencia_dias", "dueno")


def validar_plazo(objetivo: Dict[str, Any]) -> List[str]:
    """La mitad del contrato de `objetivo` que no depende de qué se mide.

    Separada en 2026-10-14 porque la necesitan también las métricas de
    `vault_metricas` y la revisión de cada norma: tres sitios validando la
    misma fecha y el mismo dueño serían AP-57 cometido al añadir controles.
    """
    problemas: List[str] = []
    for campo in CAMPOS_PLAZO:
        if campo not in objetivo:
            problemas.append(f"falta `{campo}`")
    cadencia = objetivo.get("cadencia_dias")
    if cadencia is not None and (not isinstance(cadencia, int) or cadencia <= 0):
        problemas.append("`cadencia_dias` debe ser un entero > 0: cada cuánto se revisa")
    fecha = objetivo.get("fecha_limite")
    if fecha is not None and not (isinstance(fecha, str) and _FECHA.match(fecha)):
        problemas.append("`fecha_limite` debe ser `YYYY-MM-DD`")
    dueno = objetivo.get("dueno")
    if dueno is not None and not (isinstance(dueno, str) and dueno.strip()):
        problemas.append("`dueno` debe nombrar a quien revisa, no estar en blanco")
    return problemas


def _objetivo_en(datos: Dict[str, Any], clave: Optional[str]) -> Any:
    """El objetivo de `clave`: el suyo en `objetivos_por_clave`, o el del fichero.

    Un fichero puede congelar dos baselines —`arch-baseline.json` lleva
    `crossings` y `off_port_crossings`— y un solo `objetivo` les obligaba a
    compartir meta. `objetivos_por_clave` le da a cada una la suya; sin él, el
    `objetivo` del fichero sigue valiendo para todas, como hasta ahora.
    """
    por_clave = datos.get("objetivos_por_clave")
    if clave is not None and isinstance(por_clave, dict) and clave in por_clave:
        return por_clave[clave]
    return datos.get("objetivo")


def objetivo_de(path: Path, norma: str,
                clave: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """El `objetivo` declarado, o `None` si esta baseline no declara ninguno.

    `None` no es un fallo: una baseline sin objetivo es una deuda que nadie se
    ha comprometido a encoger todavía, y eso se publica como tal en vez de
    inventarse una fecha.
    """
    return _objetivo_en(cargar_datos(path, norma), clave)


def estado_objetivo(path: Path, clave: str, norma: str,
                    hoy: Optional[date] = None) -> Dict[str, Any]:
    """Si esta baseline cumple lo que se comprometió a cumplir.

    Respuestas distintas y ninguna se confunde con las otras:
    `sin_objetivo` (no hay compromiso), `no_aplica` (no es deuda, y lo dice con
    su motivo), `cumple` / `en_plazo` (lo hay y se mide contra el tamaño real),
    `vencido` (la fecha pasó). Un `sin_objetivo` que
    saliera como `cumple` haría que no comprometerse fuese la opción cómoda.
    """
    hoy = hoy or date.today()
    datos = cargar_datos(path, norma)
    objetivo = _objetivo_en(datos, clave)
    # `tamano_congelado` y no `len(cargar(...))`: hay una baseline cuyo valor es
    # un dict de listas, y exigir lista aquí la dejaría fuera del contrato justo
    # por ser la única que puede crecer.
    tamano = tamano_congelado(datos.get(clave))
    # Una baseline que no es deuda —el contrato de campos crece por diseño— lo
    # declara con su motivo. Sin esto solo podía publicarse `sin objetivo`, que
    # se lee como un compromiso pendiente, o llevar una meta de encoger falsa.
    if objetivo is None and "sin_objetivo_porque" in datos:
        motivo = datos["sin_objetivo_porque"]
        if isinstance(motivo, str) and motivo.strip():
            return {"estado": "no_aplica", "tamano": tamano, "objetivo": None,
                    "motivo": motivo.strip(), "problemas": []}
        return {"estado": "objetivo_invalido", "tamano": tamano, "objetivo": None,
                "problemas": ["`sin_objetivo_porque` debe decir por qué, no estar en blanco"]}
    if objetivo is None:
        return {"estado": "sin_objetivo", "tamano": tamano, "objetivo": None,
                "problemas": []}
    problemas = validar_objetivo(objetivo)
    if problemas:
        return {"estado": "objetivo_invalido", "tamano": tamano,
                "objetivo": objetivo, "problemas": problemas}
    meta = objetivo["tamano"]
    limite = datetime.strptime(objetivo["fecha_limite"], "%Y-%m-%d").date()
    if tamano <= meta:
        estado = "cumple"
    elif hoy > limite:
        estado = "vencido"
    else:
        estado = "en_plazo"
    return {"estado": estado, "tamano": tamano, "objetivo": objetivo,
            "dias_restantes": (limite - hoy).days, "problemas": []}


# ── La pendiente, derivada de git ────────────────────────────────────────────

def _tamano_en_curso(path: Path, rel: str, clave: str) -> Optional[int]:
    """El tamaño del fichero en disco si difiere del de HEAD; si no, `None`.

    Se compara el contenido, no la fecha: un fichero tocado sin cambios no es un
    cambio en curso. Un fichero ilegible tampoco aporta punto —inventar su tamaño
    sería escribir historia—, y lo dirá quien lo cargue con `cargar`.
    """
    try:
        (head,) = _blobs([f"HEAD:{rel}"])
    except (OSError, subprocess.SubprocessError):  # silencio: default
        return None
    return _en_curso_contra(path, clave, head)


def _en_curso_contra(path: Path, clave: str, head: Optional[bytes]) -> Optional[int]:
    """`_tamano_en_curso` con el contenido de HEAD ya leído (`None` si git no
    lo tiene): así `pendientes` lee el HEAD de todas las baselines de una vez."""
    try:
        en_disco = path.read_bytes()
    except OSError:  # silencio: default
        return None
    def _sin_cr(texto: str) -> str:
        return texto.replace("\r\n", "\n")
    if head is not None and _sin_cr(head.decode("utf-8", "replace")) == _sin_cr(
            en_disco.decode("utf-8", "replace")):
        return None
    try:
        datos = json.loads(en_disco.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):  # silencio: default
        return None
    valor = datos.get(clave) if isinstance(datos, dict) else None
    return None if valor is None else tamano_congelado(valor)


def _blobs(revisiones: Sequence[str]) -> List[Optional[bytes]]:
    """El contenido de cada `commit:ruta`, en un solo proceso de git.

    Hasta la auditoría del 2026-10-15 era un `git show` por commit: el coste
    crecía con la historia y el plano lo pagaba por cada baseline. `cat-file
    --batch` se lee en bytes —la cabecera da el tamaño en bytes, que en modo
    texto no cuadraría con lo decodificado— y por eso no pasa por
    `vault_subproceso.ejecutar`, que fija el modo texto. `None` donde git no
    tiene el objeto, en el mismo orden que la entrada.
    """
    if not revisiones:
        return []
    salida = procesos_git.ejecutar_git(
        REPO_ROOT, ["cat-file", "--batch"],
        # binario=True: la cabecera da tamaños en bytes, y decodificarla antes
        # de medir los blobs daría longitudes que no cuadran (ver docstring).
        binario=True,
        input="".join(f"{r}\n" for r in revisiones).encode("utf-8"),
        capture_output=True, timeout=30, check=False)
    if salida.returncode != 0:
        raise subprocess.SubprocessError(
            salida.stderr.decode("utf-8", "replace").strip() or "git cat-file falló")
    datos, pos, blobs = salida.stdout, 0, []
    for _ in revisiones:
        fin = datos.index(b"\n", pos)
        cabecera = datos[pos:fin].split()
        pos = fin + 1
        if len(cabecera) != 3:  # «<rev> missing» o ambiguo: git no lo tiene
            blobs.append(None)
            continue
        tamano = int(cabecera[2])
        blobs.append(datos[pos:pos + tamano])
        pos += tamano + 1  # el contenido va seguido de un salto de línea
    return blobs


def pendiente(path: Path, clave: str, norma: str, ultimos: int = 20) -> Dict[str, Any]:
    """Cómo ha cambiado el tamaño de esta baseline, commit a commit.

    **Se deriva, no se escribe.** Escribir la pendiente en el propio fichero
    sería afirmar sobre la historia sin que git la respalde, que es AP-53
    exactamente. Aquí se lee de `git log` cada vez, y si git no está disponible
    se dice —`disponible: false`— en vez de devolver una serie vacía que se leería
    como «esta deuda nunca se movió». Es `pendientes` con una sola entrada.
    """
    return pendientes([(path, clave, norma)], ultimos)[0]


def _historias(rels: Sequence[str], ultimos: int) -> Dict[str, List[Tuple[str, str]]]:
    """Los `ultimos` commits que tocaron cada ruta, en un solo `git log`.

    `--name-only` dice qué rutas del filtro tocó cada commit, así que una
    pasada sirve para todas. Un merge no lista ficheros sin `-m`, y por eso no
    aporta punto a ninguna: es lo que hacía también `git log -- <ruta>` en
    esta historia, y el test lo compara contra la consulta de una en una.
    """
    salida = procesos_git.ejecutar_git(
        REPO_ROOT, ["log", "--format=%x01%H %cs", "--name-only", "--", *rels],
        capture_output=True, timeout=30, check=False)
    if salida.returncode != 0:
        raise subprocess.SubprocessError((salida.stderr or "git log falló").strip())
    historias: Dict[str, List[Tuple[str, str]]] = {rel: [] for rel in rels}
    actual: Optional[Tuple[str, str]] = None
    for linea in salida.stdout.splitlines():
        if linea.startswith("\x01"):
            commit, _, fecha = linea[1:].partition(" ")
            actual = (commit, fecha.strip())
        elif linea.strip() and actual is not None:
            vistos = historias.get(linea.strip())
            if vistos is not None and len(vistos) < ultimos:
                vistos.append(actual)
    return historias


def pendientes(entradas: Sequence[Tuple[Path, str, str]],
               ultimos: int = 20) -> List[Dict[str, Any]]:
    """`pendiente` de varias baselines con dos procesos de git en total.

    Auditoría del 2026-10-15, pendiente c: tras 0238503 cada baseline pagaba
    tres procesos (`show` de HEAD, `log`, `cat-file`) y el plano pide quince,
    ~3,5 s de los ~5 s de `vault_blueprint --check`. Ahora un `log` para todas
    las rutas y un `cat-file --batch` para sus HEAD y su historia (AP-66: el
    coste crece con lo que no es trabajo). Cada resultado es el mismo que daría
    `pendiente` sobre esa entrada sola, en el orden de la entrada.
    """
    entradas = list(entradas)
    if not entradas:
        return []
    rels = [p.relative_to(REPO_ROOT).as_posix() for p, _, _ in entradas]

    def sin_git(motivo: str) -> List[Dict[str, Any]]:
        return [{"disponible": False, "motivo": motivo, "serie": []} for _ in entradas]

    try:
        historias = _historias(rels, ultimos)
    except OSError as e:
        return sin_git(f"git no ejecutable: {e}")
    except subprocess.SubprocessError as e:
        return sin_git(str(e) or "git log falló")
    revisiones = [f"HEAD:{rel}" for rel in rels]
    for rel in rels:
        revisiones.extend(f"{c}:{rel}" for c, _ in historias[rel])
    try:
        blobs = _blobs(revisiones)
    except (OSError, subprocess.SubprocessError) as e:
        return sin_git(f"git no ejecutable: {e}")
    heads, resto = blobs[:len(rels)], iter(blobs[len(rels):])
    resultados = []
    for (path, clave, norma), rel, head in zip(entradas, rels, heads):
        commits = historias[rel]
        propios = [next(resto) for _ in commits]
        # El cambio en curso cuenta como un punto, y entonces git aporta uno
        # menos. Sin esto, el plano regenerado antes del commit que toca la
        # baseline dejaba de estar al día justo después: la ventana de
        # `git log -N` se desplazaba un commit (m166 existió solo para eso).
        en_curso = _en_curso_contra(path, clave, head)
        if en_curso is not None:
            commits, propios = commits[:ultimos - 1], propios[:ultimos - 1]
        resultados.append(_serie(commits, propios, clave, norma, en_curso))
    return resultados


def _serie(commits: Sequence[Tuple[str, str]], blobs: Sequence[Optional[bytes]],
           clave: str, norma: str, en_curso: Optional[int]) -> Dict[str, Any]:
    serie: List[Dict[str, Any]] = []
    for (commit, fecha), blob in zip(commits, blobs):
        if blob is None:
            continue
        try:
            datos = json.loads(blob.decode("utf-8", "replace"))
        except json.JSONDecodeError:  # silencio: default
            # Un commit con la baseline a medias no invalida la serie entera:
            # se salta y se sigue. Fingir un tamaño sería inventar historia.
            continue
        valor = datos.get(clave) if isinstance(datos, dict) else None
        if valor is not None:
            serie.append({"commit": commit[:7], "fecha": fecha,
                          "tamano": tamano_congelado(valor)})
    serie.reverse()  # del más viejo al más nuevo, que es como se lee una pendiente
    if en_curso is not None:
        serie.append({"commit": "en_curso", "fecha": date.today().isoformat(),
                      "tamano": en_curso})
    delta = (serie[-1]["tamano"] - serie[0]["tamano"]) if len(serie) > 1 else None
    return {"disponible": True, "norma": norma, "serie": serie,
            "muestras": len(serie), "delta": delta,
            "sentido": ("encoge" if delta is not None and delta < 0 else
                        "crece" if delta is not None and delta > 0 else
                        "plana" if delta == 0 else None)}


# ── La negativa a crecer, también fuera de `--freeze` ────────────────────────

def _identidad(item: Any) -> str:
    """La identidad opaca de un ítem congelado: la firma si la tiene."""
    if isinstance(item, str):
        return item
    if isinstance(item, dict) and isinstance(item.get("firma"), str):
        return item["firma"]
    return json.dumps(item, sort_keys=True, ensure_ascii=False)


def _identidades(valor: Any) -> Set[str]:
    if isinstance(valor, list):
        return {_identidad(x) for x in valor}
    if isinstance(valor, dict):
        return {f"{k}::{_identidad(x)}" for k, v in valor.items()
                for x in (v if isinstance(v, list) else [v])}
    return set()


def admitidos(datos: Mapping[str, Any]) -> Set[str]:
    """Las firmas que el dueño admitió por escrito como deuda nueva.

    Solo cuenta una admisión completa —`firma`, `por_que` y `dueno`—: una firma
    pegada sin motivo ni responsable es exactamente lo que esta comprobación
    existe para no aceptar.
    """
    vistos: Set[str] = set()
    for a in datos.get("admitidos") or []:
        if (isinstance(a, dict) and isinstance(a.get("firma"), str)
                and str(a.get("por_que") or "").strip()
                and str(a.get("dueno") or "").strip()):
            vistos.add(a["firma"])
    return vistos


def crecidas(entradas: Sequence[Tuple[Path, str, str]],
             ref: str = "HEAD") -> Dict[str, Any]:
    """Las baselines cuya lista en disco trae firmas que `ref` no tenía.

    Hasta la revisión adversarial del 2026-11-30 (G-2) la negativa a crecer
    solo vivía en `--freeze`: pegar a mano en el JSON la firma que el envelope
    rojo listaba ponía la puerta en verde, y nada lo veía. Aquí se compara con
    git: toda firma nueva necesita una entrada en `admitidos` con `por_que` y
    `dueno`. Una baseline que `ref` no tenía nace, no crece, y no se juzga.
    """
    entradas = list(entradas)
    rels = [p.relative_to(REPO_ROOT).as_posix() for p, _, _ in entradas]
    try:
        blobs = _blobs([f"{ref}:{r}" for r in rels])
    except (OSError, subprocess.SubprocessError) as e:
        return {"disponible": False, "ref": ref, "motivo": str(e), "crecidas": []}
    resultado: List[Dict[str, Any]] = []
    for (path, clave, norma), rel, blob in zip(entradas, rels, blobs):
        if blob is None or not path.exists():
            continue
        try:
            previa = json.loads(blob.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):  # silencio: default
            continue
        datos = cargar_datos(path, norma)
        antes = _identidades(previa.get(clave) if isinstance(previa, dict) else None)
        nuevos = sorted(_identidades(datos.get(clave)) - antes - admitidos(datos))
        if nuevos:
            resultado.append({"baseline": rel, "clave": clave, "norma": norma,
                              "nuevos": nuevos})
    return {"disponible": True, "ref": ref, "crecidas": resultado}
