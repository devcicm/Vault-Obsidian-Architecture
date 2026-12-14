"""AP-08 — la entrada del catálogo, en su paquete (deuda #10, lote AP-01..AP-20).

Solo datos: `vault_norms_catalog` lee este fichero con `ast.literal_eval` y no
lo importa, así que aquí no cabe ni un import ni una expresión que haya que
ejecutar. Movida tal cual desde `NORM_CATALOG` el 2026-10-09; las caras están en
`porque.md`.
"""

NORMA = {
    "code": "AP-08",
    "distinguido_de": {
        "AP-76": (
            "AP-08 es la nota que ya describe algo que cambió —el código que "
            "documenta se tocó después que ella—. AP-76 no mira el código: "
            "dice que nadie ha comprobado la nota en su plazo, cambiara algo "
            "o no. Una revisión vencida puede seguir siendo cierta."
        ),
        "AP-04": (
            "Las dos son documentación desalineada del código, en sentidos "
            "opuestos. AP-04 va por delante —describe lo que aún no existe—; "
            "AP-08 va por detrás —describe una versión que ya pasó—. El "
            "discriminador es la dirección del desfase respecto a la versión "
            "viva."
        ),
    },
    "name": "Documentación anclada a versiones obsoletas",
    "type": "antipattern",
    "category": "content-quality",
    "severity": "medium",
    "enforcement": "audit",
    "description": (
        "Notas que mencionan versiones específicas de librerías, APIs o protocolos que ya "
        "fueron actualizadas, sin indicar que el contenido puede estar desactualizado."
    ),
    "signal": (
        "Notas con versiones hardcodeadas (v1.2.3) y updatedAt > 90 días. "
        "Desde v41.3, ejecutable: una nota que declara su código en `files:` "
        "y cuyo `updatedAt` es anterior al último commit que tocó esos "
        "ficheros (`vault_drift_detect --mode vigencia`)."
    ),
    "prevention": (
        "Declarar en `files:` los ficheros que la nota documenta y pasar "
        "`vault_drift_detect --mode vigencia` al cerrar la sesión. Quien "
        "comprueba que una nota sigue siendo cierta sin cambiarla lo deja en "
        "`revisado_en:` (contrato v41), que cuenta como acompañar al cambio. Agregar "
        "campo version_pinned al frontmatter con la versión referenciada."
    ),
    "tools_enforcing": [],
    "tools_detecting": ["vault_drift_detect"],
    "cobertura_parcial": (
        "Estuvo descubierta hasta v41.3. `vault_drift_detect --mode vigencia` "
        "mide **la mitad que la nota declara**: compara su `updatedAt` con el "
        "último commit de los ficheros que lista en `files:`, y cuenta aparte "
        "las notas sin `files:` y los `files:` que git no conoce, para que el "
        "silencio no pase por vigencia. Sigue sin medir la otra mitad de la "
        "señal —el número de versión escrito en el cuerpo— y la nota que "
        "documenta código sin declararlo: la relación no se adivina por el "
        "nombre del fichero. La vía decidible para el cuerpo era el "
        "`version_pinned:` que pide la `prevention`, cruzado con el "
        "manifiesto del repo declarado; medido el 2026-10-09 en las copias "
        "de ocho vaults consumidores, ninguna nota lo declara, y los "
        "`version:` que sí aparecen son la versión de la propia nota "
        "(`v1.01`), no la de un paquete. Desde v41.4 el campo existe en el "
        "contrato (opcional, mapa `paquete: versión`), lo emite "
        "`vault_write --version-pinned` y el mismo modo lo cruza con el "
        "manifiesto de la raíz del repo —`package.json`, `pyproject.toml`, "
        "`requirements*.txt`— en `version_pinned.ancladas`, publicando cuántas "
        "notas lo declaran y cuántas se compararon: un universo vacío sale "
        "como tal, no como verde (AP-60). Sigue sin medir el número de versión "
        "escrito en prosa por una nota que no declara el campo: qué librería "
        "nombra el texto no se adivina."
    ),
    "introduced_version": "v19",
    "revisado_en": "2026-10-09",
    # C-13 (2026-12-13): la cadencia se declara por norma cuando la
    # por defecto (90 dias) no encaja. Repartir el pico de revisiones
    # (66 normas vencian el mismo dia) es repartir la CARGA: `revisado_en`
    # es un hecho y no se toca.
    "cadencia_dias": 120,

}
