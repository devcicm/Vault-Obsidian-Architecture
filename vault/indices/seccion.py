"""El índice de una sección: qué notas hay y cómo se renderiza la tabla.

Estaba dentro de `scripts/vault_section_index.py`, un adaptador de 598 líneas
que hacía las cuatro cosas a la vez: parsear argv, recorrer el disco, decidir el
formato del índice y escribirlo. Aquí vive solo la tercera —y el recorrido que
la alimenta—, que es la única parte con reglas propias del dominio y la única
que se puede probar sin tocar un vault.

Lo que **no** está aquí, deliberadamente: la escritura, el `file_lock`, el
`assert_within_vault` y el guard CN-02 de sección canónica. Todo eso es
contención (AP-36) y pertenece al write path del kernel; bajarlo al dominio
sería tener dos sitios donde se decide qué es una ruta legal.

Las dependencias entran por el constructor, no por import: describir una sección
y sugerir su tool son datos del registro, y `enlace_seguro` es del kernel.
Inyectadas, el renderizado se prueba con dobles y sin disco.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional

from ..kernel.contenido import cuerpo_sin_marcadores
from ..kernel.frontmatter_parsing import separar_frontmatter
from ..kernel.regex import RE_WIKILINK_CON_ALIAS, strip_code_blocks
from .enumeracion import notas_en_disco

# Alias-wikilink dentro de celda de tabla — formato prohibido en índices:
# combina identidad y título en una celda, confunde a agentes (crean notas en
# blanco a partir del alias) y dispara falsos positivos de sintaxis.
#
# El ancla `^|` exige que la línea EMPIECE por `|` (línea de tabla, no de
# lista ni de blockquote). Medido 2026-10-18: el `re.MULTILINE` previo no
# cazaba la fila de Subcarpetas del 01_Projects/index.md de SMART POS CR
# porque el wikilink estaba en la 2ª columna, no al inicio de la línea, y
# el heal (`heal_indexes`) no la encontraba: el `vault_section_index` se
# ejecutaba, regeneraba el index con el MISMO bug (línea 262 de este
# mismo módulo producía el patrón), y el heal creía haberlo arreglado.
# La corrección del regex + del generador cierran el ciclo.
RE_ALIAS_EN_TABLA = re.compile(r"^\|.*\[\[[^\]|]+\|[^\]]+\]\]", re.MULTILINE)

#: Caracteres del resumen en la tabla del índice: lo bastante para decidir si
#: se abre la nota, no tanto como para que la tabla deje de leerse.
LIMITE_DE_RESUMEN = 120

_MARCA_DE_LINEA = re.compile(r"^\s*(?:>\s*|[-*+]\s+|\d+[.)]\s+)+")


def resumen_de_nota(meta: Dict[str, Any], cuerpo: str, limite: int = LIMITE_DE_RESUMEN) -> str:
    """Una línea que dice de qué va la nota, apta para una celda de tabla.

    Medido el 2026-10-04 en la QA de producto: el índice de una sección
    listaba nota, título, tipo y fecha. Para saber de qué iba cada una había
    que abrirlas todas, que es justo lo que un índice existe para evitar.

    Primero lo que la nota declara (`summary`, luego `description`); si no
    declara nada, la primera afirmación del cuerpo. Qué es afirmación y qué es
    andamiaje —encabezados, tablas, marcadores de pendiente— lo decide
    `cuerpo_sin_marcadores`, y qué es código `strip_code_blocks`: este
    módulo no reescribe ninguno de los dos criterios (AP-57). Los wikilinks
    quedan en su texto visible —un resumen no añade aristas al grafo— y el
    `|` se escapa para no partir la celda.
    """
    texto = ""
    for clave in ("summary", "description"):
        valor = meta.get(clave)
        if isinstance(valor, str) and valor.strip():
            texto = valor
            break
    if not texto:
        # Una línea de un bloque de código desaparece al quitar los bloques;
        # la de prosa sobrevive, con su código en línea quitado. Se compara
        # así para conservar el código en línea en el resumen.
        fuera_de_bloques = {
            ln.strip() for ln in strip_code_blocks(cuerpo).splitlines() if ln.strip()}
        for linea in cuerpo_sin_marcadores(cuerpo).splitlines():
            if strip_code_blocks(linea).strip() in fuera_de_bloques:
                texto = linea
                break
    texto = RE_WIKILINK_CON_ALIAS.sub(lambda m: m.group(2) or m.group(1), texto)
    texto = " ".join(_MARCA_DE_LINEA.sub("", texto).split())
    # Un `[[` o `]]` suelto que no formaba enlace abriría uno roto en la celda.
    texto = texto.replace("[[", "").replace("]]", "")
    if len(texto) > limite:
        texto = texto[: limite - 1].rstrip() + "…"
    return texto.replace("|", "\\|")


def recolectar_notas(
    raiz: Path,
    ruta_seccion: Path,
    secciones: Iterable[str],
    incluir_subcarpetas: bool,
    leer_frontmatter: Callable[[str], Dict[str, Any]],
    ilegibles: Optional[List[str]] = None,
) -> List[Dict[str, Any]]:
    """Metadatos de las notas reales de una carpeta (index.md queda fuera).

    Una nota que no se puede leer no entra en el índice; si el llamador pasa
    `ilegibles`, ahí queda su ruta relativa al vault para que su sobre la
    nombre (RDD-23).

    **No enumera por su cuenta.** Qué cuenta como nota indexable lo decide
    `enumeracion.notas_en_disco`, que es el único sitio del contexto que hace
    `rglob`. Si esto tuviera su propio filtro serían dos definiciones de "nota",
    y el índice mostraría un conjunto distinto del que `vault_reindex` indexa:
    exactamente el desfase que AP-47 describe, pero silencioso.

    Lo que sí decide aquí es un recorte propio y declarado: **el `index.md` de la
    propia carpeta**. Es artefacto derivado y listarse a sí mismo añadiría una
    fila en cada regeneración. `readme.md` sí entra, porque es contenido — por
    eso no vale `incluir_indices=False`, que se llevaría los dos por delante.

    Heredaba además el defecto que `enumeracion` ya corrigió: descartaba las
    notas mirando los tramos ocultos de la ruta **absoluta**, así que un vault
    colgado de `~/.claude/…` salía entero como sección vacía. Al consumir el
    enumerador el criterio pasa a ser el relativo, y el defecto desaparece sin
    arreglarse dos veces.
    """
    candidatas = [
        p
        for p in notas_en_disco(raiz, secciones, incluir_indices=True)
        if p.is_relative_to(ruta_seccion)
        and (incluir_subcarpetas or p.parent == ruta_seccion)
    ]
    notas: List[Dict[str, Any]] = []
    for ruta in sorted(candidatas):
        if ruta.name == "index.md":
            continue
        try:
            contenido = ruta.read_text(encoding="utf-8")
        except (UnicodeDecodeError, PermissionError):
            if ilegibles is not None:
                ilegibles.append(str(ruta.relative_to(raiz)).replace("\\", "/"))
            continue
        meta = leer_frontmatter(contenido)
        _, cuerpo = separar_frontmatter(contenido)
        rel = str(ruta.relative_to(ruta_seccion)).replace("\\", "/")
        notas.append(
            {
                "title": meta.get("title") or ruta.stem,
                "path": rel,
                "type": meta.get("type") or "",
                "summary": resumen_de_nota(meta, cuerpo),
                "updatedAt": meta.get("updatedAt") or meta.get("createdAt") or "",
            }
        )
    return notas


def migaja(
    clave_carpeta: str, indice_disponible: Optional[Callable[[str], bool]] = None
) -> str:
    """Navegación de cabecera para un índice de sección o subsección.

    AP-21: nunca `[[index]]` a secas. `index` es un stem que comparten todas
    las secciones y el enlace apuntaría a cualquiera de ellas.

    AP-21 precisado (v40.35): la ruta entera del vault (`[[99_Index/index]]`)
    sí fija la identidad, y es la carpeta necesaria que `ruta_necesaria`
    admite. Hasta entonces la migaja escribía el índice maestro y el de la
    sección padre en cursiva: navegación que no se podía pulsar, y a la del
    padre le faltaba el cierre de la cursiva.

    `indice_disponible(ruta)` dice si ese índice existe o se escribe en la
    misma ejecución. Sin él —o si dice que no— se queda en texto: un enlace a
    un índice que no existe es un enlace roto, peor que el texto.
    """
    def indice(ruta: str, texto: str) -> str:
        if indice_disponible is not None and indice_disponible(ruta):
            return f"[[{ruta[:-3]}|{texto}]]"
        return f"_{ruta}_"

    partes = clave_carpeta.split("/")
    linea = (
        "> **←** [[vault-hub|Hub]]  ·  [[vault-commands|Comandos]]  ·  "
        + indice("99_Index/index.md", "Índice maestro")
    )
    if len(partes) == 1:
        return linea
    return linea + "  ·  " + indice(f"{partes[0]}/index.md", partes[0])


#: La línea que distingue un índice generado de uno escrito a mano. La lleva
#: todo `index.md` que escribe el generador desde v25 (767a84a), y por eso es
#: el criterio para decidir si la cascada puede reescribirlo.
MARCA_DE_GENERADO = "Generado automáticamente"


def es_indice_generado(texto: str) -> bool:
    """¿Lo escribió el generador? Un fichero vacío no tiene nada que perder."""
    return not texto.strip() or MARCA_DE_GENERADO in texto


#: La línea de marca con su sello de tiempo, para lo que sigue. El momento de la
#: generación es información de frescura, no contenido del índice: regenerar el
#: mismo cuerpo desde el mismo estado del vault no produce un documento nuevo.
RE_LINEA_DE_MARCA = re.compile(
    r"^\s*>?\s*" + re.escape(MARCA_DE_GENERADO) + r"\s*·.*$", re.M)


def texto_semantico(texto: str) -> str:
    """El índice sin sus líneas de marca: lo que identifica el documento.

    Quitar la marca y comparar el resto es lo que permite que la regeneración
    de un índice cuyo cuerpo no cambió deje el fichero en disco tal cual
    (AP-53 lo exige a quién declara idempotencia; C3 lo mide por hash de
    contenido). Sin esto, cada regeneración movía el sello de tiempo y el
    bytes-diff daba por trabajo lo que no lo era — el parpadeo que el auditor
    midió en v41.12 entre corridas que caían en el mismo segundo.
    """
    return RE_LINEA_DE_MARCA.sub("", texto)


def conservar_marca_de_generado(ruta: Path, texto_nuevo: str) -> str:
    """Mismo cuerpo ⇒ mismo documento: devuelve el texto que deja el disco.

    Si `ruta` ya tiene un índice generado con el mismo cuerpo que
    `texto_nuevo`, se devuelve el texto previo (con su sello de tiempo
    original): reescribirlo con un sello nuevo movería el fichero sin haber
    hecho nada — exactamente lo que `_record_write` del ledger llama
    `unchanged` y lo que el C3 del auditor ya no verá como reescritura.

    Si el cuerpo cambió, o no había fichero legible, devuelve `texto_nuevo`
    tal cual: a contenido nuevo le toca sello nuevo.
    """
    try:
        previo = ruta.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return texto_nuevo
    return con_marca_de(previo, texto_nuevo)


def con_marca_de(previo: Optional[str], texto_nuevo: str) -> Optional[str]:
    """El núcleo de `conservar_marca_de_generado`, sin leer disco.

    Existe porque el maestro tiene un motivo para no usar `ruta`: su propia
    cascada (`vault_section_index` sobre la sección `99_Index`) reescribe el
    MISMO fichero en formato de sección antes de que el maestro componga el
    suyo, así que leer `ruta` en ese momento devuelve el destrozo, no el
    índice maestro previo. El maestro lee su previo ANTES de indexar secciones
    y le pasa aquí ese texto: si el cuerpo que quería escribir es el mismo que
    el que ya había al empezar la corrida, conserva su sello y el disco queda
    tal cual.
    """
    if previo and es_indice_generado(previo) and (
            texto_semantico(previo) == texto_semantico(texto_nuevo)):
        return previo
    return texto_nuevo


def indice_de_la_carpeta(carpeta: Path) -> Optional[Path]:
    """El índice que ya hay en `carpeta`, sea `index.md`, `INDEX.md` o `Index.md`.

    Se busca sin distinguir mayúsculas: en Windows y macOS son el mismo fichero,
    y escribir `index.md` sobre un `INDEX.md` lo renombra. Si hay varios —un
    sistema de ficheros que sí distingue—, gana el que se llama `index.md`.
    """
    try:
        candidatos = sorted(p for p in carpeta.iterdir()
                            if p.is_file() and p.name.lower() == "index.md")
    except OSError:  # silencio: default
        return None
    if not candidatos:
        return None
    exacto = [p for p in candidatos if p.name == "index.md"]
    return (exacto or candidatos)[0]


class RenderizadorDeIndice:
    """Convierte una lista de notas en el markdown de `index.md`.

    No lee ni escribe nada: recibe las notas ya recolectadas y devuelve texto.
    Esa es la razón de separarlo — el formato del índice tiene reglas (AP-21 en
    los enlaces, el título en su propia columna, cero comandos embebidos) que
    hasta ahora solo se podían comprobar escribiendo en un vault de verdad.
    """

    def __init__(
        self,
        describir_seccion: Callable[[str], str],
        pista_de_tool: Callable[[str], str],
        enlace_seguro: Callable[[str], str],
        destino: Optional[Callable[[str], str]] = None,
        indice_disponible: Optional[Callable[[str], bool]] = None,
    ) -> None:
        self._describir = describir_seccion
        self._pista = pista_de_tool
        self._enlace = enlace_seguro
        # Ruta relativa al vault → destino más corto que la identifica. Sin él
        # el enlace va por nombre, que es lo que había antes de v40.35.
        self._destino = destino
        # Ruta de un `index.md` → ¿existe o se escribe en esta ejecución? Sin
        # él, los índices se nombran en texto, como antes de v40.35.
        self._indice_disponible = indice_disponible

    _NO_ENLAZABLE = frozenset('[]|#^"\\\n\r')

    def _a_fichero(self, tramo: str) -> str:
        """Tramo de enlace a un fichero que existe: su nombre real si ya es seguro.

        `enlace_seguro` colapsa guiones repetidos, lo que está bien para un título
        pero rompe el enlace a `security-scan--2026-11-30.md` (copia de SMART POS
        CR, 2026-11-30: dos enlaces rotos y una huérfana). Un nombre de fichero sin
        caracteres que rompan el `[[...]]` se enlaza tal cual (AP-22 intacto).
        """
        if tramo and tramo == tramo.strip() and not (set(tramo) & self._NO_ENLAZABLE):
            return tramo
        return self._enlace(tramo)

    def render(
        self,
        carpeta: str,
        notas: List[Dict[str, Any]],
        ahora: str,
        subcarpetas: Optional[List[str]] = None,
    ) -> str:
        clave = carpeta.replace("\\", "/")

        descripcion = self._describir(clave)
        pista = self._pista(clave)
        pista_tool = pista if pista else f"vault_write --folder {clave} --title <titulo>"

        lineas = [
            f"# {clave} — Índice",
            "",
            migaja(clave, self._indice_disponible),
            f"> **Propósito:** {descripcion}",
            f"> {MARCA_DE_GENERADO} · {ahora} · {len(notas)} nota(s)",
            "",
        ]

        # Subcarpetas antes que notas: se descubre primero la estructura.
        # AP-21 precisado: `[[02_Observability/errors/index]]` es la ruta que
        # fija cuál de los `index` es; el alias va en la segunda columna,
        # nunca al empezar la fila (RE_ALIAS_EN_TABLA). Hasta v40.35 la
        # subcarpeta salía en código y la fila de abajo pedía abrir
        # `{folder}/{subcarpeta}/index.md` a mano — con las llaves sin
        # sustituir, porque la cadena no era un f-string.
        #
        # Medido 2026-10-18: la v41.10 emitía aquí `[[path/index|índice]]`,
        # con el alias DENTRO de la celda "Índice" de la tabla de Subcarpetas.
        # La `|` del alias actuaba como separador de columna, partiendo la
        # fila en 4 columnas y dejando `índice]]` huérfano en "Propósito".
        # El `RE_ALIAS_EN_TABLA` no lo cazaba (regex incompleto, anclaba al
        # inicio de línea) y el heal (`heal_indexes`) no lo regeneraba
        # porque la fila regenerada producía el MISMO bug. La cura:
        # wikilink SIN alias en celdas de tabla — el destino se muestra
        # como el stem, que es lo que Obsidian resuelve sin ambigüedad.
        # Las listas de navegación (cabecera, migaja) sí conservan alias
        # porque no están en una celda.
        if subcarpetas:
            lineas += ["## Subcarpetas", ""]
            lineas += ["| Carpeta | Índice | Propósito |", "|---|---|---|"]
            for sub in sorted(subcarpetas):
                sub_clave = sub.replace("\\", "/")
                ruta_indice = f"{sub_clave}/index.md"
                if self._indice_disponible is not None and self._indice_disponible(ruta_indice):
                    # Sin alias: el destino se muestra como el stem. Un
                    # alias aquí reintroduce el bug que rompe la tabla.
                    enlace = f"[[{ruta_indice}]]"
                else:
                    enlace = f"`{ruta_indice}`"
                lineas.append(
                    f"| `{sub_clave}/` | {enlace} | {self._describir(sub_clave)} |"
                )
            lineas.append("")

        if notas:
            lineas += [
                "## Notas" if subcarpetas else "",
                "",
                "| Nota | Título | Resumen | Tipo | Actualizado |",
                "|---|---|---|---|---|",
            ]
            for n in notas:
                ruta = n["path"].replace("\\", "/")
                # AP-21: enlace por stem, sin prefijo de carpeta. Y sin alias: un
                # alias largo dentro de la celda ([[stem|Título — largo/etc]])
                # parece celda combinada, dispara falsos positivos de sintaxis y
                # provoca notas en blanco creadas a partir del alias. El título
                # va en su propia columna.
                #
                # AP-21 precisado (v40.35): si el nombre se repite en el vault
                # —`overview` de dos proyectos—, `[[overview]]` es ambiguo. El
                # destino es entonces la ruta más corta que lo identifica, como
                # la escribe Obsidian.
                if self._destino is not None:
                    destino = self._destino(f"{clave}/{ruta}")
                    stem = "/".join(self._a_fichero(t) for t in destino.split("/"))
                else:
                    stem = self._a_fichero(Path(ruta).stem)
                titulo = (
                    str(n["title"]).replace("|", "\\|").replace("[", "").replace("]", "")
                )
                # Quien recolecta sin pasar por `recolectar_notas` no trae
                # resumen: la celda queda vacía, no falla.
                lineas.append(
                    f"| [[{stem}]] | {titulo} | {n.get('summary', '')} "
                    f"| {n['type']} | {n['updatedAt']} |"
                )
        else:
            # Sección vacía — stub mínimo, SIN bloque bash embebido. Los comandos
            # viven en `00_System/vault-commands.md` y en ningún otro sitio:
            # repetirlos en 16 índices es la fuente única duplicada de AP-05.
            lineas += [
                "## Notas",
                "",
                "_Sección sin notas._",
                "",
                f"> **Propósito:** {descripcion}",
                "",
                f"Para poblar esta sección consulta la **referencia unificada de comandos** en [[vault-commands|vault-commands]] "
                f"(entrada _{clave}_).",
                "",
                f"> **Comando sugerido:** `{pista_tool}`",
                "",
                "Una vez creada la primera nota, este índice se regenera automáticamente.",
            ]

        lineas.append("")
        return "\n".join(lineas)
