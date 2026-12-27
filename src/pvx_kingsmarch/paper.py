"""Zahlen auf dem Papier der Harbour-Fenster: Lager (§4.98) und Schiffe (§4.99).

Das Papier ist an jeder Stelle anders hell, feste Schwellen lesen deshalb nur
einen Teil. Gemessen wird der Anteil an der Helligkeit in derselben Spalte.
"""

from __future__ import annotations

from PySide6.QtCore import QRect

from poe_view.extras import api
from pvx_kingsmarch import recruits as r

_SCHWELLEN, _EINIG = (0.6, 0.65, 0.7), 2


def _bei(g: r._Grau, feld: QRect, schwelle: float) -> str:
    helle = [[g(x, y) for x in range(feld.left(), feld.right() + 1)]
             for y in range(feld.top(), feld.bottom() + 1)]
    papier = [max(spalte) for spalte in zip(*helle)]
    text = ""
    for fleck in sorted(api.blobs([[int(p < schwelle * h) for p, h in zip(zeile, papier)]
                                   for zeile in helle]), key=lambda f: min(p[0] for p in f)):
        xs, ys = [p[0] for p in fleck], [p[1] for p in fleck]
        w, h = max(xs) - min(xs) + 1, max(ys) - min(ys) + 1
        if h < 5:                       # Tausenderpunkt, Doppelpunkt
            continue
        zeichen = [[0] * w for _ in range(h)]
        for px, py in fleck:
            zeichen[py - min(ys)][px - min(xs)] = 1
        # Niedriger ist nur ein Bruchstück, und am linken Rand fehlt vielleicht etwas.
        ziffer = api.digit(zeichen) if h >= 10 and min(xs) > 0 else None
        if ziffer is None or ziffer == "1" and h > r._EINS_HOECHSTENS:
            return ""
        text += ziffer
    return text


def digits(g: r._Grau, feld: QRect) -> str:
    """Alle Ziffern im Feld, "" sobald eine zweifelt oder sich die Schwellen
    widersprechen."""
    gelesen = [t for s in _SCHWELLEN if (t := _bei(g, feld, s))]
    return gelesen[0] if len(gelesen) >= _EINIG and len(set(gelesen)) == 1 else ""
