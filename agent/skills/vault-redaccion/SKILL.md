---
name: vault-redaccion
description: "Trigger: before writing or rewriting a note that others will read (audit, report, synthesis, decision, reference, minutes, essay, article, memoir, outline, executive summary). Chooses the document shape, applies the 12-operation cycle, stamps epistemic markers and reads the `shape_review` that `vault_write --shape` returns."
allowed-tools: Bash(vault *) Read Grep
argument-hint: "[--shape resumen|sintesis|sintesis_ejecutiva|informe|reporte|decision|auditoria|referencia|minuta|acta|ensayo|articulo|memoria|esquema]"
entry-point: none
version: "1.1"
---

# vault-redaccion (v1.1)

Cómo se escribe una nota del vault para que no sea ambigua, corta ni pobre en contenido. La fuente de verdad es el código, no esta skill: las 14 formas, sus presupuestos, las secciones recomendadas, los 5 niveles epistémicos y las 12 operaciones viven en `vault/kernel/redaccion.py` (`ESPECIFICACIONES_FORMA`, `OPERACIONES_DE_REDACCION`, `NIVELES_EPISTEMICOS`). Si esta skill y el código divergen, gana el código.

---

## Cuándo invocarla

- Antes de escribir una nota de auditoría, informe, síntesis, reporte de métricas, decisión, referencia, minuta, acta, ensayo, artículo, memoria o esquema.
- Al reescribir una nota que alguien señaló como ambigua, corta o sin evidencia.
- Al cerrar una ronda, para elegir la plantilla correcta de la nota de sesión (que **no** lleva forma; ver abajo).

---

## 1. Las 12 operaciones del ciclo de redacción

El ciclo tiene tres etapas. Cada operación produce una sección o dato concreto; el escritor las aplica en orden y verifica el criterio de salida antes de pasar a la siguiente.

### Etapa 1: Comprensión y extracción

| Operación | Qué hace | Qué produce | Formas que alimenta | Criterio de salida |
|---|---|---|---|---|
| **Sintetizar** | Unir ideas de varias fuentes en un concepto nuevo y breve | Idea principal + Puntos clave | `resumen`, `sintesis`, `sintesis_ejecutiva` | El concepto es reconocible sin leer las fuentes |
| **Analizar** | Desglosar un texto en partes para entender estructura y datos | Secciones de análisis | `informe`, `auditoria`, `ensayo` | Cada parte citada con su ubicación en el original |
| **Extraer** | Sacar datos puntuales, cifras o citas textuales sin modificar | Cifras y datos en tabla o lista | `reporte`, `referencia` | Cada dato lleva fuente (archivo:línea, comando, URL) |
| **Esquematizar** | Organizar la información de forma jerárquica | Jerarquía + Detalle por rama | `esquema` | La jerarquía se lee de arriba abajo sin ambigüedad |

### Etapa 2: Transformación y redacción

| Operación | Qué hace | Qué produce | Formas que alimenta | Criterio de salida |
|---|---|---|---|---|
| **Parafrasear** | Explicar las ideas del original con palabras propias | Cuerpo de la forma elegida | `resumen`, `informe`, `ensayo` | El significado sobrevive la reescritura |
| **Condensar** | Reducir un texto extenso a lo estrictamente esencial | Idea principal + Puntos clave | `resumen`, `sintesis_ejecutiva` | Cada punto clave responde a una idea del original |
| **Desarrollar** | Expandir una idea con detalles, ejemplos y contexto | Secciones de desarrollo y evidencia | `informe`, `ensayo`, `articulo` | La idea original es reconocible en el desarrollo |
| **Documentar** | Registrar información, hechos o procesos formal y ordenadamente | Contrato + Ejemplos | `referencia`, `reporte` | Alguien que no estuvo presente puede seguir el proceso |

### Etapa 3: Pulido y entrega

| Operación | Qué hace | Qué produce | Formas que alimenta | Criterio de salida |
|---|---|---|---|---|
| **Estructurar** | Darle orden lógico al documento | Secciones recomendadas en orden | todas | Las secciones recomendadas están presentes y ordenadas |
| **Revisar** | Verificar ortografía, gramática, coherencia y estilo | Texto corregido | todas | Cero hallazgos de `vault_validate` y `shape_review` sin recomendaciones |
| **Editar** | Recortar o reorganizar para mejorar claridad e impacto | Texto dentro del presupuesto | todas | El presupuesto se respeta sin perder secciones |
| **Dictaminar** | Emitir valoración o cierre basado en los datos | Veredicto + Conclusiones | `informe`, `auditoria`, `decision`, `sintesis_ejecutiva` | El veredicto es trazable a la evidencia citada |

---

## 2. Elegir la forma por lo que la nota hace

