# Rules

Every finding carries a code, a severity and the place it was found. Errors are
things phBot cannot do what the line says; warnings are things worth a look.

`--strict` makes warnings fail the run. Without it only errors do.

| Code | Name | Severity | What triggers it | Basis |
| --- | --- | --- | --- | --- |
| SL001 | unknown-command | error | The command name is not in the documented set and not in an enabled plugin. | Guide, "Script Commands" |
| SL002 | argument-count | error | Fewer or more arguments than the command takes. | Guide, parameters per command |
| SL003 | bad-integer | error | An argument that must be a number is not one. | Guide, parameter types |
| SL004 | bad-value | error | An argument is outside the documented values or range. | Guide, `mount`, `terminate`, `quest`, `oldtrade` |
| SL005 | empty-argument | error | An argument is empty, for example after a trailing comma. | Format: arguments separated by commas |
| SL006 | coordinate-out-of-range | error | A `walk` coordinate is outside -32768..32767. | Inferred from the client's coordinate range |
| SL007 | cave-region-missing | error | A three-argument `walk` starts with a value above the coordinate range, so it is a cave region id. | Inferred from the guide's cave example |
| SL008 | line-after-terminal | warning | The line comes after `stop` or `disconnect`, so it never runs. | Guide: those commands stop or disconnect |
| SL009 | path-jump | warning | Two `walk` points are further apart than `--max-jump` with no `teleport`, `use` or `recall` between them. | Heuristic |
| SL010 | coordinate-mode-switch | warning | The path switches between cave and outdoor coordinates, or between cave regions, with no teleport between. | Heuristic |
| SL011 | wait-duration | warning | A `wait` is 0, under 1000, or over an hour. | Guide: the unit is milliseconds |
| SL012 | name-misspelling | warning | A `teleport` or `quest` name is a near miss of a name the guide uses. | Guide's examples; only near misses are reported |
| SL013 | byte-order-mark | error | The file starts with a BOM, which becomes part of the first command name. | Format: command name first |
| SL014 | crlf-line-endings | warning | The file uses CRLF line endings. | Format: one command per line |
| SL015 | stray-whitespace | warning | A command name or argument has leading or trailing whitespace. | Inferred: names are compared as written |
| SL016 | inline-comment | warning | A command line contains `//`; phBot does not strip it, so it lands in an argument. | Inferred from the parser's behaviour |
| SL017 | duplicate-walk | warning | Two `walk` lines in a row have the same coordinates. | Heuristic |
| SL018 | town-only-command | error | `DoScript` in a file given as a training script. | Guide: "can only be used in town scripts" |
| SL019 | empty-file | warning | The script has no commands. | Format |
| SL020 | non-ascii | warning | The script contains non-ASCII characters. | Inferred: the guide's examples are ASCII |
| SL021 | plugin-not-enabled | warning | The command belongs to a plugin set that is not enabled. | Plugin docs: unknown commands are passed on silently |
| SL022 | unsupported-use-item | warning | `use` names something other than a return scroll. | Guide: return scrolls are the only supported item |
| SL023 | encoding-error | error | The file is not valid UTF-8; it is read as Latin-1 so the rest can still be checked. | Format |

## Notes on the judgement calls

- **SL006 / SL007** never both fire on one line: a three-argument `walk` whose
  first value is above the coordinate range is reported once, as a cave region
  id in the wrong shape.
- **SL009** counts a gap of `--max-jump` units (default 3000) in the x/y plane
  and is reset by `teleport`, `use`, `recall` and `DoScript`. Coordinates are in
  game units, and the guide gives no scale, so the default is a judgement, not a
  documented limit. `--max-jump 0` turns the check off.
- **SL012** only fires when the name is at least 85% similar to a name the guide
  uses, so a private server's own NPC names are left alone.
- **SL017** compares the whole line's coordinates, so a different `z` is not a
  duplicate.
- **Comments** are skipped by default and disclosed in the run summary, because
  the format has no documented comment syntax.
