"""Den Goldstand vom Bild des Spiels lesen (ARCHITEKTUR §4.103).

Peter, 2026-12-30: "Mein Gold steht bei mir im Inventar, das ist die
zuverlässigste Quelle." Der Kasten hängt am rechten Rand, immer an derselben
Stelle, auch neben dem Kartengerät. Gelesen wird nur, was wie dieser Kasten
aussieht: goldene Ziffern auf fast schwarzem Grund, rechtsbündig, ein
Trennzeichen je Tausender. Sonst nichts.

Ebenso die Kasse von Kingsmarch ("Treasury Gold") links auf dessen Karte:
dunkle Ziffern auf hellem Papier, dahinter die Münzen, beides zusammen mittig.
Darunter stehen in derselben Schrift "Wage:" und "All work complete in:".
"""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QImage

from poe_view.extras import api

ROWS = 1440                             # auf dieser Höhe sind alle Maße genommen
FIELD = QRect(-820, 735, 112, 26)       # x vom rechten Rand
_SCHWELLEN = (90, 105, 120)
TOWN = QRect(100, 244, 240, 31)         # x vom linken Rand
WAGE, LEFT = QRect(100, 428, 240, 31), QRect(100, 514, 240, 31)     # "5.610/h", "13:34:19"
TITLE = QRect(100, 475, 240, 28)        # was in dieser Zeit geschieht
# Dazwischen "ADD | REMOVE"; nach dem ersten Klick steht links der gewählte zum
# Bestätigen und rechts "CANCEL". Gold bewegt nur der linke.
TOWN_CONFIRM, TOWN_REMOVE = QRect(55, 333, 163, 40), QRect(228, 333, 163, 40)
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


def _flecken(maske: list[list[int]]) -> list[list[tuple[int, int]]]:
    return sorted(api.blobs(maske), key=lambda f: min(p[0] for p in f))


def _zahl(flecken: list[list[tuple[int, int]]]) -> tuple[int, int, int] | None:
    """(Zahl, Anfang, Ende); nichts, sobald ein Zeichen zweifelt."""
    ziffern, punkte, links, rechts = "", 0, None, 0
    for fleck in flecken:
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


def _dunkel(pixel: list, schwelle: int, bis: int | None = None) -> list[list[tuple[int, int]]]:
    return _flecken([[int(_hell(p) < schwelle) for p in zeile[:bis]] for zeile in pixel])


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
    gelesen = [_zahl(_flecken([[int(_hell(p) > s) for p in zeile] for zeile in pixel]))
               for s in _SCHWELLEN]
    return _einig([g[0] if g and g[2] in _RECHTS else None for g in gelesen])


def _vor_muenzen(bild: QImage, wo: QRect, zahl: Callable) -> int | None:
    """Die Zahl vor den Münzen; ``zahl`` macht aus Flecken (Zahl, Anfang, Ende)."""
    pixel = _pixel(_feld(bild, wo))
    muenzen = [x for zeile in pixel for x, p in enumerate(zeile) if p[0] - p[2] > 50]
    if not 60 <= len(muenzen) <= 400 or max(muenzen) - min(muenzen) > 40 or not (
            130 < sorted(_hell(p) for zeile in pixel for p in zeile)[wo.width() * wo.height() // 2] < 210):
        return None
    bis = min(muenzen) - _MUENZE
    gelesen = [zahl(_dunkel(pixel, s, bis)) for s in _TINTE]
    # Beides steht zusammen mittig: Fehlt eine Ziffer, stimmt die Mitte nicht.
    return _einig([g[0] if g and abs((g[1] + max(muenzen)) / 2 - _MITTE) <= 2.5 else None
                   for g in gelesen])


def read_town(bild: QImage) -> int | None:
    """Das Gold in der Kasse von Kingsmarch; ``None``, wenn die Karte nicht
    offen ist oder etwas unsicher bleibt."""
    return _vor_muenzen(bild, TOWN, _zahl) if _brauchbar(bild) else None


def _lohn(flecken: list[list[tuple[int, int]]]) -> tuple[int, int, int] | None:
    """Wie ``_zahl``, dahinter "/h": ein Strich, der nach rechts steigt, und ein
    Buchstabe. Sonst fehlt vielleicht eine Ziffer."""
    if len(flecken) < 3:
        return None
    strich = flecken[-2]
    oben, unten = min(strich, key=lambda p: p[1]), max(strich, key=lambda p: p[1])
    if unten[1] - oben[1] < _ZIFFER or oben[0] - unten[0] < 3 or len(flecken[-1]) < 2 * _ZIFFER:
        return None
    return _zahl(flecken[:-2])


def read_wage(bild: QImage) -> int | None:
    """Was die Arbeiter je Stunde kosten."""
    return _vor_muenzen(bild, WAGE, _lohn) if _brauchbar(bild) else None


def _dauer(flecken: list[list[tuple[int, int]]]) -> int | None:
    """"13:34:19" in Sekunden. Ein Doppelpunkt sind zwei Punkte übereinander."""
    teile: list[list] = [[]]
    punkte = 0
    for fleck in flecken:
        ys = [p[1] for p in fleck]
        if max(ys) - min(ys) + 1 >= _ZIFFER:
            teile[-1].append(fleck)
            continue
        punkte += 1
        if punkte % 2:
            teile.append([])
        elif teile[-1]:
            return None
    if not teile[0] or [len(t) for t in teile[1:]] != [2, 2]:
        return None
    zahlen = [_zahl(t) for t in teile[1:]]
    stunden = [_zahl([f]) for f in teile[0]]            # ohne Trennzeichen, auch dreistellig
    if None in zahlen or None in stunden or max(z[0] for z in zahlen) > 59:
        return None
    if abs((stunden[0][1] + zahlen[1][2]) / 2 - _MITTE) > 2.5:
        return None
    return int("".join(str(z[0]) for z in stunden)) * 3600 + zahlen[0][0] * 60 + zahlen[1][0]


def read_left(bild: QImage) -> tuple[int, bool] | None:
    """Sekunden, bis die Arbeit fertig ist oder (``True``) die Kasse leer. ``None``
    auch beim Strich: Dann arbeitet niemand."""
    if not _brauchbar(bild):
        return None
    # "Treasury empty in:" oder "All work complete in:", 185 und 215 breit.
    schrift = [x for zeile in _pixel(_feld(bild, TITLE)) for x, p in enumerate(zeile) if _hell(p) < 80]
    breit = max(schrift) - min(schrift) if schrift else 0
    leer = 175 <= breit <= 195
    if not leer and not 205 <= breit <= 225:
        return None
    pixel = _pixel(_feld(bild, LEFT))
    dauer = _einig([_dauer(_dunkel(pixel, s)) for s in _TINTE])
    return None if dauer is None else (dauer, leer)
