#!/usr/bin/env python3
"""
vault_onboard.py v3 — Onboard completo de proyecto (greenfield y brownfield) al vault.

Cubre las 15 secciones activas del vault (y declara explícitamente las 8 restantes
de `ORDERED_SECTIONS` por diseño o herramienta dueña, cubriendo automáticamente
todas las secciones registradas sin listas fijas) y construye historial desde
git log (o mtime de archivos si no hay git).

Estrategias de sección:
  01_Projects       — overview con fechas git, contributors, versiones, licencia,
                      gestor de paquetes y enlace local (vault_project --add/--link)
  02_Observability  — TODO/FIXME/HACK/BUG detectados en código fuente
  03_Decisions      — ADRs retroactivos desde commits, docs/adr/* y CHANGELOG/ARCHITECTURE
  04_Sessions       — una nota por fase temporal del proyecto (antes/después)
  05_Patterns       — patrones oficiales del catálogo (AST real con --deep-ast o heurística)
  06_Diagrams       — arquitectura Mermaid desde estructura src/ (validada AP-25)
  07_Knowledge      — conceptos desde README headers + dependencias clave
  08_Runbooks       — scripts package.json / pyproject.toml / Makefile → runbooks
  09_Infrastructure — Docker/Compose (raíz y monorepo), .env, CI, Terraform/K8s/Ansible y esquemas BD
  11_Code           — stubs por módulo detectado (priorizado por tipo, sin excluir scripts/)
  13_Flows          — CI workflows + flujos de valor AST y operaciones PAT-10 con --deep-ast
  14_Requirements   — README features/stories → reqs (siempre naciendo stub)
  15_Tests          — inventario de test files + quality gates / configuración QA detectada
  16_AI_Governance  — baseline verificable ISO/IEC 42001 (licencia, infra, dependencias)
  17_Preferences    — contexto estable deducido (lenguaje, runtime, lockfile, convenciones)

Idempotencia: si el archivo ya existe en vault → merge aditivo bajo lock (sin tocar inmutables).
Historia: git disponible → git log + tags; sin git → mtime/ctime de archivos.

Usage:
    python vault_onboard.py --project my-api --path ../my-api
    python vault_onboard.py --project my-api --path . --mode greenfield --lang python
    python vault_onboard.py --project my-api --path . --mode brownfield --deep-ast --post-check
    python vault_onboard.py --project my-api --path . --skip 02 05 --no-git
"""

import argparse
from contextlib import ExitStack
from contextvars import ContextVar
from collections.abc import MutableSequence
from functools import wraps
import json
import os
import re
import subprocess
import sys
import uuid
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

from vault_errors import emit_error, presupuesto_de_vault, wrap_main
from vault_entorno import agente_por_defecto
from vault_lib import Config, slugify_strict, utcnow
from vault_io import (
    assert_within_vault,
    atomic_write_json,
    atomic_write_text,
    escrituras_en_lote,
    file_lock,
    is_snapshot_path,
    normalize_stem,
    NotaInmutableError,  # el veto del dueno de la escritura
)
from vault_norms_catalog import compute_norm_refs
from vault_fundamentals_catalog import cia_por_defecto
from vault_raiz import leer_puntero
from vault.kernel import features_y_flujos, patrones_diseno, procesos_git, proyectos, rutas
from vault.kernel.fallos import FalloDeDominio
from vault.kernel import huella_de_plan
from vault_registry import (
    ORDERED_SECTIONS,
    assert_folder_owner,
    es_artefacto_derivado,
    secciones_activas_del_vault,
    secciones_del_vault,
    section_description,
    section_name,
    section_tool_hint,
    tipo_por_carpeta,
)

#: Secciones que un onboard NO puebla, con el motivo de cada una. Se derivan
#: restándolas de `ORDERED_SECTIONS`, para que una sección nueva del registro
#: entre sola en el recorrido en vez de quedarse fuera en silencio — que es
#: como `vault_folder_registry` se quedó en 13 de 22 durante nueve secciones.
#: Las tres primeras están dirigidas por eventos: llenarlas al arrancar sería
#: inventar bugs, auditorías y cuarentenas que no han ocurrido (AP-45).
_SECCIONES_NO_POBLADAS: Dict[str, str] = {
    "00_System": "la crea y la mantiene vault_init, no el onboard",
    "10_Migrated": "la puebla vault_migrate_docs, que corre antes que esto",
    "99_Index": "la generan los indices (vault_reindex), no se escribe a mano",
    "12_Bibliography": "se puebla con referencias externas reales",
    "18_Bugs": "se puebla cuando aparece un bug (vault_bug_save)",
    "19_Audits": "se puebla al ejecutar una auditoría (vault_tags --audit)",
    "20_Quarantine": "se puebla cuando algo entra en cuarentena",
    "21_QA": "se puebla con eventos QA: planes, métricas y reportes (vault_qa_save, vault_test_runner)",
}

# ── Language / extension maps ─────────────────────────────────────────────────

LANG_BY_EXT: Dict[str, str] = {
    ".ts": "typescript",
    ".tsx": "typescript",
    ".js": "javascript",
    ".jsx": "javascript",
    ".mjs": "javascript",
    ".cjs": "javascript",
    ".py": "python",
    ".cs": "csharp",
    ".go": "go",
    ".rs": "rust",
    ".java": "java",
    ".rb": "ruby",
    ".php": "php",
    ".cpp": "cpp",
    ".cc": "cpp",
    ".cxx": "cpp",
    ".c": "c",
    ".kt": "kotlin",
    ".swift": "swift",
    ".dart": "dart",
    ".ex": "elixir",
    ".exs": "elixir",
}

SKIP_DIRS = {
    "node_modules",
    ".git",
    "dist",
    "build",
    "out",
    "bin",
    "obj",
    "__pycache__",
    ".venv",
    "venv",
    "vendor",
    "third_party",
    ".idea",
    ".vscode",
    "coverage",
    ".nyc_output",
    "vault-backups",
}

SKIP_DIRS_TEST = {"test", "tests", "spec", "specs", "__tests__", "e2e", "fixtures"}

MODULE_TYPE_PATTERNS: List[Tuple[re.Pattern, str]] = [
    (re.compile(r"service", re.I), "service"),
    (re.compile(r"controller|handler|route", re.I), "controller"),
    (re.compile(r"repository|store|dao|gateway", re.I), "repository"),
    (re.compile(r"model|entity|schema|dto", re.I), "model"),
    (re.compile(r"middleware|interceptor|guard|filter", re.I), "middleware"),
    (re.compile(r"util|helper|common|shared", re.I), "utility"),
    (re.compile(r"config|settings|constant", re.I), "config"),
    (re.compile(r"manager|coordinator|orchestrat", re.I), "manager"),
    (re.compile(r"provider|factory|builder", re.I), "factory"),
    (re.compile(r"interface|type|protocol", re.I), "interface"),
]

MODULE_PRIORITY = [
    "service",
    "controller",
    "repository",
    "manager",
    "model",
    "middleware",
    "factory",
    "interface",
    "utility",
    "config",
]

DECISION_KEYWORDS = re.compile(
    r"\b(migrat|replace|switch\s+to|adopt|refactor|rewrite|use\s+\w+|"
    r"move\s+to|upgrade|downgrade|architecture|ADR|decision|breaking)\b",
    re.I,
)

TODO_PATTERN = re.compile(
    r"(?://|#|<!--|/\*)\s*(TODO|FIXME|BUG|HACK|XXX)\s*:?\s*(.{0,120})",
    re.I,
)

TEST_PATTERNS = [
    (re.compile(r"\.test\.", re.I), "unit"),
    (re.compile(r"\.spec\.", re.I), "unit"),
    (re.compile(r"__tests__", re.I), "unit"),
    # C-03 del estudio vault-dev-codex: la palabra va entera. Sin los límites,
    # `load` casaba con `loading.py` y `security` con cualquier módulo de
    # producción que lo llevase en el nombre.
    (re.compile(r"(?<![a-z0-9])integration(?![a-z0-9])", re.I), "integration"),
    (re.compile(r"(?<![a-z0-9])(e2e|end.to.end)(?![a-z0-9])", re.I), "e2e"),
    (re.compile(r"(?<![a-z0-9])(performance|load|stress)(?![a-z0-9])", re.I), "performance"),
    (re.compile(r"(?<![a-z0-9])(security|penetration|pentest)(?![a-z0-9])", re.I), "security"),
    (re.compile(r"(?<![a-z0-9])acceptance(?![a-z0-9])", re.I), "acceptance"),
]

_RE_FICHERO_DE_TEST = re.compile(r"\.(test|spec)\.|^test_|_test\.", re.I)


def clasificar_test(rel: str) -> Optional[str]:
    """Tipo de test de `rel` (ruta relativa), o None si no es un fichero de test.

    Solo un fichero que vive en un directorio de tests o que se llama como un
    test se clasifica: el nombre de un módulo de producción no es evidencia.
    """
    partes = rel.replace("\\", "/").split("/")
    en_dir_de_test = any(p.lower() in SKIP_DIRS_TEST for p in partes[:-1])
    if not (en_dir_de_test or _RE_FICHERO_DE_TEST.search(partes[-1])):
        return None
    for pattern, ttype in TEST_PATTERNS:
        if pattern.search(rel):
            return ttype
    return "unit"


# ── Utilities ─────────────────────────────────────────────────────────────────


#: Alias del slug canónico. No lleva implementación propia: la que tenía
#: (`[^a-z0-9]+`) borraba los acentos en vez de transliterarlos y producía
#: `caracter-sticas-principales` a partir de «Características principales».
_slug = slugify_strict


sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from vault.ciclo_de_vida.repositorio import RepositorioCicloDeVida  # noqa: E402
from vault.kernel import construir  # noqa: E402
from vault.kernel.frontmatter_escritura import Frontmatter  # noqa: E402

# El vocabulario se declara una vez y se consume, no se copia. Ver
# `vault_vocabulario.py` para el registro y su contexto dueno.
from vault_vocabulario import cubos as _cubos

_RE_VAULT_ONBOARD_1 = re.compile('name\\s*=\\s*["\\\']([^"\\\']+)')
_RE_VAULT_ONBOARD_2 = re.compile('description\\s*=\\s*["\\\']([^"\\\']+)')
_RE_VAULT_ONBOARD_3 = re.compile('version\\s*=\\s*["\\\']([^"\\\']+)')
_RE_VAULT_ONBOARD_4 = re.compile('<TargetFramework>([^<]+)')
# MULTILINE belongs to the compiled pattern: passed to `findall`/`search` it
# is the `pos` argument (8), and `^` never matched (writer U2, 2026-11-19).
_RE_VAULT_ONBOARD_5 = re.compile('^#\\s+(.+)$', re.MULTILINE)
_RE_VAULT_ONBOARD_6 = re.compile('^## (.+)$', re.MULTILINE)
_RE_VAULT_ONBOARD_7 = re.compile('^\\s{2}(\\w[\\w-]+):\\s*$', re.MULTILINE)
_RE_VAULT_ONBOARD_8 = re.compile('"?(\\d+:\\d+)"?')
_RE_VAULT_ONBOARD_9 = re.compile('^FROM\\s+(\\S+)', re.MULTILINE)
_RE_VAULT_ONBOARD_10 = re.compile('^EXPOSE\\s+(\\d+)', re.MULTILINE)
_RE_VAULT_ONBOARD_11 = re.compile('^## (.+)')
# superseded_by: vault.kernel.features_y_flujos.disparadores_y_jobs_de_workflow
#
# Los dos contaban claves de dos espacios, así que `on:` y `jobs:` salían
# mezclados en la misma lista y el patrón de disparadores solo conocía cinco
# eventos: un workflow con `workflow_run` o `workflow_call` no declaraba
# ninguno. Se conservan con su contrato intacto (no-derogación); su criterio
# vive ahora en el lector por estructura del núcleo.
_RE_VAULT_ONBOARD_12 = re.compile('^\\s{2}([\\w-]+):\\s*$', re.MULTILINE)
_RE_VAULT_ONBOARD_13 = re.compile(r"^\s+(push|pull_request|workflow_dispatch|schedule|release):", re.MULTILINE)
_RE_VAULT_ONBOARD_14 = re.compile(r"^[-*]\s+(.+)$", re.MULTILINE)
_RE_DEP_SEP = re.compile(r"[<>=!~;\[\s]")
_RE_PYPROJECT_LICENSE = re.compile(
    r'license\s*=\s*(?:\{\s*text\s*=\s*["\']([^"\']+)["\']\s*\}|["\']([^"\']+)["\'])'
)
_RE_PYPROJECT_DEPS = re.compile(r"dependencies\s*=\s*\[([^\]]*)\]", re.DOTALL)
_RE_PYPROJECT_DEP_ITEM = re.compile(r'["\']([^"\']+)["\']')


def _raiz() -> Path:
    """La raiz del vault, resuelta al usarse."""
    return _repo().raiz


def _repo(root=None) -> RepositorioCicloDeVida:
    """Resuelve el vault al usarse, no al importarse (AP-49)."""
    return RepositorioCicloDeVida(construir(root))


def _date_str(ts: float) -> str:
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime(
        "%Y-%m-%dT%H:%M:%S.000Z"
    )


def _month_key(date_str: str) -> str:
    return date_str[:7]  # YYYY-MM


#: Pasos de detección que fallaron en este onboarding. Ver `_registrar_degradacion`.
#: Códigos que `--skip` acepta: uno por cada `if "NN" not in skip` de
#: `onboard_project`. Hasta el 2026-10-05 eran texto de la ayuda y el argumento
#: tomaba cualquier cadena, así que `--skip 07_Knowledge` —el ejemplo de la
#: skill— no omitía nada sin decirlo (AP-37). Ahora argparse lo rechaza.
SECCIONES_OMITIBLES = (
    "01", "02", "03", "04", "05", "06", "07", "08", "09", "11", "13", "14",
    "15", "16", "17",
)


class _ListaContextual(MutableSequence):
    """Lista compatible con helpers existentes, aislada por contexto de ejecucion."""
    def __init__(self, nombre):
        self._variable = ContextVar(nombre, default=None)

    def _lista(self):
        valor = self._variable.get()
        if valor is None:
            valor = []
            self._variable.set(valor)
        return valor

    def __getitem__(self, indice):
        return self._lista()[indice]

    def __setitem__(self, indice, valor):
        self._lista()[indice] = valor

    def __delitem__(self, indice):
        del self._lista()[indice]

    def __len__(self):
        return len(self._lista())

    def insert(self, indice, valor):
        self._lista().insert(indice, valor)

    def iniciar(self):
        return self._variable.set([])

    def restaurar(self, token):
        self._variable.reset(token)


_DETECCION_DEGRADADA = _ListaContextual("degradacion_onboard")


def _registrar_degradacion(paso: str, exc: BaseException) -> None:
    """Anota que un paso de detección no pudo completarse, en vez de olvidarlo.

    Once sitios hacían `except Exception: pass` sobre una lectura del proyecto —el
    `docker-compose.yml`, el `.csproj`, el README, el log de git—. Seguir sin ese
    dato es correcto: un onboarding no puede abortar porque un fichero esté
    bloqueado o venga en una codificación rara. **Lo que no es correcto es que el
    vault resultante no distinga «el proyecto no tiene infraestructura» de «no
    pude leer la que tiene»**, y hasta ahora escribía lo primero en los dos casos.
    Una nota que afirma una ausencia que nunca se comprobó es peor que un hueco:
    el hueco se ve.

    Sale en `degraded[]` del envelope, junto a `skipped_no_evidence` y
    `sections_left_empty_by_design` — las tres responden a la misma pregunta, qué
    NO está en el vault y por qué (AP-37, AP-45).
    """
    _DETECCION_DEGRADADA.append({"step": paso, "error": f"{type(exc).__name__}: {exc}"})


def _run_git(project_path: Path, args: List[str], timeout: int = 10) -> Optional[str]:
    """Lee el repo del proyecto —que es de otra persona— y nunca lo escribe.

    Desde AP-68 el argv pasa por `vault.kernel.procesos_git`, y eso convierte
    la promesa de «solo lectura» en una propiedad que no depende de que
    quien llama se acuerde: aquí solo se piden verbos de lectura
    (`rev-parse`, `branch`, `log`, `reflog`, `stash list`, `tag -l`,
    `rev-list`), y un verbo mutador subiría `GitProhibido` antes de tocar el
    repo ajeno. El `-C` histórico desaparece porque el dueño recibe el repo
    como cwd.
    """
    try:
        r = procesos_git.ejecutar_git(
            project_path, args,
            capture_output=True,
            timeout=timeout,
        )
        if r.returncode != 0:
            return None
        return r.stdout.strip()
    except Exception as exc:
        _registrar_degradacion("leer_git", exc)
        return None


def _infer_module_type(filename: str) -> str:
    stem = Path(filename).stem
    for pattern, mtype in MODULE_TYPE_PATTERNS:
        if pattern.search(stem):
            return mtype
    return "module"


def _count_lines(path: Path) -> int:
    try:
        return sum(1 for _ in path.open(encoding="utf-8", errors="replace"))
    except Exception as exc:
        _registrar_degradacion("contar_commits", exc)
        return 0


# ── Git history ───────────────────────────────────────────────────────────────

SNAP_BRANCH_PATTERN = re.compile(
    r"\b(snap|snapshot|backup|archive|bk|old|fork|copy|clone|save|freeze|"
    r"preserved?|legacy|history|original|before|prior|stable)\b",
    re.I,
)


def _parse_commits(raw: str) -> List[Dict[str, Any]]:
    """Parsea `%H|%ai|%s|%an`.

    El asunto del commit es el ÚNICO campo que puede contener el separador, así
    que se acota por los dos extremos: hash y fecha por la izquierda, autor por
    la derecha, y lo de en medio es el mensaje entero venga como venga. Con un
    `split(maxsplit=3)` un commit como «fix: contain | validated responsive»
    partía por el pipe y el autor salía como `validated responsive|Carlos Ivan
    CM` — un contribuidor inventado en la lista de contribuidores del proyecto.
    """
    commits = []
    for line in raw.splitlines():
        cabeza = line.split("|", 2)
        if len(cabeza) != 3:
            continue
        hash_, fecha, resto = cabeza
        if "|" in resto:
            mensaje, autor = resto.rsplit("|", 1)
        else:
            mensaje, autor = resto, ""
        commits.append(
            {
                "hash": hash_[:8],
                "date": fecha[:10],
                "message": mensaje.strip(),
                "author": autor.strip(),
            }
        )
    return commits


def _scan_all_branches(project_path: Path) -> List[Dict[str, Any]]:
    """List all local + remote branches with their oldest commit date."""
    branches_raw = (
        _run_git(
            project_path,
            ["branch", "-a", "--format=%(refname:short)|%(objectname:short)"],
        )
        or ""
    )
    branches = []
    for line in branches_raw.splitlines():
        parts = line.strip().split("|", 1)
        if not parts[0]:
            continue
        name = parts[0].strip()
        if "HEAD" in name:
            continue
        # Get oldest commit on this branch (not reachable from others)
        oldest_raw = (
            _run_git(
                project_path,
                ["log", name, "--pretty=format:%ai|%s", "--reverse", "-n1"],
            )
            or ""
        )
        newest_raw = (
            _run_git(
                project_path,
                ["log", name, "--pretty=format:%ai", "-n1"],
            )
            or ""
        )
        count_raw = (
            _run_git(
                project_path,
                ["rev-list", "--count", name],
            )
            or "0"
        )
        oldest_date = oldest_raw.split("|")[0][:10] if oldest_raw else ""
        is_snap = bool(SNAP_BRANCH_PATTERN.search(name))
        branches.append(
            {
                "name": name,
                "oldest_date": oldest_date,
                "newest_date": newest_raw[:10],
                "commit_count": int(count_raw.strip())
                if count_raw.strip().isdigit()
                else 0,
                "is_snap_branch": is_snap,
            }
        )
    return branches


def _extract_git_history(project_path: Path, max_commits: int = 500) -> Dict[str, Any]:
    check = _run_git(project_path, ["rev-parse", "--is-inside-work-tree"])
    if check != "true":
        return {"is_git": False}

    # Current branch name
    current_branch = _run_git(project_path, ["branch", "--show-current"]) or "HEAD"

    # ── Full log across ALL branches (--all) ──────────────────────────────────
    log_raw = (
        _run_git(
            project_path,
            ["log", "--all", f"--pretty=format:%H|%ai|%s|%an", f"-n{max_commits}"],
        )
        or ""
    )
    commits_all = _parse_commits(log_raw)

    # Current branch log (for apparent age)
    log_current = (
        _run_git(
            project_path,
            ["log", f"--pretty=format:%H|%ai|%s|%an", f"-n{max_commits}"],
        )
        or ""
    )
    commits_current = _parse_commits(log_current)

    # ── Reflog (catches orphan / pre-rebase / detached HEAD history) ──────────
    reflog_raw = (
        _run_git(
            project_path,
            ["reflog", "--pretty=format:%H|%ai|%gs|%an", f"-n{min(max_commits, 300)}"],
        )
        or ""
    )
    reflog_commits = []
    known_hashes = {c["hash"] for c in commits_all}
    for line in reflog_raw.splitlines():
        parts = line.split("|", 3)
        if len(parts) == 4 and parts[0][:8] not in known_hashes:
            reflog_commits.append(
                {
                    "hash": parts[0][:8],
                    "date": parts[1][:10],
                    "message": f"[reflog] {parts[2].strip()}",
                    "author": parts[3].strip(),
                    "source": "reflog",
                }
            )

    # ── Stash list ────────────────────────────────────────────────────────────
    stash_raw = (
        _run_git(
            project_path,
            ["stash", "list", "--pretty=format:%gd|%ai|%s"],
        )
        or ""
    )
    stashes = []
    for line in stash_raw.splitlines():
        parts = line.split("|", 2)
        if len(parts) == 3:
            stashes.append(
                {"ref": parts[0], "date": parts[1][:10], "message": parts[2].strip()}
            )

    # ── All branches with dates ───────────────────────────────────────────────
    branches = _scan_all_branches(project_path)
    snap_branches = [b for b in branches if b["is_snap_branch"]]

    # ── Tags ─────────────────────────────────────────────────────────────────
    tags_raw = (
        _run_git(
            project_path,
            [
                "tag",
                "-l",
                "--sort=version:refname",
                "--format=%(refname:short)|%(creatordate:short)",
            ],
        )
        or ""
    )
    tags = []
    for line in tags_raw.splitlines():
        parts = line.split("|", 1)
        if len(parts) == 2 and parts[1].strip():
            tags.append({"name": parts[0], "date": parts[1].strip()[:10]})

    # ── True vs apparent age ──────────────────────────────────────────────────
    # Merge all known commit dates (all branches + reflog)
    all_dates = [c["date"] for c in commits_all + reflog_commits if c.get("date")]
    for b in branches:
        if b.get("oldest_date"):
            all_dates.append(b["oldest_date"])

    true_first_date = min(all_dates) if all_dates else ""
    apparent_first_date = (
        commits_current[-1]["date"] if commits_current else true_first_date
    )

    hidden_history = False
    hidden_months = 0
    if (
        true_first_date
        and apparent_first_date
        and true_first_date < apparent_first_date
    ):
        try:
            t = datetime.fromisoformat(true_first_date)
            a = datetime.fromisoformat(apparent_first_date)
            hidden_months = max(0, (a.year - t.year) * 12 + (a.month - t.month))
            hidden_history = hidden_months > 1
        except Exception as exc:
            _registrar_degradacion("fechar_historia_oculta", exc)
            pass

    # BF-02 (brownfield, 2026-11-19): what the notes assert about the project
    # (decisions, phases, contributors, last commit, total) is the history of
    # the checked-out commit. Taken from every ref, an onboarding at `main`
    # wrote ADRs from an unmerged branch signed with main's sha. The log of all
    # refs and the reflog stay for hidden history only (dates above).
    contributors = list(
        dict.fromkeys(c["author"] for c in commits_current if c.get("author"))
    )
    key_commits = [
        c for c in commits_current if DECISION_KEYWORDS.search(c.get("message", ""))
    ][:10]

    all_commits_unified = commits_all + reflog_commits
    all_commits_unified.sort(key=lambda c: c.get("date", ""), reverse=True)

    # Tope declarado, no silencioso. `git log -n500` sobre un repo de 2.000
    # commits devuelve 500 y ningún aviso: la tool informaba `total_commits:
    # 500` con `warnings: []` y detectaba UNA fase sobre cinco meses de
    # historia, porque los commits antiguos —los que separan las fases— eran
    # justo los cortados. La cifra parecía un hecho del proyecto y era un
    # parámetro de la invocación.
    ventana_truncada = len(commits_current) >= max_commits or len(commits_all) >= max_commits
    avisos: List[str] = []
    if ventana_truncada:
        avisos.append(
            f"La historia se leyó con --max-commits={max_commits} y se alcanzó el "
            f"tope: hay commits anteriores sin mirar, así que `total_commits` es "
            "el tope y no el total, y las fases detectadas cubren solo esa "
            "ventana. Repite con --max-commits mayor para la historia completa."
        )

    return {
        "is_git": True,
        "current_branch": current_branch,
        "window_truncated": ventana_truncada,
        "max_commits": max_commits,
        "warnings": avisos,
        "first_commit": {"date": true_first_date, "message": "", "author": ""},
        "last_commit": commits_current[0] if commits_current else None,
        "apparent_first_date": apparent_first_date,
        "true_first_date": true_first_date,
        "hidden_history": hidden_history,
        "hidden_months": hidden_months,
        "total_commits": len(commits_current),
        "total_commits_all_refs": len(commits_all),
        "total_commits_with_reflog": len(all_commits_unified),
        "contributors": contributors[:8],
        "tags": tags,
        "commits": commits_current,  # HEAD's history: phases describe what HEAD contains
        "commits_current": commits_current,  # current branch only
        "key_commits": key_commits,
        "branches": branches,
        "snap_branches": snap_branches,
        "stashes": stashes,
        "reflog_extra_commits": len(reflog_commits),
    }


def _extract_file_history(project_path: Path) -> Dict[str, Any]:
    relevant_exts = set(LANG_BY_EXT.keys())
    files = []
    for f in project_path.rglob("*"):
        if not f.is_file():
            continue
        if f.suffix.lower() not in relevant_exts:
            continue
        if any(p in SKIP_DIRS for p in f.parts):
            continue
        try:
            stat = f.stat()
            files.append(
                {
                    "path": str(f.relative_to(project_path)).replace("\\", "/"),
                    "ctime": stat.st_ctime,
                    "mtime": stat.st_mtime,
                    "date": _date_str(stat.st_mtime)[:10],
                }
            )
        except Exception as exc:
            _registrar_degradacion("datar_ficheros", exc)
            pass

    files.sort(key=lambda x: x["ctime"])
    return {
        "is_git": False,
        "first_file": {
            "path": files[0]["path"],
            "date": _date_str(files[0]["ctime"])[:10],
        }
        if files
        else None,
        "last_modified": {
            "path": files[-1]["path"],
            "date": _date_str(files[-1]["mtime"])[:10],
        }
        if files
        else None,
        "files": files,
        "commits": [],
        "tags": [],
        "contributors": [],
        "key_commits": [],
    }


