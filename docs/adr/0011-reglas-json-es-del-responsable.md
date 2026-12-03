# ADR-0011: `reglas.json` es del responsable humano del vault

- **Estado:** aceptado (2026-12-02). Aprobado por el responsable con «procede con todo».
- **Fecha:** 2026-12-02
- **Decisión:** `00_System/reglas.json` lo escribe solo el responsable humano de cada vault. El toolkit lo lee, lo valida (AP-70) y lo informa, pero no lo crea ni lo modifica.
- **Alcance:** las claves `no_borrar`, `sustitucion`, `xp_level`, `historial`, `base_inmutable`, `comandos_de_prueba` y `responsable` (ADR-0007), y las que se añadan después.
- **Responsable:** CARLOS IVAN CM, mantenedor del estándar (`AP-64`). La forma concreta (guard por test, sin tool escritora) la propuso el agente.
- **Origen:** pendiente «decidir quién es dueño de `reglas.json`» de la revisión del 2026-12-02.

## Contexto (Observado, 2026-12-02)

- Lo leen `vault/kernel/` (`errores`, `estado_del_vault`, `historia`, `normativa/xp`, `registry`, `vcs`) y `scripts/` (`vault_arch`, `vault_delete`, `vault_io`, `vault_preferences`).
- Ninguna tool lo escribe. `estado_del_vault.py` ya lo clasifica como memoria versionada en Git que no se reconstruye: «reglas del vault declaradas por su dueño».
- AP-70 detiene las mutaciones gobernadas cuando el fichero existe y no se puede interpretar. `normas/AP-70/heal.py` declara que ningún sanador lo repara.

## Opciones

- **A. Tool escritora gobernada** (`vault_rules --set`). Un agente con rol `operador` podría relajar `no_borrar` o `base_inmutable` sobre el mismo vault que gobiernan. Eso rompe la separación entre quien aplica la regla y quien la dicta.
- **B. Solo el responsable humano lo edita**, a mano y con commit propio. El toolkit lee, valida y audita.
- **C. Lo escribe `vault_onboard` con valores por defecto.** Un vault nuevo heredaría una política que nadie decidió. ARQUITECTURA.md ya dice que un vault nuevo no la declara por defecto.

## Decisión

**B.** La política de mutación no la puede dictar el mismo actor al que restringe.

- Ningún módulo de `vault/`, `scripts/`, `cli/` ni el servidor MCP abre `reglas.json` para escribir. `tests/test_reglas_json_sin_escritor.py` lo vigila.
- Un agente que necesite cambiar una regla lo propone en texto y el responsable lo aplica.
- AP-70 sigue siendo la única reacción automática a un fichero inválido: detener, no reparar.

## Consecuencias

- Una clave nueva de `reglas.json` se documenta en `docs/ARQUITECTURA.md` y en el lector de `vault_io.py`; no necesita escritor.
- Si algún día entra una tool escritora, este ADR se supersede (`superseded_by:`), no se borra.
