#!/usr/bin/env python3
"""Bench: what the tool trace (`00_System/.tool-trace.json`) costs every call.

The question it answers: how much of one tool call is the trace write, and how
does that cost grow with the trace size (`h` = entries already in the file, at
most `TRACE_MAX_ENTRIES`)? Each call reads the whole JSON array, appends its
entry, rewrites the file atomically and, until 2026-12-03, ran the secret
scanner over the **whole** rewritten text, so the cost was O(trace size).

For each `h` in `--h` it copies a base vault (`--base`, or a fresh `vault_init`)
into the scratch directory, seeds the trace with the first `h` entries of
`--semilla` (a real `.tool-trace.json`) or with synthetic entries, and measures
`--reps` calls of each tool in `--tools`:

- **in process, with spans**: the tool's `main()` under `_wrap_main_local` (the
  envelope, the voice and the trace, without the isolated worker, whose cost
  does not depend on the trace). Every span is one JSON line in `--spans`:
  `trace_id`, `span_id`, `parent_id`, `name`, `start_ns`, `dur_ms`, `attrs`.
- **end to end** (`--frio`): `python scripts/<tool>.py ...` as a fresh process,
  exactly what the MCP server does in cold mode (isolated worker included).

The spans are obtained by wrapping, in this interpreter only, the functions of
the trace path (`errors_trace._append_trace_entry`, `_leer_registro`,
`guarda_secretos`, `escritura_atomica`, and the envelope injection); the
product code is not modified. Medians are reported.

No network, scratch only: every vault lives under `--scratch` (default a new
temporary directory); the repository and the base vault are only read.

    python audits/rendimiento/banco_traza.py --h 0,250,500 --reps 5 \\
        --semilla <vault>/00_System/.tool-trace.json --json out.json --spans out.spans.jsonl
"""

from __future__ import annotations

import argparse
import contextlib
import functools
import io
import json
import os
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

