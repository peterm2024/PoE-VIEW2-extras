"""Die Erinnerung an die Ring-Taste beim Betreten der Minen-Basis.

Peter, 2026-12-29: "Beim Betreten der Minenbasis sollten wir ein
Erinnerungsfenster öffnen bzgl. der Hotkey- und Ring-Mechanik. Ich hatte das
schon wieder total übersehen und bin einfach losgelaufen."

Von der Ankunft in der Basis bis zum ersten Knoten vergingen an dem Abend
neun Minuten. Deshalb verschwindet sie nicht nach einer Zeit, sondern wenn
die Taste gedrückt ist, man sie wegklickt oder die Basis verlässt; vor
anderen Programmen als dem Spiel ist sie nicht zu sehen.
"""

from __future__ import annotations

import html
from collections.abc import Callable
from dataclasses import replace

from PySide6.QtCore import QPoint, QRect, Qt, QTimer
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from poe_view.extras import api
from poe_view.extras.api import ExtraContext, ExtraSwitch, ZoneChange
from pvx_delve.trips import is_delve

SWITCH = ExtraSwitch("delve/ring_reminder", "Remind me of the ring key when I enter the "
                     "Azurite Mine", True)
HOTKEY = "delve/hotkey"

# Abstand vom oberen Rand als Anteil der Höhe. Tiefer, wenn die Erinnerung an
# /kills auch da ist: Die beginnt bei 12 % und reicht bis etwa 32 %.
_OBEN, _UNTER_KILLS = 0.05, 0.40
_SCHRIFT = 1.5          # größer als im Programm, kleiner als "/kills" (2)
# Das Gelb gegen den Grund #14181d 10,8:1, die Schrift darauf
# 17,8:1, die Nebenzeile #b9c0c8 9,7:1.
_GRUND, _RAHMEN, _NEBEN = "#14181d", "#fbc02d", "#b9c0c8"


def steps_html(key: str) -> str:
    return ("1. Open the chart and point at a node until its tooltip shows<br>"
            f"2. Hold <b style='color: {_RAHMEN}'>&nbsp;{html.escape(key)}&nbsp;</b> "
            "— a ring appears around the mouse<br>"
            "3. <b>Double-click</b> the node, then let go of the key")


