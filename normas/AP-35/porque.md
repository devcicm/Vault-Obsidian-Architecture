# AP-35 — Silos de relacion — sistemas de grafos aislados

## Por qué existe

El texto normativo —descripción, señal, prevención— está en `norma.py` y no se
repite aquí. La entrada se movió tal cual desde `NORM_CATALOG` el 2026-10-09
(deuda #10, lote AP-21..AP-40).

## Las caras

Derivadas al migrar, no escritas a mano: cada `ruta::símbolo` es una función
que nombra AP-35 en su cuerpo dentro de una tool que el catálogo declara, o un
`test_*` de `tests/` que la ejercita con el criterio de la capa 4.
`vault_norms --check-framework` falla si alguna deja de existir.

- **Detecta** (`tools_detecting`): `scripts/vault_audit.py::vault_audit`; `scripts/vault_graph_merge.py::vault_graph_merge`, `scripts/vault_graph_merge.py::main`.
- **Tests** (`tests/`, criterio de la capa 4): `tests/test_skills_catalogo.py::test_rango_desfasado_se_reporta_con_el_fichero`, `tests/test_skills_catalogo.py::test_cuerpo_e_indice_desfasados_se_reportan_los_dos`.

## Por qué solo se detecta

Los silos son una propiedad del conjunto de grafos, no de una escritura: ninguna nota por sí sola los crea. Solo se pueden medir tras fusionarlos, que es lo que hacen `vault_graph_merge` y `vault_audit`.

Severidad alta o crítica sin `tools_enforcing` es una decisión, no un hueco: se anotó el 2026-11-29 (G-11, `docs/AUDITORIA-DE-GOBIERNO.md`).
