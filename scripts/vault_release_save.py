#!/usr/bin/env python3
"""
vault_release_save.py — Documenta releases y deploys de producción.

Estándar aplicado:
  ISO/IEC/IEEE 12207:2017 §6.3.5 — Configuration management · §6.4.10 — Transition
  ISO/IEC 20000-1:2018 §8.5.1 — Change management · §8.5.3 — Release and deployment management
  ISO/IEC 25010:2023 §4.5   — Maintainability (deployability)

Crea o actualiza el changelog del proyecto y genera la nota de release.
Escribe en:
  08_Runbooks/deploy/{project}-release-{version}.md   ← procedimiento
  01_Projects/{project}/changelog.md                   ← histórico de versiones

Usage:
    python vault_release_save.py --project my-api --version v1.2.0 \\
      --type minor --status planned \\
      --changes '["feat: nuevo endpoint /health","fix: timeout en checkout"]' \\
      --deploy_steps '["npm run build","docker push","kubectl rollout"]' \\
      --smoke_tests '["GET /health → 200","POST /checkout → 201"]'
"""

import argparse
import json
import sys
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

from vault_errors import emit_error, wrap_main, proyecto_registrado
from vault_entorno import agente_por_defecto
from vault_lib import yaml_scalar, slug_acotado, slugify_strict, utcnow
from vault_io import assert_within_vault, atomic_write_text, file_lock, get_vault_root, write_report
from vault.autoria.nota_de_dominio import (
    completar_contrato, conservar_secciones, escribir_nota_de_dominio, leer_previa,
)
from vault.kernel.normativa.transiciones_dominio import rechazo_de_transicion
from vault_norms_catalog import compute_norm_refs, status_frontmatter_lines
# Los `*_save` viven en `scripts/`; el paquete se importa desde la raiz.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from vault.autoria.frontmatter import Frontmatter  # noqa: E402
from vault.kernel.contenido import nota_escalonada  # noqa: E402
from vault.kernel.normativa.procesos_iso import CLASES_DE_CAMBIO  # noqa: E402
from vault.kernel.registry import assert_folder_owner  # noqa: E402

RELEASE_FOLDER = "08_Runbooks/deploy"
# G-5/C-6 (2026-12-12): el guard de ownership vive en import time, como
# prescribe su docstring. La carpeta es COMPARTIDA con `vault_runbook_save
# --category deploy` y por eso el registro la declara con owner None: este
# guard no lanza hoy y lanza el día que alguien reclame exclusividad.
assert_folder_owner("vault_release_save", RELEASE_FOLDER)
CHANGELOG_PATH = "01_Projects/{project}/changelog.md"

RELEASE_TYPES: Dict[str, str] = {
    "major": "Cambio incompatible de API o arquitectura significativa",
    "minor": "Nueva funcionalidad compatible con versiones anteriores",
    "patch": "Corrección de bugs sin cambios de API",
    "hotfix": "Corrección urgente de bug crítico en producción",
    "rollback": "Reversión a versión anterior por incidente",
}

VALID_STATUS = ["planned", "in_progress", "deployed", "rolled_back", "cancelled"]




from vault_encoding import sanitize_content  # noqa: E402

def _slug(text: str) -> str:
    # Delega en el slug canónico (`vault_lib.slugify`). La copia que había
    # aquí divergía del resto: unas borraban los acentos, otras los dejaban
    # en el nombre de fichero. Una sola fuente, un solo nombre de nota.
    return slug_acotado(text, "registro")


