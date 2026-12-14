"""The documented phBot walk-script command set.

Every entry names the guide page and heading it comes from, so a reviewer can
check it against the guide without trusting this file:

    https://guide.phbot.org/phbot/script-commands

Argument counts follow the parameters listed under each heading. Where the
guide gives an optional parameter it is marked optional here. Nothing in this
table is inferred from a plugin or from memory.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Optional, Tuple

GUIDE = "https://guide.phbot.org/phbot/script-commands"

# phBot coordinates are the client's signed 16-bit values. The guide's cave
# example uses a region id of 32775 and coordinates inside the same range.
COORDINATE_MIN = -32768
COORDINATE_MAX = 32767
REGION_MIN = 1
REGION_MAX = 65535

# Argument kinds.
INT = "int"
ENUM = "enum"
NAME = "name"
TEXT = "text"
HEX = "hex"


@dataclass(frozen=True)
class ArgSpec:
    kind: str
    label: str
    values: Tuple[str, ...] = ()
    minimum: Optional[int] = None
    maximum: Optional[int] = None


@dataclass(frozen=True)
class Command:
    name: str
    usage: str
    summary: str
    heading: str
    min_args: int
    max_args: Optional[int]  # None means "no upper limit"
    args: Tuple[ArgSpec, ...] = ()
    shape: str = ""
    plugin: str = ""
    source: str = GUIDE


def _command(
    name: str,
    usage: str,
    summary: str,
    min_args: int,
    max_args: Optional[int],
    heading: Optional[str] = None,
    args: Tuple[ArgSpec, ...] = (),
    shape: str = "",
) -> Command:
    return Command(
        name=name,
        usage=usage,
        summary=summary,
        heading=heading or name,
        min_args=min_args,
        max_args=max_args,
        args=args,
        shape=shape,
    )


_DO_NPC_HEADING = (
    "DoBlacksmith, DoHerbalist, DoStable, DoStorage, DoGuildStorage, "
    "DoGroceryTrader, DoProtectorTrader, DoJupiter"
)

_DO_NPC = (
    ("DoBlacksmith", "Enter the blacksmith to buy or sell items."),
    ("DoHerbalist", "Enter the herbalist to buy or sell items."),
    ("DoStable", "Enter the stable to buy or sell items."),
    ("DoStorage", "Enter storage."),
    ("DoGuildStorage", "Enter guild storage."),
    ("DoGroceryTrader", "Enter the grocery trader."),
    ("DoProtectorTrader", "Enter the protector trader."),
    ("DoJupiter", "Enter the Jupiter NPC, inside the Jupiter Temple only."),
)


def _no_argument(name: str, summary: str, heading: Optional[str] = None) -> Command:
    return _command(name, name, summary, 0, 0, heading=heading)


DOCUMENTED = (
    _command(
        "walk",
        "walk,<x>,<y>,<z>  |  walk,<region>,<x>,<y>,<z>",
        "Walk to a coordinate. Caves use a different coordinate system and "
        "take a region id as the first argument.",
        3,
        4,
        shape="walk",
    ),
    _command(
        "teleport",
        "teleport,<source>,<destination>",
        "Use an in-game teleporter. Both arguments are an NPC name or a "
        "region name.",
        2,
        2,
        shape="teleport",
    ),
    _command(
        "wait",
        "wait,<milliseconds>",
        "Wait for a number of milliseconds (1000 = one second).",
        1,
        1,
        args=(ArgSpec(INT, "milliseconds", minimum=0),),
        shape="wait",
    ),
    _command(
        "cast",
        "cast,<skill name>",
        "Cast a skill by name.",
        1,
        1,
        args=(ArgSpec(NAME, "skill name"),),
    ),
)
DOCUMENTED += tuple(
    _command(name, name, summary, 0, 0, heading=_DO_NPC_HEADING)
    for name, summary in _DO_NPC
)
DOCUMENTED += (
    _no_argument(
        "DoStorageTake",
        "Take an item from storage.",
        heading="DoStorageTake, DoGuildStorageTake",
    ),
    _no_argument(
        "DoGuildStorageTake",
        "Take an item from guild storage.",
        heading="DoStorageTake, DoGuildStorageTake",
    ),
    _no_argument(
        "DoStorageStore",
        "Store an item in storage.",
        heading="DoStorageStore, DoGuildStorageStore",
    ),
    _no_argument(
        "DoGuildStorageStore",
        "Store an item in guild storage.",
        heading="DoStorageStore, DoGuildStorageStore",
    ),
    _no_argument(
        "DoConsignment",
        "Enter the consignment NPC for items set to sell on the Stall tab.",
    ),
    _no_argument("DoStall", "Create a stall if there are items to stall."),
    _no_argument(
        "DoScript",
        "Run the walk script. The guide says this only works in town scripts.",
    ),
    _command(
        "mount",
        "mount  |  mount,<fellow|transport>",
        "Mount the fellow or the transport. With no argument it mounts the "
        "fellow pet.",
        0,
        1,
        args=(ArgSpec(ENUM, "type", values=("fellow", "transport")),),
    ),
    _no_argument(
        "killhorse",
        "Terminate the transport or horse, dropping trade items if it is a "
        "trade transport.",
    ),
    _command(
        "terminate",
        "terminate  |  terminate,<horse|transport>",
        "Terminate a pet. With no argument it terminates all of them.",
        0,
        1,
        args=(ArgSpec(ENUM, "type", values=("horse", "transport")),),
    ),
    _no_argument(
        "dismount",
        "Get off the fellow or transport instead of killing it.",
    ),
    _command(
        "quest",
        "quest,<npc>,<quest name>  |  quest,<npc>,<quest name>,<safe|danger>",
        "Accept a quest or take its reward. The third argument is only for "
        "job quests.",
        2,
        3,
        shape="quest",
    ),
    _command(
        "use",
        "use,<item name>",
        "Use an item. The guide says return scrolls are the only supported "
        "item.",
        1,
        1,
        shape="use",
    ),
    _no_argument(
        "begintargettrading",
        "Begin target trading with the Hunter or Thief trade NPCs.",
    ),
    _no_argument("settletargettrading", "Settle the target trade."),
    _no_argument(
        "styria",
        "Register for Styria when it is time.",
    ),
    _command(
        "oldtrade",
        "oldtrade,spawn[,<scroll>]  |  oldtrade,buy,<star>[,<item>]  |  "
        "oldtrade,sell",
        "Buy, sell and spawn a transport for the old job trade system on vSRO "
        "locales.",
        1,
        3,
        shape="oldtrade",
    ),
    _no_argument(
        "stop",
        "Stop the bot.",
    ),
    _no_argument(
        "disconnect",
        "Disconnect from the server.",
    ),
    _no_argument("recall", "Recall the pick pet."),
    _command(
        "profile",
        "profile  |  profile,<name>",
        "Load a profile by name. An empty name loads the default profile.",
        0,
        1,
        shape="profile",
    ),
)

DOCUMENTED_BY_NAME: Dict[str, Command] = {command.name: command for command in DOCUMENTED}

DOCUMENTED_NAMES: Tuple[str, ...] = tuple(command.name for command in DOCUMENTED)


def documented(name: str) -> Optional[Command]:
    return DOCUMENTED_BY_NAME.get(name)


def all_usages() -> str:
    return ", ".join(DOCUMENTED_NAMES)