REPO = Path(__file__).resolve().parents[2]
SCRIPTS = REPO / "scripts"
for _p in (str(REPO), str(SCRIPTS)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

TRACE_REL = Path("00_System") / ".tool-trace.json"


# ── spans ────────────────────────────────────────────────────────────────────

class Trazador:
    """Spans en memoria con la pila de padres de este hilo (un solo hilo aquí)."""

    def __init__(self) -> None:
        self.spans: List[Dict[str, Any]] = []
        self._pila: List[str] = []
        self.trace_id = ""

    def nueva_traza(self) -> str:
        self.trace_id = uuid.uuid4().hex
        return self.trace_id

    @contextlib.contextmanager
    def span(self, nombre: str, **attrs: Any):
        span_id = uuid.uuid4().hex[:16]
        padre = self._pila[-1] if self._pila else None
        self._pila.append(span_id)
        inicio = time.perf_counter_ns()
        try:
            yield attrs
        finally:
            fin = time.perf_counter_ns()
            self._pila.pop()
            self.spans.append({"trace_id": self.trace_id, "span_id": span_id, "parent_id": padre,
                               "name": nombre, "start_ns": inicio, "dur_ms": (fin - inicio) / 1e6,
                               "attrs": attrs})

    def envolver(self, modulo: Any, atributo: str, nombre: str,
                 attrs: Optional[Callable[..., Dict[str, Any]]] = None) -> None:
        original = getattr(modulo, atributo)

        @functools.wraps(original)
        def envuelta(*args, **kwargs):
            extra = attrs(*args, **kwargs) if attrs else {}
            with self.span(nombre, **extra):
                return original(*args, **kwargs)

        setattr(modulo, atributo, envuelta)


def _instrumentar(t: Trazador) -> None:
    import vault_errors
    from vault.kernel import errors_trace

    def bytes_texto(_path, text, *a, **k):
        return {"bytes": len(text.encode("utf-8"))}

    t.envolver(vault_errors, "_inject_tool_envelope", "envelope.inyectar")
    t.envolver(errors_trace, "_append_trace_entry", "traza.append",
               lambda nuevas, *a, **k: {"entradas_nuevas": len(nuevas)})
    t.envolver(errors_trace, "_leer_registro", "traza.leer")
    t.envolver(errors_trace, "guarda_secretos", "traza.guarda_secretos", bytes_texto)
    t.envolver(errors_trace, "escritura_atomica", "traza.escritura_atomica", bytes_texto)


# ── vaults ───────────────────────────────────────────────────────────────────

def _vault_init(destino: Path) -> None:
    from vault.ejecutor import ejecutar

    destino.mkdir(parents=True, exist_ok=True)
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        corrida = ejecutar(None, ["vault_init.py", "--no-audit"], raiz=destino, agente="bench")
    if corrida.codigo != 0:
        raise SystemExit(f"vault_init failed: {corrida.texto[-300:]}")


def _entradas_semilla(semilla: Optional[Path], h: int) -> List[Dict[str, Any]]:
    if semilla is not None:
        todas = json.loads(semilla.read_text(encoding="utf-8"))
        if len(todas) < h:
            raise SystemExit(f"--semilla has {len(todas)} entries, fewer than h={h}")
        return todas[:h]
    # Sintéticas: forma de una entrada real, ~7 KB (la media medida en un vault real).
    return [{"timestamp": f"2026-01-01T00:00:{i % 60:02d}+00:00", "tool": "vault_search",
             "args": {"query": "x" * 64}, "ok": True, "duration_ms": 12,
             "result_summary": {"texto": "palabra " * 850}} for i in range(h)]


def _preparar(base: Path, destino: Path, entradas: List[Dict[str, Any]]) -> Path:
    shutil.copytree(base, destino, ignore=shutil.ignore_patterns(".git", "node_modules"))
    traza = destino / TRACE_REL
    traza.parent.mkdir(parents=True, exist_ok=True)
    traza.write_text(json.dumps(entradas, indent=2, ensure_ascii=False), encoding="utf-8")
    return traza


# ── corridas ─────────────────────────────────────────────────────────────────

def _en_proceso(t: Trazador, tool: str, argv: List[str], h: int, rep: int) -> Dict[str, Any]:
    import importlib

    import vault_errors

    modulo = importlib.import_module(tool)
    sys.argv = [str(SCRIPTS / f"{tool}.py"), *argv]
    t.nueva_traza()

    def trabajo():
        with t.span("tool.trabajo", tool=tool):
            return modulo.main()

    trabajo.__name__ = modulo.main.__name__
    with t.span("llamada", tool=tool, h=h, rep=rep, modo="en_proceso"):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            try:
                codigo = vault_errors._wrap_main_local(trabajo, tool)
            except SystemExit as exc:
                codigo = exc.code
    return {"trace_id": t.trace_id, "codigo": codigo}


def _frio(t: Trazador, tool: str, argv: List[str], h: int, rep: int, raiz: Path) -> Dict[str, Any]:
    env = dict(os.environ, VAULT_ROOT=str(raiz), PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
    t.nueva_traza()
    with t.span("llamada", tool=tool, h=h, rep=rep, modo="frio_subproceso") as attrs:
        r = subprocess.run([sys.executable, str(SCRIPTS / f"{tool}.py"), *argv], cwd=SCRIPTS, env=env,
                           stdin=subprocess.DEVNULL, capture_output=True)
        attrs["codigo"] = r.returncode
    return {"trace_id": t.trace_id, "codigo": r.returncode}


def _mediana_por_nombre(spans: List[Dict[str, Any]], trace_ids: List[str]) -> Dict[str, float]:
    por: Dict[str, List[float]] = {}
    ids = set(trace_ids)
    for s in spans:
        if s["trace_id"] in ids:
            por.setdefault(s["name"], []).append(s["dur_ms"])
    # Un span que se repite en una llamada (p. ej. dos guardas) se suma por llamada.
    n = max(len(ids), 1)
    return {k: round(sum(v) / n, 2) if len(v) > n else round(statistics.median(v), 2)
            for k, v in sorted(por.items())}


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0], allow_abbrev=False)
    p.add_argument("--h", default="0,250,500", help="trace sizes (entries), comma separated")
    p.add_argument("--reps", type=int, default=5)
    p.add_argument("--tools", default="vault_list,vault_search:--query=arquitectura")
    p.add_argument("--base", type=Path, help="base vault to copy (default: a fresh vault_init)")
    p.add_argument("--semilla", type=Path, help="real .tool-trace.json to take the first h entries from")
    p.add_argument("--frio", action="store_true", help="also measure cold end-to-end subprocess calls")
    p.add_argument("--etiqueta", default="", help="label stored with the results (e.g. antes/despues)")
    p.add_argument("--scratch", type=Path)
    p.add_argument("--json", type=Path)
    p.add_argument("--spans", type=Path)
    args = p.parse_args()

    scratch = args.scratch or Path(tempfile.mkdtemp(prefix="banco-traza-"))
    base = args.base
    if base is None:
        base = scratch / "plantilla"
        _vault_init(base)
    tools = []
    for item in args.tools.split(","):
        nombre, _, resto = item.partition(":")
        tools.append((nombre, [a.replace("=", " ", 1).split(" ", 1) for a in resto.split(";") if a]))
    tools = [(n, [x for par in a for x in par]) for n, a in tools]

    from vault.kernel.raiz import set_vault_root

    t = Trazador()
    _instrumentar(t)
    resultados = []
    for h in [int(x) for x in args.h.split(",")]:
        entradas = _entradas_semilla(args.semilla, h)
        for tool, argv in tools:
            raiz = scratch / f"h{h}-{tool}"
            if raiz.exists():
                shutil.rmtree(raiz)
            traza = _preparar(base, raiz, entradas)
            bytes_inicio = traza.stat().st_size
            os.environ["VAULT_ROOT"] = str(raiz)
            # La raíz se resuelve al importar: sin esto todo iría al vault autodetectado.
            set_vault_root(raiz)
            _en_proceso(t, tool, argv, h, -1)  # calentamiento: imports y cachés fuera de la medida
            ids = [_en_proceso(t, tool, argv, h, rep)["trace_id"] for rep in range(args.reps)]
            if traza.stat().st_size == bytes_inicio:
                raise SystemExit(f"the calls did not write {traza}: wrong vault root")
            fila = {"h": h, "tool": tool, "argv": argv, "traza_bytes": bytes_inicio,
                    "en_proceso_ms": _mediana_por_nombre(t.spans, ids)}
            if args.frio:
                ids_frio = [_frio(t, tool, argv, h, rep, raiz)["trace_id"] for rep in range(args.reps)]
                fila["frio_ms"] = _mediana_por_nombre(t.spans, ids_frio).get("llamada")
            resultados.append(fila)
            spans_ms = fila["en_proceso_ms"]
            print(f"h={h:4} {tool:14} traza {bytes_inicio / 1e6:5.2f} MB  llamada {spans_ms.get('llamada', 0):7.1f} ms"
                  f"  traza.append {spans_ms.get('traza.append', 0):7.1f}"
                  f"  guarda {spans_ms.get('traza.guarda_secretos', 0):7.1f}"
                  f"  trabajo {spans_ms.get('tool.trabajo', 0):7.1f}"
                  + (f"  frío {fila['frio_ms']:7.1f}" if args.frio else ""), flush=True)

    import platform

    meta = {"etiqueta": args.etiqueta, "commit": subprocess.run(
        ["git", "-C", str(REPO), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip(),
        "python": platform.python_version(), "plataforma": platform.platform(),
        "reps": args.reps, "semilla": "real" if args.semilla else "sintetica",
        "base": "copia" if args.base else "vault_init", "fecha": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps({"meta": meta, "resultados": resultados}, ensure_ascii=False,
                                        indent=1) + "\n", encoding="utf-8", newline="\n")
    if args.spans:
        args.spans.parent.mkdir(parents=True, exist_ok=True)
        with args.spans.open("w", encoding="utf-8", newline="\n") as f:
            for s in t.spans:
                f.write(json.dumps({**s, "etiqueta": args.etiqueta}, ensure_ascii=False) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
