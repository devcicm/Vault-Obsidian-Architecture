#!/usr/bin/env python3
"""vault_criterios — un criterio con dueño, reimplementado en la medida (AP-57).

## De dónde sale

v40.12 arregló cuatro defectos de `vault_foreign_check` en una sola tanda, y
los cuatro tenían la misma forma: **el registro canónico existía y la tool no
lo consultaba**. Instantáneas congeladas contadas como notas; documentación del
estándar contada como enlaces rotos; wikilinks dentro de un fence contados como
enlaces; destinos con carpeta resueltos por basename. Cuatro parches y ninguna
norma es exactamente lo que la regla 4 prohíbe: una corrección puntual sin
norma que la sostenga se vuelve a romper, y aquí ya se rompió cuatro veces.

AP-50 dice esto mismo para **patrones regex**: un dueño único. AP-57 es su
generalización a **criterios**: qué es una instantánea, qué es documentación
del estándar, qué es código y no enlace, cómo se resuelve un destino. Un
criterio no es un dato duplicado que alguien note al leer —es una decisión
enterrada en un `if`—, así que la copia sobrevive años sin que nadie la vea.

## Por qué se detecta por la forma literal, y qué NO demuestra

No hay forma general de decidir si dos funciones calculan lo mismo. Lo que sí
se puede decidir es si un módulo **reescribe la constante distintiva del
dueño**: el literal `".history"`, el nombre del manifiesto, la valla ```` ``` ````.
Eso es una señal sintáctica, no una prueba semántica.

Consecuencia dicha antes de que nadie se apoye en ella: un módulo puede
reimplementar un criterio sin repetir ninguna constante y esta tool no lo verá.
**Verde aquí no significa que no haya copias**; significa que no hay copias de
la forma que sabemos reconocer. Es lo mismo que pasa con un linter, y es
preferible a no mirar — el `skip_set` literal de `vault_graph_fix`, que llevaba
versiones divergiendo de `vault_io.SNAPSHOT_DIRS`, cae dentro de lo que sí ve.

El límite tiene un caso medido, y se escribe aquí para que nadie lo intente otra
vez. v40.14 promovió a `vault_lib` dos criterios nuevos —cómo se resuelve un
wikilink (`resolver_destino_wikilink`) y qué destinos resuelven de verdad,
sufijos de ruta **y** `aliases:` (`indice_de_destinos`)— y **no** están en el
registro de abajo: sus constantes distintivas serían `"|"`, `"#"` y `"aliases"`,
que escribe media docena de módulos por motivos legítimos. Registrarlos daba 10
hallazgos nuevos, todos falsos. Una señal que no distingue no es una señal, y
congelarlos en la baseline habría sido comprar el verde con ruido — que es
exactamente lo que la precondición del `"*.md"` existe para evitar. Esos dos
criterios tienen dueño y sus consumidores lo importan; lo que no tienen es una
forma sintáctica de vigilarlo, y decirlo es más honesto que fingirla.

    python scripts/vault_criterios.py --check --strict
    python scripts/vault_criterios.py --freeze     # solo puede encoger
"""

import argparse
import ast
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List

sys.path.insert(0, str(Path(__file__).parent))

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import vault_baseline
from vault.kernel import rutas
import vault_grafo_import
from vault_errors import emit_error, wrap_main

BASELINE = Path(__file__).parent / "criterios-baseline.json"

#: Cada criterio: quién lo posee, por qué símbolo se consulta, y las constantes
#: que lo delatan cuando alguien lo reescribe. `senales` son literales de
#: cadena; si un módulo que no es el dueño escribe uno y no importa el símbolo,
#: está tomando la decisión por su cuenta.
CRITERIOS_CON_DUENO: List[Dict[str, Any]] = [
    {
        "criterio": "que_estado_tiene_un_control",
        # El dueño es la hoja del núcleo: los cuatro estados separan «corrió y
        # no encontró nada» de «no corrió», y esa distinción solo vale si
        # todos los productores y consumidores usan las mismas cuatro
        # palabras. Antes había tres declaraciones que coincidían por
        # casualidad (nota de causa raíz «A canonical vocabulary has three
        # owners», 2026-10-30); dos eran código muerto.
        "dueño": "vault.kernel.controles",
        "simbolo": "ESTADOS",
        "senales": ["ejecutado", "degradado", "fallido", "no_ejecutado"],
        "por_que": (
            "Los cuatro estados separan 'corrió y no encontró nada' de 'no "
            "corrió'. Copiarlos es perder esa distinción, y la divergencia "
            "caería en la evidencia QG que consume la puerta de publicación."
        ),
    },
    {
        "criterio": "que_es_una_instantanea",
        "dueño": "vault_io",
        "simbolo": "is_snapshot_path",
        "senales": ["vault-backups", ".history", ".trash"],
        "por_que": (
            "Una instantánea congelada no es una nota del vault: contarla infla "
            "el total y repararla la deja de ser instantánea. `vault_graph_fix` "
            "llevaba su propia lista y ya divergía."
        ),
    },
    {
        "criterio": "que_es_documentacion_del_estandar",
        # v40.28 — el criterio se mudó a la hoja del núcleo (AP-62). El dueño
        # es quien lo **define**, no quien lo reexporta: apuntar a la fachada
        # dejaría pasar una copia escrita junto al motor.
        "dueño": "vault_audit_catalog",
        "simbolo": "es_documentacion_del_estandar",
        "senales": ["vault-obsidian-architecture.md"],
        "por_que": (
            "Se decide por contenido y no por ubicación desde v40.5, justo "
            "porque comparar el nombre exacto dejaba escapar una copia "
            "archivada con sufijo de versión — que es lo que la no-derogación "
            "pide a los consumidores."
        ),
    },
    {
        "criterio": "que_es_codigo_y_no_enlace",
        "dueño": "vault_lib",
        "simbolo": "strip_code_blocks",
        "senales": ["```"],
        "por_que": (
            "Obsidian no resuelve un wikilink dentro de un fence: lo enseña. "
            "Contarlo eran 87 de 301 «rotos» en un vault real."
        ),
    },
]

#: El dueño escribe sus propias constantes: es su trabajo, no una copia.
DUEÑOS = {c["dueño"] for c in CRITERIOS_CON_DUENO}

