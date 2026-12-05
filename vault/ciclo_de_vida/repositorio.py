"""Las rutas del contexto Ciclo de vida, derivadas del contexto inyectado.

Cuatro vínculos los contaba el guard de AP-49 y cuatro más no, por derivar de
ellos sin nombrar `VAULT_ROOT`: `STAGING_DIR = MIGRATED_DIR / "_staging"`,
`VERSION_FILE`, `IDENTITY_FILE` y `PROPAGATION_QUEUE`.

`propagation-queue.json` la lee también `vault_audit`, que es de Gobernanza
(hasta 2026-10-08 aquí ponía «la escribe»; medido, solo la lee). No se unifica
aquí a propósito: el fichero es de Gobernanza —quien lo declara es
`RepositorioGobernanza.cola_propagacion`, y desde esa fecha también su único
escritor— y `vault_propagate` lo recibe de allí.
Declararlo dos veces sería AP-05 recién estrenado en el refactor que existe para
cerrarlo.
"""

from __future__ import annotations

from pathlib import Path

from ..kernel.contexto import VaultContext
from ..kernel.escritura import leer_json_dict

CARPETA_SISTEMA = "00_System"
CARPETA_MIGRADOS = "10_Migrated"
CARPETA_INDICES = "99_Index"
SUBCARPETA_STAGING = "_staging"

FICHERO_VERSION = "standard-version.json"
FICHERO_IDENTIDAD = "identity.md"


class RepositorioCicloDeVida:
    """Único sitio del contexto que resuelve rutas y toca disco."""

    def __init__(self, ctx: VaultContext) -> None:
        self._ctx = ctx

    @property
    def ctx(self) -> VaultContext:
        return self._ctx

    @property
    def raiz(self) -> Path:
        return self._ctx.raiz

    # ── Rutas, todas contenidas por `ctx.ruta()` (AP-36) ─────────────────────

    @property
    def dir_sistema(self) -> Path:
        return self._ctx.ruta(CARPETA_SISTEMA)

    @property
    def dir_migrados(self) -> Path:
        return self._ctx.ruta(CARPETA_MIGRADOS)

    @property
    def dir_staging(self) -> Path:
        return self._ctx.ruta(CARPETA_MIGRADOS, SUBCARPETA_STAGING)

    @property
    def dir_indices(self) -> Path:
        return self._ctx.ruta(CARPETA_INDICES)

    @property
    def fichero_version(self) -> Path:
        return self._ctx.ruta(CARPETA_SISTEMA, FICHERO_VERSION)

    @property
    def fichero_identidad(self) -> Path:
        return self._ctx.ruta(CARPETA_SISTEMA, FICHERO_IDENTIDAD)

    @property
    def indice_busqueda(self) -> Path:
        """El índice de búsqueda es de Índices. Aquí solo se invalida al migrar."""
        from ..indices.repositorio import RepositorioIndices

        return RepositorioIndices(self._ctx).indice_busqueda

    def sembrar_registro_etiquetas(self, datos: dict) -> bool:
        """La semilla de `tag-registry.json` la escribe Índices, su dueño."""
        from ..indices.repositorio import RepositorioIndices

        return RepositorioIndices(self._ctx).sembrar_registro_etiquetas(datos)

    def anotar_vocabulario_existente(self, dry_run: bool = False) -> dict:
        """Heal de AP-39: anota el vocabulario que ya está en las notas.

        `vault_onboard` lo pedía a la tool `vault_tags`, un cruce de Ciclo de
        vida a Índices que este repositorio ya paga para las rutas de la
        bitácora. El criterio vive en `vault/indices/vocabulario.py`.
        """
        from ..indices.repositorio import RepositorioIndices
        from ..indices.vocabulario import anotar_vocabulario_existente

        return anotar_vocabulario_existente(
            RepositorioIndices(self._ctx), dry_run=dry_run
        )

    def coherencia_de_indices(self) -> dict:
        """AP-47: ¿los índices reflejan lo que hay en disco? Lo mide su dueño.

        La fase 11 de la sanación llamaba a `vault_reindex.index_coherence`,
        que era un envoltorio de `vault.indices.coherencia.coherencia_indice`.
        El criterio vive en Índices; el consumidor entra por su repositorio, que
        ya cruza a ese contexto, en vez de abrir un cruce por consumidor.
        """
        from ..indices.coherencia import coherencia_indice
        from ..indices.repositorio import RepositorioIndices

        return coherencia_indice(RepositorioIndices(self._ctx))

    # ── Lectura tolerante ────────────────────────────────────────────────────

    def relativa(self, ruta: Path) -> str:
        return str(Path(ruta).relative_to(self.raiz)).replace("\\", "/")

    def leer_json(self, ruta: Path) -> dict:
        return leer_json_dict(ruta)
