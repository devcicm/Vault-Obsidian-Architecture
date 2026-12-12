<!-- propiedad: CARLOS IVAN CM · revisión: manual · revisado: 2026-12-05 -->
# Antes de cerrar un cambio

> Volver a [AGENTS.md](../../AGENTS.md). El detalle de cada puerta está en
> [../PUERTAS.md](../PUERTAS.md); los carriles, en [../CARRILES.md](../CARRILES.md).

**Qué se exige depende del carril, y cada carril bloquea una cosa distinta.** El
registro es `vault.meta_toolkit.estandar.carriles` y `docs/CARRILES.md` lo publica derivado:

- **`dev`**: un commit en una rama de trabajo. Bastan los tests que alcanzan al cambio
  y las puertas de nivel `rapida`, con un presupuesto de dos minutos. No se le pide al
  desarrollo lo que solo decide un release.
- **`merge`**: integrar una rama en `main`. Todas las puertas y la suite completa.
- **`release`**: publicar. Es `merge` más el producto construido: wheel, SBOM y recibos
  QG. Corre en la CI y no frena el desarrollo.

Verde en las puertas no es verde en la suite. Cuántas puertas hay, y en qué nivel está
cada una, lo dice el registro `PUERTAS`, no este documento. Escribir aquí el número lo
convierte en una cifra a mano, que es AP-47. Si el pre-commit hook está instalado,
ejecuta `vault_fix_all` y el ciclo de drift se cierra en cada commit sin intervención
manual.

- [ ] Hooks instalados: `git config core.hooksPath .githooks`
- [ ] Carril `dev` en cada commit de la rama:
      `python scripts/vault_test_scope.py --changed --correr --sin-suite` y
      `python scripts/vault_gate.py --strict --nivel rapida`.
- [ ] Carril `dev` en cada push (lo ejecuta `.githooks/pre-push`):
      la puerta rápida y los tests del alcance; si el alcance pide la suite
      entera, el hook la corre y avisa de que la puerta es `merge`.
- [ ] Carril `merge` antes de integrar en `main`: `python scripts/vault_gate.py --strict`
      → todas verdes, y `python -m pytest tests/ -q -n 4 --tb=short -p no:cacheprovider` en verde.
- [ ] Las dos, **en serie y no a la vez**. Las comparten el sandbox: `vault_toolkit_audit`
      copia `vault-sandbox/` por cada línea de ejemplo de cada tool del catálogo, y si la suite
      está escribiendo ahí en ese momento la auditoría ve estado transitorio y publica
      deuda nueva que no existe. Medido el 2026-10-23: `25/26` con `toolkit_audit` en
      rojo por `DEBT_WOULD_GROW` de `vault_fix_all`, y `26/26` al correrla sola cinco
      minutos después, sin tocar una línea. El verde que vale es el de la corrida
      aislada; el paralelismo es una comodidad de quien las lanza, no una propiedad
      del repo.
- [ ] `git diff --stat vault-obsidian-architecture.md` sin borrados netos de contenido.
- [ ] Si tocaste una versión: banner del manifiesto, tabla de versiones, entrada de
      changelog con hash real, badge del `README.md` y `version` de `pyproject.toml`.
- [ ] Si añadiste una norma o un id de registro: guard + test que fallen cuando falte.

El checklist completo y el porqué de cada puerta viven en
[../PUERTAS.md](../PUERTAS.md). Se regenera con
`python scripts/vault_gate.py --fix-doc`; `--check-doc` falla si diverge y exige que
`AGENTS.md` conserve el enlace.