#: Funciones con dueño (v40.34). Las señales de arriba son literales y no ven
#: lo que pasó con `yaml_scalar`: dos cuerpos idénticos en `vault_lib` y en
#: `vault.autoria.frontmatter`, sin una sola constante que los delatara. Aquí la
#: señal es la propia definición: un `def <simbolo>` fuera del dueño es una
#: copia; importarlo o reexportarlo, no.
FUNCIONES_CON_DUENO: List[Dict[str, Any]] = [
    {
        "simbolo": "yaml_scalar",
        "dueño": rutas.cita_repo(rutas.VAULT, "kernel/frontmatter_parsing.py"),
        "por_que": (
            "El escape de un valor de frontmatter se decide con el parser que "
            "lo lee. Tres criterios de escapado convivían en el mismo vault "
            "antes de que existiera un escritor único."
        ),
    },
    {
        "simbolo": "vinetas_de_lista",
        "dueño": rutas.cita_repo(
            rutas.VAULT, "kernel/normativa/norms_catalog.py"),
        "por_que": (
            "AP-20 se decidía con la misma regex copiada en tres sitios, y las "
            "tres compartían el defecto: una viñeta vacía se tragaba la línea "
            "siguiente y el esqueleto pasaba el guard (v40.35)."
        ),
    },
    {
        "simbolo": "rutas_de_lock",
        "dueño": rutas.cita_repo(rutas.VAULT, "kernel/bloqueo.py"),
        "por_que": (
            "`vault_fs.file_lock` y el lock de `vault_knowledge_save` nombraban "
            "el directorio del lock cada uno a su manera, tomaban dos distintos "
            "para la misma nota y escribían a la vez (dd593d0)."
        ),
    },
    {
        "simbolo": "crear_carpeta_de_locks",
        "dueño": rutas.cita_repo(rutas.VAULT, "kernel/bloqueo.py"),
        "por_que": (
            "El hueco de un `.locks/` en borrado pendiente (Windows) hubo que "
            "arreglarlo dos veces, una por cada tomador del mismo lock (ad5b10b)."
        ),
    },
    {
        "simbolo": "retirar_carpeta_si_vacia",
        "dueño": rutas.cita_repo(rutas.VAULT, "kernel/bloqueo.py"),
        "por_que": (
            "Retirar `.locks/` al soltar es lo que abre el hueco que "
            "`crear_carpeta_de_locks` tolera: los dos lados viven juntos."
        ),
    },
    {
        "simbolo": "es_adr",
        "dueño": rutas.cita_repo(rutas.VAULT, "kernel/contenido.py"),
        "por_que": (
            "Qué nota es un ADR se decidía por la subcadena `adr` en la ruta en "
            "el scan y por `type` en la auditoría: `07_Knowledge/padre.md` era "
            "un ADR para uno y no para el otro (v41.3)."
        ),
    },
    {
        "simbolo": "secciones_adr_faltantes",
        "dueño": rutas.cita_repo(rutas.VAULT, "kernel/contenido.py"),
        "por_que": (
            "Cuatro listas de secciones de AP-07 que no coincidían; la del scan "
            "exigía «contexto» y «context» a la vez, y un ADR completo en "
            "castellano salía siempre incompleto (v41.3)."
        ),
    },
]

#: Dónde se buscan definiciones: el código que viaja o que se ejecuta.
_ZONAS_DE_DEFINICION = (
    rutas.SCRIPTS, rutas.VAULT, rutas.VAULT_TOOLKIT, rutas.CLI)


