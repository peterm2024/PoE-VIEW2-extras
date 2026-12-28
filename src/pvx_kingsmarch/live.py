"""Hört im Hintergrund mit, wann der Spieler Kingsmarch betritt und verlässt
und was dabei im Inventar ankommt (§4.94). Läuft auch ohne offenes Fenster:
Wer erst nach dem Abholen nachsieht, findet das Ergebnis trotzdem."""

from __future__ import annotations

import time
from collections.abc import Callable

from PySide6.QtCore import QTimer

from poe_view.extras.api import ExtraContext, ExtraListener, ItemsUpdate, ZoneChange, is_rest_area
from pvx_kingsmarch.clock import ShipClock
from pvx_kingsmarch.visit import Visit

# PoE-VIEW2 holt für ein Modul höchstens alle 20 s etwas.
RETRY_MS = 21_000


class KingsmarchListener(ExtraListener):
    def __init__(self, changed: Callable[[], None], ship_back: Callable[[], None] = lambda: None) -> None:
        self.visit = Visit()
        self.clock = ShipClock(ship_back)
        self._changed = changed

    def zone_changed(self, context: ExtraContext, zone: ZoneChange) -> None:
        self.clock.watch(context)
        war = self.visit.here or self.visit.waiting
        self.visit.zone(zone.area_id, is_rest_area(zone.area_id, zone.level), time.monotonic())
        if self.visit.here or self.visit.waiting:
            self._bitten(context)
        if war or self.visit.here:
            self._changed()

    def _bitten(self, context: ExtraContext, noch_einmal: bool = True) -> None:
        if not context.request_items() and noch_einmal:
            QTimer.singleShot(RETRY_MS, lambda: (self.visit.waiting or self.visit.needs_start)
                              and self._bitten(context, False))

    def items_updated(self, context: ExtraContext, update: ItemsUpdate) -> None:
        # Was vorher in einem Fach lag, ist keine Belohnung. Alle Fächer
        # durchzugehen lohnt nur, wenn gleich verglichen wird.
        truhe = [o.item.id for o in context.league_items(update.league)
                 if o.stash_type is not None and o.item.id] if self.visit.waiting else []
        preise = context.price_index(update.league) if self.visit.waiting else None
        if self.visit.items(update.character, update.league, update.items, truhe, time.monotonic(),
                            preise.price_for if preise is not None else lambda item: None):
            self._changed()
