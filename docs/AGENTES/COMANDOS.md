<!-- propiedad: CARLOS IVAN CM · revisión: manual · revisado: 2026-12-05 -->
# Comandos habituales

> Volver a [AGENTS.md](../../AGENTS.md). Aquí están los comandos completos y sus
> notas; el contrato raíz solo lleva los que se usan en cada sesión.

```bash
# Pre-commit hook — activa el cierre automático de drift (recomendado)
# Instalar (una vez): git config core.hooksPath .githooks
# Automáticamente ejecuta vault_fix_all antes de cada commit.

# Carril dev — cada commit en una rama de trabajo (docs/CARRILES.md).
# Los tests que alcanzan al cambio y las puertas rápidas. Si el cambio no tiene
# subconjunto honesto (kernel, conftest, pyproject, código sin mapa) el
# selector cae a la suite entera y dice por qué. Con --sin-suite no la lanza:
# sale con 3 y la suite queda como puerta pendiente del carril merge.
python scripts/vault_test_scope.py --changed --correr --sin-suite
python scripts/vault_gate.py --strict --nivel rapida

# Carril merge — antes de integrar en main: suite completa y todas las puertas.
# Cuatro workers y no `-n auto`, que mata a un worker (gw1) en la máquina de
# desarrollo. La serie queda para re-verificar un fallo que solo aparezca en
# paralelo (AP-44: un rojo de la corrida no es real hasta que la serie lo dice).
python -m pytest tests/ -q -n 4 --tb=short -p no:cacheprovider

# Para iterar: fuera los módulos que el perfil mide como lentos (los marca el
# conftest; `python -m vault.meta_toolkit.estandar.perfil_suite` los lista y
# `--refrescar` los vuelve a medir tras una corrida de merge). El carril `dev`
# ya los saca de su lista salvo el test que el cambio edita, y los nombra.
# NO sustituye a ningún carril.
python -m pytest tests/ -q -n 4 -m "not slow" --tb=short

# La casa de los vaults: donde viven, con su propio git
python scripts/vault_init.py --name mi-vault   # crea ~/.vault-master/mi-vault/ (Windows: %USERPROFILE%\.vault-master\mi-vault\)
python scripts/vault_init.py --list            # los vaults de la casa
# Todo vault nuevo nace versionado (casa o ruta personalizada): cada operación
# que escribe deja un commit en su repo, y volver a como estaba es volver a uno.
python scripts/vault_undo.py --commits         # las operaciones del vault
python scripts/vault_undo.py --to <sha> --force # el vault vuelve a ese commit
# La casa se cambia con VAULT_MASTER (lo publica `vault_entorno`).
# Un vault personalizado puede declararse en el repositorio original con un
# `.vault-path` en su raíz (lo escribe la persona; las tools solo lo leen) o
# por ruta con `vault_project --link <proyecto> --vault <ruta>`.

# Normas y marco de datos
python scripts/vault_norms.py --audit --root vault-sandbox   # audita el vault contra las normas
python scripts/vault_norms.py --check-framework              # guard anti-drift registro ↔ manifiesto
python scripts/vault_fundamentals.py --framework             # exporta el marco (JSON + MD)
python scripts/vault_fundamentals.py --matrix                # matriz concepto → métrica → tool

# Puertas en un clon recién hecho: `vault_gate` materializa el sandbox por su cuenta
# (`tests/sandbox_fixture.py --bootstrap`, lo mismo que hace la CI) si faltan los
# derivados gitignored de `vault-sandbox/00_System/`, y lo dice en `preparacion`.

# Catálogo MCP
python scripts/vault_mcp_catalog.py --check                  # falla si Python y JSON divergen
python scripts/vault_mcp_catalog.py --sync                   # regenera el JSON

# Presupuesto y variables de entorno (el registro canónico, con su help)
python scripts/vault_entorno.py --limites                    # tabla: default, valor actual, propósito
python scripts/vault_entorno.py --filtro timeout             # solo los presupuestos
python scripts/vault_entorno.py --json --filtro VAULT_ROOT   # para consumir

# Salud del vault de pruebas — sin `--root`: solo lo aceptan las tools que
# nombra la regla 1, y en este repo la autodetección ya resuelve `vault-sandbox/`.
# Para forzar otro destino, `VAULT_ROOT`.
python scripts/vault_audit.py                    # healthIndex + healthProfile por familia
python scripts/vault_quality_check.py --min-score 0.7
```
