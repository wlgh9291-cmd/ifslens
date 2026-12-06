"""JSON output for scripts, CI dashboards, and the HTML report builder."""

from __future__ import annotations

from typing import Any

from . import FileResult, Report


def file_dict(result: FileResult) -> dict[str, Any]:
    layout = result.layout
    image = None
    if layout.image is not None and layout.image.raw:
        image = {
            "raw": layout.image.raw,
            "start": layout.image.effective_start,
            "end": layout.image.end,
            "maxsize": layout.image.maxsize,
            "align": layout.image.effective_align,
        }
    return {
        "path": result.path,
        "diagnostics": [
            {
                "ruleId": d.rule_id,
                "severity": d.severity,
                "category": d.category,
                "message": d.message,
                "hint": d.hint,
                "doc": d.doc,
                "line": d.span.start.line + 1,
                "column": d.span.start.col + 1,
                "endColumn": d.span.end_col + 1,
            }
            for d in result.diagnostics
        ],
        "image": image,
        "estimate": {
            "bytes": layout.total,
            "unknownFiles": layout.unknown,
            "complete": layout.complete,
            "prefix": layout.prefix,
            "mount": layout.mount,
            "entries": [
                {
                    "target": item.target,
                    "source": item.source,
                    "bytes": item.size,
                    "kind": item.kind,
                    "line": item.line + 1,
                }
                for item in layout.items
            ],
        },
    }


def render(report: Report) -> dict[str, Any]:
    return {
        "tool": {"name": "ifslens", "version": report.version},
        "files": [file_dict(f) for f in report.files],
        "summary": {
            "files": len(report.files),
            "errors": report.error_count,
            "warnings": report.warning_count,
            "notes": report.note_count,
        },
    }
