"""Semantic checks for QNX build files.

Each check answers a question a QNX developer would otherwise answer by running
mkifs and reading the failure, or by flashing the board and watching the boot
stall. Rule ids and their documentation live in :mod:`ifslens.rules.catalog`.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from difflib import get_close_matches
from typing import Iterable, Optional

from ..budget import ImageLimits, Layout, analyze, parse_image
from ..model import BuildFile, Diagnostic, Entry, Position, ScriptLine, Span
from ..spec import (
    ATTRIBUTES,
    BOOTFILES,
    CPUS,
    DEFAULT_IMAGE_BASE,
    FILE_TYPES,
    INTERNAL_SCRIPT_COMMANDS,
    SCRIPT_MODIFIERS,
    UNSUPPORTED_KEYWORDS,
    human_size,
)
from .catalog import RULES

POWER_OF_TWO = re.compile(r"^[0-7]{1,4}$")
SYMBOLIC_PERMS = re.compile(r"^[ugoa]*[-+=][rwxXstgo]+(,[ugoa]*[-+=][rwxXstgo]+)*$")
MTIME = re.compile(r"^\d{4}-\d{2}-\d{2}-\d{2}:\d{2}:\d{2}$")


@dataclass
class Options:
    """Switchable behavior for a run."""

    root: Optional[str] = None
    sizes: Optional[str] = None
    strict: bool = False
    #: Treat information-only findings as errors (used by --strict in CI).
    fail_on_info: bool = False


def _diag(
    rule_id: str,
    message: str,
    span: Span,
    file: str,
    hint: Optional[str] = None,
    severity: Optional[str] = None,
) -> Diagnostic:
    rule = RULES[rule_id]
    return Diagnostic(
        rule_id=rule_id,
        severity=severity or rule.severity,
        message=message,
        span=span,
        hint=hint,
        doc=rule.doc,
        file=file,
        category=rule.category,
    )


def check(buildfile: BuildFile, options: Optional[Options] = None) -> list[Diagnostic]:
    """Run every check and return the findings, sorted by position."""

    opts = options or Options()
    layout = analyze(buildfile, root=opts.root, sizes_path=opts.sizes)
    ctx = _Context(buildfile=buildfile, layout=layout, options=opts)
    diagnostics: list[Diagnostic] = []

    for fn in (
        _check_attributes,
        _check_boot_section,
        _check_script,
        _check_image,
        _check_ownership,
        _check_duplicates,
    ):
        diagnostics.extend(fn(ctx))

    if opts.fail_on_info:
        for d in diagnostics:
            if d.severity == "info":
                d.severity = "warning"
    diagnostics.sort(key=lambda d: d.sort_key())
    return diagnostics


@dataclass
class _Context:
    buildfile: BuildFile
    layout: Layout
    options: Options


# --------------------------------------------------------------------------
# structure
# --------------------------------------------------------------------------


def _check_attributes(ctx: _Context) -> list[Diagnostic]:
    out: list[Diagnostic] = []
    known = list(ATTRIBUTES)
    for entry in ctx.buildfile.entries:
        seen: dict[str, int] = {}
        for attr in entry.own_attributes:
            spec = ATTRIBUTES.get(attr.name)
            if spec is None:
                suggestion = get_close_matches(attr.name, known, n=1, cutoff=0.75)
                hint = (
                    f"Did you mean '{suggestion[0]}'?"
                    if suggestion
                    else "See the mkifs attribute table for the full list."
                )
                out.append(
                    _diag(
                        "BLD010",
                        f"Unknown attribute '{attr.name}'",
                        attr.span,
                        ctx.buildfile.path,
                        hint,
                    )
                )
                continue
            if spec.kind == "boolean" and not attr.is_boolean:
                out.append(
                    _diag(
                        "BLD011",
                        f"'{attr.name}' is a boolean attribute and needs '+' or '-'",
                        attr.span,
                        ctx.buildfile.path,
                        f"Write [+{attr.name}] or [-{attr.name}].",
                    )
                )
        for attr in entry.own_attributes:
            spec = ATTRIBUTES.get(attr.name)
            if spec is None:
                continue
            if spec.kind == "value" and attr.is_boolean:
                out.append(
                    _diag(
                        "BLD011",
                        f"'{attr.name}' takes a value, not '+' or '-'",
                        attr.span,
                        ctx.buildfile.path,
                        f"Write {attr.name}=<value>.",
                    )
                )
        for attr in entry.own_attributes:
            seen[attr.name] = seen.get(attr.name, 0) + 1
            if seen[attr.name] == 2:
                out.append(
                    _diag(
                        "BLD012",
                        f"Attribute '{attr.name}' appears twice in one group",
                        attr.span,
                        ctx.buildfile.path,
                        "The last value wins; remove the earlier one.",
                    )
                )
        if entry.attribute_groups > 1:
            pass  # already reported by the parser as BLD002
    return out


# --------------------------------------------------------------------------
# boot section
# --------------------------------------------------------------------------


def _entry_text(entry: Entry, buildfile: BuildFile) -> Optional[str]:
    if entry.inline is not None:
        return entry.inline.text
    if entry.host:
        path = entry.host
        if not os.path.isabs(path):
            path = os.path.join(os.path.dirname(os.path.abspath(buildfile.path)), path)
        try:
            with open(path, "r", encoding="utf-8", errors="replace") as fh:
                return fh.read()
        except OSError:
            return None
    return None


def _boot_lines(text: str, base_line: int) -> list[tuple[int, str, str]]:
    """Split a bootfile body into (line, command, args) triples."""

    result: list[tuple[int, str, str]] = []
    for offset, raw in enumerate(text.splitlines()):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        # Strip a leading attribute/modifier group, e.g. [module=contextid].
        while line.startswith("["):
            end = line.find("]")
            if end == -1:
                break
            line = line[end + 1 :].strip()
        if not line:
            continue
        parts = line.split(None, 1)
        command = parts[0]
        args = parts[1] if len(parts) > 1 else ""
        result.append((base_line + offset, command, args))
    return result


def _parse_virtual(value: str) -> tuple[Optional[str], str, bool]:
    """Return (cpu, bootfile_name, name_was_explicit)."""

    text = value.strip()
    cpu: Optional[str] = None
    if "," in text or "/" in text:
        sep = "," if "," in text else "/"
        cpu, _, rest = text.partition(sep)
        cpu = cpu.strip() or None
        name = rest.strip()
    else:
        name = text
    if name:
        name = name.split()[0]
    return cpu, name, bool(name)


def _check_boot_section(ctx: _Context) -> list[Diagnostic]:
    out: list[Diagnostic] = []
    bf = ctx.buildfile
    boot_entries = bf.bootfiles

    if not boot_entries:
        out.append(
            _diag(
                "BOOT001",
                "No virtual= entry: this build file cannot produce a bootable image",
                Span(Position(0, 0), Position(0, 0)),
                bf.path,
                "Add a bootfile entry such as [virtual=aarch64le,elf] .boot = { ... }.",
            )
        )
        return out

    for extra in boot_entries[1:]:
        attr = extra.attr("virtual")
        out.append(
            _diag(
                "BOOT002",
                "More than one entry has virtual=; mkifs builds a single bootable image",
                attr.span if attr else extra.span,
                bf.path,
                "Keep one bootfile entry and remove the other.",
            )
        )

    primary = boot_entries[0]
    attr = primary.attr("virtual")
    value = primary.attr_value("virtual") or ""
    cpu, bootfile, explicit = _parse_virtual(value)

    if cpu is None:
        out.append(
            _diag(
                "BOOT006",
                "The bootfile does not name a CPU type, so PROCESSOR or x86_64 decides",
                attr.span,
                bf.path,
                f"Name it explicitly, for example [virtual={CPUS[0]},{bootfile or 'elf'}].",
            )
        )
    elif cpu not in CPUS:
        out.append(
            _diag(
                "BOOT007",
                f"Unknown CPU type '{cpu}'",
                attr.span,
                bf.path,
                f"QNX SDP 8.0 bootfiles here cover {', '.join(CPUS)}. A custom BSP may add more.",
                severity="warning",
            )
        )

    if explicit:
        normalized = bootfile if bootfile.endswith(".boot") else bootfile + ".boot"
        if normalized in BOOTFILES:
            supported, _ = BOOTFILES[normalized]
            if cpu and cpu in CPUS and cpu not in supported:
                out.append(
                    _diag(
                        "BOOT007",
                        f"{normalized} does not support {cpu} (only {', '.join(supported)})",
                        attr.span,
                        bf.path,
                        "Pick a bootfile that matches the target, for example elf.boot.",
                    )
                )
        elif bootfile:
            out.append(
                _diag(
                    "BOOT008",
                    f"'{bootfile}' is not one of the standard QNX SDP 8.0 bootfiles",
                    attr.span,
                    bf.path,
                    "Standard names: " + ", ".join(sorted(BOOTFILES)) + ".",
                )
            )

    text = _entry_text(primary, bf)
    if text is None:
        return out
    lines = _boot_lines(text, primary.inline.first_content_line if primary.inline else 0)
    if not lines:
        out.append(
            _diag(
                "BOOT009",
                "The bootfile has no executables",
                attr.span if attr else primary.span,
                bf.path,
                "The first line must be startup-* and the last must be procnto.",
            )
        )
        return out

    first_line, first_command, _ = lines[0]
    first_base = os.path.basename(first_command)
    if not first_base.startswith("startup-"):
        out.append(
            _diag(
                "BOOT003",
                f"The first bootfile executable is '{first_base}', not startup-*",
                Span(Position(first_line, 0), Position(first_line, max(len(first_command), 1))),
                bf.path,
                "The first executable must be the startup program for the board, "
                "for example startup-qemu-aarch64le.",
            )
        )

    proc_indexes = [
        idx for idx, (_, command, _) in enumerate(lines)
        if os.path.basename(command).startswith("procnto")
    ]
    if not proc_indexes:
        out.append(
            _diag(
                "BOOT004",
                "The bootfile never starts procnto",
                attr.span if attr else primary.span,
                bf.path,
                "End the bootfile with procnto-smp-instr (or another procnto variant).",
            )
        )
    elif proc_indexes[-1] != len(lines) - 1:
        line, command, _ = lines[proc_indexes[-1] + 1]
        out.append(
            _diag(
                "BOOT005",
                f"procnto is followed by '{os.path.basename(command)}' in the bootfile",
                Span(Position(line, 0), Position(line, max(len(command), 1))),
                bf.path,
                "The last bootfile entry must be procnto; start drivers from the boot script instead.",
            )
        )
    return out


# --------------------------------------------------------------------------
# boot script
# --------------------------------------------------------------------------


def _unquoted_features(text: str) -> list[tuple[str, int]]:
    """Find shell features that a boot script does not support."""

    features: list[tuple[str, int]] = []
    in_quote = False
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if ch == "\\" and i + 1 < n:
            i += 2
            continue
        if ch == '"':
            in_quote = not in_quote
            i += 1
            continue
        if not in_quote:
            two = text[i : i + 2]
            if two in ("&&", "||", "$("):
                features.append((two, i))
                i += 2
                continue
            if ch in "|<>`":
                features.append((ch, i))
                i += 1
                continue
            if ch in "*?":
                # Treat as a wildcard only when it looks like a glob token.
                token_start = i
                while token_start > 0 and not text[token_start - 1].isspace():
                    token_start -= 1
                token_end = i
                while token_end < n and not text[token_end].isspace():
                    token_end += 1
                token = text[token_start:token_end]
                if "*" in token or "?" in token:
                    features.append((ch, i))
                    i = token_end
                    continue
            if ch == "~" and (i == 0 or text[i - 1].isspace()):
                features.append(("~", i))
        i += 1
    return features


FEATURE_NAMES = {
    "|": "pipes",
    "||": "conditional chaining",
    ">": "output redirection",
    "<": "input redirection",
    "&&": "conditional chaining",
    "`": "command substitution",
    "$(": "command substitution",
    "*": "wildcards",
    "?": "wildcards",
    "~": "home directory expansion",
}


def _check_script(ctx: _Context) -> list[Diagnostic]:
    out: list[Diagnostic] = []
    bf = ctx.buildfile
    script_entries = bf.script_entries

    if len(script_entries) > 1:
        for entry in script_entries[1:]:
            attr = entry.attr("script")
            out.append(
                _diag(
                    "SCR003",
                    "This +script file is merged into the first one, and its name is not used",
                    attr.span if attr else entry.span,
                    bf.path,
                    f"The image keeps the name of '{script_entries[0].target}'.",
                )
            )

    for entry in script_entries:
        body = _entry_text(entry, bf)
        if body is None or not body.strip():
            out.append(
                _diag(
                    "SCR004",
                    "This entry is marked +script but has no commands",
                    entry.span,
                    bf.path,
                    "Add the commands that should run after procnto initializes.",
                )
            )

    available, imported_dirs, targets = _available_commands(bf)

    for sl in bf.scripts:
        if sl.comment or not sl.is_command:
            continue
        for modifier in sl.modifiers:
            name = modifier.lstrip("+-").split("=")[0]
            if name not in SCRIPT_MODIFIERS:
                out.append(
                    _diag(
                        "SCR005",
                        f"Unknown script modifier '[{modifier}]'",
                        Span(Position(sl.line, sl.col), Position(sl.line, sl.col + len(modifier) + 2)),
                        bf.path,
                        "Documented modifiers: " + ", ".join(sorted(SCRIPT_MODIFIERS)) + ".",
                    )
                )
        body_start = sl.text.find(sl.command or "")
        body = sl.text[body_start:] if body_start >= 0 else sl.text
        for feature, offset in _unquoted_features(body):
            col = (body_start if body_start >= 0 else 0) + offset
            out.append(
                _diag(
                    "SCR001",
                    f"Boot scripts do not support {FEATURE_NAMES.get(feature, feature)}",
                    Span(Position(sl.line, col), Position(sl.line, col + len(feature))),
                    bf.path,
                    "mkifs tokenizes the script and procnto runs it without a shell: "
                    "move this work into a program, or run it from a startup script on a filesystem.",
                )
            )
        if sl.command in UNSUPPORTED_KEYWORDS:
            col = sl.text.find(sl.command)
            out.append(
                _diag(
                    "SCR001",
                    "Boot scripts do not support branches or loops",
                    Span(Position(sl.line, max(col, 0)), Position(sl.line, max(col, 0) + len(sl.command))),
                    bf.path,
                    "Only straight-line command execution is supported.",
                )
            )
            continue
        command = sl.command or ""
        if command in INTERNAL_SCRIPT_COMMANDS:
            continue
        if command.startswith("/"):
            if targets and command not in targets:
                out.append(
                    _diag(
                        "SCR002",
                        f"'{command}' is not in the image",
                        Span(Position(sl.line, sl.col), Position(sl.line, sl.col + len(command))),
                        bf.path,
                        "Add the file to the image (or to a filesystem mounted before this line).",
                    )
                )
            continue
        if command in available:
            continue
        if imported_dirs:
            out.append(
                _diag(
                    "SCR002",
                    f"Cannot confirm that '{command}' is available before this line",
                    Span(Position(sl.line, sl.col), Position(sl.line, sl.col + len(command))),
                    bf.path,
                    "A directory import may supply it; check the import and the mount order.",
                    severity="info",
                )
            )
        else:
            out.append(
                _diag(
                    "SCR002",
                    f"'{command}' is not in the image, so this line cannot run",
                    Span(Position(sl.line, sl.col), Position(sl.line, sl.col + len(command))),
                    bf.path,
                    "Add the binary to the image, or mount a filesystem that provides it earlier.",
                )
            )
    return out


def _available_commands(bf: BuildFile) -> tuple[set[str], bool, set[str]]:
    available: set[str] = set()
    targets: set[str] = set()
    imported_dirs = False
    prefix = bf.prefix
    for entry in bf.entries:
        if entry.attributes_only or entry.target is None:
            continue
        target = entry.effective_target(prefix) or entry.target
        targets.add(target)
        name = os.path.basename(entry.target.rstrip("/"))
        if name:
            available.add(name)
        if entry.host:
            host_name = os.path.basename(entry.host.rstrip("/"))
            if host_name:
                available.add(host_name)
        if entry.file_type == "dir" and entry.host:
            imported_dirs = True
    return available, imported_dirs, targets


# --------------------------------------------------------------------------
# image layout
# --------------------------------------------------------------------------


def _check_image(ctx: _Context) -> list[Diagnostic]:
    out: list[Diagnostic] = []
    bf = ctx.buildfile
    layout = ctx.layout
    image_entry = next((e for e in bf.entries if e.attr_value("image") is not None), None)
    if image_entry is None:
        # Still warn when a big image sits at the default base.
        if layout.total > DEFAULT_IMAGE_BASE:
            out.append(
                _diag(
                    "IMG004",
                    f"Estimated image is {human_size(layout.total)} with no image= base",
                    Span(Position(0, 0), Position(0, 0)),
                    bf.path,
                    "The default base is 4 MB. A large compressed image can overlap itself "
                    "when it is decompressed; QNX suggests [image=0x1400000].",
                )
            )
        return out

    attr = image_entry.attr("image")
    limits = parse_image(image_entry.attr_value("image") or "")
    span = attr.span

    if not limits.parsed:
        out.append(
            _diag(
                "IMG007",
                f"Cannot parse image={limits.raw}",
                span,
                bf.path,
                "Expected [start_addr][-end_addr][,maxsize][=totalsize][%align], "
                "for example image=0x1400000 or image=0x400000,8m.",
            )
        )
        return out

    if limits.end is not None and limits.maxsize is not None:
        out.append(
            _diag(
                "IMG003",
                "image= sets both an end address and maxsize",
                span,
                bf.path,
                "Keep one limit so the two cannot disagree.",
            )
        )

    unknown_note = (
        f" ({layout.unknown} file(s) could not be sized, so this is a lower bound)"
        if layout.unknown
        else ""
    )
    severity = "error" if layout.complete else "warning"

    capacity = limits.capacity
    if capacity is not None and layout.total > capacity:
        out.append(
            _diag(
                "IMG001",
                f"Estimated image {human_size(layout.total)} exceeds the "
                f"{human_size(capacity)} between 0x{limits.effective_start:x} and "
                f"0x{limits.end:x}{unknown_note}",
                span,
                bf.path,
                "mkifs fails the build when the output passes the end address.",
                severity=severity,
            )
        )
    if limits.maxsize is not None and layout.total > limits.maxsize:
        out.append(
            _diag(
                "IMG002",
                f"Estimated image {human_size(layout.total)} exceeds maxsize "
                f"{human_size(limits.maxsize)}{unknown_note}",
                span,
                bf.path,
                "mkifs fails the build when the image passes maxsize.",
                severity=severity,
            )
        )

    base = limits.effective_start
    if limits.start is None and layout.total > DEFAULT_IMAGE_BASE:
        out.append(
            _diag(
                "IMG004",
                f"Estimated image {human_size(layout.total)} sits at the default 4 MB base",
                span,
                bf.path,
                "A compressed image this large can be overwritten by its own decompression. "
                "QNX suggests [image=0x1400000] (20 MB) as a safe base.",
            )
        )

    align = limits.effective_align
    if limits.align is not None and (align <= 0 or align & (align - 1)):
        out.append(
            _diag(
                "IMG005",
                f"Image alignment {align} is not a power of two",
                span,
                bf.path,
                "Use a power of two such as 4, 4096 or 65536.",
            )
        )
    align_valid = align > 0 and (align & (align - 1)) == 0
    if limits.start is not None and align_valid and align > 1 and base % align:
        out.append(
            _diag(
                "IMG006",
                f"Image base 0x{base:x} is not a multiple of the alignment {align}",
                span,
                bf.path,
                "Move the base to an aligned address.",
            )
        )
    return out


# --------------------------------------------------------------------------
# ownership, permissions, file type
# --------------------------------------------------------------------------


def _check_ownership(ctx: _Context) -> list[Diagnostic]:
    out: list[Diagnostic] = []
    bf = ctx.buildfile
    for entry in bf.entries:
        for attr in entry.own_attributes:
            if attr.is_boolean:
                continue
            value = (attr.value or "").strip()
            if attr.name == "perms":
                if value == "*":
                    continue
                if POWER_OF_TWO.match(value):
                    continue
                if SYMBOLIC_PERMS.match(value):
                    continue
                out.append(
                    _diag(
                        "OWN001",
                        f"'{value}' is not a valid permission value",
                        attr.span,
                        bf.path,
                        "Use an octal number such as 0644 or 0755, '*', or a symbolic mode.",
                    )
                )
            elif attr.name in ("uid", "gid"):
                if value == "*" or value.isdigit():
                    continue
                out.append(
                    _diag(
                        "OWN002",
                        f"{attr.name}={value} is not numeric",
                        attr.span,
                        bf.path,
                        "mkifs takes a numeric id or '*'; use the number the account has on the target.",
                    )
                )
            elif attr.name == "type":
                if value.lower() not in FILE_TYPES:
                    out.append(
                        _diag(
                            "OWN003",
                            f"Unrecognized file type '{value}'",
                            attr.span,
                            bf.path,
                            "Common values: " + ", ".join(FILE_TYPES) + ".",
                        )
                    )
            elif attr.name == "mtime":
                if value != "*" and not MTIME.match(value):
                    out.append(
                        _diag(
                            "OWN005",
                            f"mtime={value} is not a valid timestamp",
                            attr.span,
                            bf.path,
                            "Use '*' or YYYY-MM-DD-HH:MM:SS interpreted as UTC.",
                        )
                    )

        if entry.file_type == "link" and not entry.host:
            out.append(
                _diag(
                    "OWN004",
                    f"Link entry '{entry.target}' has no source",
                    entry.span,
                    bf.path,
                    "Write [type=link] target=source, for example libc.so=libc.so.2.",
                )
            )
    return out


# --------------------------------------------------------------------------
# duplicates
# --------------------------------------------------------------------------


def _check_duplicates(ctx: _Context) -> list[Diagnostic]:
    out: list[Diagnostic] = []
    bf = ctx.buildfile
    prefix = bf.prefix
    seen: dict[str, Entry] = {}
    for entry in bf.entries:
        if entry.attributes_only or entry.target is None:
            continue
        if entry.file_type == "dir":
            continue
        path = entry.effective_target(prefix)
        if path is None:
            continue
        first = seen.get(path)
        if first is None:
            seen[path] = entry
            continue
        both_ignore = first.flag("dupignore") is True and entry.flag("dupignore") is True
        if both_ignore:
            out.append(
                _diag(
                    "DUP002",
                    f"{path} is defined again; the earlier entry (line {first.span.line + 1}) is used",
                    entry.span,
                    bf.path,
                    "Both entries allow duplicates, so the later one is ignored.",
                )
            )
        else:
            out.append(
                _diag(
                    "DUP001",
                    f"{path} is already defined on line {first.span.line + 1}",
                    entry.span,
                    bf.path,
                    "mkifs stops with an error here. Use +dupignore on both entries only if "
                    "the override is intended.",
                )
            )
    return out
