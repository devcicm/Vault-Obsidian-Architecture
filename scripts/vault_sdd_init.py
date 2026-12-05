#!/usr/bin/env python3
"""vault_sdd_init — Thin wrapper for the vault-sdd-init skill.

This script is the entry point for the vault-sdd-init skill (`SKILL_VERSION`).
Skill documentation lives at docs/SKILLS.md (in this repo, NOT in
a vault folder — the spec repo must not contain vault structure).

It orchestrates the generation of the 14 SDD documents by delegating
to specialized generators.

Usage:
    python scripts/vault_sdd_init.py --bilingual
    python scripts/vault_sdd_init.py --bilingual --dry-run
    python scripts/vault_sdd_init.py --bilingual --regenerate-gaps  # pisa gaps.md a sabiendas
    python scripts/vault_sdd_init.py --vault-root /path/to/vault --bilingual

See docs/SKILLS.md for full documentation.
"""

import argparse
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from vault_io import atomic_write_json, atomic_write_text
from vault_errors import emit_error, wrap_main
from vault_lib import utcnow


SDD_OUTPUT_DIR = "docs/sdd"

# superseded_by: docs/SKILLS.md + agent/skills/vault-sdd-init/SKILL.md
#
# Contrato original (v36): la skill se publicaba como nota dentro del vault,
# en 00_System/skills/. Nunca llegó a escribirse — la constante quedó definida
# y sin usar, y el changelog de v36 la anunció como entregada.
#
# Se conserva sin derogar porque el contrato sigue siendo válido para un vault
# consumidor. NO se escribe desde este repo por decisión deliberada: el repo
# spec no es un vault y no debe materializar estructura de vault (ver docstring
# del módulo). La ubicación vigente de la skill es `agent/skills/` para el
# descubrimiento por agentes, y `docs/SKILLS.md` para la referencia.
SKILL_MANIFEST = "00_System/skills/vault-sdd-init.md"

#: Versión de la skill: la misma que declara `agent/skills/vault-sdd-init/SKILL.md`
#: en su frontmatter, y `tests/test_skills_versionadas.py` falla si divergen.
#: Hasta el 2026-10-05 eran cuatro «v1.0» escritos a mano en este fichero.
SKILL_VERSION = "2.1"

EXPECTED_OUTPUTS = [
    "README.md",
    "00-principles.md",
    "01-state-machines.md",
    "02-implementation.md",
    "03-usage.md",
    "04-antipatterns.md",
    "05-reference-matrix.md",
    "06-documentation-methodology.md",
    "07-process-antipatterns.md",
    "08-roadmap.md",
    "09-metrics.md",
    "10-appendices.md",
    "integrity-report.json",
    "gaps.md",
]


sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from vault.ciclo_de_vida.repositorio import RepositorioCicloDeVida  # noqa: E402
from vault.kernel import construir  # noqa: E402

_RE_VAULT_SDD_INIT_1 = re.compile('AP-01\\.\\.AP-\\d{2}')


def _raiz() -> Path:
    """La raiz del vault, resuelta al usarse."""
    return _repo().raiz


def _repo(root=None) -> RepositorioCicloDeVida:
    """Resuelve el vault al usarse, no al importarse (AP-49)."""
    return RepositorioCicloDeVida(construir(root))


def _norm_codes() -> set:
    """Codes present in the canonical registry. Empty set if unreadable."""
    try:
        from vault_norms_catalog import NORM_CATALOG

        return {n["code"] for n in NORM_CATALOG}
    except (ImportError, OSError) as exc:
        emit_error("vault_sdd_init", "NORM_CATALOG_UNAVAILABLE", str(exc))
        return set()
    except Exception as exc:
        emit_error("vault_sdd_init", "UNEXPECTED_ERROR", str(exc))
        return set()


def _ap_numbers(codes) -> list:
    """Numeric part of every AP-NN code, sorted."""
    out = []
    for code in codes:
        if code.startswith("AP-"):
            suffix = code[3:]
            if suffix.isdigit():
                out.append(int(suffix))
    return sorted(out)


def ap_range_label(codes=None) -> str:
    """Etiqueta 'AP-01..AP-NN' derivada del registro.

    Antes se escribía con `len(aps)`, que es el CONTEO, no el máximo: con
    huecos de numeración el rango se anunciaba corto (AP-01..AP-31 cuando
    el catálogo ya llegaba a AP-36) y las últimas normas quedaban fuera del
    rango documentado aunque su ficha sí se generara más abajo.
    """
    numbers = _ap_numbers(_norm_codes() if codes is None else codes)
    if not numbers:
        return "AP-01..AP-01"
    return f"AP-01..AP-{max(numbers):02d}"


def constant_generators() -> list:
    """Generadores que devuelven una constante literal, sin leer el registro.

    `docs/sdd/` se publica como **documentación derivada** —el orden que impone
    `AGENTS.md` es registro canónico → doc derivada → guard → test—, y ocho de
    sus catorce generadores no leían nada: devolvían un `return "..."` con la
    prosa incrustada. Eso es peor que documentación escrita a mano, porque
    *parece* generada: nadie la revisa como texto, ninguna puerta puede cazar su
    desfase, y `--force` la reescribe idéntica dando la impresión de que se ha
    refrescado.

    No se arregla borrando ni fingiendo: se **declara**. La lista se calcula por
    AST sobre el propio fuente —no por una tabla escrita a mano, que sería el
    mismo defecto— y `sdd_coherence` la publica como deuda. El test la congela
    en una baseline que solo puede encoger, igual que hace `vault_noop_audit`
    con AP-37: convertir prosa constante en derivación real es trabajo por
    documento, y lo que importa mientras tanto es que nadie pueda añadir el
    noveno sin que salte una puerta.
    """
    import ast

    fuente = Path(__file__).read_text(encoding="utf-8")
    constantes = []
    for nodo in ast.parse(fuente).body:
        if not isinstance(nodo, ast.FunctionDef) or not nodo.name.startswith("generate_"):
            continue
        # Se ignora el docstring: es un `Expr` de constante, no cuerpo ejecutable.
        cuerpo = [
            n for n in nodo.body
            if not (isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant))
        ]
        if (
            len(cuerpo) == 1
            and isinstance(cuerpo[0], ast.Return)
            and isinstance(cuerpo[0].value, ast.Constant)
        ):
            constantes.append(nodo.name)
    return sorted(constantes)


def sdd_coherence(vault_root: Path) -> dict:
    """¿Lo que hay en `docs/sdd/` sigue diciendo lo que dice el registro? (AP-47)

    La skill deriva el rango de antipatrones de `NORM_CATALOG` en cada
    ejecución, así que el fichero **recién generado** nunca miente. Lo que
    envejece es el fichero de la ejecución anterior: se genera una vez, se
    commitea, y el registro sigue creciendo por debajo. Medido antes de añadir
    esto: `04-antipatterns.md` anunciaba `AP-01..AP-35` y el índice del
    `README.md` `AP-01..AP-25`, con el registro en `AP-01..AP-47` — un mes de
    desfase, tres releases, y ni una sola de las seis puertas del checklist lo
    miraba. Es exactamente la norma que este repo escribió para el
    `search-index` de un vault, aplicada a su propia documentación derivada.

    Se comprueba **el rango anunciado**, no el cuerpo entero: es el dato que
    un lector usa para decidir si el documento le sirve, y el único que se
    puede contrastar contra el registro sin volver a generarlo todo. Se mide
    con el criterio del consumidor (AP-44): la etiqueta se lee del disco con
    la misma expresión que la escribe, `ap_range_label()`.
    """
    sdd_dir = vault_root / SDD_OUTPUT_DIR
    esperado = ap_range_label()
    envelope = {
        "ok": False,
        "status": "sdd_missing",
        "expected_range": esperado,
        "found_ranges": [],
        "stale_files": [],
        "missing_files": [],
        # Deuda declarada, no un fallo de esta ejecución: el documento está al
        # día con el registro precisamente porque no depende de él.
        "constant_generators": constant_generators(),
        "path": str(sdd_dir),
    }
    if not sdd_dir.is_dir():
        return envelope

    envelope["missing_files"] = [
        f for f in EXPECTED_OUTPUTS if not (sdd_dir / f).exists()
    ]
    encontrados = set()
    for fname in EXPECTED_OUTPUTS:
        target = sdd_dir / fname
        if not target.exists():
            continue
        try:
            texto = target.read_text(encoding="utf-8", errors="replace")
        except Exception as exc:  # noqa: BLE001 — un fichero ilegible no es "al día"
            envelope["stale_files"].append({"file": fname, "error": str(exc)})
            continue
        for rango in set(_RE_VAULT_SDD_INIT_1.findall(texto)):
            encontrados.add(rango)
            if rango != esperado:
                envelope["stale_files"].append({"file": fname, "found": rango})

    envelope["found_ranges"] = sorted(encontrados)
    if envelope["missing_files"]:
        envelope["status"] = "sdd_partial"
    elif envelope["stale_files"]:
        envelope["status"] = "sdd_stale"
    else:
        envelope["status"] = "sdd_ok"
        envelope["ok"] = True
    return envelope


