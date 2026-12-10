# Antipatterns -- Antipatrones

> Documento bilingüe. Catálogo de normas completo: antipatrones AP-01..AP-83 más
> las familias PAT, SP y CN. Por familia: AP 83, CN 5, PAT 12, SP 7.
> Bilingual document. Full norm catalog: antipatterns AP-01..AP-83 plus the PAT,
> SP and CN families. By family: AP 83, CN 5, PAT 12, SP 7.

---

## ES

Total de normas registradas: 107 (AP 83, CN 5, PAT 12, SP 7)

### AP-01: Documentación alucinada

- **Severidad:** high
- **Enforcement:** audit
- **Detectado por:** vault_drift_detect

Documentar herramientas, endpoints, funciones o comportamientos que no existen en el código real. El agente genera información convincente pero incorrecta.

**Prevención:** Verificar existencia real antes de documentar. vault_read + grep sobre el código fuente.

### AP-02: Proliferación de versiones del mismo documento

- **Severidad:** high
- **Enforcement:** audit
- **Detectado por:** vault_audit

Múltiples notas describiendo la misma entidad: status-v1.md, status-v2.md, status-final.md, status-final2.md. Variantes: same-folder (AP-02), cross-folder (AP-18), canonical-shadow (AP-17).

**Prevención:** Una nota por entidad. Usar .history/ para versiones anteriores (vault_write lo gestiona automáticamente).

### AP-03: Stubs sin política de expansión

- **Severidad:** medium
- **Enforcement:** audit
- **Detectado por:** vault_audit

Nota con contenido real pero incompleto (≥3 líneas reales) sin fecha de expansión. Distinción con AP-11: AP-03 tiene información útil, AP-11 no tiene ningún contenido real.

**Prevención:** Agregar meta: {status: stub, expand_by: YYYY-MM-DD} al crear stubs. Enriquecer en cada sesión.

### AP-04: Features aspiracionales documentadas como implementadas

- **Severidad:** high
- **Enforcement:** audit
- **Detectado por:** sin detector -- Ninguna tool la detecta. `vault_drift_detect` compara hashes y git; distinguir "lo describe en presente" de "ya está deployado" exige leer el cuerpo de la nota contra el estado real, que hoy no hace nadie. Probado en v41.3 al reformular AP-01: la única señal decidible --la nota declara en `files:` un fichero que no está en el repo-- ya sale como AP-01 en `codigo_inexistente`, y lo que separa las dos normas es la intención (planeada frente a inventada), que no está escrita en ningún campo. Nombrarla AP-04 también sería contar el mismo hallazgo dos veces con un criterio adivinado. La hipótesis de que la intención quedara escrita en la **historia** del `status` --una nota entregada que en git tuvo antes un estado planificado-- se midió el 2026-10-09 contra la copia de /ans, la única con git, normalizando con `normalize_status`: 12 notas entregadas, las 12 con historia, ninguna con un estado previo de la clase planificada. Señal nula: queda descubierta por eso, no por no haberla probado.

Documentar comportamientos futuros o planeados como si ya existieran. Confunde al agente sobre el estado real del sistema.

**Prevención:** Usar status: planned/in-progress/implemented. Nunca describir en presente algo que no está deployado.

### AP-05: Múltiples fuentes de verdad para el mismo dato

- **Severidad:** critical
- **Enforcement:** audit
- **Detectado por:** vault_fuente_unica

El mismo dato (IP, URL, versión, configuración) aparece en múltiples notas con valores inconsistentes. Causa decisiones del agente basadas en datos erróneos.

**Prevención:** PAT-1 (canonical source anchoring): una nota canónica por dato, las demás hacen [[wiki-link]] a ella.

### AP-06: Templates sin instancias reales

- **Severidad:** low
- **Enforcement:** audit
- **Detectado por:** vault_norms

Archivos de template (SLOs, métricas, alertas, ADRs) que existen en el vault pero nunca se han instanciado con datos reales.

**Prevención:** Si un template no tiene instancias en 30 días, moverlo a 10_Migrated/ o eliminarlo.

### AP-07: ADRs incompletos

- **Severidad:** medium
- **Enforcement:** guard+audit
- **Detectado por:** vault_norms

ADRs (Architecture Decision Records) sin secciones Contexto, Decisión y Consecuencias. Un ADR sin estas secciones no aporta valor de auditoría. Opciones evaluadas se recomienda y no se exige desde v41.3: medido contra un vault ajeno (regla 7), ocho de diez ADR reales registran el porqué sin esa sección. El criterio tiene dueño en `vault.kernel.contenido` (`es_adr`, `secciones_adr_faltantes`) y lo leen el scan y la auditoría. Desde v41.27 es también guard: el dueño de la escritura (`vault_io.atomic_write_text`) rechaza la escritura que deja un ADR en estado cerrado o terminal sin sus secciones, con la plantilla en la pista. Un borrador y una nota que no es ADR no se tocan, y una nota que ya existía no se toca hasta que se reescribe su cuerpo o se cierra: cambiar solo su frontmatter (`superseded_by`) sigue abierto.

**Prevención:** Escribir el ADR desde `vault.kernel.contenido.plantilla_adr()` (Contexto, Opciones, Decisión, Consecuencias), la misma que propone la guía de vault_audit, con el frontmatter de `meta_adr()` (`type: adr`, `status: draft`).

### AP-08: Documentación anclada a versiones obsoletas

- **Severidad:** medium
- **Enforcement:** audit
- **Detectado por:** vault_drift_detect

Notas que mencionan versiones específicas de librerías, APIs o protocolos que ya fueron actualizadas, sin indicar que el contenido puede estar desactualizado.

**Prevención:** Declarar en `files:` los ficheros que la nota documenta y pasar `vault_drift_detect --mode vigencia` al cerrar la sesión. Quien comprueba que una nota sigue siendo cierta sin cambiarla lo deja en `revisado_en:` (contrato v41), que cuenta como acompañar al cambio. Agregar campo version_pinned al frontmatter con la versión referenciada.

### AP-09: Runbooks fuera de estructura

- **Severidad:** medium
- **Enforcement:** audit
- **Detectado por:** vault_norms

Procedimientos operativos guardados en carpetas genéricas (07_Knowledge/, 01_Projects/) en lugar de 08_Runbooks/. Dificulta la localización en incidentes.

**Prevención:** Todo runbook va en 08_Runbooks/{proyecto}/. vault_migrate_docs para moverlos.

### AP-10: Migración sin plan de rollback

- **Severidad:** high
- **Enforcement:** audit
- **Detectado por:** vault_norms

Ejecutar vault_migrate_docs sin tener vault_migrate_rollback disponible o sin snapshot previo. Si la migración introduce errores, no hay manera de revertir.

**Prevención:** PAT-4 (phased audit): siempre snapshot → migrate → verify → rollback si falla.

### AP-11: Skeleton files -- frontmatter válido, contenido vacío

- **Severidad:** critical
- **Enforcement:** guard
- **Detectado por:** vault_norms, vault_audit

Nota creada con frontmatter correcto pero cuerpo vacío o solo con TODO/placeholders. El agente indexa la nota pero no recibe información útil de ella. Su caso extremo es el fichero `.md` de 0 bytes: no tiene ni frontmatter ni cuerpo, es un residuo y no una nota; se elimina o se escribe, no se cuarentena. Distinción con AP-03: AP-11 = 0 líneas reales; AP-03 = ≥3 líneas reales pero incompleto.

**Prevención:** vault_write exige ≥3 líneas y ≥10 palabras de contenido real (00_System exempt). No crear notas que no estén listas; no dejar ficheros de 0 bytes en el vault.

El criterio de "contenido real" tiene un dueño: `vault.kernel.contenido` (`lineas_reales` y `palabras_reales`), el mismo que mide la profundidad de AP-79. Los umbrales son distintos y a propósito: esta puerta bloquea la nota que no dice nada; AP-79 informa del nivel de la nota que ya existe. Lo que no puede ser es que las dos medidas diverjan sobre qué es contenido (AP-57). El guard solo mide el cuerpo que se escribe: actualizar el frontmatter de una nota existente no vuelve a exigir su cuerpo.

### AP-12: Frontmatter inconsistente entre notas del mismo tipo

- **Severidad:** high
- **Enforcement:** audit
- **Detectado por:** vault_validate

Notas del mismo tipo con campos faltantes, tipos mezclados (timestamp con/sin comillas, migratedFrom relativo vs absoluto). Rompe vault_list, búsquedas y deduplicación.

**Prevención:** vault_write como único punto de creación; nunca editar frontmatter manualmente.

### AP-13: Timestamps inválidos o incompletos en frontmatter

- **Severidad:** high
- **Enforcement:** audit
- **Detectado por:** vault_norms

Timestamps solo con fecha (2026-05-07), con '...' literal, sin zona horaria o en formato no ISO 8601. vault_diff y vault_timeline no pueden ordenar versiones.

**Prevención:** vault_write genera timestamps con datetime.now(timezone.utc).isoformat() automáticamente.

### AP-14: Wiki-links rotos o vacíos

- **Severidad:** critical
- **Enforcement:** guard+audit
- **Detectado por:** vault_audit, vault_graph

El wiki-link tiene un destino escrito que no resuelve a ninguna nota: ni por nombre de fichero, ni por sufijo de ruta, ni por aliases:. La nota destino se renombró o se borró, o nunca existió. El agente sigue links que no llevan a nada. No son AP-14 el [[]] vacío (AP-22), los corchetes desbalanceados (AP-24) ni el [[carpeta/nota]] que resuelve (si la carpeta sobra, o el nombre resuelve a varias notas, es AP-21).

**Prevención:** Al escribir, SP-02: buscar el destino antes de linkar. Al mover o renombrar, vault_move reescribe los enlaces entrantes [[nota]] y [[carpeta/nota]]. Lo que quede roto lo reportan vault_graph y vault_audit.

### AP-15: Archivos externos depositados en la raíz del vault

- **Severidad:** high
- **Enforcement:** guard+audit
- **Detectado por:** vault_norms

Archivos .md colocados directamente en vault-{nombre}/ en lugar de en secciones numeradas. vault_graph parsea sus [[wiki-links]] como broken links reales del proyecto.

**Prevención:** vault_write y vault_move no aceptan la raíz como destino (vault_registry.motivo_de_destino_invalido) y vault_section_index rechaza un --folder en la raíz; vault_norms --audit lista los ficheros sueltos. Las secciones válidas las dice el registro (vault_section --list), no esta línea. El toolkit y el estándar viven fuera del vault, como hermanos de su carpeta.

### AP-16: Sin identificador de agente en frontmatter

- **Severidad:** medium
- **Enforcement:** audit
- **Detectado por:** vault_audit

Nota sin campo agent: en el frontmatter. Sin este campo es imposible auditar qué agente creó o modificó la nota (PAT-5: frontmatter as provenance chain).

**Prevención:** vault_write escribe agent: desde --agent o, si falta, desde VAULT_AGENT; sin ninguno de los dos bloquea con missing_agent antes de escribir (las notas de 00_System/ quedan exentas). Valores estándar: claude, system, human.

### AP-17: Canonical-shadow duplication

- **Severidad:** medium
- **Enforcement:** audit
- **Detectado por:** vault_audit

Par de notas con SequenceMatcher ratio ≥ 0.85 en títulos. Típicamente una nota thin creada cuando ya existía la canónica rica. Penalización vault_audit: −2 por par. Desde v41.3 también la identidad declarada: un `aliases:` que es el nombre de fichero o el alias de otra nota, o el mismo conjunto de `files:`.

**Prevención:** PAT-3: buscar con vault_search() antes de crear. Si existe una nota similar, enriquecer en lugar de crear. Si ya existen las dos, vault_supersede anota superseded_by en la que no manda, sin borrarla.

### AP-18: Cross-folder content duplication

- **Severidad:** high
- **Enforcement:** audit
- **Detectado por:** vault_audit

Mismo contenido byte-idéntico (MD5) en carpetas distintas. Penalización vault_audit: −3 por par.

**Prevención:** PAT-1: una nota canónica, las demás hacen [[wiki-link]]. Usar vault_change_log --action deleted antes de borrar.

### AP-19: Shadow indexing

- **Severidad:** medium
- **Enforcement:** audit
- **Detectado por:** vault_norms

Índices de sección creados manualmente, duplicando lo que vault_section_index genera automáticamente. Los índices manuales rotan en AP-02 con el tiempo.

**Prevención:** vault_section_index es la única herramienta para índices. No editar index.md manualmente.

### AP-20: Deceptive skeleton (empty-list)

- **Severidad:** critical
- **Enforcement:** guard
- **Detectado por:** sin detector declarado

Nota que pasa el content gate de 3 líneas porque tiene bullets, pero >50% de los bullets están vacíos (- , - [ ], - []). Variante de AP-11 que evade el guard básico.

**Prevención:** vault_write rechaza si empty_bullets/total_bullets > 0.5. Completar los bullets antes de guardar.

### AP-21: Path-anchored wiki-links

- **Severidad:** critical
- **Enforcement:** guard+audit
- **Detectado por:** vault_audit

[[carpeta/nota]] cuando la carpeta no fija la identidad: la ruta no resuelve, o sobra porque el nombre ya es único. Con dos notas del mismo nombre la ruta más corta que desambigua es legítima.

**Prevención:** [[stem]] si el nombre es único; si se repite, la ruta más corta que resuelve a una sola nota (vault_lib.destino_mas_corto).

### AP-22: Wiki-link vacío -- [[]] sin destino

- **Severidad:** medium
- **Enforcement:** guard+audit
- **Detectado por:** vault_audit, vault_fix_brackets

Wiki-link vacío: `[[]]` o `[[ ]]` sin destino, fuera de bloques de código. No hay información que perder, así que la reparación es eliminarlo. vault_write bloquea (hard stop). El aviso ghost_links[] por un destino que no existe no es de esta norma sino de SP-02.

**Prevención:** Nunca escribir [[]] vacíos: lo que aún no tiene nota destino se escribe en texto plano (SP-02). vault_fix_brackets --only empty elimina los que ya están.

### AP-23: Note complexity ceiling -- nota demasiado larga

- **Severidad:** medium
- **Enforcement:** audit
- **Detectado por:** vault_write, vault_norms

Una nota con más de 500 líneas de contenido real se vuelve difícil de mantener y consume excesivo contexto del LLM. Debe dividirse en sub-notas canónicas interconectadas con [[wiki-links]] desde la nota original.

**Prevención:** Al superar 500 líneas, crear sub-notas en la misma carpeta y reemplazar la sección con [[sub-nota|título]]. La nota original actúa como índice/resumen.

### AP-24: Bracket imbalance -- corchetes sin pareja, anidados o invertidos

- **Severidad:** high
- **Enforcement:** guard+audit
- **Detectado por:** vault_audit, vault_fix_brackets

Wiki-links malformados por desbalance de corchetes. Tres variantes: (1) apertura sin cierre ([[nota sin ]]), (2) cierre sin apertura (]] sin [[), (3) anidamiento incorrecto ([[[[nota]]]] o [[nota]]]]). En Obsidian el link se renderiza como texto literal, no como enlace navegable. Rompe la trazabilidad y produce falsos negativos en vault_audit (brokenLinks).

**Prevención:** Usar siempre el formato [[stem]] o [[stem|alias]]. Validar balance con vault_fix_brackets --apply antes de commit. El content_gate de vault_write rechaza contenido con bracket imbalance.

### AP-25: Mermaid diagram syntax errors -- nodos/tipos no definidos

- **Severidad:** medium
- **Enforcement:** audit
- **Detectado por:** vault_audit, vault_mermaid_check

Diagramas Mermaid con sintaxis inválida: tipos de diagrama no reconocidos (unknown_type), nodos referenciados pero no definidos (undefined_node), flechas huérfanas, o sintaxis de etiquetas incorrecta. El diagrama no se renderiza en Obsidian y pierde su valor documental.

**Prevención:** Validar con vault_mermaid_check antes de commit. Usar tipos conocidos (graph TD, flowchart LR, sequenceDiagram, classDiagram, etc.). Asegurar que cada nodo referenciado en una flecha exista como definición previa.

### AP-26: Missing tags -- nota de contenido sin tags

- **Severidad:** medium
- **Enforcement:** guard+audit
- **Detectado por:** vault_audit

Nota de contenido sin campo `tags` o con la lista vacía. Sin tags la nota es invisible para la búsqueda por facetas y no participa en los edges shared_tag del grafo: queda alcanzable solo por wiki-link directo.

**Prevención:** vault_write rechaza la nota de contenido sin tags (missing_tags; las de índice y las de 00_System están exentas): se pasan con vault_write --tags. vault_ingest y vault_preferences los derivan del origen y la categoría, y vault_frontmatter_completar los completa en notas que ya existen.

### AP-27: Missing type field -- nota sin tipo declarado

- **Severidad:** medium
- **Enforcement:** guard+audit
- **Detectado por:** vault_audit, vault_validate

Nota sin campo `type`. El tipo es lo que ancla la nota a su sección canónica (CN-02): sin él no se puede verificar la coincidencia type ↔ carpeta que sostiene la dimensión de exactitud (F4).

**Prevención:** vault_write deriva el type de la sección (vault_registry.section_default_type; en una sección propia, el primero de sus tipos declarados) o lo toma de vault_write --meta '{"type": ...}', y rechaza la nota que no tiene de dónde sacarlo. vault_move --type lo cambia al reclasificar, y vault_frontmatter_completar lo completa en notas que ya existen.

### AP-28: Missing frontmatter -- nota sin bloque YAML

- **Severidad:** high
- **Enforcement:** audit
- **Detectado por:** vault_audit, vault_validate

Nota sin bloque de frontmatter. Es el caso degenerado de AP-26/27/29/30 a la vez: sin frontmatter no hay id, ni agent, ni status, ni CIA, así que la nota queda fuera de toda métrica de calidad y de la cadena de trazabilidad (PAT-5).

**Prevención:** No editar .md a mano (SP-04). Escribir siempre por tool: atomic_write_text garantiza el bloque.

### AP-29: Missing status field -- nota sin estado de ciclo de vida

- **Severidad:** medium
- **Enforcement:** audit
- **Detectado por:** vault_audit

Nota sin campo `status`. Sin estado no se puede distinguir lo vigente de lo obsoleto, y la nota escapa al vocabulario controlado de CN-03: es la vía por la que contenido derogado sigue leyéndose como vigente.

**Prevención:** Declarar --status dentro de STATUS_VOCAB (12 valores).

### AP-30: Missing CIA classification -- nota sin clasificación de la tríada

- **Severidad:** high
- **Enforcement:** audit
- **Detectado por:** vault_audit

Nota sin `cia_integrity` / `cia_availability` / `cia_sensitivity`. Sin clasificación CIA la nota no puede endurecer su umbral de actualidad (30d → 15d en critical|high) ni ponderar su peso en el health score: el pilar del estándar queda sin aplicar sobre ella.

**Prevención:** Declarar los tres ejes en la escritura. vault_ingest asigna cia_integrity: low a lo ingerido por no estar verificado.

### AP-31: Grafo sin tipos semanticos -- edges sin predicate explícito

- **Severidad:** high
- **Enforcement:** audit
- **Detectado por:** vault_audit, vault_graph_merge

Todas las aristas del grafo usan el mismo tipo 'wiki-link' sin distinguir semántica: depends_on, implements, extends, calls, documents, etc. Sin predicates tipados, el analisis de impacto y las busquedas semanticas no pueden filtrar por tipo de relacion. La solucion es mergear las relaciones de entidad (vault_relation_add) y codigo (vault_code_relation) en el grafo para enriquecerlo con predicates.

**Prevención:** Ejecutar vault_graph --typed o vault_graph_merge periodicamente para enriquecer el grafo con predicates. Toda relacion registrada via vault_relation_add o vault_code_relation debe reflejarse en graph-enriched.json.

El onboarding ya contributes las relaciones que el repo declara: registra en `11_Code/.code-index.json` los modulos que documenta y los imports que existen entre ellos, y declara en el registro de entidades que el proyecto es dueno de sus modulos (P3). Con eso, un vault onboardeado nace con aristas semanticas de verdad y no con un esqueleto de modulos sin relacion entre si.

El umbral del ratio (10 % de aristas tipadas) lo cumple un vault cuyo grafo tiene relacion semantica declarada; uno construido solo con wikilinks no puede alcanzarlo declarando una por una, y esa deuda se documenta con su norma en vez de forzarse.

### AP-32: Relaciones tipadas sin predicate valido en la ontologia

- **Severidad:** medium
- **Enforcement:** audit
- **Detectado por:** vault_graph_merge, vault_audit

Una relacion registrada en entity relations o code relations usa un relationType/type que no existe en vault-ontology.json. Esto produce edges que no pueden interpretarse semanticamente en el grafo enriquecido. Ej: relationType='inherits' cuando el predicate canonico es 'extends'.

**Prevención:** Usar solo predicates del vocabulario canonico en vault-ontology.json. Para entity relations: has_one, has_many, belongs_to, many_to_many, implements, extends, depends_on, uses, calls, owns, aggregates. Para code relations: imports, extends, implements, calls, uses, re-exports, depends_on.

### AP-33: Predicado no canonico -- sinonimo no normalizado

- **Severidad:** low
- **Enforcement:** audit
- **Detectado por:** vault_graph_merge, vault_audit

Las relaciones de entidad usan `relationType` y las de codigo usan `type` para el mismo concepto semantico. Ademas, predicates que semanticamente son equivalentes deben unificarse: `imports` en codigo ≈ `depends_on` a nivel build-time. La ontologia define el mapeo de sinonimos.

**Prevención:** Al registrar relaciones, usar predicates del vocabulario canonico. La ontologia maneja el mapeo relationType→predicate y type→predicate automaticamente. No requiere accion manual.

### AP-34: Relacion tipada huerfana -- endpoint inexistente en el vault

- **Severidad:** high
- **Enforcement:** audit
- **Detectado por:** vault_audit, vault_graph_merge

Una relacion tipada (entity o code) referencia un endpoint que no existe como nota en el vault. Ej: relacion `User -- has_many --> Order` donde no existen `User.md` ni `Order.md`. El grafo enriquecido tendra edges hacia nodos fantasma que nunca resolveran.

**Prevención:** SP-02: verificar que los endpoints existan antes de registrar la relacion. Ejecutar vault_search o vault_list para confirmar que las notas referenciadas en fromEntity/toEntity existen en el vault.

### AP-35: Silos de relacion -- sistemas de grafos aislados

- **Severidad:** high
- **Enforcement:** audit
- **Detectado por:** vault_audit, vault_graph_merge

