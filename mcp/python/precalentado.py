"""Intérprete precalentado de un solo uso para el servidor MCP (ESC-8).

El servidor lanzaba un Python por llamada y cada uno pagaba de nuevo el
arranque y los imports comunes (~300-550 ms de 600-750 ms). Este proceso
se arranca ANTES de que llegue la llamada, importa lo común y espera en
stdin una sola petición; la ejecuta como `python <script> <args>` y muere.

Por qué de un solo uso y no un worker que sirva muchas llamadas: un proceso
compartido arrastra estado entre llamadas (cachés de módulo, `sys.exit`,
entorno leído al importar) y eso cambiaría el contrato. Aquí cada llamada
sigue teniendo su proceso; solo se adelanta el trabajo que no depende de ella.

Paridad con el arranque en frío. El proceso NO ejecuta la petición, y sale con
`CODIGO_CADUCADO` sin efectos, para que el servidor la lance en frío, si:
- el script no es un `.py` de `scripts/` o es uno de los módulos precargados
  (correría dos veces su código de módulo);
- una variable de entorno leída durante la precarga vale distinto en la
  petición, o la precarga iteró el entorno entero y algo cambió;
- un fichero de datos abierto durante la precarga, o el fuente de un módulo
  precargado, cambió desde entonces.

Protocolo: una línea JSON en stdin, `{"script", "argv", "env"}`; después
stdin pasa a ser `os.devnull`, como el `stdio: "ignore"` del arranque en frío.
"""

import io
import json
import os
import runpy
import sys
import traceback
from collections.abc import MutableMapping
from pathlib import Path

CODIGO_CADUCADO = 75
MARCA_CADUCADO = "VAULT_PRECALENTADO_CADUCADO"

#: Lo que importan en común vault_write, vault_search, vault_read,
#: vault_context_pack, vault_list, vault_append y vault_section (medido para
#: ESC-8). Ninguno es una tool del catálogo; lo comprueba su test. El orden
#: importa: `vault_errors` va primero porque, como en las tools, es quien pone
#: la raíz del repo en `sys.path`; importar `vault` antes resolvería el paquete
#: instalado en site-packages. `vault.kernel` llega por ellos.
PRECARGA = (
    "vault_errors",
    "vault_encoding",
    "vault_entorno",
    "vault_errors_catalog",
    "vault_errors_trace",
    "vault_fs",
    "vault_grafo_import",
    "vault_io",
    "vault_ledger",
    "vault_raiz",
    "vault_regex",
    "vault_registry",
    "yaml",
    # 2026-12-03, medido sobre la precarga anterior: `vault_lib`, `argparse` y
    # `gettext` los importan todas las tools frecuentes; `vault_norms_catalog`,
    # `vault_contrato_nota`, `vault_fundamentals_catalog` y `secrets`, vault_write
    # y vault_list. Bajan el import residual de vault_write 102 -> ~45 ms y el
    # de vault_list 32 -> ~8 ms.
    "argparse",
    "gettext",
    "secrets",
    "vault_lib",
    "vault_norms_catalog",
    "vault_contrato_nota",
    "vault_fundamentals_catalog",
    # ESC-9 D1 (ADR-0023): `wrap_main` lo importa en cada tool; aquí además
    # lanza el worker interior antes de la petición (ver `main`).
    "vault.kernel.aislamiento",
)

#: Scripts que la reserva compila mientras espera. En frío `python <script>`
#: compila el fuente en cada llamada (no hay `.pyc` del script principal, y con
#: PYTHONDONTWRITEBYTECODE tampoco de lo demás); aquí se hace antes de la
#: petición, solo en memoria. Solo se usa si los bytes del fuente siguen siendo
#: idénticos al llegar la petición.
COMPILAR_ANTES = (
    "vault_write.py",
    "vault_context_pack.py",
    "vault_search.py",
    "vault_read.py",
    "vault_list.py",
    "vault_append.py",
    "vault_section.py",
)

_EXTENSIONES_DE_CODIGO = (".py", ".pyc", ".pyd", ".so", ".pth", ".dll")


