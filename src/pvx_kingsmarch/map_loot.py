"""Was die Karten im Map-Device gebracht und an Lohn gekostet haben (§4.101).

Peter, 2026-12-28: "Kartenbeute bitte mitschreiben". Der Vergleich der
Mannschaften (§maps) sagt, was eine Karte kostet; ob sich das lohnt, sagt erst,
was dabei herauskommt.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import NamedTuple

from pvx_kingsmarch import maps
from pvx_kingsmarch.maps import Clock, Try
from pvx_kingsmarch.shared import league_file
from pvx_kingsmarch.shipping import SLACK

OFFER = timedelta(days=3)               # so lange nach dem Ablesen einer Karte wird Beute angeboten
SLOTS = 12


class Loot(NamedTuple):
    left: datetime                      # Kingsmarch verlassen
    tier: int
    wages: tuple[int, ...]
    maps: int                           # 0 = noch mehr von den zuletzt eingetragenen
    gold: float                         # Lohn für alle zusammen
    found: dict[str, dict[str, int]]
    chaos: float | None                 # Untergrenze: nur, was einen Preis hat


class Row(NamedTuple):
    """Eine Mannschaft an einer Stufe: Kosten vom Tooltip, Ertrag aus der Mitschrift."""
    tier: int
    wages: tuple[int, ...]
    quote: Try | None
    maps: int
    gold: float
    chaos: float | None

    @property
    def per_map(self) -> float | None:
        return self.chaos / self.maps if self.chaos is not None and self.maps else None

    @property
    def per_thousand(self) -> float | None:
        return self.chaos / self.gold * 1000 if self.chaos is not None and self.gold else None


def load(konto: str, liga: str) -> tuple[Loot, ...]:
    return maps.stored(konto, liga, "loot", lambda liste: tuple(
        Loot(datetime.fromisoformat(d["left"]), int(d["tier"]), tuple(int(w) for w in d["wages"]),
             int(d["maps"]), float(d["gold"]),
             {str(a): {str(n): int(z) for n, z in namen.items()} for a, namen in d["found"].items()},
             None if d["chaos"] is None else float(d["chaos"])) for d in liste), ())


def add(konto: str, liga: str, neu: Loot) -> bool:
    """Anhängen, ohne das Vorhandene zu deuten: Ein Eintrag, den dieses Programm
    nicht versteht, geht so nicht verloren."""
    alt = league_file.load(maps.FILE, konto, liga).get("loot")
    return league_file.put(maps.FILE, konto, liga, {"loot": [
        *(alt if isinstance(alt, list) else []),
        {**neu._asdict(), "left": neu.left.isoformat(timespec="seconds"), "gold": round(neu.gold, 1)}]})


def fits(versuch: Try, gegangen: datetime) -> bool:
    """Ob eine Karte, die nach dieser Ablesung begann, dann schon fertig war."""
    return (versuch.read + timedelta(seconds=versuch.seconds) <= gegangen + SLACK
            and gegangen - versuch.read < OFFER)


def guess(gegangen: datetime, versuche: tuple[Try, ...], beute: tuple[Loot, ...],
          uhr: Clock | None) -> tuple[Try, int] | None:
    """(Mannschaft und Stufe, wie viele Karten); ``None`` = nicht von Karten."""
    passend = [t for t in versuche if fits(t, gegangen)]
    if not passend:
        return None
    versuch = max(passend, key=lambda t: t.read)
    zuletzt = max((b.left for b in beute), default=datetime.min)
    if uhr is not None and zuletzt < uhr.due <= gegangen + SLACK:
        return versuch, uhr.maps
    # Seitdem kann keine weitere fertig geworden sein: der Rest von eben.
    return versuch, 0 if gegangen < zuletzt + timedelta(seconds=versuch.seconds) - SLACK else 1


def worth(found: dict[str, dict[str, int]], preise: dict[str, float]) -> float | None:
    """In Chaos; ``None``, wenn von nichts ein Preis bekannt ist."""
    bekannt = [preise[n] * z for namen in found.values() for n, z in namen.items() if n in preise]
    return sum(bekannt) if bekannt else None


def rows(versuche: tuple[Try, ...], beute: tuple[Loot, ...]) -> list[Row]:
    quotes = {(t.tier, t.wages): t for t in versuche}
    liste = []
    for stufe, loehne in dict.fromkeys([*quotes, *((b.tier, b.wages) for b in beute)]):
        davon = [b for b in beute if (b.tier, b.wages) == (stufe, loehne)]
        liste.append(Row(stufe, loehne, quotes.get((stufe, loehne)), sum(b.maps for b in davon),
                         sum(b.gold for b in davon), total(davon)))
    return sorted(liste, key=lambda z: (z.tier, z.quote.per_full_map if z.quote else float("inf")))


def total(beute) -> float | None:
    bekannt = [b.chaos for b in beute if b.chaos is not None]
    return sum(bekannt) if bekannt else None


def things(beute: tuple[Loot, ...]) -> list[tuple[str, int]]:
    """Alles zusammen, das Häufigste zuerst."""
    summe: dict[str, int] = {}
    for b in beute:
        for namen in b.found.values():
            for name, zahl in namen.items():
                summe[name] = summe.get(name, 0) + zahl
    return sorted(summe.items(), key=lambda p: (-p[1], p[0]))
