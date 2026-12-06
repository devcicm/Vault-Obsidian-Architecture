"""La puerta única: el registro manda sobre el checklist, y no reimplementa nada.

`vault_gate` nace de un fallo concreto: las puertas de cierre vivían en una lista
en prosa dentro de `AGENTS.md`, y una lista en prosa no sabe cuántos elementos
tiene. Se hablaba de "las siete puertas" mientras el checklist tenía ocho ítems y
la práctica corría seis.

Estos tests vigilan las dos propiedades que hacen que la tool sirva para algo:

1. **El registro es canónico y el doc se comprueba contra él.** Si fuera al revés
   —el doc manda, el código lo sigue— habría dos sitios donde se decide qué
   puertas hay, que es AP-50 cometida en la versión que la estrena.
2. **Agrega, no mide.** Cada puerta corre como subproceso con su propio exit code.
   Una `vault_gate` que mirase los datos por su cuenta sería una segunda fuente de
   verdad sobre el estado del repo (AP-05) midiendo con su criterio en vez del de
   la puerta (AP-44).
"""

import ast
import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent

import vault_gate  # noqa: E402
import vault_mcp_catalog  # noqa: E402

import vault_grafo_import as gi  # noqa: E402


def test_toda_puerta_del_registro_esta_en_el_checklist():
    """La comprobación que hace `--check-doc`, corrida como test.

    Añadir una puerta al registro sin añadirla al checklist es publicar un guard
    que nadie ejecuta — AP-42 aplicada a las propias puertas.
    """
    r = vault_gate.check_doc()
    assert r["ok"], f"puertas fuera del checklist: {r['gates_missing_from_checklist']}"
    assert r["gates_total"] == len(vault_gate.PUERTAS)


def test_el_checklist_no_puede_anadir_puertas_por_su_cuenta():
    """La dirección de la dependencia, explícita.

    Si `docs/PUERTAS.md` cita un script de puerta que el registro no conoce, el
    registro ha dejado de ser canónico. Se comprueba sobre el bloque derivado,
    que es el que presenta las puertas de cierre.
    """
    texto = (REPO_ROOT / "docs" / "PUERTAS.md").read_text(encoding="utf-8", errors="replace")
    checklist = vault_gate._bloque_publicado(texto) or texto

    del_registro = {p["cmd"][0] for p in vault_gate.PUERTAS}
    citados = {
        linea.split("scripts/", 1)[1].split()[0]
        for linea in checklist.splitlines()
        if "python scripts/" in linea and ("--check" in linea or "--strict" in linea)
    }
    huerfanos = citados - del_registro - {"vault_gate.py"}
    assert not huerfanos, (
        f"el checklist cita puertas que el registro no conoce: {sorted(huerfanos)}. "
        "Se añaden a PUERTAS, no se dejan solo en el doc."
    )


def test_cada_puerta_apunta_a_un_script_que_existe():
    for puerta in vault_gate.PUERTAS:
        script = REPO_ROOT / "scripts" / puerta["cmd"][0]
        assert script.exists(), f"puerta {puerta['id']} apunta a {script}, que no existe"


def test_cada_puerta_declara_que_mide():
    """`mide` es lo que se lee cuando algo se pone en rojo. Vacío no vale."""
    for puerta in vault_gate.PUERTAS:
        assert puerta["mide"].strip(), f"la puerta {puerta['id']} no declara qué mide"
        assert "fix" in puerta, f"la puerta {puerta['id']} no declara su fix (None es válido)"


def test_los_ids_son_unicos():
    ids = [p["id"] for p in vault_gate.PUERTAS]
    assert len(ids) == len(set(ids)), f"ids repetidos en PUERTAS: {ids}"


def test_no_reimplementa_ninguna_comprobacion():
    """La propiedad estructural: `vault_gate` no importa las tools que corre.

    Se mide por AST y no por subcadena porque la docstring nombra varias de esas
    tools en prosa — medir el texto crudo daría un falso positivo, que es
    exactamente el AP-44 que este repo ya se comió una vez.
    """
    arbol = ast.parse(gi.codigo_de(REPO_ROOT / "scripts" / "vault_gate.py").read_text(encoding="utf-8"))
    importados = set()
    for nodo in ast.walk(arbol):
        if isinstance(nodo, ast.Import):
            importados |= {a.name for a in nodo.names}
        elif isinstance(nodo, ast.ImportFrom) and nodo.module:
            importados.add(nodo.module)

    de_puertas = {p["cmd"][0][:-3] for p in vault_gate.PUERTAS}
    assert not (importados & de_puertas), (
        f"vault_gate importa {sorted(importados & de_puertas)}: correría la "
        "comprobación en su propio proceso en vez de delegarla, y su veredicto "
        "dejaría de ser el de la puerta."
    )


