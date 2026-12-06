"""Crear y verificar una copia del vault.

Aquí vive la decisión: qué entra en el snapshot, qué se hashea, con qué regla y
cómo se comprueba después. El script `scripts/vault_backup.py` pasa a ser lo que
debe ser —parsear argv, imprimir el envelope— y esto se puede ejercer sin CLI,
sin subproceso y con dos vaults distintos en el mismo intérprete.

La huella Merkle tiene **versión** (`MERKLE_ALGO`) y el manifiesto la sella. Es
la única forma de corregir qué se hashea sin que toda copia anterior pase a
reportarse corrupta: al verificar manda el algoritmo del manifiesto, no el
instalado. Un manifiesto sin sello es algo 1 — así se escribió lo anterior a
v40.0.
"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
from pathlib import Path
from typing import List, Sequence

from ..kernel import rutas
from ..kernel.contexto import VaultContext
from ..kernel.fallos import FalloDeDominio
from ..kernel.ledger import FICHEROS_AMBIENTALES
from .modelo import Backup
from .repositorio import CARPETA_BACKUPS, FICHERO_MANIFIESTO, RepositorioDurabilidad

#: Versión de la regla del hash. Se escribe en el manifiesto y se lee de vuelta.
MERKLE_ALGO = 2

#: Ficheros que cualquier ejecución de cualquier tool reescribe (observabilidad).
#: Estaban dentro del hash, así que dos copias de un vault intacto daban raíz
#: distinta: la medida arrastraba la huella de quien mide, que es AP-44 aplicado
#: a una métrica de integridad. Excluidos desde algo 2.
#:
#: El conjunto lo declara el kernel (`vault.kernel.ledger.FICHEROS_AMBIENTALES`,
#: QA-RO-02): esta lista y la del ledger divergían. Es el mismo conjunto que algo
#: 2 excluyó siempre; si la declaración cambiara, cambiaría la regla del hash y
#: habría que subir `MERKLE_ALGO` (lo vigila `tests/test_ficheros_ambientales.py`).
VOLATILES = FICHEROS_AMBIENTALES


def _es_volatil(rel: str) -> bool:
    """La traza rota por tama?o: sus segmentos tambi?n son observabilidad."""
    nombre = rel.rsplit("/", 1)[-1]
    return rel in VOLATILES or (
        nombre.startswith("errors-trace") and nombre.endswith(".jsonl")
    )

#: Lo que no entra al snapshot: copias previas —evitaría la recursión ahora que
#: los backups viven DENTRO del vault (AP-36)— y sandboxes.
NO_COPIAR = ("vault-backups", rutas.SANDBOX)


# ── La huella ────────────────────────────────────────────────────────────────

def _hoja(rel: str, contenido: bytes) -> str:
    return hashlib.sha256((rel + ":").encode() + contenido).hexdigest()


def raiz_merkle(hojas: Sequence[str]) -> str:
    if not hojas:
        return hashlib.sha256(b"empty-vault").hexdigest()
    capa = sorted(hojas)
    while len(capa) > 1:
        siguiente = []
        for i in range(0, len(capa), 2):
            izq = capa[i]
            der = capa[i + 1] if i + 1 < len(capa) else izq
            siguiente.append(hashlib.sha256((izq + der).encode()).hexdigest())
        capa = siguiente
    return capa[0]


def merkle_de(carpeta: Path, algo: int = MERKLE_ALGO,
              ilegibles: list[str] | None = None) -> tuple[str, int]:
    """`(raiz, numero_de_ficheros)` bajo `carpeta`, con la regla `algo`.

    Un fichero que no se puede leer no entra en la huella; si el llamador pasa
    `ilegibles`, ahí queda su ruta relativa en vez de desaparecer sin rastro.
    """
    hojas: list[str] = []
    for fichero in sorted(carpeta.rglob("*")):
        if not fichero.is_file() or fichero.name == FICHERO_MANIFIESTO:
            continue
        rel = str(fichero.relative_to(carpeta)).replace("\\", "/")
        if algo >= 2 and _es_volatil(rel):
            continue
        try:
            hojas.append(_hoja(rel, fichero.read_bytes()))
        except (PermissionError, OSError):
            if ilegibles is not None:
                ilegibles.append(rel)
            continue
    return raiz_merkle(hojas), len(hojas)


def merkle_vivo(
    raiz: Path,
    algo: int = MERKLE_ALGO,
    ilegibles: list[str] | None = None,
) -> tuple[str, int]:
    """La huella del vault TAL COMO entraría en un snapshot, sin copiarlo.

    Existe para la dedup de `crear`: si el vault vivo tiene la misma raíz
    Merkle que el último snapshot, no hay nada nuevo que respaldar. Comparte
    con `merkle_de` la regla `algo`, los `VOLATILES` y el manifiesto; añade
    los filtros de la copia (dotfiles y `NO_COPIAR` de primer nivel), porque
    el vault vivo tiene directorios que un snapshot nunca lleva — empezando
    por `vault-backups`, donde viven las copias mismas (AP-36). Sin ese
    filtro, la huella incluiría el backup anterior y jamás coincidiría con él:
    la dedup sería imposible por construcción.
    """
    hojas: list[str] = []
    for fichero in sorted(raiz.rglob("*")):
        if not fichero.is_file():
            continue
        rel_pos = fichero.relative_to(raiz)
        if rel_pos.parts[0].startswith(".") or rel_pos.parts[0] in NO_COPIAR:
            continue
        if fichero.name == FICHERO_MANIFIESTO:
            continue
        rel = str(rel_pos).replace("\\", "/")
        if algo >= 2 and _es_volatil(rel):
            continue
        try:
            hojas.append(_hoja(rel, fichero.read_bytes()))
        except (PermissionError, OSError):
            if ilegibles is not None:
                ilegibles.append(rel)
            continue
    return raiz_merkle(hojas), len(hojas)


# ── Inventario del snapshot ──────────────────────────────────────────────────

def _contar(carpeta: Path) -> tuple[int, int, int]:
    notas = ficheros = tamano = 0
    for item in carpeta.rglob("*"):
        if item.is_file():
            ficheros += 1
            if item.suffix == ".md":
                notas += 1
            try:
                tamano += item.stat().st_size
            except OSError:  # silencio: default
                pass
    return notas, ficheros, tamano


def inventario(ruta_backup: Path) -> dict:
    """Secciones y totales del snapshot. Es el `manifest` del envelope."""
    secciones = []
    notas_t = ficheros_t = tamano_t = 0
    for item in sorted(ruta_backup.iterdir()):
        if item.is_dir() and not item.name.startswith("."):
            notas, ficheros, tamano = _contar(item)
            if notas or ficheros:
                secciones.append({
                    "folder": item.name, "notes": notas, "files": ficheros,
                    "sizeKB": round(tamano / 1024, 1),
                })
            notas_t += notas
            ficheros_t += ficheros
            tamano_t += tamano
    for item in ruta_backup.iterdir():
        if item.is_file() and item.suffix not in [".json"]:
            try:
                ficheros_t += 1
                tamano_t += item.stat().st_size
            except OSError:  # silencio: default
                pass
    return {
        "sections": secciones,
        "totals": {"notes": notas_t, "files": ficheros_t,
                   "sizeKB": round(tamano_t / 1024, 1)},
    }


def slug_de_etiqueta(etiqueta: str | None) -> str:
    if not etiqueta:
        return ""
    s = re.sub(r"[^\w\s-]", "", etiqueta.lower())
    s = re.sub(r"[\s_]+", "-", s)
    return re.sub(r"^-+|-+$", "", s)


# ── El servicio ──────────────────────────────────────────────────────────────

class ServicioSnapshot:
    def __init__(self, ctx: VaultContext) -> None:
        self._ctx = ctx
        self._repo = RepositorioDurabilidad(ctx)

    def crear(self, etiqueta: str | None = None) -> dict:
        """Copia el vault, sella el manifiesto y registra la copia.

        Devuelve el cuerpo del envelope sin los campos del ledger: quien decide
        cuántos ficheros escribió el kernel es el kernel, y lo añade el
        adaptador. Lo que sí sale de aquí es `files_copied`, que es el trabajo
        de esta operación y no lo veía nadie —`shutil` no pasa por el ledger, y
        un backup de 196 ficheros reportaba `written: 1` (AP-37).

        Si el vault vivo tiene la misma huella Merkle que el último snapshot
        (misma regla `merkle_algo`), no copia nada: declara `unchanged` con el
        nombre del backup vigente. El contrato declaraba idempotencia y cada
        corrida abría un directorio nuevo — dos copias idénticas por gesto del
        agente, y el C3 del auditor lo medía por hash (v41.12). A contenido
        nuevo le toca snapshot nuevo: el dedup solo cierra el caso «no cambió
        nada desde la última copia».
        """
        ilegibles: List[str] = []
        raiz_viva, _ = merkle_vivo(self._ctx.raiz, ilegibles=ilegibles)
        ultimo = (self._repo.registro_crudo().get("backups") or [None])[0]
        # T-2 (H-05): si hay ficheros ilegibles, la huella viva es incompleta y
        # queda prohibido declarar `unchanged` por deduplicación.
        if not ilegibles and ultimo and ultimo.get("name"):
            manifiesto_previo = (self._repo.ruta_de(ultimo["name"])
                                 / FICHERO_MANIFIESTO)
            try:
                previo = json.loads(
                    manifiesto_previo.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                previo = None
            if (isinstance(previo, dict)
                    and previo.get("merkle_algo") == MERKLE_ALGO
                    and previo.get("merkle_root") == raiz_viva):
                ruta_previa = self._repo.ruta_de(ultimo["name"])
                return {
                    "unchanged": True,
                    "name": ultimo["name"],
                    "path": str(ruta_previa.relative_to(
                        self._ctx.raiz)).replace("\\", "/") + "/",
                    "manifest": previo.get("vault", {}),
                    "merkle_root": raiz_viva,
                    "merkle_file_count": previo.get("merkle_file_count", 0),
                    "merkle_algo": MERKLE_ALGO,
                    "files_copied": 0,
                }

        slug = slug_de_etiqueta(etiqueta)
        marca = self._ctx.reloj.ahora().strftime("%Y-%m-%d-%H%M%S")
        nombre = f"vault-{marca}" + (f"-{slug}" if slug else "")
        ruta = self._repo.ruta_de(nombre)
        self._repo.raiz_backups.mkdir(parents=True, exist_ok=True)

        def _copiar_tolerante(src: str, dst: str) -> None:
            try:
                shutil.copy2(src, dst)
            except OSError:
                try:
                    rel = Path(src).relative_to(self._ctx.raiz).as_posix()
                except ValueError:
                    rel = str(src)
                ilegibles.append(rel)

        copiados = 0
        for item in self._ctx.raiz.iterdir():
            if item.name.startswith(".") or item.name in NO_COPIAR:
                continue
            destino = ruta / item.name
            if item.is_dir():
                shutil.copytree(
                    item,
                    destino,
                    dirs_exist_ok=True,
                    copy_function=_copiar_tolerante,
                )
                copiados += sum(1 for p in destino.rglob("*") if p.is_file())
            else:
                try:
                    shutil.copy2(item, destino)
                    copiados += 1
                except OSError:
                    ilegibles.append(item.relative_to(self._ctx.raiz).as_posix())

        datos = inventario(ruta)
        raiz, cuenta = merkle_de(ruta)
        ahora = self._ctx.reloj.marca()
        ilegibles_unicos = sorted(set(ilegibles))
        manifiesto_payload: dict = {
            "name": nombre, "label": slug, "createdAt": ahora, "vault": datos,
            "merkle_root": raiz, "merkle_file_count": cuenta,
            "merkle_algo": MERKLE_ALGO,
        }
        if ilegibles_unicos:
            manifiesto_payload["unreadable"] = ilegibles_unicos
        self._ctx.escritor.escribir_json(ruta / FICHERO_MANIFIESTO, manifiesto_payload)

        registro = self._repo.registro_crudo()
        registro.setdefault("backups", []).insert(0, Backup(
            name=nombre, label=slug, createdAt=ahora,
            noteCount=datos["totals"]["notes"], fileCount=datos["totals"]["files"],
            sizeKB=datos["totals"]["sizeKB"],
            sections=[s["folder"] for s in datos["sections"]],
        ).a_envelope())
        self._repo.guardar_registro(registro)

        salida: dict = {
            "name": nombre,
            "path": str(ruta.relative_to(self._ctx.raiz)).replace("\\", "/") + "/",
            "manifest": datos,
            "merkle_root": raiz,
            "merkle_file_count": cuenta,
            "merkle_algo": MERKLE_ALGO,
            "files_copied": copiados,
        }
        if ilegibles_unicos:
            salida["unreadable"] = ilegibles_unicos
        return salida

    def verificar(self, nombre: str) -> dict:
        """Recomputa la huella y la compara con la sellada.

        El algoritmo lo decide el manifiesto. Usar el instalado convertiría
        cada copia anterior en un falso positivo de corrupción: diría que el
        dato se estropeó cuando lo que cambió fue la regla.
        """
        try:
            ruta = self._repo.ruta_de(nombre)
        except ValueError:
            raise FalloDeDominio("BACKUP_NO_ENCONTRADO",
                                 f"Backup no encontrado: {nombre}") from None
        if not ruta.exists():
            raise FalloDeDominio("BACKUP_NO_ENCONTRADO",
                                 f"Backup no encontrado: {nombre}")

        manifiesto = ruta / FICHERO_MANIFIESTO
        if not manifiesto.exists():
            raise FalloDeDominio(
                "MANIFIESTO_AUSENTE",
                f"manifest {FICHERO_MANIFIESTO} no encontrado en el backup")
        try:
            datos = json.loads(manifiesto.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError) as e:
            raise FalloDeDominio("MANIFIESTO_ILEGIBLE",
                                 f"manifest no legible: {e}") from e

        sellada = datos.get("merkle_root")
        if not sellada:
            raise FalloDeDominio(
                "MANIFIESTO_SIN_HUELLA",
                "manifest no contiene merkle_root (backup pre-v29)")

        algo = datos.get("merkle_algo", 1)
        ilegibles: list[str] = []
        actual, cuenta = merkle_de(ruta, algo, ilegibles)
        omitidos_al_crear = [
            str(x) for x in (datos.get("unreadable") or [])
            if isinstance(x, str) and x
        ]
        ilegibles_totales = sorted(set(ilegibles) | set(omitidos_al_crear))
        intacto = actual == sellada and not ilegibles_totales
        if intacto:
            estado = "OK — backup integro"
        elif ilegibles:
            estado = "CORRUPTO — ficheros ilegibles: " + ", ".join(ilegibles)
        elif omitidos_al_crear:
            estado = (
                "INCOMPLETO — ficheros ilegibles al crear: "
                + ", ".join(omitidos_al_crear)
            )
        else:
            estado = "CORRUPTO — merkle_root no coincide"
        return {
            # `ok` dice si la verificación pudo caracterizar el backup como completo.
            # Con ficheros ilegibles —al crear o al verificar— la respuesta es
            # «no se pudo certificar integridad completa» (AP-51).
            "ok": not ilegibles_totales,
            "backup": nombre,
            "merkle_algo": algo,
            "intact": intacto,
            "incomplete": bool(omitidos_al_crear),
            "stored_merkle_root": sellada,
            "current_merkle_root": actual,
            "stored_file_count": datos.get("merkle_file_count"),
            "current_file_count": cuenta,
            "unreadable": ilegibles_totales,
            "status": estado,
        }


    def rotar(self, conservar: int, aplicar: bool = False) -> dict:
        """Deja solo las `conservar` copias más recientes del registro (G4).

        Sin `aplicar` es un ensayo: dice qué copias se borrarían y no toca nada.
        Solo entran las copias del registro; un directorio de `vault-backups/`
        que el registro no conoce no lo creó esta tool y no se borra. La copia
        más reciente se conserva siempre (`conservar >= 1`): es la que usa la
        deduplicación de `crear` y la que `vault_restore` ofrece primero.
        """
        if conservar < 1:
            raise ValueError("conservar debe ser 1 o más")
        registro = self._repo.registro_crudo()
        copias = [b for b in registro.get("backups", []) if isinstance(b, dict)]
        copias.sort(key=lambda b: str(b.get("createdAt") or ""), reverse=True)
        quedan, sobran = copias[:conservar], copias[conservar:]
        borrables: List[dict] = []
        omitidas: List[str] = []
        for copia in sobran:
            try:
                self._repo.ruta_de(str(copia.get("name") or ""))
            except ValueError:
                omitidas.append(str(copia.get("name")))
                quedan.append(copia)
                continue
            borrables.append(copia)
        if aplicar and borrables:
            for copia in borrables:
                ruta = self._repo.ruta_de(copia["name"])
                if ruta.exists():
                    shutil.rmtree(ruta)
            registro["backups"] = quedan
            self._repo.guardar_registro(registro)
        nombres = [c["name"] for c in borrables]
        return {
            "keep": conservar,
            "total": len(copias),
            "kept": [str(c.get("name")) for c in quedan],
            "applied": aplicar,
            ("removed" if aplicar else "would_remove"): nombres,
            "skipped_invalid_names": omitidas,
        }


__all__ = [
    "MERKLE_ALGO", "VOLATILES", "NO_COPIAR", "CARPETA_BACKUPS",
    "ServicioSnapshot", "merkle_de", "raiz_merkle", "inventario",
    "slug_de_etiqueta",
]