class RingReminder(QWidget):
    """Nimmt dem Spiel weder Tastatur noch Maus, außer unter sich selbst."""

    def __init__(self, dismissed: Callable[[], None], open_window: Callable[[], None]) -> None:
        super().__init__(None, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint
                         | Qt.WindowType.WindowStaysOnTopHint
                         | Qt.WindowType.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self.setObjectName("ringReminder")
        self.setStyleSheet(f"#ringReminder {{ background: {_GRUND}; border: 4px solid {_RAHMEN}; "
                           "border-radius: 10px; } #ringReminder QLabel { color: #ffffff; }")
        self._dismissed = dismissed
        schrift = self.font()
        schrift.setPointSizeF(schrift.pointSizeF() * _SCHRIFT)
        fett = self.font()
        fett.setPointSizeF(schrift.pointSizeF())
        fett.setBold(True)
        titel = QLabel("⛏ Azurite Mine: use the ring key")
        titel.setFont(fett)
        self.steps = QLabel()
        self.steps.setTextFormat(Qt.TextFormat.RichText)
        self.steps.setFont(schrift)
        self.closed_label = QLabel("The key works only while the Delve window is open "
                                   "(minimised is fine).")
        self.closed_label.setFont(schrift)
        hinweis = QLabel("Stays until you press the key or leave the camp")
        hinweis.setStyleSheet(f"color: {_NEBEN};")
        self.open_button = QPushButton("Open Delve")
        self.open_button.clicked.connect(open_window)
        self.ok_button = QPushButton("Got it")
        self.ok_button.setToolTip("Not again until you have fought somewhere else.\n"
                                  "Settings → Extras switches it off for good.")
        self.ok_button.clicked.connect(dismissed)
        aufbau = QVBoxLayout(self)
        aufbau.setContentsMargins(22, 14, 22, 14)
        aufbau.setSpacing(8)
        for teil in (titel, self.steps, self.closed_label):
            aufbau.addWidget(teil)
        zeile = QHBoxLayout()
        zeile.addWidget(hinweis, stretch=1)
        zeile.addSpacing(16)
        for knopf in (self.open_button, self.ok_button):
            knopf.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            zeile.addWidget(knopf)
        aufbau.addLayout(zeile)
        self._wache = QTimer(self)
        self._wache.setInterval(300)
        self._wache.timeout.connect(self._nur_vor_dem_spiel)

    def pop(self, key: str, window_open: bool, below_kills: bool) -> None:
        self.steps.setText(steps_html(key))
        self.closed_label.setVisible(not window_open)
        self.open_button.setVisible(not window_open)
        self.adjustSize()
        bildschirm = api.game_screen(None)
        if bildschirm is not None:
            self.move(self.position_on(bildschirm.geometry(), below_kills))
        self._wache.start()
        self._zeigen()

    def position_on(self, flaeche: QRect, below_kills: bool) -> QPoint:
        anteil = _UNTER_KILLS if below_kills else _OBEN
        return QPoint(flaeche.x() + (flaeche.width() - self.width()) // 2,
                      flaeche.y() + int(flaeche.height() * anteil))

    def end(self) -> None:
        self._wache.stop()
        self.hide()

    @property
    def active(self) -> bool:
        """Auch, solange gerade ein anderes Programm vorn ist."""
        return self._wache.isActive()

    def _zeigen(self) -> None:
        self.show()
        api.hide_from_capture(self)

    def _nur_vor_dem_spiel(self) -> None:
        vorn = api.game_is_foreground()
        if vorn != self.isVisible():
            self._zeigen() if vorn else self.hide()

    def mousePressEvent(self, event) -> None:  # noqa: N802 — Qt-Name
        event.accept()
        self._dismissed()


class Reminding:
    """Wann erinnert wird: in der Basis, bis der Ring benutzt wurde. Wer
    danach woanders gekämpft hat, kommt neu an."""

    def __init__(self, window: Callable[[], object | None],
                 open_window: Callable[[ExtraContext], None]) -> None:
        self._window, self._open = window, open_window
        self._popup: RingReminder | None = None
        self._context: ExtraContext | None = None
        self._erledigt = self._in_der_mine = False

    def zone_changed(self, context: ExtraContext, zone: ZoneChange) -> None:
        ruhig = api.is_rest_area(zone.area_id, zone.level)
        self._in_der_mine = is_delve(zone.area_id)
        if not ruhig and zone.area_id and not self._in_der_mine:
            self._erledigt = False
        self._context = context
        if ruhig and self._in_der_mine:
            self._erinnern()
        else:
            self.end()

    def _erinnern(self) -> None:
        taste = str(api.settings().value(HOTKEY, api.LEFT_OF_ONE))
        if (self._erledigt or not taste or not api.can_read_text()
                or not api.switch_on(SWITCH)):
            return
        api.play_gong()
        self._pop(taste)

    def _pop(self, taste: str) -> None:
        if self._popup is None:
            self._popup = RingReminder(self.done, self._oeffnen)
        fenster = self._window()
        offen = fenster is not None and fenster.isVisible()
        # Zählt der Ring nicht selbst, steht oben schon die Erinnerung an /kills.
        self._popup.pop(api.key_label(taste), offen,
                        below_kills=not (offen and fenster.counts_kills()))

    def _oeffnen(self) -> None:
        """Wie von selbst geöffnet: ohne dem Spiel die Tastatur zu nehmen."""
        if self._context is not None:
            self._open(replace(self._context, quiet=True))
            self._pop(str(api.settings().value(HOTKEY, api.LEFT_OF_ONE)))

    def ring_used(self) -> None:
        """In der Basis oder im Knoten; anderswo sagt der Druck nichts."""
        if self._in_der_mine:
            self.done()

    def switched(self) -> None:
        if not api.switch_on(SWITCH):
            self.end()

    def done(self) -> None:
        """Der Ring wurde benutzt oder die Erinnerung weggeklickt."""
        self._erledigt = True
        self.end()

    def end(self) -> None:
        if self._popup is not None:
            self._popup.end()

    @property
    def active(self) -> bool:
        return self._popup is not None and self._popup.active

    @property
    def popup(self) -> RingReminder | None:
        return self._popup
