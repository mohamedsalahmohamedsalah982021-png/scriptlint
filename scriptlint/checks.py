"""The rules scriptlint applies.

Each rule has a stable code, a severity and a message a script author can act
on. The codes are listed in docs/RULES.md and tests check that the two stay in
step.
"""

from __future__ import annotations

import difflib
import math
import re
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

from . import commands as spec
from .model import ERROR, WARNING, Finding
from .names import NPC, TOWN, nearest_documented_name
from .parser import COMMAND, COMMENT, Script, ScriptLine
from .plugins import BUILTIN_PLUGINS, PluginSet

GUIDE = spec.GUIDE

#: Commands that move the character somewhere else, so a large gap in the
#: walk path across them is expected.
TRANSITIONS = frozenset({"teleport", "use", "recall", "DoScript"})

#: Commands after which the rest of the script does not run.
TERMINAL = frozenset({"stop", "disconnect"})

#: Commands the guide says work only in town scripts.
TOWN_ONLY = frozenset({"DoScript"})

KIND_TOWN = "town"
KIND_TRAINING = "training"
KIND_UNKNOWN = "unknown"

HEX_RE = re.compile(r"^(0x)?[0-9A-Fa-f]+$")

RULES: Dict[str, Tuple[str, str, str]] = {
    "SL001": ("unknown-command", ERROR, "The command name is not in the documented set or in an enabled plugin."),
    "SL002": ("argument-count", ERROR, "The line has fewer or more arguments than the command takes."),
    "SL003": ("bad-integer", ERROR, "An argument that must be a number is not one."),
    "SL004": ("bad-value", ERROR, "An argument is outside the documented values or range."),
    "SL005": ("empty-argument", ERROR, "An argument is empty, for example after a trailing comma."),
    "SL006": ("coordinate-out-of-range", ERROR, "A walk coordinate is outside the client's coordinate range."),
    "SL007": ("cave-region-missing", ERROR, "A three-argument walk starts with a value above the coordinate range, which is a cave region id."),
    "SL008": ("line-after-terminal", WARNING, "The line comes after a command that stops or disconnects, so it never runs."),
    "SL009": ("path-jump", WARNING, "Two walk points are very far apart with no teleport, use or recall between them."),
    "SL010": ("coordinate-mode-switch", WARNING, "The walk path switches between cave and outdoor coordinates, or between cave regions, with no teleport between them."),
    "SL011": ("wait-duration", WARNING, "A wait looks like seconds rather than milliseconds, or is very long."),
    "SL012": ("name-misspelling", WARNING, "A name is close to a name the guide uses, so it is probably misspelled."),
    "SL013": ("byte-order-mark", ERROR, "The file starts with a byte-order mark, which becomes part of the first command name."),
    "SL014": ("crlf-line-endings", WARNING, "The file uses CRLF line endings."),
    "SL015": ("stray-whitespace", WARNING, "A command name or argument has leading or trailing whitespace."),
    "SL016": ("inline-comment", WARNING, "Text after // on a command line is passed as an argument."),
    "SL017": ("duplicate-walk", WARNING, "Two walk lines in a row have the same coordinates."),
    "SL018": ("town-only-command", ERROR, "The command only works in a town script."),
    "SL019": ("empty-file", WARNING, "The script has no commands."),
    "SL020": ("non-ascii", WARNING, "The script contains non-ASCII characters."),
    "SL021": ("plugin-not-enabled", WARNING, "The command comes from a plugin that is not enabled."),
    "SL022": ("unsupported-use-item", WARNING, "The guide says return scrolls are the only item 'use' supports."),
    "SL023": ("encoding-error", ERROR, "The file is not valid UTF-8."),
}


@dataclass
class Options:
    """Everything the checks need besides the script itself."""

    plugins: PluginSet
    strict: bool = False
    comments: bool = True
    name_check: bool = True
    max_jump: int = 3000
    kind: str = KIND_UNKNOWN


def _finding(
    code: str,
    script: Script,
    line: int,
    message: str,
    hint: str = "",
    line_text: str = "",
    source: str = "",
) -> Finding:
    _, severity, _ = RULES[code]
    return Finding(
        code=code,
        severity=severity,
        path=script.path,
        line=line,
        message=message,
        hint=hint,
        line_text=line_text,
        source=source,
    )


