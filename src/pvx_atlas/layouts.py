"""Die Atlanten aller Seasons, für die es eine Lage gibt (§4.80).

Eine Season kommt dazu, eine alte bleibt stehen: Frühere Ligen behalten so
ihren eigenen Atlas (Peter, 2026-12-25: "Ja, Seasons aufheben"). Jede Lage
erzeugt ``tools/make_atlas_layout.py`` aus der Atlas-Grafik von poedb.tw.
Was in den Karten zu finden ist, steht je Season daneben in ``content_*.py``.
"""

from __future__ import annotations

from collections.abc import Mapping
from types import MappingProxyType
from typing import NamedTuple

from pvx_atlas import content_coven, layout_coven

MAP, UNIQUE, SPECIAL, ENCOUNTER, LEAGUE, SLOT = (
    "map", "unique", "special", "encounter", "league", "slot")

KIND_LABELS = {
    MAP: "Map", UNIQUE: "Unique map", SPECIAL: "Special map",
    ENCOUNTER: "Boss or encounter", LEAGUE: "League area", SLOT: "Watchstone slot",
}


SULPHITE, CACHE, TOME, PANTHEON = "sulphite", "cache", "tome", "pantheon"

# Art → (Text im Tooltip, womit die Suche es findet).
_INHALT = {
    SULPHITE: ("Contains Sulphite veins", "sulphite veins, delve, niko"),
    CACHE: ("Contains a Smuggler's Cache", "smuggler's cache, smugglers caches, heist"),
    TOME: ("May contain a Forbidden Tome", "forbidden tome, sanctum"),
    PANTHEON: ("Boss can be captured with a Divine Vessel for Soul of {}",
               "pantheon, divine vessel, soul of {}"),
}


class Content(NamedTuple):
    """Was in einer Karte immer zu finden ist."""
    kind: str
    soul: str = ""          # nur beim Pantheon

    @property
    def text(self) -> str:
        return _INHALT[self.kind][0].format(self.soul)

    @property
    def words(self) -> str:
        return _INHALT[self.kind][1].format(self.soul)


class Node(NamedTuple):
    name: str
    x: int
    y: int
    kind: str


class Layout(NamedTuple):
    season: str             # wie in season_log ("Coven")
    version: str            # Spielstand ("3.30")
    nodes: tuple[Node, ...]
    edges: tuple[tuple[str, str], ...]
    contents: Mapping[str, Content] = MappingProxyType({})     # Karte → Inhalt


def _inhalte(modul) -> dict[str, Content]:
    fest = {SULPHITE: modul.SULPHITE, CACHE: modul.CACHES, TOME: modul.TOMES}
    return ({name: Content(art) for art, namen in fest.items() for name in namen}
            | {name: Content(PANTHEON, gott) for name, gott in modul.SOULS.items()})


def _aus(modul, inhalt) -> Layout:
    return Layout(modul.SEASON, modul.VERSION, tuple(Node(*n) for n in modul.NODES),
                  tuple(modul.EDGES), _inhalte(inhalt))


LAYOUTS: dict[str, Layout] = {lage.season: lage for lage in (_aus(layout_coven, content_coven),)}
