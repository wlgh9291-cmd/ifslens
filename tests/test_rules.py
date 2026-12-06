import json
import os
import unittest

from ifslens.budget import analyze, parse_image
from ifslens.parser import parse_buildfile
from ifslens.rules import Options, check

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
EXAMPLES = os.path.join(ROOT, "examples")


def analyze_text(text, **opts):
    bf, parse_diags = parse_buildfile(text, "inline.build")
    diags = sorted(parse_diags + check(bf, Options(**opts)), key=lambda d: d.sort_key())
    return bf, diags


def ids(diags):
    return [d.rule_id for d in diags]


class CleanExampleTests(unittest.TestCase):
    def test_demo_image_is_clean(self):
        with open(os.path.join(EXAMPLES, "qemu-aarch64.build")) as fh:
            text = fh.read()
        _bf, diags = analyze_text(text, sizes=os.path.join(EXAMPLES, "qemu-aarch64.sizes.json"))
        self.assertEqual(ids(diags), [], [f"{d.rule_id}: {d.message}" for d in diags])


class BootTests(unittest.TestCase):
    def test_first_must_be_startup(self):
        text = "[virtual=aarch64le,elf] b = {\n procnto-smp-instr\n}\n"
        _bf, diags = analyze_text(text)
        self.assertIn("BOOT003", ids(diags))

    def test_missing_procnto(self):
        text = "[virtual=aarch64le,elf] b = {\n startup-x\n}\n"
        _bf, diags = analyze_text(text)
        self.assertIn("BOOT004", ids(diags))

    def test_procnto_not_last(self):
        text = "[virtual=aarch64le,elf] b = {\n startup-x\n procnto-smp-instr\n devc-ser8250\n}\n"
        _bf, diags = analyze_text(text)
        self.assertIn("BOOT005", ids(diags))

    def test_cpu_mismatch(self):
        text = "[virtual=aarch64le,multiboot] b = {\n startup-x\n procnto\n}\n"
        _bf, diags = analyze_text(text)
        self.assertIn("BOOT007", ids(diags))

    def test_missing_cpu_is_a_warning(self):
        text = "[virtual=elf] b = {\n startup-x\n procnto\n}\n"
        _bf, diags = analyze_text(text)
        found = [d for d in diags if d.rule_id == "BOOT006"]
        self.assertTrue(found and found[0].severity == "warning")

    def test_two_bootfiles(self):
        text = (
            "[virtual=aarch64le,elf] a = {\n startup-x\n procnto\n}\n"
            "[virtual=aarch64le,elf] b = {\n startup-x\n procnto\n}\n"
        )
        _bf, diags = analyze_text(text)
        self.assertIn("BOOT002", ids(diags))

    def test_no_bootfile(self):
        _bf, diags = analyze_text("libc.so\n")
        self.assertIn("BOOT001", ids(diags))


class ScriptTests(unittest.TestCase):
    def test_pipe_and_wildcard(self):
        text = "[+script] s = {\n ls /proc/boot | wc -l\n rm *.log\n}\n"
        _bf, diags = analyze_text(text)
        self.assertEqual(ids(diags).count("SCR001"), 2)

    def test_redirection(self):
        text = "[+script] s = {\n echo hi > /dev/null\n}\n"
        _bf, diags = analyze_text(text)
        self.assertIn("SCR001", ids(diags))

    def test_internal_commands_are_known(self):
        text = "[+script] s = {\n reopen /dev/ser1\n waitfor /dev/ser1 2.0\n display_msg ok\n}\n"
        _bf, diags = analyze_text(text)
        self.assertNotIn("SCR002", ids(diags))

    def test_missing_command(self):
        text = "[+script] s = {\n myapp --watch &\n}\n"
        _bf, diags = analyze_text(text)
        self.assertIn("SCR002", ids(diags))

    def test_directory_import_downgrades_missing_command(self):
        text = (
            "[+script] s = {\n myapp &\n}\n"
            "[type=dir] bin = bin\n"
        )
        _bf, diags = analyze_text(text)
        found = [d for d in diags if d.rule_id == "SCR002"]
        self.assertTrue(found and found[0].severity == "info")

    def test_quoted_pipe_is_not_a_feature(self):
        text = '[+script] s = {\n display_msg "a | b"\n}\n'
        _bf, diags = analyze_text(text)
        self.assertNotIn("SCR001", ids(diags))

    def test_multiple_scripts_are_merged_notice(self):
        text = "[+script] a = {\n display_msg a\n}\n[+script] b = {\n display_msg b\n}\n"
        _bf, diags = analyze_text(text)
        self.assertIn("SCR003", ids(diags))


