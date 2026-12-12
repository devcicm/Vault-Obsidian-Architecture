#!/usr/bin/env python3
"""
vault_registry.py — Fuente de verdad única para estructura del vault.

Centraliza:
  1. SECTIONS     — secciones canónicas ordenadas (nombre, descripción, tool hint)
  2. SUBFOLDERS   — subcarpetas con descripción y tool owner (previene colisiones)
  3. Helpers      — funciones de acceso para cada consumidor

Principio DRY: ningún otro script declara esta información.
Los consumidores importan desde aquí:
  - vault_section_index.py  → section_description(), subsection_description(), section_tool_hint()
  - vault_master_index.py   → ORDERED_SECTIONS, section_name(), section_description()
  - vault_standard_upgrade.py → standard_folders()
  - vault_spec_validate.py  → folder_owner(), check_folder_ownership()

NO importa de vault_io ni de ningún otro vault_* — importar desde aquí
nunca crea dependencias circulares.
"""

import json
import re
from pathlib import Path
from typing import Dict, Iterable, List, Mapping, Optional, Tuple

# ──────────────────────────────────────────────────────────────────────────────
# Secciones canónicas — orden, nombre y descripción
# ──────────────────────────────────────────────────────────────────────────────
#
# Fuente de verdad para:
#   - vault_master_index.py   (ORDERED_SECTIONS, SECTION_NAMES)
#   - vault_section_index.py  (SECTION_DESCRIPTIONS)
#   - vault_standard_upgrade.py (STANDARD_FOLDERS)
#
# Campos:
#   folder      — nombre de carpeta relativa al vault root
#   name        — nombre corto legible (para tablas e índices)
#   description — descripción de una línea (propósito de la sección)
#   tool_hint   — comando sugerido cuando la sección está vacía (None = sin hint)

SECTIONS: List[Dict[str, Optional[str]]] = [
    {
        "folder": "00_System",
        "name": "Sistema",
        "description": "Identidad, reglas y configuración del agente",
        "tool_hint": None,
    },
    {
        "folder": "01_Projects",
        "name": "Proyectos",
        "description": "Estado, contexto y progreso de proyectos activos",
        "tool_hint": "vault_project_overview --project <slug> --description '...' --runtime 'Node.js 20'",
    },
    {
        "folder": "02_Observability",
        "name": "Observabilidad",
        "description": "Errores, métricas, alertas e incidentes",
        "tool_hint": "vault_log_error --project <slug> --type error --title '<msg>' --description '...'",
    },
    {
        "folder": "03_Decisions",
        "name": "Decisiones",
        "description": "Decisiones de arquitectura y diseño (ADRs)",
        "tool_hint": "vault_write --folder 03_Decisions --title 'ADR-001 <titulo>' --content '...'",
    },
    {
        "folder": "04_Sessions",
        "name": "Sesiones",
        "description": "Diarios de sesión y contexto de trabajo",
        "tool_hint": "vault_write --folder 04_Sessions --title '$(date +%Y-%m-%d)' --content '...'",
    },
    {
        "folder": "05_Patterns",
        "name": "Patrones",
        "description": "Patrones reutilizables de código y arquitectura",
        "tool_hint": "vault_pattern_save --project <slug> --name <patron> --type design --status planificado",
    },
    {
        "folder": "06_Diagrams",
        "name": "Diagramas",
        "description": "Diagramas y representaciones visuales",
        "tool_hint": "vault_diagram_save --project <slug> --title <diagrama> --diagram_type mermaid --category entity --content '...'",
    },
    {
        "folder": "07_Knowledge",
        "name": "Conocimiento",
        "description": "Base de conocimiento técnico y conceptual",
        "tool_hint": "vault_knowledge_save --project <slug> --title <concepto> --category concept --content '...'",
    },
    {
        "folder": "08_Runbooks",
        "name": "Runbooks",
        "description": "Procedimientos operativos paso a paso",
        "tool_hint": "vault_runbook_save --project <slug> --title <runbook> --trigger '...' --category deploy --steps '[{\"step\": \"...\"}]'",
    },
    {
        "folder": "09_Infrastructure",
        "name": "Infraestructura",
        "description": "Infraestructura, entornos y configuraciones",
        "tool_hint": "vault_infra_save --project <slug> --name <servicio> --type server --description '...' --config '{}'",
    },
    {
        "folder": "10_Migrated",
        "name": "Migrados",
        "description": "Documentos migrados de otras fuentes",
        "tool_hint": "vault_migrate_docs --project <slug> --source_path <path>",
    },
    {
        "folder": "11_Code",
        "name": "Código",
        "description": "Módulos de código y relaciones entre ellos",
        "tool_hint": "vault_code_module --project <slug> --file_path <path> --description '...'",
    },
    {
        "folder": "12_Bibliography",
        "name": "Bibliografía",
        "description": "Fuentes externas: artículos, papers, APIs, libros y docs consultados",
        "tool_hint": "vault_bibliography_save --title <ref> --source_type web --url 'https://...' --summary '...'",
    },
    {
        "folder": "13_Flows",
        "name": "Flujos",
        "description": "Flujos de trabajo, pipelines, ciclos de vida y diagramas de flujo",
        "tool_hint": "vault_flow_save --project <slug> --name <flow> --type workflow --description '...' --mermaid 'flowchart LR; A-->B'",
    },
    {
        "folder": "14_Requirements",
        "name": "Requerimientos",
        "description": "Requerimientos funcionales y no funcionales (ISO 29148)",
        "tool_hint": "vault_requirement_save --project <slug> --title 'REQ-001 ...' --description '...' --type functional --priority must-have",
    },
    {
        "folder": "15_Tests",
        "name": "Tests",
        "description": "Casos de prueba y resultados (ISO 29119): unit, integration, e2e, performance",
        "tool_hint": "vault_test_save --project <slug> --title <test> --test_type unit --description '...'",
    },
    {
        "folder": "16_AI_Governance",
        "name": "IA Governance",
        "description": "Decisiones y auditorías de agentes IA (ISO 42001)",
        "tool_hint": "vault_ai_decision --project <slug> --title <decision> --decision_type architectural --description '...' --rationale '...'",
    },
    {
        "folder": "17_Preferences",
        "name": "Preferencias",
        "description": (
            "Preferencias del usuario: cómo quiere trabajar, estilo, herramientas "
            "y restricciones. Contexto estable que el agente debe respetar entre sesiones"
        ),
        "tool_hint": "vault_preferences --set --category workflow --title <preferencia> --statement '...' --strength should",
    },
    # ── Secciones 18–20 (v39) ───────────────────────────────────────────────
    #
    # No salen de un diseño a priori: salen de medir 17 vaults reales. Los
    # agentes ya estaban escribiendo estas tres cosas, y al no existir sección
    # las repartían entre `02_Observability`, `07_Knowledge` y carpetas que se
    # inventaban sobre la marcha (`docs/`, `scripts/`, `certificates/`). Una
    # nota sin sitio no desaparece: aparece en cualquier sitio.
    {
        "folder": "18_Bugs",
        "name": "Bugs",
        "description": (
            "Defectos con ciclo de vida propio: síntoma, causa raíz, corrección y "
            "verificación. Se distingue de 02_Observability/errors en que un error "
            "es un evento observado y un bug es un defecto que se persigue hasta "
            "cerrarlo (ISO/IEC 25010 §fiabilidad)"
        ),
        "tool_hint": "vault_bug_save --project <slug> --title <bug> --symptom '...' --severity high",
    },
    {
        "folder": "19_Audits",
        "name": "Auditorías",
        "description": (
            "Bitácora del vault: resultados de auditoría, censos de vocabulario y "
            "registro append-only de términos introducidos. Es la memoria que "
            "impide que cada sesión reinvente el vocabulario de la anterior "
            "(ISO 9001 §9.2, ISO/IEC 42001 §9)"
        ),
        "tool_hint": "vault_tags --audit",
    },
    {
        "folder": "20_Quarantine",
        "name": "Cuarentena",
        "description": (
            "Notas retenidas sin destino seguro: origen desconocido, contenido "
            "sospechoso de inyección, o reclasificación pendiente de juicio. "
            "Existe porque la alternativa a cuarentena no es limpieza, es borrado "
            "— y aquí nada se borra (política de no-derogación)"
        ),
        "tool_hint": "vault_quarantine --list",
    },
    # ── 21_QA (v40.35) ───────────────────────────────────────────────────────
    #
    # Gestión de calidad: planes de prueba, métricas QA, reportes y estrategia.
    # Convive con 02_Observability/quality (NCRs y acciones correctivas, ISO 9001
    # §10.2) y con 15_Tests (casos de prueba ejecutados, ISO 29119).
    # 21_QA es el nivel de proceso: política, estrategia, métricas agregadas y
    # reporting — lo que un QA manager necesita para saber cómo va el producto.
    # Se puebla con eventos y con la ejecución de la suite de tests (AP-45).
    {
        "folder": "21_QA",
        "name": "QA",
        "description": "Gestión de calidad: planes de prueba, métricas, reportes y estrategia QA (ISO 9001, ISO 29119, ISO 25010)",
        "tool_hint": "vault_qa_save --project <slug> --title <plan> --type test-plan --description '...'",
    },
    {
        "folder": "99_Index",
        "name": "Índices",
        "description": "Índices de navegación del vault",
        "tool_hint": None,
    },
]

# ──────────────────────────────────────────────────────────────────────────────
# Tipos de nota por sección — vocabulario ABIERTO con memoria
# ──────────────────────────────────────────────────────────────────────────────
#
# Antes esto vivía copiado en tres sitios, cada uno con una cobertura distinta:
# `vault_fundamentals` (F2) y `vault_quality_check` (F4) declaraban 14 secciones
# con UN tipo esperado cada una, y `vault_graph_merge` otras 18 con nombres que
# no coincidían (`infra` vs `infrastructure`, `ai_decision` vs `ai_governance`).
# Las tres se quedaron en la v33: ninguna conocía `17_Preferences`, `18_Bugs`,
# `19_Audits` ni `20_Quarantine`.
#
# **Lo que rompía no era la cobertura, era el modelo.** Medido contra un vault
# real de 200 notas ajeno a este repo, una sección no tiene un tipo: tiene una
# familia. `01_Projects` acumulaba seis (`project`, `project-overview`,
# `project-architecture`, `project-directives`, `audit`, `primer`) y el checker
# esperaba exactamente uno, así que penalizaba cinco de cada seis notas — todas
# escritas por las tools de este mismo estándar. Eso es AP-44 en su forma pura:
# la herramienta se certificaba contra su propia normalización.
#
# El vocabulario que se registra aquí es por tanto ABIERTO, en el sentido de
# AP-39: un tipo que no esté en esta tabla **no es una violación**, porque
# rechazar empujaría a omitir el campo. Lo que sí es una señal es un tipo que
# es canónico de OTRA sección — una nota de decisión archivada en 07_Knowledge—,
# y eso solo se puede detectar teniendo la tabla completa.
#
# Consecuencia deliberada del diseño: una entrada incompleta solo puede causar
# un hallazgo que no se ve, nunca uno falso. Es la dirección correcta en la que
# puede fallar una tool que puntúa.
#
# Los tipos salen de ejecutar los escritores y de leer dos vaults, no de la
# intención de nadie. Ojo con un matiz que costó ver: `vault_requirement_save`,
# `vault_test_save`, `vault_ai_decision` y `vault_bibliography_save` NO escriben
# `type:` sino `req_type:`, `test_type:`, `decision_type:` y `source_type:`. El
# mapa viejo esperaba en `type:` valores que esas tools nunca escriben ahí.

#: Secciones dirigidas por eventos: su vacío es estado correcto, no trabajo
#: pendiente. Poblarlas al arrancar sería inventar bugs, auditorías y
#: cuarentenas que no han ocurrido (AP-45: cobertura sin evidencia). El dato
#: estaba solo dentro de `vault_onboard`, así que `vault_init` no lo sabía y
#: sembraba andamios justo donde el estándar promete no escribir nada.
EVENT_DRIVEN_SECTIONS: Dict[str, str] = {
    "18_Bugs": "se puebla cuando aparece un bug (vault_bug_save)",
    "19_Audits": "se puebla al ejecutar una auditoría (vault_tags --audit)",
    "20_Quarantine": "se puebla cuando algo entra en cuarentena",
    "21_QA": "se puebla con eventos QA: ejecución de suite, métricas, reporting (vault_qa_save, vault_test_runner)",
}


