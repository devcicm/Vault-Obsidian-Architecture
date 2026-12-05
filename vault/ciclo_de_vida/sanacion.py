#!/usr/bin/env python3
"""vault_sanacion — El plan de sanación de un vault preexistente, medido.

Entry point de la skill `vault-sanacion`. `docs/MODO-AGENTICO-SANACION.md`
describe 12 fases para tomar un vault que ya existe —escrito por agentes sin
estándar, o por personas, o por ambos— y dejarlo conforme sin perder nada. Ese
documento se ejecutaba **leyéndolo**: el agente lo abría, decidía por su cuenta
qué fases aplicaban, y esa decisión no quedaba escrita en ningún sitio.

Lo que esta tool aporta no es automatizar la sanación —no puede, y no debe— sino
**medir antes de decidir**. Devuelve las 12 fases con un veredicto por fase:
`applies`, `clean` o `unknown`, cada uno con la evidencia que lo sostiene. Un
plan sin medida es una lista de buenas intenciones; el orden de las fases importa
—reubicar antes de arreglar enlaces multiplica los enlaces rotos— y saber cuáles
puedes saltarte es lo que hace que el orden sea seguro.

**No escribe. Nunca.** Es la regla 2 del modo agéntico —el subagente propone, no
escribe— aplicada a la tool que propone: cada fase nombra la tool del estándar
que sí escribe, con su guard y su entrada en la bitácora de cambios. Una tool de
diagnóstico con permiso de escritura es un segundo autor sin norma que lo
gobierne.

El vault destino se resuelve por autodetección de `vault_io`, o se fuerza con la
variable de entorno `VAULT_ROOT` — que es como se apunta a un vault ajeno, que es
el único sitio donde esto sirve de algo (regla 7 de AGENTS.md: `vault-sandbox/`
comparte los supuestos de las tools y no puede revelar una discrepancia).

Uso:
    VAULT_ROOT=/ruta/al/vault-ajeno python vault_sanacion.py
    python vault_sanacion.py --phase 8        # detalle de una fase
    python vault_sanacion.py --strict         # exit 1 si alguna fase aplica
"""

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

from vault_errors import emit_error, wrap_main
import vault_io
from vault.gobernanza.auditoria_runtime import auditar_runtime

#: Las 12 fases de `docs/MODO-AGENTICO-SANACION.md`. El orden **es** el
#: contrato: cada fase asume cerradas las anteriores. Reubicar (7) antes de
#: arreglar enlaces (8) no es una preferencia de estilo — al revés, cada nota
#: movida rompe los enlaces que acabas de reparar.
FASES = [
    (1, "Copiar el vault; congelar el original", None,
     "dónde vive la copia (fuera de git si hay datos ajenos)"),
    (2, "Inventario: qué hay y qué falta", "vault_audit", None),
    (3, "Estructura: secciones numeradas", "vault_init",
     "qué carpeta suelta corresponde a qué sección"),
    # Hasta v40.36 la fase 4 nombraba a `vault_write`, que crea notas pero no
    # completa el frontmatter de una que ya existe.
    (4, "Frontmatter mínimo en notas sin él", "vault_frontmatter_completar",
     "si el valor inferido es el verdadero: cada uno declara su origen (H1, mtime, por defecto)"),
    (5, "Encoding y mojibake", "vault_encoding", None),
    (6, "Normas: pasada de vault_norms --audit", "vault_norms",
     "cuáles son deuda real y cuáles ruido de la tool"),
    (7, "Reubicar lo que está fuera de estructura", "vault_move",
     "exige mapa de rollback (AP-10)"),
    (8, "Enlaces rotos", "vault_graph_fix --classify",
     "qué es una nota ausente y qué un símbolo de código"),
    (9, "Diagramas", "vault_mermaid_check", None),
    (10, "Tags y vocabulario", "vault_tags", "el vocabulario propio del dominio"),
    (11, "Índices y grafo", "vault_reindex, vault_graph", None),
    (12, "Re-audit y contraste contra la baseline", "vault_audit",
     "qué deltas son avance y cuáles son artefacto"),
]


def _fase(numero, veredicto, evidencia, medida=None):
    n, titulo, tool, decision = next(f for f in FASES if f[0] == numero)
    entrada = {
        "phase": n,
        "title": titulo,
        "tool": tool,
        "verdict": veredicto,
        "evidence": evidencia,
    }
    if medida is not None:
        entrada["measured"] = medida
    if decision:
        entrada["decision_not_automatable"] = decision
    return entrada


