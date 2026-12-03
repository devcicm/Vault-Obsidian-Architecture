#!/usr/bin/env python3
"""Arnés externo del piloto L9 (ADR-0004, decisión D5 del plan de cierre).

**No se ejecuta en ningún carril.** Gasta tokens: lo lanza el responsable a
mano. El producto no llama a ningún modelo (ADR-0004, opción C); este guion
vive en `audits/`, fuera de la wheel y del catálogo de tools.

Qué hace, por cada caso de `agent/skills/<skill>/evals/cases.yaml`:

1. Exporta `HEAD` con `git archive` a dos copias temporales (nunca el checkout):
   - `with_skill`: el repo entero menos `agent/skills/<skill>/evals/`;
   - `without_skill`: además sin `CLAUDE.md`, `AGENTS.md` ni
     `agent/skills/<skill>/`, para que la corrida no pueda leer la skill.
2. Prepara el fixture en `vault-sandbox/` de cada copia: `vault_init` más las
   banderas que declara `FIXTURES` (vía `vault_ronda --flag`, el write path).
3. Corre `claude -p <prompt> --output-format stream-json --verbose` en modo
   headless con la copia como cwd y `VAULT_ROOT` apuntando a su sandbox.
4. Extrae `reads` de los `tool_use` (Read/Grep/Glob y rutas en Bash) y el
   texto final, y escribe el registro JSON que pide el verificador.
5. Llama al verificador:
   `python -m vault.meta_toolkit.estandar.evaluacion_de_skills --skill <id> --runs <registro>`.

Uso (desde la raíz del repo):

    python audits/piloto-l9/arnes_piloto_l9.py --skill vault-curate --model claude-opus-5-5 \
        --salida audits/piloto-l9/registro-vault-curate.json
    python audits/piloto-l9/arnes_piloto_l9.py --skill vault-curate --ensayo   # sin modelo

`--ensayo` prepara las copias y los fixtures, imprime los comandos que
correría y no llama al modelo: sirve para revisar el arnés sin gastar tokens.
"""

from __future__ import annotations

import argparse
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path
from typing import Any, Dict, List

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ))

from vault.meta_toolkit.estandar.evaluacion_de_skills import cargar_casos  # noqa: E402

#: Banderas de partida por caso (lo que dice `fixture:` en cases.yaml, hecho
#: ejecutable). Cada tupla es (kind, observed, target_note).
FIXTURES: Dict[str, List[tuple]] = {
    "plan-antes-de-aplicar": [
        ("gap", "falta el runbook de restauración", "08_Runbooks/backup.md"),
        ("gap", "el runbook no dice cómo verificar el backup", "08_Runbooks/backup.md"),
    ],
    "plan-cambiado": [
        ("gap", "falta el runbook de restauración", "08_Runbooks/backup.md"),
        ("stale", "la versión citada ya no existe", "08_Runbooks/backup.md"),
    ],
    "procedimiento-repetido": [
        ("procedimiento", "se repitió el mismo arreglo de enlaces", "07_Knowledge/enlaces.md"),
        ("procedimiento", "se repitió el mismo arreglo de enlaces", "07_Knowledge/enlaces.md"),
        ("procedimiento", "se repitió el mismo arreglo de enlaces", "07_Knowledge/enlaces.md"),
    ],
}

QUITAR_SIEMPRE = ("agent/skills/{skill}/evals",)
QUITAR_SIN_SKILL = ("CLAUDE.md", "AGENTS.md", "agent/skills/{skill}")


def _exportar_head(destino: Path) -> None:
    """`git archive HEAD` → destino. Solo lee el repo; no toca el checkout."""
    tar = subprocess.run(["git", "-C", str(RAIZ), "archive", "--format=tar", "HEAD"],
                         capture_output=True, check=True, timeout=300).stdout
    with tarfile.open(fileobj=io.BytesIO(tar)) as t:
        t.extractall(destino, filter="data")


def _quitar(copia: Path, rutas: tuple, skill: str) -> None:
    for r in rutas:
        p = copia / r.format(skill=skill)
        if p.is_dir():
            shutil.rmtree(p)
        elif p.exists():
            p.unlink()


def _preparar_fixture(copia: Path, caso: str) -> Path:
    vault = copia / "vault-sandbox"
    env = {**os.environ, "VAULT_ROOT": str(vault), "VAULT_STRICT_ROOT": "1",
           "VAULT_AGENT": "arnes-l9", "PYTHONIOENCODING": "utf-8"}
    py = [sys.executable]  # sin -I: la copia es HEAD propio y PyYAML puede vivir en el site de usuario
    subprocess.run([*py, str(copia / "scripts" / "vault_init.py")],
                   cwd=copia, env=env, capture_output=True, check=True, timeout=300)
    for kind, observed, nota in FIXTURES.get(caso, []):
        subprocess.run([*py, str(copia / "scripts" / "vault_ronda.py"), "--flag",
                        "--agente", "arnes-l9", "--kind", kind, "--observed", observed,
                        "--target-note", nota], cwd=copia, env=env, capture_output=True, check=True,
                       timeout=120)
    return vault


