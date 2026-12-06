#!/usr/bin/env python3
"""Render the markdown docs that are published on GitHub Pages.

`docs/index.html` is written by hand. This script turns the markdown pages into
HTML with the same warm paper styling the report uses, so the published site and
the `ifslens map` report look like one product.

    python3 tools/build_pages.py            # writes docs/codelab.html
    python3 tools/build_pages.py --check    # fails if the output is out of date

Only the standard library plus `markdown`, and only at build time: the published
site is static HTML, and the tool itself still has no runtime dependencies.
"""

from __future__ import annotations

import argparse
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"

PAGES = [("codelab.md", "codelab.html", "Codelab — IFS Lens")]

CSS = """
:root {
  --bg:#fbfaf7; --ink:#1f2421; --muted:#6b7280; --line:#e3ded2; --card:#ffffff;
  --accent:#c8322b; --code:#f3efe6;
}
* { box-sizing:border-box; }
body { margin:0; background:var(--bg); color:var(--ink);
  font-family: ui-sans-serif, system-ui, -apple-system, "Segoe UI", "Apple SD Gothic Neo", sans-serif;
  line-height:1.65; -webkit-font-smoothing:antialiased; }
.wrap { max-width:860px; margin:0 auto; padding:40px 24px 96px; }
a { color:var(--accent); text-decoration:none; border-bottom:1px solid rgba(200,50,43,.28); }
a:hover { border-bottom-color:var(--accent); }
.topbar { display:flex; align-items:baseline; justify-content:space-between; gap:16px;
  border-bottom:1px solid var(--line); padding-bottom:14px; margin-bottom:34px; }
.topbar .brand { font-weight:700; letter-spacing:-.01em; }
.topbar .brand span { color:var(--accent); }
.topbar nav a { margin-left:18px; font-size:14px; color:var(--muted); border-bottom:none; }
.topbar nav a:hover { color:var(--ink); }
h1 { font-size:34px; line-height:1.25; letter-spacing:-.02em; margin:0 0 22px; }
h2 { font-size:23px; letter-spacing:-.015em; margin:46px 0 12px; padding-top:10px; }
h3 { font-size:18px; margin:30px 0 8px; }
p { margin:0 0 15px; }
hr { border:0; border-top:1px solid var(--line); margin:38px 0; }
pre { background:#12161c; color:#d7dde5; padding:18px 20px; border-radius:10px; overflow-x:auto;
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size:13.5px;
  line-height:1.55; margin:0 0 18px; }
pre code { background:none; color:inherit; padding:0; font-size:inherit; }
code { background:var(--code); padding:1.5px 5px; border-radius:4px;
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size:.9em; }
table { width:100%; border-collapse:collapse; margin:0 0 20px; font-size:14.5px; }
th, td { text-align:left; padding:9px 12px; border-bottom:1px solid var(--line); vertical-align:top; }
th { color:var(--muted); font-weight:600; font-size:13px; text-transform:uppercase; letter-spacing:.04em; }
blockquote { margin:0 0 18px; padding:2px 0 2px 18px; border-left:3px solid var(--line); color:var(--muted); }
ul, ol { margin:0 0 18px; padding-left:22px; }
li { margin:0 0 7px; }
footer { margin-top:64px; padding-top:18px; border-top:1px solid var(--line);
  color:var(--muted); font-size:13px; }
"""

TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<style>{css}</style>
</head>
<body>
<div class="wrap">
<header class="topbar">
  <div class="brand">IFS <span>Lens</span></div>
  <nav><a href="./index.html">Overview</a><a href="./codelab.html">Codelab</a><a href="https://github.com/wlgh9291-cmd/ifslens">GitHub</a></nav>
</header>
<main>
{body}
</main>
<footer>IFS Lens — a static analyzer for QNX 8.0 mkifs build files. MIT licensed.
QNX is a trademark of BlackBerry Limited; this project is not affiliated with or endorsed by BlackBerry or QNX.</footer>
</div>
</body>
</html>
"""


def render(name: str, title: str) -> str:
    import markdown

    source = (DOCS / name).read_text(encoding="utf-8")
    body = markdown.markdown(
        source,
        extensions=["fenced_code", "tables", "sane_lists", "attr_list"],
        output_format="html5",
    )
    body = body.replace("<table>", '<div class="tablewrap"><table>').replace("</table>", "</table></div>")
    return TEMPLATE.format(title=title, css=CSS, body=body)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()

    stale = []
    for source, target, title in PAGES:
        out = render(source, title)
        path = DOCS / target
        if args.check:
            current = path.read_text(encoding="utf-8") if path.exists() else ""
            if current != out:
                stale.append(target)
        else:
            path.write_text(out, encoding="utf-8")
            print(f"wrote docs/{target} ({len(out):,} bytes)")

    if args.check and stale:
        print("out of date: " + ", ".join(stale) + " (run python3 tools/build_pages.py)")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