# ── Fronteras de lenguaje (v40.19) ───────────────────────────────────────────
#
#: Hasta v40.18 esta tool solo leía `scripts/*.py`. El hueco no era teórico y
#: costó una tanda entera: el criterio «esta tool no tiene script Python» estaba
#: escrito en `cli/registry.py`, en el `.mjs` y en dos regex más, y AP-57 no
#: podía verlo porque una de las copias no era Python. Una norma que parece
#: cubierta y tiene un lado ciego es peor que una sin detector, porque nadie
#: vuelve a mirar.
#:
#: Una frontera se declara con **tres cosas que ya tienen dueño en otro sitio**
#: y no se redefinen aquí:
#:   - `zona_dueña`  → clave de `vault_arch.CONTEXTS`. Qué contexto manda.
#:   - `norma`       → código de `vault_norms.NORM_CATALOG`. Qué se incumple.
#:   - `pasarela`    → el artefacto derivado por el que el criterio DEBE cruzar.
#: `check()` verifica que las tres existen: una frontera que declara una zona o
#: una norma inventada sería el mismo defecto un piso más arriba.
#:
#: La `pasarela` es lo que distingue cruzar de copiar. El `.mjs` nombra cinco
#: variables de entorno y **no** es una copia: lee `env-table.json`, que se
#: deriva de `vault_entorno`. Nombrar la constante no es el delito; decidirla
#: por cuenta propia sí. Es la misma regla que `_importa` aplica en Python, con
#: el import sustituido por la lectura del artefacto — porque un `.mjs` no puede
#: importar un registro Python, y esa imposibilidad es justo lo que crea la
#: frontera.
FRONTERAS: List[Dict[str, Any]] = [
    {
        "frontera": "python->nodejs",
        "lenguaje": "javascript",
        "zona_dueña": "meta_toolkit",
        "zona_ajena": (f"{rutas.MCP}/nodejs", "*.mjs"),
        "norma": "AP-57",
        "criterios": [
            {
                "criterio": "que_variables_de_entorno_existen",
                "dueño": "vault_entorno:tabla",
                "senales_de": "entorno",
                "pasarela": "env-table.json",
            },
            {
                "criterio": "que_tools_se_despachan_en_js",
                "dueño": "vault_mcp_catalog:NATIVE_JS_TOOLS",
                "senales": ["vault_backup_base64", "vault_restore_base64"],
                "pasarela": "tools-catalog.json",
            },
        ],
        "por_que": (
            "El servidor MCP es el único camino por el que un agente real llama "
            "a estas tools. Un criterio que allí diverge no rompe ningún test: "
            "rompe al usuario, y en silencio. Ya pasó — siete tools con backend "
            "nativo y `.py` a la vez, `vault_graph` devolviendo `ok: true` sin "
            "escribir el grafo."
        ),
    },
    {
        "frontera": "python->ci",
        "lenguaje": "yaml",
        "zona_dueña": "meta_toolkit",
        "zona_ajena": (".github/workflows", "*.yml"),
        "norma": "AP-57",
        "criterios": [
            {
                "criterio": "que_puertas_hay_que_pasar",
                "dueño": "vault_gate:PUERTAS",
                "senales_de": "puertas",
                "pasarela": "vault_gate.py",
            },
        ],
        "por_que": (
            "Medido al declarar esta frontera: la CI listaba a mano seis puertas "
            "de las diecisiete del registro y no invocaba `vault_gate.py` ni una "
            "vez. Once puertas —changelog, arquitectura, blueprint, ciclos, "
            "criterios entre ellas— no se ejecutaban en ningún PR. El registro "
            "crecía y la lista escrita a mano se quedaba quieta, que es la forma "
            "exacta en que una copia envejece: no se rompe, se atrasa."
        ),
    },
    {
        "frontera": "python->make",
        "lenguaje": "make",
        "zona_dueña": "meta_toolkit",
        "zona_ajena": (".", "Makefile"),
        "norma": "AP-57",
        "criterios": [
            {
                "criterio": "que_puertas_hay_que_pasar",
                "dueño": "vault_gate:PUERTAS",
                "senales_de": "puertas",
                "pasarela": "vault_gate.py",
            },
        ],
        "por_que": (
            "`make check` es lo que ejecuta quien no ha leído AGENTS.md. Si "
            "nombra puertas sueltas en vez de al registro, publica una idea "
            "distinta de «esto está bien» que la que defiende el repo."
        ),
    },
    {
        "frontera": "python->powershell",
        "lenguaje": "powershell",
        "zona_dueña": "meta_toolkit",
        "zona_ajena": (".", "*.ps1"),
        "norma": "AP-57",
        "criterios": [
            {
                "criterio": "que_variables_de_entorno_existen",
                "dueño": "vault_entorno:tabla",
                "senales_de": "entorno",
                "pasarela": "env-table.json",
            },
        ],
        "por_que": (
            "`bootstrap.ps1` es el primer contacto en Windows. Hoy no nombra "
            "ninguna variable del registro; se declara igual, porque el día que "
            "alguien le añada una entra medida en vez de entrar invisible — que "
            "es lo mismo que `ARBOLES_MEDIDOS` hace con `mcp/python`, hoy vacío."
        ),
    },
    {
        "frontera": "python->shell",
        "lenguaje": "shell",
        "zona_dueña": "meta_toolkit",
        "zona_ajena": (".", "*.sh"),
        "norma": "AP-57",
        "criterios": [
            {
                "criterio": "que_puertas_hay_que_pasar",
                "dueño": "vault_gate:PUERTAS",
                "senales_de": "puertas",
                "pasarela": "vault_gate.py",
            },
        ],
        "por_que": (
            "Los instaladores shell (install*.sh, uninstall*.sh, install-mcp.sh) "
            "leen el catálogo de puertas via pipelines de bash. No son wrappers "
            "de scripts: son installers distribuidos como parte del producto instalable."
        ),
    },
]

#: Extensiones que **son** código ejecutable de otro lenguaje. Un fichero así
#: fuera de toda `zona_ajena` declarada es una frontera que nadie mide, y sale
#: como hallazgo: el alcance se declara, no se supone.
EXT_EJECUTABLES = {".mjs", ".js", ".cjs", ".ts", ".ps1", ".sh", ".yml", ".yaml"}

#: Claves de primer nivel que convierten un YAML de **datos** en **ejecutable**:
#: un workflow de CI/CD declara trabajos, disparadores o pasos. Un inventario,
#: un catálogo o una evidencia de auditoría declara listas y campos, no trabajo.
CLAVES_YAML_EJECUTABLE = ("jobs:", "on:", "steps:", "workflow_dispatch:", "runs-on:")


def yaml_es_ejecutable(rel: str, texto: str) -> bool:
    """Distingue YAML **ejecutable** de YAML de **datos** (H-F2-05).

    El guard incluía `.yml/.yaml` en `EXT_EJECUTABLES` para no dejar sin medir
    un workflow de CI fuera de `.github/`; el efecto colateral era que un
    inventario YAML de evidencia se reportaba como `frontera_no_declarada`, y
    un falso positivo en una puerta es deuda que nadie revisa.

    Criterio (declarado, no heurístico suelto — ver `tests/test_criterios_yaml.py`):
      1. un YAML bajo `.github/` es ejecutable por definición;
      2. un YAML con claves de primer nivel de workflow (`on:`, `jobs:`,
         `steps:`, `workflow_dispatch:`, `runs-on:`) es ejecutable aunque esté
         mal ubicado — así sigue detectándose el CI fuera de su sitio;
      3. el resto es DATOS y no es una frontera: no ejecuta nada.

    Lo que este criterio **no** ve: un YAML de datos que alguien ejecute con un
    runner propio. Se declara el límite en vez de prometer cobertura total.
    """
    if rel.startswith(".github/"):
        return True
    for linea in texto.splitlines():
        limpia = linea.strip()
        if limpia.startswith("#") or not limpia:
            continue
        # Solo la indentación cero cuenta: `on:` dentro de un inventario es un
        # campo, no un disparador.
        if linea[:1] not in (" ", "\t") and any(
                limpia.startswith(clave) for clave in CLAVES_YAML_EJECUTABLE):
            return True
    return False


def _yaml_de_datos(ruta: Path) -> bool:
    """True si la ruta es un YAML que no ejecuta nada (datos)."""
    if ruta.suffix.lower() not in (".yml", ".yaml"):
        return False
    try:
        texto = ruta.read_text(encoding="utf-8", errors="replace")
    except OSError:  # silencio: default
        # No poder leerlo no lo convierte en dato: se mide como ejecutable.
        return False
    rel = str(ruta.relative_to(REPO)).replace("\\", "/")
    return not yaml_es_ejecutable(rel, texto)