class ImageTests(unittest.TestCase):
    def test_parser_of_image_values(self):
        lim = parse_image("0x400000-0x600000")
        self.assertEqual(lim.start, 0x400000)
        self.assertEqual(lim.end, 0x600000)
        self.assertEqual(lim.capacity, 0x200000)

    def test_end_and_maxsize_together(self):
        _bf, diags = analyze_text("[image=0x400000-0x600000,2m] x = { a\n}\n")
        self.assertIn("IMG003", ids(diags))

    def test_unparsable_image(self):
        _bf, diags = analyze_text("[image=banana] x = { a\n}\n")
        self.assertIn("IMG007", ids(diags))

    def test_over_end_address_is_error_when_sizes_known(self):
        text = "[image=0x400000-0x400100] big = {\n" + "x" * 1024 + "\n}\n"
        _bf, diags = analyze_text(text)
        found = [d for d in diags if d.rule_id == "IMG001"]
        self.assertTrue(found and found[0].severity == "error")

    def test_over_end_address_is_warning_when_sizes_unknown(self):
        text = "[image=0x400000-0x400100,1m]\nlibc.so\n" + "big = {\n" + "x" * 1024 + "\n}\n"
        _bf, diags = analyze_text(text)
        found = [d for d in diags if d.rule_id == "IMG001"]
        self.assertTrue(found and found[0].severity == "warning")

    def test_large_image_at_default_base(self):
        text = "big = {\n" + ("x" * 100 + "\n") * 50000 + "}\n"
        _bf, diags = analyze_text(text)
        self.assertIn("IMG004", ids(diags))


class OwnershipTests(unittest.TestCase):
    def test_octal_perms_ok(self):
        _bf, diags = analyze_text("[perms=0644] a\n[perms=755] b\n[perms=*] c\n[perms=u+rw,g-w] d\n")
        self.assertNotIn("OWN001", ids(diags))

    def test_bad_perms(self):
        _bf, diags = analyze_text("[perms=0o755] a\n")
        self.assertIn("OWN001", ids(diags))

    def test_uid_name_rejected(self):
        _bf, diags = analyze_text("[uid=root] a\n")
        self.assertIn("OWN002", ids(diags))

    def test_link_without_source(self):
        _bf, diags = analyze_text("[type=link] libc.so\n")
        self.assertIn("OWN004", ids(diags))

    def test_mtime(self):
        _bf, good = analyze_text("[mtime=2026-12-06-12:00:00] a\n[mtime=*] b\n")
        self.assertNotIn("OWN005", ids(good))
        _bf, bad = analyze_text("[mtime=2026-12-06] a\n")
        self.assertIn("OWN005", ids(bad))


class StructureTests(unittest.TestCase):
    def test_attribute_typo_is_suggested(self):
        _bf, diags = analyze_text("[perm=0644] a\n")
        found = [d for d in diags if d.rule_id == "BLD010"]
        self.assertTrue(found)
        self.assertIn("perms", found[0].hint)

    def test_boolean_with_value(self):
        _bf, diags = analyze_text("[script=yes] a\n")
        self.assertIn("BLD011", ids(diags))

    def test_duplicate_attribute(self):
        _bf, diags = analyze_text("[uid=0 uid=1] a\n")
        self.assertIn("BLD012", ids(diags))


class CarriedAttributeTests(unittest.TestCase):
    def test_carried_value_attribute_reported_once(self):
        _bf, diags = analyze_text("[uid=root]\na\nb\nc\n")
        self.assertEqual(ids(diags).count("OWN002"), 1)

    def test_carried_wrong_form_reported_once(self):
        _bf, diags = analyze_text("[script=yes]\na\nb\n")
        self.assertEqual(ids(diags).count("BLD011"), 1)


class DuplicateTests(unittest.TestCase):
    def test_duplicate_target(self):
        _bf, diags = analyze_text("libc.so\nlibc.so\n")
        self.assertIn("DUP001", ids(diags))

    def test_dupignore_both(self):
        _bf, diags = analyze_text("[+dupignore] a = one\n[+dupignore] a = two\n")
        self.assertIn("DUP002", ids(diags))
        self.assertNotIn("DUP001", ids(diags))


class BudgetTests(unittest.TestCase):
    def test_unknown_files_are_counted(self):
        bf, _ = parse_buildfile("libc.so\ninline = {\nabc\n}\n", "x.build")
        layout = analyze(bf)
        self.assertEqual(layout.unknown, 1)
        self.assertEqual(layout.total, 4)

    def test_sizes_file_overrides(self):
        bf, _ = parse_buildfile("libc.so\n", "x.build")
        import tempfile

        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as fh:
            json.dump({"libc.so": 1234}, fh)
            path = fh.name
        layout = analyze(bf, sizes_path=path)
        os.unlink(path)
        self.assertEqual(layout.total, 1234)


if __name__ == "__main__":
    unittest.main()
