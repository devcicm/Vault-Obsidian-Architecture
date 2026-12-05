"""Catálogo único del estado que el toolkit guarda en `00_System/` (G-08).

Hasta 2026-11-29 nada declaraba, por fichero, si era fuente de verdad o
derivado, si iba a git y cómo se reconstruía. Por eso `IGNORADOS_EN_GIT`
(`vault/kernel/vcs.py`) justificaba que todo JSON era *«derivado o andamiaje»*
cuando no lo era: `.flags.jsonl`, `inmutable.json` o `reglas.json` no salen de
ninguna nota, y un clon del vault los perdía (G-07, `docs/AUDITORIA-DE-GOBIERNO.md`).

Cada clave es la **primera componente** de una ruta bajo `00_System/` (un
fichero o una carpeta). El catálogo **no repite el dueño**: lo deriva
`vault_arch.duenos_de_sistema()` de los `repositorio.py` y de
`SUBRUTAS_DE_SISTEMA_SIN_REPOSITORIO`, y copiarlo aquí sería AP-05.

Naturalezas:

- `memoria`: fuente de verdad que no se reconstruye desde las notas. Va a git
  (decisión del mantenedor, 2026-11-29) salvo que lleve rutas locales o secretos.
- `derivado`: se regenera con `reconstruye`. No va a git, salvo los `.md`, que
  la regla `!*.md` versiona igual.
- `efimero`: estado de una sesión o de una operación en curso. No va a git.
- `local`: lleva rutas de la máquina o credenciales. No va a git nunca.

Todo `00_System/` va al backup (`vault/durabilidad/snapshot.py` solo excluye
`vault-backups/` y el sandbox). La puerta es `tests/test_estado_del_vault.py`:
falla si el código nombra un `00_System/<x>` que no está aquí.

Sin imports fuera de `typing`: lo leen `vcs` (kernel) y las puertas.
"""

from typing import Any, Dict, List, Tuple

CARPETA = "00_System"