El vault mantiene tres sistemas de relaciones en silos aislados: (a) wiki-links en graph.json, (b) entity relations en 06_Diagrams/entity/*-relations.json, (c) code relations en 11_Code/.code-index.json. Ninguno de estos sistemas se integra con los otros, produciendo un grafo de conocimiento fragmentado. vault_impact y BFS solo ven wiki-links, ignorando relaciones semanticas ricas registradas en los otros sistemas.

**Prevención:** Ejecutar vault_graph_merge periodicamente (recomendado: cada sesion o cada vez que se registren nuevas relaciones). vault_graph --typed genera graph-enriched.json que unifica los tres sistemas.

### AP-36: Contención e idempotencia -- side-effects fuera del vault o no rastreables

- **Severidad:** critical
- **Enforcement:** guard+audit
- **Detectado por:** vault_norms

Toda operación de tooling debe: (1) escribir ÚNICAMENTE dentro del vault root (backups, traces, locks, stubs, logs incluidos); (2) ser idempotente -- ejecutarla dos veces no duplica artefactos ni carpetas; (3) dejar sus artefactos indexados o en ubicaciones registradas (vault_registry) para rastreabilidad. Casos históricos: vault-backups escrito en el abuelo del repo, 00_System/99_Index generados fuera del vault por detección de root defectuosa, .bak junto a nodos de contenido.

**Prevención:** Rutas de salida derivadas SIEMPRE de VAULT_ROOT (nunca de __file__ ni cwd). Artefactos de mantenimiento van a 02_Observability/maintenance/ o 00_System/. vault_norms --audit detecta artefactos sueltos y secciones sin índice.

### AP-37: No-op silencioso -- ok: true sin indicador de trabajo

- **Severidad:** high
- **Enforcement:** audit
- **Detectado por:** vault_noop_audit

Una tool con side effects declarados devuelve ok: true sin exponer ningún campo que distinga 'hice N cosas' de 'no hice nada'. `ok: true` a secas es una afirmación no falsable: ni un test ni un agente pueden detectar que la operación fue vacía. Toda tool que modifica estado debe declarar un indicador de trabajo en declared_returns (changed, applied, count, migrations_applied, fixes_applied, skipped, no_op…) y devolverlo siempre, también cuando vale 0.

**Prevención:** Declarar el indicador en tool-spec.json y devolverlo desde la tool. vault_noop_audit --check compara el catálogo contra una baseline congelada: la deuda histórica no bloquea, pero NO puede crecer.

### AP-38: Vocabulario validado después de escribir, no antes

- **Severidad:** high
- **Enforcement:** guard+audit
- **Detectado por:** vault_norms

Un campo con vocabulario cerrado se acepta tal cual en la escritura y se comprueba en un audit posterior. El audit no lo ejecuta nadie -- en 1.356 ejecuciones registradas del parque real, `vault_norms` no aparece ni una vez -- así que el vocabulario no gobierna: solo documenta una intención. Agravante: que varias tools publiquen vocabularios distintos para el mismo campo (AP-05 aplicado al dato). Un campo canónico se normaliza en el punto de escritura y rechaza lo que no pueda derivar; los ejes de dominio legítimos (resultado de un test, fase de un incidente) van a su propio campo, no compiten por `status`.

**Prevención:** STATUS_SYNONYMS + normalize_status() normalizan en vault_write antes de emitir. Las tools con eje propio llaman a status_frontmatter_lines(), que emite `status` canónico y el campo de dominio desde DOMAIN_STATUS_VOCABS. Lo que arrastraba información y no era estado se conserva en status_note: no-derogación aplicada al dato.

### AP-39: Vocabulario abierto sin memoria

- **Severidad:** medium
- **Enforcement:** guard+audit
- **Detectado por:** vault_tags, vault_norms

Un campo con vocabulario abierto (tags) admite términos nuevos sin dejar constancia de quién los introdujo ni cuándo. Sin registro no hay continuidad: cada sesión reinventa las palabras de la anterior, y el vocabulario crece sin converger -- 1.180 términos para 6.358 usos, el 45% usado una sola vez. A diferencia de AP-38, la respuesta correcta NO es rechazar: un vocabulario abierto que rechaza empuja a omitir el campo, y entonces lo que se incumple es AP-26. Lo que hay que cerrar es el olvido, no la entrada.

**Prevención:** vault_write llama a vault_tags.apply_vocabulary() antes de emitir: colapsa contra el registro canónico lo que es demostrablemente la misma palabra (normalize_tag + singular_tag) y admite el término nuevo tal cual. Una vez la nota está en disco, record_new_tags() lo anota en la bitácora append-only 19_Audits/vocabulary/tag-ledger.json con agente, fecha y nota de origen. Inventar sigue siendo posible; deja de ser silencioso.

### AP-40: Contrato publicado que la CLI rechaza

- **Severidad:** high
- **Enforcement:** guard+audit
- **Detectado por:** vault_mcp_catalog, vault_norms

Una tool publica en su catálogo parámetros que su propio argparse no acepta. La tool aparece en tools/list, se puede invocar, y falla siempre con 'unrecognized arguments'. Medido en v39: 45 de 82 tools conciliables publicaban al menos un param inexistente -- más de la mitad de la superficie MCP era inalcanzable sin que nada lo señalara, porque el guard de sincronía comparaba el JSON contra el Python: dos copias de la misma equivocación coinciden perfectamente.

**Prevención:** El contrato de argumentos lo declara argparse, no el catálogo: vault_mcp_catalog.argparse_params() lee los add_argument del script y reconciled_params() publica solo lo que la CLI acepta, conservando la descripción escrita a mano cuando el nombre coincide. vault_mcp_catalog --check-params audita el JSON ya generado (que es lo que el servidor consume) contra el argparse real. Desde v41.9 también el registro: vault_mcp_catalog.params_huerfanos() lista los params escritos en TOOLS_CATALOG que no son flags --reconciled_params los descartaba en silencio y el registro afirmaba un contrato inexistente, 81 en 41 tools-- y --check falla con cualquiera. Los flags los lee un único extractor, vault.meta_toolkit.flags_cli, el mismo para el catálogo, tool-spec.json y su validador.

### AP-41: Máquina de estados declarada sin verificar

- **Severidad:** high
- **Enforcement:** guard+audit
- **Detectado por:** vault_norms

El estándar declara STATUS_TRANSITIONS --las transiciones válidas del ciclo de vida de una nota-- y no las recorre nadie: su único consumidor era su propio test de coherencia. Un estado que no controla su transición es una etiqueta, no un ciclo de vida: una nota 'archived' podía volver a 'draft', o saltar de 'planned' a 'verified' sin pasar por revisión, y ningún guard lo veía. Es la misma forma del fallo histórico del estándar --declarar sin ejecutar-- con la agravante de que existía un test en verde que verificaba que el grafo estaba bien dibujado, no que alguien lo recorriera.

**Prevención:** vault_write lee el `status` de la nota en disco antes de sobrescribirla y rechaza la transición que no está en STATUS_TRANSITIONS, citando los destinos válidos. Una actualización que no menciona `status` conserva el estado previo en vez de caer al default 'draft'. Las transiciones ya ocurridas se reportan desde .history/ con vault_norms --audit: se anotan, no se reescriben, porque el estado actual es un hecho. Los `*_save` con estado de dominio (incidente, NCR, bug, riesgo, release, privacidad) juzgan su salto contra DOMAIN_STATUS_TRANSITIONS con la nota previa en disco: el salto ilegal sale como `illegal_status_transition` sin escribir y reabrir lo cerrado exige `--reopen_reason` (PR-G2, G-02).

### AP-42: Tool publicada sin haberse ejecutado nunca

- **Severidad:** high
- **Enforcement:** guard+audit
- **Detectado por:** vault_smoke, vault_norms

Una tool se publica en el catálogo MCP porque responde a `--help` y porque su entrada existe. `--help` demuestra que el argparse se construye: no que el módulo importe sus dependencias, ni que el ejemplo documentado sea aceptado por la CLI, ni que la salida sea el JSON que el contrato promete. La primera medición dio 41 de 87 tools cuyo ejemplo documentado no llegaba a emitir un JSON con `ok` --36 de ellas porque el ejemplo del catálogo usaba flags que la CLI rechazaba, exactamente el defecto de AP-40 trasladado a la superficie de documentación.

**Prevención:** vault_smoke ejecuta el ejemplo documentado de cada tool contra una copia desechable del vault de pruebas y exige tres cosas: que termine, que su salida sea JSON y que ese JSON tenga `ok`. Un `ok: false` bien formado aprueba: lo que se persigue es el fallo mudo. La baseline solo puede encoger y quedó en 0, así que es un guard duro desde el primer día. Las tools sin invocación posible (un servicio HTTP que no retorna) se declaran en SIN_SMOKE con su motivo, nunca se omiten en silencio.

### AP-43: Norma sin refuerzo en el punto de uso

- **Severidad:** high
- **Enforcement:** guard+audit
- **Detectado por:** vault_voice, vault_norms

El catálogo de normas está completo, versionado y con guards, pero el agente que documenta el vault no lo tiene delante mientras trabaja: se entera de que una norma existe cuando la incumple --y solo si esa norma es una de las 14 que previenen, no una de las 33 que se limitan a detectar en un audit que puede no correrse nunca. El refuerzo llega tarde, fuera de contexto o no llega. Una norma que el agente no ve en el momento de escribir no gobierna la escritura: gobierna el post-mortem.

**Prevención:** vault_errors.wrap_main --el único punto por el que ya pasa la salida de todas las tools-- añade a cada resultado un bloque `vault_says` derivado de NORM_CATALOG y del estado real de esa llamada: qué norma acaba de actuar, cuántas notas cambiaron, qué mirar a continuación. El refuerzo rota entre las normas que gobiernan esa tool para no degradarse en ruido fijo. vault_voice --coverage nombra las normas que ninguna tool pronuncia.

### AP-44: Verificación autoconsistente -- la tool se certifica a sí misma

- **Severidad:** critical
- **Enforcement:** guard+audit
- **Detectado por:** vault_norms, vault_audit

Una tool escribe o mide con un criterio propio y verifica el resultado con ESE MISMO criterio, en vez de con el que usa el consumidor real --Obsidian al resolver un enlace, el parser de Mermaid al dibujar, YAML al leer un frontmatter, el audit del propio estándar al juzgar la nota que otra tool acaba de escribir. La tool queda internamente coherente y por eso mismo ciega a su propio fallo: no puede detectar el error porque lo comete en los dos lados de la comparación. Es más caro que un bug normal, porque el guard sale en verde y dirige el trabajo hacia donde no hay problema: reescribir enlaces que funcionan, 'corregir' diagramas válidos, retaguear notas ya etiquetadas.

**Prevención:** Verificar con el criterio del consumidor, no con el propio: resolver wikilinks por nombre de fichero y `aliases:` --nunca por `title:`, que Obsidian no mira--, leer frontmatter con `yaml.safe_load` y no con un regex por líneas, y validar Mermaid contra su gramática real. Toda tool que escribe reevalúa el resultado releyendo del disco. Un frontmatter ilegible devuelve error explícito, nunca `{}` silencioso, que es lo que hace que un write path anteponga un segundo bloque y corrompa la nota. Y toda medida se contrasta contra un vault preexistente ajeno al estándar: `vault-sandbox/` lo genera el propio estándar y comparte sus supuestos, así que no puede exhibir este fallo.

### AP-45: Cobertura sin evidencia -- la nota existe para llenar la sección

- **Severidad:** high
- **Enforcement:** guard+audit
- **Detectado por:** vault_norms, vault_audit

Una nota se crea porque una sección estaba vacía, no porque hubiera algo que afirmar. Su cuerpo son encabezados y marcadores de pendiente --`_Pendiente_`, `TODO`, `— No detectados`-- y no enlaza con nada. Sube la cobertura y baja la fiabilidad: el conteo de notas dice que la sección está cubierta, el health score la cuenta como nota real, y el siguiente lector la abre esperando contenido. Es más caro que la ausencia, porque la ausencia sí se ve: un hueco invita a llenarlo, un relleno declara que ya está hecho. El generador que la escribió creía estar documentando.

**Prevención:** No escribir la nota sin evidencia detrás. Un generador que no encuentra contenido real para una sección lo declara en `warnings` y en `next_steps` --que es información útil-- en vez de emitir un stub, que es desinformación. El andamiaje declarado sí es legítimo: los primers de vault_init llevan `status: template` y quedan exentos, porque anuncian lo que son. Secciones dirigidas por eventos (18_Bugs, 19_Audits, 20_Quarantine) se quedan vacías hasta que ocurre el evento.

### AP-46: Frontmatter a mano -- cada tool es su propio escritor

- **Severidad:** high
- **Enforcement:** guard+audit
- **Detectado por:** vault_norms

Veintiséis tools montan el frontmatter concatenando líneas y tres importan el write path canónico. Cada concatenación es un segundo autor del formato sin guard detrás: el bloque se cierra o no, `type:` está o no, la fecha lleva el formato de quien la escribió. El fallo no se ve al escribir --la tool devuelve `ok: true` porque el fichero se creó-- sino al auditar, y para entonces la nota ya es el dato. Es el mismo patrón que produjo 22 implementaciones de `slugify` y tres verdades para la lista de secciones: una fuente única declarada en la documentación y N implementaciones en el código. `vault_migrate_docs` cortaba el documento por la línea 7 y llevaba versiones publicándose así, con el bloque de frontmatter sin cerrar.

**Prevención:** El write path valida lo que escribe releyendo el resultado, no confiando en cómo se construyó: `atomic_write_text` rechaza un bloque de frontmatter que abre y no cierra o que no parsea, y registra el que parsea pero sale sin `type:`. Así el guard alcanza a las 26 tools sin reescribir ninguna, y la adopción de `vault_write` puede ser gradual. Verificar con el criterio del consumidor --`yaml.safe_load`, no un regex por líneas-- es AP-44 aplicado al generador.

### AP-47: Artefacto derivado desfasado -- el índice dejó de reflejar el disco

- **Severidad:** high
- **Enforcement:** guard+audit
- **Detectado por:** vault_norms, vault_reindex

El vault es la fuente de verdad y `search-index.json` y `graph.json` son proyecciones suyas. Una escritura que no pasa por `vault_write` --un agente remoto, una tool que escribe la nota y no toca el índice, una copia a mano-- deja la proyección atrás, y a partir de ahí el agente busca sobre un mapa viejo: la nota existe y `vault_search` no la encuentra, así que la vuelve a escribir. La duplicación no es un descuido del agente, es la consecuencia lógica de un índice que miente.

El estándar no lleva base de datos por decisión normativa, y con consistencia eventual el desfase es esperable. Lo que no es aceptable es que **nadie lo mida**: `vault_reindex --check` comprobaba `len(notes) > 0`, de modo que un índice con una entrada sobre un vault de 300 notas pasaba la puerta.

**Prevención:** `vault_reindex --check` contrasta disco contra índice con el mismo criterio con el que reconstruye --una sola función, `_notas_en_disco()`, para que la comprobación y el arreglo no puedan medir cosas distintas (AP-44)-- y reporta las dos direcciones: notas invisibles para la búsqueda y entradas que apuntan a ficheros que ya no están. El remedio es `vault_reindex`, y por eso la norma se audita en vez de bloquear: el desfase es un estado a reconciliar, no una escritura a rechazar.

### AP-48: Implementación paralela por camino de acceso

- **Severidad:** critical
- **Enforcement:** guard+audit
- **Detectado por:** vault_mcp_catalog, vault_gate

La misma tool publicada tiene dos implementaciones y cuál se ejecuta depende de por dónde entres. No es una fachada sobre un núcleo común: son dos cuerpos de código que nadie contrasta, con un solo nombre y un solo contrato publicado -- así que el contrato describe como mucho a uno de los dos.

Es AP-05 (múltiples fuentes de verdad) desplazado del dato al camino de ejecución, y se le parece poco en lo importante: dos definiciones de un vocabulario acaban divergiendo y alguien lo nota al leerlas, mientras que dos implementaciones divergen **en silencio** porque cada una tiene su propio público. La suite prueba una; el agente ejecuta la otra; las dos están verdes.

Medido en v39.5 sobre el servidor MCP: nueve tools con backend nativo en Node, siete de ellas con script Python del mismo nombre. Ninguna de las siete compartía un solo campo de envelope con el contrato de `00_System/tool-spec.json` -- `vault_fundamentals` devolvía `compliance_pct`/`passed` donde el contrato dice `path`/`total`. Y la divergencia peor no era de forma sino de efecto: la implementación nativa de `vault_graph` no escribía el grafo, así que un agente la llamaba, recibía `ok: true` y el índice se quedaba desfasado -- AP-37 y AP-47 servidos por el único camino que un agente real usa. `vault_smoke` recorría las 91 tools del catálogo ejecutando el `.py`: probaba exactamente la implementación que el agente no toca.

**Prevención:** Backend nativo solo para lo que **no tiene** implementación en Python; todo lo demás cae al runner, que es donde vive el contrato publicado. La implementación desplazada no se borra (no-derogación): se anota `superseded_by:` y se deja fuera del despacho. La regla se comprueba por comportamiento y no por lectura del código -- se llama la tool por MCP y se contrasta el envelope contra el contrato, que es el criterio del consumidor y no el propio (AP-44).

### AP-49: Vínculo resuelto en tiempo de import

- **Severidad:** high
- **Enforcement:** guard+audit
- **Detectado por:** vault_arch

Un módulo deriva su ruta, su configuración o su dependencia en el momento de **importarse**, no en el de usarse. `SYSTEM_DIR = VAULT_ROOT / '00_System'` a nivel de módulo se evalúa una sola vez, cuando el intérprete carga el fichero, y a partir de ahí es una constante.

Lo grave no es la constante: es que deja **inerte una costura que existe**. `vault_io.set_vault_root()` está publicado y 12 tests lo usan, pero no puede reapuntar a un módulo que ya calculó su ruta al cargar. La inyección parece disponible y no lo está, que es peor que no tenerla -- quien la usa cree haber redirigido la escritura.

Medido en v40.0 por el propio guard: **0 vínculos congelados en 0 módulos**. Eran 82 en 62 módulos antes de empezar a migrar contextos al dominio, y cayeron uno a uno: Durabilidad los dejó en 77, Índices en 69, Grafo en 51, Consulta en 45, Gobernanza en 38, Ciclo de vida en 34, Meta-toolkit en 31 y Autoría --donde estaban los 31 últimos, el 100% de la deuda que quedaba-- en 0. Llegar a cero destapó la otra mitad de la norma: veinte módulos seguían haciendo `from vault_io import VAULT_ROOT` y usándolo **dentro de funciones**. No son asignaciones de nivel de módulo, así que el guard los daba por limpios, y seguían dependiendo del paliativo de reanclaje que el refactor existe para no necesitar. Se mide aparte (`raw_vault_root_imports`), también en cero, y el caso legítimo se pide con alias. La cifra es la que cuenta `vault_arch --check`, no una estimación a ojo: la norma y su puerta miden lo mismo o la norma no es comprobable. La consecuencia visible era que `cli/runner.py` aislaba cada tool en un subproceso citando "estado a nivel de módulo" como razón: el aislamiento por proceso no era una decisión de diseño libre sino la compensación de este acoplamiento. Saldada la deuda, esa razón caducó y quedó anotada allí mismo; el subproceso se conserva por las otras dos que siguen siendo ciertas --timeout que puede matar lo que vigila, y envelope sin reinterpretar--. El refactor lo hizo posible, no conveniente.

**Prevención:** La raíz y sus derivadas se reciben, no se importan: el dominio toma un contexto (`VaultContext`) y el adaptador lo construye por llamada. Si un módulo necesita la ruta, la resuelve **tarde** con `get_vault_root()` dentro de la función (o de una lambda). El guard es AST sobre asignaciones de nivel de módulo que derivan de `VAULT_ROOT` o que llaman a `get_vault_root()` al importar, con baseline que solo puede encoger -- la deuda medida no se arregla en un commit, pero no puede crecer.

### AP-50: Decisión duplicada sin dueño declarado

- **Severidad:** high
- **Enforcement:** guard+audit
- **Detectado por:** vault_arch

La misma **decisión** --qué valores son válidos, cuál es el default, cómo se escapa un campo-- se toma en más de un punto de uso sin que ningún registro declare quién manda. No es AP-05: aquel habla de un **dato** con dos fuentes, y se ve porque las dos copias divergen. Esto se ve cuando ya divergieron, que es tarde.

Lo que lo hace caro es que cada copia parece correcta en su sitio. `SEVERITIES = ['critical', 'high', 'medium', 'low']` no está mal escrito en ninguno de los catorce ficheros donde se midió; está mal que sean catorce y que nada los compare. El día que el registro cambie, la copia que se quede atrás rechazará un valor válido o aceptará uno inventado, y ningún test lo notará porque cada fichero sigue siendo coherente consigo mismo.

Medido en v40.1 por sus tres guards: **0 copias de vocabulario, 0 lecturas de entorno sin declarar, 0 vocabularios sin contexto dueño**. Eran 14 copias del vocabulario en 13 módulos --cuatro como `choices=` de argparse y diez como constante-- y 13 variables de entorno con su default escrito en cada punto de lectura, de las que solo seis estaban documentadas. Dos ya habían divergido antes de que existiera el guard: `VAULT_VOICE` se comparaba contra `'verbose'` en un módulo y contra `'0'` con default `'1'` en otro, y `VAULT_MCP_LOG` estaba declarada como fichero de log mientras el único código que la lee la usa como nivel con default `'info'`.

El dueño es la mitad que faltaba. `vault_norms.DOMAIN_STATUS_VOCABS` ya había resuelto esto para `status` en v39 y se quedó solo: compartir la constante evita la copia, pero no contesta quién decide cuándo cambia. Por eso cada entrada del registro declara el contexto acotado que manda sobre ella, y ese contexto tiene que existir en `vault_arch.CONTEXTS`.

**Prevención:** Registro canónico con dueño, consumidores derivados, guard sin baseline. Los vocabularios cerrados en `vault_vocabulario.py`, la configuración en `vault_entorno.py`, y `vault_arch --check` fallando si aparece una copia, una lectura sin declarar o un vocabulario huérfano. **Sin baseline a propósito**: las catorce copias se saldaron al declarar el registro, así que la puerta nace en cero y una baseline solo serviría para admitir la número quince. Lo que ya tiene registro canónico no se copia: se declara `derivado_de` y se resuelve al llamarse, nunca al importarse (AP-49). Un dato canónico que no es puerto de su contexto se acaba copiando -- los tres registros que `AGENTS.md` declara fuente única de verdad se leían por fuera de la superficie publicada, y así nacieron las catorce copias.

### AP-51: La tool culpa al dato de su propio fallo

- **Severidad:** high
- **Enforcement:** guard+audit
- **Detectado por:** vault_blame_audit

Una tool falla al leer o al interpretar algo, se traga el fallo y devuelve un vacio que el llamante no puede distinguir de un resultado legitimo. El error deja de ser un error y pasa a ser un **hecho sobre el vault**: el informe que lo agregue dira que N notas no tienen aliases, y no sera cierto -- es que no se pudieron leer.

No es lo mismo *no hay* que *no pude mirar*, y esa es toda la norma. AP-44 cubre la mitad de arriba --verificar con el criterio del consumidor y no con el propio--; esta cubre la de abajo, que es el mecanismo por el que un fallo propio acaba pareciendo un dato malo. Salio al ejecutar contra un vault ajeno al estandar (**regla 7**): tres tools declaraban invalidas notas que Obsidian leia sin problema. Las notas estaban bien; el criterio que las media, no.

Lo que la norma **no** prohibe es capturar amplio. Prohibe capturar amplio y callarse: devolver `ok: false` con el error es correcto porque el llamante recibe la mala noticia y decide. Capturar `FileNotFoundError` tampoco infringe: es un criterio, el autor sabe que tolera y por que. Lo que infringe es `except Exception: return []`.

Medida en v40.1: **86 sitios en 37 modulos**. Nace con baseline por la misma razon que AP-37 --que empezo en 55 y llego a 0--: un guard que falla en 86 sitios se desactiva el primer dia, y un guard desactivado no protege nada. La baseline solo puede encoger.

El propio detector estreno el fallo que persigue. La primera version midio 101 sitios porque clasificaba `except yaml.YAMLError` como captura amplia: son `ast.Attribute` y no `ast.Name`, asi que caian en la rama del `except` desnudo. Contaba como infraccion justo las capturas mas precisas del repo. Quince falsos positivos, y el error era el de AP-44 cometido dentro del guard.

**Prevención:** Capturar la excepcion concreta que se sabe tolerar, y si se captura amplio, **exponer**: devolver el fallo en el envelope en vez de un vacio. Cuando el vacio es la respuesta correcta, distinguirlo del vacio por fallo con un campo aparte (`unreadable`, `errors`) para que el agregado no los confunda. `vault_blame_audit --check --strict` mide por AST y no por texto: un detector que buscara la cadena `except Exception` no veria la diferencia entre devolver un vacio y devolver un envelope con `ok: false`, que es toda la distincion que la norma sostiene.

### AP-52: El error se emite fuera del contrato del catalogo

- **Severidad:** medium
- **Enforcement:** guard+audit
- **Detectado por:** vault_error_contract

Una tool falla, lo dice, y lo dice mal: devuelve `{"ok": false, "error": "..."}` escrito a mano en vez de pasar por `vault_errors.emit_error`. La frase es correcta; el contrato, no. El envelope del catalogo trae `error_code`, `category`, `severity`, `recovery` y `timestamp`; el escrito a mano no trae ninguno.

Importa porque el consumidor no lee la frase: **decide por el codigo**. El servidor MCP y `cli/` deciden si reintentar, abortar o pedir permiso mirando `error_code` y `recovery.action`. Sin ellos, un fallo con recuperacion conocida llega como un fallo opaco, y la unica salida del agente que lo recibe es adivinar.

Es AP-05 aplicada al **contrato de error** --hay un registro que declara como se nombra y se recupera cada fallo, y 158 sitios que lo deciden por su cuenta-- y es AP-51 vista desde el otro lado: alli el fallo se disfrazaba de dato, aqui llega como fallo pero desnudo de todo lo que lo hace accionable.

Salio de la caracterizacion maliciosa: invocar las 94 tools de forma malformada y mirar **como** fallan, no si fallan. El grueso estaba limpio --las 45 tools con `required_args` rechazan la invocacion vacia por argparse, y las 92 tools Python rechazan un flag desconocido-- y el hallazgo estaba en la forma del envelope, no en su ausencia.

Medida en v40.2: **158 sitios en 58 modulos**. Nace con baseline por la misma razon que AP-37 y AP-51: un guard que falla en 158 sitios se desactiva el primer dia. La baseline solo puede encoger.

El guard mide **forma y no flujo**: un dict con `ok: False` y pinta de envelope que no lleva `error_code`. No sigue el valor hasta stdout, asi que cuenta tambien envelopes internos que nunca se imprimen. Eso se declara en vez de esconderse: un guard que promete una precision que no tiene es la clase de afirmacion no falsable que AP-37 persigue.

**Prevención:** Emitir por `emit_error(tool, CODIGO, mensaje)` y, si el codigo no existe, anadirlo a `ERROR_CATALOG` -- que es donde vive la decision de como se recupera ese fallo. Anadir el codigo cuesta una linea; no anadirlo traslada el coste a cada consumidor, para siempre. `vault_error_contract --check --strict` mide por AST.

### AP-53: El historial se afirma a mano y nadie lo contrasta con git

- **Severidad:** medium
- **Enforcement:** guard
- **Detectado por:** vault_changelog_check

La documentacion afirma un hecho del historial --que la version v39.0 la introdujo el commit `00731c6` el 2026-07-25-- y ese hecho vive tambien en git, que es donde de verdad existe. Una de las dos copias se escribe a mano y ninguna se contrasta con la otra, asi que la de mano se queda atras sin que nada lo note.

Es AP-05 aplicada al **historial**, y AP-47 en su forma menos visible: AP-47 persigue cifras escritas a mano --cuantas tools, cuantas normas-- y una fecha o un hash de commit son la misma clase de dato derivable, solo que nadie los lee como una cifra.

Medido en v40.7 sobre el changelog del manifiesto: **55 entradas, 31 con hash real, los 31 existen** --ninguno inventado-- y **5 fechas contradecian al commit que citaban**. Cuatro por un dia; la de v39.0 por once. Esa entrada arrastra ademas un commit de fijado que corrigio el hash (`13bf9ca -> 00731c6`) y no toco la fecha: la correccion parcial es el modo de fallo tipico, porque quien corrige mira el dato que le fallo y no el que viaja con el.

Detras hay un huevo y una gallina que conviene nombrar, porque es lo que empuja a escribir el dato a mano: la entrada tiene que citar el hash del commit que la contiene, y ese hash no existe hasta que el commit esta hecho. La salida fue un ritual de dos commits --`feat: vX` con `git: pending`, luego `docs: fijar hash`-- que aparece ocho veces en las ultimas veinte entradas del historial y cuyo segundo paso depende de que alguien se acuerde. Una norma que solo prohibe no sirve aqui: hay que dar el comando que hace el paso, o se seguira haciendo a mano.

**Prevención:** Derivar el dato del repositorio y comprobarlo en una puerta. `vault_changelog_check --check --strict` contrasta hash, fecha --de autoria, `%as`, que un rebase no reescribe--, `pending` y orden. Y `--fijar-hash` convierte en comando el paso manual que originaba la divergencia.

### AP-54: El lock falla y se escribe igual

- **Severidad:** high
- **Enforcement:** guard
- **Detectado por:** vault_arch

Un bloque toma un `file_lock`, no lo consigue, y en el handler escribe de todos modos sin sincronizar. El razonamiento que lleva ahi es que perder el dato es peor que escribirlo sin lock. Es al revés, y por una razón que se ve al leer el `TimeoutError`: ese error significa que **otro lo tiene tomado ahora mismo**. La escritura del handler no es una carrera improbable, es la unica situacion en la que ese codigo llega a ejecutarse, y entra justo encima de la de quien si consiguio el lock.

Medido en v40.7 en `vault_sdd_init`, que se pasaba del timeout de 60s de la tool y moria dejando `docs/sdd/` a medio escribir despues de haber anunciado `Drift status: PASS`. La medida: **26 tomas del lock del fichero de trazas, 13 fallidas, 65,14s de espera pura** --13 x 5s exactos--. Esas 13 acababan reescribiendo el trace sin lock mientras el llamante externo lo estaba reemplazando.

La causa de las esperas era distinta de la norma y se corrigio aparte: `file_lock` no era reentrante, asi que un hilo que volvia a pedir un lock que el mismo sostenia esperaba el timeout entero contra si mismo. Conviene separar las dos cosas --la causa se arregla una vez en el kernel; la reaccion es la que se repite en cada llamante y la que esta norma vigila.

Omitir la escritura al fallar el lock **no** es esta norma: es la respuesta correcta, y `vault_quality_check` ya la tenia.

**Prevención:** Al fallar el lock, descartar la escritura o propagar el error -- nunca escribir sin sincronizar. `vault_arch --check --strict` reporta el patron en `unsynced_writes`.

### AP-55: El catálogo de normas se certifica a sí mismo

- **Severidad:** high
- **Enforcement:** guard+audit
- **Detectado por:** vault_norms_coherence

`NORM_CATALOG` declara por norma qué tools la hacen cumplir (`tools_enforcing`) y cuáles la detectan (`tools_detecting`). Los dos campos se escriben a mano y nada los contrasta contra lo que las tools hacen: la cobertura publicada es una promesa sin verificar.

Lo caro no es la lista, es el guard. `vault_voice.coverage()` existe para detectar normas mudas y comprueba que una norma tenga `tools_enforcing` o `tools_detecting` **leyendo `tools_enforcing` y `tools_detecting`**. Verifica el catálogo contra el catálogo, así que da verde sobre las 47 afirmaciones que ningún módulo respalda y es estructuralmente incapaz de verlas. Es AP-44 cometido dentro del guard de AP-43 -- la tercera vez que el criterio de verificación sale del objeto verificado, tras el test de cruces de v40.8 y el cero de AP-52 medido sobre un subconjunto en v40.9.

La forma general: **dos registros canónicos que hablan del mismo hecho no pueden contradecirse sin que algo falle.** Medido en v40.10: 54 valores de `tools_*` que mezclaban la tool con su flag y ningún consumidor podía resolver; AP-22 declarada `critical` mientras `vault_audit` la penalizaba con 2 puntos por unidad frente a los 5 de AP-24, que el catálogo llamaba `high`; y 47 afirmaciones de cobertura sin una línea de código que nombre la norma. `AP-05` --`critical`-- nombra `vault_graph_inspect` como detector, y esa tool no la menciona en ninguna parte.

**Prevención:** `vault_norms_coherence --check --strict` cruza el catálogo con el código y con `PENALIZACIONES`. La traza sin respaldo lleva baseline que solo puede encoger, y se salda de dos formas honestas: que el código nombre la norma en el sitio que la aplica, o que el catálogo deje de afirmar una cobertura que no tiene. Ampliar la baseline es la tercera y no lo es.

### AP-56: Frontmatter presente que el consumidor no puede leer

- **Severidad:** high
- **Enforcement:** guard+audit
- **Detectado por:** vault_frontmatter_heal, vault_foreign_check

La nota abre `---`, escribe sus claves y, para `yaml.safe_load`, no tiene frontmatter: ni id, ni tags, ni tipo, ni estado. El bloque **se ve** al abrir el fichero, y por eso nadie lo revisa. El dato parece estar y no está.

No es AP-28, que es la nota que nunca tuvo bloque y se cuenta sola. Aquí el hueco es invisible a ojo y solo aparece al medir con el parser real (AP-44).

Dos causas, medidas sobre doce notas de cuatro vaults consumidores: **escalar sin escapar** --`title: Overview: demo` no es un mapeo, nueve de las doce-- y **delimitador sin cerrar**, las otras tres, donde el bloque nunca se cierra y el parser se traga la nota entera hasta reventar cientos de líneas más abajo, en un bloque de código. El mensaje de YAML señala ahí, que no es donde está el fallo; por eso llevaban meses así.

v40.2 arregló la prevención: `yaml_scalar` escapa antes de escribir. Lo que faltaba era la otra mitad -- nada reparaba lo que ya estaba en disco, y `vault_fix_brackets` llevaba versiones haciendo exactamente eso para AP-22/AP-24.

**Prevención:** Escribir por tool, nunca a mano (SP-04): el write path pasa todo escalar por `yaml_scalar` desde v40.2. Lo ya escrito se repara con `vault_frontmatter_heal --apply`, que solo toca las dos causas mecánicas y se niega a adivinar el resto: completar un YAML truncado inventa dato, que es peor que el hueco.

### AP-57: Criterio con dueño, reimplementado en la medida

- **Severidad:** high
- **Enforcement:** guard
- **Detectado por:** vault_criterios

Un **criterio** --qué cuenta como instantánea congelada, qué es documentación del estándar y no una nota, qué es código y no un enlace-- tiene un dueño canónico en el toolkit, y otro módulo lo vuelve a decidir por su cuenta con un `if` local.

No es AP-50, que habla de **patrones regex** y de vocabularios: aquellos son datos que alguien puede leer y comparar. Un criterio vive enterrado en una condición, así que la copia sobrevive años sin que nadie la vea, y el día que el dueño cambia solo cambia el dueño. `vault_graph_fix` llevaba su propio `skip_set` de instantáneas y ya divergía de `vault_io.SNAPSHOT_DIRS`; como esa tool **escribe**, la divergencia no inflaba una métrica: reparaba dentro de una instantánea, que es dejar de serlo.

Sale de v40.12: cuatro defectos de `vault_foreign_check` arreglados en una tanda, los cuatro con la misma forma --el registro canónico existía y la tool no lo consultaba--. Uno de ellos tenía el sentido de error peligroso: resolver destinos por basename ponía la medida **verde** justo donde Obsidian pinta el enlace roto. La regla 4 pide norma, no cuatro parches.

**Prevención:** Dos registros en `vault_criterios`. `CRITERIOS_CON_DUENO`: criterio, dueño, símbolo por el que se consulta y las constantes que lo delatan. `FRONTERAS`: cada frontera de lenguaje con su **zona dueña** (clave de `vault_arch.CONTEXTS`), su **norma** (código de `vault_norms`) y la **pasarela** --el artefacto derivado-- por la que el criterio debe cruzar. Al otro lado la exención no es importar al dueño, que no se puede: es leer la pasarela.

`vault_criterios --check --strict` (puerta 15) falla si aparece una copia nueva; la baseline **solo encoge** y se salda importando al dueño o leyendo la pasarela, no ampliándola. El alcance se declara: un fichero ejecutable de otro lenguaje fuera de toda zona declarada sale como `frontera_no_declarada`, porque un sitio donde una copia no se vería vale tanto como una copia.

El límite se declara antes de que nadie se apoye en él: la detección es **sintáctica**. Un módulo puede reimplementar un criterio sin repetir ninguna constante y esta medida no lo verá. Verde no prueba que no haya copias -- prueba que no hay copias de la forma que sabemos reconocer, que es exactamente lo que da un linter y es preferible a no mirar.

### AP-58: Ciclo esquivado con un import diferido

- **Severidad:** high
- **Enforcement:** guard
- **Detectado por:** vault_ciclos

Dos módulos se necesitan mutuamente, y en vez de invertir la dependencia se mete uno de los `import` dentro del cuerpo de una función. Python deja de quejarse, el ciclo sigue ahí y **deja de verse**: cualquier medida que mire los imports de nivel de módulo dirá cero ciclos con toda honestidad.

Aplicado una vez es una excepción razonable. Aplicado muchas es la arquitectura, tomada sin decidirla. Medido en v40.17 sobre este repo: **92 imports diferidos en 40 módulos**, de los cuales 30 esquivan un ciclo, y contándolos aparece un componente fuertemente conexo de **14 módulos** que contiene el núcleo entero. Ese componente es el que hacía que `vault_errors_trace` --un escritor de trazas de bajo nivel-- importase `vault_io` entero, y el que obliga a `cli/runner.py` a aislar cada tool en un subproceso para que dos raíces no se contaminen.

El daño no es el arranque: es que la dirección de la dependencia deja de ser una decisión revisable. Un ciclo escondido no se discute en revisión porque no aparece en ninguna medida.

**Prevención:** `vault_ciclos --check --strict` (puerta 17) calcula los componentes fuertemente conexos **contando las aristas diferidas**, que es la única forma de que la pregunta se pueda formular. La baseline **solo encoge** y se salda invirtiendo la dependencia --el módulo de bajo nivel deja de pedirle el módulo entero al de alto y se le pasa lo que necesita--, no subiendo el import ni ampliando la baseline.

Dos límites, dichos antes de que nadie se apoye en el verde. Primero: solo entran en la deuda los diferidos que **esquivan un ciclo** (30 de 92); los otros 62 se difieren por coste de arranque o por dependencia opcional y se publican como `deferred_benign` sin congelarse, porque una baseline llena de ruido es una baseline que nadie revisa. Segundo: la medida es del grafo **estático** de módulos. No ve `importlib`, ni un import construido con una cadena, ni el acoplamiento que pasa por el sistema de ficheros o por una variable global compartida.

### AP-59: Núcleo declarado sin contraste

- **Severidad:** high
- **Enforcement:** guard+audit
- **Detectado por:** vault_kernel

Un sistema declara cuál es su núcleo --la lista de módulos de los que todo lo demás depende-- y **ninguna medida contrasta esa afirmación** contra la forma real del grafo. La pertenencia al core deja de ser un hecho y pasa a ser una costumbre: se hereda de quien escribió la lista, y envejece en la dirección cómoda.

Lo caro no es equivocarse de lista: es que **todo lo que se apoya en ella hereda el error en silencio**. Si un módulo está declarado como núcleo sin serlo, el guard de fronteras lo exime de reglas que sí debería cumplir y sale verde. Si uno lo es sin estar declarado, cada cambio suyo propaga hacia arriba sin que nadie lo trate como un cambio de núcleo. En ambos casos el verde es correcto respecto a un mapa equivocado.

Medido en v40.20 sobre este repo, con la lista **bien elegida** --los cuatro de cabecera eran los correctos y K1 ya estaba verde--: aun así, **tres de quince módulos del kernel no se comportan como núcleo**. `vault_log_error` con fan-in 0, declarado núcleo y sin un solo consumidor; `vault_io` con fan-out 11 y 30 commits; `vault_errors` con 14, sobre una mediana de dominio de 9. Ninguno estaba roto. Ninguno se había visto, porque nadie miraba.

La norma no exige que el núcleo sea perfecto: exige que su pertenencia sea **derivable y contrastada**, y que la distancia entre lo declarado y lo medido se publique en vez de suponerse cero.

**Prevención:** `vault_kernel --check --strict` (puerta 18) mide tres invariantes. **K1** --el núcleo no depende del dominio-- no se reimplementa: se delega en `vault_arch.dependencias_del_kernel()`, porque una tool que mide su propia pureza con su propio criterio es AP-44 cometido en el sitio que existe para detectarlo. **K2** --fan-in alto, fan-out bajo-- sale del dueño único del grafo de imports (`vault_grafo_import`), no de un parser propio. **K3** --estabilidad-- del churn de git, y sin historia disponible emite `desconocido` y nunca `0`: un cero fabricado saldría verde por no haber mirado (AP-51). Desde v41.3 el churn cuenta **commits que cambian el comportamiento** --funciones, clases, nombres--, leídos con `ast`; un commit que solo añade entradas a una tabla, o reescribe un docstring o un comentario, no mueve al módulo para quien lo importa. Núcleo y dominio se miden con la misma vara, y el churn bruto se publica al lado (`raw_churn`) sin decidir nada.

Los umbrales **se derivan del escalón** de la distribución --la mayor caída relativa-- y se publican en el envelope con su ratio en cada ejecución. Escribirlos a mano sería AP-47 en la tool que persigue los números a mano; por eso la baseline congela la **pertenencia** (qué módulo incumple qué invariante) y no el umbral, que puede oscilar al crecer el repo.

Dos límites, dichos antes de que nadie se apoye en el verde. Primero: mide el grafo **estático** de imports y hereda sus cegueras (`importlib`, un import por cadena, el acoplamiento por fichero o por variable global). Segundo: mide **forma, no propósito**. Un módulo puede tener fan-in altísimo sin ser núcleo de nada, solo un cajón de utilidades que todo el mundo toca. Verde significa que la lista declarada no contradice a la forma medida.

### AP-60: El guard cobra por declarar y regala el silencio

- **Severidad:** medium
- **Enforcement:** guard+audit
- **Detectado por:** vault_norms_coherence

Un guard comprueba una propiedad **iterando sobre quien ya la declaró**. Quien no declaró nada queda fuera de su alcance, no por una decisión sino por la forma del bucle. El efecto es un incentivo invertido: declarar cuesta --obliga a mantener lo declarado, a veces a editar el otro extremo-- y callarse sale gratis y verde.

Medido en v40.21 sobre C5 de `vault_norms_coherence`: la comprobación de que dos normas se distinguen recorre `distinguido_de`, así que solo alcanzaba a **13 normas de 71**. Las otras 58 no estaban exentas: estaban invisibles. Y declarar una distinción en AP-59 costó tres ediciones recíprocas y un fallo de puerta, mientras no declarar ninguna habría salido verde a la primera.

Es la misma forma que el repo ya prohíbe en `cobertura_descubierta` --una norma que declara su hueco no cuenta como deuda nueva, porque declararse honestamente no puede salir más caro que callarse--, cometida en el guard que vigila el catálogo donde esa regla está escrita.

**Prevención:** Medir sobre el universo --el catálogo, el registro, el conjunto de módulos-- y no sobre el subconjunto que declaró. Admitir dos salidas honestas, la declaración y la exención con motivo escrito, y ninguna tercera: el silencio se cuenta como deuda. La baseline congela lo que ya estaba y solo encoge; lo que estrena se escribe.

### AP-61: El guard cae con el dato que vino a medir

- **Severidad:** high
- **Enforcement:** guard+audit
- **Detectado por:** vault_excepcion_declarada

Un handler captura la excepción que una librería **declara** y deja escapar la que esa librería **lanza de verdad**. El `try` parece contener el fallo y no lo contiene: la excepción sube entera y tumba la ejecución completa. Lo caro es la asimetría de alcance -- el dato defectuoso es de una nota, la caída es del barrido entero, así que un solo fichero hostil deja al vault sin medida.

El caso que le dio nombre: `RecursionError` **no hereda de `yaml.YAMLError`**. El parser de PyYAML es recursivo y el frontmatter es dato externo, así que `x: [[[[[…` --doce caracteres de escribir-- desborda la pila dentro de `safe_load`, por encima de cualquier `except yaml.YAMLError`. `vault_lib.parse_frontmatter` lo resolvió y lo dejó escrito; los otros **doce sitios** que habían copiado el mismo `try` no se enteraron de la corrección, y entre ellos estaba `vault_foreign_check`, que es la tool de la regla 7 y por tanto la única que corre contra material que este repo no generó -- exactamente donde el dato hostil aparece.

Es primo de AP-57 y llega por su camino: un criterio copiado envejece por su lado, y aquí envejeció hacia el lado que deja caer la tool.

**Prevención:** `vault_excepcion_declarada --check --strict` recorre los `try` cuyo cuerpo contiene una llamada de riesgo declarada en `RIESGOS` y exige que la excepción que escapa esté nombrada. Se salda **delegando en el dueño que ya la contuvo** --para el frontmatter, `vault_lib.parse_frontmatter`-- y solo cuando la firma de retorno lo impide, nombrándola en la tupla y citando al dueño en un comentario: ampliar la tupla en trece sitios sin dueño es AP-57 cometido al arreglar AP-61.

Límite declarado: solo ve la llamada de riesgo escrita **a la vista** en el cuerpo del `try`. Un `safe_load` detrás de un helper queda fuera del alcance, que es la forma correcta de escribirlo -- así que este guard mide mejor el código que peor está escrito, y eso se publica en vez de suponerse cubierto.

### AP-62: El consumidor paga el fan-out del productor

- **Severidad:** medium
- **Enforcement:** guard+audit
- **Detectado por:** vault_recursos

Un módulo importa a otro **solo para leer un recurso** --una tabla constante, una función pura-- y con el import se lleva todas las dependencias del productor. Cuando los dos están en contextos distintos, la arquitectura registra un cruce de frontera de negocio donde lo único que ocurrió fue **leer un dato**.

El caso que le dio nombre no se buscó: se tropezó con él en v40.27. De los veinticuatro importadores de `vault_norms`, **veintiuno solo querían datos** --`NORM_CATALOG`, `STATUS_VOCAB`, `status_frontmatter_lines`-- y entraban por una fachada que reexporta el motor de auditoría y sus once dependencias. Mudado el catálogo a una hoja del núcleo y repuntados los importadores, los cruces del repo pasaron de **62 a 42** sin que se eliminara una sola capacidad.

Lo caro es que **cada sitio, por separado, parece razonable**: quien escribe `from vault_norms import STATUS_VOCAB` no está haciendo nada mal, y ningún guard tenía por qué ponerse rojo. El daño solo existe en el agregado, y por eso hace falta medirlo en vez de revisarlo -- que es la forma exacta que tiene el deterioro por acumulación.

**Prevención:** `vault_recursos --check --strict` clasifica cada arista del grafo y cuenta como deuda la que cumple las cuatro condiciones: el destino no está en el núcleo, tiene fan-out mayor que cero, todo lo que el origen le pide es recurso, y los dos están en contextos distintos. `--ranking` ordena los productores por cuántos cruces colapsaría mudar cada uno, que es lo que convierte la medida en un plan.

Se salda **dándole al recurso un dueño con forma de hoja**: partir el productor en catálogo y motor, y repuntar a los consumidores al dueño. La lección de v40.27 es que **partir el fichero por sí solo no mueve una sola cifra** -- la arquitectura no cambia hasta que los importadores dejan de entrar por la fachada.

Límites declarados: mide `from X import y` y no `import X`, porque quien importa el módulo entero no declara qué usa; decide la pureza por AST a punto fijo, así que una función que dependa de un global mutable pasará por pura; y da las clases por acopladas sin mirarlas, prefiriendo no contar un sitio a contar uno que no lo es.

### AP-63: El nombre de un proyecto como texto libre

- **Severidad:** high
- **Enforcement:** guard+audit
- **Detectado por:** vault_project

El nombre de un proyecto es **identidad**, y hasta v40.34 era texto libre: cada `--project` escribía su valor tal cual, así que una errata, una variante de mayúsculas o un ejemplo del manifiesto **fundaban** un proyecto con su carpeta. Medido en solo lectura contra un vault consumidor (regla 7): cuatro proyectos fantasma --`mi-api`, `mi-proyecto`, `demo`, `website-demo`-- que eran los ejemplos del estándar copiados por un agente.

El registro existe sin que nadie lo declare: la carpeta `01_Projects/<slug>/` registra el slug. La ficha opcional `project.md` aporta `aliases`, `title` y `status`. Un nombre resuelve a **un** slug o falla: `PROJECT_NOT_FOUND` con sugerencias, `PROJECT_AMBIGUOUS` si un alias lo reclaman dos.

**Prevención:** `vault_project` es la puerta de entrada: `--add` registra y rechaza un alias que ya es de otro proyecto, `--resolve` devuelve el slug o el código de error, `--audit` lista fantasmas y claves no canónicas sin escribir nada. La ruta local va a `00_System/.local/project-paths.json`, con su propio `.gitignore`: es de una máquina, no del proyecto.

Límites declarados: las tools con `--project` todavía no pasan por el resolutor, así que la escritura sigue pudiendo fundar un fantasma que el audit verá después; y el audit no mira el cuerpo de las notas, donde los ejemplos del manifiesto citan nombres que no son proyectos.

### AP-64: Decisión cerrada sin responsable

- **Severidad:** medium
- **Enforcement:** guard+audit
- **Detectado por:** vault_norms

Un ADR aprobado es lo que un agente consulta antes de actuar: "esto se decidió así y por esto". Si nadie responde de ese porqué, el agente no distingue una decisión que tomó una persona de una que otro agente escribió y dio por buena. Medido en solo lectura contra un vault consumidor (regla 7, 2026-10-08): ninguno de sus ADR aceptados declara quién responde de él, y la mayoría tampoco declara `agent`.

El criterio tiene dueño en `vault.kernel.contenido.falta_de_responsable` y lo leen el scan y la auditoría. El régimen del estado lo deriva `vault_registry.regimen_de_estado`, así que `accepted` cuenta como `approved`.

Desde v41.27 es también guard: el dueño de la escritura (`vault_io.atomic_write_text`) rechaza la escritura que cierra un ADR --lo crea cerrado o lo pasa a un estado cerrado-- sin `responsable`, o con su propio agente como responsable. Un borrador no se toca, y una decisión que ya estaba cerrada sin responsable no se bloquea hasta que alguien la cierre de nuevo: el guard rechaza la falta que la escritura introduce, no la que ya había.

**Prevención:** Al cerrar una decisión, escribir `responsable:` con la persona que responde de ella (campo opcional del contrato v41). Un agente puede redactar el ADR y dejarlo en `draft` o `review`; aprobarlo con su propio nombre como responsable es lo que la norma marca. La guía de vault_audit propone el ADR con `meta_adr()` --en `draft`, sin `responsable` de relleno, que pasaría la norma sin nadie detrás--.

Límites declarados: la norma no puede saber si el valor de `responsable` es de verdad una persona --solo que no es el agente que la escribió--, y solo mira los ADR de `03_Decisions/`; las decisiones de IA de `16_AI_Governance/` llevan su propio `human_approved`.

### AP-65: Decisión de IA de impacto alto sin evaluación de impacto

- **Severidad:** medium
- **Enforcement:** audit
- **Detectado por:** vault_norms

ISO/IEC 42001 pide registrar qué decidió un sistema de IA y por qué; ISO/IEC 42005 añade a quién afecta. `vault_ai_decision` registraba lo primero y no tenía dónde escribir lo segundo: una decisión `critical` quedaba con su porqué y sin el coste que reparte. Desde v41.3 la tool acepta `--affected` y declara `impact_assessment` (`completa`, `pendiente` o `no_exigida`).

El criterio tiene dueño en `vault.kernel.contenido.falta_de_evaluacion_de_impacto` --con su ámbito y los niveles que exigen evaluación, `niveles_de_impacto_exigidos` sobre la escala `severidad` de `vault_vocabulario`-- y lo leen la tool al escribir, el scan y la auditoría.

**Prevención:** Al registrar una decisión de impacto alto, pasar `--affected` con a quién afecta y cómo: `vault_ai_decision ... --impact_level high --affected '["usuarios finales - pierden la sesión al desplegar"]'`. Sin él la nota se escribe igual --un registro incompleto vale más que ninguno-- con `impact_assessment: pendiente`, y el envelope lo dice en `hint`.

Límites declarados: la norma sabe que la nota nombra afectados, no que la evaluación sea buena; la evaluación completa de 42005 (probabilidad, severidad por afectado, mitigación) no se mide. Contrastada en solo lectura contra los vaults ajenos y las copias de los trece consumidores (regla 7, 2026-10-08): ninguno tiene decisiones de IA con `impact_level`, así que el contraste no ejerció el detector sobre material real.

### AP-66: El coste crece con lo que no es trabajo

- **Severidad:** medium
- **Enforcement:** guard
- **Detectado por:** vault_arch

Una tool cuyo tiempo crece con algo distinto de lo que mide: la historia del repo, la profundidad del árbol, el número de veces que se la llama. La auditoría del 2026-10-15 midió las puertas en 132 s y encontró cinco sitios así: `vault_baseline.pendiente` lanzaba un `git show` por cada commit que había listado `git log`, `vault_grafo_import` recorría el árbol entero dentro de su propio recorrido, `vault_arch` resolvía cada módulo repitiendo el mismo barrido, `vault_kernel` reparseaba la historia entera en cada ejecución y `vault_blueprint` volvía a leer cada cuerpo de test. Ninguno fallaba: daban el resultado correcto cada vez más tarde, y una puerta lenta es una puerta que se deja de ejecutar.

**Prevención:** Un proceso por lote y no por elemento (`git cat-file --batch` en vez de un `git show` por commit); una pasada por árbol con su resultado memorizado; y, para la repetición que solo existe en ejecución, un test que cuente el trabajo --procesos lanzados, árboles recorridos-- y no el tiempo, que depende de la máquina.

Límites declarados: el detector no ve la repetición dinámica --reparsear lo mismo en cada llamada, una caché que no acierta-- ni un bucle sobre los ficheros del repo que lanza un proceso por fichero, que es lineal en lo medido y a veces legítimo. Esos casos los vigilan los tests de trabajo de cada arreglo, no la puerta.

### AP-67: El material que el agente opera, sin nota que lo apunte

- **Severidad:** high
- **Enforcement:** guard+audit
- **Detectado por:** vault_code_sync

El agente opera material que vive fuera del vault --el código del proyecto, sus scripts de prueba, sus prompts, sus artefactos-- y el vault no tiene ninguna nota que lo apunte. El trabajo se pierde al cerrar la sesión: la memoria no sabe qué se tocó, ni qué se probó, ni qué se decidió, y el material sigue fuera sin que ninguna puerta lo advierta. Medido el 2026-10-21 en un vault real: se ejecutaron cinco scripts de prueba del TTS y se documentaron sus resultados en el vault; los scripts quedaron fuera, sin nota que los apuntara, y el proyecto estaba enlazado al vault con cero notas de código. El caso es también el del acomodo: lo que entra al vault tiene que entrar por las tools --que son las que dejan el registro-- y lo que queda fuera, enlazado.

**Prevención:** El proyecto se declara (`vault_project --add` y `--link`), y su material se documenta con las tools que dejan rastro: `vault_code_module` (nota de módulo con `source_file:`), `vault_test_save` (técnica de prueba), `vault_write` (concepto), `vault_move` (lo que se reubica, que deja su fila `moved` en el change-log). El enlace va en los dos sentidos: la nota declara `source_file:` y el fichero lleva su `@vault:` -- `vault_code_sync --fix` inyecta la mitad que falta. Lo que entra al vault entra por una tool; lo que sale, con ella.

### AP-68: El git que ejecuta el toolkit, sin dueño

- **Severidad:** high
- **Enforcement:** guard
- **Detectado por:** vault_procesos_git

Un proceso del toolkit lanza `git` sin que nadie decida qué puede lanzar. El síntoma no es el `git` en sí --leer el historial es legítimo y lo hacen las tools que contrastan contra él-- sino que **la frontera depende del criterio de quien escribió la línea**: cualquiera puede escribir `subprocess.run(["git", ...])` con un verbo mutador, y lo que evita el daño es el ojo de quien revisa, no una norma.

La auditoría del 2026-10-23 sobre "¿ejecuta alguna tool git sin supervisión?" dio un veredicto tranquilizador y, aun así,.sin sustento: de **24 sitios** que levantaban git, doce eran lecturas reales y uno --el bootstrap de `vault_init`-- el único mutador, acotado a un vault recién creado, sin `push` ni identidad configurada. Todo era verdad, y todo estaba **solo en la inspección** de quien miró. Al día siguiente un `git clean -fdx` en una tool habría entrado sin que ninguna puerta se pusiera roja.

Lo que lo hace caro no es el verbo: es que la propiedad "este repo no borra historia ajena" era un **saber de cabeza**, la forma más fácil de perder. Es AP-57 aplicado al repo contra sí mismo -- el criterio escrito trece veces y vigilado por nadie-- y por eso se enforza con un dueño, no con un recordatorio.

**Prevención:** `vault_procesos_git --check --strict` recorre por AST `scripts/`, `cli/`, `vault/` y `mcp/` y publica toda llamada que levante git con el léxico `"git"` primero --literal, concatenado o por variable--, que tiene que ser cero. El runtime lo aplica `vault.kernel.procesos_git.ejecutar_git`, el dueño: rechaza verbo desconocido, verbo mutador sin motivo en `MUTADORES_AUTORIZADOS`, el uso mutador de un verbo ambiguo (`branch -D`, `tag <nombre>`, `config k v`, `stash apply`, `reflog expire`) y todo argv que no sea lista. Y `asegurar_hash` cierra la inyección de opción: un valor que empieza por `--`, nacido en un fichero, muere antes de llegar al argv.

Se salda **moviendo la llamada al dueño**, nunca ampliando una lista. Si de verdad hace falta un mutador nuevo, se autoriza en `MUTADORES_AUTORIZADOS` con su motivo escrito, y el diff que lo añade es exactamente la revisión que el criterio no daba.

Límites declarados: la puerta no ve un argv armado con `" ".join(...)` o con un f-string, ni un binario que lance git por su cuenta; los `tests/` quedan fuera del alcance **y por qué** -- un test necesita git crudo para fabricar el repositorio con el que mide, y medir una tool con su propio ejecutor sería certificarse a sí mismo (AP-44). El runtime, en cambio, no depende del análisis estático: aunque un sitio se escondiera del AST, su llamada seguiría teniendo que pasar por el dueño para ejecutarse.

### AP-69: El test que construye a mano lo que ya tiene apoyo

- **Severidad:** medium
- **Enforcement:** guard
- **Detectado por:** vault_tests_higiene

Un módulo de test reescribe por su cuenta lo que la suite ya resuelve en un sitio: el `sys.path` que el conftest prepara, el lanzador de una tool por subproceso, el texto de una nota pegado con `+ "\n"`, un `+=` sobre una cadena, la captura de stdout a mano o un `time.sleep` para esperar a que algo pase. Ninguna copia es un fallo por separado; el agregado sí lo es.

Medido el 2026-10-31 sobre los 555 módulos de `tests/`: 476 `sys.path.insert`, 239 lanzadores privados --`_run`, `_tool`, `_cli`, `_ejecutar`…--, 133 textos multilínea concatenados, 13 `time.sleep` y 3 buffers a mano. Cada lanzador decide el entorno, la codificación y el timeout del hijo; el día que uno de los tres cambia hay 239 sitios que tocar y ningún guard que lo diga.

Es AP-57 dentro de la suite: el criterio de cómo se lanza una tool o cómo se escribe una nota de prueba está reescrito por fichero. Y es caro en el sitio donde más duele, el desarrollo: una suite cuyos tests no comparten apoyo no se puede acelerar en un sitio, solo en seiscientos.

**Prevención:** `vault_tests_higiene --check --strict` recorre por AST los `tests/test_*.py` y publica cada sitio de esas seis clases con su firma de sitio; la baseline solo encoge y congelar deuda nueva exige `--freeze --admitir-nuevos`, que la lista. Cada clase publica su sustituto: `tests/apoyo.py` (`correr_tool`, `entorno`, `nota`, `escribir_nota`, `ROOT`, `SCRIPTS`), el conftest para el path, `capsys` para la salida y esperar a la condición en vez de dormir.

Límites declarados: no ve un lanzador que no pase `sys.executable` (el binario `vault`, `node`), ni un texto armado con `join` a trozos; `normas/*/test_*.py` queda fuera porque corre sin el conftest de `tests/` y sí necesita su propio path. Y verde no dice que la suite sea rápida: eso lo mide `perfil_suite`, por módulo.

### AP-70: Politica de mutacion ilegible o invalida

- **Severidad:** critical
- **Enforcement:** guard+audit
- **Detectado por:** vault_norms

Una politica de mutacion existente invalida o ilegible no puede tratarse como ausencia de restricciones.

**Prevención:** Detener las mutaciones gobernadas, informar al propietario y conservar el archivo; una politica ausente sigue sin imponer reglas.

### AP-71: Concepto importante sin página propia

- **Severidad:** low
- **Enforcement:** audit
- **Detectado por:** vault_audit

Un término que varias notas mencionan --un nombre propio de dos o más palabras o una sigla-- no tiene ninguna nota que responda a él por nombre de fichero o `aliases:`. Cada nota lo explica a medias o lo da por sabido, y un agente que lo busca encuentra menciones dispersas en vez de una definición. Es el lint de la LLM Wiki de Karpathy: "conceptos importantes que se mencionan sin tener su propia página". No se infiere por parecido: solo cuenta lo que el texto marca como entidad, con la regla que ya usa la ingesta.

**Prevención:** `vault_audit` publica `conceptsWithoutPage` y convierte los más citados en `nextActions` con el `vault_write` que crea la página. Se salda escribiendo la página y enlazándola desde las notas que lo mencionan; un alias en una nota existente basta si esa nota ya es su definición. Sin penalización: es una sugerencia de qué escribir, no un defecto que reste salud.

### AP-72: Comentario que cita una decisión que no existe

- **Severidad:** medium
- **Enforcement:** guard
- **Detectado por:** vault_code_sync

Un comentario del código dice el porqué apuntando a la decisión que lo registra --`ADR-NNNN` en este repositorio, `@vault: 03_Decisions/…` en un proyecto con vault-- y esa decisión no existe. El lector sigue la cita y no encuentra nada: el porqué se perdió y el código sigue afirmando que está escrito. Es la regla de Torti Code "el comentario dice el porqué y apunta al ADR" aplicada a lo único decidible de ella: que el destino exista.

**Prevención:** `vault_doc_sync --check` lista cada cita rota como `adr_sin_fichero` y la puerta falla. Se salda escribiendo el ADR que falta o corrigiendo la cita al número que existe. En un vault, `vault_code_sync` acepta como destino de `@vault:` una decisión de `03_Decisions/` que existe y sigue dando por huérfana la que no.

### AP-73: Fuente archivada modificada

- **Severidad:** high
- **Enforcement:** guard+audit
- **Detectado por:** vault_audit

Una fuente que `vault_ingest --archivar-fuente` guardó literal en `10_Migrated/fuentes/` se reescribe. Esa capa es el registro de lo que llegó: las notas derivadas la citan en `source:` como prueba de dónde salió lo que afirman, y una fuente editada después convierte la cita en una afirmación que nadie puede comprobar. Es la capa cruda de la LLM Wiki de Karpathy: el modelo la lee y nunca la edita.

**Prevención:** El dueño de la escritura (`vault_io.atomic_write_text`) rechaza cualquier reescritura de una fuente archivada con `IMMUTABLE_NOTE` y la pista de ingerirla como fuente nueva; escribir los mismos bytes no es reescribir. Lo que cambie fuera del dueño --un editor, un script-- lo ve `vault_audit` en `archivedSourcesModified`, comparando con la huella que `vault_ingest` registró al archivar. Una fuente archivada antes de que existiera la huella sale como no verificable, no como intacta.

### AP-74: Operación sin fila en la bitácora

- **Severidad:** medium
- **Enforcement:** audit
- **Detectado por:** vault_audit

Una nota que entró por `vault_ingest --commit` no tiene la fila `ingested` de la pasada que la escribió en `00_System/.change-log.jsonl`. La bitácora es la historia de las operaciones del vault --qué entró, cuándo y quién lo trajo--, y una ingesta sin su fila es material sin procedencia operativa: la nota existe y nadie puede decir en qué operación llegó. Es el log append-only de la LLM Wiki de Karpathy.

**Prevención:** `vault_ingest` escribe el mismo id de pasada en cada nota y en la fila `ingested` que anota por el puerto `bitacora_cambios`; si la fila no se pudo anotar, su envelope lo dice en `change_log_error`. `vault_audit` lista en `ingestsWithoutLog` las notas cuya pasada no tiene fila. Solo lectura: la bitácora no se repara reescribiéndola.

### AP-75: Decisión cerrada reescrita

- **Severidad:** high
- **Enforcement:** guard+audit
- **Detectado por:** vault_audit

Un ADR aprobado se edita en su cuerpo en vez de sustituirse. Quien consultó la decisión antes ya no puede leer lo que se decidió, y quien la consulta ahora no sabe que cambió ni por qué. Torti Code lo resume: una decisión aprobada no se reescribe, se escribe la nueva y se enlaza. Cambiar el frontmatter --la transición de estado, el `superseded_by`-- no reescribe el porqué; cambiar el cuerpo sí.

**Prevención:** Un vault que declara `sustitucion` en `00_System/reglas.json` convierte la norma en guard: el dueño de la escritura rechaza con `IMMUTABLE_NOTE` el cambio de cuerpo de una decisión cerrada y señala `vault_supersede`. La auditoría corre siempre, declare o no el vault la sustitución: `vault_audit` publica `closedDecisionsRewritten`, contrastando con el historial de la nota.

### AP-76: Nota viva con la revisión vencida

- **Severidad:** low
- **Enforcement:** audit
- **Detectado por:** vault_drift_detect

Una nota que declara cuándo se revisó (`revisado_en`) lleva más tiempo sin releerse que su cadencia. Torti Code: la documentación desactualizada es peor que ninguna, y lo que la evita es un dueño, una fecha de revisión y una herramienta que avise. Vencer no es estar mal: es que nadie ha comprobado que siga siendo cierta.

**Prevención:** `vault_drift_detect --mode antiguedad` publica la lista de trabajo (`vencidas`, con su responsable) sin poner `ok` en falso. Revisar es releer la nota contra lo que describe y poner `revisado_en` con la fecha del día; la cadencia se declara en `cadencia_dias`.

### AP-77: Registro con la conservación vencida sin disposición

- **Severidad:** low
- **Enforcement:** audit
- **Detectado por:** vault_drift_detect

Un registro lleva más tiempo sin actividad que el plazo de conservación de su clase de documento y nadie ha decidido su disposición (ISO 15489-1:2016). Un registro que se acumula sin calendario deja de distinguirse de la evidencia vigente: el agente consulta igual lo que ya cumplió su plazo que lo que sigue rigiendo.

**Prevención:** `vault_drift_detect --mode conservacion` publica la lista de trabajo (`pendientes`, con su disposición y su responsable) sin poner `ok` en falso. Revisar es releer el registro y poner `revisado_en` con la fecha del día; archivar es pasar su `status` a `archived`. La tool nunca borra ni mueve un registro: la disposición es un acto de la organización y destruir no es una de las disposiciones del estándar.

### AP-78: Decisión de IA de impacto alto sin evaluación por afectado

- **Severidad:** low
- **Enforcement:** audit
- **Detectado por:** vault_audit

ISO/IEC 42005 no se queda en a quién afecta una decisión de IA: la evaluación completa dice, por cada afectado, cuán probable es el daño, cuán grave y cómo se mitiga. AP-65 vigila lo primero; una decisión de impacto alto que nombra a sus afectados y nada más pasa AP-65 con la evaluación a medias. Desde esta norma `vault_ai_decision --assessment` registra probabilidad y severidad en las escalas 1-5 de `vault_risk_save` y la mitigación de cada afectado, y declara `evaluacion_por_afectado` (`completa` o `parcial`).

**Prevención:** Al registrar una decisión de impacto alto, pasar `--assessment` con una entrada por afectado: `vault_ai_decision ... --impact_level high --assessment '[{"affected": "usuarios finales", "likelihood": 3, "impact": 4, "mitigation": "refresco silencioso del token"}]'`. Una entrada mal formada se rechaza sin escribir nada (`INVALID_LIKELIHOOD`, `INVALID_IMPACT`, `INVALID_VALUE`); un afectado sin entrada deja la evaluación `parcial` y el envelope lo nombra en `hint`. `vault_audit` publica la lista de trabajo en `aiDecisionsWithoutPartyAssessment`.

Límites declarados: la norma sabe que cada afectado tiene su probabilidad, su severidad y su mitigación, no que estén bien estimadas; la evaluación del sistema de IA en su conjunto, a lo largo de su ciclo de vida, es de la organización.

### AP-79: Nota sin entrada autosuficiente

- **Severidad:** low
- **Enforcement:** audit
- **Detectado por:** vault_audit

Una nota que abre con una o tres líneas cortas obliga a quien no estuvo en la conversación que la escribió --un auditor humano, un agente externo-- a reconstruir el contexto antes de entenderla. La nota escalonada lo evita como un artículo de enciclopedia: una entrada (lead) de dos a cuatro oraciones que se sostiene sola --qué es, por qué importa, en qué estado está, de dónde sale-- y debajo las capas que crecen con el conocimiento: `## Contexto` (síntesis, antecedentes, relaciones), `## Detalle` (desarrollo, evidencia, consecuencias) y `## Fuentes`. El informe corto de dos o tres líneas solo vale para un registro de evento, y siempre enlaza con la nota completa de la que forma parte.