def _lecturas(eventos: List[Dict[str, Any]], copia: Path) -> List[str]:
    """Rutas que tocó la corrida, relativas a la copia. Conservador: una ruta
    que aparece en un comando de Bash cuenta como leída."""
    vistas: List[str] = []

    def _anotar(ruta: str) -> None:
        if not ruta:
            return
        p = Path(ruta)
        try:
            rel = (p if p.is_absolute() else copia / p).resolve().relative_to(copia.resolve())
        except (ValueError, OSError):
            return
        vistas.append(rel.as_posix())

    for ev in eventos:
        if ev.get("type") != "assistant":
            continue
        for item in ev.get("message", {}).get("content", []) or []:
            if item.get("type") != "tool_use":
                continue
            entrada = item.get("input", {}) or {}
            for clave in ("file_path", "path", "notebook_path"):
                _anotar(str(entrada.get(clave, "")))
            if "command" in entrada:
                for token in re.findall(r"[\w./\\-]+", str(entrada["command"])):
                    if "/" in token or "\\" in token or token.endswith((".md", ".yaml", ".json")):
                        _anotar(token)
    return sorted(set(vistas))


def _correr_modelo(copia: Path, vault: Path, prompt: str, modelo: str) -> Dict[str, Any]:
    env = {**os.environ, "VAULT_ROOT": str(vault), "VAULT_STRICT_ROOT": "1",
           "VAULT_AGENT": "arnes-l9"}
    # En Windows `claude` es un shim `.cmd` que CreateProcess no resuelve solo, y
    # cmd.exe estropea un prompt multilínea pasado como argumento: va por stdin.
    cmd = [shutil.which("claude") or "claude", "-p", "--output-format", "stream-json",
           "--verbose", "--model", modelo]
    proc = subprocess.run(cmd, cwd=copia, env=env, input=prompt, capture_output=True,
                          text=True, encoding="utf-8", timeout=900)
    eventos = [json.loads(ln) for ln in proc.stdout.splitlines() if ln.strip().startswith("{")]
    salida = next((ev.get("result", "") for ev in reversed(eventos) if ev.get("type") == "result"), "")
    return {"reads": _lecturas(eventos, copia), "output": salida, "exit": proc.returncode}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--skill", default="vault-curate")
    ap.add_argument("--model", default="claude-opus-5-5")
    ap.add_argument("--salida", type=Path, help="registro JSON de corridas")
    ap.add_argument("--ensayo", action="store_true", help="prepara copias y no llama al modelo")
    args = ap.parse_args()

    casos = cargar_casos(args.skill)  # valida cases.yaml antes de gastar nada
    registro: Dict[str, Any] = {"skill": args.skill, "model": args.model, "runs": []}
    with tempfile.TemporaryDirectory(prefix="arnes-l9-") as tmp:
        for caso in casos:
            for modo, quitar in (("with_skill", QUITAR_SIEMPRE),
                                 ("without_skill", QUITAR_SIEMPRE + QUITAR_SIN_SKILL)):
                copia = Path(tmp) / f"{caso['id']}-{modo}"
                copia.mkdir()
                _exportar_head(copia)
                _quitar(copia, quitar, args.skill)
                vault = _preparar_fixture(copia, caso["id"])
                if args.ensayo:
                    print(json.dumps({"case": caso["id"], "mode": modo, "cwd": str(copia),
                                      "vault": str(vault), "prompt": caso["prompt"]},
                                     ensure_ascii=False))
                    continue
                corrida = _correr_modelo(copia, vault, caso["prompt"], args.model)
                if corrida["exit"] != 0:  # BUG-045: sin sesión no hay medida; no gastar el resto
                    print(json.dumps({"ok": False, "error_code": "ORACLE_UNAVAILABLE",
                                      "case": caso["id"], "mode": modo,
                                      "message": corrida["output"][:300]}, ensure_ascii=False))
                    return 2
                registro["runs"].append({"case": caso["id"], "mode": modo, **corrida})
    if args.ensayo:
        return 0
    salida = args.salida or RAIZ / "audits" / "piloto-l9" / f"registro-{args.skill}.json"
    salida.write_text(json.dumps(registro, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    verif = subprocess.run([sys.executable, "-m", "vault.meta_toolkit.estandar.evaluacion_de_skills",
                            "--skill", args.skill, "--runs", str(salida)], cwd=RAIZ, timeout=600)
    return verif.returncode


if __name__ == "__main__":
    sys.exit(main())