#: clave → {naturaleza, git, reconstruye[, negaciones]}. `git` es la política
#: efectiva; `negaciones` las rutas exactas que viajan de una carpeta.
ESTADO_DEL_VAULT: Dict[str, Dict[str, Any]] = {
    # ── memoria: va a git ────────────────────────────────────────────────
    ".change-log.json": {"naturaleza": "memoria", "git": True,
                         "reconstruye": "no: registro de cambios SP-01"},
    ".change-log.jsonl": {"naturaleza": "memoria", "git": True,
                          "reconstruye": "no: registro de cambios SP-01"},
    ".flags.jsonl": {"naturaleza": "memoria", "git": True,
                     "reconstruye": "no: señales del ejecutor SP-05"},
    ".review-ledger.jsonl": {"naturaleza": "memoria", "git": True,
                             "reconstruye": "no: rondas de revisión de código (RSC-2)"},
    "inmutable.json": {"naturaleza": "memoria", "git": True,
                       "reconstruye": "no: política de inmutabilidad (AP-75)"},
    "reglas.json": {"naturaleza": "memoria", "git": True,
                    "reconstruye": "no: reglas del vault declaradas por su dueño"},
    "access-policy.json": {"naturaleza": "memoria", "git": True,
                           "reconstruye": "no: política de acceso S-08 (identifica por vault_id, sin rutas)"},
    "propagation-queue.json": {"naturaleza": "memoria", "git": True,
                               "reconstruye": "no: impacto pendiente de propagar"},
    "tag-registry.json": {"naturaleza": "memoria", "git": True,
                          "reconstruye": "no: vocabulario de etiquetas declarado"},
    "code-tag-registry.json": {"naturaleza": "memoria", "git": True,
                               "reconstruye": "no: etiquetas de código custom (@norm)"},
    "custom-folders.json": {"naturaleza": "memoria", "git": True,
                            "reconstruye": "no: carpetas propias declaradas"},
    "secciones.json": {"naturaleza": "memoria", "git": True,
                       "reconstruye": "no: secciones propias (vault_section)"},
    "spec-memory.json": {"naturaleza": "memoria", "git": True,
                         "reconstruye": "vault_spec_memory, pero guarda veredictos que viajan"},
    "norm-registry.json": {"naturaleza": "memoria", "git": True,
                           "reconstruye": "vault_norms --rebuild; viaja para que el clon audite igual"},
    "standard-version.json": {"naturaleza": "memoria", "git": True,
                              "reconstruye": "no: versión del estándar del vault (vault_standard_upgrade)"},
    "vault-ontology.json": {"naturaleza": "memoria", "git": True,
                            "reconstruye": "vault_init la siembra; su dueño la edita"},
    "insights-identidad.json": {"naturaleza": "memoria", "git": True,
                                "reconstruye": "no: vault_id (UUID), sin rutas"},
    "identity.md": {"naturaleza": "memoria", "git": True,
                    "reconstruye": "no: identidad del vault (regla !*.md)"},
    "move-log.json": {"naturaleza": "memoria", "git": True,
                      "reconstruye": "no: bitácora de movimientos congelada (los nuevos van al change-log)"},
    # Carpeta: lo que viaja es su fichero, no la carpeta (`*` ignora ficheros
    # a cualquier profundidad), así que declara la negación exacta.
    "vocabulary": {"naturaleza": "memoria", "git": True,
                   "negaciones": ["vocabulary/tag-ledger.json"],
                   "reconstruye": "no: bitácora de etiquetas cuando 19_Audits está deshabilitada"},
    # ── derivado: se regenera ────────────────────────────────────────────
    "tool-spec.json": {"naturaleza": "derivado", "git": False,
                       "reconstruye": "vault_manifest --bootstrap"},
    "tools-manifest.json": {"naturaleza": "derivado", "git": False,
                            "reconstruye": "vault_manifest"},
    "tool-contracts.json": {"naturaleza": "derivado", "git": False,
                            "reconstruye": "vault_compact_contracts"},
    "quality-index.json": {"naturaleza": "derivado", "git": False,
                           "reconstruye": "vault_audit"},
    "tags-index.json": {"naturaleza": "derivado", "git": False,
                        "reconstruye": "vault_tags"},
    "data-fundamentals.json": {"naturaleza": "derivado", "git": False,
                               "reconstruye": "vault_fundamentals"},
    "data-framework.json": {"naturaleza": "derivado", "git": False,
                            "reconstruye": "vault_fundamentals --framework"},
    "project-registry.json": {"naturaleza": "derivado", "git": False,
                              "reconstruye": "vault_project --rebuild"},
    "token-usage.json": {"naturaleza": "derivado", "git": False,
                         "reconstruye": "vault_token_counter"},
    "change-log.md": {"naturaleza": "derivado", "git": True,
                      "reconstruye": "vault_change_log (versionado por la regla !*.md)"},
    "change-log-archivo": {"naturaleza": "derivado", "git": True,
                           "reconstruye": "vault_change_log (filas rotadas de change-log.md; regla !*.md)"},
    "vault-hub.md": {"naturaleza": "derivado", "git": True,
                     "reconstruye": "vault_init / vault_reindex (regla !*.md)"},
    "vault-commands.md": {"naturaleza": "derivado", "git": True,
                          "reconstruye": "vault_init (regla !*.md)"},
    "tool-contracts.md": {"naturaleza": "derivado", "git": True,
                          "reconstruye": "vault_compact_contracts (regla !*.md)"},
    "rules.md": {"naturaleza": "derivado", "git": True,
                 "reconstruye": "vault_init (regla !*.md)"},
    "scripts-README.md": {"naturaleza": "derivado", "git": True,
                          "reconstruye": "vault_init (regla !*.md)"},
    "data-framework.md": {"naturaleza": "derivado", "git": True,
                          "reconstruye": "vault_fundamentals --framework (regla !*.md)"},
    "data-fundamentals.md": {"naturaleza": "derivado", "git": True,
                             "reconstruye": "vault_fundamentals (regla !*.md)"},
    "skills": {"naturaleza": "derivado", "git": True,
               "reconstruye": "vault_sdd_init copia las skills (regla !*.md)"},
    # ── efímero: estado de sesión u operación ────────────────────────────
    ".tool-trace.json": {"naturaleza": "efimero", "git": False,
                         "reconstruye": "no hace falta: observabilidad best-effort"},
    "errors-trace.jsonl": {"naturaleza": "efimero", "git": False,
                           "reconstruye": "no hace falta: traza append-only (D3-A)"},
    "errors-trace.jsonl": {"naturaleza": "efimero", "git": False,
                           "reconstruye": "no hace falta: traza append-only (D3-A)"},
    ".tool-tokens.json": {"naturaleza": "efimero", "git": False,
                          "reconstruye": "no hace falta: contador de tokens"},
    "scanner-degraded.jsonl": {"naturaleza": "efimero", "git": False,
                               "reconstruye": "no hace falta: aviso del escáner degradado"},
    ".voice-counter": {"naturaleza": "efimero", "git": False,
                       "reconstruye": "no hace falta: rotación de la voz"},
    "ronda-activa.json": {"naturaleza": "efimero", "git": False,
                          "reconstruye": "no: ronda abierta en esta máquina"},
    ".session-snapshot.json": {"naturaleza": "efimero", "git": False,
                               "reconstruye": "no: instantánea de inicio de sesión"},
    ".active-session.json": {"naturaleza": "efimero", "git": False,
                             "reconstruye": "no: sesión abierta en esta máquina"},
    "delta-snapshot.json": {"naturaleza": "efimero", "git": False,
                            "reconstruye": "vault_delta --snapshot (SP-03)"},
    ".checkpoints.jsonl": {"naturaleza": "efimero", "git": False,
                           "reconstruye": "no: checkpoints de una ejecución durable"},
    "context-offload": {"naturaleza": "efimero", "git": False,
                        "reconstruye": "no hace falta: punteros de contexto descargado"},
    ".graph-fixes": {"naturaleza": "efimero", "git": False,
                     "reconstruye": "no: copia previa de cada vault_graph_fix"},
    "vault_context.json": {"naturaleza": "efimero", "git": False,
                           "reconstruye": "vault_mcp_context"},
    # ── local: rutas o secretos de la máquina ────────────────────────────
    ".local": {"naturaleza": "local", "git": False,
               "reconstruye": "vault_project --link (rutas de esta máquina)"},
    "token-usage": {"naturaleza": "local", "git": False,
                    "reconstruye": "no: credencial del servicio de tokens (SP-04)"},
    ".trash": {"naturaleza": "local", "git": False,
               "reconstruye": "no: papelera de vault_delete / vault_move"},
}

#: Memoria que vive fuera de `00_System/` y tampoco se reconstruye.
MEMORIA_FUERA_DE_SISTEMA: Tuple[str, ...] = (
    "20_Quarantine/.quarantine-ledger.json",
    "19_Audits/vocabulary/tag-ledger.json",
)

NATURALEZAS = ("memoria", "derivado", "efimero", "local")


def negaciones_de_git() -> List[str]:
    """Las líneas `!ruta` del `.gitignore` para la memoria que no es `.md`.

    La política del vault ignora todo (`*`) y re-incluye `*.md`; lo que tiene
    que viajar y no es nota necesita su negación explícita.
    """
    lineas = [f"!{CARPETA}/{ruta}" for clave, e in ESTADO_DEL_VAULT.items()
              if e["git"] and not clave.endswith(".md") and clave != "skills"
              for ruta in e.get("negaciones", [clave])]
    return lineas + [f"!{ruta}" for ruta in MEMORIA_FUERA_DE_SISTEMA]