#: Rutas ajenas al toolkit que no son frontera de ningún criterio de este repo.
#: Se listan una a una y con motivo: una exclusión por patrón se traga lo que
#: venga después.
FUERA_DE_FRONTERA = {
    rutas.SANDBOX: "vault de pruebas: contenido generado, no código del toolkit",
    f"{rutas.DOCS}/sdd": "artefactos SDD derivados",
    # Excluidos de git por sensibles y ajenos al estándar. Sin esta entrada, el
    # plugin de un vault de terceros que vive ahí dentro entraba como
    # `frontera_no_declarada`: un hallazgo verdadero sobre código que este repo
    # ni versiona ni gobierna. Se listan uno a uno y no por patrón porque una
    # exclusión ancha se traga lo que venga después.
    "_datasets": "datos del usuario, fuera de git: código de terceros, no del toolkit",
    "_datasets-reports": "informes derivados de esos datos",
    "_backups-builderx": "copias de un repo ajeno, en solo lectura",
    "node_modules": "dependencias instaladas, no fuente",
    # Salida de `python -m build`, fuera de git: copias del `.mjs` que la
    # wheel empaqueta. Sin estas entradas, construir la wheel ponía la puerta
    # en rojo con `build/lib/vault_toolkit/mcp/*.mjs` (medido en v40.34).
    "build": "salida de python -m build: copias empaquetadas, no fuente",
    "dist": "wheels y sdist construidos: artefactos, no fuente",
    # v41.19. QA local del agente de navegador (el MCP de Playwright deja aquí
    # sus snapshots `.yml` y sus capturas en cada sesión). El escáner mira el
    # disco, no lo que git ignora, así que estar en `.gitignore` no lo excluye:
    # sin esta entrada, abrir el navegador ponía la puerta en rojo con seis
    # `frontera_no_declarada` que no eran código de nadie (medido el 2026-10-23,
    # dos rondas seguidas). La evidencia que sí sobrevive —las capturas de
    # revisión— se copia a `.archify/capturas/`, que sí está declarado abajo.
    ".playwright-mcp": "QA efímera del agente de navegador, fuera de git: no es código del toolkit",
    ".archify": "mapas standalone y sus recibos: artefactos derivados, no fuente",
}


def _literales(arbol: ast.AST) -> List[str]:
    return [n.value for n in ast.walk(arbol)
            if isinstance(n, ast.Constant) and isinstance(n.value, str)]


def _importa(arbol: ast.AST, modulo: str, simbolo: str) -> bool:
    """¿El módulo consulta al dueño, en vez de decidir por su cuenta?

    Vale tanto `from vault_io import is_snapshot_path` como `import vault_io` +
    `vault_io.is_snapshot_path`: las dos formas llevan al mismo sitio, y exigir
    una sola sería inventarse un estilo.
    """
    for n in ast.walk(arbol):
        if isinstance(n, ast.ImportFrom) and n.module == modulo:
            if any(a.name == simbolo for a in n.names):
                return True
        if isinstance(n, ast.Attribute) and n.attr == simbolo:
            return True
    return False


def _es_sufijo_md(n: ast.AST) -> bool:
    if isinstance(n, ast.Constant) and n.value == ".md":
        return True
    if isinstance(n, (ast.Tuple, ast.List, ast.Set)):
        return any(_es_sufijo_md(e) for e in n.elts)
    return False


def _recorre_notas_por_sufijo(arbol: ast.AST) -> bool:
    """¿El módulo filtra notas por sufijo en vez de con `glob("*.md")`?

    `p.suffix == ".md"`, `nombre.endswith(".md")` y `ext in (".md", …)` son el
    mismo recorrido que el glob escrito de otra forma, y la precondición del
    `"*.md"` los dejaba fuera de la medida (A-13 del enjambre, medido con
    fixture el 2026-10-30). Se mira la **comparación**, no el literal suelto:
    los `*_save` nombran `".md"` para componer el fichero que escriben, y
    admitirlos por eso metía 31 módulos y un falso positivo —`vault_subgraph`
    escribe un fence de Mermaid, no lo lee—, que es el ruido que la
    precondición existe para evitar (AP-57).
    """
    for n in ast.walk(arbol):
        if isinstance(n, ast.Compare) and any(
                _es_sufijo_md(x) for x in [n.left, *n.comparators]):
            return True
        if (isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
                and n.func.attr == "endswith" and n.args
                and _es_sufijo_md(n.args[0])):
            return True
    return False


def _modulos() -> List[Path]:
    aqui = Path(__file__).parent
    return sorted(p for p in aqui.glob("*.py") if p.name != Path(__file__).name)


#: Qué módulos entraron de verdad en la medida y cuáles quedaron fuera por la
#: precondición del `*.md`. Se publica en el envelope: `modules_scanned` decía
#: 125 mientras la medida miraba 31, y un alcance que no se ve no se discute.
_ALCANCE: Dict[str, List[str]] = {"medidos": [], "saltados": []}


def medir() -> List[Dict[str, str]]:
    """Copias de un criterio con dueño, en los módulos que clasifican notas.

    **La precondición del `*.md` es el alcance real de esta tool, y cuesta:**
    solo entran en la medida los módulos que nombran ese literal o filtran
    notas por sufijo (`_recorre_notas_por_sufijo`, desde v41.25: 40 de 167 el
    2026-10-30, eran 36); el resto se salta entero. Sin ella el detector marcaría a quien escribe la
    constante por otro motivo legítimo (`vault_restore` nombra `vault-backups`
    porque restaurar de ahí *es* su trabajo), pero el precio es que un módulo
    que clasifique notas sin nombrar `*.md` no lo mira nadie. Los dos números
    salen en el envelope como `modules_measured` / `modules_skipped`.
    """
    _ALCANCE["medidos"] = []
    _ALCANCE["saltados"] = []
    hallazgos: List[Dict[str, str]] = []
    for p in _modulos():
        nombre = p.stem
        # Deuda #12: un nombre de `scripts/` puede ser un alias sin código. Se
        # mide la fuente del dueño con la clave del alias; leer el alias dejaba
        # fuera de la medida a todo módulo migrado (AP-44).
        p = vault_grafo_import.fuente_de(nombre)
        try:
            arbol = ast.parse(p.read_text(encoding="utf-8"))
        except (OSError, SyntaxError, UnicodeDecodeError):
            # Un módulo que no parsea es un problema, pero no el de esta tool:
            # se salta explícitamente en vez de contarse como limpio (AP-51).
            hallazgos.append({"modulo": nombre, "criterio": "_no_parsea",
                              "senal": "", "dueño": ""})
            continue
        literales = set(_literales(arbol))
        # Un criterio de clasificación solo puede incumplirse donde se
        # clasifican notas. Sin esta condición el detector marca a quien
        # escribe la constante por otro motivo legítimo: `vault_restore`
        # nombra `vault-backups` porque restaurar de ahí *es* su trabajo, y
        # `vault_norms` nombra el manifiesto porque lo edita. Marcarlos sería
        # llenar la baseline de ruido, que es como un guard deja de leerse.
        if "*.md" not in literales and not _recorre_notas_por_sufijo(arbol):
            _ALCANCE["saltados"].append(nombre)
            continue
        _ALCANCE["medidos"].append(nombre)
        for c in CRITERIOS_CON_DUENO:
            if nombre == c["dueño"] or nombre in DUEÑOS:
                continue
            copiadas = [s for s in c["senales"] if s in literales]
            if not copiadas:
                continue
            if _importa(arbol, c["dueño"], c["simbolo"]):
                continue
            hallazgos.append({
                "modulo": nombre,
                "criterio": c["criterio"],
                "senal": copiadas[0],
                "dueño": f"{c['dueño']}:{c['simbolo']}",
            })
    return hallazgos


