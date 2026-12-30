"""Das Fenster: Stand, Veränderung und der Verlauf über die Season."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timedelta

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QComboBox, QDialog, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from poe_view.extras import api
from poe_view.extras.api import KeyCombo, Tile, TileRow
from pvx_gold import gold_log
from pvx_gold.gold_log import Reading, Span
from pvx_gold.graph import GoldGraph, ago, day
from pvx_gold.live import GoldListener, key

_PLAYING = "playing"            # Auswahl: die Liga, in der gespielt wird
_WOCHE = timedelta(days=7)


def tiles(readings: list[Reading]) -> list[Tile]:
    if not readings:
        return []
    letzte = readings[-1]
    kacheln = [Tile(f"{letzte.gold:,}", f"gold on {day(letzte.at)}, {letzte.at:%H:%M}")]
    seit = gold_log.change(readings, timedelta(0))
    woche = gold_log.change(readings, _WOCHE)
    if seit is not None:
        kacheln.append(Tile(f"{seit[0]:+,}", f"since the last reading, {ago(seit[1])} before",
                            tip="What you earned minus what you spent"))
    if woche is not None and woche != seit:
        kacheln.append(Tile(f"{woche[0]:+,}", f"in {ago(woche[1])}",
                            tip="What you earned minus what you spent, over at least a week\n"
                                "or since your first reading"))
    spitze = max(readings, key=lambda r: r.gold)
    if spitze.gold > letzte.gold:
        kacheln.append(Tile(f"{spitze.gold:,}", f"your highest, {day(spitze.at)}"))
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
        self.tiles = TileRow()
        reihe = QHBoxLayout()
        reihe.addWidget(self.tiles)
        reihe.addStretch(1)
        self.graph = GoldGraph()
        self.key_combo = KeyCombo(key())
        self.key_combo.setToolTip(
            "Works while Path of Exile is in front, this window can stay closed; the game\n"
            "does not see the key then. It may be the same one as for Delve and Kingsmarch.\n"
            "One press takes one picture. It is never kept or sent anywhere.")
        self.key_combo.key_changed.connect(self._taste_neu)
        self.note = QLabel()
        unten = QHBoxLayout()
        unten.addWidget(QLabel("Key:"))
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
        api.remember_window(self, "extras/gold")

    def _taste_neu(self, name: str) -> None:
        self._listener.set_key(name)
        self.refresh()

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
        self.tiles.show_tiles(tiles(ablesungen))
        self.season_label.setText(
            f"{day(span.start)} – {day(span.end)}" + (" (end is a guess)" if span.expected else ""))
        taste = self.key_combo.key()
        self.graph.show_readings(
            ablesungen, span, self._jetzt, gold_log.title(*auswahl),
            f"Open your inventory in the game and press {api.key_label(taste)}.\n"
            "Every press adds a point." if taste else "Choose a key below first.")
