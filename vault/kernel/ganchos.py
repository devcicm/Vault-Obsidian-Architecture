"""Registro de puntos de gancho del estándar (ADR-0010, brecha B10).

Tres momentos en que el toolkit puede detener una mutación antes de que
ocurra. Ya existían; lo que faltaba era declararlos en un solo sitio con el
guard que los cubre, para que nadie tenga que leer `vault_io.py` o
`.githooks/` para saber qué se comprueba y dónde.

El registro es declarativo y no importa nada de dominio (Capa 1).
`tests/test_adr0010_subtipo_ganchos_excepciones.py` verifica que cada guard declarado se llama
de verdad en su punto: un registro que no se contrasta con el código es una
promesa, no un registro.
"""

from __future__ import annotations

from typing import Dict, Tuple

from vault.kernel.rutas import SCRIPTS, cita_repo

#: punto → (fichero relativo al repo, función que actúa de punto, guards que llama)
PUNTOS_DE_GANCHO: Dict[str, Tuple[str, str, Tuple[str, ...]]] = {
    "pre-escritura": (
        cita_repo(SCRIPTS, "vault_io.py"),
        "atomic_write_text",
        (
            "_exigir_politica_de_inmutabilidad",  # reglas.json / inmutable.json (AP-70)
            "_exigir_decision_cerrada_valida",    # ADR cerrado con responsable (AP-64)
            "guarda_secretos",                    # secretos antes de escribir
            "exigir_sin_veneno_nuevo",            # anti-poison
            "_rechazar_raiz_insegura",
            "_rechazar_traversal",
            "_rechazar_nombre_reservado",
            "_verificar_frontmatter",
        ),
    ),
    "pre-borrado": (
        cita_repo(SCRIPTS, "vault_delete.py"),
        "vault_delete",
        ("motivo_proteccion_nota",),  # AP-73/AP-75, no_borrar, inmutable
    ),
    "pre-commit": (
        ".githooks/pre-commit",
        "",  # script de shell: el guard es el comando que ejecuta
        ("vault_fix_all",),
    ),
}
