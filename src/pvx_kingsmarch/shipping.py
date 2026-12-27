"""Forschungsfahrten: Was bringt welche Ware in welchem Hafen? (§4.94)

Peter, 2026-12-27: "Ich möchte ungern fertiges Wissen aus dem Wiki hier
einsetzen. ... das Wissen muss der Spieler sich erarbeiten." Deshalb steht in
diesem Modul nirgends, was eine Ware bringt, auch nicht als Kommentar oder im
Test. Namen von Häfen und Waren zeigt das Spiel selbst.

Reine Funktionen ohne Qt: aus den Fahrten (§shipping_log) das Wissen, aus dem
Wissen die nächsten Aufträge.
"""

from __future__ import annotations

import random
from collections import Counter
from datetime import datetime
from typing import NamedTuple

PORTS = ("Riben Fell", "Ngakanu", "Pondium", "Te Onui", "Kalguur", "Moti Aro")
# Erz und Barren sind für einen Hafen dieselbe Ware: Unter "Favoured
# Resources" zeigt das Spiel beide Bilder vor einem Namen.
METALS = ("Crimson Iron", "Orichalcum", "Petrified Amber", "Bismuth", "Verisium")
CROPS = ("Wheat", "Corn", "Pumpkin", "Orgourd", "Blue Zanthimum")
GOODS = CROPS + METALS
MIN_VALUE = 50_000              # weniger nimmt der Hafen nicht an
UNIQUES, OTHER = "Uniques", "Other"
# Uniques gibt es für erfüllte Wünsche des Hafens, "Other" ist nicht erkannt:
# Beides sagt nichts über die Ware.
_NO_CLUE = (UNIQUES, OTHER)
UNKNOWN, SUSPECTED, CONFIRMED = 0, 1, 2
ORDERS = 3                      # so viele stehen zur Wahl, wie es Schiffe gibt
AT_SEA, BACK, LOST, CANCELLED = "at sea", "back", "lost", "cancelled"

RANKS = ((0, "Landlubber"), (1, "Deckhand"), (6, "Sailor"), (15, "Navigator"),
         (30, "Cartographer"), (45, "Harbour Master"), (60, "Legend of the Seas"))


class Voyage(NamedTuple):
    sent: datetime
    league: str
    port: str
    cargo: tuple[str, ...]
    state: str = AT_SEA
    back: datetime | None = None
    found: dict[str, dict[str, int]] = {}       # Art → Name → Stück


class Cell(NamedTuple):
    """Was eine Ware in einem Hafen bringt: Art → so viele Fahrten sagen es."""

    kinds: dict[str, int]
    changed: bool = False       # die letzten beiden Fahrten widersprechen

    @property
    def status(self) -> int:
        return min(CONFIRMED, max(self.kinds.values(), default=UNKNOWN))


class Knowledge(NamedTuple):
    cells: dict[tuple[str, str], Cell]          # (Ware, Hafen)
    extras: dict[str, dict[str, int]]           # Hafen → Art: kommt mit jeder Ware
    open: dict[str, dict[str, set[str]]]        # Hafen → Art → Waren, die es sein können

    def status(self, ware: str, hafen: str) -> int:
        return self.cells[ware, hafen].status

    def count(self, ab: int) -> int:
        return sum(c.status >= ab for c in self.cells.values())

    def kinds(self) -> list[str]:
        """Alles, wofür schon ein Weg bekannt ist."""
        return sorted({a for c in self.cells.values() for a in c.kinds}
                      | {a for e in self.extras.values() for a in e})

    def ways(self, art: str) -> list[tuple[int, str, str]]:
        """(Fahrten, Ware, Hafen), die sichersten zuerst; Ware "" = jede."""
        wege = [(c.kinds[art], w, h) for (w, h), c in self.cells.items() if art in c.kinds]
        wege += [(e[art], "", h) for h, e in self.extras.items() if art in e]
        return sorted(wege, key=lambda w: (-w[0], PORTS.index(w[2])))


