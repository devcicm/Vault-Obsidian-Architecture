"""E-04 / E-08 (2026-11-29, onboarding de `ans`).

- E-04: el escaneo de módulos dejaba fuera el código propio (src-layout a
  profundidad >= 4) y llenaba los cupos con una copia vendorizada del toolkit,
  sin decirlo.
- E-08: las fases reconstruidas desde mtime (sin git) se sellaban
  `confidence: alta`, igual que las que salen de `git log`.
"""

from pathlib import Path

import vault_onboard


def _py(path: Path, lineas: int = 5) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(f"x{i} = {i}\n" for i in range(lineas)), encoding="utf-8")


def test_src_layout_no_consume_profundidad_y_toolkit_se_excluye(tmp_path):
    _py(tmp_path / "ANS" / "ans-api" / "src" / "ans_api" / "servicio.py")
    _py(tmp_path / "data" / "scripts" / "vault_io.py", 400)
    _py(tmp_path / "data" / "scripts" / "vault_write.py", 400)
    informe: dict = {}
    modulos = vault_onboard._scan_modules(tmp_path, 3, "python", 20, informe)
    rutas = [m["file_path"] for m in modulos]
    assert "ANS/ans-api/src/ans_api/servicio.py" in rutas
    assert not any(r.startswith("data/scripts/") for r in rutas)
    assert informe["toolkit_copies_skipped"] == ["data/scripts"]


def test_lo_que_queda_fuera_se_cuenta(tmp_path):
    _py(tmp_path / "a" / "b" / "c" / "d" / "e" / "hondo.py")
    for i in range(3):
        _py(tmp_path / f"m{i}.py")
    informe: dict = {}
    modulos = vault_onboard._scan_modules(tmp_path, 3, "python", 2, informe)
    assert len(modulos) == 2
    assert informe["truncated_by_max_modules"] == 1
    assert informe["beyond_depth"] == 1
    assert informe["beyond_depth_sample"] == ["a/b/c/d/e/hondo.py"]


def test_los_tests_no_ocupan_cupos_de_modulo_y_se_declaran(tmp_path):
    """El ciego de `rea`: `*Service.test.ts` se colaba como módulo `service`.

    `_infer_module_type` busca «service» en el stem antes de preguntar si el
    fichero es un test; con el cupo lleno, el núcleo quedaba fuera. El dueño
    de la clasificación es `clasificar_test` (C-03): se consume, no se copia.
    """
    _py(tmp_path / "src" / "orderService.ts", 30)
    _py(tmp_path / "src" / "order.test.ts")
    _py(tmp_path / "src" / "legacy" / "legacy.spec.ts")
    _py(tmp_path / "tests" / "setup.ts")
    informe: dict = {}
    modulos = vault_onboard._scan_modules(tmp_path, 3, "typescript", 20, informe)
    assert [m["file_path"] for m in modulos] == ["src/orderService.ts"]
    assert set(informe["test_files_excluded"]) == {
        "src/legacy/legacy.spec.ts", "src/order.test.ts",
    }
    assert informe["test_files_excluded_count"] == 2
    assert informe["test_dirs_skipped"] == 1


def test_confianza_declarada_solo_puede_bajar():
    cuerpo = "Fase del proyecto [[x-overview]] reconstruida."
    media = vault_onboard._make_frontmatter("t", "04_Sessions", [], {"confidence": "media"}, cuerpo)
    alta = vault_onboard._make_frontmatter("t", "04_Sessions", [], {"confidence": "alta"}, cuerpo)
    assert "confidence: media" in media and media.count("confidence:") == 1
    assert "confidence: alta" in alta
    sin_evidencia = vault_onboard._make_frontmatter("t", "04_Sessions", [], {"confidence": "media"}, "")
    assert "confidence: baja" in sin_evidencia


def test_cupo_se_reparte_entre_paquetes(tmp_path):
    for i in range(6):
        _py(tmp_path / "ANS" / "ans-core" / "src" / "ans_core" / f"c{i}.py", 50)
    _py(tmp_path / "ANS" / "ans-cli" / "src" / "ans_cli" / "cli_util.py", 5)
    _py(tmp_path / "ANS" / "ans-mcp" / "src" / "ans_mcp" / "mcp_util.py", 5)
    modulos = vault_onboard._scan_modules(tmp_path, 3, "python", 4, {})
    rutas = [m["file_path"] for m in modulos]
    assert len(rutas) == 4
    assert any("ans-cli" in r for r in rutas) and any("ans-mcp" in r for r in rutas)