def _plural(count: int, word: str) -> str:
    return "%d %s%s" % (count, word, "" if count == 1 else "s")


def _count_phrase(command: spec.Command) -> str:
    if command.max_args is None:
        return "at least %s" % _plural(command.min_args, "argument")
    if command.min_args == 0 and command.max_args == 0:
        return "no arguments"
    if command.min_args == 0:
        return "at most %s" % _plural(command.max_args, "argument")
    if command.min_args == command.max_args:
        return _plural(command.min_args, "argument")
    return "%d to %d arguments" % (command.min_args, command.max_args)


def lint(script: Script, options: Options) -> List[Finding]:
    """Check one script and return its findings, sorted by line then code."""
    findings: List[Finding] = []
    findings.extend(_file_checks(script))
    for line in script.lines:
        if line.kind == COMMENT:
            findings.extend(_comment_checks(script, line, options))
        elif line.kind == COMMAND:
            findings.extend(_command_checks(script, line, options))
    findings.extend(_flow_checks(script, options))
    findings.sort(key=lambda finding: finding.sort_key)
    return findings


def _file_checks(script: Script) -> List[Finding]:
    findings: List[Finding] = []
    if script.decode_error:
        findings.append(
            _finding(
                "SL023",
                script,
                1,
                "the file is not valid UTF-8 (%s); it was read as Latin-1 so the "
                "rest could still be checked" % script.decode_error,
                hint="save the script as UTF-8 without a byte-order mark",
                source=GUIDE,
            )
        )
    if script.had_bom:
        findings.append(
            _finding(
                "SL013",
                script,
                1,
                "the file starts with a byte-order mark, so phBot reads the first "
                "command name as \"\\ufeff...\" and does not match it",
                hint="save the script as UTF-8 without a byte-order mark",
                source=GUIDE,
            )
        )
    if script.had_crlf:
        findings.append(
            _finding(
                "SL014",
                script,
                1,
                "the file uses CRLF line endings",
                hint="the format is one command per line; LF endings are what the "
                "guide's examples show",
                source=GUIDE,
            )
        )
    if not script.commands:
        findings.append(
            _finding(
                "SL019",
                script,
                1,
                "the script has no commands",
                hint="a walk script needs at least one command per line",
                source=GUIDE,
            )
        )
    if not script.decode_error:
        for line in script.lines:
            offending = [char for char in line.raw if ord(char) > 127]
            if offending:
                findings.append(
                    _finding(
                        "SL020",
                        script,
                        line.number,
                        "the line contains %d non-ASCII character%s, starting with %r"
                        % (len(offending), "" if len(offending) == 1 else "s", offending[0]),
                        hint="the guide's examples are plain ASCII; check the item or "
                        "NPC name against the client",
                        line_text=line.raw,
                        source=GUIDE,
                    )
                )
                break
    return findings


def _comment_checks(script: Script, line: ScriptLine, options: Options) -> List[Finding]:
    if options.comments:
        return []
    return [
        _finding(
            "SL001",
            script,
            line.number,
            "the line starts with // and was read as a command name",
            hint="comment lines are accepted by default; --no-comments turns this "
            "into a finding",
            line_text=line.raw,
            source=GUIDE,
        )
    ]


def _command_checks(script: Script, line: ScriptLine, options: Options) -> List[Finding]:
    findings: List[Finding] = []
    name = line.command

    if name != name.strip():
        findings.append(
            _finding(
                "SL015",
                script,
                line.number,
                "the command name has leading or trailing whitespace: %r" % name,
                hint="the guide does not say phBot trims it; remove the space",
                line_text=line.raw,
                source=GUIDE,
            )
        )

    if "//" in line.raw:
        findings.append(
            _finding(
                "SL016",
                script,
                line.number,
                "the line contains //, which phBot does not strip: the text becomes "
                "part of an argument",
                hint="put the note on its own line starting with //",
                line_text=line.raw,
                source=GUIDE,
            )
        )

    lookup = name.strip()
    command = spec.documented(lookup)
    if command is None:
        command = options.plugins.get(lookup)
    if command is None:
        provider = options.plugins.provider_of_disabled(lookup)
        if provider is not None:
            title = BUILTIN_PLUGINS[provider].title
            findings.append(
                _finding(
                    "SL021",
                    script,
                    line.number,
                    "%r is provided by the %s plugin, which is not enabled, so phBot "
                    "passes the line on and nothing happens" % (name, title),
                    hint="add --plugins %s to validate it" % provider,
                    line_text=line.raw,
                    source=BUILTIN_PLUGINS[provider].source,
                )
            )
            return findings
        findings.append(_unknown_command(script, line, options))
        return findings

    findings.extend(_argument_checks(script, line, command, options))
    return findings