_MARCA_TEMPORAL = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?Z")


def sdd_desfase_de_contenido(vault_root: Path) -> list:
    """Los documentos de `docs/sdd/` que ya no son lo que el generador escribiría.

    `sdd_coherence` mira el rango anunciado y nada más. Medido el 2026-10-04:
    CN-04 entró al catálogo y AP-21 cambió de enforcement y de prevención, y
    `04-antipatterns.md` siguió con las dos versiones viejas con el rango
    intacto —una norma de otra familia no mueve `AP-01..AP-NN`, y reescribir
    una existente tampoco—. AP-47: lo derivado se contrasta contra el
    registro entero, no contra la cifra que resume.

    Se regenera en memoria y se compara con el criterio del que escribe
    (AP-44): el texto pasa por el mismo saneado que `atomic_write_text`
    —el guion largo sale como `--`— y se ignoran solo la marca temporal y
    el fin de línea, que no dicen nada del registro.
    """
    from vault_encoding import sanitize_content, strip_bom

    sdd_dir = vault_root / SDD_OUTPUT_DIR
    drift = detect_drift(vault_root)

    def forma(texto: str) -> str:
        return _MARCA_TEMPORAL.sub("<T>", texto.replace("\r\n", "\n"))

    desfasados = []
    for fname, generador in GENERATORS.items():
        destino = sdd_dir / fname
        if not destino.exists():
            continue
        esperado = sanitize_content(strip_bom(generador(vault_root, drift))[0],
                                    dry_run=False)[0]
        if forma(esperado) != forma(destino.read_text(encoding="utf-8")):
            desfasados.append(fname)
    return desfasados


def detect_drift(vault_root: Path) -> dict:
    """Detect drift between vault state and expected invariants."""
    drift = {"version": None, "missing_norms": [], "warnings": []}

    try:
        from vault_version import CURRENT_VERSION

        drift["version"] = CURRENT_VERSION
    except Exception as e:
        drift["warnings"].append(f"Could not read CURRENT_VERSION: {e}")

    try:
        from vault_norms_catalog import NORM_CATALOG

        codes = {n["code"] for n in NORM_CATALOG}
        # El conjunto esperado se deriva del propio registro, no de un rango
        # fijo: estaba clavado en AP-01..AP-25, así que desde v35 el detector
        # era estructuralmente incapaz de reportar un hueco en AP-26..AP-36.
        # Lo que se comprueba es la CONTIGUIDAD: si existe AP-36, deben existir
        # todos los anteriores. Un hueco es una norma retirada sin anotar,
        # justo lo que prohíbe la política de no-derogación.
        numbers = _ap_numbers(codes)
        expected = set()
        if numbers:
            expected |= {f"AP-{i:02d}" for i in range(1, max(numbers) + 1)}
        for family, width in (("PAT", 1), ("SP", 2), ("CN", 2)):
            fam = sorted(
                int(c.split("-")[1])
                for c in codes
                if c.startswith(f"{family}-") and c.split("-")[1].isdigit()
            )
            if fam:
                expected |= {
                    f"{family}-{i:0{width}d}" for i in range(1, max(fam) + 1)
                }
        drift["missing_norms"] = sorted(expected - codes)
    except Exception as e:
        drift["warnings"].append(f"Could not read NORM_CATALOG: {e}")

    return drift


def generate_readme(vault_root: Path, drift: dict) -> str:
    """Generate the README.md index for docs/sdd/."""
    version = drift.get("version", "unknown")
    ap_range = ap_range_label()
    return f"""# SDD del Vault — Vault SDD

> Documento bilingüe. Versión española arriba, inglesa abajo.
> Bilingual document. Spanish version above, English version below.

---

## ES

### Índice / Index

| # | Documento | Descripción |
|---|---|---|
| 00 | [Principles](./00-principles.md) | Principios fundamentales del vault |
| 01 | [State Machines](./01-state-machines.md) | Lifecycle states por dominio |
| 02 | [Implementation Guide](./02-implementation.md) | Guía para autores de tools |
| 03 | [Usage Guide](./03-usage.md) | Guía para consumers |
| 04 | [Antipatterns](./04-antipatterns.md) | Catálogo {ap_range} |
| 05 | [Reference Matrix](./05-reference-matrix.md) | Pattern → Detect → Fix → Prevent |
| 06 | [Documentation Methodology](./06-documentation-methodology.md) | La ciencia de qué documentar |
| 07 | [Process Antipatterns](./07-process-antipatterns.md) | Antipatrones de proceso |
| 08 | [Roadmap](./08-roadmap.md) | Hallazgos pendientes priorizados |
| 09 | [Metrics](./09-metrics.md) | Métricas de salud del vault |
| 10 | [Appendices](./10-appendices.md) | ISO standards, glosario |

### Metadata

- **Vault version:** {version}
- **Generated at:** {utcnow()}
- **Skill:** vault-sdd-init v{SKILL_VERSION}
- **Total documents:** {len(EXPECTED_OUTPUTS)}

---

## EN

### Index

| # | Document | Description |
|---|---|---|
| 00 | [Principles](./00-principles.md) | Fundamental principles of the vault |
| 01 | [State Machines](./01-state-machines.md) | Lifecycle states per domain |
| 02 | [Implementation Guide](./02-implementation.md) | Guide for tool authors |
| 03 | [Usage Guide](./03-usage.md) | Guide for consumers |
| 04 | [Antipatterns](./04-antipatterns.md) | {ap_range} catalog |
| 05 | [Reference Matrix](./05-reference-matrix.md) | Pattern → Detect → Fix → Prevent |
| 06 | [Documentation Methodology](./06-documentation-methodology.md) | The science of what to document |
| 07 | [Process Antipatterns](./07-process-antipatterns.md) | Process antipatterns |
| 08 | [Roadmap](./08-roadmap.md) | Prioritized pending findings |
| 09 | [Metrics](./09-metrics.md) | Vault health metrics |
| 10 | [Appendices](./10-appendices.md) | ISO standards, glossary |

### Metadata

- **Vault version:** {version}
- **Generated at:** {utcnow()}
- **Skill:** vault-sdd-init v{SKILL_VERSION}
- **Total documents:** {len(EXPECTED_OUTPUTS)}
"""


