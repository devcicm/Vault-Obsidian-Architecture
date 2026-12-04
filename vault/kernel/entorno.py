"""Las variables de entorno del estándar, declaradas una sola vez.

Hasta v40.x, catorce variables se leían en once módulos, cada una con su
`os.environ.get()` y su default escrito a mano en el punto de lectura. Seis
aparecían documentadas y ninguna tenía guard, así que la única forma de saber
qué configura el estándar era leer los once ficheros. Dos ya divergían:
`VAULT_VOICE` se compara contra `"verbose"` en un sitio y contra `"0"` con
default `"1"` en otro, y el `.mjs` declara por su cuenta dos que Python no
conoce.

**La cifra viva no está escrita aquí** (AP-47): `VARIABLES` es la lista y su
longitud es el número. Este texto cuenta la historia, no el estado; el estado
se lee en el registro y se publica en `docs/ENTORNO.md`, que es su proyección
(la puerta `entorno_doc` lo vigila).

Es AP-05 sobre configuración: el mismo dato —qué variable existe, de qué tipo
es, qué vale si no está— decidido en cada punto de uso. La corrección es la de
siempre en este repo: registro canónico primero, lectores derivados después,
guard que falle si aparece una lectura sin entrada.

Este módulo es kernel: declara, no decide. No importa dominio y no toca el
vault. `leer()` resuelve **al llamarse**, nunca al importarse (AP-49): una
variable fijada en tiempo de import es exactamente el vínculo congelado que ya
costó dos rondas de limpieza.

Vive en `scripts/` y no en el paquete `vault/` pese a ser kernel: un módulo de
`scripts/` tiene que seguir funcionando **copiado suelto**, que es cómo se
sincronizan los repos consumidores y lo que comprueba `test_vault_containment`
copiando solo `vault_io.py` a un repo vacío. Colgarlo de `vault.kernel` lo
rompía con un `ModuleNotFoundError`.
"""

from __future__ import annotations

import os
import sys
from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional


@dataclass(frozen=True)
class Variable:
    """Una variable de configuración y todo lo que hay que saber de ella.

    `contexto` es quién la lee, con los nombres de `vault_arch.CONTEXTS`: una
    variable sin contexto dueño es la misma decisión sin dueño que AP-05
    persigue en los datos.
    """

    nombre: str
    tipo: str
    default: Any
    contexto: str
    proposito: str
    #: Cómo se convierte el texto crudo del entorno al valor útil. El default
    #: ya viene convertido, así que solo se aplica cuando la variable existe.
    convertir: Callable[[str], Any] = str


#: **La convención de nombres del registro.** Toda variable se llama
#: `VAULT_*`; una que no lo haga tiene que estar aquí, con su motivo
#: (medido el 2026-11-09: `VOAS_MERMAID_ORACLE` vive en el registro y rompe
#: el invariante más barato que un registro puede ofrecer —«prefijo implica
#: pertenencia»— sin que nadie lo declarara).
#:
#: Renombrar una variable publicada rompe a quien la usa, así que la
#: excepción se **declara** en vez de esconderse: aquí está el motivo, y un
#: test falla si aparece otra sin declarar.
NOMBRES_FUERA_DEL_PREFIJO: Dict[str, str] = {
    "VOAS_MERMAID_ORACLE": (
        "El paquete del oráculo Mermaid (`mermaid` + `jsdom`) vive fuera del "
        "repo del toolkit y lo usa el núcleo para validar los diagramas. No "
        "es configuración del estándar sino una ruta de una dependencia; el "
        "prefijo `VAULT_` queda reservado a la configuración."
    ),
    "TIKTOKEN_CACHE_DIR": (
        "Configuración del paquete tiktoken, no del estándar. El núcleo solo "
        "la lee para saber si `cl100k_base` ya está en caché y así no "
        "descargar nunca el vocabulario (P-2, revisión 2026-11-30)."
    ),
    "DATA_GYM_CACHE_DIR": (
        "Ruta de caché alternativa que tiktoken consulta tras "
        "`TIKTOKEN_CACHE_DIR`; se lee con el mismo fin de no descargar "
        "nada y con el mismo orden que el paquete (P-2)."
    ),
}


