# Camino de hotfix: corregir una versión ya publicada

> **Origen:** hueco D2 de [`docs/sdd/gaps.md`](sdd/gaps.md), cerrado el 2026-11-30.
> Este documento no crea ninguna regla nueva. Ordena las que ya existen para el caso de un defecto en una versión ya etiquetada.

## Cuándo aplica

Aplica cuando una versión publicada (tag `v*`) tiene un defecto que no puede esperar a la siguiente versión de `main`.

Si el defecto puede esperar, no es un hotfix: se corrige en una rama de trabajo normal y entra por el carril `merge` (ver [CARRILES.md](CARRILES.md)).

## Qué no cambia

- **Las puertas.** Un hotfix pasa los mismos carriles que cualquier cambio. No existe un carril reducido para correr más rápido.
- **La autorización.** Publicar es un acto del propietario (DEC-06). El workflow [`release.yml`](../.github/workflows/release.yml) no publica nada en estos casos:
  - el tag no contiene el `product_sha` de [`audits/fase2/CANDIDATO-RELEASE.yaml`](../audits/fase2/CANDIDATO-RELEASE.yaml);
  - `release_authorized` no es `true`;
  - la versión del tag no coincide con la de `pyproject.toml`.
- **La clase del cambio.** Un hotfix es un FIX y se queda en eso. No se aprovecha para un refactor ni para una feature (protocolo Teseo: no mezclar objetivos).

## Pasos

1. **Reproducir.** Escribir primero el test que falla con el defecto, sobre una copia o un `vault-sandbox/`, nunca sobre un vault real.
2. **Rama.** Crear `hotfix/<versión-nueva>` desde el tag publicado, no desde `main`:
   ```bash
   git switch -c hotfix/41.27 v41.26
   ```
   Así el hotfix no arrastra lo que `main` acumuló después del tag.
3. **Corregir.** Hacer el cambio mínimo. Si toca un derivado, regenerarlo con `python scripts/vault_fix_all.py`.
4. **Carril `dev`.**
   - `python scripts/vault_test_scope.py --changed --correr --sin-suite`
   - `python scripts/vault_gate.py --strict --nivel rapida`
5. **Carril `merge`.** Es obligatorio antes de etiquetar. Correr en serie:
   - `python scripts/vault_gate.py --strict`
   - `python -m pytest tests/ -q -n 4 --tb=short -p no:cacheprovider`
6. **Versión y changelog.**
   - Subir la versión en `pyproject.toml`.
   - Añadir la entrada del changelog en `vault-obsidian-architecture.md`.
   - Comprobar el changelog con `python scripts/vault_changelog_check.py --check --strict`.
7. **Candidato.** Actualizar `audits/fase2/CANDIDATO-RELEASE.yaml` con el `product_sha` del hotfix y conservar el manifiesto anterior, como hacen las rondas previas (no-derogación). Solo el propietario pone `release_authorized: true`.
8. **Publicar.** El propietario sube el tag (`git tag v41.27` y luego `git push origin v41.27`). El workflow hace el resto.
9. **Devolver a `main`.** Integrar la rama del hotfix en `main` por el carril `merge` habitual. Así la corrección no se pierde en la siguiente versión, y el test del paso 1 queda en la suite.

## Sin verificar

- `tests/test_manifiesto_candidato.py` y el manifiesto declaran `rama: main`. No se ha medido si un candidato cuyo `product_sha` vive en una rama `hotfix/*` pasa esa validación.
- Si no la pasa, hay dos salidas:
  - integrar el hotfix en `main` antes de etiquetar, con lo que el paso 9 pasa a ir antes del 7;
  - o ampliar la validación con un ADR.
- La decisión es del propietario.
