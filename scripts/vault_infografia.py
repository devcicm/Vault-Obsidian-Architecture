#!/usr/bin/env python3
"""
vault_infografia.py — Infografía HTML autónoma del estado de un vault.

Lee lo que el vault ya publica y lo dibuja en una sola página, sin red, sin
JavaScript y sin dependencias: se abre con doble clic y sobrevive a que este
toolkit desaparezca, igual que las notas.

Consume (solo lectura; una fuente ausente se nombra, no se inventa):
  - las notas de las secciones canónicas (frontmatter)
  - 99_Index/graph.json            → vault_graph
  - 00_System/quality-index.json   → vault_quality_check
  - 00_System/.flags.jsonl         → vault_ronda --flag

Genera:
  - 02_Observability/infografia.html            (todo el vault)
  - 02_Observability/infografia-<proyecto>.html (con --project)

Los títulos de notas por encima de `--max-sensitivity` (default `internal`)
no salen en la página: cuentan en los agregados, pero no se nombran (CIA).

Usage:
    python vault_infografia.py
    python vault_infografia.py --project mi-api
    python vault_infografia.py --json          # solo los datos, sin escribir
"""

import argparse
import html
import json
import re
import sys
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

from vault_errors import presupuesto_de_vault, proyecto_registrado, wrap_main
from vault_io import atomic_write_text, get_vault_root, write_report
from vault_lib import read_frontmatter, utcnow

sys.path.insert(0, str(Path(__file__).resolve().parent))

from vault.gobernanza.repositorio import RepositorioGobernanza
from vault.kernel import construir
from vault.kernel.banderas import listar_banderas
from vault.kernel.enumeracion import notas_en_disco
from vault.kernel.registry import SECTIONS
from vault.kernel.safety import SENSITIVITY_ORDER, excede_sensibilidad
from vault.kernel.version import CURRENT_VERSION

#: Estados con los que un bug deja de contar como abierto.
_BUG_CERRADO = frozenset({"closed", "resolved", "fixed", "verified", "archived", "obsolete", "deprecated"})
#: Cuántas filas enseña cada ranking: una infografía que lo lista todo es un índice.
_TOP = 10
_MESES = 12
_SELLO = re.compile(r'<time data-generado="[^"]*">[^<]*</time>')


def _raiz() -> Path:
    return Path(get_vault_root())


def _cargar_json(path: Path) -> Optional[Dict[str, Any]]:
    try:
        datos = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return datos if isinstance(datos, dict) else None


def _texto(valor: Any) -> str:
    return str(valor).strip() if valor not in (None, "") else ""


def _lista(valor: Any) -> List[str]:
    if isinstance(valor, (list, tuple)):
        return [_texto(v) for v in valor if _texto(v)]
    return [_texto(valor)] if _texto(valor) else []


def _fecha(valor: Any) -> Optional[datetime]:
    texto = _texto(valor)
    if not texto:
        return None
    try:
        instante = datetime.fromisoformat(texto.replace("Z", "+00:00"))
    except ValueError:
        return None
    return instante if instante.tzinfo else instante.replace(tzinfo=timezone.utc)


# ── Recogida de datos ────────────────────────────────────────────────────────


def _leer_notas(raiz: Path, proyecto: Optional[str]) -> List[Dict[str, Any]]:
    carpetas = [s["folder"] for s in SECTIONS]
    notas = []
    for ruta in sorted(notas_en_disco(raiz, carpetas, incluir_indices=False)):
        try:
            fm = read_frontmatter(ruta) or {}
        except (OSError, ValueError):
            fm = {}
        rel = ruta.relative_to(raiz).as_posix()
        if proyecto and _texto(fm.get("project")) != proyecto:
            continue
        notas.append({
            "path": rel,
            "section": rel.split("/", 1)[0],
            "title": _texto(fm.get("title")) or ruta.stem,
            "type": _texto(fm.get("type")) or "(sin type)",
            "status": _texto(fm.get("status")) or "(sin status)",
            "tags": _lista(fm.get("tags")),
            "project": _texto(fm.get("project")),
            "sensitivity": _texto(fm.get("cia_sensitivity")),
            "updated": _fecha(fm.get("updatedAt")),
        })
    return notas