def generate_principles(vault_root: Path, drift: dict) -> str:
    """Generate 00-principles.md (bilingual)."""
    return f"""# Principios — Principles

> Documento bilingüe. Cada principio aparece primero en español, luego en inglés.
> Bilingual document. Each principle appears first in Spanish, then in English.

---

## ES

### 1. Idempotencia
Toda operación del vault debe ser re-ejecutable sin efectos colaterales.
- Mecanismos: `id` UUID estable en frontmatter, hash estable excluyendo campos volátiles.
- Garantía: reindex 2× produce mismo resultado.
- Detección: `vault_id_check.py`.

### 2. Trazabilidad
- Cadena de custodia: `id` + `createdAt` + `updatedAt` + `agent` + `migratedFrom`.
- Cada cambio → `vault_change_log` con `agent`.

### 3. Observabilidad
- Logs: `errors-trace.jsonl` (rotacion ~1 MB) + `.tool-tokens.json` (cap 2000).
- Métricas: `healthScore`, `dqHealth`, `tag_health`.

### 4. Versionado
- 5 capas: nota (`id` + `.history/`) → vault (`hash-index.json`) → tool (`tool-spec.json`) → estándar (`standard-version.json`) → changelog.

### 5. Seguridad de concurrencia
- **Regla**: Todo JSON index con read-modify-write DEBE usar `file_lock`.

### 6. Calidad de contenido
- Content gate: ≥3 líneas, ≥10 palabras, sin minified, sin path-anchored.
- DQ score per-note.
- `norm_refs` auto-embed.

### 7. Spec-First Development
- Editar `tool-spec.json` ANTES del código.
- `vault_spec_validate --strict` como CI gate.

### 8. Seguridad
- `vault_secret_scan` hook en `atomic_write_text` (v36).
- CIA values enforced.

### 9. Extensibilidad
- Skills como notas en `00_System/skills/`.
- Norms como código en `vault_norms.py`.

---

## EN

### 1. Idempotency
Every vault operation must be re-executable without side effects.
- Mechanisms: stable UUID `id` in frontmatter, stable hash excluding volatile fields.
- Guarantee: reindex 2× produces same result.
- Detection: `vault_id_check.py`.

### 2. Traceability
- Chain of custody: `id` + `createdAt` + `updatedAt` + `agent` + `migratedFrom`.
- Every change → `vault_change_log` with `agent`.

### 3. Observability
- Logs: `errors-trace.jsonl` (rotacion ~1 MB) + `.tool-tokens.json` (cap 2000).
- Metrics: `healthScore`, `dqHealth`, `tag_health`.

### 4. Versioning
- 5 layers: note (`id` + `.history/`) → vault (`hash-index.json`) → tool (`tool-spec.json`) → standard (`standard-version.json`) → changelog.

### 5. Concurrency Safety
- **Rule**: Every JSON index with read-modify-write MUST use `file_lock`.

### 6. Content Quality
- Content gate: ≥3 lines, ≥10 words, no minified, no path-anchored.
- DQ score per-note.
- `norm_refs` auto-embed.

### 7. Spec-First Development
- Edit `tool-spec.json` BEFORE code.
- `vault_spec_validate --strict` as CI gate.

### 8. Security
- `vault_secret_scan` hook in `atomic_write_text` (v36).
- CIA values enforced.

### 9. Extensibility
- Skills as notes in `00_System/skills/`.
- Norms as code in `vault_norms.py`.
"""


def _lifecycle_states(fila: dict, vault_root: Path) -> str:
    """Los estados de una fila, resolviendo las que tienen fuente viva.

    Dos de las trece no se pueden declarar: cambian cada vez que alguien archiva
    una tool o sube la versión. Estaban copiadas a mano en la cadena constante y
    las dos estaban mal (`meta/removed`, que el tool-spec no usa; `… → v36`,
    tres versiones por detrás). Se resuelven aquí contra el registro que manda.
    """
    if fila.get("states") is not None:
        return " / ".join(fila["states"])
    if fila.get("source") == "tool_spec_status":
        try:
            import vault_io
            entradas = json.loads(
                Path(vault_io.resolve_tool_spec()).read_text(encoding="utf-8")
            ).get("tools", {})
            estados = sorted({e.get("status", "active") for e in entradas.values()})
            return " / ".join(estados) or "(sin entradas)"
        except (ImportError, OSError, json.JSONDecodeError) as exc:
            emit_error("vault_sdd_init", "TOOL_SPEC_UNAVAILABLE", str(exc))
            return "(no resoluble)"
        except Exception as exc:
            emit_error("vault_sdd_init", "UNEXPECTED_ERROR", str(exc))
            return "(no resoluble)"
    if fila.get("source") == "standard_version":
        try:
            from vault_version import CURRENT_VERSION
            return f"v19 → … → {CURRENT_VERSION}"
        except (ImportError, OSError) as exc:
            emit_error("vault_sdd_init", "VERSION_UNAVAILABLE", str(exc))
            return "(no resoluble)"
        except Exception as exc:
            emit_error("vault_sdd_init", "UNEXPECTED_ERROR", str(exc))
            return "(no resoluble)"
    return "(sin declarar)"


def _lifecycle_table(vault_root: Path, en: bool = False) -> str:
    try:
        from vault_norms_catalog import LIFECYCLE_REGISTRY
    except (ImportError, OSError) as exc:
        emit_error("vault_sdd_init", "LIFECYCLE_UNAVAILABLE", str(exc))
        return "| — | — | — |\n"
    except Exception as exc:
        emit_error("vault_sdd_init", "UNEXPECTED_ERROR", str(exc))
        return "| — | — | — |\n"
    clave = "entity_en" if en else "entity"
    filas = [
        f"| **{f[clave]}** | {_lifecycle_states(f, vault_root)} | {f['tool']} |"
        for f in LIFECYCLE_REGISTRY
    ]
    return "\n".join(filas)


def generate_state_machines(vault_root: Path, drift: dict) -> str:
    """01-state-machines.md, derivado de `vault_norms.LIFECYCLE_REGISTRY`.

    Era una cadena constante con trece filas escritas a mano, de las que dos
    estaban desfasadas respecto a los registros que describían. Ahora la tabla
    sale del registro y las filas con fuente viva se resuelven al generar, de
    modo que no puede volver a quedarse atrás sin que el registro cambie.
    """
    es = _lifecycle_table(vault_root, en=False)
    en = _lifecycle_table(vault_root, en=True)
    return f"""# State Machines — Máquinas de Estado

> Documento bilingüe. ES arriba, EN abajo.
> Bilingual document. ES above, EN below.

---

## ES

### Catálogo maestro de lifecycles

| Lifecycle | Estados | Tool |
|---|---|---|
{es}

### Vocabulario unificado

- Los nombres canónicos son los listados arriba.
- Aliases comunes (EN/ES) se aceptan en escritura pero se normalizan en auditoría.

---

## EN

### Master lifecycle catalog

| Lifecycle | States | Tool |
|---|---|---|
{en}

### Unified vocabulary

- Canonical names are those listed above.
- Common aliases (EN/ES) are accepted on write but normalized on audit.
"""


def generate_implementation(vault_root: Path, drift: dict) -> str:
    """Generate 02-implementation.md."""
    return """# Implementation Guide — Guía de Implementación

> ES arriba, EN abajo. Bilingual.

---

## ES

### 1. Añadir nueva tool

1. Declarar en `00_System/tool-spec.json` con `required_args`, `declared_returns`,
   `dq_dimensions`, `fundamentals`, `status: active`.
2. Crear script usando `wrap_main` (logging automático).
3. Usar primitivos de `vault_io`: `atomic_write_text`, `file_lock`, `atomic_update_json`.
4. Si modifica JSON index → usar `file_lock`.
5. Si crea nota → usar `vault_write` (NO `write_text` directo).
6. Documentar en `scripts/README.md` con ejemplo.
7. Añadir test mínimo.
8. Correr `vault_spec_validate --strict`.

### 2. Matriz de file_lock

| Archivo | Lock timeout | Estado |
|---|---|---|
| `00_System/.tool-trace.json` | 5s | ✅ |
| `00_System/.change-log.jsonl` | 5s | ⚠️ falta |
| `00_System/propagation-queue.json` | 30s | ✅ |
| `00_System/quality-index.json` | 30s | ✅ |
| `09_Infrastructure/.infra-index.json` | 10s | ✅ (v36) |
| `99_Index/search-index.json` | via atomic_update_json | ✅ |

### 3. Garantías de atomic_write

`atomic_write_text(path, content)`:
- Usa temp-file + `os.replace` (atómico en POSIX y Windows).
- En error → cleanup del temp file (v36 fix).
- Auto-triggers `_auto_section_index` post-write.
- Pre-write: secret scan via `vault_secret_scan.vault_write_hook` (v36).

### 4. Convención de error catalog

`vault_errors.ERROR_CATALOG` define códigos canónicos. Toda tool usa
`emit_error(tool, code, severity, message)` para reportar fallos.

---

## EN

### 1. Add new tool

1. Declare in `00_System/tool-spec.json` with `required_args`, `declared_returns`,
   `dq_dimensions`, `fundamentals`, `status: active`.
2. Create script using `wrap_main` (automatic logging).
3. Use `vault_io` primitives: `atomic_write_text`, `file_lock`, `atomic_update_json`.
4. If modifying JSON index → use `file_lock`.
5. If creating note → use `vault_write` (NOT `write_text` direct).
6. Document in `scripts/README.md` with example.
7. Add minimum test.
8. Run `vault_spec_validate --strict`.

### 2. file_lock matrix

(See table above in ES section.)

### 3. atomic_write guarantees

(See description above in ES section.)

### 4. Error catalog convention

`vault_errors.ERROR_CATALOG` defines canonical codes. Every tool uses
`emit_error(tool, code, severity, message)` to report failures.
"""


