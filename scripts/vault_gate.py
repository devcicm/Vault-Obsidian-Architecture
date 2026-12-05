#!/usr/bin/env python3
"""vault_gate — la puerta única: corre todas las puertas de cierre y agrega el veredicto.

El problema que resuelve no es de comodidad. Las puertas estaban repartidas en un
checklist de prosa dentro de `AGENTS.md`, y una lista en prosa tiene tres fallos
que ya se cobraron su precio en este repo:

1. **Nadie sabe cuántas son.** Se decía "las siete puertas" mientras el checklist
   tenía ocho ítems y la práctica corría seis. El número era folclore.
2. **Añadir una puerta no la pone en circulación.** Una puerta nueva que nadie
   añade al checklist es un guard que no corre — y un guard que no corre es
   exactamente lo que AP-42 castiga: superficie publicada sin ejecutar.
3. **Correrlas a mano las corre a medias.** Ocho comandos escritos uno a uno se
   ejecutan completos el primer día y salteados el décimo, y el que se saltea es
   siempre el más lento.

Por eso la lista **canónica vive aquí, en código**, y el checklist de `AGENTS.md`
se comprueba contra ella (`--check-doc`). El orden es el del estándar: registro
canónico primero, doc después, guard que falla si divergen. Al revés —lista en el
doc, código que la sigue— sería AP-50 estrenada en la misma versión que la declara.

    python scripts/vault_gate.py              # corre todas, envelope agregado
    python scripts/vault_gate.py --strict     # exit 1 si alguna falla
    python scripts/vault_gate.py --strict --nivel rapida  # carril dev (~80 s)
    python scripts/vault_gate.py --list       # qué puertas hay y qué mide cada una
    python scripts/vault_gate.py --check-doc  # el checklist de AGENTS.md vs. este registro

## Lo que esta tool NO hace

**No reimplementa ninguna comprobación y no baja el enforcement de ninguna norma**
(regla 5). Cada puerta se ejecuta como subproceso, con su propio exit code y su
propio envelope, y `vault_gate` solo agrega. Si mirara los datos por su cuenta
sería una segunda fuente de verdad sobre el estado del repo — AP-05 — y además
mediría con su criterio en vez del de la puerta, que es AP-44.

**No sustituye a `pytest`.** La suite es lenta y estas son rápidas; correrlas
antes de la suite ahorra el ciclo largo cuando algo evidente está roto, pero
verde aquí no es verde allí.
"""

import argparse
import ast
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

sys.path.insert(0, str(Path(__file__).parent))
# E-09 (2026-11-29): la raíz del checkout va antes que site-packages. Con la
# wheel instalada (no editable), `import vault` resolvía al paquete instalado,
# que no trae `meta_toolkit` (exclusión de la wheel), y la puerta no arrancaba.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from vault.kernel import rutas
from vault.meta_toolkit.estandar.carriles import CARRILES
from vault_errors import emit_error, wrap_main

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = Path(__file__).resolve().parent

#: El registro canónico de puertas de cierre. Añadir una aquí la pone en
#: circulación en el mismo commit — que es la mitad que faltaba.
#:
#: `mide` no es decoración: es lo que se lee cuando una puerta falla y hay que
#: decidir si es un fallo real o un artefacto derivado que solo hay que
#: regenerar. Las que tienen `fix` se arreglan solas; las que no, no.
#:
#: `nivel` dice en qué carril corre cada una (ver `NIVELES`). Es explícito en
#: cada entrada y no un default: una puerta nueva tiene que decidir dónde va.
#: Ejes funcionales de las puertas: permiten correr solo el eje tocado en
#: segundos durante desarrollo sin rebajar el carril `merge`.
EJES = ("contratos", "seguridad", "documentacion", "arquitectura", "producto")

