<!-- propiedad: CARLOS IVAN CM · revisión: manual · revisado: 2026-12-05 -->
# Las 8 reglas no negociables

> Volver a [AGENTS.md](../../AGENTS.md). El contrato raíz lleva los titulares;
> aquí está el porqué y el detalle que se consulta cuando la regla aplica.

## 1. `vault-sandbox/` para cualquier ejecución

Ninguna tool se ejecuta contra la raíz del repo ni contra vaults reales del
usuario. `--root` lo aceptan **dos conjuntos distintos**:

- las que **escriben** en el vault que se les señala: `vault_norms`,
  `vault_graph_fix`, `vault_graph_inspect`, `vault_section_index`;
- las que existen **para el contraste de la regla 7** y miden un vault ajeno
  **en solo lectura**: `vault_foreign_check` (que además lo exige y rechaza
  rutas dentro de este repo) y `vault_fuente_unica`.

El resto resuelve el vault por autodetección
(`vault_io._detect_vault_root()`), que en este repo ya devuelve
`vault-sandbox/` con origen `spec_repo_sandbox`. Para forzar un destino usa
`VAULT_ROOT`; para que una detección insegura falle en vez de caer a la raíz
del repo, exporta `VAULT_STRICT_ROOT=1`. Verifica con
`vault_io.vault_root_origin()`.

## 2. No-derogación

No se elimina ninguna tool, grupo, norma ni sección del manifiesto. Lo
reemplazado se anota `superseded_by:` conservando su contrato. Si algo parece
obsoleto, anótalo — no lo borres. Está declarado como política en el
manifiesto (`### Política de no-derogación`).

## 3. Registro canónico primero, doc después

Un concepto que solo existe en el manifiesto no existe. El orden es: registro
en código → doc derivada → guard que falla si divergen → test. Documentar sin
código ejecutable es el fallo histórico que el estándar ya cometió una vez.

## 4. Ciclo obligatorio ante un síntoma

`síntoma → norma (AP/PAT/SP/CN) → guard + audit + heal → test`. Una corrección
puntual sin norma que la sostenga se vuelve a romper.

## 5. Enforcement real

Ninguna norma nueva puede tener enforcement `manual`. Debe ser `guard`,
`audit`, `guard+audit` o `recommended`, y el catálogo lo verifica.

## 6. Escrituras atómicas y contenidas (AP-36)

Todo side-effect (backups, traces, locks, stubs) vive DENTRO del vault. Rutas
siempre derivadas de `vault_io.get_vault_root()`, nunca de `__file__` ni del
CWD.

## 7. Verificar con el criterio del consumidor, no con el propio (AP-44)

Una tool que mide con su misma normalización se certifica a sí misma y queda
ciega a su error: los wikilinks se resuelven por nombre de fichero y
`aliases:` —nunca por `title:`, que Obsidian no mira—, el frontmatter con
`yaml.safe_load` y no con un regex por líneas. Corolario: **toda medida nueva
se contrasta al menos una vez contra un vault preexistente ajeno al estándar**.
`vault-sandbox/` lo genera este repo y comparte sus supuestos, así que no puede
exhibir este fallo — cinco defectos reales salieron solo al ejecutar contra un
vault de fuera. Ver [MODO-AGENTICO-SANACION.md](../MODO-AGENTICO-SANACION.md).

## 8. No propagar tools a otros repos

Salvo petición explícita. Los vaults consumidores se sincronizan por decisión
del usuario, no como efecto colateral de un cambio aquí.
