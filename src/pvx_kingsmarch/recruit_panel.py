"""Reiter "Recruits" des Kingsmarch-Fensters und die Anzeige im Spiel (§4.84).

Ablauf: Raulfs Fenster ist offen, die Taste wird gedrückt, PoE-VIEW2 liest
ein Bild und schreibt neben jeden Arbeiter, wofür er sich am ehesten lohnt,
links die angebotenen, rechts die eigenen (Peter, 2026-12-27: "Da könntest du
ja auch ein Overlay für schreiben"). Dieselbe Taste liest das Workers-Fenster
einer Station; dort sagt das Schild, ob jemand an DIESE Station gehört. Im Harbour
liest sie die Liste der Crew, das Lager in "Prepare Shipment" (§stock), die
Schiffe auf See (§ships) und, wenn die Maus auf einem Hafen steht, dessen
Wünsche (§ports).
Die Taste gehört uns nur in Kingsmarch, solange das Fenster offen ist und
das Spiel vorn; überall sonst bleibt sie beim Delve-Ring (dieselbe
Vorgabe "^").

Die Anzeige beschreibt die Liste von eben. Ein Klick (neu würfeln,
anheuern) kann sie ändern, und nachsehen dürfen wir nicht von selbst
(GGG: ein Tastendruck, ein Bild) — also verschwindet sie beim ersten
Klick, spätestens nach ``SHOW_MS``.
"""

from __future__ import annotations

import logging
import math
import statistics
import sys
from collections.abc import Callable
from datetime import datetime

from PySide6.QtCore import QRect, Qt, QTimer
from PySide6.QtGui import QBrush, QColor, QImage, QTextDocumentFragment
from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QGridLayout, QHBoxLayout, QLabel,
                               QSpinBox, QTableWidget, QTableWidgetItem, QToolButton, QVBoxLayout,
                               QWidget)

from poe_view.extras import api
from poe_view.extras.api import LEFT_OF_ONE, GlobalHotkey, KeyDialog, key_label, tone_color
from pvx_kingsmarch import (advice, crew, look, maps, output, ports, recruit_log,
                            ships, shipping, shipping_log, stock)
from pvx_kingsmarch.recruits import (JOBS, RANKS, TEAM, Recruit, Sheet, Skill, read_recruits)
from pvx_kingsmarch.workers import Workers, read_workers

log = logging.getLogger(__name__)

AREA_ID = "KalguuranSettlersLeague"         # Kingsmarch in der Client.txt
SHOW_MS = 30_000
_HOTKEY_ID = 0xD32
_WAEHLEN = "choose"
_KEY = "extras/kingsmarch/recruit_key"
_RANK_KEY = "extras/kingsmarch/min_rank/"
_IDLE_KEY = "extras/kingsmarch/idle_from"
_NICHT = 9                                  # gespeicherter Mindestrang für "nicht gesucht"
_SPALTEN = ("Jobs", "Cost", "Wage/h", "Best used for", "Makes/h", "Gold per 1,000",
            "Value/gold", "Gold per work-hour or rank", "All seen so far", "Your own workers")


def _name(skill: Skill) -> str:
    return f"{skill.job or '?'} {RANKS[skill.rank - 1] if skill.rank else '?'}"


def compared(urteil: recruit_log.Verdict) -> str:
    if urteil.share is None:
        return (f"only {urteil.seen} other{'' if urteil.seen == 1 else 's'} seen so far"
                if urteil.seen else "first one seen")
    return f"cheaper than {urteil.cheaper_than} of {urteil.seen}"


def _gold(zahl: float | None) -> str:
    return "?" if zahl is None else f"{zahl:,.0f}"


