"""End-to-end tests of the command line: exit codes, text and JSON output."""

import json
import os
import re
import tempfile
import unittest

from scriptlint import commands as spec

from support import BAD, GOOD, run_cli

FINDING_LINE = re.compile(r"^(?P<path>[^:]+):(?P<line>\d+): (?P<severity>error|warning) (?P<code>SL\d{3}) ")


class ExitCodeTests(unittest.TestCase):
    def test_a_clean_folder_exits_zero(self):
        code, out, _ = run_cli(
            [str(GOOD), "--strict", "--plugins", "xcontrol,xpackettool,xjupiter"]
        )
        self.assertEqual(code, 0, out)
        self.assertIn("no findings", out)

    def test_errors_exit_one(self):
        code, _, _ = run_cli([str(BAD / "arg_counts.txt")])
        self.assertEqual(code, 1)

    def test_warnings_alone_exit_zero_without_strict(self):
        code, out, _ = run_cli([str(BAD / "duplicate.txt")])
        self.assertEqual(code, 0, out)

    def test_warnings_exit_one_with_strict(self):
        code, _, _ = run_cli([str(BAD / "duplicate.txt"), "--strict"])
        self.assertEqual(code, 1)

    def test_a_missing_path_exits_two(self):
        code, _, err = run_cli(["nope.txt"])
        self.assertEqual(code, 2)
        self.assertIn("no such file or folder", err)

    def test_no_arguments_exits_two(self):
        code, _, err = run_cli([])
        self.assertEqual(code, 2)
        self.assertIn("no script given", err)

    def test_an_unknown_plugin_exits_two(self):
        code, _, err = run_cli([str(GOOD), "--plugins", "nope"])
        self.assertEqual(code, 2)
        self.assertIn("unknown plugin", err)

    def test_an_empty_folder_exits_two(self):
        with tempfile.TemporaryDirectory() as folder:
            code, _, err = run_cli([folder])
        self.assertEqual(code, 2)
        self.assertIn("no .txt files", err)


class TextOutputTests(unittest.TestCase):
    def test_findings_are_one_greppable_line_each(self):
        code, out, _ = run_cli([str(BAD / "arg_counts.txt")])
        self.assertEqual(code, 1)
        lines = [line for line in out.splitlines() if FINDING_LINE.match(line)]
        self.assertEqual(len(lines), 5)
        self.assertTrue(lines[0].endswith("'walk' takes 3 to 4 arguments, got 2"))

    def test_the_script_line_is_shown_under_the_finding(self):
        _, out, _ = run_cli([str(BAD / "arg_counts.txt")])
        self.assertIn("    walk,6400,800", out)

    def test_the_summary_counts_errors_and_warnings(self):
        _, out, _ = run_cli([str(BAD / "arg_counts.txt")])
        self.assertIn("5 errors, 0 warnings in 1 file", out)

    def test_comments_are_disclosed_in_a_note(self):
        _, out, _ = run_cli([str(GOOD / "comments_profile.txt")])
        self.assertIn("skipped as comments", out)


class JsonOutputTests(unittest.TestCase):
    def test_json_is_one_document_with_the_documented_keys(self):
        code, out, _ = run_cli([str(BAD / "arg_counts.txt"), "--json"])
        self.assertEqual(code, 1)
        payload = json.loads(out)
        for key in ("tool", "version", "strict", "kind", "plugins", "files", "findings", "summary", "exit_code"):
            self.assertIn(key, payload)
        self.assertEqual(payload["tool"], "scriptlint")
        self.assertEqual(payload["exit_code"], 1)
        self.assertEqual(payload["summary"]["errors"], 5)
        self.assertEqual(payload["files"][0]["commands"], 5)

    def test_json_findings_carry_position_and_source(self):
        _, out, _ = run_cli([str(BAD / "path_jump.txt"), "--json"])
        finding = json.loads(out)["findings"][0]
        self.assertEqual(finding["code"], "SL009")
        self.assertEqual(finding["line"], 2)
        self.assertEqual(finding["severity"], "warning")
        self.assertTrue(finding["source"].startswith("https://"))

    def test_json_exit_code_field_matches_the_process(self):
        code, out, _ = run_cli([str(BAD / "duplicate.txt"), "--json"])
        payload = json.loads(out)
        self.assertEqual(code, 0)
        self.assertEqual(payload["exit_code"], 0)

    def test_json_is_valid_utf8_with_non_ascii_messages(self):
        _, out, _ = run_cli([str(BAD / "non_ascii.txt"), "--json"])
        payload = json.loads(out)
        self.assertEqual(payload["findings"][0]["code"], "SL020")


class InputTests(unittest.TestCase):
    def test_a_script_can_be_piped_on_stdin(self):
        code, out, _ = run_cli(["-", "--strict"], stdin=b"walk,1,2,3\n")
        self.assertEqual(code, 0, out)
        self.assertIn("<stdin>: ok", out)

    def test_stdin_findings_name_the_line(self):
        code, out, _ = run_cli(["-"], stdin=b"walkk,1,2,3\n")
        self.assertEqual(code, 1)
        self.assertIn("<stdin>:1: error SL001", out)

    def test_a_folder_is_searched_for_txt_files_only(self):
        with tempfile.TemporaryDirectory() as folder:
            with open(os.path.join(folder, "one.txt"), "w", encoding="utf-8") as handle:
                handle.write("walk,1,2,3\n")
            with open(os.path.join(folder, "notes.md"), "w", encoding="utf-8") as handle:
                handle.write("walkk,1,2,3\n")
            code, out, _ = run_cli([folder, "--strict"])
        self.assertEqual(code, 0, out)
        self.assertIn("one.txt", out)
        self.assertNotIn("notes.md", out)

    def test_the_same_file_twice_is_linted_once(self):
        code, out, _ = run_cli(
            [str(BAD / "duplicate.txt"), str(BAD / "duplicate.txt"), "--json"]
        )
        self.assertEqual(code, 0)
        self.assertEqual(len(json.loads(out)["files"]), 1)

    def test_a_plugin_file_adds_a_command(self):
        with tempfile.TemporaryDirectory() as folder:
            plugin_path = os.path.join(folder, "plugin.json")
            with open(plugin_path, "w", encoding="utf-8") as handle:
                json.dump(
                    {
                        "name": "mine",
                        "commands": {"dance": {"min": 0, "max": 0}},
                    },
                    handle,
                )
            script_path = os.path.join(folder, "script.txt")
            with open(script_path, "w", encoding="utf-8") as handle:
                handle.write("dance\n")
            without, _, _ = run_cli([script_path])
            with_plugin, out, _ = run_cli([script_path, "--plugin-file", plugin_path])
        self.assertEqual(without, 1)
        self.assertEqual(with_plugin, 0, out)


class ListCommandsTests(unittest.TestCase):
    def test_list_commands_names_every_documented_command(self):
        code, out, _ = run_cli(["--list-commands"])
        self.assertEqual(code, 0)
        for name in spec.DOCUMENTED_NAMES:
            self.assertIn(name, out)
        self.assertIn("documented commands (33)", out)

    def test_list_commands_shows_the_rules_and_their_codes(self):
        _, out, _ = run_cli(["--list-commands"])
        for code in ("SL001", "SL023"):
            self.assertIn(code, out)

    def test_list_commands_shows_enabled_plugin_commands(self):
        _, out, _ = run_cli(["--list-commands", "--plugins", "xcontrol"])
        self.assertIn("chat", out)
        self.assertIn("xControl", out)