def _detect_phases(
    history: Dict[str, Any], max_phases: int = 8
) -> List[Dict[str, Any]]:
    """Cluster git commits (or file mtimes) into phases by month."""
    if history["is_git"]:
        items = [
            {"date": c["date"], "message": c["message"], "author": c.get("author", "")}
            for c in history.get("commits", [])
        ]
    else:
        items = [
            {"date": f["date"][:10], "message": f["path"], "author": ""}
            for f in history.get("files", [])
        ]

    if not items:
        return []

    # Group by month
    by_month: Dict[str, List] = defaultdict(list)
    for item in items:
        key = item["date"][:7]
        by_month[key].append(item)

    months = sorted(by_month.keys())

    # Un tag es el proyecto declarando «aquí pasó algo». Es la mejor evidencia
    # de frontera que existe, y mejor que el calendario: el hueco de meses solo
    # detecta el abandono, así que un proyecto en desarrollo continuo salía
    # SIEMPRE como una sola fase —626 commits y seis meses comprimidos en una
    # nota de sesión, con cinco tags que marcaban los hitos siendo ignorados
    # para partir y usados solo para etiquetar—.
    meses_con_tag = {t["date"][:7] for t in history.get("tags", []) if t.get("date")}

    # Merge close months — if gap ≤ 1 month, keep as same phase
    phases = []
    current: List[str] = []
    for i, month in enumerate(months):
        if i == 0:
            current = [month]
        else:
            prev_year, prev_mon = int(months[i - 1][:4]), int(months[i - 1][5:7])
            cur_year, cur_mon = int(month[:4]), int(month[5:7])
            gap = (cur_year - prev_year) * 12 + (cur_mon - prev_mon)
            if gap <= 1 and month not in meses_con_tag:
                current.append(month)
            else:
                phases.append(current)
                current = [month]
    if current:
        phases.append(current)

    # Limit
    phases = phases[-max_phases:]

    # Build phase descriptors
    result = []
    tag_dates = {t["date"][:7]: t["name"] for t in history.get("tags", [])}

    for idx, group in enumerate(phases):
        all_items = []
        for m in group:
            all_items.extend(by_month[m])

        first_date = group[0] + "-01"
        last_date = group[-1] + "-28"

        # Find tag in this period
        tag_label = next((tag_dates[m] for m in group if m in tag_dates), None)

        if idx == 0:
            label = tag_label or "Fase inicial"
        elif tag_label:
            label = tag_label
        else:
            label = f"Fase {idx + 1}"

        # Top messages
        highlights = list(
            dict.fromkeys(i["message"] for i in all_items if i["message"])
        )[:5]

        # Most active authors
        authors = list(
            dict.fromkeys(i["author"] for i in all_items if i.get("author"))
        )[:3]

        result.append(
            {
                "label": label,
                "label_slug": _slug(label),
                "month_start": group[0],
                "month_end": group[-1],
                "first_date": first_date,
                "last_date": last_date,
                "item_count": len(all_items),
                "highlights": highlights,
                "authors": authors,
                "tag": tag_label,
                "is_first": idx == 0,
                "is_last": idx == len(phases) - 1,
            }
        )

    return result


# ── Project meta ──────────────────────────────────────────────────────────────


def _read_package_json(project_path: Path) -> Dict[str, Any]:
    pj = project_path / "package.json"
    if not pj.exists():
        return {}
    try:
        data = json.loads(pj.read_text(encoding="utf-8"))
        deps = list(data.get("dependencies", {}).keys())
        dev_deps = list(data.get("devDependencies", {}).keys())
        all_deps = deps + dev_deps
        framework = ""
        for d in all_deps:
            if d == "electron":
                framework = "Electron"
            elif d == "next":
                framework = "Next.js"
            elif d == "react":
                framework = framework or "React"
            elif d == "vue":
                framework = framework or "Vue"
            elif d == "@nestjs/core":
                framework = "NestJS"
            elif d in ("express", "fastify", "koa"):
                framework = framework or d.capitalize()
        node_ver = data.get("engines", {}).get("node", "")
        lic = data.get("license", "")
        if isinstance(lic, dict):
            lic = lic.get("type", "")
        return {
            "name": data.get("name", ""),
            "description": data.get("description", ""),
            "version": data.get("version", ""),
            "license": str(lic or "").strip(),
            "runtime": f"Node.js {node_ver}".strip(),
            "framework": framework,
            "scripts": data.get("scripts", {}),
            "key_deps": deps[:15],
            "all_deps": all_deps,
            "source": "package.json",
        }
    except Exception as exc:
        _registrar_degradacion("leer_manifiesto_de_dependencias", exc)
        return {}


def _read_pyproject(project_path: Path) -> Dict[str, Any]:
    for fname in ("pyproject.toml", "setup.cfg", "setup.py"):
        fp = project_path / fname
        if not fp.exists():
            continue
        try:
            text = fp.read_text(encoding="utf-8", errors="replace")
            if fname == "pyproject.toml":
                try:
                    import tomllib  # Python >= 3.11

                    data = tomllib.loads(text)
                    proj = data.get("project") or {}
                    lic_raw = proj.get("license", "")
                    lic = lic_raw.get("text", "") if isinstance(lic_raw, dict) else str(lic_raw or "")
                    deps_raw = list(proj.get("dependencies") or [])
                    deps = [
                        _RE_DEP_SEP.split(str(d), maxsplit=1)[0].strip()
                        for d in deps_raw
                        if str(d).strip()
                    ]
                    scripts = dict(proj.get("scripts") or {})
                    framework = ""
                    for d in deps:
                        dl = d.lower()
                        if dl in ("django", "fastapi", "flask", "starlette", "tornado"):
                            framework = dl.capitalize() if dl != "fastapi" else "FastAPI"
                            break
                    return {
                        "name": str(proj.get("name") or ""),
                        "description": str(proj.get("description") or ""),
                        "version": str(proj.get("version") or ""),
                        "license": lic.strip(),
                        "runtime": f"Python {proj.get('requires-python', '')}".strip(),
                        "framework": framework,
                        "source": fname,
                        "scripts": scripts,
                        "key_deps": deps[:15],
                        "all_deps": deps,
                    }
                except ImportError:
                    pass
            name = _RE_VAULT_ONBOARD_1.search(text)
            desc = _RE_VAULT_ONBOARD_2.search(text)
            ver = _RE_VAULT_ONBOARD_3.search(text)
            lic_m = _RE_PYPROJECT_LICENSE.search(text)
            lic_fb = (lic_m.group(1) or lic_m.group(2) or "").strip() if lic_m else ""
            deps_fb: List[str] = []
            deps_m = _RE_PYPROJECT_DEPS.search(text)
            if deps_m:
                for raw_dep in _RE_PYPROJECT_DEP_ITEM.findall(deps_m.group(1)):
                    dep_name = _RE_DEP_SEP.split(raw_dep, maxsplit=1)[0].strip()
                    if dep_name:
                        deps_fb.append(dep_name)
            return {
                "name": name.group(1) if name else "",
                "description": desc.group(1) if desc else "",
                "version": ver.group(1) if ver else "",
                "license": lic_fb,
                "runtime": "Python",
                "framework": "",
                "source": fname,
                "scripts": {},
                "key_deps": deps_fb[:15],
                "all_deps": deps_fb,
            }
        except Exception as exc:
            _registrar_degradacion("leer_manifiesto_python", exc)
            continue
    return {}


def _read_cargo_toml(project_path: Path) -> Dict[str, Any]:
    fp = project_path / "Cargo.toml"
    if not fp.exists():
        return {}
    try:
        text = fp.read_text(encoding="utf-8", errors="replace")
        name = _RE_VAULT_ONBOARD_1.search(text)
        ver = _RE_VAULT_ONBOARD_3.search(text)
        desc = _RE_VAULT_ONBOARD_2.search(text)
        lic = re.search(r'license\s*=\s*["\']([^"\']+)', text)
        return {
            "name": name.group(1) if name else "",
            "description": desc.group(1) if desc else "",
            "version": ver.group(1) if ver else "",
            "license": lic.group(1) if lic else "",
            "runtime": "Rust",
            "framework": "",
            "source": "Cargo.toml",
            "scripts": {},
            "key_deps": [],
            "all_deps": [],
        }
    except Exception as exc:
        _registrar_degradacion("leer_cargo_toml", exc)
        return {}


def _read_go_mod(project_path: Path) -> Dict[str, Any]:
    fp = project_path / "go.mod"
    if not fp.exists():
        return {}
    try:
        text = fp.read_text(encoding="utf-8", errors="replace")
        mod = re.search(r"^module\s+(\S+)", text, re.MULTILINE)
        gover = re.search(r"^go\s+(\S+)", text, re.MULTILINE)
        return {
            "name": mod.group(1).rsplit("/", 1)[-1] if mod else "",
            "description": "",
            "version": "",
            "license": "",
            "runtime": f"Go {gover.group(1)}".strip() if gover else "Go",
            "framework": "",
            "source": "go.mod",
            "scripts": {},
            "key_deps": [],
            "all_deps": [],
        }
    except Exception as exc:
        _registrar_degradacion("leer_go_mod", exc)
        return {}


def _read_pom_xml(project_path: Path) -> Dict[str, Any]:
    fp = project_path / "pom.xml"
    if not fp.exists():
        return {}
    try:
        text = fp.read_text(encoding="utf-8", errors="replace")
        art = re.search(r"<artifactId>([^<]+)</artifactId>", text)
        ver = re.search(r"<version>([^<]+)</version>", text)
        return {
            "name": art.group(1).strip() if art else "",
            "description": "",
            "version": ver.group(1).strip() if ver else "",
            "license": "",
            "runtime": "JVM / Maven",
            "framework": "Spring" if "spring-boot" in text.lower() else "",
            "source": "pom.xml",
            "scripts": {},
            "key_deps": [],
            "all_deps": [],
        }
    except Exception as exc:
        _registrar_degradacion("leer_pom_xml", exc)
        return {}


_LOCKFILES_GESTOR: Tuple[Tuple[str, str], ...] = (
    ("pnpm-lock.yaml", "pnpm"),
    ("yarn.lock", "yarn"),
    ("bun.lockb", "bun"),
    ("bun.lock", "bun"),
    ("package-lock.json", "npm"),
    ("uv.lock", "uv"),
    ("poetry.lock", "poetry"),
    ("Pipfile.lock", "pipenv"),
    ("Cargo.lock", "cargo"),
    ("go.sum", "go"),
)

_FICHEROS_CONVENCIONES: Tuple[str, ...] = (
    "AGENTS.md",
    "CLAUDE.md",
    "CONTRIBUTING.md",
    ".editorconfig",
    "ruff.toml",
    ".eslintrc.json",
    ".eslintrc.js",
    "eslint.config.js",
    ".prettierrc",
    ".prettierrc.json",
    "tsconfig.json",
)


def _read_csproj(project_path: Path) -> Dict[str, Any]:
    for csproj in list(project_path.rglob("*.csproj"))[:3]:
        try:
            text = csproj.read_text(encoding="utf-8", errors="replace")
            framework = _RE_VAULT_ONBOARD_4.search(text)
            return {
                "name": csproj.stem,
                "description": "",
                "version": "",
                "runtime": "dotnet",
                "framework": framework.group(1) if framework else "",
                "source": csproj.name,
                "scripts": {},
                "key_deps": [],
                "all_deps": [],
            }
        except Exception as exc:
            _registrar_degradacion("leer_csproj", exc)
            continue
    return {}


#: Título H1 del README leído. Se guarda para poder contrastarlo con el nombre
#: del proyecto: el README es la fuente de la descripción y de las notas de
#: conocimiento, así que si describe otra cosa, TODO lo derivado describe otra
#: cosa. Es el caso real de BuilderX, cuyo repositorio contiene en la raíz una
#: copia del README del estándar: 8 conceptos correctos sobre el proyecto
#: equivocado, que es la clase de error que nadie revisa porque parece contenido.
_README_H1 = _ListaContextual("readme_onboard")

#: H1 del README de este estándar. Un proyecto que lo lleva en su raíz tiene una
#: copia propagada, no su descripción (FLAG-010).
_TITULO_DEL_ESTANDAR = "Vault Obsidian Architecture"


def _es_readme_del_estandar(h1: str, project: str) -> bool:
    """True si el README se titula como el estándar y el proyecto no lo es."""
    estandar = normalize_stem(_TITULO_DEL_ESTANDAR)
    return normalize_stem(h1) == estandar and normalize_stem(project) != estandar


def _read_readme(project_path: Path) -> Tuple[str, List[str]]:
    """Returns (excerpt, list_of_H2_headers).

    El README se lee del proyecto escaneado y de ningún otro sitio: se resuelve
    la ruta y se comprueba que cuelga de `project_path` antes de leerla, porque
    un enlace simbólico o un `--path` relativo mal resuelto metía la descripción
    de otro proyecto en la nota de overview —y una descripción equivocada es
    peor que ninguna: nadie la revisa, porque parece contenido—.

    `utf-8-sig` en vez de `utf-8`: el BOM que Windows antepone se colaba como
    primer carácter de `description:` y viajaba al frontmatter.
    """
    project_path = project_path.resolve()
    for fname in ("README.md", "Readme.md", "readme.md"):
        fp = project_path / fname
        if not fp.exists():
            continue
        try:
            if fp.resolve().parent != project_path:
                continue  # symlink fuera del proyecto: no es su README
            text = fp.read_text(encoding="utf-8-sig", errors="replace")
            _README_H1.clear()
            h1 = _RE_VAULT_ONBOARD_5.search(text)
            if h1:
                _README_H1.append(h1.group(1).strip())
            headers = _RE_VAULT_ONBOARD_6.findall(text)
            lines = [
                l for l in text.splitlines() if l.strip() and not l.startswith("#")
            ]
            return " ".join(lines)[:500], headers
        except Exception as exc:
            _registrar_degradacion("leer_readme", exc)
            pass
    return "", []


def _detect_project_meta(
    project_path: Path, lang_hint: Optional[str]
) -> Dict[str, Any]:
    meta: Dict[str, Any] = {}
    for reader in (
        _read_package_json,
        _read_pyproject,
        _read_csproj,
        _read_cargo_toml,
        _read_go_mod,
        _read_pom_xml,
    ):
        result = reader(project_path)
        if result:
            meta.update(result)
            break

    for lockfile, gestor in _LOCKFILES_GESTOR:
        if (project_path / lockfile).is_file():
            meta["package_manager"] = gestor
            break

    meta["conventions"] = [
        f for f in _FICHEROS_CONVENCIONES if (project_path / f).is_file()
    ]
    if not meta.get("license"):
        for lic_file in ("LICENSE", "LICENSE.md", "LICENSE.txt"):
            lp = project_path / lic_file
            if lp.is_file():
                try:
                    primera = lp.read_text(encoding="utf-8", errors="replace").splitlines()[:3]
                    encabezado = " ".join(x.strip() for x in primera if x.strip())
                    if "MIT" in encabezado:
                        meta["license"] = "MIT"
                    elif "Apache" in encabezado:
                        meta["license"] = "Apache-2.0"
                    elif "GPL" in encabezado:
                        meta["license"] = "GPL"
                    elif encabezado:
                        meta["license"] = lic_file
                except OSError:
                    pass
                break

    meta["readme_excerpt"], meta["readme_headers"] = _read_readme(project_path)

    if lang_hint:
        meta["language"] = lang_hint
    elif not meta.get("language"):
        ext_counts: Dict[str, int] = {}
        for f in project_path.rglob("*"):
            if f.is_file() and not any(p in SKIP_DIRS for p in f.parts):
                lang = LANG_BY_EXT.get(f.suffix.lower())
                if lang:
                    ext_counts[lang] = ext_counts.get(lang, 0) + 1
        if ext_counts:
            meta["language"] = max(ext_counts, key=ext_counts.get)

    return meta


# ── Module scanner ────────────────────────────────────────────────────────────


#: Profundidad de partida y tope del escaneo automático de módulos (E-04).
_PROFUNDIDAD_INICIAL = 3
_PROFUNDIDAD_MAXIMA = 8

#: Contenedores de layout que no añaden un nivel de diseño: `pkg/src/pkg/x.py`
#: es un módulo a profundidad 2 para quien lee el proyecto, no a 3.
_DIRS_DE_LAYOUT = {"src", "lib", "packages", "apps"}

#: Una copia vendorizada del toolkit no es código del proyecto (E-04,
#: 2026-11-29): en `ans` sus 20 ficheros más largos ocupaban los 20 cupos.
_FIRMA_TOOLKIT = ("vault_io.py", "vault_write.py")


def _es_copia_del_toolkit(dir_path: Path) -> bool:
    return all((dir_path / nombre).is_file() for nombre in _FIRMA_TOOLKIT)


def _paquete_de(file_path: str) -> Tuple[str, ...]:
    """Los dos primeros directorios que no son de layout (`src`, `lib`...)."""
    partes = [p for p in file_path.split("/")[:-1] if p not in _DIRS_DE_LAYOUT]
    return tuple(partes[:2])


def _repartir_por_paquete(modulos: List[Dict], cupo: int) -> List[Dict]:
    """Los `cupo` primeros, por turnos entre paquetes cuando no caben todos.

    En `ans` (2026-11-29) el orden global por prioridad y tamaño dio 18 de los
    20 cupos a `ans-core`: `ans-cli` y `ans-mcp` quedaron con uno cada uno y
    el grafo no los veía. Dentro de cada paquete se conserva el orden de
    prioridad; los paquetes se recorren en el orden de su mejor módulo.
    """
    if len(modulos) <= cupo:
        return list(modulos)
    grupos: Dict[Tuple[str, ...], List[Dict]] = {}
    for m in modulos:
        grupos.setdefault(_paquete_de(m["file_path"]), []).append(m)
    colas = list(grupos.values())
    elegidos: List[Dict] = []
    turno = 0
    while len(elegidos) < cupo:
        tomado = False
        for cola in colas:
            if turno < len(cola):
                elegidos.append(cola[turno])
                tomado = True
                if len(elegidos) == cupo:
                    break
        if not tomado:
            break
        turno += 1
    return elegidos


def _scan_modules(
    project_path: Path, depth: int, language: str, max_modules: int,
    informe: Optional[Dict[str, Any]] = None,
) -> List[Dict]:
    """Módulos del proyecto, con lo que se dejó fuera dicho en `informe`.

    E-04 (2026-11-29): el escaneo paraba en `depth` y truncaba a
    `max_modules` sin decirlo; en `ans` quedaron fuera los 255 `.py` del
    código propio. Ahora lo omitido se cuenta (F12: nada se omite en silencio).

    Los ficheros de test que viven fuera de `SKIP_DIRS_TEST` no son módulos:
    se clasifican con `clasificar_test` (dueño C-03) y se declaran en
    `test_files_excluded`. Sin esto, `AdbDeviceAnalysisService.test.ts` entraba
    como `service` y desplazaba al módulo real en `MODULE_PRIORITY`.
    """
    relevant_exts = {
        ext for ext, lang in LANG_BY_EXT.items() if lang == language
    } or set(LANG_BY_EXT.keys())
    found = []
    mas_profundos: List[str] = []
    toolkit: List[str] = []
    test_files: List[str] = []
    test_dirs = 0

    def _rel(entry: Path) -> str:
        return str(entry.relative_to(project_path)).replace("\\", "/")

    def _scan(dir_path: Path, d: int) -> None:
        nonlocal test_dirs
        try:
            entries = sorted(dir_path.iterdir())
        except PermissionError:
            return
        for entry in entries:
            if entry.name.startswith("."):
                continue
            if entry.is_dir():
                nombre = entry.name.lower()
                if nombre in SKIP_DIRS_TEST:
                    test_dirs += 1
                if (nombre in SKIP_DIRS | SKIP_DIRS_TEST
                        or nombre.endswith(".egg-info")):
                    continue
                if _es_copia_del_toolkit(entry):
                    toolkit.append(_rel(entry))
                    continue
                _scan(entry, d if nombre in _DIRS_DE_LAYOUT else d + 1)
            elif entry.is_file() and entry.suffix.lower() in relevant_exts:
                rel = _rel(entry)
                if clasificar_test(rel):
                    test_files.append(rel)
                    continue
                if d > depth:
                    mas_profundos.append(rel)
                    continue
                found.append(
                    {
                        "name": entry.stem,
                        "file_path": rel,
                        "type": _infer_module_type(entry.name),
                        "size_lines": _count_lines(entry),
                        "slug": _slug(entry.stem),
                    }
                )

    _scan(project_path, 0)

    def _priority(m: Dict) -> Tuple[int, int]:
        try:
            return (MODULE_PRIORITY.index(m["type"]), -m["size_lines"])
        except ValueError:
            return (len(MODULE_PRIORITY), -m["size_lines"])

    found.sort(key=_priority)

    # Deduplicar con el criterio del vault, no con el del sistema de ficheros.
    # `BrowserManager.ts` y `browser-manager.ts` son dos ficheros distintos para
    # el disco y la MISMA nota para Obsidian —`normalize_stem` es lo que ya usa
    # el resto del estándar para decidirlo—. Sin esto el onboard escribía
    # `11_Code/x/browsermanager.md` y `browser-manager.md`: dos notas para un
    # módulo, cada una con la mitad de los enlaces entrantes.
    #
    # Se queda la de mayor prioridad, que es la primera tras el sort: el orden
    # ya expresa cuál de las dos describe mejor el módulo.
    unicos: List[Dict] = []
    vistos: set = set()
    for m in found:
        clave = normalize_stem(m["slug"])
        if clave in vistos:
            continue
        vistos.add(clave)
        unicos.append(m)

    seleccion = _repartir_por_paquete(unicos, max_modules)

    if informe is not None:
        informe.update({
            "candidates": len(unicos),
            "mapped": min(len(unicos), max_modules),
            "truncated_by_max_modules": max(0, len(unicos) - max_modules),
            "beyond_depth": len(mas_profundos),
            "beyond_depth_sample": mas_profundos[:5],
            "test_files_excluded": test_files,
            "test_files_excluded_count": len(test_files),
            "test_dirs_skipped": test_dirs,
            "toolkit_copies_skipped": toolkit,
            "depth": depth,
            "max_modules": max_modules,
            "packages": len({_paquete_de(m["file_path"]) for m in unicos}),
        })
    return seleccion


# ── Infrastructure scanner ────────────────────────────────────────────────────


def _detect_infra(project_path: Path) -> Dict[str, Any]:
    infra: Dict[str, Any] = {
        "services": [],
        "envs": [],
        "ports": [],
        "files": [],
        "base_image": "",
        "iac": [],
        "databases": [],
        "qa_tools": [],
    }
    for fname in ("docker-compose.yml", "docker-compose.yaml", "compose.yml"):
        fp = project_path / fname
        if not fp.exists():
            continue
        infra["files"].append(fname)
        try:
            text = fp.read_text(encoding="utf-8", errors="replace")
            infra["services"].extend(
                _RE_VAULT_ONBOARD_7.findall(text)
            )
            infra["ports"].extend(_RE_VAULT_ONBOARD_8.findall(text)[:10])
        except Exception as exc:
            _registrar_degradacion("leer_docker_compose", exc)
            pass
    for df in ("Dockerfile", "Dockerfile.dev", "Dockerfile.prod"):
        if (project_path / df).exists():
            infra["files"].append(df)
            try:
                text = (project_path / df).read_text(encoding="utf-8", errors="replace")
                m = _RE_VAULT_ONBOARD_9.search(text)
                if m:
                    infra["base_image"] = m.group(1)
                infra["ports"].extend(
                    _RE_VAULT_ONBOARD_10.findall(text)
                )
            except Exception as exc:
                _registrar_degradacion("leer_dockerfile", exc)
                pass
    for ef in (".env.example", ".env.local", ".env.sample", ".env.template"):
        fp = project_path / ef
        if fp.exists():
            infra["files"].append(ef)
            try:
                keys = [
                    l.split("=")[0].strip()
                    for l in fp.read_text(
                        encoding="utf-8", errors="replace"
                    ).splitlines()
                    if l.strip() and not l.startswith("#") and "=" in l
                ]
                infra["envs"].extend(keys[:20])
            except Exception as exc:
                _registrar_degradacion("leer_env_example", exc)
                pass
    for ci_dir in (
        ".github/workflows",
        ".circleci",
        "Jenkinsfile",
        ".gitlab-ci.yml",
        "azure-pipelines.yml",
        "bitbucket-pipelines.yml",
    ):
        if (project_path / ci_dir).exists():
            infra["files"].append(str(ci_dir))

    # Escaneo acotado (profundidad <= 3) de IaC, esquemas BD, monorepo Docker y QA
    _QA_INDICADORES = {
        "pytest.ini",
        "vitest.config.ts",
        "vitest.config.js",
        "jest.config.js",
        "jest.config.ts",
        "playwright.config.ts",
        "playwright.config.js",
        "cypress.config.ts",
        "sonar-project.properties",
        "codecov.yml",
        ".pre-commit-config.yaml",
    }
    for actual, dirs, archivos in os.walk(project_path):
        rel_dir = Path(actual).relative_to(project_path)
        prof = 0 if str(rel_dir) == "." else len(rel_dir.parts)
        if prof >= 3:
            dirs[:] = []
        else:
            dirs[:] = sorted(
                d for d in dirs if d.lower() not in SKIP_DIRS and not d.startswith(".git")
            )
        partes_lower = {p.lower() for p in rel_dir.parts}
        for nombre in sorted(archivos):
            rel_posix = (rel_dir / nombre).as_posix() if prof > 0 else nombre
            nl = nombre.lower()
            if nl.endswith(".tf") or nl in ("chart.yaml", "kustomization.yaml", "ansible.cfg") or (
                nl.startswith("playbook") and nl.endswith((".yml", ".yaml"))
            ) or ("k8s" in partes_lower and nl.endswith((".yml", ".yaml"))):
                if len(infra["iac"]) < 20:
                    infra["iac"].append(rel_posix)
                if rel_posix not in infra["files"] and len(infra["files"]) < 30:
                    infra["files"].append(rel_posix)
            elif nl in ("schema.prisma", "alembic.ini", "schema.sql") or nl.startswith("drizzle.config") or (
                nl.endswith(".sql") and ("migrations" in partes_lower or "db" in partes_lower or "sql" in partes_lower)
            ):
                if len(infra["databases"]) < 20:
                    infra["databases"].append(rel_posix)
                if rel_posix not in infra["files"] and len(infra["files"]) < 30:
                    infra["files"].append(rel_posix)
            elif prof > 0 and nl.startswith("dockerfile") and rel_posix not in infra["files"]:
                if len(infra["files"]) < 30:
                    infra["files"].append(rel_posix)
            elif nl in _QA_INDICADORES and rel_posix not in infra["qa_tools"]:
                infra["qa_tools"].append(rel_posix)

    if (project_path / ".githooks").is_dir():
        infra["qa_tools"].append(".githooks")
    return infra


# ── Merge helper ──────────────────────────────────────────────────────────────


def _existing_h2_sections(text: str) -> set:
    return set(re.findall(r"^## (.+)$", text, re.MULTILINE))


def _verificar_releyendo(vault_path: Path) -> None:
    """Relee del disco y valida el frontmatter con el criterio del consumidor.

    Corolario de AP-44 aplicado al generador: esta tool construye el
    frontmatter a mano, concatenando líneas. Verificar que la concatenación
    salió bien mirando las líneas que acaba de concatenar no verifica nada —el
    error estaría en los dos lados—. Lo que decide es si `yaml.safe_load` lo
    lee, que es lo que hacen Obsidian y el resto del estándar, y si trae los
    campos que `vault_audit` exige.

    Falla ruidosamente: una nota con frontmatter ilegible es peor que ninguna
    nota, porque el siguiente write path le antepone un segundo bloque.
    """
    import yaml

    texto = vault_path.read_text(encoding="utf-8")
    m = re.match(r"^---\n(.*?)\n---", texto, re.DOTALL)
    if not m:
        raise ValueError(f"{vault_path.name}: se escribió sin frontmatter delimitado")
    try:
        fm = yaml.safe_load(m.group(1))
    except (yaml.YAMLError, RecursionError) as exc:  # AP-61 - ver vault_lib.parse_frontmatter
        raise ValueError(f"{vault_path.name}: frontmatter ilegible para YAML: {exc}") from exc
    if not isinstance(fm, dict):
        raise ValueError(f"{vault_path.name}: el frontmatter no es un mapa YAML")
    faltan = [c for c in ("title", "type", "status", "tags", "updatedAt")
              if fm.get(c) is None]
    if faltan:
        raise ValueError(f"{vault_path.name}: frontmatter sin {faltan}")


class _OnboardNotaBloqueada(Exception):
    """No se obtuvo el lock de la nota durante el onboarding."""

    def __init__(self, path: Path):
        self.path = path
        super().__init__(str(path))


