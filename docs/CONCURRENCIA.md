<!-- propiedad: CARLOS IVAN CM · revisión: manual -->

# Varios agentes o personas sobre un mismo vault

> **Origen:** hueco G1 de [`docs/sdd/gaps.md`](sdd/gaps.md), 2026-11-30.
> Este documento no crea reglas. Describe lo que el código ya hace y dónde termina.

## Lo que el vault garantiza

- **Una nota, un escritor a la vez (Observado).** Toda escritura toma un lock por directorio sobre la nota. Lo toman los dos caminos de escritura, `vault_fs.file_lock` en `scripts/` y `_FileLock` en `vault.autoria.conocimiento`, y los dos usan las mismas piezas de `vault/kernel/bloqueo.py`. El lock guarda su dueño en `owner.json`. Un lock huérfano caduca, y la escritura comprueba que la toma sigue siendo suya antes de reemplazar el fichero.
- **Ninguna escritura a medias (Observado).** Si otro tiene la nota, la tool responde `NOTE_LOCKED` y no escribe nada. La recuperación es repetir la misma llamada (ver `vault/kernel/errores.py`).
- **Entre procesos de la misma máquina (Observado).** Lo cubre `tests/test_file_lock_entre_procesos.py`, que lanza 12 procesos sobre la misma nota.
- **Una sesión, un proyecto (Observado).** Con `VAULT_PROJECT` y `VAULT_PROJECT_LOCK=1`, toda llamada a otro proyecto se rechaza con `PROJECT_LOCKED` antes de hacer nada ([ENTORNO.md](ENTORNO.md)).

## Lo que no garantiza

- **Varias máquinas sobre la misma carpeta (Sin verificar).** El lock es un directorio en el sistema de ficheros. Sobre una unidad de red o una carpeta sincronizada (OneDrive, Dropbox) depende de cómo ese sistema propague la creación de directorios, y no se ha medido.
- **Varias copias del vault unidas con git (Observado: sin detector).** Cada copia escribe con sus locks, pero al fusionar las ramas git puede dejar marcadores de conflicto (`<<<<<<<`) dentro de una nota. Desde el 2026-11-30 los detecta `vault_validate --check conflictos`, que también corre dentro de `--check all` (hueco G3, saldado). Detectar no es resolver: elegir versión sigue siendo una decisión humana.
- **Orden entre notas.** El lock es por nota. Dos escritores sobre notas distintas no se esperan, y una operación que toca varias notas no es atómica en conjunto. Para eso existen el ensayo con `plan_id` y `--accept-plan`: si el vault cambió entre el ensayo y la ejecución, la tool responde `PLAN_CHANGED` y no escribe.

## Cómo trabajar

1. **Un vault por máquina** como fuente de escritura. Para compartirlo con otra máquina, usar git, no una carpeta sincronizada.
2. **Ante `NOTE_LOCKED`, reintentar.** No editar la nota a mano para «ganar» el lock.
3. **Ante `PLAN_CHANGED`, repetir el ensayo**, revisar el plan nuevo y aceptar su `plan_id`.
4. **Después de fusionar con git,** buscar marcadores antes de seguir:
   ```bash
   VAULT_ROOT=. vault run vault_validate --check conflictos
   ```
   Sale con código 1 y lista cada nota con `path` y `lines` si encuentra alguno (`MERGE_CONFLICT_MARKERS`). Un bloque dentro de código cercado (```` ``` ````) o una línea `=======` suelta no cuentan.
5. **Instalar el hook del vault (hueco H8).** El `.githooks/pre-commit` de este repositorio sirve al estándar, no a un vault. Un vault consumidor que vive en git puede impedir que entre un commit con conflictos o con frontmatter roto. Guardar esto como `.git/hooks/pre-commit` en la raíz del vault y darle permiso de ejecución:
   ```sh
   #!/bin/sh
   # Hook de un vault consumidor: no deja commitear una nota con marcadores
   # de conflicto ni con frontmatter que no cumple el contrato (ni las reglas
   # propias de 00_System/extensiones/frontmatter.yaml, ADR-0005).
   set -e
   cd "$(git rev-parse --show-toplevel)"
   export VAULT_ROOT="$PWD" PYTHONIOENCODING=utf-8
   vault run vault_validate --check conflictos >/dev/null || {
       echo "[pre-commit] Hay marcadores de conflicto. Ver: vault run vault_validate --check conflictos" >&2
       exit 1
   }
   vault run vault_validate --check frontmatter >/dev/null || {
       echo "[pre-commit] Hay frontmatter inválido. Ver: vault run vault_validate --check frontmatter" >&2
       exit 1
   }
   ```
   Para saltárselo una vez, `git commit --no-verify`; quien lo haga asume lo que entra. Si el vault ya tenía notas inválidas antes de instalarlo, el segundo paso fallará hasta sanarlas (`vault_sanacion`); en ese caso, dejar solo el primero.
