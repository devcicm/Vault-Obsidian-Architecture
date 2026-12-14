# AP-84 — Nombres importados o definidos sin consumidor

## Por qué existe

Medido el 2026-12-12 (inventario de slop S-1/S-3): 41 imports de stdlib/typing
muertos, ~130 imports internos muertos —aristas falsas que infla el grafo de
imports— y definiciones privadas que nadie llama, en 25 ficheros. Cada uno
miente dos veces: al que lee el módulo (el nombre sugiere una dependencia o
una capacidad que no existe) y al grafo derivado (una arista que no conecta
nada). La curación del lote 3 quitó los stdlib (C-4) y 233 internos con el
heal del propio guard; este paquete nace para que no vuelvan.

## Las caras

Derivadas al migrar, no escritas a mano: cada `ruta::símbolo` es una función
de una tool de `tools_enforcing` que nombra AP-84 en su cuerpo, o un `test_*`
de `tests/` que la ejercita. `vault_norms --check-framework` falla si alguna
deja de existir.

- **Aplica**: `vault_arch.nombres_muertos` — el detector AST, y `vault_arch.check`, la puerta que bloquea los nuevos.
- **Hueco declarado**: `cobertura_descubierta` en `norma.py` — una referencia por string (`mock.patch("mod._x")`, un registro de handlers por nombre) no la ve el AST; esos nombres viven en la baseline fundacional y se saldan a mano con la confirmación de que nadie los toma por nombre.

## Por qué guard y no audit

El audit detecta retrospectivamente contra el estado de un vault de contenido;
los nombres muertos son un estado del REPO, no de un vault, y la memoria del
síntoma es la baseline `dead_names` de `arch-baseline.json` (solo puede
encoger). La puerta correcta es la del carril dev: `vault_arch --check`
falla ante un nombre muerto nuevo en el mismo commit que lo introdujo.

## Por qué los re-exports de facto no se quitaron

Un import "sin uso" cuyo nombre otro módulo toma con `from <módulo> import
<nombre>` es un re-export de facto: quitarlo rompe al consumidor que no se ve
en el AST de su propio módulo. El heal del 2026-12-12 los detectó (34) y los
declaró en la baseline en vez de borrarlos; la salida larga es publicarlos en
`__all__` y que el guard lea `__all__` de todo paquete. Es decisión del
propietario del módulo, no del guard.

## El fallo del propio guard el día de su nacimiento

El primer heal borró `import vault_regex  # noqa: F401,E402` de
`scripts/vault_encoding.py` como "muerto". No lo era: el noqa declaraba un
import **deliberado** y el comentario encima lo explicaba — `vault_regex` es
quien hace importable `vault/` del checkout; sin él, un `vault` instalado en
site-packages gana al del repo (defecto medido el 2026-10-10). El paso `sdd`
del pre-commit quedó roto con `ImportError: cannot import name
'avisar_grafo'`. El heal masivo también insertó restauraciones dentro de
bloques anidados y de imports con paréntesis en cinco ficheros; se volvió al
estado conocido (`git checkout HEAD`) y los nombres muertos de esos ficheros
entraron a la baseline fundacional en vez de arriesgar otra rotura.

Dos reglas nacen de este fallo: (1) un import con `noqa` en su línea no se
audita ni se sanla — la declaración humana manda, y el guard la respeta como
`RECETAS_EXHIBIDAS` respeta las recetas que exhiben el defecto; (2) el heal
masivo sin editor AST no toca imports con paréntesis ni líneas anidadas, y
cada edición se valida con `ast.parse` revirtiendo el fichero entero si
rompe. La sanación del resto de muertos espera una herramienta que edite el
AST, no líneas.
