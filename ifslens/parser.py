"""A parser for QNX ``mkifs`` build files.

The parser is deliberately line oriented, because that is how mkifs reads a
build file: attributes and a file specification on one line, and inline files
as brace blocks whose contents mkifs copies verbatim.

It produces :class:`ifslens.model.BuildFile` plus a list of *parse*
diagnostics. Semantic checks live in :mod:`ifslens.rules`.
"""

from __future__ import annotations

import os
import shlex
from typing import Optional

from .model import (
    Attribute,
    BuildFile,
    Diagnostic,
    Entry,
    InlineFile,
    Position,
    ScriptLine,
    Span,
)
from .spec import MKIFS_DOC, SCRIPT_DOC

BOOL_NAMES = ("autolink", "big_pages", "bigendian", "dupignore", "followlink",
              "include", "keeplinked", "optional", "page_align", "raw", "script")


def _span(line: int, col: int, end_col: int) -> Span:
    return Span(Position(line, col), Position(line, max(end_col, col)))


def _parse_attr_group(text: str, base_col: int, line_no: int):
    """Split one ``[...]`` body into attributes.

    Returns (attributes, problems) where problems are (message, col, end_col,
    rule_id). Quoted values may contain spaces, as in
    ``virtual="aarch64le,srec -b"``.
    """

    attributes: list[Attribute] = []
    problems: list[tuple[str, int, int, str]] = []

    i = 0
    n = len(text)
    while i < n:
        # skip whitespace between tokens
        while i < n and text[i].isspace():
            i += 1
        if i >= n:
            break
        tok_start = i
        buf: list[str] = []
        quoted = False
        in_quote = False
        unterminated = False
        while i < n and (in_quote or not text[i].isspace()):
            ch = text[i]
            if in_quote:
                if ch == "\\" and i + 1 < n:
                    buf.append(text[i + 1])
                    i += 2
                    continue
                if ch == '"':
                    in_quote = False
                    i += 1
                    continue
                buf.append(ch)
                i += 1
                continue
            if ch == '"':
                in_quote = True
                quoted = True
                i += 1
                continue
            if ch == "\\" and i + 1 < n:
                buf.append(text[i + 1])
                i += 2
                continue
            buf.append(ch)
            i += 1
        if in_quote:
            unterminated = True
        token = "".join(buf)
        tok_end = i
        col = base_col + tok_start
        end_col = base_col + tok_end

        conditional = False
        if token.startswith("?"):
            conditional = True
            token = token[1:]
            col += 1

        if not token:
            continue

        if token[0] in "+-":
            name = token[1:]
            if not name:
                problems.append(("Attribute group has a bare + or -", col, end_col, "BLD004"))
                continue
            attributes.append(
                Attribute(
                    name=name,
                    boolean=token[0] == "+",
                    conditional=conditional,
                    span=_span(line_no, col, end_col),
                )
            )
            continue

        if "=" in token:
            name, _, value = token.partition("=")
            if not name:
                problems.append(("Attribute has no name before '='", col, end_col, "BLD003"))
                continue
            if not value:
                problems.append(
                    (
                        f"Attribute '{name}' is missing a value after '='",
                        col,
                        end_col,
                        "BLD003",
                    )
                )
            attributes.append(
                Attribute(
                    name=name,
                    value=value,
                    quoted=quoted,
                    conditional=conditional,
                    span=_span(line_no, col, end_col),
                    unterminated_quote=unterminated,
                )
            )
            continue

        problems.append(
            (
                f"'{token}' is not a valid attribute: value attributes need '=', "
                "and boolean attributes need '+' or '-'",
                col,
                end_col,
                "BLD004",
            )
        )

    return attributes, problems


def _find_unquoted(text: str, needle: str) -> int:
    """Index of ``needle`` outside double quotes, or -1."""

    in_quote = False
    i = 0
    while i < len(text):
        ch = text[i]
        if ch == "\\" and i + 1 < len(text):
            i += 2
            continue
        if ch == '"':
            in_quote = not in_quote
        elif not in_quote and text.startswith(needle, i):
            return i
        i += 1
    return -1


def _strip_quotes(text: str) -> str:
    t = text.strip()
    if len(t) >= 2 and t[0] == '"' and t[-1] == '"':
        return t[1:-1]
    return t


def _merge_attributes(carried: list[Attribute], own: list[Attribute]) -> list[Attribute]:
    """Apply per-file attributes on top of the attributes carried from earlier lines."""

    merged: list[Attribute] = list(carried)
    for attr in own:
        replaced = False
        for idx, existing in enumerate(merged):
            if existing.name == attr.name:
                merged[idx] = attr
                replaced = True
                break
        if not replaced:
            merged.append(attr)
    return merged


