"""¿Refleja el índice lo que hay en disco? (AP-47)

Se conserva palabra por palabra el criterio de v39: lo que había antes era
`len(notes) > 0`, y un índice con UNA entrada sobre un vault de 300 notas
devolvía `index_ok` — una puerta que no medía lo que decía medir, y justo en la
tool cuya única razón de existir es reconciliar.

Las dos direcciones se reportan por separado porque significan cosas distintas:
`missing_in_index` son notas invisibles para `vault_search` —el agente no sabe
que existen— y `stale_in_index` son entradas que apuntan a ficheros que ya no
están: el agente las encuentra y luego no puede abrirlas.

El grafo se compara aparte y **no** decide el veredicto: se regenera solo con
`--graph`, y contarlo como fallo convertiría el check en ruido en todo vault que
no lo pide.
"""

from __future__ import annotations

import json
import hashlib
from typing import Any, Dict, Optional, Tuple

from ..kernel.entorno import leer as leer_entorno
from .enumeracion import notas_en_disco
from .repositorio import RepositorioIndices

#: Cuántas rutas se listan en el informe. El resto se cuenta pero no se enumera:
#: un envelope con 300 rutas no lo lee nadie, y el conteo es lo accionable.
MUESTRA = 20

#: Huella SHA-256 por fichero, con la identidad de `stat` con la que se midió
#: (ESC-2/9, auditoría del 2026-12-03). `vault_search` comprueba la coherencia
#: en cada consulta y `vault_context_pack` hace hasta tres: cada una hasheaba
#: el vault entero. Con la misma `(ino, size, mtime_ns, ctime_ns)` el fichero
#: no se ha reescrito y la huella se reutiliza; cualquier cambio de `stat` la
#: invalida. Es la identidad que ya usaba la comprobación de lectura
#: concurrente (en Windows `ctime` es la creación: decide `mtime_ns`, y la
#: escritura atómica cambia además el inodo). Vive en el proceso.
_HUELLAS: Dict[str, Tuple[Tuple[int, int, int, int], str]] = {}
#: Tope de la caché: un vault mayor la vacía y vuelve a llenarla.
_MAX_HUELLAS = 50_000


def identidad_stat(st) -> Tuple[int, int, int, int]:
    """La identidad de un fichero con la que se midió su huella (ESC-2/9)."""
    return (st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns)


_identidad = identidad_stat

#: ESC-9 D2 (ADR-0023): margen de reloj para fiarse de la identidad guardada.
#: Es el «racy git»: una nota reescrita en el mismo tic de `mtime` en que se
#: indexó, con el mismo tamaño, conservaría su `stat`. Solo se confía en la
#: identidad de notas cuyo `mtime` es anterior al del índice en más que este
#: margen (FAT redondea a 2 s); las demás se rehashean como antes.
MARGEN_RACY_NS = 2_000_000_000


def _sin_cambios_por_stat(ruta, entrada: Dict[str, Any], indice_mtime_ns: int) -> bool:
    """¿Conserva la nota la identidad `stat` con la que se indexó?

    Si es así, sus bytes se dan por los indexados sin leerlos. Es la garantía
    que acepta ADR-0023 D2: `index_ok` dice «el `stat` es el indexado»;
    `VAULT_COHERENCIA_ESTRICTA=1` vuelve a «los bytes son los indexados».
    """
    guardada = entrada.get("content_stat")
    if not (isinstance(guardada, list) and len(guardada) == 4
            and all(isinstance(x, int) and not isinstance(x, bool) for x in guardada)):
        return False
    st = ruta.stat()
    if st.st_mtime_ns + MARGEN_RACY_NS > indice_mtime_ns:
        return False
    return identidad_stat(st) == tuple(guardada)


def _huella(ruta) -> Optional[str]:
    """SHA-256 del fichero, o `None` si cambió mientras se leía."""
    clave = str(ruta)
    antes = _identidad(ruta.stat())
    guardada = _HUELLAS.get(clave)
    if guardada and guardada[0] == antes:
        return guardada[1]
    contenido = ruta.read_bytes()
    if _identidad(ruta.stat()) != antes:
        return None
    huella = hashlib.sha256(contenido).hexdigest()
    if len(_HUELLAS) >= _MAX_HUELLAS:
        _HUELLAS.clear()
    _HUELLAS[clave] = (antes, huella)
    return huella


