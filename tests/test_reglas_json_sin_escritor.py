"""ADR-0011 — `00_System/reglas.json` es del responsable humano del vault.

El toolkit lo lee, lo valida (AP-70) y lo informa; no lo escribe. Este guard
recorre el código de producción y falla si una función nombra `reglas.json`
(fuera de su docstring) y además llama a un escritor de ficheros: esa es la
forma en que una tool empezaría a dictar la política que la restringe.
"""

from __future__ import annotations

import ast

from apoyo import ROOT

BASES = ("vault", "scripts", "cli")
ESCRITORES = {
    "write_text", "write_bytes", "atomic_write_text", "atomic_write_json",
    "atomic_update_json", "escribir", "escribir_json", "escribir_json_si_cambia",
    "write_json",
}


def _nombre_de_llamada(nodo: ast.Call) -> str:
    f = nodo.func
    if isinstance(f, ast.Attribute):
        return f.attr
    if isinstance(f, ast.Name):
        return f.id
    return ""


def _abre_para_escribir(nodo: ast.Call) -> bool:
    if _nombre_de_llamada(nodo) != "open":
        return False
    modos = [a for a in nodo.args[1:2]] + [k.value for k in nodo.keywords if k.arg == "mode"]
    return any(isinstance(m, ast.Constant) and isinstance(m.value, str)
               and any(c in m.value for c in "wax") for m in modos)


def escritores_de_reglas() -> list[str]:
    hallados: list[str] = []
    for base in BASES:
        for p in sorted((ROOT / base).rglob("*.py")):
            if "node_modules" in p.parts or "_archived" in p.parts:
                continue
            try:
                arbol = ast.parse(p.read_text(encoding="utf-8", errors="replace"))
            except SyntaxError:
                continue
            for fn in ast.walk(arbol):
                if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    continue
                doc = ast.get_docstring(fn, clean=False) or ""
                nombra = any(
                    isinstance(n, ast.Constant) and isinstance(n.value, str)
                    and "reglas.json" in n.value and n.value != doc
                    for n in ast.walk(fn)
                )
                if not nombra:
                    continue
                escribe = any(
                    isinstance(n, ast.Call)
                    and (_nombre_de_llamada(n) in ESCRITORES or _abre_para_escribir(n))
                    for n in ast.walk(fn)
                )
                if escribe:
                    hallados.append(f"{p.relative_to(ROOT).as_posix()}:{fn.lineno}:{fn.name}")
    return hallados


def test_ninguna_tool_escribe_reglas_json():
    hallados = escritores_de_reglas()
    assert not hallados, (
        f"funciones que nombran reglas.json y escriben ficheros: {hallados}. "
        "ADR-0011: reglas.json lo edita solo el responsable humano del vault."
    )


def test_el_servidor_mcp_no_escribe_reglas_json():
    mcp = ROOT / "mcp" / "nodejs" / "vault-mcp-server.mjs"
    texto = mcp.read_text(encoding="utf-8")
    for linea in texto.splitlines():
        if "reglas.json" in linea:
            assert "writeFile" not in linea and "appendFile" not in linea, linea


def test_el_estado_del_vault_lo_declara_memoria_del_dueno():
    from vault.kernel.estado_del_vault import ESTADO_DEL_VAULT

    entrada = ESTADO_DEL_VAULT["reglas.json"]
    assert entrada["naturaleza"] == "memoria" and entrada["git"] is True
    assert "dueño" in entrada["reconstruye"]
