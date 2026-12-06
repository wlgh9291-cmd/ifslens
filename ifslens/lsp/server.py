"""A language server for QNX build files.

Editors speak LSP over stdio. This server keeps one document per open file,
re-runs the analyzer on every change, and publishes diagnostics, so mistakes
appear as you type instead of after mkifs fails.

Capabilities: full text sync, push diagnostics, hover, and completion for
attributes, bootfiles and CPU names.
"""

from __future__ import annotations

import json
import os
import sys
from typing import Any, Optional

from .. import __version__
from ..budget import analyze
from ..model import BuildFile, Span
from ..parser import parse_buildfile
from ..rules import Options, check
from ..spec import ATTRIBUTES, BOOTFILES, CPUS

SEVERITY = {"error": 1, "warning": 2, "info": 3}


def _utf16_len(text: str) -> int:
    return len(text.encode("utf-16-le")) // 2


def _position(text: str, line: int, col: int) -> dict[str, int]:
    lines = text.splitlines()
    if 0 <= line < len(lines):
        col = max(0, min(col, len(lines[line])))
        return {"line": line, "character": _utf16_len(lines[line][:col])}
    return {"line": max(line, 0), "character": 0}


def _range(document: str, span: Span) -> dict[str, Any]:
    start = _position(document, span.start.line, span.start.col)
    end = _position(document, span.end.line, span.end.col)
    if end["line"] == start["line"] and end["character"] <= start["character"]:
        end["character"] = start["character"] + 1
    return {"start": start, "end": end}


