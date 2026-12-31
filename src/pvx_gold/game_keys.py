"""Die Tasten für Inventar und Kingsmarch-Karte: welche es sind und ob sie eben
gedrückt wurden.

Welche, steht in der Einstellungsdatei des Spiels als Tastencode von Windows
("open_inventory_panel=6" ist Maus 5). Gelesen werden nur diese zwei Zeilen.
Ob eine gedrückt ist, wird Windows gefragt, statt die Taste anzumelden: Das
Spiel bekommt sie wie sonst, und Maustasten lassen sich gar nicht anmelden.
"""

from __future__ import annotations

import re
import sys
import time
from pathlib import Path

from PySide6.QtCore import QStandardPaths

INVENTORY_LINE, TOWN_LINE = "open_inventory_panel", "generic_league_key"
LEFT_BUTTON = 1
_NACHSEHEN_S = 5.0
_NAMEN = {1: "the left mouse button", 2: "the right mouse button", 4: "the middle mouse button",
          5: "Mouse 4", 6: "Mouse 5", 9: "Tab", 13: "Enter", 16: "Shift", 17: "Ctrl", 18: "Alt",
          32: "Space", **{112 + n: f"F{n + 1}" for n in range(12)},
          **{96 + n: f"Num {n}" for n in range(10)}}
MOUSE = frozenset({1, 2, 4, 5, 6})
# ALT, CTRL, SHIFT wie in PoE-VIEW2 (Bits von RegisterHotKey) → Tastencode
_UMSCHALT = {1: 0x12, 2: 0x11, 4: 0x10}


def config_path() -> Path:
    ordner = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DocumentsLocation)
    return Path(ordner) / "My Games" / "Path of Exile" / "production_Config.ini"


class GameKey:
    """``code()`` ist 0, solange die Taste unbekannt oder im Spiel nicht belegt
    ist. Nachgesehen wird alle paar Sekunden, gelesen nur, wenn sich die Datei
    geändert hat."""

    def __init__(self, zeile: str) -> None:
        self._zeile = re.compile(rf"^{zeile}=(\d+)", re.M)
        self._code, self._stand, self._naechstes = 0, None, 0.0

    def code(self) -> int:
        jetzt = time.monotonic()
        if jetzt >= self._naechstes:
            self._naechstes = jetzt + _NACHSEHEN_S
            try:
                pfad = config_path()
                datei = pfad.stat()
                # Zweimal kurz nacheinander geschrieben ist die Zeit dieselbe.
                stand = datei.st_mtime_ns, datei.st_size
                if stand != self._stand:
                    treffer = self._zeile.search(pfad.read_text(encoding="utf-8-sig", errors="replace"))
                    self._code, self._stand = int(treffer[1]) if treffer else 0, stand
            except OSError:             # kein Spiel hier, oder es schreibt gerade
                pass
        return self._code if 0 < self._code < 255 else 0


def name(code: int) -> str:
    return _NAMEN.get(code) or (chr(code) if chr(code).isalnum() and code < 91 else "its key")


def key_state(code: int) -> tuple[bool, bool]:
    """(ist unten, wurde seit der letzten Frage gedrückt)"""
    if sys.platform != "win32":
        return False, False
    import ctypes
    stand = ctypes.windll.user32.GetAsyncKeyState(code)
    return bool(stand & 0x8000), bool(stand & 1)


def game_under_cursor() -> bool:
    """Ob die Maus über dem Spiel steht und kein anderes Fenster dazwischenliegt."""
    if sys.platform != "win32":
        return False
    import ctypes
    from ctypes import wintypes
    user32 = ctypes.windll.user32
    user32.WindowFromPoint.argtypes, user32.WindowFromPoint.restype = [wintypes.POINT], wintypes.HWND
    stelle, name = wintypes.POINT(), ctypes.create_unicode_buffer(64)
    if not user32.GetCursorPos(ctypes.byref(stelle)):
        return False
    fenster = user32.WindowFromPoint(stelle)
    return bool(fenster and user32.GetClassNameW(wintypes.HWND(fenster), name, 64)
                and name.value == "POEWindowClass")


class Press:
    """Macht aus dem Zustand einer Taste einzelne Drucke: Gehalten zählt sie
    einmal, und ein Tippen zwischen zwei Fragen geht nicht verloren."""

    def __init__(self) -> None:
        self._code, self._unten = 0, False

    def forget(self) -> None:
        """Was jetzt gedrückt wird, gilt nicht uns (das Spiel ist nicht vorn)."""
        self._code = 0

    def happened(self, code: int, umschalt: int = 0) -> bool:
        unten, getippt = key_state(code)
        neu, self._code = code != self._code, code
        war_unten, self._unten = self._unten, unten
        if neu or war_unten or not (unten or getippt):
            return False
        return all(key_state(taste)[0] == bool(umschalt & bit) for bit, taste in _UMSCHALT.items()
                   ) if umschalt else True