**Prevención:** Escribir primero la entrada y después las capas, solo cuando hay algo que decir en ellas: lo que todavía falta se declara en la nota como esbozo (`status: stub` con `expand_by`, PAT-2) y no se rellena (AP-45). Un registro de evento corto enlaza con su nota padre. `vault_audit` publica la profundidad en `notesDepth` (recuento por nivel, por tipo y la mediana de palabras de la entrada), la lista en `issues.notesWithoutLead` y las primeras en `nextActions` (categoría `note_without_lead`).

La nota que viene de una fuente la cita: `## Fuentes` dice de dónde sale. Una nota que afirma sin decir de dónde es una opinión con formato de nota, y por eso las tools que escriben desde el repo --el onboarding, `vault_code_module`, `vault_requirement_save`-- ponen la capa con la ruta, el documento o el fichero de donde sale.

Límites declarados: la norma sabe que la entrada existe y tiene cuerpo, no que sea cierta ni que resuma bien la nota; las notas que ya existían se informan para subirlas, nunca se rechazan, y `vault_write` no gana ninguna puerta nueva.

El criterio de "contenido real" es el de AP-11 y el del núcleo (`vault.kernel.contenido`): las mismas líneas y las mismas palabras. Los umbrales sí difieren y a propósito --la puerta bloquea la nota vacía, esta mide el nivel de una nota que ya existe--, pero las dos medidas no pueden divergir sobre qué es contenido (AP-57).

