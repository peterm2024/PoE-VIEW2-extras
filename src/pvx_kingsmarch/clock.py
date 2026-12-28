"""Sagt Bescheid, wenn ein Schiff zurück (§4.99) oder die Karten fertig sind
(§4.100), auch ohne offenes Fenster: ein Gong, eine Zeile in der Statusleiste und, wenn das Spiel vorn
ist, ein Schild darin. Gelesen werden nur Dateien, nie der Bildschirm."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timedelta

from PySide6.QtCore import QRect, QTimer

from poe_view.extras import api
from pvx_kingsmarch import look, maps, shipping, shipping_log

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
        meldungen = [(f"{' + '.join(f.cargo)} from {f.port}", f"⛵ Your ship is back from <b>{f.port}</b>",
                      f.due) for f in da]
        for f in da:
            self._gesagt.add(f.sent)
            shipping_log.put(konto, liga, f._replace(told=True))
        karten = maps.load_clock(konto, liga)
        if karten is not None and karten.due <= jetzt and not karten.told and karten.due not in self._gesagt:
            self._gesagt.add(karten.due)
            maps.put_clock(konto, liga, karten._replace(told=True))
            wort = "1 map" if karten.maps == 1 else f"{karten.maps} maps"
            mehr = f", {karten.waiting} more waiting" if karten.waiting else ""
            meldungen.append((f"{wort} done{mehr}", f"🗺 <b>{wort}</b> done{mehr}", karten.due))
        if not meldungen:
            return
        self._kontext.show_status(f"⛵ Kingsmarch: {', '.join(kurz for kurz, _t, _z in meldungen)}")
        self._changed()             # zuerst: Ein offenes Fenster schriebe sonst den alten Stand zurück
        if any(jetzt - zeit < _LAUT for _k, _t, zeit in meldungen):
            api.play_gong()
            if api.game_is_foreground():
                self._zeigen([text for _k, text, _z in meldungen])

    def _zeigen(self, zeilen: list[str]) -> None:
        from pvx_kingsmarch.recruit_panel import RecruitOverlay
        bildschirm = api.game_screen(None)
        if bildschirm is None:
            return
        if self._schild is None:
            self._schild = RecruitOverlay()
        ganz = bildschirm.geometry()
        breite, hoehe = round(ganz.height() * 0.36), round(ganz.height() * 0.07)
        platz = QRect(ganz.center().x() - breite // 2, ganz.top() + round(ganz.height() * 0.1), breite, hoehe)
        self._schild.pop([(platz, "<br>".join(zeilen), look.GOOD)], bleibt=NOTE_MS)
