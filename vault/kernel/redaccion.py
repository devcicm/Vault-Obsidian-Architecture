"""vault.kernel.redaccion — contrato ejecutable de formas documentales, evidencia y citas APA.

Hoja pura del núcleo (solo stdlib). Define en un único sitio (AP-57):
- Las 14 formas documentales (`FORMAS_DE_DOCUMENTO`): las 7 originales
  (`resumen`, `sintesis`, `informe`, `reporte`, `decision`, `auditoria`,
  `referencia`) mas las 7 de entrega y argumentacion (`sintesis_ejecutiva`,
  `minuta`, `acta`, `ensayo`, `articulo`, `memoria`, `esquema`).
- Los 5 niveles epistémicos (`NIVELES_EPISTEMICOS`): `observado`, `inferencia`,
  `propuesta`, `decision`, `desconocido`.
- `evaluar_forma(texto, forma)`: evaluación determinista no destructiva de secciones
  recomendadas, marcadores epistémicos y presencia de evidencia (sin mutar ni inventar).
- `formatear_cita_apa(...)` y `auditar_cita_bibliografica(fm)`: citas APA 7ª edición
  que jamás fabrican autor ni fecha ausentes (AP-45: usa `s.f.` y mueve el título).
"""

from __future__ import annotations

import re
import unicodedata
from typing import Any, Dict, List, Optional, Tuple

#: Formas documentales canónicas reconocidas en `document_shape:` y `--shape`.
FORMAS_DE_DOCUMENTO: Tuple[str, ...] = (
    "resumen",
    "sintesis",
    "sintesis_ejecutiva",
    "informe",
    "reporte",
    "decision",
    "auditoria",
    "referencia",
    "minuta",
    "acta",
    "ensayo",
    "articulo",
    "memoria",
    "esquema",
)

#: Niveles epistémicos para separar hechos medidos de hipótesis y decisiones.
NIVELES_EPISTEMICOS: Tuple[str, ...] = (
    "observado",
    "inferencia",
    "propuesta",
    "decision",
    "desconocido",
)

