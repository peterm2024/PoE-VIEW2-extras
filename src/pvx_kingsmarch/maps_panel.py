"""Reiter "Maps" des Kingsmarch-Fensters: was die Karten im Map-Device kosten
und was sie bringen (§4.101).

Eingetippt wird nichts: Neue Beute schlägt der Reiter selbst vor, Mannschaft und
Zahl der Karten sind vorausgefüllt, ein Klick trägt sie ein.
"""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QHBoxLayout, QLabel, QSpinBox,
                               QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from poe_view.extras.api import Tile, TileRow
from pvx_kingsmarch import look, map_loot, maps
from pvx_kingsmarch.map_loot import Loot, Row
from pvx_kingsmarch.maps import Try
from pvx_kingsmarch.visit import Trip, Visit
from pvx_kingsmarch.widgets import button, card, chip, clear

COLUMNS = ("Tier", "Workers", "Wage/h", "Completion", "Time", "Risk", "Gold/map", "Full map",
           "Maps done", "Chaos/map", "Chaos/1,000 gold")
_TIPPS = {
    7: "Wages for a full map plus the risk, a lost worker counted as "
       f"{maps.WORKER:,} gold.\nThe lower the better.",
    9: "What the rewards are worth on average, by poe.ninja. Things without a price\n"
       "are left out, so it may be more.",
    10: "What 1,000 gold in wages bring back. The higher the better.",
}
_ZEIGEN = 12                    # so viele Dinge stehen in der Zeile darunter
_LUFT = 14
NOTHING = "–"                   # nicht bekannt, nie null


def crew_text(t: Try) -> str:
    leute = "1 worker" if len(t.wages) == 1 else f"{len(t.wages)} workers"
    return f"Tier {t.tier}, {leute} for {sum(t.wages):,}/h: {t.gold:,.0f} gold per map"


def _chaos(wert: float | None) -> str:
    return NOTHING if wert is None else f"{wert:,.1f}c" if wert < 100 else f"{wert:,.0f}c"


