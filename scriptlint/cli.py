"""Command line interface for scriptlint."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path
from typing import List, Optional, Sequence, Tuple

from . import __version__
from .checks import KIND_TOWN, KIND_TRAINING, KIND_UNKNOWN, Options, lint
from .parser import parse_bytes
from .plugins import BUILTIN_PLUGINS, PluginError, build_plugin_set
from .report import (
    LintResult,
    count_findings,
    render_commands,
    render_json,
    render_text,
    should_fail,
)

EXIT_OK = 0
EXIT_FINDINGS = 1
EXIT_USAGE = 2

KIND_AUTO = "auto"


class UsageError(Exception):
    """A problem with the arguments or with reading a file."""


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="scriptlint",
        description="Check phBot walk scripts (.txt) against the documented command set.",
    )
    parser.add_argument(
        "paths",
        nargs="*",
        metavar="PATH",
        help="script files or folders of .txt scripts; - reads a script from stdin",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="print one JSON document instead of text",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="exit non-zero on warnings as well as errors",
    )
    parser.add_argument(
        "--plugins",
        action="append",
        default=[],
        metavar="NAME",
        help="enable a plugin command set: %s (repeatable or comma separated)"
        % ", ".join(sorted(BUILTIN_PLUGINS)),
    )
    parser.add_argument(
        "--plugin-file",
        action="append",
        default=[],
        metavar="PATH",
        help="enable commands from a JSON plugin file",
    )
    parser.add_argument(
        "--kind",
        choices=(KIND_AUTO, KIND_TOWN, KIND_TRAINING),
        default=KIND_AUTO,
        help="what kind of script this is; auto treats names ending in _r.txt as "
        "town scripts (default: auto)",
    )
    parser.add_argument(
        "--max-jump",
        type=int,
        default=3000,
        metavar="UNITS",
        help="flag walk points further apart than this with no teleport between "
        "them; 0 turns the check off (default: 3000)",
    )
    parser.add_argument(
        "--no-name-check",
        action="store_true",
        help="do not compare teleport and quest names with the guide's examples",
    )
    parser.add_argument(
        "--no-comments",
        action="store_true",
        help="treat // lines as command lines instead of comments",
    )
    parser.add_argument(
        "--list-commands",
        action="store_true",
        help="print the documented commands, the enabled plugin commands and the rules",
    )
    parser.add_argument(
        "--version",
        action="version",
        version="scriptlint %s" % __version__,
    )
    return parser


def _plugin_names(values: Sequence[str]) -> List[str]:
    names: List[str] = []
    for value in values:
        for part in value.split(","):
            part = part.strip()
            if part:
                names.append(part)
    return names


def _kind_for(path: str, requested: str) -> str:
    if requested != KIND_AUTO:
        return requested
    name = os.path.basename(path).lower()
    if name.endswith("_r.txt"):
        return KIND_TOWN
    return KIND_UNKNOWN


def _collect(paths: Sequence[str]) -> List[Tuple[str, Optional[bytes]]]:
    """Expand the paths into (display path, bytes or None for stdin)."""
    if not paths:
        raise UsageError("no script given; pass a file, a folder, or - for stdin")
    seen = set()
    items: List[Tuple[str, Optional[bytes]]] = []
    for raw in paths:
        if raw == "-":
            if "-" not in seen:
                seen.add("-")
                items.append(("-", None))
            continue
        path = Path(raw)
        if path.is_dir():
            found = sorted(
                str(child)
                for child in path.rglob("*")
                if child.is_file() and child.suffix.lower() == ".txt"
            )
            if not found:
                raise UsageError("%s: no .txt files in this folder" % raw)
            for child in found:
                if child not in seen:
                    seen.add(child)
                    items.append((child, None))
        elif path.is_file():
            text = str(path)
            if text not in seen:
                seen.add(text)
                items.append((text, None))
        else:
            raise UsageError("%s: no such file or folder" % raw)
    return items


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        plugins = build_plugin_set(_plugin_names(args.plugins), args.plugin_file)
    except PluginError as exc:
        print("scriptlint: error: %s" % exc, file=sys.stderr)
        return EXIT_USAGE

    if args.list_commands:
        print(render_commands(list(plugins.enabled)))
        return EXIT_OK

    try:
        items = _collect(args.paths)
    except UsageError as exc:
        print("scriptlint: error: %s" % exc, file=sys.stderr)
        return EXIT_USAGE

    results: List[LintResult] = []
    for display_path, _ in items:
        if display_path == "-":
            data = sys.stdin.buffer.read()
            path = "<stdin>"
        else:
            path = display_path
            try:
                with open(display_path, "rb") as handle:
                    data = handle.read()
            except OSError as exc:
                print(
                    "scriptlint: error: cannot read %s: %s"
                    % (display_path, exc.strerror or exc),
                    file=sys.stderr,
                )
                return EXIT_USAGE
        script = parse_bytes(data, path)
        options = Options(
            plugins=plugins,
            strict=args.strict,
            comments=not args.no_comments,
            name_check=not args.no_name_check,
            max_jump=args.max_jump,
            kind=_kind_for(path, args.kind),
        )
        results.append(LintResult(script=script, findings=lint(script, options)))

    summary = count_findings(results)
    options = Options(
        plugins=plugins,
        strict=args.strict,
        comments=not args.no_comments,
        name_check=not args.no_name_check,
        max_jump=args.max_jump,
        kind=args.kind,
    )
    if args.json:
        print(render_json(results, options))
    else:
        print(render_text(results, options))
    return EXIT_FINDINGS if should_fail(summary, args.strict) else EXIT_OK


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