#: Secciones recomendadas y requisitos orientativos (reglas condicionales, no bloqueo rígido).
ESPECIFICACIONES_FORMA: Dict[str, Dict[str, Any]] = {
    "resumen": {
        "proposito": "Condensar una fuente o evento en idea principal y puntos clave.",
        "secciones_recomendadas": ("Idea principal", "Puntos clave"),
        "requiere_evidencia": False,
        "presupuesto": {"min_lineas": 8, "nominal_lineas": 20, "max_lineas": 60,
                        "min_palabras": 50, "nominal_palabras": 150, "max_palabras": 500},
    },
    "sintesis_ejecutiva": {
        "proposito": "Una pagina con el veredicto y lo accionable para decidir rapido.",
        "secciones_recomendadas": ("Veredicto", "Hallazgos clave", "Riesgos"),
        "requiere_evidencia": True,
        "presupuesto": {"min_lineas": 10, "nominal_lineas": 25, "max_lineas": 80,
                        "min_palabras": 70, "nominal_palabras": 200, "max_palabras": 700},
    },
    "sintesis": {
        "proposito": "Integrar multiples fuentes destacando convergencias y tensiones.",
        "secciones_recomendadas": ("Tema transversal", "Convergencias", "Tensiones", "Fuentes"),
        "requiere_evidencia": True,
        "presupuesto": {"min_lineas": 12, "nominal_lineas": 40, "max_lineas": 150,
                        "min_palabras": 90, "nominal_palabras": 350, "max_palabras": 1200},
    },
    "informe": {
        "proposito": "Comunicar hallazgos estructurados con evidencia y conclusiones accionables.",
        "secciones_recomendadas": ("Resumen ejecutivo", "Hallazgos", "Evidencia", "Conclusiones"),
        "requiere_evidencia": True,
        "presupuesto": {"min_lineas": 15, "nominal_lineas": 50, "max_lineas": 200,
                        "min_palabras": 120, "nominal_palabras": 500, "max_palabras": 1800},
    },
    "reporte": {
        "proposito": "Presentar datos medidos, metricas, fuente/corte y observaciones.",
        "secciones_recomendadas": ("Resumen de datos", "Metricas", "Fuente y corte", "Observaciones"),
        "requiere_evidencia": True,
        "presupuesto": {"min_lineas": 12, "nominal_lineas": 35, "max_lineas": 150,
                        "min_palabras": 80, "nominal_palabras": 450, "max_palabras": 1500},
    },
    "decision": {
        "proposito": "Fijar contexto, decision y consecuencias verificables (ADR).",
        "secciones_recomendadas": ("Contexto", "Decision", "Consecuencias"),
        "requiere_evidencia": False,
        "presupuesto": {"min_lineas": 10, "nominal_lineas": 25, "max_lineas": 80,
                        "min_palabras": 60, "nominal_palabras": 180, "max_palabras": 1200},
    },
    "auditoria": {
        "proposito": "Evaluar cumplimiento contra criterio verificable con alcance, hallazgos y riesgos.",
        "secciones_recomendadas": ("Alcance", "Hallazgos", "Evidencia", "Riesgos y remediacion"),
        "requiere_evidencia": True,
        "presupuesto": {"min_lineas": 20, "nominal_lineas": 50, "max_lineas": 250,
                        "min_palabras": 150, "nominal_palabras": 750, "max_palabras": 2400},
    },
    "referencia": {
        "proposito": "Documentar contrato, parametros o interfaz consultable sin prosa narrativa.",
        "secciones_recomendadas": ("Proposito", "Contrato", "Ejemplos"),
        "requiere_evidencia": False,
        "presupuesto": {"min_lineas": 8, "nominal_lineas": 30, "max_lineas": 150,
                        "min_palabras": 50, "nominal_palabras": 300, "max_palabras": 1200},
    },
    "minuta": {
        "proposito": "Registro breve de lo tratado y acordado en una reunion.",
        "secciones_recomendadas": ("Asistentes", "Temas tratados", "Acuerdos", "Tareas"),
        "requiere_evidencia": False,
        "presupuesto": {"min_lineas": 8, "nominal_lineas": 20, "max_lineas": 60,
                        "min_palabras": 50, "nominal_palabras": 150, "max_palabras": 500},
    },
    "acta": {
        "proposito": "Acta formal de reunion con convocatoria, orden del dia y compromisos firmados.",
        "secciones_recomendadas": ("Convocatoria", "Asistentes", "Orden del dia", "Acuerdos y compromisos"),
        "requiere_evidencia": False,
        "presupuesto": {"min_lineas": 10, "nominal_lineas": 25, "max_lineas": 90,
                        "min_palabras": 70, "nominal_palabras": 200, "max_palabras": 700},
    },
    "ensayo": {
        "proposito": "Argumentar una tesis con desarrollo, contraargumento y conclusion.",
        "secciones_recomendadas": ("Tesis", "Argumento", "Contraargumento", "Conclusion"),
        "requiere_evidencia": True,
        "presupuesto": {"min_lineas": 25, "nominal_lineas": 60, "max_lineas": 220,
                        "min_palabras": 200, "nominal_palabras": 500, "max_palabras": 1800},
    },
    "articulo": {
        "proposito": "Texto publicado con planteamiento, desarrollo con evidencia y cierre.",
        "secciones_recomendadas": ("Planteamiento", "Desarrollo", "Evidencia", "Cierre"),
        "requiere_evidencia": True,
        "presupuesto": {"min_lineas": 25, "nominal_lineas": 70, "max_lineas": 260,
                        "min_palabras": 200, "nominal_palabras": 600, "max_palabras": 2200},
    },
    "memoria": {
        "proposito": "Recopilar actividades y resultados de un periodo largo.",
        "secciones_recomendadas": ("Periodo", "Actividades", "Resultados", "Pendientes"),
        "requiere_evidencia": True,
        "presupuesto": {"min_lineas": 30, "nominal_lineas": 100, "max_lineas": 350,
                        "min_palabras": 250, "nominal_palabras": 900, "max_palabras": 3000},
    },
    "esquema": {
        "proposito": "Organizar informacion en jerarquia visible (cuadro, mapa, vi?etas).",
        "secciones_recomendadas": ("Jerarquia", "Detalle por rama"),
        "requiere_evidencia": False,
        "presupuesto": {"min_lineas": 6, "nominal_lineas": 15, "max_lineas": 60,
                        "min_palabras": 30, "nominal_palabras": 100, "max_palabras": 500},
    },
}