#: Artefactos derivados: no los escribe nadie a mano, los regenera entera una
#: tool a partir de otra fuente. No llevan frontmatter —ni les hace falta: no
#: son notas, son salida— y exigírselo es reprobar la salida del propio
#: estándar (AP-44). El `index.md` de cada sección entra por nombre, no por
#: lista; estos dos no tienen un patrón que los distinga y hay que declararlos.
#: Quien los añada aquí asume la otra mitad: si su fuente cambia y el fichero
#: no, eso es AP-47 y lo vigila su tool, no `vault_validate`.
#: Carpetas de maquinaria: viven dentro de una sección canónica pero no
#: contienen notas, sino el estado que una norma necesita para funcionar.
#: Indexarlas produce un `index.md` de una carpeta sin notas —una nota derivada
#: que después cuenta como nota en disco y desajusta el índice de búsqueda
#: (AP-47)— y que además ofrece al agente una sección que no puede poblar.
MACHINERY_FOLDERS: Dict[str, str] = {
    "19_Audits/vocabulary": "bitácora append-only del vocabulario (AP-39)",
}


#: Carpetas legítimas en la raíz del vault que **no** son secciones canónicas.
#: Existían en tres sitios con tres criterios distintos —`vault_norms._ROOT_ALLOWED`
#: decidía qué no viola CN-02, `vault_io._SKIP_AUTO_INDEX` qué no dispara la
#: cascada de índices, y `vault_sdd_init.SDD_OUTPUT_DIR` escribía `docs/` sin
#: aparecer en ninguna de las dos—. El resultado era que el propio estándar
#: generaba una violación de CN-02 al ejecutar su generador de SDD contra el
#: sandbox: el kernel ya sabía que `docs/` no es una sección y el audit no.
#: Eso es AP-05 en su forma más barata de arreglar: una lista, no tres.
NON_SECTION_ROOT_FOLDERS: Dict[str, str] = {
    ".obsidian": "configuración de Obsidian",
    ".trash": "papelera de Obsidian",
    ".history": "instantáneas de nota (SP-01)",
    ".git": "control de versiones",
    ".locks": "bloqueos de escritura del kernel",
    "vault-backups": "destino de `vault_backup` cuando vive dentro del vault",
    "docs": "documentación derivada del estándar (`vault_sdd_init.SDD_OUTPUT_DIR`)",
}


DERIVED_ARTIFACTS: Dict[str, str] = {
    "00_System/change-log.md": "vault_change_log",
    "00_System/tool-contracts.md": "vault_compact_contracts",
    "99_Index/tag-index.md": "vault_tags",
    "99_Index/topic-index.md": "vault_tags",
}


SECTION_TYPES: Dict[str, tuple] = {
    "00_System": ("system", "knowledge"),
    "01_Projects": (
        "project",
        "project-overview",
        "project-architecture",
        "project-directives",
    ),
    "02_Observability": (
        "observability",
        "error",
        "antipattern",
        "antipattern-log",
        "observation",
        "security-audit",
    ),
    "03_Decisions": ("decision", "adr"),
    "04_Sessions": ("session", "session-log", "documentation"),
    "05_Patterns": ("pattern", "architecture"),
    "06_Diagrams": ("diagram",),
    "07_Knowledge": ("knowledge", "concept", "api", "api-reference", "workflow"),
    "08_Runbooks": ("runbook",),
    "09_Infrastructure": ("infrastructure", "infra-map", "environment"),
    "10_Migrated": ("documentation", "migrated", "migration-report"),
    "11_Code": ("code", "code-map", "code-module"),
    "12_Bibliography": ("reference", "bibliography"),
    "13_Flows": ("flow",),
    "14_Requirements": ("requirement",),
    "15_Tests": ("test",),
    "16_AI_Governance": ("governance", "ai_decision", "ai_governance"),
    "17_Preferences": ("preference",),
    "18_Bugs": ("bug",),
    "19_Audits": ("audit",),
    "20_Quarantine": ("quarantine",),
    "21_QA": ("test-plan", "qa-metrics", "qa-report", "qa-strategy", "coverage-report"),
    "99_Index": ("index",),
}

#: **El primer elemento no es decorativo: es el que escribe el write path.**
#: `vault_write.tipo_por_carpeta` deriva de aquí, así que reordenar una
#: familia cambia lo que se escribe en disco. Los demás elementos son los tipos
#: que ese mismo estándar produce por otras vías (`vault_migrate_docs` escribe
#: `migration-report`, `vault_code_map` escribe `code-map`) más los que se
#: midieron en vaults reales.

#: **Qué clase de documento es una sección**, con el vocabulario de Diátaxis
#: (tutorial, guía, referencia, explicación) más dos clases que Diátaxis no
#: cubre porque no son documentación escrita para leerse de corrido: `registro`
#: —lo que ocurrió, anotado cuando ocurrió— e `indice` —navegación derivada—.
#: Cada sección declara una sola clase y el motivo, sacado de su `description`.
#: Ninguna sección es `tutorial`: se publica el hueco en vez de forzar una.
DOCUMENTACION_CLASES: Dict[str, str] = {
    "tutorial": "aprender haciendo: un recorrido guiado de principio a fin",
    "guia": "resolver una tarea concreta: pasos para quien ya sabe qué quiere",
    "referencia": "consultar un dato: descripción exacta de lo que hay",
    "explicacion": "entender por qué: contexto, decisiones y alternativas",
    "registro": "lo que ocurrió, anotado cuando ocurrió (fuera de Diátaxis)",
    "indice": "navegación derivada que regenera una tool (fuera de Diátaxis)",
}

#: Las cuatro clases que son Diátaxis; las otras dos se publican aparte.
DIATAXIS = ("tutorial", "guia", "referencia", "explicacion")

SECTION_DOCUMENTACION: Dict[str, tuple] = {
    "00_System": ("referencia", "identidad, reglas y configuración que el agente consulta"),
    "01_Projects": ("explicacion", "estado y contexto de cada proyecto: por qué está como está"),
    "02_Observability": ("registro", "errores, alertas e incidentes según ocurren"),
    "03_Decisions": ("explicacion", "un ADR explica por qué se eligió una opción y no otra"),
    "04_Sessions": ("registro", "diario de sesión: lo que se hizo, en su fecha"),
    "05_Patterns": ("guia", "cómo resolver un problema que se repite"),
    "06_Diagrams": ("explicacion", "representación visual para entender una estructura"),
    "07_Knowledge": ("explicacion", "conocimiento técnico y conceptual"),
    "08_Runbooks": ("guia", "procedimientos operativos paso a paso"),
    "09_Infrastructure": ("referencia", "inventario de infraestructura, entornos y configuración"),
    "10_Migrated": ("registro", "lo importado se conserva como llegó; su cuadrante es el de su origen"),
    "11_Code": ("referencia", "mapa de módulos de código y sus relaciones"),
    "12_Bibliography": ("referencia", "fuentes externas consultadas"),
    "13_Flows": ("explicacion", "flujos, pipelines y ciclos de vida: cómo encaja el proceso"),
    "14_Requirements": ("referencia", "requerimientos (ISO 29148): lo que el sistema debe cumplir"),
    "15_Tests": ("referencia", "casos de prueba y resultados (ISO 29119)"),
    "16_AI_Governance": ("registro", "decisiones y auditorías de agentes IA, en su fecha (ISO 42001)"),
    "17_Preferences": ("referencia", "contexto estable que el agente consulta en cada tarea"),
    "18_Bugs": ("registro", "se puebla cuando aparece un bug"),
    "19_Audits": ("registro", "se puebla al ejecutar una auditoría"),
    "20_Quarantine": ("registro", "se puebla cuando algo entra en cuarentena"),
    "21_QA": ("registro", "eventos de calidad: ejecuciones, métricas y reportes"),
    "99_Index": ("indice", "índices de navegación que regeneran las tools"),
}

#: **Clase de cada documento de `docs/` del repositorio del estándar.** El
#: mismo vocabulario que las secciones de un vault (`DOCUMENTACION_CLASES`),
#: aplicado a los documentos de este repo (Torti Code, fase 4: «cuatro tipos
#: que no se mezclan»). Lo consume `tests/test_propiedad_docs.py`, que falla
#: si un `docs/*.md` no está aquí o si una clase de `DIATAXIS` queda sin
#: documento ni hueco declarado. El índice `docs/README.md` es navegación
#: escrita a mano: se clasifica `indice` aunque ninguna tool lo regenere.
#: Las claves son el nombre del fichero dentro de `docs/` (`rutas.DOCS`): la
#: ruta la compone el dueño del layout, no un literal aquí.
DOCS_DEL_REPO: Dict[str, tuple] = {
    "ARQUITECTURA.md": ("referencia", "contextos acotados y fronteras, derivado de vault_arch"),
    "BLUEPRINT.md": ("referencia", "plano de construcción derivado de los registros"),
    "CARRILES.md": ("referencia", "qué exige cada carril, derivado de vault_gate"),
    "CONCURRENCIA.md": ("guia", "varios agentes o personas sobre un mismo vault: qué garantiza el lock y qué no"),
    "CONTRATO-CONTEXT-PACK.md": ("referencia", "contrato del presupuesto de contexto"),
    "CONTRATO-DESCUBRIMIENTO.md": ("referencia", "contrato del descubrimiento de vaults del MCP"),
    "DISPONIBILIDAD-DE-TOOLS.md": ("referencia", "qué tools están activas, derivado"),
    "ENTORNO.md": ("referencia", "variables de entorno, derivado de vault_entorno"),
    "EVOLUCION-PRODUCTO-INSTALABLE.md": ("registro", "bitácora de ingeniería de la productización"),
    "FORK.md": ("guia", "adaptar el estándar: extender en el vault antes que hacer un fork"),
    "GLOSARIO.md": ("referencia", "cada concepto del baúl y el mecanismo que lo materializa"),
    "GOBIERNO.md": ("explicacion", "qué es una norma y por qué la escalera de enforcement"),
    "GUIA-DE-PRODUCCION.md": ("referencia", "promesas a quien instala y quién las ejerce, derivado"),
    "AUDITORIA-DE-GOBIERNO.md": ("registro", "auditoría de normas, lógica de negocio, memoria y procedimientos contra lo que se hace cumplir"),
    "INVENTARIO-DE-PROCESOS.md": ("registro", "inventario de procesos y ciclos de vida: etapas, cableado y veredicto por proceso"),
    "INVENTARIO-DE-CARACTERISTICAS.md": ("registro", "inventario de características del baúl: tools, módulos, cableado y seguimiento"),
    "HALLAZGOS-REA-2026-12.md": ("registro", "hallazgos verificados de la iteración sobre el repo y el vault de `rea`: código, normas, onboarding, texto, grafo y salud, con propuestas priorizadas"),
    "HOTFIX.md": ("guia", "corregir una versión ya publicada sin saltarse puertas ni autorización"),
    "INSIGHTS.md": ("guia", "cómo inventariar y comparar vaults con vault_insights"),
    "INSTALACION-LIMPIA.md": ("guia", "quitar lo previo, instalar la wheel y registrar el MCP"),
    "MAPA-CONTEOS-Y-REGISTROS.md": ("referencia", "mapa único de dónde se declara cada conteo, registro, baseline y assertion fijada"),
    "MAPA-MANIFIESTO.md": ("referencia", "cada titular del manifiesto clasificado"),
    "METRICAS.md": ("referencia", "métricas de desarrollo y producto, derivado"),
    "MODO-AGENTICO-ONBOARDING.md": ("guia", "poblar un vault desde un proyecto que no tenía"),
    "MODO-AGENTICO-ORQUESTACION.md": ("guia", "marco transversal de ciclo de vida de ejecución durable, ACID, orquestación y patrón Dispose/RAII"),
    "MODO-AGENTICO-SANACION.md": ("guia", "adaptar un vault preexistente sin borrar nada"),
    "PLAN-CURE.md": ("registro", "plan teseo de puesta en orden del repo y del vault dev-codex, con estado verificado por hallazgo"),
    "PLAN-DE-CIERRE.md": ("registro", "plan de cierre de las brechas del glosario y del RDD, con estado por fila"),
    "PLAN-ONBOARD-ROBUSTEZ.md": ("registro", "soluciones a los hallazgos de la prueba real de onboarding: timeout, residuo de 0 bytes y tests como módulos, con estado por problema"),
    "PUERTAS.md": ("referencia", "qué mide cada puerta y cómo se arregla, derivado"),
    "RDD.md": ("explicacion", "requisitos de dominio en borrador; cada cambio de esquema pasa por ADR"),
    "README.md": ("indice", "índice de docs/, escrito a mano"),
    "RELEASE-EVIDENCE.md": ("referencia", "evidencia que exige el flujo de release"),
    "SKILLS.md": ("referencia", "skills que el vault ofrece a un agente"),
    "TUTORIAL.md": ("tutorial", "primer uso de principio a fin; lo ejecuta "
                    "tests/test_tutorial_ejecutable.py"),
}