def _entero(valor: str) -> int:
    return int(valor)


def _bandera(valor: str) -> bool:
    """`"1"` enciende; cualquier otra cosa apaga.

    Ese fue siempre el criterio en `vault_io`, pero `VAULT_STRICT_ROOT` y
    `VAULT_SKIP_SECRET_SCAN` usaban la verdad de Python —cualquier cadena no
    vacía—, de modo que `VAULT_STRICT_ROOT=0` activaba el modo estricto. Se
    conserva ese comportamiento donde ya estaba (`presencia`) y no se
    generaliza: cambiarlo aquí alteraría en silencio dos guards.
    """
    return valor == "1"


def _presencia(valor: str) -> bool:
    """Basta con estar definida, con el valor que sea. Heredado, no imitado."""
    return bool(valor)


#: El registro. Una entrada por variable; el orden es el de lectura habitual.
VARIABLES: Dict[str, Variable] = {
    v.nombre: v
    for v in [
        Variable(
            "VAULT_ROOT", "ruta", None, "kernel",
            "Fuerza la raíz del vault en vez de autodetectarla. Es la costura "
            "declarada para apuntar las tools a un destino concreto.",
        ),
        Variable(
            "VAULT_MASTER", "ruta", None, "kernel",
            "La casa de los vaults: donde se crean por defecto (vault_init "
            "--name) y donde se listan (vault_init --list). Por defecto "
            "~/.vault-master (Windows: %USERPROFILE%\\.vault-master). "
            "Cambiarla mueve la casa entera; el valor de la variable no se "
            "escribe a mano en la documentacion, se lee de aqui.",
        ),
        Variable(
            "VAULT_STRICT_ROOT", "bandera", False, "kernel",
            "Hace fallar una detección insegura en vez de caer a la raíz del "
            "repo. Basta con estar definida (comportamiento heredado).",
            _presencia,
        ),
        Variable(
            "VAULT_PERMISSIVE_ROOT", "bandera", False, "kernel",
            "Permite ESCRIBIR sobre una raíz detectada con baja confianza "
            "(`repo_root_fallback`). Sin ella, leer con esa raíz sigue "
            "permitido y escribir se rechaza: instalado fuera del repo, ese "
            "fallback devuelve el propio directorio del programa, así que la "
            "escritura caía dentro del toolkit en vez de en un vault. Cuando "
            "esa raíz es el paquete del programa tampoco se lee: las tools se "
            "niegan con VAULT_NOT_FOUND salvo con esta bandera.",
            _bandera,
        ),
        Variable(
            "VAULT_CLIENT_CWD", "ruta", None, "kernel",
            "El directorio del cliente MCP, que el servidor no comparte con "
            "el proceso Python. Sin ella la autodetección mira el CWD del "
            "servidor, que no es el del usuario.",
        ),
        Variable(
            "VAULT_FSYNC", "bandera", False, "kernel",
            "Fuerza `fsync()` tras cada escritura atómica. Cuesta latencia; "
            "se activa cuando la durabilidad importa más que la velocidad.",
            _bandera,
        ),
        Variable(
            "VAULT_SKIP_SECRET_SCAN", "bandera", False, "kernel",
            "Desactiva el escaneo de secretos del write path. Existe para "
            "los tests del propio escáner; en uso normal no se toca.",
            _presencia,
        ),
        Variable(
            "VAULT_AGENT", "texto", "", "autoria",
            "Quién firma la nota cuando no se pasa `--agent` (AP-16). Es el "
            "campo `agent:` del frontmatter, no un identificador de sesión.",
        ),
        Variable(
            "VAULT_COMMIT_NAME", "texto", "", "autoria",
            "Autor de los commits que el vault hace por cada operación. Sin "
            "ella manda la identidad que git ya tiene para ese repo "
            "(`user.name`), y sin ninguna, la neutral `vault`. Va con "
            "`VAULT_COMMIT_EMAIL`: una sin la otra no se usa.",
        ),
        Variable(
            "VAULT_COMMIT_EMAIL", "texto", "", "autoria",
            "Correo del autor de los commits del vault; acompaña a "
            "`VAULT_COMMIT_NAME`.",
        ),
        Variable(
            "VAULT_VOICE", "texto", "1", "autoria",
            "Verbosidad de la voz del vault: `0` la calla, `verbose` la "
            "amplía, cualquier otro valor deja el mensaje normal.",
        ),
        Variable(
            "VAULT_TOOL_TIMEOUT", "entero", 60, "kernel",
            "Segundos antes de que una tool se declare colgada. Lo leen "
            "`vault_errors` y el servidor MCP, que hasta ahora lo declaraban "
            "por separado con el mismo número.",
            _entero,
        ),
        # ESC-12 (auditoría del 2026-12-03): el tamaño de vault que el
        # estándar declara servir. Los tests de escala lo leen de aquí.
        Variable(
            "VAULT_ESCALA_NOTAS", "entero", 5000, "kernel",
            "Tamaño de vault, en notas, para el que se garantiza que un "
            "`vault_write` cabe en `VAULT_TOOL_TIMEOUT`. Lo comprueba "
            "`test_escala_escritura.py` extrapolando en lineal lo medido en "
            "serie con vaults pequeños, junto con el techo de la cascada "
            "(lecturas de frontmatter y reescrituras de índices por nota). "
            "Subirlo es una promesa nueva: pide medirla.",
            _entero,
        ),
        Variable(
            "VAULT_CONCURRENCY", "entero", 4, "meta_toolkit",
            "Cuántas tools audita a la vez el banco de `vault_toolkit_audit` y "
            "el de `vault_noop_audit` (C-2 tanda 2a). Cada corrida usa su "
            "propia copia del sandbox, así que el paralelismo no comparte "
            "estado; las tools de gobernanza, que escriben en el repo, siguen "
            "en serie. Con `1` el banco vuelve a ser el de antes.",
            _entero,
        ),
        # v41.24 — presupuesto de latencia de las primitivas calientes del
        # kernel (opción A). El nominal es el objetivo de regresión; el
        # máximo, el techo duro. Las tools gruesas quedan excluidas con
        # motivo: su techo es VAULT_TOOL_TIMEOUT.
        Variable(
            "VAULT_LATENCY_NOMINAL_MS", "entero", 2, "kernel",
            "Latencia NOMINAL, en milisegundos, de una llamada a una "
            "primitiva caliente del kernel (parse de frontmatter, filtro de "
            "regex, resolución de wikilinks, estimación de tokens). Es el "
            "objetivo de regresión que mide `test_latencia_primitivas.py` "
            "en serie, no el techo: lo que se aleje de aquí sin que nadie "
            "lo declare es deuda de latencia silenciosa. Excluidas con "
            "motivo declarado las tools gruesas —auditoría, gates, "
            "consultas sobre el vault entero—: su presupuesto es "
            "`VAULT_TOOL_TIMEOUT`.",
            _entero,
        ),
        Variable(
            "VAULT_LATENCY_MAX_MS", "entero", 5, "kernel",
            "Techo duro de la misma medida, en milisegundos: una primitiva "
            "que tarde más que esto aun con la mejor de N llamadas es un "
            "fallo de latencia, no ruido — una primitiva genuinamente "
            "lenta no pasa igual porque su mínimo tampoco pasa (COST-a).",
            _entero,
        ),
        Variable(
            "VAULT_COUNT_TOKENS", "bandera", False, "kernel",
            "Añade el conteo de tokens al envelope de error. Apagado por "
            "defecto: contar cuesta más que el propio error.",
            _bandera,
        ),
        Variable(
            "VAULT_TOKENIZER", "texto", "", "kernel",
            "Tokenizador del conteo de `VAULT_COUNT_TOKENS`. Vacía (defecto): la "
            "heurística local, reproducible y sin red. `tiktoken` lo usa solo si "
            "`cl100k_base` ya está en su caché: nunca se descarga (P-2).",
        ),
        Variable(
            "TIKTOKEN_CACHE_DIR", "ruta", None, "kernel",
            "Caché de vocabularios de tiktoken (la del propio paquete). Solo se "
            "lee para saber si `cl100k_base` ya está local; vacía desactiva la "
            "caché y el conteo vuelve a la heurística (P-2).",
        ),
        Variable(
            "DATA_GYM_CACHE_DIR", "ruta", None, "kernel",
            "Caché alternativa de tiktoken cuando no hay `TIKTOKEN_CACHE_DIR`; "
            "se lee con el mismo fin, sin descargar nada (P-2).",
        ),
        Variable(
            "VAULT_DEBUG", "bandera", False, "kernel",
            "Adjunta el traceback a los envelopes de error. Apagada por "
            "defecto: el traceback lleva rutas absolutas del intérprete y del "
            "usuario, y por MCP llega al agente y a sus logs.",
            _bandera,
        ),
        Variable(
            "VAULT_SMOKE_TIMEOUT", "entero", 150, "meta_toolkit",
            "Segundos por tool en la pasada de humo. Más alto que "
            "`VAULT_TOOL_TIMEOUT` porque el smoke arranca un intérprete nuevo. "
            "Medido el 2026-11-16: el ejemplo de `vault_fix_all` tardó 91,4 s "
            "(51 s son el `pytest --collect-only` de `vault_doc_counts`, que crece "
            "con la suite); con 90 s la puerta dependía de la máquina.",
            _entero,
        ),
        Variable(
            "VAULT_DQ_CACHE_MINUTES", "entero", 30, "gobernanza",
            "Cuánto vale el índice de calidad cacheado antes de recalcularlo.",
            _entero,
        ),
        Variable(
            "VAULT_RESTORE_MAX_BYTES", "entero", 256 * 1024 * 1024, "meta_toolkit",
            "Tope en bytes de un backup descomprimido que el servidor MCP acepta "
            "restaurar (256 MiB). Solo la lee el `.mjs`; vivía allí con su propio "
            "default y ni `--env` ni `docs/ENTORNO.md` la publicaban (2026-11-17).",
            _entero,
        ),
        Variable(
            "VAULT_OBSIDIAN_API_URL", "texto", "http://localhost:27124", "meta_toolkit",
            "URL base de la API REST de Obsidian (plugin Local REST API) con la "
            "que el servidor MCP valida contra el índice de Obsidian. Solo la "
            "lee el `.mjs`; estaba fija en el código, así que otro puerto, otro "
            "host o HTTPS no se podían usar (QA-PORT-12, 2026-11-17).",
        ),
        Variable(
            "VAULT_SCAN_ROOTS", "texto", "", "meta_toolkit",
            "Rutas separadas por `;` donde el servidor MCP busca vaults. Vacía "
            "significa dos rutas relativas al repo, no «ninguna». Solo la lee "
            "el `.mjs`; se declara aquí para que `--env` la publique y el "
            "servidor deje de inventarse su propia tabla.",
        ),
        # Se declaró como fichero de log con default `None` mirando el nombre y
        # no al consumidor: el `.mjs` la usa como **nivel** con default
        # `"info"`. Es AP-44 en pequeño, dentro del registro que existe para
        # que las dos mitades no divergieran — y salió al contrastarlo contra
        # el único código que la lee.
        Variable(
            "VAULT_MCP_LOG", "texto", "info", "meta_toolkit",
            "Nivel de log del servidor MCP (`info` por defecto). Solo la lee "
            "el `.mjs`.",
        ),
        Variable(
            "VAULT_MCP_MAX_READS", "entero", 4, "meta_toolkit",
            "Máximo de llamadas MCP de solo lectura (`access_mode: read`) "
            "ejecutadas en paralelo por el coordinador CQRS del servidor MCP. "
            "Solo la lee el `.mjs`.",
            _entero,
        ),
        # SP-04. Vacía no significa «sin autenticación»: el `.mjs` genera un
        # token al arrancar y lo imprime por stderr. El default es cerrado.
        Variable(
            "VAULT_MCP_TOKEN", "texto", "", "meta_toolkit",
            "Token que exige el transporte HTTP/SSE del servidor MCP "
            "(`Authorization: Bearer`). Si falta, se genera uno por arranque. "
            "Solo la lee el `.mjs`; stdio no la usa.",
        ),
        # A-13. Con un solo token, quien lo tenía llamaba a `vault_delete`; aquí
        # cada token dice qué perfil abre. `VAULT_MCP_TOKEN` sigue valiendo, como
        # `operador`.
        Variable(
            "VAULT_MCP_TOKENS", "texto", "", "meta_toolkit",
            "Tokens del transporte HTTP/SSE con su perfil, `lector:<t>,operador:<t>` "
            "(perfiles de `tools-catalog.json` → `perfiles_de_token`). `lector` solo ve "
            "y llama a las tools sin side effects. Se suma a `VAULT_MCP_TOKEN`, que es "
            "`operador`. Solo la lee el `.mjs`.",
        ),
        # SP-04: la credencial del servicio local de tokens. Se leía por
        # indireccion (`ENV_TOKEN = "VAULT_TOKEN_SERVICE_TOKEN"` y
        # `os.environ.get(ENV_TOKEN)`), asi que el guard de lecturas sin
        # declarar —que solo ve literales— no la veia: era una lectura de
        # entorno sin entrada en el registro. Medido el 2026-11-09 en una
        # re-auditoria del vault (nota `environment-surface-re-measured`).
        Variable(
            "VAULT_TOKEN_SERVICE_TOKEN", "texto", "", "meta_toolkit",
            "Credencial que exige el servicio local de tokens (SP-04). "
            "Si falta, el servicio genera una al arrancar y la escribe en "
            "`00_System/token-usage/`. Su valor nunca se publica.",
        ),
        # Paper de la re-auditoria del vault (4.7, integrado desde el arbol
        # local del MiniServer el 2026-11-09): el indice del servidor MCP se
        # carga al arrancar y NO se recarga al escribir, asi que una nota
        # creada despues era invisible para vault_search. Con `=1`, el hijo
        # puntua sobre el markdown visible de cada consulta en vez del indice
        # y declara `source`/`incomplete`/`skipped` en el envelope. Solo la
        # fija el `.mjs`, y solo para `vault_search`: la CLI conserva su
        # busqueda por indice.
        Variable(
            "VAULT_MCP_LIVE_SEARCH", "bandera", False, "consulta",
            "Busqueda de `vault_search` sobre el markdown visible en cada "
            "consulta, no sobre el indice del servidor MCP (que se carga al "
            "arrancar y no se recarga al escribir). El inventario es el disco; "
            "una nota cuyos bytes coinciden con la huella de su fila en "
            "`search-index.json` reutiliza esa fila en vez de reparsearse "
            "(`reused_index_rows`). La fija el `.mjs` al invocar la tool; la "
            "CLI no la usa.",
            convertir=_bandera,
        ),
        # ESC-9 D2 (ADR-0023): la coherencia confía en la identidad `stat`
        # guardada en el índice; la bandera devuelve el rehash de todo.
        Variable(
            "VAULT_COHERENCIA_ESTRICTA", "bandera", False, "indices",
            "Con `1`, `coherencia_indice` rehashea con SHA-256 cada nota en "
            "cada consulta, como antes de ESC-9. Sin ella, una nota cuya "
            "identidad `stat` (`ino`, `size`, `mtime_ns`, `ctime_ns`) es la "
            "guardada en su fila de `search-index.json` (`content_stat`) se da "
            "por no modificada sin leerla. Para auditorías y la puerta `merge`.",
            convertir=_bandera,
        ),
        # v41.2. Vacía es el catálogo entero, que es lo que recibía todo
        # cliente hasta ahora; un nombre que no está en `perfiles` no arranca,
        # porque caer al catálogo entero sería exponer lo que se pidió no exponer.
        Variable(
            "VAULT_MCP_PERFIL", "texto", "", "meta_toolkit",
            "Perfil de tools que el servidor MCP expone y acepta (`agente`: las "
            "del protocolo de sesión, de `tools-catalog.json` → `perfiles`). "
            "Vacía, todas las expuestas por MCP. Solo la lee el `.mjs`.",
        ),
        Variable(
            "VAULT_MCP_ROL", "texto", "", "meta_toolkit",
            "Rol de privilegios para clientes MCP locales sobre transporte `stdio` "
            "(`lector`, `ejecutor` u `operador`, validado fail-closed contra "
            "`tools-catalog.json` → `perfiles_de_token`). Vacía conserva la "
            "compatibilidad sin recorte en `stdio`. Solo la lee el `.mjs`.",
        ),
        Variable(
            "VAULT_MCP_SINGLE_SESSION", "bandera", False, "meta_toolkit",
            "Con `1`, el servidor MCP HTTP/SSE rechaza con 409 cualquier segunda "
            "sesión simultánea abierta con la misma credencial sobre el mismo vault "
            "(sesión individual estricta por instancia). Solo la lee el `.mjs`.",
        ),
        Variable(
            "VAULT_MCP_PRECALENTADO", "bandera", True, "meta_toolkit",
            "ESC-8: el servidor MCP tiene listo un intérprete Python con los imports "
            "comunes ya cargados (`mcp/python/precalentado.py`) y le pasa la siguiente "
            "llamada de tool; si algo de lo precargado cambió, la llamada corre en frío. "
            "Con `0` cada llamada lanza su Python en frío, como antes. Solo la lee el `.mjs`.",
        ),
        Variable(
            "VAULT_CALLER_ID", "texto", "", "meta_toolkit",
            "Identidad explícita del baúl llamador al evaluar `00_System/access-policy.json` "
            "en sesiones cruzadas (`GET /sse?vault=`). Vacía, deriva del nombre de la "
            "raíz por defecto. Solo la lee el `.mjs`.",
        ),
        Variable(
            "VAULT_MCP_PYTHON", "ruta", None, "meta_toolkit",
            "Intérprete con el que el servidor MCP lanza las tools. Vacía, "
            "sondea `python3`, `python` y `py` (en ese orden; `py` al final "
            "porque en Windows del runner resuelve el Python registrado en la "
            "máquina, no el del toolkit) y exige a cada candidato que pueda "
            "`import yaml` (la dependencia declarada). Instalado en un venv, "
            "solo el de ese venv ve el toolkit, y `vault mcp-path` la fija a "
            "él: esa elección explícita no se segunda adivina. Solo la lee "
            "el `.mjs`.",
        ),
        # AP-63, P5. Las dos van juntas: sin el candado, el proyecto de la
        # sesión no restringe nada; con el candado y sin proyecto, se cierra.
        Variable(
            "VAULT_PROJECT", "texto", "", "kernel",
            "Proyecto al que está atada la sesión (slug o alias registrado). "
            "Solo restringe con `VAULT_PROJECT_LOCK=1`. `vault mcp-path "
            "--project` la fija ya resuelta.",
        ),
        Variable(
            "VAULT_PROJECT_LOCK", "bandera", False, "kernel",
            "Con `1`, todo `--project` que no resuelva al de `VAULT_PROJECT` "
            "se rechaza con `PROJECT_LOCKED` antes de que la tool haga nada. "
            "Encendida sin `VAULT_PROJECT`, rechaza todos: el candado no se "
            "abre por falta de configuración.",
            _bandera,
        ),
        Variable(
            "VAULT_MODEL_PROFILE", "texto", "", "consulta",
            "Perfil de modelo LLM activo. Lo propaga el servidor MCP al detectar "
            "el cliente (clientInfo.name). Lo lee vault_model_profile y vault_context_pack "
            "para adaptar el budget al modelo.",
        ),
        # v41.12: oráculo Mermaid. El único valor que influencia resultados es
        # la RUTA (el pack con node_modules); no hay banderas on/off: resolver
        # la ruta es el "off", y la degradación sin oráculo es declarada en el
        # envelope (`oraculo.motivo`), no callada.
        Variable(
            "VOAS_MERMAID_ORACLE", "ruta", None, "kernel",
            "Directorio con `node_modules` que trae `mermaid` + `jsdom` para el "
            "oráculo del compilador real (`vault_mermaid_check`: "
            "`mcp/nodejs/mmd_validate.mjs`). Útil con wheels instaladas, donde "
            "el pack vive fuera del checkout. Si falta, el checker degrada al "
            "parser heurístico y lo declara.",
        ),
    ]
}


