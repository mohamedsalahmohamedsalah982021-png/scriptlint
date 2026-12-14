"""Tests for the plugin command sets and the plugin switch."""

import json
import os
import tempfile
import unittest

from scriptlint.plugins import (
    BUILTIN_PLUGINS,
    PluginError,
    build_plugin_set,
    load_plugin_file,
)


class BuiltinPluginTests(unittest.TestCase):
    def test_the_three_documented_plugin_sets_are_known(self):
        self.assertEqual(sorted(BUILTIN_PLUGINS), ["xcontrol", "xjupiter", "xpackettool"])

    def test_xcontrol_commands_match_the_write_up(self):
        names = sorted(command.name for command in BUILTIN_PLUGINS["xcontrol"].commands)
        self.assertEqual(
            names, ["chat", "leaveparty", "pinvite", "use_scroll", "wait_party"]
        )

    def test_every_plugin_command_names_its_plugin(self):
        for key, plugin in BUILTIN_PLUGINS.items():
            for command in plugin.commands:
                self.assertEqual(command.plugin, key)
                self.assertTrue(command.source.startswith("https://"))

    def test_plugin_commands_are_not_documented_commands(self):
        from scriptlint import commands as spec

        for plugin in BUILTIN_PLUGINS.values():
            for command in plugin.commands:
                self.assertIsNone(spec.documented(command.name))


class PluginSetTests(unittest.TestCase):
    def test_nothing_is_enabled_by_default(self):
        plugin_set = build_plugin_set()
        self.assertEqual(plugin_set.enabled, ())
        self.assertIsNone(plugin_set.get("chat"))
        self.assertEqual(plugin_set.provider_of_disabled("chat"), "xcontrol")

    def test_enabling_a_plugin_exposes_its_commands(self):
        plugin_set = build_plugin_set(["xcontrol"])
        self.assertEqual(plugin_set.enabled, ("xcontrol",))
        self.assertEqual(plugin_set.get("chat").plugin, "xcontrol")
        self.assertIsNone(plugin_set.provider_of_disabled("chat"))

    def test_unknown_plugin_name_is_rejected(self):
        with self.assertRaises(PluginError):
            build_plugin_set(["nope"])

    def test_duplicate_command_between_plugins_is_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "dupe.json")
            with open(path, "w", encoding="utf-8") as handle:
                json.dump(
                    {"name": "dupe", "commands": {"chat": {"min": 1, "max": 1}}},
                    handle,
                )
            with self.assertRaises(PluginError):
                build_plugin_set(["xcontrol"], [path])


class PluginFileTests(unittest.TestCase):
    def _write(self, folder, payload):
        path = os.path.join(folder, "plugin.json")
        with open(path, "w", encoding="utf-8") as handle:
            if isinstance(payload, str):
                handle.write(payload)
            else:
                json.dump(payload, handle)
        return path

    def test_a_plugin_file_loads_commands(self):
        with tempfile.TemporaryDirectory() as folder:
            path = self._write(
                folder,
                {
                    "name": "myplugin",
                    "title": "My Plugin",
                    "version": "1.0",
                    "source": "https://example.invalid/myplugin",
                    "commands": {
                        "mycommand": {
                            "usage": "mycommand,<count>[,<name>]",
                            "summary": "Does a thing.",
                            "min": 1,
                            "max": 2,
                            "args": ["int:1:10", "name"],
                        }
                    },
                },
            )
            plugin = load_plugin_file(path)
            self.assertEqual(plugin.key, "myplugin")
            self.assertEqual(plugin.commands[0].name, "mycommand")
            self.assertEqual(plugin.commands[0].min_args, 1)
            self.assertEqual(plugin.commands[0].args[0].minimum, 1)

    def test_bad_json_is_reported(self):
        with tempfile.TemporaryDirectory() as folder:
            path = self._write(folder, "{not json")
            with self.assertRaises(PluginError):
                load_plugin_file(path)

    def test_missing_commands_object_is_reported(self):
        with tempfile.TemporaryDirectory() as folder:
            path = self._write(folder, {"name": "empty"})
            with self.assertRaises(PluginError):
                load_plugin_file(path)

    def test_unknown_argument_type_is_reported(self):
        with tempfile.TemporaryDirectory() as folder:
            path = self._write(
                folder,
                {
                    "name": "bad",
                    "commands": {"thing": {"min": 1, "max": 1, "args": ["colour"]}},
                },
            )
            with self.assertRaises(PluginError):
                load_plugin_file(path)

    def test_missing_file_is_reported(self):
        with self.assertRaises(PluginError):
            load_plugin_file("/nonexistent/plugin.json")
