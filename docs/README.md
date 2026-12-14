# Documentación

<!-- propiedad: CARLOS IVAN CM · revisión: manual -->

Índice de `docs/`. La fuente normativa es el
[manifiesto](../vault-obsidian-architecture.md); lo de aquí lo explica, lo
deriva o lo archiva.

La clase de cada documento —tutorial, guía, referencia o explicación, más
`registro` e `indice`— la declara `vault_registry.DOCS_DEL_REPO`, y no se
mezclan en un mismo documento. Si es tu primera vez, empieza por el
[Tutorial](TUTORIAL.md): un recorrido de quince minutos que un test ejecuta en
cada cambio.

## Para agentes

| Documento | Para qué |
|---|---|
| [Contrato raíz](../AGENTS.md) | Lo que el agente lee en cada sesión: reglas, comandos y enlaces |
| [Índice de agentes](AGENTES/README.md) | Puerta a reglas, fuentes, comandos, cierre y trampas |
| [Reglas](AGENTES/REGLAS.md) | Las 8 reglas con su porqué y sus ejemplos |
| [Servicio](AGENTES/SERVICIO.md) | Las tres capacidades y sus límites |
| [Fuentes](AGENTES/FUENTES.md) | Dónde se declara cada dato canónico |
| [Comandos](AGENTES/COMANDOS.md) | Comandos y ejemplos largos |
| [Cierre](AGENTES/CIERRE.md) | Qué exige cada carril y cómo cerrar un cambio |
| [Trampas](AGENTES/TRAMPAS.md) | Guards, baselines y regla 7 en la práctica |

## Instalar y operar

| Documento | Para qué |
|---|---|
| [Tutorial](TUTORIAL.md) | Primer uso de principio a fin: crear un vault, guardar, buscar, sustituir una decisión, contexto e historia |
| [Instalación limpia](INSTALACION-LIMPIA.md) | Quitar instalaciones previas, instalar la wheel, registrar el MCP y comprobar el handshake |
| [Variables de entorno](ENTORNO.md) | Cada variable que el estándar lee, con tipo, default y quién la lee (derivado del registro) |
| [Guía de construcción](GUIA-DE-PRODUCCION.md) | Las promesas hechas a quien instala, y quién las ejerce |
| [Disponibilidad de tools](DISPONIBILIDAD-DE-TOOLS.md) | Qué tools están activas en runtime instalado, MCP o checkout (derivado) |
| [Contrato del presupuesto de contexto](CONTRATO-CONTEXT-PACK.md) | Garantías de `vault_context_pack`, preferencias `must`, `history_excluded` y frescura del índice |
| [Contrato de descubrimiento](CONTRATO-DESCUBRIMIENTO.md) | Cómo el MCP descubre los vaults y qué garantiza al hacerlo |
| [Evidencia de release](RELEASE-EVIDENCE.md) | La evidencia ligada al candidato que exige el flujo de release |
| [Métricas](METRICAS.md) | Métricas de desarrollo y de producto — derivado: se regenera con `vault_metricas --doc` |
| [Evolución hacia un toolkit instalable](EVOLUCION-PRODUCTO-INSTALABLE.md) | De la copia de carpetas a la wheel |
| [Skills](SKILLS.md) | Capacidades del vault expuestas a un agente |

## Trabajar con un vault

| Documento | Para qué |
|---|---|
| [Onboarding](MODO-AGENTICO-ONBOARDING.md) | Poblar un vault desde un proyecto que no tenía |
| [Orquestación y ciclo de vida](MODO-AGENTICO-ORQUESTACION.md) | Marco transversal de ejecución durable, DAG, ACID, resiliencia y patrón `Dispose`/RAII |
| [Sanación](MODO-AGENTICO-SANACION.md) | Adaptar un vault preexistente sin borrar nada |
| [Concurrencia](CONCURRENCIA.md) | Varios agentes o personas sobre un mismo vault: qué garantiza el lock y qué no |
| [Adaptar sin fork](FORK.md) | Extender el estándar desde el vault (carpetas, reglas de frontmatter, hook) y qué hacer si aun así se hace un fork |
| [Hotfix](HOTFIX.md) | Corregir una versión ya publicada sin saltarse puertas ni la autorización |
| [Inventarios con vault_insights](INSIGHTS.md) | Inventariar y comparar vaults de forma portable |

## Arquitectura

