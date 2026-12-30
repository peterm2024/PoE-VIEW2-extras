"""Liest das Gold, wenn man das Inventar öffnet (ARCHITEKTUR §4.103).

Peter, 2026-12-30: "Können wir das nicht abfangen? Beim Inventar öffnen einen
Screen-Capture machen?" Es läuft, solange das Modul an ist, auch ohne sein
Fenster. Ein Druck ist höchstens ein Bild (GGG: "once per manual key press"),
und im Spiel erscheint nichts. Beim Schließen steht kein Gold da, dann
passiert nichts.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from datetime import datetime

from PySide6.QtCore import QTimer

from poe_view.extras import api
from pvx_gold import game_keys, gold_log
from pvx_gold.game_keys import InventoryKey, Press
from pvx_gold.reading import read_gold

log = logging.getLogger(__name__)

INVENTORY = api.ExtraSwitch("extras/gold/inventory", "", True)
KEY = "extras/gold/extra_key"
_TAKT_MS = 30
_AUFGEHEN_MS = 500          # so lange darf das Inventar brauchen, bis es dasteht


def extra_key() -> str:
    return str(api.settings().value(KEY, ""))


class GoldListener(api.ExtraListener):
    def __init__(self, changed: Callable[[], None] = lambda: None) -> None:
        self._changed = changed
        self._kontext: api.ExtraContext | None = None
        self._takt: QTimer | None = None            # erst mit laufendem Programm
        self._gleich: QTimer | None = None
        self.inventory = InventoryKey()
        self._inventar, self._eigene = Press(), Press()
        self._an, self._taste = True, None
        self._geklappt = False
        self.note = ""                              # steht im Fenster

    # --- Laufen ------------------------------------------------------------ #

    def started(self, context: api.ExtraContext) -> None:
        self.watch(context)

    def switched(self, context: api.ExtraContext) -> None:
        self.watch(context)             # eben wieder eingeschaltet

    def zone_changed(self, context: api.ExtraContext, zone: api.ZoneChange) -> None:
        self._changed()                 # vielleicht eine andere Liga

    def watch(self, context: api.ExtraContext) -> None:
        self._kontext = context
        self.settings_changed()
        if self._takt is None:
            self._takt, self._gleich = QTimer(), QTimer()
            self._takt.setInterval(_TAKT_MS)
            self._takt.timeout.connect(self.check)
            self._gleich.setSingleShot(True)
            self._gleich.setInterval(_AUFGEHEN_MS)
            self._gleich.timeout.connect(self.read_inventory)
        if not self._takt.isActive():
            self._takt.start()

    def stop(self) -> None:
        if self._takt is not None:
            self._takt.stop()
            self._gleich.stop()

    def settings_changed(self) -> None:
        self._an, name = api.switch_on(INVENTORY), extra_key()
        self._taste = api.virtual_key(name) if name else None

    # --- Tasten ------------------------------------------------------------ #

    def _gilt(self, code: int) -> bool:
        """Ob das Spiel diese Taste gerade bekommt. Maustasten nimmt es schon, wenn
        der Zeiger darüber steht, auch ohne das aktive Fenster zu sein (Peter,
        2026-12-30: "ich konnte das Inventar trotzdem per Mausklick öffnen")."""
        return api.game_is_foreground() or code in game_keys.MOUSE and game_keys.game_under_cursor()

    def check(self) -> None:
        code = self.inventory.code() if self._an else 0
        if not code or not self._gilt(code):
            self._inventar.forget()
        elif self._inventar.happened(code):
            self._gleich.start()
        if self._taste is None or not self._gilt(self._taste[1]):
            self._eigene.forget()
        elif self._eigene.happened(self._taste[1], self._taste[0]):
            self.read_now()

    # --- Lesen ------------------------------------------------------------- #

    def read_inventory(self) -> None:
        if self._gilt(self.inventory.code()) and not self._lesen() and not self._geklappt:
            self._sagen(f"{datetime.now():%H:%M}: inventory key pressed, no gold seen. "
                        "That is normal when you close it.")

    def read_now(self) -> None:
        """Die eigene Taste: Wer sie drückt, will wissen, wenn nichts da war."""
        if not self._lesen():
            self._sagen(f"{datetime.now():%H:%M}: no gold found. Is your inventory open?")

    def _lesen(self) -> bool:
        """Ein Bild. Ob Gold darauf stand."""
        bild = api.grab_game_window()
        gold = read_gold(bild) if bild is not None else None
        if gold is None:
            return False
        self._geklappt = True
        jetzt, konto = datetime.now(), self._kontext.account_name()
        liga = self._kontext.current_league()
        if not konto or not liga:
            self._sagen(f"{gold:,} gold read but not saved, PoE-VIEW2 does not know your league yet.")
            return True
        gut = gold_log.add(konto, liga, gold_log.Reading(jetzt, gold))
        self._sagen(f"{jetzt:%H:%M}: {gold:,} gold read" if gut else
                    f"{gold:,} gold read but not saved, see the log file.")
        return True

    def _sagen(self, text: str) -> None:
        self.note = text
        self._changed()
