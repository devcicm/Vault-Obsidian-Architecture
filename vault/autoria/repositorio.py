"""Las rutas del contexto Autoría, derivadas del contexto inyectado.

Es el contexto más grande —38 módulos— y el que concentraba **los 31 vínculos
congelados que quedaban**: el 100% de la deuda de AP-49 al llegar aquí. No es
casualidad. Cada `*_save` abrió su fichero copiando el de al lado, y con él
copió `SECCION_DIR = VAULT_ROOT / "05_Patterns"` evaluado al importar.

Por eso aquí las secciones **no se enumeran**: se piden por nombre a
`seccion()`, y el nombre se valida contra `vault_registry.ORDERED_SECTIONS`,
que es la fuente única declarada (AP-05). Veintidós constantes copiadas en
veinticinco módulos era la vigésima segunda copia del mismo dato; un typo en
cualquiera de ellas creaba una carpeta nueva en el vault del usuario sin que
nada lo notara.
"""

from __future__ import annotations

from pathlib import Path

from ..kernel.contexto import VaultContext
from ..kernel.escritura import leer_json_dict

CARPETA_SISTEMA = "00_System"
CARPETA_INDICES = "99_Index"
CARPETA_HISTORIAL = ".history"

FICHERO_INDICE_PALABRAS = "keywords-index.json"
FICHERO_NOTAS_PALABRAS = "notes-keywords.json"
#: La ronda de trabajo abierta (D-07). Lo escribe `vault_ronda` y lo lee
#: `vault_write` para estampar su `round_id`.
FICHERO_RONDA_ACTIVA = "ronda-activa.json"
#: Cola append-only de banderas del agente ejecutor (SPEC-04, SP-05).
#: La escribe `vault_ronda --flag` (perfil `ejecutor`) y la consume
#: `vault_propagate --curate-plan/--curate-apply` (perfil `operador`).
FICHERO_FLAGS = ".flags.jsonl"