class _EntornoVigilado(MutableMapping):
    """`os.environ` que anota qué claves se leyeron (`*` si se recorrió entero)."""

    def __init__(self, real):
        self._real = real
        self.leidas = set()
        self.vigilando = True

    def _anotar(self, clave):
        if self.vigilando:
            self.leidas.add(clave)

    def __getitem__(self, clave):
        self._anotar(clave)
        return self._real[clave]

    def get(self, clave, defecto=None):
        self._anotar(clave)
        return self._real.get(clave, defecto)

    def __contains__(self, clave):
        self._anotar(clave)
        return clave in self._real

    def __setitem__(self, clave, valor):
        self._real[clave] = valor

    def __delitem__(self, clave):
        del self._real[clave]

    def __iter__(self):
        self._anotar("*")
        return iter(self._real)

    def __len__(self):
        self._anotar("*")
        return len(self._real)

    def copy(self):
        self._anotar("*")
        return self._real.copy()

    def __getattr__(self, nombre):  # encodekey, putenv… del `_Environ` real
        return getattr(self._real, nombre)


def _huella(ruta):
    try:
        st = os.stat(ruta)
        return (st.st_mtime_ns, st.st_size)
    except OSError:  # silencio: default (sin fichero no hay huella; si aparece, caduca)
        return None


def precargar(scripts):
    """Importa `PRECARGA` anotando entorno leído y ficheros de datos abiertos."""
    entorno = _EntornoVigilado(os.environ)
    real = os.environ
    os.environ = entorno
    abiertos = set()
    estado = {"vigilando": True}

    def oyente(evento, args):
        if not estado["vigilando"] or evento != "open" or not args:
            return
        ruta = args[0]
        if isinstance(ruta, (str, bytes, os.PathLike)):
            ruta = os.fsdecode(ruta)
            if not ruta.endswith(_EXTENSIONES_DE_CODIGO):
                abiertos.add(os.path.abspath(ruta))

    sys.addaudithook(oyente)
    fallos = []
    try:
        for nombre in PRECARGA:
            try:
                __import__(nombre)
            except Exception as exc:  # silencio: default (la tool lo importará y fallará igual)
                fallos.append(f"{nombre}: {exc}")
    finally:
        estado["vigilando"] = False
        entorno.vigilando = False
        os.environ = real
    repo = scripts_y_repo(scripts)
    fuentes = {}
    ajenos = []
    for nombre, modulo in list(sys.modules.items()):
        archivo = getattr(modulo, "__file__", None)
        if not archivo:
            continue
        archivo = os.path.abspath(archivo)
        if archivo.startswith(repo):
            fuentes[archivo] = _huella(archivo)
        elif nombre.split(".")[0] == "vault" or nombre.startswith("vault_"):
            ajenos.append(f"{nombre} de {archivo}")
    return {
        # Un `vault*` cargado de fuera del repo (p. ej. una wheel vieja) no es lo
        # que importaría la tool en frío: la reserva no sirve a nadie.
        "ajenos": ajenos,
        "entorno": {c: real.get(c) for c in entorno.leidas if c != "*"},
        "entorno_entero": dict(real) if "*" in entorno.leidas else None,
        "datos": {r: _huella(r) for r in abiertos},
        "fuentes": fuentes,
        "fallos": fallos,
    }


def scripts_y_repo(scripts):
    return str(Path(scripts).resolve().parent)


def _como_environ(mapa):
    """Las claves como las ve `os.environ`: en Windows no distinguen mayúsculas (`Path` = `PATH`)."""
    if os.name == "nt":
        return {str(c).upper(): v for c, v in mapa.items()}
    return dict(mapa)


def motivo_de_caducidad(peticion, foto, scripts):
    """`None` si la petición puede correr aquí con la misma salida que en frío."""
    script = os.path.abspath(peticion.get("script", ""))
    if os.path.dirname(script) != os.path.abspath(scripts) or not script.endswith(".py"):
        return "script fuera de scripts/"
    if not os.path.isfile(script):
        return "el script no existe (el error lo da el arranque en frío)"
    if foto["ajenos"]:
        return f"precargado desde fuera del repo: {foto['ajenos'][0]}"
    if Path(script).stem in sys.modules:
        return f"{Path(script).stem} está precargado"
    env = _como_environ(peticion.get("env") or {})
    if foto["entorno_entero"] is not None and _como_environ(foto["entorno_entero"]) != env:
        return "la precarga leyó el entorno entero y cambió"
    for clave, valor in _como_environ(foto["entorno"]).items():
        if env.get(clave) != valor:
            return f"{clave} cambió desde la precarga"
    for grupo in ("datos", "fuentes"):
        for ruta, huella in foto[grupo].items():
            if _huella(ruta) != huella:
                return f"{ruta} cambió desde la precarga"
    return None


