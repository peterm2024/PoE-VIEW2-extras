"""Zahlen auf Papier: Löhne, Kosten, Lager, Schiffe, Vorräte (§4.98, §4.104).

Das Papier ist an jeder Stelle anders hell, und bei weniger Bildpunkten ist die
Schrift blasser und Nachbarn berühren sich. Gemessen wird deshalb, wie viel
dunkler ein Pixel ist als das Papier daneben, und die Schwellen richten sich nach
der kräftigsten Stelle der Schrift (``shared/number_reading``).
"""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING, TypeVar

from PySide6.QtCore import QRect

from pvx_kingsmarch.shared.number_reading import agreed, read_blob

if TYPE_CHECKING:
    from pvx_kingsmarch.recruits import _Grau

FEIN = 2                                # so viel feiner wird ein Feld vor dem Lesen
# Zwischen Papier (0) und kräftigster Schrift (1); die mittleren zuerst.
_TINTE = (.42, .48, .36, .54, .45, .39, .6, .33, .51, .3, .57, .66, .72)
_KONTRAST = 90                          # von 255: so viel dunkler ist sie wenigstens
_DANEBEN = 4 * FEIN                     # so weit gilt dasselbe Papier
DIGIT = 9 * FEIN                      # niedriger ist nur ein Trennzeichen
_HOECHSTENS = 18 * FEIN                 # höher ist keine Ziffer, sondern etwas Dunkles
REST = 4 * FEIN                        # und höher als das ein Bruchstück
_LUECKE = 9 * FEIN                      # breiter ist sie nicht zwischen zwei Ziffern

Blob = list[tuple[int, int]]
T = TypeVar("T")


def strength(helle: list[list[int]]) -> list[list[int]]:
    """0 = Papier, 255 = schwarz."""
    spalten = [max(s) for s in zip(*helle)]
    papier = [max(1, max(spalten[max(0, x - _DANEBEN):x + _DANEBEN + 1])) for x in range(len(spalten))]
    return [[max(0, 255 - 255 * h // p) for h, p in zip(zeile, papier)] for zeile in helle]


def read_strength(staerke: list[list[int]], deuten: Callable[[list[Blob]], T | None],
                  hoch: int = DIGIT) -> T | None:
    return agreed(staerke, _TINTE, deuten, _KONTRAST, FEIN * FEIN // 2, hoch)


def read(g: _Grau, feld: QRect, deuten: Callable[[list[Blob]], T | None]) -> T | None:
    """Was ``deuten`` aus den Flecken im Feld bei zwei Schwellen gleich macht."""
    return read_strength(strength(g.fine(feld, FEIN)), deuten)


def span(fleck: Blob, achse: int = 0) -> tuple[int, int]:
    """Anfang und Ende, waagrecht oder (1) senkrecht."""
    werte = [p[achse] for p in fleck]
    return min(werte), max(werte)


def height(fleck: Blob) -> int:
    oben, unten = span(fleck, 1)
    return unten - oben + 1


def number(flecken: list[Blob], luecke: int = _LUECKE) -> str | None:
    """Alle Ziffern, ``None``, sobald eine zweifelt oder vorn etwas fehlen könnte."""
    text, punkte, ende = "", 0, None
    for fleck in flecken:
        (x0, x1), hoch = span(fleck), height(fleck)
        if hoch < DIGIT:
            if hoch > REST:
                return None
            punkte += 1
            continue
        neue = read_blob(fleck, 5 * FEIN) if x0 > 0 and hoch <= _HOECHSTENS else None
        if neue is None or ende is not None and x0 - ende > luecke:
            return None
        text, ende = text + neue, x1
    return text or None


def before_slash(flecken: list[Blob]) -> tuple[list[Blob], list[Blob]] | None:
    """Was vor und hinter dem Schrägstrich steht. Er ist höher als alles andere
    und schmal. Breiter hängt eine Ziffer daran, aus 581 wurde 58. Abtrennen ließ sie
    sich nicht sicher: Mit einem Rest vom Strich wurde aus 0 eine 9, aus 2 eine 7."""
    if len(flecken) < 3:
        return None
    wo = max(range(1, len(flecken)), key=lambda i: height(flecken[i]))
    strich = flecken[wo]
    (x0, x1), (oben, unten), hoch = span(strich), span(strich, 1), height(strich)
    steigt = max(x for x, y in strich if y == oben) - min(x for x, y in strich if y == unten)
    if hoch <= 15 * FEIN or x1 - x0 + 1 > .45 * hoch or steigt < 2 * FEIN:
        return None
    return flecken[:wo], flecken[wo + 1:]


def wage(flecken: list[Blob]) -> int | None:
    """"3.807/h", auch "18/90"."""
    teile = before_slash(flecken)
    text = number(teile[0]) if teile and teile[1] else None
    return int(text) if text else None


def may_be_number(g: _Grau, feld: QRect) -> bool:
    """Schneller Blick bei einer Schwelle: Steht da etwas so hoch wie Ziffern, und
    nichts Höheres?"""
    hoehen: list[list[int]] = []
    agreed(strength(g.fine(feld, FEIN)), (_TINTE[0],), lambda f: hoehen.append([height(x) for x in f]),
           _KONTRAST, FEIN * FEIN // 2, feld.height() * FEIN + 1)
    return bool(hoehen) and DIGIT <= max(hoehen[0], default=0) <= _HOECHSTENS


def digits(g: _Grau, feld: QRect) -> str:
    """Alle Ziffern im Feld, auch "02:23:21", "" sobald eine zweifelt."""
    return read(g, feld, lambda flecken: number(flecken, feld.width() * FEIN)) or ""