class MapsPanel(QWidget):
    waiting = Signal(bool)          # ob Beute auf eine Antwort wartet
    answered = Signal()             # sie ist vergeben, der Reiter der Schiffe muss es wissen

    def __init__(self, league: Callable[[], str], account: Callable[[], str] = lambda: "",
                 visit: Visit | None = None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._league, self._account = league, account
        self.visit = visit or Visit()
        self._gang: Trip | None = None          # was gerade zur Wahl steht
        self._weg: set[str] = set()
        self.tries: tuple[Try, ...] = ()
        self.loot: tuple[Loot, ...] = ()

        self.tiles = TileRow()
        self.hint = QLabel()
        self.hint.setWordWrap(True)
        self.arrival = QVBoxLayout()
        self.table = QTableWidget(0, len(COLUMNS))
        self.table.setHorizontalHeaderLabels(COLUMNS)
        for spalte, text in _TIPPS.items():
            self.table.horizontalHeaderItem(spalte).setToolTip(text)
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setAlternatingRowColors(True)
        self.things = QLabel()
        self.things.setWordWrap(True)
        self.things.setTextFormat(Qt.TextFormat.PlainText)
        aufbau = QVBoxLayout(self)
        aufbau.addWidget(self.tiles)
        aufbau.addWidget(self.hint)
        aufbau.addLayout(self.arrival)
        aufbau.addWidget(self.table, 1)
        aufbau.addWidget(self.things)
        self.refresh()

    # --- Zeigen ------------------------------------------------------------ #

    def refresh(self) -> None:
        konto, liga = self._account(), self._league()
        versuche = tuple(sorted(maps.load_tries(konto, liga), key=lambda t: t.read, reverse=True))
        neu = versuche != self.tries
        self.tries, self.loot = versuche, map_loot.load(konto, liga)
        zeilen = map_loot.rows(self.tries, self.loot)
        self._kacheln(zeilen)
        self.hint.setText("" if zeilen else (
            "Is a map device worth its wages? In Kingsmarch, press the key from the Recruits tab in the "
            "workers window of the device, then in the Mapping window with the mouse on a map: that is "
            "what it costs. When the map is done, take its rewards into your inventory and leave with "
            "<i>/hideout</i>. They show up here, one click adds them."))
        self.hint.setVisible(not zeilen)
        self._tabelle(zeilen)
        self._summe()
        self._angekommen(neu)

    def _kacheln(self, zeilen: list[Row]) -> None:
        karten, gold = sum(z.maps for z in zeilen), sum(z.gold for z in zeilen)
        chaos = map_loot.total(self.loot)
        self.tiles.show_tiles([] if not zeilen else [
            Tile(f"🗺\ufe0f {karten}", "map done" if karten == 1 else "maps done"),
            Tile(f"💰 {gold:,.0f}", "gold in wages for them"),
            Tile(f"📦 {_chaos(chaos)}", "worth of the rewards", tip=_TIPPS[9]),
            Tile(f"⚖\ufe0f {_chaos(chaos / gold * 1000 if chaos is not None and gold else None)}",
                 "for 1,000 gold")])

    def _tabelle(self, zeilen: list[Row]) -> None:
        self.table.setRowCount(len(zeilen))
        beste = {}                              # je Stufe, §maps: der niedrigste Preis samt Risiko
        for z in zeilen:
            if z.quote is not None:
                beste.setdefault(z.tier, z)
        for i, z in enumerate(zeilen):
            q = z.quote
            stern = "✅ " if beste.get(z.tier) is z and sum(a.tier == z.tier for a in zeilen) > 1 else ""
            werte = (str(z.tier), str(len(z.wages)), f"{sum(z.wages):,}",
                     maps.completion_text(q) if q else NOTHING,
                     maps.duration_text(q.seconds) if q else NOTHING,
                     f"{q.risk}%" if q else NOTHING, f"{q.gold:,.0f}" if q else NOTHING,
                     f"{stern}{q.per_full_map:,.0f}" if q else NOTHING, str(z.maps),
                     _chaos(z.per_map), _chaos(z.per_thousand))
            for spalte, text in enumerate(werte):
                zelle = QTableWidgetItem(text)
                zelle.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                zelle.setToolTip("Wages: " + " + ".join(f"{w:,}" for w in z.wages))
                self.table.setItem(i, spalte, zelle)
        self.table.resizeColumnsToContents()
        for spalte in range(len(COLUMNS)):
            self.table.setColumnWidth(spalte, self.table.columnWidth(spalte) + _LUFT)

    def _summe(self) -> None:
        dinge = map_loot.things(self.loot)
        text = ", ".join(f"{z:,} × {n}" for n, z in dinge[:_ZEIGEN])
        mehr = f" and {len(dinge) - _ZEIGEN} more kinds" if len(dinge) > _ZEIGEN else ""
        self.things.setText(f"📦 Brought so far: {text}{mehr}" if dinge else "")
        self.things.setToolTip("\n".join(f"{z:,} × {n}" for n, z in dinge) if mehr else "")
        self.things.setVisible(bool(dinge))

    # --- Neue Beute -------------------------------------------------------- #

    def _wartet(self) -> Trip | None:
        return self.visit.next(self._league(), lambda t: t.maps and any(
            map_loot.fits(v, t.left) for v in self.tries))

    def _angekommen(self, neu: bool = False) -> None:
        """Der älteste passende Besuch zum Bestätigen. Steht er schon da, bleibt
        stehen, was der Spieler daran geändert hat."""
        gang = self._wartet()
        self.waiting.emit(gang is not None)
        if gang == self._gang and not neu:
            return
        clear(self.arrival)
        if gang != self._gang:
            self._weg = set()
        self._gang = gang
        if gang is None:
            return
        rahmen, innen = card()
        text = QLabel(f"📦 <b>New from Kingsmarch</b>, taken before {gang.left:%H:%M}. From your maps? "
                      "Click away whatever came from somewhere else, a ship for example.")
        text.setWordWrap(True)
        innen.addWidget(text)
        self.chips = {}
        arten = QHBoxLayout()
        for art, namen in gang.found.items():
            self.chips[art] = chip(art, namen, self._weg, "a map")
            arten.addWidget(self.chips[art])
        arten.addStretch(1)
        innen.addLayout(arten)
        versuch, zahl = map_loot.guess(
            gang.left, self.tries, self.loot, maps.load_clock(self._account(), self._league()))
        zeile = QHBoxLayout()
        self.crew = QComboBox()
        for t in self.tries:
            self.crew.addItem(crew_text(t), t)
        self.crew.setCurrentIndex(self.tries.index(versuch))
        self.count = QSpinBox()
        self.count.setRange(0, map_loot.SLOTS)
        self.count.setSpecialValueText("more of the last ones")
        self.count.setSuffix(" done")
        self.count.setValue(zahl)
        self.count.setToolTip("How many maps these rewards are from. Could you not carry everything?\n"
                              "Go again and set the second trip to \"more of the last ones\".")
        self.save_button = button("✅ That is what the maps brought", self._eintragen)
        zeile.addWidget(QLabel("🗺\ufe0f"))
        zeile.addWidget(self.crew)
        zeile.addWidget(self.count)
        zeile.addWidget(self.save_button)
        zeile.addWidget(button("Not from a map", self._keine_karte,
                               "Only this note goes away, nothing that was saved changes."))
        zeile.addStretch(1)
        innen.addLayout(zeile)
        self.arrival.addWidget(rahmen)

    def _eintragen(self) -> None:
        gang, t, zahl = self._gang, self.crew.currentData(), self.count.value()
        fund = {a: n for a, n in gang.found.items() if a not in self._weg}
        if gang in self.visit.results and fund:
            if not map_loot.add(self._account(), self._league(), Loot(
                    gang.left, t.tier, t.wages, zahl, t.gold * zahl, fund,
                    map_loot.worth(fund, gang.prices))):
                self.hint.setText("⚠ The rewards could not be saved. The log file says why.")
                self.hint.show()
                return
            # Weggeklicktes kann noch vom Schiff sein.
            rest = {a: n for a, n in gang.found.items() if a in self._weg}
            stelle = self.visit.results.index(gang)
            self.visit.results[stelle:stelle + 1] = [gang._replace(found=rest, maps=False)] if rest else []
        self._weiter()

    def _keine_karte(self) -> None:
        if self._gang in self.visit.results:
            self.visit.results[self.visit.results.index(self._gang)] = self._gang._replace(maps=False)
        self._weiter()

    def _weiter(self) -> None:
        self.refresh()
        self.answered.emit()

    def visit_changed(self) -> None:
        self._angekommen()
