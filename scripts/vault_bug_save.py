#!/usr/bin/env python3
"""
vault_bug_save.py — El ciclo del defecto, entero y enlazado (18_Bugs/).

Por qué existe una sección para bugs habiendo ya `02_Observability/errors`:
un error es un **evento observado** —esto falló, aquí está el stack trace— y un
bug es un **defecto que se persigue hasta cerrarlo**. Son cosas distintas y
tienen ciclos de vida distintos.

Sin esta sección, el ciclo se repartía: el síntoma acababa en
`02_Observability/errors`, la causa raíz en `07_Knowledge` y la corrección en
`03_Decisions` — tres notas sin nada que las uniera. El juicio de que "este
defecto lo causó aquella decisión" existía en la cabeza de quien lo vio y se
perdía al cerrar la sesión. Aquí la relación es una arista explícita:

    18_Bugs/open/<bug>          --caused_by-->  18_Bugs/root-causes/<causa>
    18_Bugs/fixed/<bug>         --verified_by-> 15_Tests/<caso>

La fase determina la subcarpeta, así que el estado no puede mentir sobre dónde
vive la nota: `--status fixed` con una nota en `open/` es imposible por
construcción.

Usage:
    python vault_bug_save.py --project mi-api --title "Token numérico coercionado" \\
        --symptom "El literal 0.5 llega al CSS como '0.5px' y el layout salta" \\
        --status open --severity high --repro "Abrir el editor y arrastrar el slider"

    python vault_bug_save.py --project mi-api --title "Coerción de unidades CSS" \\
        --phase root-cause --symptom "..." --causes "token-numeric-coercion"

    python vault_bug_save.py --project mi-api --title "Token numérico coercionado" \\
        --status fixed --symptom "..." --fix "Normalizar en el serializador" \\
        --verified_by "15_Tests/unit/mi-api-token-units.md"
"""

import argparse
import json
import os
import re
import sys
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

from vault_errors import emit_error, wrap_main, proyecto_registrado
from vault_norms_catalog import status_frontmatter_lines
from vault_io import (
    indice_compartido,
    write_report,
    atomic_write_json,
    assert_within_vault,
    safe_wikilink,
)
from vault.autoria.nota_de_dominio import escribir_nota_de_dominio, leer_previa
from vault.kernel.normativa.transiciones_dominio import rechazo_de_transicion
from vault.kernel.errores import envelope_de_fallo
from vault.kernel.fallos import FalloDeDominio
from vault.kernel.proyectos import leer_registro
from vault_lib import yaml_scalar, slug_acotado, utcnow


#: Fases del defecto. El nombre es la subcarpeta: la fase y la ubicación no
#: pueden divergir porque son el mismo dato leído dos veces.
PHASES = ["open", "root-cause", "fixed"]

_PHASE_FOLDER = {"open": "open", "root-cause": "root-causes", "fixed": "fixed"}

#: Vocabulario de dominio del defecto. Declarado en
#: vault_norms.DOMAIN_STATUS_VOCABS (AP-38): `status` sale canónico y estos
#: valores viven en `bug_state`, sin perderse ni competir por el campo.
# El vocabulario se declara una vez y se consume, no se copia. Ver
# `vault_vocabulario.py` para el registro y su contexto dueño.
from vault_vocabulario import opciones as _opciones

BUG_STATES = _opciones("bug_state")

SEVERITIES = _opciones("severidad")

#: Familias F1..F13 de la skill vault-mejora-continua (P-11). A partir de dos
#: defectos de la misma familia la recurrencia exige guard+test.
FAMILIES = _opciones("familia_de_error")
UMBRAL_DE_ESCALADO = 2


sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# La configuración se lee del registro único, no con un default por punto
# de uso. Ver `vault_entorno.py`.
from vault_entorno import leer as _env

from vault.autoria.repositorio import RepositorioAutoria  # noqa: E402
from vault.kernel import construir  # noqa: E402
from vault.kernel.contenido import nota_escalonada  # noqa: E402
from vault.kernel.proyectos import enlace_a_ficha, pertenencia_en  # noqa: E402
from vault.autoria.frontmatter import Frontmatter  # noqa: E402



