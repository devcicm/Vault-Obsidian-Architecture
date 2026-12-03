#!/usr/bin/env python3
"""Adaptador histórico de ``vault_knowledge_save``.

La semántica de conocimiento vive en ``vault.autoria.conocimiento``. Este
archivo conserva detección de raíz, ledger e índices del modo checkout; no es
una dependencia de la operación instalada.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from vault.autoria.conocimiento import CATEGORIES, guardar_conocimiento
from vault_errors import emit_error, wrap_main, proyecto_registrado
from vault_io import atomic_write_text, get_vault_root, write_report
from vault_registry import section_default_type
from vault.autoria.repositorio import RepositorioAutoria
from vault.kernel import construir


def vault_knowledge_save(category: str, title: str, content: str,
                         project: Optional[str] = None, tags: Optional[List[str]] = None,
                         related: Optional[List[str]] = None,
                         topic: Optional[List[str]] = None) -> Dict[str, Any]:
    # ADR-0020 F1: el tópico se normaliza como un tag y se escribe aunque sea
    # nuevo; el sobre lo dice en `topic_warning` (AP-39: avisar, no rechazar).
    topicos, aviso = RepositorioAutoria(construir(None)).revisar_topicos(topic)
    # CN-04: el H1 lo pone `guardar_conocimiento` al renderizar, con `con_titulo`.
    result = guardar_conocimiento(
        get_vault_root(), category, title, content, project, tags, related,
        writer=atomic_write_text, report=write_report,
        tipo=section_default_type("07_Knowledge"),
        topic=topicos or None,
    )
    if result.get("ok") and topicos:
        result["topic"] = topicos
        if aviso:
            result["topic_warning"] = aviso
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description="Vault Knowledge Save Tool", allow_abbrev=False)
    parser.add_argument("--category", required=True, choices=CATEGORIES)
    parser.add_argument("--title")
    parser.add_argument("--content")
    parser.add_argument("--project", type=proyecto_registrado("vault_knowledge_save"),
                        help="Proyecto registrado de la nota; una nota con el mismo título y otro proyecto da IDENTITY_CONFLICT")
    parser.add_argument("--tags", nargs="*")
    parser.add_argument("--related", nargs="*",
                        help="Notas relacionadas: van a related: y como wikilinks en «Relacionado»")
    parser.add_argument("--topic", nargs="*",
                        help="Tópico(s) de la nota: de qué trata, aparte de su categoría (ADR-0020)")
    parser.add_argument("--scan-path")
    args = parser.parse_args()
    if args.scan_path:
        source = Path(args.scan_path)
        if not source.exists():
            print(json.dumps(
                emit_error("vault_knowledge_save", "SOURCE_NOT_FOUND", f"--scan-path no existe: {args.scan_path}"),
                ensure_ascii=False,
            ))
            return 1
        saved, skipped = [], []
        for path in list(source.rglob("*.md")) + list(source.rglob("*.txt")):
            try:
                result = vault_knowledge_save(args.category, path.stem.replace("-", " ").title(),
                                               path.read_text(encoding="utf-8"), args.project,
                                               args.tags, args.related, args.topic)
            except OSError as exc:
                skipped.append({"file": str(path), "reason": str(exc)})
                continue
            if result.get("ok"):
                saved.append(result["path"])
            else:
                skipped.append({"file": str(path), "reason": result.get("message", "unknown")})
        print(json.dumps({"ok": True, "scanned": len(saved) + len(skipped), "saved": saved,
                          "skipped": skipped}, ensure_ascii=False))
        return 0
    if not args.title or not args.content:
        parser.error("--title y --content son requeridos sin --scan-path")
    result = vault_knowledge_save(args.category, args.title, args.content, args.project,
                                  args.tags, args.related, args.topic)
    print(json.dumps(result, ensure_ascii=False))
    return 0 if result.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(wrap_main(main, "vault_knowledge_save"))
