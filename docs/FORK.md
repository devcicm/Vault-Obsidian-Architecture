# Adaptar el estándar: extender antes que hacer un fork

<!-- propiedad: CARLOS IVAN CM · revisión: manual -->

Esta guía es para quien necesita que el estándar haga algo distinto en su
proyecto. Cierra el hueco G2 de [`docs/sdd/gaps.md`](sdd/gaps.md).

Un fork que se modifica deja de recibir las correcciones del estándar: cada
versión nueva hay que fusionarla a mano. Por eso el orden es: primero
extender, y solo si no alcanza, hacer un fork.

## 1. Lo que se puede cambiar sin fork

Todo esto vive **dentro del vault**, así que una actualización del toolkit no
lo pisa.

| Necesidad | Cómo | Dónde |
|---|---|---|
| Carpetas propias dentro de una sección | `vault_folder_registry --scan` o `--add "07_Knowledge/equipo-a"` | registro de carpetas del vault |
| Campos de frontmatter obligatorios, con patrón o con lista de valores | reglas en `00_System/extensiones/frontmatter.yaml` ([ADR-0005](adr/0005-extensiones-declarativas.md), J7) | el vault |
| Normas propias con guards declarativos y endurecer una norma del estándar | `00_System/extensiones/normas.yaml` (ADR-0005, J3 y J2) | el vault |
| Grupos y alias de tools en la CLI | `00_System/extensiones/tools.yaml` (ADR-0005, J5) | el vault |
| Preferencias del agente (qué entra siempre en el contexto) | `vault_preferences` | el vault |
| Hook que impide commitear notas rotas | el hook de [Concurrencia](CONCURRENCIA.md), paso 5 | `.git/hooks/` del vault |

Las reglas de `frontmatter.yaml` solo **añaden** exigencias. No pueden quitar
un campo que el estándar exige: una nota que no cumple el contrato ya sale
inválida antes de que se miren.

## 2. Lo que todavía no se puede cambiar sin fork

Observado, 2026-12-02:

- **Relajar o desactivar una norma del estándar.** ADR-0005 solo permite endurecerla (no-derogación).
- **Guards en código propio.** Una norma propia elige un guard de la lista cerrada; si necesitas otro, pídelo como cambio al estándar.
- **Alias por MCP.** Los alias solo existen en la CLI.
- **Normas propias en `vault_audit`.** Hoy solo las aplica `vault_norms_scan`.

Si te hace falta uno de estos, pídelo como cambio al estándar antes de
hacer un fork. Así lo reciben todos los consumidores.

## 3. Si aun así haces un fork

1. **Conserva el origen como remoto** y trabaja en una rama propia:
   ```bash
   git remote add upstream <url-del-estándar>
   git switch -c mi-proyecto
   ```
2. **No edites a mano lo derivado.** `docs/ARQUITECTURA.md`, `docs/BLUEPRINT.md`, `docs/sdd/`, los catálogos MCP y similares se regeneran:
   ```bash
   python scripts/vault_fix_all.py
   ```
   Al fusionar, un conflicto en un derivado no se resuelve a mano: se toma cualquiera de las dos versiones y se vuelve a correr `vault_fix_all`.
3. **No borres normas, tools ni secciones del manifiesto** (no-derogación). Anota `superseded_by:`. Así una fusión con el origen no las resucita ni las pierde.
4. **Mantén las puertas.** Tu fork sigue los mismos carriles: `vault_gate --strict --nivel rapida` en cada cambio, y `vault_gate --strict` con la suite antes de fusionar ([Carriles](CARRILES.md)).
5. **Recibe las correcciones del origen** fusionando, no copiando ficheros:
   ```bash
   git fetch upstream
   git merge upstream/main
   python scripts/vault_fix_all.py
   python scripts/vault_gate.py --strict --nivel rapida
   ```
6. **Un cambio que sirve a todos, devuélvelo al origen.** Cuanto menos diverja el fork, menos cuesta cada fusión.

## Riesgos

- **Divergencia (Inferencia).** Cada cambio en un fichero del núcleo (`vault/kernel/`) es un conflicto potencial en la siguiente fusión. Ese directorio es el que más cambia.
- **Reglas propias mal escritas.** Un `frontmatter.yaml` inválido hace que todas las notas salgan inválidas (`extension_invalid`). Es deliberado: un fichero que no se entiende no se ignora en silencio.
- **Patrones costosos (Sin verificar).** El esquema rechaza un `patron` largo o con cuantificador anidado, pero es una heurística. Ver el riesgo residual en ADR-0005.
