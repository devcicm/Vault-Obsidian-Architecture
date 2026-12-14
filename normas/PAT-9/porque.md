# PAT-9 — Esquema del agente generado

## Por qué existe

El texto normativo —descripción, señal, prevención— está en `norma.py` y no se
repite aquí.

Nace de la LLM Wiki de Karpathy (la capa de esquema fija carpetas, nombres y
flujos) y del vídeo de Torti Code (AGENTS.md corto que dice dónde viven las
decisiones), en la Parte A del plan de estrés del 2026-11-17. El adaptador ya se
generaba con el mapa, CN-01, el protocolo y las decisiones, y recortaba las
preferencias para caber en 120 líneas; pero si la parte derivada sola crecía,
escribía igualmente un fichero por encima del presupuesto que anunciaba.

## Dos presupuestos, un patrón

El presupuesto no es el mismo para los dos usos del esquema:

- **Adaptadores generados para un vault:** `LINEAS_MAXIMAS_ADAPTER = 120`. Los
  escribe `vault_preferences --adapters` y no escribe ninguno si uno se pasa.
- **Contrato raíz de este repo:** `AGENTS.md` y `CLAUDE.md` se leen en cada
  sesión y son manuales. `vault.meta_toolkit.estandar.contexto_agentes.LIMITES`
  declara mínimo, nominal, máximo de líneas y máximo de palabras;
  `vault_doc_counts --check` lo mide en la puerta `conteos`. El máximo es duro;
  el mínimo y el nominal se publican como aviso. Lo que no cabe se mueve a
  `docs/AGENTES/` con enlace desde el contrato.

## Las caras

- **El patrón y su guard de presupuesto**:
  `scripts/vault_preferences.py::vault_preferences_adapters`, que comprueba
  todos los adaptadores antes de escribir ninguno; el cuerpo lo compone
  `scripts/vault_preferences.py::_cuerpo_adapter`.
- **El presupuesto del contrato raíz**:
  `vault.meta_toolkit.estandar.contexto_agentes.LIMITES` y
  `scripts/vault_doc_counts.py::contexto_de_agentes`.
- **Tests**: `tests/test_parte_a_normas.py`, `tests/test_torti_documentacion.py`,
  `tests/test_contexto_agentes.py` y `tests/test_pat9_norma.py`.