PUERTAS: List[Dict[str, Any]] = [
    {
        "id": "framework",
        "nivel": "rapida",
        "eje": "documentacion",
        "cmd": ["vault_norms.py", "--check-framework"],
        "mide": "El manifiesto documenta todo id del marco de datos y toda norma "
                "catalogada tiene sección propia",
        "fix": None,
    },
    {
        "id": "catalogo",
        "nivel": "rapida",
        "eje": "contratos",
        "cmd": ["vault_mcp_catalog.py", "--check"],
        "mide": "El catálogo Python y tools-catalog.json no divergen",
        "fix": "python scripts/vault_mcp_catalog.py --sync",
    },
    {
        "id": "contratos",
        "nivel": "rapida",
        "eje": "contratos",
        "cmd": ["vault_mcp_catalog.py", "--check-contracts"],
        "mide": "Toda tool del catálogo tiene entrada en tool-spec.json, toda "
                "entrada que ya no está declara su status en vez de borrarse, y "
                "ninguna tool tiene a la vez backend nativo en Node y script "
                "Python (AP-48)",
        "fix": None,
    },
    {
        "id": "conteos",
        "nivel": "rapida",
        "eje": "documentacion",
        "cmd": ["vault_doc_counts.py", "--check", "--strict"],
        # La puerta cuenta la suite con `pytest --collect-only`: su coste
        # crece con cada test que se añade. El presupuesto del runner es de
        # 600 s, pero el hijo se autodimensionaba con 60 s y moría antes
        # (nota de causa raíz «The gate that counts tests has five seconds of
        # headroom», 2026-10-30). Aquí se declara el presupuesto propio y
        # `_correr` lo reenvía al hijo.
        "timeout": 300,
        "mide": "Ninguna cifra de la documentación está escrita a mano (AP-47)",
        "fix": "python scripts/vault_doc_counts.py --fix",
    },
    {
        "id": "doc_sync",
        "nivel": "rapida",
        "eje": "documentacion",
        "cmd": ["vault_doc_sync.py", "--check", "--strict"],
        "mide": "Toda tool tiene sección en scripts/README.md, el índice una fila "
                "por grupo y todo enlace relativo de la documentación llega a un "
                "fichero que existe",
        "fix": "python scripts/vault_doc_sync.py --fix  (solo el índice; las "
               "secciones se escriben a mano)",
    },
    {
        "id": "entorno_doc",
        "nivel": "rapida",
        "eje": "documentacion",
        "cmd": ["vault_entorno.py", "--check-doc"],
        "mide": "El registro de variables de entorno y el documento derivado que "
                "las publica no divergen: el registro es el dueño y el doc es "
                "su proyección (AP-49)",
        "fix": "python scripts/vault_entorno.py --doc",
    },
    {
        "id": "toolkit_audit",
        "nivel": "release",
        "eje": "producto",
        "cmd": ["vault_toolkit_audit.py", "--check"],
        "mide": "AP-42 — el ejemplo documentado de cada tool ejercita la función "
                "que declara: corre de verdad (con el proyecto y los ficheros que "
                "el propio ejemplo da por existentes), su envelope cubre el "
                "contrato y, si promete idempotencia, la segunda corrida no "
                "reescribe nada. La puerta mide DEUDA NUEVA: la congelada en "
                "scripts/toolkit-audit-baseline.json está declarada y revisada "
                "(solo encoge; crecer exige --freeze --admitir-nuevos)",
        "fix": "reparar la tool o su ejemplo; el freeze del auditor solo encoge y "
               "crecer exige --freeze --admitir-nuevos",
        # El barrido copia el sandbox por cada línea de ejemplo de las 125
        # tools: medido en 850 s, muy por encima del presupuesto genérico.
        "timeout": 2400,
        "requiere_sandbox": True,
    },
    {
        "id": "noop",
        "nivel": "release",
        "eje": "producto",
        "cmd": ["vault_noop_audit.py", "--check", "--ejecutado", "--strict"],
        "mide": "AP-37 — ninguna tool con side effects devuelve ok: true sin "
                "indicador de trabajo, en lo declarado y en lo que el ejemplo "
                "emite al ejecutarse",
        "fix": "saldar la deuda y luego --freeze",
        "requiere_sandbox": True,
    },
    {
        "id": "blame",
        "nivel": "rapida",
        "eje": "seguridad",
        "cmd": ["vault_blame_audit.py", "--check", "--strict"],
        "mide": "AP-51 — ningún handler amplio devuelve un vacío indistinguible "
                "de un resultado legítimo",
        "fix": "saldar la deuda y luego --freeze",
    },
    {
        "id": "contrato_error",
        "nivel": "rapida",
        "eje": "seguridad",
        "cmd": ["vault_error_contract.py", "--check", "--strict"],
        "mide": "AP-52 \u2014 ningun envelope de error nuevo se emite fuera del "
                "contrato de ERROR_CATALOG",
        "fix": "emitir por emit_error y luego --freeze",
    },
    {
        "id": "campos",
        "nivel": "rapida",
        "eje": "contratos",
        "cmd": ["vault_spec_catalog_check.py", "--check-fields", "--strict"],
        "mide": "Contrato de campos con los repos consumidores: ningún campo "
                "estable desaparece sin quedar anotado en superseded_fields",
        "fix": "anotar el campo en superseded_fields (superseded_by + why) o "
               "volver a emitirlo; --freeze-fields solo tras revisar",
    },
    {
        "id": "baselines_no_crecen",
        "nivel": "rapida",
        "eje": "contratos",
        "cmd": ["vault_blueprint.py", "--check-no-crecen", "--strict"],
        "mide": "Ninguna baseline de deuda trae a mano firmas que HEAD no tenía "
                "sin una admisión escrita (admitidos: firma, por_que, dueno)",
        "fix": "arreglar el hallazgo; si se admite, anotarlo en `admitidos` de "
               "esa baseline con motivo y dueño",
    },
    {
        "id": "changelog",
        "nivel": "rapida",
        "eje": "documentacion",
        "cmd": ["vault_changelog_check.py", "--check", "--strict"],
        "mide": "El changelog no contradice a git: hash existente, fecha igual a "
                "la del commit, ningún `pending` de una versión ya cerrada",
        "fix": "python scripts/vault_changelog_check.py --fijar-hash  (cierra la "
               "versión en curso); corregir la fecha contra su commit",
    },
    {
        "id": "arquitectura",
        "nivel": "rapida",
        "eje": "arquitectura",
        "cmd": ["vault_arch.py", "--check", "--strict"],
        "mide": "Contextos acotados: fronteras, puertos, vocabularios con dueño, "
                "entorno declarado, AP-49 en cero",
        "fix": None,
    },
    {
        "id": "servicio",
        "nivel": "rapida",
        "eje": "arquitectura",
        "cmd": ["vault_servicio.py", "--check", "--strict"],
        "mide": "Trazabilidad tool → grupo → capacidad → servicio: todo grupo "
                "pertenece a una capacidad y toda capacidad tiene tool viva",
        "fix": "clasificar el grupo en la capacidad a la que sirve; si no sirve "
               "a ninguna, la pregunta es por qué existe el grupo",
    },
    {
        "id": "blueprint",
        "nivel": "rapida",
        "eje": "arquitectura",
        "cmd": ["vault_blueprint.py", "--check", "--strict"],
        "mide": "El plano de docs/BLUEPRINT.md no diverge de los registros, y "
                "ninguna norma estrena falta de puerta y test a la vez",
        "fix": "python scripts/vault_blueprint.py --blueprint  (regenera el "
               "plano); una norma nueva sin cobertura se cubre con un test, no "
               "se congela",
    },
    {
        "id": "norms_coherence",
        "nivel": "rapida",
        "eje": "arquitectura",
        "cmd": ["vault_norms_coherence.py", "--check", "--strict"],
        "mide": "El catálogo de normas no se contradice ni con el código que "
                "lo aplica ni con las penalizaciones que lo pesan (AP-55)",
        "fix": "que el código nombre la norma en el sitio que la aplica, o que "
               "el catálogo retire la cobertura que no tiene; ampliar la "
               "baseline no es una de las dos",
    },
    {
        "id": "criterios",
        "nivel": "rapida",
        "eje": "arquitectura",
        "cmd": ["vault_criterios.py", "--check", "--strict"],
        "mide": "Ningún módulo que clasifica notas reescribe un criterio que "
                "ya tiene dueño canónico (AP-57)",
        "fix": "importar al dueño en vez de decidir por cuenta propia; la "
               "baseline solo encoge",
    },
    {
        "id": "fuente_unica",
        "nivel": "rapida",
        "eje": "arquitectura",
        "cmd": ["vault_fuente_unica.py", "--check", "--strict"],
        "mide": "El mismo dato tipado no tiene valores distintos en varias "
                "notas del mismo ámbito (AP-05)",
        "fix": "PAT-1: una nota canónica declara el dato y las demás la "
               "enlazan; verde solo cubre la parte decidible sin interpretar",
    },
    {
        "id": "ciclos",
        "nivel": "rapida",
        "eje": "arquitectura",
        "cmd": ["vault_ciclos.py", "--check", "--strict"],
        "mide": "Ningún ciclo de importación nuevo se esquiva metiendo el "
                "import dentro de una función (AP-58)",
        "fix": "invertir la dependencia: el módulo de bajo nivel deja de "
               "pedirle el módulo entero al de alto; subir el import o "
               "ampliar la baseline no son la solución, solo esconden dónde",
    },
    {
        "id": "clones",
        "nivel": "rapida",
        "eje": "arquitectura",
        "cmd": ["vault_clones.py", "--check", "--strict"],
        "mide": "Ningún cuerpo duplicado nuevo: ni sombra dentro de un módulo ni "
                "clon entre módulos (CN-05)",
        "fix": "unir los cuerpos en su dueño; si no se puede fusionar —frontera "
               "de contexto o módulo de un solo uso— se declara con su motivo "
               "escrito en la baseline, que solo encoge",
    },
    {
        "id": "kernel",
        "nivel": "rapida",
        "eje": "arquitectura",
        "cmd": ["vault_kernel.py", "--check", "--strict"],
        "mide": "La lista del núcleo no contradice a la forma medida del grafo: "
                "K1 delegada, fan-in/fan-out contra el escalón derivado y churn "
                "contra la mediana del dominio (AP-59)",
        "fix": "sacar el módulo del kernel o darle forma de núcleo —fan-out "
               "abajo, consumidores reales—; los umbrales se derivan del "
               "escalón y se publican, así que ajustarlos para pasar no es una "
               "opción, y la baseline solo encoge",
    },
    {
        "id": "excepcion_declarada",
        "nivel": "rapida",
        "eje": "seguridad",
        "cmd": ["vault_excepcion_declarada.py", "--check", "--strict"],
        "mide": "Ningún handler captura la excepción que una librería declara "
                "dejando escapar la que lanza de verdad (AP-61)",
        "fix": "delegar en el dueño que ya la contuvo —para el frontmatter, "
               "vault_lib.parse_frontmatter— o nombrar la excepción citando al "
               "dueño; ampliar la tupla en trece sitios sin dueño es AP-57 "
               "cometido al arreglar AP-61",
    },
    {
        "id": "silencio",
        "nivel": "rapida",
        "eje": "seguridad",
        "cmd": ["vault_silencio.py", "--check", "--strict"],
        "mide": "Ningún except nuevo omite algo sin decirlo: o deja rastro en "
                "el sobre o declara `# silencio: <motivo>` (RDD-23, ADR-0019)",
        "fix": "escribir un campo del sobre (unreadable_notes, skipped, "
               "incomplete, <norma>_warning o un aviso en warnings) o declarar "
               "`# silencio: limpieza|default` si el silencio es legítimo; "
               "congelar deuda nueva exige --admitir-nuevos y la lista",
    },
    {
        "id": "recursos",
        "nivel": "rapida",
        "eje": "arquitectura",
        "cmd": ["vault_recursos.py", "--check", "--strict"],
        "mide": "Ningún consumidor cruza una frontera de contexto para leer un "
                "recurso que no necesita el fan-out del productor (AP-62)",
        "fix": "partir el productor en catálogo y motor y repuntar a los "
               "consumidores al dueño; partir el fichero solo no mueve la "
               "cifra —lo enseñó v40.27—, y reclasificar el productor al "
               "núcleo sin medirle el fan-out lo vería AP-59",
    },
    {
        "id": "procesos_git",
        "nivel": "rapida",
        "eje": "seguridad",
        "cmd": ["vault_procesos_git.py", "--check", "--strict"],
        "mide": "Ninguna tool ni módulo levanta git por su cuenta: el verbo lo "
                "juzga vault.kernel.procesos_git y un mutador solo existe si "
                "está autorizado con su motivo (AP-68)",
        "fix": "mover la llamada al dueño —ejecutar_git(repo, [...])—; si de "
               "verdad hace falta un mutador nuevo, autorizarlo en "
               "MUTADORES_AUTORIZADOS con su motivo escrito, que es el diff "
               "que lo revisa. No hay baseline: un sitio fuera del dueño es "
               "deuda nueva por definición",
    },
    {
        "id": "tests_higiene",
        "nivel": "rapida",
        "eje": "arquitectura",
        "cmd": ["vault_tests_higiene.py", "--check", "--strict"],
        "mide": "Ningún test nuevo construye a mano lo que la suite ya resuelve "
                "en un sitio: el path, el lanzador de una tool, el texto de una "
                "nota, la captura de salida o la espera (AP-69)",
        "fix": "usar el apoyo de su clase —tests/apoyo.py, el conftest, "
               "capsys—; la baseline solo encoge y congelar deuda nueva exige "
               "--freeze --admitir-nuevos",
    },
    {
        "id": "produccion",
        "nivel": "rapida",
        "eje": "documentacion",
        "cmd": ["vault_produccion.py", "--check", "--strict"],
        "mide": "Toda promesa hecha a quien instala esto —versión mínima, "
                "dependencia, plataforma, superficie de red— tiene a alguien "
                "que la ejerza, y los huecos están declarados con su motivo",
        "fix": "añadir el ejecutor que falta, o declarar la promesa como "
               "descubierta con el motivo escrito; las demás puertas "
               "miden el repo contra sí mismo y en esa sala no está el "
               "consumidor, que es como >=3.9 pasó en verde sin que ninguna "
               "máquina ejecutara 3.9",
    },
    {
        "id": "esquemas",
        "nivel": "rapida",
        "eje": "contratos",
        "cmd": ["vault_esquema.py", "--check", "--strict"],
        "mide": "Los JSON Schema de schemas/ son los que el contrato de nota "
                "produce para cada versión, y ninguno se edita a mano",
        "fix": "python scripts/vault_esquema.py --sync; si el cambio es del "
               "contrato, va en vault_contrato_nota con su fuente en HISTORIA",
    },
    {
        "id": "metricas",
        "nivel": "rapida",
        "eje": "arquitectura",
        "cmd": ["vault_metricas.py", "--check", "--strict"],
        "mide": "Toda métrica de desarrollo y de producto declara qué mide, de "
                "dónde sale y su objetivo con plazo y dueño (o por qué no lo "
                "tiene), y el histórico de observaciones solo crece",
        "fix": "corregir la entrada de METRICAS; una observación borrada se "
               "restaura desde HEAD, y docs/METRICAS.md se regenera con "
               "python scripts/vault_metricas.py --doc",
    },
    {
        "id": "doc_staleness",
        "nivel": "rapida",
        "eje": "documentacion",
        "cmd": ["vault_doc_staleness.py", "--check", "--strict"],
        "mide": "Todos los artefactos derivados del vault (data-framework.json, "
                "norm-registry.json, quality-index.json, etc.) existen y contienen JSON válido",
        "fix": "Regenerar con: vault_fundamentals --framework && vault_norms --rebuild && "
               "vault_compact_contracts && vault_quality_check && vault_tags",
        "requiere_sandbox": True,
    },
]


