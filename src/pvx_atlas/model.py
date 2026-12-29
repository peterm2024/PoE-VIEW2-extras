"""Was das Atlas-Bild zeigt: je Knoten sein Stand in einer Liga (§4.80).

Ohne Qt, damit es sich ohne Fenster prüfen lässt.

- **Karten** (die 100, die der Atlas im Spiel zählt): ``done`` mit
  Atlas-Punkt, ``entered`` betreten ohne Punkt, sonst ``open``.
- **Sonderknoten** (Unique-Karten, Guardians, Begegnungen, Liga-Gebiete;
  Peter, 2026-12-25: "auch mitnehmen"): ``entered`` oder ``open``. Einen
  Atlas-Punkt geben sie nicht. Erkannt wird der Besuch am Namen der Zone —
  an Peters Log am 2026-12-25 nicht nachprüfbar, er hatte noch keinen
  betreten.
- **Watchstone-Plätze**: kein Stand, nur Wegpunkte der Linien.

"Betreten" heißt: in DIESER Season. Die permanenten Ligen laufen über
Seasons hinweg, und eine Zone der Vorsaison ist im neuen Atlas eine andere.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from datetime import datetime
from types import MappingProxyType
from typing import NamedTuple

from pvx_atlas.layouts import LAYOUTS, MAP, SLOT, Content, Layout, Node
from poe_view.extras.api import (MAP_CATEGORY, UNKNOWN_LEAGUE, AtlasPoint, LeagueStats, Season,
                                 ZoneRecord, atlas_tier, season_at)

DONE, ENTERED, OPEN, NONE = "done", "entered", "open", ""


class NodeState(NamedTuple):
    node: Node
    status: str
    tier: int | None
    stats: LeagueStats | None       # die Zahlen der Liga, ``None`` = nie betreten
    point_at: datetime | None       # wann der Atlas-Punkt kam
    content: Content | None = None  # was dort immer zu finden ist


class Choice(NamedTuple):
    season: str
    league: str
    label: str


def choices(points: list[AtlasPoint], seasons: list[Season],
            current_league: str, now: datetime | None = None) -> list[Choice]:
    """Was die Liga-Auswahl anbietet: oben die laufende Liga, dann jede
    andere mit Atlas-Punkten, jüngste zuerst — nur Seasons, für die es eine
    Lage gibt."""
    jetzt = season_at(now or datetime.now(), seasons)
    gesehen: dict[tuple[str, str], datetime] = {}
    for p in points:
        if p.league == UNKNOWN_LEAGUE:
            continue
        schluessel = (season_at(p.at, seasons), p.league)
        gesehen[schluessel] = max(gesehen.get(schluessel, p.at), p.at)
    paare = sorted(gesehen, key=gesehen.get, reverse=True)
    if current_league and jetzt in LAYOUTS:
        paare = [(jetzt, current_league)] + [p for p in paare if p != (jetzt, current_league)]
    return [Choice(s, liga, f"{liga} — {LAYOUTS[s].version}") for s, liga in paare
            if s in LAYOUTS]


def _grenzen(season: str, seasons: list[Season]) -> tuple[str, str]:
    """Beginn der Season und der nächsten, als ISO-Text wie ``last_seen``."""
    starts = sorted(s.start for s in seasons)
    beginn = next((s.start for s in seasons if s.id == season), None)
    if beginn is None:
        return "", "9999"
    danach = next((s for s in starts if s > beginn), None)
    return beginn.isoformat(), danach.isoformat() if danach else "9999"


def states(layout: Layout, league: str, points: list[AtlasPoint],
           records: list[ZoneRecord] | None, seasons: list[Season]) -> list[NodeState]:
    von, bis = _grenzen(layout.season, seasons)
    punkte: dict[str, datetime] = {}
    for p in points:
        if p.league == league and season_at(p.at, seasons) == layout.season:
            punkte.setdefault(p.zone, p.at)
    # Je Name die Zahlen dieser Liga; für Karten die Karten-Zeile (ein
    # Name kann auch eine Akt-Zone sein).
    zahlen: dict[str, LeagueStats] = {}
    for record in records or []:
        if record.placeholder or league not in record.leagues:
            continue
        if record.name in zahlen and record.category != MAP_CATEGORY:
            continue
        zahlen[record.name] = record.leagues[league]
    ergebnis = []
    for node in layout.nodes:
        werte = zahlen.get(node.name)
        betreten = werte is not None and werte.visits > 0 and von <= werte.last_seen < bis
        if node.kind == SLOT:
            stand = NONE
        elif node.kind == MAP:
            stand = DONE if node.name in punkte else ENTERED if betreten else OPEN
        else:
            stand = ENTERED if betreten else OPEN
        ergebnis.append(NodeState(node, stand,
                                  atlas_tier(node.name, league) if node.kind == MAP else None,
                                  werte if betreten else None, punkte.get(node.name),
                                  layout.contents.get(node.name)))
    return ergebnis


_STUFE = re.compile(r"(?:t|tier)?\s*(\d+)")


def find(text: str, tiers: Mapping[str, int | None],
         contents: Mapping[str, Content] = MappingProxyType({})) -> set[str] | None:
    """Die Namen aus ``tiers`` (Name → Stufe), in denen einer der gesuchten
    Teile vorkommt; mehrere trennt man mit Komma oder |. Eine Zahl, auch "T12",
    meint die Stufe, und zwar genau: "1" nicht auch 10 bis 16. Auch was in der
    Karte ist, zählt: "sulphite" (Peter, 2026-12-29: "analog zum Ingame Atlas").
    ``None``: Es wird nichts gesucht."""
    teile = [t.strip().casefold() for t in text.replace("|", ",").split(",") if t.strip()]
    if not teile:
        return None
    stufen = {int(m[1]) for t in teile if (m := _STUFE.fullmatch(t))}
    def text_zu(name: str) -> str:
        inhalt = contents.get(name)
        return name.casefold() + (f"\n{inhalt.words.casefold()}" if inhalt else "")
    return {n for n, stufe in tiers.items()
            if stufe in stufen or any(t in text_zu(n) for t in teile)}


_KNOTEN = frozenset(n.name for lage in LAYOUTS.values() for n in lage.nodes if n.kind != SLOT)


class CurrentMap:
    """Die Karte, die man gerade läuft (Peter, 2026-12-29: "einen roten Ring um
    die Map, die wir gerade laufen"). Hideout, Städte und Nebengebiete einer
    Karte gehören dazu, von dort geht es durchs Portal zurück; jedes andere
    Gebiet beendet sie."""

    def __init__(self) -> None:
        self.name = ""

    def entered(self, name: str, area_id: str, rest: bool) -> bool:
        """``True``, wenn sich etwas geändert hat."""
        vorher = self.name
        if name in _KNOTEN and not rest:
            self.name = name
        elif not rest and not area_id.lower().startswith("map"):
            self.name = ""
        return self.name != vorher


def progress(staende: list[NodeState]) -> tuple[int, int, int]:
    """(fertig, betreten ohne Punkt, alle) der Karten."""
    karten = [s for s in staende if s.node.kind == MAP]
    return (sum(1 for s in karten if s.status == DONE),
            sum(1 for s in karten if s.status == ENTERED), len(karten))