class Order(NamedTuple):
    port: str
    cargo: tuple[str, ...]
    reason: str


def _arten(fahrt: Voyage) -> set[str]:
    return {a for a in fahrt.found if a not in _NO_CLUE}


def knowledge(fahrten: list[Voyage]) -> Knowledge:
    """Eine Ware allein an Bord ist ein Beweis. Bei gemischter Ladung zählt nur,
    was sich zuordnen lässt; der Rest bleibt als offene Frage stehen.

    Nichts bekommen heißt nie "gibt es hier nicht": Bei kleinen Ladungen ist
    vieles Zufall."""
    zellen: dict[tuple[str, str], Counter[str]] = {(w, h): Counter() for w in GOODS for h in PORTS}
    zusatz, offen = {}, {}
    for hafen in PORTS:
        hier = [f for f in fahrten if f.port == hafen and f.state == BACK and _arten(f)]
        allein = [f for f in hier if len(f.cargo) == 1]
        # Kommt etwas mit einer Frucht und mit einem Metall, liegt es am Hafen.
        je_art: dict[str, set[bool]] = {}
        for f in allein:
            for art in _arten(f):
                je_art.setdefault(art, set()).add(f.cargo[0] in CROPS)
        immer = {a for a, sorten in je_art.items() if len(sorten) == 2}
        zusatz[hafen] = dict(Counter(a for f in hier for a in _arten(f) & immer))
        for f in allein:
            zellen[f.cargo[0], hafen].update(_arten(f) - immer)
        offen[hafen] = {}
        rest = [f for f in hier if len(f.cargo) > 1]
        weiter = True
        while weiter:                           # jede Zuordnung kann die nächste klären
            weiter = False
            for f in list(rest):
                neu = {a for a in _arten(f) - immer
                       if not any(zellen[w, hafen][a] for w in f.cargo)}
                fremd = [w for w in f.cargo if not zellen[w, hafen]]
                if neu and len(fremd) != 1:
                    continue
                for art in _arten(f) - immer - neu:
                    kennen = [w for w in f.cargo if zellen[w, hafen][art]]
                    if len(kennen) == 1:        # mehrere können es: keine Neuigkeit
                        zellen[kennen[0], hafen][art] += 1
                # Was sonst keine kennt, gehört der einen, von der noch nichts bekannt war.
                for art in neu:
                    zellen[fremd[0], hafen][art] += 1
                rest.remove(f)
                weiter = True
        for f in rest:
            for art in _arten(f) - immer:
                if not any(zellen[w, hafen][art] for w in f.cargo):
                    offen[hafen].setdefault(art, set()).update(f.cargo)
    return Knowledge({ort: Cell(dict(z), _widerspruch(fahrten, *ort, z)) for ort, z in zellen.items()},
                     zusatz, offen)


def _widerspruch(fahrten: list[Voyage], ware: str, hafen: str, arten: Counter[str]) -> bool:
    """Brachten die letzten beiden Fahrten nur mit dieser Ware etwas ganz
    anderes als die davor? Dann hat sich im Spiel wohl etwas geändert."""
    allein = sorted((f for f in fahrten if f.port == hafen and f.cargo == (ware,)
                     and f.state == BACK and _arten(f)), key=lambda f: f.sent)
    alt = {a for f in allein[:-2] for a in _arten(f)} & set(arten)
    neu = [_arten(f) & set(arten) for f in allein[-2:]]
    return bool(alt) and len(neu) == 2 and all(n and not n & alt for n in neu)


def at_sea(fahrten: list[Voyage], liga: str | None = None) -> list[Voyage]:
    return [f for f in fahrten if f.state == AT_SEA and liga in (None, f.league)]