def test_esta_en_el_catalogo():
    """Una tool fuera del catálogo es superficie que el MCP no expone (AP-42)."""
    assert "vault_gate" in vault_mcp_catalog.TOOLS_CATALOG
    assert "vault_gate" in vault_mcp_catalog.GROUPS["Normas"]


@pytest.mark.parametrize("flag", ["--list", "--check-doc"])
def test_las_acciones_de_lectura_emiten_json_y_no_escriben(flag):
    proc = subprocess.run(
        [sys.executable, str(REPO_ROOT / "scripts" / "vault_gate.py"), flag],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
        cwd=str(REPO_ROOT), timeout=120,
    )
    assert proc.returncode == 0, proc.stderr[-800:]
    envelope = json.loads(proc.stdout.strip().splitlines()[-1])
    assert envelope["tool"] == "vault_gate"
    assert envelope["gates_total"] == len(vault_gate.PUERTAS)


def test_el_listado_dice_como_arreglar_lo_que_se_arregla_solo():
    """Distinguir el artefacto derivado del defecto real es la mitad del valor.

    Un conteo desincronizado se regenera con `--fix`; un contrato roto no. Sin esa
    distinción, cada rojo cuesta lo mismo averiguarlo.
    """
    por_id = {g["gate"]: g for g in vault_gate.listar()["gates"]}
    assert por_id["conteos"]["fix"], "los conteos se regeneran: el fix debe estar dicho"
    assert por_id["catalogo"]["fix"], "el catálogo se sincroniza: el fix debe estar dicho"
    assert por_id["contratos"]["fix"] is None, (
        "los contratos exigen decisión: anunciar un fix automático sería mentir"
    )


def test_el_envelope_recuerda_que_no_sustituye_a_la_suite():
    """La confusión previsible, cerrada en el propio envelope y no en el README.

    Quien corre la puerta única y la ve verde tiene todos los incentivos para no
    esperar diez minutos de suite. Que el recordatorio viaje con el resultado es
    la diferencia entre una convención y algo que se lee.
    """
    import inspect

    fuente = inspect.getsource(vault_gate.correr_todas)
    assert '"hint"' in fuente and "pytest" in fuente, (
        "correr_todas debe emitir un hint que recuerde que la suite sigue siendo "
        "obligatoria; sin él, el recordatorio vive solo en el README y no se lee"
    )


# --- el checklist derivado (v40.16) ------------------------------------------

def test_el_bloque_del_checklist_sale_del_registro():
    """Cada puerta aparece con su comando y con lo que mide, sin prosa a mano."""
    bloque = vault_gate.checklist()
    for p in vault_gate.PUERTAS:
        assert "python scripts/" + " ".join(p["cmd"]) in bloque
        assert p["mide"] in bloque
        if p["fix"]:
            assert p["fix"] in bloque


def test_editar_a_mano_el_bloque_lo_pone_en_rojo(tmp_path, monkeypatch):
    """El defecto que `--check-doc` no veía: el script sigue citado y el texto miente.

    Comprobar solo la presencia del nombre dejaba pasar cualquier deriva del
    texto — que es exactamente como los dieciséis párrafos se despegaron del
    registro sin que nadie lo notara.
    """
    doc = tmp_path / "docs" / "PUERTAS.md"
    doc.parent.mkdir(parents=True)
    doc.write_text(vault_gate.puertas_doc(), encoding="utf-8")
    (tmp_path / "AGENTS.md").write_text(
        "El checklist vive en [docs/PUERTAS.md](docs/PUERTAS.md).\n", encoding="utf-8"
    )
    monkeypatch.setattr(vault_gate, "REPO_ROOT", tmp_path)

    doc.write_text(
        vault_gate.puertas_doc().replace(
            vault_gate.PUERTAS[0]["mide"], "mide otra cosa"),
        encoding="utf-8",
    )
    r = vault_gate.check_doc()
    assert r["ok"] is False
    assert r["checklist_drift"] == "bloque_desactualizado"
    assert r["gates_missing_from_checklist"] == [], (
        "todas las puertas siguen citadas: el fallo es la deriva del texto"
    )