def _actividad(notas: Iterable[Dict[str, Any]], ahora: datetime) -> List[Tuple[str, int]]:
    """Notas tocadas por mes en los últimos `_MESES` meses, del más antiguo al actual."""
    meses = []
    anio, mes = ahora.year, ahora.month
    for _ in range(_MESES):
        meses.append(f"{anio:04d}-{mes:02d}")
        anio, mes = (anio, mes - 1) if mes > 1 else (anio - 1, 12)
    meses.reverse()
    cuenta = Counter(n["updated"].strftime("%Y-%m") for n in notas if n["updated"])
    return [(m, cuenta.get(m, 0)) for m in meses]


def _grafo(raiz: Path, notas: List[Dict[str, Any]], max_sens: str) -> Optional[Dict[str, Any]]:
    datos = _cargar_json(raiz / "99_Index" / "graph.json")
    if datos is None:
        return None
    stats = datos.get("stats") or {}
    por_ruta = {n["path"]: n for n in notas}
    entrantes: Counter = Counter()
    for arista in datos.get("edges") or []:
        destino = arista.get("to") if isinstance(arista, dict) else None
        if destino in por_ruta and arista.get("type") != "deleted-node":
            entrantes[destino] += 1
    hubs = []
    for ruta, grado in entrantes.most_common(_TOP):
        nota = por_ruta[ruta]
        reservada = excede_sensibilidad(nota["sensitivity"] or None, max_sens)
        hubs.append({"title": None if reservada else nota["title"], "links": grado})
    return {
        "nodes": stats.get("totalNodes", len(datos.get("nodes") or {})),
        "edges": stats.get("totalEdges", len(datos.get("edges") or [])),
        "orphans": stats.get("orphanNotes", len(datos.get("orphans") or [])),
        "broken": stats.get("brokenLinks", len(datos.get("brokenLinks") or [])),
        "hubs": hubs,
    }


def _calidad(raiz: Path) -> Optional[Dict[str, Any]]:
    # El índice lo publica Gobernanza (`vault_quality_check`): su ruta es suya.
    datos = _cargar_json(RepositorioGobernanza(construir(raiz)).indice_calidad)
    if datos is None or datos.get("overall_dq_score") is None:
        return None
    return {
        "score": datos.get("overall_dq_score"),
        "below_07": datos.get("notes_below_07"),
        "total": datos.get("total_notes"),
        "generated_at": datos.get("generated_at"),
    }


def _banderas(raiz: Path) -> Optional[Dict[str, Any]]:
    if not (raiz / "00_System" / ".flags.jsonl").is_file():
        return None
    resultado = listar_banderas(raiz)
    if not resultado.get("ok"):
        return None
    return {"total": resultado.get("total", 0), "by_status": resultado.get("by_status") or {}}


def recoger(raiz: Path, proyecto: Optional[str], max_sens: str) -> Dict[str, Any]:
    ahora = datetime.now(timezone.utc)
    notas = _leer_notas(raiz, proyecto)
    nombres = {s["folder"]: s["name"] for s in SECTIONS}
    por_seccion = Counter(n["section"] for n in notas)
    # CIA: tags, proyecto y tipo revelan tanto como el título; solo se agregan
    # las notas dentro del tope. Las demás cuentan, pero sin vocabulario.
    visibles = [n for n in notas if not excede_sensibilidad(n["sensitivity"] or None, max_sens)]
    bugs = [n for n in notas if n["section"] == "18_Bugs"]
    recientes = sum(1 for n in notas if n["updated"] and n["updated"] >= ahora - timedelta(days=30))
    ausentes = []
    grafo = _grafo(raiz, notas, max_sens)
    if grafo is None:
        ausentes.append({"source": "99_Index/graph.json", "command": "vault_graph"})
    calidad = _calidad(raiz)
    if calidad is None:
        ausentes.append({"source": "00_System/quality-index.json", "command": "vault_quality_check"})
    return {
        "vault": raiz.name,
        "project": proyecto,
        "max_sensitivity": max_sens,
        "notes": len(notas),
        "updated_last_30d": recientes,
        "sections": [
            {"folder": s["folder"], "name": nombres[s["folder"]], "notes": por_seccion[s["folder"]]}
            for s in SECTIONS if por_seccion[s["folder"]]
        ],
        "types": Counter(n["type"] for n in visibles).most_common(_TOP),
        "statuses": Counter(n["status"] for n in visibles).most_common(_TOP),
        "tags": Counter(t for n in visibles for t in n["tags"]).most_common(_TOP * 2),
        "projects": Counter(n["project"] for n in visibles if n["project"]).most_common(_TOP),
        "reserved": len(notas) - len(visibles),
        "sensitivity": Counter(n["sensitivity"] or "internal" for n in notas).most_common(),
        "open_bugs": sum(1 for n in bugs if n["status"].lower() not in _BUG_CERRADO),
        "bugs": len(bugs),
        "activity": _actividad(notas, ahora),
        "graph": grafo,
        "quality": calidad,
        "flags": _banderas(raiz),
        "sources_missing": ausentes,
    }