# Límite de cada puerta. El de la corrida entera se deriva de él y del registro:
# heredar los 60 s por defecto de `wrap_main` mataba a `vault_gate --strict`
# —el comando que AGENTS.md publica— a mitad de las puertas, que en serie
# tardan cerca de dos minutos; solo pasaba con VAULT_TOOL_TIMEOUT exportado.
# 180 s se quedaban cortos para la más pesada, `vault_noop_audit --check
# --ejecutado --strict` (AP-37): mide 92 tools contra una copia del vault y en
# Windows tarda unos cinco minutos, así que la corrida agregada la daba por
# roja por timeout mientras en directo pasaba en verde (medido 2026-10-18).
# Medido 2026-10-19: con la suite actual (5911 tests), el noop se acerca a los
# 700s porque el barrido de tests/*.py crece con cada test nuevo. 600s
# (10 min) le da margen sin pasar de "la puerta más pesada cabe en su
# límite"; 420s empezó a quedarse corto cuando la suite cruzó ~5900 tests.
LIMITE_POR_PUERTA = 600.0


#: Los niveles de una puerta. Hasta la reestructura de 2026-10-31 todas corrían
#: en cada cambio, y dos de ellas —`toolkit_audit` y `noop`, que ejecutan el
#: ejemplo de cada tool contra una copia del sandbox— eran el 88 % de los
#: ~665 s de la corrida. Ese coste lo pagaba cada commit en la rama de
#: trabajo, que es justo el sitio donde menos se puede pagar.
#:
#: - `rapida`: mide el repo leyéndolo. Corre en el carril `dev`.
#: - `release`: ejecuta el producto para medirlo. Corre al integrar y al
#:   publicar, no en cada cambio. Que no corra en `dev` no la rebaja: el
#:   carril `merge` las exige todas.
NIVELES = ("rapida", "release")