def _leer(ruta):
    try:
        with io.open_code(ruta) as f:
            return f.read()
    except OSError:  # silencio: default (sin fuente no hay compilado; lo resuelve el camino normal)
        return None


def compilar_antes(scripts):
    """`{ruta: (bytes del fuente, código)}` de `COMPILAR_ANTES`, como los compila `runpy`."""
    hechos = {}
    for nombre in COMPILAR_ANTES:
        ruta = os.path.join(scripts, nombre)
        fuente = _leer(ruta)
        if fuente is None:
            continue
        try:
            hechos[ruta] = (fuente, compile(fuente, ruta, "exec", dont_inherit=True))
        except SyntaxError:  # silencio: default (en frío fallaría igual; lo dirá `run_path`)
            continue
    return hechos


def ejecutar(script, compilados):
    """`runpy.run_path(script, run_name="__main__")`, con el código ya compilado si sigue vigente."""
    hecho = compilados.get(script)
    correr = getattr(runpy, "_run_module_code", None)
    if hecho is None or correr is None or _leer(script) != hecho[0]:
        runpy.run_path(script, run_name="__main__")
        return
    # Lo mismo que hace `run_path` con un `.py` que no es un directorio ni un zip.
    correr(hecho[1], None, "__main__", pkg_name="", script_name=script)


def _traza_desde(script, exc):
    """La traza tal como la imprimiría `python <script>`: sin marcos de aquí ni de runpy."""
    tb = exc.__traceback__
    while tb is not None and os.path.abspath(tb.tb_frame.f_code.co_filename) != script:
        tb = tb.tb_next
    return exc.with_traceback(tb) if tb is not None else exc


def _precalentar_worker_interior(foto):
    """ESC-9 D1 (ADR-0023): el worker aislado de `wrap_main`, ya contenido e importado.

    Se lanza después de la foto de la precarga, así que lo que importa el
    worker lo cubre la misma comprobación de caducidad. Si la petición trae
    otro entorno, `ejecutar_aislado` lo descarta y corre en frío; si la
    reserva caduca o la tool no usa `wrap_main`, el Job lo cierra al salir.
    """
    aislamiento = sys.modules.get("vault.kernel.aislamiento")
    if aislamiento is None or foto["ajenos"] or foto["fallos"]:
        return
    aislamiento.precalentar_trabajador(PRECARGA)


def main():
    scripts = os.path.abspath(os.getcwd())
    # En frío, sys.path[0] es el directorio del script (`scripts/`), no el nuestro.
    sys.path[0] = scripts
    foto = precargar(scripts)
    compilados = compilar_antes(scripts)
    _precalentar_worker_interior(foto)
    linea = sys.stdin.buffer.readline()
    try:
        peticion = json.loads(linea.decode("utf-8")) if linea.strip() else {}
    except ValueError:
        peticion = {}
    motivo = motivo_de_caducidad(peticion, foto, scripts) if peticion else "sin petición"
    if motivo:
        sys.stderr.write(f"{MARCA_CADUCADO}: {motivo}\n")
        sys.stderr.flush()
        os._exit(CODIGO_CADUCADO)

    # Desde aquí, lo mismo que vería `python <script> <argv>` lanzado en frío.
    entorno = peticion.get("env") or {}
    os.environ.clear()
    os.environ.update(entorno)
    nulo = os.open(os.devnull, os.O_RDONLY)
    os.dup2(nulo, 0)
    os.close(nulo)
    sys.stdin = open(os.devnull, encoding="utf-8")  # noqa: SIM115 — vive lo que el proceso
    script = os.path.abspath(peticion["script"])
    sys.argv = [script, *[str(a) for a in peticion.get("argv", [])]]
    try:
        ejecutar(script, compilados)
    except SystemExit:
        raise
    except BaseException as exc:
        traceback.print_exception(_traza_desde(script, exc))
        sys.exit(1)


if __name__ == "__main__":
    main()