### AP-80: Arista de grafo sin sello epistémico ni confianza

- **Severidad:** medium
- **Enforcement:** guard
- **Detectado por:** sin detector declarado

Mezclar enlaces verificados en disco (`wiki_link`, `implements`, `supersedes`) con relaciones inferidas por heurística (`shared_tag`, `same_section`, `mentions`) o sugerencias ambiguas sin distinguir su origen lleva al agente a tratar conjeturas como hechos (AP-45). Cada arista consolidada en `99_Index/graph.json`, `graph-enriched.json` y `vault_subgraph` debe declarar `epistemic` en el vocabulario cerrado `('EXTRACTED', 'INFERRED', 'AMBIGUOUS')` y `confidence` en `[0.0, 1.0]`.

**Prevención:** Consolidar toda arista a través del dueño único `vault.grafo.aristas.consolidar_aristas` / `clasificar_arista_epistemica` y proyectar `stats.epistemic` desde `vault.grafo.refresco.ensamblar_grafo`.

### AP-81: Saturación de contexto sin presupuesto ni offloading a puntero

- **Severidad:** high
- **Enforcement:** guard
- **Detectado por:** sin detector declarado

Tratar la ventana de contexto de un agente LLM como un registro ilimitado en lugar de un presupuesto finito provoca que salidas masivas de terminal, lecturas completas y estructuras sin tope entierren las reglas críticas y colapsen la sesión tras 15-20 turnos. Toda consulta empaquetada respeta `budget_tokens` (`vault_context_pack`) y toda observación pesada se externaliza bajo `00_System/context-offload/` a un puntero compacto (~15 tokens) respetando `HARD_CAPS_CONTEXTO` (Modo A Harness Nativo y Modo B Standalone CLI/MCP).

**Prevención:** Usar `vault_context_pack --budget` y las primitivas `vault.kernel.presupuesto_contexto.evaluar_presion_contexto` / `offload_texto_a_puntero` respetando `HARD_CAPS_CONTEXTO` y contención AP-36.

### AP-82: Recurso adquirido sin Dispose/RAII, lease ni cierre ordenado

- **Severidad:** high
- **Enforcement:** guard
- **Detectado por:** sin detector declarado

Adquirir recursos escasos (archivos, locks, timers, subprocesos o temporales) sin un dueño de liberación determinista en orden LIFO e idempotente produce fugas de handles, bloqueos huérfanos y cierres sucios ante excepciones o señales `SIGTERM`/`SIGINT`. En los procesos internos del toolkit, toda composición de recursos usa `GestorDispose` (o `with`/`ExitStack`), leases renovables (`LeaseHeartbeat`) y `instalar_cierre_ordenado` sin ocultar la excepción original (AP-51).

**Prevención:** Envolver recursos en `vault.kernel.ciclo_ejecucion.GestorDispose`, renovar concesiones con `LeaseHeartbeat` y registrar cierre ordenado con `instalar_cierre_ordenado`.

### AP-83: Orquestación o lote sin DAG acíclico, compensación Saga ni checkpoint

- **Severidad:** high
- **Enforcement:** guard
- **Detectado por:** sin detector declarado

Ejecutar pipelines de múltiples pasos con un orden lineal implícito o aplicar lotes destructivos sin punto de compensación ni checkpoints deja el repositorio o el vault en estados intermedios inconsistentes tras un fallo parcial. Los pipelines internos del estándar declaran su DAG explícito validado con `graphlib.TopologicalSorter` (`vault_fix_all.DEPENDENCIAS_PASOS`) y las primitivas de lote usan `SagaPreSha` y `CheckpointLog` en `00_System/` (AP-36).

**Prevención:** Validar el orden de pasos mediante `vault_fix_all.orden_topologico_pasos` (`TopologicalSorter`) y respaldar lotes críticos con `vault.kernel.ciclo_ejecucion.SagaPreSha` y `CheckpointLog`.

### CN-01: Kebab-case filenames -- nombres de archivo en minúsculas con guiones

- **Severidad:** high
- **Enforcement:** guard
- **Detectado por:** vault_audit

Los archivos .md del vault deben usar kebab-case: minúsculas, palabras separadas por guiones, sin espacios ni caracteres especiales. vault_write aplica slugify() automáticamente al título para generar el filename. Ej: 'ADR-001 Auth Decision' → adr-001-auth-decision.md.

**Prevención:** Siempre usar vault_write para crear notas. Nunca crear archivos .md directamente.

### CN-02: Numbered folder structure -- secciones numeradas como únicos destinos

- **Severidad:** high
- **Enforcement:** guard+audit
- **Detectado por:** vault_section_index, vault_norms

Solo las secciones numeradas del registro canónico (vault_registry.SECTIONS, fuente de verdad única -- PAT-1) son destinos válidos para notas. Crear carpetas ad-hoc o escribir en la raíz viola este estándar (ver AP-15). NO duplicar la lista aquí: consultarla con vault_folder_registry o vault_registry. Desde v41.2 un vault puede declarar secciones propias NN_Nombre en 00_System/secciones.json con vault_section (números libres del registro, vault_registry.NUMEROS_PROPIOS); declaradas cuentan como sección para el contrato de nota, el audit y los índices. Lo que no se declara sigue siendo CN-02.

**Prevención:** Elegir la sección más apropiada del vocabulario estándar. AP-15 para raíz del vault.

### CN-03: Standard status vocabulary -- vocabulario canónico de meta.status

- **Severidad:** low
- **Enforcement:** audit
- **Detectado por:** vault_norms

El campo meta.status (o status en frontmatter) debe usar solo valores de vault_norms.STATUS_VOCAB (fuente única, v38 -- unifica el vocabulario CN-03 original con el ciclo de vida del spec §status): planned | draft | in-progress | reviewed | approved | implemented | verified | deprecated | obsolete | archived | stub | template. Valores fuera del vocabulario rompen filtros de vault_list y vault_audit.

**Prevención:** Usar solo valores de STATUS_VOCAB. vault_norms --audit los valida (CN-03).

### CN-04: Note opens with its title -- la nota abre con su título como H1

- **Severidad:** low
- **Enforcement:** guard
- **Detectado por:** vault_audit

El cuerpo de una nota empieza con su título como encabezado H1. Hasta v40.34 `vault_write`, `vault_knowledge_save` y `vault_ai_decision` lo dejaban solo en el frontmatter, y la nota abierta fuera de Obsidian --un editor de texto, un visor de Markdown, un diff-- empezaba en la primera frase o en una línea de metadatos sin decir qué era. El vault tiene que seguir siendo legible sin la herramienta que lo generó.

**Prevención:** Escribir por las tools: `vault.kernel.contenido.con_titulo` antepone el H1 y respeta uno que ya venga.

### CN-05: One body, one owner -- un cuerpo, un dueño

- **Severidad:** medium
- **Enforcement:** guard
- **Detectado por:** sin detector declarado

Un cuerpo de código tiene un dueño, y ese dueño es el único sitio donde se escribe. Medido el 2026-10-28 sobre `scripts/`, `vault/` y `cli/`: 39 nombres de función definidos en más de un módulo --19 de ellos `slugify`, con 15 sombras puras que delegaban en el dueño sin decirlo-- y un par de definiciones byte a byte idénticas en `vault/kernel/proyectos.py`, donde la segunda tapaba a la primera sin que nada lo dijera. Un cuerpo copiado es una promesa de que las dos copias se portan igual; esa promesa se rompe sola, sin ruido, en cuanto una de las dos cambia. Por eso la norma no se conforma con "no escribas el mismo cuerpo dos veces": nombra al dueño, y el guard mide lo que ya está copiado para que la deuda se vea y no se herede.

**Prevención:** Buscar el dueño antes de escribir: si el cuerpo existe, se importa; si no, se escribe en el dueño y se llama desde donde haga falta. `vault_clones` mide por AST lo que se cuela, y los duplicados que no se pueden fusionar --porque fusionarlos cruzaría una frontera de contexto o crearía un módulo para un solo uso-- se declaran con su motivo escrito en una baseline que solo encoge.

### PAT-1: Canonical source anchoring

- **Severidad:** N/A
- **Enforcement:** recommended
- **Detectado por:** vault_audit

Un dominio = una nota canónica rica. Todas las referencias desde otros contextos son [[wiki-links]] a esa nota canónica, nunca copias del contenido.

**Prevención:** N/A -- es el patrón correcto. Aplicar siempre al crear documentación.

### PAT-10: Taxonomía de operaciones de lógica de negocio y catálogo oficial de patrones

- **Severidad:** N/A
- **Enforcement:** recommended
- **Detectado por:** vault_code_query, vault_pattern_list

Todo escaneo de capacidades, flujos y patrones sobre un repositorio (propio o de terceros) clasifica cada capacidad en las ocho operaciones universales de lógica de negocio (`auth`, `rule`, `lifecycle`, `workflow`, `transform`, `event`, `integration`, `query` -- o `unclassified` si falta evidencia verificable, AP-45), sin acoplar el estándar a un dominio concreto como ERP. Al mismo tiempo, cualquier patrón de diseño, arquitectura, concurrencia o resiliencia detectado o registrado debe usar su nombre oficial reconocido en la industria (GoF, Fowler PoEAA, Evans DDD, Hohpe EIP, Cockburn, Richards & Ford, Nygard) desde el catálogo canónico único (`patrones_diseno.CATALOGO_PATRONES`).

**Prevención:** N/A -- es el patrón correcto. Un tercero o agente comprende la lógica de negocio de un proyecto por operaciones universales y nombres de patrón estándar sin ruido de normas internas del mantenedor ni nombres inventados.

### PAT-11: Navegación Grafo primero y análisis estructural compacto

- **Severidad:** N/A
- **Enforcement:** recommended
- **Detectado por:** vault_subgraph, vault_graph, vault_preferences

Antes de lanzar búsquedas amplias sobre decenas de archivos crudos quemando ventana de contexto, el agente consulta el reporte estructural compacto (`vault_subgraph --report`: God Nodes, comunidades y puentes), explica nodos clave (`--explain`) o traza rutas mínimas (`--path A B`). `vault_preferences --adapters` publica la directiva 'Grafo primero' en los adaptadores generados para clientes externos.

**Prevención:** N/A -- es el patrón correcto. Reduce el consumo de tokens de exploración manteniendo 100 % ejecución local en Python stdlib sin BD ni embeddings.

### PAT-12: Forma documental con presupuesto

- **Severidad:** N/A
- **Enforcement:** recommended
- **Detectado por:** vault_write, vault_audit

Toda nota documental que un agente escribe puede declarar su forma (`document_shape`) entre las del dueno (`vault.kernel.redaccion.ESPECIFICACIONES_FORMA`), y cada forma lleva un presupuesto de lineas y palabras min/nominal/max calibrado con percentiles del corpus de notas reales -p50 nominal, p75-p90 techo-, no a ojo. La forma exige secciones concretas (alcance, hallazgos, evidencia...), estampa vocabulario epistemico y da al escritor un molde verificable en vez de una pagina en blanco.

**Prevención:** El presupuesto se calibra contra el corpus y vive en su dueno (`redaccion.py`); ninguna tool lo duplica ni lo copia a mano. La entrega del veredicto es `shape_review`, no un error: quien escribe decide si completa las secciones recomendadas o elige una forma mas corta. Consistente con PAT-9 en el criterio (presupuesto medido, no intuicion) y distinto en la frontera de mutacion: el esquema generado tiene maximo duro porque lo escribe una tool; la nota documental informa porque escribe un agente con criterio.

### PAT-2: Stub enrichment gradient

- **Severidad:** N/A
- **Enforcement:** recommended
- **Detectado por:** vault_graph_fix, vault_audit

Un stub con ≥3 líneas reales se enriquece progresivamente en cada sesión que lo toca. La eliminación solo aplica a skeletons (AP-11) y deceptive skeletons (AP-20).

**Prevención:** N/A -- es el patrón correcto.

### PAT-3: Duplicate chain resolution

- **Severidad:** N/A
- **Enforcement:** recommended
- **Detectado por:** vault_audit, vault_change_log, vault_write

Algoritmo estándar para resolver duplicados: identificar canónica (más backlinks, más contenido, ubicación más apropiada) → change_log --action deleted → mover a 10_Migrated/ → actualizar wiki-links rotos → verificar con vault_audit.

**Prevención:** N/A -- es el algoritmo de resolución.

### PAT-4: Phased audit execution

- **Severidad:** N/A
- **Enforcement:** recommended
- **Detectado por:** vault_drift_detect, vault_audit, vault_write, vault_change_log

Las auditorías masivas se ejecutan en 4 fases atómicas: 1-Snapshot (vault_drift_detect --mode snapshot), 2-Detección (vault_audit), 3-Resolución (vault_write, vault_change_log), 4-Verificación (vault_drift_detect --mode report).

**Prevención:** N/A -- es el protocolo de auditoría.

### PAT-5: Frontmatter as provenance chain

- **Severidad:** N/A
- **Enforcement:** recommended
- **Detectado por:** vault_write, vault_audit

Los campos id + createdAt + updatedAt + agent + migratedFrom (si aplica) forman una cadena de custodia completa. Sin esta cadena es imposible auditar de dónde vino un dato o qué agente lo introdujo.

**Prevención:** N/A -- vault_write genera estos campos automáticamente.

### PAT-6: Semantic graph enrichment -- enriquecimiento periodico del grafo

- **Severidad:** N/A
- **Enforcement:** recommended
- **Detectado por:** vault_graph_merge, vault_audit

Ejecutar vault_graph --typed al final de cada sesion productiva para generar graph-enriched.json con predicates semanticos unificados. El grafo enriquecido combina wiki-links, entity relations y code relations en un solo grafo consultable con filtros por predicate, cardinalidad y tipo de nodo. Esto habilita busquedas de conocimiento semanticas y analisis de impacto con tipos.

**Prevención:** N/A -- es el patron correcto. Agregar vault_graph --typed al session protocol como paso automatico antes de vault_audit.

### PAT-7: Desacuerdo legítimo declarado -- contradicts entre notas

- **Severidad:** N/A
- **Enforcement:** recommended
- **Detectado por:** vault_fuente_unica, vault_context_pack

Cuando dos notas sostienen cosas incompatibles y el desacuerdo es legítimo, una de ellas lo declara en su frontmatter con el predicado de la ontología `contradicts` (`contradicts: ["[[otra-nota]]"]`). `vault_fuente_unica` deja de contar ese conflicto como deuda AP-05 y lo publica en `declared_disagreements`, y `vault_context_pack` entrega los dos lados cuando selecciona uno, con `disagrees_with`. Es la respuesta de la LLM Wiki de Karpathy a las contradicciones: el lint las señala, y las que son reales se conservan como tales en vez de resolverse eligiendo un ganador.

**Prevención:** N/A -- es el patrón correcto. No añade un valor de `status`: el vocabulario es cerrado y el desacuerdo es una relación entre dos notas, no un estado de una.

### PAT-8: Respuesta compilada en el wiki

- **Severidad:** N/A
- **Enforcement:** recommended
- **Detectado por:** vault_ingest

Una respuesta que sintetiza varias notas y valdrá en otra sesión se guarda como página del vault en vez de perderse con la conversación. Es la consulta de la LLM Wiki de Karpathy: las buenas respuestas vuelven al wiki con sus citas. `vault_ingest --desde-pack` la escribe como un solo borrador que cita en `related:` y en el cuerpo las notas del paquete de `vault_context_pack` del que salió.

**Prevención:** N/A -- es el patrón correcto. La síntesis nace en `draft` y con integridad baja: no vale como conocimiento revisado hasta que una persona la revise. Un paquete que no incluye ninguna nota del vault se rechaza: una síntesis sin fuentes no es una página del wiki.

### PAT-9: Esquema del agente generado

- **Severidad:** N/A
- **Enforcement:** recommended
- **Detectado por:** vault_preferences, vault_doc_counts

El fichero que un agente lee en cada tarea --`AGENTS.md`, `CLAUDE.md`…-- se genera desde los registros del vault y no se escribe a mano: el mapa de carpetas, la regla de nombres (CN-01), dónde viven las decisiones, el comando de pruebas que el dueño declara y el protocolo de sesión. Es la capa de esquema de la LLM Wiki de Karpathy, y el AGENTS.md corto que dice dónde viven las decisiones de Torti Code. Tiene un presupuesto de líneas: un esquema largo se lee en diagonal. En este repo, `AGENTS.md` y `CLAUDE.md` son manuales y el mismo presupuesto se mide sobre ellos: el detalle va a documentos enlazados.

**Prevención:** N/A -- es el patrón correcto. Lo que crece con el vault --las preferencias del dueño-- se recorta apuntando a la lista completa; si la parte derivada sola no cabe, se acorta el registro que la produce, no el presupuesto. En el repo, lo que no cabe en el contrato raíz se mueve a un documento enlazado con su dueño y su fecha. El adaptador es entrega, no enforcing: la política se aplica en la frontera de mutación.

### SP-01: Delete protocol -- change_log obligatorio antes de eliminar

- **Severidad:** critical
- **Enforcement:** audit
- **Detectado por:** vault_norms

Antes de eliminar cualquier nota del vault, el agente DEBE llamar: vault_change_log --action deleted --path <nota> --reason <motivo>. Sin este registro, la nota desaparece sin rastro auditado.

**Prevención:** Regla de gobernanza: verificar en .change-log.jsonl antes de delete. Si no hay entrada → llamar vault_change_log primero, luego eliminar.

### SP-02: Forward-link verification -- buscar antes de linkar

- **Severidad:** high
- **Enforcement:** guard
- **Detectado por:** vault_graph, vault_audit

Antes de escribir [[nombre-nota]] en contenido, verificar que la nota destino ya existe: vault_search(query:'nombre-nota'). Si no hay resultado, escribir en texto plano hasta que la nota exista. vault_write advierte con ghost_links[] (no bloquea) si el target no existe.

**Prevención:** vault_search() antes de cada [[wiki-link]] nuevo. No crear links especulativos.

### SP-03: Session snapshot pattern -- delta antes de operaciones masivas

- **Severidad:** medium
- **Enforcement:** audit
- **Detectado por:** vault_delta

Antes de cualquier operación masiva (migración, rename en lote, vault_tags --rename múltiple, delete en lote), capturar snapshot con vault_delta --snapshot. Permite detectar regresiones y calcular impacto real de la operación.

**Prevención:** PAT-4 (phased audit): snapshot → operación → vault_audit() → comparar score. vault_delta --snapshot antes de cada sesión con cambios masivos.

### SP-04: Sesión MCP por HTTP sin credencial -- cualquier proceso local la abre

- **Severidad:** critical
- **Enforcement:** guard
- **Detectado por:** sin detector declarado

El transporte HTTP/SSE del servidor MCP acepta sesiones sin token, responde con CORS abierto o atiende un `Host` que no es el suyo. Escuchar en 127.0.0.1 no lo impide: el navegador del usuario también vive ahí, y una página cualquiera podía abrir `/sse`, leer el `sessionId` e invocar `vault_delete` por `/message`. Desde v41.3 alcanza a todo servicio HTTP local del toolkit: `vault_token_service` tampoco pedía credencial, y un formulario de cualquier página podía hacerle `POST /stop` o leer un flujo con el texto del prompt guardado.

**Prevención:** Token por `VAULT_MCP_TOKEN` o generado al arrancar (default cerrado), comparado en tiempo constante; `Origin` presente → 403; `Host` distinto de 127.0.0.1/localhost → 403 (DNS rebinding); sin CORS; cada respuesta solo a su sesión. stdio no abre puerto y no cambia. Lo ejerce `tests/test_mcp_http_seguridad.py` contra el servidor real, y `vault_produccion` (puerta 21) falla si la promesa `superficie_expuesta` se queda sin ese ejecutor. El servicio de tokens aplica las mismas tres comprobaciones con `VAULT_TOKEN_SERVICE_TOKEN` o un token generado que deja en el vault, junto al fichero de puerto, para su cliente; lo ejerce `tests/test_token_service_seguridad.py`.

### SP-05: Separación Ejecutor-Curador y trazabilidad de banderas en la Fábrica de Conocimiento

- **Severidad:** high
- **Enforcement:** guard
- **Detectado por:** sin detector declarado

Un agente ejecutor que edita directamente el conocimiento canónico (`03_Decisions/`, `07_Knowledge/`, `08_Runbooks/`, `17_Preferences/`) durante una tarea en caliente introduce deriva, contradicciones silenciosas y vector de envenenamiento. SP-05 formaliza el circuito cerrado Ejecutor → Bandera (`00_System/.flags.jsonl`, `FLAG-NNN` con `scan_poison`) → Curador batch (`vault_propagate --curate-plan/--curate-apply`, estampado de `source_flags`/`trace_ref`, `PAT-7` para desacuerdos y reporte en `19_Audits/curation/`).

**Prevención:** Asignar `VAULT_MCP_ROL=ejecutor` (stdio) o `VAULT_MCP_TOKENS=ejecutor:<t>` (HTTP/SSE) a agentes ejecutores: solo acceden a herramientas `lector` y señales acotadas (`vault_ronda`, `vault_log_error`). Levantar señales con `vault_ronda --flag` (pre-vuelo `scan_poison` obligatorio) y curar en lote bajo perfil `operador` con `vault_propagate --curate-plan` / `--curate-apply` / `--mark-contradicts`.

### SP-06: Madurez progresiva XP y disciplina Augmented Coding (opt-in)

- **Severidad:** high
- **Enforcement:** guard
- **Detectado por:** sin detector declarado

Adoptar velocidad de generación asistida por LLM sin progresión de prácticas XP (holgura explícita, TDD rojo-verde-refactor, iteraciones pequeñas con revisión humana) convierte la IA en un multiplicador de deuda técnica y regresiones. SP-06 activa de forma opt-in `xp_level: 1..4` en `00_System/reglas.json` (validación O(1) fail-closed): Nivel 1 habilita clasificación `buffer: critical|optional` en requisitos; Nivel 2 bloquea pasar requisitos a `implemented`/`verified` sin evidencia `test_result: pass` en `15_Tests/` y escala `NO_TESTS_TOUCHED` a `blocker` en `vault_code_review`; Nivel 3 avisa ante diffs monolíticos y exige revisor humano válido (`AP-64`); Nivel 4 exige `xp_prerequisites` verificados (`tdd_pass: true`, `human_pair_review: true`).

**Prevención:** Declarar `xp_level` (1..4) en `00_System/reglas.json` solo cuando el proyecto adopta progresivamente XP; clasificar historias con `vault_requirement_save --buffer critical|optional`; registrar evidencia de tests en `15_Tests/` antes de cerrar requisitos; revisar diffs incrementales con `vault_code_review --reviewer <persona>` y emitir cláusula compacta en adaptadores con `vault_preferences --adapters`.

### SP-07: Compactación adaptativa en 5 umbrales y recordatorios JIT por eventos

- **Severidad:** medium
- **Enforcement:** guard
- **Detectado por:** sin detector declarado

Esperar a que la ventana se llene al 100% para resumir 'todo o nada' y confiar únicamente en el system prompt inicial tras 15-20 llamadas degrada al agente en sesiones largas. SP-07 aplica una escalera progresiva en 5 umbrales (`70%` telemetría, `80%` enmascarado a punteros ~15 tokens, `85%` poda rápida sin LLM, `90%` enmascarado agresivo, `99%` volcado íntegro + compactación preservando turnos recientes) e inyecta recordatorios breves disparados por eventos (`tool_error`, `consecutive_reads >= 5`, `post_code_edit`) con `role='user'` en Harness Nativo y en `vault_says` en Standalone.