class Server:
    def __init__(self, stdin=None, stdout=None):
        self.stdin = stdin or sys.stdin.buffer
        self.stdout = stdout or sys.stdout.buffer
        self.documents: dict[str, str] = {}
        self.parsed: dict[str, BuildFile] = {}
        self.shutdown_requested = False

    # -- transport -----------------------------------------------------
    def send(self, payload: dict[str, Any]) -> None:
        body = json.dumps(payload).encode("utf-8")
        header = f"Content-Length: {len(body)}\r\n\r\n".encode("ascii")
        self.stdout.write(header + body)
        self.stdout.flush()

    def respond(self, msg_id: Any, result: Any) -> None:
        self.send({"jsonrpc": "2.0", "id": msg_id, "result": result})

    def error(self, msg_id: Any, code: int, message: str) -> None:
        self.send({"jsonrpc": "2.0", "id": msg_id, "error": {"code": code, "message": message}})

    def notify(self, method: str, params: Any) -> None:
        self.send({"jsonrpc": "2.0", "method": method, "params": params})

    def _read_message(self) -> Optional[dict[str, Any]]:
        headers: dict[str, str] = {}
        while True:
            line = self.stdin.readline()
            if not line:
                return None
            if line in (b"\r\n", b"\n"):
                break
            try:
                key, _, value = line.decode("ascii").partition(":")
                headers[key.strip().lower()] = value.strip()
            except UnicodeDecodeError:
                continue
        try:
            length = int(headers.get("content-length", "0"))
        except ValueError:
            return None
        if length <= 0:
            return None
        body = self.stdin.read(length)
        if not body:
            return None
        try:
            return json.loads(body.decode("utf-8"))
        except json.JSONDecodeError:
            return None

    # -- lifecycle -----------------------------------------------------
    def run(self) -> int:
        while True:
            message = self._read_message()
            if message is None:
                return 0
            method = message.get("method")
            msg_id = message.get("id")
            if method == "exit":
                return 0 if self.shutdown_requested else 1
            try:
                self.handle(method, msg_id, message.get("params") or {})
            except Exception as exc:  # keep the server alive for the editor
                if msg_id is not None:
                    self.error(msg_id, -32603, f"ifslens internal error: {exc}")

    def handle(self, method: Optional[str], msg_id: Any, params: dict[str, Any]) -> None:
        if method == "initialize":
            self.respond(
                msg_id,
                {
                    "capabilities": {
                        "textDocumentSync": 1,
                        "hoverProvider": True,
                        "completionProvider": {
                            "triggerCharacters": ["[", "=", "+", "-", ",", " "],
                            "resolveProvider": False,
                        },
                    },
                    "serverInfo": {"name": "ifslens", "version": __version__},
                },
            )
        elif method == "initialized":
            return
        elif method == "shutdown":
            self.shutdown_requested = True
            self.respond(msg_id, None)
        elif method == "textDocument/didOpen":
            doc = params.get("textDocument", {})
            uri = doc.get("uri", "")
            self.documents[uri] = doc.get("text", "")
            self.publish(uri)
        elif method == "textDocument/didChange":
            doc = params.get("textDocument", {})
            uri = doc.get("uri", "")
            changes = params.get("contentChanges", [])
            if changes:
                self.documents[uri] = changes[-1].get("text", self.documents.get(uri, ""))
                self.publish(uri)
        elif method == "textDocument/didSave":
            uri = params.get("textDocument", {}).get("uri", "")
            if uri in self.documents:
                self.publish(uri)
        elif method == "textDocument/didClose":
            uri = params.get("textDocument", {}).get("uri", "")
            self.documents.pop(uri, None)
            self.parsed.pop(uri, None)
            self.notify("textDocument/publishDiagnostics", {"uri": uri, "diagnostics": []})
        elif method == "textDocument/hover":
            self.respond(msg_id, self.hover(params))
        elif method == "textDocument/completion":
            self.respond(msg_id, self.completion(params))
        elif msg_id is not None:
            self.error(msg_id, -32601, f"unhandled method {method}")

    # -- analysis ------------------------------------------------------
    def analyze_document(self, uri: str) -> tuple[BuildFile, list]:
        text = self.documents.get(uri, "")
        path = uri.replace("file://", "") or uri
        buildfile, parse_diags = parse_buildfile(text, path)
        diagnostics = sorted(parse_diags + check(buildfile, Options()), key=lambda d: d.sort_key())
        self.parsed[uri] = buildfile
        return buildfile, diagnostics

    def publish(self, uri: str) -> None:
        text = self.documents.get(uri, "")
        _buildfile, diagnostics = self.analyze_document(uri)
        payload = []
        for d in diagnostics:
            item = {
                "range": _range(text, d.span),
                "severity": SEVERITY.get(d.severity, 2),
                "code": d.rule_id,
                "source": "ifslens",
                "message": d.message,
            }
            if d.hint:
                item["message"] += f"\n→ {d.hint}"
            payload.append(item)
        self.notify("textDocument/publishDiagnostics", {"uri": uri, "diagnostics": payload})

    # -- language features ---------------------------------------------
    def _word_at(self, text: str, line: int, character: int) -> tuple[str, int, int]:
        lines = text.splitlines()
        if not (0 <= line < len(lines)):
            return "", character, character
        row = lines[line]
        start = character
        while start > 0 and (row[start - 1].isalnum() or row[start - 1] in "_+-?."):
            start -= 1
        end = character
        while end < len(row) and (row[end].isalnum() or row[end] in "_+-?."):
            end += 1
        return row[start:end], start, end

    def hover(self, params: dict[str, Any]) -> Optional[dict[str, Any]]:
        text_doc = params.get("textDocument", {})
        uri = text_doc.get("uri", "")
        pos = params.get("position", {})
        line = pos.get("line", 0)
        character = pos.get("character", 0)
        text = self.documents.get(uri)
        if text is None:
            return None
        word, _start, _end = self._word_at(text, line, character)
        name = word.lstrip("+-?").split("=")[0]
        if name in ATTRIBUTES:
            spec = ATTRIBUTES[name]
            body = f"**[{spec.name}]** — {spec.kind}"
            if spec.value_hint:
                body += f" `{spec.value_hint}`"
            body += f"\n\n{spec.summary}\n\n[QNX SDP 8.0 reference]({spec.doc})"
            return {"contents": {"kind": "markdown", "value": body}, "range": _range(
                text, Span.from_pairs((line, _start), (line, _end))
            )}
        if name in BOOTFILES or f"{name}.boot" in BOOTFILES:
            key = name if name in BOOTFILES else f"{name}.boot"
            cpus, summary = BOOTFILES[key]
            body = f"**{key}** — {summary}\n\nCPU types: {', '.join(cpus)}"
            return {"contents": {"kind": "markdown", "value": body}, "range": _range(
                text, Span.from_pairs((line, _start), (line, _end))
            )}
        buildfile = self.parsed.get(uri)
        if buildfile is not None:
            layout = analyze(buildfile)
            sizes = {item.index: item.size for item in layout.items}
            for index, entry in enumerate(buildfile.entries):
                if entry.span.start.line == line:
                    target = entry.effective_target(buildfile.prefix)
                    size = sizes.get(index)
                    value = f"**{target or entry.target or 'entry'}**"
                    value += f"\n\nType: {entry.file_type}"
                    if size is not None:
                        value += f"\nEstimated size: {size} bytes"
                    if entry.inline is not None:
                        value += f"\nInline body: {entry.inline.size_bytes} bytes"
                    return {"contents": {"kind": "markdown", "value": value}}
        return None

    def completion(self, params: dict[str, Any]) -> dict[str, Any]:
        text_doc = params.get("textDocument", {})
        uri = text_doc.get("uri", "")
        pos = params.get("position", {})
        line = pos.get("line", 0)
        character = pos.get("character", 0)
        text = self.documents.get(uri, "")
        lines = text.splitlines()
        row = lines[line] if 0 <= line < len(lines) else ""
        prefix = row[:character]

        items: list[dict[str, Any]] = []
        if "virtual=" in prefix:
            for cpu in CPUS:
                for bootfile in ("elf", "raw", "srec"):
                    if f"{bootfile}.boot" in BOOTFILES and cpu in BOOTFILES[f"{bootfile}.boot"][0]:
                        items.append(
                            {
                                "label": f"{cpu},{bootfile}",
                                "kind": 12,
                                "detail": BOOTFILES[f"{bootfile}.boot"][1],
                                "documentation": {"kind": "markdown", "value": f"[virtual={cpu},{bootfile}]"},
                            }
                        )
            for bootfile, (cpus, summary) in BOOTFILES.items():
                items.append(
                    {
                        "label": bootfile,
                        "kind": 12,
                        "detail": f"CPU: {', '.join(cpus)}",
                        "documentation": {"kind": "markdown", "value": summary},
                    }
                )
            return {"isIncomplete": False, "items": items}

        if "[" in prefix and "]" not in prefix:
            used = {
                word.lstrip("+-?").split("=")[0]
                for word in prefix[prefix.rfind("[") + 1 :].split()
            }
            for name, spec in ATTRIBUTES.items():
                if name in used:
                    continue
                label = name if spec.kind == "value" else f"+{name}"
                items.append(
                    {
                        "label": label,
                        "kind": 6,
                        "detail": spec.kind + (f" {spec.value_hint}" if spec.value_hint else ""),
                        "documentation": {"kind": "markdown", "value": spec.summary},
                        "insertText": f"{label}=" if spec.kind == "value" else label,
                    }
                )
            return {"isIncomplete": False, "items": items}

        for name, spec in ATTRIBUTES.items():
            items.append(
                {
                    "label": f"[{name}]",
                    "kind": 15,
                    "detail": spec.summary[:80],
                    "documentation": {"kind": "markdown", "value": spec.summary},
                }
            )
        return {"isIncomplete": False, "items": items}


def run_stdio() -> int:
    return Server().run()
