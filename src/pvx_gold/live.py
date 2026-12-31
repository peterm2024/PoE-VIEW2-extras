"""Liest das Gold, wenn man das Inventar öffnet (ARCHITEKTUR §4.103).

Peter, 2026-12-30: "Können wir das nicht abfangen? Beim Inventar öffnen einen
Screen-Capture machen?" Es läuft, solange das Modul an ist, auch ohne sein
Fenster. Ein Druck ist höchstens ein Bild (GGG: "once per manual key press"),
und im Spiel erscheint nichts. Beim Schließen steht kein Gold da, dann
passiert nichts.

Die Taste der Kingsmarch-Karte liest ebenso die Kasse der Stadt (Peter,
2026-12-31: "beim Drücken der Kingsmarch-Karten-Taste ('v') kurz danach die Werte
lesen"). Danach zählt auch ein Klick auf "ADD" oder "REMOVE", sonst wäre der eben
gelesene Stand gleich wieder falsch. Abheben sind zwei Klicks, rechts und dann links.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from datetime import datetime

from PySide6.QtCore import QRect, QTimer

from poe_view.extras import api
from pvx_gold import game_keys, gold_log
from pvx_gold.game_keys import LEFT_BUTTON, GameKey, Press
from pvx_gold.reading import ROWS, TOWN_CONFIRM, TOWN_REMOVE, read_gold, read_left, read_town, read_wage

log = logging.getLogger(__name__)

INVENTORY = api.ExtraSwitch("extras/gold/inventory", "", True)
KEY = "extras/gold/extra_key"
_TAKT_MS = 30
_AUFGEHEN_MS = 500          # so lange darf das Inventar brauchen, bis es dasteht
_KARTE_MS = 800             # die Karte und das Umlagern dort


def extra_key() -> str:
    return str(api.settings().value(KEY, ""))


class GoldListener(api.ExtraListener):
    def __init__(self, changed: Callable[[], None] = lambda: None) -> None:
        self._changed = changed
        self._kontext: api.ExtraContext | None = None
        self._takt: QTimer | None = None            # erst mit laufendem Programm
        self._gleich: QTimer | None = None
        self._karte: QTimer | None = None
        self.inventory = GameKey(game_keys.INVENTORY_LINE)
        self.town = GameKey(game_keys.TOWN_LINE)
        self._inventar, self._eigene, self._stadt, self._klick = Press(), Press(), Press(), Press()
        self._rechts = False        # zuletzt "REMOVE": Der nächste Klick links hebt ab
        self._offen = 0.0           # Karte eben gelesen: Zeilen des Bildes durch ROWS
        self._geklickt = self._abgehoben = False
        self._an, self._taste = True, None
        self._geklappt = False
        self.note = ""                              # steht im Fenster

    # --- Laufen ------------------------------------------------------------ #

    def started(self, context: api.ExtraContext) -> None:
        self.watch(context)

    def switched(self, context: api.ExtraContext) -> None:
        self.watch(context)             # eben wieder eingeschaltet

    def zone_changed(self, context: api.ExtraContext, zone: api.ZoneChange) -> None:
        self._offen = 0.0
        self._changed()                 # vielleicht eine andere Liga

    def watch(self, context: api.ExtraContext) -> None:
        self._kontext = context
        self.settings_changed()
        if self._takt is None:
            self._takt, self._gleich, self._karte = QTimer(), QTimer(), QTimer()
            self._takt.setInterval(_TAKT_MS)
            self._takt.timeout.connect(self.check)
            self._gleich.setSingleShot(True)
            self._gleich.setInterval(_AUFGEHEN_MS)
            self._gleich.timeout.connect(self.read_inventory)
            self._karte.setSingleShot(True)
            self._karte.setInterval(_KARTE_MS)
            self._karte.timeout.connect(self.read_map)
        if not self._takt.isActive():
            self._takt.start()

    def stop(self) -> None:
        if self._takt is not None:
            self._takt.stop()
            self._gleich.stop()
            self._karte.stop()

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
        self._karte_pruefen()
        if self._taste is None or not self._gilt(self._taste[1]):
            self._eigene.forget()
        elif self._eigene.happened(self._taste[1], self._taste[0]):
            self.read_now()

    def _karte_pruefen(self) -> None:
        code = self.town.code() if self._an else 0
        if not code or not self._gilt(code):
            self._stadt.forget()
        elif self._stadt.happened(code):
            self._geklickt = self._abgehoben = self._rechts = False
            self._karte.start()
        if not self._offen or not self._an or not self._gilt(LEFT_BUTTON):
            self._klick.forget()
        elif self._klick.happened(LEFT_BUTTON):
            links, rechts = self._auf(TOWN_CONFIRM), self._auf(TOWN_REMOVE)
            if links or rechts:
                self._geklickt, self._abgehoben, self._rechts = True, links and self._rechts, rechts
                self._karte.start()

    def _auf(self, knopf: QRect) -> bool:
        maus, k = api.cursor_in_game(), self._offen
        return maus is not None and knopf.contains(round(maus.x() / k), round(maus.y() / k))

    # --- Lesen ------------------------------------------------------------- #

    def read_inventory(self) -> None:
        if self._gilt(self.inventory.code()) and not self._lesen() and not self._geklappt:
            self._sagen(f"{datetime.now():%H:%M}: inventory key pressed, no gold seen. "
                        "That is normal when you close it.")

    def read_map(self) -> None:
        """Beim Schließen der Karte ist nichts zu sehen, dann bleibt es still."""
        self._offen = 0.0
        if self._gilt(LEFT_BUTTON if self._geklickt else self.town.code()):
            self._lesen(self._abgehoben)

    def read_now(self) -> None:
        """Die eigene Taste: Wer sie drückt, will wissen, wenn nichts da war."""
        if not self._lesen():
            self._sagen(f"{datetime.now():%H:%M}: no gold found. Is your inventory or the "
                        "Kingsmarch map open?")

    def _lesen(self, abgehoben: bool = False) -> bool:
        """Ein Bild. Ob Gold darauf stand, im Inventar oder in der Kasse."""
        bild = api.grab_game_window()
        gold, stadt = (read_gold(bild), read_town(bild)) if bild is not None else (None, None)
        # Am 2026-12-31 fehlte eine Ablesung, und nichts sagte, ob der Druck oder das Lesen ausblieb.
        log.info("Gold: gelesen Inventar %s, Kasse %s%s", gold, stadt, "" if bild is not None else ", kein Bild")
        if gold is None and stadt is None:
            return False
        if gold is not None:
            self._geklappt = True
        if stadt is not None:
            self._offen = bild.height() / ROWS
        was = " and ".join([*([f"{gold:,} gold"] if gold is not None else []),
                            *([f"{stadt:,} gold in Kingsmarch"] if stadt is not None else [])])
        jetzt, konto = datetime.now(), self._kontext.account_name()
        liga = self._kontext.current_league()
        if not konto or not liga:
            self._sagen(f"{was} read but not saved, PoE-VIEW2 does not know your league yet.")
            return True
        if abgehoben and gold is None:
            gold = gold_log.moved(konto, liga, stadt)
        arbeit = () if stadt is None else (read_wage(bild), *(read_left(bild) or ()))
        gut = gold_log.add(konto, liga, gold_log.Entry(jetzt, gold, stadt, *arbeit))
        self._sagen(f"{jetzt:%H:%M}: {was} read" if gut else f"{was} read but not saved, see the log file.")
        return True

    def _sagen(self, text: str) -> None:
        self.note = text
        self._changed()
