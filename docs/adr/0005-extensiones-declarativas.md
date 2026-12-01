# ADR-0005: extender el estándar sin cargar código ajeno

- **Estado:** aceptado (2026-11-30)
- **Fecha:** 2026-11-30
- **Decisión:** un vault o un proyecto consumidor extiende el estándar con **datos declarativos** que el toolkit valida y aplica. No carga código Python de terceros.
- **Alcance:** los huecos J1 (sistema de plugins), J2 (patrón de override), J3 (normas no extensibles desde fuera), J5 (grupos de tools fijos en el código) y J7 (validadores de frontmatter sin punto de extensión) de [`docs/sdd/gaps.md`](../sdd/gaps.md).
- **Responsable:** CARLOS IVAN CM, mantenedor del estándar (`AP-64`). Lo aprobó el 2026-11-30 con «Autorizo y dar solución para completar las fases y cerrar trabajos abiertos», junto con empezar por J7.
- **Origen:** revisión de pendientes del 2026-11-30.

## Contexto

Lo que hay hoy (Observado):

- **Normas.** Viven como paquetes en `normas/<código>/`, 108 hoy. Las carga `vault_norms_catalog` desde el repositorio. Un consumidor no puede añadir una norma propia sin tocar el estándar.
- **Grupos de tools.** `TOOL_GROUPS` es un diccionario en `scripts/vault_spec_data.py`.
- **Carpetas.** `vault_folder_registry` ya detecta y registra carpetas propias dentro de las secciones. Es el único punto de extensión que existe, y es declarativo.
- **Validadores de frontmatter.** No hay registro. Los campos los valida el núcleo.
- **Seguridad.** El núcleo filtra el contenido que entra (`safety.py`: anti-poison y CIA) y la promesa de producto excluye dependencias fuera de stdlib, PyYAML y Node nativo.

Un sistema de plugins con código ejecutable choca con dos cosas:

- El filtro de contenido no puede revisar código que se importa y se ejecuta. Un plugin tendría los mismos permisos que el toolkit.
- La paridad CLI/MCP (`AP-48`) obligaría a cargar el mismo plugin en Python y en Node.

## Opciones evaluadas

### A. No extender

No cuesta nada. Cada consumidor que necesita algo distinto hace un fork, y los forks no reciben las correcciones del estándar (hueco G2).

### B. Plugins de código (`entry_points` de Python)

Es la opción más potente. Rompe el modelo de seguridad: el plugin corre con todos los permisos, fuera de `safety.py` y sin paridad en el servidor MCP.

### C. Extensiones declarativas

El consumidor escribe ficheros de datos en una ruta fija del vault, por ejemplo `00_System/extensiones/`. El toolkit los valida con un esquema y los aplica con código del estándar:

1. **Validadores de frontmatter (J7):** reglas por tipo de nota, como campo obligatorio, patrón (regex) o lista de valores permitidos.
2. **Normas propias (J3):** una norma con `id` en un espacio de nombres propio (por ejemplo `EXT-01`), su `porque` y un guard elegido de una lista cerrada de guards declarativos. No hay guard en Python.
3. **Grupos y alias de tools (J5):** solo presentación; no cambia lo que una tool hace.
4. **Override (J2):** una extensión puede **endurecer** una norma del estándar, por ejemplo subir su severidad, pero no relajarla ni desactivarla. Esto mantiene la no-derogación.

## Decisión

Se adopta la **opción C**, en este orden:

1. Validadores de frontmatter (J7), porque el esquema es pequeño y el riesgo es bajo.
2. Normas propias con guards declarativos (J3 y J2).
3. Grupos y alias (J5).

J1 queda resuelto por C en el sentido acotado de «extensión sin fork». Un sistema de plugins de código queda **fuera**, salvo un ADR nuevo que resuelva antes la seguridad y la paridad.

## Consecuencias

- **Positivas:**
  - Un consumidor adapta el estándar sin fork.
  - Todo lo que se aplica sigue pasando por código revisado del estándar.
- **Negativas:**
  - La lista cerrada de guards declarativos limita lo que una norma propia puede comprobar.
  - Hacen falta un esquema nuevo, su puerta (`esquemas`) y la paridad en el servidor MCP.
- **Decidido por el responsable (2026-11-30):**
  - se aprueba la opción C;
  - los ficheros de extensión viven en `00_System/extensiones/`;
  - el primer lote es solo J7.

## Primer lote: J7 (implementado)

- **Fichero:** `00_System/extensiones/frontmatter.yaml`, `version: 1` y una lista `reglas`.
- **Regla:** `id` (`EXT-…`, único), `porque`, `campo` y al menos una exigencia: `obligatorio`, `patron` (`re.fullmatch`) o `valores`. Opcionalmente se acota con `seccion` (prefijo de ruta) y `tipo` (valor de `type`).
- **Código:** `vault/kernel/extensiones_frontmatter.py` valida el esquema (cerrado: una clave desconocida es error) y aplica las reglas. `vault_validate.validate_frontmatter` las ejecuta **después** del contrato del estándar, así que solo endurecen.
- **Fichero roto:** la nota sale inválida con `extension_invalid`. Un fichero que no se entiende no se ignora en silencio.
- **Riesgo residual (ReDoS):** se rechaza un `patron` de más de 200 caracteres o con cuantificador anidado (`(a+)+`). Es una heurística; una expresión hostil más sutil podría pasar. El fichero lo escribe quien administra el vault, no el contenido que entra.
- **Tests:** `tests/test_extensiones_frontmatter.py`.
- **Siguen pendientes:** J3 y J2 (normas propias con guards declarativos) y J5 (grupos y alias).