#: Lo que acepta `--nivel`. `todas` es el default para que la CI, el Makefile
#: y el colector de release sigan pidiendo lo mismo que pedían.
SELECCIONES = NIVELES + ("todas",)


def seleccion(
    nivel: str = "todas",
    eje: Optional[str] = None,
    gates: Optional[Sequence[str]] = None,
) -> List[Dict[str, Any]]:
    """Las puertas de un nivel, eje o lista puntual, en el orden del registro."""
    if nivel not in SELECCIONES:
        raise ValueError(f"nivel desconocido: {nivel!r} (válidos: {', '.join(SELECCIONES)})")
    if eje is not None and eje not in EJES:
        raise ValueError(f"eje desconocido: {eje!r} (válidos: {', '.join(EJES)})")
    elegidas = [p for p in PUERTAS if nivel == "todas" or p["nivel"] == nivel]
    if eje is not None:
        elegidas = [p for p in elegidas if p.get("eje") == eje]
    if gates is not None:
        pedidas = [g.strip() for v in gates for g in str(v).split(",") if g.strip()]
        conocidas = {p["id"] for p in PUERTAS}
        desconocidas = [g for g in pedidas if g not in conocidas]
        if desconocidas:
            raise ValueError(f"puerta desconocida: {', '.join(desconocidas)}")
        conjunto = set(pedidas)
        elegidas = [p for p in elegidas if p["id"] in conjunto]
    return elegidas


def limite_total() -> int:
    """Lo que puede tardar la corrida completa sin que nadie la mate antes."""
    return int(sum(float(p.get("timeout", LIMITE_POR_PUERTA)) for p in PUERTAS)) + 60


def _etiquetar_normas(envelope: Any) -> None:
    """El hallazgo de una puerta llega con la norma que lo explica (AP-43).

    `check_contracts` no es tool del catálogo, así que AP-48 solo llega al
    agente por aquí: la puerta `contratos` la ejecuta y este corredor la
    nombra sobre el hallazgo, no en un registro (deuda `ap48_sin_voz`).
    """
    if not isinstance(envelope, dict):
        return
    for problema in envelope.get("problems") or []:
        # AP-48 — dos implementaciones bajo un nombre y un contrato.
        if isinstance(problema, dict) and problema.get("kind") == "implementacion_paralela":
            problema.setdefault("norm", "AP-48")