def test_fix_doc_conserva_los_finales_de_linea(tmp_path, monkeypatch):
    """CRLF: reescribir el bloque no puede producir un diff de fichero entero."""
    doc = tmp_path / "docs" / "PUERTAS.md"
    doc.parent.mkdir(parents=True)
    doc.write_bytes(vault_gate.puertas_doc().replace("\n", "\r\n").encode("utf-8"))
    monkeypatch.setattr(vault_gate, "REPO_ROOT", tmp_path)

    r = vault_gate.fix_doc()
    assert r["ok"] is True
    crudo = doc.read_bytes().decode("utf-8")
    assert "\r\n" in crudo and "\n" not in crudo.replace("\r\n", "")
    assert vault_gate.PUERTAS[0]["mide"] in crudo


def test_fix_doc_no_toca_agents_y_crea_el_derivado(tmp_path, monkeypatch):
    """El contrato de agente ya no guarda el checklist: el generador no lo toca."""
    agents = tmp_path / "AGENTS.md"
    agents.write_text("mio\n", encoding="utf-8")
    monkeypatch.setattr(vault_gate, "REPO_ROOT", tmp_path)

    r = vault_gate.fix_doc()
    assert r["ok"] is True
    assert agents.read_text(encoding="utf-8") == "mio\n"
    doc = tmp_path / "docs" / "PUERTAS.md"
    assert doc.exists()
    assert vault_gate.MARCA_INICIO in doc.read_text(encoding="utf-8")


def test_la_corrida_no_hereda_el_limite_por_defecto_de_wrap_main():
    """`vault_gate --strict` sin VAULT_TOOL_TIMEOUT moría a los 60 s (TOOL_TIMEOUT).

    El límite de la corrida tiene que cubrir todas las puertas en serie, cada una
    con su propio límite, y el `__main__` tiene que pasárselo a `wrap_main`.
    """
    import vault_errors

    assert vault_gate.limite_total() >= len(vault_gate.PUERTAS) * vault_gate.LIMITE_POR_PUERTA
    assert vault_gate.limite_total() > vault_errors.TOOL_TIMEOUT_SECONDS

    arbol = ast.parse(gi.codigo_de(REPO_ROOT / "scripts" / "vault_gate.py").read_text(encoding="utf-8"))
    llamadas = [n for n in ast.walk(arbol) if isinstance(n, ast.Call)
                and getattr(n.func, "id", None) == "wrap_main"]
    assert llamadas, "vault_gate ya no se envuelve con wrap_main"
    for c in llamadas:
        nombres = {k.arg: k.value for k in c.keywords}
        assert "timeout" in nombres, "wrap_main sin timeout hereda el límite por defecto"
        assert ast.unparse(nombres["timeout"]) == "limite_total()"


# --- el registro de razones (v41.11) -----------------------------------------

def test_las_razones_salen_del_registro_y_del_docstring():
    """Cada puerta con su comando, lo que mide y el porqué de su tool."""
    doc = vault_gate.razones()
    for p in vault_gate.PUERTAS:
        assert f"## `{p['id']}`" in doc
        assert p["mide"] in doc
        r = vault_gate.razon(p)
        assert r["resumen"] and r["resumen"] in doc, p["id"]


def test_un_alias_da_la_razon_de_su_dueno():
    """ADR-0002: el docstring del alias solo dice dónde vive el dueño."""
    campos = next(p for p in vault_gate.PUERTAS if p["cmd"][0] == "vault_spec_catalog_check.py")
    assert "alias de" not in vault_gate.razon(campos)["resumen"]


def test_las_normas_citadas_existen_como_paquete():
    for p in vault_gate.PUERTAS:
        for n in vault_gate.razon(p)["normas"]:
            assert (vault_gate.REPO_ROOT / "normas" / n / "porque.md").exists(), n
    noop = next(p for p in vault_gate.PUERTAS if p["cmd"][0] == "vault_noop_audit.py")
    assert "AP-37" in vault_gate.razon(noop)["normas"]


