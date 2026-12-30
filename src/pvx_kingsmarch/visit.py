"""Was ein Besuch in Kingsmarch ins Inventar gebracht hat (§4.94).

Der Spieler soll nichts eintippen (Peter, 2026-12-27: "Von Hand würde ich
ungern was eingeben"). GGG veröffentlicht das Inventar beim Zonenwechsel: Der
Stand nach der Ankunft und der nach dem Verlassen werden verglichen.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Callable, Iterable
from datetime import datetime
from typing import NamedTuple

from poe_view.extras.api import Item, get_property_value, item_category, req_attribute
from pvx_kingsmarch.shipping import OTHER, UNIQUES

AREA = "KalguuranSettlersLeague"
INVENTORY = "MainInventory"
CURRENCY, TATTOOS, RUNEGRAFTS = "Currency", "Tattoos", "Runegrafts"
_ATTRIBUTE = re.compile(r"Strength|Dexterity|Intelligence")
_MEHRZAHL = {"Staff": "Staves", "Gloves": "Gloves", "Boots": "Boots"}
# Für die Karte dasselbe wie die größere Klasse; der Name sagt es genauer.
_GEHOERT_ZU = {"Rune Dagger": "Dagger", "Thrusting One Handed Sword": "One Handed Sword",
               "Warstaff": "Staff"}
# Kurz nach der Ankunft zeigt GGG manchmal noch den Stand von davor.
ARRIVAL_S = 60.0
# Zum Nachtragen von Hand, falls das Vergleichen einmal nichts findet.
KINDS = (CURRENCY, TATTOOS, RUNEGRAFTS, "Amulets", "Belts", "Rings", "Quivers", "Body Armours",
         "Boots", "Gloves", "Helmets", "Shields", "Bows", "Claws", "Daggers", "One Handed Axes",
         "One Handed Maces", "One Handed Swords", "Sceptres", "Staves", "Two Handed Axes",
         "Two Handed Maces", "Two Handed Swords", "Wands", "Flasks", "Jewels")


def classify(item: Item) -> tuple[str, str]:
    """(Art, Name) — der Name mit dem, was die Art noch genauer sagt."""
    name = item.baseType or item.typeLine
    if item.frameType == 3:
        return UNIQUES, item.name or name
    if "Tattoo" in name:
        treffer = next((m for p in item.properties if p.name.startswith("Replaces")
                        and (m := _ATTRIBUTE.search(p.display_value or ""))), None)
        return TATTOOS, f"{name} ({treffer.group()})" if treffer else name
    if name.startswith("Runegraft"):
        return RUNEGRAFTS, name
    if item.frameType == 5:
        return CURRENCY, name
    art = item_category(item)
    if art is None:
        return OTHER, name
    art = _GEHOERT_ZU.get(art, art)
    attribute = "/".join(a for a in ("Str", "Dex", "Int") if req_attribute(item, a))
    if art in ("Body Armour", "Boots", "Gloves", "Helmet", "Shield"):
        zusatz = "Ward" if get_property_value(item, "Ward") else attribute
        name = f"{name} ({zusatz})" if zusatz else name
    return _MEHRZAHL.get(art, art + "s"), name


def _stueck(item: Item) -> int:
    return int(getattr(item, "stackSize", None) or 1)


def arrived(vorher: Iterable[Item], nachher: Iterable[Item],
            truhe: Iterable[str] = ()) -> dict[str, dict[str, int]]:
    """Was im Inventar dazugekommen ist: Art → Name → Stück. Stapel zählen
    nach Menge, denn ein angefangener behält seine Kennung. Ist sie weg, liegt
    er in der Truhe und zählt nicht gegen den neuen. ``truhe`` sind Kennungen
    von Items, die vorher in einem Fach lagen."""
    vorher, nachher = list(vorher), list(nachher)
    kannte = {i.id for i in vorher if i.id} | set(truhe)
    noch_da = {i.id for i in nachher if i.inventoryId == INVENTORY}
    gestapelt: Counter[str] = Counter()
    fund: dict[str, Counter[str]] = {}
    for item in vorher:
        if item.inventoryId == INVENTORY and item.id in noch_da and getattr(item, "stackSize", None):
            gestapelt[item.typeLine] += _stueck(item)
    mengen: Counter[str] = Counter()
    muster: dict[str, Item] = {}
    for item in nachher:
        if item.inventoryId != INVENTORY:
            continue
        if getattr(item, "stackSize", None):
            mengen[item.typeLine] += _stueck(item)
            muster[item.typeLine] = item
        elif item.id not in kannte:
            art, name = classify(item)
            fund.setdefault(art, Counter())[name] += 1
    for zeile, menge in mengen.items():
        if menge > gestapelt[zeile]:
            art, name = classify(muster[zeile])
            fund.setdefault(art, Counter())[name] += menge - gestapelt[zeile]
    return {art: dict(n) for art, n in fund.items()}


def prices(fund: dict[str, dict[str, int]], nachher: Iterable[Item],
           preis: Callable[[Item], float | None]) -> dict[str, float]:
    """Was das Angekommene je Stück wert ist; ohne Preis fehlt es (nie 0)."""
    gefunden = {}
    for item in nachher:
        art, name = classify(item)
        if name in fund.get(art, {}) and (wert := preis(item)):
            gefunden[name] = wert
    return gefunden


class Trip(NamedTuple):
    league: str
    found: dict[str, dict[str, int]]
    left: datetime                      # Kingsmarch verlassen: Später geholt ist nichts davon
    prices: dict[str, float] = {}       # Name → Chaos je Stück, soweit bekannt
    ship: bool = True                   # ``False``: nicht vom Schiff, sagt der Spieler
    maps: bool = True                   # ``False``: nicht aus dem Map-Device


class Visit:
    """Vergleicht je Besuch den Stand nach der Ankunft mit dem ersten neuen
    nach dem Verlassen.

    Peter, 2026-12-27: "es gibt ja auch die direkten Befehle /hideout und
    /kingsmarch". So liegen zwischen zwei Besuchen nur Sekunden: Der neue Stand
    kommt womöglich erst, wenn man schon zurück ist, und jeder Ausflug kann ein
    anderes Schiff sein. Deshalb eine Liste, ein Eintrag je Besuch."""

    def __init__(self) -> None:
        self.here = False
        self.results: list[Trip] = []
        self.waiting = False                # verlassen, der neue Stand steht noch aus
        self._vorher: list[Item] | None = None
        self._letzter: list[Item] | None = None
        self._seit: list[Item] = []         # in der Stadt zwischendurch gesehen
        self._character = ""
        self._seit_wann = 0.0
        self._gegangen = datetime.min
        self._vorlaeufig = False            # ``_vorher`` ist von vor dem Einlagern
        self._ruhig = False                 # seit dem Verlassen nur, wo keine Beute liegt

    @property
    def needs_start(self) -> bool:
        """In Kingsmarch, aber ohne den Stand von der Ankunft."""
        return self.here and (self._vorher is None or self._vorlaeufig)

    def zone(self, area_id: str, ruhe: bool, jetzt: float) -> None:
        """``ruhe``: Stadt oder Hideout, dort kommt keine Beute dazu."""
        if self.here:
            if area_id != AREA:
                self.here, self.waiting, self._ruhig = False, self._vorher is not None, ruhe
                self._gegangen = datetime.now()
            return
        # Aus einer Zone mit Beute heraus läge die schon mit im Inventar.
        self.waiting = self.waiting and self._ruhig
        if area_id != AREA:
            self._ruhig = self._ruhig and ruhe
            return
        if not self.waiting:
            self._vorher, self._seit = self._letzter if self._ruhig else None, []
            self._vorlaeufig = True
        self.here, self._seit_wann = True, jetzt

    def items(self, character: str, league: str, items: list[Item],
              truhe: Iterable[str] = (), jetzt: float = 0.0,
              preis: Callable[[Item], float | None] = lambda item: None) -> bool:
        """Ein frischer Stand. ``True``, wenn ein Besuch damit ausgewertet ist."""
        if self.waiting:
            if character != self._character:
                return False
            nachher = {i.id or id(i): i for i in (*self._seit, *items)}
            fund = arrived(self._vorher or [], nachher.values(), truhe)
            if not fund:
                return False                # GGG war noch nicht so weit
            self.results.append(Trip(league, fund, self._gegangen,
                                     prices(fund, nachher.values(), preis)))
            self.waiting = False
            self._vorher, self._letzter, self._seit = items, items, []
            self._vorlaeufig = False
            return True
        if self.here:
            # Der letzte Stand aus dem Hideout kennt das Eingelagerte noch: Zehn
            # Chaos dort und acht neue hier sähen aus wie keine neuen.
            if self.needs_start or character != self._character \
                    or jetzt - self._seit_wann < ARRIVAL_S:
                self._vorher, self._character, self._vorlaeufig = items, character, False
            else:
                self._seit += items         # vor dem Verlassen schon eingelagert
            self._letzter = items
        return False

    def next(self, league: str, passt: Callable[[Trip], bool]) -> Trip | None:
        """Der älteste noch nicht vergebene Besuch dieser Liga, der passt."""
        return next((t for t in self.results if t.league == league and passt(t)), None)

    def take(self, league: str, passt: Callable[[Trip], bool]) -> Trip | None:
        gang = self.next(league, passt)
        if gang is not None:
            self.results.remove(gang)
        return gang