def coherencia_indice(repo: RepositorioIndices) -> Dict[str, Any]:
    raiz = repo.raiz
    secciones = repo.ctx.secciones.ordenadas()
    en_disco = {
        repo.relativa(p) for p in notas_en_disco(raiz, secciones)
    }

    def _degradado(estado: str, **extra: Any) -> Dict[str, Any]:
        return {
            "ok": False,
            "status": estado,
            "on_disk": len(en_disco),
            "indexed": 0,
            "missing_in_index": sorted(en_disco)[:MUESTRA],
            "stale_in_index": [],
            "graph_nodes": None,
            **extra,
        }

    fichero = repo.indice_busqueda
    if not fichero.exists():
        return _degradado("index_missing")

    try:
        datos = json.loads(fichero.read_text(encoding="utf-8"))
        if (not isinstance(datos, dict) or not isinstance(datos.get("notes"), list)
                or any(not isinstance(n, dict) for n in datos["notes"])):
            raise json.JSONDecodeError("no es un objeto", "", 0)
    except (json.JSONDecodeError, OSError) as exc:
        return _degradado("index_corrupt", error=f"{type(exc).__name__}: {exc}")

    indexadas = {
        str(n.get("path", "")).replace("\\", "/")
        for n in datos.get("notes", [])
        if n.get("path")
    }
    faltan = sorted(en_disco - indexadas)
    sobran = sorted(indexadas - en_disco)

    # Detect common concurrent writes or replacement around each read. This
    # is not a transactional snapshot of the entire vault.
    entradas = {str(n.get("path", "")).replace("\\", "/"): n
                for n in datos["notes"] if n.get("path")}
    sin_huella = any(not isinstance(n.get("content_hash"), str)
                     or len(n["content_hash"]) != 64
                     for n in entradas.values())
    if not entradas and datos.get("contentHashVersion") != 1:
        sin_huella = True
    modificadas = []
    incompleto = False
    estricta = leer_entorno("VAULT_COHERENCIA_ESTRICTA")
    try:
        indice_mtime_ns = fichero.stat().st_mtime_ns
    except OSError:  # silencio: default (sin mtime del índice se rehashea todo)
        estricta = True
        indice_mtime_ns = 0
    for relativa in sorted(en_disco & indexadas):
        ruta = raiz / relativa
        try:
            huella_indice = entradas[relativa].get("content_hash")
            if (not estricta and isinstance(huella_indice, str) and len(huella_indice) == 64
                    and _sin_cambios_por_stat(ruta, entradas[relativa], indice_mtime_ns)):
                continue
            actual = _huella(ruta)
            if actual is None:
                incompleto = True
                continue
            huella = entradas[relativa].get("content_hash")
            if isinstance(huella, str) and len(huella) == 64:
                if actual != huella:
                    modificadas.append(relativa)
        except (OSError, UnicodeError):
            incompleto = True

    nodos = None
    if repo.grafo.exists():
        crudo = repo.leer_json(repo.grafo)
        nodos = len(crudo.get("nodes", [])) if crudo else None

    if incompleto:
        estado = "index_incomplete"
    elif faltan or sobran or modificadas:
        estado = "index_stale"
    elif sin_huella:
        estado = "index_unverified"
    elif not en_disco and not indexadas:
        estado = "index_ok"  # vault vacío: un índice vacío lo refleja
    elif faltan or sobran:
        estado = "index_stale"
    else:
        estado = "index_ok"

    return {
        "ok": estado == "index_ok",
        "status": estado,
        "on_disk": len(en_disco),
        "indexed": len(indexadas),
        "missing_in_index": faltan[:MUESTRA],
        "missing_count": len(faltan),
        "stale_in_index": sobran[:MUESTRA],
        "stale_count": len(sobran),
        "modified_in_index": modificadas[:MUESTRA],
        "modified_count": len(modificadas),
        "graph_nodes": nodos,
        "graph_drift": (None if nodos is None else len(en_disco) - nodos),
    }
