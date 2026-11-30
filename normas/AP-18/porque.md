# AP-18 — Cross-folder content duplication

## Por qué existe

El texto normativo —descripción, señal, prevención— está en `norma.py` y no se
repite aquí. La entrada se movió tal cual desde `NORM_CATALOG` el 2026-10-09
(deuda #10, lote AP-01..AP-20).

## Las caras

Derivadas al migrar, no escritas a mano: cada `ruta::símbolo` es una función
que nombra AP-18 en su cuerpo dentro de una tool que el catálogo declara, o un
`test_*` de `tests/` que la ejercita con el criterio de la capa 4.
`vault_norms --check-framework` falla si alguna deja de existir.

- **Detecta** (`tools_detecting`): `scripts/vault_audit.py::vault_audit`.
- **Tests** (`tests/`, criterio de la capa 4): `tests/test_capa4_audit_ejercitada.py::test_ap18_ve_el_contenido_identico_entre_carpetas`.

## Por qué solo se detecta

Dos ficheros byte-idénticos en carpetas distintas pueden ser una copia intencionada en tránsito (una migración a medias, un borrador). Rechazar la escritura no sabría cuál es el canónico. `vault_audit` lo mide por pares y penaliza, para que el dueño elija cuál conserva.

## La copia con metadatos distintos (2026-11-29)

El MD5 del fichero entero no ve una copia cuyo frontmatter cambió (`bug_id`, `status`, `updatedAt`): la de G-01 en
`18_Bugs/open/` frente a `fixed/` pasó así. `vault_audit` publica además `issues.contentCopies`, que compara el
**cuerpo** normalizado (`vault/kernel/huella.py`: sin frontmatter, instantes, UUID ni correlativos) en cualquier
carpeta. Da `cuerpo_identico` por huella SHA-256 o `casi_copia` por la razón de `difflib` sobre las palabras (≥ 0.9,
notas de ≥ 30 palabras). Es léxico, no por embeddings: el estándar no admite dependencias fuera de stdlib + PyYAML.
Se informa sin peso, y omite la cuarentena, las sesiones, los andamios y los pares que ya resolvió un `superseded_by:`.

Severidad alta o crítica sin `tools_enforcing` es una decisión, no un hueco: se anotó el 2026-11-29 (G-11, `docs/AUDITORIA-DE-GOBIERNO.md`).
