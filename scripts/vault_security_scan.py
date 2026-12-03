#!/usr/bin/env python3

"""

Vault Security Scan Tool — Scan code for vulnerabilities



Scans source files for {reglas} security rules across {categorias} categories.

Saves findings to vault with OWASP/CWE mapping.

Redacts secrets in output.



Usage:

    python vault_security_scan.py --path "src/" --project "mi-api"

    python vault_security_scan.py --path "src/" --project "mi-api" --categories "secrets,injection" --save_findings true

"""

import argparse
import hashlib
import json

import re

import sys

from vault_errors import emit_error, presupuesto_de_vault, wrap_main, proyecto_registrado
from vault.kernel import tiempo as _tiempo  # noqa: E402
from vault_lib import slugify_strict, utcnow
import uuid

from datetime import datetime, timezone
from pathlib import Path

from typing import Any, Dict, List, Optional, Tuple


sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from vault.gobernanza.repositorio import RepositorioGobernanza  # noqa: E402
from vault.kernel import construir  # noqa: E402
from vault.kernel.frontmatter_escritura import Frontmatter, conservar_nota_generada  # noqa: E402
from vault.kernel.frontmatter_parsing import parse_frontmatter  # noqa: E402


def _raiz() -> Path:
    """La raiz del vault, resuelta al usarse."""
    return _repo().raiz


def _repo(root=None) -> RepositorioGobernanza:
    """Resuelve el vault al usarse, no al importarse (AP-49)."""
    return RepositorioGobernanza(construir(root))


def _observability_dir() -> Path:
    return _repo().dir_observabilidad


def _vulnerabilities_dir() -> Path:
    return _repo().dir_vulnerabilidades


_SECCION = "02_Observability"


def _previo(path: Path) -> dict:
    """El frontmatter de la nota que se reescribe (re-escanear el mismo día), o {}."""
    try:
        return parse_frontmatter(path.read_text(encoding="utf-8", errors="replace"))
    except (OSError, ValueError):
        return {}


def _utcdate() -> str:
    return _tiempo.fecha()


from vault_io import atomic_write_text, write_report
from vault_secret_scan import redact_secrets as _redactar_por_registro
# El vocabulario se declara una vez y se consume, no se copia. Ver
# `vault_vocabulario.py` para el registro y su contexto dueño.
from vault_vocabulario import cubos as _cubos, opciones as _opciones


IGNORED_DIRS = {
    ".git",
    "node_modules",
    ".next",
    "dist",
    "build",
    "__pycache__",
    ".venv",
}

SCAN_EXTS = {
    ".js",
    ".mjs",
    ".cjs",
    ".ts",
    ".tsx",
    ".jsx",
    ".py",
    ".php",
    ".rb",
    ".java",
    ".go",
    ".rs",
    ".cs",
    ".sh",
    ".bash",
    ".ps1",
    ".html",
    ".ejs",
    ".hbs",
    ".pug",
    ".vue",
    ".svelte",
}


from vault_security_rules import REGLAS_POR_CATEGORIA as RULES, CATEGORIAS as CATEGORIES, MITIGACIONES as MITIGATIONS  # noqa: E402

# AP-47: decía «45 reglas en 13 categorías» con 58 y 14 en el registro. La
# cifra sale de él; el docstring y el epílogo solo la imprimen.
N_REGLAS = sum(len(v) for v in RULES.values())
N_CATEGORIAS = len(RULES)
__doc__ = (__doc__ or "").replace("{reglas}", str(N_REGLAS)).replace("{categorias}", str(N_CATEGORIAS))



def redact_secrets(line: str) -> str:
    """Redacta un fragmento antes de que entre en el vault.

    Dos capas, y las dos hacen falta:

    - la del registro canónico (`vault_secret_scan`), que reconoce el FORMATO
      de cada credencial —AWS, GitHub, JWT, clave privada— y es la misma que
      bloquea el write path. Sin ella, la copia local de esta tool declaraba
      limpio lo que `atomic_write_text` rechazaba: dos criterios distintos para
      el mismo secreto (AP-05), y el informe se caía al escribirse.
    - la heurística por longitud que ya había aquí, que no reconoce formatos
      pero se lleva por delante cualquier cadena larga que huela a clave. No se
      elimina: cubre lo que el registro todavía no tiene patrón para ver.
    """
    line, _ = _redactar_por_registro(line)

    line = re.sub(r"['\"][a-zA-Z0-9]{20,}['\"]", "'[REDACTED]'", line)

    line = re.sub(r"[a-zA-Z0-9]{32,}", "[REDACTED]", line)

    return line


