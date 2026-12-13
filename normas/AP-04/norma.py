"""AP-04 — la entrada del catálogo, en su paquete (deuda #10, lote AP-01..AP-20).

Solo datos: `vault_norms_catalog` lee este fichero con `ast.literal_eval` y no
lo importa, así que aquí no cabe ni un import ni una expresión que haya que
ejecutar. Movida tal cual desde `NORM_CATALOG` el 2026-10-09; las caras están en
`porque.md`.
"""

NORMA = {
    "code": "AP-04",
    "distinguido_de": {
        "AP-01": (
            "Las dos documentan algo que el código no hace. AP-01 es la "
            "afirmación inventada: no hay implementación ni intención de tenerla, "
            "y el discriminador es que no existe rastro en el repo. AP-04 es el "
            "roadmap escrito en presente: la feature está planeada y la nota la "
            "presenta como ya entregada. Una se corrige borrando la afirmación; "
            "la otra, marcando el estado."
        ),
        "AP-08": (
            "Las dos son documentación desalineada del código, en sentidos "
            "opuestos. AP-04 va por delante —describe lo que aún no existe—; "
            "AP-08 va por detrás —describe una versión que ya pasó—. El "
            "discriminador es la dirección del desfase respecto a la versión "
            "viva."
        ),
        "AP-42": (
            "AP-04 mide la nota: describe como entregado algo que no lo está. "
            "AP-42 mide la tool: está publicada en el catálogo y nunca se "
            "ejecutó. El discriminador es el sujeto medido —texto frente a "
            "artefacto ejecutable—, y por eso una la detecta el audit de "
            "contenido y la otra el smoke."
        ),
    },
    "name": "Features aspiracionales documentadas como implementadas",
    "type": "antipattern",
    "category": "content-quality",
    "severity": "high",
    # `recommended`, no `audit`: el catálogo define `audit` como «vault_audit
    # detecta retrospectivamente» (vault/kernel/normativa/norms_catalog.py), y
    # AP-04 no tiene detector —ni puede tenerlo, sin leer el cuerpo de la nota
    # contra el estado real del sistema (cobertura_descubierta). Prometer una
    # deteccion que no existe es la misma falta que la norma denuncia: el
    # catálogo debe decir la verdad sobre lo que vigila. La severidad no baja:
    # la norma sigue siendo alta; lo que no hay es una puerta que la mida
    # (G-11: decision de la persona, anotada el 2026-11-29).
    "enforcement": "audit",
    "description": (
        "Documentar comportamientos futuros o planeados como si ya existieran. "
        "Confunde al agente sobre el estado real del sistema."
    ),
    "signal": "Notas sin campo status o con status:planned que describen funcionalidad en presente.",
    "prevention": "Usar status: planned/in-progress/implemented. Nunca describir en presente algo que no está deployado.",
    "tools_enforcing": [],
    "tools_detecting": ["vault_audit"],
        # La cobertura que declaraba este campo (el hueco de que nadie la
    # detectaba) esta SALDADA desde el 2026-12-12: `vault_audit` la detecta
    # con `aspiracional_en_presente` -nota con `status` de trabajo no
    # terminado que ademas describe en presente en su entrada-. El registro
    # del hueco vive en la historia de este fichero (git), no aqui: declarar
    # un hueco y un detector a la vez es decir dos cosas contrarias.
    "introduced_version": "v19",
    "revisado_en": "2026-10-09",
    # C-13 (2026-12-13): la cadencia se declara por norma cuando la
    # por defecto (90 dias) no encaja. Repartir el pico de revisiones
    # (66 normas vencian el mismo dia) es repartir la CARGA: `revisado_en`
    # es un hecho y no se toca.
    "cadencia_dias": 150,

}