def medir_definiciones(raiz: Path = None) -> List[Dict[str, str]]:
    """Segundas definiciones de una función con dueño (`FUNCIONES_CON_DUENO`).

    Solo cuentan las de nivel de módulo: una función local con el mismo nombre
    no compite por el import de nadie.
    """
    raiz = raiz or REPO
    simbolos = {f["simbolo"]: f["dueño"] for f in FUNCIONES_CON_DUENO}
    hallazgos: List[Dict[str, str]] = []
    for zona in _ZONAS_DE_DEFINICION:
        for p in sorted((raiz / zona).rglob("*.py")):
            if "__pycache__" in p.parts:
                continue
            rel = p.relative_to(raiz).as_posix()
            try:
                arbol = ast.parse(p.read_text(encoding="utf-8"))
            except (OSError, SyntaxError, UnicodeDecodeError):  # silencio: default
                continue  # `medir` ya lo reporta como `_no_parsea`
            for n in arbol.body:
                if (isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
                        and n.name in simbolos and rel != simbolos[n.name]):
                    hallazgos.append({
                        "modulo": rel,
                        "criterio": f"definicion_de_{n.name}",
                        "senal": f"def {n.name}",
                        "dueño": f"{simbolos[n.name]}:{n.name}",
                    })
    return hallazgos


#: Dónde acaba el frontmatter (2026-10-01). Medido en la comparativa v34/v40:
#: catorce módulos partían con `split("---", 2)`, que corta en cualquier `---`
#: del texto —el de un título entre comillas incluido— y no en la **línea** de
#: cierre que leen Obsidian y `yaml.safe_load` (AP-44). La señal es la llamada,
#: no una constante: `"---"` aparece legítimamente en mil sitios.
PARTICION_CON_DUENO = {
    "criterio": "particion_de_frontmatter",
    "senal": 'split("---")',
    "dueño": rutas.cita_repo(
        rutas.VAULT, "kernel/frontmatter_parsing.py:separar_frontmatter"),
}


def medir_particiones(raiz: Path = None) -> List[Dict[str, str]]:
    """Llamadas `<x>.split("---", …)` fuera del dueño del criterio.

    Alcance declarado: solo la forma `split` con el literal `"---"`. Un regex
    propio (`re.match(r"^---\\s*\\n(.*?)\\n---", …)`) decide lo mismo y **no** se
    ve aquí — hay varios y siguen siendo copias; esta medida cierra la forma que
    rompía notas válidas, no prueba que no haya otras. `_archived/` queda
    fuera: es código conservado por no-derogación, no ejecutado.
    """
    raiz = raiz or REPO
    dueño = PARTICION_CON_DUENO["dueño"].split(":")[0]
    hallazgos: List[Dict[str, str]] = []
    for zona in _ZONAS_DE_DEFINICION:
        for p in sorted((raiz / zona).rglob("*.py")):
            if "__pycache__" in p.parts or "_archived" in p.parts:
                continue
            rel = p.relative_to(raiz).as_posix()
            if rel == dueño:
                continue
            try:
                arbol = ast.parse(p.read_text(encoding="utf-8"))
            except (OSError, SyntaxError, UnicodeDecodeError):  # silencio: default
                continue  # `medir` ya lo reporta como `_no_parsea`
            for n in ast.walk(arbol):
                if (isinstance(n, ast.Call)
                        and isinstance(n.func, ast.Attribute)
                        and n.func.attr == "split"
                        and n.args
                        and isinstance(n.args[0], ast.Constant)
                        and n.args[0].value == "---"):
                    hallazgos.append({
                        "modulo": rel,
                        "criterio": PARTICION_CON_DUENO["criterio"],
                        "senal": PARTICION_CON_DUENO["senal"],
                        "dueño": PARTICION_CON_DUENO["dueño"],
                    })
                    break  # la firma es por módulo
    return hallazgos


#: Quién monta un bloque de frontmatter (2026-10-02). Medido al cerrar la tanda
#: AP-46: antes de ella, dieciséis funciones lo montaban a mano —una lista de
#: líneas entre dos `---` con la clave interpolada en una f-string, o una
#: concatenación entre dos `---`—, cada una con su
#: escapado, y tres de ellas perdían datos en silencio. Desde v40.34 lo escribe
#: un dueño, también en modo edición (`Frontmatter.editar`).
MONTAJE_CON_DUENO = {
    "criterio": "montaje_de_frontmatter",
    "senal": '"---" como pieza de ensamblado + línea `clave: …` en la misma función',
    "dueño": rutas.cita_repo(
        rutas.VAULT, "kernel/frontmatter_escritura.py:Frontmatter"),
}

#: Una clave de frontmatter empieza en minúscula (`title`, `createdAt`,
#: `cia_integrity`). La mayúscula deja fuera la prosa de un informe en
#: markdown —`Guard: todo grupo…`— que no es una clave de nadie.
_LINEA_DE_CLAVE = re.compile(r"^[a-z_][\w-]*: ")


