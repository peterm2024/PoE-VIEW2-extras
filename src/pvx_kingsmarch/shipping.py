"""Forschungsfahrten: Was bringt welche Ware in welchem Hafen? (§4.94)

Peter, 2026-12-27: "Ich möchte ungern fertiges Wissen aus dem Wiki hier
einsetzen. ... das Wissen muss der Spieler sich erarbeiten." Deshalb steht in
diesem Modul nirgends, was eine Ware bringt, auch nicht als Kommentar oder im
Test. Namen von Häfen und Waren zeigt das Spiel selbst.

Reine Funktionen ohne Qt: aus den Fahrten (§shipping_log) das Wissen, aus dem
Wissen und dem Lager (§stock) die nächsten Aufträge.
"""

from __future__ import annotations

import random
from collections import Counter
from collections.abc import Iterable
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, NamedTuple

from pvx_kingsmarch.output import ORES

if TYPE_CHECKING:
    from pvx_kingsmarch.ships import Ship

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
SLACK = timedelta(minutes=3)    # so weit dürfen zwei Ablesungen derselben Rückkehr auseinanderliegen
AT_SEA, BACK, LOST, CANCELLED = "at sea", "back", "lost", "cancelled"

_LEAST = 10_000                 # so viel Wert je Ware, sonst sagt die Fahrt über sie nichts


class Row(NamedTuple):
    """Eine Zeile in "Prepare Shipment"."""

    good: str
    form: str                   # "ore", "bars" oder "" bei Früchten
    value: int                  # Shipment Value je Stück, zeigt das Spiel beim Beladen


ROWS = (*(Row(m, "ore", o.ore) for m, o in zip(METALS, ORES)),
        *(Row(m, "bars", o.bar) for m, o in zip(METALS, ORES)),
        *(Row(c, "", wert) for c, wert in zip(CROPS, (12, 15, 18, 21, 24))))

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
    # Von der Karte des Schiffs gelesen (§ships), sonst leer.
    ship: int | None = None
    due: datetime | None = None
    load: tuple[tuple[str, str, int | None], ...] = ()      # Ware, Form, Stück
    told: bool = False                          # Rückkehr schon gemeldet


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


class Stock(NamedTuple):
    read: datetime
    counts: tuple[int | None, ...]              # wie ``ROWS``; ``None`` = nicht lesbar
    dust: int | None = None


class Order(NamedTuple):
    port: str
    cargo: tuple[str, ...]
    reason: str
    load: tuple[tuple[Row, int], ...] = ()      # so viel davon; leer, solange kein Lager bekannt ist
    missing: int = 0                            # so viel Wert fehlt im Lager noch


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


def may_be_from(f: Voyage, gegangen: datetime) -> bool:
    """Ob ein Besuch, der dann endete, schon Beute dieser Fahrt enthalten kann.
    Auch Karten im Map-Device bringen Belohnungen."""
    return gegangen >= (f.sent if f.due is None else f.due - SLACK)