def _unknown_command(script: Script, line: ScriptLine, options: Options) -> Finding:
    known = list(spec.DOCUMENTED_NAMES) + sorted(options.plugins.commands)
    suggestion = difflib.get_close_matches(line.command.strip(), known, n=1, cutoff=0.6)
    if suggestion and suggestion[0].lower() == line.command.strip().lower():
        hint = "commands are case sensitive: use %r" % suggestion[0]
    elif suggestion:
        hint = "did you mean %r?" % suggestion[0]
    else:
        hint = "documented commands: %s" % spec.all_usages()
    return _finding(
        "SL001",
        script,
        line.number,
        "%r is not a documented command" % line.command,
        hint=hint,
        line_text=line.raw,
        source=GUIDE,
    )


def _argument_checks(
    script: Script,
    line: ScriptLine,
    command: spec.Command,
    options: Options,
) -> List[Finding]:
    findings: List[Finding] = []
    args = list(line.args)
    shape = command.shape

    for index, arg in enumerate(args):
        if arg == "" and not (shape == "profile" and index == 0):
            findings.append(
                _finding(
                    "SL005",
                    script,
                    line.number,
                    "argument %d is empty" % (index + 1),
                    hint="usage: %s" % command.usage,
                    line_text=line.raw,
                    source=command.source,
                )
            )
        elif arg != arg.strip():
            findings.append(
                _finding(
                    "SL015",
                    script,
                    line.number,
                    "argument %d has leading or trailing whitespace: %r"
                    % (index + 1, arg),
                    hint="name matching compares the text as written",
                    line_text=line.raw,
                    source=command.source,
                )
            )

    count = len(args)
    if count < command.min_args or (
        command.max_args is not None and count > command.max_args
    ):
        findings.append(
            _finding(
                "SL002",
                script,
                line.number,
                "%r takes %s, got %d"
                % (command.name, _count_phrase(command), count),
                hint="usage: %s" % command.usage,
                line_text=line.raw,
                source=command.source,
            )
        )
        return findings

    if shape:
        findings.extend(_shape_checks(script, line, command, options))
    else:
        findings.extend(_positional_checks(script, line, command))
    return findings


def _positional_checks(
    script: Script, line: ScriptLine, command: spec.Command
) -> List[Finding]:
    findings: List[Finding] = []
    for index, arg in enumerate(line.args):
        if arg.strip() == "":
            continue
        if index < len(command.args):
            arg_spec = command.args[index]
        elif command.max_args is None:
            arg_spec = spec.ArgSpec(spec.TEXT, "value")
        else:
            continue
        findings.extend(_check_arg(script, line, command, index, arg, arg_spec))
    return findings


