"""Hoja canónica de clasificación de tools del estándar."""

from typing import Any, Dict

NATURALEZAS: Dict[str, Dict[str, Any]] = {
    "construccion": {
        "titulo": "Construcción y diseño del vault",
        "actua_sobre": "la estructura: carpetas, índices, ubicación y forma del vault",
        "distincion": (
            "Le da forma al continente, no al contenido. Si la tool decide **dónde** "
            "vive una nota o qué carpetas existen, es construcción aunque acabe "
            "escribiendo markdown."
        ),
        "tools": [
            "vault_folder_registry", "vault_init", "vault_master_index",
            "vault_merge", "vault_migrate_docs", "vault_migrate_rollback",
            "vault_move", "vault_onboard", "vault_reindex", "vault_sanacion",
            "vault_sdd_init", "vault_section", "vault_section_index",
            "vault_standard_upgrade",
        ],
    },
    "documentacion": {
        "titulo": "Documentación",
        "actua_sobre": "el contenido: lo que la nota dice",
        "distincion": (
            "Captura conocimiento en notas. Si la tool decide **qué dice** una nota "
            "y no dónde vive, es documentación. Es la capacidad de memoria "
            "propiamente dicha: sin estas tools el vault sería un esqueleto vacío."
        ),
        "tools": [
            "vault_ai_decision", "vault_append", "vault_bibliography_save",
            "vault_bug_save", "vault_change_log", "vault_code_map",
            "vault_code_module", "vault_code_relation", "vault_diagram_export",
            "vault_diagram_save", "vault_env_matrix", "vault_env_save",
            "vault_flow_save", "vault_incident_save", "vault_infra_map",
            "vault_infra_save", "vault_ingest", "vault_knowledge_save",
            "vault_log_error", "vault_ncr_save", "vault_pattern_save",
            "vault_privacy_save", "vault_project", "vault_project_overview", "vault_project_status",
            "vault_ronda",
            "vault_relation_add", "vault_release_save", "vault_requirement_save",
            "vault_risk_save", "vault_runbook_log", "vault_runbook_save",
            "vault_slo_save", "vault_test_save", "vault_timeline", "vault_write",
        ],
    },
    "custodia": {
        "titulo": "Custodia",
        "actua_sobre": "lo ya escrito: corrección, integridad y durabilidad",
        "distincion": (
            "No decide qué dice ni dónde vive: comprueba que siga siendo cierto y "
            "recuperable. Audits, validadores, auto-fixes, backups y cuarentena. "
            "Meterlas en construcción —porque «arreglan»— o en documentación "
            "—porque «escriben»— es lo que hace que un agente llame a un auto-fix "
            "cuando quería capturar contenido."
        ),
        "tools": [
            "vault_audit", "vault_backup", "vault_backup_base64",
            "vault_backup_list", "vault_code_review", "vault_code_sync", "vault_code_tag", "vault_delta",
            "vault_delete", "vault_drift_detect", "vault_fix_brackets",
            "vault_frontmatter_heal", "vault_frontmatter_completar", "vault_fuente_unica",
            "vault_supersede",
            "vault_fundamentals",
            "vault_gobernanza", "vault_graph_fix", "vault_graph_inspect",
            "vault_graph_merge", "vault_history_compact", "vault_mermaid_check",
            "vault_propagate", "vault_quality_check", "vault_quality_dashboard",
            "vault_quarantine", "vault_qa_save", "vault_restore",
            "vault_restore_base64", "vault_security_scan", "vault_tags",
            "vault_undo", "vault_validate",
        ],
    },
    "consulta": {
        "titulo": "Consulta",
        "actua_sobre": "nada — devuelve lo que ya hay",
        "distincion": (
            "Sin superficie de escritura sobre las notas. Es la única naturaleza que "
            "se puede correr sobre un vault ajeno sin pedir permiso, y por eso "
            "conviene tenerla nombrada y no deducida (regla 7)."
        ),
        "tools": [
            "vault_arquitectura_en", "vault_context_pack", "vault_code_query", "vault_diff", "vault_graph", "vault_infografia",
            "vault_impact", "vault_knowledge_get", "vault_list",
            "vault_model_profile", "vault_pattern_list", "vault_preferences", "vault_query_parse",
            "vault_read", "vault_search", "vault_subgraph", "vault_token_counter",
            "vault_token_service", "vault_tokens",
        ],
    },
    "meta_estandar": {
        "titulo": "Meta-estándar",
        "actua_sobre": "este repositorio, no el vault de nadie",
        "distincion": (
            "No abre ningún vault de usuario. Miden que el estándar cumpla lo que "
            "publica. Coincide exactamente con la capacidad `gobernanza_del_estandar`, "
            "y `check()` lo exige: si un día divergen, una de las dos clasificaciones "
            "está mintiendo."
        ),
        "tools": [
            "vault_arch", "vault_blame_audit", "vault_blueprint",
            "vault_changelog_check", "vault_doc_counts",
            "vault_doc_staleness", "vault_doc_sync", "vault_error_contract",
            "vault_foreign_check", "vault_gate", "vault_noop_audit",
            "vault_norms", "vault_norms_coherence", "vault_criterios",
            "vault_ciclos", "vault_kernel", "vault_excepcion_declarada",
            "vault_silencio",
            "vault_recursos", "vault_clones",
            # AP-68: vigila que el git que el toolkit ejecuta pase por su
            # dueño y con verbo declarado. No abre ningún vault; lo que
            # mide es este repositorio y los procesos que lanza.
            "vault_procesos_git",
            # AP-69: mide cómo están escritos los tests de este repo. No abre
            # ningún vault ni se instala con la wheel.
            "vault_tests_higiene",
            # v40.31. Meta-estándar con un matiz que ninguna otra de esta lista
            # tiene: las demás miden el repo contra sus propios registros, y
            # esta lo mide contra lo que le promete a quien lo instala.
            "vault_produccion",
            # Publica el contrato de nota como JSON Schema por versión en
            # schemas/ del repo; no abre el vault de nadie.
            "vault_esquema",
            # Mide el proceso y el producto de este repo; no abre ningún vault.
            "vault_metricas",
            "vault_servicio",
            # AP-42: ejecuta el ejemplo de cada tool una vez contra copia.
            "vault_smoke", "vault_voice",
            # Ejercita TODAS las líneas del ejemplo y mide idempotencia, paridad
            # CLI↔MCP y degradación: es el paso que sigue al smoke (v41.11).
            "vault_toolkit_audit",
            # v40.34. Infraestructura de mantenimiento del propio estándar:
            # regenera los artefactos derivados en el orden correcto.
            "vault_fix_all",
        ],
    },
}