def _anotar_en_el_plan(vault_path: Path, new_content: str) -> None:
    """RSC-1: cada nota que el onboarding tocaría entra en la huella del plan.

    Se anota antes de decidir entre ensayo y escritura, para que los dos modos
    describan el mismo plan. El estado en disco se lee aquí: si alguien edita
    la nota entre el ensayo y la ejecución, el plan cambia.
    """
    contexto = _CONTEXTO_ONBOARD.get()
    if contexto is None:
        return
    try:
        rel = vault_path.relative_to(_raiz()).as_posix()
    except ValueError:
        rel = vault_path.as_posix()
    actual = (huella_de_plan.huella_de_bytes(vault_path.read_bytes())
              if vault_path.is_file() else None)
    contexto.setdefault("plan", []).append((rel, actual, new_content))


def _merge_stub(vault_path: Path, new_content: str, dry_run: bool) -> str:
    """
    Create the file if missing. If it exists, append only missing ## sections.
    Returns: 'created' | 'merged' | 'skipped' | 'dry_run'

    Cross-version: si la nota ya existe y le faltan campos requeridos por el
    contrato vigente (`status`, `tags` — introducidos como requeridos en v41),
    se rellenan con valores por defecto antes de la fusión. Sin esto, un vault
    de v34 o v35 no puede recibir la fusión de `vault_onboard` y la operación
    completa aborta con `frontmatter sin ['status', 'tags']`. Medido 2026-10-18
    contra el vault real de SMART POS CR (v34, 158 notas).
    """
    _anotar_en_el_plan(vault_path, new_content)
    if dry_run:
        return "dry_run"

    # La escritura atómica no protege la lectura ni el cálculo del merge.
    # Mantener el mismo lock por nota durante toda la secuencia evita que dos
    # procesos de onboarding publiquen fusiones basadas en una copia obsoleta.
    assert_within_vault(vault_path, _raiz())
    with ExitStack() as stack:
        try:
            stack.enter_context(file_lock(vault_path, timeout=30.0))
        except TimeoutError as exc:
            raise _OnboardNotaBloqueada(vault_path) from exc
        return _merge_stub_bajo_lock(vault_path, new_content)


#: Envelope keys whose notes the overview's map links: the ones nothing else
#: links in a fresh vault (README concepts and module notes).
_CLAVES_DEL_MAPA = ("knowledge", "modules")
SECCION_MAPA = "## Mapa del proyecto"


def _rutas_de(mapa: Dict[str, Any], clave: str) -> List[str]:
    valor = mapa.get(clave)
    if isinstance(valor, str):
        return [valor]
    return [v for v in (valor or []) if isinstance(v, str)]


def _mapa_del_overview(created: Dict[str, Any], unchanged: Dict[str, Any],
                       dry_run: bool) -> Optional[Tuple[str, str]]:
    """Append to the overview a section linking the concept and module notes.

    Path-form links (`[[11_Code/p/x|x]]`): stems repeat across projects. The
    merge appends only missing H2 sections, so the map is written once and a
    second onboarding leaves the overview as it was.
    """
    overview = (_rutas_de(created, "overview") or _rutas_de(unchanged, "overview") or [None])[0]
    if not overview:
        return None
    notas = sorted({r for clave in _CLAVES_DEL_MAPA
                    for r in _rutas_de(created, clave) + _rutas_de(unchanged, clave)
                    if r.endswith(".md") and Path(r).name != "index.md"})
    if not notas:
        return None
    lineas = [f"- [[{r[:-3]}|{Path(r).stem}]]" for r in notas]
    contenido = (f"# Overview\n\n{SECCION_MAPA}\n\n"
                 "Las notas de conceptos y de modulos que el onboarding escribio, "
                 "para leerlas desde aqui:\n\n" + "\n".join(lineas) + "\n")
    return overview, _merge_stub(_raiz() / overview, contenido, dry_run)


def _merge_stub_bajo_lock(vault_path: Path, new_content: str) -> str:
    """Fusiona una nota mientras el llamante mantiene el lock por archivo."""

    vault_path.parent.mkdir(parents=True, exist_ok=True)
    assert_within_vault(vault_path, _raiz())

    if not vault_path.exists():
        atomic_write_text(vault_path, new_content)
        _verificar_releyendo(vault_path)
        return "created"

    existing = vault_path.read_text(encoding="utf-8", errors="replace")
    existing_sections = _existing_h2_sections(existing)

    # Extract ## sections from new_content
    section_pattern = re.compile(r"^(## .+?)(?=^## |\Z)", re.MULTILINE | re.DOTALL)
    new_sections = section_pattern.findall(new_content)

    to_add = []
    for section in new_sections:
        header = _RE_VAULT_ONBOARD_11.match(section)
        if header and header.group(1) not in existing_sections:
            to_add.append(section.strip())

    if not to_add:
        # Cross-version: aunque no haya secciones que añadir, si el
        # frontmatter existente es legacy (sin `status`/`tags`, o con un
        # `title:` sin citar que rompe el YAML), lo curamos ahora. Sin este
        # camino, un vault v34–v40 nunca recibe la migración del contrato
        # v41 porque el skip ocurre antes de tocar la nota.
        existing_healed = _rellenar_frontmatter_legacy(existing)
        if existing_healed != existing:
            try:
                atomic_write_text(vault_path, existing_healed)
            except NotaInmutableError:
                return "omitida_por_politica"
        return "skipped"

    # Fusión cross-version: si el frontmatter existente no parsea o le faltan
    # campos requeridos por el contrato vigente, se rellena con valores por
    # defecto antes de escribir el merge. No se inventa contenido: solo se
    # añaden los campos que el escritor del merge declara como obligatorios.
    existing = _rellenar_frontmatter_legacy(existing)

    merged = existing.rstrip() + "\n\n" + "\n\n".join(to_add) + "\n"
    try:
        atomic_write_text(vault_path, merged)
    except NotaInmutableError:
        # La nota esta en una seccion declarada inmutable: **no se toca**. El
        # onboarding puebla, no reescribe el historico (medido el 2026-11-09 en
        # una revision independiente: aqui modificaba una nota de `11_Code`
        # declarada inmutable, porque el veto vivia en `vault_write` y esta
        # ruta escribe por el dueno). Se omite y se declara.
        return "omitida_por_politica"
    _verificar_releyendo(vault_path)
    return "merged"


def _rellenar_frontmatter_legacy(contenido: str) -> str:
    """Completa el frontmatter de una nota legacy con los campos que el
    contrato vigente exige y el escritor no trae.

    Cross-version (medido 2026-10-18 contra un vault real de v34): una nota
    escrita por una versión anterior puede tener (a) frontmatter válido pero
    sin `status`/`tags`/`updatedAt` — los requiere v41, no existían en v34;
    (b) frontmatter con título sin citar — `title: Overview: X` no parsea
    como YAML porque el `:` divide el mapeo. En (a) se rellena con valores
    por defecto usando el mismo `yaml_scalar` que el resto del estándar
    (AP-44: criterio del consumidor). En (b) se cita el título; si después
    de citar no parsea, se devuelve sin tocar y `_verificar_releyendo`
    fallará ruidosamente — un bloque roto necesita diagnóstico humano, no
    una reescritura silenciosa.
    """
    m = re.match(r"^(---\n)(.*?)(\n---)", contenido, re.DOTALL)
    if not m:
        return contenido
    import yaml
    bloque = m.group(2)
    rescued = False
    try:
        fm = yaml.safe_load(bloque)
    except (yaml.YAMLError, RecursionError, ValueError):
        # Intento de rescate: citar el `title:` desnudo si el error es de
        # mapeo por un `:` en su valor. Si eso parsea, seguimos con el
        # camino normal. Si no, devolvemos sin tocar.
        fm = _intentar_citar_title(bloque)
        if fm is None:
            return contenido
        rescued = True

    if not isinstance(fm, dict):
        return contenido

    cambiado = rescued
    if "status" not in fm:
        fm["status"] = "active"
        cambiado = True
    if "tags" not in fm:
        fm["tags"] = []
        cambiado = True
    if "updatedAt" not in fm:
        fm["updatedAt"] = utcnow()  # AP-13: la forma de `instante()`, no `+00:00`
        cambiado = True
    # Si la curación vino por un `title:` roto (rescate citado), también hay
    # que re-renderizar para que el bloque en disco quede con el título citado.
    if rescued:
        cambiado = True

    if not cambiado:
        return contenido

    from vault.kernel.frontmatter_parsing import yaml_scalar
    lineas = ["---"]
    for clave, valor in fm.items():
        lineas.append(f"{clave}: {yaml_scalar(valor)}")
    lineas.append("---")

    cuerpo = contenido[m.end():]
    return "\n".join(lineas) + ("\n" if cuerpo.startswith("\n") else "\n\n") + cuerpo.lstrip("\n")


def _intentar_citar_title(bloque: str):
    """Si el bloque falla por un `title:` con `:` en el valor, lo cita y
    reintenta. Devuelve el mapeo si ahora parsea, o None si no."""
    import re as _re
    import yaml
    # Captura la línea `title: ...` (puede no ser la primera del bloque).
    m = _re.search(r"^title:\s*(.+?)\s*$", bloque, _re.MULTILINE)
    if not m:
        return None
    valor = m.group(1)
    if valor.startswith(('"', "'")):
        return None  # ya estaba citado, no es este el caso
    # Escapa barras y comillas en el valor, citando el resultado.
    valor_escapado = valor.replace("\\", "\\\\").replace('"', '\\"')
    nuevo_bloque = _re.sub(
        r"^title:\s*.+?$",
        f'title: "{valor_escapado}"',
        bloque,
        count=1,
        flags=_re.MULTILINE,
    )
    try:
        return yaml.safe_load(nuevo_bloque)
    except (yaml.YAMLError, RecursionError, ValueError):
        return None


# ── Frontmatter ───────────────────────────────────────────────────────────────


#: De dónde sale lo que este onboarding escribe (hallazgo 4.5b del paper de la
#: re-auditoría). La nota lo declara en su frontmatter (`provenance`) para que
#: quien la lea más tarde sepa si es una reconstrucción y de qué. Solo el
#: **nombre** del proyecto y su commit: una ruta absoluta de la máquina del
#: dueño en una nota es el residuo que la auditoría de privacidad quitó del
#: repo, y aquí no volvería.
_CONTEXTO_ONBOARD: ContextVar[Optional[Dict[str, Any]]] = ContextVar(
    "contexto_onboard", default=None)


def _aislar_contexto(funcion):
    """Cada llamada conserva su procedencia y restaura el contexto incluso si falla."""
    @wraps(funcion)
    def ejecutar(*args, **kwargs):
        token = _CONTEXTO_ONBOARD.set({})
        listas = (_DETECCION_DEGRADADA, _README_H1, _OMITIDAS_POR_POLITICA, _SIN_EVIDENCIA)
        tokens = [(lista, lista.iniciar()) for lista in listas]
        try:
            return funcion(*args, **kwargs)
        except _OnboardNotaBloqueada as exc:
            resultado = emit_error(
                "vault_onboard", "NOTE_LOCKED",
                "No se obtuvo el lock de una nota; pueden existir cambios previos del onboarding.",
                pista="Revisar los cambios anteriores y reintentar cuando la nota esté disponible.",
            )
            resultado["partial_changes_possible"] = True
            resultado["blocked_path"] = exc.path.relative_to(_raiz()).as_posix()
            return resultado
        finally:
            for lista, estado in reversed(tokens):
                lista.restaurar(estado)
            _CONTEXTO_ONBOARD.reset(token)
    return ejecutar


def _make_frontmatter(
    title: str,
    folder: str,
    tags: List[str],
    extra: Dict[str, Any],
    content: str,
) -> str:
    now = utcnow()
    norm_refs = compute_norm_refs(folder, content, [])
    # `type:` lo exige `vault_audit._detect_missing_metadata`, y sin él las 54
    # notas de un onboard nacían en `missingType`: el estándar reprobaba lo que
    # su propia tool acababa de escribir. No se declara aquí una tabla nueva
    # —eso sería una segunda verdad— sino que se deriva del mismo mapa
    # sección→tipo que usa el write path canónico.
    tipo = extra.get("type") or tipo_por_carpeta(folder)
    # Procedencia y confianza (hallazgo 4.5b del paper de la re-auditoría): la
    # nota dice de dónde salió y cuánto se le puede creer. **Sin ruta
    # absoluta**: el proyecto se nombra, no se maquina —una ruta de la máquina
    # del dueño en una nota es la clase de residuo que la auditoría de
    # privacidad quitó del repo.
    contexto = _CONTEXTO_ONBOARD.get() or {}
    procedencia = "onboarding"
    if contexto.get("proyecto"):
        sha = contexto.get("sha") or "sin commit"
        procedencia = f"onboarding del proyecto «{contexto['proyecto']}» ({sha})"
    confianza = "alta" if _tiene_evidencia(content) else "baja"
    # E-08 (2026-11-29): quien reconstruye desde una fuente débil (mtime en
    # vez de git) declara menos confianza; nunca más que la evidencia.
    if confianza == "alta" and extra.get("confidence") in ("media", "baja"):
        confianza = extra["confidence"]
    # AP-46: el bloque lo escribe su dueño; aquí solo se declaran los campos.
    fm = (
        Frontmatter()
        .set("title", title, texto=True)
        .set("id", str(uuid.uuid4()))
        .set("type", tipo)
        .set("createdAt", now)
        .set("updatedAt", now)
        .set("tags", tags)
        .set("norm_refs", norm_refs)
        .set("status", "stub")
        .set("provenance", procedencia, texto=True)
        .set("confidence", confianza, texto=True)
        .set("cia_integrity", extra.get("cia_integrity", "medium"))
        .set("cia_availability", extra.get("cia_availability", "medium"))
        .set("cia_sensitivity", extra.get("cia_sensitivity", "internal"))
        .set("agent", extra.get("agent", "claude"))
        # ADR-0007 (P1b): la nota dice que nació de un onboard y de quién es.
        # Un ADR nace `sin-asignar`: a una decisión la responde una persona
        # (AP-64), no el `reglas.json` del vault.
        .set("origin", extra.get("origin", "onboard"), texto=True)
        .set("owner", extra.get("owner") or _owner_de_onboard(folder), texto=True)
    )
    skip = {"cia_integrity", "cia_availability", "cia_sensitivity", "agent", "type",
            "confidence", "origin", "owner"}
    # AP-56: un `str` de `extra` salía crudo —`k: v`—, así que `#x` se leía
    # como comentario y `a: b` rompía el bloque entero. Ahora es texto.
    for k, v in extra.items():
        if k not in skip:
            fm.set(k, v, texto=isinstance(v, str))
    if str(extra.get("status", "stub")) == "stub":
        # PAT-2 (brownfield BF-10, 2026-11-19): every onboarding note was born
        # `stub` without a deadline, and `vault_audit` reported 42 AP-03
        # findings on the vault the standard had just generated. The deadline
        # is graph_fix's, in the same field format it writes.
        fm.set("expand_by", _plazo_de_enriquecimiento(), texto=True)
    return fm.render()


def _owner_de_onboard(folder: str) -> str:
    """`owner` de una nota de onboard (ADR-0007): hueco en un ADR, dueño del vault en el resto."""
    from vault.kernel.registry import OWNER_SIN_ASIGNAR
    from vault_io import owner_por_defecto

    if folder.replace("\\", "/").split("/")[0] == "03_Decisions":
        return OWNER_SIN_ASIGNAR
    return owner_por_defecto()


def _plazo_de_enriquecimiento() -> str:
    """The date a stub must be enriched by: today plus the stub deadline.

    The deadline is the one graph_fix writes (`PLAZO_DE_ENRIQUECIMIENTO_DIAS`),
    and that constant is `Config.STALE_DAYS`, whose owner is `vault_lib`: it is
    read there, so the onboarding does not cross into the graph context
    (`vault_arch`). A test pins that both stay the same number.
    """
    ahora = datetime.now(timezone.utc)
    return (ahora + timedelta(days=Config.STALE_DAYS)).date().isoformat()


#: Notas que el onboard **no** toco porque viven en una seccion declarada
#: inmutable (la politica del vault). Se declaran: una omision por politica
#: es informacion, y el historico sigue intacto. Medido el 2026-11-09 en una
#: revision independiente: aqui se modificaba una nota declarada inmutable.
_OMITIDAS_POR_POLITICA = _ListaContextual("omitidas_onboard")


#: Notas que el onboard no escribió por falta de evidencia (AP-45). Se vacía al
#: principio de cada `vault_onboard()` y sale en `warnings` y `next_steps`: el
#: hueco declarado es información; el stub que lo tapa es desinformación.
_SIN_EVIDENCIA = _ListaContextual("sin_evidencia_onboard")


#: Lo que el repo tenía y el onboarding **no leyó** (H-O10). Se declara en el
#: envelope (`sources_not_read`): un informe que calla lo que no miró parece un
#: informe completo, y quien decide qué curar después no tiene por dónde
#: empezar. Cada entrada nombra el camino, la clase de fuente, los ficheros que
#: había y el motivo.
#:
#: Lo que sí se leyó no aparece: `_FUENTES_LEIDAS` recoge las rutas leídas y
#: el registro las excluye al declararse. Por eso `AGENTS.md` (P14) y
#: `docs/development`/`docs/reference` (P15) desaparecen de esta lista en
#: cuanto hay un lector que los lee.
TABLA_FUENTES_NO_LEIDAS: Tuple[Dict[str, Any], ...] = (
    {
        "path": "AGENTS.md",
        "kind": "reglas",
        "motivo": "las reglas del repo para los agentes todavía no se leen",
    },
    {
        "path": "CLAUDE.md",
        "kind": "reglas",
        "motivo": "las reglas del repo para los agentes todavía no se leen",
    },
    {
        "path": "SECURITY.md",
        "kind": "politica",
        "motivo": "la política de seguridad del repo no se traduce sola a requisitos",
    },
    {
        "path": "CHANGELOG.md",
        "kind": "historial",
        "motivo": "el historial de versiones no se convierte en notas: el ADR lo fabrica",
    },
    {
        "path": "docs/",
        "kind": "documentacion",
        "motivo": "la documentación del repo se onboardea documento a documento",
    },
    {
        "path": "bridge/",
        "kind": "codigo",
        "motivo": "el código de puente se escanea, pero no se documenta módulo a módulo",
    },
    {
        "path": "licenses/",
        "kind": "licencias",
        "motivo": "las licencias de terceros no son conocimiento del proyecto",
    },
)

#: Las fuentes que este onboarding sí leyó. Se rellena al leerlas y se usa
#: para no declarar como "no leída" lo que ya está en el vault.
_FUENTES_LEIDAS: Set[str] = set()

#: Lo que no se leyó, ya resuelto contra el repo real (solo lo que existe).
_FUENTES_NO_LEIDAS: List[Dict[str, Any]] = []


def _ficheros_de_directorio(ruta: Path, project_path: Path, tope: int = 50) -> List[str]:
    """Los ficheros de un directorio del repo, podando el ruido.

    Se cuentan los de todo tipo —en `bridge/` hay código, no prosa— y se
    saltan los directorios que no son fuente: recorrerlos para contarlos
    sería caro y su contenido no es una fuente que nadie vaya a leer.
    """
    ignorados = {
        ".git", ".hg", ".svn", "node_modules", "__pycache__", ".pytest_cache",
        ".mypy_cache", ".ruff_cache", ".venv", "venv", "dist", "build",
        "target", "out", "coverage", ".history", ".locks",
    }
    encontrados: List[str] = []
    for carpeta, dirs, ficheros in os.walk(ruta, followlinks=False):
        dirs[:] = [d for d in dirs if d not in ignorados]
        for nombre in sorted(ficheros):
            f = Path(carpeta) / nombre
            encontrados.append(Path(os.path.relpath(f, project_path)).as_posix())
            if len(encontrados) >= tope:
                return sorted(encontrados)
    return sorted(encontrados)


def _declarar_fuentes_no_leidas(project_path: Path) -> None:
    """Registra las fuentes del repo que el onboarding no leyó (H-O10).

    Solo se declara lo que existe: nombrar una fuente que el repo no tiene
    sería inventar un hueco. De un directorio se listan los ficheros que no se
    leyeron —los que P14 y P15 leen quedan fuera—.
    """
    _FUENTES_NO_LEIDAS.clear()
    for entrada in TABLA_FUENTES_NO_LEIDAS:
        ruta = project_path / entrada["path"]
        if not ruta.exists():
            continue
        if ruta.is_file():
            if entrada["path"] in _FUENTES_LEIDAS:
                continue
            ficheros = [entrada["path"]]
        else:
            ficheros = [f for f in _ficheros_de_directorio(ruta, project_path)
                        if f not in _FUENTES_LEIDAS]
            if not ficheros:
                continue
        _FUENTES_NO_LEIDAS.append({
            "path": entrada["path"],
            "kind": entrada["kind"],
            "files": ficheros[:50],
            "files_count": len(ficheros),
            "reason": entrada["motivo"],
        })


def _reindexar_busqueda(
    dry_run: bool, writes: int, created: Dict[str, Any], warnings: List[str],
) -> None:
    """Reconstruye el buscador y los índices de sección (AP-47).

    Los `index.md` de sección son navegación; `99_Index/search-index.json` es
    lo que responde a `vault_search`, y ninguna de las ~40 tools `*_save` que
    este onboard invoca lo actualiza. Medido antes de añadir esto: 67 notas en
    disco y 41 indexadas al terminar — un tercio del vault recién creado era
    invisible desde el primer minuto, y el agente que no encontrara una nota
    la habría vuelto a escribir. Es el mismo criterio que
    `sections_left_empty_by_design`: el onboard no puede dejar deuda que él
    mismo sabe cerrar.
    """
    if dry_run or writes <= 0:
        return
    try:
        from vault_reindex import vault_reindex

        resultado_reindex = vault_reindex()
        created["search_index"] = resultado_reindex
        # `indexes_updated` publica lo que de verdad se regeneró: esta
        # pasada rehace todas las secciones y el maestro, así que la lista
        # son los `index.md` que existen, no los que se tocaron uno a uno.
        creados_ahora = [
            f"{s}/index.md" for s in secciones_del_vault(_raiz())
            if s not in ("00_System", "99_Index")
            and (_raiz() / s / "index.md").exists()
        ]
        created["indexes_updated"] = creados_ahora
        if not resultado_reindex.get("ok"):
            warnings.append(
                "search-index returned ok=False; ejecuta `vault_reindex` "
                "antes de buscar en el vault (AP-47)"
            )
    except Exception as exc:  # noqa: BLE001 — no tumbar el onboard por esto
        warnings.append(
            f"search-index no reconstruido ({type(exc).__name__}: {exc}); "
            "ejecuta `vault_reindex` antes de buscar en el vault (AP-47)"
        )


def _regenerar_grafo_enriquecido(
    dry_run: bool, writes: int, created: Dict[str, Any], warnings: List[str],
) -> None:
    """Regenera el grafo enriquecido: las relaciones del repo, ya mezcladas.

    Las relaciones del repo solo son aristas cuando el grafo las mezcla con
    las notas: hasta aquí, el vault afirmaba tener el código del proyecto y no
    tenía ninguna relación entre sus módulos (P3). Por subproceso, como los
    fixes del upgrade: el grafo es de Grafo y este onboarding es de Ciclo
    de Vida.
    """
    if dry_run or writes <= 0:
        return
    import vault_subproceso

    scripts_dir = Path(__file__).resolve().parent
    try:
        corrida = vault_subproceso.ejecutar(
            [sys.executable, str(scripts_dir / "vault_graph_merge.py")],
            cwd=str(scripts_dir), capture_output=True, timeout=300,
            env=_entorno_del_hijo())
        salida = (corrida.stdout or "").strip()
        if "{" in salida:
            sobre = json.loads(salida[salida.index("{"):])
            created["graph_enriched"] = {
                "edges": sobre.get("edges") or sobre.get("total_edges") or 0,
                "ok": bool(sobre.get("ok", True)),
            }
    except (OSError, ValueError) as exc:
        warnings.append(
            f"El grafo enriquecido no se regeneró ({type(exc).__name__}: {exc}); "
            "ejecuta `vault_graph_merge` a mano (P3)."
        )


def _anotar_vocabulario(
    dry_run: bool, warnings: List[str], created: Dict[str, Any],
) -> None:
    """Anota en la bitácora el vocabulario que este onboard introduce (AP-39).

    Un onboard mete de golpe decenas de términos nuevos —el lenguaje, el
    framework, los tipos de módulo, el nombre del proyecto— y sin bitácora
    quedan como vocabulario aparecido de la nada: nadie sabe quién los metió
    ni cuándo. Es la tool que los introduce la que tiene el contexto para
    anotarlos, y este es el único momento en que lo tiene.
    """
    if dry_run:
        return
    try:
        r = _repo().anotar_vocabulario_existente()
        created["vocabulary_recorded"] = r.get("recorded", 0)
    except (ImportError, TypeError, OSError, ValueError) as exc:
        warnings.append(
            f"No se pudo anotar el vocabulario nuevo en la bitácora ({exc}): "
            "correr `vault_tags --backfill-ledger` a mano (AP-39)."
        )


def _informe_por_seccion(
    acciones_por_seccion: Dict[str, List[str]], skip: set, dry_run: bool,
) -> Dict[str, Dict[str, Any]]:
    """Qué pasó en cada sección: su estado, el motivo y las omisiones.

    Se declara después de los pasos, cuando ya se sabe qué se escribió, qué se
    omitió por política y qué secciones quedaron vacías a propósito. También
    es donde se declara lo que el repo tenía y el onboarding no leyó (H-O10):
    un informe que calla lo que no miró parece un informe completo.
    """
    informe: Dict[str, Dict[str, Any]] = {}
    for seccion in secciones_del_vault(_raiz()):
        acciones = acciones_por_seccion.get(seccion, [])
        if seccion[:2] in skip:
            estado, motivo = "skipped", "Sección omitida por selección explícita."
        elif seccion in _SECCIONES_NO_POBLADAS:
            estado, motivo = "by_design", _SECCIONES_NO_POBLADAS[seccion]
        elif any(a in ("created", "merged", "skipped", "dry_run") for a in acciones):
            estado = "planned" if dry_run else "processed"
            motivo = ("Se planificaron notas; no se escribió por dry-run." if dry_run
                      else "La estrategia procesó notas de esta sección.")
        elif "omitida_por_politica" in acciones:
            estado, motivo = "policy", "La política impidió modificar notas existentes."
        else:
            estado = "no_notes"
            motivo = ("La estrategia no produjo notas; consulte las omisiones y "
                      "los pasos degradados antes de concluir que falta evidencia.")
        omisiones_politica = [item["path"] for item in _OMITIDAS_POR_POLITICA
                              if item["path"].split("/", 1)[0] == seccion]
        informe[seccion] = {"status": estado, "reason": motivo,
                            "policy_omissions": omisiones_politica}
    return informe


def _tiene_evidencia(body: str) -> bool:
    """¿El cuerpo afirma algo, o es andamiaje anunciando lo que no hay?

    Mismo criterio exacto que aplica AP-45 en `vault_norms --audit`, importado
    en vez de reimplementado: si el generador midiera con un criterio propio y
    el audit con otro, la tool volvería a certificarse a sí misma (AP-44) y el
    vault recién creado saldría reprobado por el estándar que lo creó.
    """
    from vault_lib import extract_wikilinks
    from vault.kernel.contenido import cuerpo_sin_marcadores

    return bool(extract_wikilinks(body) or cuerpo_sin_marcadores(body))


#: Prefijo de commit convencional: `feat(scope):`, `fix:`, `chore:`… Es
#: metadato de proceso, no nombre de decisión.
_PREFIJO_CONVENCIONAL = re.compile(
    r"^\s*(?:feat|fix|chore|docs|refactor|test|perf|build|ci|style|revert)"
    r"(?:\([^)]*\))?!?\s*:\s*",
    re.IGNORECASE,
)


