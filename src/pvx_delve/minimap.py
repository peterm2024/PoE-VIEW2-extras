"""Die Mini-Karte am rechten Rand des Delve-Fensters: der Hauptschacht und
die gegangenen Wege. Der Maßstab ändert sich nie von selbst, nur mit dem
Mausrad; was nicht hineinpasst, holt man mit der Maus heran (Peter,
2026-12-29: "Wir sollten den Zoom-Level der Minikarte nicht ändern, aber den
sichtbaren Ausschnitt mit der Maus verschieben können"). Bis dahin
schrumpfte sie, bis alles hineinpasste: Zwei Seitenwege, 26 Knoten links und
12 rechts, drückten die ganze Mine auf 90 Pixel Breite zusammen.

Peter, 2026-12-20: "eine Art Mini-Map von unserer Mine […] mit dem aktuellen
Hauptstrang und der Tiefe. Reines Eye-Candy, momentan ohne Funktion." Links
steht zu jeder Tiefe der Skala der Monsterlevel (ebenfalls sein Wunsch).

Quer gilt derselbe Maßstab wie abwärts, sonst stimmten die Winkel nicht.
Woher die Wege kommen: §mine. Der Grund ist immer dunkel, auch unter
einem hellen Windows: Das Gelb der Wege wäre auf Weiß nicht zu sehen."""

from __future__ import annotations

import math

from PySide6.QtCore import QEvent, QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QImage, QLinearGradient, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import QMenu, QToolTip, QWidget

from poe_view.extras.api import LONG_SIDE, file_name, save_widget_image
from pvx_delve.depth import best_range, depth_range, monster_level, shares
from pvx_delve.mine import STEP, MineMap

GROUND = "#15130f"
PATH = "#e0b93a"
# Die beiden Skalen (Peter: Tiefe "eher blau-grau-grün", Monsterlevel
# "rot-braun"). Kontrast zum Grund 8,1 und 6,7, auf dem vollen Grün 5,6 und
# 4,5.
DEPTH_TEXT, LEVEL_TEXT = "#8db3ae", "#d08a6c"
SHAFT = "#4a443a"
HERE = "#ff6a45"
WIDTH = 164
# Pixel je Tiefe. So passt quer hinein, was auch die Karte im Spiel zeigt (elf
# Knoten), und in ein Fenster von 1250 Pixeln Höhe die Mine bis Tiefe 150.
SCALE = 8.0
# Mit dem Mausrad halb bis doppelt so groß (Peter: "Evtl auch ein
# Mausrad-Zoom, aber in maßen"), je Raste ein Viertel mehr.
SCALE_MIN, SCALE_MAX, _RASTE = SCALE / 2, SCALE * 2, 1.25
# Das Grün der besten Tiefe, und wie schnell es daneben nachlässt: Auf 70 %
# der XP wären 70 % davon kaum vom vollen zu unterscheiden, mit der dritten
# Potenz bleibt ein Drittel. Satt statt hell, sonst litte die Schrift.
GREEN, _ABFALL = "#0f3b12", 3
LEVEL_TITLE, DEPTH_TITLE = "Level", "Depth"
# So viele Tiefen unter dem Tiefsten bleiben zu sehen.
_LUFT = 6
_STUFEN = (5, 10, 25, 50, 100, 250, 500, 1000, 2500)