def parse_buildfile(text: str, path: str = "<buildfile>") -> tuple[BuildFile, list[Diagnostic]]:
    """Parse build file text into a model, collecting structural problems."""

    bf = BuildFile(path=path, text=text)
    diagnostics: list[Diagnostic] = []
    lines = text.splitlines()
    carried: list[Attribute] = []
    i = 0
    n = len(lines)

    def add_problem(line_no: int, col: int, end_col: int, message: str, rule: str, hint: str = ""):
        diagnostics.append(
            Diagnostic(
                rule_id=rule,
                severity="error",
                message=message,
                span=_span(line_no, col, end_col),
                hint=hint or None,
                doc=f"{MKIFS_DOC}#mkifs__Buildfiles",
                file=path,
                category="structure",
            )
        )

    while i < n:
        raw = lines[i]
        stripped = raw.strip()
        if not stripped:
            i += 1
            continue
        if stripped.startswith("#"):
            i += 1
            continue

        # Attributes at the start of the line, possibly more than one group.
        col = 0
        while col < len(raw) and raw[col].isspace():
            col += 1
        attrs: list[Attribute] = []
        groups = 0
        while col < len(raw) and raw[col] == "[":
            end = _find_closing_bracket(raw, col)
            if end == -1:
                add_problem(
                    i,
                    col,
                    len(raw),
                    "Attribute group is not closed with ']'",
                    "BLD001",
                    "Close the attribute list, for example [uid=0 gid=0].",
                )
                break
            body = raw[col + 1 : end]
            parsed, problems = _parse_attr_group(body, col + 1, i)
            for message, pcol, pend, rule in problems:
                add_problem(i, pcol, pend, message, rule)
            attrs.extend(parsed)
            groups += 1
            col = end + 1
            while col < len(raw) and raw[col].isspace():
                col += 1

        rest = raw[col:]
        rest_stripped = rest.strip()

        if not rest_stripped:
            # Attribute line that applies to all following entries.
            carried = _merge_attributes(carried, attrs)
            entry = Entry(
                attributes=list(carried),
                own_attributes=attrs,
                attributes_only=True,
                attribute_groups=groups,
                raw=raw,
                line_text=raw,
                span=_span(i, 0, len(raw)),
            )
            bf.entries.append(entry)
            i += 1
            continue

        entry = Entry(
            attributes=_merge_attributes(carried, attrs),
            own_attributes=attrs,
            attribute_groups=groups,
            raw=raw,
            line_text=raw,
            span=_span(i, 0, len(raw)),
        )

        eq = _find_unquoted(rest_stripped, "=")
        inline_body: Optional[str] = None
        if eq != -1:
            entry.target = _strip_quotes(rest_stripped[:eq])
            value = rest_stripped[eq + 1 :].strip()
            if value.startswith("{"):
                inline_body = value[1:]
                if inline_body.strip():
                    entry.trailing = inline_body.strip()
            elif value == "":
                add_problem(
                    i,
                    col,
                    len(raw),
                    f"Entry '{entry.target}' has '=' but no host path or inline body",
                    "BLD005",
                    "Write 'target = host_path' or 'target = { ... }'.",
                )
            else:
                entry.host = _strip_quotes(value)
        else:
            entry.target = _strip_quotes(rest_stripped)
            if entry.target.endswith("{"):
                entry.target = entry.target[:-1].strip()
                inline_body = ""

        if groups > 1:
            add_problem(
                i,
                0,
                len(raw),
                f"{groups} separate attribute groups on one entry: mkifs only applies "
                "the first bracket, so the rest are read as part of the file name",
                "BLD002",
                "Combine them into one group: [uid=0 gid=0 perms=0644] file",
            )

        if inline_body is not None:
            open_line = i
            content_on_brace = bool(inline_body.strip())
            body_lines: list[str] = []
            j = i + 1
            closed = False
            while j < n:
                if lines[j].strip() == "}":
                    closed = True
                    break
                body_lines.append(lines[j])
                j += 1
            if not closed:
                add_problem(
                    open_line,
                    0,
                    len(raw),
                    "Inline file is never closed with '}'",
                    "BLD006",
                    "Put a line containing only '}' after the contents.",
                )
            if content_on_brace:
                add_problem(
                    open_line,
                    0,
                    len(raw),
                    "Inline file contents must not be on the same line as '{'",
                    "BLD007",
                    "Move the first content line below the opening brace.",
                )
            entry.inline = InlineFile(
                text="\n".join(body_lines) + ("\n" if body_lines else ""),
                open_line=open_line,
                close_line=j if closed else None,
                content_on_brace_line=content_on_brace,
                first_content_line=open_line + 1,
            )
            i = j + 1 if closed else n
        else:
            i += 1

        bf.entries.append(entry)

    bf.scripts = _parse_scripts(bf, diagnostics, lines)
    _check_comment_spacing(bf, lines, diagnostics, path)
    return bf, diagnostics


