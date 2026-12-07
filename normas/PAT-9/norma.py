"""PAT-9 — the catalog entry, in its package.

Data only: `vault_norms_catalog` reads this file with `ast.literal_eval` and
does not import it. The faces are in `porque.md`.
"""

NORMA = {
    "code": "PAT-9",
    "distinguido_de": {
        "PAT-8": (
            "PAT-8 es la capa del wiki: lo que el agente aprende vuelve como "
            "página. PAT-9 es la capa del esquema: el fichero que el agente "
            "lee para saber cómo se trabaja en el vault, entre ellas cuándo "
            "guardar una respuesta."
        ),
        "PAT-10": (
            "PAT-9 genera el esquema de operación que el agente lee en cada "
            "sesión. PAT-10 clasifica la lógica de negocio detectada en código "
            "en ocho operaciones universales y fija nombres oficiales de patrones."
        ),
        "PAT-12": (
            "PAT-9 presupuesta el esquema generado que el agente lee "
            "(máximo duro, lo escribe una tool). PAT-12 presupuesta las "
            "notas documentales que el agente escribe (informativo, decide "
            "quien escribe)."
        ),
    },
    "name": "Esquema del agente generado",
    "type": "pattern",
    "category": "structure",
    "severity": "N/A",
    "enforcement": "recommended",
    "description": (
        "El fichero que un agente lee en cada tarea —`AGENTS.md`, "
        "`CLAUDE.md`…— se genera desde los registros del vault y no se "
        "escribe a mano: el mapa de carpetas, la regla de nombres (CN-01), "
        "dónde viven las decisiones, el comando de pruebas que el dueño "
        "declara y el protocolo de sesión. Es la capa de esquema de la LLM "
        "Wiki de Karpathy, y el AGENTS.md corto que dice dónde viven las "
        "decisiones de Torti Code. Tiene un presupuesto de líneas: un "
        "esquema largo se lee en diagonal. En este repo, `AGENTS.md` y "
        "`CLAUDE.md` son manuales y el mismo presupuesto se mide sobre ellos: "
        "el detalle va a documentos enlazados."
    ),
    "signal": (
        "`vault_preferences --adapters` escribe los adaptadores con la "
        "política derivada y, si alguno pasaría de `LINEAS_MAXIMAS_ADAPTER` "
        "líneas, no escribe ninguno y lo dice con `VALIDATION_FAILED`. "
        "`vault_doc_counts --check` mide los ficheros raíz del repo contra "
        "`vault.meta_toolkit.estandar.contexto_agentes.LIMITES` y falla si "
        "superan el máximo de líneas o de palabras."
    ),
    "prevention": (
        "N/A — es el patrón correcto. Lo que crece con el vault —las "
        "preferencias del dueño— se recorta apuntando a la lista completa; "
        "si la parte derivada sola no cabe, se acorta el registro que la "
        "produce, no el presupuesto. En el repo, lo que no cabe en el "
        "contrato raíz se mueve a un documento enlazado con su dueño y su "
        "fecha. El adaptador es entrega, no enforcing: la política se aplica "
        "en la frontera de mutación."
    ),
    "tools_enforcing": [],
    "tools_detecting": [],
    "tools_del_patron": ["vault_preferences", "vault_doc_counts"],
    "introduced_version": "v41.27",
    "revisado_en": "2026-12-05",
}