def generate_usage(vault_root: Path, drift: dict) -> str:
    """Generate 03-usage.md."""
    return """# Usage Guide — Guía de Uso

> ES arriba, EN abajo.

---

## ES

### 1. Protocolo de sesión

1. Inicializar: `vault_init` (crea estructura)
2. Crear notas: `vault_write --folder <X> --title <T> --content <C>`
3. Auditar: `vault_audit`
4. Reindexar: `vault_reindex --graph`
5. Backup: `vault_backup`

### 2. Contrato de frontmatter

Required: `id`, `title`, `createdAt`, `updatedAt`, `agent`
CIA: enum values `high`, `medium`, `low`
`norm_refs`: auto-embedded por folder + content matching

### 3. Wiki-links

- Stem-only: `[[note-name]]`
- AP-22: no `[[]]` vacíos
- AP-24: brackets balanceados
- AP-21: NO `[[folder/note]]`

### 4. Index / Search

- `99_Index/search-index.json` keyed por `id` (estable)
- `99_Index/hash-index.json` keyed por `id`, hash excluye `updatedAt`

### 5. Backup / Restore

- `vault_backup` → snapshot completo + Merkle root
- `vault_restore --backup_name <name>` → copia + `vault_reindex --graph`

---

## EN

### 1. Session protocol

(See ES section above.)

### 2. Frontmatter contract

(See ES section above.)

### 3. Wiki-links

(See ES section above.)

### 4. Index / Search

(See ES section above.)

### 5. Backup / Restore

(See ES section above.)
"""


def generate_antipatterns(vault_root: Path, drift: dict) -> str:
    """El catálogo de normas entero, no solo la familia AP.

    El filtro era `startswith("AP-")`, así que PAT y SP quedaban fuera del
    documento mientras la cabecera escrita a mano las anunciaba: la doc derivada
    prometía cuatro familias y entregaba una. Se derivan todas de `NORM_CATALOG`
    —que es el registro— y el rango del título sigue calculándose solo sobre la
    familia AP, porque es la única contigua y numerada y es la que `--check`
    contrasta.
    """
    try:
        from vault_norms_catalog import NORM_CATALOG

        aps = list(NORM_CATALOG)
    except (ImportError, OSError) as exc:
        emit_error("vault_sdd_init", "NORM_CATALOG_UNAVAILABLE", str(exc))
        aps = []
    except Exception as exc:
        emit_error("vault_sdd_init", "UNEXPECTED_ERROR", str(exc))
        aps = []
    ap_range = ap_range_label({n.get("code", "") for n in aps})
    familias: dict = {}
    for n in aps:
        familias.setdefault(n.get("code", "?").split("-")[0], []).append(n)
    resumen = ", ".join(
        f"{fam} {len(v)}" for fam, v in sorted(familias.items())
    )

    ap_md_es = []
    ap_md_en = []
    for ap in sorted(aps, key=lambda n: n["code"]):
        code = ap["code"]
        name = ap.get("name", "")
        desc = ap.get("description", "")
        severity = ap.get("severity", "")
        enforcement = ap.get("enforcement", "")
        prevention = ap.get("prevention", "")
        # Regla 5: ninguna norma tiene enforcement `manual`, así que publicar
        # «Detectado por: manual» cuando la lista viene vacía era escribirle al
        # consumidor lo contrario de lo que el estándar promete. Desde v40.11 la
        # ausencia de detector se declara en el catálogo con su motivo, y es ese
        # motivo el que se publica.
        tools_detecting = (
            ap.get("tools_detecting")
            or ap.get("tools_del_patron")
            or []
        )
        descubierta = (ap.get("cobertura_descubierta") or "").strip()
        detectado_por = (
            ", ".join(tools_detecting) if tools_detecting
            else (f"sin detector — {descubierta}" if descubierta
                  else "sin detector declarado")
        )

        ap_md_es.append(
            f"### {code}: {name}\n\n"
            f"- **Severidad:** {severity}\n"
            f"- **Enforcement:** {enforcement}\n"
            f"- **Detectado por:** {detectado_por}\n\n"
            f"{desc}\n\n"
            f"**Prevención:** {prevention}\n"
        )
        ap_md_en.append(
            f"### {code}: {name}\n\n"
            f"- **Severity:** {severity}\n"
            f"- **Enforcement:** {enforcement}\n"
            f"- **Detected by:** {detectado_por}\n\n"
            f"{desc}\n\n"
            f"**Prevention:** {prevention}\n"
        )

    header = f"""# Antipatterns — Antipatrones

> Documento bilingüe. Catálogo de normas completo: antipatrones {ap_range} más
> las familias PAT, SP y CN. Por familia: {resumen}.
> Bilingual document. Full norm catalog: antipatterns {ap_range} plus the PAT,
> SP and CN families. By family: {resumen}.

---

## ES

Total de normas registradas: {len(aps)} ({resumen})

"""
    footer_es = (
        f"\n---\n\n## EN\n\nTotal registered norms: {len(aps)} ({resumen})\n\n"
    )
    return header + "\n".join(ap_md_es) + footer_es + "\n".join(ap_md_en)


def generate_reference_matrix(vault_root: Path, drift: dict) -> str:
    """Generate 05-reference-matrix.md."""
    return """# Reference Matrix — Matriz de Referencia

> Tabla cross-reference: antipatrón → herramienta que detecta → herramienta que arregla.
> Cross-reference table: antipattern → detecting tool → fixing tool.

---

## ES

| Antipattern | Detecta | Arregla | Previene |
|---|---|---|---|
| AP-11 Skeleton files | vault_validate | vault_write (re-create) | content gate |
| AP-13 Timestamps inválidos | vault_audit | vault_write (regenera) | frontmatter schema |
| AP-14 Wiki-links rotos | vault_audit (brokenLinks) | (manual) | SP-02 forward-link verification |
| AP-17 Canonical-shadow | vault_audit | vault_deduplicate | vault_code_module AP-17 guard |
| AP-18 Cross-folder dup | vault_audit | vault_deduplicate | migration idempotent |
| AP-21 Path-anchored links | vault_write (guard) | vault_write (reject) | content gate |
| AP-22 Empty wikilinks | vault_write (guard) | vault_write (reject) | content gate |
| AP-23 Note > 500 lines | vault_write (advisory) | (manual split) | guidelines |
| AP-24 Bracket imbalance | vault_write (guard) + vault_audit | vault_fix_brackets --apply | content gate |
| AP-25 Mermaid errors | vault_audit + vault_mermaid_check | (manual) | vault_mermaid_check |

---

## EN

| Antipattern | Detects | Fixes | Prevents |
|---|---|---|---|
| AP-11 Skeleton files | vault_validate | vault_write (re-create) | content gate |
| AP-13 Invalid timestamps | vault_audit | vault_write (regenerate) | frontmatter schema |
| AP-14 Broken wiki-links | vault_audit (brokenLinks) | (manual) | SP-02 forward-link verification |
| AP-17 Canonical-shadow | vault_audit | vault_deduplicate | vault_code_module AP-17 guard |
| AP-18 Cross-folder dup | vault_audit | vault_deduplicate | migration idempotent |
| AP-21 Path-anchored links | vault_write (guard) | vault_write (reject) | content gate |
| AP-22 Empty wikilinks | vault_write (guard) | vault_write (reject) | content gate |
| AP-23 Note > 500 lines | vault_write (advisory) | (manual split) | guidelines |
| AP-24 Bracket imbalance | vault_write (guard) + vault_audit | vault_fix_brackets --apply | content gate |
| AP-25 Mermaid errors | vault_audit + vault_mermaid_check | (manual) | vault_mermaid_check |
"""


