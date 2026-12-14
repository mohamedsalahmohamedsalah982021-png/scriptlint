"""Data types shared by the parser, the checks and the reporters."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict

ERROR = "error"
WARNING = "warning"

SEVERITIES = (ERROR, WARNING)


@dataclass(frozen=True)
class Finding:
    """One problem found in one place in one script."""

    code: str
    severity: str
    path: str
    line: int
    message: str
    hint: str = ""
    line_text: str = ""
    source: str = ""

    @property
    def sort_key(self) -> Any:
        return (self.path, self.line, self.code, self.message)

    def to_dict(self) -> Dict[str, Any]:
        data = {
            "code": self.code,
            "severity": self.severity,
            "path": self.path,
            "line": self.line,
            "message": self.message,
        }
        if self.hint:
            data["hint"] = self.hint
        if self.line_text:
            data["line_text"] = self.line_text
        if self.source:
            data["source"] = self.source
        return data