def _medir_audit(root):
    """Fases 2, 4 y 12: lo que el audit ya sabe contar.

    Se apunta la raíz del proceso, no la constante del módulo. `vault_audit`
    migró al contexto Gobernanza y resuelve la raíz al usarla: `vault_audit.
    VAULT_ROOT = root` seguía siendo una asignación legal de Python y no tenía
    ningún efecto, así que las fases 2, 4 y 12 habrían medido el vault
    **detectado** en vez del pedido —y devuelto un plan verosímil para el vault
    equivocado, sin excepción que lo delatara—. Es justo el modo de fallo que el
    modo agéntico de sanación no puede permitirse: se ejecuta contra vaults
    ajenos, donde detectado y pedido casi nunca coinciden.
    """
    previa = vault_io.get_vault_root()
    try:
        import vault_audit

        vault_io.set_vault_root(root)
        return vault_audit.vault_audit()
    except Exception as exc:  # noqa: BLE001 — una medida que falla no es "limpio"
        return {"_error": f"{type(exc).__name__}: {exc}"}
    finally:
        # La raíz es estado de proceso: apuntarla y no devolverla haría que una
        # sola llamada a `plan_de_sanacion()` reapuntase el vault de quien la
        # invocó. Read-only significa también no dejar rastro en el proceso.
        vault_io.set_vault_root(previa)


#: Criterio del orden de la fase 8 (deuda #11), publicado con el orden.
_CRITERIO_DEL_ORDEN = (
    "primero las notas de `vaultCore` (fan-in sobre el escalón, medido por "
    "`vault_audit`), de más a menos citada; después el resto, de más a menos "
    "enlaces rotos; a igualdad, por ruta"
)


def _orden_de_reparacion(audit):
    """Las notas con enlaces rotos, en el orden en que conviene repararlas.

    De lo que `vaultCore` habilitaba, la prioridad en `vault_context_pack` se
    midió y bajó el recall, y el peso en el `healthIndex` lo descartó el
    usuario; el orden de la sanación es lo que queda. Una nota del núcleo es la
    puerta por la que se lee medio vault: un enlace roto ahí lo encuentra todo
    el que entra. Solo se ordena la evidencia del audit: qué enlace es una nota
    ausente y qué un símbolo de código sigue sin ser automatizable. `None` si
    el audit no midió los enlaces —no se ordena lo que no se midió—.
    """
    issues = audit.get("issues") if isinstance(audit, dict) else None
    rotos = issues.get("brokenLinks") if isinstance(issues, dict) else None
    if not isinstance(rotos, list):
        return None
    nucleo = audit.get("vaultCore") if isinstance(audit.get("vaultCore"), dict) else {}
    fan_in = {e["path"]: e["fanIn"] for e in nucleo.get("notes") or []}
    por_nota = Counter(e.get("from") for e in rotos if isinstance(e, dict) and e.get("from"))
    filas = []
    for ruta, n in por_nota.items():
        fila = {"path": ruta, "brokenLinks": n, "core": ruta in fan_in}
        if ruta in fan_in:
            fila["fanIn"] = fan_in[ruta]
        filas.append(fila)
    filas.sort(key=lambda e: (not e["core"], -e.get("fanIn", 0), -e["brokenLinks"], e["path"]))
    return filas


def _medir_normas(root):
    """Fase 6: sólo deuda observable en el runtime consumidor."""
    try:
        return auditar_runtime(root=root)
    except Exception as exc:  # noqa: BLE001
        return {"_error": f"{type(exc).__name__}: {exc}"}


def _medir_indice(root):
    """Fase 11: el mismo criterio que la puerta de AP-47, leído de su dueño."""
    try:
        from vault.ciclo_de_vida.repositorio import RepositorioCicloDeVida
        from vault.kernel import construir

        return RepositorioCicloDeVida(construir(root)).coherencia_de_indices()
    except Exception as exc:  # noqa: BLE001
        return {"_error": f"{type(exc).__name__}: {exc}"}