def _tabla_documentacion() -> str:
    """Tabla sección → clase de documento, derivada de `vault_registry`.

    Escrita a mano aquí envejecería como envejeció la tabla de schemas de
    arriba; se genera para que el SDD diga lo que el registro declara.
    """
    from vault_registry import (DIATAXIS, DOCUMENTACION_CLASES, SECTION_DOCUMENTACION,
                                section_name)

    filas = ["| Sección | Nombre | Clase | Por qué |", "|---|---|---|---|"]
    for carpeta, (clase, motivo) in SECTION_DOCUMENTACION.items():
        filas.append(f"| `{carpeta}` | {section_name(carpeta)} | {clase} | {motivo} |")
    sin = [c for c in DIATAXIS if c not in {v[0] for v in SECTION_DOCUMENTACION.values()}]
    clases = "\n".join(f"- **{c}** — {d}" for c, d in DOCUMENTACION_CLASES.items())
    hueco = (f"\n\nClases de Diátaxis sin ninguna sección: {', '.join(sin)}." if sin else "")
    return clases + "\n\n" + "\n".join(filas) + hueco


def _tabla_ejes() -> str:
    """Ejes de trazabilidad y versionado, y su correlación con estado y versión.

    Las cuatro tablas salen de registros: `vault_registry` (ejes y modos),
    `vault_norms_catalog` (régimen de cada estado, derivado de las
    transiciones) y `vault_contrato_nota` (contrato por versión del estándar).
    """
    from vault_contrato_nota import HISTORIA, contrato_de_version
    from vault_norms_catalog import STATUS_TRANSITIONS
    from vault_registry import regimen_de_estado
    from vault_registry import (EJES_DOCUMENTACION, MODOS_DE_VERSION, REGIMENES_DE_ESTADO,
                                enforcement_de_modo, modo_de_version)

    def _lista(xs):
        return ", ".join(f"`{x}`" for x in xs) or "wikilink en el cuerpo"

    ejes = ["| Clase | Se traza con | Campos | Tools | Versionado mientras está abierta |",
            "|---|---|---|---|---|"]
    for clase, e in EJES_DOCUMENTACION.items():
        ejes.append(f"| {clase} | {e['traza']} | {_lista(e['campos'])} | "
                    f"{', '.join(e['tools'])} | {e['version']} |")
    modos = ["| Modo | Qué significa | Tools | Enforcement |", "|---|---|---|---|"]
    for modo, m in MODOS_DE_VERSION.items():
        enforcement = m["enforcement"]
        if m.get("clave_de_politica"):
            enforcement += (f"; `{enforcement_de_modo(modo, declarado=True)}` en el vault que "
                            f"declara `{m['clave_de_politica']}` en `00_System/reglas.json`")
        modos.append(f"| {modo} | {m['que']} | {', '.join(m['tools'])} | {enforcement} |")
    regimenes = "\n".join(f"- **{r}** — {d}" for r, d in REGIMENES_DE_ESTADO.items())
    clases = list(EJES_DOCUMENTACION)
    estados = ["| status | Régimen | " + " | ".join(clases) + " |",
               "|---|---|" + "---|" * len(clases)]
    for status in STATUS_TRANSITIONS:
        r = regimen_de_estado(status, STATUS_TRANSITIONS)
        estados.append(f"| `{status}` | {r} | "
                       + " | ".join(modo_de_version(c, r) for c in clases) + " |")
    versiones = ["| Versión | Autoridad | Requeridos en notas de contenido | Qué cambió | Fuente |",
                 "|---|---|---|---|---|"]
    for v, cambios in HISTORIA.items():
        c = contrato_de_version(v)
        req = ", ".join(f"`{x}`" for x in c["requeridos"]["contenido"])
        for h in cambios:
            versiones.append(f"| {v} | {c['origen']} | {req} | {h['cambio']} | "
                             f"`{h['fuente'].split(':', 1)[0]}` |")
    return "\n\n".join([
        "#### Eje de trazabilidad y eje de versionado, por clase\n\n" + "\n".join(ejes),
        "#### Modos de versionado\n\n" + "\n".join(modos),
        "#### Correlación estado → versionado\n\n"
        "El régimen de cada `status` se deriva de `STATUS_TRANSITIONS`:\n\n" + regimenes
        + "\n\n" + "\n".join(estados),
        "#### Correlación versión del estándar → contrato de nota\n\n"
        "El vault declara la versión que aplica en `00_System/standard-version.json` "
        "(`vault_standard_upgrade`), que lo mide contra el contrato de esa versión. "
        "`vault_validate --check cumplimiento` publica qué versiones cumple cada nota, "
        "y `vault_validate --contrato vNN` aplica el de una versión concreta. Solo se "
        "listan las versiones en que el contrato cambió; fuente: "
        "`vault_contrato_nota.HISTORIA`.\n\n" + "\n".join(versiones),
    ])


def _tabla_schema() -> str:
    """La tabla de schema por tipo, derivada de lo que escribe cada escritor."""
    from vault_registry import SCHEMA_POR_TIPO, prometido_saldado, prometido_sin_escritor

    filas = ["| Tipo | Frontmatter obligatorio | Escritor | Prometido sin escritor | Saldado (ADR-0006) |",
             "|---|---|---|---|---|"]
    for tipo, s in SCHEMA_POR_TIPO.items():
        sin = ", ".join(f"`{c}`" for c in prometido_sin_escritor(tipo)) or "ninguno"
        saldado = "; ".join(f"`{c}` → {v}" for c, v in prometido_saldado(tipo).items()) or "—"
        filas.append(f"| {tipo} | {', '.join(s['prometido'])} | {s['escritor']} | {sin} | {saldado} |")
    return "\n".join(filas)


#: Lo que la metodología pide y ninguna tool mide, con su motivo escrito. Es
#: el mismo campo que declara una norma sin detector (`cobertura_descubierta`):
#: un hueco con nombre no es deuda escondida, y un guard débil que diera verde
#: sin medir sería peor que el hueco (Torti Code, fase 4, 2026-11-16).
HUECOS_DE_METODOLOGIA = {
    "comentario_que_repite_el_codigo": {
        "pide": ("un comentario dice el porqué y apunta a la decisión que lo registra; "
                 "no repite lo que el código ya dice"),
        "medido": ("que la decisión citada exista: AP-72 (`vault_doc_sync` en el "
                   "repositorio, `vault_code_sync` en un vault)"),
        "cobertura_descubierta": (
            "Que un comentario repita el código solo se decide leyéndolo contra el "
            "código. Un detector por parecido léxico entre el comentario y la línea "
            "que acompaña marcaría como repetición el comentario que nombra la "
            "variable para explicar por qué existe, y daría por bueno el que repite "
            "con sinónimos: un guard débil que da verde sin medir. El estándar no "
            "tiene embeddings ni modelo en el bucle, así que el hueco se declara."),
    },
    "tipos_diataxis_mezclados": {
        "pide": ("un documento es de un solo tipo Diátaxis —tutorial, guía, referencia o "
                 "explicación—; no mezcla los cuatro"),
        "medido": ("la clase que declara cada sección (`vault_registry.SECTION_DOCUMENTACION`) "
                   "y cada documento del repo (`DOCS_DEL_REPO`), y el tipo que le falta "
                   "(`HUECOS_DOCS_DEL_REPO`)"),
        "cobertura_descubierta": (
            "La clase se declara y se publica; que el texto de la nota sea de esa clase y "
            "no de otra solo se decide leyéndolo. Un detector por encabezados («Paso 1», "
            "«Parámetros») marcaría como mezcla la referencia que enlaza su tutorial y "
            "daría por pura la explicación escrita como receta: un guard débil que da "
            "verde sin medir. Sin modelo en el bucle, el hueco se declara (Torti Code, "
            "Parte A del plan de estrés, 2026-11-17)."),
    },
}


