"""Render findings as text or as JSON."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Dict, List, Sequence

from . import __version__
from .checks import RULES, Options
from .model import ERROR, WARNING
from .parser import Script
from .plugins import BUILTIN_PLUGINS


@dataclass
class LintResult:
    script: Script
    findings: List

    @property
    def errors(self) -> int:
        return sum(1 for finding in self.findings if finding.severity == ERROR)

    @property
    def warnings(self) -> int:
        return sum(1 for finding in self.findings if finding.severity == WARNING)


def count_findings(results: Sequence[LintResult]) -> Dict[str, int]:
    errors = sum(result.errors for result in results)
    warnings = sum(result.warnings for result in results)
    return {
        "files": len(results),
        "errors": errors,
        "warnings": warnings,
        "findings": errors + warnings,
        "comments": sum(len(result.script.comments) for result in results),
    }


def should_fail(summary: Dict[str, int], strict: bool) -> bool:
    if summary["errors"]:
        return True
    return bool(strict and summary["warnings"])


def _file_summary(result: LintResult) -> str:
    parts = []
    if result.errors:
        parts.append("%d error%s" % (result.errors, "" if result.errors == 1 else "s"))
    if result.warnings:
        parts.append(
            "%d warning%s" % (result.warnings, "" if result.warnings == 1 else "s")
        )
    return ", ".join(parts)


def render_text(results: Sequence[LintResult], options: Options) -> str:
    lines: List[str] = []
    for result in results:
        if not result.findings:
            lines.append("%s: ok" % result.script.path)
            continue
        lines.append("%s: %s" % (result.script.path, _file_summary(result)))
        for finding in result.findings:
            lines.append(
                "%s:%d: %s %s %s"
                % (
                    finding.path,
                    finding.line,
                    finding.severity,
                    finding.code,
                    finding.message,
                )
            )
            if finding.line_text:
                lines.append("    %s" % finding.line_text.strip())
            if finding.hint:
                lines.append("    hint: %s" % finding.hint)
    summary = count_findings(results)
    if lines:
        lines.append("")
    if summary["findings"]:
        lines.append(
            "%d error%s, %d warning%s in %d file%s"
            % (
                summary["errors"],
                "" if summary["errors"] == 1 else "s",
                summary["warnings"],
                "" if summary["warnings"] == 1 else "s",
                summary["files"],
                "" if summary["files"] == 1 else "s",
            )
        )
    else:
        lines.append(
            "no findings in %d file%s"
            % (summary["files"], "" if summary["files"] == 1 else "s")
        )
    if summary["comments"]:
        files_with_comments = sum(
            1 for result in results if result.script.comments
        )
        lines.append(
            "note: %d line%s in %d file%s skipped as comments (// ...); the guide "
            "does not document comment syntax"
            % (
                summary["comments"],
                "" if summary["comments"] == 1 else "s",
                files_with_comments,
                "" if files_with_comments == 1 else "s",
            )
        )
    return "\n".join(lines)


def render_json(results: Sequence[LintResult], options: Options) -> str:
    summary = count_findings(results)
    payload: Dict[str, Any] = {
        "tool": "scriptlint",
        "version": __version__,
        "strict": options.strict,
        "kind": options.kind,
        "plugins": list(options.plugins.enabled),
        "files": [
            {
                "path": result.script.path,
                "lines": len(result.script.lines),
                "commands": len(result.script.commands),
                "comments": len(result.script.comments),
                "findings": [finding.to_dict() for finding in result.findings],
            }
            for result in results
        ],
        "findings": [
            finding.to_dict() for result in results for finding in result.findings
        ],
        "summary": summary,
        "exit_code": 1 if should_fail(summary, options.strict) else 0,
    }
    return json.dumps(payload, indent=2, ensure_ascii=False)


def render_commands(plugin_names: Sequence[str] = ()) -> str:
    from . import commands as spec

    lines: List[str] = []
    lines.append("documented commands (%d), from %s" % (len(spec.DOCUMENTED), spec.GUIDE))
    for command in spec.DOCUMENTED:
        lines.append("  %-16s %s" % (command.name, command.usage))
        if command.summary:
            lines.append("  %-16s %s" % ("", command.summary))
    for key in plugin_names:
        plugin = BUILTIN_PLUGINS.get(key)
        if plugin is None:
            continue
        version = " %s" % plugin.version if plugin.version else ""
        lines.append("")
        lines.append(
            "plugin commands (%d), from %s%s, %s"
            % (len(plugin.commands), plugin.title, version, plugin.source)
        )
        for command in plugin.commands:
            lines.append("  %-16s %s" % (command.name, command.usage))
            if command.summary:
                lines.append("  %-16s %s" % ("", command.summary))
    lines.append("")
    lines.append("rules (%d), see docs/RULES.md" % len(RULES))
    for code in sorted(RULES):
        name, severity, summary = RULES[code]
        lines.append("  %s  %-7s %-22s %s" % (code, severity, name, summary))
    return "\n".join(lines)