def orders(fahrten: list[Voyage], runde: int = 0, stehen: list[Order] | None = None,
           boni: dict[tuple[str, str], int] | None = None,
           lager: dict[Row, int] | None = None) -> list[Order]:
    """Die nächsten Aufträge, jeder für einen anderen Hafen und, solange es
    geht, für andere Waren. ``lager`` (``available``): Was daraus zu beladen ist,
    geht vor, und jeder Auftrag bekommt seinen Teil. ``None`` = nicht bekannt.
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
    rest = None if lager is None else dict(lager)

    def nehmen(feld: tuple[int, str, str], auftrag: Order) -> None:
        felder.remove(feld)
        gewaehlt.append(auftrag)
        for zeile, stueck in auftrag.load:
            rest[zeile] -= stueck

    for alt in stehen or []:
        feld = next((f for f in felder if f[1:] == (alt.cargo[0], alt.port)), None)
        if feld is None:
            continue
        neu = _auftrag(wissen, unterwegs, *feld)
        if rest is not None:
            neu = _beladen(rest, neu)
            if neu.missing:                     # vielleicht reicht es mit der Beiladung von vorhin
                neu = _beladen(rest, alt)
        if not neu.missing:
            nehmen(feld, neu)
    while felder and len(gewaehlt) < ORDERS:
        haefen, waren = {o.port for o in gewaehlt}, {w for o in gewaehlt for w in o.cargo}
        moeglich = [(f, *(_aus_dem_lager(wissen, unterwegs, rest, *f) if rest is not None
                          else (0, _auftrag(wissen, unterwegs, *f)))) for f in felder]
        feld, _stufe, auftrag = min(moeglich, key=lambda m: (
            m[1], m[0][2] in haefen, m[2].missing, m[0][1] in waren,
            # Frucht und Metall im Wechsel, damit für jeden etwas dabei ist.
            bool(gewaehlt) and (m[0][1] in CROPS) == (gewaehlt[-1].cargo[0] in CROPS), m[0][0],
            -boni.get(m[0][1:], 0)))
        nehmen(feld, auftrag)
    return gewaehlt


def note_ships(fahrten: list[Voyage], liga: str, schiffe: Iterable[Ship], jetzt: datetime) -> list[Voyage]:
    """Was die Karten der Schiffe Neues sagen, zum Eintragen. Eine schon
    bekannte Fahrt bekommt Rückkehr und Mengen, sonst ist es eine neue."""
    offen, neu = at_sea(fahrten, liga), []
    for s in schiffe:
        # Ist die Rückkehr schon vorbei, ist es wieder ausgelaufen. Sonst ist es
        # dieselbe Fahrt, auch wenn die Uhr unterwegs einmal stehen blieb.
        alt = next((f for f in offen if f.port == s.port and set(f.cargo) == set(s.goods)
                    and f.ship in (None, s.slot) and (f.due is None or f.due > jetzt - SLACK)), None)
        if alt is None:
            # Etwas vor jetzt: Ein zugleich gelesenes Lager enthält die Ladung schon nicht mehr.
            alt = Voyage(jetzt.replace(microsecond=0) - timedelta(seconds=9 - s.slot), liga, s.port, s.goods)
        else:
            offen.remove(alt)
        gleich = s.due is None or alt.due is not None and abs(alt.due - s.due) <= SLACK
        genau = not alt.load or None not in [zahl for _g, _f, zahl in s.load]
        fertig = alt._replace(ship=s.slot, due=alt.due if gleich else s.due,
                              load=s.load if genau else alt.load, told=alt.told and gleich)
        if fertig != alt:
            neu.append(fertig)
    return neu


def available(lager: Stock | None, fahrten: list[Voyage], liga: str) -> dict[Row, int] | None:
    """Was noch da ist. Ohne gelesene Mengen zählen die Waren eines Schiffs erst
    wieder, wenn das Lager neu gelesen ist."""
    if lager is None:
        return None
    fort = sent_since(lager, fahrten, liga)
    rest = {zeile: 0 if zeile.good in fort else zahl or 0 for zeile, zahl in zip(ROWS, lager.counts)}
    for f in _seither(lager, fahrten, liga):
        for zeile in rest:
            weg = sum(zahl or 0 for gut, form, zahl in f.load if (gut, form) == (zeile.good, zeile.form))
            rest[zeile] = max(0, rest[zeile] - weg)
    return rest


def _seither(lager: Stock, fahrten: list[Voyage], liga: str) -> list[Voyage]:
    return [f for f in fahrten if f.league == liga and f.state != CANCELLED and f.sent > lager.read]


def sent_since(lager: Stock, fahrten: list[Voyage], liga: str) -> set[str]:
    """Waren, die seit dem Lesen ausgelaufen sind, ohne dass die Menge bekannt ist."""
    return {w for f in _seither(lager, fahrten, liga)
            if not f.load or any(zahl is None for _g, _f, zahl in f.load) for w in f.cargo}


def worth(lager: dict[Row, int], ware: str | None = None) -> int:
    return sum(zahl * zeile.value for zeile, zahl in lager.items() if ware in (None, zeile.good))


def _beladen(rest: dict[Row, int], auftrag: Order) -> Order:
    """Mit Mengen: je Ware gleich viel Wert, und wovon zu wenig da ist, das
    ersetzen die anderen. Barren vor Erz, von denen braucht es weniger."""
    offen, mengen = MIN_VALUE, {}
    waren = sorted(auftrag.cargo, key=lambda w: worth(rest, w))
    for i, ware in enumerate(waren):
        anteil = min(worth(rest, ware), -(-offen // (len(waren) - i)))
        for zeile in sorted((z for z in rest if z.good == ware), key=lambda z: -z.value):
            stueck = min(rest[zeile], -(-max(anteil, 0) // zeile.value))
            if stueck:
                mengen[zeile] = stueck
                anteil -= stueck * zeile.value
                offen -= stueck * zeile.value
    knapp = len(waren) > 1 and worth(rest, waren[0]) < _LEAST
    return auftrag._replace(
        load=tuple((z, mengen[z]) for w in auftrag.cargo for z in reversed(ROWS)
                   if z.good == w and z in mengen),
        missing=max(offen, 0) or (_LEAST - worth(rest, waren[0]) if knapp else 0))


def _aus_dem_lager(wissen: Knowledge, unterwegs: set[tuple[str, str]], rest: dict[Row, int],
                   stand: int, ware: str, hafen: str) -> tuple[int, Order]:
    """(Stufe, Auftrag): 0 = reicht und gibt eine Antwort, 1 = reicht nur mit
    einer zweiten unbekannten Ware, 2 = reicht nicht."""
    auftrag = _beladen(rest, _auftrag(wissen, unterwegs, stand, ware, hafen))
    if not auftrag.missing:
        return 0, auftrag
    allein = _beladen(rest, Order(hafen, (ware,), _frage(wissen, stand, ware, hafen)))
    if not allein.missing:
        return 0, allein
    if worth(rest, ware) < _LEAST:
        return 2, allein
    # Bekannte füllen auf, die wertvollsten zuerst; was sonst kommt, gehört der einen.
    andere = sorted((w for w in GOODS if w != ware and worth(rest, w) >= _LEAST),
                    key=lambda w: -worth(rest, w))
    bekannt = [w for w in andere if wissen.status(w, hafen) and wissen.cells[w, hafen].kinds]
    fremd = [w for w in andere if w not in bekannt]
    for n in range(1, len(bekannt) + 1):
        voll = _beladen(rest, allein._replace(cargo=(ware, *bekannt[:n]), reason=(
            f"{allein.reason} There is not enough {ware} for a whole ship, so "
            f"{' and '.join(bekannt[:n])} fill{'s' if n == 1 else ''} it up.")))
        if not voll.missing:
            return 0, voll
    for zweite in reversed(fremd):              # die kleinste, die reicht
        voll = _beladen(rest, Order(hafen, (ware, zweite), (
            f"There is not enough {ware} for a whole ship, so {zweite} goes along. "
            + ("What is new belongs to it." if stand else
               "Which of the two brought what, a later voyage will tell."))))
        if not voll.missing:
            return (0 if stand else 1), voll
    return 2, allein


def _frage(wissen: Knowledge, stand: int, ware: str, hafen: str) -> str:
    if stand == SUSPECTED:
        arten = " and ".join(sorted(wissen.cells[ware, hafen].kinds))
        return f"One voyage says {ware} brings {arten} from {hafen}. A second one makes it certain."
    return f"You have not sent {ware} to {hafen} yet. What do they give for it?"


def _auftrag(wissen: Knowledge, unterwegs: set[tuple[str, str]], stand: int, ware: str,
             hafen: str) -> Order:
    if stand == SUSPECTED:
        return Order(hafen, (ware,), _frage(wissen, stand, ware, hafen))
    # Eine zweite Ware kostet keine eigene Fahrt, wenn von ihr schon etwas
    # bekannt ist: Was übrig bleibt, gehört der neuen.
    for andere in (METALS if ware in CROPS else CROPS):
        if wissen.status(andere, hafen) == SUSPECTED and (andere, hafen) not in unterwegs:
            return Order(hafen, (ware, andere),
                         f"Two questions, one voyage: what does {ware} bring from {hafen}, "
                         f"and does {andere} bring the same as last time?")
    return Order(hafen, (ware,), _frage(wissen, stand, ware, hafen))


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