def _asunto_util(mensaje: str) -> str:
    """El asunto del commit si nombra algo; cadena vacía si no.

    Quita el prefijo convencional y descarta los asuntos que no distinguen un
    commit de otro (`wip`, `fix`, `update`, `cambios`). Sin esto, cinco ADRs
    salían como `adr-002-retroactivo` … `adr-006-retroactivo`: numerados,
    indistinguibles y sin decir qué se decidió — AP-07.
    """
    asunto = _PREFIJO_CONVENCIONAL.sub("", (mensaje or "").splitlines()[0] if mensaje else "")
    asunto = asunto.strip().strip(".").strip()
    vacios = {
        "wip", "fix", "fixes", "update", "updates", "cambios", "cambio", "misc",
        "minor", "cleanup", "tweaks", "stuff", "varios", "ajustes", "test",
    }
    if len(asunto) < 12 or asunto.lower() in vacios:
        return ""
    return asunto


def _errores_mermaid(diagrama: str) -> List[str]:
    """Errores de sintaxis según `vault_mermaid_reglas`, la gramática real.

    Se consulta al validador del estándar en vez de confiar en que el generador
    escribió bien —es AP-44: el generador y su comprobación serían el mismo
    criterio, ciego al mismo fallo—.

    Se entra por la hoja y no por `vault_mermaid_check` (v40.28, AP-62): aquí
    solo hace falta la gramática, no el recorrido del vault que la aplica.
    """
    try:
        from vault_mermaid_reglas import validate_mermaid
    except ImportError:
        return []
    return [
        str(e.get("message") or e)
        for e in validate_mermaid(diagrama)
        if str(e.get("severity", "error")).lower() == "error"
    ]


def _omitir_diagrama_invalido(
    project: str,
    kind: str,
    errores: List[str],
) -> None:
    """Registra un diagrama omitido por validación y devuelve el control.

    Contrato del guard de diagramas en `vault_onboard`: TODO generador de
    Mermaid en este tool debe llamar a este helper cuando `_errores_mermaid`
    reporta errores — si el diagrama no valida, NO se escribe la nota, y el
    motivo queda en `_SIN_EVIDENCIA` para que el envelope final lo reporte
    en `skipped_no_evidence` (AP-45: una sección llena de stubs declara que
    ya está; una vacía invita a llenarla).

    `kind` identifica el tipo de diagrama (component, entity, sequence, ...)
    para que el log distinga por dónde se omitió.

    Medido 2026-10-18: centralizar este registro evita que cada generador nuevo
    invente su propia variante de "no escribo pero no aviso" — el camino
    silencioso que llenaba el vault de diagramas que Mermaid no dibuja.
    """
    # `errores` puede llegar vacío si un cambio futuro en `_errores_mermaid`
    # deja de filtrar; defendemos el `errores[0]` para que el registro se
    # complete en vez de explotar con IndexError.
    motivo = errores[0] if errores else "el parser reportó 0 errores (fallo de instrumentación)"
    _SIN_EVIDENCIA.append(
        {
            "path": f"06_Diagrams/{kind}/{_slug(project)}-{kind}.md",
            "title": f"{project} — Diagrama de {kind}",
            "reason": f"el diagrama generado no valida contra Mermaid: {motivo}",
        }
    )


def _escalonar(body: str, lead: str, falta: str = "", fuentes: str = "") -> str:
    """Put the lead (and what is missing) between the body's H1 and the rest.

    nota-escalonada S4: a reader without context learns what the note is
    before its detail. The builders keep their H2 sections, because the merge
    of a re-onboarding matches sections by name (`_merge_stub_bajo_lock`):
    the lead lives before the first H2, so it reaches new notes only and an
    existing note is never rewritten. The lead and the pending marker are
    composed by the kernel owner (`contenido.nota_escalonada`).

    `fuentes` es la cita de donde sale la nota (P16): se compone como la
    capa `## Fuentes`, que es la que el estándar declara. Sin ella, la nota
    afirma sin decir de dónde: una afirmación sin fuente es una opinión con
    formato de afirmación.
    """
    from vault.kernel.contenido import nota_escalonada

    if not (lead or "").strip():
        return body
    cabeza = nota_escalonada("", lead, falta=falta or None).strip()
    primera, _, resto = body.partition("\n")
    if not primera.startswith("# "):
        texto = cabeza + "\n\n" + body.lstrip("\n")
    else:
        texto = primera + "\n\n" + cabeza + "\n\n" + resto.lstrip("\n")
    if fuentes and "## Fuentes" not in texto:
        texto = texto.rstrip() + "\n\n## Fuentes\n\n" + fuentes.strip()
    return texto


def _hasta_palabra(texto: str, limite: int) -> str:
    """`texto` cut to `limite` characters on a word boundary (brownfield BF-05).

    `asunto[:60]` left titles such as «...y calendario d (retroactivo)».
    """
    texto = " ".join((texto or "").split())
    if len(texto) <= limite:
        return texto
    corte = texto[:limite + 1].rsplit(" ", 1)[0]
    return (corte if corte and len(corte) <= limite else texto[:limite]).rstrip(" ,;:-")


def _primera_frase(texto: str, limite: int = 200) -> str:
    """The first sentence of `texto`, cut on a word boundary, ending in a period."""
    frase = re.split(r"(?<=[.!?])\s", " ".join((texto or "").split()), maxsplit=1)[0]
    frase = _hasta_palabra(frase, limite).rstrip(".!?")
    return f"{frase}." if frase else ""


def _write(
    folder: str,
    filename: str,
    title: str,
    tags: List[str],
    extra: Dict[str, Any],
    body: str,
    dry_run: bool,
    lead: str = "",
    falta: str = "",
    fuentes: str = "",
) -> Tuple[str, str]:
    """Write one onboarding note: evidence first, then the layered body.

    `lead` is the note's executive summary, composed from the evidence the
    builder holds; `falta` names what the onboarding does not know and is
    rendered as a pending marker. Neither decides AP-45: the evidence gate and
    the declared confidence judge the builder's `body`, so a lead never turns
    a note without evidence into one that gets written.

    `fuentes` is the citation of where the note comes from (P16): it becomes
    the `## Fuentes` layer, the one the standard declares.
    """
    path = _raiz() / folder / filename
    rel = str(path.relative_to(_raiz())).replace("\\", "/")

    # G-5/C-6 (2026-12-12): el guard de ownership vive en el punto de
    # escritura genérico del onboarding. Si otro tool declara exclusividad
    # sobre una subcarpeta que el onboarding puebla, se declara aquí.
    assert_folder_owner("vault_onboard", folder)

    # AP-45: no hay nota sin algo que afirmar. Un onboard sobre un proyecto real
    # emitía 8 conceptos cuyo cuerpo entero era `_Pendiente. Leer la sección del
    # README._`; para el conteo eran cobertura y para quien las abría eran nada.
    # No escribirlas no pierde información: la pierde escribirlas, porque una
    # sección vacía invita a llenarla y una llena de stubs declara que ya está.
    if not _tiene_evidencia(body):
        _SIN_EVIDENCIA.append({"path": rel, "title": title,
                               "reason": "el contenido no contiene evidencia suficiente"})
        return rel, "skipped_no_evidence"

    content = body
    fm = _make_frontmatter(title, folder, tags, extra, content)
    full = fm + "\n\n" + _escalonar(body, lead, falta, fuentes)
    action = _merge_stub(path, full, dry_run)
    if action == "omitida_por_politica":
        _OMITIDAS_POR_POLITICA.append({
            "path": rel,
            "title": title,
            "reason": "la seccion de la nota esta declarada inmutable: no se "
                      "reescribe (el historico crece con una sucesora)",
        })
    return rel, action


def _heal_legacy_pass(dry_run: bool = False) -> Dict[str, Any]:
    """Recorre el vault y cura el frontmatter legacy de cada nota.

    Cross-version (medido 2026-10-18 contra SMART POS CR v34→v41.11):
    - Notas con `title:` con `:` sin citar (YAML inválido).
    - Notas sin `status`/`tags`/`updatedAt` (requeridos por v41).
    No toca notas que ya cumplen el contrato, ni el cuerpo de la nota.

    Pensado como mantenimiento posterior a `vault_standard_upgrade --to <v>`
    o como pre-paso de `vault_audit` cuando un vault viejo entra al
    estándar y la masa de notas todavía no fue onboardeada (las que no
    pasaron por `vault_onboard` no reciben la cura del camino normal).
    """
    raiz = _raiz()
    assert_within_vault(raiz, raiz)  # identidad; no-op
    if not raiz.exists():
        emit_error("vault_onboard", "FOLDER_NOT_FOUND", f"VAULT_ROOT no existe: {raiz}")
        return {"ok": False, "raiz": str(raiz)}

    escaneadas = 0
    curadas = 0
    saltadas = 0
    problemas: List[Dict[str, str]] = []
    secciones: Dict[str, int] = {}
    inventario: List[Dict[str, str]] = []

    # El inventario se MATERIALIZA antes de curar. Medido el 2026-10-26 en la
    # CI (macOS): la pasada escaneaba 5 notas donde había 3, y la diferencia
    # eran dos ficheros que la propia pasada acababa de crear —la cascada que
    # dispara cada escritura regenera el `index.md` de la sección y escribe las
    # notas de sistema—. El `rglob` es perezoso: sigue recorriendo el árbol
    # mientras la pasada escribe, así que en un sistema de ficheros que
    # devuelve las entradas en otro orden (APFS) los ve y en otros (ext4,
    # NTFS) no. Repro local: una segunda pasada sobre el mismo vault cuenta 6
    # (3 + los 3 que la primera creo). Una pasada no puede cambiar su propio
    # inventario: lo que había al empezar es lo que se cura.
    rutas = sorted(raiz.rglob("*.md"))
    for path in rutas:
        rel = str(path.relative_to(raiz)).replace("\\", "/")
        # Rutas donde el frontmatter roto es el dato, no el defecto: la
        # instantánea la define su dueño (`vault_io.is_snapshot_path`, AP-57);
        # la cuarentena se suma aquí a propósito — no es una instantánea, es
        # contenido retenido sin destino seguro.
        if is_snapshot_path(path) or "20_Quarantine" in path.parts:
            inventario.append({"ruta": rel, "clase": "excluida",
                               "motivo": "instantanea o cuarentena"})
            continue
        # Los artefactos derivados los regenera su tool: curarlos sería pelear
        # con el generador (`vault_registry.es_artefacto_derivado`).
        if es_artefacto_derivado(rel):
            inventario.append({"ruta": rel, "clase": "excluida",
                               "motivo": "artefacto derivado: lo regenera su tool"})
            continue
        escaneadas += 1
        inventario.append({"ruta": rel, "clase": "nota",
                           "motivo": "nota del vault"})
        try:
            texto = path.read_text(encoding="utf-8", errors="replace")
        except Exception as exc:
            problemas.append({"path": str(path), "problema": f"LECTURA: {exc}"})
            continue
        curado = _rellenar_frontmatter_legacy(texto)
        if curado == texto:
            saltadas += 1
            continue
        if dry_run:
            curadas += 1
            continue
        try:
            atomic_write_text(path, curado)
        except Exception as exc:
            problemas.append({"path": str(path), "problema": f"ESCRITURA: {exc}"})
            continue
        curadas += 1
        rel = str(path.relative_to(raiz)).replace("\\", "/")
        sec = rel.split("/", 1)[0]
        secciones[sec] = secciones.get(sec, 0) + 1

    return {
        "ok": not problemas,
        "tool": "vault_onboard",
        "modo": "heal-legacy" + ("-dry-run" if dry_run else ""),
        "raiz": str(raiz),
        "escaneadas": escaneadas,
        "curadas": curadas,
        "saltadas_sin_cambios": saltadas,
        "errores": problemas,
        "curadas_por_seccion": secciones,
        # El inventario exacto de lo que se encontro: ruta relativa, clase y
        # motivo de inclusion. Sin el, un recuento que no cuadra no se puede
        # distinguir de un defecto del escaner (medido el 2026-10-26 en macOS:
        # 5 escaneadas donde habia 3, sin saber cuales eran las dos de mas).
        "inventario": inventario,
    }


# ── Section strategies ────────────────────────────────────────────────────────


def _onboard_01_projects(
    project: str,
    meta: Dict,
    history: Dict,
    phases: List[Dict],
    agent: str,
    dry_run: bool,
) -> List[Tuple[str, str]]:
    first = history.get("first_commit") or history.get("first_file")
    last = history.get("last_commit") or history.get("last_modified")
    tags = history.get("tags", [])
    contributors = history.get("contributors", [])
    is_git = history.get("is_git", False)
    history_source = "git log" if is_git else "mtime de archivos"

    runtime = meta.get("runtime", "")
    framework = meta.get("framework", "")
    runtime_str = f"{runtime} / {framework}".strip(" /") if framework else runtime
    description = (
        meta.get("description")
        or meta.get("readme_excerpt")
        or "_Pendiente de documentar._"
    )[:400]

    versions_md = (
        "\n".join(f"- `{t['name']}` — {t['date']}" for t in tags[:8])
        or "— Sin tags detectados"
    )
    contributors_md = (
        "\n".join(f"- {c}" for c in contributors) or "— Desconocidos (sin git)"
    )
    scripts_md = (
        "\n".join(
            f"- `{k}`: `{v}`" for k, v in list((meta.get("scripts") or {}).items())[:8]
        )
        or "— No detectados"
    )

    timeline_md = ""
    if phases:
        timeline_md = "\n## Línea de tiempo\n\n"
        for p in phases:
            marker = f" ({p['tag']})" if p.get("tag") else ""
            timeline_md += f"- **{p['month_start']}** — {p['label']}{marker}: {p['item_count']} commits\n"

    # Branch info
    hidden_history = history.get("hidden_history", False)
    true_first = history.get("true_first_date", "")
    apparent_first = history.get("apparent_first_date", "")
    snap_branches = history.get("snap_branches", [])
    branch_count = len(history.get("branches", []))
    stash_count = len(history.get("stashes", []))

    hidden_md = ""
    if hidden_history:
        hidden_md = f"""
## Advertencia: historia oculta detectada

| | |
|---|---|
| Antigüedad aparente | {apparent_first} |
| Antigüedad real (cross-branch) | {true_first} |
| Historia oculta | **{history.get("hidden_months", 0)} meses** |
| Ramas snap/backup | {len(snap_branches)} detectadas |

Ver ADR de arqueologia: [[adr-001-historia-oculta-branch-archaeology]]
"""

    branches_md = ""
    if branch_count > 1:
        snap_names = ", ".join(f"`{b['name']}`" for b in snap_branches[:4])
        branches_md = f"\n**Ramas totales:** {branch_count} | Snap/backup: {len(snap_branches)} ({snap_names or 'ninguna'})"

    body = f"""# {project} — Overview

> Stub generado por vault_onboard v2 — enriquecer con vault_project_overview.

## Descripción

{description}

## Stack detectado

| Campo | Valor |
|---|---|
| Runtime | {runtime_str or "—"} |
| Lenguaje | {meta.get("language") or "—"} |
| Framework | {meta.get("framework") or "—"} |
| Versión actual | {meta.get("version") or "—"} |
| Fuente | {meta.get("source") or "—"} |
| Historia desde | {history_source} |
{hidden_md}
## Historial del proyecto

| | |
|---|---|
| Primer commit/archivo (real) | {true_first or (first["date"] if first else "—")} |
| Primer commit (rama actual) | {apparent_first or "—"} |
| Último commit/archivo | {last["date"] if last else "—"} |
| Total commits (todas las ramas) | {history.get("total_commits", "—")} |
| Fases detectadas | {len(phases)} |
| Stashes pendientes | {stash_count} |
{branches_md}
{timeline_md}
## Versiones detectadas

{versions_md}

## Contribuidores

{contributors_md}

## Scripts disponibles

{scripts_md}

## Próximos pasos

- Verificar descripción y stack con el equipo
- {"Revisar historia oculta en [[adr-001-historia-oculta-branch-archaeology]]" if hidden_history else "Completar base de datos, caches, queues"}
- Revisar ADRs en [[03_Decisions/index]]
- Ver módulos en [[11_Code/index]]
"""
    descripcion = _primera_frase(meta.get("description") or meta.get("readme_excerpt") or "")
    stack = runtime_str or meta.get("language") or ""
    lead = [f"Vista general del proyecto {project}"
            + (f": {descripcion}" if descripcion else ".")]
    lead.append("Reúne lo que el repositorio declara de él: "
                + (f"su stack ({stack}), " if stack else "")
                + f"su historia según {history_source}, sus versiones, "
                "sus contribuidores y sus scripts.")
    if first and last:
        cuantos = history.get("total_commits") if is_git else None
        lead.append((f"La historia registra {cuantos} commits" if cuantos else "La historia va")
                    + f" del {first['date']} al {last['date']}.")
    lead.append("Es la nota de entrada al proyecto en este vault.")
    lead.append("Nació en el onboarding como esbozo, y la descripción y el stack están "
                "por verificar con el equipo.")
    return [
        _write(
            f"01_Projects/{project}",
            "overview.md",
            f"{project} — Overview",
            ["project", "overview", project],
            {
                "agent": agent,
                "project": project,
                # El fichero se llama `overview.md` —igual que el overview de
                # cualquier otro proyecto—, así que el resto de notas lo enlazan
                # como `[[<proyecto>-overview]]`, que es el nombre que lo
                # identifica. Obsidian resuelve por nombre de fichero y por
                # `aliases:`, nunca por `title:`: sin este alias los 8 enlaces
                # entrantes quedaban rotos para quien lee el vault y resueltos
                # para las tools, que es justo el fallo que castiga AP-44.
                "aliases": [f"{_slug(project)}-overview"],
            },
            body,
            dry_run,
            lead=" ".join(lead),
            falta="" if descripcion else (
                "qué es el proyecto: ni el manifiesto de paquetes ni el README lo describen"),
        )
    ]


def _onboard_02_observability(
    project: str, project_path: Path, modules: List[Dict], agent: str, dry_run: bool
) -> List[Tuple[str, str]]:
    issues: Dict[str, List[Dict]] = _cubos("severidad", [])
    severity_map = {
        "FIXME": "high",
        "BUG": "high",
        "HACK": "medium",
        "TODO": "low",
        "XXX": "low",
    }

    for mod in modules[:30]:
        fp = project_path / mod["file_path"]
        if not fp.exists():
            continue
        try:
            for lineno, line in enumerate(
                fp.open(encoding="utf-8", errors="replace"), 1
            ):
                m = TODO_PATTERN.search(line)
                if m:
                    keyword = m.group(1).upper()
                    sev = severity_map.get(keyword, "low")
                    issues[sev].append(
                        {
                            "file": mod["file_path"],
                            "line": lineno,
                            "keyword": keyword,
                            "text": m.group(2).strip()[:100],
                        }
                    )
        except _OnboardNotaBloqueada:
            raise
        except Exception as exc:
            emit_error("vault_onboard", "OBSERVABILITY_SCAN_ERROR", str(exc))

    total = sum(len(v) for v in issues.values())
    if total == 0:
        return []

    def _issue_md(items: List[Dict]) -> str:
        return "\n".join(
            f"- `{i['file']}:{i['line']}` — **{i['keyword']}**: {i['text']}"
            for i in items[:15]
        )

    body = f"""# {project} — Deuda técnica detectada

> Generado por vault_onboard desde análisis estático de comentarios. Verificar manualmente.

**Total:** {total} items | High: {len(issues["high"])} | Medium: {len(issues["medium"])} | Low: {len(issues["low"])}

## Alta prioridad (FIXME / BUG)

{_issue_md(issues["high"]) or "— Ninguno detectado"}

## Media prioridad (HACK)

{_issue_md(issues["medium"]) or "— Ninguno detectado"}

## Baja prioridad (TODO / XXX)

{_issue_md(issues["low"]) or "— Ninguno detectado"}

## Siguiente acción

Revisar cada item y crear issue o registrar con vault_log_error.
"""
    ficheros = len({i["file"] for items in issues.values() for i in items})
    lead = (
        f"Deuda técnica que los comentarios del código del proyecto [[{_slug(project)}-overview]] "
        f"declaran: {total} marcas TODO, FIXME, HACK, BUG o XXX en {ficheros} ficheros, "
        f"{len(issues['high'])} de ellas de prioridad alta. "
        "Sirve para decidir qué revisar antes de tocar esos ficheros. "
        "Se obtuvo en el onboarding por análisis estático de los comentarios y nadie la ha "
        "verificado a mano."
    )
    return [
        _write(
            "02_Observability/issues",
            f"{_slug(project)}-debt.md",
            f"{project} — Deuda técnica detectada",
            ["observability", "debt", project],
            {"agent": agent, "project": project, "cia_integrity": "high"},
            body,
            dry_run,
            lead=lead,
        )
    ]


def _onboard_03_decisions(
    project: str, history: Dict, project_path: Path, agent: str, dry_run: bool
) -> List[Tuple[str, str]]:
    results = []
    adr_counter = [1]

    # ── Branch archaeology — historia oculta detectada ────────────────────────
    if history.get("hidden_history"):
        apparent = history.get("apparent_first_date", "—")
        true_start = history.get("true_first_date", "—")
        hidden_months = history.get("hidden_months", 0)
        snap_branches = history.get("snap_branches", [])
        all_branches = history.get("branches", [])
        current_branch = history.get("current_branch", "HEAD")
        reflog_extra = history.get("reflog_extra_commits", 0)

        snap_md = (
            "\n".join(
                f"- `{b['name']}` — oldest: {b['oldest_date']} | commits: {b['commit_count']}"
                for b in snap_branches
            )
            or "— No detectadas (historia encontrada via reflog o commits huérfanos)"
        )

        all_branches_md = (
            "\n".join(
                f"- `{b['name']}` — {b['oldest_date']} → {b['newest_date']} ({b['commit_count']} commits)"
                for b in sorted(all_branches, key=lambda x: x.get("oldest_date", ""))[
                    :12
                ]
            )
            or "— No detectadas"
        )

        body = f"""# ADR-{adr_counter[0]:03d} — Historia oculta detectada (branch archaeology)

> Generado por vault_onboard al detectar historia anterior a la rama actual.
> Esto indica que el proyecto existia antes del estado actual de la rama `{current_branch}`.

**Status:** critical-finding

## Hallazgo

| | |
|---|---|
| Antigüedad aparente (rama {current_branch}) | desde {apparent} |
| Antigüedad real (cross-branch) | desde {true_start} |
| Historia oculta | **{hidden_months} meses** no visibles en rama actual |
| Commits extra en reflog | {reflog_extra} |

## Ramas con historia antigua detectadas

{snap_md}

## Todas las ramas del repositorio

{all_branches_md}

## Qué pudo haber pasado

- Se creó un "snap" o backup de la rama main y se trabajó en una nueva rama desde ese punto
- La rama actual fue creada a partir de una exportacion / fork de la rama original
- Se hizo `git checkout --orphan` perdiendo la conexion con el historial anterior
- Los commits antiguos estan en ramas `snap-*`, `backup-*`, `archive-*` o similares

## Accion recomendada

1. Revisar cada rama snap/backup listada arriba con: `git log <rama> --oneline | head -20`
2. Si contiene historia util, documentar en 04_Sessions con las fechas reales
3. Considerar `git merge --allow-unrelated-histories <rama-antigua>` si corresponde
4. Actualizar overview del proyecto con la fecha real de inicio: {true_start}

## Para enriquecer

```bash
# Ver historial de una rama snap
git log <nombre-rama-snap> --oneline --graph | head -30

# Comparar ramas
git log {current_branch}...<nombre-rama-snap> --oneline
```
"""
        lead = (
            f"Hallazgo retroactivo sobre el proyecto {project}: su historia empieza el "
            f"{true_start} y no el {apparent}, así que {hidden_months} meses no se ven desde "
            f"la rama `{current_branch}`. "
            "Importa porque la antigüedad y el origen que se lean en la rama actual están "
            "incompletos. "
            f"Se detectó en el onboarding comparando las {len(all_branches)} ramas del "
            f"repositorio, {len(snap_branches)} de ellas de tipo snap o backup."
        )
        results.append(
            _write(
                "03_Decisions",
                f"{_slug(f'adr-{adr_counter[0]:03d}-historia-oculta-branch-archaeology')}.md",
                f"ADR-{adr_counter[0]:03d} — Historia oculta detectada (branch archaeology)",
                ["adr", "branch-archaeology", "historia-oculta", project],
                {"agent": agent, "project": project, "cia_integrity": "high"},
                body,
                dry_run,
                lead=lead,
                falta="qué ocurrió con esa historia: el repositorio solo muestra que existe",
            )
        )
        adr_counter[0] += 1

    # From key commits (decision keywords)
    for commit in history.get("key_commits", [])[:5]:
        # Un ADR se llama por lo que decidió. `adr-002-retroactivo` no nombra
        # nada: es AP-07, y en cuanto hay dos el nombre deja de distinguirlos.
        # El nombre sale del asunto del commit, que es lo único que se sabe.
        asunto = _asunto_util(commit.get("message", ""))
        if not asunto:
            _SIN_EVIDENCIA.append(
                {
                    "path": f"03_Decisions/adr-{adr_counter[0]:03d}",
                    "title": commit.get("message", "")[:60],
                    "reason": (
                        "el asunto del commit no describe una decisión "
                        "nombrable; queda en el historial, no como ADR"
                    ),
                }
            )
            continue

        title = f"ADR-{adr_counter[0]:03d} — {_hasta_palabra(asunto, 60)} (retroactivo)"
        body = f"""# {title}

**Fecha detectada:** {commit["date"]} (commit `{commit.get("hash", "?")}`)
**Autor:** {commit.get("author", "—")}

## Contexto detectado

Commit: "{commit["message"]}"
Fuente: historial git del proyecto

## Decisión

Reconstruida del asunto del commit: {asunto}

El commit registra el cambio; la decisión que lo motivó no está escrita en
ningún sitio del proyecto. Esta nota nace `stub` a propósito: afirmar
`implemented` declararía una revisión que nadie hizo.

## Consecuencias

Sin verificar. Lo que consta es el cambio, no su efecto.

## Para enriquecer

```bash
python scripts/vault_write.py --folder 03_Decisions --title "{title}"
```
"""
        lead = (
            f"Decisión retroactiva del proyecto {project}, reconstruida del commit "
            f"`{commit.get('hash', '?')}` del {commit['date']} firmado por "
            f"{commit.get('author') or 'un autor sin registrar'}: {asunto.rstrip('.')}. "
            "El commit registra el cambio, pero el porqué de la decisión no está escrito en "
            "el proyecto. "
            "Nace como esbozo en el onboarding y no afirma consecuencias que nadie ha verificado."
        )
        results.append(
            _write(
                "03_Decisions",
                f"{_slug(f'adr-{adr_counter[0]:03d}-{asunto[:48]}')}.md",
                title,
                ["adr", "retroactivo", project],
                {"agent": agent, "project": project},
                body,
                dry_run,
                lead=lead,
                falta=("el contexto y las alternativas que motivaron la decisión: "
                       "el commit solo registra el cambio"),
            )
        )
        adr_counter[0] += 1

    # From CHANGELOG.md / DECISIONS.md / ARCHITECTURE.md
    for fname in ("CHANGELOG.md", "DECISIONS.md", "ARCHITECTURE.md"):
        fp = project_path / fname
        if not fp.exists():
            continue
        try:
            text = fp.read_text(encoding="utf-8", errors="replace")
            title = f"ADR-{adr_counter[0]:03d} — {fname} (retroactivo)"
            excerpt = text[:800].replace("---", "")
            body = f"""# {title}

**Fuente:** `{fname}` encontrado en el proyecto
**Status:** stub

## Contenido detectado

```
{excerpt}
```

## Para enriquecer

Revisar el archivo y extraer ADRs individuales con vault_write.
"""
            lead = (
                f"Registro retroactivo del fichero `{fname}` que el onboarding encontró en la "
                f"raíz del proyecto {project}, con {len(text.splitlines())} líneas. "
                "Recoge su comienzo literal para que las decisiones que contiene se extraigan "
                "una a una como ADR. "
                "Nadie ha revisado todavía su contenido."
            )
            results.append(
                _write(
                    "03_Decisions",
                    f"{_slug(f'adr-{adr_counter[0]:03d}-{fname}')}.md",
                    title,
                    ["adr", "retroactivo", project],
                    {"agent": agent, "project": project},
                    body,
                    dry_run,
                    lead=lead,
                    falta="las decisiones individuales del fichero, todavía sin extraer",
                )
            )
            adr_counter[0] += 1
        except _OnboardNotaBloqueada:
            raise
        except Exception as exc:
            emit_error("vault_onboard", "DECISION_CREATE_ERROR", str(exc))

    # Inventario de ADRs preexistentes en docs/adr/ o adr/ (sin inventar decisiones)
    adrs_repo: List[str] = []
    for adr_dir in (project_path / rutas.DOCS / "adr", project_path / "adr"):
        if adr_dir.is_dir():
            for fp in sorted(adr_dir.glob("*.md"))[:20]:
                adrs_repo.append(fp.relative_to(project_path).as_posix())
    if adrs_repo:
        lista_md = "\n".join(f"- `{p}`" for p in adrs_repo)
        body = f"""# {project} — Inventario de ADRs existentes en el repositorio

> Detectados por vault_onboard en el repositorio fuente. Nace `stub` para revisar o migrar con `vault_migrate_docs`.

## ADRs encontrados ({len(adrs_repo)})

{lista_md}

## Para enriquecer

Revisar cada ADR y decidir si migrarlo a `03_Decisions/` con `vault_migrate_docs` o enlazarlo desde el proyecto.
"""
        lead = (
            f"Inventario de {len(adrs_repo)} decisiones de arquitectura (ADR) ya presentes en el "
            f"repositorio del proyecto {project}. Evita reconstruir desde commits decisiones que el "
            "equipo ya dejó documentadas. Nace como esbozo en el onboarding."
        )
        results.append(
            _write(
                "03_Decisions",
                f"{_slug(project)}-adrs-existentes.md",
                f"{project} — Inventario de ADRs existentes en el repositorio",
                ["adr", "inventory", project],
                {"agent": agent, "project": project},
                body,
                dry_run,
                lead=lead,
            )
        )

    return results


