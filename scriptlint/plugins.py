"""Commands that plugins add to walk scripts, and the plugin switch.

A plugin adds a script command by defining a Python function with that name,
and phBot hands every line to the plugin layer whether or not a function
exists for it (see "Handling Script Commands" in the plugin docs). So a
command from a plugin that is not loaded is not an error phBot reports: the
line is simply passed along and nothing happens. That is why scriptlint knows
which plugin provides which command.

Built-in sets come from the 2 Dec 2026 walk-script write-up, which reads the
argument rules out of xControl 1.9.1, xCaravan 1.0.0, xJupiter 4.5 and
xPacketTool. A plugin set can also be loaded from a JSON file.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence, Tuple

from .commands import (
    ENUM,
    HEX,
    INT,
    NAME,
    TEXT,
    ArgSpec,
    Command,
)

ARTICLE = "https://www.mohamedgado.com/writing/phbot-walk-scripts-commands"
PLUGIN_DOCS = "https://plugins.phbot.org/handling-script-commands"


class PluginError(Exception):
    """A plugin name or plugin file that scriptlint cannot use."""


@dataclass(frozen=True)
class Plugin:
    key: str
    title: str
    version: str
    source: str
    commands: Tuple[Command, ...]


def _plugin_command(
    name: str,
    usage: str,
    summary: str,
    min_args: int,
    max_args: Optional[int],
    plugin: str,
    args: Tuple[ArgSpec, ...] = (),
    shape: str = "",
) -> Command:
    return Command(
        name=name,
        usage=usage,
        summary=summary,
        heading=name,
        min_args=min_args,
        max_args=max_args,
        args=args,
        shape=shape,
        plugin=plugin,
        source=ARTICLE,
    )


XCONTROL = Plugin(
    key="xcontrol",
    title="xControl",
    version="1.9.1",
    source=ARTICLE,
    commands=(
        _plugin_command(
            "chat",
            "chat,<type>,<message>  |  chat,private,<name>,<message>",
            "Send chat. Type is all, party, guild, union, stall, global or "
            "private; private needs a name before the message.",
            2,
            None,
            "xcontrol",
            shape="chat",
        ),
        _plugin_command(
            "pinvite",
            "pinvite,<player>[,<player>...]",
            "Invite players who are nearby, or start a party with the first "
            "one.",
            1,
            None,
            "xcontrol",
            args=(ArgSpec(NAME, "player"),),
        ),
        _plugin_command(
            "wait_party",
            "wait_party,<count>[,<timeout ms>]",
            "Wait until the party has at least <count> members. Timeout "
            "defaults to 60000 ms and a timeout is not reported as a failure.",
            1,
            2,
            "xcontrol",
            args=(
                ArgSpec(INT, "count", minimum=1),
                ArgSpec(INT, "timeout", minimum=0),
            ),
        ),
        _plugin_command(
            "use_scroll",
            "use_scroll,<item keyword>",
            "Use the first item whose name contains the keyword, ignoring "
            "case. The rest of the line is joined back, so commas are allowed.",
            1,
            None,
            "xcontrol",
            args=(ArgSpec(TEXT, "item keyword"),),
        ),
        _plugin_command(
            "leaveparty",
            "leaveparty",
            "Leave the party.",
            0,
            0,
            "xcontrol",
        ),
    ),
)

XPACKETTOOL = Plugin(
    key="xpackettool",
    title="xPacketTool",
    version="",
    source=ARTICLE,
    commands=(
        _plugin_command(
            "inject",
            "inject,<opcode>[,<encrypted>[,<data>]]",
            "Inject a packet. The opcode is read as hex.",
            1,
            3,
            "xpackettool",
            args=(
                ArgSpec(HEX, "opcode"),
                ArgSpec(ENUM, "encrypted", values=("0", "1")),
                ArgSpec(HEX, "data"),
            ),
        ),
    ),
)

XJUPITER = Plugin(
    key="xjupiter",
    title="xJupiter",
    version="4.5",
    source=ARTICLE,
    commands=(
        _plugin_command(
            "AttackArea",
            "AttackArea,<range>",
            "Attack inside a range around the current position. xJupiter ends "
            "its attack script with this line.",
            1,
            1,
            "xjupiter",
            args=(ArgSpec(INT, "range", minimum=0),),
        ),
    ),
)

BUILTIN_PLUGINS: Dict[str, Plugin] = {
    plugin.key: plugin for plugin in (XCONTROL, XPACKETTOOL, XJUPITER)
}


@dataclass
class PluginSet:
    """The plugin commands a lint run knows about."""

    enabled: Tuple[str, ...] = ()
    commands: Dict[str, Command] = None  # type: ignore[assignment]
    providers: Dict[str, str] = None  # type: ignore[assignment]

    def __post_init__(self) -> None:
        if self.commands is None:
            self.commands = {}
        if self.providers is None:
            self.providers = {}

    def get(self, name: str) -> Optional[Command]:
        return self.commands.get(name)

    def provider_of_disabled(self, name: str) -> Optional[str]:
        """The plugin key that provides this command, when it is not enabled."""
        for plugin in BUILTIN_PLUGINS.values():
            if plugin.key in self.enabled:
                continue
            for command in plugin.commands:
                if command.name == name:
                    return plugin.key
        return None


def _parse_arg(text: str, plugin_key: str, command_name: str) -> ArgSpec:
    if text == INT:
        return ArgSpec(INT, "value")
    if text == NAME:
        return ArgSpec(NAME, "value")
    if text == TEXT:
        return ArgSpec(TEXT, "value")
    if text == HEX:
        return ArgSpec(HEX, "value")
    if text.startswith("int:"):
        parts = text.split(":")
        if len(parts) != 3:
            raise PluginError(
                "%s: command %r has a bad int argument %r, use int:min:max"
                % (plugin_key, command_name, text)
            )
        try:
            minimum = int(parts[1]) if parts[1] else None
            maximum = int(parts[2]) if parts[2] else None
        except ValueError:
            raise PluginError(
                "%s: command %r has a bad int range %r" % (plugin_key, command_name, text)
            )
        return ArgSpec(INT, "value", minimum=minimum, maximum=maximum)
    if text.startswith("enum:"):
        values = tuple(part.strip() for part in text[5:].split(",") if part.strip())
        if not values:
            raise PluginError(
                "%s: command %r has an empty enum argument" % (plugin_key, command_name)
            )
        return ArgSpec(ENUM, "value", values=values)
    raise PluginError(
        "%s: command %r has an unknown argument type %r (use int, int:min:max, "
        "enum:a,b, name, text or hex)" % (plugin_key, command_name, text)
    )


def load_plugin_file(path: str) -> Plugin:
    """Load a plugin command set from JSON.

    Shape:
        {
          "name": "myplugin",
          "title": "My Plugin",
          "version": "1.0",
          "source": "https://...",
          "commands": {
            "mycommand": {
              "usage": "mycommand,<a>[,<b>]",
              "summary": "What it does.",
              "min": 1,
              "max": 2,
              "args": ["name", "int:0:100"]
            }
          }
        }
    """
    try:
        with open(path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
    except OSError as exc:
        raise PluginError("cannot read plugin file %s: %s" % (path, exc.strerror or exc))
    except ValueError as exc:
        raise PluginError("plugin file %s is not valid JSON: %s" % (path, exc))

    if not isinstance(data, dict):
        raise PluginError("plugin file %s must contain a JSON object" % path)
    key = data.get("name")
    if not isinstance(key, str) or not key.strip():
        raise PluginError("plugin file %s needs a non-empty \"name\"" % path)
    key = key.strip()
    commands_field = data.get("commands")
    if not isinstance(commands_field, dict) or not commands_field:
        raise PluginError("plugin file %s needs a non-empty \"commands\" object" % path)

    commands: List[Command] = []
    for name, spec in commands_field.items():
        if not isinstance(spec, dict):
            raise PluginError("%s: command %r must be a JSON object" % (path, name))
        try:
            minimum = int(spec.get("min", 0))
            maximum_value = spec.get("max", minimum)
            maximum = None if maximum_value is None else int(maximum_value)
        except (TypeError, ValueError):
            raise PluginError("%s: command %r needs integer min/max" % (path, name))
        if maximum is not None and maximum < minimum:
            raise PluginError("%s: command %r has max below min" % (path, name))
        raw_args = spec.get("args") or []
        if not isinstance(raw_args, list):
            raise PluginError("%s: command %r needs a list for \"args\"" % (path, name))
        arg_specs = tuple(_parse_arg(str(entry), key, name) for entry in raw_args)
        usage = spec.get("usage")
        if not isinstance(usage, str) or not usage:
            usage = name
        summary = spec.get("summary")
        if not isinstance(summary, str):
            summary = ""
        commands.append(
            Command(
                name=name,
                usage=usage,
                summary=summary,
                heading=name,
                min_args=minimum,
                max_args=maximum,
                args=arg_specs,
                shape="",
                plugin=key,
                source=str(data.get("source") or path),
            )
        )
    return Plugin(
        key=key,
        title=str(data.get("title") or key),
        version=str(data.get("version") or ""),
        source=str(data.get("source") or path),
        commands=tuple(commands),
    )


def build_plugin_set(
    names: Sequence[str] = (),
    files: Sequence[str] = (),
) -> PluginSet:
    """Enable plugin sets by built-in name and by JSON file."""
    plugins: Dict[str, Plugin] = {}
    for name in names:
        key = name.strip().lower()
        if not key:
            continue
        if key not in BUILTIN_PLUGINS:
            raise PluginError(
                "unknown plugin %r, known plugins: %s"
                % (name, ", ".join(sorted(BUILTIN_PLUGINS)))
            )
        plugins[key] = BUILTIN_PLUGINS[key]
    for path in files:
        plugin = load_plugin_file(path)
        plugins[plugin.key] = plugin

    plugin_set = PluginSet(enabled=tuple(sorted(plugins)))
    for key in plugin_set.enabled:
        plugin = plugins[key]
        for command in plugin.commands:
            existing = plugin_set.commands.get(command.name)
            if existing is not None:
                raise PluginError(
                    "command %r is provided by both %s and %s"
                    % (command.name, existing.plugin, key)
                )
            plugin_set.commands[command.name] = command
            plugin_set.providers[command.name] = key
    return plugin_set
