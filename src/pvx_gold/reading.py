"""Den Goldstand vom Bild des Spiels lesen (ARCHITEKTUR §4.103).

Peter, 2026-12-30: "Mein Gold steht bei mir im Inventar, das ist die
zuverlässigste Quelle." Der Kasten hängt am rechten Rand, immer an derselben
Stelle, auch neben dem Kartengerät. Gelesen wird nur, was wie dieser Kasten
aussieht: goldene Ziffern auf fast schwarzem Grund, rechtsbündig, ein
Trennzeichen je Tausender. Sonst nichts.

Ebenso die Kasse von Kingsmarch ("Treasury Gold") links auf dessen Karte:
dunkle Ziffern auf hellem Papier, dahinter die Münzen, beides zusammen mittig.
"""

from __future__ import annotations

from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QImage

from poe_view.extras import api

ROWS = 1440                             # auf dieser Höhe sind alle Maße genommen
FIELD = QRect(-820, 735, 112, 26)       # x vom rechten Rand
_SCHWELLEN = (90, 105, 120)
TOWN = QRect(100, 244, 240, 31)         # x vom linken Rand
TOWN_BUTTONS = QRect(55, 333, 335, 40)  # "ADD" und "REMOVE" darunter
_TINTE = (95, 105, 115, 125)            # dunkler als das ist Schrift auf dem Papier
_MITTE = 120                            # von Zahl und Münzen zusammen, im Feld
_MUENZE = 7                             # so weit reicht ihr dunkler Rand nach links
_ZIFFER = 8                             # niedriger ist nur das Trennzeichen
_RECHTS = range(98, 110)                # wo die letzte Ziffer endet


def _feld(bild: QImage, wo: QRect) -> QImage:
    faktor = bild.height() / ROWS
    links = round(wo.x() * faktor) + (bild.width() if wo.x() < 0 else 0)
    teil = bild.copy(links, round(wo.y() * faktor), round(wo.width() * faktor),
                     round(wo.height() * faktor))
    if teil.size() != wo.size():
        teil = teil.scaled(wo.size(), Qt.AspectRatioMode.IgnoreAspectRatio,
                           Qt.TransformationMode.SmoothTransformation)
    return teil.convertToFormat(QImage.Format.Format_RGB32)


def _pixel(teil: QImage) -> list[list[tuple[int, int, int]]]:
    roh, zeile = bytes(teil.constBits()), teil.bytesPerLine()        # im Speicher BGRX
    return [[(roh[i + 2], roh[i + 1], roh[i])
             for i in range(y * zeile, y * zeile + 4 * teil.width(), 4)]
            for y in range(teil.height())]


def _hell(p: tuple[int, int, int]) -> int:
    return (299 * p[0] + 587 * p[1] + 114 * p[2]) // 1000


def _zahl(maske: list[list[int]]) -> tuple[int, int, int] | None:
    """(Zahl, Anfang, Ende); nichts, sobald ein Zeichen zweifelt."""
    ziffern, punkte, links, rechts = "", 0, None, 0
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
        links = x0 if links is None else links
    # Fehlt vorn eine Ziffer, stimmen die Trennzeichen meist nicht mehr.
    if not ziffern or punkte != (len(ziffern) - 1) // 3:
        return None
    return int(ziffern), links, rechts


def _einig(zahlen: list[int | None]) -> int | None:
    return next((z for z in zahlen if z is not None and zahlen.count(z) >= 2), None)


def _brauchbar(bild: QImage) -> bool:
    return bild.height() >= 100 and bild.width() >= bild.height()


def read_gold(bild: QImage) -> int | None:
    """``None``, wenn das Inventar nicht offen ist oder etwas unsicher bleibt."""
    if not _brauchbar(bild):
        return None
    pixel = _pixel(_feld(bild, FIELD))
    alle = [p for zeile in pixel for p in zeile]
    schrift = [p for p in alle if _hell(p) > _SCHWELLEN[1]]
    if (sorted(map(_hell, alle))[len(alle) // 2] > 30 or not schrift
            or sum(p[0] - p[2] for p in schrift) < 40 * len(schrift)):
        return None
    gelesen = [_zahl([[int(_hell(p) > s) for p in zeile] for zeile in pixel]) for s in _SCHWELLEN]
    return _einig([g[0] if g and g[2] in _RECHTS else None for g in gelesen])


def read_town(bild: QImage) -> int | None:
    """Das Gold in der Kasse von Kingsmarch; ``None``, wenn die Karte nicht
    offen ist oder etwas unsicher bleibt."""
    if not _brauchbar(bild):
        return None
    pixel = _pixel(_feld(bild, TOWN))
    muenzen = [x for zeile in pixel for x, p in enumerate(zeile) if p[0] - p[2] > 50]
    if not 60 <= len(muenzen) <= 400 or max(muenzen) - min(muenzen) > 40 or not (
            130 < sorted(_hell(p) for zeile in pixel for p in zeile)[TOWN.width() * TOWN.height() // 2] < 210):
        return None
    bis = min(muenzen) - _MUENZE
    gelesen = [_zahl([[int(_hell(p) < s) for p in zeile[:bis]] for zeile in pixel]) for s in _TINTE]
    # Beides steht zusammen mittig: Fehlt eine Ziffer, stimmt die Mitte nicht.
    return _einig([g[0] if g and abs((g[1] + max(muenzen)) / 2 - _MITTE) <= 2.5 else None
                   for g in gelesen])