#: G-10 (2026-11-29). Detectores de normas que ninguna puerta, CI ni
#: `vault_audit` ejecuta, con el motivo. No es una exención: es la decisión
#: escrita de que corren **a demanda**, porque miden el vault de un usuario
#: (o un proyecto enlazado) y la puerta de este repo no abre vaults ajenos.
#: La puerta es `tests/test_detectores_a_demanda.py`: un detector nuevo que
#: nadie ejecuta tiene que aparecer aquí, y uno que ya ejecuta una puerta, no.
DETECTORES_A_DEMANDA: Dict[str, str] = {
    "vault_code_sync": "contrasta código y notas de un proyecto enlazado; sin proyecto no hay qué medir",
    "vault_delta": "mide contra el snapshot SP-03 que toma la propia operación en lote",
    "vault_foreign_check": "inspecciona un vault ajeno antes de sanarlo (vault_sanacion)",
    "vault_graph_merge": "fusiona grafos tras exportar diagramas; vault_audit puntúa su salida (AP-32/AP-33)",
    "vault_project": "audita los proyectos registrados del vault del usuario",
    "vault_reindex": "regenera índices al reorganizar; el desfase lo ve su propio --check",
    "vault_section_index": "reconstruye el índice de una sección al escribir en ella",
    "vault_voice": "compone la voz y la cobertura AP-43/SP-07 de una tool concreta (--tool); se consulta a mano",
}
