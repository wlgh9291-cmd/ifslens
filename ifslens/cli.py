"""Command line entry point."""

from __future__ import annotations

import argparse
import glob
import json
import os
import sys
from typing import Iterable, Optional

from . import __version__
from .budget import analyze
from .parser import parse_buildfile
from .report import FileResult, Report
from .report import html as html_report
from .report import json_out, sarif, text
from .rules import RULES, Options, check
from .spec import ATTRIBUTES

EXIT_OK = 0
EXIT_FINDINGS = 1
EXIT_USAGE = 2


def _expand(paths: Iterable[str]) -> list[str]:
    out: list[str] = []
    for path in paths:
        if any(ch in path for ch in "*?["):
            out.extend(sorted(glob.glob(path, recursive=True)))
        elif os.path.isdir(path):
            for root, _dirs, files in os.walk(path):
                for name in files:
                    if name.endswith(".build") or name.endswith(".bld"):
                        out.append(os.path.join(root, name))
        else:
            out.append(path)
    seen: set[str] = set()
    unique: list[str] = []
    for path in out:
        if path not in seen:
            seen.add(path)
            unique.append(path)
    return unique


def analyze_files(paths: list[str], options: Options, keep_source: bool = True) -> Report:
    report = Report(version=__version__)
    for path in paths:
        try:
            with open(path, "r", encoding="utf-8", errors="replace") as fh:
                source = fh.read()
        except OSError as exc:
            print(f"ifslens: cannot read {path}: {exc}", file=sys.stderr)
            continue
        buildfile, parse_diags = parse_buildfile(source, path)
        diagnostics = sorted(parse_diags + check(buildfile, options), key=lambda d: d.sort_key())
        layout = analyze(buildfile, root=options.root, sizes_path=options.sizes)
        report.files.append(
            FileResult(
                path=path,
                buildfile=buildfile,
                diagnostics=diagnostics,
                layout=layout,
                source=source if keep_source else "",
            )
        )
    return report


def _cmd_lint(args: argparse.Namespace) -> int:
    paths = _expand(args.files)
    if not paths:
        print("ifslens: no build files matched", file=sys.stderr)
        return EXIT_USAGE
    options = Options(root=args.root, sizes=args.sizes, strict=args.strict,
                      fail_on_info=args.fail_on_info)
    report = analyze_files(paths, options, keep_source=not args.no_frames)

    if args.format == "json":
        payload = json.dumps(json_out.render(report), indent=2, ensure_ascii=False)
    elif args.format == "sarif":
        payload = json.dumps(sarif.render(report), indent=2, ensure_ascii=False)
    else:
        color = sys.stdout.isatty() and not args.no_color
        payload = text.render(report, color=color, show_frames=not args.no_frames)

    if args.output:
        with open(args.output, "w", encoding="utf-8") as fh:
            fh.write(payload + "\n")
        if args.format == "sarif":
            print(f"ifslens: wrote SARIF to {args.output}")
        else:
            print(payload)
    else:
        print(payload)

    failed = report.error_count > 0
    if args.strict and report.warning_count > 0:
        failed = True
    if args.max_warnings is not None and report.warning_count > args.max_warnings:
        failed = True
    return EXIT_FINDINGS if failed else EXIT_OK


def _cmd_map(args: argparse.Namespace) -> int:
    paths = _expand([args.file])
    if not paths:
        print(f"ifslens: cannot find {args.file}", file=sys.stderr)
        return EXIT_USAGE
    options = Options(root=args.root, sizes=args.sizes)
    report = analyze_files(paths[:1], options)
    page = html_report.render(report, title=f"IFS Lens — {os.path.basename(paths[0])}")
    out = args.out or (os.path.splitext(paths[0])[0] + ".report.html")
    with open(out, "w", encoding="utf-8") as fh:
        fh.write(page)
    print(f"ifslens: wrote {out}")
    print(
        f"  {report.error_count} error(s), {report.warning_count} warning(s), "
        f"{report.note_count} note(s); estimated payload "
        f"{report.files[0].layout.total} bytes"
    )
    return EXIT_OK if report.error_count == 0 else EXIT_FINDINGS