#: Las clases de `DIATAXIS` sin documento propio en `docs/`, con su candidato.
#: Declarar el hueco es publicarlo: `docs/README.md` lo nombra y un test lo
#: comprueba. Se salda escribiendo el documento y quitando la entrada.
#: The tutorial gap was closed on 2026-11-19 by `docs/TUTORIAL.md`
#: (producto-usable S2); the README Quick Start was its candidate.
HUECOS_DOCS_DEL_REPO: Dict[str, dict] = {}

#: **Eje de versionado: cómo cambia una nota sin perder lo que fue.** Cada modo
#: nombra las tools que lo realizan y cuánto obliga: `guard` si la tool lo hace
#: siempre, `recommended` si existe la vía pero nada impide tomar otra. El test
#: comprueba que cada tool está en el catálogo MCP; un modo sin tool viva sería
#: documentación sin código (regla 3).
MODOS_DE_VERSION: Dict[str, dict] = {
    "historia": {"que": "se reescribe en su sitio y la versión anterior queda en .history/",
                 "tools": ("vault_write", "vault_history_compact"), "enforcement": "guard"},
    "anexado": {"que": "solo se añade al final; lo ya escrito no se reescribe",
                "tools": ("vault_append",), "enforcement": "recommended"},
    "sustitucion": {"que": "la versión nueva es otra nota y la anterior declara superseded_by",
                    "tools": ("vault_supersede",), "enforcement": "recommended",
                    "clave_de_politica": "sustitucion"},
    "regenerado": {"que": "artefacto derivado: se regenera desde las notas y no se versiona",
                   "tools": ("vault_section_index",), "enforcement": "guard"},
    "inmutable": {"que": "estado terminal: ni se reescribe ni se sustituye, queda como hecho",
                  "tools": ("vault_write",), "enforcement": "recommended"},
}

#: Un modo con `clave_de_politica` pasa de `recommended` a `guard` en el vault
#: que lo declara en `00_System/reglas.json` bajo esa clave, con la lista de
#: secciones donde rige: `{"sustitucion": ["03_Decisions"]}` hace que el cuerpo
#: de una decisión cerrada no se reescriba (Torti Code, fase 4: «un ADR aprobado
#: no se reescribe, se sustituye»). Sin la clave nada cambia: un vault que no
#: optó sigue editando como siempre, y la frontera la aplica `vault_io`.


def enforcement_de_modo(modo: str, declarado: bool = False) -> str:
    """El enforcement de `modo` en un vault que lo `declarado` en su política o no."""
    m = MODOS_DE_VERSION[modo]
    return "guard" if declarado and m.get("clave_de_politica") else m["enforcement"]


#: **Ejes de trazabilidad y versionado por clase de documento.** `traza` dice
#: con qué se enlaza una nota de esa clase y por qué campos de frontmatter; los
#: campos son los que **escriben** las tools nombradas —el test lo comprueba en
#: su código—, no los que el SDD prometía: `relacionado_con:` y
#: `lifecycle_state:` figuraban en él y ninguna tool los escribe. Un `campos`
#: vacío significa que la traza va por wikilink en el cuerpo. `version` es el
#: modo de `MODOS_DE_VERSION` mientras la nota está abierta; el estado puede
#: endurecerlo (`modo_de_version`).
EJES_DOCUMENTACION: Dict[str, dict] = {
    "tutorial": {"traza": "la referencia que enseña a usar, por wikilink",
                 "campos": (), "tools": ("vault_write",), "version": "historia"},
    "guia": {"traza": "los patrones relacionados, los ficheros que toca y el disparador del runbook",
             "campos": ("relatedPatterns", "files", "trigger"),
             "tools": ("vault_pattern_save", "vault_runbook_save"), "version": "historia"},
    "referencia": {"traza": ("el requisito por su identificador y el test que lo verifica; "
                             "el código relacionado va en el cuerpo y en el índice, no en "
                             "el frontmatter"),
                   "campos": ("req_id", "related_requirement"),
                   "tools": ("vault_requirement_save", "vault_test_save"),
                   "version": "historia"},
    "explicacion": {"traza": "las notas relacionadas y la que la sustituye cuando la decisión cambia",
                    "campos": ("related", "superseded_by"),
                    "tools": ("vault_ingest", "vault_supersede"), "version": "historia"},
    "registro": {"traza": "su fecha y el test que verifica la corrección",
                 "campos": ("createdAt", "verified_by"),
                 "tools": ("vault_bug_save",), "version": "anexado"},
    "indice": {"traza": "las notas de las que se deriva, al regenerarse",
               "campos": (), "tools": ("vault_section_index",), "version": "regenerado"},
}

#: **Correlación estado → versionado.** El régimen de un `status` no se declara
#: aquí: lo deriva `regimen_de_estado` de `vault_norms_catalog.STATUS_TRANSITIONS`.
#: Un estado `abierto` puede volver a `draft`, así que se edita con el modo de su
#: clase; uno `cerrado` ya no puede, y cambiar su contenido es una versión nueva;
#: uno `terminal` no tiene salida.
REGIMENES_DE_ESTADO: Dict[str, str] = {
    "abierto": "puede volver a draft: se edita con el modo de su clase",
    "cerrado": "ya no vuelve a draft: un cambio de contenido es una nota nueva",
    "terminal": "sin transiciones de salida: queda como hecho",
}


def regimen_de_estado(status: str,
                      transiciones: Mapping[str, Iterable[str]]) -> str:
    """El régimen de `status`, derivado de sus transiciones de salida (AP-57).

    Las transiciones se reciben en vez de importarse: el dueño es
    `vault_norms_catalog.STATUS_TRANSITIONS` y este registro sigue sin
    depender de nadie. Vivía en `vault_norms_catalog` y la puerta del núcleo
    (AP-59) lo marcó: tocar el catálogo de normas para una función derivada
    lo sacaba de su escalón de churn.
    """
    salidas = tuple(transiciones[status])
    if status == "draft" or "draft" in salidas:
        return "abierto"
    return "cerrado" if salidas else "terminal"


def modo_de_version(clase: str, regimen: str) -> str:
    """El modo de versionado de una nota de `clase` en un estado de `regimen`.

    Lo anexado y lo regenerado no dependen del estado: un registro cerrado se
    sigue anexando y un índice se sigue regenerando. El resto se endurece al
    cerrarse —una nota aprobada no vuelve a draft, así que su cambio es otra
    nota— y se congela al llegar a un estado terminal.
    """
    base = EJES_DOCUMENTACION[clase]["version"]
    if base in ("anexado", "regenerado") or regimen == "abierto":
        return base
    if regimen == "cerrado":
        return "sustitucion"
    if regimen == "terminal":
        return "inmutable"
    raise ValueError(f"régimen desconocido: {regimen}")


def cambio_de_cuerpo_exige_nota_nueva(seccion: str, status: str,
                                      transiciones: Mapping[str, Iterable[str]]) -> bool:
    """¿Reescribir el cuerpo de una nota de `seccion` en `status` es una versión nueva?

    Sí cuando el modo de su clase en el régimen de su estado es `sustitucion`
    o `inmutable`: una nota cerrada se sustituye y una terminal queda como
    hecho. Una sección sin clase registrada, o un estado fuera de las
    transiciones, no exige nada: el criterio no adivina.
    """
    clase = (SECTION_DOCUMENTACION.get(seccion) or (None,))[0]
    if clase is None or status not in transiciones:
        return False
    return modo_de_version(clase, regimen_de_estado(status, transiciones)) in (
        "sustitucion", "inmutable")


#: **Calendario de conservación (ISO 15489-1:2016).** Cuánto tiempo se conserva
#: un registro de cada clase de documento antes de decidir su disposición, y
#: cuál es esa disposición. Ninguna destruye: la no-derogación del estándar
#: vale también para las notas, y destruir un registro es un acto de la
#: organización que el producto no ejecuta. Vencer el plazo produce trabajo en
#: la lista de `vault_drift_detect --mode conservacion` (AP-77), nunca un
#: borrado ni un movimiento. Plazos declarados, no calibrados: el punto de
#: partida que una organización ajusta, como `CADENCIA_DE_NOTA_POR_DEFECTO`.
DISPOSICIONES: Dict[str, str] = {
    "conservar": "se mantiene sin plazo: es evidencia que se sigue consultando",
    "revisar": ("vencido el plazo, una persona relee el registro y decide si sigue "
                "vigente; poner `revisado_en` con la fecha del día reinicia el plazo"),
    "archivar": ("vencido el plazo, el registro pasa a `status: archived` (estado "
                 "terminal); no se borra ni se mueve"),
}

#: El plazo de lo que se conserva sin vencimiento.
PLAZO_PERMANENTE = "permanente"

#: Plazo (días o `PLAZO_PERMANENTE`) y disposición por clase de documento
#: (`DOCUMENTACION_CLASES`).
CONSERVACION_POR_CLASE: Dict[str, dict] = {
    "tutorial": {"plazo_dias": 730, "disposicion": "revisar"},
    "guia": {"plazo_dias": 730, "disposicion": "revisar"},
    "referencia": {"plazo_dias": 730, "disposicion": "revisar"},
    "explicacion": {"plazo_dias": PLAZO_PERMANENTE, "disposicion": "conservar"},
    "registro": {"plazo_dias": 1095, "disposicion": "archivar"},
    "indice": {"plazo_dias": PLAZO_PERMANENTE, "disposicion": "conservar"},
}

#: Secciones cuyo calendario no es el de su clase, con el motivo.
CONSERVACION_POR_SECCION: Dict[str, dict] = {
    "10_Migrated": {"plazo_dias": PLAZO_PERMANENTE, "disposicion": "conservar",
                    "motivo": "lo importado se conserva como llegó (AP-73)"},
    "16_AI_Governance": {"plazo_dias": PLAZO_PERMANENTE, "disposicion": "conservar",
                         "motivo": "evidencia de las decisiones de IA (ISO/IEC 42001)"},
    "20_Quarantine": {"plazo_dias": 90, "disposicion": "revisar",
                      "motivo": "lo retenido en cuarentena se resuelve, no se olvida"},
}


def conservacion_de(seccion: str) -> Optional[dict]:
    """El calendario de conservación de `seccion`, o None si no tiene clase.

    `{"clase", "plazo_dias", "disposicion", "origen"}`; `origen` dice si
    manda la sección (`CONSERVACION_POR_SECCION`) o su clase. Una sección
    sin clase registrada no tiene calendario: el criterio no adivina.
    """
    clase = (SECTION_DOCUMENTACION.get(seccion) or (None,))[0]
    if clase is None:
        return None
    propia = CONSERVACION_POR_SECCION.get(seccion)
    regla = propia or CONSERVACION_POR_CLASE[clase]
    return {"clase": clase, "plazo_dias": regla["plazo_dias"],
            "disposicion": regla["disposicion"], "origen": "seccion" if propia else "clase"}