class RecruitOverlay(QWidget):
    """Ein Schild je Arbeiter. Lässt jeden Klick durch und fehlt auf unseren
    eigenen Bildern."""

    def __init__(self) -> None:
        super().__init__(None, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint
                         | Qt.WindowType.WindowStaysOnTopHint
                         | Qt.WindowType.WindowDoesNotAcceptFocus
                         | Qt.WindowType.WindowTransparentForInput)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.labels: list[QLabel] = []
        self._ende = QTimer(self)
        self._ende.setSingleShot(True)
        self._ende.timeout.connect(self.hide)
        self._klick = QTimer(self)
        self._klick.setInterval(40)
        self._klick.timeout.connect(self._geklickt)

    def pop(self, schilder: list[tuple[QRect, str, str]], zeilen: int = 3, bleibt: int = 0) -> None:
        """``(Platz auf dem Bildschirm, Text, Stufe nach §look)`` je Schild;
        ``zeilen``: so viele Textzeilen müssen hineinpassen; ``bleibt``: so
        lange steht es da, auch wenn jemand klickt (§clock)."""
        for label in self.labels:
            label.hide()                    # gelöscht wird erst später
            label.deleteLater()
        self.labels = []
        if not schilder:
            self.hide()
            return
        ganz = QRect(schilder[0][0])
        for platz, _text, _ton in schilder:
            ganz = ganz.united(platz)
        self.setGeometry(ganz)
        for platz, text, ton in schilder:
            label = QLabel(text, self)
            label.setTextFormat(Qt.TextFormat.RichText)
            for groesse in range(max(9, round(platz.height() * (0.193 if zeilen < 4 else 0.157))), 8, -1):
                label.setStyleSheet(
                    f"background: #14181d; color: #ffffff; padding: 1px 6px;"
                    f" font-size: {groesse}px;"
                    f" border: 2px solid {look.NOTE_BORDERS[ton]}; border-radius: 3px;")
                if label.sizeHint().width() <= platz.width():
                    break                   # "12% cheape" (Peters Foto, 2026-12-27)
            label.setGeometry(platz.translated(-ganz.topLeft()))
            label.show()
            self.labels.append(label)
        self.show()
        api.hide_from_capture(self)
        self._ende.start(bleibt or SHOW_MS)
        if bleibt:
            self._klick.stop()
        else:
            self._klick.start()

    def _geklickt(self) -> None:
        if left_button_down() or not api.game_is_foreground():
            self.hide()

    def hideEvent(self, event) -> None:  # noqa: N802 — Qt-Name
        self._ende.stop()
        self._klick.stop()
        super().hideEvent(event)


def left_button_down() -> bool:
    if sys.platform != "win32":
        return False
    import ctypes
    return bool(ctypes.windll.user32.GetAsyncKeyState(0x01) & 0x8000)