**Prevención:** Invocar `vault.kernel.presupuesto_contexto.compactar_observaciones` y `evaluar_triggers_jit` en cada turno del harness o vía `vault_context_pack` y `vault_voice`.

---

## EN

Total registered norms: 107 (AP 83, CN 5, PAT 12, SP 7)

### AP-01: Documentación alucinada

- **Severity:** high
- **Enforcement:** audit
- **Detected by:** vault_drift_detect

Documentar herramientas, endpoints, funciones o comportamientos que no existen en el código real. El agente genera información convincente pero incorrecta.

**Prevention:** Verificar existencia real antes de documentar. vault_read + grep sobre el código fuente.

### AP-02: Proliferación de versiones del mismo documento

- **Severity:** high
- **Enforcement:** audit
- **Detected by:** vault_audit

Múltiples notas describiendo la misma entidad: status-v1.md, status-v2.md, status-final.md, status-final2.md. Variantes: same-folder (AP-02), cross-folder (AP-18), canonical-shadow (AP-17).

**Prevention:** Una nota por entidad. Usar .history/ para versiones anteriores (vault_write lo gestiona automáticamente).

### AP-03: Stubs sin política de expansión

- **Severity:** medium
- **Enforcement:** audit
- **Detected by:** vault_audit

Nota con contenido real pero incompleto (≥3 líneas reales) sin fecha de expansión. Distinción con AP-11: AP-03 tiene información útil, AP-11 no tiene ningún contenido real.

**Prevention:** Agregar meta: {status: stub, expand_by: YYYY-MM-DD} al crear stubs. Enriquecer en cada sesión.

### AP-04: Features aspiracionales documentadas como implementadas

- **Severity:** high
- **Enforcement:** audit
- **Detected by:** sin detector -- Ninguna tool la detecta. `vault_drift_detect` compara hashes y git; distinguir "lo describe en presente" de "ya está deployado" exige leer el cuerpo de la nota contra el estado real, que hoy no hace nadie. Probado en v41.3 al reformular AP-01: la única señal decidible --la nota declara en `files:` un fichero que no está en el repo-- ya sale como AP-01 en `codigo_inexistente`, y lo que separa las dos normas es la intención (planeada frente a inventada), que no está escrita en ningún campo. Nombrarla AP-04 también sería contar el mismo hallazgo dos veces con un criterio adivinado. La hipótesis de que la intención quedara escrita en la **historia** del `status` --una nota entregada que en git tuvo antes un estado planificado-- se midió el 2026-10-09 contra la copia de /ans, la única con git, normalizando con `normalize_status`: 12 notas entregadas, las 12 con historia, ninguna con un estado previo de la clase planificada. Señal nula: queda descubierta por eso, no por no haberla probado.

Documentar comportamientos futuros o planeados como si ya existieran. Confunde al agente sobre el estado real del sistema.

**Prevention:** Usar status: planned/in-progress/implemented. Nunca describir en presente algo que no está deployado.

### AP-05: Múltiples fuentes de verdad para el mismo dato

- **Severity:** critical
- **Enforcement:** audit
- **Detected by:** vault_fuente_unica

El mismo dato (IP, URL, versión, configuración) aparece en múltiples notas con valores inconsistentes. Causa decisiones del agente basadas en datos erróneos.

**Prevention:** PAT-1 (canonical source anchoring): una nota canónica por dato, las demás hacen [[wiki-link]] a ella.

### AP-06: Templates sin instancias reales

- **Severity:** low
- **Enforcement:** audit
- **Detected by:** vault_norms

Archivos de template (SLOs, métricas, alertas, ADRs) que existen en el vault pero nunca se han instanciado con datos reales.

**Prevention:** Si un template no tiene instancias en 30 días, moverlo a 10_Migrated/ o eliminarlo.

### AP-07: ADRs incompletos

- **Severity:** medium
- **Enforcement:** guard+audit
- **Detected by:** vault_norms

ADRs (Architecture Decision Records) sin secciones Contexto, Decisión y Consecuencias. Un ADR sin estas secciones no aporta valor de auditoría. Opciones evaluadas se recomienda y no se exige desde v41.3: medido contra un vault ajeno (regla 7), ocho de diez ADR reales registran el porqué sin esa sección. El criterio tiene dueño en `vault.kernel.contenido` (`es_adr`, `secciones_adr_faltantes`) y lo leen el scan y la auditoría. Desde v41.27 es también guard: el dueño de la escritura (`vault_io.atomic_write_text`) rechaza la escritura que deja un ADR en estado cerrado o terminal sin sus secciones, con la plantilla en la pista. Un borrador y una nota que no es ADR no se tocan, y una nota que ya existía no se toca hasta que se reescribe su cuerpo o se cierra: cambiar solo su frontmatter (`superseded_by`) sigue abierto.

**Prevention:** Escribir el ADR desde `vault.kernel.contenido.plantilla_adr()` (Contexto, Opciones, Decisión, Consecuencias), la misma que propone la guía de vault_audit, con el frontmatter de `meta_adr()` (`type: adr`, `status: draft`).

### AP-08: Documentación anclada a versiones obsoletas

- **Severity:** medium
- **Enforcement:** audit
- **Detected by:** vault_drift_detect

Notas que mencionan versiones específicas de librerías, APIs o protocolos que ya fueron actualizadas, sin indicar que el contenido puede estar desactualizado.

**Prevention:** Declarar en `files:` los ficheros que la nota documenta y pasar `vault_drift_detect --mode vigencia` al cerrar la sesión. Quien comprueba que una nota sigue siendo cierta sin cambiarla lo deja en `revisado_en:` (contrato v41), que cuenta como acompañar al cambio. Agregar campo version_pinned al frontmatter con la versión referenciada.

### AP-09: Runbooks fuera de estructura

- **Severity:** medium
- **Enforcement:** audit
- **Detected by:** vault_norms

Procedimientos operativos guardados en carpetas genéricas (07_Knowledge/, 01_Projects/) en lugar de 08_Runbooks/. Dificulta la localización en incidentes.

**Prevention:** Todo runbook va en 08_Runbooks/{proyecto}/. vault_migrate_docs para moverlos.

### AP-10: Migración sin plan de rollback

- **Severity:** high
- **Enforcement:** audit
- **Detected by:** vault_norms

Ejecutar vault_migrate_docs sin tener vault_migrate_rollback disponible o sin snapshot previo. Si la migración introduce errores, no hay manera de revertir.

**Prevention:** PAT-4 (phased audit): siempre snapshot → migrate → verify → rollback si falla.

### AP-11: Skeleton files -- frontmatter válido, contenido vacío

- **Severity:** critical
- **Enforcement:** guard
- **Detected by:** vault_norms, vault_audit

Nota creada con frontmatter correcto pero cuerpo vacío o solo con TODO/placeholders. El agente indexa la nota pero no recibe información útil de ella. Su caso extremo es el fichero `.md` de 0 bytes: no tiene ni frontmatter ni cuerpo, es un residuo y no una nota; se elimina o se escribe, no se cuarentena. Distinción con AP-03: AP-11 = 0 líneas reales; AP-03 = ≥3 líneas reales pero incompleto.

**Prevention:** vault_write exige ≥3 líneas y ≥10 palabras de contenido real (00_System exempt). No crear notas que no estén listas; no dejar ficheros de 0 bytes en el vault.

El criterio de "contenido real" tiene un dueño: `vault.kernel.contenido` (`lineas_reales` y `palabras_reales`), el mismo que mide la profundidad de AP-79. Los umbrales son distintos y a propósito: esta puerta bloquea la nota que no dice nada; AP-79 informa del nivel de la nota que ya existe. Lo que no puede ser es que las dos medidas diverjan sobre qué es contenido (AP-57). El guard solo mide el cuerpo que se escribe: actualizar el frontmatter de una nota existente no vuelve a exigir su cuerpo.

### AP-12: Frontmatter inconsistente entre notas del mismo tipo

- **Severity:** high
- **Enforcement:** audit
- **Detected by:** vault_validate

Notas del mismo tipo con campos faltantes, tipos mezclados (timestamp con/sin comillas, migratedFrom relativo vs absoluto). Rompe vault_list, búsquedas y deduplicación.

**Prevention:** vault_write como único punto de creación; nunca editar frontmatter manualmente.

### AP-13: Timestamps inválidos o incompletos en frontmatter

- **Severity:** high
- **Enforcement:** audit
- **Detected by:** vault_norms

Timestamps solo con fecha (2026-05-07), con '...' literal, sin zona horaria o en formato no ISO 8601. vault_diff y vault_timeline no pueden ordenar versiones.

**Prevention:** vault_write genera timestamps con datetime.now(timezone.utc).isoformat() automáticamente.

### AP-14: Wiki-links rotos o vacíos

- **Severity:** critical
- **Enforcement:** guard+audit
- **Detected by:** vault_audit, vault_graph

El wiki-link tiene un destino escrito que no resuelve a ninguna nota: ni por nombre de fichero, ni por sufijo de ruta, ni por aliases:. La nota destino se renombró o se borró, o nunca existió. El agente sigue links que no llevan a nada. No son AP-14 el [[]] vacío (AP-22), los corchetes desbalanceados (AP-24) ni el [[carpeta/nota]] que resuelve (si la carpeta sobra, o el nombre resuelve a varias notas, es AP-21).

**Prevention:** Al escribir, SP-02: buscar el destino antes de linkar. Al mover o renombrar, vault_move reescribe los enlaces entrantes [[nota]] y [[carpeta/nota]]. Lo que quede roto lo reportan vault_graph y vault_audit.

### AP-15: Archivos externos depositados en la raíz del vault

- **Severity:** high
- **Enforcement:** guard+audit
- **Detected by:** vault_norms

Archivos .md colocados directamente en vault-{nombre}/ en lugar de en secciones numeradas. vault_graph parsea sus [[wiki-links]] como broken links reales del proyecto.

**Prevention:** vault_write y vault_move no aceptan la raíz como destino (vault_registry.motivo_de_destino_invalido) y vault_section_index rechaza un --folder en la raíz; vault_norms --audit lista los ficheros sueltos. Las secciones válidas las dice el registro (vault_section --list), no esta línea. El toolkit y el estándar viven fuera del vault, como hermanos de su carpeta.

### AP-16: Sin identificador de agente en frontmatter

- **Severity:** medium
- **Enforcement:** audit
- **Detected by:** vault_audit

Nota sin campo agent: en el frontmatter. Sin este campo es imposible auditar qué agente creó o modificó la nota (PAT-5: frontmatter as provenance chain).

**Prevention:** vault_write escribe agent: desde --agent o, si falta, desde VAULT_AGENT; sin ninguno de los dos bloquea con missing_agent antes de escribir (las notas de 00_System/ quedan exentas). Valores estándar: claude, system, human.

### AP-17: Canonical-shadow duplication

- **Severity:** medium
- **Enforcement:** audit
- **Detected by:** vault_audit

Par de notas con SequenceMatcher ratio ≥ 0.85 en títulos. Típicamente una nota thin creada cuando ya existía la canónica rica. Penalización vault_audit: −2 por par. Desde v41.3 también la identidad declarada: un `aliases:` que es el nombre de fichero o el alias de otra nota, o el mismo conjunto de `files:`.

**Prevention:** PAT-3: buscar con vault_search() antes de crear. Si existe una nota similar, enriquecer en lugar de crear. Si ya existen las dos, vault_supersede anota superseded_by en la que no manda, sin borrarla.

### AP-18: Cross-folder content duplication

- **Severity:** high
- **Enforcement:** audit
- **Detected by:** vault_audit

Mismo contenido byte-idéntico (MD5) en carpetas distintas. Penalización vault_audit: −3 por par.

**Prevention:** PAT-1: una nota canónica, las demás hacen [[wiki-link]]. Usar vault_change_log --action deleted antes de borrar.

### AP-19: Shadow indexing

- **Severity:** medium
- **Enforcement:** audit
- **Detected by:** vault_norms

Índices de sección creados manualmente, duplicando lo que vault_section_index genera automáticamente. Los índices manuales rotan en AP-02 con el tiempo.

**Prevention:** vault_section_index es la única herramienta para índices. No editar index.md manualmente.

### AP-20: Deceptive skeleton (empty-list)

- **Severity:** critical
- **Enforcement:** guard
- **Detected by:** sin detector declarado

Nota que pasa el content gate de 3 líneas porque tiene bullets, pero >50% de los bullets están vacíos (- , - [ ], - []). Variante de AP-11 que evade el guard básico.

**Prevention:** vault_write rechaza si empty_bullets/total_bullets > 0.5. Completar los bullets antes de guardar.

### AP-21: Path-anchored wiki-links

- **Severity:** critical
- **Enforcement:** guard+audit
- **Detected by:** vault_audit

[[carpeta/nota]] cuando la carpeta no fija la identidad: la ruta no resuelve, o sobra porque el nombre ya es único. Con dos notas del mismo nombre la ruta más corta que desambigua es legítima.

**Prevention:** [[stem]] si el nombre es único; si se repite, la ruta más corta que resuelve a una sola nota (vault_lib.destino_mas_corto).

### AP-22: Wiki-link vacío -- [[]] sin destino

- **Severity:** medium
- **Enforcement:** guard+audit
- **Detected by:** vault_audit, vault_fix_brackets

Wiki-link vacío: `[[]]` o `[[ ]]` sin destino, fuera de bloques de código. No hay información que perder, así que la reparación es eliminarlo. vault_write bloquea (hard stop). El aviso ghost_links[] por un destino que no existe no es de esta norma sino de SP-02.

**Prevention:** Nunca escribir [[]] vacíos: lo que aún no tiene nota destino se escribe en texto plano (SP-02). vault_fix_brackets --only empty elimina los que ya están.

### AP-23: Note complexity ceiling -- nota demasiado larga

- **Severity:** medium
- **Enforcement:** audit
- **Detected by:** vault_write, vault_norms

Una nota con más de 500 líneas de contenido real se vuelve difícil de mantener y consume excesivo contexto del LLM. Debe dividirse en sub-notas canónicas interconectadas con [[wiki-links]] desde la nota original.

**Prevention:** Al superar 500 líneas, crear sub-notas en la misma carpeta y reemplazar la sección con [[sub-nota|título]]. La nota original actúa como índice/resumen.

### AP-24: Bracket imbalance -- corchetes sin pareja, anidados o invertidos

- **Severity:** high
- **Enforcement:** guard+audit
- **Detected by:** vault_audit, vault_fix_brackets

Wiki-links malformados por desbalance de corchetes. Tres variantes: (1) apertura sin cierre ([[nota sin ]]), (2) cierre sin apertura (]] sin [[), (3) anidamiento incorrecto ([[[[nota]]]] o [[nota]]]]). En Obsidian el link se renderiza como texto literal, no como enlace navegable. Rompe la trazabilidad y produce falsos negativos en vault_audit (brokenLinks).

**Prevention:** Usar siempre el formato [[stem]] o [[stem|alias]]. Validar balance con vault_fix_brackets --apply antes de commit. El content_gate de vault_write rechaza contenido con bracket imbalance.

### AP-25: Mermaid diagram syntax errors -- nodos/tipos no definidos

- **Severity:** medium
- **Enforcement:** audit
- **Detected by:** vault_audit, vault_mermaid_check

Diagramas Mermaid con sintaxis inválida: tipos de diagrama no reconocidos (unknown_type), nodos referenciados pero no definidos (undefined_node), flechas huérfanas, o sintaxis de etiquetas incorrecta. El diagrama no se renderiza en Obsidian y pierde su valor documental.

**Prevention:** Validar con vault_mermaid_check antes de commit. Usar tipos conocidos (graph TD, flowchart LR, sequenceDiagram, classDiagram, etc.). Asegurar que cada nodo referenciado en una flecha exista como definición previa.

### AP-26: Missing tags -- nota de contenido sin tags

- **Severity:** medium
- **Enforcement:** guard+audit
- **Detected by:** vault_audit

Nota de contenido sin campo `tags` o con la lista vacía. Sin tags la nota es invisible para la búsqueda por facetas y no participa en los edges shared_tag del grafo: queda alcanzable solo por wiki-link directo.

**Prevention:** vault_write rechaza la nota de contenido sin tags (missing_tags; las de índice y las de 00_System están exentas): se pasan con vault_write --tags. vault_ingest y vault_preferences los derivan del origen y la categoría, y vault_frontmatter_completar los completa en notas que ya existen.

### AP-27: Missing type field -- nota sin tipo declarado

- **Severity:** medium
- **Enforcement:** guard+audit
- **Detected by:** vault_audit, vault_validate

Nota sin campo `type`. El tipo es lo que ancla la nota a su sección canónica (CN-02): sin él no se puede verificar la coincidencia type ↔ carpeta que sostiene la dimensión de exactitud (F4).

**Prevention:** vault_write deriva el type de la sección (vault_registry.section_default_type; en una sección propia, el primero de sus tipos declarados) o lo toma de vault_write --meta '{"type": ...}', y rechaza la nota que no tiene de dónde sacarlo. vault_move --type lo cambia al reclasificar, y vault_frontmatter_completar lo completa en notas que ya existen.

### AP-28: Missing frontmatter -- nota sin bloque YAML

- **Severity:** high
- **Enforcement:** audit
- **Detected by:** vault_audit, vault_validate

Nota sin bloque de frontmatter. Es el caso degenerado de AP-26/27/29/30 a la vez: sin frontmatter no hay id, ni agent, ni status, ni CIA, así que la nota queda fuera de toda métrica de calidad y de la cadena de trazabilidad (PAT-5).

**Prevention:** No editar .md a mano (SP-04). Escribir siempre por tool: atomic_write_text garantiza el bloque.

### AP-29: Missing status field -- nota sin estado de ciclo de vida

- **Severity:** medium
- **Enforcement:** audit
- **Detected by:** vault_audit

Nota sin campo `status`. Sin estado no se puede distinguir lo vigente de lo obsoleto, y la nota escapa al vocabulario controlado de CN-03: es la vía por la que contenido derogado sigue leyéndose como vigente.

**Prevention:** Declarar --status dentro de STATUS_VOCAB (12 valores).

### AP-30: Missing CIA classification -- nota sin clasificación de la tríada

- **Severity:** high
- **Enforcement:** audit
- **Detected by:** vault_audit

Nota sin `cia_integrity` / `cia_availability` / `cia_sensitivity`. Sin clasificación CIA la nota no puede endurecer su umbral de actualidad (30d → 15d en critical|high) ni ponderar su peso en el health score: el pilar del estándar queda sin aplicar sobre ella.

**Prevention:** Declarar los tres ejes en la escritura. vault_ingest asigna cia_integrity: low a lo ingerido por no estar verificado.

### AP-31: Grafo sin tipos semanticos -- edges sin predicate explícito

- **Severity:** high
- **Enforcement:** audit
- **Detected by:** vault_audit, vault_graph_merge

Todas las aristas del grafo usan el mismo tipo 'wiki-link' sin distinguir semántica: depends_on, implements, extends, calls, documents, etc. Sin predicates tipados, el analisis de impacto y las busquedas semanticas no pueden filtrar por tipo de relacion. La solucion es mergear las relaciones de entidad (vault_relation_add) y codigo (vault_code_relation) en el grafo para enriquecerlo con predicates.

**Prevention:** Ejecutar vault_graph --typed o vault_graph_merge periodicamente para enriquecer el grafo con predicates. Toda relacion registrada via vault_relation_add o vault_code_relation debe reflejarse en graph-enriched.json.

El onboarding ya contributes las relaciones que el repo declara: registra en `11_Code/.code-index.json` los modulos que documenta y los imports que existen entre ellos, y declara en el registro de entidades que el proyecto es dueno de sus modulos (P3). Con eso, un vault onboardeado nace con aristas semanticas de verdad y no con un esqueleto de modulos sin relacion entre si.

El umbral del ratio (10 % de aristas tipadas) lo cumple un vault cuyo grafo tiene relacion semantica declarada; uno construido solo con wikilinks no puede alcanzarlo declarando una por una, y esa deuda se documenta con su norma en vez de forzarse.

### AP-32: Relaciones tipadas sin predicate valido en la ontologia

- **Severity:** medium
- **Enforcement:** audit
- **Detected by:** vault_graph_merge, vault_audit

Una relacion registrada en entity relations o code relations usa un relationType/type que no existe en vault-ontology.json. Esto produce edges que no pueden interpretarse semanticamente en el grafo enriquecido. Ej: relationType='inherits' cuando el predicate canonico es 'extends'.

**Prevention:** Usar solo predicates del vocabulario canonico en vault-ontology.json. Para entity relations: has_one, has_many, belongs_to, many_to_many, implements, extends, depends_on, uses, calls, owns, aggregates. Para code relations: imports, extends, implements, calls, uses, re-exports, depends_on.

### AP-33: Predicado no canonico -- sinonimo no normalizado

- **Severity:** low
- **Enforcement:** audit
- **Detected by:** vault_graph_merge, vault_audit

Las relaciones de entidad usan `relationType` y las de codigo usan `type` para el mismo concepto semantico. Ademas, predicates que semanticamente son equivalentes deben unificarse: `imports` en codigo ≈ `depends_on` a nivel build-time. La ontologia define el mapeo de sinonimos.

**Prevention:** Al registrar relaciones, usar predicates del vocabulario canonico. La ontologia maneja el mapeo relationType→predicate y type→predicate automaticamente. No requiere accion manual.

### AP-34: Relacion tipada huerfana -- endpoint inexistente en el vault

- **Severity:** high
- **Enforcement:** audit
- **Detected by:** vault_audit, vault_graph_merge

Una relacion tipada (entity o code) referencia un endpoint que no existe como nota en el vault. Ej: relacion `User -- has_many --> Order` donde no existen `User.md` ni `Order.md`. El grafo enriquecido tendra edges hacia nodos fantasma que nunca resolveran.

**Prevention:** SP-02: verificar que los endpoints existan antes de registrar la relacion. Ejecutar vault_search o vault_list para confirmar que las notas referenciadas en fromEntity/toEntity existen en el vault.

### AP-35: Silos de relacion -- sistemas de grafos aislados

- **Severity:** high
- **Enforcement:** audit
- **Detected by:** vault_audit, vault_graph_merge

