"""Retener sin borrar (`20_Quarantine/`).

La cuarentena existe porque **la alternativa a retener no es limpiar: es
borrar**. Una nota sin sección determinable, o cuyo contenido disparó el
pre-vuelo anti-poisoning, necesita salir del camino sin desaparecer. Sin un
sitio donde ponerla, la única salida operativa es `rm`, y eso contradice la
política de no-derogación del estándar.

Tres propiedades la hacen segura, y las tres son invariantes de este módulo, no
recordatorios en un script:

  - **La nota se mueve, no se copia.** Dos copias de una nota dudosa es peor que
    una: la que queda fuera se sigue leyendo como contexto válido.
  - **El origen se guarda siempre**, y viaja dentro de la nota además de en el
    ledger. Si el ledger se pierde, la nota sigue sabiendo de dónde salió.
  - **La razón es obligatoria.** Es lo que permite que otra sesión decida sin
    repetir el análisis que llevó a retenerla.
"""

from __future__ import annotations

import json
import uuid
from pathlib import Path

from ..kernel.contexto import VaultContext
from ..kernel.frontmatter_escritura import Frontmatter

CARPETA = "20_Quarantine"
FICHERO_LEDGER = ".quarantine-ledger.json"

#: Categorías = subcarpetas registradas en `vault_registry.SUBFOLDERS`. La razón
#: por la que se retiene determina quién puede sacarla: un duplicado lo resuelve
#: `vault_merge`, un contenido sospechoso exige revisión humana.
CATEGORIAS = ["unclassified", "suspicious", "duplicates"]


def _serializar_frontmatter(fm: dict) -> str:
    """El bloque de una nota que entra o sale de cuarentena (AP-46).

    Escribía cada `str` crudo tras `k: `, así que un título que la nota
    original guardaba citado —`"a: b #c"`— salía como `title: a: b #c`: YAML
    inválido, y la nota retenida perdía el frontmatter entero; al devolverla,
    lo perdía también en su sitio. El dueño cita lo que hace falta y deja los
    instantes crudos, que es como los escribió quien creó la nota.
    """
    bloque = Frontmatter()
    for k, v in fm.items():
        bloque.set(k, v)
    return bloque.render()