def _onboard_04_sessions(
    project: str, phases: List[Dict], history: Dict, agent: str, dry_run: bool
) -> List[Tuple[str, str]]:
    results = []
    is_git = history.get("is_git", False)

    for phase in phases:
        month = phase["month_start"]
        label = phase["label"]
        slug_label = phase["label_slug"]
        highlights_md = (
            "\n".join(f"- {h}" for h in phase["highlights"][:5]) or "— Sin datos"
        )
        authors_md = (
            ", ".join(phase["authors"]) if phase["authors"] else "— Desconocidos"
        )
        tag_md = (
            f"\nVersión: **{phase['tag']}** (tag detectado)" if phase.get("tag") else ""
        )
        source_note = "git log" if is_git else "mtime de archivos"
        item_label = "Commits" if is_git else "Archivos modificados"

        status_notes = []
        if phase["is_first"]:
            status_notes.append("Inicio del proyecto")
        if phase["is_last"]:
            status_notes.append("Estado actual del proyecto")
        if phase.get("tag"):
            status_notes.append(f"Release: {phase['tag']}")
        status_str = " | ".join(status_notes) if status_notes else "Fase intermedia"

        body = f"""# {month} — {label}

> Fase del proyecto reconstruida desde {source_note}.

**Período:** {phase["first_date"]} → {phase["last_date"]}
**{item_label}:** {phase["item_count"]} | **Contribuidores:** {authors_md}
**Estado:** {status_str}{tag_md}

## Cambios destacados

{highlights_md}

## Notas

_Enriquecer con decisiones, incidentes o hitos relevantes de este período._

## Para documentar sesiones reales

```bash
python scripts/vault_write.py --folder 04_Sessions --title "{month} sesion de trabajo"
```
"""
        # An event record: short is fine, but it links its parent note
        # (nota-escalonada S4), so the reader knows what the phase belongs to.
        autores = ", ".join(phase["authors"]) or "autores sin registrar"
        lead = (
            f"Fase del proyecto [[{_slug(project)}-overview]] entre el "
            f"{phase['first_date']} y el {phase['last_date']} ({label}): {phase['item_count']} "
            f"{item_label.lower()} de {autores}"
            + (f", con la versión {phase['tag']}" if phase.get("tag") else "") + ". "
            f"Se reconstruyó en el onboarding desde {source_note}."
        )
        results.append(
            _write(
                "04_Sessions",
                f"{month}-{slug_label}.md",
                f"{month} — {label}",
                ["session", "historial", project, month[:4]],
                {"agent": agent, "project": project, "period": month,
                 "confidence": "alta" if is_git else "media"},
                body,
                dry_run,
                lead=lead,
            )
        )

    return results


def _onboard_05_patterns(
    project: str,
    modules: List[Dict],
    agent: str,
    dry_run: bool,
    project_path: Optional[Path] = None,
    deep_ast: bool = False,
    precomputed: Optional[Dict[str, Any]] = None,
) -> List[Tuple[str, str]]:
    if deep_ast and project_path is not None:
        det = precomputed if precomputed is not None else patrones_diseno.detectar_patrones(project_path)
        results: List[Tuple[str, str]] = []
        for pat in det.get("patterns", [])[:12]:
            pname = pat["pattern"]
            official = pat.get("official_name") or pname
            ref = pat.get("reference") or "Catalogo canonico VOA"
            pcat = pat.get("type") or "design"
            evidencias = pat.get("evidence") or []
            ev_md = "\n".join(
                f"- `{ev['file']}:{ev['line']}` (`{ev['symbol']}`) — {ev['how']}"
                for ev in evidencias[:8]
            ) or "— Sin evidencias detalladas"
            body = f"""# {pname}

> Patrón oficial detectado por análisis AST (`vault_onboard --deep-ast`, PAT-10). Verificar alcance real.

**Nombre oficial:** {official}
**Referencia estándar:** {ref}
**Categoría:** {pcat} ({pat.get("category_label", pat.get("category", ""))})
**Confianza:** {pat.get("confidence", "indicio_estructural")} ({pat.get("evidence_total", len(evidencias))} evidencias)

## Descripción

{pat.get("summary", "")}

## Evidencia verificada en código

{ev_md}

## Para enriquecer

```bash
python scripts/vault_pattern_save.py --project {project} --name "{pname}" \\
  --type {pcat} --status implementado
```
"""
            lead = (
                f"Patrón {official} ({ref}) detectado en el proyecto {project} por análisis "
                f"determinista AST con {pat.get('evidence_total', len(evidencias))} evidencias "
                f"en {len(pat.get('files', []))} ficheros. "
                f"{pat.get('summary', '')} Se registró en el onboarding con el nombre oficial del catálogo."
            )
            results.append(
                _write(
                    f"05_Patterns/{pcat}",
                    f"{_slug(project)}-{_slug(pname)}.md",
                    pname,
                    ["pattern", pcat, project, "pat-10"],
                    {
                        "agent": agent,
                        "project": project,
                        "pattern_type": pcat,
                        "official_name": official,
                        "pattern_reference": ref,
                    },
                    body,
                    dry_run,
                    lead=lead,
                    falta="confirmar con el equipo el estado real y excepciones del patrón",
                )
            )
        if results:
            return results

    pattern_counts: Dict[str, int] = defaultdict(int)
    for mod in modules:
        pattern_counts[mod["type"]] += 1

    PATTERN_RULES = [
        (
            "service",
            2,
            "Service Layer",
            "architecture",
            "Separación de lógica de negocio en servicios (Fowler PoEAA)",
        ),
        (
            "controller",
            1,
            "Layered Architecture (N-Tier)",
            "architecture",
            "Separación de responsabilidades en capas horizontales (Richards & Ford)",
        ),
        ("repository", 1, "Repository", "design", "Abstracción del acceso a datos (Fowler PoEAA / Evans DDD)"),
        ("factory", 1, "Factory", "design", "Creación de objetos encapsulada (GoF)"),
        (
            "middleware",
            1,
            "Chain of Responsibility",
            "design",
            "Procesamiento encadenado de solicitudes mediante middleware/guardas (GoF)",
        ),
        (
            "manager",
            1,
            "Facade",
            "design",
            "Coordinación simplificada de múltiples servicios tras una fachada (GoF)",
        ),
    ]

    results = []
    for mtype, min_count, pname, pcat, pdesc in PATTERN_RULES:
        if pattern_counts.get(mtype, 0) >= min_count:
            evidence = [m["file_path"] for m in modules if m["type"] == mtype][:5]
            evidence_md = "\n".join(f"- `{f}`" for f in evidence)
            body = f"""# {pname}

> Patrón detectado automáticamente por vault_onboard. Verificar implementación real.

**Categoría:** {pcat}
**Evidencia:** {pattern_counts[mtype]} archivos de tipo `{mtype}`

## Descripción

{pdesc}

## Archivos detectados

{evidence_md}

## Para enriquecer

```bash
python scripts/vault_pattern_save.py --project {project} --name "{_slug(pname)}" \\
  --type {pcat} --status implementado
```
"""
            lead = (
                f"Patrón {pname} ({pcat}) inferido en el proyecto {project} a partir de "
                f"{pattern_counts[mtype]} ficheros de tipo `{mtype}`: "
                f"{pdesc[:1].lower()}{pdesc[1:]}. "
                "Orienta dónde vive cada responsabilidad del código antes de abrirlo. "
                "Se infirió en el onboarding por los nombres de fichero."
            )
            results.append(
                _write(
                    f"05_Patterns/{pcat}",
                    f"{_slug(project)}-{_slug(pname)}.md",
                    pname,
                    ["pattern", pcat, project, mtype],
                    {"agent": agent, "project": project, "pattern_type": pcat},
                    body,
                    dry_run,
                    lead=lead,
                    falta=("comprobar en el código que la implementación sigue el patrón: "
                           "solo se infirió por los nombres de fichero"),
                )
            )

    return results


def _onboard_06_diagrams(
    project: str,
    project_path: Path,
    meta: Dict,
    modules: List[Dict],
    agent: str,
    dry_run: bool,
) -> List[Tuple[str, str]]:
    # Build Mermaid graph from module type groups
    groups: Dict[str, List[str]] = defaultdict(list)
    for mod in modules[:20]:
        groups[mod["type"]].append(mod["name"])

    # Identificador seguro + etiqueta legible. El nombre de un módulo real trae
    # puntos, guiones y mayúsculas (`BrowserManager.impl`), y ponerlo crudo como
    # id de nodo produce un diagrama que Mermaid no dibuja. El id se sanea; el
    # nombre de verdad va en la etiqueta, donde no rompe nada y sí se lee.
    def _nodo(texto: str) -> str:
        ident = re.sub(r"[^A-Za-z0-9_]", "_", texto).strip("_") or "n"
        if ident[0].isdigit():
            ident = f"n_{ident}"
        return f'{ident}["{texto}"]'

    mermaid_lines = ["graph TD"]
    for gtype, names in sorted(groups.items()):
        for name in names[:4]:
            mermaid_lines.append(f"  {_nodo(gtype)} --> {_nodo(name)}")
    mermaid = "\n".join(mermaid_lines)

    # AP-44: validar con la gramática real de Mermaid, no con la confianza de
    # quien generó el texto. El diagrama que no valida NO se escribe: una nota
    # de `06_Diagrams` cuyo bloque no dibuja es peor que su ausencia, porque el
    # índice la cuenta como diagrama y quien la abre ve un error de sintaxis.
    # El registro se centraliza en `_omitir_diagrama_invalido` (2.3): todos
    # los generadores de Mermaid de este tool pasan por ahí.
    errores = _errores_mermaid(mermaid)
    if errores:
        _omitir_diagrama_invalido(project, "component", errores)
        return []

    body = f"""# {project} — Arquitectura de componentes

> Diagrama generado por vault_onboard desde estructura de archivos. Verificar y ajustar.

**Lenguaje:** {meta.get("language", "—")}
**Framework:** {meta.get("framework", "—")}

## Diagrama

```mermaid
{mermaid}
```

## Para enriquecer

```bash
python scripts/vault_diagram_save.py --project {project} \\
  --title "Arquitectura {project}" --type mermaid --category component \\
  --content "..."
```
"""
    stack = " / ".join(x for x in (meta.get("language"), meta.get("framework")) if x)
    lead = (
        f"Diagrama de componentes del proyecto {project}"
        + (f" ({stack})" if stack else "")
        + f": agrupa {sum(len(n[:4]) for n in groups.values())} módulos detectados por su "
        f"tipo ({', '.join(sorted(groups))}). "
        "Da una primera vista de la estructura del código antes de leerlo. "
        "Se generó en el onboarding desde la estructura de ficheros y se validó con la "
        "gramática de Mermaid, no contra la arquitectura real."
    )
    return [
        _write(
            "06_Diagrams/component",
            f"{_slug(project)}-architecture.md",
            f"{project} — Arquitectura de componentes",
            ["diagram", "architecture", project],
            {
                "agent": agent,
                "project": project,
                "diagramType": "mermaid",
                "category": "component",
            },
            body,
            dry_run,
            lead=lead,
            falta="las relaciones reales entre componentes: el diagrama solo agrupa por tipo",
        )
    ]


def _onboard_07_knowledge(
    project: str, meta: Dict, agent: str, dry_run: bool, project_path: Path = None
) -> List[Tuple[str, str]]:
    results = []
    # P15: la documentación del repo (`docs/development`, `docs/reference`)
    # es conocimiento del proyecto, y el onboarding solo miraba el README.
    results.extend(
        _onboard_07b_docs_del_repo(project, project_path, agent, dry_run))
    all_deps = meta.get("all_deps", [])

    # README headers → concepts
    SKIP_HEADERS = {
        "installation",
        "install",
        "usage",
        "license",
        "contributing",
        "changelog",
        "table of contents",
        "prerequisites",
        "getting started",
    }
    headers = [
        h for h in meta.get("readme_headers", []) if h.lower() not in SKIP_HEADERS
    ][:8]

    for header in headers:
        slug = _slug(header)
        body = f"""# {header}

> Concepto detectado en README del proyecto {project}. Pendiente de documentar.

**Proyecto:** {project}
**Fuente:** README.md — sección `## {header}`

## Descripción

_Pendiente. Leer la sección del README y documentar aquí._

## Referencias

- [[{_slug(project)}-overview]]
"""
        lead = (
            f"Concepto {header} del proyecto [[{_slug(project)}-overview]], tomado de la "
            f"sección `## {header}` de su README. "
            "Se registra porque el README lo destaca como parte de lo que el proyecto es. "
            "Se detectó en el onboarding y su contenido aún no se ha documentado aquí."
        )
        results.append(
            _write(
                "07_Knowledge/concepts",
                f"{slug}.md",
                header,
                ["concept", project, "readme"],
                {"agent": agent, "project": project, "category": "concept"},
                body,
                dry_run,
                lead=lead,
                falta="qué dice el README de este concepto: leer su sección y documentarlo",
                fuentes=f"README.md — sección `## {header}`",
            )
        )

    # Key framework deps → framework entries
    KNOWN_FRAMEWORKS = {
        "electron",
        "react",
        "vue",
        "next",
        "express",
        "fastify",
        "koa",
        "@nestjs/core",
        "django",
        "flask",
        "fastapi",
        "spring",
        "rails",
    }
    frameworks_found = [d for d in all_deps if d.lower() in KNOWN_FRAMEWORKS][:4]
    for dep in frameworks_found:
        slug = _slug(dep.replace("@", "").replace("/", "-"))
        body = f"""# {dep}

> Dependencia clave detectada en {meta.get("source", "package.json")} del proyecto {project}.

**Tipo:** framework
**Proyecto que lo usa:** [[{_slug(project)}-overview]]

## Para documentar

```bash
python scripts/vault_knowledge_save.py --category framework \\
  --title "{dep}" --content "..." --project {project}
```
"""
        lead = (
            f"{dep} es una dependencia del proyecto [[{_slug(project)}-overview]], declarada "
            f"en {meta.get('source', 'package.json')}. "
            "Se registra porque el onboarding la reconoce como framework y no como una "
            "librería auxiliar. "
            "Su uso concreto en el proyecto aún no se ha documentado."
        )
        results.append(
            _write(
                "07_Knowledge/frameworks",
                f"{slug}.md",
                dep,
                ["framework", project, slug],
                {"agent": agent, "project": project, "category": "framework"},
                body,
                dry_run,
                lead=lead,
                falta="cómo usa el proyecto este framework y en qué versión",
                fuentes=f"{meta.get('source', 'package.json')} — dependencia declarada",
            )
        )

    return results[:15]


#: Las carpetas del repo cuya documentación es conocimiento del proyecto
#: (P15). Son las que el repo usa para explicar cómo se trabaja y qué se
#: garantiza; el onboarding solo miraba el README y se las perdía.
CARPETAS_DE_DOCUMENTACION = ("docs/development", "docs/reference")

#: Cuántos documentos se onboardean por carpeta. Un repo con cuarenta
#: documentos de desarrollo no se documenta con cuarenta notas: lo que no se
# lee no gobierna, y un vault de notas que nadie abre es ruido.
_TOPE_DOCUMENTOS_POR_CARPETA = 7

#: Cuánto se copia de cada sección del documento. Es un resumen con su
#: fuente, no una copia: el documento entero se queda en el repo, donde
#: sigue vivo y se actualiza.
_CHARS_POR_SECCION = 400


def _resumen_de_documento(ruta: Path) -> Dict[str, Any]:
    """El H1, la introducción y las secciones de un documento del repo.

    Se copia lo que el documento dice —sus títulos y su prosa—, no lo que
    parece que debería decir: un resumen inventado es una afirmación sin
    fuente, y aquí la fuente es el punto.
    """
    texto = ruta.read_text(encoding="utf-8", errors="replace")
    lineas = texto.splitlines()
    titulo = ""
    introduccion: List[str] = []
    secciones: List[Dict[str, str]] = []
    actual: Optional[Dict[str, Any]] = None
    for linea in lineas:
        if linea.startswith("# ") and not titulo:
            titulo = linea[2:].strip()
            continue
        if linea.startswith("## "):
            actual = {"heading": linea[3:].strip(), "lineas": []}
            secciones.append(actual)
            continue
        if actual is not None:
            actual["lineas"].append(linea)
        elif not titulo or introduccion:
            introduccion.append(linea)

    def _texto_de(lineas_: List[str], limite: int) -> str:
        limpio = "\n".join(lineas_).strip()
        if len(limpio) <= limite:
            return limpio
        return limpio[:limite].rsplit(" ", 1)[0].rstrip() + "…"

    resumenes = [
        {"heading": s["heading"], "texto": _texto_de(s["lineas"], _CHARS_POR_SECCION)}
        for s in secciones if s["lineas"] and "".join(s["lineas"]).strip()
    ]
    return {
        "titulo": titulo or ruta.stem,
        "introduccion": _texto_de(introduccion, _CHARS_POR_SECCION),
        "secciones": resumenes,
    }


def _onboard_07b_docs_del_repo(
    project: str, project_path: Optional[Path], agent: str, dry_run: bool,
) -> List[Tuple[str, str]]:
    """La documentación del repo (`docs/development`, `docs/reference`).

    El repo explica en esos ficheros cómo se trabaja y qué se garantiza; el
    vault solo miraba el README, así que la autoridad del repo no llegaba
    (H-O11). Cada nota conserva su fuente —el camino del documento— y su
    contenido es un resumen de lo que el documento dice.
    """
    if project_path is None:
        return []
    results: List[Tuple[str, str]] = []
    for carpeta in CARPETAS_DE_DOCUMENTACION:
        base = project_path / carpeta
        if not base.is_dir():
            continue
        documentos = sorted(p for p in base.glob("*.md") if p.is_file())
        for documento in documentos[:_TOPE_DOCUMENTOS_POR_CARPETA]:
            rel = documento.relative_to(project_path).as_posix()
            try:
                resumen = _resumen_de_documento(documento)
            except OSError as exc:
                emit_error("vault_onboard", "KNOWLEDGE_CREATE_ERROR",
                           f"{rel} no se pudo leer: {exc}")
                continue
            _FUENTES_LEIDAS.add(rel)
            titulo = resumen["titulo"]
            secciones_md = "\n\n".join(
                f"### {s['heading']}\n\n{s['texto']}" for s in resumen["secciones"])
            # Los valores salen antes del f-string: un subscript con comillas
            # simples seguido de un literal con comillas dobles hace que
            # CPython 3.14 compile mal el campo siguiente (H-O16).
            introduccion = resumen["introduccion"] or (
                f"El documento `{rel}` forma parte de la documentación del repositorio.")
            detalle = secciones_md or (
                "El documento no tiene secciones: es una prosa continua.")
            cuerpo = f"""# {titulo}

> Documento del repositorio: `{rel}`.

## Contexto

{introduccion}

## Detalle

{detalle}
"""
            lead = (
                f"`{rel}` del proyecto {project}: {titulo}. "
                "Es documentación del propio repositorio, y se registra porque "
                "el vault no la conocía: lo que el repo garantiza y lo que "
                "exige se decide aquí. "
                "Nace como resumen con su fuente; el documento entero sigue "
                "en el repo, donde se actualiza."
            )
            results.append(
                _write(
                    "07_Knowledge/concepts",
                    f"{_slug(documento.stem)}.md",
                    titulo,
                    ["concept", project, "docs"],
                    {"agent": agent, "project": project, "category": "concept",
                     "source_file": rel},
                    cuerpo,
                    dry_run,
                    lead=lead,
                    falta="el detalle completo del documento",
                    fuentes=f"- `{rel}`",
                )
            )
    return results


def _onboard_08_runbooks(
    project: str, meta: Dict, project_path: Path, agent: str, dry_run: bool
) -> List[Tuple[str, str]]:
    results = []
    scripts = meta.get("scripts", {})

    RUNBOOK_CATEGORY = {
        "dev": "setup",
        "start": "setup",
        "serve": "setup",
        "build": "pipeline",
        "compile": "pipeline",
        "bundle": "pipeline",
        "test": "debug",
        "lint": "debug",
        "typecheck": "debug",
        "deploy": "deploy",
        "release": "deploy",
        "migrate": "maintenance",
        "seed": "maintenance",
        "clean": "maintenance",
    }

    for script_name, script_cmd in list(scripts.items())[:8]:
        category = next(
            (
                cat
                for key, cat in RUNBOOK_CATEGORY.items()
                if key in script_name.lower()
            ),
            "maintenance",
        )
        body = f"""# npm run {script_name}

> Runbook generado por vault_onboard desde package.json. Verificar pasos reales.

**Trigger:** Ejecutar `{script_name}` del proyecto
**Categoría:** {category}
**Comando:** `{script_cmd[:200]}`

## Prerrequisitos

- [ ] Node.js instalado
- [ ] Dependencias instaladas: `npm install`

## Pasos

1. Abrir terminal en el directorio del proyecto
2. Ejecutar: `npm run {script_name}`

## Para enriquecer

```bash
python scripts/vault_runbook_save.py --project {project} \\
  --title "npm run {script_name}" --trigger "..." \\
  --category {category} --steps '[{{"step":"npm run {script_name}"}}]'
```
"""
        lead = (
            f"Runbook del script `{script_name}` del proyecto {project}, que ejecuta "
            f"`{_hasta_palabra(script_cmd, 80)}`. "
            f"Su categoría, {category}, sale del nombre del script. "
            f"Se generó en el onboarding desde {meta.get('source') or 'el manifiesto del proyecto'} "
            "y sus pasos no se han verificado."
        )
        results.append(
            _write(
                f"08_Runbooks/{category}",
                f"{_slug(project)}-npm-{_slug(script_name)}.md",
                f"npm run {script_name}",
                ["runbook", category, project, "npm"],
                {
                    "agent": agent,
                    "project": project,
                    "category": category,
                    "cia_availability": "high",
                },
                body,
                dry_run,
                lead=lead,
                falta="cuándo se ejecuta y cómo se comprueba que salió bien",
            )
        )

    # Makefile targets
    makefile = project_path / "Makefile"
    if makefile.exists():
        try:
            text = makefile.read_text(encoding="utf-8", errors="replace")
            targets = re.findall(r"^([a-z][\w-]+)\s*:", text, re.MULTILINE)
            phony = (
                set(re.findall(r"^\.PHONY\s*:(.*)", text, re.MULTILINE)[0].split())
                if re.findall(r"^\.PHONY", text, re.MULTILINE)
                else set()
            )
            for target in [t for t in targets if t not in phony][:4]:
                body = f"""# make {target}

> Runbook generado por vault_onboard desde Makefile.

**Trigger:** `make {target}`
**Categoría:** pipeline

## Pasos

1. `make {target}`
"""
                lead = (
                    f"Runbook del objetivo `{target}` del Makefile del proyecto {project}, "
                    f"que se ejecuta con `make {target}` desde la raíz del proyecto. "
                    "Se generó en el onboarding leyendo el Makefile y sus pasos no se han "
                    "verificado."
                )
                results.append(
                    _write(
                        "08_Runbooks/pipeline",
                        f"{_slug(project)}-make-{_slug(target)}.md",
                        f"make {target}",
                        ["runbook", "make", project],
                        {"agent": agent, "project": project, "category": "pipeline"},
                        body,
                        dry_run,
                        lead=lead,
                        falta="qué hace el objetivo y cuándo se ejecuta",
                    )
                )
        except _OnboardNotaBloqueada:
            raise
        except Exception as exc:
            emit_error("vault_onboard", "RUNBOOK_CREATE_ERROR", str(exc))

    return results[:8]


def _onboard_09_infrastructure(
    project: str, infra: Dict, agent: str, dry_run: bool
) -> List[Tuple[str, str]]:
    if not infra.get("files"):
        return []
    services_md = (
        "\n".join(f"- `{s}`" for s in infra.get("services", [])) or "— No detectados"
    )
    ports_md = (
        "\n".join(f"- `{p}`" for p in set(infra.get("ports", []))) or "— No detectados"
    )
    envs_md = "\n".join(f"- `{e}`" for e in infra.get("envs", [])) or "— No detectadas"
    files_md = "\n".join(f"- `{f}`" for f in infra.get("files", []))
    iac_md = "\n".join(f"- `{f}`" for f in infra.get("iac", [])) or "— No detectados"
    db_md = "\n".join(f"- `{f}`" for f in infra.get("databases", [])) or "— No detectados"
    body = f"""# {project} — Infraestructura

> Stub generado por vault_onboard desde archivos de configuración.

## Archivos detectados

{files_md}

## Servicios (docker-compose)

{services_md}

## Puertos expuestos

{ports_md}

## Variables de entorno (.env)

{envs_md}

## Imagen base Docker

{infra.get("base_image") or "— No detectada"}

## Infraestructura como código (IaC / Orquestación)

{iac_md}

## Esquemas y migraciones de base de datos

{db_md}

## Para enriquecer

```bash
python scripts/vault_infra_save.py --project {project} --name "..." --type server --description "..." --config '{{}}'
python scripts/vault_env_save.py --project {project} --environment dev --vars '[...]'
```
"""
    ficheros = infra.get("files", [])
    lead = (
        f"Infraestructura del proyecto {project} tal como la declaran {len(ficheros)} "
        f"ficheros de configuración del repositorio ({', '.join(ficheros[:4])}). "
        f"Recoge {len(infra.get('services', []))} servicios, "
        f"{len(set(infra.get('ports', [])))} puertos expuestos y "
        f"{len(infra.get('envs', []))} variables de entorno declaradas. "
        "Se generó en el onboarding desde esos ficheros y no describe el despliegue real."
    )
    return [
        _write(
            f"09_Infrastructure/{project}",
            "infra.md",
            f"{project} — Infraestructura",
            ["infrastructure", project],
            {"agent": agent, "project": project, "cia_availability": "high"},
            body,
            dry_run,
            lead=lead,
            falta="dónde y cómo se despliega: el repositorio solo declara la configuración",
        )
    ]