#: **Schema por tipo, medido sobre lo que se escribe (v41.3).** La tabla
#: «Schema canónico por tipo (regla dura)» del SDD 06 estaba escrita a mano y
#: no tenía registro detrás. `prometido` conserva lo que exigía —no se deroga—;
#: `escribe` es el frontmatter que deja `escritor`, medido con `yaml.safe_load`
#: (AP-44): para los `*_save`, sobre sus dorados de caracterización; para ADR y
#: Session, que no tienen escritor propio, ejecutando `vault_write`. Lo
#: prometido que nadie escribe lo deriva `prometido_sin_escritor` y el SDD lo
#: publica marcado. `tests/test_schema_por_tipo.py` falla si `escribe` diverge
#: de lo que el escritor deja de verdad. Desde c37787cd
#: (`escribir_nota_de_dominio` completa el contrato) los `*_save` de dominio
#: escriben también `type`, y el de SLO además `status`.
#: ADR-0007 (B3): vocabulario cerrado de `origin`, el modo en que nació la
#: nota. Vivía en `vault/autoria/nota_de_dominio.py` y nadie lo usaba para
#: validar: cualquier `origin` entraba por `--meta` (plan de cierre P1c).
ORIGENES_DE_NOTA: tuple = ("session", "ingest", "onboard", "migration", "manual")

#: RDD-1 / ADR-0017 (2026-12-03): nombre que pide el RDD → nombre que se
#: escribe. El RDD dice `created` y todos los escritores escriben `createdAt`;
#: no se migra ninguna nota. Los lectores aceptan el alias en notas ajenas o
#: escritas a mano (`valor_de_campo`); los escritores solo escriben el canónico.
ALIAS_DE_CAMPO: Dict[str, str] = {"created": "createdAt"}


def valor_de_campo(fm: dict, canonico: str, defecto=None):
    """`fm[canonico]`, o el de su alias si la nota no trae el canónico (ADR-0017)."""
    if fm.get(canonico) not in (None, ""):
        return fm[canonico]
    for alias, destino in ALIAS_DE_CAMPO.items():
        if destino == canonico and fm.get(alias) not in (None, ""):
            return fm[alias]
    return defecto

#: ADR-0007 (B1): `owner` cuando el vault no declara `responsable`. Es un
#: hueco nombrado (AP-45), no una persona; AP-64 lo trata como relleno.
OWNER_SIN_ASIGNAR = "sin-asignar"


#: FLAG-009 (2026-12-02): la clave es el tipo del SDD, no el `type:` que
#: escribe la nota. `type` declara ese valor, medido sobre los dorados y sobre
#: `vault_write`; Incident, SLO, NCR y Risk comparten `observability` y los
#: distingue su campo de estado o de subtipo, no `type:`.
SCHEMA_POR_TIPO: Dict[str, dict] = {
    "Pattern": {
        "escritor": "vault_pattern_save",
        "type": "architecture",
        "prometido": ("id", "title", "status", "lifecycle_state"),
        # `tags` since QA-FL-09 (2026-11-17): AP-26 asks every content note for
        # one, and the product's own audit penalized every pattern note.
        "escribe": ("agent", "cia_availability", "cia_integrity", "cia_sensitivity",
                    "createdAt", "id", "origin", "owner", "pattern_state", "project",
                    "relations", "status", "tags", "title", "type", "updatedAt"),
    },
    "Requirement": {
        "escritor": "vault_requirement_save",
        "type": "requirement",
        "prometido": ("id", "title", "status", "priority"),
        "escribe": ("agent", "cia_availability", "cia_integrity", "cia_sensitivity",
                    "createdAt", "id", "origin", "owner", "priority", "project",
                    "relations", "req_id", "req_type", "status", "tags", "title",
                    "type", "updatedAt"),
    },
    "Test": {
        "escritor": "vault_test_save",
        "type": "test",
        "prometido": ("id", "title", "status", "coverage"),
        "escribe": ("agent", "cia_availability", "cia_integrity", "cia_sensitivity",
                    "createdAt", "id", "origin", "owner", "project", "related_requirement",
                    "relations", "status", "tags", "test_id", "test_result", "test_type",
                    "title", "type", "updatedAt"),
    },
    "Runbook": {
        "escritor": "vault_runbook_save",
        "type": "runbook",
        "prometido": ("id", "title", "status", "last_run"),
        "escribe": ("agent", "category", "cia_availability", "cia_integrity", "cia_sensitivity",
                    "createdAt", "executions", "id", "origin", "owner", "project",
                    "relations", "runbook_state", "status", "tags", "title", "trigger",
                    "type", "updatedAt"),
    },
    "ADR": {
        "escritor": "vault_write",
        "type": "decision",
        "prometido": ("id", "title", "status", "date"),
        "escribe": ("agent", "cia_availability", "cia_integrity", "cia_sensitivity",
                    "createdAt", "id", "norm_refs", "origin", "owner", "project",
                    "relations", "status", "tags", "title", "type", "updatedAt"),
    },
    "Incident": {
        "escritor": "vault_incident_save",
        "type": "observability",
        "prometido": ("id", "title", "severity", "status"),
        "escribe": ("agent", "cia_availability", "cia_integrity", "cia_sensitivity",
                    "createdAt", "detected_at", "id", "incident_state", "iso_bcm",
                    "iso_standard", "mttr", "norm_refs", "origin", "owner", "project",
                    "relations", "resolved_at", "severity", "status", "tags", "title",
                    "type", "updatedAt"),
    },
    "Session": {
        "escritor": "vault_write",
        "type": "session",
        "prometido": ("id", "title", "date", "duration"),
        "escribe": ("agent", "cia_availability", "cia_integrity", "cia_sensitivity",
                    "createdAt", "id", "norm_refs", "origin", "owner", "project",
                    "relations", "status", "tags", "title", "type", "updatedAt"),
    },
    "SLO": {
        "escritor": "vault_slo_save",
        "type": "observability",
        "prometido": ("id", "title", "sli_type", "status"),
        "escribe": ("agent", "alert_threshold", "cia_availability", "cia_integrity",
                    "cia_sensitivity", "createdAt", "id", "iso_quality", "iso_standard",
                    "norm_refs", "origin", "owner", "project", "relations", "service",
                    "slo_type", "status", "tags", "target", "title", "type", "unit",
                    "updatedAt", "window"),
    },
    "NCR": {
        "escritor": "vault_ncr_save",
        "type": "observability",
        "prometido": ("id", "title", "severity", "status"),
        "escribe": ("agent", "cia_availability", "cia_integrity", "cia_sensitivity",
                    "corrective_actions_count", "createdAt", "detected_by", "id",
                    "iso_standard", "ncr_id", "ncr_state", "ncr_type", "norm_refs",
                    "origin", "owner", "project", "relations", "severity", "status",
                    "tags", "target_date", "title", "type", "updatedAt"),
    },
    "Risk": {
        "escritor": "vault_risk_save",
        "type": "observability",
        "prometido": ("id", "title", "level", "treatment"),
        "escribe": ("agent", "cia_availability", "cia_integrity", "cia_sensitivity",
                    "createdAt", "id", "impact", "iso_security_risk", "iso_standard",
                    "level", "likelihood", "norm_refs", "origin", "owner", "project",
                    "relations", "risk_state", "risk_type", "score", "status", "tags",
                    "title", "treatment", "type", "updatedAt"),
    },
}


#: **RDD-13 / ADR-0006 (2026-12-02).** Lo prometido que no escribe el escritor
#: de creación se salda de una de cuatro formas, cada una con su motivo, y
#: ninguna borra la promesa (no-derogación): `prometido` sigue igual.
#:
#: - `escrito_despues`: lo escribe otra tool más tarde en la vida de la nota.
#: - `superseded_by`: el concepto ya se escribe con otro nombre.
#: - `sin_fuente`: ninguna tool tiene el dato; se publica como hueco nombrado
#:   (AP-45) en vez de inventarse un valor.
#: - `si_se_da` (2026-12-02): el escritor lo escribe cuando quien llama le da
#:   el dato medido fuera; sin dato no inventa uno.
PROMETIDO_SALDADO: Dict[str, Dict[str, Dict[str, str]]] = {
    "Pattern": {"superseded_by": {"lifecycle_state": "pattern_state"}},
    "Runbook": {"escrito_despues": {"last_run": "vault_runbook_log"}},
    "ADR": {"superseded_by": {"date": "createdAt"}},
    "Session": {
        "superseded_by": {"date": "createdAt"},
        "si_se_da": {"duration": "vault_ronda --cerrar, que escribe la Session "
                                 "y mide desde `opened_at`; una Session escrita "
                                 "con `vault_write` a secas no lo lleva"},
    },
    "SLO": {"superseded_by": {"sli_type": "slo_type"}},
    "Test": {"si_se_da": {"coverage": "vault_test_save --coverage; la cobertura "
                                      "la mide quien llama, la tool no"}},
}


def prometido_saldado(tipo: str) -> Dict[str, str]:
    """Campo prometido → cómo se saldó (`escrito_despues: tool`, `superseded_by: campo`…)."""
    saldado: Dict[str, str] = {}
    for forma, campos in PROMETIDO_SALDADO.get(tipo, {}).items():
        for campo, destino in campos.items():
            saldado[campo] = f"{forma}: {destino}"
    return saldado


def prometido_sin_escritor(tipo: str) -> tuple:
    """Los campos que el SDD exige a `tipo`, que su escritor no escribe y que
    nadie ha saldado en `PROMETIDO_SALDADO` (RDD-13: debe quedar vacío)."""
    s = SCHEMA_POR_TIPO[tipo]
    saldado = prometido_saldado(tipo)
    return tuple(c for c in s["prometido"] if c not in s["escribe"] and c not in saldado)


#: ADR-0010 (B8): cada `*_type` es el eje de subtipo de su tipo. Los
#: vocabularios son distintos (`major` de una NCR no es un tipo de SLO), así
#: que un `subtype` común duplicaría el valor sin unificar nada. Lo común es
#: la pregunta «¿cuál es el subtipo?», y la responde `subtipo_de`.
CAMPO_DE_SUBTIPO: Dict[str, str] = {
    "Requirement": "req_type",
    "Test": "test_type",
    "SLO": "slo_type",
    "NCR": "ncr_type",
    "Risk": "risk_type",
}


def subtipo_de(fm: Dict[str, object]) -> Optional[Tuple[str, str]]:
    """`(campo, valor)` del subtipo declarado en la nota, o None."""
    for campo in CAMPO_DE_SUBTIPO.values():
        valor = fm.get(campo) if isinstance(fm, dict) else None
        if isinstance(valor, str) and valor.strip():
            return campo, valor.strip()
    return None


#: ADR-0015 (B12, aceptado con A): quién hace (R), aprueba (A), es consultado
#: (C) y es informado (I) por cada tipo de `SCHEMA_POR_TIPO`. R y A nombran el
#: campo del frontmatter que los lleva; C e I, el perfil MCP o la relación
#: tipada (`relations:<clave>`) de quien entra en ese papel. Una tupla vacía es
#: «nadie, declarado», no un olvido. Solo se lee: no añade campos a las notas.
#: AP-64: en ADR, A (`owner`) tiene que ser distinto del agente que escribe.
#: El consenso entre varios agentes queda fuera: ningún escenario del RDD lo pide.
_RA = {"R": "agent", "A": "owner"}
RACI_POR_TIPO: Dict[str, Dict[str, object]] = {
    "Pattern": {**_RA, "C": (), "I": ()},
    "Requirement": {**_RA, "C": ("relations:validates",), "I": ()},
    "Test": {**_RA, "C": (), "I": ()},
    "Runbook": {**_RA, "C": (), "I": ()},
    "ADR": {**_RA, "C": (), "I": ()},
    "Incident": {**_RA, "C": (), "I": ()},
    "Session": {**_RA, "C": (), "I": ()},
    "SLO": {**_RA, "C": (), "I": ()},
    "NCR": {**_RA, "C": (), "I": ()},
    "Risk": {**_RA, "C": (), "I": ()},
}


def raci_sin_declarar() -> List[str]:
    """B12: tipos de `SCHEMA_POR_TIPO` sin fila completa en `RACI_POR_TIPO`.

    Una fila es completa si declara R, A, C e I; R y A tienen que ser campos
    que el escritor del tipo escribe (si no, el papel no se puede leer)."""
    faltan: List[str] = []
    for tipo, s in SCHEMA_POR_TIPO.items():
        fila = RACI_POR_TIPO.get(tipo)
        if (not isinstance(fila, dict) or set(fila) != {"R", "A", "C", "I"}
                or fila["R"] not in s["escribe"] or fila["A"] not in s["escribe"]):
            faltan.append(tipo)
    return faltan