def _huecos_de_metodologia() -> str:
    filas = ["| Pide | Lo que sí se mide | `cobertura_descubierta` |", "|---|---|---|"]
    for h in HUECOS_DE_METODOLOGIA.values():
        filas.append(f"| {h['pide']} | {h['medido']} | {h['cobertura_descubierta']} |")
    return "\n".join(filas)


def generate_methodology(vault_root: Path, drift: dict) -> str:
    """Generate 06-documentation-methodology.md (bilingual, the 'science')."""
    return (_METODOLOGIA.replace("{TABLA_DOCUMENTACION}", _tabla_documentacion())
            .replace("{SCHEMA_POR_TIPO}", _tabla_schema())
            .replace("{EJES_DOCUMENTACION}", _tabla_ejes())
            .replace("{HUECOS_DE_METODOLOGIA}", _huecos_de_metodologia()))


_METODOLOGIA = """# Documentation Methodology — Metodología de Documentación

> ES arriba, EN abajo. Reglas duras para frontmatter, guidelines para contenido.

---

## ES

### Principios de documentación científica

**Principio 1: Trazabilidad atómica** — Toda declaración debe ser verificable.
- Cita: número de línea, path, hash.
- Cada "norma" tiene enforcing tool + detecting tool.

**Principio 2: Reversibilidad** — Toda modificación debe ser reversible.
- Toda escritura crea history snapshot.
- Toda eliminación usa change_log antes.
- Toda migración tiene rollback documented.

**Principio 3: Consistencia temporal** — El vault en T₀ + operación = vault en T₁.
- Idempotencia garantiza esto.
- Hash estable permite verificación.

**Principio 4: Granularidad apropiada** — No más, no menos.
- Una nota = un concepto.
- Una sección = un dominio.
- Una carpeta = un lifecycle.

**Principio 5: Conectividad explícita** — Las relaciones son first-class.
- Wiki-links como tejido conectivo.
- Los campos de traza de cada clase (ver «Trazabilidad, versionado…»); `relacionado_con:`
  figuraba aquí y ninguna tool lo escribe.
- Cross-references en lugar de duplicación.

**Principio 6: Evolución documentada** — Cada cambio tiene historia.
- Changelog por nota (no solo por spec).
- Migration log por upgrade.

### Schema canónico por tipo (regla dura)

Fuente: `vault_registry.SCHEMA_POR_TIPO`. La columna de lo obligatorio conserva
lo que esta tabla exigía cuando se escribía a mano; la última dice qué de eso no
escribe el escritor del tipo, medido sobre la nota que deja. Un campo prometido
sin escritor no se exige a nadie: queda publicado hasta que una tool lo escriba
o se anote su `superseded_by`.

{SCHEMA_POR_TIPO}

### Clase de documento por sección (Diátaxis)

Fuente: `vault_registry.SECTION_DOCUMENTACION`. Una nota hereda la clase de su
sección; escribir en una sección una nota de otra clase es colocarla mal.

{TABLA_DOCUMENTACION}

### Trazabilidad, versionado y su correlación con estado y versión

Fuente: `vault_registry.EJES_DOCUMENTACION` y `MODOS_DE_VERSION`. Cada clase de
documento declara con qué se traza —los campos son los que escriben las tools
nombradas— y cómo se versiona. El estado de la nota puede endurecer ese modo, y
la versión del estándar fija qué contrato de frontmatter se le exige.

{EJES_DOCUMENTACION}

### Estructura mínima (guideline)

- Pattern: ## Contexto, ## Implementación, ## Trade-offs, ## Evolución
- Requirement: ## Descripción, ## Acceptance Criteria, ## Traceability
- Test: ## Setup, ## Steps, ## Expected, ## Results

### Comentarios en el código (guideline) y lo que no se mide

Un comentario dice el porqué y apunta a la decisión (`03_Decisions/` en un vault,
`@vault:` desde el código); lo que el código ya dice no se comenta. Fuente:
`vault_sdd_init.HUECOS_DE_METODOLOGIA`.

{HUECOS_DE_METODOLOGIA}

### Cuándo crear vs enriquecer

- **Crear** cuando: concepto NO existe, <70% overlap con existente
- **Enriquecer** cuando: overlap topical pero <70%, canónica tiene <3 líneas
- **Archivar** cuando: deprecado por patrón más nuevo, migrado, consolidado

---

## EN

### Scientific documentation principles

(See ES section above.)

### Canonical schema per type (hard rule)

(See table above in ES section.)

### Document class per section (Diátaxis)

(See table above in ES section: `vault_registry.SECTION_DOCUMENTACION`.)

### Traceability, versioning and their correlation with status and version

(See tables above in ES section: `vault_registry.EJES_DOCUMENTACION`,
`MODOS_DE_VERSION`, `vault_registry.regimen_de_estado` and
`vault_contrato_nota.HISTORIA`.)

### Minimum structure (guideline)

(See list above in ES section.)

### Code comments (guideline) and what is not measured

(See table above in ES section: `vault_sdd_init.HUECOS_DE_METODOLOGIA`.)

### When to create vs enrich

(See list above in ES section.)
"""


def generate_process_antipatterns(vault_root: Path, drift: dict) -> str:
    """Generate 07-process-antipatterns.md."""
    return """# Process Antipatterns — Antipatrones de Proceso

> ES arriba, EN abajo.

---

## ES

### SP-01: Delete sin change_log

**Síntoma**: Nota eliminada que no aparece en `.change-log.jsonl`.

**Prevención**: Antes de eliminar, llamar `vault_change_log --action deleted`.

### SP-02: Linkar sin verificar

**Síntoma**: `[[nombre]]` que apunta a nota inexistente.

**Prevención**: `vault_search(query='nombre')` antes de linkar.

### SP-03: Sin snapshot antes de operaciones masivas

**Síntoma**: Cambios sin backup previo, errores irreversibles.

**Prevención**: `vault_backup` antes de operaciones masivas.

### SP-04 (nuevo): Modificar .md directamente (v36)

**Síntoma**: Notas editadas fuera de `vault_write`, sin secret scan.

**Prevención**: Toda edición de `.md` debe pasar por `vault_write`.

### SP-05 (nuevo): Pre-commit sin CI gate (v36)

**Síntoma**: Cambios sin validación automática.

**Prevención**: `.github/workflows/vault-ci.yml` corre en cada PR.

---

## EN

### SP-01: Delete without change_log

(See ES section above.)

### SP-02: Linking without verification

(See ES section above.)

### SP-03: No snapshot before mass operations

(See ES section above.)

### SP-04 (new): Direct .md modification (v36)

(See ES section above.)

### SP-05 (new): Pre-commit without CI gate (v36)

(See ES section above.)
"""


def generate_roadmap(vault_root: Path, drift: dict) -> str:
    """Generate 08-roadmap.md with prioritized findings."""
    return f"""# Roadmap — Hoja de Ruta

> Hallazgos pendientes priorizados. Severity-based.
> Pending findings prioritized. Severity-based.

---

## ES

Total de hallazgos documentados en auditoría 2026-06-28: 85+

### Críticos (en curso)

- ✅ A2/A3: AP-24, AP-25 registrados en NORM_CATALOG
- ✅ A1: Versión triple sincronizada en v36.0
- ✅ B1: atomic_write_text temp leak fixed
- ✅ C1/C2: Trace files unificados en 00_System/
- ✅ F1/F2: CI + 132 tests passing
- ✅ I1/I5: Secret scanning integrado en atomic_write_text

### Pendientes (próximas fases)

| ID | Severidad | Descripción |
|---|---|---|
| D2 | HIGH | ~~Hotfix path undocumented~~ -- saldada; 2026-11-30 (`docs/HOTFIX.md`) |
| D3 | HIGH | ~~vault_init --clean no backup before wipe~~ -- saldada; verificado 2026-11-30 (cuarentena verificada, `scripts/vault_init.py:26`) |
| D4 | MEDIUM | Version detection by folder heuristic is fragile |
| G1 | HIGH | No guidance for concurrent users |
| G2 | HIGH | No fork-and-modify scenario guidance |
| H1 | HIGH | ~~No vault_undo tool~~ -- saldada; verificado 2026-11-30 (`scripts/vault_undo.py`) |
| H2 | HIGH | --dry-run only on 12 of 94 scripts |
| H6 | MEDIUM | ~~Missing common commands (vault_delete, vault_rename, etc.)~~ -- saldada; verificado 2026-11-30 (`vault_delete`, `vault_move`) |
| J1 | HIGH | ~~No plugin/extension system~~ -- saldada; 2026-12-02 (ADR-0005, extensiones declarativas) |
| J3 | HIGH | ~~NORM_CATALOG not externally extendable~~ -- saldada; 2026-12-02 (`00_System/extensiones/normas.yaml`) |
| K3 | HIGH | ~~Two slugify implementations (25+ duplicates)~~ — SALDADA en v41.25 (CN-05: 15 sombras borradas, un dueño) |
| K4 | HIGH | ~~utcnow duplicated in 15+ scripts~~ — SALDADA en v41.25 (CN-05: 9 sombras borradas, un dueño) |

---

## EN

Total findings documented in audit 2026-06-28: 85+

### Critical (in progress)

(See list above in ES section.)

### Pending (next phases)

(See table above in ES section.)
"""