#: Los imports que declara un fichero, con la forma en que los escribe cada
#: lenguaje: TS/JS con `from '...'` o `require('...')`, Python con
#: `from x import y` o `import x`. Se leen del fichero real: una relación
#: entre módulos inventada sería una arista del grafo que no existe (P3).
_RE_IMPORT_DESDE = re.compile(r"""\bfrom\s+['"]([^'"]+)['"]""")
_RE_IMPORT_REQUIRE = re.compile(r"""\brequire\(\s*['"]([^'"]+)['"]\s*\)""")
_RE_IMPORT_PY = re.compile(
    r"^\s*(?:from\s+([.\w]+)\s+import|import\s+([.\w]+))", re.MULTILINE)

#: Las extensiones con las que un módulo puede existir en el repo. El import
#: de TypeScript suele llevar `.js` aunque el fichero sea `.ts`, así que se
#: prueban las dos.
_EXTENSIONES_DE_MODULO = (".ts", ".tsx", ".js", ".mjs", ".cjs", ".py", ".json")


def _imports_de_fichero(ruta: Path) -> List[str]:
    """Los módulos que el fichero importa, tal como los escribe."""
    try:
        texto = ruta.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        # No se calla: un fichero que no se pudo leer es un módulo cuyos
        # imports no se conocen, y eso sale en `degraded[]` (AP-37).
        _registrar_degradacion(f"imports de {ruta.name}", exc)
        return []
    specs: List[str] = []
    for patron in (_RE_IMPORT_DESDE, _RE_IMPORT_REQUIRE):
        specs.extend(m.group(1) for m in patron.finditer(texto))
    for m in _RE_IMPORT_PY.finditer(texto):
        specs.append(m.group(1) or m.group(2))
    return [s for s in specs if s]


def _candidatos_de_import(base: Path) -> List[Path]:
    """Dónde puede estar el módulo importado: con extensión o como paquete."""
    candidatos = [base]
    for ext in _EXTENSIONES_DE_MODULO:
        if base.suffix != ext:
            candidatos.append(base.with_suffix(ext))
    candidatos.append(base / "index.ts")
    candidatos.append(base / "index.js")
    candidatos.append(base / "__init__.py")
    return candidatos


def _resolver_import(spec: str, origen: Path, raiz: Path) -> Optional[str]:
    """La ruta del repo del módulo importado, si existe; si no, `None`.

    Solo se resuelven los imports que apuntan a un fichero del repo: un
    paquete de npm o un alias de `tsconfig` no es un módulo de este proyecto,
    y una arista hacia él no existiría.
    """
    if spec.startswith("."):
        base = (origen.parent / spec).resolve()
    else:
        base = (raiz / spec).resolve()
    for candidato in _candidatos_de_import(base):
        if candidato.is_file():
            # La ruta relativa no lanza: el candidato siempre nace dentro de la
            # raíz del repo, así que `relative_to` sería una excepción que
            # solo puede aparecer si el código está mal.
            return Path(os.path.relpath(candidato, raiz)).as_posix()
    return None


def _registrar_codigo_del_repo(
    project: str, project_path: Path, modules: List[Dict], agent: str, dry_run: bool,
) -> Dict[str, Any]:
    """Registra en el índice de código los módulos y las relaciones reales.

    P3: el onboarding escribía las notas de módulo pero no las registraba en
    `11_Code/.code-index.json`, así que el mapa de código no tenía nodos y el
    grafo no tenía aristas: el vault afirmaba tener el código del proyecto y
    no tenía ninguna relación entre sus módulos. Aquí se registra lo que el
    repo dice: los módulos que se onboardearon y los imports que de verdad
    existen entre ellos.

    El índice lo escribe su dueño (`vault_io.indice_compartido`), y las
    relaciones de entidad, el suyo (`vault_relation_add`), por subproceso: son
    de Autoría y este onboarding es de Ciclo de Vida.
    """
    from vault_io import indice_compartido
    from vault.kernel.frontmatter_parsing import parse_frontmatter_with_body

    if dry_run or not modules:
        return {"modules": 0, "relations": 0, "owns": 0}

    por_ruta = {mod["file_path"]: mod for mod in modules}
    resueltos: Dict[str, str] = {}
    relaciones: List[Dict[str, Any]] = []
    for mod in modules:
        origen = project_path / mod["file_path"]
        for spec in _imports_de_fichero(origen):
            destino = _resolver_import(spec, origen, project_path)
            if destino and destino in por_ruta:
                relaciones.append({
                    "from": mod["file_path"],
                    "to": destino,
                    "type": "imports",
                    "cardinality": "N:1",
                    "label": "importa",
                    "project": project,
                })
        resueltos[mod["file_path"]] = mod["slug"]

    entradas: List[Dict[str, Any]] = []
    for mod in modules:
        nota = _raiz() / "11_Code" / project / f"{mod['slug']}.md"
        doc_id = ""
        if nota.is_file():
            try:
                datos, _ = parse_frontmatter_with_body(nota.read_text(encoding="utf-8"))
                doc_id = str((datos or {}).get("id") or "")
            except (OSError, ValueError):
                doc_id = ""
        entradas.append({
            "docId": doc_id,
            "project": project,
            "filePath": mod["file_path"],
            "title": Path(mod["file_path"]).name,
            "relPath": str(nota.relative_to(_raiz())).replace("\\", "/"),
            "exports": [],
            "language": mod.get("language") or "",
            "source": "vault_onboard",
        })

    with indice_compartido(_index_de_codigo(), {"modules": [], "relations": []}) as index:
        modules_index = index.setdefault("modules", [])
        relations_index = index.setdefault("relations", [])
        por_clave = {m.get("filePath"): i for i, m in enumerate(modules_index)}
        for entrada in entradas:
            if entrada["filePath"] in por_clave:
                modules_index[por_clave[entrada["filePath"]]] = entrada
            else:
                modules_index.append(entrada)
        vistas = {(r.get("from"), r.get("to"), r.get("type")) for r in relations_index}
        for relacion in relaciones:
            clave = (relacion["from"], relacion["to"], relacion["type"])
            if clave in vistas:
                continue
            vistas.add(clave)
            relations_index.append({
                "id": str(uuid.uuid4()),
                **relacion,
                "addedAt": utcnow(),
            })

    owns = _anadir_owns(project, modules)
    return {"modules": len(entradas), "relations": len(relaciones), "owns": owns}


def _index_de_codigo() -> Path:
    """La ruta del índice de código: la de su dueño (`vault_io`)."""
    return _raiz() / "11_Code" / ".code-index.json"


def _anadir_owns(project: str, modules: List[Dict]) -> int:
    """Declara que el proyecto es dueño de sus módulos, en el registro de entidades.

    Va por subproceso (`vault_relation_add`), que es su dueño: el registro de
    entidades tiene su lock, su formato y su ERD, y escribirlos desde aquí
    sería una segunda copia de todo eso.
    """
    import vault_subproceso

    scripts_dir = Path(__file__).resolve().parent
    proyecto = _slug(project)
    anadidas = 0
    for mod in modules:
        cmd = [
            sys.executable, str(scripts_dir / "vault_relation_add.py"),
            "--project", project,
            "--from", f"{proyecto}-overview",
            "--to", mod["slug"],
            "--relation_type", "owns",
            "--label", f"módulo {mod['file_path']}",
        ]
        try:
            corrida = vault_subproceso.ejecutar(
                cmd, cwd=str(scripts_dir), capture_output=True, timeout=60,
                env=_entorno_del_hijo())
        except (OSError, ValueError) as exc:
            emit_error("vault_onboard", "RELATION_CREATE_ERROR",
                       f"vault_relation_add no arrancó: {type(exc).__name__}: {exc}")
            continue
        if (corrida.stdout or "").strip().startswith("{"):
            anadidas += 1
    return anadidas


def _onboard_11_code(
    project: str, modules: List[Dict], language: str, agent: str, dry_run: bool
) -> List[Tuple[str, str]]:
    results = []
    for mod in modules:
        body = f"""# {mod["name"]} — {mod["type"].capitalize()}

> Stub generado por vault_onboard. Enriquecer con vault_code_module.

**Archivo:** `{mod["file_path"]}`
**Lenguaje:** {language}
**Tipo inferido:** {mod["type"]}
**Líneas:** {mod["size_lines"]}

## Propósito

_Pendiente. Leer el archivo y documentar con vault_code_module._

## Para enriquecer

```bash
python scripts/vault_code_module.py \\
  --project {project} \\
  --file_path "{mod["file_path"]}" \\
  --description "..." \\
  --language {language} \\
  --iso_type {mod["type"]}
```
"""
        lead = (
            f"Módulo {mod['name']} del proyecto {project}: un fichero {language} de tipo "
            f"`{mod['type']}` con {mod['size_lines']} líneas, en `{mod['file_path']}`. "
            "Se registra porque el onboarding lo priorizó por su tipo entre los módulos "
            "del proyecto. "
            "Nace como esbozo y su propósito aún no se ha documentado."
        )
        results.append(
            _write(
                f"11_Code/{project}",
                f"{mod['slug']}.md",
                f"{mod['name']} — {mod['type'].capitalize()}",
                ["stub", "code", project, mod["type"]],
                {
                    "agent": agent,
                    "project": project,
                    "source_file": mod["file_path"],
                    "language": language,
                },
                body,
                dry_run,
                lead=lead,
                falta="el propósito del módulo: leer el fichero y documentarlo con vault_code_module",
                fuentes=f"`{mod['file_path']}`",
            )
        )
    return results


def _onboard_13_flows(
    project: str,
    project_path: Path,
    agent: str,
    dry_run: bool,
    deep_ast: bool = False,
    precomputed: Optional[Dict[str, Any]] = None,
) -> List[Tuple[str, str]]:
    results = []
    workflows_dir = project_path / ".github" / "workflows"
    if workflows_dir.exists():
        for wf_file in sorted(workflows_dir.glob("*.yml"))[:5]:
            try:
                text = wf_file.read_text(encoding="utf-8", errors="replace")
                triggers, jobs = features_y_flujos.disparadores_y_jobs_de_workflow(text)
                jobs_md = "\n".join(f"- `{j}`" for j in jobs[:8]) or "— No detectados"
                triggers_md = ", ".join(triggers) or "— No detectados"
                wf_name = wf_file.stem
                body = f"""# CI: {wf_name}

> Flujo detectado desde `.github/workflows/{wf_file.name}`.

**Trigger:** {triggers_md}
**Tipo:** pipeline

## Jobs detectados

{jobs_md}

## Para enriquecer

```bash
python scripts/vault_flow_save.py --project {project} \\
  --name "{wf_name}" --type pipeline --description "..."
```
"""
                detectado = []
                if triggers:
                    detectado.append(f"se dispara con {', '.join(triggers)}")
                if jobs:
                    detectado.append(f"ejecuta {len(jobs)} jobs ({', '.join(jobs[:4])})")
                lead = (
                    f"Flujo de integración continua {wf_name} del proyecto {project}, definido "
                    f"en `.github/workflows/{wf_file.name}`. "
                    + (f"Según el workflow, {' y '.join(detectado)}. " if detectado else "")
                    + "Se detectó en el onboarding leyendo el workflow y no describe qué valida "
                    "cada paso."
                )
                results.append(
                    _write(
                        "13_Flows/pipeline",
                        f"{_slug(project)}-{_slug(wf_name)}.md",
                        f"CI: {wf_name}",
                        ["flow", "pipeline", "ci", project],
                        {"agent": agent, "project": project, "flow_type": "pipeline"},
                        body,
                        dry_run,
                        lead=lead,
                        falta="" if (triggers and jobs) else (
                            "qué lo dispara y qué jobs ejecuta: el onboarding no los detectó en el workflow"),
                        fuentes=f"`.github/workflows/{wf_file.name}`",
                    )
                )
            except _OnboardNotaBloqueada:
                raise
            except Exception as exc:
                emit_error("vault_onboard", "FLOW_CREATE_ERROR", str(exc))

    if deep_ast:
        scan = precomputed if precomputed is not None else features_y_flujos.detectar_features_y_flujos(project_path)
        for flujo in scan.get("flows", [])[:8]:
            fname = flujo["name"]
            ops = flujo.get("business_operations") or ["unclassified"]
            vs = flujo.get("value_stream") or {}
            pasos_md = "\n".join(
                f"{p['step']}. `{p['actor']}.{p['to_symbol']}` (`{p['file']}:{p['line']}`) — {p['action']}"
                for p in (flujo.get("steps") or [])[:12]
            ) or "— Flujo directo sin subllamadas locales."
            mermaid = flujo.get("mermaid") or ""
            bloque_mermaid = ""
            if mermaid and not _errores_mermaid(mermaid):
                bloque_mermaid = f"\n## Diagrama de flujo\n\n```mermaid\n{mermaid}\n```\n"
            body = f"""# {fname}

> Flujo de valor detectado por análisis AST (`vault_onboard --deep-ast`, PAT-10).

**Entrada:** `{flujo['entry_file']}:{flujo['entry_line']}` (`{flujo['entry_symbol']}`)
**Disparador:** {vs.get('trigger', fname)}
**Operaciones de negocio (PAT-10):** {', '.join(ops)}
**Capas atravesadas:** {', '.join(vs.get('stages') or ['service/domain'])}

## Pasos trazados

{pasos_md}
{bloque_mermaid}
## Para enriquecer

```bash
python scripts/vault_flow_save.py --project {project} \\
  --name "{fname}" --type workflow --description "..."
```
"""
            lead = (
                f"Flujo de valor {fname} del proyecto {project} (operaciones PAT-10: {', '.join(ops)}), "
                f"con entrada en `{flujo['entry_file']}:{flujo['entry_line']}` y "
                f"{flujo.get('steps_count', 0)} pasos trazados por análisis AST. "
                "Nace como esbozo para contrastar con las reglas de negocio reales."
            )
            results.append(
                _write(
                    "13_Flows/workflow",
                    f"{_slug(project)}-{_slug(fname)[:64]}.md",
                    fname,
                    ["flow", "workflow", "pat-10", project],
                    {
                        "agent": agent,
                        "project": project,
                        "flow_type": "workflow",
                        "business_operations": ops,
                    },
                    body,
                    dry_run,
                    lead=lead,
                )
            )
    return results


#: Las marcas que hacen de un párrafo una regla. Sin una de ellas, un párrafo
#: es contexto, no una norma: subirlo a requisito sería declarar una
#: restricción donde el repo no puso ninguna.
_MARCAS_NORMATIVAS = re.compile(
    r"\b(must(?:\s+not)?|never|do\s+not|don'?t|always|shall|require[sd]?|required|"
    r"prohibit(?:s|ed)?|nunca|siempre|debe(?:n)?|prohibid[oa]s?|obligatori[oa]s?|"
    r"mant[eé]n|conserva(?:r|se)?)\b",
    re.IGNORECASE,
)

#: Cuántos requisitos se escriben por fuente. El tope no es un capricho: sin
#: él, un `AGENTS.md` de mil líneas deja el vault con más requisitos que
#: anybody va a leer, y lo que no se lee no gobierna.
_TOPE_REQUISITOS_POR_FUENTE = 12


#: Los párrafos de un texto (bloques separados por líneas en blanco) y el
#: corte de una lista de viñetas en enunciados sueltos. Se compilan una vez:
#: dentro de un bucle, un patrón literal se busca en la caché de `re` por
#: cada elemento.
_RE_PARRAFO = re.compile(r"\n\s*\n")
_RE_VINETA = re.compile(r"\n(?=\s*(?:[-*+]\s|\d+[.)]\s))")


def _parrafos_normativos(texto: str) -> List[str]:
    """Los párrafos del texto que enuncian una regla.

    Un párrafo es un bloque separado por líneas en blanco. Los encabezados no
    son reglas: son títulos de sección, y un título no obliga a nada. Una
    lista de viñetas son **varias** reglas, no una: en un bloque de viñetas,
    cada línea es su propio enunciado.
    """
    reglas: List[str] = []
    for bloque in _RE_PARRAFO.split(texto or ""):
        limpio = bloque.strip()
        if not limpio or limpio.startswith("#"):
            continue
        for parte in _RE_VINETA.split(limpio):
            enunciado = " ".join(parte.split())
            if enunciado and _MARCAS_NORMATIVAS.search(enunciado):
                reglas.append(enunciado)
    return reglas


def _sin_vineta(texto: str) -> str:
    """El enunciado sin la viñeta de la lista: `- ` no es parte de la regla."""
    return re.sub(r"^\s*(?:[-*+]\s+|\d+[.)]\s+)", "", texto or "").strip()


def _titulo_de_regla(regla: str, palabras: int = 14) -> str:
    """Un título corto y fiel a la regla: sus primeras palabras."""
    limpio = _sin_vineta(regla)
    partes = limpio.split()
    if len(partes) <= palabras:
        return limpio.rstrip(" .,;:")
    return " ".join(partes[:palabras]).rstrip(" .,;:") + "…"


def _reglas_del_repo(project_path: Path) -> List[Dict[str, str]]:
    """Las reglas normativas de `AGENTS.md`/`CLAUDE.md`, con su cita (H-O11).

    El repo declara sus reglas en el fichero que sus agentes leen; el vault
    no las conocía y por eso las decisiones del repo llegaban sin su
    fundamento. Cada regla conserva la cita de su origen: una norma sin
    fuente es una opinión con formato de norma.
    """
    reglas: List[Dict[str, str]] = []
    for nombre in ("AGENTS.md", "CLAUDE.md"):
        ruta = project_path / nombre
        if not ruta.exists():
            continue
        try:
            texto = ruta.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            emit_error("vault_onboard", "REQUIREMENT_CREATE_ERROR",
                       f"{nombre} no se pudo leer: {exc}")
            continue
        parrafos = _parrafos_normativos(texto)
        if not parrafos:
            continue
        _FUENTES_LEIDAS.add(nombre)
        for i, parrafo in enumerate(parrafos[:_TOPE_REQUISITOS_POR_FUENTE], 1):
            reglas.append({
                "titulo": _titulo_de_regla(parrafo),
                "descripcion": _sin_vineta(parrafo),
                "tipo": "constraint",
                "fuente": f"{nombre} — párrafo {i}",
            })
    return reglas


def _features_del_readme(project_path: Path, meta: Dict) -> List[Dict[str, str]]:
    """Las funcionalidades que el README declara, con su sección de origen."""
    headers = meta.get("readme_headers", [])
    feature_headers = [
        h
        for h in headers
        if re.search(r"feature|requirement|funcionalidad|funciones", h, re.I)
    ]
    if not feature_headers:
        return []
    readme = project_path / "README.md"
    if not readme.exists():
        return []
    full_text = readme.read_text(encoding="utf-8", errors="replace")
    features: List[Dict[str, str]] = []
    for fh in feature_headers[:2]:
        section_match = re.search(
            rf"^## {re.escape(fh)}\s*\n(.*?)(?=^## |\Z)",
            full_text,
            re.MULTILINE | re.DOTALL,
        )
        if not section_match:
            continue
        bullets = _RE_VAULT_ONBOARD_14.findall(section_match.group(1))
        for bullet in bullets[:10]:
            features.append({
                "titulo": _titulo_de_regla(bullet.rstrip("."), palabras=20),
                "descripcion": bullet.strip(),
                "tipo": "functional",
                "fuente": f"README.md — sección `## {fh}`",
            })
    return features


def _entorno_del_hijo() -> Dict[str, str]:
    """El entorno de un subproceso que tiene que trabajar en **este** vault.

    La variable no basta: cuando el onboarding se llama en proceso (la API,
    los tests), el vault está en un puntero y no en el entorno, y el hijo
    acabaría en otro vault —o en el sandbox— sin que nadie lo note.
    """
    return dict(os.environ, VAULT_ROOT=str(_raiz()), VAULT_STRICT_ROOT="1")


def _escribir_requisito(
    project: str, regla: Dict[str, str], dry_run: bool,
) -> Tuple[str, str]:
    """Manda el requisito a su dueño (`vault_requirement_save`).

    Por subproceso, como los fixes de `vault_standard_upgrade`: el requisito
    es de Autoría y este onboarding es de Ciclo de Vida, e importarlo sería un
    cruce de contexto por una escritura puntual. El dueño reserva el
    correlativo `REQ-NNN`, escribe el bloque de dominio y deja la nota en
    `14_Requirements/<proyecto>/`: una nota de requisito escrita a mano nace
    sin `req_id` y la auditoría la marca inválida (H-O15).
    """
    if dry_run:
        return "", "dry_run"
    scripts_dir = Path(__file__).resolve().parent
    cmd = [
        sys.executable, str(scripts_dir / "vault_requirement_save.py"),
        "--project", project,
        "--title", regla["titulo"],
        "--description", regla["descripcion"],
        "--type", regla["tipo"],
        "--priority", "must-have",
        "--source", regla["fuente"],
    ]
    import vault_subproceso

    try:
        corrida = vault_subproceso.ejecutar(
            cmd, cwd=str(scripts_dir), capture_output=True, timeout=120,
            env=_entorno_del_hijo())
    except Exception as exc:  # noqa: BLE001 - un requisito que no sale no tumba el onboard
        emit_error("vault_onboard", "REQUIREMENT_CREATE_ERROR",
                   f"vault_requirement_save no arrancó: {type(exc).__name__}: {exc}")
        return "", "failed"
    salida = (corrida.stdout or "").strip()
    if "{" not in salida:
        emit_error("vault_onboard", "REQUIREMENT_CREATE_ERROR",
                   f"vault_requirement_save no devolvió un sobre: {(corrida.stderr or '')[-300:]}")
        return "", "failed"
    try:
        sobre = json.loads(salida[salida.index("{"):])
    except json.JSONDecodeError as exc:
        emit_error("vault_onboard", "REQUIREMENT_CREATE_ERROR",
                   f"el sobre del requisito no se pudo leer: {exc}")
        return "", "failed"
    if not sobre.get("ok"):
        emit_error("vault_onboard", "REQUIREMENT_CREATE_ERROR",
                   str(sobre.get("message") or sobre.get("error_code") or "el requisito no se escribió"))
        return "", "failed"
    # El dueño dice si la nota se creó, se cambió o se quedó igual: una segunda
    # corrida que dice "creó" lo que ya estaba es una mentira (AP-37).
    accion = str(sobre.get("action") or "created")
    if accion == "unchanged":
        return str(sobre.get("path") or ""), "skipped"
    if accion == "updated":
        return str(sobre.get("path") or ""), "merged"
    return str(sobre.get("path") or ""), "created"


def _onboard_14_requirements(
    project: str, project_path: Path, meta: Dict, agent: str, dry_run: bool
) -> List[Tuple[str, str]]:
    """Los requisitos del proyecto: las reglas del repo y las features del README.

    Los escribe el dueño (`vault_requirement_save`); este paso decide *qué* es
    requisito y de dónde sale, no con qué forma se guarda.
    """
    results: List[Tuple[str, str]] = []
    reglas = _reglas_del_repo(project_path) + _features_del_readme(project_path, meta)
    for regla in reglas:
        # `_escribir_requisito` declara sus propios fallos; lo que se escape
        # es un error de programación y debe verse con traza, no tragarse.
        rel, accion = _escribir_requisito(project, regla, dry_run)
        if accion != "failed":
            results.append((rel, accion))
    return results


def _onboard_15_tests(
    project: str,
    project_path: Path,
    meta: Dict,
    agent: str,
    dry_run: bool,
    infra: Optional[Dict[str, Any]] = None,
) -> List[Tuple[str, str]]:
    relevant_exts = {
        ext for ext, lang in LANG_BY_EXT.items() if lang == meta.get("language", "")
    } or set(LANG_BY_EXT.keys())

    by_type: Dict[str, List[str]] = defaultdict(list)
    for f in project_path.rglob("*"):
        if not f.is_file() or f.suffix.lower() not in relevant_exts:
            continue
        if any(p in SKIP_DIRS for p in f.parts):
            continue
        rel = str(f.relative_to(project_path)).replace("\\", "/")
        ttype = clasificar_test(rel)
        if ttype is not None:
            by_type[ttype].append(rel)

    qa_tools = list((infra or {}).get("qa_tools") or [])
    if not by_type and not qa_tools:
        return []

    results = []
    for ttype, files in by_type.items():
        files_md = "\n".join(f"- `{f}`" for f in files[:20])
        body = f"""# {project} — Tests {ttype}

> Inventario generado por vault_onboard desde archivos de test detectados.

**Tipo:** {ttype}
**Archivos encontrados:** {len(files)}

## Archivos

{files_md}

## Para enriquecer

```bash
python scripts/vault_test_save.py --project {project} \\
  --title "Test suite {ttype}" --test_type {ttype} --description "..."
```
"""
        lead = (
            f"Inventario de los tests de tipo {ttype} del proyecto {project}: {len(files)} "
            "ficheros reconocidos como test por su nombre y su ubicación. "
            "Sirve para saber qué parte de la suite existe antes de cambiar el código. "
            "Se generó en el onboarding y no dice qué comportamiento verifica cada fichero."
        )
        results.append(
            _write(
                f"15_Tests/{ttype}",
                # El tipo va en el NOMBRE, no solo en la carpeta. Obsidian
                # resuelve `[[builderx-inventory]]` por nombre de fichero, así
                # que tres inventarios homónimos en `unit/`, `security/` y
                # `performance/` son tres notas que se hacen sombra: el enlace
                # cae en una cualquiera de las tres (AP-17).
                f"{_slug(project)}-{_slug(ttype)}-inventory.md",
                f"{project} — Tests {ttype}",
                ["test", ttype, project],
                {"agent": agent, "project": project, "test_type": ttype},
                body,
                dry_run,
                lead=lead,
                fuentes=f"Ficheros de test del repositorio ({len(files)}): "
                        + ", ".join(f"`{f}`" for f in files[:5]),
            )
        )

    if qa_tools:
        qa_md = "\n".join(f"- `{t}`" for t in sorted(qa_tools))
        body = f"""# {project} — Configuración QA y Quality Gates

> Configuración de pruebas, linters y hooks detectada en el repositorio por vault_onboard.

## Artefactos QA detectados ({len(qa_tools)})

{qa_md}

## Para registrar planes y reportes en 21_QA

```bash
python scripts/vault_qa_save.py --project {project} --type test-plan --title "Plan QA {project}" --description "..."
```
"""
        lead = (
            f"Configuración QA y controles de calidad del proyecto {project}: {len(qa_tools)} "
            f"ficheros de pruebas, cobertura o hooks detectados ({', '.join(sorted(qa_tools)[:4])}). "
            "Sirve de puente hacia el registro de eventos QA en `21_QA/` sin inventar resultados."
        )
        results.append(
            _write(
                "15_Tests/qa",
                f"{_slug(project)}-quality-gates.md",
                f"{project} — Configuración QA y Quality Gates",
                ["test", "qa", "quality-gates", project],
                {"agent": agent, "project": project, "test_type": "qa"},
                body,
                dry_run,
                lead=lead,
            )
        )

    return results


def _onboard_16_governance(
    project: str, meta: Dict, infra: Dict, agent: str, dry_run: bool
) -> List[Tuple[str, str]]:
    """Baseline de gobernanza: lo que el repo revela, no lo que debería tener.

    La nota afirma hechos comprobables —si hay CI, si hay secretos declarados en
    infra, qué dependencias entran— y nombra explícitamente lo que NO se sabe.
    Decir "no consta quién revisa esto" es información; rellenarlo con un
    `_Pendiente_` no lo es, y por eso lo segundo no se escribe (AP-45).
    """
    hechos = []
    if infra.get("files"):
        hechos.append(
            f"- Infraestructura declarada en el repo: {', '.join(sorted(infra['files'])[:6])}"
        )
    if infra.get("envs"):
        hechos.append(
            f"- {len(infra['envs'])} variables de entorno referenciadas por el código"
        )
    if meta.get("all_deps"):
        hechos.append(
            f"- {len(meta['all_deps'])} dependencias de terceros entran en el producto"
        )
    if meta.get("license"):
        hechos.append(f"- Licencia declarada: {meta['license']}")
    if not hechos:
        return []

    body = f"""# {project} — Baseline de gobernanza

> Levantado por vault_onboard leyendo el repositorio. Son hechos observados,
> no una evaluación: nadie ha revisado este proyecto todavía.

## Lo que consta en el repositorio

{chr(10).join(hechos)}

## Lo que no consta

Ninguna de estas cosas está escrita en el proyecto, y por eso no hay nota que
las afirme: quién es responsable del sistema, qué datos personales trata, con
qué criterio se aceptan dependencias nuevas, y qué decisiones toma un modelo
sin revisión humana.

Son las cuatro preguntas que un baseline ISO/IEC 42001 abre. Responderlas es
trabajo de una persona, no de un escáner.

## Para enriquecer

```bash
python scripts/vault_ai_decision.py --project {project} \\
  --title "<decisión>" --decision_type architecture
python scripts/vault_privacy_save.py --project {project} --title "<tratamiento>"
```
"""
    lead = (
        f"Baseline de gobernanza del proyecto [[{_slug(project)}-overview]]: {len(hechos)} "
        "hechos que el repositorio permite comprobar sobre su infraestructura, sus "
        "dependencias y su licencia, y las cuatro preguntas que deja sin responder. "
        "Es el punto de partida de una revisión de gobernanza, no una evaluación. "
        "Se levantó en el onboarding leyendo el repositorio y nadie lo ha revisado todavía."
    )
    return [
        _write(
            "16_AI_Governance",
            f"{_slug(project)}-baseline.md",
            f"{project} — Baseline de gobernanza",
            ["governance", "baseline", project],
            {"agent": agent, "project": project, "cia_integrity": "high"},
            body,
            dry_run,
            lead=lead,
        )
    ]


