"""Devolver el vault a un snapshot anterior. Operación destructiva.

Todo lo peligroso de esta operación está aquí, en un sitio, y no repartido por
un script de 280 líneas: qué se borra antes de copiar, qué **nunca** se borra, y
de dónde se lee el snapshot. v39.6 encontró un restore que escribía fuera del
vault; no por descuido, sino porque nada en la forma del código obligaba a pasar
por un punto único.

`NO_BORRAR` es la lista que impide que restaurar destruya el propio snapshot del
que se está leyendo. Al mover los backups dentro del vault (v38.1) el barrido
previo pasó a incluirlos: sin esta lista, restaurar se llevaría por delante todo
el historial de copias.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Optional

from ..kernel import rutas
from ..kernel.contexto import VaultContext
from ..kernel.fallos import FalloDeDominio
from .repositorio import CARPETA_BACKUPS, FICHERO_MANIFIESTO, RepositorioDurabilidad

#: Lo que el barrido previo al restore no toca nunca.
NO_BORRAR = {"vault-backups", rutas.SANDBOX}


class ServicioRestauracion:
    def __init__(self, ctx: VaultContext, raiz_legacy: Path | None = None) -> None:
        self._ctx = ctx
        self._repo = RepositorioDurabilidad(ctx)
        # La ubicación anterior a v38.1: hermana del repo, FUERA de todo vault.
        # Se conserva solo como lectura de respaldo —no-derogación— porque hay
        # copias reales ahí de las que alguien puede necesitar salir. Nada
        # escribe en ella.
        self._legacy = raiz_legacy

    def _localizar(self, nombre: str) -> tuple[Path | None, list[str]]:
        """El snapshot: canónico si existe, si no el legacy. Y dónde se buscó.

        Devolver también los sitios consultados no es cosmética: cuando un
        restore no encuentra su copia, saber dónde miró es la diferencia entre
        diagnosticarlo y adivinarlo.
        """
        buscados: list[str] = []
        try:
            canonico = self._repo.ruta_de(nombre)
        except ValueError:
            return None, buscados
        buscados.append(str(canonico))
        if canonico.exists():
            return canonico, buscados
        if self._legacy is not None:
            legacy = self._legacy / nombre
            buscados.append(str(legacy))
            if legacy.exists():
                return legacy, buscados
        return None, buscados

    def _notas_del_manifiesto(self, ruta: Path) -> int:
        try:
            datos = json.loads((ruta / FICHERO_MANIFIESTO).read_text(encoding="utf-8"))
        except (FileNotFoundError, json.JSONDecodeError, OSError):
            return 0
        return datos.get("vault", {}).get("totals", {}).get("notes", 0)

    def restaurar(self, nombre: str, confirmado: bool = False) -> dict:
        """Reemplaza el contenido del vault por el del snapshot.

        `confirmado` no tiene default permisivo a propósito: es la única
        operación del estándar que borra datos del usuario, y una confirmación
        que se puede omitir por olvido no es una confirmación.
        """
        if not confirmado:
            raise FalloDeDominio(
                "CONFIRMACION_REQUERIDA",
                "confirm must be true to proceed. This is a destructive operation.",
                hint="Run vault_backup(label) first to backup current state, "
                     "then confirm with confirm:true",
            )

        ruta, buscados = self._localizar(nombre)
        if ruta is None:
            raise FalloDeDominio("BACKUP_NO_ENCONTRADO",
                                 f"Backup not found: {nombre}",
                                 searched=buscados)

        notas = self._notas_del_manifiesto(ruta)

        raiz = self._ctx.raiz

        # **Nada se trunca**: antes de sustituir el contenido, el estado actual
        # se copia. Antes solo se avisaba ("ejecuta vault_backup primero") y
        # el aviso no impedía perder trabajo: una restauración sobre un vault
        # con notas nuevas las borraba sin más (medido el 2026-11-04 sobre un
        # vault de prueba: la nota posterior al backup desapareció). El dueño
        # de la copia es `ServicioSnapshot`, el mismo que usa `vault_backup`,
        # y es idempotente por la huella Merkle.
        from .snapshot import ServicioSnapshot

        # Verificar integridad del snapshot origen antes de tocar el vault vivo
        # (solo para copias canonicas que declaran merkle_root; copias pre-v29 o
        # legacy sin huella siguen permitidas por no-derogacion).
        svc_snap = ServicioSnapshot(self._ctx)
        if ruta.parent == self._repo.raiz_backups:
            try:
                ver_origen = svc_snap.verificar(nombre)
            except FalloDeDominio as exc_ver:
                if exc_ver.causa != "MANIFIESTO_SIN_HUELLA":
                    raise
                ver_origen = None
            if ver_origen is not None and not ver_origen.get("intact"):
                raise FalloDeDominio(
                    "BACKUP_INCOMPLETO",
                    f"Source snapshot '{nombre}' failed integrity check; aborting restore: "
                    f"{ver_origen.get('status')}",
                    unreadable=ver_origen.get("unreadable", []),
                    source_status=ver_origen.get("status"),
                )

        seguro = svc_snap.crear("antes-de-restaurar")
        ilegibles = seguro.get("unreadable") or []
        if ilegibles:
            raise FalloDeDominio(
                "BACKUP_INCOMPLETO",
                "Safety snapshot is incomplete; aborting destructive restore to "
                f"prevent data loss ({len(ilegibles)} unreadable file(s))",
                unreadable=list(ilegibles),
                safety_snapshot=seguro.get("name"),
                safety_snapshot_path=seguro.get("path"),
            )

        def _limpiar_vivo() -> None:
            for item in raiz.iterdir():
                if item.name.startswith(".") or item.name in NO_BORRAR:
                    continue
                if item.is_dir():
                    shutil.rmtree(item)
                else:
                    item.unlink()

        def _copiar_desde(fuente: Path) -> int:
            cuenta = 0
            for item in fuente.iterdir():
                if item.name.startswith("."):
                    continue
                destino = self._ctx.ruta(item.name)
                if item.is_dir():
                    shutil.copytree(item, destino)
                    cuenta += sum(1 for p in destino.rglob("*") if p.is_file())
                else:
                    shutil.copy2(item, destino)
                    cuenta += 1
            return cuenta

        def _compensar() -> Optional[str]:
            """Vuelve al snapshot de seguridad; devuelve por qué no pudo, o None."""
            seguro_nombre = seguro.get("name")
            if not seguro_nombre:
                return "el snapshot de seguridad no declara nombre"
            seguro_ruta = self._repo.ruta_de(seguro_nombre)
            if not seguro_ruta.exists():
                return f"el snapshot de seguridad no existe: {seguro_ruta}"
            try:
                _limpiar_vivo()
                _copiar_desde(seguro_ruta)
            except OSError as exc_comp:
                return f"{type(exc_comp).__name__}: {exc_comp}"
            return None

        _limpiar_vivo()
        try:
            restaurados = _copiar_desde(ruta)
        except Exception as exc_copia:
            # Compensacion automatica desde el snapshot de seguridad para no
            # dejar el vault vivo destruido ante fallo a mitad de la copia. Si
            # la compensacion tambien falla, el llamante tiene que saberlo: el
            # vault vivo esta a medias y la unica copia integra es `seguro`.
            motivo = _compensar()
            if motivo is not None:
                raise FalloDeDominio(
                    "RESTAURACION_A_MEDIAS",
                    f"Restore from '{nombre}' failed mid-copy and the automatic "
                    f"rollback also failed; recover manually from "
                    f"'{seguro.get('name')}': {motivo}",
                    copy_error=f"{type(exc_copia).__name__}: {exc_copia}",
                    compensation_error=motivo,
                    safety_snapshot=seguro.get("name"),
                    safety_snapshot_path=seguro.get("path"),
                ) from exc_copia
            raise

        return {
            "restored_from": nombre,
            "noteCount": notas,
            "files_restored": restaurados,
            "safety_snapshot": seguro.get("name"),
            "safety_snapshot_path": seguro.get("path"),
            "message": f"Vault restored from {nombre} ({notas} notes)",
        }


__all__ = ["NO_BORRAR", "CARPETA_BACKUPS", "ServicioRestauracion"]