def scan_file(file_path: Path, active_rules: dict) -> List[Dict[str, Any]]:
    findings = []

    try:
        with open(file_path, "r", encoding="utf-8") as f:
            lines = f.readlines()

    except (UnicodeDecodeError, PermissionError, FileNotFoundError):
        return findings

    for line_no, line in enumerate(lines, 1):
        for category, rules in active_rules.items():
            for rule in rules:
                if re.search(rule["pattern"], line):
                    findings.append(
                        {
                            "ruleId": rule["id"],
                            "severity": rule["severity"],
                            "category": category,
                            "file": str(file_path),
                            "line": line_no,
                            "snippet": redact_secrets(line.strip()),
                            "owasp": rule.get("owasp", ""),
                            "cwe": rule.get("cwe", ""),
                            "mitigation": MITIGATIONS.get(
                                rule["id"], "Revisar y corregir el código."
                            ),
                        }
                    )

    return findings


def _escanear(
    path: Path, active_rules: dict
) -> Tuple[List[Tuple[Path, List[Dict]]], int]:
    """Los ficheros con hallazgos y cuántos se escanearon en total.

    AP-60: `filesScanned` era `len(results)`, que solo cuenta los ficheros con
    hallazgos; un repo limpio salía como «0 archivos escaneados», igual que
    una ruta sin un solo fichero de código.
    """
    results = []
    escaneados = 0

    if not path.exists():
        return results, escaneados

    if path.is_file():
        if path.suffix.lower() not in SCAN_EXTS:
            return results, escaneados
        escaneados = 1
        findings = scan_file(path, active_rules)
        for f in findings:
            f["file"] = path.name
        if findings:
            results.append((path, findings))
        return results, escaneados

    for item in path.rglob("*"):
        if item.is_file():
            if any(ignored in item.parts for ignored in IGNORED_DIRS):
                continue

            if item.suffix.lower() not in SCAN_EXTS:
                continue

            escaneados += 1
            findings = scan_file(item, active_rules)
            # Relative to what was scanned, POSIX: the absolute path named the
            # person's machine in the envelope and in every note saved to the
            # vault (QA-PORT-04, 2026-11-17).
            relativa = item.relative_to(path).as_posix()
            for f in findings:
                f["file"] = relativa

            if findings:
                results.append((item, findings))

    return results, escaneados


def scan_directory(
    path: Path, depth: int, active_rules: dict
) -> List[Tuple[Path, List[Dict]]]:
    return _escanear(path, active_rules)[0]