class RecruitPanel(QWidget):
    def __init__(self, league: Callable[[], str], area: Callable[[], str],
                 grab: Callable[[], QImage | None] = api.grab_game_window,
                 parent: QWidget | None = None,
                 on_read: Callable[[], None] = lambda: None,
                 account: Callable[[], str] = lambda: "",
                 playing: Callable[[], str] | None = None,
                 order_note: Callable[[int], str] = lambda frei: "") -> None:
        """``league``: die gezeigte Liga, ``playing``: die gespielte. Gelesen
        wird immer für die gespielte."""
        super().__init__(parent)
        self._league, self._area, self._grab = league, area, grab
        self._playing = playing or league
        self._read_in = ""                  # Liga der zuletzt gelesenen Liste
        self._account = account
        self._order_note = order_note
        self._on_read = on_read             # die eigenen können sich geändert haben
        self.recruits: tuple[Recruit, ...] = ()
        self._station = ""                  # Beruf der gelesenen Station
        self._ores: dict[Recruit, int] = {} # und woran dort jeder arbeitet
        self.overlay = RecruitOverlay()
        self._hotkey = GlobalHotkey(self.read_now, _HOTKEY_ID)
        self._wache = QTimer(self)
        self._wache.setInterval(300)
        self._wache.timeout.connect(self._taste_abgleichen)

        kurz = QLabel(
            "Open Raulf's Recruitment window, the Workers window of a station or the crew list in the "
            "harbour and press the key. In the harbour it also reads your stock, when a ship's Shipment "
            "is open, and what a port wants, when the mouse is on it. "
            f"The notes in the game:  {look.TONE_SYMBOLS[look.GOOD]} hire, or let work  ·  "
            f"{look.TONE_SYMBOLS[look.FAIR]} fine if you need one more  ·  "
            f"{look.TONE_SYMBOLS[look.SKIP]} don't hire, better roll again  ·  "
            f"{look.TONE_SYMBOLS[look.WARN]} leave idle  ·  {look.TONE_SYMBOLS[look.BAD]} too expensive, "
            "release")
        kurz.setWordWrap(True)
        self.help_button = QToolButton()
        self.help_button.setText("?")
        self.help_button.setCheckable(True)
        self.help_button.setToolTip("How it works")
        kopf = QHBoxLayout()
        kopf.addWidget(kurz, 1)
        kopf.addWidget(self.help_button, 0, Qt.AlignmentFlag.AlignTop)
        self.help = QLabel(
            "Open Raulf's Recruitment window in Kingsmarch and press the key: PoE-VIEW2 takes one "
            "picture, reads both lists and writes next to each worker, on offer or already yours, "
            "what they are best used for. Scroll your own list and press again for the rest. "
            "It works the same in the Workers window of a station on the Kingsmarch map: there a "
            "green note marks who belongs at this station. "
            "The notes disappear with your next click, because the list may change with it.\n"
            "A work-hour is what a rank I worker does in one hour; a higher rank does "
            "1.5, 2.05, 2.72 or 3.5 times as much (poewiki.net). A low price per work-hour "
            "means a cheap worker. For Shipping and Mapping the rank lowers the risk "
            "instead, and the ranks of everyone who goes add up, so these are compared by gold per "
            "rank.\n"
            "Workers without work cost nothing, and the amount stays the same however long it takes. "
            "So your own are ranked by what the same work costs with them, and whoever is clearly "
            "dearer than your cheapest is better left idle. A new worker is measured against your "
            "cheapest too: green means the cost of hiring is back within "
            f"{advice.PAYBACK_HOURS} hours of work. Dark green means they save nothing worth waiting "
            "for, but are not clearly dearer than yours: fine if you need one more. Red means yours are "
            "clearly cheaper in every job you look for: a waste of gold, better roll again.\n"
            "Release: for every job of theirs another of your own is clearly cheaper; for Shipping and "
            f"Mapping it takes {advice.CREW_SIZE}, a full crew. It cannot be undone, so the note only appears once as "
            "many of your workers are read as Kingsmarch says you have. The notes stay in place when you "
            "scroll: check that the wage in the note is the one next to it.")
        self.help.setWordWrap(True)
        aufbau = QVBoxLayout(self)
        aufbau.addLayout(kopf)
        aufbau.addWidget(self.help)
        self.help.hide()
        self.help_button.toggled.connect(self.help.setVisible)
        aufbau.addLayout(self._tasten_zeile())
        aufbau.addLayout(self._gesucht())

        self.table = QTableWidget(0, len(_SPALTEN))
        self.table.setHorizontalHeaderLabels(_SPALTEN)
        self.seen_table = QTableWidget(len(JOBS), 5)
        self.seen_table.setHorizontalHeaderLabels(
            ("Job", "Workers seen", "Cheapest work-hour or rank", "Middle", ""))
        for tabelle in (self.table, self.seen_table):
            tabelle.verticalHeader().setVisible(False)
            tabelle.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
            tabelle.setAlternatingRowColors(True)
            tabelle.setWordWrap(False)
            tabelle.horizontalHeader().setStretchLastSection(True)
        aufbau.addWidget(QLabel("📜 Last list"))
        aufbau.addWidget(self.table, 3)
        aufbau.addWidget(QLabel("💰 What such workers cost, from the lists you have read"))
        aufbau.addWidget(self.seen_table, 3)
        self._zeigen()

    # --- Einstellungen ---------------------------------------------------- #

    def _tasten_zeile(self) -> QHBoxLayout:
        gespeichert = str(api.settings().value(_KEY, LEFT_OF_ONE))
        self.key_combo = QComboBox()
        self.key_combo.addItem("No key", "")
        self.key_combo.addItem(key_label(LEFT_OF_ONE), LEFT_OF_ONE)
        if gespeichert not in ("", LEFT_OF_ONE):
            self.key_combo.addItem(key_label(gespeichert), gespeichert)
        self.key_combo.addItem("Choose a key…", _WAEHLEN)
        self.key_combo.setCurrentIndex(max(0, self.key_combo.findData(gespeichert)))
        self._vorige = self.key_combo.currentIndex()
        self.key_combo.setToolTip(
            "Works in Kingsmarch while this window is open and Path of Exile is in front;\n"
            "the game does not see the key then. It may be the same one as for the Delve ring.\n"
            "The picture is never sent anywhere. Only if something on it could not be read is\n"
            "the list kept on this PC, in the log folder.")
        self.key_combo.currentIndexChanged.connect(self._taste_gewaehlt)
        self.status = QLabel()
        zeile = QHBoxLayout()
        zeile.addWidget(QLabel("Key:"))
        zeile.addWidget(self.key_combo)
        zeile.addWidget(self.status, 1)
        return zeile

    def _gesucht(self) -> QGridLayout:
        """Je Beruf der Mindestrang. Die Plätze sind begrenzt (12 Miner, 6 je
        Schiff), deshalb zählt nicht nur der Preis."""
        raster = QGridLayout()
        raster.addWidget(QLabel("Looking for:"), 0, 0)
        self.rank_combos: dict[str, QComboBox] = {}
        for i, job in enumerate(JOBS):
            box = QComboBox()
            box.addItem("any rank", 1)
            for rang in range(2, 6):
                box.addItem(f"rank {RANKS[rang - 1]}" + (" or higher" if rang < 5 else ""), rang)
            box.addItem("not needed", _NICHT)
            wert = api.settings().value(_RANK_KEY + job, 1)
            box.setCurrentIndex(max(0, box.findData(int(wert) if str(wert).isdigit() else 1)))
            box.currentIndexChanged.connect(lambda _i, job=job: self._gesucht_geaendert(job))
            self.rank_combos[job] = box
            raster.addWidget(QLabel(look.with_symbol(job)), 0, i + 1)
            raster.addWidget(box, 1, i + 1)
        self.idle_spin = QSpinBox()
        self.idle_spin.setRange(1, 99)
        self.idle_spin.setSuffix("% cheaper")
        wert = str(api.settings().value(_IDLE_KEY, advice.IDLE_FROM))
        self.idle_spin.setValue(int(wert) if wert.isdigit() else advice.IDLE_FROM)
        self.idle_spin.setToolTip(
            "Your own workers: from this difference on, the note says to leave a worker idle\n"
            "and let the cheaper one do the work. A lower number saves more gold, a higher\n"
            "one gets the work done sooner.")
        self.idle_spin.valueChanged.connect(self._schwelle_geaendert)
        raster.addWidget(QLabel("Leave idle if another is"), 0, len(JOBS) + 1)
        raster.addWidget(self.idle_spin, 1, len(JOBS) + 1)
        raster.setColumnStretch(len(JOBS) + 2, 1)
        return raster

    def wanted(self) -> dict[str, int]:
        return {job: box.currentData() for job, box in self.rank_combos.items()
                if box.currentData() != _NICHT}

    def _gesucht_geaendert(self, job: str) -> None:
        api.settings().setValue(_RANK_KEY + job, self.rank_combos[job].currentData())
        self.overlay.hide()                 # beschreibt noch die alte Auswahl
        self._zeigen()

    def _schwelle_geaendert(self) -> None:
        api.settings().setValue(_IDLE_KEY, self.idle_spin.value())
        self.overlay.hide()
        self._zeigen()
        self._on_read()

    # --- Taste -------------------------------------------------------------- #

    def _taste_fragen(self) -> str:
        """Eigene Methode, damit Tests nicht auf einen Tastendruck warten."""
        dialog = KeyDialog(self)
        return dialog.chosen if dialog.exec() else ""

    def _taste_gewaehlt(self) -> None:
        box = self.key_combo
        if box.currentData() == _WAEHLEN:
            neu = self._taste_fragen()
            box.blockSignals(True)
            if neu:
                if box.count() > 3:         # höchstens eine frei gewählte
                    box.removeItem(2)
                box.insertItem(2, key_label(neu), neu)
                box.setCurrentIndex(2)
            else:
                box.setCurrentIndex(self._vorige)
            box.blockSignals(False)
        self._vorige = box.currentIndex()
        api.settings().setValue(_KEY, box.currentData())
        self._hotkey.unregister()
        self._taste_abgleichen()

    def wants_key(self) -> bool:
        """Ob die Taste gerade uns gehören soll. Ohne Client.txt ist das
        Gebiet unbekannt (""), dann gilt nur: Fenster offen, Spiel vorn."""
        return (bool(self.key_combo.currentData()) and not self.window().isHidden()
                and self._area() in ("", AREA_ID) and api.game_is_foreground())

    def _taste_abgleichen(self) -> None:
        soll = self.wants_key()
        if soll and not self._hotkey.active:
            name = self.key_combo.currentData()
            self.status.setText("" if self._hotkey.register(name) else
                                f"{key_label(name)} is in use by the Delve ring or another program.")
        elif not soll and self._hotkey.active:
            self._hotkey.unregister()

    def start(self) -> None:
        self._taste_abgleichen()
        self._wache.start()

    def stop(self) -> None:
        self._wache.stop()
        self._hotkey.unregister()
        self.overlay.hide()

    # --- Lesen ---------------------------------------------------------------- #

    def read_now(self) -> None:
        """Ein Tastendruck, ein Bild."""
        self.overlay.hide()
        bild = self._grab()
        # Das Workers-Fenster zuerst: Es steht fest in der Mitte und ist
        # schnell ausgeschlossen.
        blatt = (read_workers(bild) or read_recruits(bild)) if bild is not None else None
        schiffe = None
        # Das Fenster eines Hafens liegt über der Liste, und dorthin zeigt die Maus.
        if bild is not None and (blatt is None or getattr(blatt, "harbour", False)):
            hafen = ports.read_port(bild)
            lager = stock.read_stock(bild) if blatt is None else None      # dieselbe Stelle
            schiffe = ships.read_ships(bild)
            if hafen is not None or lager is not None or blatt is None and schiffe is not None:
                self._harbour(bild, hafen, lager, schiffe)
                return
        if blatt is None and bild is not None and (karten := maps.read_maps(bild)) is not None:
            self._mapping(bild, karten)
            return
        if blatt is None:
            self.status.setText("No list of workers found. Is the Recruitment or a Workers "
                                "window open, the harbour or a map device?")
            return
        self._station, self._ores = "", {}
        if isinstance(blatt, Workers):
            self._station, self._ores = blatt.job, dict(zip(blatt.recruits, blatt.ores))
        self.recruits, self._read_in = blatt.recruits, self._playing()
        recruit_log.add(self._read_in, self.recruits)
        if any(r.own for r in self.recruits):
            crew.add(self._account(), self._read_in, crew.from_picture(bild, blatt), blatt.total)
        if self._station == "Mapping":
            maps.put_team(self._account(), self._read_in,
                          [r.wage if r.complete else None for r in self.recruits if r.assigned])
        self._aufheben(bild, blatt)
        fahrten, _ok = self._eintragen(schiffe)
        unklar = sum(not r.complete for r in self.recruits)
        eigene = sum(r.own for r in self.recruits)
        self.status.setText(f"{len(self.recruits)} workers read"
                            + (f", {eigene} of them yours"
                               if eigene and not isinstance(blatt, Workers) else "")
                            + (f" for {self._station}" if self._station else "")
                            + (f", {unklar} not completely" if unklar else "")
                            + (". No ore left right now, so nobody there costs anything; the "
                               "notes are for the next ore"
                               if self._ores and set(self._ores.values()) == {output.NOTHING}
                               else "")
                            + (f". {fahrten}" if fahrten else ""))
        self._on_read()                     # zeigt die gespielte Liga, auch hier
        self._zeigen()
        self.overlay.pop([(api.game_to_screen(blatt.label_rect(r)),
                           *self._schild(r)) for r in self.recruits],
                         zeilen=4 if isinstance(blatt, Workers) else 3)

    def _eintragen(self, schiffe: ships.Found | None) -> tuple[str, bool]:
        """Was unterwegs ist, ins Logbuch: (Meldung, gespeichert)."""
        if schiffe is None or not schiffe.ships:
            return "", True
        konto, liga = self._account(), self._playing()
        neu = shipping.note_ships(list(shipping_log.load(konto, liga).voyages), liga, schiffe.ships,
                                  datetime.now())
        klappt = all([shipping_log.put(konto, liga, f) for f in neu])
        zahl = len(schiffe.ships)
        return f"{zahl} ship{'' if zahl == 1 else 's'} at sea, entered under Shipping", klappt

    def _harbour(self, bild: QImage, hafen: ports.Found | None, lager: stock.Found | None,
                 schiffe: ships.Found | None) -> None:
        """Alles kann zugleich zu sehen sein (Peters Bild vom 2026-12-21)."""
        konto, liga = self._account(), self._playing()
        meldung, gespeichert = [], True
        if hafen is not None:
            gespeichert &= ports.put(konto, liga, hafen.port)
            if not hafen.complete:
                api.keep_image(bild.copy(hafen.box), [hafen.port.name], prefix="port")
            meldung.append(f"{hafen.port.name}: {len(hafen.port.wishes)} favoured resources read"
                           + ("" if hafen.complete else ", not completely"))
        if lager is not None:
            gespeichert &= stock.put(konto, liga, lager.stock)
            zahlen = lager.stock.counts
            if not lager.complete:
                api.keep_image(bild.copy(lager.box), [f"{zahlen.count(None)} goods"], prefix="stock")
            meldung.append(f"Stock read: {sum(bool(z) for z in zahlen)} goods"
                           + (f", {zahlen.count(None)} could not be read" if None in zahlen else ""))
        if schiffe is not None:
            text, klappt = self._eintragen(schiffe)
            gespeichert &= klappt
            if text:
                meldung.append(text)
            # Das Fenster eines Hafens kann ein Schiff verdecken, das ist kein Lesefehler.
            if hafen is None and not schiffe.complete:
                api.keep_image(bild.copy(schiffe.box), [f"{len(schiffe.unclear)} ships"], prefix="ship")
            if hafen is None and schiffe.unclear:
                meldung.append(f"{len(schiffe.unclear)} of the ships could not be read")
            if not meldung:
                meldung.append("No ship at sea. To read more here, open a ship's Shipment or point at a port")
        if not gespeichert:
            meldung.append("Not everything could be saved, the log file says why")
        self.status.setText(". ".join(meldung))
        self._on_read()
        schilder = []
        if hafen is not None:
            wissen = shipping.knowledge(list(shipping_log.load(konto, liga).voyages))
            schilder.append((api.game_to_screen(hafen.note), ports.note(hafen.port, wissen), look.PLAIN))
        frei = schiffe.free if schiffe is not None else 0
        # Auch ohne offenes Lager, solange ein Schiff im Hafen liegt (Peter, 2026-12-28).
        if (lager is not None or hafen is None and frei) and (text := self._order_note(frei)):
            schilder.append((api.game_to_screen(stock.note_place(bild)), text, look.PLAIN))
        if schiffe is not None and (schiffe.ships or hafen is None and schiffe.unclear):
            schilder.append((api.game_to_screen(schiffe.note), ships.note(schiffe),
                             look.PLAIN if schiffe.ships else look.WARN))
        self.overlay.pop(schilder)

    def _mapping(self, bild: QImage, karten: maps.Found) -> None:
        """Was die Karte unter der Maus kostet und wann die laufenden fertig sind."""
        konto, liga, jetzt = self._account(), self._playing(), datetime.now()
        q, versuch, gespeichert = karten.quote, None, True
        team = maps.load_team(konto, liga)
        team = team if maps.usable(karten, team) else None
        if q is not None and team is not None and None not in q:
            versuch = maps.Try(q.tier, team.wages, q.completion, q.most, q.seconds, q.risk, jetzt)
            gespeichert &= maps.add_try(konto, liga, versuch)
        versuche = maps.load_tries(konto, liga)
        uhr = maps.clock(karten, versuche, team, jetzt)
        if uhr is not None:
            gespeichert &= maps.put_clock(konto, liga, uhr)
        if q is not None and None in q:
            api.keep_image(bild.copy(karten.box), ["map"], prefix="map")
        text, ton = maps.note(karten, versuch, versuche, uhr)
        self._on_read()
        if not text:
            self.status.setText("Map device read. Point at a map in it to see what it costs")
            return
        self.status.setText(QTextDocumentFragment.fromHtml(text).toPlainText().replace("\n", ". ")
                            + (f". Workers read {team.read:%H:%M}" if versuch else "")
                            + ("" if gespeichert else
                               ". Not everything could be saved, the log file says why"))
        self.overlay.pop([(api.game_to_screen(karten.note), text, ton)], zeilen=4)

    @staticmethod
    def _aufheben(bild: QImage, blatt: Sheet | Workers) -> None:
        """Was nicht zu lesen war, und jeden neuen Arbeiter mit Rang V: Dessen
        Ring war bisher nur an zwei Symbolen zu messen."""
        fehlt = [f"{'worker' if r.own else 'recruit'} {r.row + 1}"
                 for r in blatt.recruits if not r.complete]
        fehlt += [f"{_name(s)} ({r.row + 1})" for r in blatt.recruits for s in r.skills
                  if s.rank == 5 and not r.own]
        titel = 0
        if isinstance(blatt, Workers) and output.UNKNOWN in blatt.ores:
            # Von Amber und Bismuth fehlen die Namen noch als Vorlage.
            fehlt, titel = [*fehlt, "ore"], round(110 * blatt.scale)
        if fehlt:
            ganz = QRect()
            for r in blatt.recruits:
                ganz = ganz.united(blatt.row_rect(r))
            api.keep_image(bild.copy(ganz.adjusted(-12, -12 - titel, 12, 12)),
                           fehlt, prefix="recruits")

    def _urteil(self, r: Recruit) -> recruit_log.Verdict | None:
        """Der Mindestrang gilt fürs Anheuern. Wer schon da ist, soll etwas tun."""
        gesucht = self.wanted()
        if not r.own:
            return recruit_log.judge(r, self._gesehen, gesucht)
        urteil = recruit_log.judge(r, self._gesehen, dict.fromkeys(gesucht, 1))
        if urteil is None:
            return None
        beruf = advice.needed_for(r, urteil.skill, self._eigene, self.idle_spin.value(), gesucht)
        return recruit_log.judge(r, self._gesehen, {beruf.job: 1})

    def _ertrag(self, r: Recruit, skill: Skill) -> output.Output | None:
        """An der Station mit dem Erz, an dem der Arbeiter dort arbeitet, sonst
        (auch wenn gerade keins da ist) mit Verisium."""
        if skill.job == self._station and self._ores.get(r, output.NOTHING) != output.NOTHING:
            return output.output(skill.job, skill.rank, self._ores[r])
        return output.output(skill.job, skill.rank)

    def _menge(self, r: Recruit, skill: Skill, preis: float) -> str:
        """Was er schafft und was das kostet. Wo es keine zählbare Menge gibt,
        steht der Lohn je Arbeitsstunde, beim Segeln und Kartenlaufen der je Rang."""
        if skill.job in TEAM:
            return f"{_gold(r.wage / skill.rank)} gold per rank"
        ertrag = self._ertrag(r, skill)
        if ertrag is None:
            return f"{_gold(preis)} gold per work-hour"
        if not ertrag.what:
            return f"about {_gold(round(ertrag.value, -3))} value/h"
        gold = f"{_gold(ertrag.per_thousand(r.wage))} gold/1k"
        if r.own and not self._station:     # das schmale Schild bei Raulf
            return f"{gold} {'crops' if skill.job == 'Farming' else ertrag.what}"
        return f"{_gold(ertrag.per_hour)} {ertrag.what}/h, {gold}"

    def _entbehrlich(self, r: Recruit) -> bool:
        return self._alle_da and advice.dispensable(r, self._eigene, self.idle_spin.value())

    def _einsatz(self, r: Recruit, skill: Skill, kurz: bool = False) -> tuple[str, str]:
        """Für einen eigenen: arbeiten lassen oder nicht, verglichen mit den
        anderen eigenen (Peter, 2026-12-27: "lieber weniger Gold ausgeben und
        dafür länger im Hintergrund arbeiten lassen"). Auch ohne Erz: Wer
        zugeteilt bleibt, arbeitet wieder, sobald welches kommt."""
        return advice.advise(skill, advice.place(r, skill, self._eigene), self.idle_spin.value(),
                             kurz)

    def _angebot(self, r: Recruit) -> tuple[recruit_log.Verdict, str, str] | None:
        """Für einen von Raulf: Beruf, Vergleich mit dem billigsten eigenen und ob
        er sich lohnt. Es zählt der Beruf, bei dem die Kosten zuerst wieder drin
        sind; bringt keiner etwas, der nach den Preisen übliche."""
        urteil = self._urteil(r)
        if urteil is None:
            return None
        gesucht = self.wanted()
        taugt = lambda s: advice.fair(r, s, self._eigene, self.idle_spin.value())  # noqa: E731
        schnellste = None
        for s in r.skills:
            einzeln = recruit_log.judge(r, self._gesehen, {s.job: gesucht.get(s.job, _NICHT)})
            spart = einzeln and advice.saving(r, s, self._eigene)
            if (spart and spart[0] >= 0.5 and r.cost is not None
                    and not advice.riskier(s, spart[1])):
                stunden = r.cost / spart[0]
                if schnellste is None or stunden < schnellste[0]:
                    schnellste = stunden, spart[0], einzeln
        if schnellste and (schnellste[0] <= advice.PAYBACK_HOURS or schnellste[2].skill == urteil.skill):
            stunden, gold, einzeln = schnellste
            return (einzeln, f"saves {_gold(gold)}/h, cost back after {_gold(math.ceil(stunden))} h",
                    look.GOOD if stunden <= advice.PAYBACK_HOURS else look.FAIR)
        spart, ok = advice.saving(r, urteil.skill, self._eigene), taugt(urteil.skill)
        if not ok and (spart is None or spart[0] < 0.5):
            # Hier taugt er nicht. Vielleicht in einem anderen Beruf, dort aber nur,
            # wenn er wirklich mithält: "Platz in der Mannschaft" reicht nicht.
            zu_teuer = {s: advice.overpriced(r, s, self._eigene, self.idle_spin.value())
                        for s in r.skills if s.job in gesucht and s.rank >= gesucht[s.job]}
            for s, prozent in zu_teuer.items():
                if prozent is None and (text := taugt(s)):
                    return recruit_log.judge(r, self._gesehen, {s.job: 1}), text, look.FAIR
            if r.complete and None not in zu_teuer.values():
                return (urteil, f"don't hire, best \N{MINUS SIGN}{zu_teuer[urteil.skill]}%", look.SKIP)
        if spart is None:
            if urteil.good:
                return urteil, compared(urteil), look.GOOD
            # Kann es noch keiner, zählt, was Raulf sonst verlangt.
            halb = urteil.share is not None and urteil.share >= 0.5
            return urteil, ok or compared(urteil), look.FAIR if ok or halb else look.PLAIN
        if spart[0] >= 0.5:
            return urteil, f"saves {_gold(spart[0])}/h, but more risk", look.FAIR if ok else look.PLAIN
        if ok:
            return urteil, ok, look.FAIR
        if urteil.skill.job in TEAM:
            return urteil, "no better than your crew", look.PLAIN
        return urteil, f"no better than yours at {_gold(spart[1].wage)}/h", look.PLAIN

    def _schild(self, r: Recruit) -> tuple[str, str]:
        """Text und Stufe (§look): grün bei Raulf für einen, der Gold spart,
        dunkelgrün für einen, der taugt, falls man noch jemanden braucht, rot für
        einen, der in jedem Beruf viel teurer ist als die eigenen; grün bei den eigenen für einen, der arbeiten soll; rot für einen, der gehen
        kann. Entlassen wird bei Raulf (Tür-Knopf in der rechten Liste), an der
        Station steht es deshalb nur als Zusatz. Der gelesene Lohn steht
        immer da, daran sieht man, ob richtig gelesen wurde (Peter, 2026-12-27)."""
        if r.wage is None:
            return "the wage could not be read", look.PLAIN
        lohn = f"{_gold(r.wage)}/h"
        urteil = self._urteil(r)
        hier = (recruit_log.judge(r, self._gesehen, {self._station: 1})
                if self._station else None)
        if self._station and hier is None and r.complete:
            return (f"{lohn}<br>no rank in {self._station}"
                    + ("<br>" + look.note(look.BAD, "release at Raulf's") if self._entbehrlich(r)
                       else f"<br>best used for {_name(urteil.skill)}" if urteil else ""), look.PLAIN)
        if r.own and (hier or urteil):
            gemeint = hier or urteil
            text, ton = self._einsatz(r, gemeint.skill, kurz=not self._station)
            text = text.removeprefix("leave ")      # mit dem Symbol davor sonst zu breit
            weg = self._entbehrlich(r)
            if weg and not self._station:
                text, ton = "release: too costly", look.BAD
            zeilen = [f"<b>{_name(gemeint.skill)}</b> · {lohn}",
                      self._menge(r, gemeint.skill, gemeint.price), look.note(ton, text)]
            if weg and self._station:
                zeilen.append(look.note(look.BAD, "release at Raulf's"))
            elif (ton != look.GOOD and urteil and urteil.skill.job != gemeint.skill.job
                  and self._einsatz(r, urteil.skill)[1] == look.GOOD):
                zeilen.append(f"better used for {_name(urteil.skill)}")
            elif ton == look.WARN and gemeint.skill.job in TEAM:
                platz = advice.place(r, gemeint.skill, self._eigene)
                zeilen.append("six others are cheaper" if platz.position > advice.CREW_SIZE
                              else "better hire a replacement")
            return "<br>".join(filter(None, zeilen)), ton
        if angebot := self._angebot(r):
            gemeint, text, ton = angebot
            return (f"<b>{_name(gemeint.skill)}</b> · {lohn}<br>"
                    f"{self._menge(r, gemeint.skill, gemeint.price)}<br>{look.note(ton, text)}", ton)
        if not r.complete:
            return f"{lohn}<br>a job symbol could not be read", look.PLAIN
        return (f"{lohn}<br>" + ("none of the jobs you need" if r.own
                                 else "not what you are looking for"), look.PLAIN)

    # --- Anzeige ---------------------------------------------------------------- #

    def _zeigen(self) -> None:
        liga = self._league()
        self._gesehen = [r for name, r in recruit_log.load() if name == liga]
        stand = crew.load(self._account(), liga)
        self._eigene, self._alle_da = stand.workers, stand.complete
        # Eine Liste aus Covens mit den Arbeitern aus Standard zu vergleichen,
        # wäre falsch: Sie steht nur bei ihrer Liga.
        liste = self.recruits if liga == self._read_in else ()
        self.table.setRowCount(len(liste))
        for i, r in enumerate(liste):
            angebot = None if r.own else self._angebot(r)
            urteil = angebot[0] if angebot else self._urteil(r)
            ertrag = self._ertrag(r, urteil.skill) if urteil else None
            neben = angebot[1:] if angebot else self._einsatz(r, urteil.skill) if urteil else ("", look.PLAIN)
            if r.own and self._entbehrlich(r):
                neben = "too expensive, release", look.BAD
            texte = ("  ".join(look.with_symbol(s.job, _name(s).rpartition(" ")[2]) for s in r.skills), "yours" if r.own else _gold(r.cost),
                     _gold(r.wage),
                     look.with_symbol(urteil.skill.job, _name(urteil.skill)) if urteil else "",
                     f"{_gold(ertrag.per_hour)} {ertrag.what}" if ertrag and ertrag.what else "",
                     _gold(ertrag.per_thousand(r.wage)) if ertrag and ertrag.what else "",
                     f"{ertrag.per_gold(r.wage):.0f}" if ertrag else "",
                     _gold(urteil.price) if urteil else "",
                     compared(urteil) if urteil else self._schild(r)[0].split("<br>")[-1],
                     look.verdict(neben[1], neben[0]))
            for col, text in enumerate(texte):
                self._zelle(self.table, i, col, text, rechts=col in (1, 2, 4, 5, 6, 7),
                            fett=neben[1] == look.GOOD, ton=neben[1] if col == len(texte) - 1 else "")
            self.table.item(i, 0).setToolTip("\n".join(map(_name, r.skills)))
        for i, job in enumerate(JOBS):
            preise = recruit_log.prices(self._gesehen, job)
            texte = (look.with_symbol(job), str(len(preise)), _gold(preise[0]) if preise else "",
                     _gold(statistics.median(preise)) if preise else "")
            for col, text in enumerate(texte):
                self._zelle(self.seen_table, i, col, text, rechts=col > 0)

        for tabelle in (self.table, self.seen_table):
            tabelle.resizeColumnsToContents()
            for col in range(tabelle.columnCount() - 1):    # samt Fettschrift und Innenabstand
                tabelle.setColumnWidth(col, tabelle.columnWidth(col) + 20)

    @staticmethod
    def _zelle(tabelle: QTableWidget, zeile: int, col: int, text: str, rechts: bool,
               fett: bool = False, ton: str = look.PLAIN) -> None:
        zelle = QTableWidgetItem(text)
        if ton:
            zelle.setForeground(QBrush(QColor(tone_color(
                tabelle, look.table_tone(ton)))))
        zelle.setTextAlignment((Qt.AlignmentFlag.AlignRight if rechts else Qt.AlignmentFlag.AlignLeft)
                               | Qt.AlignmentFlag.AlignVCenter)
        if fett:
            schrift = zelle.font()
            schrift.setBold(True)
            zelle.setFont(schrift)
        tabelle.setItem(zeile, col, zelle)

    def refresh(self) -> None:
        self._zeigen()