El vault mantiene tres sistemas de relaciones en silos aislados: (a) wiki-links en graph.json, (b) entity relations en 06_Diagrams/entity/*-relations.json, (c) code relations en 11_Code/.code-index.json. Ninguno de estos sistemas se integra con los otros, produciendo un grafo de conocimiento fragmentado. vault_impact y BFS solo ven wiki-links, ignorando relaciones semanticas ricas registradas en los otros sistemas.

**Prevention:** Ejecutar vault_graph_merge periodicamente (recomendado: cada sesion o cada vez que se registren nuevas relaciones). vault_graph --typed genera graph-enriched.json que unifica los tres sistemas.

### AP-36: Contención e idempotencia -- side-effects fuera del vault o no rastreables

- **Severity:** critical
- **Enforcement:** guard+audit
- **Detected by:** vault_norms

Toda operación de tooling debe: (1) escribir ÚNICAMENTE dentro del vault root (backups, traces, locks, stubs, logs incluidos); (2) ser idempotente -- ejecutarla dos veces no duplica artefactos ni carpetas; (3) dejar sus artefactos indexados o en ubicaciones registradas (vault_registry) para rastreabilidad. Casos históricos: vault-backups escrito en el abuelo del repo, 00_System/99_Index generados fuera del vault por detección de root defectuosa, .bak junto a nodos de contenido.

**Prevention:** Rutas de salida derivadas SIEMPRE de VAULT_ROOT (nunca de __file__ ni cwd). Artefactos de mantenimiento van a 02_Observability/maintenance/ o 00_System/. vault_norms --audit detecta artefactos sueltos y secciones sin índice.

### AP-37: No-op silencioso -- ok: true sin indicador de trabajo

- **Severity:** high
- **Enforcement:** audit
- **Detected by:** vault_noop_audit

Una tool con side effects declarados devuelve ok: true sin exponer ningún campo que distinga 'hice N cosas' de 'no hice nada'. `ok: true` a secas es una afirmación no falsable: ni un test ni un agente pueden detectar que la operación fue vacía. Toda tool que modifica estado debe declarar un indicador de trabajo en declared_returns (changed, applied, count, migrations_applied, fixes_applied, skipped, no_op…) y devolverlo siempre, también cuando vale 0.

**Prevention:** Declarar el indicador en tool-spec.json y devolverlo desde la tool. vault_noop_audit --check compara el catálogo contra una baseline congelada: la deuda histórica no bloquea, pero NO puede crecer.

### AP-38: Vocabulario validado después de escribir, no antes

- **Severity:** high
- **Enforcement:** guard+audit
- **Detected by:** vault_norms

Un campo con vocabulario cerrado se acepta tal cual en la escritura y se comprueba en un audit posterior. El audit no lo ejecuta nadie -- en 1.356 ejecuciones registradas del parque real, `vault_norms` no aparece ni una vez -- así que el vocabulario no gobierna: solo documenta una intención. Agravante: que varias tools publiquen vocabularios distintos para el mismo campo (AP-05 aplicado al dato). Un campo canónico se normaliza en el punto de escritura y rechaza lo que no pueda derivar; los ejes de dominio legítimos (resultado de un test, fase de un incidente) van a su propio campo, no compiten por `status`.

**Prevention:** STATUS_SYNONYMS + normalize_status() normalizan en vault_write antes de emitir. Las tools con eje propio llaman a status_frontmatter_lines(), que emite `status` canónico y el campo de dominio desde DOMAIN_STATUS_VOCABS. Lo que arrastraba información y no era estado se conserva en status_note: no-derogación aplicada al dato.

### AP-39: Vocabulario abierto sin memoria

- **Severity:** medium
- **Enforcement:** guard+audit
- **Detected by:** vault_tags, vault_norms

Un campo con vocabulario abierto (tags) admite términos nuevos sin dejar constancia de quién los introdujo ni cuándo. Sin registro no hay continuidad: cada sesión reinventa las palabras de la anterior, y el vocabulario crece sin converger -- 1.180 términos para 6.358 usos, el 45% usado una sola vez. A diferencia de AP-38, la respuesta correcta NO es rechazar: un vocabulario abierto que rechaza empuja a omitir el campo, y entonces lo que se incumple es AP-26. Lo que hay que cerrar es el olvido, no la entrada.

**Prevention:** vault_write llama a vault_tags.apply_vocabulary() antes de emitir: colapsa contra el registro canónico lo que es demostrablemente la misma palabra (normalize_tag + singular_tag) y admite el término nuevo tal cual. Una vez la nota está en disco, record_new_tags() lo anota en la bitácora append-only 19_Audits/vocabulary/tag-ledger.json con agente, fecha y nota de origen. Inventar sigue siendo posible; deja de ser silencioso.

### AP-40: Contrato publicado que la CLI rechaza

- **Severity:** high
- **Enforcement:** guard+audit
- **Detected by:** vault_mcp_catalog, vault_norms

Una tool publica en su catálogo parámetros que su propio argparse no acepta. La tool aparece en tools/list, se puede invocar, y falla siempre con 'unrecognized arguments'. Medido en v39: 45 de 82 tools conciliables publicaban al menos un param inexistente -- más de la mitad de la superficie MCP era inalcanzable sin que nada lo señalara, porque el guard de sincronía comparaba el JSON contra el Python: dos copias de la misma equivocación coinciden perfectamente.

**Prevention:** El contrato de argumentos lo declara argparse, no el catálogo: vault_mcp_catalog.argparse_params() lee los add_argument del script y reconciled_params() publica solo lo que la CLI acepta, conservando la descripción escrita a mano cuando el nombre coincide. vault_mcp_catalog --check-params audita el JSON ya generado (que es lo que el servidor consume) contra el argparse real. Desde v41.9 también el registro: vault_mcp_catalog.params_huerfanos() lista los params escritos en TOOLS_CATALOG que no son flags --reconciled_params los descartaba en silencio y el registro afirmaba un contrato inexistente, 81 en 41 tools-- y --check falla con cualquiera. Los flags los lee un único extractor, vault.meta_toolkit.flags_cli, el mismo para el catálogo, tool-spec.json y su validador.

### AP-41: Máquina de estados declarada sin verificar

- **Severity:** high
- **Enforcement:** guard+audit
- **Detected by:** vault_norms

El estándar declara STATUS_TRANSITIONS --las transiciones válidas del ciclo de vida de una nota-- y no las recorre nadie: su único consumidor era su propio test de coherencia. Un estado que no controla su transición es una etiqueta, no un ciclo de vida: una nota 'archived' podía volver a 'draft', o saltar de 'planned' a 'verified' sin pasar por revisión, y ningún guard lo veía. Es la misma forma del fallo histórico del estándar --declarar sin ejecutar-- con la agravante de que existía un test en verde que verificaba que el grafo estaba bien dibujado, no que alguien lo recorriera.

**Prevention:** vault_write lee el `status` de la nota en disco antes de sobrescribirla y rechaza la transición que no está en STATUS_TRANSITIONS, citando los destinos válidos. Una actualización que no menciona `status` conserva el estado previo en vez de caer al default 'draft'. Las transiciones ya ocurridas se reportan desde .history/ con vault_norms --audit: se anotan, no se reescriben, porque el estado actual es un hecho. Los `*_save` con estado de dominio (incidente, NCR, bug, riesgo, release, privacidad) juzgan su salto contra DOMAIN_STATUS_TRANSITIONS con la nota previa en disco: el salto ilegal sale como `illegal_status_transition` sin escribir y reabrir lo cerrado exige `--reopen_reason` (PR-G2, G-02).

### AP-42: Tool publicada sin haberse ejecutado nunca

- **Severity:** high
- **Enforcement:** guard+audit
- **Detected by:** vault_smoke, vault_norms

Una tool se publica en el catálogo MCP porque responde a `--help` y porque su entrada existe. `--help` demuestra que el argparse se construye: no que el módulo importe sus dependencias, ni que el ejemplo documentado sea aceptado por la CLI, ni que la salida sea el JSON que el contrato promete. La primera medición dio 41 de 87 tools cuyo ejemplo documentado no llegaba a emitir un JSON con `ok` --36 de ellas porque el ejemplo del catálogo usaba flags que la CLI rechazaba, exactamente el defecto de AP-40 trasladado a la superficie de documentación.

**Prevention:** vault_smoke ejecuta el ejemplo documentado de cada tool contra una copia desechable del vault de pruebas y exige tres cosas: que termine, que su salida sea JSON y que ese JSON tenga `ok`. Un `ok: false` bien formado aprueba: lo que se persigue es el fallo mudo. La baseline solo puede encoger y quedó en 0, así que es un guard duro desde el primer día. Las tools sin invocación posible (un servicio HTTP que no retorna) se declaran en SIN_SMOKE con su motivo, nunca se omiten en silencio.

### AP-43: Norma sin refuerzo en el punto de uso

- **Severity:** high
- **Enforcement:** guard+audit
- **Detected by:** vault_voice, vault_norms

El catálogo de normas está completo, versionado y con guards, pero el agente que documenta el vault no lo tiene delante mientras trabaja: se entera de que una norma existe cuando la incumple --y solo si esa norma es una de las 14 que previenen, no una de las 33 que se limitan a detectar en un audit que puede no correrse nunca. El refuerzo llega tarde, fuera de contexto o no llega. Una norma que el agente no ve en el momento de escribir no gobierna la escritura: gobierna el post-mortem.

**Prevention:** vault_errors.wrap_main --el único punto por el que ya pasa la salida de todas las tools-- añade a cada resultado un bloque `vault_says` derivado de NORM_CATALOG y del estado real de esa llamada: qué norma acaba de actuar, cuántas notas cambiaron, qué mirar a continuación. El refuerzo rota entre las normas que gobiernan esa tool para no degradarse en ruido fijo. vault_voice --coverage nombra las normas que ninguna tool pronuncia.

### AP-44: Verificación autoconsistente -- la tool se certifica a sí misma

- **Severity:** critical
- **Enforcement:** guard+audit
- **Detected by:** vault_norms, vault_audit

Una tool escribe o mide con un criterio propio y verifica el resultado con ESE MISMO criterio, en vez de con el que usa el consumidor real --Obsidian al resolver un enlace, el parser de Mermaid al dibujar, YAML al leer un frontmatter, el audit del propio estándar al juzgar la nota que otra tool acaba de escribir. La tool queda internamente coherente y por eso mismo ciega a su propio fallo: no puede detectar el error porque lo comete en los dos lados de la comparación. Es más caro que un bug normal, porque el guard sale en verde y dirige el trabajo hacia donde no hay problema: reescribir enlaces que funcionan, 'corregir' diagramas válidos, retaguear notas ya etiquetadas.

**Prevention:** Verificar con el criterio del consumidor, no con el propio: resolver wikilinks por nombre de fichero y `aliases:` --nunca por `title:`, que Obsidian no mira--, leer frontmatter con `yaml.safe_load` y no con un regex por líneas, y validar Mermaid contra su gramática real. Toda tool que escribe reevalúa el resultado releyendo del disco. Un frontmatter ilegible devuelve error explícito, nunca `{}` silencioso, que es lo que hace que un write path anteponga un segundo bloque y corrompa la nota. Y toda medida se contrasta contra un vault preexistente ajeno al estándar: `vault-sandbox/` lo genera el propio estándar y comparte sus supuestos, así que no puede exhibir este fallo.

### AP-45: Cobertura sin evidencia -- la nota existe para llenar la sección

- **Severity:** high
- **Enforcement:** guard+audit
- **Detected by:** vault_norms, vault_audit

Una nota se crea porque una sección estaba vacía, no porque hubiera algo que afirmar. Su cuerpo son encabezados y marcadores de pendiente --`_Pendiente_`, `TODO`, `— No detectados`-- y no enlaza con nada. Sube la cobertura y baja la fiabilidad: el conteo de notas dice que la sección está cubierta, el health score la cuenta como nota real, y el siguiente lector la abre esperando contenido. Es más caro que la ausencia, porque la ausencia sí se ve: un hueco invita a llenarlo, un relleno declara que ya está hecho. El generador que la escribió creía estar documentando.

**Prevention:** No escribir la nota sin evidencia detrás. Un generador que no encuentra contenido real para una sección lo declara en `warnings` y en `next_steps` --que es información útil-- en vez de emitir un stub, que es desinformación. El andamiaje declarado sí es legítimo: los primers de vault_init llevan `status: template` y quedan exentos, porque anuncian lo que son. Secciones dirigidas por eventos (18_Bugs, 19_Audits, 20_Quarantine) se quedan vacías hasta que ocurre el evento.

### AP-46: Frontmatter a mano -- cada tool es su propio escritor

- **Severity:** high
- **Enforcement:** guard+audit
- **Detected by:** vault_norms

Veintiséis tools montan el frontmatter concatenando líneas y tres importan el write path canónico. Cada concatenación es un segundo autor del formato sin guard detrás: el bloque se cierra o no, `type:` está o no, la fecha lleva el formato de quien la escribió. El fallo no se ve al escribir --la tool devuelve `ok: true` porque el fichero se creó-- sino al auditar, y para entonces la nota ya es el dato. Es el mismo patrón que produjo 22 implementaciones de `slugify` y tres verdades para la lista de secciones: una fuente única declarada en la documentación y N implementaciones en el código. `vault_migrate_docs` cortaba el documento por la línea 7 y llevaba versiones publicándose así, con el bloque de frontmatter sin cerrar.

**Prevention:** El write path valida lo que escribe releyendo el resultado, no confiando en cómo se construyó: `atomic_write_text` rechaza un bloque de frontmatter que abre y no cierra o que no parsea, y registra el que parsea pero sale sin `type:`. Así el guard alcanza a las 26 tools sin reescribir ninguna, y la adopción de `vault_write` puede ser gradual. Verificar con el criterio del consumidor --`yaml.safe_load`, no un regex por líneas-- es AP-44 aplicado al generador.

### AP-47: Artefacto derivado desfasado -- el índice dejó de reflejar el disco

- **Severity:** high
- **Enforcement:** guard+audit
- **Detected by:** vault_norms, vault_reindex

El vault es la fuente de verdad y `search-index.json` y `graph.json` son proyecciones suyas. Una escritura que no pasa por `vault_write` --un agente remoto, una tool que escribe la nota y no toca el índice, una copia a mano-- deja la proyección atrás, y a partir de ahí el agente busca sobre un mapa viejo: la nota existe y `vault_search` no la encuentra, así que la vuelve a escribir. La duplicación no es un descuido del agente, es la consecuencia lógica de un índice que miente.

El estándar no lleva base de datos por decisión normativa, y con consistencia eventual el desfase es esperable. Lo que no es aceptable es que **nadie lo mida**: `vault_reindex --check` comprobaba `len(notes) > 0`, de modo que un índice con una entrada sobre un vault de 300 notas pasaba la puerta.

**Prevention:** `vault_reindex --check` contrasta disco contra índice con el mismo criterio con el que reconstruye --una sola función, `_notas_en_disco()`, para que la comprobación y el arreglo no puedan medir cosas distintas (AP-44)-- y reporta las dos direcciones: notas invisibles para la búsqueda y entradas que apuntan a ficheros que ya no están. El remedio es `vault_reindex`, y por eso la norma se audita en vez de bloquear: el desfase es un estado a reconciliar, no una escritura a rechazar.

### AP-48: Implementación paralela por camino de acceso

- **Severity:** critical
- **Enforcement:** guard+audit
- **Detected by:** vault_mcp_catalog, vault_gate

La misma tool publicada tiene dos implementaciones y cuál se ejecuta depende de por dónde entres. No es una fachada sobre un núcleo común: son dos cuerpos de código que nadie contrasta, con un solo nombre y un solo contrato publicado -- así que el contrato describe como mucho a uno de los dos.

Es AP-05 (múltiples fuentes de verdad) desplazado del dato al camino de ejecución, y se le parece poco en lo importante: dos definiciones de un vocabulario acaban divergiendo y alguien lo nota al leerlas, mientras que dos implementaciones divergen **en silencio** porque cada una tiene su propio público. La suite prueba una; el agente ejecuta la otra; las dos están verdes.

Medido en v39.5 sobre el servidor MCP: nueve tools con backend nativo en Node, siete de ellas con script Python del mismo nombre. Ninguna de las siete compartía un solo campo de envelope con el contrato de `00_System/tool-spec.json` -- `vault_fundamentals` devolvía `compliance_pct`/`passed` donde el contrato dice `path`/`total`. Y la divergencia peor no era de forma sino de efecto: la implementación nativa de `vault_graph` no escribía el grafo, así que un agente la llamaba, recibía `ok: true` y el índice se quedaba desfasado -- AP-37 y AP-47 servidos por el único camino que un agente real usa. `vault_smoke` recorría las 91 tools del catálogo ejecutando el `.py`: probaba exactamente la implementación que el agente no toca.

**Prevention:** Backend nativo solo para lo que **no tiene** implementación en Python; todo lo demás cae al runner, que es donde vive el contrato publicado. La implementación desplazada no se borra (no-derogación): se anota `superseded_by:` y se deja fuera del despacho. La regla se comprueba por comportamiento y no por lectura del código -- se llama la tool por MCP y se contrasta el envelope contra el contrato, que es el criterio del consumidor y no el propio (AP-44).

### AP-49: Vínculo resuelto en tiempo de import

- **Severity:** high
- **Enforcement:** guard+audit
- **Detected by:** vault_arch

Un módulo deriva su ruta, su configuración o su dependencia en el momento de **importarse**, no en el de usarse. `SYSTEM_DIR = VAULT_ROOT / '00_System'` a nivel de módulo se evalúa una sola vez, cuando el intérprete carga el fichero, y a partir de ahí es una constante.

Lo grave no es la constante: es que deja **inerte una costura que existe**. `vault_io.set_vault_root()` está publicado y 12 tests lo usan, pero no puede reapuntar a un módulo que ya calculó su ruta al cargar. La inyección parece disponible y no lo está, que es peor que no tenerla -- quien la usa cree haber redirigido la escritura.

Medido en v40.0 por el propio guard: **0 vínculos congelados en 0 módulos**. Eran 82 en 62 módulos antes de empezar a migrar contextos al dominio, y cayeron uno a uno: Durabilidad los dejó en 77, Índices en 69, Grafo en 51, Consulta en 45, Gobernanza en 38, Ciclo de vida en 34, Meta-toolkit en 31 y Autoría --donde estaban los 31 últimos, el 100% de la deuda que quedaba-- en 0. Llegar a cero destapó la otra mitad de la norma: veinte módulos seguían haciendo `from vault_io import VAULT_ROOT` y usándolo **dentro de funciones**. No son asignaciones de nivel de módulo, así que el guard los daba por limpios, y seguían dependiendo del paliativo de reanclaje que el refactor existe para no necesitar. Se mide aparte (`raw_vault_root_imports`), también en cero, y el caso legítimo se pide con alias. La cifra es la que cuenta `vault_arch --check`, no una estimación a ojo: la norma y su puerta miden lo mismo o la norma no es comprobable. La consecuencia visible era que `cli/runner.py` aislaba cada tool en un subproceso citando "estado a nivel de módulo" como razón: el aislamiento por proceso no era una decisión de diseño libre sino la compensación de este acoplamiento. Saldada la deuda, esa razón caducó y quedó anotada allí mismo; el subproceso se conserva por las otras dos que siguen siendo ciertas --timeout que puede matar lo que vigila, y envelope sin reinterpretar--. El refactor lo hizo posible, no conveniente.

**Prevention:** La raíz y sus derivadas se reciben, no se importan: el dominio toma un contexto (`VaultContext`) y el adaptador lo construye por llamada. Si un módulo necesita la ruta, la resuelve **tarde** con `get_vault_root()` dentro de la función (o de una lambda). El guard es AST sobre asignaciones de nivel de módulo que derivan de `VAULT_ROOT` o que llaman a `get_vault_root()` al importar, con baseline que solo puede encoger -- la deuda medida no se arregla en un commit, pero no puede crecer.

### AP-50: Decisión duplicada sin dueño declarado

- **Severity:** high
- **Enforcement:** guard+audit
- **Detected by:** vault_arch

La misma **decisión** --qué valores son válidos, cuál es el default, cómo se escapa un campo-- se toma en más de un punto de uso sin que ningún registro declare quién manda. No es AP-05: aquel habla de un **dato** con dos fuentes, y se ve porque las dos copias divergen. Esto se ve cuando ya divergieron, que es tarde.

Lo que lo hace caro es que cada copia parece correcta en su sitio. `SEVERITIES = ['critical', 'high', 'medium', 'low']` no está mal escrito en ninguno de los catorce ficheros donde se midió; está mal que sean catorce y que nada los compare. El día que el registro cambie, la copia que se quede atrás rechazará un valor válido o aceptará uno inventado, y ningún test lo notará porque cada fichero sigue siendo coherente consigo mismo.

Medido en v40.1 por sus tres guards: **0 copias de vocabulario, 0 lecturas de entorno sin declarar, 0 vocabularios sin contexto dueño**. Eran 14 copias del vocabulario en 13 módulos --cuatro como `choices=` de argparse y diez como constante-- y 13 variables de entorno con su default escrito en cada punto de lectura, de las que solo seis estaban documentadas. Dos ya habían divergido antes de que existiera el guard: `VAULT_VOICE` se comparaba contra `'verbose'` en un módulo y contra `'0'` con default `'1'` en otro, y `VAULT_MCP_LOG` estaba declarada como fichero de log mientras el único código que la lee la usa como nivel con default `'info'`.

El dueño es la mitad que faltaba. `vault_norms.DOMAIN_STATUS_VOCABS` ya había resuelto esto para `status` en v39 y se quedó solo: compartir la constante evita la copia, pero no contesta quién decide cuándo cambia. Por eso cada entrada del registro declara el contexto acotado que manda sobre ella, y ese contexto tiene que existir en `vault_arch.CONTEXTS`.

**Prevention:** Registro canónico con dueño, consumidores derivados, guard sin baseline. Los vocabularios cerrados en `vault_vocabulario.py`, la configuración en `vault_entorno.py`, y `vault_arch --check` fallando si aparece una copia, una lectura sin declarar o un vocabulario huérfano. **Sin baseline a propósito**: las catorce copias se saldaron al declarar el registro, así que la puerta nace en cero y una baseline solo serviría para admitir la número quince. Lo que ya tiene registro canónico no se copia: se declara `derivado_de` y se resuelve al llamarse, nunca al importarse (AP-49). Un dato canónico que no es puerto de su contexto se acaba copiando -- los tres registros que `AGENTS.md` declara fuente única de verdad se leían por fuera de la superficie publicada, y así nacieron las catorce copias.

### AP-51: La tool culpa al dato de su propio fallo

- **Severity:** high
- **Enforcement:** guard+audit
- **Detected by:** vault_blame_audit

Una tool falla al leer o al interpretar algo, se traga el fallo y devuelve un vacio que el llamante no puede distinguir de un resultado legitimo. El error deja de ser un error y pasa a ser un **hecho sobre el vault**: el informe que lo agregue dira que N notas no tienen aliases, y no sera cierto -- es que no se pudieron leer.

No es lo mismo *no hay* que *no pude mirar*, y esa es toda la norma. AP-44 cubre la mitad de arriba --verificar con el criterio del consumidor y no con el propio--; esta cubre la de abajo, que es el mecanismo por el que un fallo propio acaba pareciendo un dato malo. Salio al ejecutar contra un vault ajeno al estandar (**regla 7**): tres tools declaraban invalidas notas que Obsidian leia sin problema. Las notas estaban bien; el criterio que las media, no.

Lo que la norma **no** prohibe es capturar amplio. Prohibe capturar amplio y callarse: devolver `ok: false` con el error es correcto porque el llamante recibe la mala noticia y decide. Capturar `FileNotFoundError` tampoco infringe: es un criterio, el autor sabe que tolera y por que. Lo que infringe es `except Exception: return []`.

Medida en v40.1: **86 sitios en 37 modulos**. Nace con baseline por la misma razon que AP-37 --que empezo en 55 y llego a 0--: un guard que falla en 86 sitios se desactiva el primer dia, y un guard desactivado no protege nada. La baseline solo puede encoger.

El propio detector estreno el fallo que persigue. La primera version midio 101 sitios porque clasificaba `except yaml.YAMLError` como captura amplia: son `ast.Attribute` y no `ast.Name`, asi que caian en la rama del `except` desnudo. Contaba como infraccion justo las capturas mas precisas del repo. Quince falsos positivos, y el error era el de AP-44 cometido dentro del guard.

**Prevention:** Capturar la excepcion concreta que se sabe tolerar, y si se captura amplio, **exponer**: devolver el fallo en el envelope en vez de un vacio. Cuando el vacio es la respuesta correcta, distinguirlo del vacio por fallo con un campo aparte (`unreadable`, `errors`) para que el agregado no los confunda. `vault_blame_audit --check --strict` mide por AST y no por texto: un detector que buscara la cadena `except Exception` no veria la diferencia entre devolver un vacio y devolver un envelope con `ok: false`, que es toda la distincion que la norma sostiene.

### AP-52: El error se emite fuera del contrato del catalogo

- **Severity:** medium
- **Enforcement:** guard+audit
- **Detected by:** vault_error_contract

Una tool falla, lo dice, y lo dice mal: devuelve `{"ok": false, "error": "..."}` escrito a mano en vez de pasar por `vault_errors.emit_error`. La frase es correcta; el contrato, no. El envelope del catalogo trae `error_code`, `category`, `severity`, `recovery` y `timestamp`; el escrito a mano no trae ninguno.

Importa porque el consumidor no lee la frase: **decide por el codigo**. El servidor MCP y `cli/` deciden si reintentar, abortar o pedir permiso mirando `error_code` y `recovery.action`. Sin ellos, un fallo con recuperacion conocida llega como un fallo opaco, y la unica salida del agente que lo recibe es adivinar.

Es AP-05 aplicada al **contrato de error** --hay un registro que declara como se nombra y se recupera cada fallo, y 158 sitios que lo deciden por su cuenta-- y es AP-51 vista desde el otro lado: alli el fallo se disfrazaba de dato, aqui llega como fallo pero desnudo de todo lo que lo hace accionable.

Salio de la caracterizacion maliciosa: invocar las 94 tools de forma malformada y mirar **como** fallan, no si fallan. El grueso estaba limpio --las 45 tools con `required_args` rechazan la invocacion vacia por argparse, y las 92 tools Python rechazan un flag desconocido-- y el hallazgo estaba en la forma del envelope, no en su ausencia.

Medida en v40.2: **158 sitios en 58 modulos**. Nace con baseline por la misma razon que AP-37 y AP-51: un guard que falla en 158 sitios se desactiva el primer dia. La baseline solo puede encoger.

El guard mide **forma y no flujo**: un dict con `ok: False` y pinta de envelope que no lleva `error_code`. No sigue el valor hasta stdout, asi que cuenta tambien envelopes internos que nunca se imprimen. Eso se declara en vez de esconderse: un guard que promete una precision que no tiene es la clase de afirmacion no falsable que AP-37 persigue.

**Prevention:** Emitir por `emit_error(tool, CODIGO, mensaje)` y, si el codigo no existe, anadirlo a `ERROR_CATALOG` -- que es donde vive la decision de como se recupera ese fallo. Anadir el codigo cuesta una linea; no anadirlo traslada el coste a cada consumidor, para siempre. `vault_error_contract --check --strict` mide por AST.

### AP-53: El historial se afirma a mano y nadie lo contrasta con git

- **Severity:** medium
- **Enforcement:** guard
- **Detected by:** vault_changelog_check

La documentacion afirma un hecho del historial --que la version v39.0 la introdujo el commit `00731c6` el 2026-07-25-- y ese hecho vive tambien en git, que es donde de verdad existe. Una de las dos copias se escribe a mano y ninguna se contrasta con la otra, asi que la de mano se queda atras sin que nada lo note.

Es AP-05 aplicada al **historial**, y AP-47 en su forma menos visible: AP-47 persigue cifras escritas a mano --cuantas tools, cuantas normas-- y una fecha o un hash de commit son la misma clase de dato derivable, solo que nadie los lee como una cifra.

Medido en v40.7 sobre el changelog del manifiesto: **55 entradas, 31 con hash real, los 31 existen** --ninguno inventado-- y **5 fechas contradecian al commit que citaban**. Cuatro por un dia; la de v39.0 por once. Esa entrada arrastra ademas un commit de fijado que corrigio el hash (`13bf9ca -> 00731c6`) y no toco la fecha: la correccion parcial es el modo de fallo tipico, porque quien corrige mira el dato que le fallo y no el que viaja con el.

Detras hay un huevo y una gallina que conviene nombrar, porque es lo que empuja a escribir el dato a mano: la entrada tiene que citar el hash del commit que la contiene, y ese hash no existe hasta que el commit esta hecho. La salida fue un ritual de dos commits --`feat: vX` con `git: pending`, luego `docs: fijar hash`-- que aparece ocho veces en las ultimas veinte entradas del historial y cuyo segundo paso depende de que alguien se acuerde. Una norma que solo prohibe no sirve aqui: hay que dar el comando que hace el paso, o se seguira haciendo a mano.

**Prevention:** Derivar el dato del repositorio y comprobarlo en una puerta. `vault_changelog_check --check --strict` contrasta hash, fecha --de autoria, `%as`, que un rebase no reescribe--, `pending` y orden. Y `--fijar-hash` convierte en comando el paso manual que originaba la divergencia.

### AP-54: El lock falla y se escribe igual

- **Severity:** high
- **Enforcement:** guard
- **Detected by:** vault_arch

Un bloque toma un `file_lock`, no lo consigue, y en el handler escribe de todos modos sin sincronizar. El razonamiento que lleva ahi es que perder el dato es peor que escribirlo sin lock. Es al revés, y por una razón que se ve al leer el `TimeoutError`: ese error significa que **otro lo tiene tomado ahora mismo**. La escritura del handler no es una carrera improbable, es la unica situacion en la que ese codigo llega a ejecutarse, y entra justo encima de la de quien si consiguio el lock.

Medido en v40.7 en `vault_sdd_init`, que se pasaba del timeout de 60s de la tool y moria dejando `docs/sdd/` a medio escribir despues de haber anunciado `Drift status: PASS`. La medida: **26 tomas del lock del fichero de trazas, 13 fallidas, 65,14s de espera pura** --13 x 5s exactos--. Esas 13 acababan reescribiendo el trace sin lock mientras el llamante externo lo estaba reemplazando.

La causa de las esperas era distinta de la norma y se corrigio aparte: `file_lock` no era reentrante, asi que un hilo que volvia a pedir un lock que el mismo sostenia esperaba el timeout entero contra si mismo. Conviene separar las dos cosas --la causa se arregla una vez en el kernel; la reaccion es la que se repite en cada llamante y la que esta norma vigila.

Omitir la escritura al fallar el lock **no** es esta norma: es la respuesta correcta, y `vault_quality_check` ya la tenia.

**Prevention:** Al fallar el lock, descartar la escritura o propagar el error -- nunca escribir sin sincronizar. `vault_arch --check --strict` reporta el patron en `unsynced_writes`.

### AP-55: El catálogo de normas se certifica a sí mismo

- **Severity:** high
- **Enforcement:** guard+audit
- **Detected by:** vault_norms_coherence

`NORM_CATALOG` declara por norma qué tools la hacen cumplir (`tools_enforcing`) y cuáles la detectan (`tools_detecting`). Los dos campos se escriben a mano y nada los contrasta contra lo que las tools hacen: la cobertura publicada es una promesa sin verificar.

Lo caro no es la lista, es el guard. `vault_voice.coverage()` existe para detectar normas mudas y comprueba que una norma tenga `tools_enforcing` o `tools_detecting` **leyendo `tools_enforcing` y `tools_detecting`**. Verifica el catálogo contra el catálogo, así que da verde sobre las 47 afirmaciones que ningún módulo respalda y es estructuralmente incapaz de verlas. Es AP-44 cometido dentro del guard de AP-43 -- la tercera vez que el criterio de verificación sale del objeto verificado, tras el test de cruces de v40.8 y el cero de AP-52 medido sobre un subconjunto en v40.9.

La forma general: **dos registros canónicos que hablan del mismo hecho no pueden contradecirse sin que algo falle.** Medido en v40.10: 54 valores de `tools_*` que mezclaban la tool con su flag y ningún consumidor podía resolver; AP-22 declarada `critical` mientras `vault_audit` la penalizaba con 2 puntos por unidad frente a los 5 de AP-24, que el catálogo llamaba `high`; y 47 afirmaciones de cobertura sin una línea de código que nombre la norma. `AP-05` --`critical`-- nombra `vault_graph_inspect` como detector, y esa tool no la menciona en ninguna parte.

**Prevention:** `vault_norms_coherence --check --strict` cruza el catálogo con el código y con `PENALIZACIONES`. La traza sin respaldo lleva baseline que solo puede encoger, y se salda de dos formas honestas: que el código nombre la norma en el sitio que la aplica, o que el catálogo deje de afirmar una cobertura que no tiene. Ampliar la baseline es la tercera y no lo es.

### AP-56: Frontmatter presente que el consumidor no puede leer

- **Severity:** high
- **Enforcement:** guard+audit
- **Detected by:** vault_frontmatter_heal, vault_foreign_check

La nota abre `---`, escribe sus claves y, para `yaml.safe_load`, no tiene frontmatter: ni id, ni tags, ni tipo, ni estado. El bloque **se ve** al abrir el fichero, y por eso nadie lo revisa. El dato parece estar y no está.

No es AP-28, que es la nota que nunca tuvo bloque y se cuenta sola. Aquí el hueco es invisible a ojo y solo aparece al medir con el parser real (AP-44).

Dos causas, medidas sobre doce notas de cuatro vaults consumidores: **escalar sin escapar** --`title: Overview: demo` no es un mapeo, nueve de las doce-- y **delimitador sin cerrar**, las otras tres, donde el bloque nunca se cierra y el parser se traga la nota entera hasta reventar cientos de líneas más abajo, en un bloque de código. El mensaje de YAML señala ahí, que no es donde está el fallo; por eso llevaban meses así.

v40.2 arregló la prevención: `yaml_scalar` escapa antes de escribir. Lo que faltaba era la otra mitad -- nada reparaba lo que ya estaba en disco, y `vault_fix_brackets` llevaba versiones haciendo exactamente eso para AP-22/AP-24.

**Prevention:** Escribir por tool, nunca a mano (SP-04): el write path pasa todo escalar por `yaml_scalar` desde v40.2. Lo ya escrito se repara con `vault_frontmatter_heal --apply`, que solo toca las dos causas mecánicas y se niega a adivinar el resto: completar un YAML truncado inventa dato, que es peor que el hueco.

### AP-57: Criterio con dueño, reimplementado en la medida

- **Severity:** high
- **Enforcement:** guard
- **Detected by:** vault_criterios

Un **criterio** --qué cuenta como instantánea congelada, qué es documentación del estándar y no una nota, qué es código y no un enlace-- tiene un dueño canónico en el toolkit, y otro módulo lo vuelve a decidir por su cuenta con un `if` local.

No es AP-50, que habla de **patrones regex** y de vocabularios: aquellos son datos que alguien puede leer y comparar. Un criterio vive enterrado en una condición, así que la copia sobrevive años sin que nadie la vea, y el día que el dueño cambia solo cambia el dueño. `vault_graph_fix` llevaba su propio `skip_set` de instantáneas y ya divergía de `vault_io.SNAPSHOT_DIRS`; como esa tool **escribe**, la divergencia no inflaba una métrica: reparaba dentro de una instantánea, que es dejar de serlo.

Sale de v40.12: cuatro defectos de `vault_foreign_check` arreglados en una tanda, los cuatro con la misma forma --el registro canónico existía y la tool no lo consultaba--. Uno de ellos tenía el sentido de error peligroso: resolver destinos por basename ponía la medida **verde** justo donde Obsidian pinta el enlace roto. La regla 4 pide norma, no cuatro parches.

**Prevention:** Dos registros en `vault_criterios`. `CRITERIOS_CON_DUENO`: criterio, dueño, símbolo por el que se consulta y las constantes que lo delatan. `FRONTERAS`: cada frontera de lenguaje con su **zona dueña** (clave de `vault_arch.CONTEXTS`), su **norma** (código de `vault_norms`) y la **pasarela** --el artefacto derivado-- por la que el criterio debe cruzar. Al otro lado la exención no es importar al dueño, que no se puede: es leer la pasarela.

`vault_criterios --check --strict` (puerta 15) falla si aparece una copia nueva; la baseline **solo encoge** y se salda importando al dueño o leyendo la pasarela, no ampliándola. El alcance se declara: un fichero ejecutable de otro lenguaje fuera de toda zona declarada sale como `frontera_no_declarada`, porque un sitio donde una copia no se vería vale tanto como una copia.

El límite se declara antes de que nadie se apoye en él: la detección es **sintáctica**. Un módulo puede reimplementar un criterio sin repetir ninguna constante y esta medida no lo verá. Verde no prueba que no haya copias -- prueba que no hay copias de la forma que sabemos reconocer, que es exactamente lo que da un linter y es preferible a no mirar.

### AP-58: Ciclo esquivado con un import diferido

- **Severity:** high
- **Enforcement:** guard
- **Detected by:** vault_ciclos

Dos módulos se necesitan mutuamente, y en vez de invertir la dependencia se mete uno de los `import` dentro del cuerpo de una función. Python deja de quejarse, el ciclo sigue ahí y **deja de verse**: cualquier medida que mire los imports de nivel de módulo dirá cero ciclos con toda honestidad.

Aplicado una vez es una excepción razonable. Aplicado muchas es la arquitectura, tomada sin decidirla. Medido en v40.17 sobre este repo: **92 imports diferidos en 40 módulos**, de los cuales 30 esquivan un ciclo, y contándolos aparece un componente fuertemente conexo de **14 módulos** que contiene el núcleo entero. Ese componente es el que hacía que `vault_errors_trace` --un escritor de trazas de bajo nivel-- importase `vault_io` entero, y el que obliga a `cli/runner.py` a aislar cada tool en un subproceso para que dos raíces no se contaminen.

El daño no es el arranque: es que la dirección de la dependencia deja de ser una decisión revisable. Un ciclo escondido no se discute en revisión porque no aparece en ninguna medida.

**Prevention:** `vault_ciclos --check --strict` (puerta 17) calcula los componentes fuertemente conexos **contando las aristas diferidas**, que es la única forma de que la pregunta se pueda formular. La baseline **solo encoge** y se salda invirtiendo la dependencia --el módulo de bajo nivel deja de pedirle el módulo entero al de alto y se le pasa lo que necesita--, no subiendo el import ni ampliando la baseline.

Dos límites, dichos antes de que nadie se apoye en el verde. Primero: solo entran en la deuda los diferidos que **esquivan un ciclo** (30 de 92); los otros 62 se difieren por coste de arranque o por dependencia opcional y se publican como `deferred_benign` sin congelarse, porque una baseline llena de ruido es una baseline que nadie revisa. Segundo: la medida es del grafo **estático** de módulos. No ve `importlib`, ni un import construido con una cadena, ni el acoplamiento que pasa por el sistema de ficheros o por una variable global compartida.

### AP-59: Núcleo declarado sin contraste

- **Severity:** high
- **Enforcement:** guard+audit
- **Detected by:** vault_kernel

Un sistema declara cuál es su núcleo --la lista de módulos de los que todo lo demás depende-- y **ninguna medida contrasta esa afirmación** contra la forma real del grafo. La pertenencia al core deja de ser un hecho y pasa a ser una costumbre: se hereda de quien escribió la lista, y envejece en la dirección cómoda.

Lo caro no es equivocarse de lista: es que **todo lo que se apoya en ella hereda el error en silencio**. Si un módulo está declarado como núcleo sin serlo, el guard de fronteras lo exime de reglas que sí debería cumplir y sale verde. Si uno lo es sin estar declarado, cada cambio suyo propaga hacia arriba sin que nadie lo trate como un cambio de núcleo. En ambos casos el verde es correcto respecto a un mapa equivocado.

Medido en v40.20 sobre este repo, con la lista **bien elegida** --los cuatro de cabecera eran los correctos y K1 ya estaba verde--: aun así, **tres de quince módulos del kernel no se comportan como núcleo**. `vault_log_error` con fan-in 0, declarado núcleo y sin un solo consumidor; `vault_io` con fan-out 11 y 30 commits; `vault_errors` con 14, sobre una mediana de dominio de 9. Ninguno estaba roto. Ninguno se había visto, porque nadie miraba.

La norma no exige que el núcleo sea perfecto: exige que su pertenencia sea **derivable y contrastada**, y que la distancia entre lo declarado y lo medido se publique en vez de suponerse cero.

**Prevention:** `vault_kernel --check --strict` (puerta 18) mide tres invariantes. **K1** --el núcleo no depende del dominio-- no se reimplementa: se delega en `vault_arch.dependencias_del_kernel()`, porque una tool que mide su propia pureza con su propio criterio es AP-44 cometido en el sitio que existe para detectarlo. **K2** --fan-in alto, fan-out bajo-- sale del dueño único del grafo de imports (`vault_grafo_import`), no de un parser propio. **K3** --estabilidad-- del churn de git, y sin historia disponible emite `desconocido` y nunca `0`: un cero fabricado saldría verde por no haber mirado (AP-51). Desde v41.3 el churn cuenta **commits que cambian el comportamiento** --funciones, clases, nombres--, leídos con `ast`; un commit que solo añade entradas a una tabla, o reescribe un docstring o un comentario, no mueve al módulo para quien lo importa. Núcleo y dominio se miden con la misma vara, y el churn bruto se publica al lado (`raw_churn`) sin decidir nada.

Los umbrales **se derivan del escalón** de la distribución --la mayor caída relativa-- y se publican en el envelope con su ratio en cada ejecución. Escribirlos a mano sería AP-47 en la tool que persigue los números a mano; por eso la baseline congela la **pertenencia** (qué módulo incumple qué invariante) y no el umbral, que puede oscilar al crecer el repo.

Dos límites, dichos antes de que nadie se apoye en el verde. Primero: mide el grafo **estático** de imports y hereda sus cegueras (`importlib`, un import por cadena, el acoplamiento por fichero o por variable global). Segundo: mide **forma, no propósito**. Un módulo puede tener fan-in altísimo sin ser núcleo de nada, solo un cajón de utilidades que todo el mundo toca. Verde significa que la lista declarada no contradice a la forma medida.

### AP-60: El guard cobra por declarar y regala el silencio

- **Severity:** medium
- **Enforcement:** guard+audit
- **Detected by:** vault_norms_coherence

Un guard comprueba una propiedad **iterando sobre quien ya la declaró**. Quien no declaró nada queda fuera de su alcance, no por una decisión sino por la forma del bucle. El efecto es un incentivo invertido: declarar cuesta --obliga a mantener lo declarado, a veces a editar el otro extremo-- y callarse sale gratis y verde.

Medido en v40.21 sobre C5 de `vault_norms_coherence`: la comprobación de que dos normas se distinguen recorre `distinguido_de`, así que solo alcanzaba a **13 normas de 71**. Las otras 58 no estaban exentas: estaban invisibles. Y declarar una distinción en AP-59 costó tres ediciones recíprocas y un fallo de puerta, mientras no declarar ninguna habría salido verde a la primera.

Es la misma forma que el repo ya prohíbe en `cobertura_descubierta` --una norma que declara su hueco no cuenta como deuda nueva, porque declararse honestamente no puede salir más caro que callarse--, cometida en el guard que vigila el catálogo donde esa regla está escrita.

**Prevention:** Medir sobre el universo --el catálogo, el registro, el conjunto de módulos-- y no sobre el subconjunto que declaró. Admitir dos salidas honestas, la declaración y la exención con motivo escrito, y ninguna tercera: el silencio se cuenta como deuda. La baseline congela lo que ya estaba y solo encoge; lo que estrena se escribe.

### AP-61: El guard cae con el dato que vino a medir

- **Severity:** high
- **Enforcement:** guard+audit
- **Detected by:** vault_excepcion_declarada

Un handler captura la excepción que una librería **declara** y deja escapar la que esa librería **lanza de verdad**. El `try` parece contener el fallo y no lo contiene: la excepción sube entera y tumba la ejecución completa. Lo caro es la asimetría de alcance -- el dato defectuoso es de una nota, la caída es del barrido entero, así que un solo fichero hostil deja al vault sin medida.

El caso que le dio nombre: `RecursionError` **no hereda de `yaml.YAMLError`**. El parser de PyYAML es recursivo y el frontmatter es dato externo, así que `x: [[[[[…` --doce caracteres de escribir-- desborda la pila dentro de `safe_load`, por encima de cualquier `except yaml.YAMLError`. `vault_lib.parse_frontmatter` lo resolvió y lo dejó escrito; los otros **doce sitios** que habían copiado el mismo `try` no se enteraron de la corrección, y entre ellos estaba `vault_foreign_check`, que es la tool de la regla 7 y por tanto la única que corre contra material que este repo no generó -- exactamente donde el dato hostil aparece.

Es primo de AP-57 y llega por su camino: un criterio copiado envejece por su lado, y aquí envejeció hacia el lado que deja caer la tool.

**Prevention:** `vault_excepcion_declarada --check --strict` recorre los `try` cuyo cuerpo contiene una llamada de riesgo declarada en `RIESGOS` y exige que la excepción que escapa esté nombrada. Se salda **delegando en el dueño que ya la contuvo** --para el frontmatter, `vault_lib.parse_frontmatter`-- y solo cuando la firma de retorno lo impide, nombrándola en la tupla y citando al dueño en un comentario: ampliar la tupla en trece sitios sin dueño es AP-57 cometido al arreglar AP-61.

Límite declarado: solo ve la llamada de riesgo escrita **a la vista** en el cuerpo del `try`. Un `safe_load` detrás de un helper queda fuera del alcance, que es la forma correcta de escribirlo -- así que este guard mide mejor el código que peor está escrito, y eso se publica en vez de suponerse cubierto.

### AP-62: El consumidor paga el fan-out del productor

- **Severity:** medium
- **Enforcement:** guard+audit
- **Detected by:** vault_recursos

Un módulo importa a otro **solo para leer un recurso** --una tabla constante, una función pura-- y con el import se lleva todas las dependencias del productor. Cuando los dos están en contextos distintos, la arquitectura registra un cruce de frontera de negocio donde lo único que ocurrió fue **leer un dato**.

El caso que le dio nombre no se buscó: se tropezó con él en v40.27. De los veinticuatro importadores de `vault_norms`, **veintiuno solo querían datos** --`NORM_CATALOG`, `STATUS_VOCAB`, `status_frontmatter_lines`-- y entraban por una fachada que reexporta el motor de auditoría y sus once dependencias. Mudado el catálogo a una hoja del núcleo y repuntados los importadores, los cruces del repo pasaron de **62 a 42** sin que se eliminara una sola capacidad.

Lo caro es que **cada sitio, por separado, parece razonable**: quien escribe `from vault_norms import STATUS_VOCAB` no está haciendo nada mal, y ningún guard tenía por qué ponerse rojo. El daño solo existe en el agregado, y por eso hace falta medirlo en vez de revisarlo -- que es la forma exacta que tiene el deterioro por acumulación.

**Prevention:** `vault_recursos --check --strict` clasifica cada arista del grafo y cuenta como deuda la que cumple las cuatro condiciones: el destino no está en el núcleo, tiene fan-out mayor que cero, todo lo que el origen le pide es recurso, y los dos están en contextos distintos. `--ranking` ordena los productores por cuántos cruces colapsaría mudar cada uno, que es lo que convierte la medida en un plan.

Se salda **dándole al recurso un dueño con forma de hoja**: partir el productor en catálogo y motor, y repuntar a los consumidores al dueño. La lección de v40.27 es que **partir el fichero por sí solo no mueve una sola cifra** -- la arquitectura no cambia hasta que los importadores dejan de entrar por la fachada.

Límites declarados: mide `from X import y` y no `import X`, porque quien importa el módulo entero no declara qué usa; decide la pureza por AST a punto fijo, así que una función que dependa de un global mutable pasará por pura; y da las clases por acopladas sin mirarlas, prefiriendo no contar un sitio a contar uno que no lo es.

### AP-63: El nombre de un proyecto como texto libre

- **Severity:** high
- **Enforcement:** guard+audit
- **Detected by:** vault_project

El nombre de un proyecto es **identidad**, y hasta v40.34 era texto libre: cada `--project` escribía su valor tal cual, así que una errata, una variante de mayúsculas o un ejemplo del manifiesto **fundaban** un proyecto con su carpeta. Medido en solo lectura contra un vault consumidor (regla 7): cuatro proyectos fantasma --`mi-api`, `mi-proyecto`, `demo`, `website-demo`-- que eran los ejemplos del estándar copiados por un agente.

El registro existe sin que nadie lo declare: la carpeta `01_Projects/<slug>/` registra el slug. La ficha opcional `project.md` aporta `aliases`, `title` y `status`. Un nombre resuelve a **un** slug o falla: `PROJECT_NOT_FOUND` con sugerencias, `PROJECT_AMBIGUOUS` si un alias lo reclaman dos.

**Prevention:** `vault_project` es la puerta de entrada: `--add` registra y rechaza un alias que ya es de otro proyecto, `--resolve` devuelve el slug o el código de error, `--audit` lista fantasmas y claves no canónicas sin escribir nada. La ruta local va a `00_System/.local/project-paths.json`, con su propio `.gitignore`: es de una máquina, no del proyecto.

Límites declarados: las tools con `--project` todavía no pasan por el resolutor, así que la escritura sigue pudiendo fundar un fantasma que el audit verá después; y el audit no mira el cuerpo de las notas, donde los ejemplos del manifiesto citan nombres que no son proyectos.

### AP-64: Decisión cerrada sin responsable

- **Severity:** medium
- **Enforcement:** guard+audit
- **Detected by:** vault_norms

Un ADR aprobado es lo que un agente consulta antes de actuar: "esto se decidió así y por esto". Si nadie responde de ese porqué, el agente no distingue una decisión que tomó una persona de una que otro agente escribió y dio por buena. Medido en solo lectura contra un vault consumidor (regla 7, 2026-10-08): ninguno de sus ADR aceptados declara quién responde de él, y la mayoría tampoco declara `agent`.

El criterio tiene dueño en `vault.kernel.contenido.falta_de_responsable` y lo leen el scan y la auditoría. El régimen del estado lo deriva `vault_registry.regimen_de_estado`, así que `accepted` cuenta como `approved`.

Desde v41.27 es también guard: el dueño de la escritura (`vault_io.atomic_write_text`) rechaza la escritura que cierra un ADR --lo crea cerrado o lo pasa a un estado cerrado-- sin `responsable`, o con su propio agente como responsable. Un borrador no se toca, y una decisión que ya estaba cerrada sin responsable no se bloquea hasta que alguien la cierre de nuevo: el guard rechaza la falta que la escritura introduce, no la que ya había.

**Prevention:** Al cerrar una decisión, escribir `responsable:` con la persona que responde de ella (campo opcional del contrato v41). Un agente puede redactar el ADR y dejarlo en `draft` o `review`; aprobarlo con su propio nombre como responsable es lo que la norma marca. La guía de vault_audit propone el ADR con `meta_adr()` --en `draft`, sin `responsable` de relleno, que pasaría la norma sin nadie detrás--.

Límites declarados: la norma no puede saber si el valor de `responsable` es de verdad una persona --solo que no es el agente que la escribió--, y solo mira los ADR de `03_Decisions/`; las decisiones de IA de `16_AI_Governance/` llevan su propio `human_approved`.

### AP-65: Decisión de IA de impacto alto sin evaluación de impacto

- **Severity:** medium
- **Enforcement:** audit
- **Detected by:** vault_norms

ISO/IEC 42001 pide registrar qué decidió un sistema de IA y por qué; ISO/IEC 42005 añade a quién afecta. `vault_ai_decision` registraba lo primero y no tenía dónde escribir lo segundo: una decisión `critical` quedaba con su porqué y sin el coste que reparte. Desde v41.3 la tool acepta `--affected` y declara `impact_assessment` (`completa`, `pendiente` o `no_exigida`).

El criterio tiene dueño en `vault.kernel.contenido.falta_de_evaluacion_de_impacto` --con su ámbito y los niveles que exigen evaluación, `niveles_de_impacto_exigidos` sobre la escala `severidad` de `vault_vocabulario`-- y lo leen la tool al escribir, el scan y la auditoría.

**Prevention:** Al registrar una decisión de impacto alto, pasar `--affected` con a quién afecta y cómo: `vault_ai_decision ... --impact_level high --affected '["usuarios finales - pierden la sesión al desplegar"]'`. Sin él la nota se escribe igual --un registro incompleto vale más que ninguno-- con `impact_assessment: pendiente`, y el envelope lo dice en `hint`.

Límites declarados: la norma sabe que la nota nombra afectados, no que la evaluación sea buena; la evaluación completa de 42005 (probabilidad, severidad por afectado, mitigación) no se mide. Contrastada en solo lectura contra los vaults ajenos y las copias de los trece consumidores (regla 7, 2026-10-08): ninguno tiene decisiones de IA con `impact_level`, así que el contraste no ejerció el detector sobre material real.

### AP-66: El coste crece con lo que no es trabajo

- **Severity:** medium
- **Enforcement:** guard
- **Detected by:** vault_arch

Una tool cuyo tiempo crece con algo distinto de lo que mide: la historia del repo, la profundidad del árbol, el número de veces que se la llama. La auditoría del 2026-10-15 midió las puertas en 132 s y encontró cinco sitios así: `vault_baseline.pendiente` lanzaba un `git show` por cada commit que había listado `git log`, `vault_grafo_import` recorría el árbol entero dentro de su propio recorrido, `vault_arch` resolvía cada módulo repitiendo el mismo barrido, `vault_kernel` reparseaba la historia entera en cada ejecución y `vault_blueprint` volvía a leer cada cuerpo de test. Ninguno fallaba: daban el resultado correcto cada vez más tarde, y una puerta lenta es una puerta que se deja de ejecutar.

**Prevention:** Un proceso por lote y no por elemento (`git cat-file --batch` en vez de un `git show` por commit); una pasada por árbol con su resultado memorizado; y, para la repetición que solo existe en ejecución, un test que cuente el trabajo --procesos lanzados, árboles recorridos-- y no el tiempo, que depende de la máquina.

Límites declarados: el detector no ve la repetición dinámica --reparsear lo mismo en cada llamada, una caché que no acierta-- ni un bucle sobre los ficheros del repo que lanza un proceso por fichero, que es lineal en lo medido y a veces legítimo. Esos casos los vigilan los tests de trabajo de cada arreglo, no la puerta.

### AP-67: El material que el agente opera, sin nota que lo apunte

- **Severity:** high
- **Enforcement:** guard+audit
- **Detected by:** vault_code_sync

El agente opera material que vive fuera del vault --el código del proyecto, sus scripts de prueba, sus prompts, sus artefactos-- y el vault no tiene ninguna nota que lo apunte. El trabajo se pierde al cerrar la sesión: la memoria no sabe qué se tocó, ni qué se probó, ni qué se decidió, y el material sigue fuera sin que ninguna puerta lo advierta. Medido el 2026-10-21 en un vault real: se ejecutaron cinco scripts de prueba del TTS y se documentaron sus resultados en el vault; los scripts quedaron fuera, sin nota que los apuntara, y el proyecto estaba enlazado al vault con cero notas de código. El caso es también el del acomodo: lo que entra al vault tiene que entrar por las tools --que son las que dejan el registro-- y lo que queda fuera, enlazado.

**Prevention:** El proyecto se declara (`vault_project --add` y `--link`), y su material se documenta con las tools que dejan rastro: `vault_code_module` (nota de módulo con `source_file:`), `vault_test_save` (técnica de prueba), `vault_write` (concepto), `vault_move` (lo que se reubica, que deja su fila `moved` en el change-log). El enlace va en los dos sentidos: la nota declara `source_file:` y el fichero lleva su `@vault:` -- `vault_code_sync --fix` inyecta la mitad que falta. Lo que entra al vault entra por una tool; lo que sale, con ella.

### AP-68: El git que ejecuta el toolkit, sin dueño

- **Severity:** high
- **Enforcement:** guard
- **Detected by:** vault_procesos_git

Un proceso del toolkit lanza `git` sin que nadie decida qué puede lanzar. El síntoma no es el `git` en sí --leer el historial es legítimo y lo hacen las tools que contrastan contra él-- sino que **la frontera depende del criterio de quien escribió la línea**: cualquiera puede escribir `subprocess.run(["git", ...])` con un verbo mutador, y lo que evita el daño es el ojo de quien revisa, no una norma.

La auditoría del 2026-10-23 sobre "¿ejecuta alguna tool git sin supervisión?" dio un veredicto tranquilizador y, aun así,.sin sustento: de **24 sitios** que levantaban git, doce eran lecturas reales y uno --el bootstrap de `vault_init`-- el único mutador, acotado a un vault recién creado, sin `push` ni identidad configurada. Todo era verdad, y todo estaba **solo en la inspección** de quien miró. Al día siguiente un `git clean -fdx` en una tool habría entrado sin que ninguna puerta se pusiera roja.

Lo que lo hace caro no es el verbo: es que la propiedad "este repo no borra historia ajena" era un **saber de cabeza**, la forma más fácil de perder. Es AP-57 aplicado al repo contra sí mismo -- el criterio escrito trece veces y vigilado por nadie-- y por eso se enforza con un dueño, no con un recordatorio.

**Prevention:** `vault_procesos_git --check --strict` recorre por AST `scripts/`, `cli/`, `vault/` y `mcp/` y publica toda llamada que levante git con el léxico `"git"` primero --literal, concatenado o por variable--, que tiene que ser cero. El runtime lo aplica `vault.kernel.procesos_git.ejecutar_git`, el dueño: rechaza verbo desconocido, verbo mutador sin motivo en `MUTADORES_AUTORIZADOS`, el uso mutador de un verbo ambiguo (`branch -D`, `tag <nombre>`, `config k v`, `stash apply`, `reflog expire`) y todo argv que no sea lista. Y `asegurar_hash` cierra la inyección de opción: un valor que empieza por `--`, nacido en un fichero, muere antes de llegar al argv.

Se salda **moviendo la llamada al dueño**, nunca ampliando una lista. Si de verdad hace falta un mutador nuevo, se autoriza en `MUTADORES_AUTORIZADOS` con su motivo escrito, y el diff que lo añade es exactamente la revisión que el criterio no daba.

Límites declarados: la puerta no ve un argv armado con `" ".join(...)` o con un f-string, ni un binario que lance git por su cuenta; los `tests/` quedan fuera del alcance **y por qué** -- un test necesita git crudo para fabricar el repositorio con el que mide, y medir una tool con su propio ejecutor sería certificarse a sí mismo (AP-44). El runtime, en cambio, no depende del análisis estático: aunque un sitio se escondiera del AST, su llamada seguiría teniendo que pasar por el dueño para ejecutarse.

### AP-69: El test que construye a mano lo que ya tiene apoyo

- **Severity:** medium
- **Enforcement:** guard
- **Detected by:** vault_tests_higiene

Un módulo de test reescribe por su cuenta lo que la suite ya resuelve en un sitio: el `sys.path` que el conftest prepara, el lanzador de una tool por subproceso, el texto de una nota pegado con `+ "\n"`, un `+=` sobre una cadena, la captura de stdout a mano o un `time.sleep` para esperar a que algo pase. Ninguna copia es un fallo por separado; el agregado sí lo es.

Medido el 2026-10-31 sobre los 555 módulos de `tests/`: 476 `sys.path.insert`, 239 lanzadores privados --`_run`, `_tool`, `_cli`, `_ejecutar`…--, 133 textos multilínea concatenados, 13 `time.sleep` y 3 buffers a mano. Cada lanzador decide el entorno, la codificación y el timeout del hijo; el día que uno de los tres cambia hay 239 sitios que tocar y ningún guard que lo diga.

Es AP-57 dentro de la suite: el criterio de cómo se lanza una tool o cómo se escribe una nota de prueba está reescrito por fichero. Y es caro en el sitio donde más duele, el desarrollo: una suite cuyos tests no comparten apoyo no se puede acelerar en un sitio, solo en seiscientos.

**Prevention:** `vault_tests_higiene --check --strict` recorre por AST los `tests/test_*.py` y publica cada sitio de esas seis clases con su firma de sitio; la baseline solo encoge y congelar deuda nueva exige `--freeze --admitir-nuevos`, que la lista. Cada clase publica su sustituto: `tests/apoyo.py` (`correr_tool`, `entorno`, `nota`, `escribir_nota`, `ROOT`, `SCRIPTS`), el conftest para el path, `capsys` para la salida y esperar a la condición en vez de dormir.

Límites declarados: no ve un lanzador que no pase `sys.executable` (el binario `vault`, `node`), ni un texto armado con `join` a trozos; `normas/*/test_*.py` queda fuera porque corre sin el conftest de `tests/` y sí necesita su propio path. Y verde no dice que la suite sea rápida: eso lo mide `perfil_suite`, por módulo.

### AP-70: Politica de mutacion ilegible o invalida

- **Severity:** critical
- **Enforcement:** guard+audit
- **Detected by:** vault_norms

Una politica de mutacion existente invalida o ilegible no puede tratarse como ausencia de restricciones.

**Prevention:** Detener las mutaciones gobernadas, informar al propietario y conservar el archivo; una politica ausente sigue sin imponer reglas.

### AP-71: Concepto importante sin página propia

- **Severity:** low
- **Enforcement:** audit
- **Detected by:** vault_audit

Un término que varias notas mencionan --un nombre propio de dos o más palabras o una sigla-- no tiene ninguna nota que responda a él por nombre de fichero o `aliases:`. Cada nota lo explica a medias o lo da por sabido, y un agente que lo busca encuentra menciones dispersas en vez de una definición. Es el lint de la LLM Wiki de Karpathy: "conceptos importantes que se mencionan sin tener su propia página". No se infiere por parecido: solo cuenta lo que el texto marca como entidad, con la regla que ya usa la ingesta.

**Prevention:** `vault_audit` publica `conceptsWithoutPage` y convierte los más citados en `nextActions` con el `vault_write` que crea la página. Se salda escribiendo la página y enlazándola desde las notas que lo mencionan; un alias en una nota existente basta si esa nota ya es su definición. Sin penalización: es una sugerencia de qué escribir, no un defecto que reste salud.

### AP-72: Comentario que cita una decisión que no existe

- **Severity:** medium
- **Enforcement:** guard
- **Detected by:** vault_code_sync

Un comentario del código dice el porqué apuntando a la decisión que lo registra --`ADR-NNNN` en este repositorio, `@vault: 03_Decisions/…` en un proyecto con vault-- y esa decisión no existe. El lector sigue la cita y no encuentra nada: el porqué se perdió y el código sigue afirmando que está escrito. Es la regla de Torti Code "el comentario dice el porqué y apunta al ADR" aplicada a lo único decidible de ella: que el destino exista.

**Prevention:** `vault_doc_sync --check` lista cada cita rota como `adr_sin_fichero` y la puerta falla. Se salda escribiendo el ADR que falta o corrigiendo la cita al número que existe. En un vault, `vault_code_sync` acepta como destino de `@vault:` una decisión de `03_Decisions/` que existe y sigue dando por huérfana la que no.

### AP-73: Fuente archivada modificada

- **Severity:** high
- **Enforcement:** guard+audit
- **Detected by:** vault_audit

Una fuente que `vault_ingest --archivar-fuente` guardó literal en `10_Migrated/fuentes/` se reescribe. Esa capa es el registro de lo que llegó: las notas derivadas la citan en `source:` como prueba de dónde salió lo que afirman, y una fuente editada después convierte la cita en una afirmación que nadie puede comprobar. Es la capa cruda de la LLM Wiki de Karpathy: el modelo la lee y nunca la edita.

**Prevention:** El dueño de la escritura (`vault_io.atomic_write_text`) rechaza cualquier reescritura de una fuente archivada con `IMMUTABLE_NOTE` y la pista de ingerirla como fuente nueva; escribir los mismos bytes no es reescribir. Lo que cambie fuera del dueño --un editor, un script-- lo ve `vault_audit` en `archivedSourcesModified`, comparando con la huella que `vault_ingest` registró al archivar. Una fuente archivada antes de que existiera la huella sale como no verificable, no como intacta.

### AP-74: Operación sin fila en la bitácora

- **Severity:** medium
- **Enforcement:** audit
- **Detected by:** vault_audit

Una nota que entró por `vault_ingest --commit` no tiene la fila `ingested` de la pasada que la escribió en `00_System/.change-log.jsonl`. La bitácora es la historia de las operaciones del vault --qué entró, cuándo y quién lo trajo--, y una ingesta sin su fila es material sin procedencia operativa: la nota existe y nadie puede decir en qué operación llegó. Es el log append-only de la LLM Wiki de Karpathy.

**Prevention:** `vault_ingest` escribe el mismo id de pasada en cada nota y en la fila `ingested` que anota por el puerto `bitacora_cambios`; si la fila no se pudo anotar, su envelope lo dice en `change_log_error`. `vault_audit` lista en `ingestsWithoutLog` las notas cuya pasada no tiene fila. Solo lectura: la bitácora no se repara reescribiéndola.

### AP-75: Decisión cerrada reescrita

- **Severity:** high
- **Enforcement:** guard+audit
- **Detected by:** vault_audit

Un ADR aprobado se edita en su cuerpo en vez de sustituirse. Quien consultó la decisión antes ya no puede leer lo que se decidió, y quien la consulta ahora no sabe que cambió ni por qué. Torti Code lo resume: una decisión aprobada no se reescribe, se escribe la nueva y se enlaza. Cambiar el frontmatter --la transición de estado, el `superseded_by`-- no reescribe el porqué; cambiar el cuerpo sí.

**Prevention:** Un vault que declara `sustitucion` en `00_System/reglas.json` convierte la norma en guard: el dueño de la escritura rechaza con `IMMUTABLE_NOTE` el cambio de cuerpo de una decisión cerrada y señala `vault_supersede`. La auditoría corre siempre, declare o no el vault la sustitución: `vault_audit` publica `closedDecisionsRewritten`, contrastando con el historial de la nota.

### AP-76: Nota viva con la revisión vencida

- **Severity:** low
- **Enforcement:** audit
- **Detected by:** vault_drift_detect

Una nota que declara cuándo se revisó (`revisado_en`) lleva más tiempo sin releerse que su cadencia. Torti Code: la documentación desactualizada es peor que ninguna, y lo que la evita es un dueño, una fecha de revisión y una herramienta que avise. Vencer no es estar mal: es que nadie ha comprobado que siga siendo cierta.

**Prevention:** `vault_drift_detect --mode antiguedad` publica la lista de trabajo (`vencidas`, con su responsable) sin poner `ok` en falso. Revisar es releer la nota contra lo que describe y poner `revisado_en` con la fecha del día; la cadencia se declara en `cadencia_dias`.

### AP-77: Registro con la conservación vencida sin disposición

- **Severity:** low
- **Enforcement:** audit
- **Detected by:** vault_drift_detect

Un registro lleva más tiempo sin actividad que el plazo de conservación de su clase de documento y nadie ha decidido su disposición (ISO 15489-1:2016). Un registro que se acumula sin calendario deja de distinguirse de la evidencia vigente: el agente consulta igual lo que ya cumplió su plazo que lo que sigue rigiendo.

**Prevention:** `vault_drift_detect --mode conservacion` publica la lista de trabajo (`pendientes`, con su disposición y su responsable) sin poner `ok` en falso. Revisar es releer el registro y poner `revisado_en` con la fecha del día; archivar es pasar su `status` a `archived`. La tool nunca borra ni mueve un registro: la disposición es un acto de la organización y destruir no es una de las disposiciones del estándar.

### AP-78: Decisión de IA de impacto alto sin evaluación por afectado

- **Severity:** low
- **Enforcement:** audit
- **Detected by:** vault_audit

ISO/IEC 42005 no se queda en a quién afecta una decisión de IA: la evaluación completa dice, por cada afectado, cuán probable es el daño, cuán grave y cómo se mitiga. AP-65 vigila lo primero; una decisión de impacto alto que nombra a sus afectados y nada más pasa AP-65 con la evaluación a medias. Desde esta norma `vault_ai_decision --assessment` registra probabilidad y severidad en las escalas 1-5 de `vault_risk_save` y la mitigación de cada afectado, y declara `evaluacion_por_afectado` (`completa` o `parcial`).

**Prevention:** Al registrar una decisión de impacto alto, pasar `--assessment` con una entrada por afectado: `vault_ai_decision ... --impact_level high --assessment '[{"affected": "usuarios finales", "likelihood": 3, "impact": 4, "mitigation": "refresco silencioso del token"}]'`. Una entrada mal formada se rechaza sin escribir nada (`INVALID_LIKELIHOOD`, `INVALID_IMPACT`, `INVALID_VALUE`); un afectado sin entrada deja la evaluación `parcial` y el envelope lo nombra en `hint`. `vault_audit` publica la lista de trabajo en `aiDecisionsWithoutPartyAssessment`.

Límites declarados: la norma sabe que cada afectado tiene su probabilidad, su severidad y su mitigación, no que estén bien estimadas; la evaluación del sistema de IA en su conjunto, a lo largo de su ciclo de vida, es de la organización.

### AP-79: Nota sin entrada autosuficiente

- **Severity:** low
- **Enforcement:** audit
- **Detected by:** vault_audit

Una nota que abre con una o tres líneas cortas obliga a quien no estuvo en la conversación que la escribió --un auditor humano, un agente externo-- a reconstruir el contexto antes de entenderla. La nota escalonada lo evita como un artículo de enciclopedia: una entrada (lead) de dos a cuatro oraciones que se sostiene sola --qué es, por qué importa, en qué estado está, de dónde sale-- y debajo las capas que crecen con el conocimiento: `## Contexto` (síntesis, antecedentes, relaciones), `## Detalle` (desarrollo, evidencia, consecuencias) y `## Fuentes`. El informe corto de dos o tres líneas solo vale para un registro de evento, y siempre enlaza con la nota completa de la que forma parte.

