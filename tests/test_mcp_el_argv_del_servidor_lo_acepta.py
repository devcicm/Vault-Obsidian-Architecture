# -*- coding: utf-8 -*-
"""El argv que compone el servidor MCP tiene que ser aceptado por el script.

G-1 del inventario de 2026-12-12: `vault_token_counter` publicaba en su
esquema MCP los flags del subcomando (`--flow-id`, `--text`) **sin el
subcomando**, porque un subparser no es un `add_argument`. El servidor compone
`--clave=valor` y el parser no aceptaba ese argv: la tool fallaba en el 100 %
de las llamadas.

Este test es el que faltaba en la cadena: compone el argv mínimo que el
servidor enviaría —los `required` del esquema— y comprueba que el script lo
acepta. Que el script luego falle por su cuenta (el servicio de tokens no está
arrancado) no es el bug: el bug es que el **parser** lo rechaza.
"""

import json
from pathlib import Path

import apoyo
import pytest
from apoyo import ROOT, SCRIPTS

CATALOGO = json.loads(
    (ROOT / "mcp" / "nodejs" / "tools-catalog.json").read_text(encoding="utf-8"))

#: Un valor que cualquier parser acepte. La forma del valor no es lo que se
#: prueba aquí: lo que se prueba es que el argv se parsea.
VALOR = "v0-de-prueba"


def _valor_de(clave: str, propiedad: dict) -> str:
    """Un valor que el parser acepte.

    Para `command` el valor tiene que ser un subcomando de verdad: el enum
    del esquema lo dice, y con un valor inventado el fallo sería del test, no
    del código.
    """
    validadores = propiedad.get("validators") or []
    opciones = list(propiedad.get("enum") or [])
    for validador in validadores:
        if validador.startswith("enum:"):
            opciones = [o for o in validador[len("enum:"):].split(",") if o]
            break
    if opciones:
        return opciones[0]
    return VALOR


def _tools_con_subcomando():
    return [
        (nombre, entrada) for nombre, entrada in CATALOGO["tools"].items()
        if "command" in (entrada.get("inputSchema") or {}).get("properties", {})
    ]


def test_hay_tools_con_subcomando_publicado():
    # Si ninguna tool tuviera subcomando, este test no probaría nada.
    assert _tools_con_subcomando(), "ninguna tool publica `command`"


@pytest.mark.parametrize("nombre,entrada", _tools_con_subcomando(),
                         ids=[n for n, _ in _tools_con_subcomando()])
def test_el_argv_del_servidor_lo_acepta_el_script(nombre, entrada):
    script = entrada.get("script")
    assert script, f"{nombre} no declara script"
    schema = entrada.get("inputSchema") or {}
    requeridos = schema.get("required") or []
    propiedades = schema.get("properties") or {}
    assert "command" in requeridos, (
        f"{nombre} publica `command` pero no lo exige: el servidor lo enviaría "
        "como opcional y el parser lo rechazaría"
    )

    # Los flags que el esquema publica son la unión de los subcomandos, así
    # que no todos los subcomandos los aceptan: se busca el que sí.
    candidatos = [c for c in (propiedades.get("command", {}).get("enum") or [])]
    if not candidatos:
        candidatos = [""]
    rechazos = []
    for subcomando in candidatos:
        argv = [
            f"--{clave}={_valor_de(clave, propiedades.get(clave, {}))}"
            for clave in requeridos if clave != "command"
        ]
        if subcomando:
            argv.append(f"--command={subcomando}")
        p = apoyo.correr_tool(script, *argv, cwd=SCRIPTS, timeout=120)
        stderr = p.stderr or ""
        rechazado = (
            p.returncode == 2
            or "unrecognized arguments" in stderr
            or "invalid choice" in stderr
            or "the following arguments are required" in stderr
        )
        if not rechazado:
            return
        rechazos.append(f"{subcomando}: {stderr.strip().splitlines()[-1] if stderr.strip() else ''}")

    assert False, (
        f"{nombre}: ningún subcomando acepta el argv que compone el servidor MCP "
        f"({rechazos})"
    )
