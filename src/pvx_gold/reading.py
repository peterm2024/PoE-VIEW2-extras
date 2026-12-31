"""Den Goldstand vom Bild des Spiels lesen (ARCHITEKTUR §4.103).

Peter, 2026-12-30: "Mein Gold steht bei mir im Inventar, das ist die
zuverlässigste Quelle." Der Kasten hängt am rechten Rand, immer an derselben
Stelle, auch neben dem Kartengerät. Gelesen wird nur, was wie dieser Kasten
aussieht: goldene Ziffern auf fast schwarzem Grund, rechtsbündig, ein
Trennzeichen je Tausender. Sonst nichts.

Ebenso die Kasse von Kingsmarch ("Treasury Gold") links auf dessen Karte:
dunkle Ziffern auf hellem Papier, dahinter die Münzen, beides zusammen mittig.
Darunter stehen in derselben Schrift "Wage:" und "All work complete in:".

Bei weniger Bildpunkten sind die Striche dünner und blasser, und Nachbarn
berühren sich (Peter, 2026-12-31: "wie können wir das Problem mit der Auflösung
beheben?"). Darum wird jedes Feld feiner aufgelöst, die Schwelle richtet sich
nach der kräftigsten Stelle der Schrift, und was klebt, wird getrennt.
"""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QImage

from poe_view.extras import api

ROWS = 1440                             # auf dieser Höhe sind alle Maße genommen
FIELD = QRect(-820, 735, 112, 26)       # x vom rechten Rand
FEIN = 2                                # so viel feiner wird ein Feld vor dem Lesen
# Zwischen Grund (0) und kräftigster Schrift (1); die mittleren zuerst, zwei gleiche genügen.
_GOLD = (.6, .7, .5, .65, .78, .55, .42, .46, .38, .85, .35)
_TINTE = (.42, .48, .36, .54, .45, .39, .6, .33, .51, .3, .57)      # auf Papier verläuft sie weicher
TOWN = QRect(100, 244, 240, 31)         # x vom linken Rand
WAGE, LEFT = QRect(100, 428, 240, 31), QRect(100, 514, 240, 31)     # "5.610/h", "13:34:19"
TITLE = QRect(100, 475, 240, 28)        # was in dieser Zeit geschieht
# Dazwischen "ADD | REMOVE"; nach dem ersten Klick steht links der gewählte zum
# Bestätigen und rechts "CANCEL". Gold bewegt nur der linke.
TOWN_CONFIRM, TOWN_REMOVE = QRect(55, 333, 163, 40), QRect(228, 333, 163, 40)
_MITTE = 120                            # von Zahl und Münzen zusammen, im Feld
_MUENZE = 7                             # so weit reicht ihr dunkler Rand nach links
_KONTRAST = 50                          # so weit hebt sich Schrift wenigstens ab
_ZIFFER = 8                             # niedriger ist nur das Trennzeichen
_LUECKE = 7                             # breiter ist sie nur zwischen zwei Wörtern
_RECHTS = range(98, 110)                # wo die letzte Ziffer endet


