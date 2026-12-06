"""A single-file HTML report: boot chain, image budget map, entries, findings.

No external assets, no JavaScript: the file opens from disk, attaches to a bug
report, or ships as a CI artifact.
"""

from __future__ import annotations

import html
import os
from datetime import datetime, timezone
from typing import Optional

from ..model import BuildFile, Entry
from ..spec import ATTRIBUTES, BOOTFILES, human_size
from . import FileResult, Report

KIND_LABEL = {
    "inline": "inline file",
    "host": "host file",
    "link": "link",
    "dir": "directory",
    "unknown": "unsized",
}
KIND_COLOR = {
    "inline": "#7b5bd6",
    "host": "#2f6f9f",
    "link": "#3f8f5f",
    "dir": "#b9b3a5",
    "unknown": "#cfc6b4",
}
SEVERITY_LABEL = {"error": "error", "warning": "warning", "info": "note"}


def _e(text: object) -> str:
    return html.escape(str(text), quote=True)


def _boot_chain(buildfile: BuildFile) -> list[str]:
    """The commands of the bootfile, in order."""

    entry: Optional[Entry] = next(iter(buildfile.bootfiles), None)
    if entry is None or entry.inline is None:
        return []
    commands: list[str] = []
    for raw in entry.inline.text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        while line.startswith("["):
            end = line.find("]")
            if end == -1:
                break
            line = line[end + 1 :].strip()
        if not line:
            continue
        if "=" in line.split(" ")[0]:
            continue  # env assignment
        commands.append(line.split()[0])
    return commands


def _segments(result: FileResult) -> str:
    layout = result.layout
    items = [i for i in layout.items if i.size and i.size > 0]
    total = sum(i.size for i in items) or 1
    width = 1000.0
    parts: list[str] = []
    x = 0.0
    for item in sorted(items, key=lambda i: (-(i.size or 0))):
        size = item.size or 0
        w = max(size / total * width, 0.6)
        color = KIND_COLOR.get(item.kind, "#999")
        label = os.path.basename(item.target.rstrip("/"))
        pct = size / total * 100
        if w >= 34:
            text = (
                f'<text x="{x + w / 2:.1f}" y="30" text-anchor="middle" '
                f'font-size="11" fill="#ffffff" font-family="ui-monospace,SFMono-Regular,Menlo,monospace">'
                f"{_e(label[:16])}</text>"
            )
        else:
            text = ""
        parts.append(
            f'<g><title>{_e(item.target)} — {human_size(size)} ({pct:.1f}%), {KIND_LABEL.get(item.kind, item.kind)}</title>'
            f'<rect x="{x:.1f}" y="12" width="{w:.1f}" height="24" rx="2" fill="{color}"/>'
            f"{text}</g>"
        )
        x += w
    if layout.unknown:
        parts.append(
            f'<rect x="{x:.1f}" y="12" width="{max(width - x, 2):.1f}" height="24" rx="2" '
            f'fill="url(#hatch)" stroke="#b8ae9b"/>'
        )
    return "".join(parts)


def _capacity(result: FileResult) -> str:
    layout = result.layout
    total = layout.total
    limits = layout.image
    if limits is None or (limits.maxsize is None and limits.capacity is None):
        return (
            f'<p class="muted">No size limit declared. '
            f"Estimated payload <strong>{_e(human_size(total))}</strong>"
            + (f" ({layout.unknown} unsized)" if layout.unknown else "")
            + ".</p>"
        )
    cap = limits.capacity if limits.capacity is not None else (limits.maxsize or 0)
    cap = max(cap, 1)
    pct = min(total / cap * 100, 140)
    over = total > cap
    bar_color = "#b3261e" if over else "#2f6f9f"
    return f"""
    <div class="cap-row">
      <div class="cap-bar"><div class="cap-fill" style="width:{min(pct, 100):.1f}%;background:{bar_color}"></div></div>
      <div class="cap-numbers"><strong>{_e(human_size(total))}</strong> of {_e(human_size(cap))}
        <span class="muted">({pct:.1f}%{' · over budget' if over else ''})</span></div>
    </div>"""


def _finding_card(diag) -> str:
    sev = diag.severity
    doc = f'<a class="rule" href="{_e(diag.doc)}" target="_blank" rel="noreferrer">{_e(diag.rule_id)}</a>'
    hint = f'<p class="hint">{_e(diag.hint)}</p>' if diag.hint else ""
    return f"""
    <article class="finding {sev}">
      <div class="finding-head">
        <span class="badge {sev}">{_e(SEVERITY_LABEL.get(sev, sev))}</span>
        {doc}
        <span class="muted">line {diag.span.start.line + 1}</span>
      </div>
      <p class="finding-msg">{_e(diag.message)}</p>
      {hint}
    </article>"""