def leer(nombre: str) -> Any:
    """El valor efectivo de una variable, resuelto ahora (AP-49).

    Falla si el nombre no está en el registro: una variable que nadie declaró
    es justo lo que este módulo existe para impedir, y devolver `None` la
    dejaría pasar en silencio (AP-37).
    """
    if nombre not in VARIABLES:
        raise KeyError(
            f"`{nombre}` no está en VARIABLES. Toda variable de entorno que "
            "el estándar lea se declara aquí primero: nombre, tipo, default, "
            "contexto que la lee y para qué sirve."
        )
    var = VARIABLES[nombre]
    crudo = os.environ.get(nombre)
    if crudo is None:
        return var.default
    try:
        return var.convertir(crudo)
    except (TypeError, ValueError):
        # Un `VAULT_TOOL_TIMEOUT=mucho` tumbaba el proceso con un ValueError sin
        # decir de dónde venía. El default es la respuesta correcta aquí: la
        # configuración mal escrita no debe impedir que la tool arranque.
        return var.default


#: Quién firma cuando ni `--agent` ni `VAULT_AGENT` lo dicen. Es el default
#: que trece tools escribían a mano; se conserva su valor (no-derogación).
AGENTE_HISTORICO = "claude"


def agente_por_defecto() -> str:
    """El default de todo `--agent`: `VAULT_AGENT`, y si falta, el histórico (AP-16).

    Hasta 2026-10-10 cada argparse decía `default="claude"` y no leía la
    variable que el registro declara para eso: con `VAULT_AGENT` exportada, la
    nota la firmaba el agente y el change-log de su borrado, `claude`.
    """
    return leer("VAULT_AGENT") or AGENTE_HISTORICO