#: Las 12 operaciones del ciclo de redacción, agrupadas por etapa. Datos, no
#: lógica: cada una dice qué produce y a qué formas alimenta. Las consume la
#: skill `vault-redaccion` para guiar el escritor; `evaluar_forma` no las usa
#: (mide el resultado, no el proceso).
OPERACIONES_DE_REDACCION: Tuple[Dict[str, Any], ...] = (
    # --- Etapa 1: comprensión y extracción ---
    {"operacion": "sintetizar", "etapa": "comprension",
     "proposito": "Unir ideas principales de varias fuentes en un concepto nuevo y breve.",
     "produce": "Idea principal + Puntos clave",
     "formas": ("resumen", "sintesis", "sintesis_ejecutiva"),
     "criterio_salida": "El concepto nuevo es reconocible sin leer las fuentes."},
    {"operacion": "analizar", "etapa": "comprension",
     "proposito": "Desglosar un texto en partes para entender estructura, argumentos o datos clave.",
     "produce": "Secciones de análisis dentro de la forma elegida",
     "formas": ("informe", "auditoria", "ensayo"),
     "criterio_salida": "Cada parte citada con su ubicación en el texto original."},
    {"operacion": "extraer", "etapa": "comprension",
     "proposito": "Sacar datos puntuales, cifras o citas textuales sin modificar el contenido.",
     "produce": "Cifras, citas y datos en tabla o lista",
     "formas": ("reporte", "referencia"),
     "criterio_salida": "Cada dato lleva fuente (archivo:línea, comando, URL)."},
    {"operacion": "esquematizar", "etapa": "comprension",
     "proposito": "Organizar la información de forma jerárquica (cuadro, mapa, viñetas).",
     "produce": "Jerarquía + Detalle por rama",
     "formas": ("esquema",),
     "criterio_salida": "La jerarquía se lee de arriba abajo sin ambigüedad."},
    # --- Etapa 2: transformación y redacción ---
    {"operacion": "parafrasear", "etapa": "redaccion",
     "proposito": "Explicar las ideas del original con palabras propias, sin cambiar el significado.",
     "produce": "Cuerpo de la forma elegida",
     "formas": ("resumen", "informe", "ensayo"),
     "criterio_salida": "El significado sobrevive la reescritura (contrastable con el original)."},
    {"operacion": "condensar", "etapa": "redaccion",
     "proposito": "Reducir un texto extenso a lo estrictamente esencial.",
     "produce": "Idea principal + Puntos clave",
     "formas": ("resumen", "sintesis_ejecutiva"),
     "criterio_salida": "Nada esencial se perdió: cada punto clave responde a una idea del original."},
    {"operacion": "desarrollar", "etapa": "redaccion",
     "proposito": "Tomar una idea corta y explicarla con detalles, ejemplos y contexto.",
     "produce": "Secciones de desarrollo y evidencia",
     "formas": ("informe", "ensayo", "articulo"),
     "criterio_salida": "La idea original es reconocible dentro del desarrollo expandido."},
    {"operacion": "documentar", "etapa": "redaccion",
     "proposito": "Registrar información, hechos o procesos de manera formal y ordenada.",
     "produce": "Contrato + Ejemplos",
     "formas": ("referencia", "reporte"),
     "criterio_salida": "Alguien que no estuvo presente puede seguir el proceso."},
    # --- Etapa 3: pulido y entrega ---
    {"operacion": "estructurar", "etapa": "pulido",
     "proposito": "Darle orden lógico al documento (introducción, desarrollo, conclusiones).",
     "produce": "Secciones recomendadas de la forma, en orden",
     "formas": FORMAS_DE_DOCUMENTO,
     "criterio_salida": "Las secciones recomendadas de la forma están presentes y en orden."},
    {"operacion": "revisar", "etapa": "pulido",
     "proposito": "Verificar ortografía, gramática, coherencia y estilo antes de entregar.",
     "produce": "Texto corregido sin cambios de significado",
     "formas": FORMAS_DE_DOCUMENTO,
     "criterio_salida": "Cero hallazgos de `vault_validate` y `shape_review` sin recomendaciones."},
    {"operacion": "editar", "etapa": "pulido",
     "proposito": "Modificar, recortar o reorganizar partes del texto para mejorar claridad e impacto.",
     "produce": "Texto reorganizado dentro del presupuesto",
     "formas": FORMAS_DE_DOCUMENTO,
     "criterio_salida": "El presupuesto de la forma se respeta sin perder las secciones recomendadas."},
    {"operacion": "dictaminar", "etapa": "pulido",
     "proposito": "Emitir una valoración, diagnóstico o cierre basado en los datos del documento.",
     "produce": "Veredicto + Conclusiones / Riesgos",
     "formas": ("informe", "auditoria", "decision", "sintesis_ejecutiva"),
     "criterio_salida": "El veredicto es trazable a la evidencia citada en el propio documento."},
)