def _cmd_explain(args: argparse.Namespace) -> int:
    target = args.what
    if not target or target == "--list":
        for rule_id, rule in RULES.items():
            print(f"{rule_id}  {rule.severity:<7} {rule.title}")
        print()
        print("attributes: " + ", ".join(sorted(ATTRIBUTES)))
        return EXIT_OK

    key = target.upper()
    rule = RULES.get(key)
    if rule:
        print(f"{rule.id}  {rule.title}  [{rule.severity}]  ({rule.category})")
        print()
        print(rule.summary)
        print()
        print(f"documentation: {rule.doc}")
        return EXIT_OK

    spec = ATTRIBUTES.get(target.lower())
    if spec:
        print(f"[{spec.name}]  {spec.kind}  {spec.value_hint}")
        print()
        print(spec.summary)
        print()
        print(f"applies to: {spec.applies_to}")
        print(f"documentation: {spec.doc}")
        return EXIT_OK

    print(f"ifslens: nothing called '{target}' (try --list)", file=sys.stderr)
    return EXIT_USAGE


def _cmd_lsp(_args: argparse.Namespace) -> int:
    from .lsp.server import run_stdio

    return run_stdio()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ifslens",
        description=(
            "Static analysis for QNX SDP 8.0 mkifs build files: catch the mistakes "
            "that otherwise show up as a build failure or a board that never finishes "
            "booting."
        ),
    )
    parser.add_argument("--version", action="version", version=f"ifslens {__version__}")
    sub = parser.add_subparsers(dest="command")

    lint = sub.add_parser("lint", help="analyze build files")
    lint.add_argument("files", nargs="+", help="build files, directories, or globs")
    lint.add_argument("--format", choices=("text", "json", "sarif"), default="text")
    lint.add_argument("--output", help="write the report to this file")
    lint.add_argument("--root", help="QNX_TARGET-like tree used to size host files")
    lint.add_argument("--sizes", help="JSON map of path -> byte size for host files")
    lint.add_argument("--strict", action="store_true", help="fail on warnings too")
    lint.add_argument("--fail-on-info", action="store_true", help="treat notes as warnings")
    lint.add_argument("--max-warnings", type=int, default=None, metavar="N")
    lint.add_argument("--no-color", action="store_true")
    lint.add_argument("--no-frames", action="store_true", help="omit source excerpts")
    lint.set_defaults(func=_cmd_lint)

    mapping = sub.add_parser("map", help="write a self-contained HTML image report")
    mapping.add_argument("file", help="build file to visualize")
    mapping.add_argument("--out", help="output html path")
    mapping.add_argument("--root", help="QNX_TARGET-like tree used to size host files")
    mapping.add_argument("--sizes", help="JSON map of path -> byte size")
    mapping.set_defaults(func=_cmd_map)

    explain = sub.add_parser("explain", help="describe a rule or an mkifs attribute")
    explain.add_argument("what", nargs="?", help="rule id (BOOT003) or attribute name (perms)")
    explain.set_defaults(func=_cmd_explain)

    lsp = sub.add_parser("lsp", help="run the editor language server on stdio")
    lsp.set_defaults(func=_cmd_lsp)
    return parser


def _utf8_console() -> None:
    """The report uses em dashes and arrows; legacy Windows code pages cannot encode them.

    A cp1252 console raises UnicodeEncodeError in the middle of the report, which leaves a
    Windows user with a traceback or with no output at all. Switch the console streams to
    UTF-8 when they are not already, and leave captures and files untouched.
    """
    for stream in (sys.stdout, sys.stderr):
        name = (getattr(stream, "encoding", "") or "").lower().replace("-", "")
        if name in ("utf8", "cp65001"):
            continue
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is None:
            continue
        try:
            reconfigure(encoding="utf-8", errors="replace")
        except (OSError, ValueError):
            pass


def main(argv: Optional[list[str]] = None) -> int:
    given = sys.argv[1:] if argv is None else list(argv)
    if given[:1] != ["lsp"]:
        _utf8_console()
    parser = build_parser()
    args = parser.parse_args(argv)
    if not getattr(args, "command", None):
        parser.print_help()
        return EXIT_USAGE
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
