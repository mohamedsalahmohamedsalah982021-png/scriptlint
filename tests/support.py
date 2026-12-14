"""Helpers shared by the tests."""

import contextlib
import io
import sys
from pathlib import Path
from typing import Iterable, List, Optional, Sequence, Tuple

from scriptlint.checks import KIND_UNKNOWN, Options, lint
from scriptlint.parser import parse_bytes
from scriptlint.plugins import build_plugin_set

FIXTURES = Path(__file__).resolve().parent / "fixtures"
GOOD = FIXTURES / "good"
BAD = FIXTURES / "bad"

ALL_PLUGINS = ("xcontrol", "xpackettool", "xjupiter")


def options(
    plugins: Sequence[str] = ALL_PLUGINS,
    plugin_files: Sequence[str] = (),
    kind: str = KIND_UNKNOWN,
    max_jump: int = 3000,
    name_check: bool = True,
    comments: bool = True,
) -> Options:
    return Options(
        plugins=build_plugin_set(plugins, plugin_files),
        comments=comments,
        name_check=name_check,
        max_jump=max_jump,
        kind=kind,
    )


def lint_path(path: Path, **kwargs) -> List:
    script = parse_bytes(path.read_bytes(), str(path))
    return lint(script, options(**kwargs))


def codes(findings: Iterable) -> List[str]:
    return [finding.code for finding in findings]


class FakeStdin:
    """Stands in for sys.stdin when the CLI reads a script from a pipe."""

    def __init__(self, data: bytes) -> None:
        self.buffer = io.BytesIO(data)


def run_cli(argv: Sequence[str], stdin: bytes = b"") -> Tuple[int, str, str]:
    """Run the CLI in-process and return (exit code, stdout, stderr)."""
    from scriptlint import cli

    out = io.StringIO()
    err = io.StringIO()
    saved_stdin = sys.stdin
    sys.stdin = FakeStdin(stdin)
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = cli.main(list(argv))
    finally:
        sys.stdin = saved_stdin
    return code, out.getvalue(), err.getvalue()
