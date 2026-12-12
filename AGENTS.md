# AGENTS.md — instrucciones para agentes en este repo

> **En corto, para un agente:**
> - Esto es el **estándar** (spec + toolkit) que define cómo se construyen los vaults; no es un vault.
> - Antes de cerrar un cambio, el carril `dev`: `python scripts/vault_test_scope.py --changed --correr --sin-suite`
>   y `python scripts/vault_gate.py --strict --nivel rapida`. Salida 3 = pide la suite entera: queda para `merge`.
> - Las decisiones viven en `docs/adr/`; el porqué de cada norma, en `normas/<código>/porque.md`.
> - Todo lo que se ejecuta va contra `vault-sandbox/`, nunca contra la raíz del repo ni un vault real.
> - Lo derivado no se edita a mano: se regenera con su dueño.
> - **Mapa para agentes:** [CLAUDE.md](CLAUDE.md) · [docs/AGENTES/README.md](docs/AGENTES/README.md) · [docs/architecture/MAPA-CAPAS.md](docs/architecture/MAPA-CAPAS.md) · [docs/BLUEPRINT.md](docs/BLUEPRINT.md) · [docs/ARQUITECTURA.md](docs/ARQUITECTURA.md) · [agent/skills/](agent/skills/).

Este repositorio **no es un vault**: es el **estándar** que define cómo se construyen los
vaults. Es spec + toolkit. Confundir ambas cosas es el error más caro que se puede cometer aquí.

---

## Qué contiene

| Ruta | Qué es |
|---|---|
| `vault-obsidian-architecture.md` | **El manifiesto.** Representación pública del estándar (~13.000 líneas). Fuente normativa. |
| `scripts/*.py` | ~176 scripts, 132 tools activas en 37 grupos. Sin dependencias fuera de stdlib + PyYAML. |
| `scripts/README.md` | Referencia de tools por grupo, con ejemplos de CLI. |
| `tests/` | Suite pytest (9428 tests). Toda norma con guard debe tener test. |
| `normas/` | Normas como paquete (`norma.py`, `porque.md`, `guard.py`, `heal.py`, `test_*.py`); las carga `vault_norms_catalog`. |
| `cli/` · `mcp/nodejs/` | CLI consolidada + `safety.py`; servidor MCP y `tools-catalog.json` sincronizado. |
| `vault-sandbox/` | **Único** vault de pruebas del repo. Todo runtime va aquí. |
| `docs/` | SDD, skills y los modos agénticos de sanación, onboarding y orquestación. Allí *nada se borra*; aquí, **nada se inventa**. |

---

## Reglas no negociables

1. **`vault-sandbox/` para cualquier ejecución.** Ninguna tool se ejecuta contra la raíz del repo ni contra vaults reales del usuario. `--root` solo lo aceptan `vault_norms`, `vault_graph_fix`, `vault_graph_inspect` y `vault_section_index` (escritura) y `vault_foreign_check` y `vault_fuente_unica` (lectura de contraste). El resto autodetecta `vault-sandbox/`; fuerza con `VAULT_ROOT` y falla con `VAULT_STRICT_ROOT=1`.
2. **No-derogación.** No se elimina ninguna tool, grupo, norma ni sección del manifiesto. Lo reemplazado se anota `superseded_by:` conservando su contrato. Si algo parece obsoleto, anótalo — no lo borres.
3. **Registro canónico primero, doc después.** Registro en código → doc derivada → guard que falla si divergen → test. Documentar sin código ejecutable es el fallo histórico que el estándar ya cometió.
4. **Ciclo obligatorio ante un síntoma:** `síntoma → norma (AP/PAT/SP/CN) → guard + audit + heal → test`. Una corrección puntual sin norma que la sostenga se vuelve a romper.
5. **Enforcement real.** Ninguna norma nueva puede tener enforcement `manual`; debe ser `guard`, `audit`, `guard+audit` o `recommended`, y el catálogo lo verifica.
6. **Escrituras atómicas y contenidas (AP-36).** Todo side-effect vive DENTRO del vault; rutas derivadas de `vault_io.get_vault_root()`, nunca de `__file__` ni del CWD.
7. **Verificar con el criterio del consumidor, no con el propio (AP-44).** Wikilinks por nombre de fichero y `aliases:` —nunca `title:`—, frontmatter con `yaml.safe_load`; toda medida nueva se contrasta contra un vault ajeno.
8. **No propagar tools a otros repos** salvo petición explícita. Los vaults consumidores se sincronizan por decisión del usuario.

