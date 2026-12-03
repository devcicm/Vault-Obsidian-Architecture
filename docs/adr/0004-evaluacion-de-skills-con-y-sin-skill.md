# ADR-0004: evaluar una skill comparando corridas con skill y sin ella

- **Estado:** aceptado (2026-11-30)
- **Fecha:** 2026-11-30
- **Decisión propuesta:** una skill se mide con casos declarados en `cases.yaml`. Cada caso se corre dos veces con el mismo modelo, una con la skill y otra sin ella, y la medida se anula si alguna de las dos corridas leyó lo que no debía.
- **Alcance:** las skills de `agent/skills/`. No incluye las tools ni las normas, que ya se miden con tests.
- **Responsable:** CARLOS IVAN CM, mantenedor del estándar (`AP-64`). Lo aprobó en el chat del 2026-11-30 («Procede en todo»), sobre la opción C y con el resto de esta decisión. Hasta esa aprobación no se escribió código del verificador.
- **Origen:** plan de ideas de rsc-harness, lote L9 (`docs/auditorias/2026-11-30-plan-ideas-rsc-harness.md`, sección 8.2).

## Contexto

Hoy se mide la **forma** de una skill:

- su versión;
- que la copia congelada esté en git;
- que su tabla de argumentos coincida con argparse.

No se mide si la skill **cambia lo que hace el agente**. Una skill puede cumplir todos esos tests y no aportar nada, o empeorar el resultado.

rsc-harness compara corridas con skill y sin ella. Esa comparación solo vale si la corrida sin skill no pudo leer la skill ni las respuestas esperadas. Sin esa comprobación, el número parece una medida y no lo es: es el «oráculo degradado» del protocolo Teseo.

## Opciones evaluadas

### A. No medir el efecto

Es lo que hay hoy. No cuesta nada, pero no se sabe si una skill sirve.

### B. Ejecutar el modelo desde el producto

El toolkit llamaría al modelo. Rompe la promesa de producto: sin dependencias externas fuera de stdlib, PyYAML y Node nativo, y sin red en el núcleo.

### C. El modelo se ejecuta fuera y el producto solo verifica

Las corridas las hace un arnés externo. El producto aporta dos piezas, ambas con stdlib:

1. el esquema de `cases.yaml`;
2. un verificador de integridad que lee el registro de cada corrida y dice si la medida vale.

## Decisión

Se adopta la **opción C**:

1. **Casos.** Cada skill que se evalúe tiene `agent/skills/<id>/evals/cases.yaml`. Cada caso declara:
   - `id`: identificador estable del caso;
   - `prompt`: la petición que recibe el agente;
   - `expect`: lo que el resultado debe contener;
   - `forbid`: lo que el resultado no debe contener;
   - `fixture`: el vault o proyecto de partida, siempre una copia.
2. **Corridas.** El arnés externo corre cada caso dos veces, con skill y sin ella, con el mismo modelo y el mismo fixture. Guarda qué ficheros leyó cada corrida.
3. **Integridad.** El verificador anula la medida (`MEASURE_VOID`) en estos casos:
   - la corrida sin skill leyó algo bajo `agent/skills/<id>/` o bajo `evals/`;
   - cualquiera de las dos corridas leyó `expect` o `forbid`.
4. **Resultado.** Una medida válida publica, por caso, si cada corrida cumplió `expect` y `forbid`. Con cero casos válidos el resultado es `UNVERIFIED`, nunca un éxito.
5. **Fuera del núcleo.** El verificador vive en `meta_toolkit`, fuera de la wheel, como el resto de la meta-gobernanza. Nunca escribe notas de usuario.

## Implementación

- **Verificador:** `vault/meta_toolkit/estandar/evaluacion_de_skills.py`. Se corre con `python -m vault.meta_toolkit.estandar.evaluacion_de_skills --skill <id> --check-cases` o `--runs <registro.json>`. No está en el catálogo de tools ni llama a ningún modelo.
- **Piloto:** `vault-curate`, con tres casos en `agent/skills/vault-curate/evals/cases.yaml`.
- **Registro de lecturas:** JSON con `skill`, `model` y una lista `runs`; cada corrida trae `case`, `mode` (`with_skill` o `without_skill`), `reads` (rutas relativas al repo) y `output`. El formato completo está en el docstring del verificador.
- **Leer `expect` o `forbid`** se detecta como lectura de `evals/`, donde viven.
- **Tests:** `tests/test_evaluacion_de_skills.py`.
- **Sin verificar:** ninguna corrida real. El piloto queda en `UNVERIFIED` hasta que un arnés externo entregue un registro.

## Consecuencias

- **Positivas:**
  - Se puede retirar una skill que no aporta, con evidencia.
  - La medida declara cuándo no vale, en vez de dar un número engañoso.
- **Negativas:**
  - Cada corrida cuesta tokens y tiempo. Por eso la ejecución es manual y nunca entra en el carril `dev`.
  - Un caso mal escrito mide mal; el verificador solo comprueba la integridad, no si el caso es bueno.
- **Decidido el 2026-11-30:** opción C, piloto `vault-curate` y el formato de registro descrito en Implementación.
- **Pendiente:** elegir el arnés externo y correr el piloto.

## Nota (2026-12-02): el piloto sigue sin correr

Con «procede con todo» se revisó si el piloto `vault-curate` podía correrse desde una sesión de agente. No se corrió, por dos razones:

1. **La corrida sin skill no estaría aislada.** Una sesión en este repo carga `CLAUDE.md`, que enlaza `agent/skills/vault-curate/SKILL.md`. El verificador anularía la medida (lectura bajo `agent/skills/<id>/`), y con razón: sería el oráculo degradado que este ADR existe para evitar.
2. **El arnés sigue sin elegir.** Es la decisión pendiente de arriba y es del responsable. Las corridas cuestan tokens y son manuales.

Para correrlo hace falta un arnés que arranque el modelo en una copia del repo sin `CLAUDE.md` ni `agent/skills/` en la corrida sin skill, y que guarde `reads` de cada corrida. El piloto sigue `UNVERIFIED`.