def _correr(puerta: Dict[str, Any], timeout: float = LIMITE_POR_PUERTA) -> Dict[str, Any]:
    """Ejecuta una puerta como subproceso y traduce su resultado.

    `encoding` y `errors` explícitos porque en Windows el default del sistema
    rompe con los acentos de los envelopes, y un `UnicodeDecodeError` aquí se
    leería como "la puerta falló" — un fallo del corredor presentado como
    fallo del medido, que es AP-51.

    Una puerta puede declarar su propio `timeout`: el barrido del toolkit
    audita las 125 tools de verdad (copia el sandbox por línea) y se pasó del
    presupuesto genérico de 600 s —medido: 850 s—, así que el corredor lo
    mataba y la puerta reportaba un fallo que no era del medido.
    """
    timeout = float(puerta.get("timeout", timeout))
    inicio = time.monotonic()
    # El presupuesto del runner es el del hijo: sin reenviarlo, la tool se
    # autodimensionaba con 60 s (VAULT_TOOL_TIMEOUT) y una puerta que necesita
    # más moría sola, con un TOOL_TIMEOUT que no era un veredicto (nota de
    # causa raíz «The gate that counts tests has five seconds of headroom»).
    entorno = {**os.environ, "VAULT_TOOL_TIMEOUT": str(int(timeout))}
    try:
        proc = subprocess.run(
            [sys.executable, str(SCRIPTS_DIR / puerta["cmd"][0]), *puerta["cmd"][1:]],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            cwd=str(REPO_ROOT),
            env=entorno,
        )
    except subprocess.TimeoutExpired:
        return {
            "gate": puerta["id"],
            "ok": False,
            "reason": f"timeout tras {timeout:.0f}s",
            "seconds": round(time.monotonic() - inicio, 2),
        }

    salida: Dict[str, Any] = {
        "gate": puerta["id"],
        "ok": proc.returncode == 0,
        "exit_code": proc.returncode,
        "seconds": round(time.monotonic() - inicio, 2),
    }

    # El envelope de la puerta, si lo emitió. Se guarda el detalle solo cuando
    # falla: en verde son ocho JSON grandes que nadie lee.
    # Se parsea el output completo, no solo la última línea: scripts como
    # vault_arch emiten JSON pretty-printed (múltiples líneas) y
    # splitlines()[-1] devolvería solo "}", no JSON válido.
    try:
        envelope = json.loads(proc.stdout.strip())
    except (json.JSONDecodeError, IndexError):
        envelope = None

    if not salida["ok"]:
        salida["fix"] = puerta["fix"]
        _etiquetar_normas(envelope)
        salida["detail"] = envelope if envelope is not None else (
            proc.stdout or proc.stderr
        )[-1200:]
        if envelope is None:
            salida["reason"] = "la puerta no emitió JSON"
    return salida


#: Cómo materializa la CI el sandbox antes de las puertas (vault-ci.yml, paso
#: «Bootstrap del sandbox»). Es el mismo comando, no una segunda receta.
BOOTSTRAP_SANDBOX = [sys.executable, str(rutas.ruta_repo(rutas.TESTS) / "sandbox_fixture.py"),
                     "--bootstrap"]


def preparar_entorno() -> Dict[str, Any]:
    """Materializa el sandbox si faltan sus artefactos derivados (gitignored).

    En un clon recién hecho `vault-sandbox/00_System/*` no existe, y `doc_staleness`
    y `noop` salían rojos sin que hubiera defecto (v41.25, H-1). Las puertas siguen
    midiendo sin escribir: esto corre antes, solo si la comprobación falla, y su
    resultado viaja en el envelope para que no sea un efecto escondido.
    """
    try:
        medida = subprocess.run(
            [sys.executable, str(SCRIPTS_DIR / "vault_doc_staleness.py"), "--check", "--strict"],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=LIMITE_POR_PUERTA,
        )
    except subprocess.TimeoutExpired:
        return {"necesaria": None, "ok": False,
                "reason": f"doc_staleness --check: timeout tras {LIMITE_POR_PUERTA:.0f}s"}
    if medida.returncode == 0:
        return {"necesaria": False, "ok": True}
    try:
        proceso = subprocess.run(
            BOOTSTRAP_SANDBOX, capture_output=True, text=True, encoding="utf-8",
            errors="replace", cwd=str(REPO_ROOT), timeout=LIMITE_POR_PUERTA,
        )
    except subprocess.TimeoutExpired:
        return {"necesaria": True, "ok": False,
                "comando": "python tests/sandbox_fixture.py --bootstrap",
                "reason": f"bootstrap: timeout tras {LIMITE_POR_PUERTA:.0f}s"}
    resultado: Dict[str, Any] = {
        "necesaria": True,
        "ok": proceso.returncode == 0,
        "comando": "python tests/sandbox_fixture.py --bootstrap",
        "returncode": proceso.returncode,
    }
    if proceso.returncode:
        resultado["stderr"] = (proceso.stderr or proceso.stdout)[-500:]
    return resultado