def save_findings_to_vault(findings: List[Dict], project: str) -> List[str]:
    _vulnerabilities_dir().mkdir(parents=True, exist_ok=True)

    timestamp = _utcdate()

    saved_files = []

    # Redacción en un único punto, antes de construir nada: el fragmento
    # vulnerable es código ajeno y puede llevar la credencial dentro. La tool
    # que existe para encontrar secretos era la que los persistía en claro —y
    # en DOS sitios, el informe agregado y la nota por hallazgo—, así que se
    # redacta aquí y los dos escritores heredan la corrección. Lo que el
    # informe necesita es la forma del fallo, no la clave (AP-44).
    findings = [dict(f) for f in findings]
    for f in findings:
        f["snippet"] = redact_secrets(f.get("snippet", ""))

    by_severity = _cubos("severidad", [])

    for f in findings:
        by_severity[f["severity"]].append(f)

    # Sin `--project` el nombre salía `security-scan--fecha.md` y el título
    # `Security Scan Report - ` (copia de SMART POS CR, 2026-11-30).
    ambito = slugify_strict(project) if project else ""
    report_path = _vulnerabilities_dir() / ("-".join(
        t for t in ("security-scan", ambito, timestamp) if t) + ".md")
    titulo = f"Security Scan Report - {project}" if project else "Security Scan Report"

    # AP-46: el bloque lo escribe su dueño; aquí solo se declaran los campos.
    report_lines = [
        Frontmatter()
        .set("title", titulo, texto=True)
        .set("project", project, texto=True)
        .set("date", timestamp)
        .set("type", "security-scan")
        .base(_SECCION, utcnow(), tags=("security-scan", slugify_strict(project) if project else ""),
              previo=_previo(report_path))
        .render()
    ]

    report_lines.append(f"\n# {titulo}\n")

    report_lines.append(f"**Fecha:** {timestamp}")

    report_lines.append(f"**Total hallazgos:** {len(findings)}\n")

    for sev in _opciones("severidad"):
        if by_severity[sev]:
            report_lines.append(f"## {sev.upper()} ({len(by_severity[sev])})\n")

            for f in by_severity[sev]:
                report_lines.append(f"### {f['ruleId']} - {f['category']}")

                report_lines.append(f"- **Archivo:** `{f['file']}:{f['line']}`")

                report_lines.append(f"- **OWASP:** {f['owasp']}")

                report_lines.append(f"- **CWE:** {f['cwe']}")

                report_lines.append(f"- **Código:** ```\n{f['snippet']}\n```")

                report_lines.append(f"- **Mitigación:** {f['mitigation']}\n")

    # atomic_write_* y no `open(..., "w")`: el escaneo de secretos, el saneado de
    # encoding y el temp+replace viven ahí (AP-36).
    # Re-escanear lo mismo no reescribe: `updatedAt` cambia en cada llamada y
    # sin esto las 39 notas de SMART POS CR se reescribían en cada pasada (C3).
    atomic_write_text(report_path, conservar_nota_generada(report_path, "\n".join(report_lines)))

    saved_files.append(report_path.relative_to(_raiz()).as_posix())

    for f in findings:
        if f["severity"] in ["critical", "high"]:
            slug = slugify_strict(f["ruleId"] + "-" + f["category"])
            # Hash corto de ubicacion para evitar que multiples hallazgos de la misma regla
            # el mismo dia se sobrescriban silenciosamente entre si (Fase O1).
            loc_key = f"{f.get('file', '')}:{f.get('line', 0)}:{f['ruleId']}"
            loc_hash = hashlib.sha256(loc_key.encode("utf-8")).hexdigest()[:8]

            note_path = _vulnerabilities_dir() / f"{f['ruleId']}-{slug}-{loc_hash}-{timestamp}.md"

            note_lines = [
                Frontmatter()
                # El título nombra la ubicación: con solo regla y categoría,
                # los 35 hallazgos A003 de SMART POS CR se llamaban igual y
                # `vault_audit` los contó como 390 pares AP-17 (2026-11-30).
                .set("title", f"{f['ruleId']} - {f['category']} - {f.get('file', '')}:{f.get('line', 0)}",
                     texto=True)
                .set("ruleId", str(f["ruleId"]), texto=True)
                .set("severity", f["severity"])
                .set("category", f["category"], texto=True)
                .set("project", project, texto=True)
                .set("date", timestamp)
                .set("owasp", f["owasp"])
                .set("cwe", f["cwe"])
                .base(_SECCION, utcnow(),
                      tags=("security", slugify_strict(str(f["ruleId"])), slugify_strict(str(f["category"])),
                            str(f["severity"]), slugify_strict(project) if project else ""),
                      previo=_previo(note_path))
                .render()
            ]

            note_lines.append(f"\n# {f['ruleId']}: {f['category']}\n")

            note_lines.append(f"**Severidad:** {f['severity'].upper()}")

            note_lines.append(f"**Archivo:** `{f['file']}:{f['line']}`\n")

            # Ya viene redactado desde la cabecera de esta función.
            note_lines.append(f"## Código Vulnerable\n\n```\n{f['snippet']}\n```\n")

            note_lines.append(f"## Mitigación\n\n{f['mitigation']}\n")

            atomic_write_text(note_path, conservar_nota_generada(note_path, "\n".join(note_lines)))

            saved_files.append(note_path.relative_to(_raiz()).as_posix())

    return saved_files


