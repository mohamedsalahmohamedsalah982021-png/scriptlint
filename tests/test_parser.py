"""Tests for reading a script file into lines."""

import unittest

from scriptlint.parser import BLANK, COMMAND, COMMENT, parse_bytes, parse_text


class ParseTextTests(unittest.TestCase):
    def test_command_and_arguments_are_split_on_commas(self):
        script = parse_text("walk,6430,1099,-32\n", "x.txt")
        self.assertEqual(len(script.lines), 1)
        line = script.lines[0]
        self.assertEqual(line.kind, COMMAND)
        self.assertEqual(line.command, "walk")
        self.assertEqual(line.args, ("6430", "1099", "-32"))
        self.assertEqual(line.number, 1)

    def test_argument_keeps_its_spaces(self):
        script = parse_text("cast,Job - Caravan Bugle\n", "x.txt")
        self.assertEqual(script.lines[0].args, ("Job - Caravan Bugle",))

    def test_trailing_comma_leaves_an_empty_argument(self):
        script = parse_text("cast,\n", "x.txt")
        self.assertEqual(script.lines[0].args, ("",))

    def test_blank_lines_are_kept_and_numbered(self):
        script = parse_text("walk,1,2,3\n\nwalk,4,5,6\n", "x.txt")
        self.assertEqual([line.kind for line in script.lines], [COMMAND, BLANK, COMMAND])
        self.assertEqual(script.lines[2].number, 3)
        self.assertEqual(len(script.commands), 2)

    def test_comment_lines_start_with_two_slashes(self):
        script = parse_text("// a note\n   // indented note\nwalk,1,2,3\n", "x.txt")
        self.assertEqual(
            [line.kind for line in script.lines], [COMMENT, COMMENT, COMMAND]
        )
        self.assertEqual(len(script.comments), 2)

    def test_text_after_arguments_is_not_a_comment(self):
        script = parse_text("use,returnscroll // back\n", "x.txt")
        line = script.lines[0]
        self.assertEqual(line.kind, COMMAND)
        self.assertEqual(line.args, ("returnscroll // back",))

    def test_command_name_is_not_trimmed(self):
        script = parse_text("walk ,1,2,3\n", "x.txt")
        self.assertEqual(script.lines[0].command, "walk ")

    def test_a_command_with_no_arguments_has_an_empty_argument_tuple(self):
        script = parse_text("DoStall\n", "x.txt")
        self.assertEqual(script.lines[0].command, "DoStall")
        self.assertEqual(script.lines[0].args, ())


class ParseBytesTests(unittest.TestCase):
    def test_utf8_text_decodes(self):
        script = parse_bytes("walk,1,2,3\n".encode("utf-8"), "x.txt")
        self.assertIsNone(script.decode_error)
        self.assertFalse(script.had_bom)

    def test_byte_order_mark_is_recorded_and_removed(self):
        script = parse_bytes(b"\xef\xbb\xbfwalk,1,2,3\n", "x.txt")
        self.assertTrue(script.had_bom)
        self.assertEqual(script.lines[0].command, "walk")

    def test_crlf_is_recorded(self):
        script = parse_bytes(b"walk,1,2,3\r\nwalk,4,5,6\r\n", "x.txt")
        self.assertTrue(script.had_crlf)
        self.assertEqual(len(script.commands), 2)

    def test_invalid_utf8_falls_back_to_latin1(self):
        script = parse_bytes(b"\xffwalk,1,2,3\n", "x.txt")
        self.assertIsNotNone(script.decode_error)
        self.assertEqual(len(script.commands), 1)

    def test_empty_file_has_no_commands(self):
        script = parse_bytes(b"", "x.txt")
        self.assertEqual(script.commands, [])
        self.assertEqual(script.lines, [])
