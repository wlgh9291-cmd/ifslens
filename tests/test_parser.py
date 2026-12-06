import unittest

from ifslens.parser import parse_buildfile


SAMPLE = """\
# header comment
[uid=0 gid=0] app = myapp
[+script] .script = {
    display_msg "hello"
    ls /proc/boot &
}

[virtual=aarch64le,elf] .boot = {
    startup-qemu-aarch64le -v
    procnto-smp-instr
}
"""


class ParserTests(unittest.TestCase):
    def test_attributes_carry_to_later_entries(self):
        bf, _ = parse_buildfile(SAMPLE, "sample.build")
        app = next(e for e in bf.entries if e.target == "app")
        self.assertEqual(app.attr_value("uid"), "0")
        self.assertEqual(app.host, "myapp")

    def test_per_file_attribute_does_not_carry(self):
        bf, _ = parse_buildfile(SAMPLE, "sample.build")
        boot = next(e for e in bf.entries if e.target == ".boot")
        self.assertIsNone(boot.attr("uid"))
        script = next(e for e in bf.entries if e.target == ".script")
        self.assertIsNone(script.attr("uid"))

    def test_global_attribute_line_carries(self):
        text = "[+raw]\na\nb\n"
        bf, _ = parse_buildfile(text, "x.build")
        self.assertTrue(all(e.flag("raw") for e in bf.entries if not e.attributes_only))

    def test_inline_body_bytes_are_exact(self):
        bf, _ = parse_buildfile(SAMPLE, "sample.build")
        script = next(e for e in bf.entries if e.target == ".script")
        self.assertIsNotNone(script.inline)
        self.assertEqual(script.inline.size_bytes, len('    display_msg "hello"\n    ls /proc/boot &\n'))

    def test_script_lines_are_parsed(self):
        bf, _ = parse_buildfile(SAMPLE, "sample.build")
        commands = [s.command for s in bf.scripts if s.is_command]
        self.assertEqual(commands, ["display_msg", "ls"])

    def test_background_flag(self):
        bf, _ = parse_buildfile(SAMPLE, "sample.build")
        ls = next(s for s in bf.scripts if s.command == "ls")
        self.assertTrue(ls.background)

    def test_multiple_attribute_groups_reported(self):
        text = "[uid=0] [gid=0] file\n"
        bf, diags = parse_buildfile(text, "x.build")
        self.assertTrue(any(d.rule_id == "BLD002" for d in diags))
        self.assertEqual(bf.entries[0].attribute_groups, 2)

    def test_unclosed_inline_body(self):
        text = "[+script] .s = {\n  ls\n"
        _bf, diags = parse_buildfile(text, "x.build")
        self.assertTrue(any(d.rule_id == "BLD006" for d in diags))

    def test_content_on_brace_line(self):
        text = "[+script] .s = { ls\n}\n"
        _bf, diags = parse_buildfile(text, "x.build")
        self.assertTrue(any(d.rule_id == "BLD007" for d in diags))

    def test_quoted_value_with_space(self):
        text = '[virtual="aarch64le,srec -b"] boot = {\n startup-x\n procnto\n}\n'
        bf, diags = parse_buildfile(text, "x.build")
        self.assertEqual(bf.entries[0].attr_value("virtual"), "aarch64le,srec -b")
        self.assertFalse(any(d.rule_id == "BLD004" for d in diags))

    def test_escaped_bracket_in_attribute_value(self):
        text = "[prefix=\"/a\\]b\"] file\n"
        bf, _ = parse_buildfile(text, "x.build")
        self.assertEqual(bf.entries[0].attr_value("prefix"), "/a]b")

    def test_comment_needs_space(self):
        text = "file#not-a-comment\nfile2 # a comment\n"
        _bf, diags = parse_buildfile(text, "x.build")
        self.assertEqual([d.rule_id for d in diags], ["BLD009"])

    def test_crlf_input(self):
        text = "[virtual=aarch64le,elf] .boot = {\r\n startup-x\r\n procnto\r\n}\r\n"
        bf, _ = parse_buildfile(text, "x.build")
        self.assertEqual(bf.entries[0].inline.close_line, 3)


if __name__ == "__main__":
    unittest.main()
