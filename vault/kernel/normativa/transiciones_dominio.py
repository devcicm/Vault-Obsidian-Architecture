"""El juez de las transiciones de estado de dominio (AP-41, G-02).

Los `*_save` de dominio con estado validaban solo el vocabulario (`choices=`):
`closed → detected` en un incidente se aceptaba, y la nota perdía su
`resolved_at`. `vault_requirement_save` y `vault_pattern_save` ya juzgaban el
paso, cada uno con su código. Este es el juez común para los demás, sobre la
tabla `norms_catalog.DOMAIN_STATUS_TRANSITIONS`, nunca sobre una copia.

Devuelve el mensaje y los datos del rechazo con la misma forma que el de
`vault_requirement_save` (`illegal_status_transition`, `from_status`,
`to_status`, `allowed`), para que un agente lea igual los dos.
"""

from __future__ import annotations

from typing import Any, Dict, Optional

from .norms_catalog import (
    DOMAIN_STATUS_REOPENINGS,
    DOMAIN_STATUS_TRANSITIONS,
    DOMAIN_STATUS_VOCABS,
)

NOMBRE_DE_NORMA = "Máquina de estados declarada sin verificar"


def campo_de_dominio(tool: str) -> Optional[str]:
    """El campo de frontmatter donde la tool guarda su estado de dominio."""
    entrada = DOMAIN_STATUS_VOCABS.get(tool)
    return entrada[0] if entrada else None


def incoherencias_de_estado(fm: Dict[str, Any]) -> list:
    """ADR-0008: `status` debe ser el que el valor de dominio declara.

    `status` (ciclo de vida canónico) y `*_state` (vocabulario íntegro del
    dominio) son dos ejes a propósito: `detected` e `investigating` son ambos
    `in-progress`, y fundirlos perdería información. Lo que no puede pasar es
    que diverjan: un `incident_state: closed` con `status: in-progress` miente
    por uno de los dos lados. Devuelve un mensaje por divergencia; un valor de
    dominio que el catálogo no conoce no se juzga aquí (lo mide la auditoría).
    """
    status = str(fm.get("status") or "").strip()
    hallados = []
    for campo, mapa in DOMAIN_STATUS_VOCABS.values():
        valor = fm.get(campo)
        if not isinstance(valor, str) or valor not in mapa or not status:
            continue
        esperado = mapa[valor]
        if status != esperado:
            hallados.append(
                f"{campo}: {valor} exige status: {esperado}, la nota dice {status}"
            )
    return hallados


def es_reapertura(tool: str, previo: Optional[str], destino: str) -> bool:
    return (previo, destino) in DOMAIN_STATUS_REOPENINGS.get(tool, set())


def rechazo_de_transicion(
    tool: str,
    previo: Optional[str],
    destino: str,
    motivo: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    """El rechazo AP-41 de `previo → destino` (`{message, datos}`), o None.

    - `previo` None (nota nueva) o igual a `destino` (re-guardado): legal.
    - Un `previo` que la tabla no conoce (deuda anterior): legal; lo mide la
      auditoría, como hace `vault_write`.
    - Una reapertura legal sin `motivo`: rechazada con `requires_reason`.
    """
    tabla = DOMAIN_STATUS_TRANSITIONS.get(tool)
    if not tabla or previo is None or previo == destino or previo not in tabla:
        return None
    permitidos = sorted(tabla[previo])
    if destino in tabla[previo]:
        if es_reapertura(tool, previo, destino) and not (motivo or "").strip():
            return _envelope(
                tool, previo, destino, permitidos,
                f"AP-41: {previo!r} -> {destino!r} reabre lo cerrado y exige motivo. "
                f"Repite la llamada con --reopen_reason \"…\"; nada se escribió.",
                requires_reason=True,
            )
        return None
    return _envelope(
        tool, previo, destino, permitidos,
        f"AP-41: transición {previo!r} -> {destino!r} no está permitida. Desde "
        f"{previo!r} solo se puede pasar a {permitidos or ['(ninguno: estado terminal)']}. "
        f"Recorre los estados intermedios; nada se escribió.",
    )


def _envelope(tool, previo, destino, permitidos, mensaje, requires_reason=False):
    """`message` y los `datos` que la tool funde sobre su `emit_error`.

    El sobre lo construye la tool con `emit_error(tool,
    "illegal_status_transition", message)`: el núcleo no conoce el trace log.
    """
    return {
        "message": mensaje,
        "datos": {
            "error": "illegal_status_transition",
            "norm_code": "AP-41",
            "norm_name": NOMBRE_DE_NORMA,
            "from_status": previo,
            "to_status": destino,
            "allowed": permitidos,
            "requires_reason": requires_reason,
        },
    }