# ── Dibujo ───────────────────────────────────────────────────────────────────

_CSS = """
:root{--bg:#f7f7f5;--card:#ffffff;--ink:#1d1d1b;--muted:#6b6b66;--line:#e4e3de;
--accent:#3d6fb6;--ok:#2f8f5b;--warn:#c27c0e;--bad:#c0392b;--bar:#d7e3f4}
@media (prefers-color-scheme:dark){:root{--bg:#161615;--card:#1f1f1d;--ink:#ecebe6;
--muted:#a3a29b;--line:#33322f;--accent:#7aa5e6;--ok:#5cc08a;--warn:#e0a640;--bad:#e5735f;--bar:#2b3a52}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.45 system-ui,-apple-system,"Segoe UI",sans-serif}
main{max-width:1080px;margin:0 auto;padding:28px 16px 48px}
h1{font-size:1.7rem;margin:0 0 4px}
h2{font-size:.85rem;text-transform:uppercase;letter-spacing:.06em;color:var(--muted);margin:0 0 12px}
.sub{color:var(--muted);margin:0 0 24px}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px;margin-bottom:16px}
.kpi,.card{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:16px}
.kpi b{display:block;font-size:1.9rem;line-height:1.1;font-variant-numeric:tabular-nums}
.kpi span{color:var(--muted);font-size:.85rem}
.ok b{color:var(--ok)}.warn b{color:var(--warn)}.bad b{color:var(--bad)}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:12px}
.fila{display:grid;grid-template-columns:minmax(0,1fr) 3.2em;gap:8px;align-items:center;margin:5px 0}
.barra{position:relative;height:22px;border-radius:5px;overflow:hidden}
.barra i{position:absolute;inset:0 auto 0 0;background:var(--bar);border-radius:5px}
.barra em{position:relative;padding:0 8px;font-style:normal;line-height:22px;white-space:nowrap;
overflow:hidden;text-overflow:ellipsis;display:block;font-size:.9rem}
.n{text-align:right;font-variant-numeric:tabular-nums;color:var(--muted)}
.chips{display:flex;flex-wrap:wrap;gap:6px}
.chip{border:1px solid var(--line);border-radius:999px;padding:2px 10px;font-size:.85rem}
.chip small{color:var(--muted);margin-left:4px}
svg text{fill:var(--muted);font-size:10px}
svg rect{fill:var(--accent)}
.vacio{color:var(--muted);font-style:italic}
ul.aus{margin:0;padding-left:18px;color:var(--muted)}
code{font-size:.85em}
footer{color:var(--muted);font-size:.8rem;margin-top:24px}
"""


def _e(valor: Any) -> str:
    return html.escape(str(valor), quote=True)


def _barras(filas: List[Tuple[str, int]]) -> str:
    if not filas:
        return '<p class="vacio">Sin datos.</p>'
    tope = max(n for _, n in filas) or 1
    partes = []
    for etiqueta, n in filas:
        ancho = max(2, round(100 * n / tope))
        partes.append(
            f'<div class="fila"><div class="barra"><i style="width:{ancho}%"></i>'
            f'<em title="{_e(etiqueta)}">{_e(etiqueta)}</em></div><span class="n">{n}</span></div>'
        )
    return "".join(partes)