def tabla() -> list[dict]:
    """El registro como datos, para `--env` y para el `.mjs`."""
    return [
        {
            "name": v.nombre,
            "type": v.tipo,
            "default": v.default,
            "context": v.contexto,
            "purpose": v.proposito,
        }
        for v in VARIABLES.values()
    ]


def _celda(valor: str) -> str:
    """Una celda de tabla Markdown: sin saltos y con la barra escapada."""
    return valor.replace("\n", " ").replace("|", "\\|")


def documento() -> str:
    """El registro como referencia para quien instala (A-22), derivado y no a mano.

    Hasta 2026-10-30 diez de las variables no aparecían en ningún sitio fuera
    de este fichero: el registro existía, pero quien instala no lo lee. Esto lo
    publica entero en `docs/ENTORNO.md`, con el **default** y no el valor
    actual: el actual depende de la shell de quien regenera, y un documento que
    cambia según quién lo escribe no se puede comparar (AP-49).
    """
    lineas = [
        "# Variables de entorno",
        "",
        "> **Derivado** de `vault.kernel.entorno.VARIABLES`. Se regenera con",
        "> `python scripts/vault_entorno.py --doc` y `--check-doc` falla si",
        "> diverge; lo escrito a mano aquí se pierde. El valor que tiene cada",
        "> una en tu shell lo da `python scripts/vault_entorno.py --filtro <nombre>`:",
        "> se resuelve al llamarse, no al documentarse (AP-49).",
        "",
        f"Variables: {len(VARIABLES)}.",
        "",
        "| Variable | Tipo | Default | Quién la lee | Qué gobierna |",
        "|---|---|---|---|---|",
    ]
    for nombre, v in sorted(VARIABLES.items()):
        default = "—" if v.default is None else f"`{v.default!r}`"
        lineas.append(
            f"| `{nombre}` | {v.tipo} | {default} | {v.contexto} | "
            f"{_celda(v.proposito)} |")
    return "\n".join(lineas) + "\n"


