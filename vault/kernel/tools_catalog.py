"""Catalogo canonico de las tools del estandar (datos, no motor).

`TOOLS_CATALOG` y `GROUPS` son tablas: quien las lee no necesita el motor que
las valida. Hasta v41.28 vivian dentro de `scripts/vault_mcp_catalog.py`, y
tres consumidores de dos contextos entraban por esa tool solo para leer una
constante ? el mismo defecto que v40.27 cerro con `vault_norms_catalog`.

La forma es la de las hojas del nucleo: este modulo no importa ninguna tool y
solo depende de `vault.kernel.rutas`. Su nombre publico es
`scripts/vault_tools_catalog.py`, un alias en `sys.modules` (ADR-0002): un
`monkeypatch` sobre el alias cambia lo que ve el dueno, y no hay dos copias.

El literal `TOOLS_CATALOG` lo regenera `vault_spec_generate_catalog --write`
desde `tool-spec.json`; el resto del modulo (`GROUPS`, `VALIDATORS` y las dos
listas de politica) se escribe a mano.
"""

from typing import Any, Dict, List

from vault.kernel import rutas
from vault.kernel.rutas import cita_repo

#: La baseline de CN-05, escrita con el nombre del directorio **tomado de su
#: dueno** (`vault.kernel.rutas`): el layout del repo no se nombra a mano en
#: modulos que no son su due?o ?lo vigila `tests/test_rutas_repo.py`? y esta
#: ruta se declara como lo que es: un fichero dentro de un directorio del
#: layout, no un literal suelto.
BASELINE_DE_CLONES = (
    rutas.ruta_repo(rutas.SCRIPTS).relative_to(rutas.raiz_repo()) / "clones-baseline.json"
).as_posix()