#: Brechas del glosario (`docs/GLOSARIO.md` §5) que no se pueden contar
#: sobre `SCHEMA_POR_TIPO`, con su motivo: un hueco con nombre, no un cero.
BRECHAS_SIN_MEDIDA: Dict[str, str] = {
    "B2": "cerrada por lectura (ADR-0007): AP-64 acepta `owner` como alias de `responsable`; no hay campo que contar",
    "B9": "cerrada por texto (ADR-0013): el manifiesto define «recuerdo» y «memoria = Σ recuerdos» en §Memoria y recuerdo; es vocabulario, no un campo",
    "B10": "cerrada por registro (ADR-0010): `vault/kernel/ganchos.py` declara los tres puntos y su guard; lo verifica `tests/test_adr0010_subtipo_ganchos_excepciones.py`",
    "B11": "cerrada por lectura (ADR-0014, A + C): la confidencialidad es `cia_sensitivity` y el custodio del recuerdo es `owner`; la custodia del vault es la clave opcional `custodio` de `reglas.json`; no hay campo nuevo que contar",
    "B13": "cerrada en `vault_audit` (ADR-0010): `exceptions:` se valida en la nota y descuenta AP-16/26/27/29/30 de la salud, a la vista en `issues.exempted`; `vault_norms_scan` la saca de `applicable_norms` y la publica en `exempted` (AP-14 no se exime)",
}


#: RDD-18: techo por brecha del glosario, medido el 2026-12-02. Solo encoge:
#: cerrar una brecha baja su número aquí en el mismo diff; subirlo es abrirla.
#: Vivía en `tests/test_schema_por_tipo.py`; está aquí para que el test y
#: `vault_metricas` lean la misma cifra sin copiarla (AP-57, plan de cierre P5).
TECHO_DE_BRECHAS: Dict[str, int] = {"B1": 0, "B3": 0, "B4": 0, "B5": 0,
                                    "B6": 0, "B7": 0, "B8": 0, "B12": 0}


def medir_brechas() -> Dict[str, Optional[int]]:
    """RDD-18: un contador por brecha del glosario, medido sobre lo que se escribe.

    Cada contador cuenta tipos de nota (o campos) que aún no siguen el
    concepto; cerrar la brecha es llevarlo a 0. Las que no se pueden medir
    sobre el esquema salen como `None` y su motivo está en `BRECHAS_SIN_MEDIDA`.
    """
    escribe = {t: set(s["escribe"]) for t, s in SCHEMA_POR_TIPO.items()}
    subtipos = {c for campos in escribe.values() for c in campos
                if c.endswith("_type") and c != "type"}
    from .normativa.norms_catalog import DOMAIN_STATUS_VOCABS  # perezoso: sin ciclo
    ejes_declarados = {campo for campo, _ in DOMAIN_STATUS_VOCABS.values()}
    estados = {c for campos in escribe.values() for c in campos if c.endswith("_state")}
    medidas: Dict[str, Optional[int]] = {
        "B1": sum("owner" not in c for c in escribe.values()),
        "B3": sum("origin" not in c for c in escribe.values()),
        "B4": sum("project" not in c for c in escribe.values()),
        "B5": sum("relations" not in c for c in escribe.values()),
        # ADR-0008: `*_state` es el eje de dominio, no un duplicado de
        # `status`. La brecha es un `*_state` sin vocabulario declarado en
        # `DOMAIN_STATUS_VOCABS`: ahí nadie sabe qué `status` le corresponde.
        "B6": len(estados - ejes_declarados),
        "B7": sum(len(prometido_sin_escritor(t)) for t in SCHEMA_POR_TIPO),
        # ADR-0010: cuenta los `*_type` sin eje de subtipo declarado.
        "B8": len(subtipos - set(CAMPO_DE_SUBTIPO.values())),
        # ADR-0015: tipos sin fila RACI completa y legible.
        "B12": len(raci_sin_declarar()),
    }
    medidas.update({b: None for b in BRECHAS_SIN_MEDIDA})
    return dict(sorted(medidas.items(), key=lambda kv: int(kv[0][1:])))


def escritores_sin_identidad(frontmatters: Dict[str, dict]) -> Dict[str, List[str]]:
    """B1 y B3 medidas sobre notas escritas, no sobre lo declarado.

    `medir_brechas` cuenta los diez tipos de `SCHEMA_POR_TIPO`; un escritor
    fuera de esa tabla (conocimiento, onboarding) pudo escribir sin `owner` ni
    `origin` sin que nada lo viera (BUG-029). `frontmatters` es
    `{escritor: frontmatter de una nota que escribió}`, p. ej. los dorados de
    `tests/dorados/saves/`. Devuelve los escritores a los que les falta cada campo.
    """
    salida: Dict[str, List[str]] = {"B1": [], "B3": []}
    for escritor, fm in sorted(frontmatters.items()):
        if not isinstance(fm, dict):
            continue
        if "owner" not in fm:
            salida["B1"].append(escritor)
        if "origin" not in fm:
            salida["B3"].append(escritor)
    return salida


#: `type:` de las notas andamio que crea `vault_init`. No pertenecen a ninguna
#: sección: son la misma nota repetida en todas, y por eso se eximen en vez de
#: añadirse a cada familia. `vault_audit` ya las eximía; los otros dos auditores
#: no, y penalizaban el andamiaje que el propio estándar escribe para que un
#: vault nuevo arranque en 100/100.
SCAFFOLD_TYPE = "primer"

# ──────────────────────────────────────────────────────────────────────────────
# Subcarpetas — descripción y tool owner
# ──────────────────────────────────────────────────────────────────────────────
#
# Fuente de verdad para:
#   - vault_section_index.py (SUBSECTION_DESCRIPTIONS)
#   - vault_spec_validate.py (folder_ownership check)
#
# Campos:
#   description  — propósito de la subcarpeta (con norma ISO si aplica)
#   owner        — tool que escribe en esta carpeta (None = múltiples owners)
#
# Regla de ownership:
#   Un subfolder puede tener exactamente UN owner.
#   Si dos tools intentan escribir en el mismo subfolder → colisión de responsabilidad.
#   Para compartir una sección raíz (ej: 09_Infrastructure) use subfolders separados.