def correr_todas(
    strict: bool = False,
    nivel: str = "todas",
    eje: Optional[str] = None,
    gates: Optional[Sequence[str]] = None,
) -> Dict[str, Any]:
    elegidas = seleccion(nivel, eje=eje, gates=gates)
    # G-3 (revisión adversarial 2026-11-30): la preparación corría siempre,
    # antes de medir, y reparaba el sandbox: `doc_staleness` no podía salir
    # roja y cualquier `--gate X` reconstruía el sandbox aunque X no lo mirase.
    # Ahora solo prepara si alguna puerta elegida declara `requiere_sandbox`, y
    # las que pasan tras una reparación salen `reparada`, no verdes a secas.
    if any(p.get("requiere_sandbox") for p in elegidas):
        preparacion = preparar_entorno()
    else:
        preparacion = {"necesaria": False, "ok": True,
                       "omitida": "ninguna puerta elegida mide el sandbox"}
    resultados = [_correr(p) for p in elegidas]
    reparadas: List[str] = []
    if preparacion.get("necesaria"):
        for puerta, r in zip(elegidas, resultados):
            if puerta.get("requiere_sandbox") and r["ok"]:
                r["reparada"] = True
                reparadas.append(r["gate"])
    fallidas = [r["gate"] for r in resultados if not r["ok"]]
    salida: Dict[str, Any] = {
        "ok": not fallidas,
        "tool": "vault_gate",
        "nivel": nivel,
        "preparacion": preparacion,
        "gates_total": len(elegidas),
        # Lo que no corrió se dice: un verde de `rapida` no es el de `todas`.
        "skipped_gates": [p["id"] for p in PUERTAS if p not in elegidas],
        "passing": len(resultados) - len(fallidas),
        "failing": len(fallidas),
        "failed_gates": fallidas,
        # Verdes solo porque la preparación reparó antes el sandbox.
        "repaired_gates": reparadas,
        "seconds": round(sum(r["seconds"] for r in resultados), 2),
        "gates": resultados,
        "hint": (
            "Verde aquí no es verde en la suite: `python -m pytest tests/` sigue "
            "siendo obligatorio antes de cerrar un cambio."
        ),
    }
    if eje is not None:
        salida["eje"] = eje
    return salida


#: Marcas del bloque derivado dentro de `AGENTS.md`. Lo de dentro lo escribe
#: `checklist()`; lo de fuera se escribe a mano y no se toca.
MARCA_INICIO = "<!-- puertas:inicio — generado por vault_gate.py --fix-doc -->"
MARCA_FIN = "<!-- puertas:fin -->"


def checklist() -> str:
    """El bloque del checklist, derivado de `PUERTAS`.

    Hasta v40.16 cada puerta llevaba en `AGENTS.md` su propio párrafo escrito a
    mano: dieciséis ensayos que repetían `mide` y `fix` con otras palabras. Eso
    es una segunda fuente de verdad sobre lo que mide cada puerta (AP-05) y
    envejece en la dirección cómoda — el registro cambia y la prosa se queda.
    Ahora se genera, y el `fix` que se lee cuando algo se pone en rojo es
    literalmente el del registro.

    Lo que **no** se deriva y sigue a mano fuera del bloque: por qué existe cada
    decisión, y las trampas que no caben en un campo.
    """
    lineas = [MARCA_INICIO, ""]
    for p in PUERTAS:
        cmd = "python scripts/" + " ".join(p["cmd"])
        lineas.append(f"- [ ] `{cmd}`")
        lineas.append(f"      {p['mide']}.")
        if p["fix"]:
            lineas.append(f"      *Se arregla con:* {p['fix']}")
        if p["nivel"] != "rapida":
            lineas.append(f"      *Nivel:* {p['nivel']} — no corre en el carril `dev` "
                          "(`--nivel rapida`); la exige el carril `merge`.")
    lineas += ["", MARCA_FIN]
    return "\n".join(lineas)


#: El registro de por qué existe cada puerta. Derivado entero: el porqué se
#: lee del docstring de la tool que la puerta ejecuta —donde lo lee quien la
#: abre— y no se escribe aquí una segunda vez.
RAZONES = Path("docs") / "PUERTAS.md"
_ALIAS = re.compile(r"El dueño vive en `([^`]+\.py)`")
_NORMA = re.compile(r"\b(AP-\d+|PAT-\d+|SP-\d+|CN-\d+)\b")


def _docstring(script: Path) -> str:
    """El docstring del módulo; si es un alias (ADR-0002), el de su dueño."""
    doc = ast.get_docstring(ast.parse(script.read_text(encoding="utf-8"))) or ""
    alias = _ALIAS.search(doc)
    if alias and (REPO_ROOT / alias.group(1)).exists():
        return _docstring(REPO_ROOT / alias.group(1))
    return doc


def _prosa(parrafo: str) -> str:
    """Un párrafo en una línea; si abre una lista, la lista conserva sus filas."""
    texto, _, lista = parrafo.partition("\n- ")
    linea = " ".join(texto.split())
    if not lista:
        return linea
    filas = ["- " + " ".join(f.split()) for f in lista.split("\n- ")]
    return linea + "\n\n" + "\n".join(filas)


def razon(puerta: Dict[str, Any]) -> Dict[str, Any]:
    """Resumen y primer párrafo de prosa del docstring, y las normas que cita."""
    doc = _docstring(SCRIPTS_DIR / puerta["cmd"][0])
    parrafos = [b.strip() for b in doc.split("\n\n") if b.strip()]
    resumen = " ".join(parrafos[0].split()) if parrafos else ""
    cuerpo = next((_prosa(b) for b in parrafos[1:]
                   if not b.startswith(("#", "-", "python", "    ", "|"))), "")
    normas = sorted(set(_NORMA.findall(resumen + " " + puerta["mide"])),
                    key=lambda c: (c.split("-")[0], int(c.split("-")[1])))
    return {"resumen": resumen, "porque": cuerpo,
            "normas": [n for n in normas if (REPO_ROOT / "normas" / n).is_dir()]}


def razones() -> str:
    lineas = [
        "# Las puertas de cierre y por qué existe cada una", "",
        "> **Derivado.** Sale de `vault_gate.PUERTAS` y del docstring de cada tool;",
        "> se regenera con `python scripts/vault_gate.py --fix-doc` y `--check-doc`",
        "> falla si diverge. Lo escrito a mano aquí se pierde: el porqué se corrige",
        "> en el docstring de la tool.", "",
        f"Puertas: {len(PUERTAS)}. Verde en todas no es verde en la suite.", "",
    ]
    for p in PUERTAS:
        r = razon(p)
        lineas += [f"## `{p['id']}`", "",
                   f"- **Comando:** `python scripts/{' '.join(p['cmd'])}`",
                   f"- **Mide:** {p['mide']}.",
                   f"- **Nivel:** `{p['nivel']}`"]
        if p["fix"]:
            lineas.append(f"- **Se arregla con:** {p['fix']}")
        if r["normas"]:
            lineas.append("- **Normas:** " + ", ".join(
                f"[{n}](../normas/{n}/porque.md)" for n in r["normas"]))
        lineas += ["", f"**{r['resumen']}**", ""]
        if r["porque"]:
            lineas += [r["porque"], ""]
    return "\n".join(lineas)