| Documento | Para qué |
|---|---|
| [Arquitectura](ARQUITECTURA.md) | Contextos acotados y fronteras — derivado: se regenera con `vault_arch --blueprint` |
| [Gobierno del estándar](GOBIERNO.md) | Qué es una norma, la escalera de enforcement, qué es ley del consumidor vs del mantenedor, el mapa capacidad→grupo→tool y el vocabulario — derivado: se regenera con `vault_servicio --doc` |
| [Mapa del manifiesto](MAPA-MANIFIESTO.md) | Cada titular de nivel 2 del manifiesto clasificado: qué es norma, qué es guía, qué es registro — cruzado por `test_mapa_manifiesto.py` |
| [Puertas de cierre](PUERTAS.md) | Qué mide cada puerta, cómo se arregla y por qué existe — derivado de `vault_gate.PUERTAS` y de los docstrings: se regenera con `vault_gate --fix-doc` |
| [Carriles de verificación](CARRILES.md) | Qué exige cada carril (`dev`, `merge`, `release`) y qué bloquea — derivado de `carriles.py` con `vault_gate --fix-doc` |
| [Plano de construcción](BLUEPRINT.md) | Derivado de los registros: se regenera con `vault_blueprint --blueprint`, no se edita |
| [Mapa de conteos y registros](MAPA-CONTEOS-Y-REGISTROS.md) | Inventario vivo de archivos que fijan cifras, registros, baselines, aserciones y sus regeneradores |
| [Inventario de características](INVENTARIO-DE-CARACTERISTICAS.md) | Cada característica del baúl (onboarding, generación de baúles, secciones…) con sus tools, módulos, cableado y la tabla de seguimiento de lo implementado sin cablear |
| [Auditoría de gobierno](AUDITORIA-DE-GOBIERNO.md) | Normas, lógica de negocio, memoria del baúl y procedimientos contrastados con lo que el toolkit hace cumplir: 12 hallazgos con evidencia y plan de arreglo |
| [Inventario de procesos](INVENTARIO-DE-PROCESOS.md) | Cada proceso con etapas (write path, curación, sanación, orquestación…) con su cableado y su veredicto: completo, parcial, corto, incompleto o roto |
| [Glosario del baúl](GLOSARIO.md) | Cada concepto (memoria, recuerdo, dueño, origen, estado, grafo, norma, guard, hook…) uno a uno con su mecanismo, y las brechas medidas |
| [RDD del baúl](RDD.md) | Qué es VOA, ventajas y límites, y los requisitos de dominio derivados del glosario (borrador) |
| [Plan de cierre](PLAN-DE-CIERRE.md) | Cada brecha del glosario y requisito del RDD con su cambio, su prueba, su carril y su estado |
| [Plan de robustez del onboarding](PLAN-ONBOARD-ROBUSTEZ.md) | Soluciones a los hallazgos de la prueba real (morluto/rea): timeout, residuo de 0 bytes, tests como módulos y curación del vault |
| [Plan de curación del repo](PLAN-CURE.md) | Puesta en orden del repo y del vault: planeación de los dos análisis del 2026-12-04; no ejecuta nada sin OK por sprint |
| [Hallazgos de `rea`](HALLAZGOS-REA-2026-12.md) | Iteración con evidencia sobre el repo y el vault de `rea`: código, normas, onboarding, texto, grafo y salud, con 10 propuestas priorizadas |
| [Seis capas conceptuales](architecture/layers.md) | Piezas y responsabilidades |
| [Mapa de capas](architecture/MAPA-CAPAS.md) | Inventario y control por capas (1–6) y dónde se edita cada pieza |
| [Constitución arquitectónica](architecture/CONSTITUCION-ARQUITECTONICA.md) | Principios de arquitectura que no se negocian |
| [ADR](adr/) | Decisiones de arquitectura registradas |
| [Normas](sdd/04-antipatterns.md) | Catálogo AP/PAT/SP/CN derivado de `vault_norms_catalog`; cada norma es un paquete en [`normas/`](../normas/) con su `porque.md` |
| [SDD](sdd/) | Principios, máquinas de estado, implementación, uso y antipatrones |
| [Esquemas de nota por versión](../schemas/README.md) | JSON Schema del frontmatter por versión mayor — derivado: se regenera con `vault_esquema --sync` |

## Decisiones (ADR)