**Prevention:** Escribir primero la entrada y después las capas, solo cuando hay algo que decir en ellas: lo que todavía falta se declara en la nota como esbozo (`status: stub` con `expand_by`, PAT-2) y no se rellena (AP-45). Un registro de evento corto enlaza con su nota padre. `vault_audit` publica la profundidad en `notesDepth` (recuento por nivel, por tipo y la mediana de palabras de la entrada), la lista en `issues.notesWithoutLead` y las primeras en `nextActions` (categoría `note_without_lead`).

La nota que viene de una fuente la cita: `## Fuentes` dice de dónde sale. Una nota que afirma sin decir de dónde es una opinión con formato de nota, y por eso las tools que escriben desde el repo --el onboarding, `vault_code_module`, `vault_requirement_save`-- ponen la capa con la ruta, el documento o el fichero de donde sale.

Límites declarados: la norma sabe que la entrada existe y tiene cuerpo, no que sea cierta ni que resuma bien la nota; las notas que ya existían se informan para subirlas, nunca se rechazan, y `vault_write` no gana ninguna puerta nueva.

El criterio de "contenido real" es el de AP-11 y el del núcleo (`vault.kernel.contenido`): las mismas líneas y las mismas palabras. Los umbrales sí difieren y a propósito --la puerta bloquea la nota vacía, esta mide el nivel de una nota que ya existe--, pero las dos medidas no pueden divergir sobre qué es contenido (AP-57).

