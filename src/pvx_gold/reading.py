"""Den Goldstand vom Bild des Spiels lesen (ARCHITEKTUR §4.103).

Peter, 2026-12-30: "Mein Gold steht bei mir im Inventar, das ist die
zuverlässigste Quelle." Der Kasten hängt am rechten Rand, immer an derselben
Stelle, auch neben dem Kartengerät. Gelesen wird nur, was wie dieser Kasten
aussieht: goldene Ziffern auf fast schwarzem Grund, rechtsbündig, ein
Trennzeichen je Tausender. Sonst nichts.
"""

from __future__ import annotations

from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QImage

from poe_view.extras import api

ROWS = 1440                             # auf dieser Höhe sind alle Maße genommen
FIELD = QRect(-820, 735, 112, 26)       # x vom rechten Rand
_SCHWELLEN = (90, 105, 120)
_ZIFFER = 8                             # niedriger ist nur das Trennzeichen
_RECHTS = range(98, 110)                # wo die letzte Ziffer endet


def _feld(bild: QImage) -> QImage:
    faktor = bild.height() / ROWS
    teil = bild.copy(bild.width() + round(FIELD.x() * faktor), round(FIELD.y() * faktor),
                     round(FIELD.width() * faktor), round(FIELD.height() * faktor))
    if teil.size() != FIELD.size():
        teil = teil.scaled(FIELD.size(), Qt.AspectRatioMode.IgnoreAspectRatio,
                           Qt.TransformationMode.SmoothTransformation)
    return teil.convertToFormat(QImage.Format.Format_RGB32)


def _pixel(teil: QImage) -> list[list[tuple[int, int, int]]]:
    roh, zeile = bytes(teil.constBits()), teil.bytesPerLine()        # im Speicher BGRX
    return [[(roh[i + 2], roh[i + 1], roh[i])
             for i in range(y * zeile, y * zeile + 4 * teil.width(), 4)]
            for y in range(teil.height())]


def _hell(p: tuple[int, int, int]) -> int:
    return (299 * p[0] + 587 * p[1] + 114 * p[2]) // 1000


def _zahl(maske: list[list[int]]) -> int | None:
    ziffern, punkte, rechts = "", 0, 0
    for fleck in sorted(api.blobs(maske), key=lambda f: min(p[0] for p in f)):
        xs, ys = [p[0] for p in fleck], [p[1] for p in fleck]
        x0, y0, hoch = min(xs), min(ys), max(ys) - min(ys) + 1
        if hoch < _ZIFFER:
            punkte += 1
            continue
        zeichen = [[0] * (max(xs) - x0 + 1) for _ in range(hoch)]
        for x, y in fleck:
            zeichen[y - y0][x - x0] = 1
        ziffer = api.digit(zeichen)
        if ziffer is None:
            return None
        ziffern, rechts = ziffern + ziffer, max(xs)
    # Fehlt vorn eine Ziffer, stimmen die Trennzeichen meist nicht mehr.
    if not ziffern or rechts not in _RECHTS or punkte != (len(ziffern) - 1) // 3:
        return None
    return int(ziffern)


def read_gold(bild: QImage) -> int | None:
    """``None``, wenn das Inventar nicht offen ist oder etwas unsicher bleibt."""
    if bild.height() < 100 or bild.width() < bild.height():
        return None
    pixel = _pixel(_feld(bild))
    alle = [p for zeile in pixel for p in zeile]
    schrift = [p for p in alle if _hell(p) > _SCHWELLEN[1]]
    if (sorted(map(_hell, alle))[len(alle) // 2] > 30 or not schrift
            or sum(p[0] - p[2] for p in schrift) < 40 * len(schrift)):
        return None
    zahlen = [_zahl([[int(_hell(p) > s) for p in zeile] for zeile in pixel]) for s in _SCHWELLEN]
    return next((z for z in zahlen if z is not None and zahlen.count(z) >= 2), None)