class MineMapView(QWidget):
    """Leeren lässt sich die Karte bewusst nicht per Klick (Peter,
    2026-12-25: "Ich bin kein Fan davon sowas direkt per Klick löschen zu
    können"), sondern nur, indem man ihre Datei löscht (§mine.map_path)."""

    def __init__(self) -> None:
        super().__init__()
        self.setFixedWidth(WIDTH)
        self.setMouseTracking(True)
        self._mine = MineMap()
        self.image_league = ""              # für den Dateinamen beim Speichern
        self._level = 0
        self._links = self._rechts = self._unten = 0
        # Die Stelle der Mine in der Mitte des Ausschnitts, in Tiefen.
        self._mitte = (0.0, 0.0)
        self._je = SCALE
        self._stand: tuple = ()             # wofür er zuletzt eingestellt wurde
        self._zug: tuple[QPointF, tuple[float, float]] | None = None
        self.setCursor(Qt.CursorShape.OpenHandCursor)

    def set_map(self, mine: MineMap, character_level: int) -> None:
        """``character_level`` 0 = unbekannt, dann bleibt der Grund schwarz."""
        self._mine, self._level = mine, character_level
        # Alles, was zu sehen sein soll — der angeklickte Knoten gehört zu
        # keinem gegangenen Weg und liegt oft tiefer als jeder.
        alle = [(0, 0), *mine.cells, *mine.nodes, *([mine.here] if mine.here else [])]
        self._links, self._rechts = min(x for x, _y in alle), max(x for x, _y in alle)
        self._unten = max(y for _x, y in alle)
        # Nur ein neuer Standort oder eine andere Liga holt den Ausschnitt
        # zurück: Das Fenster zeichnet sich auch zwischendurch neu.
        stand = (self.image_league, mine.here)
        if stand != self._stand:
            self._stand = stand
            self.go_home()
        self.update()

    # --- Ausschnitt ------------------------------------------------------- #

    def scale(self) -> float:
        """Pixel je Tiefe."""
        return self._je

    def go_home(self) -> None:
        """Zum zuletzt angeklickten Knoten, ohne ihn zum Schacht ganz unten."""
        x, y = self._mine.here or (0, self._unten)
        self._mitte = x / STEP, y / STEP
        self.update()

    def _halb(self) -> tuple[float, float]:
        """Halbe Breite und Höhe des Ausschnitts, in Tiefen."""
        flaeche = self._flaeche()
        return flaeche.width() / 2 / self._je, flaeche.height() / 2 / self._je

    def center(self) -> tuple[float, float]:
        """Die Mitte, so begrenzt, dass nie Leere zu sehen ist, solange es noch
        etwas zu zeigen gibt. Erst beim Lesen: Das Fenster ändert seine Höhe."""
        (hx, hy), (x, y) = self._halb(), self._mitte
        links, rechts = self._links / STEP - 1 + hx, self._rechts / STEP + 1 - hx
        # Passt alles hinein, steht der Schacht in der Mitte, soweit es geht.
        x = min(max(x, links), rechts) if links <= rechts else min(max(0.0, rechts), links)
        return x, max(hy, min(y, self.deepest() - hy))

    def hidden_sides(self) -> tuple[bool, bool]:
        """Ob links oder rechts noch Wege liegen, die man nicht sieht."""
        x, halb = self.center()[0], self._halb()[0]
        return self._links / STEP < x - halb, self._rechts / STEP > x + halb

    # --- Maßstab ---------------------------------------------------------- #

    def deepest(self) -> float:
        bester = best_range(self._level)
        return max(self._unten / STEP, bester[1] if bester else 0, 20) + _LUFT

    def _flaeche(self) -> QRectF:
        """Links und rechts bleibt Platz für die Zahlen, oben für die
        Überschriften."""
        m = self.fontMetrics()
        links = m.horizontalAdvance(LEVEL_TITLE) + 8
        rechts = max(m.horizontalAdvance(DEPTH_TITLE),
                     m.horizontalAdvance(str(round(self.deepest())))) + 8
        oben = m.height() * 1.5 + 6
        return QRectF(links, oben, max(1, self.width() - links - rechts),
                      max(1, self.height() - oben - 8))

    def _null(self) -> QPointF:
        """Wo Tiefe 0 auf dem Schacht liegt, oft außerhalb des Ausschnitts."""
        x, y = self.center()
        return self._flaeche().center() - QPointF(x, y) * self._je

    def point(self, x: float, y: float) -> QPointF:
        """Wo ein Rasterpunkt der Karte auf dem Bildschirm liegt."""
        return self._null() + QPointF(x, y) * (self._je / STEP)

    def depth_at(self, y: float) -> int:
        return max(0, round((y - self._null().y()) / self._je))

    # --- Malen ------------------------------------------------------------ #

    def _gruen(self, oben: float, je: float) -> QLinearGradient | None:
        """Von Schwarz nach Grün, je mehr XP eine Tiefe verspricht (Peter,
        2026-12-20: "nicht so hart markieren sondern einen Farbverlauf").
        Jeder Monsterlevel setzt seinen Wert in die Mitte seiner Tiefen."""
        anteile = shares(self._level)
        if not anteile:
            return None
        tiefste = self.deepest()
        verlauf = QLinearGradient(0, oben, 0, oben + tiefste * je)
        for level, anteil in anteile.items():
            von, bis = depth_range(level)
            stelle = (von + bis) / 2 / tiefste
            if stelle <= 1:
                farbe = QColor(GREEN)
                farbe.setAlphaF(anteil ** _ABFALL)
                verlauf.setColorAt(stelle, farbe)
        return verlauf

    def paintEvent(self, _event) -> None:  # noqa: N802 — Qt-Name
        maler = QPainter(self)
        maler.setRenderHint(QPainter.RenderHint.Antialiasing)
        maler.fillRect(self.rect(), QColor(GROUND))
        flaeche, je = self._flaeche(), self._je
        x0, oben = self._null().x(), self._null().y()
        gruen = self._gruen(oben, je)
        if gruen is not None:
            maler.fillRect(QRectF(0, flaeche.top(), self.width(),
                                  self.height() - flaeche.top()), gruen)
        self._skala(maler, flaeche, oben, je)
        self._pfeile(maler, flaeche)
        # Die Wege verschwinden am Rand unter den Zahlen und Überschriften.
        maler.setClipRect(flaeche.adjusted(0, -4, 0, 8))
        # Der Schacht reicht bis zum tiefsten bekannten Knoten auf ihm. Was
        # darüber nie auf einem Bild war, zeigt nur er.
        unten = max((y for x, y in self._mine.cells if abs(x) <= 1), default=0) / STEP * je
        maler.setPen(QPen(QColor(SHAFT), 5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.FlatCap))
        maler.drawLine(QPointF(x0, oben), QPointF(x0, oben + unten))
        punkt = je / STEP
        breit = max(punkt, 1.2)
        maler.setPen(Qt.PenStyle.NoPen)
        maler.setBrush(QColor(PATH))
        for x, y in self._mine.cells:
            maler.drawRect(QRectF(x0 + x * punkt - breit / 2, oben + y * punkt - breit / 2,
                                  breit, breit))
        radius = min(4.0, max(1.5, je * 0.28))
        for x, y in self._mine.nodes:
            maler.drawEllipse(QPointF(x0 + x * punkt, oben + y * punkt), radius, radius)
        if self._mine.here is not None:
            m = QPointF(x0 + self._mine.here[0] * punkt, oben + self._mine.here[1] * punkt)
            r = radius + 2.5
            maler.setPen(QPen(QColor(GROUND), 1))
            maler.setBrush(QColor(HERE))
            maler.drawPolygon(QPolygonF([m + QPointF(0, -r), m + QPointF(r, 0),
                                         m + QPointF(0, r), m + QPointF(-r, 0)]))

    def _pfeile(self, maler: QPainter, flaeche: QRectF) -> None:
        """Am Rand, wo es weitergeht — sonst wüsste niemand vom Ziehen."""
        maler.setPen(Qt.PenStyle.NoPen)
        maler.setBrush(QColor(PATH))
        y = 3 + self.fontMetrics().height() / 2
        for da, x, nach in zip(self.hidden_sides(), (flaeche.left() + 14, flaeche.right() - 14),
                               (-6, 6)):
            if da:
                maler.drawPolygon(QPolygonF([QPointF(x + nach, y), QPointF(x, y - 5),
                                             QPointF(x, y + 5)]))

    def _skala(self, maler: QPainter, flaeche: QRectF, oben: float, je: float) -> None:
        stufe = next((s for s in _STUFEN if s * je >= 36), _STUFEN[-1])
        hoch = self.fontMetrics().height()
        rechts, links = flaeche.right(), flaeche.left()
        mitte = Qt.AlignmentFlag.AlignVCenter
        for x, farbe, seite, titel, wert in (
                (links - 1, LEVEL_TEXT, Qt.AlignmentFlag.AlignLeft, LEVEL_TITLE, monster_level),
                (rechts - 3, DEPTH_TEXT, Qt.AlignmentFlag.AlignRight, DEPTH_TITLE, int)):
            maler.setPen(QColor(farbe))
            spalte = QRectF(4, 3, self.width() - 8, hoch)
            maler.drawText(spalte, seite | mitte, titel)
            for tiefe in range(0, int(self.deepest()) + 1, stufe):
                y = oben + tiefe * je
                if not flaeche.top() - 1 <= y <= flaeche.bottom() + 1:
                    continue
                maler.drawLine(QPointF(x, y), QPointF(x + 4, y))
                spalte.moveTop(y - hoch / 2)
                maler.drawText(spalte, seite | mitte, str(wert(tiefe)))

    # --- Maus ------------------------------------------------------------- #

    def mousePressEvent(self, event) -> None:  # noqa: N802 — Qt-Name
        if event.button() == Qt.MouseButton.LeftButton:
            self._zug = event.position(), self.center()
            self.setCursor(Qt.CursorShape.ClosedHandCursor)

    def mouseMoveEvent(self, event) -> None:  # noqa: N802 — Qt-Name
        if self._zug is not None:
            von, (x, y) = self._zug
            weg = (event.position() - von) / self._je
            self._mitte = x - weg.x(), y - weg.y()
            self.update()

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802 — Qt-Name
        if event.button() == Qt.MouseButton.LeftButton:
            self._zug = None
            self.setCursor(Qt.CursorShape.OpenHandCursor)

    def mouseDoubleClickEvent(self, event) -> None:  # noqa: N802 — Qt-Name
        if event.button() == Qt.MouseButton.LeftButton:
            self._je = SCALE
            self.go_home()

    def wheelEvent(self, event) -> None:  # noqa: N802 — Qt-Name
        """Um die Stelle unter der Maus, die bleibt stehen."""
        event.accept()
        neu = self._je * _RASTE ** (event.angleDelta().y() / 120)
        neu = min(max(neu, SCALE_MIN), SCALE_MAX)
        ab = event.position() - self._flaeche().center()
        (x, y), mehr = self.center(), 1 / self._je - 1 / neu
        self._je, self._mitte = neu, (x + ab.x() * mehr, y + ab.y() * mehr)
        # Mitten im Ziehen gilt ab hier der neue Maßstab.
        if self._zug is not None:
            self._zug = event.position(), self.center()
        self.update()

    def event(self, event) -> bool:  # noqa: N802 — Qt-Name
        if event.type() == QEvent.Type.ToolTip:
            QToolTip.showText(event.globalPos(), self.tooltip_at(event.pos().y()), self)
            return True
        return super().event(event)

    def tooltip_at(self, y: float) -> str:
        tiefe = self.depth_at(y)
        text = f"Depth {tiefe} · monster level {monster_level(tiefe)}\n"
        anteil = shares(self._level).get(monster_level(tiefe))
        if anteil is not None:
            text += f"About {anteil:.0%} of the best XP for level {self._level}\n"
        text += "\n"
        if self._mine.empty:
            return text + ("Your mine appears here. Click the ring on a node of the\n"
                           "Subterranean Chart: the paths you have walked are read\n"
                           "from that picture.")
        return text + ("The paths you have walked, to scale, put together from the\n"
                       "pictures of the Subterranean Chart the ring takes. Every click\n"
                       "adds what is visible; zoom the chart out to add more at once.\n"
                       "Drag to move the view, mouse wheel to zoom, double-click to\n"
                       "return to the red node.\n"
                       "Red: the node you last clicked.\n"
                       "Green: where the XP is, the greener the better (calculated\n"
                       "from monster XP, level penalty and monster life).\n"
                       "Left: the monster level at that depth.")

    def contextMenuEvent(self, event) -> None:  # noqa: N802 — Qt-Name
        menue = self.context_menu()
        if menue is not None:
            menue.exec(event.globalPos())

    def context_menu(self) -> QMenu | None:
        """Nur "Save as image…" (Peter, 2026-12-25: "die Delve-Grafik/Mine
        per Rechtsklick als Grafik speicherbar machen") — kein Leeren."""
        if self._mine.empty:
            return None
        menue = QMenu(self)
        menue.addAction("🖼 Save as image…").triggered.connect(
            lambda: save_widget_image(self, file_name("delve-mine", self.image_league),
                                      render=self.image))
        return menue

    def image(self) -> QImage:
        """Immer die ganze Mine, gleich welcher Ausschnitt zu sehen ist."""
        ganz = MineMapView()
        ganz.setFont(self.font())
        ganz.set_map(self._mine, self._level)
        rand = ganz.width() - ganz._flaeche().width()
        breit = max(WIDTH, math.ceil(rand + ((self._rechts - self._links) / STEP + 2) * SCALE))
        hoch = math.ceil(ganz._flaeche().top() + 8 + ganz.deepest() * SCALE)
        ganz.setFixedSize(breit, hoch)
        faktor = LONG_SIDE / max(breit, hoch)
        bild = QImage(round(breit * faktor), round(hoch * faktor), QImage.Format.Format_RGB32)
        bild.setDevicePixelRatio(faktor)
        ganz.render(bild)
        return bild
