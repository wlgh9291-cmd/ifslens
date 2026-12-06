"""Terminal output: compact, greppable, with a caret under the offending text."""

from __future__ import annotations

import os
from typing import Optional

from . import FileResult, Report

RESET = "\033[0m"
BOLD = "\033[1m"
DIM = "\033[2m"
RED = "\033[31m"
YELLOW = "\033[33m"
BLUE = "\033[34m"
GREEN = "\033[32m"

SEVERITY_COLOR = {"error": RED, "warning": YELLOW, "info": BLUE}
SEVERITY_MARK = {"error": "x", "warning": "!", "info": "i"}


def _code_frame(source: str, line: int, col: int, end_col: int, color: bool) -> list[str]:
    lines = source.splitlines()
    if line < 0 or line >= len(lines):
        return []
    text = lines[line]
    gutter = f"{line + 1:>5} | "
    out = [f"{DIM if color else ''}{gutter}{RESET if color else ''}{text}"]
    width = max(1, end_col - col)
    caret = " " * (len(gutter) + max(col, 0)) + "^" * min(width, max(len(text) - col, 1))
    out.append(f"{DIM if color else ''}{caret}{RESET if color else ''}")
    return out


def render(report: Report, color: bool = True, show_frames: bool = True) -> str:
    def c(code: str) -> str:
        return code if color else ""

    parts: list[str] = []
    header = f"{c(BOLD)}IFS Lens {report.version}{c(RESET)} — QNX 8.0 build file analysis"
    parts.append(header)

    for result in report.files:
        parts.append("")
        rel = result.path
        if result.diagnostics:
            counts = (
                f"{c(RED)}{len(result.errors)} error(s){c(RESET)}, "
                f"{c(YELLOW)}{len(result.warnings)} warning(s){c(RESET)}, "
                f"{len(result.notes)} note(s)"
            )
            parts.append(f"{c(BOLD)}{rel}{c(RESET)}  {counts}")
        else:
            parts.append(f"{c(BOLD)}{rel}{c(RESET)}  {c(GREEN)}clean{c(RESET)}")

        for diag in result.diagnostics:
            sev_color = c(SEVERITY_COLOR.get(diag.severity, ""))
            mark = SEVERITY_MARK.get(diag.severity, "-")
            loc = f"{diag.span.start.line + 1}:{diag.span.start.col + 1}"
            parts.append(
                f"  {sev_color}{mark}{c(RESET)} {loc:>7}  "
                f"{sev_color}{diag.rule_id}{c(RESET)}  {diag.message}"
            )
            if show_frames and result.source:
                for frame_line in _code_frame(
                    result.source, diag.span.line, diag.span.col, diag.span.end_col, color
                ):
                    parts.append("           " + frame_line)
            if diag.hint:
                parts.append(f"           {c(DIM)}→ {diag.hint}{c(RESET)}")

        layout = result.layout
        if layout.items:
            from ..spec import human_size

            total = human_size(layout.total)
            unknown = f", {layout.unknown} unsized" if layout.unknown else ""
            image = ""
            if layout.image is not None and layout.image.raw:
                image = f"  image={layout.image.raw}"
            parts.append(
                f"  {c(DIM)}estimate: {total} in {len(layout.items)} entries"
                f"{unknown}{image}{c(RESET)}"
            )

    parts.append("")
    summary = (
        f"{c(BOLD)}total{c(RESET)}: {len(report.files)} file(s), "
        f"{c(RED)}{report.error_count} error(s){c(RESET)}, "
        f"{c(YELLOW)}{report.warning_count} warning(s){c(RESET)}, "
        f"{report.note_count} note(s)"
    )
    parts.append(summary)
    return "\n".join(parts)
