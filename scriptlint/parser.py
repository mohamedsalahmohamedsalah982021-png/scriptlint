"""Turn a walk-script file into lines, each with a command name and arguments.

The format, from the phBot guide ("Script Commands") and the walk-script
write-up of 2 Dec 2026: a plain .txt file, one command per line, the command
name first, then the arguments separated by commas. Command names are case
sensitive.

Two things the sources do not define, handled here as data rather than rules:
comment lines and encoding. A line whose first non-space characters are "//"
is recorded as a comment (phBot staff said on the forum that comments are not
executed commands, and real scripts use "//" that way), and a file that is not
valid UTF-8 is read as Latin-1 so the rest of the script can still be checked.
"""

from __future__ import annotations

import codecs
from dataclasses import dataclass, field
from typing import List, Optional, Tuple

COMMENT_PREFIX = "//"

BLANK = "blank"
COMMENT = "comment"
COMMAND = "command"


@dataclass
class ScriptLine:
    number: int
    raw: str
    kind: str
    command: str = ""
    args: Tuple[str, ...] = ()

    @property
    def is_command(self) -> bool:
        return self.kind == COMMAND


@dataclass
class Script:
    path: str
    text: str
    lines: List[ScriptLine] = field(default_factory=list)
    had_bom: bool = False
    had_crlf: bool = False
    decode_error: Optional[str] = None

    @property
    def commands(self) -> List[ScriptLine]:
        return [line for line in self.lines if line.kind == COMMAND]

    @property
    def comments(self) -> List[ScriptLine]:
        return [line for line in self.lines if line.kind == COMMENT]


def parse_bytes(data: bytes, path: str) -> Script:
    """Parse raw file bytes, recording a BOM and a decode failure."""
    had_bom = data.startswith(codecs.BOM_UTF8)
    if had_bom:
        data = data[len(codecs.BOM_UTF8):]
    decode_error = None
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError as exc:
        decode_error = "%s at byte %d" % (exc.reason, exc.start)
        text = data.decode("latin-1")
    return parse_text(text, path, had_bom=had_bom, decode_error=decode_error)


def parse_text(
    text: str,
    path: str,
    had_bom: bool = False,
    decode_error: Optional[str] = None,
) -> Script:
    """Parse already-decoded text. Line numbers are 1-based."""
    script = Script(
        path=path,
        text=text,
        had_bom=had_bom,
        had_crlf="\r\n" in text,
        decode_error=decode_error,
    )
    for number, raw in enumerate(text.splitlines(), start=1):
        stripped = raw.strip()
        if not stripped:
            script.lines.append(ScriptLine(number=number, raw=raw, kind=BLANK))
            continue
        if stripped.startswith(COMMENT_PREFIX):
            script.lines.append(ScriptLine(number=number, raw=raw, kind=COMMENT))
            continue
        fields = raw.split(",")
        script.lines.append(
            ScriptLine(
                number=number,
                raw=raw,
                kind=COMMAND,
                command=fields[0],
                args=tuple(fields[1:]),
            )
        )
    return script