#: Los tipos de `vault_encoding.detect_issues` que significan **daño**, no
#: estilo. `smart_quotes`, `unicode_dash` y `nfd_char` describen texto correcto
#: escrito a propósito: este mismo repo redacta con em-dash. Contarlos aquí da
#: 106 notas «afectadas» de 111 en `vault-sandbox/` — un plan donde la fase 5
#: siempre aplica es un plan que nadie lee. La fase 5 del modo agéntico es
#: mojibake y caracteres rotos, no normalización tipográfica; `vault_encoding`
#: mide bien, lo que estaba mal era el criterio con que se leía su salida.
_ENCODING_DANINO = frozenset({"invisible_char", "control_char", "bom",
                             "newline_inconsistency", "mojibake"})


def _medir_encoding(root):
    """Fase 5: el audit no cuenta mojibake, así que se cuenta aquí.

    Devuelve el número de notas con al menos un hallazgo **dañino**, o `None`
    si no se pudo medir. Contar notas y no hallazgos es deliberado: la unidad
    de trabajo de la fase 5 es el fichero que hay que abrir.
    """
    try:
        import vault_encoding

        from vault.kernel import construir
        from vault.kernel.enumeracion import notas_en_disco

        repo = construir(root)
        afectadas = 0
        for nota in notas_en_disco(repo.raiz, repo.ctx.secciones.ordenadas()):
            try:
                texto = nota.read_text(encoding="utf-8", errors="replace")
            except Exception:  # noqa: BLE001 — ilegible se trata aparte, en el audit
                continue
            hallazgos = vault_encoding.detect_issues(texto)
            if any(h.get("type") in _ENCODING_DANINO for h in hallazgos):
                afectadas += 1
        return afectadas
    except Exception:  # noqa: BLE001
        return -1


def _medir_fuera_de_estructura(root):
    """Fases 2 y 7: los `.md` que el audit no ve porque no cuelgan de una sección.

    El audit, el índice y la medida de encoding enumeran con el criterio de
    `es_nota_indexable`: solo notas dentro de una sección canónica. Sobre un
    vault ajeno —el único sitio donde esta tool sirve— casi todo está fuera:
    contra obsidian-help (181 notas) el inventario decía «2 notas» y seis fases
    salían limpias sin haber comprobado nada (OPEN-07, 2026-12-02). Se cuenta
    aquí con la población de `insights` (visibles, sin instantáneas ni
    node_modules) y sin las carpetas de raíz que el registro declara legítimas.
    Devuelve `{"on_disk", "outside", "sample"}` o `{"_error"}`.
    """
    try:
        import vault_registry
        from vault.kernel.enumeracion import es_nota_indexable

        secciones = set(vault_registry.ORDERED_SECTIONS)
        no_seccion = set(vault_registry.NON_SECTION_ROOT_FOLDERS)
        en_disco, fuera = 0, []
        for nota in sorted(root.rglob("*.md")):
            partes = nota.relative_to(root).parts
            if (any(p.startswith(".") for p in partes) or "node_modules" in partes
                    or partes[0] in no_seccion
                    or vault_io.is_snapshot_path(nota.relative_to(root).as_posix())):
                continue
            en_disco += 1
            if not es_nota_indexable(nota, root, secciones):
                fuera.append("/".join(partes))
        return {"on_disk": en_disco, "outside": len(fuera), "sample": fuera[:10]}
    except Exception as exc:  # noqa: BLE001 — una medida que falla no es "limpio"
        return {"_error": f"{type(exc).__name__}: {exc}"}


#: Fases que miden solo las notas dentro de secciones. Su `clean` es honesto
#: únicamente si cubrió todo el vault: «limpio» sobre cero notas comprobadas, o
#: sobre una parte, es un oráculo degradado y se publica `unknown`.
_FASES_ACOTADAS_A_SECCIONES = (4, 5, 6, 8, 9, 10, 11)


def _secciones_ausentes(root):
    """Fase 3: contra el registro canónico, no contra una lista propia."""
    try:
        import vault_registry

        return [
            s for s in vault_registry.ORDERED_SECTIONS
            if not (root / s).is_dir()
        ]
    except Exception as exc:  # noqa: BLE001
        return [f"_error: {type(exc).__name__}: {exc}"]