def puertas_doc() -> str:
    """`docs/PUERTAS.md`: el porqué de cada puerta y el checklist derivado.

    El checklist vivía dentro de `AGENTS.md`; desde el recorte del contexto raíz
    vive aquí, junto al porqué. `AGENTS.md` solo enlaza: el contrato de agente
    no paga en cada sesión las 31 filas de puertas.
    """
    return razones().rstrip() + "\n\n" + checklist() + "\n"


def _al_dia(ruta: Path, contenido: str) -> bool:
    doc = REPO_ROOT / ruta
    if not doc.exists():
        return False
    return doc.read_text(encoding="utf-8").replace("\r\n", "\n").strip() == contenido.strip()


def _razones_al_dia() -> bool:
    """El porqué de `docs/PUERTAS.md` coincide, sin mirar el bloque derivado."""
    doc = REPO_ROOT / RAZONES
    if not doc.exists():
        return False
    texto = doc.read_text(encoding="utf-8").replace("\r\n", "\n")
    if MARCA_INICIO in texto and MARCA_FIN in texto:
        texto = texto.split(MARCA_INICIO, 1)[0] + texto.split(MARCA_FIN, 1)[1]
    return texto.strip() == razones().strip()


#: Los carriles se publican aquí, derivados de `vault.meta_toolkit.estandar.carriles`.
CARRILES_DOC = Path("docs") / "CARRILES.md"


def _niveles_del_carril(carril: Dict[str, Any]) -> List[str]:
    """Los niveles de puerta que nombran los pasos de un carril."""
    niveles = []
    for paso in carril["pasos"]:
        argv = paso["argv"] or ()
        if argv and argv[0] == "scripts/vault_gate.py" and "--nivel" in argv:
            niveles.append(argv[argv.index("--nivel") + 1])
    return niveles


def carriles() -> str:
    """`docs/CARRILES.md`: qué corre cada carril, qué bloquea y qué puertas incluye."""
    lineas = [
        "# Los carriles: qué se corre, cuándo y qué bloquea", "",
        "> **Derivado.** Sale de `vault.meta_toolkit.estandar.carriles.CARRILES` y de",
        "> `vault_gate.PUERTAS`; se regenera con `python scripts/vault_gate.py --fix-doc`",
        "> y `--check-doc` falla si diverge. El porqué está en el docstring del registro.", "",
        "| Carril | Cuándo | Bloquea | Dónde | Presupuesto |",
        "|---|---|---|---|---|",
    ]
    for nombre, c in CARRILES.items():
        presupuesto = (f"≤ {c['presupuesto_s']} s" if c["presupuesto_s"]
                       else c.get("presupuesto", "—"))
        lineas.append(f"| `{nombre}` | {c['cuando']} | {c['bloquea']} | {c['donde']} "
                      f"| {presupuesto} |")
    for nombre, c in CARRILES.items():
        lineas += ["", f"## `{nombre}`", ""]
        if c.get("requiere"):
            lineas += [f"Exige antes el carril `{c['requiere']}`.", ""]
        for i, paso in enumerate(c["pasos"], 1):
            argv = paso["argv"]
            cmd = f"`python {' '.join(argv)}`" if argv else "(lo comprueba la CI)"
            if not paso.get("cableado", True):
                extra = f" — **aún sin cablear**, deuda `{paso['deuda']}`"
            elif paso.get("verificado") is False:
                extra = (" — cableado en `release.yml`; **falta la primera corrida "
                         f"real**, deuda `{paso['deuda']}`")
            else:
                extra = ""
            lineas.append(f"{i}. {paso['que']}: {cmd}{extra}")
        for nivel in _niveles_del_carril(c):
            ids = [p["id"] for p in seleccion(nivel)]
            lineas += ["", f"Puertas del nivel `{nivel}` ({len(ids)}): "
                       + ", ".join(f"`{i}`" for i in ids) + "."]
    return "\n".join(lineas) + "\n"


def _bloque_publicado(texto: str) -> str:
    if MARCA_INICIO not in texto or MARCA_FIN not in texto:
        return ""
    return MARCA_INICIO + texto.split(MARCA_INICIO, 1)[1].split(MARCA_FIN, 1)[0] + MARCA_FIN


def check_doc() -> Dict[str, Any]:
    """El checklist derivado vive en `docs/PUERTAS.md` y `AGENTS.md` lo enlaza.

    Comprobaciones:

    1. **Ninguna puerta ausente** del documento derivado, por nombre de script.
    2. **El bloque derivado coincide con `checklist()`**. Sin esto, editar a
       mano el texto de una puerta pasaba desapercibido mientras el nombre del
       script siguiera ahí.
    3. **El porqué coincide con `razones()`** (v41.11).
    4. **`docs/CARRILES.md` coincide con `carriles()`**.
    5. **`AGENTS.md` enlaza a `docs/PUERTAS.md`**: el contrato de agente ya no
       repite la lista, pero no puede perder el camino al checklist.
    """
    doc = REPO_ROOT / RAZONES
    ruta_doc = RAZONES.as_posix()
    if not doc.exists():
        return emit_error("vault_gate", "FILE_NOT_FOUND", f"{ruta_doc} no encontrado")

    texto = doc.read_text(encoding="utf-8", errors="replace")
    ausentes = [p["id"] for p in PUERTAS if p["cmd"][0] not in texto]
    publicado = _bloque_publicado(texto)
    if not publicado:
        divergencia = "sin_bloque"
    elif publicado.replace("\r\n", "\n").strip() != checklist().strip():
        divergencia = "bloque_desactualizado"
    else:
        divergencia = None
    razones_al_dia = _razones_al_dia()
    carriles_al_dia = _al_dia(CARRILES_DOC, carriles())
    agents = REPO_ROOT / "AGENTS.md"
    if not agents.exists():
        enlace = "sin_agents"
    elif ruta_doc not in agents.read_text(encoding="utf-8", errors="replace"):
        enlace = "sin_enlace"
    else:
        enlace = None
    return {
        "ok": (not ausentes and not divergencia and razones_al_dia
               and carriles_al_dia and not enlace),
        "reasons_doc": str(RAZONES).replace("\\", "/"),
        "reasons_drift": None if razones_al_dia else "razones_desactualizadas",
        "lanes_doc": str(CARRILES_DOC).replace("\\", "/"),
        "lanes_drift": None if carriles_al_dia else "carriles_desactualizados",
        "agents_link": enlace,
        "tool": "vault_gate",
        "action": "check-doc",
        "gates_total": len(PUERTAS),
        "gates_missing_from_checklist": ausentes,
        "checklist_drift": divergencia,
        "hint": (
            "El registro manda: si una puerta no está en el checklist, se añade "
            "al checklist — no se quita del registro. El bloque entre marcas es "
            "derivado: se regenera con `--fix-doc`, y lo escrito a mano ahí se "
            f"pierde. `AGENTS.md` solo enlaza a `{ruta_doc}`."
        ),
    }


