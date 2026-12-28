"""Reiter "Shipping" des Kingsmarch-Fensters: Aufträge, Schiffe auf See und
die Karte dessen, was der Spieler herausgefunden hat (§4.94).

Peter, 2026-12-27: "Du als Auftraggeber gibts vor, was der Spieler in welcher
Menge wohin liefern soll". Eingetippt wird nichts, drei Klicks begleiten eine
Fahrt: abgeschickt, abgeholt, stimmt.
"""

from __future__ import annotations

import html
from collections.abc import Callable
from datetime import datetime, timedelta
from functools import partial

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QBrush, QColor
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QComboBox, QFrame, QGridLayout, QHBoxLayout,
                               QHeaderView, QLabel, QMenu, QMessageBox, QPushButton, QTableWidget,
                               QTableWidgetItem, QToolButton, QVBoxLayout, QWidget)

from poe_view.extras.api import Tile, TileRow, tone_color
from pvx_kingsmarch import clock, look, maps, ports, shipping, shipping_log, stock
from pvx_kingsmarch.shipping import (AT_SEA, BACK, CANCELLED, CONFIRMED, CROPS, GOODS, LOST,
                                     MIN_VALUE, PORTS, ROWS, SUSPECTED, Order, Row, Voyage)
from pvx_kingsmarch.visit import AREA, KINDS, Trip, Visit

SYMBOLS = {"Wheat": "🌾", "Corn": "🌽", "Pumpkin": "🎃", "Orgourd": "🏺", "Blue Zanthimum": "🌼",
           "Crimson Iron": "🟥", "Orichalcum": "🟫", "Petrified Amber": "🟧", "Bismuth": "🟪",
           "Verisium": "🟦"}
EVERY = "Any cargo"
TICK_MS = 30_000
_STUFE = {SUSPECTED: look.WARN, CONFIRMED: look.GOOD}


def goods(cargo: tuple[str, ...]) -> str:
    return " + ".join(f"{SYMBOLS.get(w, '📦')} {w}" for w in cargo)


def loads(auftrag: Order) -> str:
    """"1,667 Petrified Amber bars + 300 Wheat"."""
    return " + ".join(_menge(zeile, zahl) for zeile, zahl in auftrag.load)


def _menge(zeile: Row, zahl: int) -> str:
    return f"{zahl:,} {zeile.good} {zeile.form}".rstrip()


def _leeren(aufbau) -> None:
    while aufbau.count():
        eintrag = aufbau.takeAt(0)
        if eintrag.widget() is not None:
            eintrag.widget().hide()             # sofort weg, gelöscht wird später
            eintrag.widget().deleteLater()


def _karte() -> tuple[QFrame, QVBoxLayout]:
    rahmen = QFrame()
    rahmen.setObjectName("card")
    rahmen.setStyleSheet("#card { background: palette(base); border: 1px solid palette(mid);"
                         " border-radius: 6px; }")
    innen = QVBoxLayout(rahmen)
    innen.setContentsMargins(12, 8, 12, 10)
    return rahmen, innen


def _knopf(text: str, tun: Callable[[], None], tipp: str = "") -> QPushButton:
    knopf = QPushButton(text)
    knopf.setAutoDefault(False)
    knopf.setToolTip(tipp)
    knopf.clicked.connect(lambda _c=False: tun())
    return knopf


