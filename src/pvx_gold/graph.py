"""Der Goldstand über die ganze Season, eine Linie mit einem Punkt je Ablesung.

Gestrichelt geht sie weiter, solange die Arbeiter in Kingsmarch Lohn kosten. Rad,
Ziehen und Doppelklick wie beim Atlas; gezoomt wird nur die Zeit, die Höhe folgt."""

from __future__ import annotations

from datetime import datetime, timedelta

from PySide6.QtCore import QEvent, QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPalette, QPen, QPolygonF
from PySide6.QtWidgets import QMenu, QToolTip, QWidget

from poe_view.extras import api
from pvx_gold.gold_log import Reading, Span, difference, town_at

# Je (dunkles Windows?), gerechnet gegen palette(base): 6,9 und 5,3 : 1.
LINE = {True: "#d9b44a", False: "#8a6500"}
TOWN = {True: "#3fa7d6", False: "#1f6f96"}      # der Teil in Kingsmarch, oben auf dem Inventar
_FLAECHE = 0.12                 # Deckkraft unter der Linie
_FLAECHE_STADT = 0.40
_PUNKTE_AB = 9.0                # im Schnitt so viele Pixel Abstand, sonst nur die Linie
_BOGEN = 40                     # Stücke der gepunkteten Linie
_ENGSTER = timedelta(hours=1)   # weiter hinein geht es nicht
_STUNDE, _TAG = timedelta(hours=1), timedelta(days=1)
_SCHRITTE = [timedelta(minutes=m) for m in (10, 30)] + [n * _STUNDE for n in (1, 3, 6, 12)] + [
    _TAG, 2 * _TAG] + [timedelta(weeks=n) for n in (1, 2, 4, 8, 16, 32)]


