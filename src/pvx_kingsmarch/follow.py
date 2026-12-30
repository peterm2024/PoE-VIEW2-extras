"""Die Hinweise wandern mit, wenn man eine Liste der eigenen Arbeiter scrollt (§4.84).

Peter, 2026-12-29: "Können wir eigentlich während des Mausrad-Scrollens die
Infos mitwandern lassen?" Ein neues Bild gibt es dafür nicht (GGG: eins je
Tastendruck). Wo die Liste beim Lesen steht, sagt ihr Scrollbalken
(``recruits.Scroll``); danach zählt nur das Mausrad, eine Zeile je Rasten.
"""

from __future__ import annotations

import struct
import sys
from collections.abc import Callable, Iterable

from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QWidget

from pvx_kingsmarch.recruits import Recruit, Scroll

_WM_INPUT, _RID_INPUT, _RIM_TYPEMOUSE = 0x00FF, 0x10000003, 0
_RIDEV_REMOVE, _RIDEV_INPUTSINK = 0x0001, 0x0100
_RI_MOUSE_WHEEL, _RASTEN = 0x0400, 120


class OwnList:
    """Welcher Arbeiter in welcher Zeile der ganzen Liste steht, soweit gelesen."""

    def __init__(self) -> None:
        self.known: dict[int, Recruit] = {}
        self.at: Scroll | None = None

    def clear(self) -> None:
        self.known, self.at = {}, None

    def read(self, at: Scroll | None, own: Iterable[Recruit]) -> None:
        """Eine gelesene Seite. Passt sie nicht zu den vorigen, gelten die nicht
        mehr: Jemand ist gegangen, oder "Show Idle Only" wurde umgestellt."""
        if at is None:
            self.clear()
            return
        seite = {at.top + r.row: r._replace(row=0) for r in own}
        if (self.at is None or self.at.rows != at.rows
                or any(self.known.get(platz, r) != r for platz, r in seite.items())):
            self.known = {}
        self.known |= seite
        self.at = at

    def turn(self, zeilen: int) -> bool:
        """``zeilen`` weiter nach unten, aber nicht über das Ende hinaus."""
        if self.at is None:
            return False
        oben = min(max(self.at.top + zeilen, 0), self.at.last_top)
        weiter = oben != self.at.top
        self.at = self.at._replace(top=oben)
        return weiter

    def visible(self) -> list[Recruit]:
        """Wer jetzt zu sehen ist, mit seiner Zeile auf dem Bildschirm."""
        if self.at is None:
            return []
        return [self.known[self.at.top + zeile]._replace(row=zeile) for zeile in range(self.at.shown)
                if self.at.top + zeile in self.known]


class Wheel(QWidget):
    """Meldet jedes Rasten des Mausrads (nach unten positiv), auch wenn das Spiel
    vorn ist. Es hört nur zu: Kein Haken in der Maus, das Spiel bekommt alles
    wie sonst. Angemeldet nur, solange Hinweise dastehen. Nie zu sehen, es
    braucht nur ein Fenster, an das Windows schreiben kann."""

    def __init__(self, on_turn: Callable[[int], None]) -> None:
        super().__init__(None)
        self._on_turn = on_turn
        self._rest = 0
        self._leser: _Leser | None = None
        self.active = False

    def start(self) -> None:
        self._rest = 0
        if not self.active:
            self.active = self._anmelden(_RIDEV_INPUTSINK, True)

    def stop(self) -> None:
        if self.active:
            self._anmelden(_RIDEV_REMOVE, False)
            self.active = False

    def _anmelden(self, art: int, an: bool) -> bool:
        if sys.platform != "win32" or QGuiApplication.platformName() != "windows":
            return False
        import ctypes
        from ctypes import wintypes

        self._leser = self._leser or _Leser()

        class Geraet(ctypes.Structure):
            _fields_ = [("seite", wintypes.USHORT), ("nutzung", wintypes.USHORT),
                        ("art", wintypes.DWORD), ("fenster", wintypes.HWND)]
        geraet = Geraet(1, 2, art, int(self.winId()) if an else None)      # 1, 2 = Maus
        return bool(ctypes.windll.user32.RegisterRawInputDevices(
            ctypes.byref(geraet), 1, ctypes.sizeof(geraet)))

    def nativeEvent(self, event_type, message):  # noqa: N802 — Qt-Name
        if self.active and self._leser is not None:
            msg = self._leser.msg.from_address(int(message))
            if msg.message == _WM_INPUT and (delta := wheel_delta(self._leser(msg.lParam))):
                self.turned(delta)
        return False, 0

    def turned(self, delta: int) -> None:
        """``delta`` wie Windows es meldet: 120 je Rasten, nach oben positiv. Feine
        Räder melden Bruchteile."""
        if delta * self._rest < 0:
            self._rest = 0
        self._rest += delta
        rasten = int(self._rest / _RASTEN)
        self._rest -= rasten * _RASTEN
        if rasten:
            self._on_turn(-rasten)


# RAWINPUT: der Kopf (Art, Größe, zwei Zeiger), dann RAWMOUSE mit dem, was die
# Tasten taten, vier Bytes weiter; beim Rad steht dahinter, wie weit.
_KOPF = 8 + 2 * struct.calcsize("P")
_MELDUNG = _KOPF + 24


def wheel_delta(meldung: bytes) -> int:
    """Wie weit das Rad in dieser Meldung gedreht wurde, 0 = nur bewegt."""
    if len(meldung) < _MELDUNG or struct.unpack_from("<I", meldung)[0] != _RIM_TYPEMOUSE:
        return 0
    knoepfe, daten = struct.unpack_from("<Hh", meldung, _KOPF + 4)
    return daten if knoepfe & _RI_MOUSE_WHEEL else 0


class _Leser:
    """Holt den Inhalt einer Meldung. Eine schnelle Maus schickt Tausende je
    Sekunde, deshalb ist alles vorbereitet."""

    def __init__(self) -> None:
        import ctypes
        from ctypes import wintypes
        self._puffer = ctypes.create_string_buffer(64)
        self._platz = wintypes.UINT()
        self._zeiger = ctypes.byref(self._platz)
        self._lesen = ctypes.windll.user32.GetRawInputData
        self._lesen.argtypes = [wintypes.HANDLE, wintypes.UINT, ctypes.c_void_p,
                                ctypes.POINTER(wintypes.UINT), wintypes.UINT]
        self._lesen.restype = ctypes.c_int
        self.msg = wintypes.MSG

    def __call__(self, griff: int) -> bytes:
        self._platz.value = 64
        laenge = self._lesen(griff, _RID_INPUT, self._puffer, self._zeiger, _KOPF)
        return self._puffer.raw[:max(laenge, 0)]