SUBFOLDERS: Dict[str, Dict[str, Optional[str]]] = {
    # ── 02_Observability ────────────────────────────────────────────────────
    "02_Observability/errors": {
        "description": "Errores de runtime, compilación o lógica con stack trace y solución",
        "owner": "vault_log_error",
    },
    "02_Observability/antipatterns": {
        "description": "Código o arquitectura problemática: detección, por qué es problemático, alternativa",
        "owner": "vault_log_error",
    },
    "02_Observability/vulnerabilities": {
        "description": "Hallazgos de seguridad: CVE, OWASP, injection, XSS, SSRF, etc.",
        "owner": "vault_log_error",
    },
    "02_Observability/waf": {
        "description": "Reglas de firewall activadas, bypass detectado, contexto de amenaza",
        "owner": "vault_log_error",
    },
    "02_Observability/metrics": {
        "description": "SLIs y KPIs: qué se mide, servicio, valor objetivo, unidad, herramienta",
        "owner": "vault_log_error",
    },
    "02_Observability/alerts": {
        "description": "Reglas de alerta: condición, umbral, canal, severidad, link al runbook",
        "owner": "vault_log_error",
    },
    "02_Observability/incidents": {
        "description": "Incidentes de producción con ciclo de vida P1-P4 (ISO 20000-1 §8.6)",
        "owner": "vault_incident_save",
    },
    "02_Observability/slos": {
        "description": "Definiciones de SLO con presupuesto de error y tasa de consumo (burn rate) (ISO 20000-1 §8.3)",
        "owner": "vault_slo_save",
    },
    "02_Observability/risks": {
        "description": "Registro de riesgos con score likelihood×impact (ISO 31000:2018)",
        "owner": "vault_risk_save",
    },
    "02_Observability/quality": {
        "description": "No conformidades NCR-YYYY-NNN y acciones correctivas (ISO 9001:2015 §10.2)",
        "owner": "vault_ncr_save",
    },
    "02_Observability/maintenance": {
        "description": (
            "Notas de mantenimiento del vault: fixes aplicados, depuraciones, limpiezas, "
            "reorganizaciones/reclasificaciones de nodos, y stubs pendientes de triage "
            "(subcarpeta stubs/). Separa artefactos de mantenimiento de los nodos de "
            "contenido para que todo sea rastreable sin contaminar el grafo (AP-36)."
        ),
        "owner": "vault_graph_fix",
    },
    "02_Observability/issues": {
        "description": "Deuda técnica detectada del proyecto que el onboarding documenta",
        "owner": "vault_onboard",
    },
    # ── 05_Patterns ───────────────────────────────────────────────────────────
    "05_Patterns/design": {
        "description": "Patrones de diseño GoF: Singleton, Factory, Observer, Strategy, Decorator, Proxy, Command, Adapter, Facade. Compartida: vault_pattern_save y el onboarding que documenta el proyecto",
        "owner": None,
    },
    "05_Patterns/architecture": {
        "description": "Patrones arquitectónicos: MVC, Hexagonal, Event-Driven, CQRS, Microservices, Monolith, BFF, Clean Architecture. Compartida: vault_pattern_save y el onboarding que documenta el proyecto",
        "owner": None,
    },
    "05_Patterns/code": {
        "description": "Patrones de código: Retry, Circuit-Breaker, Cache-Aside, Saga, Idempotency, Rate-Limit, Bulkhead. Compartida: vault_pattern_save y el onboarding que documenta el proyecto",
        "owner": None,
    },
    "05_Patterns/integration": {
        "description": "Patrones de integración: REST, GraphQL, WebSocket, Pub-Sub, Webhook, gRPC, Message-Queue, Batch. Compartida: vault_pattern_save y el onboarding que documenta el proyecto",
        "owner": None,
    },
    # ── 06_Diagrams ───────────────────────────────────────────────────────────
    "06_Diagrams/entity": {
        "description": "Diagramas ER y relaciones entre entidades de dominio (Mermaid erDiagram). Compartida: vault_relation_add y el onboarding que documenta el proyecto",
        "owner": None,
    },
    "06_Diagrams/component": {
        "description": "Diagramas de componentes y módulos de la aplicación (Mermaid graph TD). Compartida: vault_diagram_save y el onboarding que documenta el proyecto",
        "owner": None,
    },
    "06_Diagrams/sequence": {
        "description": "Diagramas de secuencia de flujos de ejecución (Mermaid sequenceDiagram). Compartida: vault_diagram_save y el onboarding que documenta el proyecto",
        "owner": None,
    },
    "06_Diagrams/dependency": {
        "description": "Grafo de dependencias entre paquetes o módulos (Mermaid graph LR). Compartida: vault_diagram_save y el onboarding que documenta el proyecto",
        "owner": None,
    },
    "06_Diagrams/flow": {
        "description": "Flujos generales, decisiones de proceso, diagramas de negocio (Mermaid flowchart TD). Compartida: vault_diagram_save y el onboarding que documenta el proyecto",
        "owner": None,
    },
    # ── 07_Knowledge ──────────────────────────────────────────────────────────
    "07_Knowledge/glossary": {
        "description": "Glosario de términos de dominio o negocio con definición y contexto",
        "owner": "vault_knowledge_save",
    },
    "07_Knowledge/apis": {
        "description": "Documentación de APIs: endpoints, auth, rate limits, ejemplos de request/response",
        "owner": "vault_knowledge_save",
    },
    "07_Knowledge/concepts": {
        "description": "Conceptos técnicos específicos del proyecto (no documentación genérica). Compartida: vault_knowledge_save y el onboarding que documenta el proyecto",
        "owner": None,
    },
    "07_Knowledge/business-rules": {
        "description": "Reglas de negocio no obvias: cuándo aplican, excepciones, quién las definió",
        "owner": "vault_knowledge_save",
    },
    "07_Knowledge/configs": {
        "description": "Configuración importante de herramientas, entornos o servicios",
        "owner": "vault_knowledge_save",
    },
    "07_Knowledge/dependencies": {
        "description": "Paquetes o librerías: nombre, versión, propósito, por qué se eligió, alternativas",
        "owner": "vault_knowledge_save",
    },
    "07_Knowledge/frameworks": {
        "description": "Frameworks usados: rol, convenciones adoptadas, decisiones de configuración. Compartida: vault_knowledge_save y el onboarding que documenta el proyecto",
        "owner": None,
    },
    # ── 08_Runbooks ─────────────────────────────────────────────────────────
    # `deploy` es COMPARTIDA y por eso su owner es None (G-5/C-6, 2026-12-12):
    # dos tools escriben notas aquí — `vault_release_save` (release notes) y
    # `vault_runbook_save --category deploy` (runbooks de deploy, manifiesto
    # §categorías de runbook). Antes declaraba a `vault_release_save` como
    # dueño exclusivo: `assert_folder_owner` habría rechazado al runbook_save
    # legítimo. Owner None = compartida; el guard no falla y la description
    # nombra a los dos escritores.
    "08_Runbooks/deploy": {
        "description": "Release notes y procedimientos de despliegue (ISO 12207:2017 §6.3.7). Compartida: vault_release_save y vault_runbook_save --category deploy",
        "owner": None,
    },
    "08_Runbooks/debug": {
        "description": "La app no responde, memory leak, queries lentas (manifiesto §categorías de runbook). Compartida: vault_runbook_save --category debug y el onboarding que documenta el proyecto",
        "owner": None,
    },
    "08_Runbooks/setup": {
        "description": "Configurar el entorno de desarrollo, instalar dependencias (manifiesto §categorías de runbook). La escribe vault_runbook_save --category setup y el onboarding que documenta el proyecto; vault_migrate_docs solo la sugiere en su informe",
        "owner": None,
    },
    "08_Runbooks/rollback": {
        "description": "Revertir deploy, rollback de migración de BD (manifiesto §categorías de runbook). Compartida: vault_runbook_save --category rollback y el onboarding que documenta el proyecto",
        "owner": None,
    },
    "08_Runbooks/maintenance": {
        "description": "Limpiar logs, rotar backups, actualizar certificados (manifiesto §categorías de runbook). Compartida: vault_runbook_save --category maintenance y el onboarding que documenta el proyecto",
        "owner": None,
    },
    "08_Runbooks/pipeline": {
        "description": "Cómo lanzar, reparar o reintentar un pipeline CI/CD — qué hace cada etapa, cómo diagnosticar fallos comunes. Compartida: vault_runbook_save --category pipeline y vault_onboard (automatización make)",
        "owner": None,
    },
    "08_Runbooks/incident": {
        "description": "Respuesta a caída de producción, breach de seguridad (manifiesto §categorías de runbook). Compartida: vault_runbook_save --category incident y el onboarding que documenta el proyecto",
        "owner": None,
    },
    # ── 09_Infrastructure ───────────────────────────────────────────────────
    "09_Infrastructure/envs": {
        "description": "Variables de entorno estáticas por archivo .env — una nota por env file. Compartida: vault_env_save y el onboarding que documenta el proyecto",
        "owner": None,
    },
    "09_Infrastructure/env-matrix": {
        "description": "Matriz multi-entorno dev/staging/prod/dr/perf (ISO 12207:2017 §6.3.4). Compartida: vault_env_matrix y el onboarding que documenta el proyecto",
        "owner": None,
    },
    "09_Infrastructure/privacy": {
        "description": "Registros de tratamiento de datos personales GDPR Art.30 (ISO 27701:2019). Compartida: vault_privacy_save y el onboarding que documenta el proyecto",
        "owner": None,
    },
    "09_Infrastructure/services": {
        "description": "Servicios y aplicaciones desplegadas (manifiesto §mapa de clasificación). Sin owner exclusivo: la sugiere vault_migrate_docs en su informe y la escribe el flujo agéntico vía vault_write",
        "owner": None,
    },
    # ── 10_Migrated ─────────────────────────────────────────────────────────
    "10_Migrated/direct": {
        "description": "Documentación externa migrada con relación técnica directa al proyecto (vault_migrate_docs §fases)",
        "owner": "vault_migrate_docs",
    },
    "10_Migrated/indirect": {
        "description": "Documentación externa migrada con relación técnica indirecta (vault_migrate_docs §fases)",
        "owner": "vault_migrate_docs",
    },
    "10_Migrated/excluded": {
        "description": "Documentación externa sin relación técnica ni de dominio: stub conservado como llegó (AP-73; manifiesto §clasificación)",
        "owner": "vault_migrate_docs",
    },
    # ── 12_Bibliography ─────────────────────────────────────────────────────
    "12_Bibliography/web": {
        "description": "Referencias web: artículos, blog posts, documentación online",
        "owner": "vault_bibliography_save",
    },
    "12_Bibliography/papers": {
        "description": "Papers académicos y técnicos",
        "owner": "vault_bibliography_save",
    },
    "12_Bibliography/docs": {
        "description": "Documentación oficial de herramientas y frameworks",
        "owner": "vault_bibliography_save",
    },
    "12_Bibliography/apis": {
        "description": "Referencias de APIs y especificaciones de interfaces",
        "owner": "vault_bibliography_save",
    },
    "12_Bibliography/books": {
        "description": "Libros técnicos consultados",
        "owner": "vault_bibliography_save",
    },
    # ── 13_Flows ────────────────────────────────────────────────────────────
    "13_Flows/workflow": {
        "description": "Flujos de trabajo y procesos de negocio. Compartida: vault_flow_save y el onboarding que documenta el proyecto",
        "owner": None,
    },
    "13_Flows/pipeline": {
        "description": "Pipelines de CI/CD, datos o procesamiento. Compartida: vault_flow_save y el onboarding que documenta el proyecto",
        "owner": None,
    },
    "13_Flows/lifecycle": {
        "description": "Ciclos de vida de entidades, tickets o deploys",
        "owner": "vault_flow_save",
    },
    "13_Flows/dataflow": {
        "description": "Flujos de datos entre componentes o servicios",
        "owner": "vault_flow_save",
    },
    # ── 15_Tests ────────────────────────────────────────────────────────────
    "15_Tests/unit": {
        "description": "Tests unitarios por módulo o función. Compartida: vault_test_save y el onboarding que documenta el proyecto",
        "owner": None,
    },
    "15_Tests/integration": {
        "description": "Tests de integración entre componentes. Compartida: vault_test_save y el onboarding que documenta el proyecto",
        "owner": None,
    },
    "15_Tests/e2e": {
        "description": "Tests end-to-end sobre flujos completos. Compartida: vault_test_save y el onboarding que documenta el proyecto",
        "owner": None,
    },
    "15_Tests/performance": {
        "description": "Tests de rendimiento, carga y estrés. Compartida: vault_test_save y el onboarding que documenta el proyecto",
        "owner": None,
    },
    "15_Tests/security": {
        "description": "Tests de seguridad y penetración. Compartida: vault_test_save y el onboarding que documenta el proyecto",
        "owner": None,
    },
    "15_Tests/acceptance": {
        "description": "Tests de aceptación con criterios de usuario. Compartida: vault_test_save y el onboarding que documenta el proyecto",
        "owner": None,
    },
    "15_Tests/qa": {
        "description": "Configuración QA y quality gates del proyecto que el onboarding documenta",
        "owner": "vault_onboard",
    },
    # ── 16_AI_Governance ────────────────────────────────────────────────────
    "16_AI_Governance/decisions": {
        "description": "Decisiones formales de agentes IA con trazabilidad ISO 42001",
        "owner": "vault_ai_decision",
    },
    # ── 17_Preferences ──────────────────────────────────────────────────────
    # Preferencias = contexto estable, no conocimiento del dominio. Van
    # separadas de 07_Knowledge porque su ciclo de vida es distinto: una
    # preferencia se revoca, no se corrige, y el agente debe poder cargarlas
    # todas sin arrastrar el resto de la base de conocimiento.
    "17_Preferences/workflow": {
        "description": "Cómo quiere el usuario que se trabaje: flujo, ritmo, qué confirmar antes de actuar",
        "owner": "vault_preferences",
    },
    "17_Preferences/style": {
        "description": "Estilo de comunicación y de código: idioma, tono, formato, convenciones",
        "owner": "vault_preferences",
    },
    "17_Preferences/tooling": {
        "description": "Herramientas, lenguajes y librerías preferidas o vetadas",
        "owner": "vault_preferences",
    },
    "17_Preferences/constraints": {
        "description": "Restricciones duras: qué no se debe tocar, mover, borrar o propagar",
        "owner": "vault_preferences",
    },
    "17_Preferences/domain": {
        "description": "Preferencias específicas de un proyecto o dominio concreto",
        "owner": "vault_preferences",
    },
    # ── 18_Bugs ─────────────────────────────────────────────────────────────
    # El ciclo del defecto es el que estaba disperso: el síntoma acababa en
    # 02_Observability/errors, la causa en 07_Knowledge y la corrección en
    # 03_Decisions, sin nada que las uniera. Separadas por fase, la relación
    # entre ellas es explícita en vez de quedar en la cabeza de quien la vio.
    "18_Bugs/open": {
        "description": "Defectos reproducidos y sin corregir, con síntoma y pasos de reproducción",
        "owner": "vault_bug_save",
    },
    "18_Bugs/root-causes": {
        "description": "Causa raíz de un defecto, enlazada al bug que la manifestó (ISO/IEC 25010)",
        "owner": "vault_bug_save",
    },
    "18_Bugs/fixed": {
        "description": "Defectos corregidos y verificados, con la corrección y su evidencia",
        "owner": "vault_bug_save",
    },
    # ── 19_Audits ───────────────────────────────────────────────────────────
    # La bitácora. `vocabulary` es la pieza que faltaba: un registro append-only
    # de cada término introducido, con quién lo introdujo y cuándo. Sin él, el
    # vocabulario del vault vive solo en la sesión que lo escribió — y medido
    # sobre 17 vaults, la tasa de invención de tags no bajó en tres meses.
    "19_Audits/vocabulary": {
        "description": "Registro append-only de términos: qué entró, cuándo, quién y a qué sucede",
        "owner": "vault_tags",
    },
    "19_Audits/runs": {
        "description": "Resultados de auditorías ejecutadas: normas, calidad, grafo, seguridad (ISO 9001 §9.2)",
        "owner": "vault_audit",
    },
    "19_Audits/findings": {
        "description": "Hallazgos que exigen acción, con norma incumplida y estado de resolución",
        "owner": "vault_audit",
    },
    # ── 20_Quarantine ───────────────────────────────────────────────────────
    "20_Quarantine/unclassified": {
        "description": "Notas sin sección determinable: se retienen hasta que haya criterio, no se borran",
        "owner": "vault_quarantine",
    },
    "20_Quarantine/suspicious": {
        "description": "Contenido que disparó el pre-vuelo anti-poisoning (POISON-01..05) y no se ha revisado",
        "owner": "vault_quarantine",
    },
    "20_Quarantine/duplicates": {
        "description": "Candidatas a duplicado pendientes de decidir cuál es la canónica (PAT-1)",
        "owner": "vault_quarantine",
    },
    # ── 21_QA ───────────────────────────────────────────────────────────────
    "21_QA/test-plans": {
        "description": "Planes de prueba y estrategia de testing (ISO 29119-1)",
        "owner": "vault_qa_save",
    },
    "21_QA/metrics": {
        "description": "KPIs y métricas de calidad: defect-rate, coverage, MTTR, pass-rate (ISO 25010)",
        "owner": "vault_qa_save",
    },
    "21_QA/reports": {
        "description": "Reportes de calidad por sprint, release o período (QA reporting)",
        "owner": "vault_qa_save",
    },
    "21_QA/strategy": {
        "description": "Política y estrategia QA: niveles de prueba, criterios de aceptación, gates",
        "owner": "vault_qa_save",
    },
    # ── 02_Observability/qa ───────────────────────────────────────────────
    # Dashboard de calidad operacional: se genera desde vault_quality_check
    # y vault_test_runner, no se escribe a mano.
    "02_Observability/qa": {
        "description": "Dashboard de calidad operacional: healthScore, coverage, defect-rate y SLO compliance (ISO 9001 §9.1)",
        "owner": "vault_quality_check",
    },
}

# ──────────────────────────────────────────────────────────────────────────────
# Helpers — acceso tipado para cada consumidor
# ──────────────────────────────────────────────────────────────────────────────

# Índices derivados — construidos una sola vez al importar el módulo
_SECTION_BY_FOLDER: Dict[str, Dict] = {s["folder"]: s for s in SECTIONS}