def _check_arg(
    script: Script,
    line: ScriptLine,
    command: spec.Command,
    index: int,
    arg: str,
    arg_spec: spec.ArgSpec,
) -> List[Finding]:
    findings: List[Finding] = []
    label = arg_spec.label or "argument"
    if arg_spec.kind == spec.INT:
        try:
            value = int(arg)
        except ValueError:
            findings.append(
                _finding(
                    "SL003",
                    script,
                    line.number,
                    "%s %r is not a number" % (label, arg),
                    hint="usage: %s" % command.usage,
                    line_text=line.raw,
                    source=command.source,
                )
            )
            return findings
        if arg_spec.minimum is not None and value < arg_spec.minimum:
            findings.append(
                _finding(
                    "SL004",
                    script,
                    line.number,
                    "%s %d is below the smallest value %d"
                    % (label, value, arg_spec.minimum),
                    hint="usage: %s" % command.usage,
                    line_text=line.raw,
                    source=command.source,
                )
            )
        if arg_spec.maximum is not None and value > arg_spec.maximum:
            findings.append(
                _finding(
                    "SL004",
                    script,
                    line.number,
                    "%s %d is above the largest value %d"
                    % (label, value, arg_spec.maximum),
                    hint="usage: %s" % command.usage,
                    line_text=line.raw,
                    source=command.source,
                )
            )
    elif arg_spec.kind == spec.ENUM:
        if arg not in arg_spec.values:
            hint = "allowed values: %s" % ", ".join(arg_spec.values)
            if arg.lower() in arg_spec.values:
                hint = "values are lower case: %r" % arg.lower()
            findings.append(
                _finding(
                    "SL004",
                    script,
                    line.number,
                    "%s %r is not one of the documented values"
                    % (label, arg),
                    hint=hint,
                    line_text=line.raw,
                    source=command.source,
                )
            )
    elif arg_spec.kind == spec.HEX:
        if not HEX_RE.match(arg.replace(" ", "")):
            findings.append(
                _finding(
                    "SL004",
                    script,
                    line.number,
                    "%s %r is not a hex value" % (label, arg),
                    hint="the plugin reads this argument with int(value, 16)",
                    line_text=line.raw,
                    source=command.source,
                )
            )
    return findings


def _shape_checks(
    script: Script,
    line: ScriptLine,
    command: spec.Command,
    options: Options,
) -> List[Finding]:
    shape = command.shape
    if shape == "walk":
        return _walk_checks(script, line, command)
    if shape == "wait":
        return _wait_checks(script, line, command)
    if shape == "teleport":
        return _teleport_checks(script, line, command, options)
    if shape == "quest":
        return _quest_checks(script, line, command, options)
    if shape == "use":
        return _use_checks(script, line, command)
    if shape == "profile":
        return _profile_checks(script, line, command)
    if shape == "oldtrade":
        return _oldtrade_checks(script, line, command)
    if shape == "chat":
        return _chat_checks(script, line, command)
    return []


def _walk_checks(
    script: Script, line: ScriptLine, command: spec.Command
) -> List[Finding]:
    findings: List[Finding] = []
    values: List[int] = []
    for arg in line.args:
        if arg.strip() == "":
            return findings
        try:
            values.append(int(arg))
        except ValueError:
            findings.append(
                _finding(
                    "SL003",
                    script,
                    line.number,
                    "walk coordinates must be numbers, %r is not" % arg,
                    hint="usage: %s" % command.usage,
                    line_text=line.raw,
                    source=command.source,
                )
            )
            return findings

    if len(values) == 3 and values[0] > spec.COORDINATE_MAX:
        findings.append(
            _finding(
                "SL007",
                script,
                line.number,
                "the first value %d is above the coordinate range, so it is probably "
                "a cave region id in a three-argument walk" % values[0],
                hint="caves take four arguments: walk,%d,<x>,<y>,<z>" % values[0],
                line_text=line.raw,
                source=command.source,
            )
        )
        return findings

    if len(values) == 4:
        region = values[0]
        if region < spec.REGION_MIN or region > spec.REGION_MAX:
            findings.append(
                _finding(
                    "SL004",
                    script,
                    line.number,
                    "region id %d is outside %d..%d"
                    % (region, spec.REGION_MIN, spec.REGION_MAX),
                    hint="cave region ids look like 32775 in the guide's example",
                    line_text=line.raw,
                    source=command.source,
                )
            )
        coordinates = values[1:]
        labels = ("x", "y", "z")
    else:
        coordinates = values
        labels = ("x", "y", "z")

    for label, value in zip(labels, coordinates):
        if value < spec.COORDINATE_MIN or value > spec.COORDINATE_MAX:
            findings.append(
                _finding(
                    "SL006",
                    script,
                    line.number,
                    "%s coordinate %d is outside %d..%d"
                    % (label, value, spec.COORDINATE_MIN, spec.COORDINATE_MAX),
                    hint="cave coordinates need the region id first: "
                    "walk,<region>,<x>,<y>,<z>",
                    line_text=line.raw,
                    source=command.source,
                )
            )

    return findings