| ADR | Decisión |
|---|---|
| [0001](adr/0001-hybrid-toolkit-runtime-distribution.md) | Distribución híbrida de toolkit y runtime documental |
| [0002](adr/0002-puente-scripts-impl.md) | Puente `scripts` → `_impl` en la wheel instalada |
| [0003](adr/0003-campos-conservados-al-re-guardar.md) | Un campo no pasado conserva su valor al re-guardar |
| [0004](adr/0004-evaluacion-de-skills-con-y-sin-skill.md) | Evaluar una skill con y sin ella |
| [0005](adr/0005-extensiones-declarativas.md) | Extender el estándar sin cargar código ajeno |
| [0006](adr/0006-saldar-lo-prometido-sin-escritor.md) | Saldar lo prometido sin escritor (RDD-13) |
| [0007](adr/0007-bloque-de-identidad-comun.md) | Bloque de identidad común (RDD-1 a RDD-4) |
| [0008](adr/0008-un-solo-campo-de-estado.md) | Un solo campo de estado (RDD-5) |
| [0009](adr/0009-relaciones-tipadas.md) | Relaciones tipadas opcionales (RDD-8 a RDD-10) |
| [0010](adr/0010-subtipo-y-gobierno-del-ciclo.md) | Subtipo, hooks, RACI y excepción declarada |
| [0011](adr/0011-reglas-json-es-del-responsable.md) | `reglas.json` es del responsable humano |
| [0012](adr/0012-afirmaciones-y-banco-de-indagar.md) | Afirmaciones con evidencia y banco de `vault-indagar` |
| [0013](adr/0013-memoria-y-recuerdo-en-el-manifiesto.md) | Memoria y recuerdo en el manifiesto (B9, aceptado) |
| [0014](adr/0014-custodia-y-confidencialidad.md) | Custodia y confidencialidad (B11, aceptado) |
| [0015](adr/0015-raci-por-tipo-de-nota.md) | RACI por tipo de nota (B12, aceptado) |
| [0016](adr/0016-veredicto-medido-por-proceso.md) | Veredicto medido por proceso con etapas (RDD-20, aceptado B) |
| [0017](adr/0017-created-como-alias-de-createdat.md) | `created` como alias de lectura de `createdAt` (RDD-1, aceptado B) |
| [0018](adr/0018-direccion-de-memoria.md) | Dirección de memoria: zona › estante › nota › sección (RDD-22, aceptado D) |
| [0019](adr/0019-transparencia.md) | Transparencia: nada se omite sin un campo que lo diga (RDD-23, aceptado C) |
| [0020](adr/0020-topico-del-conocimiento.md) | Tópico del conocimiento: de qué trata un recuerdo (RDD-24, aceptado B) |
| [0021](adr/0021-idioma-de-los-identificadores.md) | Idioma de los identificadores (MP-12, aceptado B) |
| [0022](adr/0022-un-solo-significado-de-capa.md) | Un solo significado para «Capa N» (DISP-1, propuesto) |
| [0023](adr/0023-calentamiento-que-cambia-garantias.md) | Tres ahorros de latencia que cambian una garantía (ESC-9, D1 y D2 aceptadas A) |
| [0024](adr/0024-d3-traza-sobre-1mb-y-cold-start-linux.md) | D3 sale de C: la traza supera 1 MB y el cold-start de Linux se declara (D3-A aceptada) |

## Producto

| Documento | Para qué |
|---|---|
| [Visión de producto](product/overview.md) | Propósito, promesas y límites |
| [PRD de la CLI](product/prd-cli.md) y [del MCP](product/prd-mcp.md) | Requisitos de cada superficie |
| [Contrato de runtime](product/runtime-contract.md) | Qué garantiza la instalación |
| [Roadmap](product/roadmap/) | CLI y MCP |
| [Informe base](product/baseline-report.md) | Punto de partida de la productización |

## Auditorías

Informes fechados. No se reescriben: un hallazgo posterior va en un informe nuevo.

| Fecha | Documento |
|---|---|
| 2026-11-30 | [Auditoría de skills y documentos](auditorias/2026-11-30-auditoria-skills-y-documentos.md) |
| 2026-11-30 | [Copias en `%TEMP%` y onboarding de BuilderX](auditorias/2026-11-30-auditoria-copias-temp-y-builderx.md) |
| 2026-11-30 | [Plan: ideas de rsc-harness](auditorias/2026-11-30-plan-ideas-rsc-harness.md) |
| 2026-11-29 | [Lecciones por familia](auditorias/2026-11-29-lecciones-por-familia.md) |
| 2026-11-29 | [Registro de errores y patrones de la rama](auditorias/2026-11-29-registro-de-errores-y-patrones.md) |
| 2026-10-01 | [Comparativa de comportamiento v34.1 / v40.34](auditorias/2026-10-01-comparativa-v34-v40.md) |
| 2026-09-25 | [Análisis y hallazgos del repositorio](auditorias/2026-09-25-analisis-del-repositorio.md) |
| sin fecha | [Estado de entrega de la ronda workspace-miniserver](auditorias/workspace-miniserver-delivery-status.md) |
| sin fecha | [Plan de referencia de contención en macOS](auditorias/macos-containment-reference-plan.md) (no implementado) |
| derivado | [Auditoría funcional del toolkit](auditorias/auditoria-toolkit.md) — se regenera con `vault_toolkit_audit` |

## Archivo

Documentos que cumplieron su función y se conservan como registro (no-derogación).

| Documento | Origen |
|---|---|
| [Cuerpo del PR del checkpoint 3](archivo/2026-pr-checkpoint-3-gobernanza.md) | `PR_BODY.md` de la raíz |