### AP-80: Arista de grafo sin sello epistémico ni confianza

- **Severity:** medium
- **Enforcement:** guard
- **Detected by:** sin detector declarado

Mezclar enlaces verificados en disco (`wiki_link`, `implements`, `supersedes`) con relaciones inferidas por heurística (`shared_tag`, `same_section`, `mentions`) o sugerencias ambiguas sin distinguir su origen lleva al agente a tratar conjeturas como hechos (AP-45). Cada arista consolidada en `99_Index/graph.json`, `graph-enriched.json` y `vault_subgraph` debe declarar `epistemic` en el vocabulario cerrado `('EXTRACTED', 'INFERRED', 'AMBIGUOUS')` y `confidence` en `[0.0, 1.0]`.

**Prevention:** Consolidar toda arista a través del dueño único `vault.grafo.aristas.consolidar_aristas` / `clasificar_arista_epistemica` y proyectar `stats.epistemic` desde `vault.grafo.refresco.ensamblar_grafo`.

### AP-81: Saturación de contexto sin presupuesto ni offloading a puntero

- **Severity:** high
- **Enforcement:** guard
- **Detected by:** sin detector declarado

Tratar la ventana de contexto de un agente LLM como un registro ilimitado en lugar de un presupuesto finito provoca que salidas masivas de terminal, lecturas completas y estructuras sin tope entierren las reglas críticas y colapsen la sesión tras 15-20 turnos. Toda consulta empaquetada respeta `budget_tokens` (`vault_context_pack`) y toda observación pesada se externaliza bajo `00_System/context-offload/` a un puntero compacto (~15 tokens) respetando `HARD_CAPS_CONTEXTO` (Modo A Harness Nativo y Modo B Standalone CLI/MCP).

**Prevention:** Usar `vault_context_pack --budget` y las primitivas `vault.kernel.presupuesto_contexto.evaluar_presion_contexto` / `offload_texto_a_puntero` respetando `HARD_CAPS_CONTEXTO` y contención AP-36.

### AP-82: Recurso adquirido sin Dispose/RAII, lease ni cierre ordenado

- **Severity:** high
- **Enforcement:** guard
- **Detected by:** sin detector declarado

Adquirir recursos escasos (archivos, locks, timers, subprocesos o temporales) sin un dueño de liberación determinista en orden LIFO e idempotente produce fugas de handles, bloqueos huérfanos y cierres sucios ante excepciones o señales `SIGTERM`/`SIGINT`. En los procesos internos del toolkit, toda composición de recursos usa `GestorDispose` (o `with`/`ExitStack`), leases renovables (`LeaseHeartbeat`) y `instalar_cierre_ordenado` sin ocultar la excepción original (AP-51).

**Prevention:** Envolver recursos en `vault.kernel.ciclo_ejecucion.GestorDispose`, renovar concesiones con `LeaseHeartbeat` y registrar cierre ordenado con `instalar_cierre_ordenado`.

### AP-83: Orquestación o lote sin DAG acíclico, compensación Saga ni checkpoint

- **Severity:** high
- **Enforcement:** guard
- **Detected by:** sin detector declarado

Ejecutar pipelines de múltiples pasos con un orden lineal implícito o aplicar lotes destructivos sin punto de compensación ni checkpoints deja el repositorio o el vault en estados intermedios inconsistentes tras un fallo parcial. Los pipelines internos del estándar declaran su DAG explícito validado con `graphlib.TopologicalSorter` (`vault_fix_all.DEPENDENCIAS_PASOS`) y las primitivas de lote usan `SagaPreSha` y `CheckpointLog` en `00_System/` (AP-36).

**Prevention:** Validar el orden de pasos mediante `vault_fix_all.orden_topologico_pasos` (`TopologicalSorter`) y respaldar lotes críticos con `vault.kernel.ciclo_ejecucion.SagaPreSha` y `CheckpointLog`.

### CN-01: Kebab-case filenames -- nombres de archivo en minúsculas con guiones

- **Severity:** high
- **Enforcement:** guard
- **Detected by:** vault_audit

Los archivos .md del vault deben usar kebab-case: minúsculas, palabras separadas por guiones, sin espacios ni caracteres especiales. vault_write aplica slugify() automáticamente al título para generar el filename. Ej: 'ADR-001 Auth Decision' → adr-001-auth-decision.md.

**Prevention:** Siempre usar vault_write para crear notas. Nunca crear archivos .md directamente.

### CN-02: Numbered folder structure -- secciones numeradas como únicos destinos

- **Severity:** high
- **Enforcement:** guard+audit
- **Detected by:** vault_section_index, vault_norms

Solo las secciones numeradas del registro canónico (vault_registry.SECTIONS, fuente de verdad única -- PAT-1) son destinos válidos para notas. Crear carpetas ad-hoc o escribir en la raíz viola este estándar (ver AP-15). NO duplicar la lista aquí: consultarla con vault_folder_registry o vault_registry. Desde v41.2 un vault puede declarar secciones propias NN_Nombre en 00_System/secciones.json con vault_section (números libres del registro, vault_registry.NUMEROS_PROPIOS); declaradas cuentan como sección para el contrato de nota, el audit y los índices. Lo que no se declara sigue siendo CN-02.

**Prevention:** Elegir la sección más apropiada del vocabulario estándar. AP-15 para raíz del vault.

### CN-03: Standard status vocabulary -- vocabulario canónico de meta.status

- **Severity:** low
- **Enforcement:** audit
- **Detected by:** vault_norms

El campo meta.status (o status en frontmatter) debe usar solo valores de vault_norms.STATUS_VOCAB (fuente única, v38 -- unifica el vocabulario CN-03 original con el ciclo de vida del spec §status): planned | draft | in-progress | reviewed | approved | implemented | verified | deprecated | obsolete | archived | stub | template. Valores fuera del vocabulario rompen filtros de vault_list y vault_audit.

**Prevention:** Usar solo valores de STATUS_VOCAB. vault_norms --audit los valida (CN-03).

### CN-04: Note opens with its title -- la nota abre con su título como H1

- **Severity:** low
- **Enforcement:** guard
- **Detected by:** vault_audit

El cuerpo de una nota empieza con su título como encabezado H1. Hasta v40.34 `vault_write`, `vault_knowledge_save` y `vault_ai_decision` lo dejaban solo en el frontmatter, y la nota abierta fuera de Obsidian --un editor de texto, un visor de Markdown, un diff-- empezaba en la primera frase o en una línea de metadatos sin decir qué era. El vault tiene que seguir siendo legible sin la herramienta que lo generó.

**Prevention:** Escribir por las tools: `vault.kernel.contenido.con_titulo` antepone el H1 y respeta uno que ya venga.

### CN-05: One body, one owner -- un cuerpo, un dueño

- **Severity:** medium
- **Enforcement:** guard
- **Detected by:** sin detector declarado

Un cuerpo de código tiene un dueño, y ese dueño es el único sitio donde se escribe. Medido el 2026-10-28 sobre `scripts/`, `vault/` y `cli/`: 39 nombres de función definidos en más de un módulo --19 de ellos `slugify`, con 15 sombras puras que delegaban en el dueño sin decirlo-- y un par de definiciones byte a byte idénticas en `vault/kernel/proyectos.py`, donde la segunda tapaba a la primera sin que nada lo dijera. Un cuerpo copiado es una promesa de que las dos copias se portan igual; esa promesa se rompe sola, sin ruido, en cuanto una de las dos cambia. Por eso la norma no se conforma con "no escribas el mismo cuerpo dos veces": nombra al dueño, y el guard mide lo que ya está copiado para que la deuda se vea y no se herede.

**Prevention:** Buscar el dueño antes de escribir: si el cuerpo existe, se importa; si no, se escribe en el dueño y se llama desde donde haga falta. `vault_clones` mide por AST lo que se cuela, y los duplicados que no se pueden fusionar --porque fusionarlos cruzaría una frontera de contexto o crearía un módulo para un solo uso-- se declaran con su motivo escrito en una baseline que solo encoge.

### PAT-1: Canonical source anchoring

- **Severity:** N/A
- **Enforcement:** recommended
- **Detected by:** vault_audit

Un dominio = una nota canónica rica. Todas las referencias desde otros contextos son [[wiki-links]] a esa nota canónica, nunca copias del contenido.

**Prevention:** N/A -- es el patrón correcto. Aplicar siempre al crear documentación.

### PAT-10: Taxonomía de operaciones de lógica de negocio y catálogo oficial de patrones

- **Severity:** N/A
- **Enforcement:** recommended
- **Detected by:** vault_code_query, vault_pattern_list

Todo escaneo de capacidades, flujos y patrones sobre un repositorio (propio o de terceros) clasifica cada capacidad en las ocho operaciones universales de lógica de negocio (`auth`, `rule`, `lifecycle`, `workflow`, `transform`, `event`, `integration`, `query` -- o `unclassified` si falta evidencia verificable, AP-45), sin acoplar el estándar a un dominio concreto como ERP. Al mismo tiempo, cualquier patrón de diseño, arquitectura, concurrencia o resiliencia detectado o registrado debe usar su nombre oficial reconocido en la industria (GoF, Fowler PoEAA, Evans DDD, Hohpe EIP, Cockburn, Richards & Ford, Nygard) desde el catálogo canónico único (`patrones_diseno.CATALOGO_PATRONES`).

**Prevention:** N/A -- es el patrón correcto. Un tercero o agente comprende la lógica de negocio de un proyecto por operaciones universales y nombres de patrón estándar sin ruido de normas internas del mantenedor ni nombres inventados.

### PAT-11: Navegación Grafo primero y análisis estructural compacto

- **Severity:** N/A
- **Enforcement:** recommended
- **Detected by:** vault_subgraph, vault_graph, vault_preferences

Antes de lanzar búsquedas amplias sobre decenas de archivos crudos quemando ventana de contexto, el agente consulta el reporte estructural compacto (`vault_subgraph --report`: God Nodes, comunidades y puentes), explica nodos clave (`--explain`) o traza rutas mínimas (`--path A B`). `vault_preferences --adapters` publica la directiva 'Grafo primero' en los adaptadores generados para clientes externos.

**Prevention:** N/A -- es el patrón correcto. Reduce el consumo de tokens de exploración manteniendo 100 % ejecución local en Python stdlib sin BD ni embeddings.

### PAT-12: Forma documental con presupuesto

- **Severity:** N/A
- **Enforcement:** recommended
- **Detected by:** vault_write, vault_audit

Toda nota documental que un agente escribe puede declarar su forma (`document_shape`) entre las del dueno (`vault.kernel.redaccion.ESPECIFICACIONES_FORMA`), y cada forma lleva un presupuesto de lineas y palabras min/nominal/max calibrado con percentiles del corpus de notas reales -p50 nominal, p75-p90 techo-, no a ojo. La forma exige secciones concretas (alcance, hallazgos, evidencia...), estampa vocabulario epistemico y da al escritor un molde verificable en vez de una pagina en blanco.

**Prevention:** El presupuesto se calibra contra el corpus y vive en su dueno (`redaccion.py`); ninguna tool lo duplica ni lo copia a mano. La entrega del veredicto es `shape_review`, no un error: quien escribe decide si completa las secciones recomendadas o elige una forma mas corta. Consistente con PAT-9 en el criterio (presupuesto medido, no intuicion) y distinto en la frontera de mutacion: el esquema generado tiene maximo duro porque lo escribe una tool; la nota documental informa porque escribe un agente con criterio.

### PAT-2: Stub enrichment gradient

- **Severity:** N/A
- **Enforcement:** recommended
- **Detected by:** vault_graph_fix, vault_audit

Un stub con ≥3 líneas reales se enriquece progresivamente en cada sesión que lo toca. La eliminación solo aplica a skeletons (AP-11) y deceptive skeletons (AP-20).

**Prevention:** N/A -- es el patrón correcto.

### PAT-3: Duplicate chain resolution

- **Severity:** N/A
- **Enforcement:** recommended
- **Detected by:** vault_audit, vault_change_log, vault_write

Algoritmo estándar para resolver duplicados: identificar canónica (más backlinks, más contenido, ubicación más apropiada) → change_log --action deleted → mover a 10_Migrated/ → actualizar wiki-links rotos → verificar con vault_audit.

**Prevention:** N/A -- es el algoritmo de resolución.

### PAT-4: Phased audit execution

- **Severity:** N/A
- **Enforcement:** recommended
- **Detected by:** vault_drift_detect, vault_audit, vault_write, vault_change_log

Las auditorías masivas se ejecutan en 4 fases atómicas: 1-Snapshot (vault_drift_detect --mode snapshot), 2-Detección (vault_audit), 3-Resolución (vault_write, vault_change_log), 4-Verificación (vault_drift_detect --mode report).

**Prevention:** N/A -- es el protocolo de auditoría.

### PAT-5: Frontmatter as provenance chain

- **Severity:** N/A
- **Enforcement:** recommended
- **Detected by:** vault_write, vault_audit

Los campos id + createdAt + updatedAt + agent + migratedFrom (si aplica) forman una cadena de custodia completa. Sin esta cadena es imposible auditar de dónde vino un dato o qué agente lo introdujo.

**Prevention:** N/A -- vault_write genera estos campos automáticamente.

### PAT-6: Semantic graph enrichment -- enriquecimiento periodico del grafo

- **Severity:** N/A
- **Enforcement:** recommended
- **Detected by:** vault_graph_merge, vault_audit

Ejecutar vault_graph --typed al final de cada sesion productiva para generar graph-enriched.json con predicates semanticos unificados. El grafo enriquecido combina wiki-links, entity relations y code relations en un solo grafo consultable con filtros por predicate, cardinalidad y tipo de nodo. Esto habilita busquedas de conocimiento semanticas y analisis de impacto con tipos.

**Prevention:** N/A -- es el patron correcto. Agregar vault_graph --typed al session protocol como paso automatico antes de vault_audit.

### PAT-7: Desacuerdo legítimo declarado -- contradicts entre notas

- **Severity:** N/A
- **Enforcement:** recommended
- **Detected by:** vault_fuente_unica, vault_context_pack

Cuando dos notas sostienen cosas incompatibles y el desacuerdo es legítimo, una de ellas lo declara en su frontmatter con el predicado de la ontología `contradicts` (`contradicts: ["[[otra-nota]]"]`). `vault_fuente_unica` deja de contar ese conflicto como deuda AP-05 y lo publica en `declared_disagreements`, y `vault_context_pack` entrega los dos lados cuando selecciona uno, con `disagrees_with`. Es la respuesta de la LLM Wiki de Karpathy a las contradicciones: el lint las señala, y las que son reales se conservan como tales en vez de resolverse eligiendo un ganador.

**Prevention:** N/A -- es el patrón correcto. No añade un valor de `status`: el vocabulario es cerrado y el desacuerdo es una relación entre dos notas, no un estado de una.

### PAT-8: Respuesta compilada en el wiki

- **Severity:** N/A
- **Enforcement:** recommended
- **Detected by:** vault_ingest

Una respuesta que sintetiza varias notas y valdrá en otra sesión se guarda como página del vault en vez de perderse con la conversación. Es la consulta de la LLM Wiki de Karpathy: las buenas respuestas vuelven al wiki con sus citas. `vault_ingest --desde-pack` la escribe como un solo borrador que cita en `related:` y en el cuerpo las notas del paquete de `vault_context_pack` del que salió.

**Prevention:** N/A -- es el patrón correcto. La síntesis nace en `draft` y con integridad baja: no vale como conocimiento revisado hasta que una persona la revise. Un paquete que no incluye ninguna nota del vault se rechaza: una síntesis sin fuentes no es una página del wiki.

### PAT-9: Esquema del agente generado

- **Severity:** N/A
- **Enforcement:** recommended
- **Detected by:** vault_preferences, vault_doc_counts

El fichero que un agente lee en cada tarea --`AGENTS.md`, `CLAUDE.md`…-- se genera desde los registros del vault y no se escribe a mano: el mapa de carpetas, la regla de nombres (CN-01), dónde viven las decisiones, el comando de pruebas que el dueño declara y el protocolo de sesión. Es la capa de esquema de la LLM Wiki de Karpathy, y el AGENTS.md corto que dice dónde viven las decisiones de Torti Code. Tiene un presupuesto de líneas: un esquema largo se lee en diagonal. En este repo, `AGENTS.md` y `CLAUDE.md` son manuales y el mismo presupuesto se mide sobre ellos: el detalle va a documentos enlazados.

**Prevention:** N/A -- es el patrón correcto. Lo que crece con el vault --las preferencias del dueño-- se recorta apuntando a la lista completa; si la parte derivada sola no cabe, se acorta el registro que la produce, no el presupuesto. En el repo, lo que no cabe en el contrato raíz se mueve a un documento enlazado con su dueño y su fecha. El adaptador es entrega, no enforcing: la política se aplica en la frontera de mutación.

### SP-01: Delete protocol -- change_log obligatorio antes de eliminar

- **Severity:** critical
- **Enforcement:** audit
- **Detected by:** vault_norms

Antes de eliminar cualquier nota del vault, el agente DEBE llamar: vault_change_log --action deleted --path <nota> --reason <motivo>. Sin este registro, la nota desaparece sin rastro auditado.

**Prevention:** Regla de gobernanza: verificar en .change-log.jsonl antes de delete. Si no hay entrada → llamar vault_change_log primero, luego eliminar.

### SP-02: Forward-link verification -- buscar antes de linkar

- **Severity:** high
- **Enforcement:** guard
- **Detected by:** vault_graph, vault_audit

Antes de escribir [[nombre-nota]] en contenido, verificar que la nota destino ya existe: vault_search(query:'nombre-nota'). Si no hay resultado, escribir en texto plano hasta que la nota exista. vault_write advierte con ghost_links[] (no bloquea) si el target no existe.

**Prevention:** vault_search() antes de cada [[wiki-link]] nuevo. No crear links especulativos.

### SP-03: Session snapshot pattern -- delta antes de operaciones masivas

- **Severity:** medium
- **Enforcement:** audit
- **Detected by:** vault_delta

Antes de cualquier operación masiva (migración, rename en lote, vault_tags --rename múltiple, delete en lote), capturar snapshot con vault_delta --snapshot. Permite detectar regresiones y calcular impacto real de la operación.

**Prevention:** PAT-4 (phased audit): snapshot → operación → vault_audit() → comparar score. vault_delta --snapshot antes de cada sesión con cambios masivos.

### SP-04: Sesión MCP por HTTP sin credencial -- cualquier proceso local la abre

- **Severity:** critical
- **Enforcement:** guard
- **Detected by:** sin detector declarado

El transporte HTTP/SSE del servidor MCP acepta sesiones sin token, responde con CORS abierto o atiende un `Host` que no es el suyo. Escuchar en 127.0.0.1 no lo impide: el navegador del usuario también vive ahí, y una página cualquiera podía abrir `/sse`, leer el `sessionId` e invocar `vault_delete` por `/message`. Desde v41.3 alcanza a todo servicio HTTP local del toolkit: `vault_token_service` tampoco pedía credencial, y un formulario de cualquier página podía hacerle `POST /stop` o leer un flujo con el texto del prompt guardado.

**Prevention:** Token por `VAULT_MCP_TOKEN` o generado al arrancar (default cerrado), comparado en tiempo constante; `Origin` presente → 403; `Host` distinto de 127.0.0.1/localhost → 403 (DNS rebinding); sin CORS; cada respuesta solo a su sesión. stdio no abre puerto y no cambia. Lo ejerce `tests/test_mcp_http_seguridad.py` contra el servidor real, y `vault_produccion` (puerta 21) falla si la promesa `superficie_expuesta` se queda sin ese ejecutor. El servicio de tokens aplica las mismas tres comprobaciones con `VAULT_TOKEN_SERVICE_TOKEN` o un token generado que deja en el vault, junto al fichero de puerto, para su cliente; lo ejerce `tests/test_token_service_seguridad.py`.

### SP-05: Separación Ejecutor-Curador y trazabilidad de banderas en la Fábrica de Conocimiento

- **Severity:** high
- **Enforcement:** guard
- **Detected by:** sin detector declarado

Un agente ejecutor que edita directamente el conocimiento canónico (`03_Decisions/`, `07_Knowledge/`, `08_Runbooks/`, `17_Preferences/`) durante una tarea en caliente introduce deriva, contradicciones silenciosas y vector de envenenamiento. SP-05 formaliza el circuito cerrado Ejecutor → Bandera (`00_System/.flags.jsonl`, `FLAG-NNN` con `scan_poison`) → Curador batch (`vault_propagate --curate-plan/--curate-apply`, estampado de `source_flags`/`trace_ref`, `PAT-7` para desacuerdos y reporte en `19_Audits/curation/`).

**Prevention:** Asignar `VAULT_MCP_ROL=ejecutor` (stdio) o `VAULT_MCP_TOKENS=ejecutor:<t>` (HTTP/SSE) a agentes ejecutores: solo acceden a herramientas `lector` y señales acotadas (`vault_ronda`, `vault_log_error`). Levantar señales con `vault_ronda --flag` (pre-vuelo `scan_poison` obligatorio) y curar en lote bajo perfil `operador` con `vault_propagate --curate-plan` / `--curate-apply` / `--mark-contradicts`.

### SP-06: Madurez progresiva XP y disciplina Augmented Coding (opt-in)

- **Severity:** high
- **Enforcement:** guard
- **Detected by:** sin detector declarado

Adoptar velocidad de generación asistida por LLM sin progresión de prácticas XP (holgura explícita, TDD rojo-verde-refactor, iteraciones pequeñas con revisión humana) convierte la IA en un multiplicador de deuda técnica y regresiones. SP-06 activa de forma opt-in `xp_level: 1..4` en `00_System/reglas.json` (validación O(1) fail-closed): Nivel 1 habilita clasificación `buffer: critical|optional` en requisitos; Nivel 2 bloquea pasar requisitos a `implemented`/`verified` sin evidencia `test_result: pass` en `15_Tests/` y escala `NO_TESTS_TOUCHED` a `blocker` en `vault_code_review`; Nivel 3 avisa ante diffs monolíticos y exige revisor humano válido (`AP-64`); Nivel 4 exige `xp_prerequisites` verificados (`tdd_pass: true`, `human_pair_review: true`).

**Prevention:** Declarar `xp_level` (1..4) en `00_System/reglas.json` solo cuando el proyecto adopta progresivamente XP; clasificar historias con `vault_requirement_save --buffer critical|optional`; registrar evidencia de tests en `15_Tests/` antes de cerrar requisitos; revisar diffs incrementales con `vault_code_review --reviewer <persona>` y emitir cláusula compacta en adaptadores con `vault_preferences --adapters`.

### SP-07: Compactación adaptativa en 5 umbrales y recordatorios JIT por eventos

- **Severity:** medium
- **Enforcement:** guard
- **Detected by:** sin detector declarado

Esperar a que la ventana se llene al 100% para resumir 'todo o nada' y confiar únicamente en el system prompt inicial tras 15-20 llamadas degrada al agente en sesiones largas. SP-07 aplica una escalera progresiva en 5 umbrales (`70%` telemetría, `80%` enmascarado a punteros ~15 tokens, `85%` poda rápida sin LLM, `90%` enmascarado agresivo, `99%` volcado íntegro + compactación preservando turnos recientes) e inyecta recordatorios breves disparados por eventos (`tool_error`, `consecutive_reads >= 5`, `post_code_edit`) con `role='user'` en Harness Nativo y en `vault_says` en Standalone.

**Prevention:** Invocar `vault.kernel.presupuesto_contexto.compactar_observaciones` y `evaluar_triggers_jit` en cada turno del harness o vía `vault_context_pack` y `vault_voice`.