def _wait_checks(
    script: Script, line: ScriptLine, command: spec.Command
) -> List[Finding]:
    findings: List[Finding] = []
    if not line.args:
        return findings
    arg = line.args[0]
    if arg.strip() == "":
        return findings
    try:
        value = int(arg)
    except ValueError:
        return [
            _finding(
                "SL003",
                script,
                line.number,
                "wait takes a number of milliseconds, %r is not a number" % arg,
                hint="usage: %s" % command.usage,
                line_text=line.raw,
                source=command.source,
            )
        ]
    if value < 0:
        findings.append(
            _finding(
                "SL004",
                script,
                line.number,
                "wait %d is negative" % value,
                hint="usage: %s" % command.usage,
                line_text=line.raw,
                source=command.source,
            )
        )
    elif value == 0:
        findings.append(
            _finding(
                "SL011",
                script,
                line.number,
                "wait 0 does not wait at all",
                hint="the unit is milliseconds: wait,5000 is five seconds",
                line_text=line.raw,
                source=command.source,
            )
        )
    elif value < 1000:
        findings.append(
            _finding(
                "SL011",
                script,
                line.number,
                "wait %d is %d milliseconds, which looks like a number of seconds"
                % (value, value),
                hint="the guide's unit is milliseconds: wait,5000 is five seconds",
                line_text=line.raw,
                source=command.source,
            )
        )
    elif value > 3600000:
        findings.append(
            _finding(
                "SL011",
                script,
                line.number,
                "wait %d is over an hour" % value,
                hint="the unit is milliseconds; check the value",
                line_text=line.raw,
                source=command.source,
            )
        )
    return findings


def _teleport_checks(
    script: Script,
    line: ScriptLine,
    command: spec.Command,
    options: Options,
) -> List[Finding]:
    findings: List[Finding] = []
    if not options.name_check:
        return findings
    for index, arg in enumerate(line.args):
        if arg.strip() == "":
            continue
        match = nearest_documented_name(arg, (TOWN, NPC))
        if match is not None:
            entry, ratio = match
            findings.append(
                _finding(
                    "SL012",
                    script,
                    line.number,
                    "%r looks like a misspelling of %r, which the guide uses"
                    % (arg, entry.name),
                    hint="the guide lists examples only, so a name it does not use "
                    "is not an error; this one is close to a name it does",
                    line_text=line.raw,
                    source=entry.source,
                )
            )
    return findings


def _quest_checks(
    script: Script,
    line: ScriptLine,
    command: spec.Command,
    options: Options,
) -> List[Finding]:
    findings: List[Finding] = []
    if len(line.args) >= 1 and line.args[0].strip() and options.name_check:
        match = nearest_documented_name(line.args[0], (NPC,))
        if match is not None:
            entry, _ = match
            findings.append(
                _finding(
                    "SL012",
                    script,
                    line.number,
                    "quest NPC %r looks like a misspelling of %r"
                    % (line.args[0], entry.name),
                    hint="the guide lists examples only",
                    line_text=line.raw,
                    source=entry.source,
                )
            )
    if len(line.args) == 3 and line.args[2].strip():
        value = line.args[2]
        if value not in ("safe", "danger"):
            hint = "allowed values: safe, danger"
            if value.lower() in ("safe", "danger"):
                hint = "values are lower case: %r" % value.lower()
            findings.append(
                _finding(
                    "SL004",
                    script,
                    line.number,
                    "trade type %r is not safe or danger" % value,
                    hint=hint,
                    line_text=line.raw,
                    source=command.source,
                )
            )
    return findings


def _use_checks(
    script: Script, line: ScriptLine, command: spec.Command
) -> List[Finding]:
    findings: List[Finding] = []
    if not line.args:
        return findings
    item = "".join(line.args[0].split()).casefold()
    if "returnscroll" not in item:
        findings.append(
            _finding(
                "SL022",
                script,
                line.number,
                "%r is not a return scroll" % line.args[0],
                hint="the guide says return scrolls are the only item 'use' supports",
                line_text=line.raw,
                source=command.source,
            )
        )
    return findings