def _ruta_doc():
    """`docs/ENTORNO.md` del checkout, pedido al dueño del layout."""
    from vault.kernel import rutas

    return rutas.ruta_repo(rutas.DOCS) / "ENTORNO.md"


def escribir_doc() -> Dict[str, Any]:
    """Escribe `docs/ENTORNO.md` si diverge; `changed` dice si hubo trabajo (AP-37)."""
    from vault.kernel.escritura import escritura_atomica

    ruta = _ruta_doc()
    texto = documento()
    previo = ruta.read_text(encoding="utf-8") if ruta.exists() else None
    cambiado = previo != texto
    if cambiado:
        escritura_atomica(ruta, texto)
    return {"ok": True, "tool": "vault_entorno", "action": "doc",
            "changed": cambiado, "path": ruta.name}


def check_doc() -> Dict[str, Any]:
    """Compara `docs/ENTORNO.md` con lo que el registro produce hoy."""
    ruta = _ruta_doc()
    previo = ruta.read_text(encoding="utf-8") if ruta.exists() else None
    return {"ok": previo == documento(), "tool": "vault_entorno",
            "action": "check-doc", "path": ruta.name}


def main(argv: Optional[List[str]] = None) -> int:
    """Publica el registro: nombre, tipo, default, valor actual y qué gobierna.

    Vive en el dueño porque el dueño es el parser que corre (ADR-0002: el
    alias `scripts/vault_entorno.py` lo delega) y porque la puerta de
    documentación lee los flags del dueño, no del alias.

    `--filtro` acota por nombre o propósito; `--json` lo hace consumible. El
    valor actual se resuelve AL LLAMARSE (AP-49): lo que ves es lo que vería
    una tool lanzada desde esta misma shell.
    """
    import argparse
    import json

    parser = argparse.ArgumentParser(
        description=("Variables de entorno del estándar: nombre, tipo, default, "
                     "valor actual, quién las lee y qué gobierna cada una. "
                     "Sin --filtro publica la tabla completa."),
        allow_abbrev=False,
    )
    parser.add_argument("--filtro", help="Subcadena a buscar en nombre o propósito")
    parser.add_argument("--limites", action="store_true",
                        help="Solo los presupuestos operativos (segundos y "
                             "minutos: watchdog, smoke, cachés)")
    parser.add_argument("--json", action="store_true",
                        help="Salida como JSON (para consumir, no para leer)")
    parser.add_argument("--doc", action="store_true",
                        help="Regenera docs/ENTORNO.md desde el registro")
    parser.add_argument("--check-doc", action="store_true",
                        help="Falla si docs/ENTORNO.md diverge del registro")
    args = parser.parse_args(argv)

    if args.doc or args.check_doc:
        resultado = escribir_doc() if args.doc else check_doc()
        print(json.dumps(resultado, ensure_ascii=False))
        return 0 if resultado["ok"] else 1

    def es_limite(nombre: str, proposito: str) -> bool:
        texto = (nombre + " " + proposito).lower()
        return any(k in texto for k in (
            "timeout", "segundos", "minutos", "minutes", "segundo por tool",
            "milisegundos"))

    filas = []
    for nombre, v in sorted(VARIABLES.items()):
        if args.limites and not es_limite(nombre, v.proposito):
            continue
        if args.filtro and args.filtro.lower() not in (
                nombre + " " + v.proposito).lower():
            continue
        filas.append({
            "variable": nombre,
            "tipo": v.tipo,
            "default": v.default,
            "valor_actual": leer(nombre),
            "contexto": v.contexto,
            "proposito": v.proposito,
        })

    # La consola Windows puede estar en cp1252: los propósitos traen flechas y
    # acentos que `print` no sabe encodear ahí.
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    if args.json:
        print(json.dumps(filas, ensure_ascii=False, indent=2))
        return 0

    if not filas:
        print(f"sin variables que coincidan con {args.filtro!r}")
        return 1
    for f in filas:
        print(f"{f['variable']}  [{f['tipo']}]  default={f['default']!r}  "
              f"valor_actual={f['valor_actual']!r}")
        print(f"    contexto: {f['contexto']}")
        print(f"    {f['proposito']}")
        print()
    print(f"{len(filas)} variable(s). El valor actual se resuelve al llamarse "
          "(AP-49); cámbialo en el entorno de la llamada, no aquí.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