def plan_de_sanacion(root=None):
    """Las 12 fases con veredicto y evidencia. Read-only de principio a fin."""
    root = Path(root) if root else vault_io.get_vault_root()
    audit = _medir_audit(root)
    normas = _medir_normas(root)
    indice = _medir_indice(root)
    ausentes = _secciones_ausentes(root)
    estructura = _medir_fuera_de_estructura(root)
    fuera = estructura.get("outside") if "_error" not in estructura else None

    def _stat(*claves):
        """Un contador del audit, o None si el audit no pudo medirlo.

        `issues.*` son listas de hallazgos, no cifras: lo que interesa aquí es
        cuántos hay. Leer la longitud en vez de exigir un `int` es la diferencia
        entre siete fases en `unknown` y siete fases medidas — el primer intento
        pedía `int` y dejó el plan entero a ciegas sin que nada fallara.
        """
        nodo = audit
        for k in claves:
            if not isinstance(nodo, dict) or k not in nodo:
                return None
            nodo = nodo[k]
        if isinstance(nodo, bool):
            return None
        if isinstance(nodo, int):
            return nodo
        if isinstance(nodo, (list, tuple, dict)):
            return len(nodo)
        return None

    def _por_contador(numero, valor, texto_si_aplica, texto_si_limpio):
        if valor is None:
            return _fase(numero, "unknown",
                         "el audit no pudo medirlo; trátalo como pendiente")
        if valor:
            return _fase(numero, "applies", texto_si_aplica.format(n=valor), valor)
        return _fase(numero, "clean", texto_si_limpio, 0)

    fases = []

    # 1 — Copiar. Ninguna tool puede saber si ya lo hiciste; se declara siempre
    # pendiente a propósito. Dar por hecha la copia es el único fallo de este
    # modo que no tiene vuelta atrás.
    fases.append(_fase(
        1, "applies",
        "sin copia verificable, la sanación es irreversible: hazla y congela el "
        "original antes de la fase 2. Ninguna medida puede confirmarlo por ti.",
    ))

    total = _stat("stats", "total")
    fase_2 = _fase(
        2,
        "clean" if isinstance(total, int) else "unknown",
        f"inventario tomado: {total} notas" if isinstance(total, int)
        else "el audit no devolvió inventario; sin baseline no hay fase 12",
        total,
    )
    if isinstance(total, int) and fuera:
        fase_2["evidence"] = (
            f"inventario tomado: {total} notas en secciones de "
            f"{estructura['on_disk']} .md en disco; {fuera} fuera de estructura "
            f"que el audit no mide"
        )
    if "_error" not in estructura:
        fase_2["on_disk"] = estructura["on_disk"]
    fases.append(fase_2)

    fases.append(_fase(
        3,
        "applies" if ausentes else "clean",
        f"{len(ausentes)} sección(es) del registro sin carpeta: "
        f"{', '.join(ausentes[:6])}" if ausentes
        else "las 22 secciones del registro existen",
        len(ausentes),
    ))

    fases.append(_por_contador(
        # Hasta v40.36 contaba `missingType`: una nota con `type:` y sin `id:`
        # la rechaza `vault_validate` y aquí salía limpia. `missingContract` es
        # la lectura del dueño del contrato, con el parser de `vault_validate`.
        4, _stat("issues", "missingContract"),
        "{n} nota(s) con campos del contrato ausentes o con un bloque ilegible",
        "toda nota lleva los campos que el contrato exige",
    ))
    fases.append(_por_contador(
        5, _medir_encoding(root),
        "{n} nota(s) con caracteres rotos: invisibles, de control, BOM o "
        "newlines mezclados (la tipografía deliberada no cuenta)",
        "sin encoding dañado",
    ))

    violaciones = normas.get("violations") if isinstance(normas, dict) else None
    if violaciones is None:
        fases.append(_fase(6, "unknown", f"vault_norms no pudo medir: "
                                         f"{normas.get('_error', 'sin detalle')}"))
    else:
        fases.append(_fase(
            6, "applies" if violaciones else "clean",
            f"{len(violaciones)} violación(es) de norma; decide cuáles son deuda "
            f"real antes de tocar nada" if violaciones
            else "0 violaciones contra el catálogo de normas",
            len(violaciones),
        ))

    huerfanas = _stat("issues", "orphans")
    if fuera:
        fase_7 = _fase(
            7, "applies",
            f"{fuera} .md fuera de las secciones (p. ej. "
            f"{', '.join(estructura['sample'][:3])}) y {huerfanas or 0} "
            f"huérfana(s) dentro — exige mapa de rollback (AP-10)",
            fuera + (huerfanas or 0),
        )
        fase_7["outside_sample"] = estructura["sample"]
        fases.append(fase_7)
    elif fuera is None:
        fases.append(_fase(
            7, "unknown",
            f"no se pudo contar lo que hay fuera de las secciones: "
            f"{estructura['_error']}"))
    else:
        fases.append(_por_contador(
            7, huerfanas,
            "{n} nota(s) fuera de la estructura — exige mapa de rollback (AP-10)",
            "ninguna nota fuera de estructura",
        ))
    fase_8 = _por_contador(
        8, _stat("issues", "brokenLinks"),
        "{n} enlace(s) roto(s); clasifica antes de reparar, empezando por el "
        "núcleo del vault",
        "sin enlaces rotos",
    )
    orden = _orden_de_reparacion(audit)
    if fase_8["verdict"] == "applies" and orden:
        fase_8["order"] = orden
        fase_8["order_criterion"] = _CRITERIO_DEL_ORDEN
    fases.append(fase_8)
    fases.append(_por_contador(
        9, _stat("issues", "mermaidErrors"),
        "{n} diagrama(s) que no compilan",
        "los diagramas compilan",
    ))
    fases.append(_por_contador(
        10, _stat("issues", "missingTags"),
        "{n} nota(s) sin tags",
        "toda nota tiene tags",
    ))

    if "_error" in indice:
        fases.append(_fase(11, "unknown", f"no se pudo medir: {indice['_error']}"))
    else:
        fases.append(_fase(
            11,
            "clean" if indice.get("ok") else "applies",
            f"índice al día ({indice.get('indexed')} indexadas)"
            if indice.get("ok")
            else f"{indice.get('status')}: {indice.get('on_disk')} en disco, "
                 f"{indice.get('indexed')} indexadas (AP-47)",
            indice.get("missing_count"),
        ))

    # Oráculo degradado: un `clean` que no cubrió el vault entero no es limpio.
    if fuera or total == 0:
        motivo = (
            f"comprobó {total} nota(s) en secciones y dejó {fuera} fuera de "
            f"estructura sin mirar; vuelve a medir tras la fase 7"
            if fuera else "cero notas comprobadas: «limpio» sin oráculo"
        )
        for fase in fases:
            if (fase["phase"] in _FASES_ACOTADAS_A_SECCIONES
                    and fase["verdict"] == "clean"):
                fase["verdict"] = "unknown"
                fase["evidence"] = f"sin verificar: {motivo} ({fase['evidence']})"

    # 12 — El re-audit no puede estar "limpio" antes de sanar: mide el después
    # contra el antes, y el antes es esta misma ejecución.
    fases.append(_fase(
        12, "applies",
        "guarda este sobre y, al terminar, vuelve a correr la tool con "
        "--baseline <sobre.json>: cierra esta fase con los deltas fase a fase",
    ))

    aplican = [f["phase"] for f in fases if f["verdict"] == "applies"]
    desconocidas = [f["phase"] for f in fases if f["verdict"] == "unknown"]
    return {
        "ok": True,
        "tool": "vault_sanacion",
        "vault_root": str(root),
        "vault_root_origin": vault_io.vault_root_origin(),
        "phases": fases,
        "phases_apply": aplican,
        "phases_unknown": desconocidas,
        "writes": False,
        "next": (
            f"empieza por la fase {aplican[0]}" if aplican
            else "ninguna fase con deuda medible; la 1 y la 12 son siempre tuyas"
        ),
    }


