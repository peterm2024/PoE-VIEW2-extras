"""Was Delve auch ohne offenes Fenster tut: den XP-Zuwachs mitschreiben — er
kommt nur von der API und lässt sich nicht nachholen — und an die Ring-Taste
erinnern (§reminder). Alles andere liest das Fenster später aus der
Client.txt."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime

from poe_view.extras.api import DELVE_SERIES, ExtraContext, ExtraListener, XpGain, ZoneChange
from pvx_delve import trips
from pvx_delve.reminder import Reminding

# So viel der Kampfzeit muss Delve sein, damit ein Zuwachs dazu zählt.
_MIN_SHARE = 0.95


class DelveListener(ExtraListener):
    def __init__(self, window: Callable[[], object | None], reminding: Reminding) -> None:
        self._window, self._reminding = window, reminding

    def _refresh(self) -> None:
        fenster = self._window()
        if fenster is not None and fenster.isVisible():
            fenster.refresh()

    def zone_changed(self, context: ExtraContext, zone: ZoneChange) -> None:
        self._reminding.zone_changed(context, zone)
        self._refresh()

    def switched(self, context: ExtraContext) -> None:
        self._reminding.switched()

    def level_up(self, context: ExtraContext) -> None:
        self._refresh()

    def kills_reported(self, context: ExtraContext, total: int, at: datetime) -> None:
        if (fenster := self._window()) is not None:
            fenster.kills_answered()
        self._refresh()

    def counts_kills(self, series: str) -> bool:
        fenster = self._window()
        return series == DELVE_SERIES and fenster is not None and fenster.counts_kills()

    def xp_gained(self, context: ExtraContext, gain: XpGain) -> None:
        """Lag eine Map dazwischen, ist der Zuwachs nicht teilbar und fällt
        weg, außer sie war nur ein Abstecher (``_MIN_SHARE``): Am 2026-12-20
        kosteten elf Sekunden Crystal Ore sonst 17,1 Mio. aus zehn Minuten
        Mine. Anders als bei der Zonen-Tabelle zählen Abschnitte mit Tod und
        Verlust: Rohdaten."""
        mine = [zone for zone in gain.zones if trips.is_delve(zone[1])]
        gesamt = sum(zone[3] for zone in gain.zones)
        if (not mine or gain.seconds <= 0
                or sum(zone[3] for zone in mine) < gesamt * _MIN_SHARE):
            return
        trips.add_xp(context.account_name(), trips.XpGain(
            datetime.now().replace(microsecond=0), gain.gain, gain.seconds,
            max(zone[2] for zone in mine), gain.level, gain.character))
        self._refresh()
