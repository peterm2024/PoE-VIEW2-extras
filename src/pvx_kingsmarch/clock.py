"""Sagt Bescheid, wenn ein Schiff zurück ist (§4.99), auch ohne offenes
Fenster: ein Gong, eine Zeile in der Statusleiste und, wenn das Spiel vorn
ist, ein Schild darin. Es liest nur das Logbuch, nie den Bildschirm."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timedelta

from PySide6.QtCore import QRect, QTimer

from poe_view.extras import api
from pvx_kingsmarch import look, shipping, shipping_log

KEY = "extras/kingsmarch/ship_reminder"
CHECK_MS = 20_000
NOTE_MS = 10_000
_LAUT = timedelta(minutes=10)       # länger her, etwa beim Start: nur die Statusleiste


def is_on() -> bool:
    return str(api.settings().value(KEY, "true")).lower() in ("true", "1")


def set_on(an: bool) -> None:
    api.settings().setValue(KEY, "true" if an else "false")


class ShipClock:
    def __init__(self, changed: Callable[[], None] = lambda: None) -> None:
        self._changed = changed
        self._kontext: api.ExtraContext | None = None
        self._timer: QTimer | None = None       # erst mit laufendem Programm
        self._gesagt: set[datetime] = set()     # falls das Logbuch nicht zu schreiben ist
        self._schild = None

    def watch(self, kontext: api.ExtraContext) -> None:
        self._kontext = kontext
        if self._timer is None:
            self._timer = QTimer()
            self._timer.setInterval(CHECK_MS)
            self._timer.timeout.connect(self.check)
        if not self._timer.isActive():
            self._timer.start()

    def stop(self) -> None:
        if self._timer is not None:
            self._timer.stop()
        if self._schild is not None:
            self._schild.hide()
            self._schild.deleteLater()
            self._schild = None

    def check(self, jetzt: datetime | None = None) -> None:
        jetzt = jetzt or datetime.now()
        if self._kontext is None or not is_on():
            return
        konto, liga = self._kontext.account_name(), self._kontext.current_league()
        da = [f for f in shipping.at_sea(list(shipping_log.load(konto, liga).voyages), liga)
              if f.due is not None and f.due <= jetzt and not f.told and f.sent not in self._gesagt]
        if not da:
            return
        for f in da:
            self._gesagt.add(f.sent)
            shipping_log.put(konto, liga, f._replace(told=True))
        text = "Back in Kingsmarch: " + ", ".join(f"{' + '.join(f.cargo)} from {f.port}" for f in da)
        self._kontext.show_status(f"⛵ {text}")
        self._changed()             # zuerst: Ein offenes Fenster schriebe sonst den alten Stand zurück
        if any(jetzt - f.due < _LAUT for f in da):
            api.play_gong()
            if api.game_is_foreground():
                self._zeigen(da)

    def _zeigen(self, da: list[shipping.Voyage]) -> None:
        from pvx_kingsmarch.recruit_panel import RecruitOverlay
        bildschirm = api.game_screen(None)
        if bildschirm is None:
            return
        if self._schild is None:
            self._schild = RecruitOverlay()
        ganz = bildschirm.geometry()
        breite, hoehe = round(ganz.height() * 0.36), round(ganz.height() * 0.07)
        platz = QRect(ganz.center().x() - breite // 2, ganz.top() + round(ganz.height() * 0.1), breite, hoehe)
        self._schild.pop([(platz, "<br>".join(f"⛵ Your ship is back from <b>{f.port}</b>" for f in da),
                           look.GOOD)], bleibt=NOTE_MS)