class ShippingPanel(QWidget):
    def __init__(self, league: Callable[[], str], account: Callable[[], str] = lambda: "",
                 visit: Visit | None = None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._league, self._account = league, account
        self.visit = visit or Visit()
        self._runde = 0
        self._stand: tuple | None = None
        self.orders: list[Order] = []
        self._holt: datetime | None = None      # ``sent`` der Fahrt, die ausgewertet wird
        # Eine große Ladung braucht mehrere Gänge (Peter, 2026-12-27): je
        # Gang ein Eintrag, dazu was von Hand kam und was weggeklickt ist.
        self._gaenge: list[dict[str, dict[str, int]]] = []
        self._hand: list[str] = []
        self._weg: set[str] = set()
        self._leer = False                      # das Schiff ist leer, nichts mehr dazu

        self.tiles = TileRow()
        self.cards = QHBoxLayout()
        self.rule = QLabel()
        self.rule.setWordWrap(True)
        neu = _knopf("🎲 Other orders", self._andere, "For when you have none of these goods")
        self.other_button = QToolButton()
        self.other_button.setText("✍ I sent something else")
        self.other_button.setCheckable(True)
        self.other_button.toggled.connect(lambda an: self.other.setVisible(an))
        zeile = QHBoxLayout()
        zeile.addWidget(self.rule, 1)
        zeile.addWidget(neu)
        zeile.addWidget(self.other_button)
        self.other = self._andere_ladung()

        self.sea = QVBoxLayout()
        self.sea_labels: list[tuple[QLabel, Voyage]] = []
        self._uhr = QTimer(self)                # zählt die Restzeit mit
        self._uhr.timeout.connect(self._zeiten)
        self._uhr.start(TICK_MS)
        self.arrival = QLabel()
        self.arrival.setWordWrap(True)
        self.not_a_ship = _knopf("Not from a ship", self._kein_schiff,
                                 "Rewards from a map device, for example.\n"
                                 "Only this note goes away, nothing in your logbook changes.")
        self.remind = QCheckBox("🔔 Tell me when a ship is back or the maps are done")
        self.remind.setToolTip("A sound, and a note on top of the game if you are playing. Works with this "
                               "window closed\ntoo. PoE-VIEW2 knows the time once you have pressed the key "
                               "from the Recruits tab in the\nharbour while the ship was at sea, or at the map device "
                               "while a map is running.")
        self.remind.setChecked(clock.is_on())
        self.remind.toggled.connect(clock.set_on)

        self.want = QComboBox()
        self.want.setToolTip("Only what you have found out yourself")
        self.want.currentIndexChanged.connect(lambda _i: self._antwort())
        self.answer = QLabel()
        self.answer.setWordWrap(True)
        suche = QHBoxLayout()
        suche.addWidget(QLabel("I need:"))
        suche.addWidget(self.want)
        suche.addWidget(self.answer, 1)
        self.chapter_button = _knopf(
            "📖 New chapter…", self._neues_kapitel,
            "Start with an empty map, for example after a patch changed what the ports give.\n"
            "The old chapter stays in the file.")
        suche.addWidget(self.chapter_button)

        self.map = QTableWidget(len(GOODS) + 1, len(PORTS))
        self.map.setHorizontalHeaderLabels(PORTS)
        self.map.setVerticalHeaderLabels([f"{SYMBOLS[w]} {w}" for w in GOODS] + [f"⚓ {EVERY}"])
        for x, hafen in enumerate(PORTS):
            self.map.horizontalHeaderItem(x).setToolTip(
                f"What does {hafen} want right now? In the harbour, point at it and press the key\n"
                "from the Recruits tab. ⭐ marks its favoured resources with their bonus.")
        self.map.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.map.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.map.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.map.setWordWrap(True)
        self.map.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.map.verticalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)

        aufbau = QVBoxLayout(self)
        aufbau.addWidget(self.tiles)
        aufbau.addLayout(self.cards)
        aufbau.addLayout(zeile)
        aufbau.addWidget(self.other)
        aufbau.addWidget(self.remind)
        ankunft = QHBoxLayout()
        ankunft.addWidget(self.arrival, 1)
        ankunft.addWidget(self.not_a_ship)
        aufbau.addLayout(ankunft)
        aufbau.addLayout(self.sea)
        aufbau.addLayout(suche)
        aufbau.addWidget(self.map, 1)
        self.refresh()

    # --- Zeigen ------------------------------------------------------------ #

    def refresh(self) -> None:
        self.chapter = shipping_log.load(self._account(), self._league())
        fahrten = self.voyages = list(self.chapter.voyages)
        self.known = shipping.knowledge(fahrten)
        self.ports = ports.load(self._account(), self._league())
        self.stock = stock.load(self._account(), self._league())
        rest = self.rest = shipping.available(self.stock, fahrten, self._league())
        # Andere Liga oder anderes Konto: deren Aufträge, nicht die gezeigten.
        ort = (self._account(), shipping_log.path(self._account(), self._league()))
        self.orders = shipping.orders(fahrten, self._runde,
                                      self.orders if self._stand == ort else None,
                                      {(w.good, p.name): w.bonus or 0
                                       for p in self.ports.values() for w in p.wishes}, rest)
        self._stand = ort
        if self._holt not in {f.sent for f in self._auf_see()}:
            self._schliessen()
        self._regel()
        self._kacheln()
        self._auftraege()
        self._seeliste()
        self._karte_fuellen()
        gewaehlt = self.want.currentText()
        self.want.blockSignals(True)
        self.want.clear()
        self.want.addItems(self.known.kinds())
        self.want.setCurrentIndex(max(0, self.want.findText(gewaehlt)))
        self.want.blockSignals(False)
        self._antwort()
        self.chapter_button.setEnabled(any(f.state != AT_SEA for f in fahrten))

    def _regel(self) -> None:
        if self.stock is None:
            text = (f"Load only what the order names, no dust, until the game shows a <b>Shipment value "
                    f"of {MIN_VALUE:,}</b> or a little more. Open <i>Shipment</i> of a ship in the harbour "
                    "and press the key from the Recruits tab: then the orders know your stock and say how "
                    "much to load.")
        else:
            text = (f"Load only what the order names, no dust. The amounts make a <b>Shipment value of "
                    f"{MIN_VALUE:,}</b>, the least a port accepts.")
            if fort := shipping.sent_since(self.stock, self.voyages, self._league()):
                text += (f" <b>Read your stock again</b>: since then a ship left with "
                         f"{html.escape(' and '.join(w for w in GOODS if w in fort))}, so the orders "
                         "leave that out.")
        self.rule.setText(text + " Once the ships have left, press the key in the harbour again: their "
                                 "voyages are entered by themselves, with the time they are back.")

    def order_note(self, frei: int = 0) -> str:
        """Für das Schild im Harbour: was wohin soll, und ob es für alle ``frei``
        im Hafen liegenden Schiffe reicht."""
        if self.stock is None:
            return "What to load? Open a ship's <i>Shipment</i><br>and press the key once more"
        passend = [o for o in self.orders if o.load and not o.missing]
        zeilen = [f"⚓ <b>{o.port}</b>: {loads(o)}" for o in passend]
        if len(passend) < max(1, min(frei, shipping.ORDERS)):
            rest = shipping.worth(self.rest) - sum(z.value * n for o in passend for z, n in o.load)
            zeilen.append(f"No {'other ' if passend else ''}order fits: "
                          + (f"{rest:,} of {MIN_VALUE:,} left" if rest < MIN_VALUE else "stock too mixed"))
        if shipping.sent_since(self.stock, self.voyages, self._league()):
            zeilen.append("Open <i>Shipment</i> and press again to count")
        elif datetime.now() - self.stock.read > timedelta(minutes=1):
            zeilen.append(f"Stock read {self._wann(self.stock.read)}")
        return "<br>".join(zeilen)

    def visit_changed(self) -> None:
        """Kingsmarch betreten, verlassen oder das Inventar ist verglichen."""
        self._einsammeln()
        self._seeliste()

    def _schliessen(self) -> None:
        self._holt, self._gaenge, self._hand, self._weg = None, [], [], set()
        self._leer = False

    def _einsammeln(self) -> None:
        """Solange ein Schiff offen ist, gehört ihm jeder weitere Gang."""
        fahrt = next((f for f in self._auf_see() if f.sent == self._holt), None)
        while fahrt is not None and not self._leer and (
                gang := self.visit.take(self._league(), partial(shipping.may_be_from, fahrt))):
            self._gaenge.append(gang)

    def _angekommen(self) -> Trip | None:
        """Was von irgendeinem Schiff auf See stammen könnte."""
        return None if self._holt is not None else self.visit.next(
            self._league(), lambda wann: any(shipping.may_be_from(f, wann) for f in self._auf_see()))

    def _kein_schiff(self) -> None:
        if (gang := self._angekommen()) is not None:
            self.visit.results.remove(gang)
        self._seeliste()

    def _fund(self) -> dict[str, dict[str, int]]:
        """Alle Gänge zusammen, auch das Weggeklickte."""
        summe: dict[str, dict[str, int]] = {}
        for gang in self._gaenge:
            for art, namen in gang.found.items():
                ziel = summe.setdefault(art, {})
                for name, zahl in namen.items():
                    ziel[name] = ziel.get(name, 0) + zahl
        for art in self._hand:
            summe.setdefault(art, {"": 1})
        return summe

    def _auf_see(self) -> list[Voyage]:
        return shipping.at_sea(self.voyages, self._league())

    def _kacheln(self) -> None:
        titel, fehlen = shipping.rank(self.known)
        bekannt, sicher = self.known.count(SUSPECTED), self.known.count(CONFIRMED)
        alle, unterwegs = len(self.known.cells), len(self._auf_see())
        kacheln = [
            Tile(f"🧭 {titel}", f"{fehlen} more to the next title" if fehlen else "nothing left to prove",
                 look.GOOD if not fehlen else look.PLAIN),
            Tile(f"🗺\ufe0f {bekannt} / {alle}", f"fields explored, {sicher} of them certain",
                 look.GOOD if bekannt else look.PLAIN,
                 "One voyage makes a field suspected, a second one certain."),
            Tile(f"⛵ {unterwegs}", self._naechste() if unterwegs else "at sea, the ships are waiting",
                 look.PLAIN if unterwegs else look.WARN)]
        if self.stock is not None:
            # Was da ist, ohne das inzwischen Verschiffte.
            zeilen = [(z, None if n is None else self.rest[z]) for z, n in zip(ROWS, self.stock.counts)
                      if n is None or self.rest[z]]
            kacheln.append(Tile(
                f"📦 {shipping.worth({z: n or 0 for z, n in zeilen}):,}",
                f"shipment value in stock, read {self._wann(self.stock.read)}", look.PLAIN,
                "\n".join(f"{z.good} {z.form}".rstrip() + ": could not be read" if n is None else _menge(z, n)
                          for z, n in zeilen)))
        karten = maps.load_clock(self._account(), self._league())
        if karten is not None and datetime.now() - karten.due < maps.KEEP:
            wort = "map" if karten.maps == 1 else "maps"
            kacheln.append(Tile(f"🗺\ufe0f {self._uhrzeit(karten.due)}",
                                f"{karten.maps} {wort} done" + (f", {karten.waiting} more waiting"
                                                                if karten.waiting else ""),
                                look.GOOD if karten.due <= datetime.now() else look.PLAIN))
        if self.chapter.started is not None:
            kacheln.append(Tile(f"📖 {self.chapter.number}",
                                f"chapter, since {self.chapter.started:%Y-%m-%d}"))
        self.tiles.show_tiles(kacheln)

    def _naechste(self) -> str:
        zeiten = [f.due for f in self._auf_see() if f.due]
        if not zeiten:
            return "at sea"
        da = sum(z <= datetime.now() for z in zeiten)
        return f"at sea, {da} of them back" if da else f"at sea, next back at {self._uhrzeit(min(zeiten))}"

    def _zeiten(self) -> None:
        for label, f in self.sea_labels:
            label.setText(self._fahrt(f))
        self._kacheln()

    def _fahrt(self, f: Voyage) -> str:
        text = f"⛵ {goods(f.cargo)} → <b>{f.port}</b>, "
        if f.due is None:
            return text + f"sent {self._wann(f.sent)}"
        minuten = -int((datetime.now() - f.due).total_seconds() // 60)      # angebrochene zählen mit
        if minuten <= 0:
            return text + f"✅ <b>back</b> since {self._uhrzeit(f.due)}"
        return text + f"back at {self._uhrzeit(f.due)}, in {minuten // 60}:{minuten % 60:02} h"

    def _auftraege(self) -> None:
        _leeren(self.cards)
        for auftrag in self.orders:
            rahmen, innen = _karte()
            titel = QLabel(f"⚓ Take this to <b>{auftrag.port}</b>")
            ware = QLabel(goods(auftrag.cargo) + (", half and half" if len(auftrag.cargo) > 1
                                                  and not auftrag.load else ""))
            schrift = ware.font()
            schrift.setPointSizeF(schrift.pointSizeF() * 1.3)
            schrift.setBold(True)
            ware.setFont(schrift)
            grund = QLabel(auftrag.reason)
            labels = [titel, ware, grund]
            if auftrag.missing:
                labels.insert(2, QLabel(
                    f"{look.TONE_SYMBOLS[look.WARN]} Not enough yet: {MIN_VALUE - auftrag.missing:,} of "
                    f"{MIN_VALUE:,} shipment value in stock"))
            elif auftrag.load:
                labels.insert(2, QLabel(f"📦 Load <b>{loads(auftrag)}</b>"))
            for gut in auftrag.cargo:
                if wunsch := self._wunsch(gut, auftrag.port):
                    labels.append(QLabel(f"⭐ {wunsch}"))
            for label in labels:
                label.setWordWrap(True)
                innen.addWidget(label)
            innen.addStretch(1)
            innen.addWidget(_knopf("⛵ Sent", lambda a=auftrag: self.send(a.port, a.cargo),
                                   "Click once the ship has left with exactly this cargo. Not needed if you press\n"
                                   "the key from the Recruits tab in the harbour once it is at sea."))
            self.cards.addWidget(rahmen, 1)
        if not self.orders:
            self.cards.addWidget(QLabel("🏆 No orders left: the whole map is explored or on its way."))

    def _wunsch(self, ware: str, hafen: str) -> str:
        port = self.ports.get(hafen)
        w = port.wish(ware) if port else None
        if w is None:
            return ""
        menge = f", {w.sent:,} of {w.wanted:,} so far" if None not in (w.sent, w.wanted) else ""
        return f"{hafen} wants {ware}: {ports.bonus(w)}{menge} (read {self._wann(port.read)})"

    def _andere_ladung(self) -> QFrame:
        """Auch gewöhnliche Lieferungen erzählen etwas."""
        rahmen, innen = _karte()
        gitter = QGridLayout()
        self.other_port = QComboBox()
        self.other_port.addItems(PORTS)
        self.other_goods: dict[str, QPushButton] = {}
        for i, ware in enumerate(GOODS):
            knopf = QPushButton(f"{SYMBOLS[ware]} {ware}")
            knopf.setCheckable(True)
            knopf.setAutoDefault(False)
            knopf.toggled.connect(lambda _an: self.other_send.setEnabled(
                any(k.isChecked() for k in self.other_goods.values())))
            self.other_goods[ware] = knopf
            gitter.addWidget(knopf, i // len(CROPS), i % len(CROPS))
        self.other_send = _knopf("⛵ Sent", self._andere_abgeschickt)
        self.other_send.setEnabled(False)
        unten = QHBoxLayout()
        unten.addWidget(QLabel("To"))
        unten.addWidget(self.other_port)
        unten.addWidget(QLabel("The fewer different goods, the more it tells."), 1)
        unten.addWidget(self.other_send)
        innen.addLayout(gitter)
        innen.addLayout(unten)
        rahmen.hide()
        return rahmen

    def _seeliste(self) -> None:
        _leeren(self.sea)
        self.sea_labels = []
        unterwegs = self._auf_see()
        neu = self._angekommen()
        self.arrival.setText(
            f"📦 New in your inventory from Kingsmarch: <b>{html.escape(self._aufzaehlen(neu.found))}</b>. "
            "If that is a ship's reward, press <i>Rewards taken</i> next to it."
            if neu else "")
        self.arrival.setVisible(neu is not None)
        self.not_a_ship.setVisible(neu is not None)
        for f in unterwegs:
            rahmen, innen = _karte()
            oben = QHBoxLayout()
            fahrt = QLabel(self._fahrt(f))
            self.sea_labels.append((fahrt, f))
            oben.addWidget(fahrt, 1)
            if self._holt == f.sent:
                innen.addLayout(oben)
                self._auswertung(innen, f)
            else:
                oben.addWidget(_knopf("📦 Rewards taken", lambda s=f.sent: self.collect(s),
                                      "PoE-VIEW2 compares your inventory before and after your visit "
                                      "to Kingsmarch.\nToo much for one trip? Go as often as you like, "
                                      "every trip is added.\nOne ship at a time, or the rewards mix."))
                oben.addWidget(_knopf("☠ Lost", lambda v=f: self._fertig(v, LOST),
                                      "Pirates, taxes, a mysterious light: nothing came back"))
                oben.addWidget(_knopf("↩ Never left", lambda v=f: self._fertig(v, CANCELLED),
                                      "Clicked by mistake"))
                innen.addLayout(oben)
            self.sea.addWidget(rahmen)

    def _auswertung(self, innen: QVBoxLayout, f: Voyage) -> None:
        """Unter der Fahrt: was ankam, zum Bestätigen."""
        self.step = QLabel(self._naechster_schritt(f))
        self.step.setWordWrap(True)
        innen.addWidget(self.step)
        zeile = QHBoxLayout()
        self.chips: dict[str, QPushButton] = {}
        fund = self._fund()
        for art, namen in fund.items():
            knopf = QPushButton(f"{art} ×{sum(namen.values()):,}" if any(namen) else art)
            knopf.setCheckable(True)
            knopf.setChecked(art not in self._weg)
            knopf.setAutoDefault(False)
            knopf.toggled.connect(lambda an, a=art: (self._weg.discard if an else self._weg.add)(a))
            knopf.setToolTip("Click if this did not come from the ship\n"
                             + "\n".join(f"{z:,} × {n}" for n, z in namen.items() if n))
            self.chips[art] = knopf
            zeile.addWidget(knopf)
        mehr = QToolButton()
        mehr.setText("＋ Add")
        mehr.setToolTip("Something is missing? Pick what kind of thing it was.")
        mehr.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        menue = QMenu(mehr)
        for art in KINDS:
            if art not in fund:
                menue.addAction(art, lambda a=art: self.add_kind(a))
        mehr.setMenu(menue)
        zeile.addWidget(mehr)
        zeile.addStretch(1)
        if len(self._gaenge) > 1:
            zeile.addWidget(_knopf("↩ Last trip was another ship", self._gang_zurueck,
                                   "Takes the last trip out again and keeps it for the next ship"))
        self.save_button = _knopf("✅ That is what the ship brought", lambda: self._bestaetigt(f))
        self.save_button.setEnabled(bool(fund))
        zeile.addWidget(self.save_button)
        zeile.addWidget(_knopf("Not yet", self._doch_nicht))
        innen.addLayout(zeile)

    def _naechster_schritt(self, f: Voyage) -> str:
        if self._fund():
            if self._leer:
                return "This ship is empty. Confirm it, then go on with the next one."
            gaenge = len(self._gaenge)
            return (("This arrived" + (f" in {gaenge} trips" if gaenge > 1 else "") + ". ")
                    + "Click away whatever did not come from the ship. More rewards left? Go back and "
                      "take them, every trip is added until you confirm.")
        if f.due is not None and not shipping.may_be_from(f, datetime.now()):
            return (f"This ship is not back before {self._uhrzeit(f.due)}. Whatever arrived until then "
                    "came from somewhere else, a map device for example.")
        if self.visit.here:
            return ("Take all rewards into your inventory, not into the stash, then <b>leave "
                    "Kingsmarch</b>, quickest with /hideout and back with /kingsmarch. The game only "
                    "reports your inventory when you change the zone.")
        if self.visit.waiting:
            return "Waiting for the game's servers to report your inventory…"
        return ("PoE-VIEW2 has not seen anything new arrive. It needs to be running and logged in, "
                "with the Client.txt set, while you are in Kingsmarch. Go back there, or add by hand "
                "what the ship brought.")

    def _karte_fuellen(self) -> None:
        gut, warn, schlecht = (QBrush(QColor(tone_color(self.map, t)))
                               for t in (look.GOOD, look.WARN, look.BAD))
        unterwegs = {(w, f.port) for f in shipping.at_sea(self.voyages) for w in f.cargo}
        for x, hafen in enumerate(PORTS):
            for y, ware in enumerate(GOODS):
                feld = self.known.cells[ware, hafen]
                offen = [a for a, waren in self.known.open[hafen].items() if ware in waren]
                teile = [self._mit_attribut(a, hafen, ware) for a in sorted(feld.kinds)]
                zeichen = "⚠ " if feld.changed else {SUSPECTED: "❔ ", CONFIRMED: "✅ "}.get(feld.status, "")
                text = zeichen + ", ".join(teile) if teile else "?" + (f" ({', '.join(offen)})" if offen else "")
                tipp = self._namen(hafen, feld.kinds, ware) or f"Nobody knows yet what {hafen} gives for {ware}."
                if offen:
                    tipp = (f"A mixed cargo with {ware} also brought {', '.join(offen)}, "
                            "but which of the goods was it?\n" + tipp)
                if feld.changed:
                    tipp = "The last two voyages brought something else. Did a patch change it?\n" + tipp
                if wunsch := self._wunsch(ware, hafen):
                    text += f"  ⭐ {ports.bonus(self.ports[hafen].wish(ware))}"
                    tipp = f"{wunsch}\n{tipp}"
                zelle = QTableWidgetItem(text + (" ⛵" if (ware, hafen) in unterwegs else ""))
                zelle.setToolTip(tipp)
                zelle.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                if feld.status:
                    zelle.setForeground(schlecht if feld.changed else gut if feld.status == CONFIRMED else warn)
                self.map.setItem(y, x, zelle)
            extras = self.known.extras[hafen]
            zelle = QTableWidgetItem(", ".join(self._mit_attribut(a, hafen, "") for a in sorted(extras)) or "?")
            zelle.setToolTip(self._namen(hafen, extras, "")
                             or "What this port sends back no matter what you load")
            zelle.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            if extras:
                zelle.setForeground(gut)
            self.map.setItem(len(GOODS), x, zelle)

    def _mit_attribut(self, art: str, hafen: str, ware: str) -> str:
        gemeinsam = shipping.shared(shipping.names(self.voyages, hafen, art, ware))
        return f"{art} ({gemeinsam})" if gemeinsam else art

    def _namen(self, hafen: str, arten: dict[str, int], ware: str) -> str:
        zeilen = []
        for art, fahrten in sorted(arten.items()):
            zeilen.append(f"{art}: {fahrten} voyage{'' if fahrten == 1 else 's'}")
            zeilen += [f"   {z:,} × {n}" for n, z in
                       list(shipping.names(self.voyages, hafen, art, ware).items())[:12] if n]
        return "\n".join(zeilen)

    def _antwort(self) -> None:
        art = self.want.currentText()
        self.want.setEnabled(bool(art))
        if not art:
            self.answer.setText("Nothing found out yet. The first voyage will tell.")
            return
        self.answer.setText("; ".join(
            f"<b>{html.escape(ware or EVERY)}</b> to <b>{hafen}</b> "
            + ("✅" if fahrten >= CONFIRMED else "❔") for fahrten, ware, hafen in self.known.ways(art)))

    @staticmethod
    def _aufzaehlen(fund: dict[str, dict[str, int]]) -> str:
        return ", ".join(f"{a} ×{sum(n.values()):,}" for a, n in fund.items())

    @classmethod
    def _uhrzeit(cls, zeit: datetime) -> str:
        """Nach Mitternacht kein Datum: Die Fahrten dauern Stunden, nicht Tage."""
        return f"{zeit:%H:%M}" if abs(zeit - datetime.now()) < timedelta(hours=12) else cls._wann(zeit)

    @staticmethod
    def _wann(zeit: datetime) -> str:
        heute = zeit.date() == datetime.now().date()
        return f"{zeit:%H:%M}" if heute else f"{zeit:%Y-%m-%d %H:%M}"

    # --- Tun --------------------------------------------------------------- #

    def send(self, hafen: str, cargo: tuple[str, ...]) -> None:
        self._speichern(Voyage(datetime.now(), self._league(), hafen, cargo))

    def _andere_abgeschickt(self) -> None:
        cargo = tuple(w for w, k in self.other_goods.items() if k.isChecked())
        for knopf in self.other_goods.values():
            knopf.setChecked(False)
        self.other_button.setChecked(False)
        self.send(self.other_port.currentText(), cargo)

    def _andere(self) -> None:
        self._runde += 1
        self.orders = []
        self.refresh()

    def collect(self, sent: datetime) -> None:
        self._zuruecklegen()
        self._holt = sent
        self._einsammeln()
        self._seeliste()

    def add_kind(self, art: str) -> None:
        self._hand.append(art)
        self._seeliste()

    def _zuruecklegen(self) -> None:
        """Verglichenes gehört noch zu keiner Fahrt; Handarbeit verfällt."""
        self.visit.results[:0] = self._gaenge
        self._schliessen()

    def _gang_zurueck(self) -> None:
        """Dann ist dieses Schiff leer; sonst sammelte es den Gang beim
        nächsten Zonenwechsel wieder ein."""
        self._leer = True
        self.visit.results.insert(0, self._gaenge.pop())
        self._seeliste()

    def _doch_nicht(self) -> None:
        self._zuruecklegen()
        self._seeliste()

    def _bestaetigt(self, f: Voyage) -> None:
        fund = {a: n for a, n in self._fund().items() if a not in self._weg}
        if fund:
            self._fertig(f._replace(found=fund), BACK)

    def _fertig(self, f: Voyage, zustand: str) -> bool:
        return self._speichern(f._replace(state=zustand, back=datetime.now()))

    def _speichern(self, f: Voyage) -> bool:
        klappt = shipping_log.put(self._account(), self._league(), f)
        self.refresh()
        if not klappt:
            self.arrival.setText("⚠ The logbook could not be saved. The log file says why.")
            self.arrival.show()
        return klappt

    def _neues_kapitel(self) -> None:
        pfad = shipping_log.path(self._account(), self._league())
        antwort = QMessageBox.question(
            self, "New chapter", "Start with an empty map?\n\nShips at sea stay at sea. What you have "
            f"found out so far stays in the file:\n{pfad}")
        if antwort == QMessageBox.StandardButton.Yes:
            shipping_log.new_chapter(self._account(), self._league())
            self.orders = []
            self.refresh()

    def start(self, area: str, jetzt: float) -> None:
        """Beim Öffnen schon in Kingsmarch: Der Besuch zählt ab hier."""
        if area == AREA and not self.visit.here:
            self.visit.zone(area, True, jetzt)
            self._seeliste()
