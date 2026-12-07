"""PAT-12 - la entrada del catalogo, en su paquete.

Data only: `vault_norms_catalog` lee este fichero con `ast.literal_eval` y
no lo importa. Las caras estan en `porque.md`.
"""

NORMA = {
    "code": "PAT-12",
    "distinguido_de": {
        "PAT-9": (
            "PAT-9 presupuesta el esquema que el agente lee (AGENTS.md, "
            "CLAUDE.md): ficheros generados, donde el maximo es duro y quien "
            "escribe es una tool. PAT-12 presupuesta las notas documentales "
            "que el agente escribe: el presupuesto informa (`shape_review`) "
            "y decide quien escribe, no la herramienta."
        ),
        "PAT-11": (
            "PAT-11 preserva el presupuesto del agente al consultar (offload "
            "de contexto). PAT-12 presupuesta el documento que se escribe, "
            "no la ventana en la que se lee."
        ),
    },
    "name": "Forma documental con presupuesto",
    "type": "pattern",
    "category": "structure",
    "severity": "N/A",
    "enforcement": "recommended",
    "description": (
        "Toda nota documental que un agente escribe puede declarar su forma "
        "(`document_shape`) entre las del dueno "
        "(`vault.kernel.redaccion.ESPECIFICACIONES_FORMA`), y cada forma "
        "lleva un presupuesto de lineas y palabras min/nominal/max "
        "calibrado con percentiles del corpus de notas reales -p50 nominal, "
        "p75-p90 techo-, no a ojo. La forma exige secciones concretas "
        "(alcance, hallazgos, evidencia...), estampa vocabulario epistemico "
        "y da al escritor un molde verificable en vez de una pagina en blanco."
    ),
    "signal": (
        "`vault_write --shape informe` devuelve `shape_review` con el "
        "estado del presupuesto (`bajo`/`en_rango`/`alto`), las lineas y "
        "palabras medidas y las secciones recomendadas; `vault_audit` "
        "diagnostica las notas que declaran forma sin penalizar "
        "(`_detect_redaccion_y_citas`). El presupuesto es informativo: el "
        "maximo es un aviso y el minimo no bloquea - lo decidio el CI, que "
        "mostro que un guard duro calibrado con percentiles rechazaba "
        "contenido legitimo con todas las secciones correctas."
    ),
    "prevention": (
        "El presupuesto se calibra contra el corpus y vive en su dueno "
        "(`redaccion.py`); ninguna tool lo duplica ni lo copia a mano. La "
        "entrega del veredicto es `shape_review`, no un error: quien "
        "escribe decide si completa las secciones recomendadas o elige una "
        "forma mas corta. Consistente con PAT-9 en el criterio (presupuesto "
        "medido, no intuicion) y distinto en la frontera de mutacion: el "
        "esquema generado tiene maximo duro porque lo escribe una tool; la "
        "nota documental informa porque escribe un agente con criterio."
    ),
    "tools_enforcing": [],
    "tools_detecting": [],
    "tools_del_patron": ["vault_write", "vault_audit"],
    "introduced_version": "v41.29",
    "revisado_en": "2026-12-07",
}