def _onboard_17_preferences(
    project: str, meta: Dict, agent: str, dry_run: bool
) -> List[Tuple[str, str]]:
    """Contexto estable del proyecto: lo que un agente debe saber sin preguntar.

    Solo se escriben las preferencias que el repositorio DEMUESTRA —el lenguaje
    que domina, el gestor de paquetes que hay— porque una preferencia inventada
    dirige el trabajo futuro hacia donde nadie decidió que fuera.
    """
    lineas = []
    if meta.get("language"):
        lineas.append(
            f"- El código de este proyecto se escribe en **{meta['language']}**. "
            "Se deduce de la extensión mayoritaria de los ficheros fuente."
        )
    if meta.get("framework"):
        lineas.append(f"- El framework en uso es **{meta['framework']}**.")
    if meta.get("package_manager"):
        lineas.append(
            f"- El gestor de paquetes es **{meta['package_manager']}**, "
            "declarado por el lockfile presente en el repositorio."
        )
    if meta.get("runtime"):
        lineas.append(f"- El runtime declarado es **{meta['runtime']}**.")
    if meta.get("conventions"):
        convs = ", ".join(f"`{c}`" for c in meta["conventions"][:8])
        lineas.append(f"- El repositorio declara archivos de convención/reglas: {convs}.")
    if not lineas:
        return []

    body = f"""# {project} — Contexto estable

> Preferencias deducidas del repositorio por vault_onboard. Cada una tiene una
> evidencia detrás; lo que el repo no demuestra, no está aquí.

## Qué asumir al trabajar en este proyecto

{chr(10).join(lineas)}

## Cómo cambiarlas

Estas notas las lee `vault_context_pack` al armar el contexto de una sesión, así
que una preferencia equivocada se propaga a todo lo que venga después.

```bash
python scripts/vault_preferences.py --set --title "<preferencia>" \\
  --statement "..." --strength should
```
"""
    nombres = {"language": "el lenguaje", "framework": "el framework",
               "package_manager": "el gestor de paquetes", "runtime": "el runtime"}
    deducidas = [v for k, v in nombres.items() if meta.get(k)]
    lead = (
        f"Contexto estable del proyecto {project}: {len(lineas)} preferencias que el "
        f"repositorio demuestra, sobre {', '.join(deducidas)}. "
        "vault_context_pack lee esta nota al armar el contexto de una sesión, así que lo "
        "que dice orienta el trabajo que venga después. "
        "Se dedujo en el onboarding y cada preferencia tiene una evidencia en el repositorio."
    )
    return [
        _write(
            "17_Preferences",
            f"{_slug(project)}-contexto.md",
            f"{project} — Contexto estable",
            ["preference", "context", project],
            {"agent": agent, "project": project, "strength": "should"},
            body,
            dry_run,
            lead=lead,
        )
    ]


# ── Index update ──────────────────────────────────────────────────────────────

#: Andamio de vault_init: los primers llevan `00-<seccion>-primer.md`.
#: Compilado una vez fuera del bucle (el guard de regex en bucles lo exige).
_PRIMER_DE_INIT = re.compile(r"00-.+-primer")


#: Secciones donde el esqueleto NO aterriza aunque el vault las deje vacias.
#: 00_System y 99_Index tienen dueno que crea estructura e indices
#: (vault_init / vault_reindex); 14_Requirements exige contrato de requisito
#: en cada nota de la seccion: un placeholder sin contrato rompia el censo y
#: vault_requirement_save fallaba INDEX_STALE (bug del 2026-12-07, vault dev).
_SECCIONES_SIN_ESQUELETO = frozenset({"00_System", "99_Index", "14_Requirements"})


def _seccion_con_notas(raiz: Path, folder: str) -> bool:
    """¿Tiene la sección contenido del proyecto, más allá del andamio?

    El andamio de vault_init no cuenta: `index.md` es navegación que se
    regenera, y los primers (`00-<seccion>-primer.md`) son boilerplate
    genérico de sección - justo lo que el onboarding de un proyecto no debe
    dar por contenido. En un vault brownfield una sección puede quedar sin
    notas en esta pasada y seguir teniendo notas reales de antes: esas sí
    cuentan, porque el vacío que importa es el del vault, no el de la corrida.
    """
    d = raiz / folder
    if not d.is_dir():
        return False
    for p in d.rglob("*.md"):
        if p.name.lower() == "index.md":
            continue
        if _PRIMER_DE_INIT.fullmatch(p.stem):
            continue
        return True
    return False


def _esqueleto_body(
    project: str,
    folder: str,
    resolved_mode: str,
    lenguaje: str,
    n_modulos: int,
    n_fases: int,
    slug: str,
    raiz: Optional[Path] = None,
) -> str:
    """Cuerpo de una nota esqueleto: registro + hechos del escaneo + dueño.

    Nada de boilerplate: la descripción de la sección sale del registro
    (`vault_registry`, con `raiz` para leer la de una sección propia), los
    comandos de su `tool_hint`, y el estado que se cuenta es el que esta
    corrida midió. Lo único que la nota no tiene es contenido verificado, y
    lo dice dos veces: `status: stub` y la sección de cierre.
    """
    descripcion = section_description(folder, raiz)
    herramienta = section_tool_hint(folder)
    motivo = _SECCIONES_NO_POBLADAS.get(folder)
    lineas = [
        "## Para que existe esta seccion",
        "",
        descripcion,
        "",
        "## Lo que el escaneo sabe del proyecto",
        "",
        f"Proyecto [[{slug}-overview]] onboardado en modo {resolved_mode}.",
        f"Lenguaje detectado: {lenguaje}.",
        f"Modulos mapeados para 11_Code: {n_modulos}.",
        f"Fases de historia reconstruidas: {n_fases}.",
        "",
        "## Que falta aqui y quien lo escribe",
        "",
    ]
    if motivo:
        lineas.append(f"Esta seccion no la puebla el onboarding: {motivo}.")
    else:
        lineas.append(
            "Los builders del onboarding no encontraron evidencia suficiente "
            "para escribir aqui en esta corrida (AP-45): sin evidencia no hay "
            "nota, y el hueco declarado es informacion."
        )
    if herramienta:
        lineas.append(f"Herramienta que la puebla: `{herramienta}`.")
    lineas += [
        "",
        "## Siguiente paso",
        "",
        "Enriquecer esta nota antes del plazo declarado (`expand_by`) o dejar "
        "que la herramienta dueña escriba la nota real. El esqueleto declara "
        "el hueco, no lo tapa: nace `stub`, nadie debe citarlo como contenido "
        "verificado y `vault_audit` lo reporta mientras siga sin enriquecer.",
    ]
    return "\n".join(lineas) + "\n"


def _onboard_esqueleto(
    project: str,
    meta: Dict[str, Any],
    modules: List[Dict[str, Any]],
    phases: List[Dict[str, Any]],
    resolved_mode: str,
    agent: str,
    dry_run: bool,
) -> Tuple[List[Tuple[str, str]], Dict[str, Any]]:
    """--esqueleto: una nota por sección que quedaría sin ninguna.

    El gate AP-45 (`_write`) salta toda nota sin nada que afirmar y, sobre un
    proyecto pobre, eso deja secciones enteras vacías: el onboard "no genera
    nada". El esqueleto es la salida opt-in y honesta: cada nota declara para
    qué existe la sección (descripción del registro), lo que el escaneo SÍ
    sabe del proyecto, quién es la herramienta que la puebla y el plazo
    (`expand_by`). Nace `stub` con `document_shape: esquema`; no finge
    cobertura: la ausencia declarada es información, el stub que la tapa no
    (AP-45).

    00_System, 99_Index y 14_Requirements no reciben esqueleto aunque estén
    vacías: los dos primeros tienen dueño que crea estructura e índices
    (vault_init / vault_reindex) y el tercero exige contrato de requisito en
    cada nota (su censo rompía INDEX_STALE con un placeholder). El resto de
    secciones dirigidas por eventos (12, 18-21) SÍ reciben esqueleto: ahí la nota que
    dice "esto lo escribe vault_bug_save cuando ocurra" es exactamente lo que
    quien abre el vault necesita saber.

    Devuelve (pares para `_record`, resumen para el envelope).
    """
    raiz = _raiz()
    slug = _slug(project)
    lenguaje = meta.get("language") or "no detectado (--lang lo indica)"
    resumen: Dict[str, Any] = {
        "escritas": [],
        "cubiertas": {},
        "pendientes_por_dueno": {},
    }
    pares: List[Tuple[str, str]] = []
    # AP-57: las secciones de ESTE vault (estandar activo + propias activas),
    # no la lista fija del estandar: una seccion propia del vault merece
    # esqueleto igual que una estandar, y una deshabilitada no admite escritura.
    for folder in secciones_activas_del_vault(raiz):
        if _seccion_con_notas(raiz, folder):
            resumen["cubiertas"][folder] = "con_notas"
            continue
        if folder in _SECCIONES_SIN_ESQUELETO:
            # Secciones donde un placeholder hace dano. 00_System y 99_Index
            # tienen dueno que crea estructura e indices; 14_Requirements
            # exige contrato de requisito en cada nota de la seccion y un
            # placeholder sin contrato rompia el censo (vault_requirement_save
            # fallaba INDEX_STALE; bug del 2026-12-07 en el vault dev).
            motivo = _SECCIONES_NO_POBLADAS.get(folder) or (
                "se puebla con vault_requirement_save; su censo exige contrato "
                "de requisito en cada nota de la seccion, asi que no recibe "
                "placeholder"
            )
            resumen["pendientes_por_dueno"][folder] = motivo
            continue
        nombre = section_name(folder) or folder
        body = _esqueleto_body(project, folder, resolved_mode, lenguaje,
                               len(modules), len(phases), slug, raiz)
        lead = (
            f"Esqueleto declarado por el onboarding para {nombre}: la seccion "
            f"quedo sin notas y esta nota dice que hace falta, quien la escribe "
            f"y para cuando. Proyecto [[{slug}-overview]]. Nace `stub` con "
            "`expand_by`; no cuenta como contenido verificado."
        )
        pares.append(
            _write(
                folder,
                f"{slug}-esqueleto.md",
                # El codigo de seccion al final, tras un separador, es lo que
                # AP-17 usa para distinguir dos esqueletos del mismo proyecto
                # (`_separar_sufijo_seccion` exige que el prefijo acabe en
                # guion o dos puntos): sin el, "Bugs" y "QA" superan el 85% de
                # similitud y se reportan como sombra canonica.
                f"{project} - Esqueleto - {folder}",
                ["onboarding", "esqueleto", project],
                {
                    "agent": agent,
                    "project": project,
                    # Una seccion propia sin tipos declarados no tiene entrada
                    # en tipo_por_carpeta: sin fallback la nota naceria sin
                    # `type` y el write path la rechazaria.
                    "type": tipo_por_carpeta(folder) or "note",
                    "document_shape": "esquema",
                    "esqueleto": "pendiente_de_enriquecer",
                    # E-08: los hechos que cita son reales, pero la nota como
                    # conjunto es andamiaje sin verificar - nunca mas
                    # confianza que la que el estado `stub` declara.
                    "confidence": "media",
                },
                body,
                dry_run,
                lead=lead,
            )
        )
        resumen["escritas"].append(f"{folder}/{slug}-esqueleto.md")
    return pares, resumen


def _indices_previstos(sections: List[str]) -> List[str]:
    """Lo que un dry-run publicaría: los `index.md` de las secciones pobladas.

    Hasta v41.28 esta función tenía una rama de escritura que importaba
    `vault_section_index`; esa rama era **inalcanzable** -el único llamador
    pasaba `dry_run=True` y la función regresaba antes del import-, así que
    `vault_onboard` cargaba una tool de Índices solo para una lista. El camino
    real de reconstrucción es `vault_reindex` (paso 5b), que ya regenera todas
    las secciones y el maestro. El import se retira y el cruce desaparece.
    """
    return [f"{s}/index.md" for s in sections]


# ── Main ──────────────────────────────────────────────────────────────────────


def _registrar_y_enlazar(project: str, project_path: Path, dry_run: bool, agent: str,
                         skip: set, warnings: List[str]) -> Dict[str, Any]:
    """QA-FL-13: the onboarded project ends registered and linked to its repo.

    The onboard wrote `01_Projects/<project>/overview.md` and stopped there: no
    card and no local link, so the session protocol's next step
    (`vault_drift_detect --project <slug> --mode snapshot`) failed with
    `MISSING_REQUIRED_ARG`. Registration and link go through the kernel owners
    that `vault_project --add` and `--link` also use
    (`proyectos.registrar_en`, `proyectos.enlazar_en`), never a second
    implementation. A refusal (an alias that belongs to another project) does
    not undo the onboard: it is reported here and in `warnings`.
    """
    slug = slugify_strict(project)
    if "01" in skip:
        return {"project": slug, "skipped": True,
                "reason": "01_Projects omitida por --skip: ni ficha ni enlace"}
    if dry_run:
        ficha = _raiz() / proyectos.CARPETA_PROYECTOS / slug / proyectos.FICHA
        return {"project": slug, "dry_run": True,
                "would_register": not ficha.is_file(), "would_link": str(project_path)}
    try:
        alta = proyectos.registrar_en(_raiz(), project, project, [], "in-progress",
                                      agente=agent, ahora=utcnow(), cia=cia_por_defecto(),
                                      escribir=atomic_write_text)
    except (ValueError, FalloDeDominio) as exc:
        codigo = getattr(exc, "causa", None) or type(exc).__name__
        warnings.append(
            f"El proyecto no se registró ({codigo}): {exc} Registrarlo con "
            f"vault_project --add y enlazarlo con vault_project --link antes de "
            f"vault_drift_detect.")
        return {"project": slug, "registered": None, "linked": False, "error": str(exc)}
    try:
        enlace = proyectos.enlazar_en(
            _raiz(), alta["project"], project_path,
            git=lambda ruta, *args: _run_git(ruta, list(args)),
            escribir=atomic_write_text,
            escribir_crudo=lambda ruta, texto: atomic_write_text(ruta, texto, sanitize=False),
            escribir_json=atomic_write_json, leer_puntero=leer_puntero)
    except ValueError as exc:
        warnings.append(
            f"El repositorio no se enlazó: {exc} Enlazarlo con vault_project --link "
            f"{alta['project']} --path <repo>.")
        return {"project": alta["project"], "registered": alta["action"],
                "ficha": alta["ficha"], "linked": False, "error": str(exc)}
    return {"project": alta["project"], "registered": alta["action"],
            "ficha": alta["ficha"], "linked": True, "file": enlace["file"]}


_MODOS_ONBOARDING = ("auto", "greenfield", "brownfield")


def _checklist_greenfield(project: str, language: str = "") -> List[Dict[str, str]]:
    """Guía ordenada por capas para arrancar un proyecto Greenfield sin inventar notas (AP-45)."""
    slug = _slug(project)
    return [
        {
            "layer": "0. Gobierno y preferencias",
            "sections": "00_System, 01_Projects, 16_AI_Governance, 17_Preferences",
            "action": f"Definir stack/reglas `must` y `should` con `vault_preferences --set` y alcance en `01_Projects/{slug}/overview.md`.",
        },
        {
            "layer": "1. Requisitos y lógica de negocio (PAT-10)",
            "sections": "14_Requirements, 07_Knowledge, 13_Flows, 05_Patterns",
            "action": (
                f"Registrar requisitos semilla (`vault_requirement_save --project {slug}`) y revisar "
                "qué operaciones universales aplican: auth, rule, lifecycle, workflow, transform, event, integration, query."
            ),
        },
        {
            "layer": "2. Decisiones, arquitectura e infraestructura",
            "sections": "03_Decisions, 06_Diagrams, 09_Infrastructure, 08_Runbooks",
            "action": (
                f"Documentar ADR-001 de stack (`vault_write --folder 03_Decisions`), "
                f"diagrama inicial (`vault_diagram_save --project {slug}`) e infraestructura objetivo (`vault_infra_save`)."
            ),
        },
        {
            "layer": "3. Calidad, QA y cierre",
            "sections": "15_Tests, 21_QA, 99_Index",
            "action": (
                f"Registrar plan QA inicial (`vault_qa_save --project {slug}`), "
                f"tomar snapshot base (`vault_drift_detect --project {slug} --mode snapshot`) y correr `vault_audit`."
            ),
        },
    ]


#: Umbral de la detección `auto`: un proyecto con más commits que esto, o con
#: algún módulo mapeado, ya tiene historia que documentar y es brownfield.
_GREENFIELD_MAX_COMMITS = 2


def _resolver_modo(mode: str, project: str, module_count: int,
                   history: Dict[str, Any]) -> Dict[str, Any]:
    """Resuelve greenfield/brownfield y deja dicho **por qué**.

    Antes el modo salía sin motivo: un `auto` que devolvía `brownfield` sobre un
    repo casi vacío no dejaba ver qué evidencia lo decidió, y un modo forzado
    que contradecía al proyecto (greenfield sobre 600 commits) se aceptaba en
    silencio. Las dos cosas son información que el agente necesita para elegir
    la guía correcta.
    """
    commits = int(history.get("total_commits", 0) or 0)
    overview_previo = (_raiz() / "01_Projects" / _slug(project) / "overview.md").is_file()
    evidencia = {
        "modules_mapped": module_count,
        "commits": commits,
        "is_git": bool(history.get("is_git", False)),
        "prior_overview": overview_previo,
    }
    sugiere_greenfield = (not overview_previo and module_count == 0
                          and commits <= _GREENFIELD_MAX_COMMITS)
    sugerido = "greenfield" if sugiere_greenfield else "brownfield"
    if sugiere_greenfield:
        motivo = (f"sin módulos mapeados, {commits} commit(s) (<= {_GREENFIELD_MAX_COMMITS}) "
                  "y sin overview previo en el vault")
    else:
        razones = []
        if module_count:
            razones.append(f"{module_count} módulo(s) mapeado(s)")
        if commits > _GREENFIELD_MAX_COMMITS:
            razones.append(f"{commits} commits")
        if overview_previo:
            razones.append("overview previo en el vault")
        motivo = ", ".join(razones)
    resuelto = sugerido if mode == "auto" else mode
    return {
        "requested": mode,
        "resolved": resuelto,
        "suggested_by_evidence": sugerido,
        "reason": motivo,
        "forced": mode != "auto",
        "evidence": evidencia,
        "contradicts_evidence": resuelto != sugerido,
    }


def _plan_de_sanacion_compacto(prior_overview: bool, resolved_mode: str) -> Dict[str, Any]:
    """El plan de sanación medido, integrado en el envelope en vez de citado en texto.

    Solo tiene sentido en brownfield sobre un vault que ya tenía notas del
    proyecto: es el contenido previo —escrito por otra corrida, otra persona u
    otro estándar— el que puede traer deuda que el onboard no ve. En cualquier
    otro caso no se mide (el plan corre audit y normas sobre todo el vault, que
    no es gratis) y se dice por qué, en vez de omitir la clave.

    `plan_de_sanacion` es read-only de principio a fin y restaura la raíz del
    proceso. Si falla, el fallo va a `degraded[]` y `ran` queda en False con el
    error: un plan que no se pudo medir no es un vault limpio (AP-51).
    """
    if resolved_mode != "brownfield":
        return {"ran": False, "reason": "solo se mide en brownfield"}
    if not prior_overview:
        return {"ran": False,
                "reason": "el vault no tenía notas previas del proyecto: no hay contenido ajeno que sanar"}
    try:
        from vault.ciclo_de_vida.sanacion import plan_de_sanacion

        plan = plan_de_sanacion(_raiz())
    except Exception as exc:  # noqa: BLE001 — se registra en degraded[], no se traga
        _registrar_degradacion("sanacion_plan", exc)
        return {"ran": False, "reason": "el plan de sanación falló; ver degraded[]",
                "error": f"{type(exc).__name__}: {exc}"}
    fases = plan.get("phases") or []
    return {
        "ran": True,
        "writes": False,
        "phases_apply": list(plan.get("phases_apply") or []),
        "phases_unknown": list(plan.get("phases_unknown") or []),
        "next": plan.get("next", ""),
        "phases": [
            {k: f.get(k) for k in ("phase", "title", "tool", "verdict")}
            for f in fases if f.get("verdict") in ("applies", "unknown")
        ],
        "full_plan": "vault_sanacion  # las 12 fases con evidencia y medidas",
    }


def _checklist_brownfield(project: str, *, deep_ast: bool, post_check: bool,
                          phases: int, prior_overview: bool,
                          sin_evidencia: int, degradados: int,
                          sanacion: Optional[Dict[str, Any]] = None) -> List[Dict[str, str]]:
    """Contraparte de `_checklist_greenfield`: qué falta tras poblar desde código e historia.

    En brownfield el onboard afirma cosas sobre un proyecto que ya existe; la
    guía empieza por revisar esas afirmaciones (AP-45) y termina fijando la
    línea base contra la que medir deriva. Cada paso depende de lo que esta
    corrida hizo o no hizo, para no recomendar lo que ya está hecho.
    """
    slug = _slug(project)
    revisar = []
    if degradados:
        revisar.append(f"{degradados} paso(s) en `degraded[]` (no se pudo leer, no es ausencia)")
    if sin_evidencia:
        revisar.append(f"{sin_evidencia} nota(s) en `skipped_no_evidence[]` para escribir a mano")
    gobierno_previo = (
        "El vault ya tenía notas de este proyecto: correr el plan de sanación "
        "(`vault_sanacion`, nada se borra) y consolidar banderas y contradicciones "
        "(`vault_propagate --curate-plan`) antes de seguir escribiendo."
    )
    if sanacion and sanacion.get("ran"):
        aplican = sanacion.get("phases_apply") or []
        desconocidas = sanacion.get("phases_unknown") or []
        gobierno_previo = (
            "El vault ya tenía notas de este proyecto. Plan de sanación medido en "
            "`sanacion_plan`: "
            + (f"aplican las fases {', '.join(map(str, aplican))} ({sanacion.get('next', '')})"
               if aplican else "ninguna fase con deuda medible")
            + (f"; sin medir: {', '.join(map(str, desconocidas))}" if desconocidas else "")
            + ". `vault_sanacion` da la evidencia de cada fase; nada se borra. Consolidar banderas y contradicciones "
            "(`vault_propagate --curate-plan`) antes de seguir escribiendo."
        )
    return [
        {
            "layer": "0. Verificar lo que el onboard afirma",
            "sections": "01_Projects, 11_Code",
            "action": (
                (("Revisar " + "; ".join(revisar) + ". ") if revisar else "")
                + f"Enriquecer `01_Projects/{slug}/overview.md` con `vault_project_overview --project {slug}` "
                f"y los módulos clave con `vault_code_module --project {slug} --file_path <ruta>`."
            ),
        },
        {
            "layer": "1. Lógica de negocio desde el código (PAT-10)",
            "sections": "05_Patterns, 13_Flows, 14_Requirements",
            "action": (
                "Revisar patrones y flujos detectados y convertir reglas implícitas en requisitos "
                f"(`vault_requirement_save --project {slug}`)."
                if deep_ast else
                "Repetir con `--deep-ast` para detectar patrones y flujos de valor; sin él "
                "05_Patterns y 13_Flows quedan sin la evidencia del AST."
            ),
        },
        {
            "layer": "2. Decisiones desde la historia",
            "sections": "03_Decisions",
            "action": (
                f"Se reconstruyeron {phases} fase(s) de desarrollo: registrar como ADR retroactivo "
                "(`vault_write --folder 03_Decisions`) cada decisión de stack o arquitectura que "
                "explique un cambio de fase, con responsable humano (AP-64)."
                if phases else
                "Sin fases reconstruidas (sin git o `--no-git`): registrar a mano los ADR de stack "
                "y arquitectura vigentes (`vault_write --folder 03_Decisions`, AP-64)."
            ),
        },
        {
            "layer": "3. Gobierno del contenido previo",
            "sections": "00_System, 16_AI_Governance, 17_Preferences",
            "action": (
                gobierno_previo
                if prior_overview else
                "Fijar stack y reglas `must`/`should` observadas en el código con "
                "`vault_preferences --set`."
            ),
        },
        {
            "layer": "4. Línea base y deriva",
            "sections": "15_Tests, 21_QA, 99_Index",
            "action": (
                "El post-check ya corrió audit y snapshot: atacar `toReach100` del audit."
                if post_check else
                f"Correr `vault_audit` y tomar la línea base con "
                f"`vault_drift_detect --project {slug} --mode snapshot` (o repetir con `--post-check`)."
            ),
        },
    ]


def _ejecutar_post_check(project: str, linked: bool) -> Dict[str, Any]:
    """Ejecuta audit + snapshot de drift en subproceso aislado (0 cruces nuevos)."""
    env = {**os.environ, "VAULT_ROOT": str(_raiz())}
    salida: Dict[str, Any] = {}
    scripts_dir = Path(__file__).resolve().parent

    try:
        p_audit = subprocess.run(
            [sys.executable, str(scripts_dir / "vault_audit.py")],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            env=env,
            timeout=120,
        )
        if p_audit.returncode == 0 and "{" in p_audit.stdout:
            data = json.loads(p_audit.stdout[p_audit.stdout.index("{"):])
            salida["audit"] = {
                "ok": bool(data.get("ok")),
                "healthScore": data.get("healthScore"),
                "healthIndex": data.get("healthIndex"),
                "toReach100": (data.get("toReach100") or {}).get("summary"),
            }
        else:
            salida["audit"] = {"ok": False, "exit_code": p_audit.returncode}
    except Exception as exc:
        salida["audit"] = emit_error(
            "vault_onboard", "UNEXPECTED_ERROR", f"post_check audit: {type(exc).__name__}: {exc}", exception=exc
        )

    if linked:
        try:
            p_drift = subprocess.run(
                [
                    sys.executable,
                    str(scripts_dir / "vault_drift_detect.py"),
                    "--project",
                    _slug(project),
                    "--mode",
                    "snapshot",
                ],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                env=env,
                timeout=60,
            )
            if p_drift.returncode == 0 and "{" in p_drift.stdout:
                d_data = json.loads(p_drift.stdout[p_drift.stdout.index("{"):])
                salida["drift_snapshot"] = {
                    "ok": bool(d_data.get("ok")),
                    "mode": "snapshot",
                }
            else:
                salida["drift_snapshot"] = {"ok": False, "exit_code": p_drift.returncode}
        except Exception as exc:
            salida["drift_snapshot"] = emit_error(
                "vault_onboard", "UNEXPECTED_ERROR", f"post_check drift: {type(exc).__name__}: {exc}", exception=exc
            )
    else:
        salida["drift_snapshot"] = {"ok": False, "skipped": "proyecto no enlazado"}

    return salida