ORDERED_SECTIONS: List[str] = [s["folder"] for s in SECTIONS]

#: Secciones estructurales que nunca pueden deshabilitarse en un vault:
#: `00_System` aloja metadatos, versión y `secciones.json`; `99_Index` aloja
#: los índices derivados (`search-index.json`, `graph.json`, `index.md`).
SECCIONES_OBLIGATORIAS = frozenset({"00_System", "99_Index"})

#: Presets opt-in de secciones estándar para `vault_init --sections-preset`.
#: `"completo"` coincide con el comportamiento histórico por defecto (DN-09).
PRESETS_SECCIONES: Dict[str, tuple] = {
    "completo": tuple(ORDERED_SECTIONS),
    "minimo": (
        "00_System",
        "01_Projects",
        "03_Decisions",
        "07_Knowledge",
        "99_Index",
    ),
    "infraestructura": (
        "00_System",
        "03_Decisions",
        "07_Knowledge",
        "08_Runbooks",
        "09_Infrastructure",
        "99_Index",
    ),
}


def standard_folders(raiz: Optional[Path] = None) -> List[str]:
    """Lista de carpetas estándar del vault.

    Sin ``raiz`` devuelve todas las del estándar (retrocompatible). Con ``raiz``
    excluye las declaradas en ``disabled_standard`` de ``00_System/secciones.json``.
    """
    if raiz is None:
        return [s["folder"] for s in SECTIONS]
    deshabilitadas = set(leer_secciones_deshabilitadas(raiz))
    return [s["folder"] for s in SECTIONS if s["folder"] not in deshabilitadas]


def runtime_seed_projection() -> Dict[str, object]:
    """Proyección mínima para crear un runtime desde el paquete instalado.

    ``SECTIONS`` sigue siendo la autoridad editorial. El wheel sólo transporta
    una proyección JSON comprobable de sus nombres y de la versión vigente; no
    duplica el registro ni necesita importar ``scripts/`` al ejecutarse en un
    consumidor.
    """
    from vault_version import CURRENT_VERSION

    return {
        "schema": 1,
        "standard_version": CURRENT_VERSION,
        "sections": standard_folders(),
    }


def section_name(folder: str) -> str:
    """Nombre corto de una sección (para tablas en master index)."""
    sec = _SECTION_BY_FOLDER.get(folder.split("/")[0])
    return sec["name"] if sec else folder


def section_description(folder: str, raiz: Optional[Path] = None) -> str:
    """Descripción de una sección raíz o subcarpeta.

    Busca primero en SUBFOLDERS (descripción específica), luego en SECTIONS
    (descripción del padre). Fallback: 'Subcarpeta de {parent}'.

    Con `raiz`, una sección propia aporta la `description` que declara en
    `secciones.json` (`vault_section --add --description`), o una que dice lo
    que es si no declara ninguna. Hasta v41.2 caía al fallback y una sección
    raíz salía como «Subcarpeta de 22_Scripts» en su índice y en el maestro.
    Sin `raiz`, solo cuentan las del estándar, como en `section_types`.
    """
    folder_key = folder.replace("\\", "/")
    if folder_key in SUBFOLDERS:
        return SUBFOLDERS[folder_key]["description"]
    top = folder_key.split("/")[0]
    sec = _SECTION_BY_FOLDER.get(top)
    if sec:
        return sec["description"]
    if raiz is not None:
        propia = next((s for s in leer_secciones_propias(raiz) if s["folder"] == top), None)
        if propia:
            return (propia.get("description")
                    or f"Sección propia del vault (documentación: {propia['documentacion']})")
    return f"Subcarpeta de {top}"


def section_tool_hint(folder: str) -> Optional[str]:
    """Comando sugerido para poblar una sección vacía."""
    top = folder.replace("\\", "/").split("/")[0]
    sec = _SECTION_BY_FOLDER.get(top)
    return sec["tool_hint"] if sec else None


def comando_de_tool(receta: str) -> str:
    """La receta `vault_x --flag ...` en la forma que corre donde se ejecuta.

    Hasta v40.35 cada consumidor anteponía `python scripts/` a mano, y la nota
    de comandos que se reparte a cada vault la publicaba también en la wheel,
    donde `scripts/` no existe. Instalado, las tools viven en
    `vault_toolkit/_impl/` y la forma que corre es `vault run`.

    Lo decide el directorio del programa (`vault_grafo_import.DIRECTORIO`) y no
    el de este fichero: hasta el 2026-10-16 vivía en `scripts/` y eran el
    mismo, pero desde `vault/kernel/` su directorio nunca se llama `_impl`.
    """
    tool, _, args = receta.strip().partition(" ")
    if corre_instalado():
        return f"vault run {tool} {args}".rstrip()
    return f"python scripts/{tool}.py {args}".rstrip()


def corre_instalado() -> bool:
    """¿Corre el producto instalado (wheel) y no un checkout del repositorio?

    El único criterio de «checkout o wheel» para lo que se le muestra a quien
    usa la tool: `comando_de_tool` lo usa para el comando y `vault_errors`
    para que `recovery.docs` apunte a algo que exista (QA-PORT-13, 2026-11-17).
    H-15: import perezoso de `vault_grafo_import` para que `vault.kernel.*`
    sea importable como hoja pura sin exigir `scripts/` en `sys.path`.
    """
    try:
        import vault_grafo_import

        return vault_grafo_import.DIRECTORIO.name == "_impl"
    except ImportError:
        import importlib.util

        return importlib.util.find_spec("vault_toolkit._impl") is not None


def es_andamio(texto: str) -> bool:
    """¿Es una nota andamio de `vault_init` (primer), y no contenido real?

    La condición estaba copiada literal en tres sitios de `vault_audit`, con el
    valor `"primer"` escrito a mano en cada uno. Aquí es `SCAFFOLD_TYPE`, que es
    también lo que `type_misfiled_in` exceptúa: si los dos criterios se separan,
    el andamio queda exento en un sitio y penalizado en el otro.

    Sigue siendo una comprobación por subcadena, no por frontmatter, y por eso
    una nota que *hable* de andamios cuenta como andamio. Se conserva tal cual
    —cambiarlo alteraría qué notas se excluyen de tres auditorías distintas—
    pero queda anotado en un solo sitio en vez de invisible en tres.
    """
    return "scaffold: true" in texto or f"type: {SCAFFOLD_TYPE}" in texto


def es_artefacto_derivado(ruta_relativa: str) -> bool:
    """¿Lo escribe una tool como salida, en vez de ser una nota del vault?

    Dos criterios, no uno: el `index.md` de cualquier sección entra por nombre
    —hay veintidós y no se enumeran— y los demás por declaración explícita en
    `DERIVED_ARTIFACTS`. Acepta separador Windows porque quien llama suele venir
    de `relative_to()`.
    """
    rel = ruta_relativa.replace("\\", "/")
    return rel.rsplit("/", 1)[-1].lower() == "index.md" or rel in DERIVED_ARTIFACTS


# ──────────────────────────────────────────────────────────────────────────────
# Secciones propias — las que declara un vault, no el estándar
# ──────────────────────────────────────────────────────────────────────────────
#
# Un vault vivo necesita a veces una sección que el estándar no tiene (`/ans`
# guarda `scripts/` en la raíz). Hasta v41.1 la única salida era CN-02: o la
# carpeta encajaba en una de las 23 secciones o era una violación. Una sección
# propia se **declara** en el vault —no en este fichero, que es del estándar—
# y desde ese momento cuenta como sección para el contrato, el audit y los
# índices. Lo que no se declara sigue siendo CN-02.
#
# El fichero lo escribe `vault_section`; este módulo solo lo lee y valida. No
# importa `vault_io` (ver cabecera), así que la raíz se pasa como argumento.

#: Dónde declara un vault sus secciones propias, relativo a su raíz.
SECCIONES_PROPIAS_RUTA = "00_System/secciones.json"

#: Números libres para secciones propias: del primero que el estándar no usa
#: (22, tras `21_QA`) al anterior a `99_Index`. Una sección nueva del estándar
#: tomaría el siguiente número libre *del estándar*, así que el rango se deriva
#: del registro en vez de escribirse.
NUMEROS_PROPIOS = (
    max(int(f[:2]) for f in ORDERED_SECTIONS if f != "99_Index") + 1,
    int("99_Index"[:2]) - 1,
)

#: Estado de una sección propia. `retirada` no se borra (no-derogación): sus
#: notas siguen siendo de sección y `superseded_by` dice adónde va lo nuevo.
ESTADOS_DE_SECCION = ("activa", "retirada")

_NOMBRE_DE_SECCION = re.compile(r"^(\d{2})_[A-Za-z][A-Za-z0-9_]*$")


_TIPO_DE_NOTA = re.compile(r"^[a-z][a-z0-9_-]*$")


def motivo_de_tipos_invalidos(tipos) -> Optional[str]:
    """Por qué `tipos` no vale como lista de tipos de una sección propia; None si vale.

    Es el equivalente propio de `SECTION_TYPES[seccion]`: el primero es el que
    el write path escribe cuando la nota no trae `type`. Una cadena suelta no
    se acepta como lista de un elemento, porque `"script"` iterado son seis.
    """
    if not isinstance(tipos, list) or not tipos:
        return "'tipos' debe ser una lista no vacía"
    malos = [t for t in tipos if not isinstance(t, str) or not _TIPO_DE_NOTA.match(t)]
    if malos:
        return (f"'tipos' {malos!r}: cada tipo va en minúsculas, empieza por letra "
                "y solo lleva letras, cifras, '-' o '_'")
    return None


def motivo_de_nombre_invalido(carpeta: str) -> Optional[str]:
    """Por qué `carpeta` no puede ser una sección propia; None si puede."""
    m = _NOMBRE_DE_SECCION.match(carpeta or "")
    if not m:
        return "el nombre debe ser NN_Nombre: dos cifras, guion bajo y letras, cifras o guiones bajos"
    numero = int(m.group(1))
    if not NUMEROS_PROPIOS[0] <= numero <= NUMEROS_PROPIOS[1]:
        return (f"el número {numero:02d} no está libre: las secciones propias van del "
                f"{NUMEROS_PROPIOS[0]:02d} al {NUMEROS_PROPIOS[1]:02d}")
    if carpeta in ORDERED_SECTIONS:
        return "ya es una sección del estándar"
    return None


