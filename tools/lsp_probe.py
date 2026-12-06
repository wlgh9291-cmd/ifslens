#!/usr/bin/env python3
"""Print one `ifslens lsp` session: what an editor receives when it opens a build file.

    python3 tools/lsp_probe.py examples/broken.build

It starts the language server, sends initialize / initialized / didOpen over stdio,
and prints the publishDiagnostics notification and one hover response. The text it
prints is the server's own data, reshaped into one line per diagnostic so a human
can read the session; nothing is added that the server did not send.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SEVERITY = {1: "error", 2: "warning", 3: "info", 4: "hint"}


def frame(message: dict) -> bytes:
    body = json.dumps(message).encode("utf-8")
    return b"Content-Length: %d\r\n\r\n%s" % (len(body), body)


def read_message(stream) -> dict | None:
    length = None
    while True:
        line = stream.readline()
        if not line:
            return None
        line = line.strip()
        if not line:
            break
        if line.lower().startswith(b"content-length:"):
            length = int(line.split(b":", 1)[1])
    return json.loads(stream.read(length))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("build_file", nargs="?", default=str(ROOT / "examples" / "broken.build"))
    parser.add_argument("--limit", type=int, default=6, help="diagnostics to print")
    parser.add_argument("--hover", default="image", help="attribute to hover over")
    args = parser.parse_args()

    doc = pathlib.Path(args.build_file).resolve()
    text = doc.read_text(encoding="utf-8")
    uri = doc.as_uri()

    proc = subprocess.Popen(
        [sys.executable, "-m", "ifslens", "lsp"],
        cwd=ROOT,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
    )

    def send(message: dict) -> None:
        assert proc.stdin is not None
        proc.stdin.write(frame(message))
        proc.stdin.flush()

    send({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
        "processId": None, "rootUri": doc.parent.as_uri(), "capabilities": {}}})
    init = read_message(proc.stdout) or {}
    caps = init.get("result", {}).get("capabilities", {})
    print(f"→ initialize          sync {caps.get('textDocumentSync')}, "
          f"hover {caps.get('hoverProvider')}, "
          f"completion {bool(caps.get('completionProvider'))}")

    send({"jsonrpc": "2.0", "method": "initialized", "params": {}})
    send({"jsonrpc": "2.0", "method": "textDocument/didOpen", "params": {
        "textDocument": {"uri": uri, "languageId": "qnx-build", "version": 1, "text": text}}})
    print(f"→ textDocument/didOpen  {doc.name}")

    note = read_message(proc.stdout) or {}
    diagnostics = note.get("params", {}).get("diagnostics", [])
    print(f"← textDocument/publishDiagnostics  {len(diagnostics)} diagnostics")
    for diag in diagnostics[: args.limit]:
        start = diag["range"]["start"]
        message = diag["message"].splitlines()[0]
        severity = SEVERITY.get(diag.get("severity"), "?")
        print(f"   {start['line'] + 1:>3}:{start['character'] + 1:<3} {severity:<8} "
              f"{diag.get('code', ''):<8} {message}")

    lines = text.splitlines()
    try:
        line_no = next(i for i, line in enumerate(lines) if args.hover in line)
        char = lines[line_no].index(args.hover) + 1
    except (StopIteration, ValueError):
        line_no, char = 0, 0
    send({"jsonrpc": "2.0", "id": 2, "method": "textDocument/hover", "params": {
        "textDocument": {"uri": uri}, "position": {"line": line_no, "character": char}}})
    hover = read_message(proc.stdout) or {}
    result = hover.get("result")
    print(f"→ textDocument/hover    [{args.hover}=]  (line {line_no + 1})")
    if result:
        contents = result.get("contents")
        value = contents.get("value") if isinstance(contents, dict) else contents
        first = str(value).splitlines()[0] if value else ""
        print(f"← {first}")
    else:
        print("← (no documentation at that position)")

    send({"jsonrpc": "2.0", "id": 3, "method": "shutdown", "params": None})
    read_message(proc.stdout)
    send({"jsonrpc": "2.0", "method": "exit", "params": None})
    proc.wait(timeout=10)
    return 0


if __name__ == "__main__":
    sys.exit(main())
