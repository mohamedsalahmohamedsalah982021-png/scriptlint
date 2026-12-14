"""Rule tests: every fixture, every switch, every rule code."""

import unittest

from scriptlint.checks import KIND_TRAINING, RULES, lint
from scriptlint.parser import parse_text

from support import BAD, GOOD, codes, lint_path, options

#: What each broken fixture must report. The linter sorts findings by line
#: then code, so the lists are compared sorted.
EXPECTED = {
    "arg_counts.txt": ["SL002", "SL002", "SL002", "SL002", "SL005"],
    "bad_values.txt": ["SL002", "SL003", "SL003", "SL004", "SL004", "SL004", "SL004"],
    "bom.txt": ["SL013"],
    "cave_region.txt": ["SL007", "SL007"],
    "coordinate_range.txt": ["SL006", "SL006"],
    "crlf.txt": ["SL014"],
    "duplicate.txt": ["SL017"],
    "empty.txt": ["SL019"],
    "encoding.txt": ["SL001", "SL023"],
    "inline_comment.txt": ["SL016"],
    "mode_switch.txt": ["SL010"],
    "names.txt": ["SL012", "SL012"],
    "non_ascii.txt": ["SL020"],
    "path_jump.txt": ["SL009"],
    "plugin_bad_args.txt": ["SL002", "SL002", "SL003"],
    "plugin_disabled.txt": ["SL021"],
    "town_only.txt": ["SL018"],
    "unknown_commands.txt": ["SL001", "SL001", "SL001"],
    "unreachable.txt": ["SL008", "SL008"],
    "unsupported_item.txt": ["SL022"],
    "wait_duration.txt": ["SL011", "SL011", "SL011"],
    "whitespace.txt": ["SL015", "SL015", "SL015"],
}


class FixtureTests(unittest.TestCase):
    def test_good_fixtures_have_no_findings(self):
        paths = sorted(GOOD.glob("*.txt"))
        self.assertTrue(paths)
        for path in paths:
            with self.subTest(fixture=path.name):
                self.assertEqual(codes(lint_path(path)), [])

    def test_bad_fixtures_report_exactly_their_rules(self):
        for name, expected in EXPECTED.items():
            with self.subTest(fixture=name):
                kwargs = {}
                if name == "town_only.txt":
                    kwargs["kind"] = KIND_TRAINING
                if name == "plugin_disabled.txt":
                    kwargs["plugins"] = ()
                findings = lint_path(BAD / name, **kwargs)
                self.assertEqual(sorted(codes(findings)), sorted(expected))

    def test_every_bad_fixture_is_covered(self):
        on_disk = {path.name for path in BAD.glob("*.txt")}
        self.assertEqual(on_disk - set(EXPECTED), set())

    def test_every_rule_is_exercised_by_a_fixture(self):
        seen = {code for expected in EXPECTED.values() for code in expected}
        self.assertEqual(set(RULES) - seen, set())


class SwitchTests(unittest.TestCase):
    def test_name_check_can_be_turned_off(self):
        findings = lint_path(BAD / "names.txt", name_check=False)
        self.assertEqual(codes(findings), [])

    def test_path_jump_check_can_be_turned_off(self):
        findings = lint_path(BAD / "path_jump.txt", max_jump=0)
        self.assertEqual(codes(findings), [])

    def test_a_larger_max_jump_clears_a_short_jump(self):
        findings = lint_path(BAD / "path_jump.txt", max_jump=20000)
        self.assertEqual(codes(findings), [])

    def test_comments_can_be_turned_off(self):
        findings = lint_path(GOOD / "comments_profile.txt", comments=False)
        self.assertEqual(codes(findings), ["SL001"])

    def test_enabling_xcontrol_clears_the_plugin_warning(self):
        findings = lint_path(BAD / "plugin_disabled.txt", plugins=("xcontrol",))
        self.assertEqual(codes(findings), [])

    def test_a_town_script_may_use_DoScript(self):
        findings = lint_path(BAD / "town_only.txt", kind="town")
        self.assertEqual(codes(findings), [])