def _leer_json_secciones(raiz: Path) -> Optional[Dict]:
    """Lee y parsea `00_System/secciones.json`; `None` si no existe, `ValueError` si está roto."""
    ruta = Path(raiz) / SECCIONES_PROPIAS_RUTA
    if not ruta.is_file():
        return None
    try:
        datos = json.loads(ruta.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as e:
        raise ValueError(f"{SECCIONES_PROPIAS_RUTA} no se puede leer: {e}") from e
    if not isinstance(datos, dict):
        raise ValueError(f"{SECCIONES_PROPIAS_RUTA}: el contenido raíz debe ser un objeto JSON")
    return datos


def leer_secciones_deshabilitadas(raiz: Path) -> List[str]:
    """Secciones estándar deshabilitadas para escritura/bootstrap en el vault de `raiz`.

    Campo opcional `disabled_standard` dentro de `00_System/secciones.json`
    (retrocompatible con registros v1 sin esa clave). Falla en voz alta
    (`ValueError`) si el fichero es ilegible, si `disabled_standard` no es una
    lista de nombres de `ORDERED_SECTIONS` o si intenta deshabilitar una sección
    obligatoria (`00_System`, `99_Index`).
    """
    datos = _leer_json_secciones(raiz)
    if datos is None or "disabled_standard" not in datos:
        return []
    deshabilitadas = datos.get("disabled_standard")
    if not isinstance(deshabilitadas, list):
        raise ValueError(
            f"{SECCIONES_PROPIAS_RUTA}: 'disabled_standard' debe ser una lista"
        )
    resultado: List[str] = []
    vistas = set()
    for carpeta in deshabilitadas:
        if not isinstance(carpeta, str) or carpeta not in ORDERED_SECTIONS:
            raise ValueError(
                f"{SECCIONES_PROPIAS_RUTA}: 'disabled_standard' contiene "
                f"{carpeta!r}, que no es una sección estándar"
            )
        if carpeta in SECCIONES_OBLIGATORIAS:
            raise ValueError(
                f"{SECCIONES_PROPIAS_RUTA}: {carpeta!r} es obligatoria y no "
                "puede deshabilitarse"
            )
        if carpeta not in vistas:
            vistas.add(carpeta)
            resultado.append(carpeta)
    return sorted(resultado)


def leer_secciones_propias(raiz: Path) -> List[Dict[str, Optional[str]]]:
    """Las secciones propias declaradas en el vault de `raiz`, en orden de número.

    Sin fichero devuelve `[]`: un vault sin secciones propias es lo normal. Un
    fichero que existe y no se puede leer, o una entrada inválida, **lanza
    ValueError**: devolver `[]` ahí sería decir «no hay secciones propias» de un
    vault que sí las declaró, y cada nota suya pasaría a violar CN-02 sin que
    nadie supiera por qué (AP-51).
    """
    datos = _leer_json_secciones(raiz)
    if datos is None:
        return []
    # Validar también `disabled_standard` si está presente (fail-closed).
    if "disabled_standard" in datos:
        leer_secciones_deshabilitadas(raiz)
    secciones = datos.get("secciones")
    if not isinstance(secciones, list):
        raise ValueError(f"{SECCIONES_PROPIAS_RUTA}: falta la lista 'secciones'")
    vistas = set()
    for s in secciones:
        carpeta = s.get("folder") if isinstance(s, dict) else None
        motivo = motivo_de_nombre_invalido(carpeta)
        if motivo:
            raise ValueError(f"{SECCIONES_PROPIAS_RUTA}: {carpeta!r} — {motivo}")
        if carpeta in vistas or carpeta[:2] in {v[:2] for v in vistas}:
            raise ValueError(f"{SECCIONES_PROPIAS_RUTA}: {carpeta!r} repite número o nombre")
        vistas.add(carpeta)
        if s.get("documentacion") not in DOCUMENTACION_CLASES:
            raise ValueError(f"{SECCIONES_PROPIAS_RUTA}: {carpeta!r} — 'documentacion' "
                             f"debe ser una de {', '.join(DOCUMENTACION_CLASES)}")
        if "tipos" in s:
            motivo = motivo_de_tipos_invalidos(s["tipos"])
            if motivo:
                raise ValueError(f"{SECCIONES_PROPIAS_RUTA}: {carpeta!r} — {motivo}")
        if s.get("status", "activa") not in ESTADOS_DE_SECCION:
            raise ValueError(f"{SECCIONES_PROPIAS_RUTA}: {carpeta!r} — 'status' debe ser "
                             f"una de {', '.join(ESTADOS_DE_SECCION)}")
    return sorted(secciones, key=lambda s: s["folder"])


#: `{ruta de secciones.json: (firma, secciones)}`. El contrato pregunta por
#: cada nota y releer el JSON miles de veces por recorrido no compra nada; la
#: firma (mtime y tamaño) invalida la entrada en cuanto `vault_section` escribe.
_SECCIONES_LEIDAS: Dict[str, tuple] = {}


def secciones_del_vault(raiz: Path) -> List[str]:
    """Las del estándar más las propias declaradas (activas y retiradas), en orden.

    Las retiradas y las estándar deshabilitadas siguen contando aquí: sus notas
    existentes en disco nunca pierden identidad de sección ni desaparecen de la
    búsqueda o el grafo (no-derogación, DN-02). Para conocer qué secciones
    admiten escritura nueva usa `secciones_activas_del_vault` o
    `motivo_de_destino_invalido`. Un fichero roto no se cachea: lanza cada vez.
    """
    ruta = Path(raiz) / SECCIONES_PROPIAS_RUTA
    try:
        st = ruta.stat()
        firma = (st.st_mtime_ns, st.st_size)
    except OSError:
        firma = None
    previa = _SECCIONES_LEIDAS.get(str(ruta))
    if previa is not None and previa[0] == firma:
        return list(previa[1])
    secciones = sorted(ORDERED_SECTIONS + [s["folder"] for s in leer_secciones_propias(raiz)])
    _SECCIONES_LEIDAS[str(ruta)] = (firma, tuple(secciones))
    return secciones


def secciones_activas_del_vault(raiz: Path) -> List[str]:
    """Secciones habilitadas del vault (estándar activas + propias activas), en orden."""
    deshabilitadas = set(leer_secciones_deshabilitadas(raiz))
    propias_activas = [
        s["folder"]
        for s in leer_secciones_propias(raiz)
        if s.get("status", "activa") != "retirada"
    ]
    return sorted(
        [s for s in ORDERED_SECTIONS if s not in deshabilitadas] + propias_activas
    )


def es_de_seccion(ruta_relativa: str, raiz: Optional[Path] = None) -> bool:
    """¿Vive la nota dentro de una carpeta de sección del registro?

    Un `.md` de la raíz (`README.md`, `Home.md`) o de una carpeta que el
    registro no declara (`docs/`, `scripts/`) no es de ninguna sección, y el
    contrato no puede exigirle lo que decide la sección: tipo y sensibilidad.
    El criterio es la primera componente de la ruta, y solo cuenta si hay algo
    debajo: `07_Knowledge.md` en la raíz no es de `07_Knowledge/`.

    Con `raiz`, también cuentan las secciones propias que ese vault declara
    (`leer_secciones_propias`). Sin ella, solo las del estándar: quien no sabe
    de qué vault es la ruta no puede saber qué secciones declaró.
    """
    partes = ruta_relativa.replace("\\", "/").split("/")
    if len(partes) < 2:
        return False
    if partes[0] in ORDERED_SECTIONS:
        return True
    return raiz is not None and partes[0] in secciones_del_vault(raiz)


def motivo_de_destino_invalido(folder: str, raiz: Path, nueva: bool = True) -> Optional[str]:
    """Por qué `folder` no admite la nota en el vault de `raiz`; None si la admite (CN-02).

    Son destino las secciones del estándar habilitadas y las propias que el vault
    declara. Una sección estándar **deshabilitada** o una propia **retirada** no
    admiten notas nuevas, pero sí actualizar las que ya tienen: siguen siendo de
    sección (`secciones_del_vault`, DN-02). Un registro de secciones ilegible
    lanza ValueError, como `leer_secciones_propias`.
    """
    seccion = (folder or "").replace("\\", "/").strip("/").split("/")[0]
    if not seccion:
        return "la raíz del vault no es una sección (AP-15)"
    if seccion in ORDERED_SECTIONS:
        if nueva:
            try:
                deshabilitadas = leer_secciones_deshabilitadas(raiz)
            except ValueError:  # silencio: default
                # Contrato existente (test_secciones_propias_consumidores):
                # un `secciones.json` roto bloquea secciones propias y falla en
                # `vault_section`/`secciones_del_vault`, pero no impide escribir
                # en una sección del estándar.
                return None
            if seccion in deshabilitadas:
                return (
                    f"la sección estándar {seccion!r} está deshabilitada en "
                    f"{SECCIONES_PROPIAS_RUTA} y no admite notas nuevas; reactívala "
                    f"con vault_section --enable {seccion}"
                )
        return None
    propia = next((s for s in leer_secciones_propias(raiz) if s["folder"] == seccion), None)
    if propia is None:
        return (f"{seccion!r} no es una sección del estándar ni una sección propia "
                f"declarada en {SECCIONES_PROPIAS_RUTA}")
    if nueva and propia.get("status", "activa") == "retirada":
        sustituta = propia.get("superseded_by")
        return (f"la sección propia {seccion!r} está retirada y no admite notas nuevas"
                + (f"; lo nuevo va a {sustituta!r}" if sustituta else ""))
    return None


def section_documentacion(folder: str) -> str:
    """Clase de documento de una sección (ver `DOCUMENTACION_CLASES`); "" si no es sección."""
    top = folder.replace("\\", "/").split("/")[0]
    return SECTION_DOCUMENTACION.get(top, ("", ""))[0]


def section_default_type(folder: str, raiz: Optional[Path] = None) -> str:
    """El `type:` que el write path escribe para una sección ("" si no aplica).

    Existía como cuarta copia dentro de `vault_write`, y esa copia ya se había
    quedado corta una vez: las cuatro secciones nuevas faltaban, así que una
    nota escrita ahí salía sin `type:` y `vault_audit` la reprobaba — el
    estándar suspendiendo lo que su propio write path acababa de escribir.
    """
    tipos = section_types(folder, raiz)
    return tipos[0] if tipos else ""


def tipo_por_carpeta(folder: str, raiz: Optional[Path] = None) -> str:
    """El `type:` que corresponde a una carpeta, partiendo la ruta en su raíz.

    Vivía en `vault_write` y `vault_onboard` lo importaba de allí: un contexto
    (ciclo de vida) entraba al write path (autoría) solo para conocer un dato
    del registro. El dato ya era del registro —`section_default_type`—, así que
    el envoltorio se muda aquí y el cruce desaparece por inversión, no por
    declararlo en una lista.
    """
    if not folder:
        return ""
    top = folder.split("/")[0].split("\\")[0]
    return section_default_type(top, raiz)


def section_types(folder: str, raiz: Optional[Path] = None) -> tuple:
    """Tipos canónicos de una sección. Vacío si la sección no está registrada.

    Con `raiz`, una sección propia aporta los `tipos` que declara en
    `secciones.json` (vacío si no declara ninguno). Sin ella, solo cuentan las
    del estándar, por la misma razón que en `es_de_seccion`.
    """
    top = folder.replace("\\", "/").split("/")[0]
    if top in SECTION_TYPES or raiz is None:
        return SECTION_TYPES.get(top, ())
    propia = next((s for s in leer_secciones_propias(raiz) if s["folder"] == top), None)
    return tuple(propia.get("tipos") or ()) if propia else ()


def sections_for_type(note_type: str) -> List[str]:
    """Secciones donde ese tipo es canónico. Vacío si no lo es en ninguna.

    Vacío significa "tipo nuevo", no "tipo inválido": el vocabulario es abierto
    (AP-39) y quien consulta esto debe tratarlo como ausencia de señal.
    """
    t = (note_type or "").strip().lower()
    return [f for f, tipos in SECTION_TYPES.items() if t in tipos] if t else []


def type_misfiled_in(folder: str, note_type: str, raiz: Optional[Path] = None) -> List[str]:
    """Secciones a las que ese tipo pertenece, si NO pertenece a `folder`.

    Es la única señal que se puede dar sin cerrar el vocabulario: un tipo
    desconocido devuelve [] (no es un hallazgo), y uno canónico de otra sección
    devuelve dónde debería estar. Quien mide con equivalencia exacta contra un
    tipo único por sección penaliza a las tools del propio estándar (AP-44).
    """
    t = (note_type or "").strip().lower()
    if not t or t == SCAFFOLD_TYPE:
        return []
    top = folder.replace("\\", "/").split("/")[0]
    if t in section_types(top, raiz):
        return []
    return [s for s in sections_for_type(t) if s != top]


def folder_owner(folder: str) -> Optional[str]:
    """Retorna el tool owner de un subfolder, o None si no está registrado."""
    return SUBFOLDERS.get(folder.replace("\\", "/"), {}).get("owner")


def assert_folder_owner(tool_name: str, folder: str) -> None:
    """Lanza ValueError si otro tool ya declara ownership del folder.

    Llamar desde el FOLDER de cada tool para detectar colisiones en import time.
    No falla si el folder no está en el registro (sección raíz compartida es válida).
    """
    owner = folder_owner(folder)
    if owner is not None and owner != tool_name:
        raise ValueError(
            f"Conflicto de ownership: '{tool_name}' intenta escribir en '{folder}' "
            f"que pertenece a '{owner}'. Registrar un subfolder exclusivo en vault_registry.py."
        )


def check_folder_collisions() -> List[Dict[str, str]]:
    """Detecta todos los conflictos de ownership. Usado por vault_spec_validate."""
    seen: Dict[str, str] = {}
    conflicts = []
    for folder, meta in SUBFOLDERS.items():
        owner = meta.get("owner") or ""
        if not owner:
            continue
        if folder in seen and seen[folder] != owner:
            conflicts.append(
                {
                    "folder": folder,
                    "owner_a": seen[folder],
                    "owner_b": owner,
                }
            )
        else:
            seen[folder] = owner
    return conflicts