| Forma (`--shape`) | Propósito | Secciones recomendadas | Exige evidencia | Carpeta habitual |
|---|---|---|---|---|
| `resumen` | Condensar una fuente o evento | Idea principal, Puntos clave | no | `07_Knowledge/`, `12_Bibliography/` |
| `sintesis` | Integrar varias fuentes: convergencias y tensiones | Tema transversal, Convergencias, Tensiones, Fuentes | sí | `07_Knowledge/` |
| `sintesis_ejecutiva` | Una página con el veredicto para decidir rápido | Veredicto, Hallazgos clave, Riesgos | sí | `01_Projects/`, `07_Knowledge/` |
| `informe` | Hallazgos estructurados con conclusiones accionables | Resumen ejecutivo, Hallazgos, Evidencia, Conclusiones | sí | `01_Projects/`, `07_Knowledge/` |
| `reporte` | **Datos medidos**: métricas, fuente y corte | Resumen de datos, Métricas, Fuente y corte, Observaciones | sí | `02_Observability/` |
| `decision` | Contexto, decisión y consecuencias (ADR) | Contexto, Decisión, Consecuencias | no | `03_Decisions/` (con la skill `vault-decision`) |
| `auditoria` | Cumplimiento contra un criterio verificable | Alcance, Hallazgos, Evidencia, Riesgos y remediación | sí | `19_Audits/`, `01_Projects/` |
| `referencia` | Contrato, parámetros o interfaz consultable | Propósito, Contrato, Ejemplos | no | `07_Knowledge/`, `11_Code/` |
| `minuta` | Registro breve de lo tratado en una reunión | Asistentes, Temas tratados, Acuerdos, Tareas | no | `04_Sessions/` |
| `acta` | Acta formal con convocatoria y compromisos | Convocatoria, Asistentes, Orden del día, Acuerdos y compromisos | no | `04_Sessions/` |
| `ensayo` | Argumentar una tesis con contraargumento | Tesis, Argumento, Contraargumento, Conclusión | sí | `07_Knowledge/` |
| `articulo` | Texto publicado con planteamiento y evidencia | Planteamiento, Desarrollo, Evidencia, Cierre | sí | `07_Knowledge/` |
| `memoria` | Recopilar actividades y resultados de un periodo | Periodo, Actividades, Resultados, Pendientes | sí | `01_Projects/` |
| `esquema` | Organizar información en jerarquía visible | Jerarquía, Detalle por rama | no | `06_Diagrams/`, `07_Knowledge/` |

Reglas de elección:

- `reporte` es solo para datos medidos (cifras, cortes, series). Un texto con hallazgos y juicio es `informe` o `auditoria`, aunque contenga números.
- `auditoria` exige un criterio contra el que se mide (una norma, un contrato, una lista de puertas). Sin criterio, es un `informe`.
- `minuta` y `acta` registran reuniones; `minuta` es breve y operativa, `acta` es formal y compromete.
- `ensayo` y `articulo` argumentan; el artículo está orientado a publicación.
- La carpeta es orientativa: decide por lo que la nota hace, no por dónde vive.

---

## 3. Marcadores epistémicos

Separa en el texto lo que se midió de lo que se supone. `evaluar_forma` reconoce estas palabras:

| Nivel | Palabra en el texto | Úsalo para |
|---|---|---|
| `observado` | **Observado:** | Lo que salió de un comando, un test o un archivo, con su evidencia al lado |
| `inferencia` | **Inferencia:** | Lo que se deduce de lo observado y aún no se midió |
| `propuesta` | **Propuesta:** | Lo que se recomienda hacer |
| `decision` | **Decisión:** | Lo que el responsable ya fijó |
| `desconocido` | **Desconocido:** / **Sin verificar:** | Lo que no se pudo comprobar; nunca se omite ni se rellena |

La evidencia que `evaluar_forma` reconoce es un enlace `[[nota]]`, una URL, una tabla Markdown o código inline (`` `comando` ``). Cita el comando exacto y su resultado, no una paráfrasis.

---

## 4. Escribir y leer `shape_review`

```bash
vault run vault_write --folder 19_Audits --title "<titulo-que-dice-de-que-va>" --content "<cuerpo-con-secciones-y-marcadores>" --tags auditoria --shape auditoria
```

`--shape` estampa `document_shape` en el frontmatter y la respuesta trae `shape_review`:

- `valida: true` exige todas las secciones recomendadas y, si la forma exige evidencia, al menos una pieza de evidencia. **No** exige marcadores epistémicos: su ausencia solo aparece en `recomendaciones`. Una nota con `valida: true` y `marcadores_epistemicos: []` sigue estando a medias: corrígela.
- `presupuesto` trae el estado `bajo | en_rango | alto` contra el mínimo/nominal/máximo de líneas y palabras de la forma. `bajo` es trabajo pendiente; `alto` es una señal para dividir (AP-23).
- `secciones_faltantes` se compara por inclusión en los encabezados, sin acentos ni mayúsculas.
- `recomendaciones` es el trabajo pendiente. Reescribe la nota hasta que quede vacía o explica en la propia nota por qué una sección no aplica.

`shape_review` no mide la calidad del contenido. Revisa a mano, además:

- **No ambigua:** cada afirmación dice quién, qué, dónde (`archivo:línea`, comando, SHA) y cuándo (fecha absoluta, nunca "ayer").
- **No corta:** el título dice de qué va la nota; el cuerpo explica la causa, no solo el síntoma.
- **Rica en contenido:** el porqué, las alternativas descartadas y lo que queda pendiente, con enlaces a las notas relacionadas.

---

## 5. Lo que no lleva forma

- **Nota de sesión (`04_Sessions/`):** usa la plantilla de sesión con las verificaciones `DN-01..DN-10`. No le pongas `--shape`. El paso de cierre está en la skill `vault-sesion`.
- **Errores y antipatrones (`02_Observability/`):** se registran con `vault_log_error`, que ya fija sus campos.
- **Bugs (`18_Bugs/`):** `vault_bug_save`, con síntoma, causa raíz y verificación.
- **Esqueletos de onboarding (`--esqueleto`):** los genera `vault_onboard`, no esta skill; declaran huecos con **Sin verificar** y traen su propia forma.

---

## Restricciones

- No inventes evidencia ni fechas para pasar `shape_review`; lo que no se verificó se marca **Sin verificar**.
- No-derogación: una nota mal redactada se reescribe con `vault_write` o se supersede con `superseded_by`; no se borra.
- Reporta al usuario la versión de la skill (`vault-redaccion v1.1`), la forma elegida y el `shape_review` final.
