"""AP-70 — las caras que la aplican y la detectan (deuda #10).

Derivado, no escrito: cada `ruta::símbolo` es una función de una tool de
`tools_enforcing`, `tools_detecting` o `tools_del_patron` que nombra la
norma en su cuerpo. El criterio sigue con su dueño; aquí solo se apunta a
él. `vault_norms --check-framework` falla si esto deja de ser lo que sale
de derivarlo; se regenera con `vault_norms_engine.escribir_caras_derivadas`.
"""

GUARD = [
    'scripts/vault_io.py::_cargar_politica',
    'scripts/vault_io.py::_leer_politica',
    'scripts/vault_io.py::owner_por_defecto',
    'scripts/vault_io.py::motivo_proteccion_nota',
    'scripts/vault_write.py::vault_write',
    'scripts/vault_delete.py::vault_delete',
    'scripts/vault_move.py::move_note',
    'scripts/vault_move.py::move_folder',
    'vault/gobernanza/auditoria_runtime.py::auditar_runtime',
]