def test_editar_a_mano_las_razones_las_pone_en_rojo(tmp_path, monkeypatch):
    (tmp_path / "AGENTS.md").write_text(
        "Checklist: [docs/PUERTAS.md](docs/PUERTAS.md).\n", encoding="utf-8")
    destino = tmp_path / vault_gate.RAZONES
    destino.parent.mkdir(parents=True)
    destino.write_text(
        vault_gate.puertas_doc().replace("**Mide:**", "**Mide (a mano):**"),
        encoding="utf-8",
    )
    monkeypatch.setattr(vault_gate, "REPO_ROOT", tmp_path)
    monkeypatch.setattr(vault_gate, "_docstring", lambda s: "Resumen.\n\nPorque sí.")

    r = vault_gate.check_doc()
    assert r["ok"] is False and r["reasons_drift"] == "razones_desactualizadas"
    assert r["checklist_drift"] is None

    assert vault_gate.fix_doc()["reasons_changed"] is True
    assert vault_gate.check_doc()["ok"] is True


def test_el_registro_publicado_esta_al_dia():
    r = vault_gate.check_doc()
    assert r["reasons_drift"] is None, "python scripts/vault_gate.py --fix-doc"


# ── Preparación del entorno (v41.25 H-1) ──────────────────────────────────


class _Proc:
    def __init__(self, rc, out=""):
        self.returncode, self.stdout, self.stderr = rc, out, out


def test_preparar_entorno_no_hace_nada_si_los_derivados_existen(monkeypatch):
    llamadas = []

    def falso(argv, **kw):
        llamadas.append(argv)
        return _Proc(0)

    monkeypatch.setattr(vault_gate.subprocess, "run", falso)
    r = vault_gate.preparar_entorno()
    assert r == {"necesaria": False, "ok": True}
    assert len(llamadas) == 1  # solo la medida, ningún bootstrap


def test_preparar_entorno_materializa_el_sandbox_cuando_faltan(monkeypatch):
    llamadas = []

    def falso(argv, **kw):
        llamadas.append(argv)
        return _Proc(1 if len(llamadas) == 1 else 0)

    monkeypatch.setattr(vault_gate.subprocess, "run", falso)
    r = vault_gate.preparar_entorno()
    assert r["necesaria"] and r["ok"]
    assert llamadas[1] == vault_gate.BOOTSTRAP_SANDBOX
    assert "--bootstrap" in llamadas[1]


def test_preparar_entorno_informa_si_el_bootstrap_falla(monkeypatch):
    estados = iter([_Proc(1), _Proc(2, "boom")])
    monkeypatch.setattr(vault_gate.subprocess, "run", lambda *a, **k: next(estados))
    r = vault_gate.preparar_entorno()
    assert r["necesaria"] and not r["ok"] and r["returncode"] == 2
    assert "boom" in r["stderr"]


def _puertas_falsas(monkeypatch, puertas, preparacion):
    llamadas = []

    def preparar():
        llamadas.append(1)
        return preparacion
    monkeypatch.setattr(vault_gate, "preparar_entorno", preparar)
    monkeypatch.setattr(vault_gate, "PUERTAS", puertas)
    monkeypatch.setattr(vault_gate, "_correr",
                        lambda p: {"gate": p["id"], "ok": True, "seconds": 0})
    return llamadas


def test_el_envelope_de_las_puertas_publica_la_preparacion(monkeypatch):
    _puertas_falsas(monkeypatch, [{"id": "s", "nivel": "rapida", "requiere_sandbox": True}],
                    {"necesaria": False, "ok": True})
    assert vault_gate.correr_todas()["preparacion"] == {"necesaria": False, "ok": True}


def test_g3_sin_puerta_de_sandbox_no_se_prepara(monkeypatch):
    """G-3: `--gate X` reconstruía el sandbox aunque X no lo mirase."""
    llamadas = _puertas_falsas(monkeypatch, [{"id": "x", "nivel": "rapida"}],
                               {"necesaria": True, "ok": True})
    r = vault_gate.correr_todas()
    assert llamadas == [] and r["preparacion"]["necesaria"] is False
    assert r["repaired_gates"] == []


def test_g3_una_puerta_verde_tras_reparar_sale_reparada(monkeypatch):
    """G-3: `doc_staleness` reparada antes de medir no es un verde limpio."""
    _puertas_falsas(monkeypatch, [{"id": "s", "nivel": "rapida", "requiere_sandbox": True},
                                  {"id": "x", "nivel": "rapida"}],
                    {"necesaria": True, "ok": True})
    r = vault_gate.correr_todas()
    assert r["repaired_gates"] == ["s"]
    assert r["gates"][0].get("reparada") is True and "reparada" not in r["gates"][1]