def _es_delimitador(n: ast.AST) -> bool:
    """`---` como pieza: constante suelta o con salto, o f-string que abre con él."""
    if isinstance(n, ast.Constant) and isinstance(n.value, str):
        return n.value in ("---", "---\n") or n.value.startswith("---\n")
    if isinstance(n, ast.JoinedStr) and n.values:
        primero = n.values[0]
        return (isinstance(primero, ast.Constant) and isinstance(primero.value, str)
                and primero.value.startswith("---"))
    return False


def _es_linea_de_clave(n: ast.AST) -> bool:
    """Un literal con alguna línea `clave: …`.

    Línea a línea y no solo al principio: en una plantilla que abre con el
    delimitador, la clave va en la segunda línea del mismo trozo literal.
    """
    return (isinstance(n, ast.Constant) and isinstance(n.value, str)
            and any(_LINEA_DE_CLAVE.match(l) for l in n.value.split("\n")))


def _comparados(f: ast.AST) -> set:
    """Literales que solo se comparan o se buscan: así lee un parser, no escribe."""
    vistos = set()
    for n in ast.walk(f):
        if isinstance(n, ast.Compare):
            vistos.update(id(c) for c in ast.walk(n))
        elif (isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
              and n.func.attr in ("startswith", "endswith", "index", "find",
                                  "split", "count", "replace", "strip")):
            for a in n.args:
                vistos.update(id(c) for c in ast.walk(a))
    return vistos


def medir_montajes(raiz: Path = None) -> List[Dict[str, str]]:
    """AP-46: funciones que montan un frontmatter a mano en vez de pedírselo al dueño.

    La señal son **dos** piezas en la misma función: un `---` usado para
    ensamblar —no comparado: `startswith("---")` es un lector— y una línea
    `clave: …` construida. Una sola no basta: `"---"` es también la regla
    horizontal de cualquier cuerpo en markdown, y `clave: valor` aparece en
    mensajes y plantillas.

    Alcance declarado: una función que reciba el delimitador de otra o lo
    guarde en una constante con nombre no se ve, y tampoco una que añada la
    línea con un salto delante (`"\nclave: …"`). Quedan fuera por diseño los
    que reparan un bloque roto —`vault_frontmatter_heal`, la cura de AP-46 en
    `vault_norms_engine`— y el serializador heredado de `vault_lib`, que
    ninguno de los tres coincide hoy con la señal; si un día coinciden, se
    decide entonces si son deuda. `_archived/` no se ejecuta.
    """
    raiz = raiz or REPO
    dueño = MONTAJE_CON_DUENO["dueño"].split(":")[0]
    hallazgos: List[Dict[str, str]] = []
    for zona in _ZONAS_DE_DEFINICION:
        for p in sorted((raiz / zona).rglob("*.py")):
            if "__pycache__" in p.parts or "_archived" in p.parts:
                continue
            rel = p.relative_to(raiz).as_posix()
            if rel == dueño:
                continue
            try:
                arbol = ast.parse(p.read_text(encoding="utf-8"))
            except (OSError, SyntaxError, UnicodeDecodeError):  # silencio: default
                continue  # `medir` ya lo reporta como `_no_parsea`
            for f in ast.walk(arbol):
                if not isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    continue
                comparados = _comparados(f)
                nodos = [n for n in ast.walk(f) if id(n) not in comparados]
                if (any(_es_delimitador(n) for n in nodos)
                        and any(_es_linea_de_clave(n) for n in nodos)):
                    hallazgos.append({
                        "modulo": rel,
                        "criterio": MONTAJE_CON_DUENO["criterio"],
                        "senal": f"{f.name}: {MONTAJE_CON_DUENO['senal']}",
                        "dueño": MONTAJE_CON_DUENO["dueño"],
                    })
                    break  # la firma es por módulo
    return hallazgos


#: Quién lee un campo del frontmatter (2026-10-08, deuda #5). Medido al abrir
#: la deuda: once funciones en diez módulos recorrían el bloque línea a línea y
#: cortaban cada una por `":"`. Ninguna veía una lista en bloque, un título
#: `>-` ni las comillas de un valor, que `yaml.safe_load` sí ve (AP-44): un
#: `createdAt` entre comillas volvía a escribirse con ellas dentro.
LECTURA_CON_DUENO = {
    "criterio": "lectura_de_frontmatter",
    "senal": 'bucle por las líneas del bloque que corta en ":"',
    "dueño": rutas.cita_repo(
        rutas.VAULT, "kernel/frontmatter_parsing.py:cargar_bloque_tolerante"),
}


def _recorre_lineas(n: ast.AST) -> bool:
    """`for … in x.splitlines()` o `x.split("\\n")`."""
    return (isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
            and (n.func.attr == "splitlines"
                 or (n.func.attr == "split" and n.args
                     and isinstance(n.args[0], ast.Constant)
                     and n.args[0].value == "\n")))


def _corta_clave(n: ast.AST) -> bool:
    """`x.split(":", …)` o `x.partition(":")`."""
    return (isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
            and n.func.attr in ("split", "partition") and n.args
            and isinstance(n.args[0], ast.Constant) and n.args[0].value == ":")


def _toca_frontmatter(f: ast.AST) -> bool:
    """La función tiene el bloque: lo separa, lo busca con `^---` o lo nombra."""
    if "frontmatter" in f.name.lower():
        return True
    for n in ast.walk(f):
        if ((isinstance(n, ast.Name) and n.id == "separar_frontmatter")
                or (isinstance(n, ast.Attribute) and n.attr == "separar_frontmatter")
                or (isinstance(n, ast.Constant) and isinstance(n.value, str)
                    and n.value.startswith("^---"))):
            return True
    return False


