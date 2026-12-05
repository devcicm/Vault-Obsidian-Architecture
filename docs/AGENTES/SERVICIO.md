<!-- propiedad: CARLOS IVAN CM · revisión: manual · revisado: 2026-12-05 -->
# El servicio y sus tres capacidades

> Volver a [AGENTS.md](../../AGENTS.md). El registro manda:
> `scripts/vault_servicio.py` (`SERVICIO` + `CAPACIDADES`, datos en
> `vault/meta_toolkit/capacidades.py` desde v41.3 por AP-58). Lo de aquí es la
> lectura en prosa; si diverge, se corrige esta página.

El servicio es uno: **dar a un agente LLM memoria documental persistente,
auditable y gobernada sobre markdown plano**, sin base de datos, sin embeddings
y sin servicio externo. Esa restricción es una decisión de producto, no una
limitación pendiente de resolver: el vault tiene que seguir siendo legible con
un editor de texto y sobrevivir a que este toolkit desaparezca.

Lo realizan tres capacidades, y una tool nueva pertenece a exactamente una:

- **escritura → gobernanza** (el grueso del catálogo): capturar, normalizar,
  versionar, auditar. Cuántos grupos exactamente lo dice
  `python scripts/vault_servicio.py --trace`, no esta línea.
- **consulta → contexto** (grupos 26 y 34, v39): `vault_query_parse` →
  `vault_subgraph` → `vault_context_pack`, con `vault_preferences` (contexto
  estable en `17_Preferences/`) y `vault_ingest` (única con superficie de
  escritura, con preflight anti-poison no desactivable vía `cli/safety.py`).
  El **grupo 26 (Tokens)** cae en el rango 1–33 por orden de llegada, pero sus
  tres tools viven en el contexto `consulta` y existen para que el paquete
  quepa en la ventana.
- **gobernanza del estándar** (grupo 35): `vault_gate`, `vault_doc_sync`,
  `vault_arch`, `vault_changelog_check`, los tres audits con baseline y el
  resto del meta-toolkit. **No tocan las notas de nadie**: comprueban que este
  repo cumple lo que publica. Hasta v40.9 esta capacidad no tenía nombre y sus
  tools se contaban como si sirvieran a la memoria del agente — que es como un
  catálogo empieza a crecer por acumulación.
