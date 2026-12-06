<!-- propiedad: CARLOS IVAN CM · revisión: manual · revisado: 2026-12-05 -->
# Trampas que el registro no puede decirte

> Volver a [AGENTS.md](../../AGENTS.md). Esto no sale de ningún campo: son
> decisiones y trampas que costaron una tanda cada una.

## Cuatro cosas que el registro no puede decirte

**1. Un guard verde dice menos de lo que parece, y cada uno declara cuánto menos.**
`vault_criterios` (AP-57) mide dos cosas con alcances distintos. **En Python**, solo los
módulos que nombran `*.md` o filtran notas por sufijo `.md` (v41.25) —lo publica en
`modules_measured`/`modules_skipped`— y por copia sintáctica: un módulo puede reimplementar un criterio sin repetir una constante y no
lo verá. **En las fronteras de lenguaje** (v40.19) mide los ficheros de `FRONTERAS` —el
`.mjs`, la CI, el `Makefile`, el `.ps1`— y allí la exención no es importar al dueño, que no
se puede, sino **leer la pasarela**: el artefacto derivado por el que el criterio cruza.
El alcance se declara: un ejecutable de otro lenguaje fuera de toda zona sale como
`frontera_no_declarada`, porque un sitio donde una copia no se vería vale tanto como una
copia. Lo que sigue sin ver es el `.mjs` que reimplemente la decisión sin escribir la
constante. `vault_fuente_unica`
(AP-05) cubre el dato **tipado** escrito como `clave: valor`; la divergencia en prosa y
la del sinónimo (`ip:` frente a `direccion_ip:`) no las mide nadie, y por eso el catálogo
declara `cobertura_parcial` en vez de dar la norma por cubierta. `vault_norms_coherence`
(AP-55) mide **traza**, no enforcement: que la afirmación se pueda seguir hasta el código.

**2. Una cobertura se salda nombrando la norma en la función que la cumple.** No en la
cabecera del módulo —desde v40.16 el guard la descuenta— y no ampliando la baseline. Si
de verdad no la mide nadie, se declara `cobertura_descubierta` con el motivo escrito: una
norma que declara su hueco no cuenta como deuda nueva, porque declararse honestamente no
puede salir más caro que callarse. Y el grep sirve para **descartar**, nunca para
confirmar: `vault_audit` emite `"norm": "CN-01"` sobre un hallazgo de *scaffold*, así que
cerrar CN-01 con ese grep habría sido usar el criterio del propio guard — el AP-44 que
esa tool existe para detectar.

**3. Lo derivado no se edita a mano.** `docs/BLUEPRINT.md`, el índice de
`scripts/README.md`, las cifras de la documentación y el bloque de puertas de
`docs/PUERTAS.md` se regeneran (`--blueprint`, `--fix`, `--fix-doc`). Que lo escrito a
mano se pierda es lo que los mantiene honestos. Las secciones de `scripts/README.md` sí
se escriben a mano.

**4. Una deuda que se salda no se borra.** Pasa a `saldada` con la versión que la cerró
(capa 7 del plano), y una baseline que encoge deja el fichero en pie con la lista vacía.
Una entrada borrada no se distingue de una que nadie volvió a mirar.

## Trabajar con las baselines (leer antes de tocarlas)

Varios guards llevan **baseline que solo puede encoger** — `vault_noop_audit` (AP-37),
`vault_blame_audit` (AP-51), `vault_error_contract` (AP-52), `vault_criterios` (AP-57),
`vault_ciclos` (AP-58), `vault_kernel` (AP-59) y la capa 4 de `vault_blueprint`, entre
otras. **Cuántas son exactamente lo dice `vault_blueprint._BASELINES`, no esta línea**:
hasta v40.20 aquí ponía «cinco» y ya eran diez, que es AP-47 cometido en el documento que
explica el mecanismo anti-drift. Derivar el conteo es el movimiento 2, declarado en la
capa 7 del plano. Todas aparecen en la capa 6, y una puerta falla si alguna baseline del
repo no está listada ahí: una deuda congelada que el plano no publica es una deuda que
nadie revisa.

1. **Se indexan por firma de sitio, no por línea** (desde v40.6). La firma es
   `módulo::función::hash del código normalizado`, y el hash sale de `ast.unparse`, así que
   comentarios, sangrado y posición desaparecen antes de hashearse. Desplazar un sitio ya
   **no** lo reporta como deuda nueva; cambiar el cuerpo del handler sí, y debe.

   Hasta v40.5 el índice era `módulo:línea` y esto era la trampa más cara del repo: insertar
   diez líneas de comentario encima de un sitio conocido lo reportaba como *nuevo* y al viejo
   como *resuelto*, y había que verificar tres condiciones a mano antes de cada `--freeze`.
   Pasó tres veces en una semana. **Esa receta manual ya no hace falta y no debe reintroducirse:**
   un guard cuya corrección depende de que una persona ejecute bien tres pasos no es un guard.

   Consecuencia directa: `--freeze` **se niega** a congelar sitios sin precedente y devuelve
   `DEBT_WOULD_GROW`. Congelar deuda nueva exige `--freeze --admitir-nuevos`, que además la
   lista en el envelope. Una baseline en formato viejo emite `MIGRATION_REQUIRED` en vez de
   leerse como vacía —que habría estrenado la deuda entera como nueva— y se migra con
   `--migrate`.

2. **Los detectores tienen falsos positivos por clase.** No conviertas a ciegas lo que
   listan. Medido en la tanda de v40.5, AP-52 marca al menos dos cosas que **no** son
   envelopes de error de una tool:
   - **Filas de un informe** — `vault_smoke` devuelve `{"tool": …, "ok": False, "problem": …}`
     por cada tool que falla el smoke. Es el dato del informe, no el fallo de `vault_smoke`.
   - **Cuerpos HTTP** — `vault_token_service` responde `self._send(404, {"ok": False, …})`.
     El contrato ahí es el de HTTP, no el del catálogo de errores.

   Convertir cualquiera de las dos rompería al consumidor en nombre de cumplir la norma.

3. **Una norma nueva sin cobertura no se congela: se le escribe el test.** La baseline
   existe para la deuda que ya estaba. Y desde v40.16 la capa 4 no acepta una mención de
   pasada como prueba: el código de la norma tiene que aparecer en el cuerpo de una
   función `test_*`.

## La regla 7 en la práctica

`vault_foreign_check --root <vault ajeno>` es la forma ejecutable de la regla 7. Exige
`--root` explícito y **rechaza cualquier ruta dentro de este repo**: con autodetección
caería en `vault-sandbox/` y saldría verde justo en el caso que la regla existe para
detectar. Sin un vault ajeno a mano, `--self-test` verifica que las cuatro negativas siguen
en pie.

Lo que ha destapado hasta ahora, ninguno reproducible en `vault-sandbox/`:

- Siete títulos de frontmatter compuestos sin escapar (v40.2), uno de ellos roto siempre.
- El criterio de "esto es documentación, no una nota" comparaba el **nombre exacto** del
  manifiesto, así que una copia archivada con sufijo de versión —que es lo que la
  no-derogación pide a los consumidores— aportaba decenas de enlaces rotos falsos (v40.5).
- Dos conflictos reales de AP-05 —`host_ip` y `pve_version` con valores distintos en dos
  notas del mismo servidor— que `vault-sandbox/`, generado por este repo, no puede
  exhibir (v40.15). `vault_fuente_unica` acepta `--root` para eso, en solo lectura.

Cuando midas un vault ajeno, **solo lectura**. Ninguna tool de escritura se ejecuta contra
material que no generó este repo sin que el dueño lo pida.
