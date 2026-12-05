#!/usr/bin/env python3
"""vault_tools_catalog — alias de `vault.kernel.tools_catalog` (ADR-0002, deuda #12).

El dueño vive en `vault/kernel/tools_catalog.py` desde el 2026-12-04: el catálogo de
tools es un dato hoja y quien lo lee no debe arrastrar el motor que lo valida.
Este nombre se conserva (no-derogación) como **alias en `sys.modules`**, no
como fachada que reexporta: `import vault_tools_catalog` devuelve el módulo del
dueño, así que un `monkeypatch.setattr(vault_tools_catalog, ...)` cambia lo que
el dueño ve, y no hay dos copias de nada. En el checkout añade la raíz del
repo al path para encontrar `vault/`; instalado (en `_impl`) ya es importable.
"""

import sys
from pathlib import Path

_repo_root = next(
    (p for p in Path(__file__).resolve().parents if (p / "vault").is_dir()),
    None,
)
if _repo_root and str(_repo_root) not in sys.path:
    sys.path.insert(0, str(_repo_root))

if __name__ == "__main__":
    # Ejecutado como script, el `__main__` es el del dueño: un alias en
    # `sys.modules` no lo correría, porque el dueño se carga con su nombre.
    import runpy

    runpy.run_module("vault.kernel.tools_catalog", run_name="__main__", alter_sys=True)
else:
    import vault.kernel.tools_catalog as _dueno  # noqa: E402

    sys.modules[__name__] = _dueno