def fix_doc() -> Dict[str, Any]:
    """Reescribe `docs/PUERTAS.md` (checklist + porqué) y `docs/CARRILES.md`.

    `AGENTS.md` ya no se toca: su bloque de puertas se retiró para que el
    contrato de agente no pague 31 filas en cada sesión. El destino es derivado
    entero, así que se regenera completo respetando el final de línea que ya
    tenga.
    """
    doc = REPO_ROOT / RAZONES
    doc.parent.mkdir(parents=True, exist_ok=True)
    viejo = doc.read_bytes() if doc.exists() else b""
    crlf = b"\r\n" in viejo
    contenido = puertas_doc()
    if crlf:
        contenido = contenido.replace("\n", "\r\n")
    nuevo = contenido.encode("utf-8")
    cambiado = nuevo != viejo
    if cambiado:
        doc.write_bytes(nuevo)
    carriles_cambiados = not _al_dia(CARRILES_DOC, carriles())
    if carriles_cambiados:
        destino = REPO_ROOT / CARRILES_DOC
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_bytes(carriles().encode("utf-8"))
    return {
        "ok": True, "tool": "vault_gate", "action": "fix-doc",
        "changed": cambiado or carriles_cambiados,
        "reasons_changed": cambiado, "lanes_changed": carriles_cambiados,
        "gates_total": len(PUERTAS),
    }


def listar(eje: Optional[str] = None) -> Dict[str, Any]:
    elegidas = seleccion(eje=eje) if eje is not None else PUERTAS
    return {
        "ok": True,
        "tool": "vault_gate",
        "action": "list",
        "gates_total": len(elegidas),
        "axes": list(EJES),
        "gates": [
            {
                "gate": p["id"],
                "axis": p["eje"],
                "command": "python scripts/" + " ".join(p["cmd"]),
                "measures": p["mide"],
                "fix": p["fix"],
                "level": p["nivel"],
            }
            for p in elegidas
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="vault_gate — corre todas las puertas de cierre y agrega el veredicto",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Ejemplos:

  python vault_gate.py                # corre todas
  python vault_gate.py --strict       # exit 1 si alguna falla (gate de CI)
  python vault_gate.py --strict --nivel rapida   # carril dev: sin las que ejecutan el producto
  python vault_gate.py --strict --eje contratos  # solo el eje de contratos/MCP (~8 s)
  python vault_gate.py --strict --gate catalogo contratos  # puertas puntuales
  python vault_gate.py --list         # qué mide cada puerta y cómo se arregla
  python vault_gate.py --check-doc    # el checklist de AGENTS.md vs. el registro

No sustituye a la suite: `python -m pytest tests/` sigue siendo obligatorio.
""",
        allow_abbrev=False,
    )
    parser.add_argument("--strict", action="store_true",
                        help="Exit 1 si alguna puerta falla")
    parser.add_argument("--nivel", choices=SELECCIONES, default="todas",
                        help="Qué puertas correr: rapida (carril dev), release o todas "
                             "(default, lo que exigen merge y la CI)")
    parser.add_argument("--eje", choices=EJES, default=None,
                        help="Corre o lista solo las puertas de un eje funcional")
    parser.add_argument("--gate", nargs="+", dest="gates", default=None,
                        help="Corre solo las puertas indicadas por id (separadas por espacio o coma)")
    parser.add_argument("--list", action="store_true", dest="listar",
                        help="Lista las puertas sin ejecutarlas")
    parser.add_argument("--check-doc", action="store_true", dest="check_doc",
                        help="Comprueba que el checklist de AGENTS.md las cite todas")
    parser.add_argument("--fix-doc", action="store_true", dest="fix_doc",
                        help="Regenera el checklist de AGENTS.md, docs/PUERTAS.md y docs/CARRILES.md")
    args = parser.parse_args()

    if args.fix_doc:
        r = fix_doc()
        print(json.dumps(r, ensure_ascii=False))
        return 0 if r["ok"] else 1

    if args.listar:
        print(json.dumps(listar(eje=args.eje), ensure_ascii=False, indent=2))
        return 0

    if args.check_doc:
        r = check_doc()
        print(json.dumps(r, ensure_ascii=False))
        return 0 if r["ok"] else (1 if args.strict else 0)

    try:
        r = correr_todas(args.strict, args.nivel, eje=args.eje, gates=args.gates)
    except ValueError as exc:
        r = emit_error("vault_gate", "INVALID_VALUE", str(exc))
        print(json.dumps(r, ensure_ascii=False, indent=2))
        return 1
    print(json.dumps(r, ensure_ascii=False, indent=2))
    return 1 if (args.strict and not r["ok"]) else 0


if __name__ == "__main__":
    sys.exit(wrap_main(main, "vault_gate", timeout=limite_total()))
