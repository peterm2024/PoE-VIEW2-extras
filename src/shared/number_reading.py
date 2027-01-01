"""Zahlen lesen, deren Ziffern sich berühren oder blass sind (§4.104, §4.106).

Was eine einzelne Ziffer ist, entscheidet PoE-VIEW2 (``api.digit``).
"""

from __future__ import annotations

from collections.abc import Callable
from typing import TypeVar

from poe_view.extras.api import blobs, digit

T = TypeVar("T")


def read_blob(fleck: list[tuple[int, int]], schmal: int) -> str | None:
    """Die Ziffer, oder mehrere, die sich berühren: getrennt, wo am wenigsten
    Tinte ist, und nur, wenn dann jeder Teil für sich eine Ziffer ist.
    ``schmal``: Weniger Pixel breit ist keine, auch keine 1."""
    x0, y0 = min(p[0] for p in fleck), min(p[1] for p in fleck)
    breit, hoch = max(p[0] for p in fleck) - x0 + 1, max(p[1] for p in fleck) - y0 + 1
    zeichen = [[0] * breit for _ in range(hoch)]
    for x, y in fleck:
        zeichen[y - y0][x - x0] = 1
    if ziffer := digit(zeichen):
        return ziffer
    if breit < .9 * hoch:
        return None
    tinte = [sum(z[x] for z in zeichen) for x in range(breit)]
    schmal = max(schmal, hoch // 4)
    # Alle Stellen, denn auch in der Mitte einer 0 ist wenig Tinte.
    for x in sorted(range(schmal, min(breit - schmal, hoch)), key=tinte.__getitem__):
        links = read_blob([p for p in fleck if p[0] - x0 < x], schmal)
        rechts = read_blob([p for p in fleck if p[0] - x0 > x], schmal) if links else None
        if rechts:
            return links + rechts
    return None


def agreed(abstand: list[list[int]], anteile: tuple[float, ...], lesen: Callable[[list], T | None],
           mindestens: int, klein: int, ziffer: int) -> T | None:
    """Was ``lesen`` bei zwei Schwellen gleich liest. ``abstand``: wie weit jedes
    Pixel vom Grund abweicht. Je weniger Bildpunkte das Spiel hat, desto blasser
    ist seine Schrift; die Schwellen sind deshalb Anteile an ihrer kräftigsten
    Stelle, und die muss sich um ``mindestens`` abheben. ``lesen`` bekommt die
    Flecken von links nach rechts, ohne die mit höchstens ``klein`` Pixeln.

    Eine blasse erste Ziffer verschwindet bei den strengen Schwellen ganz, aus 310
    würde 10. Steht bei der weichsten links von allem etwas, das mindestens
    ``ziffer`` Pixel hoch ist, gilt eine Schwelle deshalb nur, wenn sie es auch sieht."""
    alle = sorted(a for zeile in abstand for a in zeile)
    kraeftig = alle[-16 * klein:][0] if alle else 0
    if kraeftig < mindestens:
        return None

    def flecken_bei(anteil: float) -> list[list[tuple[int, int]]]:
        flecken = blobs([[int(a > kraeftig * anteil) for a in zeile] for zeile in abstand])
        return sorted((f for f in flecken if len(f) > klein), key=lambda f: min(p[0] for p in f))

    def anfang(flecken: list[list[tuple[int, int]]]) -> int:
        for f in flecken:
            x, hoch = min(p[0] for p in f), max(p[1] for p in f) - min(p[1] for p in f) + 1
            if x > 0 and ziffer <= hoch <= 2 * ziffer:      # am Rand ist es nur der Untergrund
                return x
        return len(abstand[0])
    links = anfang(flecken_bei(min(anteile))) + ziffer // 3
    gelesen: list[T | None] = []
    for anteil in anteile:
        flecken = flecken_bei(anteil)
        wert = lesen(flecken) if anfang(flecken) <= links else None
        if wert is not None and wert in gelesen:
            return wert
        gelesen.append(wert)
    return None