def generate_metrics(vault_root: Path, drift: dict) -> str:
    """Generate 09-metrics.md."""
    return """# Metrics — Métricas

> ES arriba, EN abajo.

---

## ES

### Métricas de salud del vault

| Métrica | Rango | Fuente | Significado |
|---|---|---|---|
| **healthScore** | 0-100 | vault_audit | Salud agregada del vault (penalizaciones); se satura en 0 con mucha deuda |
| **healthIndex** | 0-100 | vault_audit (`calcular_salud`) | Media de la salud de las seis familias; la lectura que no se satura |
| **healthProfile** | por familia | vault_audit (`calcular_salud`) | Cuánto restó cada familia y si tocó su tope |
| **exempted** | lista | vault_audit (`issues.exempted`) | Hallazgos descontados por `exceptions:` en la nota (ADR-0010) |
| **dqHealth.overall_dq_score** | 0-1 | vault_quality_check | Calidad de datos agregada |
| **dqHealth.notes_below_07** | int | vault_quality_check | Notas con DQ < 0.7 |
| **tag_health_score** | 0-100 | vault_audit | Salud del tag registry |
| **orphan_count** | int | vault_graph | Notas sin relaciones |
| **broken_link_count** | int | vault_audit (brokenLinks) | Links a notas inexistentes |
| **mermaid_error_count** | int | vault_mermaid_check | Errores de sintaxis Mermaid |
| **render_error_count** | int | vault_fix_brackets | Errores de render markdown (AP-26) |
| **idempotency_score** | 0-100 | (v36 nuevo) | Cobertura de file_lock + atomic_write |
| **trace_coverage** | % | (v36 nuevo) | % ops con trace entry |
| **secret_findings** | int | vault_secret_scan | Secretos detectados bloqueados |

### Umbrales recomendados

Sobre `healthScore`, que con mucha deuda se satura en 0: para ver qué familia
falla, lee `healthIndex` y `healthProfile`.

- healthScore >= 80: OK
- healthScore 50-79: warning
- healthScore < 50: critical

---

## EN

### Vault health metrics

(See table above in ES section.)

### Recommended thresholds

(See list above in ES section.)
"""


def generate_appendices(vault_root: Path, drift: dict) -> str:
    """Generate 10-appendices.md."""
    return """# Appendices — Apéndices

> ES arriba, EN abajo.

---

## ES

### A. Tool reference
Delegate a `scripts/README.md` (declarado en `00_System/tool-spec.json`).

### B. Norm reference
Delegate a `scripts/vault_norms.py` `NORM_CATALOG`.

### C. Spec-memory schema
`00_System/spec-memory.json` (auto-generado por vault_spec_memory).

### D. ISO standards map

| Estándar | Aplicación |
|---|---|
| ISO/IEC 25010 | Data quality (DQ dimensions) |
| ISO/IEC 12207 | Software lifecycle |
| ISO/IEC 14721 | OAIS (reference model for archives) |
| ISO/IEC 27001 | Information security |
| ISO/IEC 42001 | AI management |
| ISO 9001 | Quality management |

### E. Glosario bilingüe

| ES | EN |
|---|---|
| Antipatrón | Antipattern |
| Estado | State |
| Transición | Transition |
| Bloqueante | Blocking |
| Advertencia | Warning |
| Trazabilidad | Traceability |
| Idempotencia | Idempotency |
| Versionado | Versioning |
| Observabilidad | Observability |
| Auditoría | Audit |
| Lint | Lint |
| Plantilla | Template |
| Andamiaje | Scaffold |
| Estándar | Standard |
| Catálogo | Catalog |
| Referencia canónica | Canonical reference |
| Sombra | Shadow |
| Duplicado | Duplicate |
| Huérfano | Orphan |
| Roto | Broken |

---

## EN

### A. Tool reference
Delegate to `scripts/README.md` (declared in `00_System/tool-spec.json`).

### B. Norm reference
Delegate to `scripts/vault_norms.py` `NORM_CATALOG`.

### C. Spec-memory schema
`00_System/spec-memory.json` (auto-generated by vault_spec_memory).

### D. ISO standards map

(See table above in ES section.)

### E. Bilingual glossary

(See table above in ES section.)
"""


def generate_integrity_report(
    vault_root: Path, drift: dict, generated_files: list
) -> dict:
    """Generate integrity-report.json content."""
    return {
        "ok": True,
        "tool": "vault_sdd_init",
        "skill_version": "1.0",
        "vault_version": drift.get("version", "unknown"),
        "generated_at": utcnow(),
        "generated_files": generated_files,
        "expected_files": EXPECTED_OUTPUTS,
        "missing_files": [f for f in EXPECTED_OUTPUTS if f not in generated_files],
        "drift": drift,
        "checks_passed": len(drift.get("missing_norms", [])) == 0,
        "warnings": drift.get("warnings", []),
    }


def generate_gaps_md(vault_root: Path, drift: dict) -> str:
    """Generate gaps.md with prioritized findings."""
    return f"""# Gaps — Brechas Detectadas

> Lista priorizada de brechas detectadas durante la generación del SDD.
> Esta plantilla se escribe una sola vez: lo que completes aquí no lo pisa
> ninguna ejecución posterior. Para regenerarla a sabiendas:
> `python vault_sdd_init.py --bilingual --regenerate-gaps`.

---

## ES

### Generado: {utcnow()}

### Drift detectado

- **Versión del vault:** {drift.get("version", "unknown")}
- **Normas faltantes:** {len(drift.get("missing_norms", []))}
- **Warnings:** {len(drift.get("warnings", []))}

### Hallazgos abiertos

Ver [08-roadmap.md](./08-roadmap.md) para la lista priorizada completa.

### Acciones manuales requeridas

1. Revisar y completar los schemas canónicos en [06-documentation-methodology.md](./06-documentation-methodology.md).
2. Revisar y aprobar los state machines en [01-state-machines.md](./01-state-machines.md).
3. Validar la reference matrix en [05-reference-matrix.md](./05-reference-matrix.md).
4. Cerrar los hallazgos críticos del [08-roadmap.md](./08-roadmap.md).

---

## EN

### Generated: {utcnow()}

### Detected drift

(See ES section above.)

### Open findings

See [08-roadmap.md](./08-roadmap.md) for full prioritized list.

### Required manual actions

(See list above in ES section.)
"""


GENERATORS = {
    "README.md": generate_readme,
    "00-principles.md": generate_principles,
    "01-state-machines.md": generate_state_machines,
    "02-implementation.md": generate_implementation,
    "03-usage.md": generate_usage,
    "04-antipatterns.md": generate_antipatterns,
    "05-reference-matrix.md": generate_reference_matrix,
    "06-documentation-methodology.md": generate_methodology,
    "07-process-antipatterns.md": generate_process_antipatterns,
    "08-roadmap.md": generate_roadmap,
    "09-metrics.md": generate_metrics,
    "10-appendices.md": generate_appendices,
}