#: Fases cuyo contador baja cuando la sanación avanza. La 2 es el inventario:
#: no mejora ni empeora, pero si baja es que se perdieron notas, y eso la
#: sanación —que no borra— no puede hacerlo sin que sea un artefacto.
_FASES_CON_DEUDA = tuple(range(3, 12))


def contrastar_con_baseline(plan, baseline):
    """P-10: cierra la fase 12 comparando este plan con el sobre de antes.

    `baseline` es el JSON que esta misma tool emitió antes de sanar. Por fase
    medida en los dos: `avance` si el contador bajó, `regresion` si subió,
    `igual` si no cambió. La fase 12 queda `clean` solo si no hay regresiones
    ni notas perdidas; si no, `applies` con cuáles. Devuelve el plan nuevo; no
    escribe nada.
    """
    antes = {f.get("phase"): f for f in (baseline or {}).get("phases", [])
             if isinstance(f, dict)}
    deltas = []
    for fase in plan["phases"]:
        n = fase["phase"]
        if n not in (2, *_FASES_CON_DEUDA):
            continue
        a, d = antes.get(n, {}).get("measured"), fase.get("measured")
        if not isinstance(a, int) or not isinstance(d, int):
            deltas.append({"phase": n, "before": a, "after": d, "change": "sin_medida"})
            continue
        if n == 2:
            cambio = "notas_perdidas" if d < a else ("notas_nuevas" if d > a else "igual")
        else:
            cambio = "avance" if d < a else ("regresion" if d > a else "igual")
        deltas.append({"phase": n, "before": a, "after": d, "delta": d - a, "change": cambio})

    malas = [x for x in deltas if x["change"] in ("regresion", "notas_perdidas")]
    avances = [x["phase"] for x in deltas if x["change"] == "avance"]
    if malas:
        fase_12 = _fase(12, "applies",
                        "contra la baseline empeoró: " + ", ".join(
                            f"fase {x['phase']} {x['before']}→{x['after']}" for x in malas)
                        + "; decide si es artefacto de la sanación o deuda nueva",
                        len(malas))
    else:
        fase_12 = _fase(12, "clean",
                        f"contra la baseline: {len(avances)} fase(s) mejoraron, "
                        "ninguna empeoró y no se perdió ninguna nota", 0)
    fase_12["baseline_deltas"] = deltas
    fases = [fase_12 if f["phase"] == 12 else f for f in plan["phases"]]
    aplican = [f["phase"] for f in fases if f["verdict"] == "applies"]
    return {**plan, "phases": fases, "phases_apply": aplican,
            "next": (f"empieza por la fase {aplican[0]}" if aplican
                     else "ninguna fase con deuda medible; la 1 es siempre tuya")}


