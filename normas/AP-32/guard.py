"""AP-32 — las caras que la aplican y la detectan (deuda #10).

Derivado, no escrito: cada `ruta::símbolo` es una función de una tool de
`tools_enforcing`, `tools_detecting` o `tools_del_patron` que nombra la
norma en su cuerpo. El criterio sigue con su dueño; aquí solo se apunta a
él. `vault_norms --check-framework` falla si esto deja de ser lo que sale
de derivarlo; se regenera con `vault_norms_engine.escribir_caras_derivadas`.
"""

GUARD = [
    'scripts/vault_graph_merge.py::_merge_entity_relations',
    'scripts/vault_graph_merge.py::vault_graph_merge',
    'scripts/vault_audit.py::_detect_graph_knowledge_antipatterns',
    'scripts/vault_audit.py::vault_audit',
]