class ServicioCuarentena:
    def __init__(self, ctx: VaultContext, partir_frontmatter=None) -> None:
        self._ctx = ctx
        # El parseo de frontmatter es del kernel (`vault_lib`) y se inyecta:
        # el dominio no debe saber si viene de un regex o de PyYAML, y así el
        # test puede ejercer las reglas de retención sin arrastrar el parser.
        self._partir = partir_frontmatter

    # ── Rutas y ledger ───────────────────────────────────────────────────────

    @property
    def carpeta(self) -> Path:
        return self._ctx.ruta(CARPETA)

    @property
    def fichero_ledger(self) -> Path:
        return self._ctx.ruta(CARPETA, FICHERO_LEDGER)

    def _leer_ledger(self) -> dict:
        try:
            datos = json.loads(self.fichero_ledger.read_text(encoding="utf-8"))
        except (FileNotFoundError, NotADirectoryError, json.JSONDecodeError, OSError):
            return {"entries": []}
        if not isinstance(datos.get("entries"), list):
            return {"entries": []}
        return datos

    def _guardar_ledger(self, datos: dict) -> None:
        self.carpeta.mkdir(parents=True, exist_ok=True)
        if self.fichero_ledger.exists():
            try:
                json.loads(self.fichero_ledger.read_text(encoding="utf-8-sig"))
            except (json.JSONDecodeError, UnicodeDecodeError):
                from ..kernel.escritura import apartar_ilegible

                apartar_ilegible(self.fichero_ledger)
        self._ctx.escritor.escribir_json(self.fichero_ledger, datos)

    def _relativa(self, ruta: Path) -> str:
        return str(ruta.relative_to(self._ctx.raiz)).replace("\\", "/")

    # ── Retener ──────────────────────────────────────────────────────────────

    def retener(self, ruta: str, razon: str, categoria: str = "unclassified",
                agente: str = "", conservar_bytes: bool = False) -> dict:
        """Retain `ruta` in quarantine.

        `conservar_bytes` moves the file untouched: the origin and the reason
        live only in the ledger (`bytes_preserved: true`), and `devolver`
        moves it back the same way. It is the trash of `vault_delete
        --trash-only`, which at base was a plain move: re-serializing the
        frontmatter there dropped comments, reshaped maps and block scalars
        and rewrote instants, and a byte that is not UTF-8 was replaced.
        Without it the origin also travels inside the note, as always.
        """
        if categoria not in CATEGORIAS:
            return {"ok": False, "error_code": "INVALID_CATEGORY",
                    "error": f"category '{categoria}' no válida. Usa: {CATEGORIAS}"}
        if not (razon or "").strip():
            return {
                "ok": False, "error_code": "EMPTY_REASON",
                "error": ("La razón es obligatoria: sin ella, quien encuentre la "
                          "nota tiene que repetir el análisis que llevó a retenerla"),
            }
        if not agente:
            return {"ok": False, "error_code": "missing_agent", "norm_code": "AP-16",
                    "error": "missing_agent",
                    "message": "AP-16: usa --agent <nombre> o exporta VAULT_AGENT."}

        try:
            origen = self._ctx.ruta(*Path(ruta).parts)
        except ValueError as exc:
            return {"ok": False, "error_code": "INVALID_PATH", "error": str(exc)}

        if not origen.is_file():
            return {"ok": False, "error_code": "NOT_FOUND",
                    "error": f"No existe la nota: {ruta}"}

        rel_origen = self._relativa(origen)
        if rel_origen.startswith(f"{CARPETA}/"):
            return {"ok": True, "action": "noop", "written": 0, "path": rel_origen,
                    "message": "Ya estaba en cuarentena"}

        destino = self.carpeta / categoria / origen.name
        # Colisión de nombres: dos notas distintas con el mismo nombre se
        # pisarían, y perder la primera al retener la segunda es exactamente el
        # borrado que la cuarentena existe para evitar.
        if destino.exists():
            destino = destino.with_name(f"{destino.stem}-{uuid.uuid4().hex[:8]}.md")

        ahora = self._ctx.reloj.marca()
        if conservar_bytes:
            # Moved, not copied, and not rewritten: the bytes are the owner's.
            destino.parent.mkdir(parents=True, exist_ok=True)
            origen.replace(destino)
            return self._anotar(rel_origen, destino, categoria, razon, agente, ahora,
                                bytes_preserved=True)
        fm, cuerpo = self._partir(origen.read_text(encoding="utf-8", errors="replace"))
        fm["quarantine_origin"] = rel_origen
        fm["quarantine_reason"] = razon.strip()
        fm["quarantine_category"] = categoria
        fm["quarantine_at"] = ahora
        fm["quarantine_by"] = agente
        # No se toca `status`: el estado de la nota no cambió por estar
        # retenida, y sobrescribirlo destruiría el dato que quizá haga falta
        # para clasificarla.

        self._ctx.escritor.escribir(
            destino, _serializar_frontmatter(fm) + "\n\n" + cuerpo.lstrip("\n")
        )
        # Se mueve: dejar la original en su sitio significa que se sigue leyendo
        # como contexto válido, que es justo lo que se quería impedir.
        origen.unlink()

        return self._anotar(rel_origen, destino, categoria, razon, agente, ahora)

    def _anotar(self, rel_origen: str, destino: Path, categoria: str, razon: str,
                agente: str, ahora: str, bytes_preserved: bool = False) -> dict:
        """The ledger entry of a retention: one shape for both modes."""
        rel_destino = self._relativa(destino)
        entrada = {
            "origin": rel_origen, "path": rel_destino, "category": categoria,
            "reason": razon.strip(), "agent": agente, "at": ahora, "restored": False,
        }
        if bytes_preserved:
            entrada["bytes_preserved"] = True
        ledger = self._leer_ledger()
        ledger["entries"].append(entrada)
        self._guardar_ledger(ledger)

        return {"action": "quarantined", "path": rel_destino,
                "origin": rel_origen, "category": categoria}

    # ── Devolver ─────────────────────────────────────────────────────────────

    def devolver(self, ruta: str, agente: str = "") -> dict:
        """Sin esto, la cuarentena es una papelera con otro nombre."""
        ledger = self._leer_ledger()
        rel = str(ruta).replace("\\", "/")

        entrada = next((e for e in reversed(ledger["entries"])
                        if e["path"] == rel and not e["restored"]), None)
        if entrada is None:
            # La ruta de origen también identifica la retención: `--list`
            # enseña las dos y `vault_delete --trash-only` devuelve la de
            # origen, que respondía NOT_QUARANTINED (H-BX-5, 2026-11-30).
            # Solo si es inequívoca: dos retenciones vivas del mismo origen
            # no se resuelven eligiendo una.
            por_origen = [e for e in ledger["entries"]
                          if e.get("origin") == rel and not e["restored"]]
            if len(por_origen) > 1:
                return {"ok": False, "error_code": "INVALID_INPUT",
                        "error": (f"'{rel}' tiene {len(por_origen)} retenciones sin restaurar; "
                                  f"indica la ruta en cuarentena: "
                                  f"{[e['path'] for e in por_origen]}")}
            if por_origen:
                entrada = por_origen[0]
                rel = entrada["path"]
        if entrada is None:
            return {"ok": False, "error_code": "NOT_QUARANTINED",
                    "error": f"'{rel}' no consta como retenida y sin restaurar"}

        try:
            actual = self._ctx.ruta(*Path(rel).parts)
            destino = self._ctx.ruta(*Path(entrada["origin"]).parts)
        except ValueError as exc:
            return {"ok": False, "error_code": "INVALID_PATH", "error": str(exc)}

        if not actual.is_file():
            return {"ok": False, "error_code": "NOT_FOUND", "error": f"No existe: {rel}"}
        if destino.exists():
            return {
                "ok": False, "error_code": "ORIGIN_OCCUPIED",
                "error": (f"El origen '{entrada['origin']}' ya está ocupado. "
                          f"Restaurar encima sobrescribiría una nota existente."),
            }

        if entrada.get("bytes_preserved"):
            # Retained untouched (the trash): it goes back untouched.
            destino.parent.mkdir(parents=True, exist_ok=True)
            actual.replace(destino)
            return self._marcar_devuelta(ledger, entrada, rel, agente)

        fm, cuerpo = self._partir(actual.read_text(encoding="utf-8", errors="replace"))
        # Los campos de cuarentena se van con ella: el paso por cuarentena queda
        # en el ledger, que es append-only, no incrustado en la nota devuelta.
        for k in [k for k in fm if k.startswith("quarantine_")]:
            fm.pop(k)

        self._ctx.escritor.escribir(
            destino, _serializar_frontmatter(fm) + "\n\n" + cuerpo.lstrip("\n")
        )
        actual.unlink()
        return self._marcar_devuelta(ledger, entrada, rel, agente)

    def _marcar_devuelta(self, ledger: dict, entrada: dict, rel: str, agente: str) -> dict:
        entrada["restored"] = True
        entrada["restored_at"] = self._ctx.reloj.marca()
        entrada["restored_by"] = agente or "unknown"
        self._guardar_ledger(ledger)

        return {"action": "restored", "path": entrada["origin"], "from": rel}

    # ── Consultar ────────────────────────────────────────────────────────────

    def listar(self, categoria: str | None = None) -> dict:
        entradas = self._leer_ledger()["entries"]
        retenidas = [e for e in entradas
                     if not e["restored"] and (categoria is None
                                               or e["category"] == categoria)]
        return {
            "ok": True,
            "count": len(retenidas),
            "restored_total": sum(1 for e in entradas if e["restored"]),
            "entries": retenidas,
        }


__all__ = ["CARPETA", "FICHERO_LEDGER", "CATEGORIAS", "ServicioCuarentena"]