El porqué y los ejemplos de cada regla: [docs/AGENTES/REGLAS.md](docs/AGENTES/REGLAS.md).

---

## El servicio

**Dar a un agente LLM memoria documental persistente, auditable y gobernada sobre markdown
plano**, sin base de datos, sin embeddings y sin servicio externo. Tres capacidades:
escritura → gobernanza, consulta → contexto y gobernanza del estándar. El registro manda:
`scripts/vault_servicio.py`. Detalle: [docs/AGENTES/SERVICIO.md](docs/AGENTES/SERVICIO.md).

---

## Fuentes únicas de verdad

Si necesitas un dato canónico, léelo del registro — no lo redefinas ni lo copies. La tabla
completa está en [docs/AGENTES/FUENTES.md](docs/AGENTES/FUENTES.md); el inventario de
conteos y registros, en [docs/MAPA-CONTEOS-Y-REGISTROS.md](docs/MAPA-CONTEOS-Y-REGISTROS.md).
Decisiones de arquitectura: `docs/adr/NNNN-*.md`; un comentario que cita un ADR apunta a
uno que existe (AP-72, `vault_doc_sync --check`).

---

## Comandos habituales

```bash
# Carril dev — cada commit en una rama de trabajo.
python scripts/vault_test_scope.py --changed --correr --sin-suite
python scripts/vault_gate.py --strict --nivel rapida

# Carril merge — antes de integrar en main: puertas y suite completa, en serie.
python scripts/vault_gate.py --strict
python -m pytest tests/ -q -n 4 --tb=short -p no:cacheprovider

# Salud del vault de pruebas (sin --root: la autodetección resuelve vault-sandbox/).
python scripts/vault_audit.py
python scripts/vault_quality_check.py --min-score 0.7
```

Comandos completos, instalación del hook y la casa de los vaults:
[docs/AGENTES/COMANDOS.md](docs/AGENTES/COMANDOS.md).

---

## Antes de cerrar un cambio

- [ ] Hooks instalados: `git config core.hooksPath .githooks` (`pre-commit` cierra el drift; `pre-push` corre el carril dev).
- [ ] Carril `dev` en cada commit: tests del alcance + puertas `rapida`.
- [ ] Carril `merge` antes de `main`: `vault_gate --strict` y suite completa **en serie**.
- [ ] Sin borrados netos en `vault-obsidian-architecture.md`.
- [ ] Si tocaste versión: banner, tabla, changelog con hash real, badge y `pyproject.toml`.
- [ ] Si añadiste norma o id: guard + test que fallen cuando falte.

Detalle por carril: [docs/AGENTES/CIERRE.md](docs/AGENTES/CIERRE.md) ·
[gates](docs/PUERTAS.md) · [carriles](docs/CARRILES.md).

---

## Tres trampas que no caben en un campo

1. **Un guard verde dice menos de lo que parece.** Cada uno declara su alcance; el grep descarta, no confirma.
2. **Una cobertura se salda nombrando la norma en la función que la cumple**, no ampliando la baseline.
3. **Lo derivado no se edita a mano y una deuda saldada no se borra:** pasa a `saldada` con la versión que la cerró.

Baselines, falsos positivos por clase y regla 7 en práctica:
[docs/AGENTES/TRAMPAS.md](docs/AGENTES/TRAMPAS.md).