def vault_release_save(
    project: str,
    version: str,
    release_type: Optional[str] = None,
    status: Optional[str] = None,
    changes: Optional[List[str]] = None,
    deploy_steps: Optional[List[str]] = None,
    rollback_steps: Optional[List[str]] = None,
    smoke_tests: Optional[List[str]] = None,
    breaking_changes: Optional[List[str]] = None,
    migrations: Optional[List[str]] = None,
    deploy_at: Optional[str] = None,
    agent: str = "claude",
    change_class: Optional[str] = None,
    change_approver: Optional[str] = None,
    reopen_reason: Optional[str] = None,
) -> Dict[str, Any]:
    # Re-guardar es revisar (ADR de campos conservados): lo no pasado (None)
    # conserva el valor previo; pasarlo vacío lo borra.
    path = get_vault_root() / RELEASE_FOLDER / f"{_slug(project)}-release-{_slug(version)}.md"
    previa = leer_previa(path)
    estado_previo = previa.estado_de_dominio("vault_release_save") if previa else None
    motivo_nuevo = reopen_reason
    if previa is not None:
        release_type = release_type or previa.campo("release_type")
        deploy_at = deploy_at or previa.campo("deploy_at")
        if change_class is None:
            change_class = previa.campo("change_class")
        if change_approver is None:
            change_approver = previa.campo("change_approver")
        if reopen_reason is None:
            reopen_reason = previa.campo("reopen_reason")
    release_type = release_type or "minor"
    status = status or estado_previo or "planned"
    secciones_previas = [t for t, v in (
        ("Cambios incluidos", changes), ("Breaking changes", breaking_changes),
        ("Migraciones requeridas", migrations), ("Procedimiento de deploy", deploy_steps),
        ("Smoke tests post-deploy", smoke_tests),
        ("Procedimiento de rollback", rollback_steps)) if v is None]
    # Las casillas las marca una persona: se conservan siempre.
    secciones_previas += ["Checklist pre-deploy", "Checklist post-deploy"]

    def _previa_dice(titulo: str, vacio: str) -> bool:
        cuerpo = previa.seccion(titulo) if previa is not None else None
        # La nota guardada pasó por `sanitize_content`, que escribe `—` como
        # `--`: comparar solo con el texto compuesto tomaba el marcador de
        # vacío por contenido real y el segundo guardado cambiaba (C3, E-24).
        return bool(cuerpo) and cuerpo.strip() not in (vacio, vacio.replace("—", "--"))

    def _bandera_previa(clave: str) -> bool:
        return previa is not None and previa.campo(clave) == "true"

    hay_cambios = bool(changes) or (changes is None and _previa_dice(
        "Cambios incluidos", "— Sin cambios documentados"))
    hay_rollback = bool(rollback_steps) or (rollback_steps is None and _previa_dice(
        "Procedimiento de rollback", "_Pendiente: documentar cómo revertir este release._"))
    hay_breaking = (bool(breaking_changes) if breaking_changes is not None
                    else _bandera_previa("breaking_changes"))
    hay_migraciones = (bool(migrations) if migrations is not None
                       else _bandera_previa("migrations_required"))
    # ISO/IEC 20000-1:2018 §8.5.1: the release is the change record. Both
    # fields are optional and additive: a release without them is written
    # byte for byte as before.
    if change_class is not None and change_class not in CLASES_DE_CAMBIO:
        return emit_error(
            "vault_release_save", "INVALID_VALUE",
            f"change_class debe ser uno de: {', '.join(CLASES_DE_CAMBIO)}",
        )
    change_approver = (change_approver or "").strip() or None
    if release_type not in RELEASE_TYPES:
        return {
            "ok": False,
            "error_code": "INVALID_RELEASE_TYPE",
            "message": f"type debe ser: {', '.join(RELEASE_TYPES.keys())}",
        }
    if status not in VALID_STATUS:
        return {
            "ok": False,
            "error_code": "INVALID_STATUS",
            "message": f"status debe ser: {', '.join(VALID_STATUS)}",
        }
    rechazo = rechazo_de_transicion("vault_release_save", estado_previo, status, motivo_nuevo)
    if rechazo:
        return {**emit_error("vault_release_save", "illegal_status_transition",
                             rechazo["message"]), **rechazo["datos"]}

    now = utcnow()
    deploy_at = deploy_at or now
    changes = changes or []
    deploy_steps = deploy_steps or []
    rollback_steps = rollback_steps or []
    smoke_tests = smoke_tests or []
    breaking_changes = breaking_changes or []
    migrations = migrations or []

    changes_md = "\n".join(f"- {c}" for c in changes) or "— Sin cambios documentados"
    filas_de_cambio = "".join(
        f"| **{etiqueta}** | {valor} |\n"
        for etiqueta, valor in (("Clase de cambio", change_class),
                                ("Cambio aprobado por", change_approver))
        if valor
    )
    breaking_md = (
        "\n".join(f"- **BREAKING**: {c}" for c in breaking_changes)
        or "— Sin breaking changes"
    )
    migrations_md = (
        "\n".join(f"- [ ] {m}" for m in migrations) or "— Sin migraciones requeridas"
    )
    smoke_md = (
        "\n".join(f"- [ ] {t}" for t in smoke_tests) or "— Sin smoke tests definidos"
    )

    def _steps_md(steps: List[str]) -> str:
        return (
            "\n".join(f"{i}. `{s}`" for i, s in enumerate(steps, 1))
            or "— Sin pasos documentados"
        )

    # nota-escalonada S4: the lead says what the release is from its arguments;
    # what the deploy guide lacks stays pending.
    lead = (f"Release {version} del proyecto {project}, de tipo {release_type} y en "
            f"estado `{status}`. Esta nota es su guía de despliegue: cambios incluidos, "
            "procedimiento de deploy y de rollback, y las comprobaciones previas y "
            "posteriores.")
    faltan = [texto for dato, texto in (
        (hay_cambios, "los cambios incluidos (`--changes`)"),
        (hay_rollback, "el procedimiento de rollback (`--rollback_steps`)")) if not dato]
    falta = ("faltan " + " y ".join(faltan)) if faltan else None
    body = nota_escalonada(f"Release {version} — {project}", lead, falta=falta) + f"""
> **Tipo:** {release_type} — {RELEASE_TYPES[release_type]}
> ISO/IEC/IEEE 12207:2017 §6.3.5 — Configuration management · §6.4.10 — Transition
> ISO/IEC 20000-1:2018 §8.5.1 — Change management · §8.5.3 — Release and deployment management

## Estado del release

| Campo | Valor |
|---|---|
| **Versión** | {version} |
| **Tipo** | {release_type} |
| **Status** | {status} |
| **Deploy planificado** | {deploy_at} |
| **ISO process** | ISO/IEC/IEEE 12207:2017 §6.3.5 · §6.4.10 |
{filas_de_cambio}
## Cambios incluidos

{changes_md}

## Breaking changes

{breaking_md}

## Migraciones requeridas

{migrations_md}

## Procedimiento de deploy

{_steps_md(deploy_steps)}

## Smoke tests post-deploy

{smoke_md}

## Procedimiento de rollback

{_steps_md(rollback_steps) if rollback_steps else "_Pendiente: documentar cómo revertir este release._"}

## Checklist pre-deploy

- [ ] Tests pasando en staging
- [ ] Migraciones de BD revisadas y testadas
- [ ] Feature flags configurados correctamente
- [ ] Backups de BD tomados
- [ ] On-call informado del deploy
- [ ] Ventana de mantenimiento comunicada (si aplica)
- [ ] Rollback procedure validada en staging

## Checklist post-deploy

- [ ] Smoke tests pasando
- [ ] Error rate dentro de SLO (primeros 15 min)
- [ ] Latencia dentro de SLO (primeros 15 min)
- [ ] Logs sin errores críticos
- [ ] Alertas silenciadas durante deploy re-activadas
- [ ] Comunicación enviada al equipo

## Referencias

- ISO/IEC/IEEE 12207:2017 §6.3.5 — Configuration management · §6.4.10 — Transition
- ISO/IEC 20000-1:2018 §8.5.1 — Change management · §8.5.3 — Release and deployment management
- ISO/IEC 25010:2023 §4.5 — Maintainability / Deployability
"""

    norm_refs = compute_norm_refs(RELEASE_FOLDER, body, [])
    fm_lines = Frontmatter()
    fm_lines.set("title", f"Release {version} — {project}")
    fm_lines.set("id", uuid.uuid4())
    fm_lines.set("createdAt", now)
    fm_lines.set("updatedAt", now)
    fm_lines.set("tags", ['release', 'deploy', project, release_type, version])
    fm_lines.set("norm_refs", norm_refs)
    fm_lines.set("project", project, texto=True)
    fm_lines.set("version", version)
    fm_lines.set("release_type", release_type)
    fm_lines.lineas(status_frontmatter_lines("vault_release_save", status))
    fm_lines.set("deploy_at", deploy_at)
    fm_lines.set("breaking_changes", hay_breaking)
    fm_lines.set("migrations_required", hay_migraciones)
    if change_class:
        fm_lines.set("change_class", change_class)
    if change_approver:
        fm_lines.set("change_approver", change_approver, texto=True)
    if reopen_reason:
        fm_lines.set("reopen_reason", reopen_reason, texto=True)
    fm_lines.set("iso_standard", "ISO/IEC 20000-1:2018 §8.5.3")
    fm_lines.set("cia_integrity", "high")
    fm_lines.set("cia_availability", "high")
    fm_lines.set("cia_sensitivity", "internal")
    fm_lines.set("agent", agent)
    full = conservar_secciones(fm_lines.render() + "\n\n" + body, previa,
                               secciones_previas)

    # Write runbook (la ruta se calculó al principio, para leer la previa)
    path.parent.mkdir(parents=True, exist_ok=True)
    assert_within_vault(path, get_vault_root())
    escribir_nota_de_dominio(path, sanitize_content(full, dry_run=False)[0],
                                         campos=("deploy_at",),
                                         patrones_cuerpo=(
                                             r"^\| \*\*Deploy planificado\*\* \| .*$",))

    # Update project changelog
    changelog_rel = CHANGELOG_PATH.format(project=project)
    changelog_path = get_vault_root() / changelog_rel
    changelog_path.parent.mkdir(parents=True, exist_ok=True)

    changelog_entry = f"\n### {version} — {deploy_at[:10]} ({release_type})\n\n"
    changelog_entry += changes_md + "\n"
    if breaking_changes:
        changelog_entry += "\n**Breaking changes:**\n" + breaking_md + "\n"

    with file_lock(changelog_path, timeout=10):
        if changelog_path.exists():
            existing = changelog_path.read_text(encoding="utf-8", errors="replace")
            if version not in existing:
                # La entrada nueva va delante de la primera versión, no tras el
                # primer párrafo: con frontmatter, ese párrafo es el bloque y la
                # versión quedaba entre `---` y el `# título` (2026-11-30).
                primera = existing.find("\n### ")
                if primera < 0:
                    updated = existing.rstrip("\n") + "\n" + changelog_entry
                else:
                    updated = (existing[:primera] + changelog_entry.rstrip("\n") + "\n"
                               + existing[primera:])
                atomic_write_text(changelog_path, updated)
        else:
            # Nacía sin frontmatter (AP-28) y lo completaba después otra tool
            # con `tags: []` (SMART POS CR, 2026-11-30). Nace con su bloque.
            bloque = (Frontmatter()
                      .set("title", f"{project} — Changelog", texto=True)
                      .set("project", project, texto=True)
                      .set("tags", ["changelog", slugify_strict(project)])
                      .render())
            changelog_header = bloque + f"""

# {project} — Changelog

> Historial de versiones del proyecto.
> ISO/IEC/IEEE 12207:2017 §6.3.5 — Configuration management · §6.4.10 — Transition

"""
            atomic_write_text(changelog_path,
                              completar_contrato(changelog_path, changelog_header + changelog_entry))

    # El indice de seccion lo dispara el write path del kernel
    # (`vault_io._auto_section_index`) en cuanto se escribe la nota. La
    # llamada explicita que habia aqui lo regeneraba una segunda vez con
    # el mismo contenido: trabajo duplicado que ademas se contaba como
    # escritura en el envelope.

    return {
        "ok": True,
        **write_report(),
        "path": str(path.relative_to(get_vault_root())).replace("\\", "/"),
        "changelog": changelog_rel,
        "project": project,
        "version": version,
        "release_type": release_type,
        "status": status,
        "previous_status": estado_previo,
        "changes_count": len(changes),
        "breaking_changes": hay_breaking,
        "migrations_required": hay_migraciones,
        "iso_standard": "ISO/IEC 20000-1:2018 §8.5.3 / ISO/IEC/IEEE 12207:2017 §6.4.10",
        **({"change_class": change_class} if change_class else {}),
        **({"change_approver": change_approver} if change_approver else {}),
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="vault_release_save — Documenta releases de producción (ISO 20000-1 / ISO 12207)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=f"""
Tipos: {", ".join(RELEASE_TYPES.keys())}

Ejemplos:
  python vault_release_save.py --project my-api --version v1.2.0 --type minor \\
    --changes '["feat: endpoint /health","fix: timeout checkout"]' \\
    --deploy_steps '["npm run build","docker push","kubectl rollout"]' \\
    --smoke_tests '["GET /health → 200","GET /api/v1/products → 200"]'
""",
        allow_abbrev=False,
    )
    parser.add_argument("--project", type=proyecto_registrado("vault_release_save"), required=True)
    parser.add_argument("--version", required=True)
    parser.add_argument(
        "--type",
        dest="release_type",
        default=None,
        choices=list(RELEASE_TYPES.keys()),
        help="Tipo de release (default: el previo, o minor)",
    )
    parser.add_argument("--status", default=None, choices=VALID_STATUS,
                        help="Estado del release (default: el previo, o planned). La transición "
                             "se valida contra la tabla AP-41")
    parser.add_argument("--reopen_reason", default=None,
                        help="Motivo obligatorio para reabrir un release cerrado (AP-41)")
    parser.add_argument("--changes", default=None,
                        help="Array JSON de cambios; sin pasar conserva los previos")
    parser.add_argument("--deploy_steps", default=None,
                        help="Array JSON de pasos de despliegue, en orden; sin pasar conserva los previos")
    parser.add_argument("--rollback_steps", default=None,
                        help="Array JSON de pasos para revertir; vacío queda pendiente, sin pasar "
                             "conserva los previos")
    parser.add_argument("--smoke_tests", default=None,
                        help="Array JSON de comprobaciones tras el despliegue, p. ej. '[\"GET /health → 200\"]'")
    parser.add_argument("--breaking_changes", default=None,
                        help="Array JSON de cambios incompatibles; se marcan BREAKING en el changelog")
    parser.add_argument("--migrations", default=None,
                        help="Array JSON de migraciones requeridas")
    parser.add_argument("--deploy_at", default=None,
                        help="Momento del despliegue en ISO 8601; por defecto, ahora")
    parser.add_argument("--agent", default=agente_por_defecto(),
                        help="Agente que firma la nota (default: VAULT_AGENT o claude)")
    parser.add_argument("--change_class", default=None, choices=list(CLASES_DE_CAMBIO),
                        help="Clase del cambio según ISO/IEC 20000-1 §8.5.1 (opcional)")
    parser.add_argument("--change_approver", default=None,
                        help="Quién aprobó el cambio (opcional; ISO/IEC 20000-1 §8.5.1)")

    args = parser.parse_args()
    try:
        def _lista(valor):
            return None if valor is None else json.loads(valor)
        changes = _lista(args.changes)
        deploy_steps = _lista(args.deploy_steps)
        rollback_steps = _lista(args.rollback_steps)
        smoke_tests = _lista(args.smoke_tests)
        breaking = _lista(args.breaking_changes)
        migrations = _lista(args.migrations)
    except json.JSONDecodeError as e:
        print(
            json.dumps({"ok": False, "error_code": "INVALID_JSON", "message": str(e)}, ensure_ascii=False)
        )
        return 1

    result = vault_release_save(
        project=args.project,
        version=args.version,
        release_type=args.release_type,
        status=args.status,
        changes=changes,
        deploy_steps=deploy_steps,
        rollback_steps=rollback_steps,
        smoke_tests=smoke_tests,
        breaking_changes=breaking,
        migrations=migrations,
        deploy_at=args.deploy_at,
        agent=args.agent,
        change_class=args.change_class,
        change_approver=args.change_approver,
        reopen_reason=args.reopen_reason,
    )
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0 if result.get("ok") else 1


if __name__ == "__main__":
    sys.exit(wrap_main(main, "vault_release_save"))