def _actividad_svg(meses: List[Tuple[str, int]]) -> str:
    ancho, alto, base = 600, 120, 100
    paso = ancho / len(meses)
    tope = max(n for _, n in meses) or 1
    columnas = []
    for i, (mes, n) in enumerate(meses):
        h = round((base - 10) * n / tope)
        x = round(i * paso + 4, 1)
        columnas.append(
            f'<rect x="{x}" y="{base - h}" width="{round(paso - 8, 1)}" height="{h}" rx="2">'
            f"<title>{_e(mes)}: {n}</title></rect>"
            f'<text x="{round(x + (paso - 8) / 2, 1)}" y="{alto - 4}" text-anchor="middle">{_e(mes[2:])}</text>'
        )
    return (f'<svg viewBox="0 0 {ancho} {alto}" width="100%" role="img" '
            f'aria-label="Notas actualizadas por mes">{"".join(columnas)}</svg>')


def _kpi(valor: Any, etiqueta: str, tono: str = "") -> str:
    return f'<div class="kpi {tono}"><b>{_e(valor)}</b><span>{_e(etiqueta)}</span></div>'


def _tono_calidad(score: float) -> str:
    return "ok" if score >= 0.8 else "warn" if score >= 0.6 else "bad"


def dibujar(datos: Dict[str, Any], generado: str) -> str:
    titulo = f"Infografía de {datos['project'] or datos['vault']}"
    calidad, grafo, banderas = datos["quality"], datos["graph"], datos["flags"]
    kpis = [_kpi(datos["notes"], "notas"), _kpi(datos["updated_last_30d"], "tocadas en 30 días")]
    if calidad:
        score = float(calidad["score"])
        kpis.append(_kpi(f"{round(score * 100)}%", "calidad de datos", _tono_calidad(score)))
    if grafo:
        kpis.append(_kpi(grafo["broken"], "enlaces rotos", "bad" if grafo["broken"] else "ok"))
        kpis.append(_kpi(grafo["orphans"], "notas huérfanas", "warn" if grafo["orphans"] else "ok"))
    kpis.append(_kpi(datos["open_bugs"], f"bugs abiertos de {datos['bugs']}",
                     "warn" if datos["open_bugs"] else "ok"))
    if banderas:
        abiertas = banderas["by_status"].get("open", 0)
        kpis.append(_kpi(abiertas, "banderas abiertas", "warn" if abiertas else "ok"))

    tarjetas = [
        ("Notas por sección", _barras([(s["name"], s["notes"]) for s in datos["sections"]])),
        ("Tipos", _barras(datos["types"])),
        ("Estados", _barras(datos["statuses"])),
    ]
    if datos["projects"] and not datos["project"]:
        tarjetas.append(("Proyectos", _barras(datos["projects"])))
    if grafo:
        hubs = [(h["title"] or "(nota reservada)", h["links"]) for h in grafo["hubs"]]
        cabecera = (f'<p class="sub">{_e(grafo["nodes"])} nodos · {_e(grafo["edges"])} enlaces. '
                    "Las notas más enlazadas:</p>")
        tarjetas.append(("Grafo", cabecera + _barras(hubs)))
    tarjetas.append(("Sensibilidad (CIA)", _barras(datos["sensitivity"])))
    chips = "".join(f'<span class="chip">{_e(t)}<small>{n}</small></span>' for t, n in datos["tags"])
    tarjetas.append(("Etiquetas más usadas", f'<div class="chips">{chips}</div>' if chips
                     else '<p class="vacio">Sin etiquetas.</p>'))

    cuerpo_tarjetas = "".join(f'<section class="card"><h2>{_e(t)}</h2>{c}</section>' for t, c in tarjetas)
    actividad = f'<section class="card" style="margin-top:12px"><h2>Actividad (notas por mes de última edición)</h2>{_actividad_svg(datos["activity"])}</section>'
    ausentes = ""
    if datos["sources_missing"]:
        filas = "".join(f"<li><code>{_e(a['source'])}</code>: falta; se genera con <code>{_e(a['command'])}</code></li>"
                        for a in datos["sources_missing"])
        ausentes = f'<section class="card" style="margin-top:12px"><h2>Fuentes ausentes</h2><ul class="aus">{filas}</ul></section>'
    return (
        "<!doctype html>\n<html lang=\"es\"><head><meta charset=\"utf-8\">"
        "<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">"
        f"<title>{_e(titulo)}</title><style>{_CSS}</style></head><body><main>"
        f"<h1>{_e(titulo)}</h1>"
        f"<p class=\"sub\">Vault <code>{_e(datos['vault'])}</code> · estándar {_e(CURRENT_VERSION)} · "
        f"generada <time data-generado=\"{_e(generado)}\">{_e(generado[:16].replace('T', ' '))} UTC</time></p>"
        f"<div class=\"kpis\">{''.join(kpis)}</div>"
        f"<div class=\"grid\">{cuerpo_tarjetas}</div>{actividad}{ausentes}"
        "<footer>Generada por <code>vault_infografia</code> a partir de las notas y los índices del vault. "
        f"Los títulos por encima de <code>{_e(datos['max_sensitivity'])}</code> no se muestran.</footer>"
        "</main></body></html>\n"
    )