def medir_lecturas(raiz: Path = None) -> List[Dict[str, str]]:
    """AP-44: funciones que leen campos del frontmatter por líneas fuera del dueño.

    La señal son **dos** piezas: un bucle por las líneas con un corte en `":"`
    dentro, y que la función tenga el bloque de frontmatter. El bucle solo
    también es el de leer un `.env` o una tabla; el bloque solo es el de quien
    delega.

    Alcance declarado: un regex por línea (`re.match(r"^(\\w+):", l)`) decide lo
    mismo y no se ve, igual que un bloque recibido ya separado en una función
    sin `frontmatter` en el nombre. Queda fuera por diseño quien repara un
    bloque que YAML rechaza —`vault_frontmatter_heal`—: para él la línea es la
    unidad, porque YAML no le da otra. `_archived/` no se ejecuta.
    """
    raiz = raiz or REPO
    dueño = LECTURA_CON_DUENO["dueño"].split(":")[0]
    hallazgos: List[Dict[str, str]] = []
    for zona in _ZONAS_DE_DEFINICION:
        for p in sorted((raiz / zona).rglob("*.py")):
            if "__pycache__" in p.parts or "_archived" in p.parts:
                continue
            rel = p.relative_to(raiz).as_posix()
            if rel == dueño:
                continue
            try:
                arbol = ast.parse(p.read_text(encoding="utf-8"))
            except (OSError, SyntaxError, UnicodeDecodeError):  # silencio: default
                continue  # `medir` ya lo reporta como `_no_parsea`
            for f in ast.walk(arbol):
                if not isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    continue
                lee = any(isinstance(b, ast.For) and _recorre_lineas(b.iter)
                          and any(_corta_clave(x) for x in ast.walk(b))
                          for b in ast.walk(f))
                if lee and _toca_frontmatter(f):
                    hallazgos.append({
                        "modulo": rel,
                        "criterio": LECTURA_CON_DUENO["criterio"],
                        "senal": f"{f.name}: {LECTURA_CON_DUENO['senal']}",
                        "dueño": LECTURA_CON_DUENO["dueño"],
                    })
                    break  # la firma es por módulo
    return hallazgos


# ── La medida de las fronteras ───────────────────────────────────────────────

REPO = Path(__file__).resolve().parent.parent


def _senales_de(clave: str) -> List[str]:
    """Las señales de un criterio, pedidas al registro que las posee.

    Escribirlas aquí sería reimplementar el criterio dentro del detector de
    criterios reimplementados. Los imports son perezosos a propósito: `vault_gate`
    importa esta tool por su registro de puertas, y subirlos cerraría el ciclo
    que AP-58 mide (el import diferido queda declarado en `ciclos-baseline`).
    """
    if clave == "entorno":
        from vault_entorno import tabla

        return [v["name"] for v in tabla()]
    if clave == "puertas":
        from vault_gate import PUERTAS

        return [p["cmd"][0] for p in PUERTAS]
    raise RuntimeError(f"señales sin registro: {clave}")


def _ficheros_de(zona) -> List[Path]:
    raiz = REPO / zona[0]
    if not raiz.is_dir():
        return []
    return sorted(p for p in raiz.glob(zona[1]) if p.is_file())


def _zonas_declaradas() -> List[Path]:
    fuera = []
    for f in FRONTERAS:
        fuera.extend(_ficheros_de(f["zona_ajena"]))
    return fuera


def _registros_ajenos() -> Dict[str, set]:
    """Zonas y normas que existen de verdad, preguntadas a su dueño."""
    from vault_arch import CONTEXTS
    from vault_norms_catalog import NORM_CATALOG

    return {
        "zonas": set(CONTEXTS),
        "normas": {n["code"] for n in NORM_CATALOG},
    }


def medir_fronteras() -> List[Dict[str, str]]:
    """Criterios reescritos al otro lado de una frontera de lenguaje.

    Tres hallazgos distintos, y conviene no confundirlos:

    - `copia_en_frontera` — el fichero ajeno escribe la señal y **no** lee la
      pasarela: decidió por su cuenta.
    - `frontera_no_declarada` — hay código ejecutable de otro lenguaje que no
      cae en ninguna `zona_ajena`. No es una copia; es un sitio donde una copia
      no se vería. Se reporta porque un alcance que no se declara es un cero
      fabricado, que es lo que AP-58 acababa de destapar en los ciclos.
    - `zona_inexistente` / `norma_inexistente` — la frontera declara algo que su
      registro no reconoce. El detector no puede permitirse el defecto que mide.
    """
    hallazgos: List[Dict[str, str]] = []
    reg = _registros_ajenos()

    for f in FRONTERAS:
        if f["zona_dueña"] not in reg["zonas"]:
            hallazgos.append({"modulo": f["frontera"], "criterio": "zona_inexistente",
                              "senal": f["zona_dueña"], "dueño": "vault_arch:CONTEXTS"})
        if f["norma"] not in reg["normas"]:
            hallazgos.append({"modulo": f["frontera"], "criterio": "norma_inexistente",
                              "senal": f["norma"], "dueño": "vault_norms:NORM_CATALOG"})

        for ruta in _ficheros_de(f["zona_ajena"]):
            try:
                texto = ruta.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError):
                # AP-51: ilegible no es limpio.
                hallazgos.append({"modulo": ruta.name, "criterio": "_no_se_lee",
                                  "senal": "", "dueño": f["frontera"]})
                continue
            for c in f["criterios"]:
                senales = c.get("senales") or _senales_de(c["senales_de"])
                copiadas = [s for s in senales if s in texto]
                if not copiadas:
                    continue
                # Nombrar la constante no es el delito: decidirla lo es. Quien
                # lee la pasarela está cruzando, no copiando.
                if c["pasarela"] in texto:
                    continue
                hallazgos.append({
                    "modulo": str(ruta.relative_to(REPO)).replace("\\", "/"),
                    "criterio": c["criterio"],
                    "senal": copiadas[0],
                    "dueño": c["dueño"],
                    "frontera": f["frontera"],
                    "zona": f["zona_dueña"],
                    "norma": f["norma"],
                    "pasarela": c["pasarela"],
                })

    declaradas = {p.resolve() for p in _zonas_declaradas()}
    for ruta in sorted(REPO.rglob("*")):
        if not ruta.is_file() or ruta.suffix not in EXT_EJECUTABLES:
            continue
        rel = str(ruta.relative_to(REPO)).replace("\\", "/")
        if rel.startswith(".git/") or "/node_modules/" in f"/{rel}":
            continue
        if any(rel == k or rel.startswith(k + "/") for k in FUERA_DE_FRONTERA):
            continue
        if ruta.resolve() in declaradas:
            continue
        if _yaml_de_datos(ruta):
            continue
        hallazgos.append({"modulo": rel, "criterio": "frontera_no_declarada",
                          "senal": ruta.suffix, "dueño": "vault_criterios:FRONTERAS"})
    return hallazgos