def _entries_table(result: FileResult) -> str:
    rows = []
    for item in result.layout.items:
        size = human_size(item.size) if item.size is not None else "—"
        rows.append(
            f"<tr><td class='mono'>{_e(item.target)}</td>"
            f"<td class='mono muted'>{_e(item.source)}</td>"
            f"<td class='num'>{_e(size)}</td>"
            f"<td>{_e(KIND_LABEL.get(item.kind, item.kind))}</td>"
            f"<td class='num muted'>{item.line + 1}</td></tr>"
        )
    if not rows:
        return '<p class="muted">No file entries.</p>'
    return (
        "<table><thead><tr><th>Target path</th><th>Source</th><th class='num'>Size</th>"
        "<th>Kind</th><th class='num'>Line</th></tr></thead><tbody>"
        + "".join(rows)
        + "</tbody></table>"
    )


def render(report: Report, title: str = "IFS Lens report") -> str:
    generated = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    sections: list[str] = []
    for result in report.files:
        chain = _boot_chain(result.buildfile)
        chain_html = (
            ' <span class="arrow">→</span> '.join(
                f'<span class="chip{" startup" if c.startswith("startup-") else ""}'
                f'{" kernel" if c.startswith("procnto") else ""}">{_e(c)}</span>'
                for c in chain
            )
            or '<span class="muted">No bootfile commands.</span>'
        )
        limits = result.layout.image
        image_bits = []
        if limits is not None and limits.raw:
            image_bits.append(f"image={_e(limits.raw)}")
        if limits is not None and limits.effective_start:
            image_bits.append(f"base 0x{limits.effective_start:x}")
        findings = "".join(_finding_card(d) for d in result.diagnostics) or (
            '<p class="clean">No findings. This build file passes every IFS Lens rule.</p>'
        )
        sections.append(
            f"""
      <section class="file">
        <header class="file-head">
          <div>
            <h2 class="mono">{_e(os.path.basename(result.path))}</h2>
            <p class="muted mono path">{_e(result.path)}</p>
          </div>
          <div class="counts">
            <span class="pill error">{len(result.errors)} errors</span>
            <span class="pill warning">{len(result.warnings)} warnings</span>
            <span class="pill info">{len(result.notes)} notes</span>
          </div>
        </header>

        <div class="grid">
          <div class="card">
            <h3>Boot chain</h3>
            <p class="chain">{chain_html}</p>
            <p class="muted small">{_e(" · ".join(image_bits)) if image_bits else "no image= attribute"}</p>
          </div>
          <div class="card">
            <h3>Image budget</h3>
            {_capacity(result)}
            <svg viewBox="0 0 1000 48" preserveAspectRatio="none" class="map" role="img"
                 aria-label="Estimated image layout">
              <defs>
                <pattern id="hatch" width="6" height="6" patternTransform="rotate(45)" patternUnits="userSpaceOnUse">
                  <rect width="6" height="6" fill="#efe9dc"/>
                  <line x1="0" y1="0" x2="0" y2="6" stroke="#cfc6b4" stroke-width="2"/>
                </pattern>
              </defs>
              {_segments(result)}
            </svg>
            <div class="legend">
              {"".join(f'<span><i style="background:{KIND_COLOR[k]}"></i>{_e(v)}</span>' for k, v in KIND_LABEL.items())}
            </div>
          </div>
        </div>

        <div class="card">
          <h3>Entries ({len(result.layout.items)})</h3>
          {_entries_table(result)}
        </div>

        <div class="card">
          <h3>Findings ({len(result.diagnostics)})</h3>
          {findings}
        </div>
      </section>"""
        )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{_e(title)}</title>