def main() -> int:
    parser = argparse.ArgumentParser(
        description="vault_sanacion — plan de sanación medido; no escribe nada",
        allow_abbrev=False,
    )
    parser.add_argument(
        "--phase", type=int, help="Detalle de una sola fase (1..12)"
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Exit 1 si alguna fase aplica o no se pudo medir",
    )
    parser.add_argument(
        "--baseline", metavar="SOBRE_JSON",
        help="Sobre JSON de una ejecución anterior: cierra la fase 12 con los deltas fase a fase",
    )
    args = parser.parse_args()

    plan = plan_de_sanacion()
    if args.baseline:
        # S-P3-1: el sobre es de una corrida anterior; vive en el vault o junto
        # a quien lanza la tool. Fuera de ahí, `--baseline` era un oráculo de
        # lectura sobre cualquier JSON del disco (p. ej. por MCP).
        # El CWD que cuenta es el del cliente (VAULT_CLIENT_CWD por MCP), no
        # el del proceso, que por MCP es `scripts/`.
        trabajo = vault_io.client_cwd().resolve()
        destino = Path(args.baseline).expanduser()
        destino = (destino if destino.is_absolute() else trabajo / destino).resolve()
        anclas = (Path(vault_io.get_vault_root()).resolve(), trabajo)
        if not any(destino.is_relative_to(a) for a in anclas):
            print(json.dumps(
                emit_error("vault_sanacion", "INVALID_PATH",
                           "--baseline debe estar dentro del vault o del directorio de trabajo"),
                indent=2, ensure_ascii=False,
            ))
            return 1
        try:
            baseline = json.loads(destino.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            print(json.dumps(
                emit_error("vault_sanacion", "INVALID_VALUE",
                           f"--baseline ilegible ({type(exc).__name__}): {exc}"),
                indent=2, ensure_ascii=False,
            ))
            return 1
        if not isinstance(baseline, dict) or not isinstance(baseline.get("phases"), list):
            print(json.dumps(
                emit_error("vault_sanacion", "INVALID_VALUE",
                           "--baseline no es un sobre de vault_sanacion (falta `phases`)"),
                indent=2, ensure_ascii=False,
            ))
            return 1
        plan = contrastar_con_baseline(plan, baseline)
    if args.phase:
        elegida = [f for f in plan["phases"] if f["phase"] == args.phase]
        if not elegida:
            print(json.dumps(
                emit_error("vault_sanacion", "INVALID_VALUE",
                           f"fase {args.phase} fuera de rango (1..12)"),
                indent=2, ensure_ascii=False,
            ))
            return 1
        plan = {**plan, "phases": elegida}

    print(json.dumps(plan, indent=2, ensure_ascii=False))
    if args.strict and (plan["phases_apply"] or plan["phases_unknown"]):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(wrap_main(main, "vault_sanacion"))