def _profile_checks(
    script: Script, line: ScriptLine, command: spec.Command
) -> List[Finding]:
    # An empty name is documented: it loads the default profile.
    return []


def _oldtrade_checks(
    script: Script, line: ScriptLine, command: spec.Command
) -> List[Finding]:
    findings: List[Finding] = []
    if not line.args:
        return findings
    action = line.args[0]
    if action not in ("spawn", "buy", "sell"):
        findings.append(
            _finding(
                "SL004",
                script,
                line.number,
                "oldtrade action %r is not spawn, buy or sell" % action,
                hint="usage: %s" % command.usage,
                line_text=line.raw,
                source=command.source,
            )
        )
        return findings
    if action == "spawn" and len(line.args) > 2:
        findings.append(
            _finding(
                "SL002",
                script,
                line.number,
                "oldtrade,spawn takes 1 or 2 arguments, got %d" % len(line.args),
                hint="usage: oldtrade,spawn[,<scroll>]",
                line_text=line.raw,
                source=command.source,
            )
        )
    if action == "sell" and len(line.args) != 1:
        findings.append(
            _finding(
                "SL002",
                script,
                line.number,
                "oldtrade,sell takes no arguments, got %d" % (len(line.args) - 1),
                hint="usage: oldtrade,sell",
                line_text=line.raw,
                source=command.source,
            )
        )
    if action == "buy":
        if len(line.args) < 2:
            findings.append(
                _finding(
                    "SL002",
                    script,
                    line.number,
                    "oldtrade,buy needs a star count",
                    hint="usage: oldtrade,buy,<star>[,<item>]",
                    line_text=line.raw,
                    source=command.source,
                )
            )
            return findings
        if len(line.args) > 3:
            findings.append(
                _finding(
                    "SL002",
                    script,
                    line.number,
                    "oldtrade,buy takes 2 or 3 arguments, got %d" % len(line.args),
                    hint="usage: oldtrade,buy,<star>[,<item>]",
                    line_text=line.raw,
                    source=command.source,
                )
            )
        star = line.args[1]
        if star.strip():
            try:
                count = int(star)
            except ValueError:
                findings.append(
                    _finding(
                        "SL003",
                        script,
                        line.number,
                        "star count %r is not a number" % star,
                        hint="usage: oldtrade,buy,<star>[,<item>]",
                        line_text=line.raw,
                        source=command.source,
                    )
                )
            else:
                if count < 0:
                    findings.append(
                        _finding(
                            "SL004",
                            script,
                            line.number,
                            "star count %d is negative" % count,
                            hint="0 fills the transport, 1 to 5 buys stars, more "
                            "than 5 buys exactly that many items",
                            line_text=line.raw,
                            source=command.source,
                        )
                    )
    return findings


def _chat_checks(
    script: Script, line: ScriptLine, command: spec.Command
) -> List[Finding]:
    findings: List[Finding] = []
    if not line.args:
        return findings
    kind = line.args[0].strip()
    allowed = ("all", "party", "guild", "union", "stall", "global", "private")
    if kind.lower() not in allowed:
        findings.append(
            _finding(
                "SL004",
                script,
                line.number,
                "chat type %r is not one of the documented types" % kind,
                hint="allowed types: %s" % ", ".join(allowed),
                line_text=line.raw,
                source=command.source,
            )
        )
        return findings
    if kind.lower() == "private":
        if len(line.args) < 3:
            findings.append(
                _finding(
                    "SL002",
                    script,
                    line.number,
                    "chat,private needs a player name and a message",
                    hint="usage: chat,private,<name>,<message>",
                    line_text=line.raw,
                    source=command.source,
                )
            )
    elif len(line.args) < 2:
        findings.append(
            _finding(
                "SL002",
                script,
                line.number,
                "chat,%s needs a message" % kind.lower(),
                hint="usage: chat,<type>,<message>",
                line_text=line.raw,
                source=command.source,
            )
        )
    return findings