@_aislar_contexto
def vault_onboard(
    project: str,
    path: str,
    depth: Optional[int] = None,
    max_modules: int = 20,
    lang_hint: Optional[str] = None,
    dry_run: bool = False,
    agent: str = "claude",
    skip: Optional[List[str]] = None,
    git_phases: int = 8,
    max_commits: int = 500,
    no_git: bool = False,
    mode: str = "auto",
    deep_ast: bool = False,
    post_check: bool = False,
    esqueleto: bool = False,
) -> Dict[str, Any]:
    if mode not in _MODOS_ONBOARDING:
        return emit_error(
            "vault_onboard",
            "INVALID_INPUT",
            f"Modo de onboarding invalido: {mode!r}. Validos: {list(_MODOS_ONBOARDING)}",
        )
    project_path = Path(path).resolve()
    if not project_path.exists():
        return {
            **emit_error("vault_onboard", "FOLDER_NOT_FOUND",
                         f"project path no encontrado: {project_path}"),
            "path": str(project_path),
        }

    skip = set(skip or [])
    warnings: List[str] = []
    contexto = _CONTEXTO_ONBOARD.get()
    assert contexto is not None
    contexto["proyecto"] = project
    sha = _run_git(project_path, ["rev-parse", "--short", "HEAD"]) if not no_git else None
    contexto["sha"] = (sha or "").strip() or "sin commit"
    _SIN_EVIDENCIA.clear()
    _OMITIDAS_POR_POLITICA.clear()
    _DETECCION_DEGRADADA.clear()  # por onboarding, no por proceso
    created: Dict[str, Any] = {}
    # BF-03 (brownfield, 2026-11-19): a note left as it was is not "created".
    # A second run listed every existing note under `created` while
    # `indexes_skipped` said nothing was written (AP-37). `created` holds what
    # was created, merged or (dry run) planned; the rest goes to `unchanged`.
    unchanged: Dict[str, Any] = {}
    acciones_por_seccion: Dict[str, List[str]] = {}
    merge_stats = {"created": 0, "merged": 0, "skipped": 0, "dry_run": 0}

    def _acumular(destino: Dict[str, Any], key: str, paths: List[str]) -> None:
        if not paths:
            return
        if key in destino and isinstance(destino[key], list):
            destino[key].extend(paths)
        elif key in destino:
            destino[key] = [destino[key]] + paths
        else:
            destino[key] = paths if len(paths) > 1 else paths[0]

    def _record(pairs: List[Tuple[str, str]], key: str) -> None:
        escritas, intactas = [], []
        for rel, action in pairs:
            merge_stats[action] = merge_stats.get(action, 0) + 1
            (intactas if action == "skipped" else escritas).append(rel)
            seccion = rel.replace("\\", "/").split("/", 1)[0]
            acciones_por_seccion.setdefault(seccion, []).append(action)
        _acumular(created, key, escritas)
        _acumular(unchanged, key, intactas)

    # 1. Discover meta
    meta = _detect_project_meta(project_path, lang_hint)
    language = meta.get("language", "")
    if not language:
        warnings.append("Lenguaje no detectado — usa --lang para indicarlo")

    # ¿El README habla de este proyecto? No siempre: un repo puede llevar en la
    # raíz el README de otra cosa (una copia propagada, una plantilla sin
    # renombrar). No se puede decidir automáticamente cuál es el bueno, pero sí
    # se puede decir que no cuadran — y eso basta, porque de ese fichero salen
    # la descripción del overview y las notas de 07_Knowledge.
    if _README_H1:
        h1 = _README_H1[0]
        if _es_readme_del_estandar(h1, project):
            # FLAG-010: el README de la raíz es una copia del de este estándar
            # (el caso de BuilderX). Ese sí se sabe ajeno: no describe el
            # proyecto, así que no se usa para la descripción ni para los
            # conceptos de 07_Knowledge. Mejor sin conceptos que con los del
            # estándar presentados como del proyecto.
            meta["readme_excerpt"], meta["readme_headers"] = "", []
            warnings.append(
                f"El README de la raíz se titula «{h1}»: es una copia del README "
                "del estándar, no del proyecto. No se usa para la descripción ni "
                "para 07_Knowledge; escribe un README propio y re-ejecuta."
            )
        elif normalize_stem(project) not in normalize_stem(h1) and normalize_stem(
            h1
        ) not in normalize_stem(project):
            warnings.append(
                f"El README de la raíz se titula «{h1}», que no se parece a "
                f"«{project}». La descripción y las notas de 07_Knowledge salen "
                "de ese fichero: si describe otro proyecto, revísalas antes de "
                "darlas por buenas."
            )

    # 2. History
    if no_git:
        history = _extract_file_history(project_path)
    else:
        history = _extract_git_history(project_path, max_commits)
        if not history.get("is_git"):
            history = _extract_file_history(project_path)
            warnings.append(
                "No es un repo git — usando mtime de archivos para el historial"
            )

    # El tope de lectura de historia deja de ser silencioso: si la ventana se
    # truncó, `phases_detected` describe la ventana y no el proyecto, y eso hay
    # que decirlo donde el usuario lo lee.
    warnings.extend(history.get("warnings", []))

    phases = _detect_phases(history, max_phases=git_phases)

    # 3. Scan modules
    module_scan: Dict[str, Any] = {}
    # E-04: sin `--depth` explícito se empieza en 3 y se baja mientras queden
    # cupos libres y código más hondo; con `--depth` se respeta y se avisa.
    depth_auto = depth is None
    depth = _PROFUNDIDAD_INICIAL if depth_auto else depth
    modules = _scan_modules(project_path, depth, language, max_modules, module_scan)
    while (depth_auto and module_scan.get("beyond_depth")
           and len(modules) < max_modules and depth < _PROFUNDIDAD_MAXIMA):
        depth += 1
        module_scan = {}
        modules = _scan_modules(project_path, depth, language, max_modules, module_scan)
    module_scan["depth_mode"] = "auto" if depth_auto else "explicit"
    if module_scan.get("beyond_depth"):
        warnings.append(
            f"{module_scan['beyond_depth']} ficheros de código quedan bajo --depth {depth} "
            f"y no se mapearon (p. ej. {', '.join(module_scan['beyond_depth_sample'][:2])}); "
            "subir --depth para incluirlos"
        )
    if module_scan.get("truncated_by_max_modules"):
        warnings.append(
            f"{module_scan['truncated_by_max_modules']} módulos candidatos quedaron fuera por "
            f"--max-modules {max_modules}"
        )
    if module_scan.get("toolkit_copies_skipped"):
        warnings.append(
            "Copias del toolkit del vault excluidas del mapa de código: "
            + ", ".join(module_scan["toolkit_copies_skipped"])
        )
    infra = _detect_infra(project_path)

    # Resolver modo real (greenfield vs brownfield), con su motivo. El overview
    # previo se mide ANTES de poblar: después siempre existiría.
    mode_resolution = _resolver_modo(mode, project, len(modules), history)
    resolved_mode = mode_resolution["resolved"]
    if mode_resolution["contradicts_evidence"]:
        warnings.append(
            f"--mode {mode} contradice la evidencia del proyecto, que indica "
            f"{mode_resolution['suggested_by_evidence']} ({mode_resolution['reason']})"
        )

    ast_summary: Optional[Dict[str, Any]] = None
    scan_ast: Optional[Dict[str, Any]] = None
    pat_ast: Optional[Dict[str, Any]] = None
    if deep_ast:
        scan_ast = features_y_flujos.detectar_features_y_flujos(project_path)
        pat_ast = patrones_diseno.detectar_patrones(project_path)
        ast_summary = {
            "pattern": "PAT-10",
            "patterns_detected": pat_ast.get("total_patterns", 0),
            "features_detected": scan_ast.get("features_count", 0),
            "flows_detected": scan_ast.get("flows_count", 0),
            "summary_by_operation": scan_ast.get("summary_by_operation", {}),
        }

    # 4. Apply section strategies
    # AP-47: el onboard es el escritor masivo por antonomasia — cada sección
    # que pobla dispara varias notas, y sin lote cada una regenera índice de
    # sección, grafo y escaneo de secretos por su cuenta. Dentro del lote se
    # apuntan y, al cerrar, cada sección se regenera una vez y el grafo
    # recibe todas las notas en una pasada. El dry-run publica después los
    # `index.md` previstos; en la pasada real los regenera `vault_reindex`
    # (paso 5b), que cubre también secciones donde una estrategia no escribió y
    # el lote, por definición, no repasa.
    with escrituras_en_lote():
        if "01" not in skip:
            _record(
                _onboard_01_projects(project, meta, history, phases, agent, dry_run),
                "overview",
            )
        if "04" not in skip:
            _record(
                _onboard_04_sessions(project, phases, history, agent, dry_run), "sessions"
            )
        if "03" not in skip:
            _record(
                _onboard_03_decisions(project, history, project_path, agent, dry_run),
                "decisions",
            )
        if "02" not in skip:
            _record(
                _onboard_02_observability(project, project_path, modules, agent, dry_run),
                "observability",
            )
        if "05" not in skip:
            _record(
                _onboard_05_patterns(
                    project, modules, agent, dry_run,
                    project_path=project_path, deep_ast=deep_ast, precomputed=pat_ast,
                ),
                "patterns",
            )
        if "06" not in skip:
            _record(
                _onboard_06_diagrams(project, project_path, meta, modules, agent, dry_run),
                "diagrams",
            )
        if "07" not in skip:
            _record(_onboard_07_knowledge(project, meta, agent, dry_run, project_path), "knowledge")
        if "08" not in skip:
            _record(
                _onboard_08_runbooks(project, meta, project_path, agent, dry_run),
                "runbooks",
            )
        if "09" not in skip:
            _record(_onboard_09_infrastructure(project, infra, agent, dry_run), "infra")
        if "11" not in skip:
            _record(_onboard_11_code(project, modules, language, agent, dry_run), "modules")
            # P3: el indice de codigo y las relaciones del repo. Sin esto, las
            # notas de modulo son islands: el mapa de codigo no tiene nodos y
            # el grafo no tiene aristas entre los modulos que si conoce.
            created["code_relations"] = _registrar_codigo_del_repo(
                project, project_path, modules, agent, dry_run)
        if "13" not in skip:
            _record(
                _onboard_13_flows(
                    project, project_path, agent, dry_run,
                    deep_ast=deep_ast, precomputed=scan_ast,
                ),
                "flows",
            )
        if "15" not in skip:
            _record(_onboard_15_tests(project, project_path, meta, agent, dry_run, infra=infra), "tests")
        if "16" not in skip:
            _record(
                _onboard_16_governance(project, meta, infra, agent, dry_run), "governance"
            )
        if "17" not in skip:
            _record(_onboard_17_preferences(project, meta, agent, dry_run), "preferences")
        # 4a. The overview links what the onboarding wrote (2026-11-20): an index
        # does not integrate a note, and README concepts and module notes were
        # orphans in a fresh vault (health 74 instead of 100).
        mapa = _mapa_del_overview(created, unchanged, dry_run)
        if mapa:
            _record([mapa], "overview_map")
        # 4b. QA-FL-13: register the project and link the scanned repository,
        # inside the batch so the card is indexed with the rest.
        project_link = _registrar_y_enlazar(project, project_path, dry_run, agent, skip,
                                            warnings)
        # 4b-bis. Los requisitos van despues del registro: los escribe su
        # dueno (`vault_requirement_save`), y el dueno exige que el proyecto
        # este registrado (AP-63). Antes de esto, la nota de requisito se
        # escribia a mano y nacia sin `req_id`: la auditoria la marcaba
        # invalida (H-O15).
        if "14" not in skip:
            _record(
                _onboard_14_requirements(project, project_path, meta, agent, dry_run),
                "requirements",
            )
        # 4c. --esqueleto (Fase 3 del plan de redaccion): cubrir las secciones
        # que quedarian sin ninguna nota. Opt-in explicito: sin el flag, el
        # comportamiento por defecto no cambia y AP-45 manda igual que siempre.
        if esqueleto:
            pares_esq, resumen_esq = _onboard_esqueleto(
                project, meta, modules, phases, resolved_mode, agent, dry_run,
            )
            _record(pares_esq, "esqueleto")
            created["esqueleto"] = resumen_esq
            if resumen_esq["pendientes_por_dueno"]:
                for sec, motivo in resumen_esq["pendientes_por_dueno"].items():
                    warnings.append(
                        f"{sec} sin notas y su dueno es otra tool: {motivo}. "
                        "No recibe esqueleto."
                    )

    # 5. Update indexes
    #
    # A1 (v41.20): si la corrida no escribió ni una nota, regenerar los índices
    # es rehacer trabajo por definición — nadie cambió lo que indexan. Medido:
    # la segunda pasada sobre el mismo proyecto pagaba 4,4 s de reíndice para
    # dejar todo como estaba (perfil del 2026-10-23: 59 reconstrucciones de
    # índice de sección y 50 inventarios de nombres del vault entero).
    #
    # No cambia el contrato: `indexes_updated` sigue publicándose, y el
    # envelope dice por qué va vacío. Lo que sí cambia es de quién es la
    # responsabilidad de refrescar índices ajenos a esta corrida: de
    # `vault_reindex`, que es la tool que existe para eso.
    writes = merge_stats["created"] + merge_stats["merged"]
    if project_link.get("registered") == "added":
        writes += 1  # the new card is a note the indexes have to list
    if writes == 0 and not dry_run:
        created["indexes_updated"] = []
        created["indexes_skipped"] = (
            "sin escrituras: 0 creadas y 0 fusionadas — no hay nada que "
            "reindexar (para refrescar índices de cambios ajenos: vault_reindex)"
        )
        created["search_index"] = {"ok": True, "skipped": True,
                                   "reason": "sin escrituras"}
    elif dry_run:
        # En dry-run no se escribe nada: se publica la lista que se tocaría.
        sections_to_index = [
            s
            for s in ORDERED_SECTIONS
            if s not in _SECCIONES_NO_POBLADAS and not skip.intersection({s[:2]})
        ]
        created["indexes_updated"] = _indices_previstos(sections_to_index)
    else:
        # A2 (v41.20): la pasada que escribe NO regenera índices aquí. El paso
        # 5b llama a `vault_reindex`, que ya reconstruye *todas* las secciones y
        # el maestro antes de la búsqueda — el orden correcto, y medido en
        # v40.7. Hacerlo también por sección aquí era la misma pasada dos veces:
        # 59 reconstrucciones para 22 secciones en el perfil del 2026-10-23.
        created["indexes_updated"] = []
        created["indexes_rebuilt_by"] = "vault_reindex (paso 5b)"

    # 5b. Reconstruir el buscador y los indices (AP-47).
    _reindexar_busqueda(dry_run, writes, created, warnings)

    # 5c. El grafo enriquecido (P3): las relaciones del repo, ya mezcladas
    # con las notas.
    _regenerar_grafo_enriquecido(dry_run, writes, created, warnings)

    # 6. Anotar el vocabulario introducido (AP-39). Un onboard mete de golpe
    # decenas de términos nuevos —el lenguaje, el framework, los tipos de
    # módulo, el nombre del proyecto— y sin bitácora quedan como vocabulario
    # aparecido de la nada: nadie sabe quién los metió ni cuándo, y el siguiente
    # que dude no tiene a qué agarrarse. Es la tool que los introduce la que
    # tiene el contexto para anotarlos, y este es el único momento en que lo
    # tiene.
    _anotar_vocabulario(dry_run, warnings, created)

    _declarar_fuentes_no_leidas(project_path)
    informe_secciones = _informe_por_seccion(acciones_por_seccion, skip, dry_run)

    post_check_report: Optional[Dict[str, Any]] = None
    if post_check and not dry_run:
        post_check_report = _ejecutar_post_check(project, bool(project_link.get("linked")))

    # Después de poblar: el plan mide el vault tal como lo deja esta corrida,
    # que es sobre el que el agente va a actuar.
    sanacion_plan = _plan_de_sanacion_compacto(
        mode_resolution["evidence"]["prior_overview"], resolved_mode)

    resultado = {
        "ok": True,
        "project": project,
        "onboarding_mode": resolved_mode,
        "onboarding_mode_requested": mode,
        "deep_ast": deep_ast,
        "path_scanned": str(project_path),
        "dry_run": dry_run,
        "ast_summary": ast_summary,
        "mode_resolution": mode_resolution,
        "greenfield_checklist": _checklist_greenfield(project, language) if resolved_mode == "greenfield" else [],
        "brownfield_checklist": (
            _checklist_brownfield(
                project,
                deep_ast=deep_ast,
                post_check=bool(post_check and not dry_run),
                phases=len(phases),
                prior_overview=mode_resolution["evidence"]["prior_overview"],
                sin_evidencia=len(_SIN_EVIDENCIA),
                degradados=len(_DETECCION_DEGRADADA),
                sanacion=sanacion_plan,
            )
            if resolved_mode == "brownfield" else []
        ),
        "sanacion_plan": sanacion_plan,
        "post_check": post_check_report,
        "module_scan": module_scan,
        "git_history": {
            "is_git": history.get("is_git", False),
            "current_branch": history.get("current_branch", ""),
            "apparent_first_date": history.get("apparent_first_date", ""),
            "true_first_date": history.get("true_first_date", ""),
            "hidden_history": history.get("hidden_history", False),
            "hidden_months": history.get("hidden_months", 0),
            "last": (
                history.get("last_commit") or history.get("last_modified") or {}
            ).get("date"),
            "total_commits": history.get("total_commits", 0),
            "total_commits_all_refs": history.get("total_commits_all_refs", 0),
            "total_commits_with_reflog": history.get("total_commits_with_reflog", 0),
            "contributors": history.get("contributors", []),
            "tags": [t["name"] for t in history.get("tags", [])],
            "branches": len(history.get("branches", [])),
            "snap_branches": [b["name"] for b in history.get("snap_branches", [])],
            "stashes": len(history.get("stashes", [])),
            "reflog_extra_commits": history.get("reflog_extra_commits", 0),
            "phases_detected": len(phases),
        },
        "discovered": {
            "runtime": meta.get("runtime", ""),
            "language": language,
            "framework": meta.get("framework", ""),
            "description": (
                meta.get("description") or meta.get("readme_excerpt") or ""
            )[:120],
            "module_count": len(modules),
            "has_infra": bool(infra.get("files")),
        },
        "created": created,
        "unchanged": unchanged,
        "merge_stats": merge_stats,
        "project_link": project_link,
        # AP-45: lo que NO se escribió, y por qué. Es la mitad útil del informe.
        # Un hueco nombrado dirige el siguiente trabajo; un stub que lo tapa
        # hace creer que ya está hecho.
        "skipped_no_evidence": list(_SIN_EVIDENCIA),
            "omitidas_por_politica": list(_OMITIDAS_POR_POLITICA),
        # Lo que el repo tenía y no se leyó (H-O10): un informe que calla lo
        # que no miró parece un informe completo.
        "sources_not_read": list(_FUENTES_NO_LEIDAS),        # Vacías a propósito, y por eso se declaran: son secciones dirigidas por
        # eventos. Poblarlas en el arranque sería inventar bugs, auditorías y
        # cuarentenas que no han ocurrido — exactamente AP-45.
        "sections_left_empty_by_design": dict(_SECCIONES_NO_POBLADAS),
        "sections_report": informe_secciones,
        # Pasos de detección que fallaron: la diferencia entre «el proyecto no
        # tiene esto» y «no pude leerlo». Ver `_registrar_degradacion`.
        "degraded": list(_DETECCION_DEGRADADA),
        "warnings": warnings,
        "next_steps": [
            f"vault_project_overview --project {project}  # enriquecer overview",
            f"vault_code_module --project {project} --file_path <ruta>  # enriquecer módulos",
            "vault_audit  # verificar health score",
        ]
        + (
            [
                f"Escribir a mano las {len(_SIN_EVIDENCIA)} notas que se omitieron "
                "por falta de evidencia (ver skipped_no_evidence)"
            ]
            if _SIN_EVIDENCIA
            else []
        ),
    }
    if dry_run:
        # RSC-1: solo el ensayo publica la huella. En el modo real las notas
        # recién escritas cambian el estado en disco a mitad de corrida, y su
        # huella no describiría el plan que se revisó.
        resultado["plan_id"] = huella_de_plan.huella_de_plan(contexto.get("plan", []))
        resultado["plan_size"] = len(contexto.get("plan", []))
        _avisar_si_no_cabe_en_el_timeout(resultado)
    return resultado


#: Coste medido de escribir una entrada del plan, en segundos. Calibrado el
#: 2026-12-02 sobre una copia de BuilderX: el ensayo planificó 329 entradas
#: (294 módulos con --max-modules 300) y la escritura real tardó 110 s, unos
#: 0,33 s por entrada. Es una estimación de orden de magnitud, no una promesa:
#: sirve para avisar ANTES de que la escritura muera a mitad (AP-45).
SEGUNDOS_POR_ENTRADA_DEL_PLAN = 0.35


def _avisar_si_no_cabe_en_el_timeout(resultado: Dict[str, Any]) -> None:
    """El ensayo cabe en el timeout y la escritura real no: dilo en el ensayo.

    El ensayo de BuilderX terminó en menos de 60 s y la escritura de su mismo
    plan tardó 110 s, así que el ensayo daba luz verde a una corrida que el
    timeout iba a cortar. Se estima la duración con el tamaño del plan y se
    compara con `VAULT_TOOL_TIMEOUT`, leído al llamarse (AP-49).
    """
    import vault_errors

    estimado = int(round(resultado.get("plan_size", 0) * SEGUNDOS_POR_ENTRADA_DEL_PLAN))
    limite = int(vault_errors.presupuesto_de_vault())
    resultado["estimated_write_seconds"] = estimado
    resultado["tool_timeout_seconds"] = limite
    if estimado > limite:
        holgado = max(estimado * 2, limite + 60)
        resultado["warnings"].append(
            f"La escritura real de este plan ({resultado.get('plan_size')} entradas) "
            f"tardaría unos {estimado} s y el timeout de la tool es {limite} s: "
            f"la corrida se cortaría a mitad. Repite con VAULT_TOOL_TIMEOUT={holgado} "
            "o reduce --max-modules."
        )


def vault_onboard_aceptando(accept_plan: str, **kwargs: Any) -> Dict[str, Any]:
    """RSC-1: ejecuta el onboarding solo si su plan es el que se aceptó.

    Recalcula el plan con un ensayo en el mismo proceso y compara su
    `plan_id` con el aceptado. Si difieren no escribe nada y devuelve
    `PLAN_CHANGED` con las dos huellas. Si el ensayo falla, devuelve su error.
    """
    kwargs = {**kwargs, "dry_run": True}
    ensayo = vault_onboard(**kwargs)
    if not ensayo.get("ok"):
        return ensayo
    actual = ensayo.get("plan_id")
    if actual != accept_plan:
        return {
            **emit_error("vault_onboard", "PLAN_CHANGED",
                         f"El plan aceptado ({accept_plan}) no es el actual ({actual}).",
                         pista="Repetir --dry-run, revisar el plan y aceptar su plan_id."),
            "plan_expected": accept_plan,
            "plan_id": actual,
            "plan_size": ensayo.get("plan_size"),
        }
    kwargs["dry_run"] = False
    resultado = vault_onboard(**kwargs)
    if resultado.get("ok"):
        resultado["plan_accepted"] = accept_plan
    return resultado


def main() -> int:
    parser = argparse.ArgumentParser(
        description="vault_onboard v2 — Onboard completo de proyecto existente al vault",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Ejemplos:
  python vault_onboard.py --project my-api --path ../my-api
  python vault_onboard.py --project my-api --path . --lang typescript --dry-run
  python vault_onboard.py --project my-api --path . --skip 02 05 13
  python vault_onboard.py --project my-api --path . --no-git --git-phases 6

El resultado JSON incluye sections_report: estado y motivo por sección,
incluidas las omisiones por política y las secciones sin notas producidas.

El proyecto queda registrado (ficha 01_Projects/<slug>/project.md) y --path
enlazado como su repositorio local (project_link), así que
vault_drift_detect --project <slug> --mode snapshot funciona sin más pasos.
Con --dry-run no se registra ni enlaza nada; con --skip 01, tampoco.
""",
        allow_abbrev=False,
    )
    parser.add_argument("--project", required=False,
                        help="Requerido salvo en modo --heal-legacy.")
    parser.add_argument("--path", required=False,
                        help="Requerido salvo en modo --heal-legacy.")
    parser.add_argument("--depth", type=int, default=None,
                        help="profundidad del escaneo de módulos; sin él se ajusta sola (3..8)")
    parser.add_argument("--max-modules", dest="max_modules", type=int, default=20)
    parser.add_argument("--lang", dest="lang_hint")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument(
        "--accept-plan", dest="accept_plan", metavar="PLAN_ID",
        help="Escribe solo si el plan actual tiene este plan_id (el que publicó "
             "--dry-run); si no, PLAN_CHANGED y no se escribe nada (RSC-1).")
    parser.add_argument("--agent", default=agente_por_defecto())
    parser.add_argument(
        "--skip",
        nargs="+",
        default=[],
        choices=SECCIONES_OMITIBLES,
        metavar="NN",
        help=(
            f"Secciones a omitir: {' '.join(SECCIONES_OMITIBLES)}. "
            "18/19/20 no aparecen porque no se pueblan nunca: son secciones "
            "dirigidas por eventos y llenarlas al arrancar sería AP-45."
        ),
    )
    parser.add_argument("--git-phases", dest="git_phases", type=int, default=8)
    parser.add_argument("--max-commits", dest="max_commits", type=int, default=500)
    parser.add_argument("--no-git", action="store_true")
    parser.add_argument(
        "--mode",
        choices=list(_MODOS_ONBOARDING),
        default="auto",
        help="Modo de onboarding: auto (detecta greenfield/brownfield), greenfield o brownfield",
    )
    parser.add_argument(
        "--deep-ast",
        dest="deep_ast",
        action="store_true",
        help="Activa análisis AST real (PAT-10): patrones oficiales en 05_Patterns y flujos de valor en 13_Flows",
    )
    parser.add_argument(
        "--post-check",
        dest="post_check",
        action="store_true",
        help="Al cerrar (sin --dry-run) ejecuta vault_audit y snapshot inicial de vault_drift_detect",
    )
    parser.add_argument(
        "--esqueleto",
        dest="esqueleto",
        action="store_true",
        help="Escribe una nota esqueleto (stub, document_shape, expand_by, herramienta "
             "dueña) en cada sección que quedaría sin notas (AP-45). Opt-in: sin el "
             "flag el onboarding no cambia",
    )
    parser.add_argument(
        "--heal-legacy", action="store_true",
        help="Recorre el vault y cura el frontmatter legacy de cada nota "
             "(cita titles con `:`, rellena `status`/`tags`/`updatedAt` si "
             "faltan). No hace onboard; es una pasada de mantenimiento."
    )

    args = parser.parse_args()

    if args.heal_legacy:
        result = _heal_legacy_pass(dry_run=args.dry_run)
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 0 if result.get("ok") else 1

    if not args.project or not args.path:
        parser.error("--project y --path son obligatorios (o use --heal-legacy)")

    # F4: el ensayo no acepta lo que el modo real rechaza. Aceptar un plan es
    # una orden de escribir; combinarla con --dry-run no tiene sentido.
    if args.accept_plan and args.dry_run:
        parser.error("--accept-plan escribe; no se combina con --dry-run")

    ejecutar = vault_onboard
    if args.accept_plan:
        def ejecutar(**kw: Any) -> Dict[str, Any]:
            return vault_onboard_aceptando(args.accept_plan, **kw)

    result = ejecutar(
        project=args.project,
        path=args.path,
        depth=args.depth,
        max_modules=args.max_modules,
        lang_hint=args.lang_hint,
        dry_run=args.dry_run,
        agent=args.agent,
        skip=args.skip,
        git_phases=args.git_phases,
        max_commits=args.max_commits,
        no_git=args.no_git,
        mode=args.mode,
        deep_ast=args.deep_ast,
        post_check=args.post_check,
        esqueleto=args.esqueleto,
    )
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0 if result.get("ok") else 1


if __name__ == "__main__":
    sys.exit(wrap_main(main, "vault_onboard", timeout=presupuesto_de_vault()))
