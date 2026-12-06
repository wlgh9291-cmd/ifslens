"""End-to-end test of the language server over its real stdio transport."""

import json
import os
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)


class LspClient:
    def __init__(self, proc):
        self.proc = proc
        self.next_id = 1

    def send(self, payload):
        body = json.dumps(payload).encode("utf-8")
        self.proc.stdin.write(f"Content-Length: {len(body)}\r\n\r\n".encode("ascii") + body)
        self.proc.stdin.flush()

    def request(self, method, params):
        msg_id = self.next_id
        self.next_id += 1
        self.send({"jsonrpc": "2.0", "id": msg_id, "method": method, "params": params})
        return msg_id

    def read(self):
        headers = {}
        while True:
            line = self.proc.stdout.readline()
            if not line:
                return None
            if line in (b"\r\n", b"\n"):
                break
            key, _, value = line.decode("ascii").partition(":")
            headers[key.strip().lower()] = value.strip()
        body = self.proc.stdout.read(int(headers["content-length"]))
        return json.loads(body.decode("utf-8"))

    def read_until_response(self, msg_id):
        while True:
            message = self.read()
            if message is None:
                raise AssertionError("server closed the stream")
            if message.get("id") == msg_id and ("result" in message or "error" in message):
                return message

    def read_notification(self, method):
        while True:
            message = self.read()
            if message is None:
                raise AssertionError("server closed the stream")
            if message.get("method") == method:
                return message


BROKEN = """[uid=0] [gid=0] etc/x
[+script] s = {
    ls /proc/boot | wc -l
}
"""


class LspTests(unittest.TestCase):
    def setUp(self):
        self.proc = subprocess.Popen(
            [sys.executable, "-m", "ifslens", "lsp"],
            cwd=ROOT,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        self.client = LspClient(self.proc)

    def tearDown(self):
        try:
            self.client.send({"jsonrpc": "2.0", "method": "exit"})
        except Exception:
            pass
        try:
            self.proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            self.proc.kill()

    def test_initialize_and_diagnostics(self):
        msg_id = self.client.request(
            "initialize", {"processId": os.getpid(), "rootUri": None, "capabilities": {}}
        )
        response = self.client.read_until_response(msg_id)
        capabilities = response["result"]["capabilities"]
        self.assertTrue(capabilities["hoverProvider"])
        self.assertIn("triggerCharacters", capabilities["completionProvider"])

        self.client.send({"jsonrpc": "2.0", "method": "initialized", "params": {}})
        uri = "file:///tmp/broken.build"
        self.client.send(
            {
                "jsonrpc": "2.0",
                "method": "textDocument/didOpen",
                "params": {"textDocument": {"uri": uri, "languageId": "qnx-build", "version": 1, "text": BROKEN}},
            }
        )
        notification = self.client.read_notification("textDocument/publishDiagnostics")
        diagnostics = notification["params"]["diagnostics"]
        codes = {d["code"] for d in diagnostics}
        self.assertIn("BLD002", codes)
        self.assertIn("SCR001", codes)
        self.assertGreaterEqual(diagnostics[0]["range"]["start"]["line"], 0)

        shutdown_id = self.client.request("shutdown", {})
        self.client.read_until_response(shutdown_id)

    def test_hover_and_completion(self):
        self.client.request("initialize", {"processId": os.getpid(), "rootUri": None, "capabilities": {}})
        self.client.send({"jsonrpc": "2.0", "method": "initialized", "params": {}})
        uri = "file:///tmp/hover.build"
        text = "[virtual=aarch64le,elf] boot = {\n startup-x\n procnto\n}\n"
        self.client.send(
            {
                "jsonrpc": "2.0",
                "method": "textDocument/didOpen",
                "params": {"textDocument": {"uri": uri, "languageId": "qnx-build", "version": 1, "text": text}},
            }
        )
        self.client.read_notification("textDocument/publishDiagnostics")

        hover_id = self.client.request(
            "textDocument/hover",
            {"textDocument": {"uri": uri}, "position": {"line": 0, "character": 4}},
        )
        hover = self.client.read_until_response(hover_id)
        self.assertIn("virtual", hover["result"]["contents"]["value"])

        completion_id = self.client.request(
            "textDocument/completion",
            {"textDocument": {"uri": uri}, "position": {"line": 0, "character": 10}},
        )
        completion = self.client.read_until_response(completion_id)
        labels = [item["label"] for item in completion["result"]["items"]]
        self.assertTrue(any("aarch64le" in label for label in labels))


if __name__ == "__main__":
    unittest.main()