from vault.kernel.frontmatter_escritura import conservar_nota_generada  # noqa: E402

from vault_encoding import sanitize_content  # noqa: E402

def _raiz() -> Path:
    """La raiz del vault, resuelta al usarse."""
    return _repo().raiz


def _repo(root=None) -> RepositorioAutoria:
    """Resuelve el vault al usarse, no al importarse (AP-49)."""
    return RepositorioAutoria(construir(root))


def _bugs_dir() -> Path:
    return _repo().seccion("18_Bugs")


def _index_file() -> Path:
    return _repo().seccion("18_Bugs") / ".bugs-index.json"


def slugify(text: str) -> str:
    # Delega en el slug canónico (`vault_lib.slugify`). La copia que había
    # aquí divergía del resto: unas borraban los acentos, otras los dejaban
    # en el nombre de fichero. Una sola fuente, un solo nombre de nota.
    return slug_acotado(text, "dominio")


# superseded_by: vault_io.indice_compartido
#
# Leia/escribia el indice fuera de todo tramo exclusivo, que es justo el
# lost update que `indice_compartido` cierra. Se conserva con su contrato
# intacto por la politica de no-derogacion: ya no lo llama el camino de
# guardado, y no debe volver a llamarlo. Si necesitas el indice, entra por
# `indice_compartido`, que cubre desde la lectura hasta la escritura.
def load_index() -> Dict[str, Any]:
    try:
        with open(_index_file(), "r", encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return {"bugs": []}


def vault_bug_save(
    project: str,
    title: str,
    symptom: Optional[str] = None,
    phase: Optional[str] = None,
    status: Optional[str] = None,
    severity: Optional[str] = None,
    repro: Optional[str] = None,
    root_cause: Optional[str] = None,
    fix: Optional[str] = None,
    causes: Optional[List[str]] = None,
    caused_by: Optional[List[str]] = None,
    verified_by: Optional[str] = None,
    related_code: Optional[List[str]] = None,
    tags: Optional[List[str]] = None,
    agent: Optional[str] = None,
    reopen_reason: Optional[str] = None,
    family: Optional[str] = None,
) -> Dict[str, Any]:
    if phase is not None and phase not in PHASES:
        return {
            "ok": False,
            "error_code": "INVALID_PHASE",
            "error": f"phase '{phase}' no válida. Usa: {PHASES}",
        }
    if status is not None and status not in BUG_STATES:
        return {
            "ok": False,
            "error_code": "INVALID_STATUS",
            "error": f"status '{status}' no válido. Usa: {BUG_STATES}",
        }
    if severity is not None and severity not in SEVERITIES:
        return {
            "ok": False,
            "error_code": "INVALID_SEVERITY",
            "error": f"severity '{severity}' no válida. Usa: {SEVERITIES}",
        }
    if family is not None and family not in FAMILIES:
        return {
            "ok": False,
            "error_code": "INVALID_VALUE",
            "error": f"family '{family}' no válida. Usa: {FAMILIES}",
        }
    if symptom is not None and not symptom.strip():
        return {
            "ok": False,
            "error_code": "EMPTY_SYMPTOM",
            "error": (
                "El síntoma no puede estar vacío: un bug sin síntoma observable "
                "no es reproducible y no se puede cerrar"
            ),
        }

    # AP-16 — atribución. Quién vio el defecto es parte del defecto.
    import os

    agent = agent or _env("VAULT_AGENT")
    if not agent:
        return {
            "ok": False,
            "error_code": "missing_agent",
            "norm_code": "AP-16",
            "error": "missing_agent",
            "message": (
                "AP-16: se requiere atribución de agente. Usa --agent <nombre> "
                "o exporta VAULT_AGENT."
            ),
        }

    # AP-63 en la función, no solo en el `type=` de argparse (E-26/BUG-045):
    # los BUG-001..037 del sandbox se guardaron importando esta función con
    # un proyecto sin `01_Projects/<slug>/`, y nacieron fantasma. Quien llama
    # por Python pasa por el mismo registro que la CLI y el MCP.
    try:
        project = leer_registro(_raiz()).resolver(project)
    except FalloDeDominio as fallo:
        return envelope_de_fallo("vault_bug_save", fallo)

    safe_project = slugify(project)
    now = utcnow()
    motivo_nuevo = reopen_reason
    # El lock abarca desde la lectura hasta la escritura, no solo la
    # escritura: este indice es tambien el contador del correlativo, y
    # reservar el numero fuera del tramo exclusivo hace que dos guardados
    # concurrentes obtengan el mismo id y el mismo nombre de fichero.
    with indice_compartido(_index_file(), {"bugs": []}) as index:
        # Re-guardar es revisar (ADR de campos conservados): la nota previa es
        # la última que el índice registra con este proyecto y título, sea
        # cual sea su fase; lo no pasado (None) conserva su valor.
        es_del = pertenencia_en(_raiz(), project)  # AP-63: un solo criterio
        previas = sorted((b for b in index["bugs"]
                          if es_del(b.get("project")) and b.get("title") == title),
                         key=lambda b: str(b.get("updatedAt") or ""))
        entrada_previa = previas[-1] if previas else None
        previa = (leer_previa(_raiz() / entrada_previa["relPath"])
                  if entrada_previa and entrada_previa.get("relPath") else None)
        estado_previo = None
        if previa is not None:
            estado_previo = previa.estado_de_dominio("vault_bug_save")
            phase = phase or previa.campo("phase")
            severity = severity or previa.campo("severity")
            if symptom is None:
                symptom = previa.seccion("Síntoma")
            if repro is None:
                repro = previa.seccion("Reproducción")
            if root_cause is None:
                root_cause = previa.seccion("Causa raíz")
            if fix is None:
                fix = previa.seccion("Corrección")
            for clave, valor in (("causes", causes), ("caused_by", caused_by)):
                if valor is None and isinstance(previa.fm.get(clave), list):
                    if clave == "causes":
                        causes = [str(v) for v in previa.fm[clave]]
                    else:
                        caused_by = [str(v) for v in previa.fm[clave]]
            if verified_by is None:
                verified_by = previa.campo("verified_by")
            if related_code is None:
                related_code = re.findall(r"(?m)^\| código \| `([^`]+)` \|",
                                          previa.seccion("Trazabilidad") or "") or None
            if reopen_reason is None:
                reopen_reason = previa.campo("reopen_reason")
            if family is None:
                family = previa.campo("family")
        elif entrada_previa is not None:
            estado_previo = entrada_previa.get("status")
        phase = phase if phase in PHASES else "open"
        severity = severity if severity in SEVERITIES else "medium"
        status = status or estado_previo or "open"
        if symptom is None:
            # Bug nuevo (o sin nota previa legible): el síntoma es el
            # argumento obligatorio que la spec declara; re-guardar lo hereda.
            return emit_error("vault_bug_save", "MISSING_REQUIRED_ARG",
                              "symptom es obligatorio al registrar un bug nuevo: "
                              "un bug sin síntoma observable no es reproducible")
        if not symptom.strip():
            return {
                "ok": False,
                "error_code": "EMPTY_SYMPTOM",
                "error": (
                    "El síntoma no puede estar vacío: un bug sin síntoma observable "
                    "no es reproducible y no se puede cerrar"
                ),
            }
        rechazo = rechazo_de_transicion("vault_bug_save", estado_previo, status,
                                        motivo_nuevo)
        if rechazo:
            return {**emit_error("vault_bug_save", "illegal_status_transition",
                                 rechazo["message"]), **rechazo["datos"]}

        # Identidad estable: re-guardar el mismo defecto (mismo proyecto y
        # título, aunque cambie de fase) conserva `bug_id`, `id` y `createdAt`.
        # Antes se calculaban como `len(index)+1` y uuid nuevos ANTES de buscar
        # la entrada: la nota re-guardada pasaba a BUG-003 mientras el índice
        # seguía en BUG-001, y el siguiente defecto nuevo repetía BUG-003
        # (medido con la CLI instalada, 2026-11-29).
        if entrada_previa is not None and entrada_previa.get("bug_id"):
            bug_id = str(entrada_previa["bug_id"])
            note_id = str(entrada_previa.get("docId")
                          or (previa.campo("id") if previa is not None else None)
                          or uuid.uuid4())
        else:
            numeros = [int(m.group(1)) for b in index["bugs"]
                       if (m := re.fullmatch(r"BUG-(\d+)", str(b.get("bug_id") or "")))]
            bug_id = f"BUG-{max(numeros, default=0) + 1:03d}"
            note_id = str(uuid.uuid4())
        creado = (previa.campo("createdAt") if previa is not None else None) or now

        note_path = _bugs_dir() / _PHASE_FOLDER[phase] / f"{safe_project}-{slugify(title)}.md"
        try:
            assert_within_vault(note_path, _raiz())
        except ValueError as exc:
            return {"ok": False, "error_code": "INVALID_PATH", "error": str(exc)}

        # E-25 (F3): cambiar de fase es MOVER la nota, no copiarla. Antes la
        # nota nueva se escribía en la carpeta de la fase destino, la previa
        # seguía en la de origen y el índice ganaba una segunda entrada con el
        # mismo bug_id (medido en vault-sandbox, 2026-11-29: G-01 open+fixed).
        # Se mueve antes de componer para que conservar_nota_generada vea el
        # texto previo y la identidad (id, createdAt) siga intacta.
        movida_desde = None
        if entrada_previa is not None and entrada_previa.get("relPath"):
            ruta_previa = _raiz() / entrada_previa["relPath"]
            if (ruta_previa != note_path and ruta_previa.exists()
                    and not note_path.exists()):
                assert_within_vault(ruta_previa, _raiz())
                note_path.parent.mkdir(parents=True, exist_ok=True)
                os.replace(ruta_previa, note_path)
                movida_desde = str(entrada_previa["relPath"])

        tags_list = _repo().tags_de_guardado([*(tags or []), safe_project, "bug", severity])

        frontmatter = Frontmatter()
        frontmatter.set("title", title, texto=True)
        frontmatter.set("id", note_id)
        frontmatter.set("bug_id", bug_id)
        frontmatter.set("type", "bug")
        frontmatter.set("project", project, texto=True)
        frontmatter.set("phase", phase)
        frontmatter.lineas(status_frontmatter_lines("vault_bug_save", status))
        frontmatter.set("severity", severity)
        if family:
            frontmatter.set("family", family)
        if reopen_reason:
            frontmatter.set("reopen_reason", reopen_reason, texto=True)
        # Aristas tipadas: la causalidad es un predicado, no un `related` genérico.
        # Es la diferencia entre "estas dos notas se mencionan" y "esta explica
        # aquella", y solo la segunda sirve para navegar hacia atrás desde el
        # síntoma hasta el origen.
        if causes:
            frontmatter.set("causes", causes)
        if caused_by:
            frontmatter.set("caused_by", caused_by)
        if verified_by:
            frontmatter.set("verified_by", verified_by)
        frontmatter.set("createdAt", creado)
        frontmatter.set("updatedAt", now)
        frontmatter.set("tags", tags_list)
        # Un defecto abierto compromete la integridad de lo que documenta el vault:
        # por eso no hereda el `medium` por defecto mientras siga abierto.
        frontmatter.set(
            "cia_integrity",
            "high" if status in ("open", "confirmed", "in_fix") else "medium",
        )
        frontmatter.set("cia_availability", "medium")
        frontmatter.set("cia_sensitivity", "internal")
        frontmatter.set("agent", agent)

        cuerpo = [f"## Síntoma\n\n{symptom.strip()}"]
        if repro:
            cuerpo.append(f"## Reproducción\n\n{repro.strip()}")
        if root_cause:
            cuerpo.append(f"## Causa raíz\n\n{root_cause.strip()}")
        if fix:
            cuerpo.append(f"## Corrección\n\n{fix.strip()}")

        if causes or caused_by or verified_by or related_code:
            filas = ["## Trazabilidad\n", "| Predicado | Referencia |", "|---|---|"]
            for destino in causes or []:
                filas.append(f"| causa | {safe_wikilink(destino)} |")
            for destino in caused_by or []:
                filas.append(f"| causado por | {safe_wikilink(destino)} |")
            if verified_by:
                filas.append(f"| verificado por | {safe_wikilink(verified_by)} |")
            for archivo in related_code or []:
                filas.append(f"| código | `{archivo}` |")
            cuerpo.append("\n".join(filas))

        fases = " | ".join(f"**{p}**" if p == phase else p for p in PHASES)
        cuerpo.append(f"## Ciclo\n\n{fases}")
        # nota-escalonada S4: a bug is an event record; it may stay short,
        # but it names its parent, the project card.
        lead = f"Defecto del proyecto {enlace_a_ficha(project)}, en fase `{phase}`."

        note_path.parent.mkdir(parents=True, exist_ok=True)
        contenido = conservar_nota_generada(
            note_path,
            sanitize_content(
                frontmatter.render() + "\n\n" + nota_escalonada(title, lead) + "\n"
                + "\n\n".join(cuerpo),
                dry_run=False,
            )[0],
            campos=("bug_id",),
        )
        previo = ""
        if note_path.exists():
            try:
                previo = note_path.read_text(encoding="utf-8")
            except OSError:
                previo = ""
        # Se compara lo que queda en disco, no el texto del llamador: el
        # escritor de dominio completa contrato e identidad (`owner`,
        # `origin`, ADR-0007) antes de comparar, y el texto sin completar
        # nunca era igual al previo. El índice se reescribía con un
        # `updatedAt` nuevo en cada re-guardado idéntico (toolkit_audit
        # c3, 2026-12-02).
        escrito = escribir_nota_de_dominio(note_path, contenido)
        sin_cambio = bool(previo) and escrito == previo

        rel = str(note_path.relative_to(_raiz())).replace("\\", "/")
        # O4: identidad por ruta (proyecto+título). Antes el registro ANEXABA
        # una entrada por llamada y el correlativo se recalculaba desde su
        # longitud: re-guardar el mismo defecto dejaba BUG-002 apuntando a la
        # nota de BUG-001 (medido: .bugs-index.json 1 → 2). Si la nota no
        # cambió, la entrada tampoco se toca.
        existente = next((b for b in index["bugs"]
                          if b.get("relPath") == rel), None)
        if existente is None and movida_desde is not None:
            # La entrada del defecto movido se reescribe, no se duplica (E-25).
            existente = entrada_previa
            sin_cambio = False
        if existente is not None:
            bug_id = str(existente.get("bug_id") or bug_id)
            note_id = str(existente.get("docId") or note_id)
            if not sin_cambio:
                index["bugs"][index["bugs"].index(existente)] = {
                    "docId": note_id,
                    "bug_id": bug_id,
                    "project": project,
                    "title": title,
                    "phase": phase,
                    "status": status,
                    "severity": severity,
                    **({"family": family} if family else {}),
                    "relPath": rel,
                    "updatedAt": now,
                }
        else:
            index["bugs"].append({
                "docId": note_id,
                "bug_id": bug_id,
                "project": project,
                "title": title,
                "phase": phase,
                "status": status,
                "severity": severity,
                **({"family": family} if family else {}),
                "relPath": rel,
                "updatedAt": now,
            })
        _bugs_dir().mkdir(parents=True, exist_ok=True)
        recurrencia = (_recurrencia(index["bugs"], family, bug_id)
                       if family else None)

    return {
        "ok": True,
        **write_report(),
        "path": rel,
        "bug_id": bug_id,
        "phase": phase,
        "status": status,
        "previous_status": estado_previo,
        **({"moved_from": movida_desde} if movida_desde else {}),
        "action": "unchanged" if existente is not None and sin_cambio else (
            "updated" if existente is not None else "created"),
        **({"family_recurrence": recurrencia} if recurrencia else {}),
        # FLAG-011 (F10): un arreglo sin test que lo verifique puede volver sin
        # que nada lo detecte. Aviso, no rechazo: hay notas `fixed` anteriores.
        **({"regression_warning": "F10: fase fixed sin verified_by; nombra el "
            "test de regresión que falla antes del arreglo (DN-01)"}
           if phase == "fixed" and not verified_by else {}),
    }


def _recurrencia(bugs: List[Dict[str, Any]], family: str, bug_id: str) -> Dict[str, Any]:
    """Cuántos defectos distintos del índice comparten familia (P-11).

    Se cuenta por `bug_id`, no por entrada ni por ruta: re-guardar el mismo
    defecto, o moverlo de fase (otra carpeta), no es recurrencia. El defecto
    recién guardado cuenta aunque su entrada no se haya reescrito (guardado
    sin cambios), porque su familia vive en la nota.
    """
    rutas = {b.get("bug_id") for b in bugs if b.get("family") == family}
    rutas.add(bug_id)
    n = len(rutas)
    return {
        "family": family,
        "count": n,
        "escalate": n >= UMBRAL_DE_ESCALADO,
        "required_action": ("guard+test (skill vault-mejora-continua, etapa 3)"
                            if n >= UMBRAL_DE_ESCALADO else None),
        "bugs": sorted(r for r in rutas if r),
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="vault_bug_save — ciclo del defecto en 18_Bugs/",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Ejemplos:

  python vault_bug_save.py --project mi-api --title "Token numérico coercionado" \\
      --symptom "El literal 0.5 llega al CSS como '0.5px'" --status open --severity high

  python vault_bug_save.py --project mi-api --title "Coerción de unidades CSS" \\
      --phase root-cause --symptom "..." --causes token-numeric-coercion

Notas:
  - phase: open | root-cause | fixed  → determina la subcarpeta destino
  - status: vocabulario de dominio (bug_state); `status` se emite canónico (AP-38)
  - --causes / --caused_by son aristas tipadas del grafo, no `related` genérico
""",
        allow_abbrev=False,
    )
    parser.add_argument("--project", type=proyecto_registrado("vault_bug_save"), required=True, help="Slug del proyecto")
    parser.add_argument("--title", required=True, help="Título breve del defecto")
    parser.add_argument("--symptom", default=None,
                        help="Qué se observa que falla; obligatorio en un defecto nuevo, sin "
                             "pasar conserva el previo")
    parser.add_argument("--phase", default=None, choices=PHASES,
                        help="Fase (default: la previa, o open)")
    parser.add_argument("--status", default=None, choices=BUG_STATES,
                        help="Estado (default: el previo, o open). La transición se valida "
                             "contra la tabla AP-41")
    parser.add_argument("--reopen_reason", default=None,
                        help="Motivo obligatorio para reabrir un defecto cerrado (AP-41)")
    parser.add_argument("--severity", default=None, choices=SEVERITIES,
                        help="Severidad (default: la previa, o medium)")
    parser.add_argument("--repro", help="Pasos de reproducción")
    parser.add_argument("--root-cause", dest="root_cause", help="Causa raíz")
    parser.add_argument("--fix", help="Corrección aplicada")
    parser.add_argument("--causes", nargs="*", help="Notas que este defecto causa")
    parser.add_argument("--caused-by", dest="caused_by", nargs="*", help="Notas que lo causan")
    parser.add_argument("--verified-by", dest="verified_by", help="Test que lo verifica")
    parser.add_argument("--related-code", dest="related_code", help="Archivos separados por coma")
    parser.add_argument("--tags", nargs="*", help="Tags adicionales")
    parser.add_argument("--agent", help="Agente que registra (AP-16)")
    parser.add_argument("--family", default=None, choices=FAMILIES,
                        help="Familia F1..F13 de la skill vault-mejora-continua (default: "
                             "la previa). Devuelve la recurrencia; >=2 exige guard+test")

    args = parser.parse_args()

    codigo = None
    if args.related_code:
        codigo = [f.strip() for f in args.related_code.split(",") if f.strip()]

    result = vault_bug_save(
        project=args.project,
        title=args.title,
        symptom=args.symptom,
        phase=args.phase,
        status=args.status,
        severity=args.severity,
        repro=args.repro,
        root_cause=args.root_cause,
        fix=args.fix,
        causes=args.causes,
        caused_by=args.caused_by,
        verified_by=args.verified_by,
        related_code=codigo,
        tags=args.tags,
        agent=args.agent,
        reopen_reason=args.reopen_reason,
        family=args.family,
    )

    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0 if result.get("ok") else 1


if __name__ == "__main__":
    sys.exit(wrap_main(main, "vault_bug_save"))