_RE_ENCABEZADO = re.compile(r"^#{1,6}\s+(.+?)\s*$", re.MULTILINE)
_RE_ANIO = re.compile(r"\b(\d{4})\b")
_RE_FECHA_ISO = re.compile(r"\b(\d{4}-\d{2}-\d{2})\b")
_RE_WIKILINK = re.compile(r"\[\[[^\[\]\n]+\]\]")
_RE_URL = re.compile(r"https?://\S+")
_RE_TABLA_MD = re.compile(r"^\|.+\|\s*$", re.MULTILINE)
_RE_CODIGO_INLINE = re.compile(r"`[^`\n]+`")
_RE_MARCADORES = {
    "observado": re.compile(r"\bobservad[oa]s?\b", re.IGNORECASE),
    "inferencia": re.compile(r"\binferenci[ae]s?\b|\binferid[oa]s?\b", re.IGNORECASE),
    "propuesta": re.compile(r"\bpropuest[oa]s?\b", re.IGNORECASE),
    "decision": re.compile(r"\bdecisi[oó]n(?:es)?\b|\bdecidid[oa]s?\b", re.IGNORECASE),
    "desconocido": re.compile(r"\bdesconocid[oa]s?\b|\bsin\s+verificar\b", re.IGNORECASE),
}


def _normalizar(texto: str) -> str:
    sin_acentos = "".join(
        c for c in unicodedata.normalize("NFD", str(texto or ""))
        if unicodedata.category(c) != "Mn"
    )
    return " ".join(sin_acentos.lower().split())


def _estado_presupuesto(n: int, minimo: int, maximo: int) -> str:
    """`bajo` | `en_rango` | `alto` contra el presupuesto de la forma."""
    if n < minimo:
        return "bajo"
    if n > maximo:
        return "alto"
    return "en_rango"


def evaluar_forma(
    texto: str, forma: str, metricas: 'Optional[Dict[str, int]]' = None
) -> Dict[str, Any]:
    """Evalúa un texto Markdown contra una forma documental sin mutar nada.

    PAT-12: la forma lleva un presupuesto de líneas/palabras calibrado con
    percentiles del corpus de notas reales; el veredicto es informativo
    (`presupuesto.estado`), quien escribe decide.

    Devuelve secciones presentes/faltantes, marcadores epist?micos
    detectados, evidencia observada, presupuesto de l?neas/palabras y
    recomendaciones accionables. `metricas` es opcional: quien llama con
    los contadores del due?o (`vault_lib.lineas_reales/palabras_reales`,
    como `vault_write`) evita el contador interno aproximado de esta hoja.
    """
    forma_norm = _normalizar(forma)
    if forma_norm not in ESPECIFICACIONES_FORMA:
        raise ValueError(
            f"Forma documental invalida: {forma!r}. Validas: {list(FORMAS_DE_DOCUMENTO)}"
        )

    spec = ESPECIFICACIONES_FORMA[forma_norm]
    presupuesto = spec["presupuesto"]
    metricas = metricas or {}
    lineas = int(metricas.get("lineas") or sum(
        1 for l in (texto or "").splitlines() if l.strip()))
    palabras = int(metricas.get("palabras") or len((texto or "").split()))
    estado_lineas = _estado_presupuesto(
        lineas, presupuesto["min_lineas"], presupuesto["max_lineas"])
    estado_palabras = _estado_presupuesto(
        palabras, presupuesto["min_palabras"], presupuesto["max_palabras"])
    encabezados = [_normalizar(m.group(1)) for m in _RE_ENCABEZADO.finditer(texto or "")]

    presentes: List[str] = []
    faltantes: List[str] = []
    for sec in spec["secciones_recomendadas"]:
        sec_norm = _normalizar(sec)
        if any(sec_norm in h for h in encabezados):
            presentes.append(sec)
        else:
            faltantes.append(sec)

    marcadores = [
        nivel for nivel, patron in _RE_MARCADORES.items()
        if patron.search(texto or "")
    ]

    tiene_evidencia = bool(
        _RE_WIKILINK.search(texto or "")
        or _RE_URL.search(texto or "")
        or _RE_TABLA_MD.search(texto or "")
        or _RE_CODIGO_INLINE.search(texto or "")
    )

    recomendaciones: List[str] = []
    if faltantes:
        recomendaciones.append(
            f"Considera incluir secciones recomendadas para `{forma_norm}`: {', '.join(faltantes)}."
        )
    if spec["requiere_evidencia"] and not tiene_evidencia:
        recomendaciones.append(
            "Anade enlaces [[nota]], URL, tabla de datos o referencias de codigo que sostengan las afirmaciones."
        )
    if spec["requiere_evidencia"] and not marcadores:
        recomendaciones.append(
            "Distingue hechos de hipotesis usando marcadores como Observado, Inferencia o Propuesta."
        )
    if estado_lineas == "bajo" or estado_palabras == "bajo":
        # PAT-12: el veredicto del presupuesto es informativo - una
        # recomendacion, nunca un error; quien escribe decide.
        recomendaciones.append(
            f"Por debajo del presupuesto de `{forma_norm}`: {lineas} lineas / "
            f"{palabras} palabras vs minimo {presupuesto['min_lineas']}/"
            f"{presupuesto['min_palabras']}."
        )
    elif estado_lineas == "alto" or estado_palabras == "alto":
        recomendaciones.append(
            f"Por encima del presupuesto de `{forma_norm}`: {lineas} lineas / "
            f"{palabras} palabras vs maximo {presupuesto['max_lineas']}/"
            f"{presupuesto['max_palabras']}. Considera dividir la nota (AP-23)."
        )

    return {
        "forma": forma_norm,
        "valida": (not faltantes) and (tiene_evidencia or not spec["requiere_evidencia"]),
        "secciones_presentes": presentes,
        "secciones_faltantes": faltantes,
        "marcadores_epistemicos": marcadores,
        "tiene_evidencia": tiene_evidencia,
        "presupuesto": {
            "lineas": lineas,
            "palabras": palabras,
            "min_lineas": presupuesto["min_lineas"],
            "nominal_lineas": presupuesto["nominal_lineas"],
            "max_lineas": presupuesto["max_lineas"],
            "min_palabras": presupuesto["min_palabras"],
            "nominal_palabras": presupuesto["nominal_palabras"],
            "max_palabras": presupuesto["max_palabras"],
            "estado_lineas": estado_lineas,
            "estado_palabras": estado_palabras,
            "estado": ("bajo" if "bajo" in (estado_lineas, estado_palabras)
                       else "alto" if "alto" in (estado_lineas, estado_palabras)
                       else "en_rango"),
        },
        "recomendaciones": recomendaciones,
    }