class RepositorioAutoria:
    """Único sitio del contexto que resuelve rutas y toca disco."""

    def __init__(self, ctx: VaultContext) -> None:
        self._ctx = ctx

    @property
    def ctx(self) -> VaultContext:
        return self._ctx

    @property
    def raiz(self) -> Path:
        return self._ctx.raiz

    # ── Secciones ────────────────────────────────────────────────────────────

    def seccion(self, nombre: str) -> Path:
        """La carpeta de una sección, validada contra el registro canónico.

        Falla ruidosamente ante un nombre desconocido: el modo silencioso sería
        crear una carpeta huérfana en el vault del usuario, que es exactamente
        el fallo que AP-37 llama no-op silencioso.
        """
        import vault_registry

        if nombre not in vault_registry.ORDERED_SECTIONS:
            raise ValueError(
                f"'{nombre}' no es una sección del estándar. Las secciones son "
                f"vault_registry.ORDERED_SECTIONS — no se declaran aquí."
            )
        return self._ctx.ruta(nombre)

    @property
    def dir_sistema(self) -> Path:
        return self._ctx.ruta(CARPETA_SISTEMA)

    @property
    def dir_indices(self) -> Path:
        return self._ctx.ruta(CARPETA_INDICES)

    @property
    def dir_historial(self) -> Path:
        return self._ctx.ruta(CARPETA_HISTORIAL)

    @property
    def ronda_activa(self) -> Path:
        return self._ctx.ruta(CARPETA_SISTEMA, FICHERO_RONDA_ACTIVA)

    @property
    def cola_banderas(self) -> Path:
        return self._ctx.ruta(CARPETA_SISTEMA, FICHERO_FLAGS)

    # ── Ficheros ─────────────────────────────────────────────────────────────

    # Cuatro rutas que Autoría **lee y actualiza pero no define**: el índice de
    # búsqueda, el de hashes y el registro de etiquetas los construye Índices; el
    # grafo, Grafo. Declararlas aquí habría sido la cuarta copia de
    # `search-index.json` en el paquete de dominio — y las delató la puerta nueva
    # `vault_arch.rutas_duplicadas()`, no una revisión a ojo (AP-05).

    @property
    def indice_busqueda(self) -> Path:
        from ..indices.repositorio import RepositorioIndices

        return RepositorioIndices(self._ctx).indice_busqueda

    @property
    def registro_etiquetas(self) -> Path:
        from ..indices.repositorio import RepositorioIndices

        return RepositorioIndices(self._ctx).registro_etiquetas

    def forma_de_etiqueta(self, crudo: str) -> str:
        """La forma con que Índices guarda una etiqueta (AP-44, AP-57).

        `vault_search` compara `--tag` contra lo que `vault_write` escribió; con
        su propio `.lower()` «Música» no encontraba la `musica` del escritor.
        El criterio tiene un solo dueño y se lee por el repositorio, que ya
        cruza a Índices, en vez de abrir un cruce por consumidor.
        """
        from ..indices.vocabulario import normalizar_etiqueta

        return normalizar_etiqueta(crudo)

    def formas_de_topico(self, crudo) -> list:
        """Los tópicos de una nota en la forma con que Índices los guarda (ADR-0020)."""
        from ..indices.vocabulario import normalizar_topicos

        return normalizar_topicos(crudo)

    def revisar_topicos(self, crudo) -> tuple:
        """`(tópicos normalizados, aviso)` contra el vocabulario del vault (ADR-0020).

        Un tópico fuera del vocabulario se admite y se avisa (AP-39).
        """
        from ..indices.repositorio import RepositorioIndices
        from ..indices.vocabulario import normalizar_topicos, revisar_topicos, topicos_canonicos

        topicos = normalizar_topicos(crudo)
        if not topicos:
            return topicos, None
        return topicos, revisar_topicos(topicos, topicos_canonicos(RepositorioIndices(self._ctx)))

    def etiquetas_canonicas(self) -> list:
        """El registro canónico de etiquetas, leído de su dueño (AP-39)."""
        from ..indices.repositorio import RepositorioIndices
        from ..indices.vocabulario import etiquetas_canonicas

        return etiquetas_canonicas(RepositorioIndices(self._ctx))

    def aplicar_vocabulario(self, tags: list, note: str = "", agent: str = "") -> tuple:
        """Resuelve tags contra el registro canónico sin escribir nada (AP-39).

        `vault_write` lo llamaba a través de la tool `vault_tags`, que era un
        cruce de Autoría a Índices por cada nota. El motor vive en Índices y se
        lee por el repositorio de este contexto, que ya cruza a ese contexto.
        """
        from ..indices.repositorio import RepositorioIndices
        from ..indices.vocabulario import aplicar_vocabulario

        return aplicar_vocabulario(RepositorioIndices(self._ctx), tags, note=note, agent=agent)

    def tags_de_guardado(self, tags: list) -> list:
        """Los tags ya resueltos por el dueño, para escribir (AP-39, AP-57).

        Es `aplicar_vocabulario` sin el segundo valor: las tools de save solo
        necesitan la lista resuelta. Lo tienen todas: `vault_write` y las
        cuatro de dominio escribían tags cada una a su manera, y dos
        vocabularios convivieron en el mismo vault (medido en la curación de
        `rea`: `not_run` y `not-run` para lo mismo).
        """
        return self.aplicar_vocabulario(tags)[0]

    def anotar_etiquetas(self, terminos: list) -> int:
        """Anota en la bitácora los términos nuevos ya persistidos (AP-39)."""
        from ..indices.repositorio import RepositorioIndices
        from ..indices.vocabulario import anotar_etiquetas

        return anotar_etiquetas(RepositorioIndices(self._ctx), terminos)

    def puntuar_bm25(self, consulta: str, filas) -> dict:
        """BM25 scores per path, with the statistics Índices stored (AP-57).

        The tokenizer that built `search-index.json` is the one that reads the
        query: both live in `vault.indices.bm25`, reached through this
        repository, which already crosses to Índices, instead of opening a
        crossing from `vault_search`.
        """
        from ..indices.bm25 import puntuar

        return puntuar(consulta, filas)

    def estadisticas_bm25(self, titulo: str, cuerpo: str) -> dict:
        """The index row's term statistics, for a note read live (MCP live search)."""
        from ..indices.bm25 import estadisticas

        return estadisticas(titulo, cuerpo)

    def filas_sin_estadisticas(self, filas) -> int:
        """How many index rows predate the BM25 statistics."""
        from ..indices.bm25 import faltan_estadisticas

        return faltan_estadisticas(filas)

    @property
    def grafo(self) -> Path:
        from ..grafo.repositorio import RepositorioGrafo

        return RepositorioGrafo(self._ctx).grafo

    @property
    def bitacora_movimientos(self) -> Path:
        """`move-log.json` es de Grafo: Autoría lo pide, no lo declara."""
        from ..grafo.repositorio import RepositorioGrafo

        return RepositorioGrafo(self._ctx).bitacora_movimientos

    def leer_movimientos(self) -> list:
        """Every recorded move, oldest first (frozen `move-log.json`, then the log).

        RDD-22: `vault_read` follows the chain to resolve a moved note. The
        reader is Grafo's; Autoría asks for it, it does not reimplement it.
        """
        from ..grafo.repositorio import RepositorioGrafo

        return RepositorioGrafo(self._ctx).leer_movimientos()

    def escribir_bitacora_movimientos(self, registros: list) -> None:
        from ..grafo.repositorio import RepositorioGrafo

        RepositorioGrafo(self._ctx).escribir_bitacora_movimientos(registros)

    def anotar_movimiento(self, registro: dict, timeout: float = 10.0) -> None:
        """`vault_move` anotaba por aquí; escribe el dueño (deuda #3, residuo).

        superseded_by: la fila `moved` del change log (bigo-inmutabilidad,
        S8 b): `move-log.json` queda congelado. No-derogación."""
        from ..grafo.repositorio import RepositorioGrafo

        RepositorioGrafo(self._ctx).anotar_movimiento(registro, timeout=timeout)

    @property
    def indice_hashes(self) -> Path:
        from ..indices.repositorio import RepositorioIndices

        return RepositorioIndices(self._ctx).indice_hashes

    @property
    def indice_palabras(self) -> Path:
        return self._ctx.ruta(CARPETA_INDICES, FICHERO_INDICE_PALABRAS)

    @property
    def notas_palabras(self) -> Path:
        return self._ctx.ruta(CARPETA_INDICES, FICHERO_NOTAS_PALABRAS)

    def indice_de_seccion(self, nombre: str) -> Path:
        """`05_Patterns/index.json` y sus hermanos, que cada `*_save` derivaba."""
        return self.seccion(nombre) / "index.json"

    # ── Lectura tolerante ────────────────────────────────────────────────────

    def relativa(self, ruta: Path) -> str:
        return str(Path(ruta).relative_to(self.raiz)).replace("\\", "/")

    def leer_json(self, ruta: Path) -> dict:
        return leer_json_dict(ruta)