TOOLS_CATALOG: Dict[str, Dict[str, Any]] = {
    "vault_write": {
        "name": "vault_write",
        "script": "vault_write.py",
        "group": "Core",
        "purpose": "Crea o actualiza notas con frontmatter YAML correcto. Versiona en .history/ antes de sobreescribir.",
        "params": {
            "folder": {
                "type": "string",
                "required": True,
                "description": "Ruta relativa al vault (ej: 01_Projects/mi-api)",
                "validators": ["no_absolute", "no_traversal", "within_vault"],
            },
            "title": {
                "type": "string",
                "required": True,
                "description": "Título de la nota",
                "validators": ["not_empty", "max_length:200"],
            },
            "content": {
                "type": "string",
                "required": True,
                "description": "Contenido Markdown (solo por CLI: @file:ruta lee de un archivo)",
                "validators": [
                    "min_lines:3",
                    "min_words:10",
                    "no_empty_bullets",
                    "no_path_anchored_links",
                    "no_bracket_anomalies",
                ],
            },
            "tags": {
                "type": "list",
                "required": False,
                "description": "Etiquetas separadas por espacio",
                "validators": [],
            },
            "topic": {
                "type": "list",
                "required": False,
                "description": "Tópico(s) de qué trata la nota (ADR-0020); uno fuera del vocabulario se escribe y avisa en topic_warning",
                "validators": [],
            },
            "meta": {
                "type": "json",
                "required": False,
                "description": "JSON con frontmatter adicional",
                "validators": ["valid_json"],
            },
            "shape": {
                "type": "string",
                "required": False,
                "description": "Forma documental opcional (resumen, sintesis, informe, reporte, decision, auditoria, referencia)",
                "validators": [],
            },
            "project": {
                "type": "string",
                "required": False,
                "description": "Proyecto registrado (solo 03_Decisions y 04_Sessions); sin él se deriva si el vault registra uno solo",
                "validators": [],
            },
            "meta-file": {
                "type": "string",
                "required": False,
                "description": "Ruta a archivo JSON con frontmatter adicional",
                "validators": ["file_exists", "valid_json_file"],
            },
            "adr": {
                "type": "boolean",
                "required": False,
                "description": ("Escribe un ADR en 03_Decisions con el siguiente adr-NNN libre, "
                                "en draft, y exige Contexto/Decisión/Consecuencias (AP-07)"),
                "validators": [],
            },
        },
        "guards": [
            "AP-20 (no bullets vacíos)",
            "AP-21 (no [[/note]])",
            "AP-22 (no [[]] vacíos)",
        ],
        "side_effects": [
            "Versiona en .history/",
            "Actualiza search-index.json",
            "Regenera section index",
        ],
        "example": 'python vault_write.py --folder "01_Projects/mi-api" --title "Overview" --content "@file:overview.md" --tags api backend --agent mi-agente',
        "related": ["vault_read", "vault_append", "vault_audit"],
    },
    "vault_read": {
        "name": "vault_read",
        "script": "vault_read.py",
        "group": "Core",
        "purpose": ("Lee una nota del vault por ruta relativa o por nombre "
                    "(stem o alias: el criterio con el que Obsidian resuelve; "
                    "`title:` no es clave de resolución)."),
        "params": {
            "path": {
                "type": "string",
                "required": False,
                "description": "Ruta relativa al vault (ej: 01_Projects/mi-api/overview.md)",
                "validators": ["within_vault"],
            },
        },
        "guards": [],
        "side_effects": [],
        "example": 'python vault_read.py --path "01_Projects/mi-api/overview.md"',
        "related": ["vault_write", "vault_search"],
    },
    "vault_search": {
        "name": "vault_search",
        "script": "vault_search.py",
        "group": "Core",
        "purpose": "Búsqueda full-text en search-index.json con score ponderado.",
        "params": {
            "query": {
                "type": "string",
                "required": True,
                "description": "Término de búsqueda",
                "validators": ["not_empty"],
            },
            "folder": {
                "type": "string",
                "required": False,
                "description": "Filtrar por carpeta",
                "validators": [],
            },
            "topic": {
                "type": "string",
                "required": False,
                "description": "Solo notas cuyo campo topic: declarado incluye este tópico (ADR-0020)",
                "validators": [],
            },
            "ranking": {
                "type": "string",
                "required": False,
                "description": "pesos (título, tags y extracto; por defecto) o bm25 (nota entera, estadísticas del índice)",
                "validators": [],
            },
            "incluir_historico": {
                "type": "bool",
                "required": False,
                "description": "Devuelve también las notas históricas (superseded_by, archived, deprecated, obsolete, revoked, fuentes archivadas, cuarentena). Por defecto solo verdad vigente; history_excluded cuenta lo que quedó fuera.",
                "validators": [],
            },
        },
        "guards": [],
        "side_effects": [],
        "example": 'python vault_search.py --query "circuit breaker"\npython vault_search.py --query "deploy" --folder "01_Projects"',
        "related": ["vault_read", "vault_list"],
    },
    "vault_list": {
        "name": "vault_list",
        "script": "vault_list.py",
        "group": "Core",
        "purpose": "Lista notas de una carpeta del vault.",
        "params": {
            "folder": {
                "type": "string",
                "required": False,
                "description": "Carpeta a listar (sin vault root)",
                "validators": [],
            },
            "status": {
                "type": "string",
                "required": False,
                "description": "Filtrar por status",
                "validators": [],
            },
            "limit": {
                "type": "int",
                "required": False,
                "description": "Límite de resultados (default: 50)",
                "validators": ["min:1", "max:500"],
            },
        },
        "guards": [],
        "side_effects": [],
        "example": 'python vault_list.py\npython vault_list.py --folder "01_Projects"',
        "related": ["vault_search", "vault_read"],
    },
    "vault_append": {
        "name": "vault_append",
        "script": "vault_append.py",
        "group": "Core",
        "purpose": "Agrega contenido al final de una nota existente (modo append-only).",
        "params": {
            "path": {
                "type": "string",
                "required": True,
                "description": "Ruta relativa de la nota",
                "validators": ["within_vault", "file_exists"],
            },
            "content": {
                "type": "string",
                "required": True,
                "description": "Contenido a agregar",
                "validators": ["not_empty"],
            },
            "section": {
                "type": "string",
                "required": False,
                "description": "Encabezado de sección donde agregar",
                "validators": [],
            },
        },
        "guards": [],
        # O2: el registro decía que añadir texto no tenía efecto. Lo tiene y
        # no es solo el texto: la nota cambia y queda anotada en la bitácora.
        "side_effects": [
            "Añade contenido a la nota existente y refresca su updatedAt",
            "Anota el cambio en el change-log (F8, no repudio)",
        ],
        "example": 'python vault_append.py --path "01_Projects/mi-api/changelog.md" --content "## v1.2\\n\\nFix deploy"',
        "related": ["vault_write", "vault_read"],
    },
    "vault_diff": {
        "name": "vault_diff",
        "script": "vault_diff.py",
        "group": "Core",
        "purpose": "Muestra diferencias entre versiones de una nota.",
        "params": {
            "path": {
                "type": "string",
                "required": True,
                "description": "Ruta de la nota",
                "validators": ["within_vault"],
            },
            "version": {
                "type": "string",
                "required": False,
                "description": "Número de versión a comparar (default: última)",
                "validators": [],
            },
            "timeline": {
                "type": "boolean",
                "required": False,
                "description": "Evolución completa inicio→actual uniendo snapshots, diff y git",
                "validators": [],
            },
        },
        "guards": [],
        "side_effects": [],
        "example": 'python vault_diff.py --path "01_Projects/mi-api/overview.md"',
        "related": ["vault_read", "vault_backup"],
    },
    "vault_merge": {
        "name": "vault_merge",
        "script": "vault_merge.py",
        "group": "Core",
        "purpose": "Detecta y resuelve duplicados entre vaults o dentro del mismo vault.",
        "params": {
            "action": {
                "type": "string",
                "required": True,
                "description": "Acción a realizar: detect, merge, dedup",
                "validators": ["enum:detect,merge,dedup"],
            },
            "source": {
                "type": "string",
                "required": False,
                "description": "Vault fuente para merge",
                "validators": ["path_exists"],
            },
            "conflict": {
                "type": "string",
                "required": False,
                "description": "Cómo resolver conflictos: skip, overwrite, rename",
                "validators": ["enum:skip,overwrite,rename"],
            },
        },
        "guards": [],
        "side_effects": ["Crea backups antes de modificar"],
        "example": 'python vault_merge.py --action detect\npython vault_merge.py --source "/path/to/other-vault" --action merge',
        "related": ["vault_backup", "vault_diff"],
    },
    "vault_log_error": {
        "name": "vault_log_error",
        "script": "vault_log_error.py",
        "group": "Observabilidad",
        "purpose": "Registra errores, antipatrones, vulnerabilidades, métricas, alertas y SLOs.",
        "params": {
            "type": {
                "type": "string",
                "required": True,
                "description": "Tipo: error, antipattern, vulnerability, metric, alert, slo",
                "validators": [
                    "enum:error,antipattern,vulnerability,waf,metric,alert,slo"
                ],
            },
            "title": {
                "type": "string",
                "required": True,
                "description": "Título descriptivo",
                "validators": ["not_empty", "max_length:200"],
            },
            "description": {
                "type": "string",
                "required": True,
                "description": "Descripción detallada",
                "validators": ["min_length:10"],
            },
            "severity": {
                "type": "string",
                "required": True,
                "description": "Severidad: critical, high, medium, low, info",
                "validators": ["enum:critical,high,medium,low,info"],
            },
            "project": {
                "type": "string",
                "required": False,
                "description": "Proyecto relacionado",
                "validators": [],
            },
            "meta": {
                "type": "json",
                "required": False,
                "description": "Metadatos adicionales",
                "validators": ["valid_json"],
            },
        },
        "guards": [],
        "side_effects": ["Crea/actualiza nota en 02_Observability/"],
        "example": 'python vault_log_error.py --type error --title "NullPointerException" --description "..." --severity high',
        "related": ["vault_audit", "vault_drift_detect", "vault_impact"],
    },
    "vault_audit": {
        "name": "vault_audit",
        "script": "vault_audit.py",
        "group": "Salud del Vault",
        "purpose": (
            "Evalua la salud del vault y genera nextActions. `healthScore` "
            "se conserva tal cual (lo leen los consumidores) pero satura en 0; "
            "la lectura que discrimina es `healthIndex` + `healthProfile`, "
            "seis familias normalizadas cada una contra su propio tope."
        ),
        "params": {
            "path": {"ruta": "externa"},
            "project": {
                "type": "string",
                "required": False,
                "description": "Proyecto a auditar",
                "validators": [],
            },
            "refresh-dq": {
                "type": "boolean",
                "required": False,
                "description": "Forzar refresh de Data Quality; es la corrida que escribe en el vault y deja una fila `linted` en la bitácora de cambios",
                "validators": [],
            },
            "procesos-iso": {
                "type": "boolean",
                "required": False,
                "description": "Informe de solo lectura: procesos de ISO/IEC/IEEE 12207, cláusulas de ISO/IEC 20000-1 y 90003 con su registro o hueco, y nivel de capacidad ISO/IEC 33020 por proceso",
                "validators": [],
            },
        },
        "guards": [],
        "side_effects": [
            "Solo con --refresh-dq: refresca 00_System/quality-index.json si caducó "
            "y anota una fila `linted` en 00_System/change-log (indicador `change_log`)",
        ],
        "example": 'python vault_audit.py\npython vault_audit.py --project "mi-proyecto"\npython vault_audit.py --refresh-dq',
        "related": ["vault_validate", "vault_fix_brackets", "vault_quality_check"],
    },
    "vault_validate": {
        "name": "vault_validate",
        "script": "vault_validate.py",
        "group": "Salud del Vault",
        "purpose": "Valida notas contra el schema y normas del vault.",
        "params": {
            "path": {
                "type": "string",
                "required": False,
                "description": "Ruta de nota a validar",
                "validators": ["within_vault"],
            },
            "folder": {
                "type": "string",
                "required": False,
                "description": "Carpeta a validar",
                "validators": [],
            },
        },
        "guards": [],
        "side_effects": [],
        "example": 'python vault_validate.py --path "01_Projects/mi-api/overview.md"',
        "related": ["vault_audit", "vault_write"],
    },
    "vault_fix_brackets": {
        "name": "vault_fix_brackets",
        "script": "vault_fix_brackets.py",
        "group": "Corrección Automática",
        "purpose": "Detecta y corrige anomalías de corchetes en wiki-links (AP-22, AP-24).",
        "params": {
            "path": {
                "type": "string",
                "required": False,
                "description": "Procesar solo esta nota",
                "validators": ["within_vault"],
            },
            "apply": {
                "type": "boolean",
                "required": False,
                "description": "Aplicar fixes (default: dry-run)",
                "validators": [],
            },
            "only": {
                "type": "string",
                "required": False,
                "description": "Filtrar por tipo de hallazgo (repetible); los valores los fija la CLI",
                "validators": [],
            },
        },
        "guards": [],
        "side_effects": ["Backups en vault-backups/.vault-fix-backup-YYYYMMDD-HHMMSS/"],
        "example": 'python vault_fix_brackets.py\npython vault_fix_brackets.py --apply\npython vault_fix_brackets.py --path "02_Observability/errors/foo.md"',
        "related": ["vault_audit", "vault_regex"],
    },
    "vault_frontmatter_heal": {
        "name": "vault_frontmatter_heal",
        "script": "vault_frontmatter_heal.py",
        "group": "Corrección Automática",
        "purpose": "Repara el frontmatter que existe y no parsea (AP-56): escalar sin escapar y bloque sin cerrar.",
        "params": {
            "apply": {
                "type": "boolean",
                "required": False,
                "description": "Escribe las reparaciones (default: dry-run)",
                "validators": [],
            },
            "strict": {
                "type": "boolean",
                "required": False,
                "description": "Exit 1 si queda frontmatter ilegible",
                "validators": [],
            },
        },
        "guards": [],
        "side_effects": ["Reescribe la nota reparada por atomic_write_text"],
        "example": "python vault_frontmatter_heal.py\npython vault_frontmatter_heal.py --apply",
        "related": ["vault_fix_brackets", "vault_validate", "vault_foreign_check"],
    },
    "vault_frontmatter_completar": {
        "name": "vault_frontmatter_completar",
        "script": "vault_frontmatter_completar.py",
        "group": "Corrección Automática",
        "purpose": "Pone los campos del contrato de nota que faltan (AP-12/16/26/27/28/29/30), con el origen de cada valor; no toca ninguno que ya esté.",
        "params": {
            "apply": {
                "type": "boolean",
                "required": False,
                "description": "Escribe los campos (default: dry-run)",
                "validators": [],
            },
            "strict": {
                "type": "boolean",
                "required": False,
                "description": "Exit 1 si queda algo por completar u omitido",
                "validators": [],
            },
            "path": {
                "type": "string",
                "required": False,
                "description": "Una sola nota, ruta relativa al vault",
                "validators": ["within_vault"],
            },
            "agent": {
                "type": "string",
                "required": False,
                "description": "Valor de agent para las notas que no lo llevan (default: VAULT_AGENT o el del escritor)",
                "validators": [],
            },
        },
        "guards": ["AP-56: un frontmatter que no parsea no se completa; se manda a vault_frontmatter_heal",
                   "AP-54: no escribe si la nota cambió desde que se leyó"],
        "side_effects": ["Reescribe el frontmatter de la nota por atomic_write_text"],
        "example": "python vault_frontmatter_completar.py\npython vault_frontmatter_completar.py --apply\npython vault_frontmatter_completar.py --path 07_Knowledge/x.md --apply",
        "related": ["vault_validate", "vault_frontmatter_heal", "vault_esquema"],
    },
    "vault_supersede": {
        "name": "vault_supersede",
        "script": "vault_supersede.py",
        "group": "Corrección Automática",
        "purpose": "Anota superseded_by en una nota que ya existe sin tocar su cuerpo: la sustituida no se borra, declara cuál manda (AP-17).",
        "params": {
            "path": {
                "type": "string",
                "required": True,
                "description": "La nota sustituida, ruta relativa al vault",
                "validators": ["within_vault"],
            },
            "by": {
                "type": "string",
                "required": True,
                "description": "La nota que manda, como wikilink: nombre de fichero, alias o ruta (nunca title:)",
                "validators": [],
            },
            "apply": {
                "type": "boolean",
                "required": False,
                "description": "Escribe la anotación (default: dry-run)",
                "validators": [],
            },
            "replace": {
                "type": "boolean",
                "required": False,
                "description": "Sustituye una superseded_by distinta ya escrita",
                "validators": [],
            },
        },
        "guards": ["AP-44: --by se resuelve por nombre de fichero y aliases, nunca por title:",
                   "Rechaza --by roto, ambiguo, a sí misma o que cierra un ciclo",
                   "AP-54: no escribe si la nota cambió desde que se leyó"],
        "side_effects": ["Reescribe el frontmatter de la nota por atomic_write_text; el cuerpo no cambia"],
        "example": "python vault_supersede.py --path 10_Migrated/GUIA.md --by guia\npython vault_supersede.py --path 10_Migrated/GUIA.md --by \"[[guia]]\" --apply",
        "related": ["vault_audit", "vault_context_pack", "vault_frontmatter_completar"],
    },
    "vault_delete": {
        "name": "vault_delete",
        "script": "vault_delete.py",
        "group": "Change Log",
        "purpose": "Elimina notas con SP-01 obligatorio: crea change-log antes de borrar.",
        "params": {
            "path": {
                "type": "string",
                "required": True,
                "description": "Ruta relativa de la nota a eliminar",
                "validators": ["within_vault"],
            },
            "reason": {
                "type": "string",
                "required": True,
                "description": "Motivo de eliminacion (SP-01)",
                "validators": ["not_empty"],
            },
            "trash_only": {
                "type": "boolean",
                "required": False,
                "description": "Solo mover a 20_Quarantine/",
                "validators": [],
            },
            "dry_run": {
                "type": "boolean",
                "required": False,
                "description": "Simular sin escribir",
                "validators": [],
            },
            "force": {
                "type": "boolean",
                "required": False,
                "description": "Omitir creacion de change-log",
                "validators": [],
            },
        },
        "guards": ["SP-01: change_log obligatorio antes de delete"],
        "side_effects": [
            "Escribe entrada en 00_System/.change-log.jsonl (append-only; lee también el .change-log.json congelado)",
            "Escribe entrada en 00_System/change-log.md",
            "Elimina o mueve a 20_Quarantine/",
            "Guarda la versión borrada en .history/ (la restaura vault_undo --restore)",
        ],
        "example": "python vault_delete.py --path \"07_Knowledge/old.md\" --reason \"Duplicate of glossary/jwt.md\"",
        "related": ["vault_change_log", "vault_undo"],
    },
    "vault_delta": {
        "name": "vault_delta",
        "script": "vault_delta.py",
        "group": "Session Delta y Tags",
        "purpose": "Detecta cambios entre sesiones usando SHA-256 y BFS sobre grafo de backlinks.",
        "params": {
            "snapshot": {
                "type": "boolean",
                "required": False,
                "description": "Guardar snapshot actual",
                "validators": [],
            }
        },
        "guards": [],
        "side_effects": ["Crea 00_System/delta-snapshot.json"],
        "example": "python vault_delta.py --snapshot\npython vault_delta.py",
        "related": ["vault_tags", "vault_reindex", "vault_drift_detect"],
    },
    "vault_ronda": {
        "name": "vault_ronda",
        "script": "vault_ronda.py",
        "group": "Session Delta y Tags",
        "purpose": (
            "D-07: la ronda de trabajo de un agente. --abrir acuna un round_id "
            "(r<AAAAMMDD>-<6 hex>) y lo deja en 00_System/ronda-activa.json; "
            "mientras sigue abierta, vault_write lo estampa en cada nota. "
            "--cerrar escribe la nota de sesion en 04_Sessions/ con las notas que "
            "lo llevan y quita la ronda activa. La abre el agente, nunca nadie "
            "por el: sin --abrir, vault_write escribe igual que antes."
        ),
        "params": {
            "abrir": {
                "type": "boolean",
                "required": False,
                "description": "Abrir una ronda nueva (con --agente y --objetivo)",
                "validators": [],
            },
            "cerrar": {
                "type": "boolean",
                "required": False,
                "description": "Cerrar la ronda abierta (con --resumen)",
                "validators": [],
            },
            "activa": {
                "type": "boolean",
                "required": False,
                "description": "Consultar la ronda abierta (por defecto)",
                "validators": [],
            },
            "agente": {
                "type": "string",
                "required": False,
                "description": "Quien abre la ronda",
                "validators": [],
            },
            "objetivo": {
                "type": "string",
                "required": False,
                "description": "Para que se abre la ronda",
                "validators": [],
            },
            "resumen": {
                "type": "string",
                "required": False,
                "description": "Que se hizo en la ronda (va a la nota de sesion)",
                "validators": [],
            },
        },
        "guards": [
            "Dos rondas a la vez no: con una abierta, --abrir devuelve ROUND_ALREADY_ACTIVE",
            "Un ronda-activa.json ilegible es DATA_FILE_CORRUPT, no una ronda ausente (AP-51)",
            "La nota de sesion se escribe por vault_write (AP-46); si falla, la ronda sigue abierta",
        ],
        "side_effects": [
            "Escribe y borra 00_System/ronda-activa.json",
            "Al cerrar, escribe la nota de sesion en 04_Sessions/ por vault_write",
        ],
        "example": "python vault_ronda.py --activa",
        "related": ["vault_write", "vault_delta"],
    },
    "vault_tags": {
        "name": "vault_tags",
        "script": "vault_tags.py",
        "group": "Session Delta y Tags",
        "purpose": (
            "Registro canónico de tags, auditoría de orphans y near-dupes, y "
            "bitácora append-only del vocabulario introducido (AP-39)."
        ),
        # Los params son los flags de argparse verbatim: el servidor MCP compone
        # `--<key>`. Los que había (`action`, `tag`) no existían en la CLI, así
        # que toda invocación desde MCP fallaba con "unrecognized arguments".
        "params": {
            "audit": {
                "type": "boolean",
                "required": False,
                "description": "Reporte de salud de tags (orphans, near-dupes, singletons)",
                "validators": [],
            },
            "suggest": {
                "type": "string",
                "required": False,
                "description": "Ruta de una nota — sugiere tags canónicos para ella",
                "validators": [],
            },
            "rename": {
                "type": "array",
                "required": False,
                "description": "OLD NEW — renombra un tag en todas las notas",
                "validators": [],
            },
            "ledger": {
                "type": "boolean",
                "required": False,
                "description": "Bitácora de vocabulario: qué término se introdujo, quién y cuándo (AP-39)",
                "validators": [],
            },
            "backfill-ledger": {
                "type": "boolean",
                "required": False,
                "description": "Heal AP-39: anota en la bitácora el vocabulario ya en uso",
                "validators": [],
            },
            "dry-run": {
                "type": "boolean",
                "required": False,
                "description": "Simular sin escribir archivos",
                "validators": [],
            },
        },
        "guards": ["AP-39: el vocabulario introducido queda registrado, no se pierde"],
        "side_effects": [
            "Reconstruye 00_System/tag-registry.json y 99_Index/tag-index.md",
            "Anota términos nuevos en 19_Audits/vocabulary/tag-ledger.json (append-only)",
        ],
        "example": "python vault_tags.py\npython vault_tags.py --ledger",
        "related": ["vault_delta", "vault_audit"],
    },
    "vault_reindex": {
        "name": "vault_reindex",
        "script": "vault_reindex.py",
        "group": "Índices",
        "purpose": "Actualiza search-index.json y opcionalmente hash-index.json.",
        "params": {
            "graph": {
                "type": "boolean",
                "required": False,
                "description": "También generar graph.json",
                "validators": [],
            },
        },
        "guards": [],
        "side_effects": [
            "Actualiza 99_Index/search-index.json",
            "Opcional: 99_Index/graph.json, hash-index.json",
        ],
        "example": "python vault_reindex.py\npython vault_reindex.py --graph --check",
        "related": ["vault_search", "vault_graph"],
    },
    "vault_graph": {
        "name": "vault_graph",
        "script": "vault_graph.py",
        "group": "Salud del Vault",
        "purpose": "Genera grafo de relaciones entre notas con etiquetas epistémicas (EXTRACTED/INFERRED/AMBIGUOUS) y reporte estructural opcional.",
        "params": {
            "typed": {
                "type": "boolean",
                "required": False,
                "description": "Genera graph-enriched.json con predicados semánticos tipados",
                "validators": [],
            },
            "report": {
                "type": "boolean",
                "required": False,
                "description": "Incluye graph_report compacto (god nodes, comunidades, puentes y desglose epistémico)",
                "validators": [],
            },
        },
        "guards": [],
        "side_effects": ["Crea 99_Index/graph.json"],
        "example": "python vault_graph.py",
        "related": ["vault_audit", "vault_impact", "vault_propagate", "vault_subgraph"],
    },
    "vault_init": {
        "name": "vault_init",
        "script": "vault_init.py",
        "group": "Bootstrap",
        "purpose": "Bootstrap de vault nuevo en un comando.",
        "params": {
            "target": {
                "type": "string",
                "required": False,
                "description": "Versión objetivo del estándar (por defecto, la vigente)",
                "validators": [],
            },
            "no-audit": {
                "type": "boolean",
                "required": False,
                "description": "No ejecutar vault_audit al final",
                "validators": [],
            },
            "clean": {
                "type": "boolean",
                "required": False,
                "description": "Borrar contenido existente (DANGEROUS)",
                "validators": [],
            },
            "name": {
                "type": "string",
                "required": False,
                "description": (
                    "Crea el vault en la casa (~/.vault-master/<nombre>) con su "
                    "repositorio git"
                ),
                "validators": [],
            },
            "no-git": {
                "type": "boolean",
                "required": False,
                "description": "Con --name: no le hace repositorio git al vault",
                "validators": [],
            },
            "list": {
                "type": "boolean",
                "required": False,
                "description": "Lista los vaults de la casa con su version y su git",
                "validators": [],
            },
            "access-policy": {
                "type": "string",
                "required": False,
                "description": (
                    "Politica de acceso entre baules de este vault "
                    "(00_System/access-policy.json): show, init, validate, grant o revoke"
                ),
                "validators": [],
            },
            "grant": {
                "type": "string",
                "required": False,
                "description": "Con --access-policy grant: el grant en JSON (principal.vault, roles, max_sensitivity, secciones)",
                "validators": [],
            },
            "revoke-vault": {
                "type": "string",
                "required": False,
                "description": "Con --access-policy revoke: el vault cuyo grant se retira",
                "validators": [],
            },
            "migrate-to": {
                "type": "string",
                "required": False,
                "description": "Migra el vault a otra ruta con verificacion SHA-256; sin --execute solo planifica",
                "validators": [],
            },
            "execute": {
                "type": "boolean",
                "required": False,
                "description": "Con --migrate-to: copia, verifica y actualiza el registro maestro (nunca borra el origen)",
                "validators": [],
            },
            "register": {
                "type": "boolean",
                "required": False,
                "description": (
                    "Registra el vault en el registro maestro de la casa "
                    "(registry.json); con --name es automatico"
                ),
                "validators": [],
            },
            "sections-preset": {
                "type": "string",
                "required": False,
                "description": "Preset opt-in de secciones estándar: completo, minimo o infraestructura",
                "validators": [],
            },
            "only-sections": {
                "type": "string",
                "required": False,
                "description": "Lista separada por comas de secciones estándar a habilitar (00_System y 99_Index siempre activas)",
                "validators": [],
            },
            "extra-sections": {
                "type": "string",
                "required": False,
                "description": "Secciones propias adicionales NN_Nombre[:clase_doc] separadas por comas",
                "validators": [],
            },
        },
        "guards": [],
        "side_effects": [
            "Crea carpetas, versiona, indexa, audit",
            "Con --name: crea el vault en la casa y le hace su repositorio git",
            "Con --name o --register: escribe el vault en <VAULT_MASTER>/registry.json",
            "Con --access-policy init|grant|revoke: escribe 00_System/access-policy.json (validada)",
            "Con --migrate-to --execute: copia el vault a otra ruta y actualiza registry.json; no borra el origen",
        ],
        "example": ("python vault_init.py\npython vault_init.py --name mi-vault\n"
                    "python vault_init.py --register\npython vault_init.py --list"),
        "related": ["vault_standard_upgrade", "vault_onboard", "vault_audit"],
    },
    "vault_onboard": {
        "name": "vault_onboard",
        "script": "vault_onboard.py",
        "group": "Bootstrap",
        "purpose": (
            "Puebla un vault vacío desde un proyecto de código que nunca tuvo "
            "uno: lee el repo, reconstruye su historia con git y escribe las "
            "notas iniciales. Lee el proyecto, escribe solo en el vault."
        ),
        "params": {
            "project": {
                "type": "string",
                "required": True,
                "description": "Nombre del proyecto en el vault",
                "validators": ["non_empty"],
            },
            "path": {
                "ruta": "externa",
                "type": "string",
                "required": True,
                "description": "Ruta del repositorio a leer (solo lectura)",
                "validators": ["path_exists"],
            },
            "depth": {
                "type": "number",
                "required": False,
                "description": "Profundidad de escaneo de directorios",
                "validators": [],
            },
            "max-modules": {
                "type": "number",
                "required": False,
                "description": "Tope de módulos que reciben nota en 11_Code",
                "validators": [],
            },
            "lang": {
                "type": "string",
                "required": False,
                "description": "Lenguaje principal si la autodetección falla",
                "validators": [],
            },
            "max-commits": {
                "type": "number",
                "required": False,
                "description": (
                    "Ventana de historia leída. Si se alcanza, la salida lo "
                    "declara en warnings: el tope es un parámetro de la "
                    "invocación, no un hecho del proyecto"
                ),
                "validators": [],
            },
            "git-phases": {
                "type": "number",
                "required": False,
                "description": "Número máximo de fases a reconstruir",
                "validators": [],
            },
            "no-git": {
                "type": "boolean",
                "required": False,
                "description": "Omitir la arqueología de historia",
                "validators": [],
            },
            "skip": {
                "type": "array",
                "required": False,
                "description": "Secciones a omitir (01…17)",
                "validators": [],
            },
            "agent": {
                "type": "string",
                "required": False,
                "description": "Agente que firma las notas creadas",
                "validators": [],
            },
            "dry-run": {
                "type": "boolean",
                "required": False,
                "description": "Simular sin escribir",
                "validators": [],
            },
            "mode": {
                "type": "string",
                "required": False,
                "description": "Modo de onboarding: auto, greenfield o brownfield",
                "validators": [],
            },
            "deep-ast": {
                "type": "boolean",
                "required": False,
                "description": "Activar analisis AST real (PAT-10): patrones oficiales en 05_Patterns y flujos de valor en 13_Flows",
                "validators": [],
            },
            "post-check": {
                "type": "boolean",
                "required": False,
                "description": "Ejecutar vault_audit (con toReach100) y snapshot inicial de vault_drift_detect al cerrar",
                "validators": [],
            },
            "esqueleto": {
                "type": "boolean",
                "required": False,
                "description": "Escribe una nota esqueleto (stub, document_shape: esquema, expand_by, herramienta dueña) en cada sección que quedaría sin notas (AP-45). Opt-in: sin el flag el onboarding no cambia",
                "validators": [],
            },
        },
        "guards": [
            "AP-45: no escribe una nota sin evidencia detrás; lo omitido se "
            "reporta en skipped_no_evidence en vez de rellenarse",
            "AP-44: relee del disco y valida el frontmatter con yaml.safe_load; "
            "los diagramas pasan por vault_mermaid_check antes de escribirse",
            "18_Bugs, 19_Audits y 20_Quarantine se dejan vacías por diseño y "
            "así se declara en sections_left_empty_by_design",
            "--esqueleto escribe notas stub declaradas (document_shape + "
            "expand_by + herramienta dueña) solo donde el vault quedaría sin "
            "ninguna nota; 00_System, 99_Index y 14_Requirements van a "
            "pendientes_por_dueno (sus dueños son vault_init, vault_reindex y "
            "vault_requirement_save: el censo de requisitos exige contrato en "
            "cada nota y un placeholder lo rompía"
        ],
        "side_effects": [
            "Crea notas en las secciones 01…17 del vault destino",
            "Registra el proyecto (01_Projects/<slug>/project.md) y enlaza --path en 00_System/.local/project-paths.json",
            "No modifica el proyecto de origen: solo lo lee",
        ],
        "example": (
            "python vault_onboard.py --project mi-api --path ../mi-api\n"
            "python vault_onboard.py --project mi-api --path ../mi-api --dry-run"
        ),
        "related": ["vault_init", "vault_migrate_docs", "vault_audit", "vault_norms"],
    },
    "vault_standard_upgrade": {
        "name": "vault_standard_upgrade",
        "script": "vault_standard_upgrade.py",
        "group": "Versionado",
        "purpose": "Detecta y aplica migraciones entre versiones del estándar.",
        "params": {
            "from": {
                "type": "string",
                "required": False,
                "description": "Versión actual (lee standard-version.json si se omite)",
                "validators": [],
            },
            "to": {
                "type": "string",
                "required": False,
                "description": "Versión objetivo (default: v34)",
                "validators": [],
            },
            "check": {
                "type": "boolean",
                "required": False,
                "description": "Solo reportar sin aplicar",
                "validators": [],
            },
            "init": {
                "type": "string",
                "required": False,
                "description": "Inicializar archivo de versión",
                "validators": [],
            },
            "fixes-only": {
                "type": "boolean",
                "required": False,
                "description": "Solo ejecutar fixes sin migrar",
                "validators": [],
            },
            "dry-run": {
                "type": "boolean",
                "required": False,
                "description": "Simular sin aplicar cambios",
                "validators": [],
            },
            "report": {
                "type": "boolean",
                "required": False,
                "description": "Generar reporte de fixes disponibles",
                "validators": [],
            },
        },
        "guards": [],
        "side_effects": [
            "Actualiza 00_System/standard-version.json",
            "Ejecuta fixes automáticos",
        ],
        "example": "python vault_standard_upgrade.py --check\npython vault_standard_upgrade.py --to v34\npython vault_standard_upgrade.py --report",
        "related": ["vault_init", "vault_audit"],
    },
    "vault_undo": {
        "name": "vault_undo",
        "script": "vault_undo.py",
        "group": "Versionado",
        "purpose": "Recupera una nota desde .history/. Lista versiones y restaura sin sobreescribir (por defecto).",
        "params": {
            "list": {
                "type": "string",
                "required": False,
                "description": "Listar versiones disponibles para esta nota",
                "validators": [],
            },
            "restore": {
                "type": "string",
                "required": False,
                "description": "Restaurar version desde .history/",
                "validators": [],
            },
            "version": {
                "type": "string",
                "required": False,
                "description": "Version especifica a restaurar (filename en .history/)",
                "validators": [],
            },
            "force": {
                "type": "boolean",
                "required": False,
                "description": "Sobrescribir nota actual (default: restaurar como copia nueva)",
                "validators": [],
            },
            "dry_run": {
                "type": "boolean",
                "required": False,
                "description": "Simular sin escribir",
                "validators": [],
            },
        },
        "guards": [],
        "side_effects": [
            "SP-01: escribe change_log si --force",
            "Crea nota restaurada o sobreescribe la actual",
        ],
        "example": "python vault_undo.py --list \"01_Projects/ans/status.md\"\npython vault_undo.py --restore \"01_Projects/ans/status.md\" --force",
        "related": ["vault_write", "vault_diff", "vault_history_compact"],
    },
    "vault_sdd_init": {
        "name": "vault_sdd_init",
        "script": "vault_sdd_init.py",
        "group": "Skills",
        "purpose": "Genera la documentación SDD del vault (14 documentos en docs/sdd/).",
        "params": {
            "bilingual": {
                "type": "boolean",
                "required": False,
                "description": "Genera contenido ES + EN en paralelo",
                "validators": [],
            },
            "check": {
                "type": "boolean",
                "required": False,
                "description": "Compara el rango del disco contra NORM_CATALOG; falla si desfasado (AP-47)",
                "validators": [],
            },
            "dry-run": {
                "type": "boolean",
                "required": False,
                "description": "Muestra el plan sin escribir",
                "validators": [],
            },
            "force": {
                "type": "boolean",
                "required": False,
                "description": "Regenera los 13 documentos derivados; NO pisa gaps.md",
                "validators": [],
            },
            "vault-root": {
                "type": "string",
                "required": False,
                "description": "Vault destino (default: autodetección de vault_io)",
                "validators": [],
            },
        },
        "guards": ["AP-36: toda escritura ocurre bajo <vault-root>/docs/sdd/"],
        "side_effects": [
            "Escribe 13 documentos derivados en docs/sdd/",
            "Escribe docs/sdd/gaps.md solo si no existe o no tiene contenido manual",
        ],
        "example": "python vault_sdd_init.py --bilingual\npython vault_sdd_init.py --check\npython vault_sdd_init.py --bilingual --force",
        "related": ["vault_norms", "vault_reindex", "vault_doc_counts"],
    },
    "vault_sanacion": {
        "name": "vault_sanacion",
        "script": "vault_sanacion.py",
        "group": "Skills",
        "purpose": "Diagnostica un vault preexistente y devuelve el plan de 12 fases con evidencia.",
        "params": {
            "phase": {
                "type": "number",
                "required": False,
                "description": "Detalle de una sola fase (1..12)",
                "validators": [],
            },
            "strict": {
                "type": "boolean",
                "required": False,
                "description": "Exit 1 si alguna fase aplica o no se pudo medir",
                "validators": [],
            },
        },
        "guards": [
            "No escribe nada: la escritura la hace la tool que cada fase nombra",
            "Vault destino por autodetección o VAULT_ROOT; sin flag de raíz propia",
        ],
        "side_effects": [],
        "example": "python vault_sanacion.py\nVAULT_ROOT=/ruta/al/vault python vault_sanacion.py\npython vault_sanacion.py --phase 8",
        "related": ["vault_audit", "vault_norms", "vault_reindex", "vault_onboard"],
    },
    "vault_move": {
        "name": "vault_move",
        "script": "vault_move.py",
        "group": "Core",
        "purpose": "Reubica notas entre carpetas del vault, actualiza wiki-links, índices y grafo.",
        "params": {
            "from": {
                "type": "string",
                "required": False,
                "description": "Nota origen",
                "validators": ["within_vault"],
            },
            "to": {
                "type": "string",
                "required": False,
                "description": "Nota destino",
                "validators": [],
            },
            "folder": {
                "type": "string",
                "required": False,
                "description": "Carpeta origen (mover toda)",
                "validators": [],
            },
            "to-folder": {
                "type": "string",
                "required": False,
                "description": "Carpeta destino",
                "validators": [],
            },
            "dry_run": {
                "type": "boolean",
                "required": False,
                "description": "Simular sin aplicar",
                "validators": [],
            },
            "impact": {
                "type": "boolean",
                "required": False,
                "description": "Analizar impacto sin ejecutar",
                "validators": [],
            },
            "relink": {
                "type": "boolean",
                "required": False,
                "description": "Reescribe un enlace roto de --in para que apunte a --to, sin mover nada",
                "validators": [],
            },
            "in": {
                "type": "string",
                "required": False,
                "description": "Nota que tiene el enlace roto (con --relink)",
                "validators": ["within_vault"],
            },
            "link": {
                "type": "string",
                "required": False,
                "description": "Destino escrito del enlace roto (con --relink)",
                "validators": [],
            },
        },
        "guards": ["Confimar antes de sobreescribir"],
        "side_effects": ["Actualiza wiki-links, search-index, graph.json y la fila moved del change-log (move-log.json queda congelado)"],
        "example": 'python vault_move.py --from "01_Projects/foo.md" --to "03_Decisions/foo.md"\npython vault_move.py --folder "01_Projects/old" --to-folder "01_Projects/new"',
        "related": ["vault_write", "vault_graph", "vault_reindex"],
    },
    "vault_folder_registry": {
        "name": "vault_folder_registry",
        "script": "vault_folder_registry.py",
        "group": "Gestión de Carpetas",
        "purpose": "Auto-detecta y registra carpetas personalizadas dentro de secciones del vault.",
        "params": {
            "scan": {
                "type": "boolean",
                "required": False,
                "description": "Escanear carpetas nuevas",
                "validators": [],
            },
            "list": {
                "type": "boolean",
                "required": False,
                "description": "Listar carpetas",
                "validators": [],
            },
            "add": {
                "type": "string",
                "required": False,
                "description": "Agregar carpeta manualmente",
                "validators": [],
            },
            "remove": {
                "type": "string",
                "required": False,
                "description": "Eliminar carpeta del registro",
                "validators": [],
            },
            "cleanup": {
                "type": "boolean",
                "required": False,
                "description": "Limpiar carpetas huérfanas",
                "validators": [],
            },
        },
        "guards": [],
        "side_effects": ["Crea/actualiza 00_System/custom-folders.json"],
        "example": 'python vault_folder_registry.py\npython vault_folder_registry.py --scan\npython vault_folder_registry.py --add "11_Code/tests"',
        "related": ["vault_reindex", "vault_audit"],
    },
    "vault_section": {
        "name": "vault_section",
        "script": "vault_section.py",
        "group": "Gestión de Carpetas",
        "purpose": "Declara, lista y retira las secciones propias de un vault (NN_Nombre en 00_System/secciones.json); lo no declarado sigue siendo CN-02.",
        "params": {
            "list": {
                "type": "boolean",
                "required": False,
                "description": "Listar secciones propias y carpetas de raíz sin sección",
                "validators": [],
            },
            "add": {
                "type": "string",
                "required": False,
                "description": "Declarar una sección propia NN_Nombre",
                "validators": [],
            },
            "retire": {
                "type": "string",
                "required": False,
                "description": "Retirar una sección propia sin borrar nada",
                "validators": [],
            },
            "disable": {
                "type": "string",
                "required": False,
                "description": "Deshabilitar una sección estándar para nuevas escrituras sin borrar notas",
                "validators": [],
            },
            "enable": {
                "type": "string",
                "required": False,
                "description": "Habilitar una sección estándar deshabilitada o reactivar una propia retirada",
                "validators": [],
            },
            "documentacion": {
                "type": "string",
                "required": False,
                "description": "Clase de documento: tutorial, guia, referencia, explicacion, registro, indice",
                "validators": [],
            },
            "description": {
                "type": "string",
                "required": False,
                "description": "Qué contiene la sección",
                "validators": [],
            },
            "tipos": {
                "type": "string",
                "required": False,
                "description": "Tipos de nota de la sección separados por comas",
                "validators": [],
            },
            "subfolders": {
                "type": "string",
                "required": False,
                "description": "Subcarpetas relativas separadas por comas a crear y registrar bajo la sección",
                "validators": [],
            },
            "sync": {
                "type": "boolean",
                "required": False,
                "description": "Sincroniza folder-registry, index.md, índice maestro, search-index y graph.json",
                "validators": [],
            },
            "superseded-by": {
                "type": "string",
                "required": False,
                "description": "Sección que sustituye a la retirada",
                "validators": [],
            },
        },
        "guards": ["Nombre NN_Nombre en el rango libre, sin repetir número", "Un secciones.json ilegible no se reescribe"],
        "side_effects": ["Crea/actualiza 00_System/secciones.json", "Crea la carpeta de la sección si no existe"],
        "example": 'python vault_section.py --list\npython vault_section.py --add 22_Scripts --documentacion referencia --description "Scripts de despliegue"',
        "related": ["vault_folder_registry", "vault_audit", "vault_validate"],
    },
    "vault_mermaid_check": {
        "name": "vault_mermaid_check",
        "script": "vault_mermaid_check.py",
        "group": "Diagramas",
        "purpose": (
            "Valida diagramas Mermaid con el compilador real (oráculo) y sana "
            "los bloques que rechaza con sanadores mecánicos verificados."
        ),
        "params": {
            "path": {
                "type": "string",
                "required": False,
                "description": "Archivo específico",
                "validators": ["within_vault"],
            },
            "project": {
                "type": "string",
                "required": False,
                "description": "Proyecto a verificar",
                "validators": [],
            },
            "fix": {
                "type": "boolean",
                "required": False,
                "description": "Sanar los bloques que el compilador rechaza (requiere oráculo)",
                "validators": [],
            },
            "dry_run": {
                "type": "boolean",
                "required": False,
                "description": "Con --fix: propone y reporta sin escribir",
                "validators": [],
            },
            "json": {
                "type": "boolean",
                "required": False,
                "description": "Salida JSON",
                "validators": [],
            },
        },
        "guards": [],
        "side_effects": [
            "Con --fix (sin --dry-run): reescribe los .md cuyo bloque el compilador "
            "señala, SOLO si una propuesta es aprobada por el compilador; escritura "
            "por el patrón canónico (file_lock + record_raw_write + escritura_atomica "
            "+ refrescar_grafo)",
        ],
        "example": 'python vault_mermaid_check.py\npython vault_mermaid_check.py --path "06_Diagrams/foo.md"\npython vault_mermaid_check.py --fix --dry-run\npython vault_mermaid_check.py --fix',
        "related": ["vault_diagram_save", "vault_write"],
    },
    "vault_diagram_export": {
        "name": "vault_diagram_export",
        "script": "vault_diagram_export.py",
        "group": "Diagramas",
        "purpose": "Exporta diagramas con opciones de zoom, pan y filtros.",
        "params": {
            "path": {
                "type": "string",
                "required": False,
                "description": "Archivo a exportar",
                "validators": ["within_vault"],
            },
            "project": {
                "type": "string",
                "required": False,
                "description": "Proyecto a exportar",
                "validators": [],
            },
            "output": {
                "type": "string",
                "required": False,
                "description": "Carpeta de salida",
                "validators": [],
            },
            "zoom": {
                "type": "float",
                "required": False,
                "description": "Nivel de zoom (default: 1.0)",
                "validators": [],
            },
            "pan_x": {
                "type": "int",
                "required": False,
                "description": "Posición X del pan",
                "validators": [],
            },
            "pan_y": {
                "type": "int",
                "required": False,
                "description": "Posición Y del pan",
                "validators": [],
            },
            "filter": {
                "type": "string",
                "required": False,
                "description": "Filtrar por tipo",
                "validators": [],
            },
            "highlight": {
                "type": "string",
                "required": False,
                "description": "Nodos a resaltar (coma)",
                "validators": [],
            },
            "hide": {
                "type": "string",
                "required": False,
                "description": "Nodos a ocultar (coma)",
                "validators": [],
            },
            "config": {
                "type": "boolean",
                "required": False,
                "description": "Guardar configuración global",
                "validators": [],
            },
        },
        "guards": [],
        "side_effects": ["Genera archivos exportados"],
        "example": 'python vault_diagram_export.py --path "06_Diagrams/foo.md" --zoom 2.0\npython vault_diagram_export.py --project "mi-api" --output "export/"',
        "related": ["vault_diagram_save", "vault_mermaid_check"],
    },
    "vault_diagram_save": {
        "name": "vault_diagram_save",
        "script": "vault_diagram_save.py",
        "group": "Diagramas",
        "purpose": "Guarda diagramas Mermaid/ASCII/PlantUML con frontmatter categorizado.",
        "params": {
            "project": {
                "type": "string",
                "required": True,
                "description": "Proyecto relacionado",
                "validators": [],
            },
            "title": {
                "type": "string",
                "required": True,
                "description": "Título del diagrama",
                "validators": ["not_empty"],
            },
            "diagram_type": {
                "type": "string",
                "required": True,
                "description": "Tipo: mermaid, ascii, plantuml",
                "validators": ["enum:mermaid,ascii,plantuml"],
            },
            "category": {
                "type": "string",
                "required": True,
                "description": "Categoría: entity, component, sequence, dependency, flow, state, lifecycle",
                "validators": [
                    "enum:entity,component,sequence,dependency,flow,state,lifecycle"
                ],
            },
            "content": {
                "type": "string",
                "required": True,
                "description": "Contenido del diagrama (sin backticks)",
                "validators": [],
            },
            "description": {
                "type": "string",
                "required": False,
                "description": "Descripción opcional",
                "validators": [],
            },
        },
        "guards": [],
        "side_effects": ["Crea nota en 06_Diagrams/{category}/"],
        "example": 'python vault_diagram_save.py --project "mi-api" --title "User Flow" --diagram_type "mermaid" --category "flow" --content "graph TD\\n  A --> B"',
        "related": ["vault_relation_add", "vault_graph"],
    },
    "vault_relation_add": {
        "name": "vault_relation_add",
        "script": "vault_relation_add.py",
        "group": "Diagramas",
        "purpose": "Agrega relaciones entre entidades y genera ERD automático.",
        "params": {
            "project": {
                "type": "string",
                "required": True,
                "description": "Proyecto",
                "validators": [],
            },
            "to": {
                "type": "string",
                "required": True,
                "description": "Entidad destino",
                "validators": ["not_empty"],
            },
            "label": {
                "type": "string",
                "required": False,
                "description": "Etiqueta de la relación",
                "validators": [],
            },
        },
        "guards": [],
        "side_effects": ["Actualiza relaciones en 07_Knowledge/"],
        "example": 'python vault_relation_add.py --project "mi-api" --from "User" --to "Order" --relation_type "has_many" --cardinality "1:N"',
        "related": ["vault_diagram_save", "vault_code_relation"],
    },
    "vault_code_module": {
        "name": "vault_code_module",
        "script": "vault_code_module.py",
        "group": "Código",
        "purpose": "Genera templates de módulos de código con IEEE 1016.",
        "params": {
            "scan-path": {"ruta": "externa"},
            "project": {
                "type": "string",
                "required": True,
                "description": "Proyecto",
                "validators": [],
            },
            "language": {
                "type": "string",
                "required": True,
                # E-29: sin enum; la función normaliza con lower() y admite
                # LANGUAGES completo (java, c, cpp...), que el enum rechazaba.
                "description": "Lenguaje (p. ej. python, javascript, typescript, go, rust, java); sin distinguir mayúsculas",
                "validators": [],
            },
        },
        "guards": [],
        "side_effects": ["Crea nota en 11_Code/{project}/"],
        "example": 'python vault_code_module.py --project "mi-api" --file_path "src/auth.py" --description "Modulo de autenticacion" --language "python"',
        "related": ["vault_code_map", "vault_code_relation", "vault_diagram_save"],
    },
    "vault_code_map": {
        "name": "vault_code_map",
        "script": "vault_code_map.py",
        "group": "Código",
        "purpose": "Genera mapa de dependencias entre módulos de código.",
        "params": {
            "project": {
                "type": "string",
                "required": True,
                "description": "Proyecto",
                "validators": [],
            },
        },
        "guards": [],
        "side_effects": ["Genera 11_Code/{project}/map.md con diagrama"],
        "example": 'python vault_code_map.py --project "mi-api"',
        "related": ["vault_code_module", "vault_code_relation", "vault_graph"],
    },
    "vault_code_relation": {
        "name": "vault_code_relation",
        "script": "vault_code_relation.py",
        "group": "Código",
        "purpose": "Registra y visualiza relaciones entre componentes de código.",
        "params": {
            "project": {
                "type": "string",
                "required": True,
                "description": "Proyecto",
                "validators": [],
            },
        },
        "guards": [],
        "side_effects": ["Actualiza índice de relaciones en 11_Code/"],
        "example": 'python vault_code_relation.py --project "mi-api" --from_file "auth.py" --to_file "user.py" --relation_type "imports"',
        "related": ["vault_code_map", "vault_code_module"],
    },
    "vault_code_query": {
        "name": "vault_code_query",
        "script": "vault_code_query.py",
        "group": "Código",
        "purpose": "Consulta información del índice de código o detecta features, capacidades y flujos en un repo (solo lectura).",
        "params": {
            "project": {
                "type": "string",
                "required": False,
                "description": "Filtrar por proyecto",
                "validators": [],
            },
            "scan-path": {
                "type": "string",
                "required": False,
                "description": "Ruta interna o externa de código a escanear en solo lectura (features y flujos)",
                "validators": [],
                "ruta": "externa",
            },
            "feature": {
                "type": "string",
                "required": False,
                "description": "Filtro opcional de feature/capacidad al usar --scan-path",
                "validators": [],
            },
        },
        "guards": [],
        "side_effects": [],
        "example": 'python vault_code_query.py --project "mi-api" --list\npython vault_code_query.py --project "mi-api" --class "AuthService" --deps',
        "related": ["vault_code_map", "vault_search"],
    },
    "vault_code_sync": {
        "name": "vault_code_sync",
        "script": "vault_code_sync.py",
        "group": "Código",
        "purpose": "Sincroniza estado del código con el vault.",
        "params": {
            "scan-dir": {"ruta": "externa"},
            "project": {
                "type": "string",
                "required": True,
                "description": "Proyecto",
                "validators": [],
            },
        },
        "guards": [],
        "side_effects": ["Actualiza 11_Code/{project}/index.json",
        "Con --fix: inyecta @vault: en los ficheros fuente del proyecto, FUERA del vault (AP-36: el side effect se declara para poder revisarlo)"],
        "example": 'python vault_code_sync.py --project "mi-api"\npython vault_code_sync.py --project "mi-api" --dry-run',
        "related": ["vault_code_map", "vault_code_review", "vault_reindex"],
    },
    "vault_code_review": {
        "name": "vault_code_review",
        "script": "vault_code_review.py",
        "group": "Código",
        "purpose": (
            "Revisión determinista de PR, diff o archivos fuente guiada por el vault: "
            "resuelve etiquetas @vault: por archivo y símbolo (incluidos IDs cortos como "
            "REQ-042), trae reglas vivas de negocio, cruza PAT-10 y matriz RDD, audita "
            "seguridad e higiene en líneas añadidas, calcula impacto documental y genera "
            "visor web HTML clicable opcional."
        ),
        "params": {
            "path": {
                "type": "string",
                "required": False,
                "ruta": "externa",
                "description": "Ruta al repositorio o carpeta de código fuente",
            },
            "project": {
                "type": "string",
                "required": False,
                "description": "Slug del proyecto para resolver repo enlazado y desambiguar IDs cortos",
                "validators": [],
            },
            "base": {
                "type": "string",
                "required": False,
                "description": "Referencia git base del diff (ej: main)",
            },
            "head": {
                "type": "string",
                "required": False,
                "description": "Referencia git destino del diff (default: HEAD)",
            },
            "staged": {
                "type": "boolean",
                "required": False,
                "description": "Revisar solo cambios en staging",
            },
            "files": {
                "type": "array",
                "items": {"type": "string"},
                "required": False,
                "ruta": "externa",
                "description": "Lista explícita de archivos fuente a revisar",
            },
            "run_linters": {
                "type": "boolean",
                "required": False,
                "description": "Ejecutar linters instalados sobre archivos tocados",
            },
            "no_rdd": {
                "type": "boolean",
                "required": False,
                "description": "Omitir matriz de trazabilidad RDD",
            },
            "html_preview": {
                "type": "boolean",
                "required": False,
                "description": "Generar visor web HTML autocontenido con @vault: clicables en 19_Audits/previews/",
            },
            "save": {
                "type": "boolean",
                "required": False,
                "description": "Guardar acta de revisión en 19_Audits/code-review/",
            },
            "report": {
                "type": "boolean",
                "required": False,
                "description": "Emitir salida legible en Markdown",
            },
            "strict": {
                "type": "boolean",
                "required": False,
                "description": "Fallar con exit 1 si el veredicto es REQUEST_CHANGES",
            },
        },
        "guards": ["AP-36", "AP-44", "AP-46", "AP-51", "AP-60", "AP-72", "PAT-10"],
        "side_effects": [
            "Con --save: guarda acta de revisión en 19_Audits/code-review/",
            "Con --html-preview: genera visor web HTML clicable en 19_Audits/previews/",
        ],
        "example": 'python vault_code_review.py --project "mi-api"',
        "related": ["vault_code_sync", "vault_code_tag", "vault_drift_detect", "vault_security_scan"],
    },
    "vault_code_tag": {
        "name": "vault_code_tag",
        "script": "vault_code_tag.py",
        "group": "Código",
        "purpose": "Etiqueta archivos, namespaces, clases o métodos con @vault: (ruta o ID corto como REQ-042) y @norm, y resuelve las reglas vivas del vault.",
        "params": {
            "link-vault": {"type": "string", "required": False, "description": "Nota o ID corto (@vault:) a enlazar (ej: REQ-042#redondeo)"},
            "unlink-vault": {"type": "boolean", "required": False, "description": "Elimina el enlace @vault: de cabecera"},
            "symbol": {"type": "string", "required": False, "description": "Método, función, clase o namespace objetivo (ej: calcular_iva, FacturaService, Facturacion.Impuestos)"},
            "file": {"type": "string", "required": False, "description": "Ruta del archivo fuente a etiquetar, escanear o resolver", "ruta": "externa"},
            "resolve": {"type": "boolean", "required": False, "description": "Resuelve todos los @vault: del archivo y devuelve las reglas vivas del vault"},
            "html-preview": {"type": "boolean", "required": False, "description": "Con --resolve, genera visor web HTML autocontenido con enlaces @vault: clicables"},
            "scan": {"type": "boolean", "required": False, "description": "Escanea @vault: (archivo y símbolos) y @norm en un archivo"},
            "project": {"type": "string", "required": False, "description": "Proyecto para desambiguar IDs cortos"},
            "title": {"type": "string", "required": False, "description": "Título descriptivo para --link-vault"},
            "list": {"type": "boolean", "required": False, "description": "Lista etiquetas registradas"},
            "define": {"type": "string", "required": False, "description": "Define una etiqueta @norm personalizada"},
            "apply": {"type": "string", "required": False, "description": "Aplica una etiqueta @norm al archivo"},
            "remove": {"type": "string", "required": False, "description": "Elimina una etiqueta @norm del archivo"},
            "name": {"type": "string", "required": False, "description": "Nombre de la etiqueta @norm"},
            "description": {"type": "string", "required": False, "description": "Descripción de la etiqueta @norm"},
            "prefix": {"type": "string", "required": False, "description": "Filtra --list por prefijo"},
            "tag-note": {"type": "string", "required": False, "description": "Crea nota en el vault documentando la etiqueta"},
        },
        "guards": [],
        "side_effects": ["Inserta/actualiza @vault: o @norm en el archivo fuente y 00_System/code-tag-registry.json"],
        "example": ('python vault_code_tag.py --list\n'
                    'python vault_code_tag.py --define cr-ejemplo --name '
                    '"Ejemplo" --description "Etiqueta de prueba"'),
        "related": ["vault_code_review", "vault_code_sync", "vault_code_module", "vault_tags"],
    },
    "vault_flow_save": {
        "name": "vault_flow_save",
        "script": "vault_flow_save.py",
        "group": "Flujos",
        "purpose": "Guarda workflows, pipelines, lifecycles y dataflows con diagrama Mermaid, o escanea un repo con --scan-path.",
        "params": {
            "project": {
                "type": "string",
                "required": True,
                "description": "Proyecto",
                "validators": [],
            },
            "scan-path": {
                "type": "string",
                "required": False,
                "description": "Ruta interna o externa de código para detectar y persistir flujos de valor",
                "validators": [],
                "ruta": "externa",
            },
            "feature": {
                "type": "string",
                "required": False,
                "description": "Filtro opcional de feature/capacidad al usar --scan-path",
                "validators": [],
            },
            "max-flows": {
                "type": "integer",
                "required": False,
                "description": "Máximo de flujos a persistir con --scan-path (default: 10)",
                "validators": [],
            },
            "name": {
                "type": "string",
                "required": False,
                "description": "Nombre del flujo",
                "validators": ["not_empty"],
            },
            "type": {
                "type": "string",
                "required": False,
                "description": "Tipo: workflow, pipeline, lifecycle, dataflow",
                "validators": ["enum:workflow,pipeline,lifecycle,dataflow"],
            },
            "description": {
                "type": "string",
                "required": False,
                "description": "Descripción",
                "validators": ["min_length:10"],
            },
            "mermaid": {
                "type": "string",
                "required": False,
                "description": "Diagrama Mermaid (sin backticks)",
                "validators": [],
            },
            "actors": {
                "type": "string",
                "required": False,
                "description": "Actores separados por coma",
                "validators": [],
            },
        },
        "guards": [],
        "side_effects": ["Crea nota en 13_Flows/{type}/"],
        "example": 'python vault_flow_save.py --project "mi-api" --name "User Registration" --type workflow --description "Full process" --mermaid "flowchart TD\\n  A --> B"',
        "related": ["vault_diagram_save", "vault_graph"],
    },
    "vault_pattern_save": {
        "name": "vault_pattern_save",
        "script": "vault_pattern_save.py",
        "group": "Patrones",
        "purpose": "Guarda patrones arquitectónicos en el vault o persiste los detectados en un repo (--scan-path).",
        "params": {
            "scan-path": {"ruta": "externa"},
            "name": {
                "type": "string",
                "required": True,
                "description": "Nombre del patrón",
                "validators": ["not_empty"],
            },
            "description": {
                "type": "string",
                "required": True,
                "description": "Descripción del patrón",
                "validators": ["min_length:20"],
            },
        },
        "guards": [],
        "side_effects": [
            "Crea nota en 05_Patterns/",
            "Reescribe 05_Patterns/index.json desde las notas (--rebuild-index)",
            "Registra patrones detectados con evidencia en 05_Patterns/ (--scan-path)",
        ],
        "example": 'python vault_pattern_save.py --project "mi-api" --name "Repository" --type "architecture" --status "implementado" --description "Abstraccion de acceso a datos"\npython vault_pattern_save.py --rebuild-index',
        "related": ["vault_pattern_list", "vault_code_module"],
    },
    "vault_pattern_list": {
        "name": "vault_pattern_list",
        "script": "vault_pattern_list.py",
        "group": "Patrones",
        "purpose": "Lista patrones registrados, publica el catálogo canónico (--catalog) o detecta patrones en un repo interno o externo (--scan-path).",
        "params": {
            "scan-path": {"ruta": "externa"},
        },
        "guards": [],
        "side_effects": [],
        "example": 'python vault_pattern_list.py\npython vault_pattern_list.py --type "architecture"\npython vault_pattern_list.py --catalog',
        "related": ["vault_pattern_save", "vault_search"],
    },
    "vault_knowledge_save": {
        "name": "vault_knowledge_save",
        "script": "vault_knowledge_save.py",
        "execution_module": "vault_toolkit.operations.vault_knowledge_save",
        "group": "Conocimiento",
        "purpose": "Guarda conocimiento estructurado por tema.",
        "params": {
            "category": {
                "type": "string",
                "required": True,
                "description": "Categoría; los valores válidos son vault.autoria.conocimiento.CATEGORIES",
                "validators": ["not_empty"],
            },
            "title": {
                "type": "string",
                "required": True,
                "description": "Título del conocimiento",
                "validators": ["not_empty"],
            },
            "content": {
                "type": "string",
                "required": True,
                "description": "Contenido estructurado",
                "validators": ["min_lines:3"],
            },
            "tags": {
                "type": "string",
                "required": False,
                "description": "Tags separados por espacio",
                "validators": [],
            },
            "topic": {
                "type": "string",
                "required": False,
                "description": "Tópico(s) de qué trata el conocimiento (ADR-0020); fuera del vocabulario avisa en topic_warning",
                "validators": [],
            },
        },
        "guards": [],
        "side_effects": ["Crea nota en 07_Knowledge/<carpeta de la categoría>/ (CATEGORY_FOLDERS); el tópico no decide la carpeta (ADR-0020)"],
        "example": 'python vault_knowledge_save.py --category "concept" --title "Clean Architecture" --content "# Clean Architecture" --tags "architecture clean"',
        "related": ["vault_knowledge_get", "vault_search"],
    },
    "vault_knowledge_get": {
        "name": "vault_knowledge_get",
        "script": "vault_knowledge_get.py",
        "execution_module": "vault_toolkit.operations.vault_knowledge_get",
        "group": "Conocimiento",
        "purpose": "Recupera conocimiento por tema o búsqueda.",
        "params": {
            "query": {
                "type": "string",
                "required": False,
                "description": "Palabra clave",
                "validators": [],
            },
            "limit": {
                "type": "int",
                "required": False,
                "description": "Límite de resultados (default: 10)",
                "validators": ["min:1", "max:50"],
            },
        },
        "guards": [],
        "side_effects": [],
        "example": 'python vault_knowledge_get.py --query "architecture"\npython vault_knowledge_get.py --query "clean"',
        "related": ["vault_knowledge_save", "vault_search"],
    },
    "vault_backup": {
        "name": "vault_backup",
        "script": "vault_backup.py",
        "group": "Backups",
        "purpose": "Crea backup del vault en carpeta timestamped.",
        "params": {
            "label": {
                "type": "string",
                "required": False,
                "description": "Etiqueta opcional",
                "validators": [],
            },
        },
        "guards": [],
        "side_effects": ["Crea carpeta en vault-backups/"],
        "example": 'python vault_backup.py\npython vault_backup.py --label "pre-migration"',
        "related": ["vault_backup_list", "vault_restore"],
    },
    "vault_backup_list": {
        "name": "vault_backup_list",
        "script": "vault_backup_list.py",
        "group": "Backups",
        "purpose": "Lista backups disponibles.",
        "params": {
            "limit": {
                "type": "int",
                "required": False,
                "description": "Cantidad máxima (default: 20)",
                "validators": ["min:1", "max:100"],
            },
        },
        "guards": [],
        "side_effects": [],
        "example": "python vault_backup_list.py\npython vault_backup_list.py --limit 5",
        "related": ["vault_backup", "vault_restore"],
    },
    "vault_restore": {
        "name": "vault_restore",
        "script": "vault_restore.py",
        "group": "Backups",
        "purpose": "Restaura vault desde backup.",
        "params": {
        },
        "guards": ["Confirmar antes de sobreescribir"],
        "side_effects": ["Sobreescribe archivos del vault"],
        "example": 'python vault_restore.py --backup_name "2026-06-24_120000" --confirm true',
        "related": ["vault_backup", "vault_backup_list"],
    },
    "vault_env_save": {
        "name": "vault_env_save",
        "script": "vault_env_save.py",
        "group": "Infraestructura",
        "purpose": "Guarda variables de entorno y secretos para un proyecto.",
        "params": {
            "project": {
                "type": "string",
                "required": True,
                "description": "Proyecto",
                "validators": [],
            },
            "environment": {
                "type": "string",
                "required": True,
                # E-29: la CLI admite cualquier entorno (su ejemplo usa
                # "production"); el enum dev/staging/prod lo rechazaba por MCP.
                "description": "Entorno (p. ej. dev, staging, production, test, ci)",
                "validators": [],
            },
        },
        "guards": ["No guardar secrets en texto plano"],
        "side_effects": ["Crea nota en 09_Infrastructure/{project}/"],
        "example": 'python vault_env_save.py --project "mi-api" --environment "prod" --vars \'[{"name": "DB_HOST", "default": "localhost"}]\'',
        "related": ["vault_env_matrix", "vault_infra_save"],
    },
    "vault_env_matrix": {
        "name": "vault_env_matrix",
        "script": "vault_env_matrix.py",
        "group": "Infraestructura",
        "purpose": "Genera matriz comparativa de entornos.",
        "params": {
            "project": {
                "type": "string",
                "required": True,
                "description": "Proyecto",
                "validators": [],
            },
        },
        "guards": [],
        "side_effects": ["Genera 09_Infrastructure/{project}/matrix.md"],
        "example": 'python vault_env_matrix.py --project "mi-api" --env "prod"',
        "related": ["vault_env_save", "vault_infra_map"],
    },
    "vault_infra_save": {
        "name": "vault_infra_save",
        "script": "vault_infra_save.py",
        "group": "Infraestructura",
        "purpose": "Guarda documentación de infraestructura.",
        "params": {
            "project": {
                "type": "string",
                "required": True,
                "description": "Proyecto",
                "validators": [],
            },
            "description": {
                "type": "string",
                "required": False,
                "description": "Descripción",
                "validators": [],
            },
        },
        "guards": [],
        "side_effects": ["Crea nota en 09_Infrastructure/{project}/"],
        "example": 'python vault_infra_save.py --name "prod-cluster" --type "server" --description "Cluster productivo" --config \'{"region": "us-east-1"}\'',
        "related": ["vault_infra_map", "vault_env_save"],
    },
    "vault_infra_map": {
        "name": "vault_infra_map",
        "script": "vault_infra_map.py",
        "group": "Infraestructura",
        "purpose": "Genera mapa visual de infraestructura en Mermaid.",
        "params": {
            "project": {
                "type": "string",
                "required": True,
                "description": "Proyecto",
                "validators": [],
            },
            "location": {
                "type": "string",
                "required": False,
                "description": "Ubicación geográfica",
                "validators": [],
            },
        },
        "guards": [],
        "side_effects": ["Genera diagrama en 09_Infrastructure/{project}/"],
        "example": 'python vault_infra_map.py --project "mi-api" --location "cloud-aws"',
        "related": ["vault_infra_save", "vault_diagram_save"],
    },
    "vault_security_scan": {
        "name": "vault_security_scan",
        "script": "vault_security_scan.py",
        "group": "Seguridad",
        "purpose": (
            "Escaneo de seguridad del código de un proyecto (OWASP/CWE) por "
            "extensión de código; las notas .md no se escanean."
        ),
        "params": {
            "path": {"ruta": "externa"},
            "project": {
                "type": "string",
                "required": False,
                "description": "Proyecto específico",
                "validators": [],
            },
        },
        "guards": [],
        "side_effects": ["Genera reporte en 02_Observability/vulnerabilities/"],
        "example": 'python vault_security_scan.py --path "src/" --project "mi-api"\npython vault_security_scan.py --path "src/" --project "mi-api" --categories secrets command_injection --save_findings false',
        "related": ["vault_audit", "vault_log_error"],
    },
    "vault_drift_detect": {
        "name": "vault_drift_detect",
        "script": "vault_drift_detect.py",
        "group": "Drift Detection",
        "purpose": (
            "Detecta cambios de código sin documentar: compara el código del "
            "proyecto con un snapshot y cruza lo cambiado con la documentación "
            "del vault (AP-08 con --mode vigencia)."
        ),
        "params": {
            "project": {
                "type": "string",
                "required": True,
                "description": "Proyecto",
                "validators": [],
            },
            "path": {
                "ruta": "externa",
                "type": "string",
                "required": False,
                "description": "Raíz del código a escanear; por defecto, el repo enlazado con vault_project --link",
                "validators": [],
            },
        },
        "guards": [],
        "side_effects": [
            "--mode snapshot escribe el snapshot de sesión en 00_System/ y, sobre git, "
            "repo.synced_commit en la ficha del proyecto",
        ],
        "example": (
            'python vault_drift_detect.py --path "src/" --project "mi-api" --mode snapshot\n'
            'python vault_drift_detect.py --path "src/" --project "mi-api" --mode status'
        ),
        "related": ["vault_audit", "vault_env_matrix"],
    },
    "vault_impact": {
        "name": "vault_impact",
        "script": "vault_impact.py",
        "group": "Propagación",
        "purpose": "Análisis de impacto en cascada de cambios.",
        "params": {
        },
        "guards": [],
        "side_effects": [],
        "example": 'python vault_impact.py --changed "01_Projects/mi-api/overview.md" --max-hops "2"\npython vault_impact.py --since "2026-01-01" --min-risk "high"',
        "related": ["vault_propagate", "vault_graph"],
    },
    "vault_propagate": {
        "name": "vault_propagate",
        "script": "vault_propagate.py",
        "group": "Propagación",
        "purpose": "Propaga cambios entre notas relacionadas.",
        "params": {
        },
        "guards": [],
        "side_effects": ["Actualiza notas relacionadas"],
        "example": ('python vault_propagate.py --changed "01_Projects/mi-api/overview.md" --queue-report\n'
                    'python vault_propagate.py --changed "01_Projects/mi-api/overview.md" --action notify'),
        "related": ["vault_impact", "vault_write"],
    },
    "vault_qa_save": {
        "name": "vault_qa_save",
        "script": "vault_qa_save.py",
        "group": "Tests",
        "purpose": "Registra planes de test, métricas, reportes y estrategias QA en 21_QA/.",
        "params": {
            "project": {
                "type": "string",
                "required": True,
                "description": "Slug del proyecto",
                "validators": [],
            },
            "type": {
                "type": "string",
                "required": True,
                "description": "Tipo: test-plan | qa-metrics | qa-report | qa-strategy | coverage-report",
                "validators": ["one_of:test-plan,qa-metrics,qa-report,qa-strategy,coverage-report"],
            },
            "title": {
                "type": "string",
                "required": True,
                "description": "Título del documento QA",
                "validators": ["not_empty"],
            },
            "description": {
                "type": "string",
                "required": True,
                "description": "Descripción del documento QA",
                "validators": ["not_empty"],
            },
            "status": {
                "type": "string",
                "required": False,
                "description": "Estado: draft | review | approved | published | archived",
                "validators": ["one_of:draft,review,approved,published,archived"],
            },
        },
        "guards": [],
        "side_effects": ["Crea 21_QA/.qa-index.json si no existe"],
        "example": 'python vault_qa_save.py --project "mi-api" --type "test-plan" --title "Plan de Pruebas v2" --description "Plan de pruebas de la API para la v2"',
        "related": ["vault_test_save", "vault_quality_dashboard"],
    },
    "vault_quality_check": {
        "name": "vault_quality_check",
        "script": "vault_quality_check.py",
        "group": "Data Quality",
        "purpose": "Verifica calidad de datos del vault.",
        "params": {
        },
        "guards": [],
        "side_effects": ["Genera reporte en 00_System/"],
        "example": 'python vault_quality_check.py\npython vault_quality_check.py --min-score 0.7',
        "related": ["vault_audit", "vault_fundamentals"],
    },
    "vault_quality_dashboard": {
        "name": "vault_quality_dashboard",
        "script": "vault_quality_dashboard.py",
        "group": "Tests",
        "purpose": "Genera dashboard de calidad operacional en 02_Observability/qa/ combinando quality-index, tag-registry, qa-index y tests-index.",
        "params": {},
        "guards": [],
        "side_effects": ["Genera 02_Observability/qa/quality-dashboard.md"],
        "example": "python vault_quality_dashboard.py\npython vault_quality_dashboard.py --check",
        "related": ["vault_quality_check", "vault_qa_save", "vault_test_save"],
    },
    "vault_fundamentals": {
        "name": "vault_fundamentals",
        "script": "vault_fundamentals.py",
        "group": "Data Quality",
        "purpose": "Métricas fundamentales del vault.",
        "params": {},
        "guards": [],
        "side_effects": [
            "Con --framework/--doc escribe el marco de datos y la documentación derivada (en el checkout del estándar)",
        ],
        "example": "python vault_fundamentals.py",
        "related": ["vault_audit", "vault_quality_check"],
    },
    "vault_project": {
        "name": "vault_project",
        "script": "vault_project.py",
        "group": "Vista del Proyecto",
        "purpose": "Registro de proyectos (AP-63): lista, resuelve nombre->slug, audita fantasmas, da de alta con alias, enlaza la ruta local en 00_System/.local/, la desenlaza (unlink) y da de baja proyectos sin notas (remove).",
        "params": {
            "list": {"type": "boolean", "required": False, "description": "Lista proyectos, alias, ambigüedades e incidencias", "validators": []},
            "resolve": {"type": "string", "required": False, "description": "Nombre o alias a resolver a su slug canónico", "validators": []},
            "audit": {"type": "boolean", "required": False, "description": "Notas cuyo project: no resuelve y claves no canónicas (solo lectura)", "validators": []},
            "add": {"type": "string", "required": False, "description": "Slug a registrar, o al que sumar alias si ya existe", "validators": []},
            "link": {"type": "string", "required": False, "description": "Proyecto cuya ruta local se guarda (con path)", "validators": []},
            "rebuild": {"type": "boolean", "required": False, "description": "Regenera 00_System/project-registry.json", "validators": []},
            "title": {"type": "string", "required": False, "description": "Título de la ficha (con add)", "validators": []},
            "alias": {"type": "array", "required": False, "description": "Alias del proyecto (con add)", "validators": []},
            "status": {"type": "string", "required": False, "description": "Estado de la ficha nueva (con add; default in-progress)", "validators": ["enum:approved,archived,deprecated,draft,implemented,in-progress,obsolete,planned,reviewed,stub,template,verified"]},
            "unlink": {"type": "string", "required": False, "description": "Proyecto cuya ruta local (y la del vault) se quita de esta máquina; con path, solo si es la enlazada", "validators": []},
            "remove": {"type": "string", "required": False, "description": "Da de baja el proyecto del registro; se niega mientras le quede alguna nota (nunca borra notas)", "validators": []},
            "path": {"type": "string", "required": False, "description": "Ruta local del repositorio (con link o unlink)", "validators": [], "ruta": "externa"},
        },
        "guards": ["AP-63: un nombre de proyecto resuelve a un único slug o la tool falla"],
        "side_effects": [
            "Crea 01_Projects/<slug>/project.md (add)",
            "Escribe 00_System/.local/project-paths.json y su .gitignore (link)",
            "Escribe 00_System/project-registry.json (rebuild)",
            "Quita la entrada de 00_System/.local/project-paths.json y vault-paths.json (unlink)",
            "Borra 01_Projects/<slug>/ (solo index.md derivados) y rehace project-registry.json (remove)",
        ],
        "example": 'python vault_project.py --add ans --title "ANS" --alias ans-api\npython vault_project.py --resolve "ANS API"\npython vault_project.py --audit\npython vault_project.py --unlink ans',
        "related": ["vault_project_status", "vault_project_overview"],
    },
    "vault_project_status": {
        "name": "vault_project_status",
        "script": "vault_project_status.py",
        "group": "Vista del Proyecto",
        "purpose": (
            "Actualiza el estado de un proyecto: escribe status.md y anota el "
            "cambio en su changelog.md (--status y --summary obligatorios)."
        ),
        "params": {
            "project": {
                "type": "string",
                "required": True,
                "description": "Slug del proyecto",
                "validators": [],
            },
        },
        "guards": [],
        "side_effects": [
            "Con --status/--summary escribe el status del proyecto y anota la entrada en su changelog",
        ],
        "example": 'python vault_project_status.py --project "mi-api" --status "en_desarrollo" --summary "Sprint 3 en curso"',
        "related": ["vault_project_overview", "vault_audit"],
    },
    "vault_project_overview": {
        "name": "vault_project_overview",
        "script": "vault_project_overview.py",
        "group": "Vista del Proyecto",
        "purpose": "Genera overview consolidado de proyecto.",
        "params": {
            "project": {
                "type": "string",
                "required": True,
                "description": "Slug del proyecto",
                "validators": [],
            },
            "description": {
                "type": "string",
                "required": False,
                "description": "Descripción del proyecto",
                "validators": [],
            },
            "runtime": {
                "type": "string",
                "required": False,
                "description": "Runtime (ej: Node.js 20)",
                "validators": [],
            },
            "extra_sections": {
                "type": "string",
                "required": False,
                "description": "Secciones extra en JSON",
                "validators": ["valid_json"],
            },
        },
        "guards": [],
        "side_effects": ["Crea/actualiza 01_Projects/{slug}/overview.md"],
        "example": 'python vault_project_overview.py --project "mi-api" --description "REST API" --runtime "Node.js 20"',
        "related": ["vault_project_status", "vault_audit"],
    },
    "vault_section_index": {
        "name": "vault_section_index",
        "script": "vault_section_index.py",
        "group": "Índices",
        "purpose": "Genera índice de una sección del vault.",
        "params": {
            # `--folder` es obligatorio salvo `--heal`. El servidor Node
            # impone el `required` del schema (L1240), así que NO puede ir
            # `required: true`: la vía condicional es del propio runtime
            # (`--folder es requerido (o usar --heal)`) y aquí solo se
            # publica. La obligatoriedad condicional la declara
            # `required_args` de la spec, y la vigila
            # `tests/test_spec_required_es_verdad.py` por conducta.
            "folder": {
                "type": "string",
                "required": False,
                "description": (
                    "Sección a indexar (requerida salvo con --heal)"
                ),
                "validators": [],
            },
        },
        "guards": [],
        "side_effects": ["Genera {section}/index.md"],
        "example": 'python vault_section_index.py --folder "01_Projects"',
        "related": ["vault_master_index", "vault_reindex"],
    },
    "vault_master_index": {
        "name": "vault_master_index",
        "script": "vault_master_index.py",
        "group": "Índices",
        "purpose": "Genera índice maestro del vault.",
        # `include_subdirs` se publicaba y el parser no tenía **ningún**
        # `add_argument`: la invocación MCP moría en `unrecognized arguments`.
        # `check_params` no lo veía porque saltaba las tools con `argparse`
        # vacío —«sin argparse legible no hay contra qué comparar»—, que es
        # justo el caso en que todo lo publicado sobra.
        "params": {},
        "guards": [],
        # El fichero real es `99_Index/index.md`. `master-index.md` no lo
        # escribe nadie: el side effect declarado apuntaba a una ruta que no
        # existe, y es la que un consumidor mira para saber si hubo trabajo.
        "side_effects": ["Genera 99_Index/index.md"],
        "example": "python vault_master_index.py",
        "related": ["vault_section_index", "vault_reindex"],
    },
    "vault_timeline": {
        "name": "vault_timeline",
        "script": "vault_timeline.py",
        "group": "Línea de Tiempo",
        "purpose": "Genera línea temporal de eventos del vault.",
        "params": {
            "project": {
                "type": "string",
                "required": False,
                "description": "Filtrar por proyecto",
                "validators": [],
            },
        },
        "guards": [],
        "side_effects": [],
        "example": "python vault_timeline.py\npython vault_timeline.py --project mi-api --limit 20",
        "related": ["vault_audit", "vault_change_log"],
    },
    "vault_change_log": {
        "name": "vault_change_log",
        "script": "vault_change_log.py",
        "group": "Change Log",
        "purpose": "Genera registro de cambios del vault.",        "params": {
            "project": {
                "type": "string",
                "required": False,
                "description": "Proyecto específico",
                "validators": [],
            },
        },
        "guards": [],
        "side_effects": [
            "Registra el cambio en el changelog del vault (con --propagate encola la propagación)",
        ],
        "example": 'python vault_change_log.py --query --last 10\npython vault_change_log.py --action "updated" --path "01_Projects/mi-api/overview.md" --summary "Revision"',
        "related": ["vault_timeline", "vault_audit"],
    },
    "vault_gobernanza": {
        "name": "vault_gobernanza",
        "group": "Salud del Vault",
        "purpose": "Valida contenido contra las normas de gobernanza del MCP (secret scan, content gate, brackets, Mermaid).",
        "params": {
            "content": {
                "type": "string",
                "required": True,
                "description": "Contenido a validar",
                "validators": [],
            },
            "folder": {
                "type": "string",
                "required": False,
                "description": "Carpeta destino (para path-anchored links)",
            },
            "vault_root": {
                "type": "string",
                "required": False,
                "description": "Ruta al vault",
            },
            "format": {
                "type": "string",
                "required": False,
                "description": "Formato de salida (json o text)",
            },
            "trace": {
                "type": "boolean",
                "required": False,
                "description": "Incluir trace de validación",
            },
        },
        "guards": [],
        "side_effects": [],
        "status": "active",
        "exposed_via_mcp": True,
        "execution_module": "vault.gobernanza.tool",
    },
    "vault_ai_decision": {
        "name": "vault_ai_decision",
        "script": "vault_ai_decision.py",
        "group": "IA Governance",
        "purpose": "Registra decisiones de IA del proyecto.",
        "params": {
            "project": {
                "type": "string",
                "required": True,
                "description": "Proyecto",
                "validators": [],
            },
            "rationale": {
                "type": "string",
                "required": True,
                "description": "Razón de la decisión",
                "validators": ["min_length:20"],
            },
            "alternatives": {
                "type": "string",
                "required": False,
                "description": "Alternativas consideradas",
                "validators": [],
            },
        },
        "guards": [],
        "side_effects": ["Crea nota en 16_AI_Governance/decisions/"],
        "example": 'python vault_ai_decision.py --project "mi-api" --title "Elegir PostgreSQL" --decision_type "architectural" --description "Motor de datos del servicio" --rationale "Garantias ACID"',
        "related": ["vault_norms", "vault_audit"],
    },
    "vault_norms": {
        "name": "vault_norms",
        "script": "vault_norms.py",
        "group": "Normas",
        "purpose": "Gestiona normas y estándares del vault.",
        "params": {
        },
        "guards": [],
        "side_effects": [
            "Con --apply/--apply-heal edita las notas de norma del vault",
            "Con --rebuild/--audit escribe el registro de normas y sus artefactos derivados",
        ],
        "example": ('python vault_norms.py --list\n'
                    'python vault_norms.py --show AP-25\n'
                    'python vault_norms.py --audit'),
        "related": ["vault_ai_decision", "vault_audit"],
    },
    "vault_smoke": {
        "name": "vault_smoke",
        "script": "vault_smoke.py",
        "group": "Normas",
        "purpose": (
            "AP-42 — ejecuta el ejemplo documentado de cada tool contra una copia "
            "desechable del vault de pruebas y exige que termine, que emita JSON y "
            "que ese JSON tenga `ok`. Baseline que solo puede encoger."
        ),
        "params": {
            "check": {
                "type": "boolean",
                "required": False,
                "description": "Corre el smoke sobre el catálogo",
                "validators": [],
            },
            "strict": {
                "type": "boolean",
                "required": False,
                "description": "Exit 1 si la deuda creció",
                "validators": [],
            },
            "freeze": {
                "type": "boolean",
                "required": False,
                "description": "Recongela la baseline",
                "validators": [],
            },
            "tool": {
                "type": "string",
                "required": False,
                "description": "Ejecuta el smoke de una sola tool",
                "validators": [],
            },
        },
        "guards": ["AP-42"],
        "side_effects": [cita_repo(rutas.SCRIPTS, "smoke-baseline.json")],
        "example": ("python vault_smoke.py --tool vault_write\n"
                    "python vault_smoke.py --tool vault_search"),
        "related": ["vault_mcp_catalog", "vault_noop_audit"],
    },
    "vault_toolkit_audit": {
        "name": "vault_toolkit_audit",
        "script": "vault_toolkit_audit.py",
        "group": "Normas",
        "purpose": (
            "Verificación funcional del toolkit, tool por tool: que el ejemplo "
            "documentado ejercite la función declarada. Ejecuta TODAS las líneas "
            "`python` del `example` contra copia desechable del sandbox (incluida "
            "la de escritura, que el smoke no corre), contrasta el envelope con "
            "el contrato y con el exit code, mide idempotencia donde se declara, "
            "reparte los hallazgos de paridad CLI↔MCP de los dueños (check_params/"
            "check_sync) y mira cómo falla una `VOAS_*` sin su variable. "
            "Baseline que solo encoge; --doc regenera el informe derivado."
        ),
        "params": {
            "todo": {
                "type": "boolean",
                "required": False,
                "description": "Barrido completo del catálogo",
                "validators": [],
            },
            "tools": {
                "type": "string",
                "required": False,
                "description": "Lista separada por comas de tools a auditar",
                "validators": [],
            },
            "grupo": {
                "type": "array",
                "required": False,
                "description": "Número(s) de grupo según scripts/README.md (una ola)",
                "validators": [],
            },
            "check": {
                "type": "boolean",
                "required": False,
                "description": "Exit 1 con deuda nueva no congelada",
                "validators": [],
            },
            "strict": {
                "type": "boolean",
                "required": False,
                "description": "junto a --check: la deuda congelada aún en rojo también falla",
                "validators": [],
            },
            "freeze": {
                "type": "boolean",
                "required": False,
                "description": "Recongela la baseline con el veredicto de esta corrida",
                "validators": [],
            },
            "admitir-nuevos": {
                "type": "boolean",
                "required": False,
                "description": "junto a --freeze: admisión explícita (y listado) de deuda nueva",
                "validators": [],
            },
            "doc": {
                "type": "boolean",
                "required": False,
                "description": "Regenera docs/auditorias/auditoria-toolkit.md desde el last-run",
                "validators": [],
            },
        },
        "guards": ["AP-42", "AP-37", "AP-47"],
        "side_effects": [
            cita_repo(rutas.SCRIPTS, "toolkit-audit-baseline.json"),
            cita_repo(rutas.SCRIPTS, "toolkit-audit-last.json"),
            cita_repo(rutas.SCRIPTS, "toolkit-audit-last-parcial.json"),
        ],
        "example": "python vault_toolkit_audit.py --tools vault_voice",
        "related": ["vault_smoke", "vault_noop_audit", "vault_mcp_catalog", "vault_baseline"],
    },
    "vault_voice": {
        "name": "vault_voice",
        "script": "vault_voice.py",
        "group": "Normas",
        "purpose": (
            "AP-43 — refuerzo de normas en el punto de uso. Deriva de NORM_CATALOG "
            "el bloque `vault_says` que wrap_main añade a cada resultado de tool, y "
            "permite consultarlo: qué normas gobiernan una tool concreta y qué "
            "normas no pronuncia ninguna."
        ),
        "params": {
            "tool": {
                "type": "string",
                "required": False,
                "description": "Normas que gobiernan una tool",
                "validators": [],
            },
            "coverage": {
                "type": "boolean",
                "required": False,
                "description": "Normas que ninguna tool pronuncia",
                "validators": [],
            },
        },
        "guards": ["AP-43"],
        "side_effects": [],
        "example": "python vault_voice.py --tool vault_write\npython vault_voice.py --coverage",
        "related": ["vault_norms", "vault_errors"],
    },
    "vault_changelog_check": {
        "name": "vault_changelog_check",
        "script": "vault_changelog_check.py",
        "group": "Normas",
        "purpose": (
            "Contrasta el changelog del manifiesto contra git: que el hash citado "
            "exista, que la fecha coincida con la del commit, que ninguna versión "
            "cerrada siga publicando `git: pending` y que el orden sea decreciente. "
            "Con --fijar-hash cierra la versión en curso sustituyendo el `pending` "
            "por el hash real, que hasta ahora era un commit manual de ritual."
        ),
        "params": {
            "check": {
                "type": "boolean",
                "required": False,
                "description": "Contrasta cada entrada con el commit que cita",
                "validators": [],
            },
            "strict": {
                "type": "boolean",
                "required": False,
                "description": "Exit code 1 ante cualquier problema (uso en CI)",
                "validators": [],
            },
            "list": {
                "type": "boolean",
                "required": False,
                "description": "Tabla de entradas con la fecha real de su commit",
                "validators": [],
            },
            "fijar_hash": {
                "type": "boolean",
                "required": False,
                "description": "Sustituye el `pending` de la versión en curso",
                "validators": [],
            },
            "hash": {
                "type": "string",
                "required": False,
                "description": "Commit a citar con --fijar-hash (por defecto HEAD)",
                "validators": [],
            },
            "dry_run": {
                "type": "boolean",
                "required": False,
                "description": "Con --fijar-hash, no escribe el manifiesto",
                "validators": [],
            },
            "freeze": {
                "type": "boolean",
                "required": False,
                "description": "Anota divergencias de fecha que no se pueden corregir",
                "validators": [],
            },
        },
        "guards": [
            "Usa la fecha de autoría (%as), no la de commit: un rebase reescribe la "
            "segunda y estrenaría divergencias falsas",
            "--fijar-hash no commitea: escribe el manifiesto y devuelve el mensaje "
            "de commit sugerido. Una tool de gobernanza no toca el historial",
            "--freeze se niega a congelar divergencias nuevas (DEBT_WOULD_GROW): la "
            "baseline solo puede encoger",
            "Sin repositorio git no inventa un veredicto: publica git_available: false",
        ],
        "side_effects": [
            "Con --fijar-hash reescribe la entrada de la versión en curso",
            "Con --freeze escribe scripts/changelog-baseline.json",
        ],
        "example": (
            "python vault_changelog_check.py --check --strict\n"
            "python vault_changelog_check.py --list\n"
            "python vault_changelog_check.py --fijar-hash --dry-run"
        ),
        "related": ["vault_doc_counts", "vault_standard_upgrade", "vault_norms"],
    },
    "vault_doc_counts": {
        "name": "vault_doc_counts",
        "script": "vault_doc_counts.py",
        "group": "Normas",
        "purpose": (
            "Guard anti-drift de cifras en documentación: verifica que cada número "
            "escrito a mano en los docs (tools activas, normas, secciones, scripts, "
            "tests) coincida con el registro canónico. El changelog queda excluido: "
            "sus cifras son historia, no drift."
        ),
        "params": {
            "check": {
                "type": "boolean",
                "required": False,
                "description": "Reporta las cifras que divergen del registro",
                "validators": [],
            },
            "fix": {
                "type": "boolean",
                "required": False,
                "description": "Reescribe solo el número, nunca la frase que lo rodea",
                "validators": [],
            },
            "list": {
                "type": "boolean",
                "required": False,
                "description": "Emite los valores vivos derivados del registro",
                "validators": [],
            },
            "strict": {
                "type": "boolean",
                "required": False,
                "description": "Exit code 1 ante cualquier divergencia (uso en CI)",
                "validators": [],
            },
            "no_slow": {
                "type": "boolean",
                "required": False,
                "description": "Omite el conteo de tests (requiere pytest --collect-only)",
                "validators": [],
            },
        },
        "guards": [
            "No reescribe el changelog ni la tabla de versiones (cifras históricas)",
            "Los patrones son deliberadamente específicos: un patrón laxo produce "
            "falsos positivos y el guard acaba desactivado",
        ],
        "side_effects": ["Con --fix reescribe cifras en los documentos vigilados"],
        "example": (
            "python vault_doc_counts.py --list\n"
            "python vault_doc_counts.py --check --strict\n"
            "python vault_doc_counts.py --fix"
        ),
        "related": ["vault_norms", "vault_mcp_catalog", "vault_fundamentals"],
    },
    "vault_doc_sync": {
        "name": "vault_doc_sync",
        "script": "vault_doc_sync.py",
        "group": "Normas",
        "purpose": (
            "Guard anti-drift de nombres entre el registro y scripts/README.md: "
            "toda tool del catálogo tiene sección, toda clave de GROUPS tiene "
            "grupo, y el índice tiene una fila por sección con el ancla resuelta. "
            "Complemento de vault_doc_counts, que vigila las cifras."
        ),
        "params": {
            "check": {
                "type": "boolean",
                "required": False,
                "description": "Reporta tools sin sección, grupos sin sección y filas de índice erróneas",
                "validators": [],
            },
            "fix": {
                "type": "boolean",
                "required": False,
                "description": "Regenera la tabla de índice desde GROUPS (no inventa secciones)",
                "validators": [],
            },
            "strict": {
                "type": "boolean",
                "required": False,
                "description": "Exit code 1 ante cualquier divergencia (uso en CI)",
                "validators": [],
            },
        },
        "guards": [
            "El encabezado de sección usa la clave literal de GROUPS: un título "
            "propio en el README crearía un cuarto vocabulario de grupos",
            "--fix solo toca la tabla de índice; nunca escribe prosa de secciones",
            "Los encabezados fuera de una sección `## Grupo N` no cuentan como drift",
        ],
        "side_effects": ["Con --fix reescribe la tabla de índice de scripts/README.md"],
        "example": (
            "python vault_doc_sync.py --check --strict\n"
            "python vault_doc_sync.py --fix"
        ),
        "related": ["vault_doc_counts", "vault_norms", "vault_mcp_catalog"],
    },
    "vault_doc_staleness": {
        "name": "vault_doc_staleness",
        "script": "vault_doc_staleness.py",
        "group": "Normas",
        "purpose": (
            "Guard anti-drift de artefactos derivados: verifica que los JSON generados "
            "por las tools del catálogo existen, contienen JSON válido y no están huérfanos. "
            "Complemento de vault_doc_counts (cifras) y vault_doc_sync (nombres)."
        ),
        "params": {
            "check": {
                "type": "boolean",
                "required": False,
                "description": "Modo comprobación (informe sin exit code)",
                "validators": [],
            },
            "strict": {
                "type": "boolean",
                "required": False,
                "description": "Exit 1 si falta o está corrupto algún artefacto",
                "validators": [],
            },
        },
        "guards": [
            "No regenera nada: solo verifica existencia y validez de los JSON",
            "Los artefactos los generan otras tools; esta solo los vigila",
        ],
        "side_effects": [],
        "example": (
            "python vault_doc_staleness.py --check\n"
            "python vault_doc_staleness.py --check --strict\n"
            "python vault_doc_staleness.py --regenerar"
        ),
        "related": ["vault_doc_counts", "vault_doc_sync", "vault_compact_contracts"],
    },
    "vault_fix_all": {
        "name": "vault_fix_all",
        "script": "vault_fix_all.py",
        "group": "Normas",
        "purpose": (
            "Regenera los artefactos derivados del registro en el orden de "
            "PASOS (tools-catalog, env-table, baseline de campos, esquemas, "
            "métricas, ARQUITECTURA, BLUEPRINT, cifras de la documentación, "
            "índice de scripts/README.md y caras de norma); con --staged, solo "
            "los pasos con insumos en el staging. Infraestructura de mantenimiento, no una puerta: "
            "orquesta las herramientas de sync para cerrar el drift recurrente."
        ),
        "params": {
            "dry-run": {
                "type": "boolean",
                "required": False,
                "description": "Muestra el plan de pasos sin ejecutar ninguno",
                "validators": [],
            },
            "step": {
                "type": "integer",
                "required": False,
                "description": "Ejecuta solo el paso N de PASOS en vez de todos",
                "validators": [],
            },
            "staged": {
                "type": "boolean",
                "required": False,
                "description": "Omite los pasos sin insumos en el staging de git (lo usa el pre-commit); sin git corre todos",
                "validators": [],
            },
        },
        "guards": [
            "El orden de los pasos importa: cada uno lee lo que el anterior regenera",
            "Con --staged, lo que un paso escribe cuenta como cambiado para los siguientes; lo omitido se publica en omitted",
            "Un paso que falla no detiene los siguientes; se reportan todos",
            "No mide nada: solo regenera; las puertas verifican el resultado",
        ],
        "side_effects": [
            "Regenera tools-catalog.json, env-table.json, field-compat-baseline.json, "
            "docs/ARQUITECTURA.md, docs/BLUEPRINT.md y las cifras del README",
        ],
        "example": (
            "python vault_fix_all.py --dry-run\n"
            "python vault_fix_all.py"
        ),
        "related": ["vault_mcp_catalog", "vault_arch", "vault_blueprint", "vault_doc_counts", "vault_doc_sync"],
    },
    "vault_arch": {
        "name": "vault_arch",
        "script": "vault_arch.py",
        "group": "Normas",
        "purpose": (
            "Plano técnico del estándar: declara los nueve contextos acotados, "
            "su lenguaje ubicuo y sus fronteras, y falla cuando una importación "
            "cruza un límite no declarado. Vigila también AP-49 —vínculos "
            "resueltos en tiempo de import—. Ambas deudas arrancan congeladas y "
            "solo pueden encoger."
        ),
        "params": {
            "check": {
                "type": "boolean", "required": False,
                "description": "Reporta fronteras cruzadas y vínculos congelados",
                "validators": [],
            },
            "strict": {
                "type": "boolean", "required": False,
                "description": "Exit 1 también si se saldó deuda sin recongelar (gate de CI)",
                "validators": [],
            },
            "freeze": {
                "type": "boolean", "required": False,
                "description": "Recongela scripts/arch-baseline.json tras saldar deuda",
                "validators": [],
            },
            "blueprint": {
                "type": "boolean", "required": False,
                "description": "Deriva docs/ARQUITECTURA.md desde el registro CONTEXTS",
                "validators": [],
            },
            "map": {
                "type": "string", "required": False,
                "description": "Dice a qué contexto acotado pertenece un módulo",
                "validators": [],
            },
        },
        "guards": [
            "Todo módulo en disco pertenece a un contexto: sin clasificar es puerta dura, no baseline",
            "El grafo de importaciones se reconstruye por AST, no por una lista escrita a mano que envejecería sola",
            "Depender del kernel no es cruce (límite 1); importar el módulo de otro contexto sí",
        ],
        "side_effects": [
            "Con --freeze reescribe scripts/arch-baseline.json",
            "Con --blueprint reescribe docs/ARQUITECTURA.md",
        ],
        "example": (
            "python vault_arch.py --check --strict\n"
            "python vault_arch.py --map vault_backup\n"
            "python vault_arch.py --blueprint"
        ),
        "related": ["vault_norms", "vault_noop_audit", "vault_mcp_catalog"],
    },
    "vault_error_contract": {
        "name": "vault_error_contract",
        "script": "vault_error_contract.py",
        "group": "Normas",
        "purpose": (
            "AP-52: detecta por AST los envelopes de error construidos a mano "
            "\u2014 `{ok: False, error: ...}` sin `error_code`, `category`, "
            "`severity` ni `recovery` \u2014 que dejan al consumidor sin nada "
            "sobre lo que decidir. Baseline que solo puede encoger."
        ),
        "params": {
            "check": {
                "type": "boolean",
                "required": False,
                "description": "Reporta el estado de la deuda",
                "validators": [],
            },
            "strict": {
                "type": "boolean",
                "required": False,
                "description": "Exit 1 si la deuda crecio respecto a la baseline",
                "validators": [],
            },
            "freeze": {
                "type": "boolean",
                "required": False,
                "description": "Recongela la baseline tras saldar deuda",
                "validators": [],
            },
        },
        "guards": [
            "La baseline solo puede encoger: --strict falla por sitios nuevos, "
            "no por la deuda historica",
            "Mide forma y no flujo: cuenta tambien envelopes internos que nunca "
            "se imprimen, y lo declara en vez de prometer una precision que no tiene",
            "Se excluye a si misma y a vault_errors*, cuyos literales SON el contrato",
        ],
        "side_effects": [f'{cita_repo(rutas.SCRIPTS, "error-contract-baseline.json")} (solo con --freeze)'],
        "example": (
            "python vault_error_contract.py --check\n"
            "python vault_error_contract.py --check --strict\n"
            "python vault_error_contract.py --freeze"
        ),
        "related": ["vault_errors", "vault_blame_audit", "vault_noop_audit", "vault_gate"],
    },
    "vault_foreign_check": {
        "name": "vault_foreign_check",
        "script": "vault_foreign_check.py",
        "group": "Normas",
        "purpose": (
            "Regla 7: contrasta las medidas del estandar contra un vault AJENO, "
            "en solo lectura. Unica tool sin destino por defecto \u2014 la "
            "autodeteccion caeria en `vault-sandbox/`, que este repo genera y "
            "que por eso no puede exhibir el fallo que la regla persigue."
        ),
        "params": {
            "root": {
                "type": "string",
                "required": True,
                "description": "Raiz del vault ajeno (obligatoria, sin default)",
                "validators": [],
            },
            "report": {
                "type": "string",
                "required": False,
                "description": "Fichero del informe, siempre fuera del vault medido",
                "validators": [],
            },
            "self-test": {
                "type": "boolean",
                "required": False,
                "description": "Verifica las negativas de la tool, sin vault ajeno",
                "validators": [],
            },
        },
        "guards": [
            "Rechaza cualquier raiz dentro del repo del estandar, sandbox incluido",
            "Solo lectura: no escribe una linea en el vault medido, ni traces ni backups",
            "--report no puede caer dentro del vault medido",
            "Separa lo ilegible de lo ausente: un recuento sobre lo medido no es "
            "un recuento sobre el vault (AP-51)",
            "No emite veredicto de salud: mide si nuestras medidas sobreviven al "
            "material ajeno, no la calidad de ese material",
        ],
        "side_effects": [],
        "example": (
            "python vault_foreign_check.py --root /ruta/a/notas\n"
            "python vault_foreign_check.py --root /ruta/a/notas --report informe.json\n"
            "python vault_foreign_check.py --self-test"
        ),
        "related": ["vault_validate", "vault_graph_inspect", "vault_norms"],
    },
    "vault_gate": {
        "name": "vault_gate",
        "script": "vault_gate.py",
        "group": "Normas",
        "purpose": (
            "La puerta unica: corre todas las puertas de cierre como "
            "subprocesos y agrega el veredicto. La lista canonica de puertas "
            "vive en el registro PUERTAS, y --check-doc verifica que el "
            "checklist de AGENTS.md las cite todas. No reimplementa ninguna "
            "comprobacion ni baja el enforcement de ninguna norma."
        ),
        "params": {
            "strict": {
                "type": "boolean",
                "required": False,
                "description": "Exit 1 si alguna puerta falla (gate de CI)",
                "validators": [],
            },
            "nivel": {
                "type": "string",
                "required": False,
                "description": "Nivel de puertas a ejecutar: rapida, release o todas",
                "validators": [],
            },
            "eje": {
                "type": "string",
                "required": False,
                "description": "Eje funcional de puertas a ejecutar o listar (contratos, seguridad, documentacion, arquitectura, producto)",
                "validators": [],
            },
            "gate": {
                "type": "array",
                "required": False,
                "description": "Ids puntuales de puertas a ejecutar",
                "validators": [],
            },
            "list": {
                "type": "boolean",
                "required": False,
                "description": "Lista las puertas y que mide cada una, sin ejecutarlas",
                "validators": [],
            },
            "check-doc": {
                "type": "boolean",
                "required": False,
                "description": "Comprueba que el checklist de AGENTS.md cite todas las puertas",
                "validators": [],
            },
            "fix-doc": {
                "type": "boolean",
                "required": False,
                "description": "Regenera el checklist derivado de AGENTS.md, docs/PUERTAS.md y docs/CARRILES.md",
                "validators": [],
            },
        },
        "guards": [
            "El registro manda sobre el doc: una puerta ausente del checklist "
            "se anade al checklist, no se quita del registro",
            "Cada puerta corre como subproceso con su propio exit code: mirar "
            "los datos por su cuenta seria una segunda fuente de verdad (AP-05) "
            "y medirlos con criterio propio (AP-44)",
            "No sustituye a pytest: verde aqui no es verde en la suite",
        ],
        "side_effects": [],
        "example": (
            "python vault_gate.py --list\n"
            "python vault_gate.py --check-doc"
        ),
        "related": ["vault_norms", "vault_arch", "vault_noop_audit", "vault_blame_audit"],
    },
    "vault_blueprint": {
        "name": "vault_blueprint",
        "script": "vault_blueprint.py",
        "group": "Normas",
        "purpose": (
            "El plano de construccion: ata los once registros canonicos en "
            "siete capas —servicio, capacidades, contextos, normas, tools, "
            "trazabilidad y deuda— y genera docs/BLUEPRINT.md. El documento es "
            "derivado: --check falla si diverge del registro, asi que ninguna "
            "cifra del plano se escribe a mano. No reimplementa ningun guard."
        ),
        "params": {
            "blueprint": {
                "type": "boolean",
                "required": False,
                "description": "Regenera docs/BLUEPRINT.md desde los registros",
                "validators": [],
            },
            "check": {
                "type": "boolean",
                "required": False,
                "description": "El doc publicado y la trazabilidad contra los registros",
                "validators": [],
            },
            "strict": {
                "type": "boolean",
                "required": False,
                "description": "Exit 1 si el plano diverge o hay eslabon roto",
                "validators": [],
            },
            "freeze": {
                "type": "boolean",
                "required": False,
                "description": "Congela la deuda de la capa 4 (norma sin puerta ni test)",
                "validators": [],
            },
            "admitir-nuevos": {
                "type": "boolean",
                "required": False,
                "description": "Permite congelar normas sin cobertura sin precedente",
                "validators": [],
            },
            "layers": {
                "type": "boolean",
                "required": False,
                "description": "Las 7 capas en JSON, sin generar el documento",
                "validators": [],
            },
        },
        "guards": [
            "El plano es derivado: editarlo a mano lo rompe en --check, porque "
            "el registro es la fuente y el documento el efecto",
            "Solo la capa 4 tiene baseline, y solo encoge: una norma nueva sin "
            "puerta ni test no se congela, se le escribe el test",
            "No reimplementa guards: delega en vault_arch, vault_mcp_catalog y "
            "vault_servicio para no ser una segunda fuente de verdad (AP-05)",
        ],
        "side_effects": [cita_repo(rutas.DOCS, "BLUEPRINT.md"),
                            cita_repo(rutas.SCRIPTS, "blueprint-baseline.json")],
        "example": (
            "python vault_blueprint.py --blueprint\n"
            "python vault_blueprint.py --check --strict\n"
            "python vault_blueprint.py --freeze"
        ),
        "related": ["vault_servicio", "vault_arch", "vault_gate", "vault_norms"],
    },
    "vault_criterios": {
        "name": "vault_criterios",
        "script": "vault_criterios.py",
        "group": "Normas",
        "purpose": (
            "AP-57: un criterio con dueno canonico, reimplementado en la "
            "medida. Generaliza AP-50 de patrones regex a criterios — que es "
            "una instantanea, que es documentacion del estandar, que es codigo "
            "y no enlace. Sale de v40.12, donde los cuatro defectos de "
            "vault_foreign_check tenian la misma forma: el registro existia y "
            "la tool no lo consultaba. Detecta por la constante distintiva del "
            "dueno, y solo en modulos que clasifican notas."
        ),
        "params": {
            "check": {
                "type": "boolean",
                "required": False,
                "description": "Mide los criterios contra los modulos vivos",
                "validators": [],
            },
            "strict": {
                "type": "boolean",
                "required": False,
                "description": "Exit 1 si aparece una copia nueva",
                "validators": [],
            },
            "freeze": {
                "type": "boolean",
                "required": False,
                "description": "Recongela la baseline de copias preexistentes",
                "validators": [],
            },
            "admitir-nuevos": {
                "type": "boolean",
                "required": False,
                "description": "Permite congelar copias sin precedente",
                "validators": [],
            },
        },
        "guards": [
            "Verde no prueba que no haya copias: prueba que no hay copias de "
            "la forma que la tool sabe reconocer, y eso se dice en el envelope",
            "Solo mira modulos que clasifican notas: quien escribe la "
            "constante por otro motivo legitimo — vault_restore nombra "
            "vault-backups porque restaurar de ahi es su trabajo — no es copia",
            "Baseline que solo encoge: una copia nueva se importa, no se congela",
        ],
        "side_effects": [cita_repo(rutas.SCRIPTS, "criterios-baseline.json")],
        "example": (
            "python vault_criterios.py --check\n"
            "python vault_criterios.py --check --strict\n"
            "python vault_criterios.py --freeze"
        ),
        "related": ["vault_norms", "vault_io", "vault_lib", "vault_gate"],
    },
    "vault_ciclos": {
        "name": "vault_ciclos",
        "script": "vault_ciclos.py",
        "group": "Normas",
        "purpose": (
            "AP-58: el ciclo de importacion que se esquiva metiendo el import "
            "dentro de una funcion. Este repo declaraba cero ciclos y era "
            "verdad mirando solo el nivel de modulo; el cero lo fabricaban 92 "
            "imports diferidos en 40 modulos. Contando esas aristas aparece un "
            "componente fuertemente conexo de 14 modulos con el nucleo entero "
            "dentro. Solo entran en la deuda los 30 que esquivan un ciclo: los "
            "otros 62 se difieren por coste de arranque o dependencia opcional "
            "y se publican sin congelarse."
        ),
        "params": {
            "check": {
                "type": "boolean",
                "required": False,
                "description": "Calcula los componentes contando aristas diferidas",
                "validators": [],
            },
            "strict": {
                "type": "boolean",
                "required": False,
                "description": "Exit 1 si aparece un ciclo diferido nuevo",
                "validators": [],
            },
            "freeze": {
                "type": "boolean",
                "required": False,
                "description": "Recongela la baseline de ciclos preexistentes",
                "validators": [],
            },
            "admitir-nuevos": {
                "type": "boolean",
                "required": False,
                "description": "Permite congelar ciclos sin precedente",
                "validators": [],
            },
        },
        "guards": [
            "Mide el grafo estatico de modulos: no ve importlib, ni un import "
            "construido con una cadena, ni el acoplamiento que pasa por el "
            "sistema de ficheros o por una variable global compartida",
            "Solo son deuda los diferidos cuyo destino vuelve al origen; una "
            "baseline llena de aristas benignas es una que nadie revisa",
            "Baseline que solo encoge: un ciclo nuevo se invierte, no se "
            "congela, y subir el import tampoco lo arregla — solo lo hace "
            "visible al arrancar",
        ],
        "side_effects": [cita_repo(rutas.SCRIPTS, "ciclos-baseline.json")],
        "example": (
            "python vault_ciclos.py --check\n"
            "python vault_ciclos.py --check --strict\n"
            "python vault_ciclos.py --freeze"
        ),
        "related": ["vault_arch", "vault_norms", "vault_gate", "vault_blueprint"],
    },
    "vault_clones": {
        "name": "vault_clones",
        "script": "vault_clones.py",
        "group": "Normas",
        "purpose": (
            "CN-05: un cuerpo, un dueño. Mide por AST dos cosas: la sombra —dos "
            "definiciones del mismo nombre en el mismo modulo, o una que tapa un "
            "import— y el clon —funciones de modulos distintos con el mismo "
            "cuerpo una vez normalizado—. Medido el 2026-10-28: 39 nombres de "
            "funcion definidos en mas de un modulo, 19 de ellos `slugify` —con 15 "
            "sombras puras que delegaban en el dueño sin decirlo—, y "
            "`vault/kernel/proyectos.py` con un par de definiciones byte a byte "
            "identicas que tapaba al primero sin que nada lo dijera. Los "
            "duplicados que no se pueden fusionar se declaran con su motivo "
            "escrito en una baseline que solo encoge."
        ),
        "params": {
            "check": {
                "type": "boolean",
                "required": False,
                "description": "Mide sombras y clones por AST en scripts/, vault/ y cli/",
                "validators": [],
            },
            "strict": {
                "type": "boolean",
                "required": False,
                "description": "Exit 1 si aparece un cuerpo duplicado nuevo",
                "validators": [],
            },
            "freeze": {
                "type": "boolean",
                "required": False,
                "description": "Recongela la baseline de cuerpos duplicados",
                "validators": [],
            },
            "admitir-nuevos": {
                "type": "boolean",
                "required": False,
                "description": "Permite congelar duplicados sin precedente",
                "validators": [],
            },
        },
        "guards": [
            "Mide el AST estatico: no ve el codigo generado en runtime, ni las "
            "copias que viven en otro lenguaje, ni un cuerpo armado con exec",
            "Dos exenciones, y las dos se publican: contrato sustituido "
            "(`superseded_by:` en el docstring) y respaldo declarado (el nombre "
            "se reimporta en un `try/except ImportError`)",
            "Baseline que solo encoge, y un sitio congelado sin motivo escrito "
            "hace fallar la puerta: una excepcion sin dueño no es una excepcion",
        ],
        "side_effects": [BASELINE_DE_CLONES],
        "example": (
            "python vault_clones.py --check\n"
            "python vault_clones.py --check --strict\n"
            "python vault_clones.py --freeze"
        ),
        "related": ["vault_arch", "vault_norms", "vault_gate", "vault_blueprint",
                    "vault_ciclos"],
    },
    "vault_recursos": {
        "name": "vault_recursos",
        "script": "vault_recursos.py",
        "group": "Normas",
        "purpose": (
            "AP-62: el consumidor cruza una frontera de contexto para leer un "
            "recurso —una constante, una funcion pura— y por el camino paga "
            "todo el fan-out del productor. Es el patron que v40.27 encontro "
            "por accidente en vault_norms: 21 de sus 24 importadores solo "
            "querian una tabla y entraban por una fachada que arrastra el "
            "motor. Esta tool lo busca en los 136 modulos en vez de a ojo, y "
            "publica el ranking de productores por cuantos cruces colapsaria "
            "darle a cada recurso un dueno con forma de hoja."
        ),
        "params": {
            "check": {
                "type": "boolean",
                "required": False,
                "description": "Clasifica cada arista del grafo y mide el arrastre",
                "validators": [],
            },
            "strict": {
                "type": "boolean",
                "required": False,
                "description": "Exit 1 si aparece un sitio de arrastre nuevo",
                "validators": [],
            },
            "ranking": {
                "type": "boolean",
                "required": False,
                "description": "Productores ordenados por cruces que colapsan",
                "validators": [],
            },
            "freeze": {
                "type": "boolean",
                "required": False,
                "description": "Recongela la baseline de arrastre preexistente",
                "validators": [],
            },
            "admitir-nuevos": {
                "type": "boolean",
                "required": False,
                "description": "Permite congelar arrastre sin precedente",
                "validators": [],
            },
        },
        "guards": [
            "Mide `from X import y`, no `import X`: quien importa el modulo "
            "entero no declara que usa, sale del alcance y se publica en "
            "importadores_opacos",
            "La pureza se decide por AST y a punto fijo: un simbolo se contagia "
            "de acoplado si nombra a otro que ya lo esta. Una funcion que "
            "dependa de un global mutable del modulo pasara por pura",
            "Las clases se dan por acopladas sin mirar el cuerpo — se prefiere "
            "no contar un sitio a contar uno que no lo es",
            "Solo es deuda el arrastre que cruza contexto; el intracontexto se "
            "publica sin congelarse, porque no lo es mientras los dos modulos "
            "compartan contexto",
        ],
        "side_effects": [cita_repo(rutas.SCRIPTS, "recursos-baseline.json")],
        "example": (
            "python vault_recursos.py --check\n"
            "python vault_recursos.py --ranking\n"
            "python vault_recursos.py --check --strict"
        ),
        "related": ["vault_arch", "vault_ciclos", "vault_kernel", "vault_blueprint"],
    },
    "vault_esquema": {
        "name": "vault_esquema",
        "script": "vault_esquema.py",
        "group": "Normas",
        "purpose": (
            "Publica el contrato de campos de una nota (vault_contrato_nota) como "
            "un JSON Schema 2020-12 por version mayor del estandar, todos al lado "
            "en schemas/: un vault que se quedo en v28 se valida contra lo que v28 "
            "exigia. Quien consume un vault sin este toolkit no puede importar el "
            "contrato Python; puede leer el esquema. Los ficheros son derivados: "
            "--check falla si divergen del contrato."
        ),
        "params": {
            "check": {
                "type": "boolean",
                "required": False,
                "description": "Falla si schemas/ diverge del contrato",
                "validators": [],
            },
            "strict": {
                "type": "boolean",
                "required": False,
                "description": "Exit 1 si algo diverge",
                "validators": [],
            },
            "sync": {
                "type": "boolean",
                "required": False,
                "description": "Regenera schemas/ desde el contrato",
                "validators": [],
            },
            "version": {
                "type": "string",
                "required": False,
                "description": "Imprime el esquema de una version (v21..)",
                "validators": [],
            },
        },
        "guards": [
            "El esquema restringe solo lo que vault_validate restringia en esa "
            "version: uno mas estricto reprobaria notas que la tool aprueba (AP-44)",
            "Antes de v21 no hay migracion registrada y no se publica esquema; de "
            "v21 a v24 no habia validador y el esquema lo declara",
            "Un esquema en schemas/ sin version en el contrato no se borra: se "
            "informa en unknown",
        ],
        "side_effects": [f"{rutas.SCHEMAS}/"],
        "example": (
            "python vault_esquema.py --check --strict\n"
            "python vault_esquema.py --sync"
        ),
        "related": ["vault_validate", "vault_gate", "vault_frontmatter_heal"],
    },
    "vault_metricas": {
        "name": "vault_metricas",
        "script": "vault_metricas.py",
        "group": "Normas",
        "purpose": (
            "Metricas de desarrollo (deuda pendiente, baselines vencidas, fallos "
            "y duracion de la suite) y de producto (smoke, banco del agente, "
            "recall sobre un vault ajeno, promesas sin ejecutor), cada una con "
            "que mide, de donde sale, objetivo con fecha, cadencia y dueno, o "
            "el motivo escrito de no tenerlo. Las calculadas se derivan del "
            "repo; las observadas se guardan con el commit que las produjo en "
            "un historico que solo crece."
        ),
        "params": {
            "check": {"type": "boolean", "required": False,
                      "description": "Registro, historico y documento", "validators": []},
            "strict": {"type": "boolean", "required": False,
                       "description": "Exit 1 si el check falla", "validators": []},
            "doc": {"type": "boolean", "required": False,
                    "description": "Regenera docs/METRICAS.md", "validators": []},
            "registrar-suite": {"type": "string", "required": False,
                                "description": "Log de una ronda de pytest", "validators": []},
            "registrar-smoke": {"type": "string", "required": False,
                                "description": "Salida JSON de vault_smoke", "validators": []},
            "registrar-banco": {"type": "string", "required": False,
                                "description": "Informe JSON de banco_agente", "validators": []},
            "registrar": {"type": "string", "required": False,
                          "description": "Registra una metrica observada", "validators": []},
            "valor": {"type": "number", "required": False,
                      "description": "Valor para --registrar", "validators": []},
            "fuente": {"type": "string", "required": False,
                       "description": "De donde sale la observacion", "validators": []},
            "commit": {"type": "string", "required": False,
                       "description": "Commit sobre el que se midio (por defecto HEAD)",
                       "validators": []},
        },
        "guards": [
            "El plazo del objetivo se valida con vault_baseline.validar_plazo, el "
            "mismo contrato que las baselines (AP-57)",
            "Una observacion cuyo commit no existe en git, o que estaba en HEAD y "
            "desaparece, pone la puerta en rojo (AP-53)",
            "Un log de pytest sin linea de resumen no se registra como cero fallos",
            "Lo vencido y lo desactualizado se publica en alertas sin poner la "
            "puerta en rojo",
        ],
        "side_effects": [cita_repo(rutas.SCRIPTS, "metricas-observaciones.json"),
                            cita_repo(rutas.DOCS, "METRICAS.md")],
        "example": (
            "python vault_metricas.py --check --strict\n"
            "python vault_metricas.py --doc"
        ),
        "related": ["vault_blueprint", "vault_produccion", "vault_smoke", "vault_gate"],
    },
    "vault_procesos_git": {
        "name": "vault_procesos_git",
        "script": "vault_procesos_git.py",
        "group": "Normas",
        "purpose": (
            "AP-68: el toolkit lanza git desde 24 sitios, y la frontera de lo que "
            "puede lanzar dependia del criterio de quien escribio cada linea. "
            "Todos usaban verbos de lectura salvo el bootstrap de vault_init — "
            "init/add/commit sobre un vault recien creado—, y todo eso estaba "
            "solo en la inspeccion de quien lo miro, no en un guard. Esta tool "
            "recorre por AST scripts/, cli/, vault/ y mcp/ y publica toda "
            "llamada que levante git con el lexico 'git' primero, que tiene que "
            "ser cero: el runtime lo aplica vault.kernel.procesos_git.ejecutar_git, "
            "que rechaza verbo desconocido, mutador sin motivo escrito y el uso "
            "mutador de los verbos ambiguos (branch -D, tag <nombre>, config k v, "
            "stash apply, reflog expire)."
        ),
        "params": {
            "check": {
                "type": "boolean",
                "required": False,
                "description": "Lista los sitios que levantan git fuera del dueno",
                "validators": [],
            },
            "strict": {
                "type": "boolean",
                "required": False,
                "description": "Exit 1 si hay algun sitio fuera del dueno",
                "validators": [],
            },
            "contrato": {
                "type": "boolean",
                "required": False,
                "description": "Publica los verbos admitidos y el motivo de cada mutador autorizado",
                "validators": [],
            },
        },
        "guards": [
            "Mide argv estaticos de scripts/, cli/, vault/ y mcp/: no ve un argv "
            "armado con join/f-string ni un binario que lance git por su cuenta",
            "Los tests/ quedan fuera del alcance, y por que: necesitan git crudo "
            "para fabricar el repo con el que miden (AP-44)",
            "No hay baseline: un sitio fuera del dueno es deuda nueva por "
            "definicion; se salda moviendo la llamada al dueno, nunca "
            "ampliando una lista de verbos",
        ],
        "side_effects": [],
        "example": (
            "python vault_procesos_git.py --check\n"
            "python vault_procesos_git.py --check --strict\n"
            "python vault_procesos_git.py --contrato"
        ),
        "related": ["vault_arch", "vault_norms", "vault_gate", "vault_blueprint", "vault_changelog_check"],
    },
    "vault_tests_higiene": {
        "name": "vault_tests_higiene",
        "script": "vault_tests_higiene.py",
        "group": "Normas",
        "purpose": (
            "AP-69: la suite crecio escribiendo cada modulo de test como si fuera "
            "el primero — su sys.path.insert, su lanzador de subproceso, su "
            "frontmatter pegado con + \"\\n\". Ninguna copia es un fallo; el "
            "agregado hace que acelerar la suite exija tocar cientos de "
            "ficheros. Esta tool recorre por AST tests/test_*.py y publica cada "
            "sitio de seis clases (ruta_a_mano, lanzador_privado, concatenacion, "
            "buffer_a_mano, captura_a_mano, espera_fija) con su firma de sitio y "
            "el sustituto de cada una en tests/apoyo.py o el conftest. La "
            "baseline solo encoge."
        ),
        "params": {
            "check": {
                "type": "boolean",
                "required": False,
                "description": "Publica los sitios, su resumen por clase y los nuevos frente a la baseline",
                "validators": [],
            },
            "strict": {
                "type": "boolean",
                "required": False,
                "description": "Exit 1 si hay sitios nuevos",
                "validators": [],
            },
            "freeze": {
                "type": "boolean",
                "required": False,
                "description": "Congela lo medido; se niega si crece (DEBT_WOULD_GROW)",
                "validators": [],
            },
            "admitir-nuevos": {
                "type": "boolean",
                "required": False,
                "description": "Con --freeze, congela tambien deuda nueva y la lista",
                "validators": [],
            },
        },
        "guards": [
            "Estatica: no ve un lanzador que no pase sys.executable (el binario "
            "vault, node) ni un texto armado con join o f-strings encadenados",
            "Solo mide tests/test_*.py: tests/apoyo.py y el conftest son el sitio "
            "donde ese codigo tiene que estar, y normas/*/test_*.py corre sin el "
            "conftest y si necesita su sys.path",
            "Verde no dice que la suite sea rapida: eso lo mide perfil_suite",
        ],
        "side_effects": [cita_repo(rutas.SCRIPTS, "tests-higiene-baseline.json")],
        "example": (
            "python vault_tests_higiene.py --check\n"
            "python vault_tests_higiene.py --check --strict\n"
            # La línea que escribe: sin ella el ejemplo entero es de solo
            # lectura y la tool declara la baseline como side effect (AP-42 c1).
            "python vault_tests_higiene.py --freeze"
        ),
        "related": ["vault_criterios", "vault_clones", "vault_gate", "vault_blueprint"],
    },
    "vault_produccion": {
        "name": "vault_produccion",
        "script": "vault_produccion.py",
        "group": "Normas",
        "purpose": (
            "Puede usar esto otra persona, y con que fiabilidad. Las demas "
            "puertas miden el repo contra si mismo —que el catalogo no "
            "diverja del JSON, que la baseline no crezca— y en esa sala no "
            "esta el consumidor. Esta tool registra cada promesa que se le hace "
            "a quien instala (version minima, dependencias, plataformas, "
            "superficie de red) junto a quien la ejerce de verdad, y falla "
            "cuando una promesa marcada como cubierta se queda sin ejecutor. "
            "Nacio de medir la pregunta en vez de opinarla: pyproject prometia "
            ">=3.9, la CI corria solo 3.11, y seis sitios rompian al IMPORTAR "
            "en 3.9 sin que nada lo viera."
        ),
        "params": {
            "check": {
                "type": "boolean",
                "required": False,
                "description": "Mide cada promesa contra su ejecutor",
                "validators": [],
            },
            "strict": {
                "type": "boolean",
                "required": False,
                "description": "Exit 1 si alguna promesa perdio su ejecutor",
                "validators": [],
            },
            "guia": {
                "type": "boolean",
                "required": False,
                "description": "Regenera docs/GUIA-DE-PRODUCCION.md desde el registro",
                "validators": [],
            },
            "check-doc": {
                "type": "boolean",
                "required": False,
                "description": "Falla si la guia diverge del registro",
                "validators": [],
            },
        },
        "guards": [
            "Verde significa que toda promesa LISTADA tiene ejecutor, no que la "
            "lista este completa: una promesa que nadie escribio en el registro "
            "sigue sin medirse, y esta tool no lee el README donde la hiciste",
            "Comprueba que el ejecutor EXISTA, no que pase — eso es trabajo de "
            "la CI y de la suite; existir era la condicion que faltaba",
            "Una promesa `descubierta` con motivo escrito no rompe la puerta: "
            "declarar un hueco no puede salir mas caro que callarlo",
        ],
        "side_effects": [cita_repo(rutas.DOCS, "GUIA-DE-PRODUCCION.md")],
        "example": (
            "python vault_produccion.py --check\n"
            "python vault_produccion.py --check --strict\n"
            "python vault_produccion.py --guia"
        ),
        "related": ["vault_gate", "vault_foreign_check", "vault_blueprint"],
    },
    "vault_excepcion_declarada": {
        "name": "vault_excepcion_declarada",
        "script": "vault_excepcion_declarada.py",
        "group": "Normas",
        "purpose": (
            "AP-61: el handler que captura la excepcion que una libreria "
            "declara y deja escapar la que lanza de verdad. RecursionError no "
            "hereda de yaml.YAMLError, y el parser de PyYAML es recursivo: doce "
            "caracteres de anidamiento en el frontmatter de UNA nota desbordan "
            "la pila dentro de safe_load y tumban el barrido entero del vault. "
            "vault_lib.parse_frontmatter lo contuvo en su dia; los otros doce "
            "sitios que habian copiado el mismo try no se enteraron, uno de "
            "ellos vault_foreign_check, que es la tool de la regla 7."
        ),
        "params": {
            "check": {
                "type": "boolean",
                "required": False,
                "description": "Recorre los try con llamada de riesgo a la vista",
                "validators": [],
            },
            "strict": {
                "type": "boolean",
                "required": False,
                "description": "Exit 1 si aparece un handler sin la excepcion que escapa",
                "validators": [],
            },
            "freeze": {
                "type": "boolean",
                "required": False,
                "description": "Recongela la baseline; nace vacia y solo encoge",
                "validators": [],
            },
            "admitir-nuevos": {
                "type": "boolean",
                "required": False,
                "description": "Permite congelar sitios sin precedente, y los lista",
                "validators": [],
            },
        },
        "guards": [
            "Solo ve la llamada de riesgo escrita a la vista en el cuerpo del "
            "try: un safe_load detras de un helper queda fuera, asi que mide "
            "mejor el codigo que peor esta escrito, y lo declara",
            "No valida que la contencion sea correcta, solo que la excepcion "
            "este nombrada",
            "Baseline que solo encoge, y nace vacia: los doce sitios que habia "
            "se corrigieron en v40.23 en vez de congelarse",
        ],
        "side_effects": [cita_repo(rutas.SCRIPTS, "excepcion-declarada-baseline.json")],
        "example": (
            "python vault_excepcion_declarada.py --check\n"
            "python vault_excepcion_declarada.py --check --strict\n"
            "python vault_excepcion_declarada.py --freeze"
        ),
        "related": ["vault_blame_audit", "vault_error_contract", "vault_criterios",
                    "vault_gate"],
    },
    "vault_silencio": {
        "name": "vault_silencio",
        "script": "vault_silencio.py",
        "group": "Normas",
        "purpose": (
            "RDD-23 (ADR-0019): un except cuyo cuerpo solo hace pass, continue "
            "o return vacio omite algo sin decirlo. El barrido de 2026-12-03 "
            "conto 308 y seis eran opacos de verdad: vault_move --impact "
            "contaba de menos los enlaces entrantes al saltar una nota "
            "ilegible. Cada except silencioso deja rastro en el sobre o "
            "declara '# silencio: limpieza|default'; la baseline solo encoge."
        ),
        "params": {
            "check": {
                "type": "boolean",
                "required": False,
                "description": "Recorre los except silenciosos sin motivo declarado",
                "validators": [],
            },
            "strict": {
                "type": "boolean",
                "required": False,
                "description": "Exit 1 si aparece un except silencioso nuevo",
                "validators": [],
            },
            "freeze": {
                "type": "boolean",
                "required": False,
                "description": "Recongela la baseline; solo encoge",
                "validators": [],
            },
            "admitir-nuevos": {
                "type": "boolean",
                "required": False,
                "description": "Permite congelar sitios sin precedente, y los lista",
                "validators": [],
            },
        },
        "guards": [
            "No prueba que el motivo declarado sea cierto: un '# silencio: "
            "default' sobre un opaco real se ve en revision, no aqui",
            "Solo ve la forma comun del hueco (cuerpo vacio); un except que "
            "asigna un default y sigue queda fuera",
            "Baseline que solo encoge, nacida con los 364 sitios de 2026-12-03",
        ],
        "side_effects": [cita_repo(rutas.SCRIPTS, "silencio-baseline.json")],
        "example": (
            "python vault_silencio.py --check\n"
            "python vault_silencio.py --check --strict\n"
            "python vault_silencio.py --freeze"
        ),
        "related": ["vault_excepcion_declarada", "vault_noop_audit", "vault_gate"],
    },
    "vault_kernel": {
        "name": "vault_kernel",
        "script": "vault_kernel.py",
        "group": "Normas",
        "purpose": (
            "AP-59: el nucleo se declara pero nadie lo mide. La lista del "
            "kernel es una enumeracion escrita a mano en vault_arch y ninguna "
            "puerta la contrasta con la forma real del grafo. Mide tres "
            "invariantes: K1 (el nucleo no depende del dominio) delegada en "
            "vault_arch.dependencias_del_kernel, K2 (fan-in alto, fan-out bajo) "
            "desde el dueno unico del grafo de imports, y K3 (estabilidad) por "
            "churn de git contra la mediana del dominio. Con la lista bien "
            "elegida, en v40.20 salieron aun asi tres modulos del kernel que no "
            "se comportan como nucleo. --trace responde si toco esto, que se cae."
        ),
        "params": {
            "check": {
                "type": "boolean",
                "required": False,
                "description": "Mide las tres invariantes y publica los umbrales derivados",
                "validators": [],
            },
            "strict": {
                "type": "boolean",
                "required": False,
                "description": "Exit 1 si aparece un hallazgo sin precedente",
                "validators": [],
            },
            "trace": {
                "type": "string",
                "required": False,
                "description": "Camino mas corto de un modulo hasta el nucleo",
                "validators": [],
            },
            "freeze": {
                "type": "boolean",
                "required": False,
                "description": "Recongela la baseline de hallazgos preexistentes",
                "validators": [],
            },
            "admitir-nuevos": {
                "type": "boolean",
                "required": False,
                "description": "Permite congelar hallazgos sin precedente",
                "validators": [],
            },
        },
        "guards": [
            "No parsea un solo import ni reimplementa K1: si midiera su propia "
            "pureza con su propio criterio seria AP-44 cometido en la tool que "
            "existe para trazar el nucleo",
            "Los umbrales se derivan del escalon de la distribucion y se "
            "publican con su ratio en cada ejecucion; un literal aqui seria "
            "AP-47 dentro de AP-59",
            "Sin historia de git el churn sale desconocido, nunca 0: un cero "
            "fabricado saldria verde por no haber mirado (AP-51)",
            "Mide forma, no proposito: un modulo puede tener fan-in altisimo y "
            "no ser nucleo de nada, solo un cajon que todo el mundo toca",
            "Baseline por nombre de modulo que solo encoge; los ganchos del "
            "kernel se publican como informativos y no bloquean, porque el "
            "mecanismo que los cerraria todavia no existe",
        ],
        "side_effects": [cita_repo(rutas.SCRIPTS, "kernel-baseline.json")],
        "example": (
            "python vault_kernel.py --check\n"
            "python vault_kernel.py --check --strict\n"
            "python vault_kernel.py --trace vault_context_pack"
        ),
        "related": ["vault_arch", "vault_ciclos", "vault_gate", "vault_blueprint"],
    },
    "vault_fuente_unica": {
        "name": "vault_fuente_unica",
        "script": "vault_fuente_unica.py",
        "group": "Salud del Vault",
        "purpose": (
            "AP-05: el mismo dato con valores distintos en varias notas. Era "
            "la unica norma critical sin detector desde v19, porque decidir "
            "que es el mismo dato sin embeddings es un problema abierto. Lo es "
            "en general, no para un valor tipado: una IP, una URL, un puerto o "
            "un semver escritos como clave: valor llevan su identidad al lado "
            "y se comparan por igualdad. Cubre esa parte y declara el resto."
        ),
        "params": {
            "check": {
                "type": "boolean",
                "required": False,
                "description": "Mide los conflictos de fuente de verdad",
                "validators": [],
            },
            "strict": {
                "type": "boolean",
                "required": False,
                "description": "Exit 1 si aparece un conflicto nuevo",
                "validators": [],
            },
            "report": {
                "type": "boolean",
                "required": False,
                "description": "Los conflictos legibles: que valor dice cada nota",
                "validators": [],
            },
            "freeze": {
                "type": "boolean",
                "required": False,
                "description": "Recongela la baseline de conflictos preexistentes",
                "validators": [],
            },
            "admitir-nuevos": {
                "type": "boolean",
                "required": False,
                "description": "Permite congelar conflictos sin precedente",
                "validators": [],
            },
            "root": {
                "type": "string",
                "required": False,
                "description": "Vault ajeno a contrastar, solo lectura (regla 7)",
                "validators": [],
            },
        },
        "guards": [
            "Verde no prueba una sola fuente de verdad: prueba que no hay "
            "divergencia de la clase decidible sin interpretar. La prosa, el "
            "valor sin tipo y el sinonimo quedan fuera y se declaran",
            "Solo compara valores tipados: un status o un owner divergen entre "
            "notas legitimamente, y medirlos seria ruido",
            "Excluye instantaneas, documentacion del estandar y bloques de "
            "codigo preguntando a sus duenos canonicos (AP-57)",
            "Baseline que solo encoge: un conflicto nuevo se resuelve con PAT-1",
        ],
        "side_effects": [cita_repo(rutas.SCRIPTS, "fuente-unica-baseline.json")],
        "example": (
            "python vault_fuente_unica.py --check\n"
            "python vault_fuente_unica.py --report\n"
            "python vault_fuente_unica.py --check --strict"
        ),
        "related": ["vault_norms", "vault_regex", "vault_audit", "vault_gate"],
    },
    "vault_norms_coherence": {
        "name": "vault_norms_coherence",
        "script": "vault_norms_coherence.py",
        "group": "Normas",
        "purpose": (
            "AP-55: cruza NORM_CATALOG con el codigo y con "
            "vault_audit.PENALIZACIONES. El catalogo declara a mano que tools "
            "aplican y detectan cada norma, y hasta v40.10 nada lo contrastaba: "
            "el guard que existia para ello leia el catalogo contra el "
            "catalogo. Cinco medidas — el enforcer resuelve, la afirmacion "
            "tiene traza, el enforcement concuerda con los campos, la "
            "severidad no invierte la penalizacion y la distincion entre dos "
            "normas es reciproca."
        ),
        "params": {
            "check": {
                "type": "boolean",
                "required": False,
                "description": "Las cinco medidas contra el catalogo vivo",
                "validators": [],
            },
            "strict": {
                "type": "boolean",
                "required": False,
                "description": "Exit 1 si alguna medida falla",
                "validators": [],
            },
            "freeze": {
                "type": "boolean",
                "required": False,
                "description": "Recongela la baseline de afirmaciones sin traza",
                "validators": [],
            },
            "admitir-nuevos": {
                "type": "boolean",
                "required": False,
                "description": "Permite congelar afirmaciones sin precedente",
                "validators": [],
            },
        },
        "guards": [
            "La traza no demuestra enforcement y no se presenta como si lo "
            "hiciera: demuestra lo contrario, que la afirmacion no es "
            "seguible hasta el codigo que la cumple",
            "Solo C2 tiene baseline, y solo encoge: se salda nombrando la "
            "norma en el sitio que la aplica o retirando la afirmacion",
            "Los pesos se leen de vault_audit.PENALIZACIONES, no se copian: "
            "el peso lo declara quien lo aplica",
        ],
        "side_effects": [cita_repo(rutas.SCRIPTS, "norms-coherence-baseline.json")],
        "example": (
            "python vault_norms_coherence.py --check\n"
            "python vault_norms_coherence.py --check --strict\n"
            "python vault_norms_coherence.py --freeze"
        ),
        "related": ["vault_norms", "vault_audit", "vault_voice", "vault_gate"],
    },
    "vault_servicio": {
        "name": "vault_servicio",
        "script": "vault_servicio.py",
        "group": "Normas",
        "purpose": (
            "El pilar: declara el servicio de negocio del estandar y las "
            "capacidades que lo realizan, y exige la trazabilidad "
            "tool -> grupo -> capacidad -> servicio. Todo grupo del catalogo "
            "pertenece a exactamente una capacidad y toda capacidad tiene al "
            "menos una tool viva; si no, falla. Los group_id salen de "
            "mapa_de_grupos(), no de una numeracion propia."
        ),
        "params": {
            "list": {
                "type": "boolean",
                "required": False,
                "description": "Servicio, restricciones y capacidades declaradas",
                "validators": [],
            },
            "trace": {
                "type": "boolean",
                "required": False,
                "description": "Una fila por tool: grupo, capacidad y servicio",
                "validators": [],
            },
            "check": {
                "type": "boolean",
                "required": False,
                "description": "Trazabilidad exigida: grupos huerfanos, capacidades vacias",
                "validators": [],
            },
            "strict": {
                "type": "boolean",
                "required": False,
                "description": "Exit 1 si la trazabilidad tiene un eslabon roto",
                "validators": [],
            },
        },
        "guards": [
            "Sin baseline: se mide cero al declararla porque los 37 grupos se "
            "clasifican en la misma tanda. Una baseline permitiria anadir un "
            "grupo sin decidir a que sirve, que es el vacio que cierra",
            "Un grupo huerfano no se arregla ampliando una capacidad al azar",
            "Los group_id se derivan de mapa_de_grupos(): no hay numeracion propia",
        ],
        "side_effects": [],
        "example": (
            "python vault_servicio.py --list\n"
            "python vault_servicio.py --trace\n"
            "python vault_servicio.py --check --strict"
        ),
        "related": ["vault_mcp_catalog", "vault_arch", "vault_gate"],
    },
    "vault_blame_audit": {
        "name": "vault_blame_audit",
        "script": "vault_blame_audit.py",
        "group": "Normas",
        "purpose": (
            "AP-51 \u2014 detecta handlers amplios que se tragan el fallo propio "
            "y devuelven un vacio indistinguible de un resultado legitimo, con "
            "lo que un error acaba contado como un hecho sobre el vault. "
            "Compara contra una baseline congelada: la deuda historica no "
            "bloquea, pero no puede crecer."
        ),
        "params": {
            "check": {
                "type": "boolean",
                "required": False,
                "description": "Reporta el estado de la deuda AP-51",
                "validators": [],
            },
            "strict": {
                "type": "boolean",
                "required": False,
                "description": "Exit 1 si aparecieron sitios nuevos (gate de CI)",
                "validators": [],
            },
            "freeze": {
                "type": "boolean",
                "required": False,
                "description": "Recongela scripts/blame-baseline.json tras saldar deuda",
                "validators": [],
            },
        },
        "guards": [
            "La baseline solo puede encoger: todo codigo nuevo nace conforme",
            "Se mide por AST y no por texto: buscar la cadena 'except Exception' "
            "no distingue devolver un vacio de devolver ok: false, que es toda "
            "la distincion que la norma sostiene",
            "La clave es modulo:linea y no un conteo por modulo: una baseline "
            "por conteo se salda arreglando un sitio y estrenando otro",
        ],
        "side_effects": ["Con --freeze reescribe scripts/blame-baseline.json"],
        "example": (
            "python vault_blame_audit.py --check\n"
            "python vault_blame_audit.py --check --strict\n"
            "python vault_blame_audit.py --freeze"
        ),
        "related": ["vault_norms", "vault_noop_audit", "vault_arch"],
    },
    "vault_noop_audit": {
        "name": "vault_noop_audit",
        "script": "vault_noop_audit.py",
        "group": "Normas",
        "purpose": (
            "AP-37 — detecta tools con side effects que devuelven ok: true sin "
            "exponer ningún indicador de trabajo. Compara contra una baseline "
            "congelada: la deuda histórica no bloquea, pero no puede crecer."
        ),
        "params": {
            "check": {
                "type": "boolean",
                "required": False,
                "description": "Reporta el estado de la deuda AP-37",
                "validators": [],
            },
            "strict": {
                "type": "boolean",
                "required": False,
                "description": "Exit 1 si aparecieron infractoras nuevas (gate de CI)",
                "validators": [],
            },
            "freeze": {
                "type": "boolean",
                "required": False,
                "description": "Recongela scripts/noop-baseline.json tras saldar deuda",
                "validators": [],
            },
        },
        "guards": [
            "La baseline solo puede encoger: toda tool nueva nace conforme",
            "WORK_INDICATORS se amplía deliberadamente — añadir un campo siempre "
            "presente (path, ok) vaciaría la norma de contenido",
        ],
        "side_effects": ["Con --freeze reescribe scripts/noop-baseline.json"],
        "example": (
            "python vault_noop_audit.py --check\n"
            "python vault_noop_audit.py --check --strict\n"
            "python vault_noop_audit.py --freeze"
        ),
        "related": ["vault_norms", "vault_doc_counts", "vault_standard_upgrade"],
    },
    "vault_tokens": {
        "name": "vault_tokens",
        "script": "vault_tokens.py",
        "group": "Tokens",
        "purpose": "Gestión de tokens del proyecto.",
        "params": {
        },
        "guards": ["No guardar tokens en texto plano"],
        "side_effects": [],
        # S-P2-1: la tool lee, salvo `--reset`, que borra el log de tokens.
        "write_flags": {"reset": "Borra el log de tokens (00_System/token-usage)"},
        "example": 'python vault_tokens.py --summary\npython vault_tokens.py --since "2026-01-01" --top 10',
        "related": ["vault_token_counter", "vault_token_service"],
    },
    "vault_token_counter": {
        "name": "vault_token_counter",
        "script": "vault_token_counter.py",
        "group": "Tokens",
        "purpose": "Cuenta tokens de contenido.",
        "params": {
        },
        "guards": [],
        "side_effects": ["Escribe los flujos de tokens y los ficheros de estado del servicio en 00_System/token-usage/ (self-test, start-service, begin, event, end)"],
        "example": 'python vault_token_counter.py self-test',
        "related": ["vault_tokens", "vault_token_service"],
    },
    "vault_token_service": {
        "name": "vault_token_service",
        "script": "vault_token_service.py",
        "group": "Tokens",
        "purpose": "Servicio de gestión de tokens.",
        "params": {
        },
        "guards": [],
        "side_effects": [
            "Sirve la API HTTP local y escribe los flujos de tokens y los ficheros de estado del servicio",
        ],
        "example": 'python vault_token_service.py --host "127.0.0.1" --port "8899"',
        "related": ["vault_tokens", "vault_token_counter"],
    },
    "vault_requirement_save": {
        "name": "vault_requirement_save",
        "script": "vault_requirement_save.py",
        "group": "Requerimientos",
        "purpose": "Guarda requerimiento del proyecto.",
        "params": {
            "project": {
                "type": "string",
                "required": True,
                "description": "Proyecto",
                "validators": [],
            },
            "title": {
                "type": "string",
                "required": True,
                "description": "Título del requerimiento",
                "validators": ["not_empty"],
            },
            "description": {
                "type": "string",
                "required": True,
                "description": "Descripción",
                "validators": ["min_length:20"],
            },
            "priority": {
                "type": "string",
                "required": True,
                "description": "Prioridad: critical, high, medium, low",
                "validators": ["enum:critical,high,medium,low"],
            },
            "status": {
                "type": "string",
                "required": False,
                "description": "Status: draft, reviewed, approved, implemented, verified, obsolete",
                "validators": [],
            },
            "decided_by": {
                "type": "string",
                "required": False,
                "description": "ADR(s) que deciden el requisito, separados por coma (stem, ruta o [[enlace]]): se escribe relations.decided_by",
                "validators": [],
            },
        },
        "guards": [],
        "side_effects": ["Crea nota en 01_Projects/{project}/requirements/"],
        "example": 'python vault_requirement_save.py --project "mi-api" --title "Auth" --description "Login de usuario" --type "functional" --priority "must-have"',
        "related": ["vault_test_save", "vault_audit"],
    },
    "vault_test_save": {
        "name": "vault_test_save",
        "script": "vault_test_save.py",
        "group": "Tests",
        "purpose": "Guarda casos de prueba.",
        "params": {
            "project": {
                "type": "string",
                "required": True,
                "description": "Proyecto",
                "validators": [],
            },
            "description": {
                "type": "string",
                "required": True,
                "description": "Descripción del test",
                "validators": [],
            },
        },
        "guards": [],
        "side_effects": ["Crea nota en 15_Tests/{test_type}/{project}-{slug}.md"],
        "example": 'python vault_test_save.py --project "mi-api" --title "Login" --test_type "unit" --description "Verifica el login"',
        "related": ["vault_requirement_save", "vault_code_module"],
    },
    "vault_runbook_save": {
        "name": "vault_runbook_save",
        "script": "vault_runbook_save.py",
        "group": "Runbooks",
        "purpose": "Guarda runbook de operaciones.",
        "params": {
            "project": {
                "type": "string",
                "required": True,
                "description": "Proyecto",
                "validators": [],
            },
            "trigger": {
                "type": "string",
                "required": True,
                # E-29: texto libre en la CLI ("Manual deploy"); el enum
                # manual/alert/schedule rechazaba por MCP lo que la CLI acepta.
                "description": "Cuándo se dispara el runbook (texto libre)",
                "validators": [],
            },
            "steps": {
                "type": "string",
                "required": True,
                "description": "Pasos en Markdown",
                "validators": ["min_lines:5"],
            },
            "bia": {
                "type": "string",
                "required": False,
                "description": "Análisis de impacto (ISO 22301 §8.2.2) en JSON: critical_function, impact, rto, rpo, mtpd",
                "validators": ["valid_json"],
            },
        },
        "guards": [],
        "side_effects": ["Crea nota en 08_Runbooks/{project}/"],
        "example": 'python vault_runbook_save.py --project "mi-api" --title "Deploy" --trigger "manual" --category "deploy" --steps \'[{"step": "Build"}, {"step": "Publicar"}]\'',
        "related": ["vault_runbook_log", "vault_incident_save"],
    },
    "vault_runbook_log": {
        "name": "vault_runbook_log",
        "script": "vault_runbook_log.py",
        "group": "Runbooks",
        "purpose": "Registra ejecución de runbook.",
        "params": {
        },
        "guards": [],
        "side_effects": ["Actualiza log del runbook"],
        "example": 'python vault_runbook_log.py --path "08_Runbooks/deploy.md" --outcome "success"',
        "related": ["vault_runbook_save", "vault_audit"],
    },
    "vault_incident_save": {
        "name": "vault_incident_save",
        "script": "vault_incident_save.py",
        "group": "Producción/SRE",
        "purpose": "Registra incidente de producción.",
        "params": {
            "title": {
                "type": "string",
                "required": True,
                "description": "Título del incidente",
                "validators": ["not_empty"],
            },
            "severity": {
                "type": "string",
                "required": True,
                "description": "Severidad: SEV1, SEV2, SEV3, SEV4",
                "validators": ["enum:SEV1,SEV2,SEV3,SEV4"],
            },
            "timeline": {
                "type": "string",
                "required": False,
                "description": "Timeline del incidente",
                "validators": [],
            },
            "action_items": {
                "type": "string",
                "required": False,
                "description": "Action items en JSON",
                "validators": ["valid_json"],
            },
        },
        "guards": [],
        "side_effects": ["Crea nota en 02_Observability/incidents/"],
        "example": 'python vault_incident_save.py --project "mi-api" --title "API caida" --severity "P1"',
        "related": ["vault_slo_save", "vault_runbook_save"],
    },
    "vault_slo_save": {
        "name": "vault_slo_save",
        "script": "vault_slo_save.py",
        "group": "Producción/SRE",
        "purpose": "Guarda SLO (Service Level Objective).",
        "params": {
            "project": {
                "type": "string",
                "required": True,
                "description": "Proyecto",
                "validators": [],
            },
            "target": {
                "type": "string",
                "required": True,
                "description": "Target: 99.9%, 99.99%, etc",
                "validators": [],
            },
            "description": {
                "type": "string",
                "required": True,
                "description": "Descripción del SLO",
                "validators": [],
            },
        },
        "guards": [],
        "side_effects": ["Crea nota en 02_Observability/slos/"],
        "example": 'python vault_slo_save.py --project "mi-api" --service "api" --slo_type "availability" --target "99.9"',
        "related": ["vault_incident_save", "vault_audit"],
    },
    "vault_release_save": {
        "name": "vault_release_save",
        "script": "vault_release_save.py",
        "group": "Release",
        "purpose": "Guarda información de release.",
        "params": {
            "project": {
                "type": "string",
                "required": True,
                "description": "Proyecto",
                "validators": [],
            },
            "version": {
                "type": "string",
                "required": True,
                "description": "Versión (semver)",
                "validators": [],
            },
            "changes": {
                "type": "string",
                "required": False,
                "description": "Cambios en JSON",
                "validators": ["valid_json"],
            },
            "change_class": {
                "type": "string",
                "required": False,
                "description": "Clase del cambio según ISO/IEC 20000-1 §8.5.1",
                "validators": ["enum:standard,normal,emergency"],
            },
            "change_approver": {
                "type": "string",
                "required": False,
                "description": "Quién aprobó el cambio (ISO/IEC 20000-1 §8.5.1)",
                "validators": [],
            },
        },
        "guards": [],
        "side_effects": ["Crea nota en 01_Projects/{project}/releases/"],
        "example": 'python vault_release_save.py --project "mi-api" --version "1.2.0" --type "minor"',
        "related": ["vault_change_log", "vault_incident_save"],
    },
    "vault_risk_save": {
        "name": "vault_risk_save",
        "script": "vault_risk_save.py",
        "group": "Riesgos/Calidad",
        "purpose": "Registra riesgo del proyecto.",
        "params": {
            "project": {
                "type": "string",
                "required": True,
                "description": "Proyecto",
                "validators": [],
            },
            "title": {
                "type": "string",
                "required": True,
                "description": "Título del riesgo",
                "validators": ["not_empty"],
            },
            # Hasta v40.35 declaraba `low..critical` como texto obligatorio: la
            # CLI pide un entero 1-5 con 3 por defecto, y el esquema publicado
            # anunciaba cuatro valores que ella rechaza.
            "impact": {
                "type": "integer",
                "required": False,
                "description": "Impacto en la matriz de riesgo, 1-5 (por defecto 3)",
                "validators": ["enum:1,2,3,4,5"],
            },
        },
        "guards": [],
        "side_effects": ["Crea nota en 01_Projects/{project}/risks/"],
        "example": 'python vault_risk_save.py --project "mi-api" --title "Caida de la base" --likelihood "3" --impact "4"',
        "related": ["vault_ncr_save", "vault_privacy_save"],
    },
    "vault_privacy_save": {
        "name": "vault_privacy_save",
        "script": "vault_privacy_save.py",
        "group": "Riesgos/Calidad",
        "purpose": "Gestiona privacidad de datos.",
        "params": {
            "project": {
                "type": "string",
                "required": True,
                "description": "Proyecto",
                "validators": [],
            },
            "third_parties": {
                "type": "string",
                "required": False,
                "description": "Terceros en JSON",
                "validators": ["valid_json"],
            },
        },
        "guards": [],
        "side_effects": ["Crea nota en 02_Observability/privacy/"],
        "example": 'python vault_privacy_save.py --project "mi-api" --title "Emails de usuario" --purpose "Notificaciones" --legal_basis "consent"',
        "related": ["vault_risk_save", "vault_security_scan"],
    },
    "vault_ncr_save": {
        "name": "vault_ncr_save",
        "script": "vault_ncr_save.py",
        "group": "Riesgos/Calidad",
        "purpose": "Registra No Conformidad (NCR).",
        "params": {
            "project": {
                "type": "string",
                "required": True,
                "description": "Proyecto",
                "validators": [],
            },
            "title": {
                "type": "string",
                "required": True,
                "description": "Título de la NCR",
                "validators": ["not_empty"],
            },
            "description": {
                "type": "string",
                "required": True,
                "description": "Descripción",
                "validators": ["min_length:20"],
            },
            "severity": {
                "type": "string",
                "required": True,
                "description": "Severidad: minor, major, critical",
                "validators": ["enum:minor,major,critical"],
            },
            "detected_by": {
                "type": "string",
                "required": True,
                "description": "Detectado por: audit, customer, internal, automated",
                "validators": ["enum:audit,customer,internal,automated"],
            },
            "root_cause": {
                "type": "string",
                "required": False,
                "description": "Causa raíz",
                "validators": [],
            },
        },
        "guards": [],
        "side_effects": ["Crea nota en 02_Observability/ncr/"],
        "example": 'python vault_ncr_save.py --project "mi-api" --title "Missing validation" --severity "major" --detected_by "audit"',
        "related": ["vault_risk_save", "vault_audit"],
    },
    "vault_migrate_docs": {
        "name": "vault_migrate_docs",
        "script": "vault_migrate_docs.py",
        "group": "Migración",
        "purpose": "Migra documentación entre vaults o estructuras.",
        "params": {
            "source_path": {"ruta": "externa"},
            "dry_run": {
                "type": "boolean",
                "required": False,
                "description": "Simular sin aplicar",
                "validators": [],
            },
        },
        "guards": ["Hacer backup antes de migrar"],
        "side_effects": ["Copia/move archivos"],
        "example": 'python vault_migrate_docs.py --source_path "./docs" --project "mi-api" --dry_run "true"',
        "related": ["vault_migrate_rollback", "vault_merge"],
    },
    "vault_migrate_rollback": {
        "name": "vault_migrate_rollback",
        "script": "vault_migrate_rollback.py",
        "group": "Migración",
        "purpose": "Revierte migración anterior.",
        "params": {
        },
        "guards": ["Confirmar antes de revertir"],
        "side_effects": ["Revierte archivos migrados"],
        "example": 'python vault_migrate_rollback.py --report_path "19_Audits/migrations/2026-06-24-001.json"\npython vault_migrate_rollback.py --report_path "19_Audits/migrations/2026-06-24-001.json" --confirm true',
        "related": ["vault_migrate_docs", "vault_backup"],
    },
    "vault_bibliography_save": {
        "name": "vault_bibliography_save",
        "script": "vault_bibliography_save.py",
        "group": "Bibliografía",
        "purpose": "Guarda referencia bibliográfica.",
        "params": {
            "title": {
                "type": "string",
                "required": True,
                "description": "Título",
                "validators": ["not_empty"],
            },
            "url": {
                "type": "string",
                "required": False,
                "description": "URL",
                "validators": [],
            },
            "tags": {
                "type": "string",
                "required": False,
                "description": "Tags separados por espacio",
                "validators": [],
            },
            "author": {
                "type": "string",
                "required": False,
                "description": "Autor o entidad responsable de la fuente (opcional; nunca se inventa)",
                "validators": [],
            },
            "published-date": {
                "type": "string",
                "required": False,
                "description": "Fecha o año de publicación (ej. 2026-05-01)",
                "validators": [],
            },
            "citation-style": {
                "type": "string",
                "required": False,
                "description": "Estilo de cita generado (apa | none; default: apa)",
                "validators": [],
            },
        },
        "guards": [],
        "side_effects": ["Crea nota en 12_Bibliography/{project}-{slug}.md"],
        "example": 'python vault_bibliography_save.py --title "Clean Code" --url "https://example.com/clean-code" --summary "Guia de estilo de codigo" --source_type "book"',
        "related": ["vault_knowledge_save", "vault_search"],
    },
    "vault_graph_merge": {
        "name": "vault_graph_merge",
        "script": "vault_graph_merge.py",
        "group": "Salud del Vault",
        "purpose": "Unifica wikilinks + entity relations + code relations en graph-enriched.json con predicados semánticos.",
        "params": {
        },
        "guards": [],
        "side_effects": [
            "Genera 99_Index/graph-enriched.json",
            "Detecta AP-31 (untyped graph), AP-34 (orphan typed relations), AP-35 (relationship silos)",
        ],
        "example": "python vault_graph_merge.py",
        "related": ["vault_graph", "vault_graph_inspect", "vault_impact"],
    },
    "vault_graph_inspect": {
        "name": "vault_graph_inspect",
        "script": "vault_graph_inspect.py",
        "group": "Salud del Vault",
        "purpose": "Analiza el grafo del vault: broken links, orphans, duplicates, syntax errors, hubs.",
        "params": {},
        "guards": [],
        "side_effects": [],
        "example": "python vault_graph_inspect.py",
        "related": ["vault_graph", "vault_graph_merge", "vault_graph_fix"],
    },
    "vault_infografia": {
        "name": "vault_infografia",
        "script": "vault_infografia.py",
        "group": "Salud del Vault",
        "purpose": "Infografía HTML autónoma (sin red ni JavaScript) del estado del vault: notas por sección, tipos, estados, etiquetas, proyectos, actividad, grafo, calidad, bugs y banderas. Solo lee lo que el vault ya publica y nombra las fuentes ausentes.",
        "params": {
            "project": {"type": "string", "required": False, "description": "Limita la infografía a las notas de un proyecto", "validators": []},
            "max_sensitivity": {"type": "string", "required": False, "description": "Tope CIA de los títulos que se nombran (default: internal)", "validators": ["enum:internal,public,restricted"]},
            "json": {"type": "boolean", "required": False, "description": "Solo devuelve los datos, sin escribir", "validators": []},
        },
        "guards": [],
        "side_effects": ["Genera 02_Observability/infografia.html (o infografia-<proyecto>.html con --project)"],
        "example": "python vault_infografia.py\npython vault_infografia.py --project mi-api\npython vault_infografia.py --json",
        "related": ["vault_graph", "vault_quality_check", "vault_quality_dashboard", "vault_audit"],
    },
    "vault_graph_fix": {
        "name": "vault_graph_fix",
        "script": "vault_graph_fix.py",
        "group": "Corrección Automática",
        "purpose": "Auto-fix de broken wiki-links (stem match, fuzzy, brackets, path-anchored, stubs, wizard).",
        "params": {
            "threshold": {
                "type": "string",
                "required": False,
                "description": "Fuzzy match threshold (default: 0.7)",
                "validators": [],
            },
            "auto_apply_partial": {
                "type": "string",
                "required": False,
                "description": "Auto-fix partial matches above this threshold",
                "validators": [],
            },
            "apply": {
                "type": "string",
                "required": False,
                "description": "Apply fixes (default: dry-run)",
                "validators": [],
            },
            "only": {
                "type": "string",
                "required": False,
                "description": "Only run: brackets, path_anchored",
                "validators": ["enum:brackets,path_anchored"],
            },
        },
        "guards": ["Hacer backup antes de aplicar fixes"],
        "side_effects": ["Modifica wikilinks en notas", "Crea stubs si es necesario"],
        "example": 'python vault_graph_fix.py --apply --threshold 0.7\npython vault_graph_fix.py --only brackets',
        "related": ["vault_graph", "vault_graph_inspect", "vault_fix_brackets"],
    },
    "vault_history_compact": {
        "name": "vault_history_compact",
        "script": "vault_history_compact.py",
        "group": "Versionado",
        "purpose": "Rota versiones en .history/: mantiene N mas recientes, borra el resto.",
        "params": {
            "keep": {
                "type": "integer",
                "required": False,
                "description": "Numero de versiones a mantener (default: 10)",
                "validators": ["min:1"],
            },
            "note": {
                "type": "string",
                "required": False,
                "description": "Solo procesar esta nota",
                "validators": [],
            },
            "apply": {
                "type": "boolean",
                "required": False,
                "description": "Aplicar el pruning (sin esto solo dry-run)",
                "validators": [],
            },
        },
        "guards": [],
        "side_effects": ["Borra archivos de .history/"],
        "example": "python vault_history_compact.py --apply\npython vault_history_compact.py --apply --keep 5",
        "related": ["vault_undo", "vault_write"],
    },
    # Las dos únicas tools sin script Python: están implementadas nativas en
    # mcp/nodejs/vault-mcp-server.mjs. `script: ""` sola no dice eso — los guards
    # que iteran el catálogo las saltaban en silencio creyéndolas inexistentes.
    # `runtime` lo declara, y test_source_hygiene comprueba que el .mjs las tiene.
    "vault_backup_base64": {
        "name": "vault_backup_base64",
        "script": "",
        "runtime": "node",
        "group": "Backups",
        "purpose": "Crea backup comprimido base64 del vault completo. Antes de cualquier migración o modificación masiva.",
        "params": {
            "label": {
                "type": "string",
                "required": False,
                "description": "Etiqueta del backup (default: backup-timestamp)",
                "validators": [],
            },
        },
        "guards": [],
        "side_effects": ["Genera archivo .b64zip.json en vault-backups/"],
        # MCP-only (no script): the server has no `--tool` flag, so the example
        # is the JSON-RPC call a client sends (QA-PORT-11, 2026-11-17).
        "example": 'tools/call {"name": "vault_backup_base64", "arguments": {"label": "antes-de-migrar"}}',
        "related": ["vault_restore_base64", "vault_backup"],
    },
    "vault_restore_base64": {
        "name": "vault_restore_base64",
        "script": "",
        "runtime": "node",
        "group": "Backups",
        "purpose": "Restaura vault desde backup base64. Requiere --confirm true. Restaura a directorio nuevo sin tocar el original.",
        "params": {
            "path": {
                "type": "string",
                "required": True,
                "description": "Ruta al archivo .b64zip.json",
                "validators": ["file_exists"],
            },
            "confirm": {
                "type": "string",
                "required": False,
                "description": "Confirmar restauración (debe ser 'true')",
                "validators": [],
            },
        },
        "guards": ["Confirmación explícita requerida"],
        "side_effects": ["Restaura vault a nuevo directorio"],
        "example": 'tools/call {"name": "vault_restore_base64", "arguments": {"path": "backups/vault.b64zip.json", "confirm": "true"}}',
        "related": ["vault_backup_base64", "vault_restore"],
    },
    # ── Memoria de contexto ──────────────────────────────────────────────────
    # Eje consulta → contexto: recuperar y empaquetar lo que hace falta para
    # responder. Complementa el eje escritura → gobernanza del resto del
    # catálogo. Sin base de datos ni embeddings: reglas léxicas y el grafo.
    "vault_preferences": {
        "name": "vault_preferences",
        "script": "vault_preferences.py",
        "group": "Memoria de Contexto",
        "purpose": "Preferencias del usuario como contexto estable: cómo quiere trabajar, qué no debe tocarse. Se revocan, no se borran.",
        "params": {
            "set": {"type": "bool", "required": False,
                    "description": "Registra o actualiza una preferencia", "validators": []},
            "list": {"type": "bool", "required": False,
                     "description": "Lista las preferencias registradas", "validators": []},
            "context": {"type": "bool", "required": False,
                        "description": "Bloque markdown listo para inyectar", "validators": []},
            "revoke": {"type": "string", "required": False,
                       "description": "Ruta de la preferencia a revocar", "validators": ["within_vault"]},
            "category": {"type": "string", "required": False,
                         "description": "workflow | style | tooling | constraints | domain", "validators": []},
            "title": {"type": "string", "required": False,
                      "description": "Título de la preferencia", "validators": []},
            "statement": {"type": "string", "required": False,
                          "description": "Enunciado: qué debe hacer el agente", "validators": []},
            "strength": {"type": "string", "required": False,
                         "description": "must | should | may (default: should)", "validators": []},
            "reason": {"type": "string", "required": False,
                       "description": "Motivo de la revocación (obligatorio con --revoke)", "validators": []},
            "agent": {"type": "string", "required": False,
                      "description": "Agente que ejecuta (AP-16)", "validators": []},
        },
        "guards": ["AP-16: requiere agent o VAULT_AGENT",
                   "Categoría validada contra vault_registry",
                   "Revocar exige motivo y no borra la nota"],
        "side_effects": ["Crea/actualiza nota en 17_Preferences/{category}/",
                         "Actualiza índice de 17_Preferences"],
        "example": 'python vault_preferences.py --set --category constraints --title "No mover tools" --statement "No propagar scripts a otros repos" --strength must\npython vault_preferences.py --context',
        "related": ["vault_context_pack", "vault_write"],
    },
    "vault_model_profile": {
        "name": "vault_model_profile",
        "script": "vault_model_profile.py",
        "group": "Memoria de Contexto",
        "purpose": "Perfil de modelo LLM para contexto adaptativo. Auto-detecta el modelo desde VAULT_MODEL_PROFILE y expone budget correcto para vault_context_pack.",
        "params": {
            "list": {"type": "bool", "required": False,
                     "description": "Lista perfiles disponibles", "validators": []},
            "active": {"type": "bool", "required": False,
                       "description": "Devuelve el perfil activo", "validators": []},
            "set": {"type": "string", "required": False,
                    "description": "Activa el perfil dado (id)", "validators": []},
            "auto": {"type": "string", "required": False,
                     "description": "Auto-detecta desde nombre del cliente MCP", "validators": []},
            "budget": {"type": "bool", "required": False,
                       "description": "Solo imprime el budget (consumo interno)", "validators": []},
            "window": {"type": "bool", "required": False,
                       "description": "Solo imprime context_window", "validators": []},
        },
        "guards": [],
        "side_effects": ["Actualiza 17_Preferences/model_profile.active"],
        "example": 'python vault_model_profile.py --list\npython vault_model_profile.py --set claude\npython vault_model_profile.py --auto "claude-desktop"',
        "related": ["vault_context_pack", "vault_preferences"],
    },
    "vault_bug_save": {
        "name": "vault_bug_save",
        "script": "vault_bug_save.py",
        "group": "Defectos y Cuarentena",
        "purpose": "Ciclo del defecto en 18_Bugs/: síntoma → causa raíz → corrección verificada, con aristas de causalidad tipadas.",
        "params": {
            "project": {"type": "string", "required": True,
                        "description": "Slug del proyecto", "validators": []},
            "title": {"type": "string", "required": True,
                      "description": "Título breve del defecto", "validators": []},
            "symptom": {"type": "string", "required": True,
                        "description": "Qué se observa que falla (obligatorio: sin síntoma no es reproducible)", "validators": []},
            "phase": {"type": "string", "required": False,
                      "description": "open | root-cause | fixed — determina la subcarpeta", "validators": []},
            "status": {"type": "string", "required": False,
                       "description": "open | confirmed | in_fix | fixed | wont_fix | duplicate", "validators": []},
            "severity": {"type": "string", "required": False,
                         "description": "critical | high | medium | low", "validators": []},
            "repro": {"type": "string", "required": False,
                      "description": "Pasos de reproducción", "validators": []},
            "root_cause": {"type": "string", "required": False,
                           "description": "Causa raíz identificada", "validators": []},
            "fix": {"type": "string", "required": False,
                    "description": "Corrección aplicada", "validators": []},
            "causes": {"type": "array", "required": False,
                       "description": "Notas que este defecto causa (arista tipada)", "validators": []},
            "caused_by": {"type": "array", "required": False,
                          "description": "Notas que lo causan (arista tipada)", "validators": []},
            "verified_by": {"type": "string", "required": False,
                            "description": "Test que verifica la corrección", "validators": []},
            "agent": {"type": "string", "required": False,
                      "description": "Agente que registra (AP-16)", "validators": []},
        },
        "guards": ["AP-16: requiere agent o VAULT_AGENT",
                   "AP-38: status canónico + bug_state de dominio",
                   "Síntoma obligatorio y no vacío",
                   "La fase determina la subcarpeta: estado y ubicación no pueden divergir"],
        "side_effects": ["Crea nota en 18_Bugs/{open|root-causes|fixed}/",
                         "Actualiza 18_Bugs/.bugs-index.json"],
        "example": 'python vault_bug_save.py --project mi-api --title "Token numérico coercionado" --symptom "El literal 0.5 llega al CSS como 0.5px" --severity high --agent claude',
        "related": ["vault_log_error", "vault_test_save", "vault_ncr_save"],
    },
    "vault_quarantine": {
        "name": "vault_quarantine",
        "script": "vault_quarantine.py",
        "group": "Defectos y Cuarentena",
        "purpose": "Retiene notas sin destino seguro en 20_Quarantine/ conservando su origen. La alternativa a retener no es limpiar: es borrar.",
        "params": {
            "add": {"type": "string", "required": False,
                    "description": "Ruta de la nota a retener", "validators": ["within_vault"]},
            "restore": {"type": "string", "required": False,
                        "description": "Nota a devolver a su origen: su ruta en 20_Quarantine/ o la de origen que muestra list", "validators": ["within_vault"]},
            "list": {"type": "bool", "required": False,
                     "description": "Lista lo retenido y sin restaurar", "validators": []},
            "reason": {"type": "string", "required": False,
                       "description": "Por qué se retiene (obligatorio con --add)", "validators": []},
            "category": {"type": "string", "required": False,
                         "description": "unclassified | suspicious | duplicates", "validators": []},
            "agent": {"type": "string", "required": False,
                      "description": "Agente que actúa (AP-16)", "validators": []},
        },
        "guards": ["AP-16: requiere agent o VAULT_AGENT",
                   "Razón obligatoria y no vacía",
                   "La nota se mueve, no se copia",
                   "Restaurar sobre un origen ocupado falla en vez de sobrescribir"],
        "side_effects": ["Mueve la nota a 20_Quarantine/{category}/",
                         "Actualiza 20_Quarantine/.quarantine-ledger.json (append-only)"],
        "example": 'python vault_quarantine.py --add "07_Knowledge/rara.md" --reason "Sin frontmatter y origen desconocido" --agent claude\npython vault_quarantine.py --list',
        "related": ["vault_merge", "vault_security_scan", "vault_move"],
    },
    "vault_arquitectura_en": {
        "name": "vault_arquitectura_en",
        "script": "vault_arquitectura_en.py",
        "group": "Memoria de Contexto",
        "purpose": "La arquitectura de un proyecto vista en una fecha o versión, o lo que cambió entre dos: qué notas regían, su texto entonces (desde .history/) y sus files:. Solo lectura.",
        "params": {
            "fecha": {
                "type": "string",
                "required": False,
                "description": "YYYY-MM-DD: qué arquitectura regía al final de ese día",
                "validators": [],
            },
            "version": {
                "type": "string",
                "required": False,
                "description": "vX.Y[.Z]: qué regía en esa versión (fecha de su nota de release, o vigente_desde:)",
                "validators": [],
            },
            "desde": {
                "type": "string",
                "required": False,
                "description": "Inicio del rango: fecha o versión",
                "validators": [],
            },
            "hasta": {
                "type": "string",
                "required": False,
                "description": "Fin del rango: fecha o versión",
                "validators": [],
            },
            "project": {
                "type": "string",
                "required": False,
                "description": "Limita a las notas y releases de ese proyecto",
                "validators": [],
            },
        },
        "guards": ["Solo lectura: no escribe nada en el vault",
                   "La fecha de una versión guardada sale de su nombre en .history/, nunca del mtime",
                   "Lo indecidible sale en indeterminadas: no se adivina"],
        "side_effects": [],
        "example": "python vault_arquitectura_en.py --fecha 2026-05-03\npython vault_arquitectura_en.py --desde v1.0 --hasta v1.5 --project demo",
        "related": ["vault_undo", "vault_supersede", "vault_release_save", "vault_context_pack"],
    },
    "vault_subgraph": {
        "name": "vault_subgraph",
        "script": "vault_subgraph.py",
        "group": "Memoria de Contexto",
        "purpose": "Subgrafo de K semillas y N saltos, ruta más corta (--path), explicación de nodo (--explain) y reporte estructural (--report: god nodes, comunidades, puentes y epistémica).",
        "params": {
            "seeds": {"type": "array", "required": False,
                      "description": "Notas de partida (ruta, ruta sin .md o título)", "validators": []},
            "path": {"type": "array", "required": False,
                     "description": "Par [origen, destino] para calcular la ruta más corta en saltos", "validators": []},
            "explain": {"type": "string", "required": False,
                        "description": "Nodo a explicar (comunidad, god-node y vecindario epistémico)", "validators": []},
            "report": {"type": "boolean", "required": False,
                       "description": "Emite el reporte estructural compacto del grafo (GRAPH_REPORT)", "validators": []},
            "top": {"type": "int", "required": False,
                    "description": "Tope de entradas para --report o vecinos en --explain (default: 10)", "validators": ["min:1"]},
            "hops": {"type": "int", "required": False,
                     "description": "Saltos de expansión (default: 2)", "validators": ["min:0", "max:6"]},
            "direction": {"type": "string", "required": False,
                          "description": "in | out | both (default: both)", "validators": []},
            "max_nodes": {"type": "int", "required": False,
                          "description": "Tope de nodos (default: 50)", "validators": ["min:1"]},
            "predicate": {"type": "array", "required": False,
                          "description": "Filtra por tipo de relación", "validators": []},
            "section": {"type": "string", "required": False,
                        "description": "Limita a una sección", "validators": []},
            "format": {"type": "string", "required": False,
                       "description": "json | mermaid | markdown (default: json)", "validators": []},
        },
        "guards": ["Requiere 99_Index/graph.json o graph-enriched.json"],
        "side_effects": [],
        "example": 'python vault_subgraph.py --seeds "vault-hub" --hops 1',
        "related": ["vault_impact", "vault_graph", "vault_context_pack"],
    },
    "vault_query_parse": {
        "name": "vault_query_parse",
        "script": "vault_query_parse.py",
        "execution_module": "vault_toolkit.operations.vault_query_parse",
        "group": "Memoria de Contexto",
        "purpose": "Lenguaje natural → consulta estructurada (términos, secciones, tags, semillas, ventana temporal, intención) y plan de tools. Determinista, sin modelo.",
        "params": {
            "query": {"type": "string", "required": True,
                      "description": "Pregunta en lenguaje natural", "validators": []},
            "explain": {"type": "bool", "required": False,
                        "description": "Incluye la evidencia de cada campo inferido", "validators": []},
            "plan_only": {"type": "bool", "required": False,
                          "description": "Emite solo el plan de tools", "validators": []},
        },
        "guards": [],
        "side_effects": [],
        "example": 'python vault_query_parse.py "que decidimos la semana pasada sobre MCP" --explain',
        "related": ["vault_context_pack", "vault_search", "vault_subgraph"],
    },
    "vault_context_pack": {
        "name": "vault_context_pack",
        "script": "vault_context_pack.py",
        "group": "Memoria de Contexto",
        "purpose": "Pregunta → contexto empaquetado bajo presupuesto de tokens: parse, búsqueda léxica, expansión por grafo, rerank y Top-K.",
        "params": {
            "query": {"type": "string", "required": True,
                      "description": "Pregunta en lenguaje natural", "validators": []},
            "budget": {"type": "int", "required": False,
                       "description": "Presupuesto en tokens (default: 4000)", "validators": ["min:1"]},
            "top_k": {"type": "int", "required": False,
                      "description": "Máximo de notas candidatas (default: 12)", "validators": ["min:1"]},
            "excerpt_tokens": {"type": "int", "required": False,
                               "description": "Tope por nota (default: 350)", "validators": ["min:1"]},
            "min_score": {"type": "float", "required": False,
                          "description": "Descarta candidatas por debajo de este score", "validators": []},
            "no_preferences": {"type": "bool", "required": False,
                               "description": "No inyecta las preferencias 'must'", "validators": []},
            "incluir_historico": {"type": "bool", "required": False,
                                  "description": "Devuelve las notas históricas (superseded_by, archived, deprecated, obsolete, revoked, fuentes archivadas, cuarentena) al ranking, penalizadas. Por defecto solo verdad vigente.",
                                  "validators": []},
            "format": {"type": "string", "required": False,
                       "description": "json | markdown (default: json)", "validators": []},
            "topic": {"type": "string", "required": False,
                      "description": "Solo notas cuyo topic: declarado incluye este tópico; topic_excluded cuenta las que deja fuera (ADR-0020)",
                      "validators": []},
        },
        "guards": ["El presupuesto recorta notas enteras: nunca entrega media nota como entera",
                   "Requiere 99_Index/search-index.json y graph.json"],
        "side_effects": [],
        "example": 'python vault_context_pack.py "que decidimos sobre el transporte MCP" --budget 2000',
        "related": ["vault_query_parse", "vault_subgraph", "vault_search", "vault_preferences"],
    },
    "vault_ingest": {
        "name": "vault_ingest",
        "script": "vault_ingest.py",
        "group": "Memoria de Contexto",
        "purpose": "Ingesta gobernada de conversaciones, ficheros y URLs con extracción de entidades. Dry-run por defecto; pre-vuelo anti-poison no desactivable.",
        "params": {
            "file": {"type": "string", "required": False,
                     "description": "Fichero de origen", "validators": ["file_exists"],
                     "ruta": "externa"},
            "text": {"type": "string", "required": False,
                     "description": "Texto literal", "validators": []},
            "stdin": {"type": "bool", "required": False,
                      "description": "Lee de stdin", "validators": []},
            "url": {"type": "string", "required": False,
                    "description": "URL http(s); requiere allow_network", "validators": []},
            "section": {"type": "string", "required": True,
                        "description": "Sección destino (no admite 00_System, 99_Index ni 17_Preferences)", "validators": []},
            "subfolder": {"type": "string", "required": False,
                          "description": "Subcarpeta dentro de la sección", "validators": []},
            "commit": {"type": "bool", "required": False,
                       "description": "Escribe de verdad (por defecto es dry-run)", "validators": []},
            "max_notes": {"type": "int", "required": False,
                          "description": "Tope de notas derivadas (default: 20)", "validators": ["min:1"]},
            "allow_network": {"type": "bool", "required": False,
                              "description": "Permite descargar la URL", "validators": []},
            "agent": {"type": "string", "required": False,
                      "description": "Agente que ejecuta (AP-16)", "validators": []},
            "archivar_fuente": {"type": "bool", "required": False,
                                "description": "Guarda la fuente literal en 10_Migrated/fuentes/ y enlaza las notas con source: [[...]] (solo texto, AP-15)",
                                "validators": []},
            "desde_pack": {"type": "string", "required": False,
                           "description": "Envelope JSON de vault_context_pack: el texto es la respuesta y se guarda como un borrador que cita sus notas",
                           "validators": ["file_exists"]},
        },
        "guards": ["Pre-vuelo anti-poison obligatorio (cli.safety)",
                   "AP-16: requiere agent o VAULT_AGENT",
                   "Dry-run por defecto: escribir exige commit",
                   "Nunca sobrescribe una nota existente",
                   "Red apagada salvo allow_network explícito"],
        "side_effects": ["Con --commit: crea notas en la sección destino con status draft",
                         "Actualiza el índice de la sección",
                         "Con --commit --archivar-fuente: crea la fuente literal en 10_Migrated/fuentes/ (nunca la sobrescribe)"],
        "example": 'python vault_ingest.py --file notas.md --section 07_Knowledge\npython vault_ingest.py --file notas.md --section 07_Knowledge --commit',
        "related": ["vault_write", "vault_knowledge_save", "vault_context_pack"],
    },
}

