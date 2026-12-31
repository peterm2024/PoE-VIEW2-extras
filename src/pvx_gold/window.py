"""Das Fenster: Stand, Veränderung und der Verlauf über die Season."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timedelta

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QCheckBox, QComboBox, QDialog, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from poe_view.extras import api
from poe_view.extras.api import KeyCombo, Tile, TileRow
from pvx_gold import game_keys, gold_log
from pvx_gold.gold_log import Reading, Span
from pvx_gold.graph import GoldGraph, ago, day, when
from pvx_gold.live import INVENTORY, KEY, GoldListener, extra_key

_PLAYING = "playing"            # Auswahl: die Liga, in der gespielt wird
_WOCHE = timedelta(days=7)
_NEU_MS = 30_000                # so oft rücken Löhne und "now" nach, solange es offen ist


def _work(r: Reading, jetzt: datetime) -> Tile:
    """Der Lohn und wie lange noch, so wie es neben der Kasse stand."""
    leer = r.dry
    if r.done_at is not None and r.done_at <= jetzt:
        return Tile("Empty" if leer else "Done",
                    f"{'treasury' if leer else 'all work complete'} since {when(r.done_at, jetzt)}",
                    tone="warn" if leer else "",
                    tip="Worked out from the last look at the Kingsmarch map.\nOpen it again to see how it really is")
    ende = "" if r.done_at is None else (
        f", {'treasury empty' if leer else 'work complete'} {when(r.done_at, jetzt)}")
    return Tile(f"{r.wage:,}/h", f"wages{ende}", tone="warn" if leer else "",
                tip="As it was on the Kingsmarch map. Workers who are finished cost nothing,\n"
                    "so it gets less and less until then")


def tiles(readings: list[Reading], jetzt: datetime | None = None) -> list[Tile]:
    """``jetzt`` nur für die laufende Season: Dann zählen die Löhne seither mit."""
    if not readings:
        return []
    letzte = readings[-1]
    kasse, heute = letzte.town is not None, jetzt or datetime.min
    rest = gold_log.town_at(letzte, jetzt) if jetzt and kasse else letzte.town or 0
    ca = kasse and (letzte.guess or rest != letzte.town)
    kacheln = [Tile(f"{'≈' if ca else ''}{letzte.gold + rest:,}",
                    "all your gold now" if ca and jetzt else
                    f"{'all your ' if kasse else ''}gold on {day(letzte.at)}, {letzte.at:%H:%M}")]
    if kasse:
        gelesen = when(letzte.town_at, heute)
        kacheln += [
            Tile(f"{letzte.gold:,}", f"in your inventory, {when(letzte.gold_at, heute)}",
                 tip="As of the time below. Open your inventory to read it again"),
            Tile(f"≈{rest:,}", "in Kingsmarch now" if jetzt else "in Kingsmarch",
                 tip=f"From your look at the map at {gelesen}, minus the wages since then") if ca else
            Tile(f"{letzte.town:,}", f"in Kingsmarch, {gelesen}",
                 tip="Wages come out of it while your workers work, so it may be less by now")]
        if jetzt and letzte.wage:
            kacheln.append(_work(letzte, jetzt))
    seit = gold_log.change(readings, timedelta(0))
    woche = gold_log.change(readings, _WOCHE)
    if seit is not None:
        kacheln.append(Tile(f"{seit[0]:+,}", f"since the last reading, {ago(seit[1])} before",
                            tip="What you earned minus what you spent"))
    if woche is not None and woche != seit:
        kacheln.append(Tile(f"{woche[0]:+,}", f"in {ago(woche[1])}",
                            tip="What you earned minus what you spent, over at least a week\n"
                                "or since your first reading"))
    spitze = max(readings, key=lambda r: r.total)
    if spitze.total > letzte.total:
        kacheln.append(Tile(f"{spitze.total:,}", f"your highest, {day(spitze.at)}"))
    return kacheln


class GoldWindow(QDialog):
    def __init__(self, listener: GoldListener, account: Callable[[], str],
                 league: Callable[[], str], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._listener, self._account, self._league = listener, account, league
        self.setWindowTitle("Gold")
        self.setWindowFlags(self.windowFlags() | Qt.WindowType.WindowMaximizeButtonHint
                            | Qt.WindowType.WindowMinimizeButtonHint)
        api.show_in_taskbar(self)

        self.league_combo = QComboBox()
        self.league_combo.setToolTip("The first entry is the league you are playing in")
        self.league_combo.currentIndexChanged.connect(lambda _i: self._zeigen())
        self.season_label = QLabel()
        self.season_label.setEnabled(False)
        kopf = QHBoxLayout()
        kopf.addWidget(QLabel("League:"))
        kopf.addWidget(self.league_combo)
        kopf.addSpacing(12)
        kopf.addWidget(self.season_label, 1)
        zoom = QLabel("Wheel zooms, drag moves, double-click shows the whole season")
        zoom.setEnabled(False)
        kopf.addWidget(zoom)
        self.tiles = TileRow()
        reihe = QHBoxLayout()
        reihe.addWidget(self.tiles)
        reihe.addStretch(1)
        self.graph = GoldGraph()
        self.inventory_box = QCheckBox("Read my gold when I open the inventory or the Kingsmarch map")
        self.inventory_box.setToolTip(
            "Each press of your inventory key or of the key for the Kingsmarch map takes one\n"
            "picture of the game, less than a second later. So does a click on ADD or REMOVE\n"
            "on that map. Only gold, wages and the time beside them are read, on this PC; the\n"
            "picture is never kept or sent anywhere. Works while PoE-VIEW2 is running, this window can stay closed.\n"
            "The keys come from the game's own settings, and the game sees them as always.")
        self.inventory_box.setChecked(api.switch_on(INVENTORY))
        self.inventory_box.toggled.connect(self._gewaehlt)
        self.key_combo = KeyCombo(extra_key())
        self.key_combo.setToolTip(
            "Not needed as long as your inventory key works. This key reads the gold too, for\n"
            "example when the inventory opened by itself together with your stash.\n"
            "The game still sees it, so choose one that does nothing there.")
        self.key_combo.key_changed.connect(self._gewaehlt)
        self.note = QLabel()
        unten = QHBoxLayout()
        unten.addWidget(self.inventory_box)
        unten.addSpacing(12)
        unten.addWidget(QLabel("Extra key:"))
        unten.addWidget(self.key_combo)
        unten.addSpacing(8)
        unten.addWidget(self.note, 1)
        aufbau = QVBoxLayout(self)
        aufbau.addLayout(kopf)
        aufbau.addLayout(reihe)
        aufbau.addWidget(self.graph, 1)
        aufbau.addLayout(unten)
        self.resize(980, 520)
        self.refresh()
        self._uhr = QTimer(self, interval=_NEU_MS)
        self._uhr.timeout.connect(lambda: self.isVisible() and self.refresh())
        self._uhr.start()
        api.remember_window(self, "extras/gold")

    def _gewaehlt(self, _was) -> None:
        api.settings().setValue(INVENTORY.key, "true" if self.inventory_box.isChecked() else "false")
        api.settings().setValue(KEY, self.key_combo.key())
        self._listener.settings_changed()
        self.refresh()

    def _anleitung(self) -> str:
        """Was im leeren Graphen steht."""
        code, eigene = self._listener.inventory.code(), self.key_combo.key()
        wege = []
        if self.inventory_box.isChecked() and code:
            wege.append(f"Open your inventory in the game with {game_keys.name(code)}.")
        if eigene:
            wege.append(f"With your inventory open, press {api.key_label(eigene)}.")
        if not wege:
            return ("PoE-VIEW2 did not find your inventory key in the game's settings.\n"
                    "Choose an extra key below." if self.inventory_box.isChecked() else
                    "Reading is switched off. Tick the box below or choose an extra key.")
        return "\n".join([*wege, "Every time adds a point."])

    def refresh(self) -> None:
        """Nach jeder Ablesung und jedem Zonenwechsel."""
        self._jetzt, self._seasons = datetime.now(), api.load_seasons()
        self._alle: dict[tuple[str, Span], list[Reading]] = {}
        spielt = self._league() or api.UNKNOWN_LEAGUE
        gelesen = gold_log.load(self._account())
        for liga, ablesungen in gelesen.items():
            for r in ablesungen:
                span = gold_log.span_at(r.at, self._seasons, self._jetzt, ablesungen[0].at)
                self._alle.setdefault((liga, span), []).append(r)
        erste = gelesen[spielt][0].at if spielt in gelesen else None
        self._spielt = (spielt, gold_log.span_at(self._jetzt, self._seasons, self._jetzt, erste))
        uebrige = sorted((k for k in self._alle if k != self._spielt),
                         key=lambda k: self._alle[k][-1].at, reverse=True)
        eintraege = [(f"{gold_log.title(*self._spielt)} (playing now)", _PLAYING),
                     *((gold_log.title(liga, span), (liga, span.start.isoformat()))
                       for liga, span in uebrige)]
        box = self.league_combo
        if [(box.itemText(i), box.itemData(i)) for i in range(box.count())] != eintraege:
            gewaehlt = box.currentData()
            box.blockSignals(True)
            box.clear()
            for text, daten in eintraege:
                box.addItem(text, daten)
            stellen = [i for i, (_t, daten) in enumerate(eintraege) if daten == gewaehlt]
            box.setCurrentIndex(stellen[0] if stellen else 0)
            box.blockSignals(False)
        self.note.setText(self._listener.note)
        self._zeigen()

    def _zeigen(self) -> None:
        daten = self.league_combo.currentData()
        auswahl = self._spielt if daten in (None, _PLAYING) else next(
            k for k in self._alle if (k[0], k[1].start.isoformat()) == tuple(daten))
        ablesungen, span = self._alle.get(auswahl, []), auswahl[1]
        laeuft = span.start <= self._jetzt < span.end
        self.tiles.show_tiles(tiles(ablesungen, self._jetzt if laeuft else None))
        self.season_label.setText(
            f"{day(span.start)} – {day(span.end)}" + (" (end is a guess)" if span.expected else ""))
        self.graph.show_readings(
            ablesungen, span, self._jetzt, gold_log.title(*auswahl), self._anleitung())
