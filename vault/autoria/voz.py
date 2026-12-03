"""Servicio de voz para los resultados de un runtime documental.

La voz es presentacion contextual del resultado de una operacion.  Esta capa
no conoce la CLI ``vault_voice``, su cobertura AP-43 ni el catalogo de tools
del estandar: recibe las normas y su orden desde el adaptador que conoce esos
registros.  Asi el emisor comun de envelopes puede hablar sin importar una
tool meta-estandar.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Mapping, Optional


_APERTURA = {
    "blocked": "Te frené a propósito.",
    "wrote": "Acabas de cambiar lo que soy.",
    "read": "Nada cambió en mí con esta llamada.",
    # AP-51: sin ledger no hay lectura que afirmar; «no pude mirar» no es «no hay».
    "unknown": "No pude leer mi registro de escrituras: no sé si esta llamada me cambió.",
}


def menciona(entrada: Any, tool: str) -> bool:
    """Una referencia con flags sigue nombrando a su tool base."""
    return any(str(item).split()[0] == tool for item in (entrada or []))


def norms_for_tool(
    tool: str,
    catalog: Iterable[Mapping[str, Any]],
    severity_order: Mapping[str, int],
) -> List[Dict[str, Any]]:
    """Selecciona las normas de una tool desde los registros canónicos dados."""
    aplica: List[Dict[str, Any]] = []
    detecta: List[Dict[str, Any]] = []
    for entrada in catalog:
        norma = dict(entrada)
        if menciona(norma.get("tools_enforcing"), tool):
            aplica.append(norma)
        elif menciona(norma.get("tools_detecting"), tool):
            detecta.append(norma)
        elif menciona(norma.get("tools_del_patron"), tool):
            detecta.append(norma)
    clave = lambda norma: (severity_order.get(norma.get("severity"), 9), norma["code"])
    return sorted(aplica, key=clave) + sorted(detecta, key=clave)


def rotacion(runtime_root: Optional[Path]) -> int:
    """Obtiene y avanza el contador persistente de voz dentro del runtime.

    El contador es deliberadamente best-effort: la voz no puede convertir una
    respuesta correcta en un error solo porque el runtime no permita escribir
    este detalle de presentacion.
    """
    try:
        if runtime_root is None:
            raise OSError("runtime root unavailable")
        ruta = Path(runtime_root) / "00_System" / ".voice-counter"
        numero = int(ruta.read_text(encoding="utf-8").strip() or 0) if ruta.is_file() else 0
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_text(str(numero + 1), encoding="utf-8")
        return numero
    except Exception:
        return os.getpid()


def _catalogo_runtime() -> Iterable[Mapping[str, Any]]:
    """Carga la hoja canónica sólo cuando el adaptador no inyectó el dato."""
    from vault_norms_catalog import NORM_CATALOG

    return NORM_CATALOG


def _orden_severidad_runtime() -> Mapping[str, int]:
    """Carga el vocabulario canónico sólo cuando no fue inyectado."""
    from vault_vocabulario import rango

    return rango("severidad", base=0, mayor_primero=False)


def _root_runtime() -> Optional[Path]:
    """Consulta el root en su hoja dueña, sin pedir la fachada de IO.

    Un consumidor del paquete puede seguir pasando ``runtime_root``
    explícitamente. Esta rama conserva la persistencia histórica al ejecutar
    desde el checkout y falla de forma inocua si esa hoja no está disponible.
    """
    try:
        from vault_raiz import escritura_admitida, get_vault_root

        raiz = get_vault_root()
        # AP-36: con la raíz adivinada no hay runtime donde persistir el
        # contador; `rotacion` cae a su rama inocua.
        if not escritura_admitida(raiz / "00_System"):
            return None
        return raiz
    except (ImportError, OSError, RuntimeError):  # silencio: default
        return None


def _norma(codigo: str, catalog: Iterable[Mapping[str, Any]]) -> Optional[Dict[str, Any]]:
    return next((dict(n) for n in catalog if n.get("code") == codigo), None)


def _etiqueta(norma: Mapping[str, Any]) -> str:
    return f"{norma['code']} — {norma['name']}"


def _siguiente(momento: str, tool: str, foco: Mapping[str, Any]) -> Optional[str]:
    """The next step, in the form that runs here, or None when nothing runs here.

    Flow QA 2026-11-17 (QA-FL-11, QA-PORT-05): `next` always named
    `python scripts/...`; an installed product has no `scripts/`, and its
    `vault run` refuses `vault_norms` and `vault_voice` because they are
    standard maintenance. The form is `comando_de_tool`'s (the owner that
    renders a recipe as `vault run` or `python scripts/`), and a recipe that
    only the checkout can run is not offered to an installed runtime.
    """
    if momento == "blocked":
        receta = f"vault_norms --show {foco['code']}"
    elif momento == "wrote":
        receta = "vault_norms --audit"
    else:
        receta = f"vault_voice --tool {tool}"
    return _ejecutable_aqui(receta)


def _ejecutable_aqui(receta: str) -> Optional[str]:
    """`receta` rendered by `comando_de_tool`, or None if this runtime refuses it.

    Every recipe of the voice names a meta-standard tool (`vault_norms`,
    `vault_voice`), and the installed `vault run` refuses those
    (`not_runtime_operation`). So the installed form of a recipe is a step that
    does not run, and it is not offered. Asking the product catalog instead
    would be an `autoria -> meta_toolkit` crossing that `vault_arch` forbids.
    """
    try:
        from vault.kernel.registry import comando_de_tool
    except ImportError:  # silencio: default
        # The voice never breaks a tool: without the owner there is no step.
        return None
    comando = comando_de_tool(receta)
    return None if comando.startswith("vault run ") else comando


#: Cuántas etiquetas de norma caben en el bloque `vault_says`. El bloque
#: viaja en **cada** respuesta: nombrar todas las reglas que mencionan la
#: tool convertía un recordatorio en ruido —27 etiquetas y 1.896 caracteres
#: en una escritura correcta, medido el 2026-11-09 por la nota
#: `norm-injection-relevance-and-noise-assessment` (hallazgo P1). El tope es
#: una decisión publicada, no un número escrito a mano en cada llamada.
LIMITE_ETIQUETAS = 5


def _modo_voz() -> str:
    """El modo de la voz en esta llamada: `normal`, `verbose` o `0`."""
    import os

    return os.environ.get("VAULT_VOICE", "1")


def normas_visibles(
    normas: List[Dict[str, Any]],
    momento: str,
    foco: Optional[Dict[str, Any]],
    catalog: Iterable[Mapping[str, Any]],
    tool: str,
) -> List[Dict[str, Any]]:
    """Las normas que el bloque nombra, y solo esas.

    La regla de la selección (P1 de la nota citada):

    - **blocked**: solo la norma que bloqueó —es la que se disparó—;
    - **wrote**: las normas que **ejercen** esa tool, las que podrían haber
      impedido lo que acaba de pasar;
    - **read** / **unknown**: la norma enfocada, que ya es una rotación de
      una sola regla; enumerar las demás no añade nada.

    Lo que este bloque **no** dice: que una norma nombrada se incumplió. Un
    recordatorio no es un veredicto, y por eso la lista se llama `norms` y
    no `violated`.
    """
    if not normas:
        return []
    if momento == "blocked":
        return [foco] if foco else []
    if momento == "wrote":
        ejercen = [
            norma for norma in catalog
            if menciona(norma.get("tools_enforcing"), tool)
        ]
        if not ejercen:
            return [foco] if foco else []
        orden = {norma["code"]: i for i, norma in enumerate(normas)}
        ejercen.sort(key=lambda n: orden.get(n["code"], 999))
        return ejercen[:LIMITE_ETIQUETAS]
    return [foco] if foco else []


def speak(
    tool: str,
    payload: Optional[Dict[str, Any]] = None,
    writes: Optional[Dict[str, int]] = None,
    *,
    catalog: Optional[Iterable[Mapping[str, Any]]] = None,
    severity_order: Optional[Mapping[str, int]] = None,
    runtime_root: Optional[Path] = None,
    voice_mode: Optional[str] = None,
    rotation: Optional[Callable[[], int]] = None,
) -> Optional[Dict[str, Any]]:
    """Construye ``vault_says`` sin depender de una fachada legacy.

    Los registros se inyectan en vez de importarse desde ``scripts/``.  El
    servicio puede por tanto importarse como paquete normal y el adaptador
    decide cuál es la fuente canónica aplicable al entorno donde se ejecuta.
    """
    # AP-43 / SP-07: recordatorios JIT en el resultado activo del agente.
    _normas_voz_jit = ("AP-43", "SP-07")
    if (voice_mode if voice_mode is not None else os.environ.get("VAULT_VOICE", "1")) == "0":
        return None

    catalogo = list(catalog if catalog is not None else _catalogo_runtime())
    severity_order = severity_order if severity_order is not None else _orden_severidad_runtime()
    runtime_root = runtime_root if runtime_root is not None else _root_runtime()
    normas = norms_for_tool(tool, catalogo, severity_order)
    # Separación de audiencias: una tool de consumidor que ya tiene normas de
    # consumidor no debe mezclar normas internas del desarrollo del estándar.
    from vault_norms_catalog import audiencia_de_norma

    normas_consumidor = [
        n for n in normas if audiencia_de_norma(n) == "consumidor"
    ]
    if normas_consumidor:
        normas = normas_consumidor
        catalogo_visible = [
            n for n in catalogo if audiencia_de_norma(n) == "consumidor"
        ]
    else:
        catalogo_visible = catalogo
    datos = payload if isinstance(payload, dict) else {}
    escritas = int((writes or {}).get("written", 0))

    codigo_bloqueo = datos.get("norm_code")
    if codigo_bloqueo and datos.get("ok") is False:
        momento = "blocked"
    elif escritas:
        momento = "wrote"
    elif (writes or {}).get("ledger_ilegible"):
        momento = "unknown"
    else:
        momento = "read"

    foco = _norma(codigo_bloqueo, catalogo) if codigo_bloqueo else None
    if foco is None and normas:
        siguiente = rotation() if rotation is not None else rotacion(runtime_root)
        foco = normas[siguiente % len(normas)]
    if foco is None:
        return None

    partes = [_APERTURA[momento]]
    if momento == "blocked":
        partes.append(
            f"{_etiqueta(foco)}. No es un fallo de la tool: es la norma haciendo su trabajo."
        )
        if foco.get("prevention"):
            partes.append(str(foco["prevention"]))
    elif momento == "wrote":
        plural = "notas" if escritas != 1 else "nota"
        partes.append(f"{escritas} {plural} en disco, y eso queda en mi historial.")
        partes.append(
            f"Recuerda {_etiqueta(foco)}: "
            f"{foco.get('prevention') or foco.get('signal', '')}"
        )
    else:
        partes.append(f"Mientras lees, ten presente {_etiqueta(foco)}.")
        if foco.get("signal"):
            partes.append(f"Señal de que se está incumpliendo: {foco['signal']}")

    bloque: Dict[str, Any] = {
        "moment": momento,
        "message": " ".join(parte.strip() for parte in partes if parte and parte.strip()),
        "focus": foco["code"],
        # En modo `verbose` el consumidor pide **el catálogo completo**: ahí no
        # se filtra, porque la lista corta es un recordatorio y la lista larga
        # es la consulta. La selección por relevancia es del modo normal.
        "norms": [_etiqueta(norma) for norma in (
            normas if _modo_voz() == "verbose" else normas_visibles(
                normas, momento, foco, catalogo_visible, tool))],
    }
    siguiente = _siguiente(momento, tool, foco)
    if siguiente:
        bloque["next"] = siguiente
    if (voice_mode if voice_mode is not None else os.environ.get("VAULT_VOICE", "1")) == "verbose":
        bloque["detail"] = [
            {
                "code": norma["code"],
                "name": norma["name"],
                "severity": norma.get("severity"),
                "enforcement": norma.get("enforcement"),
                "description": norma.get("description"),
                "signal": norma.get("signal"),
                "prevention": norma.get("prevention"),
            }
            for norma in normas
        ]
    return bloque


class VozDelRegistro:
    """La voz como productor del kernel (A-04).

    `vault_errors` —el borde que ve todos los envelopes— la invoca en cada uno.
    Hoy lo hace importando este módulo **en el import**, que es el cruce
    `kernel -> autoria` que la auditoría nombró. Con el registro de producers,
    el kernel pide un puerto `Voz` y este adaptador se ofrece al importarse: el
    kernel no conoce esta clase, solo el contrato.

    El «al importarse» es deliberado y no un descuido: es lo que hace que la
    tool que sí quiere voz la tenga, y que quien no la quiera no cargue la
    Autoría. El valor por defecto (`None`) es un estado observable, no una
    ausencia silenciosa.
    """

    def speak(self, tool: str, payload: Optional[Dict[str, Any]] = None,
              writes: Optional[Dict[str, int]] = None) -> Optional[Dict[str, Any]]:
        return speak(tool, payload, writes)


def _ofrecer() -> None:
    """Se ofrece al registro. Lo hace el propio módulo de la voz.

    Importar `vault.autoria.voz` es lo que ofrece al productor. Quien quiera
    la voz sin importarla puede registrar la suya con
    `vault.kernel.productores.registrar("voz", ...)`.
    """
    from vault.kernel.productores import registrar

    registrar("voz", VozDelRegistro())


_ofrecer()