def ticks(hoechster: int, tiefster: int = 0) -> list[int]:
    """Runde Werte, der erste höchstens ``tiefster``, der letzte über ``hoechster``."""
    spanne = max(1 if not tiefster else 100, hoechster - tiefster)
    stelle = 10 ** (len(str(spanne)) - 1)
    schritt = next(s for s in (stelle // 5, stelle // 4, stelle // 2, stelle, 2 * stelle, 5 * stelle)
                   if s and spanne / s <= 4)
    return [i * schritt for i in range(tiefster // schritt, hoechster // schritt + 2)]


def short(gold: int) -> str:
    """"1.25M", "250K": An der Achse steht der Wert genau, nicht gerundet."""
    for teiler, zeichen in ((1_000_000, "M"), (1_000, "K")):
        if gold >= teiler:
            return f"{gold / teiler:.9g}{zeichen}"
    return str(gold)


def day(zeit: datetime) -> str:
    return f"{zeit.day} {zeit:%b}"


def when(zeit: datetime, jetzt: datetime) -> str:
    """Heute nur die Uhrzeit."""
    return ("" if zeit.date() == jetzt.date() else f"{day(zeit)}, ") + f"{zeit:%H:%M}"


def ago(dauer: timedelta) -> str:
    stunden = dauer.total_seconds() / 3600
    if stunden < 1:
        return f"{max(1, round(stunden * 60))} min"
    return f"{round(stunden)} h" if stunden < 48 else f"{round(stunden / 24)} days"


class GoldGraph(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.setMinimumHeight(220)
        self.setAttribute(Qt.WidgetAttribute.WA_AlwaysShowToolTips)
        self.setMouseTracking(True)
        self._readings: list[Reading] = []
        self._span: Span | None = None
        self._jetzt = datetime.now()
        self._empty, self._name = "", ""
        self._unter_maus: int | None = None
        self._blick: tuple[datetime, datetime] | None = None    # gezoomt, sonst alles
        self._werte = [0, 1]                                    # die Skala links
        self._zieht: tuple[float, datetime] | None = None

    def show_readings(self, readings: list[Reading], span: Span, jetzt: datetime,
                      name: str, empty: str) -> None:
        if self._span is None or (name, span.start) != (self._name, self._span.start) or not readings:
            self._blick = None
        if readings != self._readings:
            self._unter_maus = None
        self._readings, self._span, self._jetzt = readings, span, jetzt
        self._name, self._empty = name, empty
        self._neu()

    def _neu(self) -> None:
        werte = self._sichtbar()
        unten, oben = min(werte, default=0), max(werte, default=0)
        # Ab 0, solange es der ganzen Season gilt oder die Schwankung groß genug ist.
        self._werte = ticks(oben, unten if self._blick and unten > oben / 2 else 0)
        self.update()

    def forecast(self) -> list[tuple[datetime, int]]:
        """Vom letzten Punkt weiter: die Löhne ab, bis die Arbeit fertig oder die
        Kasse leer ist, danach gleich bis jetzt. Leer ohne laufende Löhne."""
        letzte = self._readings[-1] if self._readings else None
        if letzte is None or not letzte.town or not letzte.wage or not (
                self._span.start <= self._jetzt < self._span.end):
            return []
        ende = letzte.done_at or min(max(self._jetzt, letzte.at),
                                     letzte.town_at + timedelta(hours=letzte.read / letzte.wage))
        ende, zeiten = min(ende, self._span.end), []
        if ende > letzte.at:                    # eine Kurve, die erst steil fällt
            zeiten = [letzte.at + (ende - letzte.at) * (n / _BOGEN) for n in range(1, _BOGEN + 1)]
        if self._jetzt > max(ende, letzte.at):
            zeiten.append(self._jetzt)
        return [(letzte.at, letzte.total), *((t, letzte.gold + town_at(letzte, t)) for t in zeiten)
                ] if zeiten else []

    def _sichtbar(self) -> list[int]:
        """Die Höhen der Linie im Blick, an seinen Rändern dazwischen gerechnet."""
        linie = [(r.at, r.total) for r in self._readings] + self.forecast()[1:]
        if self._blick is None:
            return [wert for _zeit, wert in linie]
        von, bis = self._blick
        werte = [wert for zeit, wert in linie if von <= zeit <= bis]
        for (a, x), (b, y) in zip(linie, linie[1:]):
            werte += [round(x + (y - x) * ((rand - a) / (b - a))) for rand in (von, bis) if a < rand < b]
        return werte or [wert for _zeit, wert in linie]

    # --- Lage -------------------------------------------------------------- #

    def plot(self) -> QRectF:
        masse = self.fontMetrics()
        links = max(masse.horizontalAdvance(t) for t in ("88.8M", *map(short, self._werte))) + 14
        return QRectF(links, 24, max(1, self.width() - links - 18),
                      max(1, self.height() - 24 - masse.height() - 10))

    def x_of(self, zeit: datetime) -> float:
        return self._x(zeit, self.plot())

    def _x(self, zeit: datetime, flaeche: QRectF) -> float:
        von, bis = self.view()
        return flaeche.left() + (zeit - von) / (bis - von) * flaeche.width()

    def view(self) -> tuple[datetime, datetime]:
        return self._blick or (self._span.start, self._span.end)

    def _zeit_bei(self, x: float) -> datetime:
        (von, bis), flaeche = self.view(), self.plot()
        return von + (bis - von) * ((x - flaeche.left()) / flaeche.width())

    def _schauen(self, von: datetime, dauer: timedelta) -> None:
        """Der Blick bleibt in der Season; so lang wie sie ist er keiner mehr."""
        ganz = self._span.end - self._span.start
        dauer = max(dauer, _ENGSTER)
        von = max(self._span.start, min(von, self._span.end - dauer))
        self._blick = None if dauer >= ganz else (von, von + dauer)
        self._neu()

    def zoom_at(self, x: float, faktor: float) -> None:
        """``faktor`` über 1 geht hinein; was unter der Maus ist, bleibt dort."""
        flaeche = self.plot()
        anteil = min(1.0, max(0.0, (x - flaeche.left()) / flaeche.width()))
        von, bis = self.view()
        dauer = max((bis - von) / faktor, _ENGSTER)
        self._schauen(von + (bis - von) * anteil - dauer * anteil, dauer)

    def reset_zoom(self) -> None:
        self._blick = None
        self._neu()

    def _skala(self) -> list[int]:
        return self._werte

    def points(self) -> list[QPointF]:
        """Alles Gold zusammen, die Linie."""
        return self._punkte([(r.at, r.total) for r in self._readings])

    def _punkte(self, stellen: list[tuple[datetime, int]]) -> list[QPointF]:
        flaeche = self.plot()
        return [QPointF(self._x(zeit, flaeche), self._y(wert, flaeche)) for zeit, wert in stellen]

    def _y(self, wert: int, flaeche: QRectF) -> float:
        unten, oben = self._werte[0], self._werte[-1]
        return flaeche.bottom() - (wert - unten) / (oben - unten) * flaeche.height()

    def days(self) -> list[datetime]:
        """Die beschrifteten Zeiten, so viele, wie nebeneinander passen: ganze
        Wochen ab dem Beginn, gezoomt auch Tage und Uhrzeiten."""
        platz = self.fontMetrics().horizontalAdvance("88 Mmm") + 24
        (von, bis), breite = self.view(), self.plot().width()
        schritt = next((s for s in _SCHRITTE if breite * (s / (bis - von)) >= platz), _SCHRITTE[-1])
        ab = self._span.start
        if schritt < timedelta(weeks=1):
            ab = ab.replace(hour=0, minute=0, second=0, microsecond=0)
        n = -((ab - von) // schritt)                # der erste ab ``von``
        zeiten = []
        while (zeit := ab + n * schritt) <= bis:
            zeiten.append(zeit)
            n += 1
        return zeiten

    def reading_at(self, x: float) -> int | None:
        punkte, von, bis = self.points(), *self.view()
        im_blick = [i for i, r in enumerate(self._readings) if von <= r.at <= bis]
        naechster = min(im_blick, key=lambda i: abs(punkte[i].x() - x), default=None)
        return naechster if naechster is not None and abs(punkte[naechster].x() - x) <= 24 else None

    # --- Malen ------------------------------------------------------------- #

    def paintEvent(self, _event) -> None:  # noqa: N802 — Qt-Name
        maler = QPainter(self)
        maler.setRenderHint(QPainter.RenderHint.Antialiasing)
        palette = self.palette()
        grund, text = palette.color(QPalette.ColorRole.Base), palette.color(QPalette.ColorRole.Text)
        leise = api.blend(text, grund, 0.35)
        maler.setPen(Qt.PenStyle.NoPen)
        maler.setBrush(grund)
        maler.drawRoundedRect(QRectF(self.rect()), 6, 6)
        if self._span is None:
            return
        self._tage(maler, leise)
        if not self._readings:
            maler.setPen(text)
            maler.drawText(self.plot(), Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap,
                           self._empty)
            return
        self._raster(maler, leise, api.blend(text, grund, 0.85))
        dunkel = palette.color(QPalette.ColorRole.Window).lightnessF() < 0.5
        self._linie(maler, QColor(LINE[dunkel]), QColor(TOWN[dunkel]), grund, text, leise)

    def _raster(self, maler: QPainter, leise: QColor, gitter: QColor) -> None:
        flaeche, skala, hoch = self.plot(), self._skala(), self.fontMetrics().height()
        for wert in skala:
            y = self._y(wert, flaeche)
            maler.setPen(QPen(gitter, 1))
            maler.drawLine(QPointF(flaeche.left(), y), QPointF(flaeche.right(), y))
            maler.setPen(leise)
            maler.drawText(QRectF(0, y - hoch / 2, flaeche.left() - 8, hoch),
                           Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, short(wert))
        von, bis = self.view()
        if von <= self._jetzt < bis:
            x = self.x_of(self._jetzt)
            maler.setPen(QPen(leise, 1, Qt.PenStyle.DashLine))
            maler.drawLine(QPointF(x, flaeche.top()), QPointF(x, flaeche.bottom()))
            maler.drawText(QRectF(x + 5, flaeche.bottom() - hoch - 2, 80, hoch),
                           Qt.AlignmentFlag.AlignLeft, "now" if self._blick else "today")

    def _tage(self, maler: QPainter, leise: QColor) -> None:
        flaeche, hoch = self.plot(), self.fontMetrics().height()
        maler.setPen(leise)
        tage = self.days()
        uhrzeit = len(tage) > 1 and tage[1] - tage[0] < _TAG
        for tag in tage:
            name = f"{tag:%H:%M}" if uhrzeit and (tag.hour or tag.minute) else day(tag)
            x = self.x_of(tag)
            maler.drawLine(QPointF(x, flaeche.bottom()), QPointF(x, flaeche.bottom() + 4))
            breite = self.fontMetrics().horizontalAdvance(name) + 4
            links = min(max(0.0, x - breite / 2), self.width() - breite)
            maler.drawText(QRectF(links, flaeche.bottom() + 5, breite, hoch),
                           Qt.AlignmentFlag.AlignCenter, name)

    def _legende(self, maler: QPainter, gold: QColor, stadt: QColor, text: QColor) -> None:
        masse, x = self.fontMetrics(), self.plot().left()
        for farbe, name in ((gold, "in your inventory"), (stadt, "in Kingsmarch")):
            maler.setPen(Qt.PenStyle.NoPen)
            maler.setBrush(farbe)
            maler.drawRoundedRect(QRectF(x, 12 - 5, 10, 10), 2, 2)
            maler.setPen(text)
            breite = masse.horizontalAdvance(name) + 4
            maler.drawText(QRectF(x + 15, 12 - masse.height() / 2, breite, masse.height()),
                           Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, name)
            x += 15 + breite + 14

    def _linie(self, maler: QPainter, gold: QColor, stadt: QColor, grund: QColor, text: QColor,
               leise: QColor) -> None:
        flaeche, punkte = self.plot(), self.points()
        unten = flaeche.bottom()
        inventar = self._punkte([(r.at, r.gold) for r in self._readings])
        # Beginnt die Skala nicht bei 0, ist das Inventar abgeschnitten, und die
        # Fläche sähe aus, als läge alles in Kingsmarch.
        flaechen = self._werte[0] == 0
        kasse = flaechen and any(r.town is not None for r in self._readings)
        if kasse:
            self._legende(maler, gold, stadt, text)
        maler.save()
        maler.setClipRect(flaeche.adjusted(-7 if self._blick is None else 0, -20, 7, 1))
        maler.setPen(Qt.PenStyle.NoPen)
        maler.setBrush(QColor.fromRgbF(gold.redF(), gold.greenF(), gold.blueF(), _FLAECHE))
        if flaechen:
            maler.drawPolygon(QPolygonF([QPointF(punkte[0].x(), unten), *inventar,
                                         QPointF(punkte[-1].x(), unten)]))
        if kasse:
            maler.setBrush(QColor.fromRgbF(stadt.redF(), stadt.greenF(), stadt.blueF(), _FLAECHE_STADT))
            maler.drawPolygon(QPolygonF([*punkte, *reversed(inventar)]))
        weiter = self._punkte(self.forecast())
        if weiter:
            maler.setPen(QPen(gold, 2, Qt.PenStyle.DotLine, Qt.PenCapStyle.RoundCap))
            maler.drawPolyline(QPolygonF(weiter))
        maler.setPen(QPen(gold, 2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                          Qt.PenJoinStyle.RoundJoin))
        maler.drawPolyline(QPolygonF(punkte))
        if self._unter_maus is not None:
            x = punkte[self._unter_maus].x()
            maler.setPen(QPen(leise, 1))
            maler.drawLine(QPointF(x, flaeche.top()), QPointF(x, unten))
        eng = (punkte[-1].x() - punkte[0].x()) / len(punkte) < _PUNKTE_AB
        maler.setPen(QPen(grund, 2))
        maler.setBrush(gold)
        for i, punkt in enumerate(punkte):
            if not eng or i in (0, len(punkte) - 1, self._unter_maus):
                maler.drawEllipse(punkt, 5, 5)
        fertig = self._ende()
        if fertig is not None:
            maler.setPen(QPen(gold, 2))
            maler.setBrush(grund)
            maler.drawEllipse(fertig[0], 4, 4)
        maler.restore()
        schilder = [(punkte[-1], *self._schild(punkte[-1], f"{self._readings[-1].total:,}"))]
        if fertig is not None and self._readings[-1].done_at > self._jetzt:
            feld, was = self._schild(*fertig, daneben=True)
            # Wo es nicht hinpasst, reicht die Kachel.
            if not feld.intersects(schilder[0][1]) and feld.right() < self.width():
                schilder.append((fertig[0], feld, was))
        for punkt, feld, was in schilder:
            if flaeche.left() - 1 <= punkt.x() <= flaeche.right() + 1:
                maler.fillRect(feld, grund)     # sonst läuft die Heute-Linie hindurch
                maler.setPen(text)
                maler.drawText(feld, Qt.AlignmentFlag.AlignCenter, was)

    def _ende(self) -> tuple[QPointF, str] | None:
        """Wo die Löhne enden und was dann ist."""
        weiter, letzte = self.forecast(), self._readings[-1]
        if not weiter or letzte.done_at is None or letzte.done_at <= letzte.at:
            return None
        was = "treasury empty" if letzte.dry else "all work complete"
        ende = weiter[_BOGEN]
        return self._punkte([ende])[0], f"{was} {when(ende[0], self._jetzt)}"

    def _schild(self, punkt: QPointF, was: str, daneben: bool = False) -> tuple[QRectF, str]:
        breite, hoch = self.fontMetrics().horizontalAdvance(was) + 4, self.fontMetrics().height()
        if daneben:
            return QRectF(punkt.x() + 9, punkt.y() - hoch / 2, breite, hoch), was
        links = min(max(self.plot().left() + 2, punkt.x() - breite / 2), self.width() - breite - 2)
        return QRectF(links, punkt.y() - hoch - 7, breite, hoch), was

    # --- Maus -------------------------------------------------------------- #

    def tooltip(self, i: int) -> str:
        diese = self._readings[i]
        ca = "≈" if diese.guess else ""
        text = f"{ca}{diese.total:,} gold\n{day(diese.at)}, {diese.at:%H:%M}"
        if diese.town is not None:
            text += f"\n{diese.gold:,} in your inventory\n{ca}{diese.town:,} in Kingsmarch"
            if diese.town_at != diese.at:
                text += f", read {day(diese.town_at)}, {diese.town_at:%H:%M}"
        if i:
            davor = self._readings[i - 1]
            text += f"\n{difference(davor, diese):+,} in {ago(diese.at - davor.at)}"
        return text

    def _zeige_unter_maus(self, i: int | None) -> None:
        if i != self._unter_maus:
            self._unter_maus = i
            self.update()

    def wheelEvent(self, event) -> None:  # noqa: N802 — Qt-Name
        if self._readings:
            self.zoom_at(event.position().x(), 1.4 ** (event.angleDelta().y() / 120))

    def mousePressEvent(self, event) -> None:  # noqa: N802 — Qt-Name
        if event.button() == Qt.MouseButton.LeftButton and self._blick is not None:
            self._zieht = (event.position().x(), self._blick[0])
            self._zeige_unter_maus(None)
            QToolTip.hideText()

    def mouseReleaseEvent(self, _event) -> None:  # noqa: N802 — Qt-Name
        self._zieht = None

    def mouseDoubleClickEvent(self, _event) -> None:  # noqa: N802 — Qt-Name
        self._zieht = None
        self.reset_zoom()

    def mouseMoveEvent(self, event) -> None:  # noqa: N802 — Qt-Name
        if self._zieht is not None and self._blick is not None:
            x, von = self._zieht
            dauer = self._blick[1] - self._blick[0]
            self._schauen(von - dauer * ((event.position().x() - x) / self.plot().width()), dauer)
            return
        i = self.reading_at(event.position().x())
        self._zeige_unter_maus(i)
        if i is None:
            QToolTip.hideText()
        else:
            QToolTip.showText(event.globalPosition().toPoint(), self.tooltip(i), self)

    def event(self, event) -> bool:
        if event.type() == QEvent.Type.Leave:
            self._zeige_unter_maus(None)
        return super().event(event)

    def contextMenuEvent(self, event) -> None:  # noqa: N802 — Qt-Name
        if not self._readings:
            return
        self._zeige_unter_maus(None)
        menue = QMenu(self)
        menue.addAction("🖼 Save as image…").triggered.connect(
            lambda: api.save_widget_image(self, api.file_name("gold", self._name)))
        menue.exec(event.globalPos())
