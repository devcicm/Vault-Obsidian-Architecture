"""F4 — el layout del repo tiene dueño, y el dueño es el único que lo nombra.

`vault/kernel/rutas.py` posee los nombres de la disposición de este repo
(`scripts/`, `docs/`, `schemas/`, `normas/`, `vault-sandbox/`…). Antes de
v41.21 estaban como literal suelto en ~30 módulos: cada uno razonable, el
agregado invisible — el día que la disposición cambiara, treinta sitios
romperían en silencio.

Este test es el guard: cuenta los literales de layout que aparecen en
módulos que no son el dueño y los compara contra `scripts/rutas-baseline.json`,
que **solo encoge**. Un sitio nuevo se migra al dueño con `ruta_repo()`,
no se congela — exactamente la mecánica de las baselines de AP-58/AP-62.
"""

import ast
import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
for _r in (RAIZ / "scripts", RAIZ):
    if str(_r) not in sys.path:
        sys.path.insert(0, str(_r))

sys.stdout.reconfigure(encoding="utf-8")

from vault.kernel.rutas import es_layout_repo  # noqa: E402

BASELINE = RAIZ / "scripts" / "rutas-baseline.json"
DUEÑO = "rutas.py"
BASES = ("scripts", "vault", "cli")


def sitios_actuales() -> set[str]:
    """Los literales de layout en módulos que no son el dueño, `fich:linea:lit`."""
    sitios: set[str] = set()
    for base in BASES:
        for p in sorted(Path(RAIZ / base).rglob("*.py")):
            if "node_modules" in p.parts or p.name == DUEÑO:
                continue
            if "_archived" in p.parts:
                continue
            try:
                arbol = ast.parse(p.read_text(encoding="utf-8", errors="replace"))
            except SyntaxError:
                continue
            docs: set[str] = set()
            for n in ast.walk(arbol):
                if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef,
                                  ast.ClassDef, ast.Module)):
                    d = ast.get_docstring(n, clean=False)
                    if d:
                        docs.add(d)
            for n in ast.walk(arbol):
                if isinstance(n, ast.Constant) and isinstance(n.value, str):
                    v = n.value.strip().rstrip("/")
                    if v and es_layout_repo(v):
                        # un literal citado dentro de un docstring es prosa,
                        # no un path en ejecución
                        if any(v in d for d in docs):
                            continue
                        rel = p.relative_to(RAIZ).as_posix()
                        sitios.add(f"{rel}:{v}")
    return sitios


def baseline() -> set[str]:
    if not BASELINE.is_file():
        return set()
    return set(json.loads(BASELINE.read_text(encoding="utf-8")).get("sitios", []))


def test_el_dueno_existe_y_valida_los_nombres():
    from vault.kernel import rutas

    assert "scripts" in rutas.NOMBRES
    assert rutas.ruta_repo("scripts") == RAIZ / "scripts"
    try:
        rutas.ruta_repo("no-existe")
        raise AssertionError("ruta_repo admitió un directorio fuera de la lista")
    except ValueError:
        pass


def test_toda_carpeta_del_checkout_esta_declarada():
    """Una carpeta nueva en la raíz no entra sin dueño.

    v41.26 encontró cuatro —`vault`, `vault_toolkit`, `audits`, `agent`— que
    existían desde hacía versiones y el layout no nombraba: el barrido de
    dark data las midió como «carpetas con código sin declarar». Este test
    cierra el hueco por el lado que faltaba: no «¿están las que conozco?»
    sino «¿soy capaz de nombrar todas las que hay?».
    """
    from vault.kernel import rutas

    # Lo oculto es infraestructura del checkout (git, CI, editor) y lo demás
    # son artefactos de construcción: no son layout del repo.
    # `wheel` (2026-12-02): la wheel compilada en local, ignorada en .gitignore.
    fuera_del_layout = {"__pycache__", "node_modules", "build", "dist", "wheel"}
    en_disco = {
        p.name for p in RAIZ.iterdir()
        if p.is_dir()
        and not p.name.startswith(".")
        and not p.name.endswith(".egg-info")
        and p.name not in fuera_del_layout
    }
    sin_declarar = sorted(en_disco - set(rutas.CARPETAS_DEL_REPO))
    assert not sin_declarar, (
        f"carpetas del repo que el layout no declara: {sin_declarar}. Se "
        "declaran en vault/kernel/rutas.py en el mismo diff que las crea."
    )


def test_nombres_es_subconjunto_de_las_carpetas_y_agent_se_resuelve():
    """`NOMBRES` es lo vigilado; `CARPETAS_DEL_REPO`, lo declarado.

    `agent` está declarada y no vigilada a propósito —46 de sus 47 literales
    nombran un actor, no una ruta—, y esa asimetría solo se sostiene si el
    dueño sigue resolviéndola: si `ruta_repo` no la aceptara, «declarada»
    sería una palabra sin efecto.
    """
    from vault.kernel import rutas

    assert rutas.NOMBRES <= rutas.CARPETAS_DEL_REPO
    assert rutas.AGENT in rutas.CARPETAS_DEL_REPO
    assert rutas.ruta_repo(rutas.AGENT) == RAIZ / rutas.AGENT
    assert rutas.ruta_repo(rutas.VAULT_TOOLKIT) == RAIZ / rutas.VAULT_TOOLKIT


def test_ningun_literal_de_layout_nuevo_fuera_del_dueno():
    """La baseline congela lo que ya estaba; lo que entra después se migra."""
    actuales = sitios_actuales()
    congelados = baseline()
    nuevos = sorted(actuales - congelados)
    assert not nuevos, (
        f"literales de layout nuevos fuera de su dueño: {nuevos[:8]}. "
        "Se salda migrando la llamada a vault.kernel.rutas.ruta_repo() — la "
        "baseline solo encoge, y añadir el sitio a ella no es la solución."
    )


def test_la_baseline_solo_encoge_y_no_incluye_fantasmas():
    congelados = baseline()
    actuales = sitios_actuales()
    fantasma = sorted(congelados - actuales)
    if fantasma:
        # sitios que ya se migraron y siguen congelados: la baseline tiene que
        # encogerse en el mismo commit que la migración
        raise AssertionError(
            f"la baseline congela {len(fantasma)} sitios que ya no existen: "
            f"{fantasma[:5]} — encógela en el mismo commit de la migración"
        )


def test_todo_sitio_congelado_dice_por_que_se_queda():
    """Un sitio sin motivo escrito es una excepción sin dueño.

    Los que quedan tras la consolidación no son rutas del repo: son claves de
    contrato, secciones de un vault, canales y unidades de métrica que
    coinciden con un nombre del layout. Eso se declara —y un sitio sin
    `motivos` es un sitio que nadie vuelve a mirar—.
    """
    datos = json.loads(BASELINE.read_text(encoding="utf-8"))
    motivos = datos.get("motivos") or {}
    sin_motivo = sorted(s for s in baseline() if not str(motivos.get(s, "")).strip())
    assert not sin_motivo, (
        f"sitios congelados sin motivo escrito: {sin_motivo[:8]} — o se "
        "migran al dueño, o se dice por qué se quedan"
    )
    sobrantes = sorted(set(motivos) - baseline())
    assert not sobrantes, (
        f"motivos de sitios que ya no están congelados: {sobrantes[:8]} — "
        "encoge la baseline y sus motivos en el mismo commit"
    )