def resumen_de_fronteras() -> List[Dict[str, Any]]:
    """Cada frontera con su zona, su norma y lo que cubre de verdad.

    Se publica en el envelope porque «verde» sin esto no dice cuánto se miró.
    """
    return [
        {
            "frontera": f["frontera"],
            "lenguaje": f["lenguaje"],
            "zona_dueña": f["zona_dueña"],
            "zona_ajena": f"{f['zona_ajena'][0]}/{f['zona_ajena'][1]}",
            "norma": f["norma"],
            "criterios": [c["criterio"] for c in f["criterios"]],
            "pasarelas": sorted({c["pasarela"] for c in f["criterios"]}),
            "ficheros": len(_ficheros_de(f["zona_ajena"])),
        }
        for f in FRONTERAS
    ]


def _firma(h: Dict[str, str]) -> str:
    return f"{h['modulo']}::{h['criterio']}"


def _baseline() -> List[str]:
    """superseded_by: vault_baseline.cargar (v40.24).

    Esta era una de las tres copias literales, y la que peor sienta: la tool que
    publica AP-57 tenía el criterio de «cómo se lee una baseline» copiado de
    `vault_fuente_unica`. Se conserva la función —la llaman `check` y `freeze`—
    con el cuerpo reducido a delegación.
    """
    return vault_baseline.cargar(BASELINE, "sitios", "AP-57")


def check() -> Dict[str, Any]:
    hallazgos = (medir() + medir_fronteras() + medir_definiciones()
                 + medir_particiones() + medir_montajes() + medir_lecturas())
    firmas = {_firma(h) for h in hallazgos}
    base = set(_baseline())
    nuevos = sorted(firmas - base)
    resueltos = sorted(base - firmas)
    return {
        "ok": not nuevos,
        "tool": "vault_criterios",
        "norm": "AP-57",
        "action": "check",
        "criterios": len(CRITERIOS_CON_DUENO),
        "funciones_con_dueño": len(FUNCIONES_CON_DUENO),
        "modules_scanned": len(_modulos()),
        # El alcance real, no el nominal: la precondición del `*.md` deja fuera
        # a la mayoría, y hasta v40.16 solo se publicaba el total.
        "modules_measured": len(_ALCANCE["medidos"]),
        "modules_skipped": len(_ALCANCE["saltados"]),
        "skip_reason": ("sin literal `*.md` ni filtro por sufijo `.md`: no "
                        "clasifica notas de forma reconocible"),
        # Las fronteras de lenguaje, con su zona y su norma (v40.19). Se
        # publican aunque estén limpias: el alcance es la mitad del dato.
        "boundaries": resumen_de_fronteras(),
        "boundaries_total": len(FRONTERAS),
        "boundary_files": len(_zonas_declaradas()),
        "copies": hallazgos,
        "copies_total": len(hallazgos),
        "baseline_size": len(base),
        "new_copies": nuevos,
        "resolved_since_baseline": resueltos,
        "hint": (
            "Se salda importando al dueño —o leyendo la pasarela, al otro lado "
            "de una frontera—, no ampliando la baseline. Verde aquí no prueba "
            "que no haya copias: prueba que no hay copias de la forma que esta "
            "tool sabe reconocer, y en Python solo en los `modules_measured` que "
            "nombran `*.md` o filtran notas por sufijo `.md` — los "
            "`modules_skipped` no los mira nadie. En las "
            "fronteras la señal es el literal en el fichero ajeno: un `.mjs` que "
            "reimplemente la decisión sin escribir la constante tampoco se ve."
        ),
    }


def freeze(admitir_nuevos: bool = False) -> Dict[str, Any]:
    hallazgos = (medir() + medir_fronteras() + medir_definiciones()
                 + medir_particiones() + medir_montajes() + medir_lecturas())
    firmas = sorted({_firma(h) for h in hallazgos})
    base = set(_baseline())
    nuevos = sorted(set(firmas) - base)
    # Sin `and base`: una baseline vacía no es permiso para congelar la
    # primera deuda en silencio (ver la misma corrección en vault_fuente_unica).
    if nuevos and not admitir_nuevos:
        return vault_baseline.negativa(
            "vault_criterios", "freeze", "new_copies", nuevos,
            "Importa al dueño. Si de verdad hay que congelar deuda nueva, "
            "`--freeze --admitir-nuevos` la lista aquí.")
    vault_baseline.escribir(
        BASELINE, "sitios", "AP-57",
        "Copias de un criterio con dueño que ya estaban cuando nació AP-57. "
        "Solo puede encoger: una copia nueva se arregla, no se congela.",
        firmas)
    return {"ok": True, "tool": "vault_criterios", "action": "freeze",
            "frozen": len(firmas), "admitted_new": nuevos if admitir_nuevos else []}


def main() -> int:
    ap = argparse.ArgumentParser(
        description="vault_criterios — criterios con dueño, reimplementados (AP-57)", allow_abbrev=False)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--strict", action="store_true")
    ap.add_argument("--freeze", action="store_true")
    ap.add_argument("--admitir-nuevos", action="store_true")
    args = ap.parse_args()

    if args.freeze and args.check:
        # `emit_error` **construye** el envelope y devuelve el dict; no imprime
        # ni es un exit code. Devolverlo tal cual desde `main` hacía que
        # `wrap_main` lo tomara por un retorno inesperado y publicara
        # `UNEXPECTED_ERROR`: el consumidor recibía «fallo interno» donde el
        # fallo era suyo y tenía arreglo. AP-52 pide el contrato, no solo la
        # llamada.
        env = emit_error("vault_criterios", "CONFLICTING_ARGS",
                         "--freeze y --check piden cosas distintas: o mide o congela",
                         pista="elige uno")
        print(json.dumps(env, ensure_ascii=False))
        return 1

    r = freeze(args.admitir_nuevos) if args.freeze else check()
    print(json.dumps(r, ensure_ascii=False))
    return 1 if args.strict and not r["ok"] else 0


if __name__ == "__main__":
    sys.exit(wrap_main(main, "vault_criterios"))