def _find_closing_bracket(line: str, start: int) -> int:
    """Index of the ']' that closes the group opened at ``start``."""

    in_quote = False
    i = start + 1
    while i < len(line):
        ch = line[i]
        if ch == "\\" and i + 1 < len(line):
            i += 2
            continue
        if ch == '"':
            in_quote = not in_quote
        elif ch == "]" and not in_quote:
            return i
        i += 1
    return -1


def _parse_scripts(
    bf: BuildFile, diagnostics: list[Diagnostic], lines: list[str]
) -> list[ScriptLine]:
    """Parse the boot script entries into script lines."""

    result: list[ScriptLine] = []
    base_dir = os.path.dirname(os.path.abspath(bf.path)) if bf.path not in ("", "<buildfile>") else "."

    for entry in bf.script_entries:
        text = None
        base_line = 0
        if entry.inline is not None:
            text = entry.inline.text
            base_line = entry.inline.first_content_line
        elif entry.host:
            host_path = entry.host
            if not os.path.isabs(host_path):
                host_path = os.path.join(base_dir, host_path)
            try:
                with open(host_path, "r", encoding="utf-8", errors="replace") as fh:
                    text = fh.read()
            except OSError:
                diagnostics.append(
                    Diagnostic(
                        rule_id="BLD008",
                        severity="warning",
                        message=(
                            f"Boot script file '{entry.host}' was not found next to the "
                            "build file, so its contents were not analyzed"
                        ),
                        span=entry.span,
                        hint="Pass --root or run the analyzer where the host tree exists.",
                        doc=SCRIPT_DOC,
                        file=bf.path,
                        category="structure",
                    )
                )
                continue
        if text is None:
            continue

        for offset, raw_line in enumerate(text.splitlines()):
            line_no = base_line + offset
            parsed = _parse_script_line(raw_line, line_no)
            if parsed is not None:
                result.append(parsed)
    return result


def _parse_script_line(raw: str, line_no: int) -> Optional[ScriptLine]:
    stripped = raw.strip()
    if not stripped:
        return None
    sl = ScriptLine(text=raw, line=line_no, col=raw.find(stripped) if stripped else 0)
    if stripped.startswith("#"):
        sl.comment = True
        return sl

    body = stripped
    if body.startswith("["):
        end = body.find("]")
        if end != -1:
            for mod in body[1:end].split():
                sl.modifiers.append(mod)
            body = body[end + 1 :].strip()

    # A trailing & runs the command in the background; && is not supported at all.
    if body.endswith("&") and not body.endswith("&&") and not body.endswith("\\&"):
        sl.background = True
        body = body[:-1].strip()

    if not body:
        return sl

    try:
        tokens = shlex.split(body, posix=True)
    except ValueError:
        tokens = body.split()

    if len(tokens) == 1 and "=" in tokens[0] and not tokens[0].startswith("/"):
        name, _, value = tokens[0].partition("=")
        if name and name.replace("_", "").isalnum():
            sl.assignment = (name, value)
            return sl

    if tokens:
        sl.command = tokens[0]
        sl.args = tokens[1:]
    return sl


def _check_comment_spacing(
    bf: BuildFile, lines: list[str], diagnostics: list[Diagnostic], path: str
) -> None:
    """mkifs needs a space between an entry and a '#' comment."""

    for idx, raw in enumerate(lines):
        if "#" not in raw:
            continue
        # Ignore comment lines and inline file bodies.
        if raw.strip().startswith("#"):
            continue
        inside_inline = False
        for entry in bf.entries:
            if entry.inline is not None:
                first = entry.inline.open_line
                last = entry.inline.close_line
                if last is not None and first < idx < last:
                    inside_inline = True
                    break
                if last is None and idx > first:
                    inside_inline = True
                    break
        if inside_inline:
            continue
        pos = raw.find("#")
        if pos > 0 and not raw[pos - 1].isspace():
            diagnostics.append(
                Diagnostic(
                    rule_id="BLD009",
                    severity="warning",
                    message=(
                        "A '#' comment must be separated from the entry by a space; "
                        "otherwise mkifs reads it as part of the file name"
                    ),
                    span=_span(idx, pos, len(raw)),
                    hint="Add a space before '#', or quote the file name.",
                    doc=f"{MKIFS_DOC}#mkifs__Buildfiles",
                    file=path,
                    category="structure",
                )
            )
