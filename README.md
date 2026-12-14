# scriptlint

A linter for phBot walk scripts: plain `.txt` files with one command per line,
the command name first, then the arguments separated by commas.

```bash
scriptlint my_script.txt
```

It reads text files. It does not start phBot, talk to a game client or touch
packets.

## Why it is worth having

phBot hands every line of a walk script to the plugin layer whether or not a
command exists for it, so a misspelled or invented command is not an error you
see: the line is passed along and nothing happens. The plugin docs say it
plainly ("All script commands are passed to Python whether you have a function
for it or not", <https://plugins.phbot.org/handling-script-commands>). A script
full of `walk` lines is also hand-edited text, where a missing comma or a
coordinate copied from a cave into an outdoor route is easy to miss until a
character is stuck in a field somewhere.

scriptlint reads the script the way phBot does and reports the lines that
cannot do what they say.

## What it checks

| Area | Examples |
| --- | --- |
| Command names | unknown commands, wrong case (`Walk`), a command from a plugin that is not loaded |
| Arguments | too few or too many, empty argument after a trailing comma, stray spaces, numbers that are not numbers |
| Values | `mount` type, `terminate` type, `quest` trade type, `oldtrade` action and star count, coordinates outside the client range, a cave region id in a three-argument `walk` |
| Flow | lines after `stop` or `disconnect`, a jump of thousands of units with no teleport between, a path that switches between cave and outdoor coordinates |
| File | byte-order mark, CRLF endings, invalid UTF-8, non-ASCII characters, no commands at all |
| Names | a teleport or quest name that is a near miss of a name the guide uses |

The full list with severities is in [docs/RULES.md](docs/RULES.md), and
`scriptlint --list-commands` prints every command it knows with the guide page
it came from.

## Install

```bash
python -m pip install -e .
scriptlint --version
```

Python 3.8 or newer, standard library only.

## Use

```bash
scriptlint script.txt                  # one file
scriptlint scripts/                    # every .txt under a folder
scriptlint scripts/ --strict           # warnings fail too
scriptlint scripts/ --json             # one JSON document
scriptlint - < script.txt              # read a script from stdin
scriptlint --plugins xcontrol,xpackettool,xjupiter
scriptlint --list-commands
```

Exit codes:

| Code | Meaning |
| --- | --- |
| 0 | no findings, or only warnings without `--strict` |
| 1 | findings that fail the run (any error, or any warning with `--strict`) |
| 2 | the arguments or a file could not be used |

### Text output

```text
$ scriptlint tests/fixtures/bad/arg_counts.txt
tests/fixtures/bad/arg_counts.txt: 5 errors
tests/fixtures/bad/arg_counts.txt:1: error SL002 'walk' takes 3 to 4 arguments, got 2
    walk,6400,800
    hint: usage: walk,<x>,<y>,<z>  |  walk,<region>,<x>,<y>,<z>
tests/fixtures/bad/arg_counts.txt:2: error SL002 'teleport' takes 2 arguments, got 1
    teleport,Jangan
    hint: usage: teleport,<source>,<destination>
tests/fixtures/bad/arg_counts.txt:3: error SL002 'wait' takes 1 argument, got 0
    wait
    hint: usage: wait,<milliseconds>
tests/fixtures/bad/arg_counts.txt:4: error SL005 argument 1 is empty
    cast,
    hint: usage: cast,<skill name>
tests/fixtures/bad/arg_counts.txt:5: error SL002 'DoStall' takes no arguments, got 1
    DoStall,1
    hint: usage: DoStall

5 errors, 0 warnings in 1 file
```

Every file gets a line of its own (`path: ok` when it is clean), so a run tells
you what it looked at.

### JSON output

```json
{
  "tool": "scriptlint",
  "version": "0.1.0",
  "strict": false,
  "kind": "auto",
  "plugins": [],
  "files": [
    {
      "path": "tests/fixtures/bad/path_jump.txt",
      "lines": 2,
      "commands": 2,
      "comments": 0,
      "findings": [
        {
          "code": "SL009",
          "severity": "warning",
          "path": "tests/fixtures/bad/path_jump.txt",
          "line": 2,
          "message": "this walk point is 12587 units from line 1 with no teleport, use or recall between them",
          "hint": "add the teleport or return scroll that moves the character, or raise --max-jump (now 3000)",
          "line_text": "walk,9000,9000,0",
          "source": "https://guide.phbot.org/phbot/script-commands"
        }
      ]
    }
  ],
  "findings": [
    {
      "code": "SL009",
      "severity": "warning",
      "path": "tests/fixtures/bad/path_jump.txt",
      "line": 2,
      "message": "this walk point is 12587 units from line 1 with no teleport, use or recall between them",
      "hint": "add the teleport or return scroll that moves the character, or raise --max-jump (now 3000)",
      "line_text": "walk,9000,9000,0",
      "source": "https://guide.phbot.org/phbot/script-commands"
    }
  ],
  "summary": {
    "files": 1,
    "errors": 0,
    "warnings": 1,
    "findings": 1,
    "comments": 0
  },
  "exit_code": 0
}
```

`findings` is the same list flattened across files, in the order it is reported.

## Plugins

A plugin adds a script command by defining a Python function with that name, so
the commands a script may use depend on which plugins are loaded. scriptlint
ships three sets read from the 2 Dec 2026 walk-script write-up, and warns
instead of failing when it sees a command from a set you did not enable:

| Set | Commands | Source |
| --- | --- | --- |
| `xcontrol` | `chat`, `pinvite`, `wait_party`, `use_scroll`, `leaveparty` | xControl 1.9.1 |
| `xpackettool` | `inject` | xPacketTool |
| `xjupiter` | `AttackArea` | xJupiter 4.5 |

Any other plugin's commands can be described in a JSON file:

```json
{
  "name": "myplugin",
  "title": "My Plugin",
  "source": "https://example.invalid/myplugin",
  "commands": {
    "mycommand": {
      "usage": "mycommand,<count>[,<name>]",
      "summary": "What the command does.",
      "min": 1,
      "max": 2,
      "args": ["int:1:100", "name"]
    }
  }
}
```

```bash
scriptlint script.txt --plugin-file myplugin.json
```

Argument types are `int`, `int:min:max`, `enum:a,b`, `name`, `text` and `hex`.

## Documented, inferred, and out of reach

**From the guide and the write-up:** the command set and the argument counts,
that command names are case sensitive, that `wait` is in milliseconds, that
`walk` takes an optional cave region id first, the `teleport` and `quest` name
arguments, the `mount`/`terminate`/`oldtrade`/`profile` argument rules, that
`use` supports return scrolls only, and that `DoScript` only works in town
scripts.

**Inferred, and marked as such in the code:**

- `//` lines are treated as comments. The guide does not define comment syntax;
  a phBot staff reply on the forum says comments are not executed commands, and
  published scripts use `//` that way. `--no-comments` stops treating them as
  comments.
- Coordinates are checked against the client's signed 16-bit range, and a
  four-argument `walk` is read as `region,x,y,z` because the guide's cave example
  is `walk,32775,-23232,-302,-76`.
- `SL009` (path jump) and `SL010` (cave/outdoor switch) are distance and shape
  heuristics, not something the guide states.
- A file whose name ends in `_r.txt` is treated as a town script for the
  `DoScript` rule, because the guide calls `_r.txt` the iSRO town scripts.
  `--kind town|training` overrides the guess.

**Out of reach:** there is no map, no client data and no server data here, so
scriptlint cannot say that a walk point is unreachable in the game, that an item
or skill name exists, or that a coordinate is inside a training area. It also
only knows the plugin commands you enable. The name check compares against the
names the guide itself uses and only reports near misses, so a name it does not
know is left alone.

## Layout

```
scriptlint/            the package
  commands.py          the documented command table, with the guide heading per command
  plugins.py           plugin command sets and the plugin switch
  parser.py            script text to lines
  checks.py            the rules
  names.py             names the guide uses
  report.py, cli.py    output and the command line
tests/                 unittest cases runnable with pytest or unittest
  fixtures/good/       scripts that must lint clean, also under --strict
  fixtures/bad/        one deliberate mistake per rule
docs/RULES.md          every rule with its severity and basis
docs/SOURCES.md        every source with the date it was read
.github/workflows/ci.yml
```

## Tests

```bash
python -m pytest -q
python -m unittest discover -s tests -q
```

The good fixtures must produce no findings at all, including under `--strict`,
and each bad fixture must produce exactly the rule codes listed in
`tests/test_rules.py`. A test also checks that every rule in the code appears in
a fixture.

## Licence

MIT.