# ── Tool ─────────────────────────────────────────────────────────────────────


def _destino(raiz: Path, proyecto: Optional[str]) -> Path:
    nombre = f"infografia-{proyecto}.html" if proyecto else "infografia.html"
    return raiz / "02_Observability" / nombre


def _para_json(datos: Dict[str, Any]) -> Dict[str, Any]:
    return {k: v for k, v in datos.items() if k != "activity"} | {
        "activity": [{"month": m, "notes": n} for m, n in datos["activity"]],
    }


def vault_infografia(proyecto: Optional[str] = None, max_sens: str = "internal",
                     solo_datos: bool = False) -> Dict[str, Any]:
    raiz = _raiz()
    datos = recoger(raiz, proyecto, max_sens)
    if solo_datos:
        return {"ok": True, "tool": "vault_infografia", "data": _para_json(datos)}
    destino = _destino(raiz, proyecto)
    contenido = dibujar(datos, utcnow())
    # C3: si solo cambia el sello de generación, no se reescribe.
    try:
        previo = destino.read_text(encoding="utf-8")
    except OSError:
        previo = None
    sin_cambios = previo is not None and _SELLO.sub("", previo) == _SELLO.sub("", contenido)
    if not sin_cambios:
        destino.parent.mkdir(parents=True, exist_ok=True)
        atomic_write_text(destino, contenido)
    return {
        "ok": True,
        "tool": "vault_infografia",
        **write_report(),
        "path": destino.relative_to(raiz).as_posix(),
        "written": not sin_cambios,
        "bytes": len(contenido.encode("utf-8")),
        "notes": datos["notes"],
        "sources_missing": datos["sources_missing"],
        "nextActions": [f"python scripts/{a['command']}.py" for a in datos["sources_missing"]],
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="vault_infografia — infografía HTML autónoma del estado del vault",
        allow_abbrev=False,
    )
    parser.add_argument("--project", type=proyecto_registrado("vault_infografia"), default=None,
                        help="Limita la infografía a las notas de un proyecto")
    parser.add_argument("--max-sensitivity", choices=list(SENSITIVITY_ORDER), default="internal",
                        help="Tope CIA de los títulos que se nombran (default: internal)")
    parser.add_argument("--json", action="store_true", help="Solo devuelve los datos, sin escribir")
    args = parser.parse_args()
    resultado = vault_infografia(args.project, args.max_sensitivity, solo_datos=args.json)
    print(json.dumps(resultado, indent=2, ensure_ascii=False, default=str))
    return 0 if resultado.get("ok") else 1


if __name__ == "__main__":
    sys.exit(wrap_main(main, "vault_infografia", timeout=presupuesto_de_vault()))