def orders(fahrten: list[Voyage], runde: int = 0, stehen: list[Order] | None = None,
           boni: dict[tuple[str, str], int] | None = None) -> list[Order]:
    """Die nächsten Aufträge, jeder für einen anderen Hafen und, solange es
    geht, für andere Waren: Was im Lager liegt, weiß das Programm nicht.
    ``runde`` zählt "andere Aufträge" hoch. ``stehen`` sind die gezeigten: Wer
    einen annimmt, behält die beiden übrigen. ``boni``: (Ware, Hafen) → Prozent;
    unter gleich guten Fragen gewinnt die, die mehr einbringt."""
    boni = boni or {}
    wissen = knowledge(fahrten)
    unterwegs = {(w, f.port) for f in at_sea(fahrten) for w in f.cargo}
    felder = [(wissen.status(w, h), w, h) for w in GOODS for h in PORTS
              if wissen.status(w, h) < CONFIRMED and (w, h) not in unterwegs]
    random.Random(f"{len(fahrten)}/{runde}").shuffle(felder)
    gewaehlt: list[Order] = []
    for alt in stehen or []:
        feld = next((f for f in felder if f[1:] == (alt.cargo[0], alt.port)), None)
        if feld is not None:
            felder.remove(feld)
            gewaehlt.append(_auftrag(wissen, unterwegs, *feld))
    haefen, waren = {o.port for o in gewaehlt}, {o.cargo[0] for o in gewaehlt}
    while felder and len(gewaehlt) < ORDERS:
        stand, ware, hafen = min(felder, key=lambda f: (
            f[2] in haefen, f[1] in waren,
            # Frucht und Metall im Wechsel, damit für jeden etwas dabei ist.
            bool(gewaehlt) and (f[1] in CROPS) == (gewaehlt[-1].cargo[0] in CROPS), f[0],
            -boni.get(f[1:], 0)))
        felder.remove((stand, ware, hafen))
        haefen.add(hafen)
        waren.add(ware)
        gewaehlt.append(_auftrag(wissen, unterwegs, stand, ware, hafen))
    return gewaehlt


def _auftrag(wissen: Knowledge, unterwegs: set[tuple[str, str]], stand: int, ware: str,
             hafen: str) -> Order:
    if stand == SUSPECTED:
        arten = " and ".join(sorted(wissen.cells[ware, hafen].kinds))
        return Order(hafen, (ware,), f"One voyage says {ware} brings {arten} from {hafen}. "
                                     "A second one makes it certain.")
    # Eine zweite Ware kostet keine eigene Fahrt, wenn von ihr schon etwas
    # bekannt ist: Was übrig bleibt, gehört der neuen.
    for andere in (METALS if ware in CROPS else CROPS):
        if wissen.status(andere, hafen) == SUSPECTED and (andere, hafen) not in unterwegs:
            return Order(hafen, (ware, andere),
                         f"Two questions, one voyage: what does {ware} bring from {hafen}, "
                         f"and does {andere} bring the same as last time?")
    return Order(hafen, (ware,), f"You have not sent {ware} to {hafen} yet. "
                                 "What do they give for it?")


def names(fahrten: list[Voyage], hafen: str, art: str, ware: str = "") -> dict[str, int]:
    """Was genau kam: Name → Stück, die häufigsten zuerst."""
    summe: Counter[str] = Counter()
    for f in fahrten:
        if f.port == hafen and f.state == BACK and (not ware or ware in f.cargo):
            summe.update(f.found.get(art, {}))
    return dict(summe.most_common())


def shared(namen: dict[str, int]) -> str:
    """Was allen gemeinsam ist und in Klammern steht: "Str" bei "(Str)" und
    "(Str/Dex)". Leer, solange nur ein Teil gesehen wurde: Eines sagt nichts."""
    if sum(namen.values()) < 2:
        return ""
    mengen = [set(n[n.rindex("(") + 1:-1].split("/")) if n.endswith(")") else set() for n in namen]
    return "/".join(sorted(set.intersection(*mengen)))


def rank(wissen: Knowledge) -> tuple[str, int | None]:
    """Der Titel und wie viele Felder zum nächsten fehlen."""
    felder = wissen.count(SUSPECTED)
    titel = [name for ab, name in RANKS if felder >= ab][-1]
    return titel, next((ab - felder for ab, _n in RANKS if ab > felder), None)