def vault_security_scan(
    path: str,
    project: str = "",
    depth: int = 3,
    categories: Optional[List[str]] = None,
    save_findings: bool = True,
) -> Dict[str, Any]:
    p = Path(path)

    scan_path = p if p.is_absolute() else _raiz() / p
    if not p.is_absolute() and not scan_path.exists() and p.resolve().exists():
        # README y docstring documentan `--path "src/"` desde el repo; solo
        # contra el vault, eso era FILE_NOT_FOUND. El vault se mira primero,
        # como hasta ahora (lo usa `vault_test_runner` con `01_Projects/...`).
        scan_path = p.resolve()

    if not scan_path.exists():
        return emit_error("vault_security_scan", "FILE_NOT_FOUND", f"Path not found: {path}")

    # README y docstring documentan `--categories "secrets,injection"`; con
    # `nargs="*"` llega como un solo elemento. Y una categoría que no existe
    # se descartaba en silencio: con solo ella, el escaneo corría sin reglas.
    if categories:
        categories = [c.strip() for v in categories for c in str(v).split(",") if c.strip()]
        desconocidas = sorted(set(categories) - set(RULES) - {"all"})
        if desconocidas:
            return emit_error(
                "vault_security_scan", "INVALID_CATEGORY",
                f"Categorías desconocidas: {', '.join(desconocidas)}. "
                f"Admitidas: {', '.join(list(RULES) + ['all'])}")

    if categories and "all" not in categories:
        active_rules = {k: v for k, v in RULES.items() if k in categories}

    else:
        active_rules = RULES

    results, files_scanned = _escanear(scan_path, active_rules)

    all_findings = []

    for file_path, findings in results:
        all_findings.extend(findings)

    by_severity = _cubos("severidad", 0)

    by_category: Dict[str, int] = {}

    for f in all_findings:
        by_severity[f["severity"]] = by_severity.get(f["severity"], 0) + 1

        by_category[f["category"]] = by_category.get(f["category"], 0) + 1

    risk_level = "BAJO"

    if by_severity["critical"] > 0:
        risk_level = "CRÍTICO"

    elif by_severity["high"] > 0:
        risk_level = "ALTO"

    elif by_severity["medium"] > 0:
        risk_level = "MEDIO"

    if files_scanned == 0:
        # AP-60: sin un solo fichero de `SCAN_EXTS` no se ha medido ningún
        # riesgo; «BAJO» afirmaría lo que nadie miró.
        risk_level = "SIN_DATOS"

    saved_files = []

    if save_findings and all_findings:
        saved_files = save_findings_to_vault(all_findings, project)

    return {
        "ok": True,
        **write_report(),
        "riskLevel": risk_level,
        "filesScanned": files_scanned,
        "filesWithFindings": len(results),
        # `depth` nunca llegó a `_escanear`: se recorre el árbol entero.
        # Aplicarlo ahora haría que el mismo comando mirara menos sin
        # avisar, así que se declara en vez de prometerse.
        "depthApplied": False,
        "totalFindings": len(all_findings),
        "bySeverity": by_severity,
        "byCategory": by_category,
        "findings": all_findings[:20],
        "savedToVault": saved_files,
        "summary": (
            f"0 archivos escaneados: ninguno con extensión de código ({', '.join(sorted(SCAN_EXTS))}); "
            "las notas .md no se escanean — Riesgo: SIN_DATOS"
            if files_scanned == 0 else
            f"{files_scanned} archivos escaneados — {len(all_findings)} hallazgos ({by_severity['critical']} críticos, {by_severity['high']} altos) — Riesgo: {risk_level}"
        ),
    }


def main():
    parser = argparse.ArgumentParser(
        description="Vault Security Scan Tool",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""

Ejemplos:

  python vault_security_scan.py --path "src/" --project "mi-api"

  python vault_security_scan.py --path "src/" --project "mi-api" --categories "secrets" "injection" --save_findings true

  python vault_security_scan.py --path "<ruta-absoluta-del-repo>/src" --project "backend"

  python vault_security_scan.py --path "src/" --project "mi-api" --categories "all" --save_findings false



Notas:

  - VAULT_ROOT se detecta automaticamente desde la ubicacion del script

  - {reglas} reglas en {categorias} categorias con mapeo OWASP/CWE

  - Los secretos se redactan en el output

  - Categorias disponibles: {lista}

""".replace("{reglas}", str(N_REGLAS)).replace("{categorias}", str(N_CATEGORIAS)).replace("{lista}", ", ".join(RULES)),
        allow_abbrev=False,
    )

    parser.add_argument(
        "--path", required=True,
        help="Code to scan: absolute, relative to the vault root, or else to the current directory")

    parser.add_argument("--project", type=proyecto_registrado("vault_security_scan"), default="", help="Project name")

    parser.add_argument("--depth", type=int, default=3,
                        help="Accepted for compatibility; not applied: the whole tree under --path is scanned")

    parser.add_argument(
        "--categories", nargs="*", help=f"Categories to scan: {CATEGORIES}"
    )

    parser.add_argument(
        "--save_findings",
        type=lambda x: x.lower() == "true",
        default=True,
        help="Save to vault",
    )

    args = parser.parse_args()

    result = vault_security_scan(
        args.path,
        args.project,
        args.depth,
        args.categories,
        args.save_findings,
    )

    print(json.dumps(result, indent=2, ensure_ascii=False))

    return 0 if result["ok"] else 1


if __name__ == "__main__":
    # Recorre un repositorio entero: el primer escaneo de SMART POS CR tardó
    # 50-61 s contra el límite de 60 s (2026-11-30). Mismo presupuesto que las
    # tools que recorren el vault completo; el de 60 s es para detectar cuelgues.
    sys.exit(wrap_main(main, "vault_security_scan", timeout=presupuesto_de_vault()))
