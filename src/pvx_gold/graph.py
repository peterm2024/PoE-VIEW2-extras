"""Der Goldstand über die ganze Season, eine Linie mit einem Punkt je Ablesung."""

from __future__ import annotations

from datetime import datetime, timedelta

from PySide6.QtCore import QEvent, QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPalette, QPen, QPolygonF
from PySide6.QtWidgets import QMenu, QToolTip, QWidget

from poe_view.extras import api
from pvx_gold.gold_log import Reading, Span, difference

# Je (dunkles Windows?), gerechnet gegen palette(base): 6,9 und 5,3 : 1.
LINE = {True: "#d9b44a", False: "#8a6500"}
TOWN = {True: "#3fa7d6", False: "#1f6f96"}      # der Teil in Kingsmarch, oben auf dem Inventar
_FLAECHE = 0.12                 # Deckkraft unter der Linie
_FLAECHE_STADT = 0.40
_PUNKTE_AB = 9.0                # im Schnitt so viele Pixel Abstand, sonst nur die Linie


def ticks(hoechster: int) -> list[int]:
    """Runde Werte ab 0, der letzte liegt über ``hoechster``."""
    stelle = 10 ** max(0, len(str(max(1, hoechster))) - 1)
    schritt = next(s for s in (stelle // 5, stelle // 4, stelle // 2, stelle, 2 * stelle, 5 * stelle)
                   if s and hoechster / s <= 4)
    return [i * schritt for i in range(hoechster // schritt + 2)]


def short(gold: int) -> str:
    """"1.25M", "250K": An der Achse steht der Wert genau, nicht gerundet."""
    for teiler, zeichen in ((1_000_000, "M"), (1_000, "K")):
        if gold >= teiler:
            return f"{gold / teiler:g}{zeichen}"
    return str(gold)


def day(zeit: datetime) -> str:
    return f"{zeit.day} {zeit:%b}"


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

    def show_readings(self, readings: list[Reading], span: Span, jetzt: datetime,
                      name: str, empty: str) -> None:
        self._readings, self._span, self._jetzt = readings, span, jetzt
        self._name, self._empty, self._unter_maus = name, empty, None
        self.update()

    # --- Lage -------------------------------------------------------------- #

    def plot(self) -> QRectF:
        masse = self.fontMetrics()
        links = masse.horizontalAdvance("88.8M") + 14
        return QRectF(links, 24, max(1, self.width() - links - 18),
                      max(1, self.height() - 24 - masse.height() - 10))

    def x_of(self, zeit: datetime) -> float:
        flaeche, dauer = self.plot(), self._span.end - self._span.start
        return flaeche.left() + (zeit - self._span.start) / dauer * flaeche.width()

    def _skala(self) -> list[int]:
        return ticks(max((r.total for r in self._readings), default=0))

    def points(self) -> list[QPointF]:
        """Alles Gold zusammen, die Linie."""
        return self._punkte([r.total for r in self._readings])

    def _punkte(self, werte: list[int]) -> list[QPointF]:
        flaeche, oben = self.plot(), self._skala()[-1]
        return [QPointF(self.x_of(r.at), flaeche.bottom() - wert / oben * flaeche.height())
                for r, wert in zip(self._readings, werte, strict=True)]

    def days(self) -> list[datetime]:
        """Die beschrifteten Tage: ganze Wochen ab dem Beginn, so viele, wie
        nebeneinander passen."""
        platz = self.fontMetrics().horizontalAdvance("88 Mmm") + 24
        wochen = max(1, round((self._span.end - self._span.start) / timedelta(weeks=1)))
        je = next((n for n in (1, 2, 4, 8, 16) if self.plot().width() / (wochen / n) >= platz), 32)
        tage = [self._span.start + timedelta(weeks=n) for n in range(0, wochen + 1, je)]
        return [t for t in tage if t <= self._span.end]

    def reading_at(self, x: float) -> int | None:
        punkte = self.points()
        naechster = min(range(len(punkte)), key=lambda i: abs(punkte[i].x() - x), default=None)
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
            y = flaeche.bottom() - wert / skala[-1] * flaeche.height()
            maler.setPen(QPen(gitter, 1))
            maler.drawLine(QPointF(flaeche.left(), y), QPointF(flaeche.right(), y))
            maler.setPen(leise)
            maler.drawText(QRectF(0, y - hoch / 2, flaeche.left() - 8, hoch),
                           Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, short(wert))
        if self._span.start <= self._jetzt < self._span.end:
            x = self.x_of(self._jetzt)
            maler.setPen(QPen(leise, 1, Qt.PenStyle.DashLine))
            maler.drawLine(QPointF(x, flaeche.top()), QPointF(x, flaeche.bottom()))
            maler.drawText(QRectF(x + 5, flaeche.bottom() - hoch - 2, 80, hoch),
                           Qt.AlignmentFlag.AlignLeft, "today")

    def _tage(self, maler: QPainter, leise: QColor) -> None:
        flaeche, hoch = self.plot(), self.fontMetrics().height()
        maler.setPen(leise)
        for tag in self.days():
            x = self.x_of(tag)
            maler.drawLine(QPointF(x, flaeche.bottom()), QPointF(x, flaeche.bottom() + 4))
            breite = self.fontMetrics().horizontalAdvance(day(tag)) + 4
            links = min(max(0.0, x - breite / 2), self.width() - breite)
            maler.drawText(QRectF(links, flaeche.bottom() + 5, breite, hoch),
                           Qt.AlignmentFlag.AlignCenter, day(tag))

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
        inventar = self._punkte([r.gold for r in self._readings])
        maler.setPen(Qt.PenStyle.NoPen)
        maler.setBrush(QColor.fromRgbF(gold.redF(), gold.greenF(), gold.blueF(), _FLAECHE))
        maler.drawPolygon(QPolygonF([QPointF(punkte[0].x(), unten), *inventar,
                                     QPointF(punkte[-1].x(), unten)]))
        if any(r.town is not None for r in self._readings):
            maler.setBrush(QColor.fromRgbF(stadt.redF(), stadt.greenF(), stadt.blueF(), _FLAECHE_STADT))
            maler.drawPolygon(QPolygonF([*punkte, *reversed(inventar)]))
            self._legende(maler, gold, stadt, text)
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
        letzter, wert = punkte[-1], f"{self._readings[-1].total:,}"
        breite, hoch = self.fontMetrics().horizontalAdvance(wert) + 4, self.fontMetrics().height()
        links = min(max(flaeche.left() + 2, letzter.x() - breite / 2), self.width() - breite - 2)
        schild = QRectF(links, letzter.y() - hoch - 7, breite, hoch)
        maler.fillRect(schild, grund)           # sonst läuft die Heute-Linie hindurch
        maler.setPen(text)
        maler.drawText(schild, Qt.AlignmentFlag.AlignCenter, wert)

    # --- Maus -------------------------------------------------------------- #

    def tooltip(self, i: int) -> str:
        diese = self._readings[i]
        text = f"{diese.total:,} gold\n{day(diese.at)}, {diese.at:%H:%M}"
        if diese.town is not None:
            text += f"\n{diese.gold:,} in your inventory\n{diese.town:,} in Kingsmarch"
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

    def mouseMoveEvent(self, event) -> None:  # noqa: N802 — Qt-Name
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
