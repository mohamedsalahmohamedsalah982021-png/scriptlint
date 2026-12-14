"""Tests that the documented command table matches the guide and stays usable."""

import unittest

from scriptlint import commands as spec


class DocumentedCommandTests(unittest.TestCase):
    def test_the_guide_lists_33_commands(self):
        self.assertEqual(len(spec.DOCUMENTED), 33)

    def test_names_are_unique_and_ascii(self):
        names = list(spec.DOCUMENTED_NAMES)
        self.assertEqual(len(names), len(set(names)))
        for name in names:
            name.encode("ascii")

    def test_every_command_carries_its_source(self):
        for command in spec.DOCUMENTED:
            with self.subTest(command=command.name):
                self.assertEqual(command.source, spec.GUIDE)
                self.assertTrue(command.heading)
                self.assertTrue(command.usage)
                self.assertTrue(command.summary)
                self.assertTrue(command.usage.startswith(command.name))

    def test_argument_bounds_are_sane(self):
        for command in spec.DOCUMENTED:
            with self.subTest(command=command.name):
                self.assertGreaterEqual(command.min_args, 0)
                if command.max_args is not None:
                    self.assertGreaterEqual(command.max_args, command.min_args)
                self.assertLessEqual(len(command.args), max(command.max_args or 0, 0))

    def test_irregular_commands_use_a_shape(self):
        for name in ("walk", "teleport", "quest", "use", "profile", "oldtrade", "wait"):
            self.assertTrue(spec.documented(name).shape, name)

    def test_argument_counts_from_the_guide(self):
        expected = {
            "walk": (3, 4),
            "teleport": (2, 2),
            "wait": (1, 1),
            "cast": (1, 1),
            "mount": (0, 1),
            "terminate": (0, 1),
            "killhorse": (0, 0),
            "dismount": (0, 0),
            "quest": (2, 3),
            "use": (1, 1),
            "styria": (0, 0),
            "oldtrade": (1, 3),
            "stop": (0, 0),
            "disconnect": (0, 0),
            "recall": (0, 0),
            "profile": (0, 1),
            "DoScript": (0, 0),
            "DoStall": (0, 0),
            "DoJupiter": (0, 0),
            "begintargettrading": (0, 0),
            "settletargettrading": (0, 0),
        }
        for name, bounds in expected.items():
            with self.subTest(command=name):
                command = spec.documented(name)
                self.assertIsNotNone(command)
                self.assertEqual((command.min_args, command.max_args), bounds)

    def test_the_eight_npc_commands_share_one_heading(self):
        for name in (
            "DoBlacksmith",
            "DoHerbalist",
            "DoStable",
            "DoStorage",
            "DoGuildStorage",
            "DoGroceryTrader",
            "DoProtectorTrader",
            "DoJupiter",
        ):
            command = spec.documented(name)
            self.assertEqual(command.min_args, 0)
            self.assertEqual(command.max_args, 0)
            self.assertIn("DoBlacksmith", command.heading)

    def test_unknown_names_are_not_documented(self):
        self.assertIsNone(spec.documented("Walk"))
        self.assertIsNone(spec.documented("chat"))