def formatear_cita_apa(
    title: str,
    url: str = "",
    author: Optional[str] = None,
    published_date: Optional[str] = None,
    accessed_at: Optional[str] = None,
    source_type: str = "web",
) -> str:
    """Construye una referencia estilo APA 7ª ed. sin fabricar metadatos ausentes (AP-45).

    - Si falta `published_date` o no contiene año de 4 dígitos, usa `s.f.` (sin fecha).
    - Si falta `author`, coloca el título en posición de autor (regla APA 7).
    """
    titulo = " ".join(str(title or "").split()).rstrip(".")
    autor = " ".join(str(author or "").split()).rstrip(".")

    anio = "s.f."
    if published_date:
        m = _RE_ANIO.search(str(published_date))
        if m:
            anio = m.group(1)

    if autor:
        base = f"{autor}. ({anio}). {titulo}."
    else:
        base = f"{titulo}. ({anio})."

    url_limpia = str(url or "").strip()
    fecha_acceso = ""
    if accessed_at:
        ma = _RE_FECHA_ISO.search(str(accessed_at))
        if ma:
            fecha_acceso = ma.group(1)

    if url_limpia and fecha_acceso:
        return f"{base} Consultado el {fecha_acceso} de {url_limpia}"
    if url_limpia:
        return f"{base} {url_limpia}"
    return base


def auditar_cita_bibliografica(fm: Dict[str, Any]) -> Dict[str, Any]:
    """Inspecciona completitud de metadatos bibliográficos en frontmatter (solo lectura)."""
    author = str(fm.get("author") or "").strip()
    published = str(fm.get("published_date") or "").strip()
    url = str(fm.get("url") or "").strip()
    citation = str(fm.get("citation_apa") or "").strip()

    faltantes: List[str] = []
    if not author:
        faltantes.append("author")
    if not published:
        faltantes.append("published_date")
    if not url:
        faltantes.append("url")
    if not citation:
        faltantes.append("citation_apa")

    return {
        "complete": not faltantes,
        "has_author": bool(author),
        "has_published_date": bool(published),
        "has_url": bool(url),
        "has_citation_apa": bool(citation),
        "missing_fields": faltantes,
    }


__all__ = [
    "FORMAS_DE_DOCUMENTO",
    "NIVELES_EPISTEMICOS",
    "ESPECIFICACIONES_FORMA",
    "OPERACIONES_DE_REDACCION",
    "evaluar_forma",
    "formatear_cita_apa",
    "auditar_cita_bibliografica",
]
