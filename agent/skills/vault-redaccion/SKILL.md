---
name: vault-redaccion
description: "Trigger: before writing or rewriting a note that others will read (audit, report, synthesis, decision, reference). Chooses the document shape for the folder, applies the epistemic markers and reads the `shape_review` that `vault_write --shape` returns."
allowed-tools: Bash(vault *) Read Grep
argument-hint: "[--shape resumen|sintesis|informe|reporte|decision|auditoria|referencia]"
entry-point: none
version: "1.0"
---

# vault-redaccion (v1.0)

Cómo se escribe una nota del vault para que no sea ambigua, corta ni pobre en contenido. La fuente de verdad es el código, no esta skill: las 7 formas, sus secciones recomendadas y los 5 niveles epistémicos viven en `vault/kernel/redaccion.py` (`ESPECIFICACIONES_FORMA`, `NIVELES_EPISTEMICOS`). Si esta skill y el código divergen, gana el código.

---

## Cuándo invocarla

- Antes de escribir una nota de auditoría, informe, síntesis, reporte de métricas, decisión o referencia.
- Al reescribir una nota que alguien señaló como ambigua, corta o sin evidencia.
- Al cerrar una ronda, para elegir la plantilla correcta de la nota de sesión (que **no** lleva forma; ver abajo).

---

## 1. Elegir la forma por lo que la nota hace

| Forma (`--shape`) | Propósito | Secciones recomendadas | Exige evidencia | Carpeta habitual |
|---|---|---|---|---|
| `resumen` | Condensar una fuente o evento | Idea principal, Puntos clave | no | `07_Knowledge/`, `12_Bibliography/` |
| `sintesis` | Integrar varias fuentes: convergencias y tensiones | Tema transversal, Convergencias, Tensiones, Fuentes | sí | `07_Knowledge/` |
| `informe` | Hallazgos estructurados con conclusiones accionables | Resumen ejecutivo, Hallazgos, Evidencia, Conclusiones | sí | `01_Projects/`, `07_Knowledge/` |
| `reporte` | **Datos medidos**: métricas, fuente y corte | Resumen de datos, Métricas, Fuente y corte, Observaciones | sí | `02_Observability/` |
| `decision` | Contexto, decisión y consecuencias (ADR) | Contexto, Decisión, Consecuencias | no | `03_Decisions/` (con la skill `vault-decision`) |
| `auditoria` | Cumplimiento contra un criterio verificable | Alcance, Hallazgos, Evidencia, Riesgos y remediación | sí | `19_Audits/`, `01_Projects/` |
| `referencia` | Contrato, parámetros o interfaz consultable | Propósito, Contrato, Ejemplos | no | `07_Knowledge/`, `11_Code/` |

Reglas de elección:

- `reporte` es solo para datos medidos (cifras, cortes, series). Un texto con hallazgos y juicio es `informe` o `auditoria`, aunque contenga números.
- `auditoria` exige un criterio contra el que se mide (una norma, un contrato, una lista de puertas). Sin criterio, es un `informe`.
- La carpeta es orientativa: decide por lo que la nota hace, no por dónde vive.

---

## 2. Marcadores epistémicos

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

## 3. Escribir y leer `shape_review`

```bash
vault run vault_write --folder 19_Audits --title "<titulo-que-dice-de-que-va>" --content "<cuerpo-con-secciones-y-marcadores>" --tags auditoria --shape auditoria
```

`--shape` estampa `document_shape` en el frontmatter y la respuesta trae `shape_review`:

- `valida: true` exige todas las secciones recomendadas y, si la forma exige evidencia, al menos una pieza de evidencia. **No** exige marcadores epistémicos: su ausencia solo aparece en `recomendaciones`. Una nota con `valida: true` y `marcadores_epistemicos: []` sigue estando a medias: corrígela.
- `secciones_faltantes` se compara por inclusión en los encabezados, sin acentos ni mayúsculas: `## Riesgos y remediación` cuenta para `Riesgos y remediacion`.
- `recomendaciones` es el trabajo pendiente. Reescribe la nota hasta que quede vacía o explica en la propia nota por qué una sección no aplica.

`shape_review` no mide la calidad del contenido. Revisa a mano, además:

- **No ambigua:** cada afirmación dice quién, qué, dónde (`archivo:línea`, comando, SHA) y cuándo (fecha absoluta, nunca «ayer»).
- **No corta:** el título dice de qué va la nota; el cuerpo explica la causa, no solo el síntoma.
- **Rica en contenido:** el porqué, las alternativas descartadas y lo que queda pendiente, con enlaces a las notas relacionadas.

---

## 4. Lo que no lleva forma

- **Nota de sesión (`04_Sessions/`):** usa la plantilla de sesión con las verificaciones `DN-01..DN-10` (secciones «Datos de la sesión», «Qué se hizo», «Verificaciones DN», «Resultado», «Enlaces»). No le pongas `--shape`. El paso de cierre está en la skill `vault-sesion`.
- **Errores y antipatrones (`02_Observability/`):** se registran con `vault_log_error`, que ya fija sus campos:

```bash
vault run vault_log_error --type antipattern --title "<sintoma-corto>" --description "<que-paso-y-salida-real>" --context "<archivo:linea-o-comando>" --mitigation "<guard-o-test>" --severity medium
```

- **Bugs (`18_Bugs/`):** `vault_bug_save`, con síntoma, causa raíz y verificación.

---

## Restricciones

- No inventes evidencia ni fechas para pasar `shape_review`; lo que no se verificó se marca **Sin verificar**.
- No-derogación: una nota mal redactada se reescribe con `vault_write` o se supersede con `superseded_by`; no se borra.
- Reporta al usuario la versión de la skill (`vault-redaccion v1.0`), la forma elegida y el `shape_review` final.
