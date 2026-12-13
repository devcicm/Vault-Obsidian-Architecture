"""AP-84 — nombres importados o definidos sin consumidor (C-9, 2026-12-12).

Solo datos: `vault_norms_catalog` lee este fichero con `ast.literal_eval` y no
lo importa, así que aquí no cabe ni un import ni una expresión que haya que
ejecutar. Las caras están en `porque.md`.
"""

NORMA = {
    "code": "AP-84",
    "distinguido_de": {
        "AP-01": (
            "Las dos prometen algo que no existe. AP-01 lo hace en la "
            "documentación: la afirmación inventada no tiene implementación. "
            "AP-84 lo hace en el código: el import o la definición privada "
            "existen y nadie los consume. El discriminador es el artefacto "
            "medido —texto normativo frente a símbolo ejecutable— y por eso "
            "una la mide la coherencia de docs y la otra un guard de AST."
        ),
        "AP-42": (
            "Las dos miden código sin vida real. AP-42 mide la TOOL entera: "
            "publicada en el catálogo y nunca ejecutada. AP-84 mide el "
            "NOMBRE dentro de un módulo vivo: un import que su módulo no usa "
            "o una definición privada que nadie referencia. Una tool puede "
            "estar viva y contener treinta nombres muertos dentro."
        ),
    },
    "name": "Nombres importados o definidos sin consumidor",
    "type": "antipattern",
    "category": "code-quality",
    "severity": "medium",
    "enforcement": "guard",
    "description": (
        "Un import que su módulo no usa es una arista falsa del grafo de "
        "imports: infla la medida de acoplamiento y miente al que lee. Una "
        "definición privada que nadie referencia es una promesa de API que "
        "nadie puede tomar y que nadie mantiene."
    ),
    "signal": (
        "`vault_arch --check` publica `new_dead_names`: un nombre ligado por "
        "import que el módulo no referencia, o una definición privada —con "
        "prefijo `_`— que ningún módulo del repo ni de los tests referencia."
    ),
    "prevention": (
        "No importar por si acaso: quien necesite el nombre lo importa. Los "
        "re-exports deliberados se declaran en `__all__` o viven en "
        "`__init__.py`, y quedan en la baseline fundacional con su motivo "
        "mientras el guard no lea `__all__` de todo paquete. Los nombres "
        "consumidos por string (`mock.patch`, registros por nombre) se "
        "saldan a mano con la confirmación de que alguien los toma."
    ),
    "tools_enforcing": ["vault_arch"],
    "tools_detecting": [],
    # El hueco parcial (los consumos por string no los ve el AST) vive en
    # porque.md: declarar `cobertura_descubierta` aqui y nombrar tools que la
    # aplican seria decir dos cosas contrarias (el guard de coherencia lo
    # rechaza, y con razon: el hueco es parcial, no una cobertura ausente).
    "introduced_version": "v41.29",
    "revisado_en": "2026-12-12",
}
