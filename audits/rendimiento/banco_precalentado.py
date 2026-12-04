"""Banco del intérprete precalentado (ESC-8): latencia vista por la llamada.

Mide, por tool, el tiempo desde que la petición llega a la reserva YA lista
hasta que el proceso termina (lo que espera el cliente MCP), y lo compara con
el arranque en frío `python <script> <args>`. Opcionalmente compara contra otra
versión de `precalentado.py` (`--worker-base`, p. ej. la de `git show HEAD:...`).

Uso:
  python audits/rendimiento/banco_precalentado.py --vault <copia> [--reps 7]
         [--worker-base <ruta>] [--json salida.json]

Nunca apuntes `--vault` a un vault real: las tools medidas solo leen, pero el
envoltorio escribe la traza de errores si algo falla.
"""

import argparse
import json
import os
import statistics
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SCRIPTS = REPO / "scripts"
WORKER = REPO / "mcp" / "python" / "precalentado.py"

CASOS = [
    ("vault_write.py", ["--help"]),
    ("vault_list.py", ["--limit", "20"]),
    ("vault_read.py", ["--path", "00_System/VAULT-PURPOSE.md"]),
    ("vault_search.py", ["--query", "arquitectura capas"]),
    ("vault_context_pack.py", ["--query", "capas"]),
]


def _entorno(vault):
    env = dict(os.environ, VAULT_ROOT=str(vault), PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
    env.pop("PYTHONPATH", None)
    return env


def frio(script, argv, env):
    a = time.perf_counter()
    r = subprocess.run([sys.executable, str(SCRIPTS / script), *argv], cwd=SCRIPTS, env=env,
                       stdin=subprocess.DEVNULL, capture_output=True)
    return (time.perf_counter() - a) * 1000, r.returncode


def caliente(worker, script, argv, env, espera):
    proc = subprocess.Popen([sys.executable, str(worker)], cwd=SCRIPTS, env=env,
                            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    # La reserva nace antes de la llamada: se le da tiempo de sobra para
    # precargar y queda bloqueada leyendo stdin.
    time.sleep(espera)
    peticion = json.dumps({"script": str(SCRIPTS / script), "argv": argv, "env": env}) + "\n"
    a = time.perf_counter()
    _, err = proc.communicate(peticion.encode("utf-8"), timeout=300)
    ms = (time.perf_counter() - a) * 1000
    if proc.returncode == 75:
        raise SystemExit(f"la reserva caducó con {script}: {err.decode('utf-8', 'replace')[-300:]}")
    return ms, proc.returncode


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--vault", required=True, type=Path)
    ap.add_argument("--reps", type=int, default=7)
    ap.add_argument("--espera", type=float, default=2.5, help="segundos que la reserva tiene para precargar")
    ap.add_argument("--worker-base", type=Path, help="otra versión de precalentado.py para comparar")
    ap.add_argument("--json", type=Path)
    a = ap.parse_args()
    env = _entorno(a.vault.resolve())
    variantes = [("frio", None), ("caliente", WORKER)]
    if a.worker_base:
        variantes.insert(1, ("caliente_base", a.worker_base.resolve()))
    filas = []
    for script, argv in CASOS:
        fila = {"tool": script[:-3], "argv": argv}
        # Intercaladas para que el ruido del equipo afecte por igual a todas.
        muestras = {n: [] for n, _ in variantes}
        codigos = {}
        for _ in range(a.reps):
            for nombre, worker in variantes:
                ms, rc = frio(script, argv, env) if worker is None else caliente(worker, script, argv, env, a.espera)
                muestras[nombre].append(ms)
                codigos.setdefault(nombre, set()).add(rc)
        for nombre, xs in muestras.items():
            fila[nombre] = {"mediana_ms": round(statistics.median(xs), 1), "min_ms": round(min(xs), 1),
                            "max_ms": round(max(xs), 1), "exit": sorted(codigos[nombre])}
        filas.append(fila)
        print(f"{fila['tool']:20} " + "  ".join(f"{n} {fila[n]['mediana_ms']:7.1f}" for n, _ in variantes), flush=True)
    salida = {"python": sys.version.split()[0], "reps": a.reps, "espera_s": a.espera,
              "pythondontwritebytecode": os.environ.get("PYTHONDONTWRITEBYTECODE"), "filas": filas}
    if a.json:
        a.json.parent.mkdir(parents=True, exist_ok=True)
        with open(a.json, "w", encoding="utf-8", newline="\n") as f:
            json.dump(salida, f, indent=2, ensure_ascii=False)
            f.write("\n")


if __name__ == "__main__":
    main()
