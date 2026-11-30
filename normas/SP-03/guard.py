"""SP-03 — las caras que la aplican y la detectan (deuda #10).

Derivado, no escrito: cada `ruta::símbolo` es una función de una tool de
`tools_enforcing`, `tools_detecting` o `tools_del_patron` que nombra la
norma en su cuerpo. El criterio sigue con su dueño; aquí solo se apunta a
él. `vault_norms --check-framework` falla si esto deja de ser lo que sale
de derivarlo; se regenera con `vault_norms_engine.escribir_caras_derivadas`.
"""

GUARD = [
    'scripts/vault_tags.py::vault_tags_rename',
    'scripts/vault_propagate.py::main',
    'scripts/vault_standard_upgrade.py::vault_standard_upgrade',
    'scripts/vault_delta.py::_is_vault_note',
    'scripts/vault_delta.py::vault_delta',
    'scripts/vault_delta.py::instantanea_previa',
]
