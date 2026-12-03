"""runner — ejecución aislada de fragmentos, en serie o en paralelo.

Cada tool corre en su propio subproceso. Es deliberado y cuesta ~50 ms de
arranque, a cambio de tres propiedades que in-process no da:

  - Aislamiento de estado. Ésta **dejó de valer en v40.0** y se deja anotada en
    vez de borrada, porque era la razón principal y ya no lo es: las tools
    tenían estado a nivel de módulo —`VAULT_ROOT` cacheado, rutas derivadas en
    el import— y hoy `vault_arch --check` mide 0 vínculos congelados y 0
    importaciones crudas del nombre. Un vault por `VaultContext`, resuelto al
    usarlo: dos raíces conviven ya en el mismo proceso sin contaminarse, y hay
    un test por contexto que lo comprueba. Lo que queda de estado compartido son
    los locks locales, que es un problema de concurrencia y no de aislamiento.
  - Timeout real. `vault_errors.wrap_main` corre main() en un hilo daemon: si
    la tool se cuelga, el hilo sobrevive. Matar un subproceso sí funciona.
  - Envelope garantizado. Se conserva el contrato JSON de cada tool tal cual,
    sin reinterpretarlo.

El paralelismo se aplica DENTRO de una ola del scheduler, donde por
construcción ninguna operación comparte recurso exclusivo.

**Por qué se conserva el subproceso aunque su motivo principal caducara:** las
otras dos propiedades siguen siendo ciertas y ninguna se obtiene de otra forma.
Un timeout que no puede matar lo que vigila no es un timeout, y `wrap_main`
corre `main()` en un hilo daemon. Retirar el aislamiento sería cambiar el
comportamiento observable de la CLI —timeouts y captura de stdout— para ahorrar
~50 ms; el refactor lo hizo *posible*, que no es lo mismo que conveniente.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

from .registry import REPO_ROOT, SCRIPTS_DIR
from .resolver import OperationTarget, resolve_operation
from .scheduler import Operation, Wave

DEFAULT_TIMEOUT = 120


@dataclass
class Result:
    op_id: str
    tool: str
    ok: bool
    exit_code: int
    duration_ms: int
    payload: Optional[Dict[str, Any]] = None
    stdout: str = ""
    stderr: str = ""
    error: str = ""
    skipped: bool = False
    findings: List[Dict[str, Any]] = field(default_factory=list)
    #: Código estable del fallo de transporte (`TOOL_SALIDA_VACIA`,
    #: `TOOL_SIN_ENVELOPE`) o aviso (`non_json_output`), con la misma forma
    #: que el runner MCP.
    error_code: str = ""
    warning: str = ""

    def to_dict(self) -> Dict[str, Any]:
        out: Dict[str, Any] = {
            "id": self.op_id,
            "tool": self.tool,
            "ok": self.ok,
            "exit_code": self.exit_code,
            "duration_ms": self.duration_ms,
        }
        if self.skipped:
            out["skipped"] = True
        if self.payload is not None:
            out["result"] = self.payload
        elif self.stdout:
            out["output"] = self.stdout[:4000]
        if self.error:
            out["error"] = self.error
        if self.error_code:
            out["error_code"] = self.error_code
        if self.warning:
            out["warning"] = self.warning
            out["structured"] = False
        if self.stderr.strip():
            out["stderr"] = self.stderr[-2000:]
        if self.findings:
            out["findings"] = self.findings
        return out


def _params_de(frag: Any) -> Dict[str, Any]:
    """Los params que acepta el argparse de la tool; vacío si no se pueden leer."""
    try:
        return dict(getattr(frag, "params", None) or {})
    except (TypeError, ValueError):  # sin contrato se pasa la clave tal cual  # silencio: default
        return {}


def _flag_declarado(key: str, params: Dict[str, Any]) -> str:
    """El sufijo del flag tal como lo declara el argparse de la tool.

    T-P1-3: aquí se hacía `key.replace('_', '-')` sin mirar la tool, y los
    flags declarados con guion bajo (`--diagram_type`, `--new_path`,
    `--backup_name`, `--dry_run`…) no llegaban: argparse no normaliza. Se
    acepta la clave exacta o su variante con `-`/`_`, en ese orden.
    """
    for candidato in (key, key.replace("_", "-"), key.replace("-", "_")):
        if candidato in params:
            return candidato
    return key.replace("_", "-") if not params else key


def _pide_json(frag: Any) -> bool:
    """¿La tool contesta en prosa salvo que se le pida `--json`? (`json_flag`)."""
    # El criterio vive en el registro (`Fragment.json_flag`), que ya consulta
    # el catálogo; un fragmento de prueba sin el atributo no pide nada.
    return getattr(frag, "json_flag", False) is True


def build_argv(op: Operation, target: OperationTarget | None = None) -> List[str]:
    """Traduce args de la operación a la línea de comandos de la tool.

    Convención de argparse en este repo: todos los parámetros son largos
    (`--folder`). Los booleanos se pasan como flag sin valor; las listas se
    expanden en múltiples valores tras la misma flag.
    """
    frag = op.fragment
    target = target or (resolve_operation(frag, legacy_scripts=SCRIPTS_DIR) if frag else None)
    if target is None or target.kind in {"missing", "invalid"}:
        raise FileNotFoundError(f"operación no resoluble: {op.tool}")
    argv = [sys.executable, "-m", target.module] if target.kind == "installed" else [sys.executable, str(target.path)]

    params = _params_de(frag)
    for key, value in op.args.items():
        nombre = _flag_declarado(key, params)
        flag = f"--{nombre}"
        tipo = (params.get(nombre) or {}).get("type")
        if tipo == "boolean" and isinstance(value, str) and value.lower() in {"true", "false"}:
            value = value.lower() == "true"
        if value is True:
            argv.append(flag)
        elif value is False:
            # Un `BooleanOptionalAction` acepta `--no-<flag>`; si no, `False`
            # es la ausencia del flag.
            negado = f"no-{nombre}"
            prop = params.get(nombre) or {}
            if negado in params or prop.get("negable") or prop.get("x-negable"):
                argv.append(f"--{negado}")
        elif value is None:
            continue
        elif isinstance(value, (list, tuple)):
            prop = params.get(nombre) or {}
            if prop.get("repetible") or prop.get("x-repetible"):
                # T-P3-8: `action="append"` lleva un flag por elemento.
                argv.extend(f"{flag}={v}" for v in value)
            else:
                argv.append(flag)
                argv.extend(str(v) for v in value)
        elif isinstance(value, dict):
            argv.append(f"{flag}={json.dumps(value, ensure_ascii=False)}")
        else:
            # `--flag=valor`: un valor que empieza por `-` («-x», «-1») ya no
            # lo toma argparse por otra opción.
            argv.append(f"{flag}={value}")
    if _pide_json(frag) and "--json" not in argv:
        argv.append("--json")
    return argv


def _parse_payload(stdout: str) -> Optional[Dict[str, Any]]:
    """Las tools emiten JSON. Se tolera ruido previo tomando la última línea útil."""
    text = stdout.strip()
    if not text:
        return None
    for candidate in (text, text.splitlines()[-1]):
        try:
            data = json.loads(candidate.lstrip("﻿"))
            if isinstance(data, dict):
                return data
        except (json.JSONDecodeError, IndexError):  # silencio: default
            continue
    return None


def run_one(op: Operation, *, timeout: int = DEFAULT_TIMEOUT,
            dry_run: bool = False, cwd: Optional[Path] = None) -> Result:
    """Ejecuta una operación. Nunca lanza: los fallos vuelven como Result."""
    frag = op.fragment
    if frag is None:
        return Result(op.id, op.tool, False, 1, 0,
                      error=f"tool desconocida: '{op.tool}'")
    if frag.runtime == "node":
        return Result(op.id, op.tool, False, 1, 0,
                      error=f"'{op.tool}' es nativa del servidor MCP (Node)")
    target = resolve_operation(frag, legacy_scripts=SCRIPTS_DIR)
    if target.kind in {"missing", "invalid"}:
        return Result(op.id, op.tool, False, 1, 0,
                      error=target.detail or f"operación no resoluble: {frag.script}")

    argv = build_argv(op, target)
    if dry_run:
        return Result(op.id, op.tool, True, 0, 0, skipped=True,
                      payload={"dry_run": True, "argv": argv[1:]})

    env = dict(os.environ)
    env.setdefault("PYTHONIOENCODING", "utf-8")

    start = time.perf_counter()
    try:
        proc = subprocess.run(
            argv,
            capture_output=True,
            # T-P2-5: una tool que lee stdin no puede quedarse esperando el
            # terminal de quien lanzó el lote.
            stdin=subprocess.DEVNULL,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            cwd=str(cwd or REPO_ROOT),
            env=env,
        )
    except subprocess.TimeoutExpired:
        elapsed = int((time.perf_counter() - start) * 1000)
        return Result(op.id, op.tool, False, 124, elapsed,
                      error=f"timeout tras {timeout}s — subproceso terminado")
    except OSError as exc:
        elapsed = int((time.perf_counter() - start) * 1000)
        return Result(op.id, op.tool, False, 1, elapsed,
                      error=f"no se pudo lanzar: {exc}")

    elapsed = int((time.perf_counter() - start) * 1000)
    payload = _parse_payload(proc.stdout)
    # El exit code manda: una tool puede emitir {"ok": true} y salir 1.
    ok = proc.returncode == 0 and (payload is None or payload.get("ok") is not False)
    # T-P2-4: éxito de transporte no es éxito de operación. Sin envelope no hay
    # nada que acredite el trabajo; mismo criterio que el runner MCP.
    error_code = warning = error = ""
    if payload is None:
        if not proc.stdout.strip():
            ok, error_code = False, "TOOL_SALIDA_VACIA"
            error = "la tool terminó sin escribir nada: no hay envelope que acredite la operación"
        elif "--json" in argv:
            ok, error_code = False, "TOOL_SIN_ENVELOPE"
            error = "se pidió --json y la tool no devolvió un envelope JSON: la operación no queda acreditada"
        else:
            warning = "non_json_output"

    return Result(
        op_id=op.id,
        tool=op.tool,
        ok=ok,
        exit_code=proc.returncode,
        duration_ms=elapsed,
        payload=payload,
        stdout=proc.stdout if payload is None else "",
        stderr=proc.stderr,
        error=error,
        error_code=error_code,
        warning=warning,
    )


def run_wave(wave: Wave, *, timeout: int = DEFAULT_TIMEOUT,
             dry_run: bool = False, max_parallel: int = 4) -> List[Result]:
    """Ejecuta una ola. Sus operaciones no comparten recurso exclusivo."""
    if wave.isolated or len(wave.operations) == 1:
        return [run_one(op, timeout=timeout, dry_run=dry_run)
                for op in wave.operations]

    workers = min(max_parallel, len(wave.operations))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [
            pool.submit(run_one, op, timeout=timeout, dry_run=dry_run)
            for op in wave.operations
        ]
        return [f.result() for f in futures]