def main() -> int:
    parser = argparse.ArgumentParser(
        description="vault-sdd-init — Generate SDD documentation for the vault",
        allow_abbrev=False,
    )
    parser.add_argument(
        "--bilingual", action="store_true", help="Generate ES + EN content"
    )
    parser.add_argument(
        "--dry-run", action="store_true", help="Show plan without writing"
    )
    parser.add_argument(
        "--force", action="store_true",
        help="Compatibilidad: la generación de los 12 derivados ya es "
             "incondicional en cada corrida. Nunca pisa gaps.md; para "
             "regenerarlo existe --regenerate-gaps."
    )
    parser.add_argument(
        "--regenerate-gaps", action="store_true",
        help="Reemplaza gaps.md a sabiendas: pisa lo que haya, incluido lo "
             "escrito a mano. Es la única forma de regenerarlo."
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Compara el rango del disco contra NORM_CATALOG; 1 si desfasado (AP-47)",
    )
    parser.add_argument(
        "--sync",
        action="store_true",
        help="Reescribe solo los documentos con desfase de contenido (FLAG-004): "
             "lo que corre vault_fix_all; los demás conservan su marca temporal",
    )
    parser.add_argument(
        "--vault-root",
        default=str(_raiz()),
        help="Vault root path (default: auto-detect)",
    )
    args = parser.parse_args()

    vault_root = Path(args.vault_root).resolve()
    sdd_dir = vault_root / SDD_OUTPUT_DIR

    if args.check:
        # Envelope en JSON y nada más: `--check` es una puerta de CI, y lo que
        # imprime tiene que poder leerlo una tool, no solo una persona.
        envelope = sdd_coherence(vault_root)
        envelope["content_drift"] = sdd_desfase_de_contenido(vault_root)
        if envelope["content_drift"]:
            envelope["ok"] = False
        print(json.dumps(envelope, ensure_ascii=False, indent=2))
        return 0 if envelope["ok"] else 1

    if args.sync:
        # FLAG-004 (2026-12-02): `docs/sdd/` es derivado y el pre-commit no lo
        # regeneraba —`vault_fix_all` no tenía paso suyo—, así que 09-metrics y
        # 08-roadmap quedaban atrás hasta que `test_ap47` lo decía en la
        # batería. Regenerar los catorce en cada commit reescribiría la marca
        # temporal de todos; aquí se reescribe solo lo que difiere en contenido,
        # con el mismo criterio que `--check`. `gaps.md` no está en GENERATORS:
        # nunca se toca.
        desfasados = sdd_desfase_de_contenido(vault_root)
        drift = detect_drift(vault_root)
        if not args.dry_run:
            for fname in desfasados:
                atomic_write_text(sdd_dir / fname, GENERATORS[fname](vault_root, drift))
        print(json.dumps({
            "ok": True,
            "tool": "vault_sdd_init",
            "sync": True,
            "dry_run": bool(args.dry_run),
            "written": [] if args.dry_run else desfasados,
            "written_count": 0 if args.dry_run else len(desfasados),
            "would_write": desfasados,
            "path": str(sdd_dir),
        }, ensure_ascii=False, indent=2))
        return 0

    # El informe de progreso va a stderr y el envelope a stdout, que son dos
    # lectores distintos. Estaban mezclados en el mismo canal, así que la salida
    # de la tool no era JSON parseable: `vault_smoke` la reportó como «la salida
    # no es JSON» la primera vez que la ejerció —esta tool entró al catálogo en
    # v39.4, y hasta entonces nadie la había ejecutado por el camino de una tool—.
    # Las líneas siguen imprimiéndose igual para quien la corre a mano.
    def traza(*a):
        print(*a, file=sys.stderr)

    traza(f"vault-sdd-init v{SKILL_VERSION}")
    traza(f"Vault: {vault_root}")
    traza(f"Output: {sdd_dir}")
    traza(f"Bilingual: {args.bilingual}")
    traza(f"Dry-run: {args.dry_run}")
    traza()

    drift = detect_drift(vault_root)
    traza(f"Drift detected:")
    traza(f"  Version: {drift['version']}")
    traza(f"  Missing norms: {len(drift['missing_norms'])}")
    traza(f"  Warnings: {len(drift['warnings'])}")
    traza()

    if args.dry_run:
        traza("DRY RUN: would generate the following files:")
        for fname in EXPECTED_OUTPUTS:
            target = sdd_dir / fname
            traza(f"  {target}")
        traza()
        traza("No files written.")
        # También en seco hay que devolver envelope: un modo de la tool que no
        # emite JSON es un modo que ninguna otra tool puede consumir.
        print(json.dumps({
            "ok": True,
            "tool": "vault_sdd_init",
            "dry_run": True,
            "would_write": list(EXPECTED_OUTPUTS),
            "written": [],
            "written_count": 0,
            "preserved": [],
            "path": str(sdd_dir),
        }, ensure_ascii=False, indent=2))
        return 0

    sdd_dir.mkdir(parents=True, exist_ok=True)
    generated = []
    for fname, generator in GENERATORS.items():
        target = sdd_dir / fname
        content = generator(vault_root, drift)
        atomic_write_text(target, content)
        generated.append(fname)
        traza(f"  [OK] {fname}")

    # After all MD files are written, generate integrity + gaps
    integrity = generate_integrity_report(
        vault_root, drift, generated + ["integrity-report.json", "gaps.md"]
    )
    atomic_write_json(sdd_dir / "integrity-report.json", integrity)
    traza(f"  [OK] integrity-report.json")

    # `gaps.md` es el único de los 14 declarado *manual fill*, y **lo que
    # existe se preserva sin inspeccionar su contenido**: ni el ciclo normal
    # ni `--force` lo pisan. `--force` levanta la idempotencia de lo generado,
    # no el permiso para pisar lo escrito a mano — un `--force` para refrescar
    # el rango se llevó por delante 85 hallazgos redactados a mano (incluida
    # la tabla de prioridades de FASE 0). La heurística que quedó entonces
    # —«sin el título `# Gaps` o con menos de 200 caracteres se regenera»—
    # era el mismo defecto por la otra puerta: reproducido el 2026-11-09
    # (hallazgo 3.2 de la re-auditoría del vault), un `gaps.md` manual de
    # tres líneas se destruía con `ok: true`. Regenerarlo exige
    # `--regenerate-gaps`: explícito, a sabiendas, y dicho en el envelope.
    gaps_content = generate_gaps_md(vault_root, drift)
    gaps_path = sdd_dir / "gaps.md"
    escritos_gaps: list = []
    preservados: list = []
    if gaps_path.exists() and not args.regenerate_gaps:
        preservados.append("gaps.md")
        traza("  [SKIP] gaps.md (preservado: existe y nadie pisa lo escrito a "
              "mano; --regenerate-gaps lo reemplaza a sabiendas)")
    else:
        motivo = ("reemplazado a sabiendas (--regenerate-gaps)"
                  if args.regenerate_gaps else "plantilla nueva")
        atomic_write_text(gaps_path, gaps_content)
        escritos_gaps.append("gaps.md")
        traza(f"  [OK] gaps.md ({motivo})")

    traza()
    traza(f"Generated {len(generated) + 2} files in {sdd_dir}")
    traza(f"Drift status: {'PASS' if integrity['checks_passed'] else 'WARN'}")
    if integrity["warnings"]:
        traza(f"Warnings: {integrity['warnings']}")

    # Envelope con indicador de trabajo (AP-37). Las líneas de arriba las lee
    # una persona; esto lo lee una tool. Sin un conteo de lo escrito, un `ok`
    # de una ejecución que no generó nada es indistinguible de una que generó
    # los 14 documentos — y `gaps.md` preservado no es `gaps.md` escrito, así
    # que se cuentan por separado en vez de sumarlos en un total amable.
    print(json.dumps({
        "ok": True,
        "tool": "vault_sdd_init",
        "written": generated + ["integrity-report.json"] + escritos_gaps,
        "written_count": len(generated) + 1 + len(escritos_gaps),
        "preserved": preservados,
        "path": str(sdd_dir),
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(wrap_main(main, "vault_sdd_init"))
