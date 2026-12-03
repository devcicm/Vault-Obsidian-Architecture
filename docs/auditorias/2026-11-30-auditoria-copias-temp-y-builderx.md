<!-- propiedad: CARLOS IVAN CM · revisión: manual · revisado: 2026-11-30 -->

# Auditoría de las copias en `%TEMP%` y onboarding de BuilderX (2026-11-30)

Este registro cubre una auditoría con dos partes:

1. Comprobar que la wheel 41.27 recompilada da el mismo resultado por la CLI instalada y por el servidor MCP instalado sobre todas las copias de vault que había en `%TEMP%`.
2. Aplicar el onboarding a una **copia** de BuilderX y ejercitar una a una las operaciones del toolkit sobre un vault real poblado.

Salieron ocho hallazgos: cinco se corrigieron y tres se descartaron. Los repositorios originales no se tocaron.

## 1. Alcance

- **Artefacto:** la wheel `vault_obsidian_architecture-41.27`, compilada desde el árbol de trabajo de `collaboration-agent` e instalada con `--force-reinstall`.
- **Canales:**
  - la CLI instalada: `vault doctor`, `vault status` y `vault run <tool>`;
  - el servidor MCP instalado, por stdio y con el perfil completo.
- **Vaults:**
  - las 208 copias de `%TEMP%`, todas por CLI;
  - las 55 copias con nombre, también por MCP;
  - quedaron fuera las `voa-audit-*`, que pertenecen a otra sesión.
- **Onboarding:**
  - el clon de BuilderX está en `%TEMP%\voa-builderx-onboard`, sin remoto;
  - el vault está en `%TEMP%\voa-builderx-vault`.
- **Criterio:**
  - ninguna llamada termina en traceback ni en `UNEXPECTED_ERROR`;
  - una misma tool da el mismo resultado por los dos canales, salvo que la divergencia esté documentada;
  - cada error corresponde a un defecto real del vault auditado.

## 2. Hallazgos

| Universo | Canales | Llamadas | Tracebacks |
|---|---|---|---|
| 55 copias con nombre | CLI y MCP | 1430 | 0 |
| 208 copias | CLI | 2704 | 0 |

**Observado:** los fallos de las 208 copias se reparten así:

- 57 de `vault_validate`;
- 32 de `doctor` y `status` sin stdout;
- 25 de `vault_search` sin índice;
- 24 de `vault_section_index` sin sección.

Ninguno es inesperado.

**Inferencia:** los `VALIDATION_FAILED` son verdaderos positivos. Salen de vaults de fixture o de smoke incompletos.

**Observado:** el onboarding de BuilderX dio:

- modo brownfield;
- 129 notas, 13 patrones y 561 flujos;
- `healthScore` 88 y `healthIndex` 95;
- 205 módulos fuera del vault por el tope `--max-modules 80`.

| # | Hallazgo | Familia | Estado |
|---|---|---|---|
| H-AUD-1 | `vault_search` sin índice da `INDEX_NOT_FOUND` por CLI y `ok` por MCP | — | Descartado por diseño: el MCP fija `VAULT_MCP_LIVE_SEARCH=1` |
| H-AUD-2 | `vault doctor` y `vault status` sin JSON en stdout | — | Descartado por diseño: el error sale por stderr; el fallo estaba en el script de auditoría |
| H-BX-1 | `vault_move --impact` respondía `ok` a un movimiento que el real rechaza (CN-02) | F4 | Corregido: `check_move_impact` aplica las mismas comprobaciones, en solo lectura |
| H-BX-2 | `vault_flow_save --steps '["a"]'` terminaba en `UNEXPECTED_ERROR` | F1 | Corregido: `normalizar_pasos` acepta pasos de texto y rechaza las otras formas con `INVALID_INPUT` |
| H-BX-3 | Sin oráculo, un Mermaid roto pasaba `vault_diagram_save` y `vault_mermaid_check` | F12 | Corregido: reglas por línea `dangling_edge` y `unclosed_bracket` en `mermaid_reglas.validate_flowchart` |
| H-BX-4 | `vault_migrate_docs` excluía ficheros | — | Descartado: la clasificación era correcta |
| H-BX-5 | `vault_quarantine --restore <origen>` respondía `NOT_QUARANTINED` | F4 | Corregido: `ServicioCuarentena.devolver` resuelve por origen si hay una sola retención viva, y si hay varias no elige |
| H-BX-6 | `vault_mermaid_check --path` daba «✓ Validación exitosa» y rc=0 sobre un archivo roto | F4 | Corregido: el modo archivo publica `ok`, `files_with_diagrams` y `total_errors` |

**Inferencia:** H-BX-1, H-BX-5 y H-BX-6 son de la misma familia, F4: un modo o una vía secundaria de la tool (el ensayo, el archivo suelto, la ruta de origen que muestra `--list`) no comparte el contrato del camino principal. Con tres casos la familia escaló: hay una bandera de tipo `gap` en el vault de desarrollo que pide un test de paridad de modos. H-BX-6 no salió de la auditoría; apareció al verificar H-BX-3 de punta a punta.

## 3. Evidencia

- Regresiones: `tests/test_hallazgos_builderx.py`, con 19 tests y uno o varios por hallazgo corregido.
- Tests existentes de move, cuarentena, mermaid, diagram y saves: 322 pasan y 18 se omiten.
- Falsos positivos de las reglas Mermaid nuevas:
  - se revisaron 44 bloques reales del repo y de los vaults de desarrollo, y 25 bloques distintos de las copias;
  - el único aviso fue el diagrama roto de prueba.
- Puertas y estilo:
  - `vault_gate --strict --nivel rapida` dio 28 de 28;
  - ruff, con la selección de CI, no dio hallazgos.
- Descartes por diseño:
  - H-AUD-1 está en `docs/ENTORNO.md` y lo fija `tests/test_search_sin_indice.py`;
  - H-AUD-2 está en `docs/INSTALACION-LIMPIA.md` y lo fija `tests/test_instalacion_limpia_canales_de_salida.py`.
- Comprobado de punta a punta sobre `%TEMP%\voa-builderx-vault`.

## 4. Riesgos y remediación

- **Observado:** la verificación fue acotada a los módulos tocados. El cambio toca `vault/kernel/`, así que el carril `merge` es obligatorio antes del merge.
  - **Propuesta:** correrlo en serie, con `vault_gate --strict` y luego `pytest tests/`.
- **Inferencia:** sin oráculo, las reglas Mermaid nuevas pueden dar falsos positivos con sintaxis que no está en los 69 bloques probados.
  - **Remediación:** con el oráculo instalado, este prevalece en esos dos tipos (`SINTAXIS_PURAS`).
  - Cada forma válida que aparezca rechazada se añade a `test_aristas_validas_sin_falsos_positivos`.
- **Sin verificar:**
  - la restauración por origen (H-BX-5) a través de la tool MCP;
  - la causa de que `vault_audit` supere los 180 s en la copia `refuta-dominio`.

El registro detallado en el vault de desarrollo, con la causa, la corrección y el test de cada hallazgo, está en `vault-dev-codex/19_Audits/cierre-de-hallazgos-de-auditoria-de-copias-y-onboarding-builderx-2026-11-30.md`.