# ──── end TOOLS_CATALOG ────

#: Tools que arrancan un servicio y no vuelven hasta que las matan
#: (`serve_forever`). Siguen catalogadas y se lanzan como proceso propio desde la
#: CLI; por MCP cada llamada acababa en TOOL_TIMEOUT, así que no se exponen
#: (AP-44: `tools/list` no anuncia lo que el consumidor no puede completar).
SERVICIOS_DE_PROCESO_LARGO: frozenset = frozenset({"vault_token_service"})

#: Tools sin script Python: implementadas de forma nativa en el servidor MCP.
#: **Fuente única** del criterio — `cli/registry.py` lo importa de aquí y el
#: `.mjs` lo lee de `tools-catalog.json`. No son fragmentos ausentes: son
#: fragmentos de otro runtime, y distinguirlas evita reportar un AP-04 falso.
NATIVE_JS_TOOLS: frozenset = frozenset({
    "vault_backup_base64",
    "vault_restore_base64",
})

GROUPS: Dict[str, List[str]] = {
    "Core": [
        "vault_write",
        "vault_read",
        "vault_search",
        "vault_list",
        "vault_append",
        "vault_diff",
        "vault_merge",
        "vault_move",
    ],
    "Observabilidad": ["vault_log_error"],
    "Salud del Vault": ["vault_fuente_unica", "vault_audit", "vault_gobernanza", "vault_validate", "vault_graph", "vault_graph_merge", "vault_graph_inspect", "vault_infografia"],
    "Patrones": ["vault_pattern_save", "vault_pattern_list"],
    "Diagramas": [
        "vault_diagram_save",
        "vault_relation_add",
        "vault_mermaid_check",
        "vault_diagram_export",
    ],
    "Conocimiento": ["vault_knowledge_save", "vault_knowledge_get"],
    "Runbooks": ["vault_runbook_save", "vault_runbook_log"],
    "Infraestructura": [
        "vault_infra_save",
        "vault_infra_map",
        "vault_env_save",
        "vault_env_matrix",
    ],
    "Migración": ["vault_migrate_docs", "vault_migrate_rollback"],
    "Línea de Tiempo": ["vault_timeline"],
    "Vista del Proyecto": ["vault_project_status", "vault_project_overview", "vault_project"],
    "Código": [
        "vault_code_module",
        "vault_code_relation",
        "vault_code_map",
        "vault_code_query",
        "vault_code_sync",
        "vault_code_review",
        "vault_code_tag",
    ],
    # vault_backup_base64 / vault_restore_base64 son JS-native (script: ""), y por
    # eso quedaron fuera de esta lista durante varias versiones: declaraban
    # "group": "Backups" en TOOLS_CATALOG pero GROUPS no las contenía, así que
    # cualquier recorrido por grupos las omitía en silencio. No tener entry point
    # Python no las saca del catálogo.
    "Backups": [
        "vault_backup",
        "vault_backup_list",
        "vault_restore",
        "vault_backup_base64",
        "vault_restore_base64",
    ],
    "Seguridad": ["vault_security_scan"],
    "Índices": ["vault_section_index", "vault_master_index", "vault_reindex"],
    "Bibliografía": ["vault_bibliography_save"],
    "Drift Detection": ["vault_drift_detect"],
    "Flujos": ["vault_flow_save"],
    "Requerimientos": ["vault_requirement_save"],
    "Tests": ["vault_test_save", "vault_qa_save", "vault_quality_dashboard"],
    "IA Governance": ["vault_ai_decision"],
    "Change Log": ["vault_change_log", "vault_delete"],
    "Data Quality": ["vault_quality_check", "vault_fundamentals"],
    "Propagación": ["vault_impact", "vault_propagate"],
    "Tokens": ["vault_tokens", "vault_token_counter", "vault_token_service"],
    "Session Delta y Tags": ["vault_delta", "vault_ronda", "vault_tags"],
    "Normas": [
        "vault_norms",
        "vault_arch",
        "vault_blame_audit",
        "vault_changelog_check",
        "vault_error_contract",
        "vault_foreign_check",
        "vault_gate",
        "vault_doc_counts",
        "vault_doc_sync",
        "vault_doc_staleness",
        "vault_noop_audit",
        "vault_smoke",
        "vault_toolkit_audit",
        "vault_voice",
        "vault_servicio",
        "vault_blueprint",
        "vault_norms_coherence",
        "vault_criterios",
        "vault_ciclos",
        "vault_clones",
        "vault_kernel",
        "vault_excepcion_declarada",
        "vault_silencio",
        "vault_recursos",
        "vault_procesos_git",
        "vault_tests_higiene",
        "vault_produccion",
        "vault_esquema",
        "vault_metricas",
        "vault_fix_all",
    ],
    "Producción/SRE": ["vault_incident_save", "vault_slo_save"],
    "Release": ["vault_release_save"],
    "Riesgos/Calidad": ["vault_risk_save", "vault_privacy_save", "vault_ncr_save"],
    "Bootstrap": ["vault_init", "vault_onboard"],
    "Corrección Automática": ["vault_fix_brackets", "vault_graph_fix", "vault_frontmatter_heal",
                              "vault_frontmatter_completar", "vault_supersede"],
    "Versionado": ["vault_standard_upgrade", "vault_undo", "vault_history_compact"],
    "Gestión de Carpetas": ["vault_folder_registry", "vault_section"],
    "Memoria de Contexto": [
        "vault_preferences",
        "vault_model_profile",
        "vault_query_parse",
        "vault_subgraph",
        "vault_context_pack",
        "vault_ingest",
        "vault_arquitectura_en",
    ],
    # Grupo 36 (v39) — el ciclo del defecto y la retención sin borrado. Ambas
    # secciones salen de medir el parque real, no de un diseño a priori.
    "Defectos y Cuarentena": [
        "vault_bug_save",
        "vault_quarantine",
    ],
    # Grupo 37 (v39.4) — las capacidades que un agente descubre e invoca por
    # nombre. Existían desde v36 en `agent/skills/` y en `docs/SKILLS.md`,
    # pero fuera del catálogo y fuera del tool-spec: AP-42 —tool publicada sin
    # contrato ejecutable— sobre la puerta de entrada de los agentes.
    "Skills": [
        "vault_sdd_init",
        "vault_sanacion",
    ],
}


VALIDATORS: Dict[str, callable] = {}
