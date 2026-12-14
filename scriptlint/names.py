"""Names the phBot guide itself uses, for the argument name checks.

The guide documents examples, not a complete list of towns, NPCs, skills or
items, so a name that is not in this table is not wrong. Only a name that is
very close to one of these is reported, as a probable misspelling, which is
what the guide's own examples let a linter judge.
"""

from __future__ import annotations

import difflib
from dataclasses import dataclass
from typing import Iterable, Optional, Tuple

SCRIPT_COMMANDS = "https://guide.phbot.org/phbot/script-commands"
TRADE = "https://guide.phbot.org/phbot/trade"
TRAINING_AREA = "https://guide.phbot.org/phbot/training-area"
MAP = "https://guide.phbot.org/phbot/map"

TOWN = "town"
NPC = "npc"
SKILL = "skill"
ITEM = "item"


@dataclass(frozen=True)
class NameEntry:
    name: str
    kind: str
    source: str


DOCUMENTED_NAMES = (
    NameEntry("Jangan", TOWN, SCRIPT_COMMANDS),
    NameEntry("Donwhang", TOWN, SCRIPT_COMMANDS),
    NameEntry("Hotan", TOWN, TRADE),
    NameEntry("Samarkand", TOWN, TRAINING_AREA),
    NameEntry("Alexandria", TOWN, TRAINING_AREA),
    NameEntry("Ferry Ticket Seller Doji", NPC, SCRIPT_COMMANDS),
    NameEntry("Ferry Ticket Seller Tayun", NPC, SCRIPT_COMMANDS),
    NameEntry("Lost Soldier Chrom", NPC, SCRIPT_COMMANDS),
    NameEntry("Smuggler Chao", NPC, SCRIPT_COMMANDS),
    NameEntry("Specialty Trader", NPC, SCRIPT_COMMANDS),
    NameEntry("So-Ok", NPC, MAP),
    NameEntry("Invisible", SKILL, SCRIPT_COMMANDS),
    NameEntry("returnscroll", ITEM, SCRIPT_COMMANDS),
)

NEAR_MISS_RATIO = 0.85


def _normalise(value: str) -> str:
    return " ".join(value.split()).casefold()


def names_of(kind: str) -> Tuple[NameEntry, ...]:
    return tuple(entry for entry in DOCUMENTED_NAMES if entry.kind == kind)


def is_documented(value: str, kind: Optional[str] = None) -> bool:
    wanted = _normalise(value)
    for entry in DOCUMENTED_NAMES:
        if kind is not None and entry.kind != kind:
            continue
        if _normalise(entry.name) == wanted:
            return True
    return False


def nearest_documented_name(value: str, kinds: Iterable[str]) -> Optional[Tuple[NameEntry, float]]:
    """Return the documented name this value probably misspells, if any.

    An exact match (ignoring case and repeated spaces) is not a misspelling
    and returns None. A name far from every documented name also returns None:
    the guide does not list every town or NPC, so the linter has nothing to
    judge it against.
    """
    wanted = _normalise(value)
    if not wanted:
        return None
    allowed = set(kinds)
    best: Optional[Tuple[NameEntry, float]] = None
    for entry in DOCUMENTED_NAMES:
        if entry.kind not in allowed:
            continue
        candidate = _normalise(entry.name)
        if candidate == wanted:
            return None
        ratio = difflib.SequenceMatcher(None, wanted, candidate).ratio()
        if ratio >= NEAR_MISS_RATIO and (best is None or ratio > best[1]):
            best = (entry, ratio)
    return best
