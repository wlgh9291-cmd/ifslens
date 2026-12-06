import json
import os
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
EXAMPLES = os.path.join(ROOT, "examples")


def run(*args):
    return subprocess.run(
        [sys.executable, "-m", "ifslens", *args],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )


class CliTests(unittest.TestCase):
    def test_clean_file_exits_zero(self):
        result = run("lint", os.path.join(EXAMPLES, "qemu-aarch64.build"), "--no-color")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("clean", result.stdout)

    def test_broken_file_exits_one(self):
        result = run("lint", os.path.join(EXAMPLES, "broken.build"), "--no-color")
        self.assertEqual(result.returncode, 1)
        self.assertIn("BOOT003", result.stdout)

    def test_json_output(self):
        result = run("lint", os.path.join(EXAMPLES, "broken.build"), "--format", "json")
        payload = json.loads(result.stdout)
        self.assertEqual(payload["tool"]["name"], "ifslens")
        self.assertGreater(payload["summary"]["errors"], 0)
        rules = {d["ruleId"] for d in payload["files"][0]["diagnostics"]}
        self.assertIn("BOOT007", rules)
        self.assertIn("image", payload["files"][0])

    def test_sarif_output(self):
        result = run("lint", os.path.join(EXAMPLES, "broken.build"), "--format", "sarif")
        payload = json.loads(result.stdout)
        self.assertEqual(payload["version"], "2.1.0")
        run_data = payload["runs"][0]
        self.assertEqual(run_data["tool"]["driver"]["name"], "IFS Lens")
        self.assertTrue(any(r["ruleId"] == "SCR001" for r in run_data["results"]))
        region = run_data["results"][0]["locations"][0]["physicalLocation"]["region"]
        self.assertGreaterEqual(region["startLine"], 1)

    def test_legacy_console_encoding(self):
        """A cp1252 console used to lose the whole report: em dashes and arrows do not encode."""
        env = dict(os.environ, PYTHONIOENCODING="cp1252")
        result = subprocess.run(
            [sys.executable, "-m", "ifslens", "lint", os.path.join(EXAMPLES, "broken.build"), "--no-color"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
            env=env,
        )
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("BOOT003", result.stdout)
        self.assertNotIn("UnicodeEncodeError", result.stderr)

    def test_directory_expansion(self):
        result = run("lint", EXAMPLES, "--no-color")
        self.assertEqual(result.returncode, 1)
        self.assertIn("qemu-aarch64.build", result.stdout)
        self.assertIn("broken.build", result.stdout)

    def test_explain_rule_and_attribute(self):
        rule = run("explain", "BOOT003")
        self.assertEqual(rule.returncode, 0)
        self.assertIn("startup", rule.stdout)
        attribute = run("explain", "perms")
        self.assertIn("permission", attribute.stdout.lower())

    def test_map_writes_html(self):
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "report.html")
            result = run(
                "map",
                os.path.join(EXAMPLES, "broken.build"),
                "--out",
                out,
            )
            self.assertTrue(os.path.exists(out), result.stderr)
            with open(out, encoding="utf-8") as fh:
                body = fh.read()
            self.assertIn("Image budget", body)


if __name__ == "__main__":
    unittest.main()
