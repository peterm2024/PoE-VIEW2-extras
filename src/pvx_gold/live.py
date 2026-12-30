"""Die Taste (ARCHITEKTUR §4.103): läuft, solange das Modul an ist, auch ohne
sein Fenster. Ein Druck ist ein Bild, und im Spiel erscheint nichts.

Ab Werk ist es dieselbe Taste wie bei Delve, Kingsmarch und den Karten,
Windows gibt sie aber nur einmal her. Gold ist der Letzte in der Reihe:

- In der Mine gehört sie dem Ring. Der meldet sich nicht über ``wants_key``,
  er nimmt sie, wenn sonst niemand will.
- Will sie jemand anderes, lässt Gold sie los. Kingsmarch reicht ein Bild,
  mit dem es nichts anfangen kann, weiter (``picture_taken``).
- Überall sonst will Gold sie, und der Ring gibt sie her.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from datetime import datetime

from PySide6.QtCore import QTimer
from PySide6.QtGui import QImage

from poe_view.extras import api
from pvx_gold import gold_log
from pvx_gold.reading import read_gold

log = logging.getLogger(__name__)

KEY = "extras/gold/key"
_HOTKEY_ID = 0xD34          # 0xD31 Delve, 0xD32 Kingsmarch, 0xD33 Karten
_TAKT_MS = 300
# Bis dahin gibt der andere sie her; danach hat sie ein fremdes Programm.
_GEDULD = 10
_MINE = "delve_main"


def key() -> str:
    return str(api.settings().value(KEY, api.LEFT_OF_ONE))


class GoldListener(api.ExtraListener):
    def __init__(self, changed: Callable[[], None] = lambda: None) -> None:
        self._changed = changed
        self._kontext: api.ExtraContext | None = None
        self._timer: QTimer | None = None           # erst mit laufendem Programm
        self._hotkey: api.GlobalHotkey | None = None
        self._taste = ""
        self._gescheitert = 0
        self._frage_laeuft = False
        self.note = ""                              # steht im Fenster

    # --- Ereignisse: Jedes sagt, dass das Programm läuft ------------------- #

    def zone_changed(self, context: api.ExtraContext, zone: api.ZoneChange) -> None:
        self.watch(context)
        self._changed()             # vielleicht eine andere Liga

    def items_updated(self, context: api.ExtraContext, update: api.ItemsUpdate) -> None:
        self.watch(context)

    def log_lines(self, context: api.ExtraContext, lines: list[str]) -> None:
        self.watch(context)

    def switched(self, context: api.ExtraContext) -> None:
        self.watch(context)

    def picture_taken(self, picture: QImage) -> bool:
        return self._eintragen(picture)

    # --- Taste ------------------------------------------------------------- #

    def watch(self, context: api.ExtraContext) -> None:
        self._kontext = context
        if self._timer is None:
            self._taste = key()
            self._hotkey = api.GlobalHotkey(self.pressed, _HOTKEY_ID)
            self._timer = QTimer()
            self._timer.setInterval(_TAKT_MS)
            self._timer.timeout.connect(self.check)
        if not self._timer.isActive():
            self._timer.start()

    def stop(self) -> None:
        if self._timer is not None:
            self._timer.stop()
            self._hotkey.unregister()

    def set_key(self, name: str) -> None:
        api.settings().setValue(KEY, name)
        self._taste, self._gescheitert, self.note = name, 0, ""
        if self._hotkey is not None:
            self._hotkey.unregister()

    def wants_key(self) -> bool:
        """Auch die Antwort an die anderen Module (``Extra.wants_key``)."""
        if (self._frage_laeuft or not self._taste or self._timer is None
                or not self._timer.isActive() or not api.game_is_foreground()
                or self._kontext.current_area().lower() == _MINE):
            return False
        self._frage_laeuft = True           # sonst fragte die Frage uns selbst
        try:
            return not api.key_wanted()
        finally:
            self._frage_laeuft = False

    def check(self) -> None:
        if not self.wants_key():
            self._gescheitert = 0
            self._hotkey.unregister()
        elif not self._hotkey.active:
            if self._hotkey.register(self._taste):
                self._gescheitert = 0
                return
            self._gescheitert += 1
            if self._gescheitert == _GEDULD:
                self._sagen(f"{api.key_label(self._taste)} is already used by another program.")

    # --- Lesen ------------------------------------------------------------- #

    def pressed(self) -> None:
        bild = api.grab_game_window()
        if bild is None or not self._eintragen(bild):
            self._sagen(f"{datetime.now():%H:%M}: no gold found. Is your inventory open?")

    def _eintragen(self, bild: QImage) -> bool:
        """Ob Gold auf dem Bild stand."""
        gold = read_gold(bild)
        if gold is None or self._kontext is None:
            return False
        jetzt = datetime.now()
        liga = self._kontext.current_league() or api.UNKNOWN_LEAGUE
        gut = gold_log.add(self._kontext.account_name(), liga, gold_log.Reading(jetzt, gold))
        log.info("Gold: %s gelesen", gold)
        self._sagen(f"{jetzt:%H:%M}: {gold:,} gold read" if gut else
                    f"{gold:,} gold read but not saved, see the log file.")
        return True

    def _sagen(self, text: str) -> None:
        self.note = text
        self._changed()