class RuleDetailTests(unittest.TestCase):
    def _lint(self, text, **kwargs):
        return lint(parse_text(text, "test.txt"), options(**kwargs))

    def test_unknown_command_suggests_the_right_name(self):
        findings = self._lint("walkk,1,2,3\n")
        self.assertEqual(codes(findings), ["SL001"])
        self.assertIn("did you mean 'walk'", findings[0].hint)

    def test_wrong_case_says_commands_are_case_sensitive(self):
        findings = self._lint("Walk,1,2,3\n")
        self.assertIn("case sensitive", findings[0].hint)

    def test_argument_count_message_names_the_usage(self):
        findings = self._lint("teleport,Jangan\n")
        self.assertIn("takes 2 arguments, got 1", findings[0].message)
        self.assertIn("teleport,<source>,<destination>", findings[0].hint)

    def test_empty_argument_is_reported_at_its_position(self):
        findings = self._lint("walk,1,,3\n")
        self.assertEqual(codes(findings), ["SL005"])
        self.assertIn("argument 2", findings[0].message)

    def test_a_three_argument_walk_with_a_region_id_is_one_finding(self):
        findings = self._lint("walk,32775,-23232,-302\n")
        self.assertEqual(codes(findings), ["SL007"])

    def test_four_argument_walk_is_clean(self):
        self.assertEqual(codes(self._lint("walk,32775,-23232,-302,-76\n")), [])

    def test_terminal_command_makes_later_lines_unreachable(self):
        findings = self._lint("walk,1,2,3\nstop\ncast,Invisible\n")
        self.assertEqual(codes(findings), ["SL008"])
        self.assertIn("never runs", findings[0].message)

    def test_disconnect_also_ends_the_script(self):
        findings = self._lint("disconnect\nwalk,1,2,3\n")
        self.assertEqual(codes(findings), ["SL008"])

    def test_a_teleport_between_distant_points_is_accepted(self):
        text = "walk,100,100,0\nteleport,Jangan,Donwhang\nwalk,9000,9000,0\n"
        self.assertEqual(codes(self._lint(text)), [])

    def test_a_return_scroll_between_distant_points_is_accepted(self):
        text = "walk,100,100,0\nuse,returnscroll\nwalk,9000,9000,0\n"
        self.assertEqual(codes(self._lint(text)), [])

    def test_repeated_walk_point_is_a_warning(self):
        findings = self._lint("walk,5,5,5\nwalk,5,5,5\n")
        self.assertEqual(codes(findings), ["SL017"])

    def test_a_different_z_is_not_a_duplicate(self):
        self.assertEqual(codes(self._lint("walk,5,5,5\nwalk,5,5,6\n")), [])

    def test_profile_without_a_name_loads_the_default(self):
        self.assertEqual(codes(self._lint("profile\n")), [])

    def test_profile_with_an_empty_name_is_documented(self):
        self.assertEqual(codes(self._lint("profile,\n")), [])

    def test_use_of_something_other_than_a_return_scroll_warns(self):
        findings = self._lint("use,HP Potion\n")
        self.assertEqual(codes(findings), ["SL022"])

    def test_use_of_a_return_scroll_is_clean(self):
        self.assertEqual(codes(self._lint("use,returnscroll\n")), [])

    def test_oldtrade_buy_needs_its_star_count(self):
        findings = self._lint("oldtrade,buy\n")
        self.assertEqual(codes(findings), ["SL002"])

    def test_oldtrade_star_above_five_is_allowed(self):
        self.assertEqual(codes(self._lint("oldtrade,buy,250,Horseshoe\n")), [])

    def test_oldtrade_negative_star_is_rejected(self):
        self.assertEqual(codes(self._lint("oldtrade,buy,-1\n")), ["SL004"])

    def test_chat_private_needs_a_name_and_a_message(self):
        findings = self._lint("chat,private,Gado\n", plugins=("xcontrol",))
        self.assertEqual(codes(findings), ["SL002"])

    def test_chat_type_is_case_insensitive(self):
        self.assertEqual(
            codes(self._lint("chat,PARTY,START\n", plugins=("xcontrol",))), []
        )

    def test_inject_opcode_is_hex(self):
        findings = self._lint("inject,3091,0\n", plugins=("xpackettool",))
        self.assertEqual(codes(findings), [])

    def test_findings_are_sorted_by_line(self):
        text = "walkk,1,2,3\nstop\ncast\n"
        findings = self._lint(text)
        self.assertEqual([finding.line for finding in findings], [1, 3, 3])

    def test_every_finding_carries_a_source_url(self):
        findings = self._lint("walkk,1,2,3\n")
        self.assertTrue(findings[0].source.startswith("https://"))

    def test_messages_do_not_quote_the_whole_file(self):
        findings = self._lint("walkk,1,2,3\n")
        self.assertLess(len(findings[0].message), 200)


class DocumentationTests(unittest.TestCase):
    def test_every_rule_is_documented(self):
        from pathlib import Path

        text = (Path(__file__).resolve().parent.parent / "docs" / "RULES.md").read_text(
            encoding="utf-8"
        )
        for code, (name, severity, _) in RULES.items():
            self.assertIn("| %s | %s | %s |" % (code, name, severity), text)

    def test_the_readme_points_at_the_rule_docs(self):
        from pathlib import Path

        text = (Path(__file__).resolve().parent.parent / "README.md").read_text(
            encoding="utf-8"
        )
        self.assertIn("docs/RULES.md", text)
        self.assertIn("docs/SOURCES.md", text)