def _feld(bild: QImage, wo: QRect) -> QImage:
    faktor = bild.height() / ROWS
    links = round(wo.x() * faktor) + (bild.width() if wo.x() < 0 else 0)
    teil = bild.copy(links, round(wo.y() * faktor), round(wo.width() * faktor),
                     round(wo.height() * faktor))
    if teil.size() != wo.size() * FEIN:
        teil = teil.scaled(wo.size() * FEIN, Qt.AspectRatioMode.IgnoreAspectRatio,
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
    return sorted((f for f in api.blobs(maske) if len(f) > FEIN * FEIN // 2),
                  key=lambda f: min(p[0] for p in f))


def _ziffern(fleck: list[tuple[int, int]]) -> str | None:
    """Die Ziffer, oder mehrere, die sich berühren: getrennt, wo am wenigsten
    Tinte ist, und nur, wenn dann jeder Teil für sich eine Ziffer ist."""
    x0, y0 = min(p[0] for p in fleck), min(p[1] for p in fleck)
    breit, hoch = _breite(fleck), _hoehe(fleck)
    zeichen = [[0] * breit for _ in range(hoch)]
    for x, y in fleck:
        zeichen[y - y0][x - x0] = 1
    if ziffer := api.digit(zeichen):
        return ziffer
    if breit < .9 * hoch:
        return None
    tinte = [sum(z[x] for z in zeichen) for x in range(breit)]
    schmal = max(5 * FEIN, hoch // 4)               # schmaler ist keine, auch keine 1
    # Alle Stellen, denn auch in der Mitte einer 0 ist wenig Tinte.
    for x in sorted(range(schmal, min(breit - schmal, hoch)), key=tinte.__getitem__):
        links = _ziffern([p for p in fleck if p[0] - x0 < x])
        rechts = _ziffern([p for p in fleck if p[0] - x0 > x]) if links else None
        if rechts:
            return links + rechts
    return None


def _hoehe(fleck: list[tuple[int, int]]) -> int:
    return max(p[1] for p in fleck) - min(p[1] for p in fleck) + 1


def _breite(fleck: list[tuple[int, int]]) -> int:
    return max(p[0] for p in fleck) - min(p[0] for p in fleck) + 1


def _zahl(flecken: list[list[tuple[int, int]]]) -> tuple[int, int, int] | None:
    """(Zahl, Anfang, Ende); nichts, sobald ein Zeichen zweifelt."""
    ziffern, punkte, links, rechts = "", 0, None, 0
    for fleck in flecken:
        if _hoehe(fleck) < _ZIFFER * FEIN:
            punkte += 1
            continue
        neue = _ziffern(fleck)
        if neue is None:
            return None
        ziffern, rechts = ziffern + neue, max(p[0] for p in fleck)
        links = min(p[0] for p in fleck) if links is None else links
    # Fehlt vorn eine Ziffer, stimmen die Trennzeichen meist nicht mehr.
    if not ziffern or punkte != (len(ziffern) - 1) // 3:
        return None
    return int(ziffern), links, rechts


def _einig(hell: list[list[int]], grund: int, schwellen: tuple[float, ...],
           zahl: Callable) -> int | None:
    """Was ``zahl`` bei zwei Schwellen gleich liest. ``grund`` ist die Helligkeit
    des Feldes, die Schrift weicht davon am weitesten ab."""
    abstand = [[abs(h - grund) for h in zeile] for zeile in hell]
    if not abstand or not abstand[0]:
        return None
    kraeftig = sorted(a for zeile in abstand for a in zeile)[-8 * FEIN * FEIN:][0]
    if kraeftig < _KONTRAST:
        return None
    gelesen: set[int] = set()
    for anteil in schwellen:
        wert = zahl(_flecken([[int(a > kraeftig * anteil) for a in zeile] for zeile in abstand]))
        if wert is not None and wert in gelesen:
            return wert
        gelesen.add(wert)
    return None


def _brauchbar(bild: QImage) -> bool:
    return bild.height() >= 100 and bild.width() >= bild.height()


def read_gold(bild: QImage) -> int | None:
    """``None``, wenn das Inventar nicht offen ist oder etwas unsicher bleibt."""
    if not _brauchbar(bild):
        return None
    pixel = _pixel(_feld(bild, FIELD))
    hell = [[_hell(p) for p in zeile] for zeile in pixel]
    alle = sorted(h for zeile in hell for h in zeile)
    grund = alle[len(alle) // 2]
    schrift = [p for zeile in pixel for p in zeile if _hell(p) > max(_KONTRAST, alle[-1] * .6)]
    if grund > 30 or not schrift or sum(p[0] - p[2] for p in schrift) < 40 * len(schrift):
        return None

    def zahl(flecken: list) -> int | None:
        g = _zahl(flecken)
        return g[0] if g and g[2] // FEIN in _RECHTS else None
    return _einig(hell, grund, _GOLD, zahl)


def _vor_muenzen(bild: QImage, wo: QRect, zahl: Callable) -> int | None:
    """Die Zahl vor den Münzen; ``zahl`` macht aus Flecken (Zahl, Anfang, Ende)."""
    pixel = _pixel(_feld(bild, wo))
    muenzen = [x for zeile in pixel for x, p in enumerate(zeile) if p[0] - p[2] > 50]
    papier = _papier(pixel)
    if (not 60 <= len(muenzen) / FEIN ** 2 <= 400 or max(muenzen) - min(muenzen) > 40 * FEIN
            or papier is None):
        return None
    bis = max(0, min(muenzen) - _MUENZE * FEIN)

    def mittig(flecken: list) -> int | None:
        # Beides steht zusammen mittig: Fehlt eine Ziffer, stimmt die Mitte nicht.
        g = zahl(flecken)
        return g[0] if g and _in_der_mitte(g[1], max(muenzen)) else None
    return _einig([[min(papier, _hell(p)) for p in zeile[:bis]] for zeile in pixel], papier,
                  _TINTE, mittig)


def _papier(pixel: list) -> int | None:
    alle = sorted(_hell(p) for zeile in pixel for p in zeile)
    return alle[len(alle) // 2] if 130 < alle[len(alle) // 2] < 210 else None


def _in_der_mitte(links: int, rechts: int) -> bool:
    return abs((links + rechts) / 2 / FEIN - _MITTE) <= 2.5


def read_town(bild: QImage) -> int | None:
    """Das Gold in der Kasse von Kingsmarch; ``None``, wenn die Karte nicht
    offen ist oder etwas unsicher bleibt."""
    return _vor_muenzen(bild, TOWN, _zahl) if _brauchbar(bild) else None


def _lohn(flecken: list[list[tuple[int, int]]]) -> tuple[int, int, int] | None:
    """Wie ``_zahl``, dahinter "/h": ein Strich, der nach rechts steigt, höher als
    alles andere, und ein Buchstabe, der in Stamm und Bogen zerfallen sein darf.
    Sonst fehlt vielleicht eine Ziffer."""
    if len(flecken) < 3:
        return None
    wo = max(range(len(flecken)), key=lambda i: _hoehe(flecken[i]))
    strich, h = flecken[wo], [p for f in flecken[wo + 1:] for p in f]
    oben, unten, hoch = min(p[1] for p in strich), max(p[1] for p in strich), _hoehe(strich)
    steigt = max(x for x, y in strich if y == oben) - min(x for x, y in strich if y == unten)
    # Breiter: Am Strich klebt eine Ziffer, die sonst fehlte.
    if (hoch < _ZIFFER * FEIN or steigt < 3 * FEIN or _breite(strich) > .4 * hoch
            or not 1 <= len(flecken) - 1 - wo <= 2 or len(h) < 2 * _ZIFFER * FEIN):
        return None
    return _zahl(flecken[:wo])


def read_wage(bild: QImage) -> int | None:
    """Was die Arbeiter je Stunde kosten."""
    return _vor_muenzen(bild, WAGE, _lohn) if _brauchbar(bild) else None


def _dauer(flecken: list[list[tuple[int, int]]]) -> int | None:
    """"13:34:19" in Sekunden. Ein Doppelpunkt sind zwei Punkte übereinander."""
    teile: list[list] = [[]]
    punkte = 0
    for fleck in flecken:
        if _hoehe(fleck) >= _ZIFFER * FEIN:
            teile[-1].append(fleck)
            continue
        punkte += 1
        if punkte % 2:
            teile.append([])
        elif teile[-1]:
            return None
    if len(teile) != 3 or not all(teile):
        return None
    zahlen = [[_ziffern(f) for f in t] for t in teile]
    if any(None in z for z in zahlen):
        return None
    stunden, minuten, sekunden = ("".join(z) for z in zahlen)       # ohne Trennzeichen
    if len(minuten) != 2 or len(sekunden) != 2 or max(minuten, sekunden) > "59":
        return None
    if not _in_der_mitte(min(p[0] for p in teile[0][0]), max(p[0] for p in teile[2][-1])):
        return None
    return int(stunden) * 3600 + int(minuten) * 60 + int(sekunden)


def read_left(bild: QImage) -> tuple[int, bool] | None:
    """Sekunden, bis die Arbeit fertig ist oder (``True``) die Kasse leer. ``None``
    auch beim Strich: Dann arbeitet niemand."""
    if not _brauchbar(bild):
        return None
    # "Treasury empty in:" oder "All work complete in:". Wie breit das ist, hängt an der
    # Auflösung (215 bei 1440 und 1080 Zeilen, 195 bei 600), die erste Lücke zwischen
    # zwei Wörtern liegt immer bei 46 oder 11 Hundertsteln.
    schrift = sorted({x for zeile in _pixel(_feld(bild, TITLE)) for x, p in enumerate(zeile)
                      if _hell(p) < 80})
    breit = schrift[-1] - schrift[0] if schrift else 0
    if not 160 <= breit / FEIN <= 235:
        return None
    wort = next((a - schrift[0] for a, b in zip(schrift, schrift[1:]) if b - a > _LUECKE * FEIN), 0) / breit
    leer = .4 < wort < .52
    if not leer and not .06 < wort < .16:
        return None
    pixel = _pixel(_feld(bild, LEFT))
    papier = _papier(pixel)
    dauer = None if papier is None else _einig(
        [[min(papier, _hell(p)) for p in zeile] for zeile in pixel], papier, _TINTE, _dauer)
    return None if dauer is None else (dauer, leer)