def _flow_checks(script: Script, options: Options) -> List[Finding]:
    findings: List[Finding] = []
    commands = script.commands

    terminal_at: Optional[ScriptLine] = None
    for line in commands:
        if terminal_at is not None:
            findings.append(
                _finding(
                    "SL008",
                    script,
                    line.number,
                    "this line never runs: line %d is %r, which ends the script"
                    % (terminal_at.number, terminal_at.command),
                    hint="move it above line %d or delete it" % terminal_at.number,
                    line_text=line.raw,
                    source=GUIDE,
                )
            )
        elif line.command in TERMINAL:
            terminal_at = line

    if options.kind == KIND_TRAINING:
        for line in commands:
            if line.command in TOWN_ONLY:
                findings.append(
                    _finding(
                        "SL018",
                        script,
                        line.number,
                        "%r only works in town scripts, and this file was given as a "
                        "training script" % line.command,
                        hint="the guide says DoScript executes the walk script and can "
                        "only be used in town scripts",
                        line_text=line.raw,
                        source=spec.documented(line.command).source
                        if spec.documented(line.command)
                        else GUIDE,
                    )
                )

    findings.extend(_path_checks(script, options))
    return findings


def _walk_point(line: ScriptLine) -> Optional[Tuple[int, int, int, Optional[int]]]:
    try:
        values = [int(arg) for arg in line.args]
    except ValueError:
        return None
    if len(values) == 3:
        return (values[0], values[1], values[2], None)
    if len(values) == 4:
        return (values[1], values[2], values[3], values[0])
    return None


def _path_checks(script: Script, options: Options) -> List[Finding]:
    findings: List[Finding] = []
    previous: Optional[ScriptLine] = None
    transition_since = True  # nothing to compare before the first walk
    for line in script.commands:
        if line.command in TRANSITIONS:
            transition_since = True
            continue
        if line.command != "walk":
            continue
        point = _walk_point(line)
        if previous is not None and point is not None:
            previous_point = _walk_point(previous)
            if previous_point is not None:
                findings.extend(
                    _compare_walk(script, previous, previous_point, line, point, transition_since, options)
                )
        previous = line
        transition_since = False
    return findings


def _compare_walk(
    script: Script,
    previous: ScriptLine,
    previous_point: Tuple[int, int, int, Optional[int]],
    line: ScriptLine,
    point: Tuple[int, int, int, Optional[int]],
    transition_since: bool,
    options: Options,
) -> List[Finding]:
    findings: List[Finding] = []
    x, y, z, region = point
    previous_x, previous_y, previous_z, previous_region = previous_point

    if (x, y, z, region) == (previous_x, previous_y, previous_z, previous_region):
        findings.append(
            _finding(
                "SL017",
                script,
                line.number,
                "same coordinates as line %d" % previous.number,
                hint="a repeated walk point does nothing; delete one of them",
                line_text=line.raw,
                source=GUIDE,
            )
        )
        return findings

    if transition_since:
        return findings

    if (region is None) != (previous_region is None):
        findings.append(
            _finding(
                "SL010",
                script,
                line.number,
                "the path switches between cave (region,x,y,z) and outdoor (x,y,z) "
                "coordinates with no teleport between them",
                hint="caves take a region id first; put the cave entrance or a "
                "teleport between the two points",
                line_text=line.raw,
                source=GUIDE,
            )
        )
        return findings

    if region is not None and previous_region is not None and region != previous_region:
        findings.append(
            _finding(
                "SL010",
                script,
                line.number,
                "the cave region changes from %d to %d with no teleport between them"
                % (previous_region, region),
                hint="put the teleport or cave transition between the two points",
                line_text=line.raw,
                source=GUIDE,
            )
        )
        return findings

    if options.max_jump > 0:
        distance = math.hypot(x - previous_x, y - previous_y)
        if distance > options.max_jump:
            findings.append(
                _finding(
                    "SL009",
                    script,
                    line.number,
                    "this walk point is %d units from line %d with no teleport, use "
                    "or recall between them" % (round(distance), previous.number),
                    hint="add the teleport or return scroll that moves the character, "
                    "or raise --max-jump (now %d)" % options.max_jump,
                    line_text=line.raw,
                    source=GUIDE,
                )
            )
    return findings
