# Sources

Everything scriptlint treats as documented was read on **14 Dec 2026**. Each
command in `scriptlint/commands.py` names the guide page it comes from, and
`scriptlint --list-commands` prints them.

## The script format and the documented command set

- <https://guide.phbot.org/phbot/script-commands> - "Script Commands". The
  command list, the parameters under each heading, the examples
  (`walk,6400,800,0`, `walk,32775,-23232,-302,-76`, `teleport,Jangan,Donwhang`,
  `wait,5000`, `cast,Invisible`, `quest,Lost Soldier Chrom,Twisted (Unlimited
  Repeats)`), "All commands are case sensitive and the parameters must be
  separated by commas", `wait` in milliseconds, `use` supporting return scrolls
  only, and `DoScript` being limited to town scripts.
- <https://www.mohamedgado.com/writing/phbot-walk-scripts-commands> - "phBot walk
  scripts and script commands: the format and how plugins add their own",
  2 Dec 2026. One command per line with comma-separated arguments; plugin
  commands are plain Python functions named after the command; `args[0]` is the
  command name; the xControl command table (`chat`, `pinvite`, `wait_party`,
  `use_scroll`, `leaveparty`) with its argument rules; `inject` in xPacketTool;
  `AttackArea` in xJupiter; `walk` lines with three and with four numbers.

## Plugin commands and how phBot dispatches them

- <https://plugins.phbot.org/handling-script-commands> - "All script commands are
  passed to Python whether you have a function for it or not", `return 0`, and
  the argument list shape `['walk', '6434', '1099', '-32']`. This is why an
  unknown command is silent, and why scriptlint warns about commands from a
  plugin that is not loaded.
- <https://www.mohamedgado.com/writing/phbot-xcontrol-commands> - the xControl
  command reference, 11 Nov 2026, used to confirm that the xControl script
  commands are its own and not phBot's.

## Context used by individual rules

- <https://guide.phbot.org/phbot/training-area> - walk scripts are recorded and
  saved as files, and the page names Samarkand and Alexandria.
- <https://guide.phbot.org/phbot/trade> - the Jangan / Donwhang / Hotan trade
  loop example.
- <https://guide.phbot.org/phbot/map> - the So-Ok event quest NPC.
- <https://guide.phbot.org/phbot/town> - `_r.txt` are the iSRO town scripts,
  which is the one filename convention scriptlint infers a script kind from.
- <https://forum.projecthax.com/t/comment/6454> - a phBot staff reply, "Comments
  are not executed commands", in a thread where a user asks how to comment a
  script. This is the whole basis for treating `//` lines as comments, and it is
  thin: the guide does not document comment syntax.

## What was not verified

- No phBot installation was run, and no script was executed, so every rule is
  derived from the written sources above, not from observing the bot.
- Coordinate bounds (-32768..32767) and the cave region range are read off the
  guide's example (`32775` as a region id) rather than from a documented limit.
- The distance in SL009 is a judgement: the sources give no units or map scale.
- Item, skill and monster names are not checked at all; nothing public lists
  them completely.
