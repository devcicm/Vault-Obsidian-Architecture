"""Los comandos de ejemplo de las skills usan valores que la tool acepta (F4/F1).

Medido el 2026-11-29: cuatro bloques ```bash``` de `agent/skills/*/SKILL.md`
mandaban valores que argparse rechaza con exit 2 —`vault_ronda --kind
norm_violation` (E-27), `vault_log_error --type runtime`,
`vault_requirement_save --priority high` y `vault_infra_save --type runtime`—
y uno (`vault_runbook_save --trigger "<texto>"`) chocaba con un enum que solo
publicaba el catálogo MCP (E-29). Un agente que sigue la skill al pie de la
letra fallaba en el primer paso. La familia ya se había repetido (E-05, S-e,
E-21): flags escritos de memoria en vez de leídos del contrato.

El contrato se lee de `mcp/nodejs/tools-catalog.json`, que `vault_fix_all`
deriva del argparse; así el test no lanza un proceso por comando.
"""

import json
import re
import shlex
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
CATALOGO = json.loads(
    (ROOT / "mcp" / "nodejs" / "tools-catalog.json").read_text(encoding="utf-8")
)["tools"]
_COMANDO = re.compile(r"(?:vault run|python3? (?:scripts/)?)\s*(vault_[a-z_]+)(?:\.py)?\s*(.*)")


def _comandos():
    """(skill, línea, tool, tokens) de cada comando dentro de un bloque de código."""
    for skill in sorted(ROOT.glob("agent/skills/*/SKILL.md")):
        en_bloque = False
        for numero, linea in enumerate(skill.read_text(encoding="utf-8").splitlines(), 1):
            if linea.strip().startswith("```"):
                en_bloque = not en_bloque
                continue
            m = _COMANDO.search(linea) if en_bloque else None
            if not m or m.group(1) not in CATALOGO:
                continue
            resto = m.group(2).split(" #")[0].replace("\\", "")
            try:
                tokens = shlex.split(resto)
            except ValueError:
                tokens = resto.split()
            yield skill.parent.name, numero, m.group(1), tokens


COMANDOS = list(_comandos())


def _propiedad(tool, flag):
    props = CATALOGO[tool]["inputSchema"]["properties"]
    clave = flag[2:].split("=")[0]
    for candidata in (clave, clave.replace("-", "_"), clave.replace("_", "-")):
        if candidata in props:
            return props[candidata]
    return None


def test_hay_comandos_que_medir():
    # Sin esto el test de abajo pasaría vacío si el recorrido dejara de verlos.
    assert len(COMANDOS) >= 60, len(COMANDOS)


@pytest.mark.parametrize(
    "skill,linea,tool,tokens", COMANDOS,
    ids=[f"{s}:{n}:{t}" for s, n, t, _ in COMANDOS],
)
def test_cada_valor_de_enum_lo_acepta_la_tool(skill, linea, tool, tokens):
    fuera = []
    for i, token in enumerate(tokens):
        if not token.startswith("--") or i + 1 >= len(tokens):
            continue
        prop = _propiedad(tool, token)
        valores = (prop or {}).get("enum")
        valor = tokens[i + 1]
        if not valores or valor.startswith("--") or "<" in valor:
            continue  # sin vocabulario cerrado, o marcador `<...>` de la skill
        if valor not in [str(v) for v in valores]:
            fuera.append(f"{token} {valor} fuera de {valores}")
    assert not fuera, f"{skill}/SKILL.md:{linea} {tool}: {fuera}"