<style>
  :root {{
    --bg:#fbfaf7; --ink:#1f2421; --muted:#6b7280; --line:#e3ded2; --card:#ffffff;
    --error:#b3261e; --warning:#9a5b00; --info:#205ea6; --accent:#c8322b;
  }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; background:var(--bg); color:var(--ink);
    font-family: ui-sans-serif, system-ui, -apple-system, "Segoe UI", "Apple SD Gothic Neo", sans-serif;
    line-height:1.55; -webkit-font-smoothing:antialiased; }}
  .wrap {{ max-width:1080px; margin:0 auto; padding:40px 22px 72px; }}
  .mono {{ font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; }}
  .muted {{ color:var(--muted); }}
  .small {{ font-size:12.5px; }}
  header.top {{ display:flex; align-items:baseline; justify-content:space-between; gap:16px;
    border-bottom:1px solid var(--line); padding-bottom:16px; margin-bottom:28px; }}
  .brand {{ display:flex; align-items:center; gap:10px; }}
  .mark {{ width:26px; height:26px; border-radius:6px; background:var(--accent);
    display:inline-block; position:relative; }}
  .mark:after {{ content:""; position:absolute; inset:7px; border:2px solid #fff; border-radius:50%; }}
  h1 {{ font-size:19px; margin:0; letter-spacing:-.01em; }}
  h2 {{ font-size:20px; margin:0; }}
  h3 {{ font-size:13px; text-transform:uppercase; letter-spacing:.08em; color:var(--muted);
    margin:0 0 12px; }}
  section.file {{ margin-bottom:40px; }}
  .file-head {{ display:flex; flex-wrap:wrap; gap:12px; align-items:flex-start;
    justify-content:space-between; margin-bottom:16px; }}
  .path {{ font-size:12.5px; margin:2px 0 0; }}
  .counts {{ display:flex; gap:6px; flex-wrap:wrap; }}
  .pill {{ font-size:12px; padding:3px 9px; border-radius:999px; border:1px solid var(--line);
    background:#fff; }}
  .pill.error {{ color:var(--error); border-color:#eccfcc; }}
  .pill.warning {{ color:var(--warning); border-color:#ecdfc6; }}
  .pill.info {{ color:var(--info); border-color:#cfdcec; }}
  .grid {{ display:grid; grid-template-columns:1fr 1fr; gap:14px; margin-bottom:14px; }}
  @media (max-width:760px) {{ .grid {{ grid-template-columns:1fr; }} }}
  .card {{ background:var(--card); border:1px solid var(--line); border-radius:12px;
    padding:16px 18px; margin-bottom:14px; }}
  .chain {{ margin:0 0 8px; display:flex; flex-wrap:wrap; align-items:center; gap:4px; }}
  .chip {{ font-family: ui-monospace, Menlo, monospace; font-size:12px; padding:2px 8px;
    border-radius:6px; background:#f1ede3; border:1px solid var(--line); }}
  .chip.startup {{ background:#eef4fb; border-color:#cfdcec; color:#1d4f8a; }}
  .chip.kernel {{ background:#f7eefb; border-color:#e3cfec; color:#6a2b86; }}
  .arrow {{ color:var(--muted); }}
  .cap-row {{ margin-bottom:12px; }}
  .cap-bar {{ height:10px; background:#efeadd; border-radius:6px; overflow:hidden; }}
  .cap-fill {{ height:100%; border-radius:6px; }}
  .cap-numbers {{ font-size:13px; margin-top:6px; }}
  .map {{ width:100%; height:48px; display:block; margin:6px 0 10px; }}
  .legend {{ display:flex; flex-wrap:wrap; gap:12px; font-size:12px; color:var(--muted); }}
  .legend i {{ display:inline-block; width:9px; height:9px; border-radius:2px; margin-right:5px; }}
  table {{ width:100%; border-collapse:collapse; font-size:13px; }}
  th {{ text-align:left; font-weight:600; color:var(--muted); font-size:11.5px;
    text-transform:uppercase; letter-spacing:.05em; border-bottom:1px solid var(--line); padding:6px 8px; }}
  td {{ padding:6px 8px; border-bottom:1px solid #f1ede3; vertical-align:top; }}
  td.num, th.num {{ text-align:right; white-space:nowrap; }}
  .finding {{ border-left:3px solid var(--line); padding:10px 0 10px 14px; margin-bottom:12px; }}
  .finding.error {{ border-color:var(--error); }}
  .finding.warning {{ border-color:var(--warning); }}
  .finding.info {{ border-color:var(--info); }}
  .finding-head {{ display:flex; align-items:center; gap:10px; font-size:12px; }}
  .badge {{ font-size:11px; text-transform:uppercase; letter-spacing:.06em; padding:1px 7px;
    border-radius:4px; color:#fff; }}
  .badge.error {{ background:var(--error); }}
  .badge.warning {{ background:var(--warning); }}
  .badge.info {{ background:var(--info); }}
  .rule {{ font-family: ui-monospace, Menlo, monospace; color:var(--ink); text-decoration:none;
    border-bottom:1px dotted var(--muted); }}
  .finding-msg {{ margin:6px 0 2px; }}
  .hint {{ margin:2px 0 0; color:var(--muted); font-size:13px; }}
  .clean {{ color:#2f6f4f; margin:0; }}
  footer {{ border-top:1px solid var(--line); margin-top:32px; padding-top:14px;
    font-size:12.5px; color:var(--muted); }}
</style>
</head>
<body>
<div class="wrap">
  <header class="top">
    <div class="brand"><span class="mark"></span><h1>IFS Lens — QNX 8.0 image report</h1></div>
    <span class="muted small">{_e(generated)}</span>
  </header>
  {"".join(sections)}
  <footer>
    Generated by IFS Lens {_e(report.version)} · static analysis of mkifs build files ·
    attribute semantics from the QNX SDP 8.0 documentation.
  </footer>
</div>
</body>
</html>
"""
