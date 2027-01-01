"""Die Listen auf der Platte: je Konto eine Datei, je Liga eine Liste (§4.105).

Entferntes bleibt in der Datei und lässt sich zurückholen; endgültig löschen
geht nur von Hand.
"""

from __future__ import annotations

import logging
from typing import NamedTuple

from pvx_bucket_list.goals import Goal, from_json, to_json
from pvx_bucket_list.shared import league_file

log = logging.getLogger(__name__)
FILE = "bucket-list"


class Board(NamedTuple):
    goals: list[Goal]
    removed: list[Goal]         # zuletzt Entferntes hinten

    def to_json(self) -> dict:
        return {"goals": [to_json(g) for g in self.goals],
                "removed": [to_json(g) for g in self.removed]}


def board_from(d: dict) -> Board:
    return Board([from_json(g) for g in d.get("goals", ())],
                 [from_json(g) for g in d.get("removed", ())])


def load(konto: str, liga: str) -> Board | None:
    """``None`` = da ist etwas, aber nicht lesbar: dann nichts anzeigen, als
    wäre es leer, und nichts darüberschreiben."""
    if league_file.leagues(FILE, konto) is None:
        return None
    try:
        return board_from(league_file.load(FILE, konto, liga))
    except (KeyError, TypeError, AttributeError):
        log.exception("Bucket list: Liste für %s nicht gelesen", liga)
        return None


def save(konto: str, liga: str, board: Board) -> bool:
    return league_file.put(FILE, konto, liga, board.to_json())


def leagues(konto: str) -> list[str]:
    """Ligen mit mindestens einem Ziel, die zuletzt angelegte vorn."""
    namen = league_file.leagues(FILE, konto) or []
    return [n for n in reversed(namen) if (b := load(konto, n)) is not None and b.goals]