def test_g3_las_puertas_que_miden_el_sandbox_lo_declaran():
    declaran = {p["id"] for p in vault_gate.PUERTAS if p.get("requiere_sandbox")}
    assert {"doc_staleness", "noop", "toolkit_audit"} <= declaran


# ── Niveles: el carril `dev` no paga lo que solo exige `merge` ─────────────────


def test_cada_puerta_declara_su_nivel():
    """Explícito en cada entrada: una puerta nueva decide dónde corre."""
    for p in vault_gate.PUERTAS:
        assert p.get("nivel") in vault_gate.NIVELES, p["id"]


def test_el_nivel_rapido_deja_fuera_solo_lo_que_ejecuta_el_producto():
    fuera = {p["id"] for p in vault_gate.PUERTAS if p not in vault_gate.seleccion("rapida")}
    assert fuera == {"toolkit_audit", "noop"}
    assert vault_gate.seleccion("todas") == vault_gate.PUERTAS
    assert vault_gate.seleccion("rapida") + vault_gate.seleccion("release") != []
    assert len(vault_gate.seleccion("rapida")) + len(vault_gate.seleccion("release")) \
        == len(vault_gate.PUERTAS)


def test_un_nivel_desconocido_no_corre_nada():
    with pytest.raises(ValueError):
        vault_gate.seleccion("lenta")


def test_la_corrida_parcial_dice_lo_que_no_corrio(monkeypatch):
    monkeypatch.setattr(vault_gate, "preparar_entorno", lambda: {"necesaria": False, "ok": True})
    monkeypatch.setattr(vault_gate, "_correr",
                        lambda p: {"gate": p["id"], "ok": True, "seconds": 1.0})
    r = vault_gate.correr_todas(nivel="rapida")
    assert r["nivel"] == "rapida" and r["ok"]
    assert set(r["skipped_gates"]) == {"toolkit_audit", "noop"}
    assert r["gates_total"] == len(vault_gate.PUERTAS) - 2
    assert vault_gate.correr_todas()["skipped_gates"] == []


def test_el_checklist_publica_el_nivel_de_las_que_no_son_rapidas():
    bloque = vault_gate.checklist()
    assert bloque.count("*Nivel:* release") == len(vault_gate.seleccion("release"))


# ── Ejes y selección puntual: iterar en segundos sin rebajar `merge` ──────────


def test_cada_puerta_declara_su_eje():
    for p in vault_gate.PUERTAS:
        assert p.get("eje") in vault_gate.EJES, p["id"]
    assert set(vault_gate.EJES) == {
        "contratos", "seguridad", "documentacion", "arquitectura", "producto"
    }


def test_seleccion_por_eje_y_por_gate_aisla_las_puertas():
    contratos = vault_gate.seleccion(eje="contratos")
    assert {p["id"] for p in contratos} == {"catalogo", "contratos", "campos", "baselines_no_crecen", "esquemas"}

    puntuales = vault_gate.seleccion(gates=["catalogo", "procesos_git"])
    assert [p["id"] for p in puntuales] == ["catalogo", "procesos_git"]

    with pytest.raises(ValueError):
        vault_gate.seleccion(eje="inexistente")
    with pytest.raises(ValueError):
        vault_gate.seleccion(gates=["puerta_que_no_existe"])


def test_correr_por_eje_reporta_lo_que_se_salto(monkeypatch):
    monkeypatch.setattr(vault_gate, "preparar_entorno", lambda: {"necesaria": False, "ok": True})
    monkeypatch.setattr(
        vault_gate, "_correr",
        lambda p: {"gate": p["id"], "ok": True, "seconds": 0.5},
    )
    r = vault_gate.correr_todas(eje="seguridad")
    assert r["ok"] is True
    assert r["eje"] == "seguridad"
    assert r["gates_total"] == len(vault_gate.seleccion(eje="seguridad"))
    assert len(r["skipped_gates"]) == len(vault_gate.PUERTAS) - r["gates_total"]

    r2 = vault_gate.correr_todas(gates=["catalogo"])
    assert r2["ok"] is True
    assert r2["gates_total"] == 1
    assert [g["gate"] for g in r2["gates"]] == ["catalogo"]


def test_listar_publica_el_eje_de_cada_puerta():
    listado = vault_gate.listar()
    assert all(g.get("axis") in vault_gate.EJES for g in listado["gates"])

