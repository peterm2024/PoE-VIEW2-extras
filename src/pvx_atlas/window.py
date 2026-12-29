"""Das Atlas-Fenster: jede Karte an ihrer Stelle, mit Linien, Stand und
Stufe (§4.80). Peter, 2026-12-25, zum Entwurf: "Entwurf passt."

Gezeichnet wird in den Koordinaten der Lage (poedb), mal ``_SKALA``, und
das Ganze dann ins Fenster eingepasst — Schrift und Kreise wachsen mit.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime

from PySide6.QtCore import QEvent, QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import (QColor, QFont, QFontMetricsF, QImage, QPainter, QPen, QPolygonF,
                           QTransform)
from PySide6.QtWidgets import (QComboBox, QDialog, QHBoxLayout, QLabel, QLineEdit, QMenu, QPushButton,
                               QToolTip, QVBoxLayout, QWidget)

from pvx_atlas import labels, model
from pvx_atlas.layouts import (CACHE, ENCOUNTER, KIND_LABELS, LAYOUTS, LEAGUE, MAP, PANTHEON, SLOT,
                               SULPHITE, TOME, UNIQUE, Layout)
from poe_view.extras.api import (LONG_SIDE, file_name, format_duration, load_seasons,
                                 remember_window, save_widget_image, show_in_taskbar, xp_per_hour_text)

_SKALA = 1.6
_RAND = 20                      # um alles, Namen eingeschlossen

GRUND = QColor("#1b1f24")
FERTIG, BETRETEN, OFFEN = QColor("#86d67a"), QColor("#ffd166"), QColor("#6b7580")
LINIE, LINIE_FERTIG = QColor("#3a4048"), QColor("#4a6b45")
SCHRIFT, SCHRIFT_FERTIG = QColor("#e6e6e6"), QColor("#9aa3ad")
# Sonderknoten nach Art; gefüllt = in dieser Season betreten.
ART_FARBE = {UNIQUE: QColor("#e0a060"), ENCOUNTER: QColor("#c39bd3"),
             LEAGUE: QColor("#6cc4c4")}
SONDER = QColor("#d8dde3")
# Der Goldrand um Karten mit Atlas-Punkt: Den gibt es für das erfüllte
# Bonusziel (Peter, 2026-12-29: "mit einem goldenen Rand"). Zum Grün darin
# ΔE 33. Der rote Ring steht frei um die laufende Karte, 5,1 : 1 zum Grund.
BONUS, LAUFEND, TREFFER = QColor("#f5b800"), QColor("#ff4d4d"), QColor("#ffffff")
# Was in der Karte ist, als kleines Zeichen rechts oben am Knoten: Farbe wie im
# Spiel, dazu je eine eigene Form.
INHALT_FARBE = {SULPHITE: QColor("#ffe14d"), CACHE: QColor("#ff6a5c"), TOME: QColor("#ead6ae"),
                PANTHEON: QColor("#5fd3dc")}
INHALT_FORM = {SULPHITE: "⬢", CACHE: "▲", TOME: "■", PANTHEON: "✚"}
_R_INHALT = 6
_BLASS = 0.18                   # so deutlich bleibt, was die Suche nicht meint
_R_KARTE, _R_SONDER, _R_SLOT = 11, 6, 4
_RING_TREFFER, _RING_LAUFEND = 4, 7      # Abstand der Ringe vom Knoten


_K = 0.38                       # halbe Breite der Balken im Kreuz
_ECKEN = {
    SULPHITE: ((0, -1.05), (0.95, -0.52), (0.95, 0.52), (0, 1.05), (-0.95, 0.52), (-0.95, -0.52)),
    CACHE: ((0, -1.1), (1.1, 0.85), (-1.1, 0.85)),
    TOME: ((-0.9, -0.9), (0.9, -0.9), (0.9, 0.9), (-0.9, 0.9)),
    PANTHEON: ((-_K, -1.1), (_K, -1.1), (_K, -_K), (1.1, -_K), (1.1, _K), (_K, _K), (_K, 1.1),
               (-_K, 1.1), (-_K, _K), (-1.1, _K), (-1.1, -_K), (-_K, -_K)),
}


def _schrift(art: str, fett: bool = False) -> QFont:
    """In Pixeln, damit Fenster und Bilddatei gleich aussehen, und ohne
    Hinting: Es rundet jeden Buchstaben auf ganze Pixel VOR dem Skalieren,
    dann stehen sie im Bild ungleich weit auseinander."""
    f = QFont("Segoe UI")
    f.setPixelSize(11 if art == MAP else 10)
    f.setBold(fett)
    f.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
    return f


def _radius(art: str) -> int:
    return {MAP: _R_KARTE, SLOT: _R_SLOT}.get(art, _R_SONDER)


class AtlasView(QWidget):
    """Das Bild. ``set_states`` gibt ihm Lage und Stände."""

    def __init__(self) -> None:
        super().__init__()
        self.setMouseTracking(True)
        self.setMinimumSize(640, 420)
        self._layout: Layout | None = None
        self._states: list[model.NodeState] = []
        self._gesucht: set[str] | None = None       # ``None``: keine Suche
        self._laufend = ""
        self._kanten: list[tuple[QPointF, QPointF, bool]] = []
        self._namen: list[labels.Label] = []
        self._rahmen = QRectF()
        self.image_parts: tuple[str, ...] = ("atlas",)
        # Zoom und Verschiebung über dem eingepassten Bild: Mausrad zoomt um
        # die Maus, Ziehen verschiebt, Doppelklick setzt zurück. Sonst wären
        # die Namen der Sonderknoten im Gedränge oben rechts nicht lesbar.
        self._zoom = 1.0
        self._versatz = QPointF()
        self._zieh_start: QPointF | None = None

    def set_states(self, layout: Layout | None, states: list[model.NodeState]) -> None:
        # Wo die Namen stehen, hängt nur an der Lage, nicht am Stand.
        neue_lage = layout is not self._layout
        self._layout, self._states = layout, states
        self._kanten = []
        if layout is None:
            self._namen = []
        else:
            lage = {s.node.name: s for s in states}
            for a, b in layout.edges:
                if a in lage and b in lage:
                    fertig = lage[a].status == model.DONE and lage[b].status == model.DONE
                    self._kanten.append((self._punkt(lage[a]), self._punkt(lage[b]), fertig))
            if neue_lage:
                self._namen_setzen()
        self.update()

    def set_search(self, text: str) -> int | None:
        """Wie viele Knoten passen, ``None`` ohne Suche."""
        self._gesucht = model.find(text, {s.node.name: s.tier for s in self._states
                                          if s.node.kind != SLOT},
                                   self._layout.contents if self._layout else {})
        self.update()
        return None if self._gesucht is None else len(self._gesucht)

    def set_current(self, name: str) -> None:
        if name != self._laufend:
            self._laufend = name
            self.update()

    def _passt(self, state: model.NodeState) -> bool:
        return self._gesucht is None or state.node.name in self._gesucht

    def _namen_setzen(self) -> None:
        masse = {art: QFontMetricsF(_schrift(art)) for art in KIND_LABELS}
        knoten = [labels.Mark(s.node.x * _SKALA, s.node.y * _SKALA, _radius(s.node.kind),
                              "" if s.node.kind == SLOT else s.node.name, s.node.kind)
                  for s in self._states]
        # Die Zeichen sind nur im Weg. Hinten, denn ``marks`` zählt die Knoten.
        for s in self._states:
            if s.content is not None:
                c = self._zeichen(s)
                knoten.append(labels.Mark(c.x(), c.y(), _R_INHALT, "", s.node.kind))
        self._namen = labels.place(
            knoten, [((a.x(), a.y()), (b.x(), b.y())) for a, b, _f in self._kanten],
            lambda text, art: (masse[art].horizontalAdvance(text), masse[art].height()))
        alles = [(k.x - k.radius, k.y - k.radius, k.x + k.radius, k.y + k.radius)
                 for k in knoten] + [n.box for n in self._namen]
        self._rahmen = QRectF(
            QPointF(min(b[0] for b in alles) - _RAND, min(b[1] for b in alles) - _RAND),
            QPointF(max(b[2] for b in alles) + _RAND, max(b[3] for b in alles) + _RAND))

    @staticmethod
    def _punkt(state: model.NodeState) -> QPointF:
        return QPointF(state.node.x * _SKALA, state.node.y * _SKALA)

    def transform(self) -> QTransform:
        """Lage → Fenster: eingepasst, mittig, Seitenverhältnis bleibt; dann
        Zoom und Verschiebung."""
        if self._rahmen.isEmpty():
            return QTransform()
        f = min(self.width() / self._rahmen.width(), self.height() / self._rahmen.height())
        dx = (self.width() - self._rahmen.width() * f) / 2 - self._rahmen.left() * f
        dy = (self.height() - self._rahmen.height() * f) / 2 - self._rahmen.top() * f
        z = self._zoom
        return QTransform(f * z, 0, 0, f * z, dx * z + self._versatz.x(), dy * z + self._versatz.y())

    def zoom_at(self, pos: QPointF, faktor: float) -> None:
        """Um ``pos`` (im Fenster) zoomen: der Punkt unter der Maus bleibt stehen."""
        neu = min(max(self._zoom * faktor, 1.0), 8.0)
        if neu == self._zoom:
            return
        k = neu / self._zoom
        self._versatz = QPointF(pos.x() - k * (pos.x() - self._versatz.x()),
                                pos.y() - k * (pos.y() - self._versatz.y()))
        self._zoom = neu
        if neu == 1.0:
            self._versatz = QPointF()
        self.update()

    def reset_zoom(self) -> None:
        self._zoom, self._versatz = 1.0, QPointF()
        self.update()

    def wheelEvent(self, event) -> None:  # noqa: N802 — Qt-Name
        self.zoom_at(event.position(), 1.25 if event.angleDelta().y() > 0 else 0.8)

    def mousePressEvent(self, event) -> None:  # noqa: N802 — Qt-Name
        if event.button() == Qt.MouseButton.LeftButton:
            self._zieh_start = event.position()

    def mouseMoveEvent(self, event) -> None:  # noqa: N802 — Qt-Name
        if self._zieh_start is not None and self._zoom > 1.0:
            self._versatz += event.position() - self._zieh_start
            self._zieh_start = event.position()
            self.update()

    def mouseReleaseEvent(self, _event) -> None:  # noqa: N802 — Qt-Name
        self._zieh_start = None

    def mouseDoubleClickEvent(self, _event) -> None:  # noqa: N802 — Qt-Name
        self.reset_zoom()

    def paintEvent(self, _event) -> None:  # noqa: N802 — Qt-Name
        p = QPainter(self)
        p.fillRect(self.rect(), GRUND)
        if not self._states:
            p.setPen(SCHRIFT)
            p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "No atlas for this league")
            return
        p.setTransform(self.transform())
        self._zeichnen(p)

    def image(self) -> QImage:
        """Der ganze Atlas in voller Auflösung, gleich wie groß das Fenster
        ist und wohin gezoomt (Peter, 2026-12-25: "Bitte die exportierten
        Images in optimaler Auflösung exportieren")."""
        f = LONG_SIDE / max(self._rahmen.width(), self._rahmen.height())
        bild = QImage(round(self._rahmen.width() * f), round(self._rahmen.height() * f),
                      QImage.Format.Format_RGB32)
        bild.fill(GRUND)
        p = QPainter(bild)
        p.scale(f, f)
        p.translate(-self._rahmen.topLeft())
        self._zeichnen(p)
        p.end()
        return bild

    def _zeichnen(self, p: QPainter) -> None:
        """In den Koordinaten der Lage; für das Fenster und die Bilddatei."""
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setOpacity(1.0 if self._gesucht is None else _BLASS)
        for a, b, fertig in self._kanten:
            p.setPen(QPen(LINIE_FERTIG if fertig else LINIE, 2))
            p.drawLine(a, b)
        # Erst die Sonderknoten, dann die Karten, Treffer der Suche obenauf.
        for s in sorted(self._states, key=lambda s: (self._passt(s), s.node.kind == MAP)):
            p.setOpacity(1.0 if self._passt(s) else _BLASS)
            if s.node.kind == MAP:
                self._karte(p, s)
            else:
                self._sonder(p, s)
            if self._gesucht is not None and self._passt(s):
                self._ring(p, s, TREFFER, _RING_TREFFER, 2)
        for name in self._namen:
            p.setOpacity(1.0 if self._passt(self._states[name.marks[0]]) else _BLASS)
            self._name(p, name)
        # Den roten Ring blendet auch die Suche nicht aus.
        p.setOpacity(1.0)
        for s in self._states:
            if s.node.name == self._laufend:
                self._ring(p, s, LAUFEND, _RING_LAUFEND, 3)
        for s in self._states:
            if s.content is not None:
                p.setOpacity(1.0 if self._passt(s) else _BLASS)
                self._inhalt(p, s)

    def _ring(self, p: QPainter, s: model.NodeState, farbe: QColor, abstand: float, breite: float) -> None:
        r = _radius(s.node.kind) + abstand
        p.setPen(QPen(farbe, breite))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(self._punkt(s), r, r)

    def _ausweichen(self, name: labels.Label) -> tuple[float, float]:
        """Um wie viel ein Name vom Knoten wegrückt, damit ein Ring um den
        Knoten nicht den ersten Buchstaben verdeckt."""
        s = self._states[name.marks[0]]
        if s.node.name == self._laufend:
            platz = _RING_LAUFEND + 2
        elif self._gesucht is not None and self._passt(s):
            platz = _RING_TREFFER + 2
        else:
            return 0.0, 0.0
        c, r = self._punkt(s), _radius(s.node.kind)
        links, oben, rechts, unten = name.box
        if name.leader is not None or len(name.marks) > 1:
            return 0.0, 0.0
        dx = platz if links >= c.x() + r * 0.5 else -platz if rechts <= c.x() - r * 0.5 else 0.0
        dy = platz if oben >= c.y() + r * 0.5 else -platz if unten <= c.y() - r * 0.5 else 0.0
        return dx, dy

    def _name(self, p: QPainter, name: labels.Label) -> None:
        s = self._states[name.marks[0]]
        if s.node.kind == MAP:
            farbe = SCHRIFT_FERTIG if s.status == model.DONE else SCHRIFT
        else:
            farbe = ART_FARBE.get(s.node.kind, SONDER)
        dx, dy = self._ausweichen(name)
        links, oben, rechts, unten = (name.box[0] + dx, name.box[1] + dy,
                                      name.box[2] + dx, name.box[3] + dy)
        kasten = QRectF(QPointF(links, oben), QPointF(rechts, unten))
        if name.leader is not None:
            strich = QColor(farbe)
            strich.setAlpha(150)
            p.setPen(QPen(strich, 0.8))
            p.drawLine(*(QPointF(*ende) for ende in name.leader))
        p.setPen(farbe)
        p.setFont(_schrift(s.node.kind))
        hoch = kasten.height() / len(name.lines)
        for i, zeile in enumerate(name.lines):
            # DontClip: Das Maß ohne Hinting darf um Bruchteile abweichen.
            p.drawText(QRectF(links, oben + i * hoch, kasten.width(), hoch),
                       Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextDontClip, zeile)

    def _karte(self, p: QPainter, s: model.NodeState) -> None:
        c = self._punkt(s)
        farbe = {model.DONE: FERTIG, model.ENTERED: BETRETEN}.get(s.status)
        # Offen: hohl mit grauem Rand und heller Zahl. Gefüllt grau hatte die
        # dunkle Zahl nur 3,5:1 (gerechnet, WCAG verlangt 4,5:1); hohl 13,3:1.
        p.setPen(QPen(BONUS, 2.5) if s.status == model.DONE else
                 QPen(GRUND, 2) if farbe else QPen(OFFEN, 2))
        p.setBrush(farbe or GRUND)
        p.drawEllipse(c, _R_KARTE, _R_KARTE)
        if s.tier is not None:
            p.setPen(GRUND if farbe else SCHRIFT)
            p.setFont(_schrift(MAP, fett=True))
            p.drawText(QRectF(c.x() - _R_KARTE, c.y() - _R_KARTE, 2 * _R_KARTE, 2 * _R_KARTE),
                       Qt.AlignmentFlag.AlignCenter, str(s.tier))

    def _sonder(self, p: QPainter, s: model.NodeState) -> None:
        c = self._punkt(s)
        if s.node.kind == SLOT:
            p.setPen(QPen(OFFEN, 1.5))
            p.setBrush(GRUND)
            p.drawRect(QRectF(c.x() - _R_SLOT, c.y() - _R_SLOT, 2 * _R_SLOT, 2 * _R_SLOT))
            return
        farbe = ART_FARBE.get(s.node.kind, SONDER)
        raute = QPolygonF([QPointF(c.x(), c.y() - _R_SONDER), QPointF(c.x() + _R_SONDER, c.y()),
                           QPointF(c.x(), c.y() + _R_SONDER), QPointF(c.x() - _R_SONDER, c.y())])
        p.setPen(QPen(farbe, 1.5))
        p.setBrush(farbe if s.status == model.ENTERED else GRUND)
        p.drawPolygon(raute)

    def _zeichen(self, s: model.NodeState) -> QPointF:
        """Mitte des Zeichens für den Inhalt."""
        weit = _radius(s.node.kind) * 0.72 + 2
        return self._punkt(s) + QPointF(weit, -weit)

    def _inhalt(self, p: QPainter, s: model.NodeState) -> None:
        c, r = self._zeichen(s), _R_INHALT
        p.setPen(QPen(GRUND, 1.5))
        p.setBrush(INHALT_FARBE[s.content.kind])
        p.drawPolygon(QPolygonF([c + QPointF(x * r, y * r) for x, y in _ECKEN[s.content.kind]]))

    # --- Maus ------------------------------------------------------------ #

    def state_at(self, pos: QPointF) -> model.NodeState | None:
        """Der Knoten unter der Maus (im Fenster), sonst ``None``."""
        umgekehrt, ok = self.transform().inverted()
        if not ok:
            return None
        ort = umgekehrt.map(pos)
        best = None
        for s in self._states:
            r = (_R_KARTE if s.node.kind == MAP else _R_SONDER) + 3
            d = (self._punkt(s) - ort).manhattanLength()
            if d <= r * 1.4 and (best is None or d < best[0]):
                best = (d, s)
        return best[1] if best else None

    def event(self, event) -> bool:  # noqa: D401 — Qt-Name
        if event.type() == QEvent.Type.ToolTip:
            s = self.state_at(QPointF(event.pos()))
            if s is None:
                QToolTip.hideText()
            else:
                QToolTip.showText(event.globalPos(), tooltip(s, self.character_level), self)
            return True
        return super().event(event)

    character_level = 0

    def contextMenuEvent(self, event) -> None:  # noqa: N802 — Qt-Name
        if not self._states:
            return
        menue = QMenu(self)
        menue.addAction("🖼 Save as image…").triggered.connect(self.save_image)
        menue.exec(event.globalPos())

    def save_image(self) -> None:
        save_widget_image(self, file_name(*self.image_parts), self.image)


def _zeit(wert: datetime | str) -> str:
    text = wert.isoformat(timespec="minutes") if isinstance(wert, datetime) else wert[:16]
    return text.replace("T", " ")


def tooltip(s: model.NodeState, character_level: int = 0) -> str:
    """Englisch, steht in der Oberfläche."""
    kopf = s.node.name
    if s.node.kind == MAP:
        kopf += f" — tier {s.tier}" if s.tier is not None else ""
    else:
        kopf += f" — {KIND_LABELS[s.node.kind].lower()}"
    zeilen = [kopf]
    if s.node.kind == SLOT:
        return kopf
    if s.content is not None:
        zeilen.append(f"{INHALT_FORM[s.content.kind]} {s.content.text}")
    if s.status == model.DONE:
        zeilen.append(f"✓ Done: bonus objective and atlas point on {_zeit(s.point_at)}")
    elif s.status == model.ENTERED:
        zeilen.append("Entered, no atlas point yet" if s.node.kind == MAP
                      else "Entered this season")
    else:
        zeilen.append("Not entered this season")
    w = s.stats
    if w is not None and w.visits:
        teile = [f"{w.visits} {'visit' if w.visits == 1 else 'visits'}"]
        if w.deaths:
            teile.append(f"{w.deaths} {'death' if w.deaths == 1 else 'deaths'}")
        if w.average_seconds:
            teile.append(f"avg {format_duration(w.average_seconds)}")
        xp = xp_per_hour_text(w, character_level)
        if xp:
            teile.append(f"{xp} XP/h")
        zeilen.append(" · ".join(teile))
        if w.last_seen:
            zeilen.append(f"Last visit {_zeit(w.last_seen)}")
    return "\n".join(zeilen)


class AtlasWindow(QDialog):
    """Liga-Auswahl, Stand, Legende und das Bild. ``load()`` liefert
    (Punkte, Zonen-Zeilen); ⟳ lädt neu."""

    def __init__(self, load: Callable[[], tuple[list, list | None]],
                 current_league: Callable[[], str] = lambda: "",
                 character_level: Callable[[], int] = lambda: 0,
                 seasons: Callable[[], list] = load_seasons,
                 current_map: Callable[[list], str] = lambda records: "",
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Atlas")
        self.setWindowFlags(self.windowFlags() | Qt.WindowType.WindowMaximizeButtonHint
                            | Qt.WindowType.WindowMinimizeButtonHint)
        show_in_taskbar(self)
        self._load, self._current_league = load, current_league
        self._character_level, self._seasons = character_level, seasons
        self._current_map = current_map
        # Der Atlas-Punkt steht im Log erst nach der Zeile mit der Zone.
        self._gleich = QTimer(self)
        self._gleich.setSingleShot(True)
        self._gleich.setInterval(400)
        self._gleich.timeout.connect(self.refresh)
        self._points: list = []
        self._records: list | None = None

        self.league_combo = QComboBox()
        self.league_combo.currentIndexChanged.connect(lambda _i: self._zeigen())
        self.count_label = QLabel()
        zeichen = self.count_label.font()
        zeichen.setBold(True)
        self.count_label.setFont(zeichen)
        self.search = QLineEdit()
        self.search.setPlaceholderText("🔍 Name, tier or Sulphite…")
        self.search.setToolTip("Part of a name, a tier like 12, or what is in the map:\n"
                               "Sulphite, Cache, Tome, Pantheon, Solaris.\n"
                               "Several: separate them with a comma or |")
        self.search.setClearButtonEnabled(True)
        self.search.setFixedWidth(200)
        self.search.textChanged.connect(lambda _t: self._suchen())
        self.found_label = QLabel()
        neu = QPushButton("⟳ Refresh")
        neu.setAutoDefault(False)
        neu.setToolTip("Read the game log again")
        neu.clicked.connect(self.refresh)
        kopf = QHBoxLayout()
        kopf.addWidget(QLabel("League:"))
        kopf.addWidget(self.league_combo)
        kopf.addSpacing(16)
        kopf.addWidget(self.count_label)
        kopf.addSpacing(16)
        kopf.addWidget(self.search)
        kopf.addWidget(self.found_label)
        kopf.addStretch(1)
        kopf.addWidget(neu)
        self.view = AtlasView()
        self.view.setToolTip("")
        hinweis = QLabel("Wheel: zoom · drag: move · double-click: whole atlas · "
                         "right-click: save as image")
        hinweis.setEnabled(False)
        # Unten: Neben Suche und Stand wäre die Kopfzeile breiter als das Fenster.
        self.legend = QLabel(legend_html())
        aufbau = QVBoxLayout(self)
        aufbau.addLayout(kopf)
        aufbau.addWidget(self.view, stretch=1)
        aufbau.addWidget(self.legend)
        aufbau.addWidget(hinweis)
        self.refresh()
        self.resize(1300, 860)
        remember_window(self, "extras/atlas")

    def refresh_soon(self) -> None:
        """Nach einem Zonenwechsel: Karte, Punkt und Zahlen sind neu."""
        self._gleich.start()

    def _suchen(self) -> None:
        treffer = self.view.set_search(self.search.text())
        self.found_label.setText("" if treffer is None else f"{treffer} found")

    def refresh(self) -> None:
        """Neu laden; die gewählte Liga bleibt."""
        self._points, self._records = self._load()
        gewaehlt = self.league_combo.currentData()
        self.league_combo.blockSignals(True)
        self.league_combo.clear()
        # Als Text, nicht als Tupel: Qt gibt ein Tupel als Liste zurück, und
        # findData fand die Wahl nach dem Neuladen nicht wieder.
        for wahl in model.choices(self._points, self._seasons(), self._current_league()):
            self.league_combo.addItem(wahl.label, f"{wahl.season}\t{wahl.league}")
        if gewaehlt is not None:
            self.league_combo.setCurrentIndex(max(0, self.league_combo.findData(gewaehlt)))
        self.league_combo.blockSignals(False)
        self._zeigen()

    def _zeigen(self) -> None:
        wahl = self.league_combo.currentData()
        if wahl is None:
            self.count_label.setText("No atlas points yet")
            self.view.set_states(None, [])
            return
        season, liga = wahl.split("\t", 1)
        lage = LAYOUTS[season]
        staende = model.states(lage, liga, self._points, self._records, self._seasons())
        fertig, betreten, alle = model.progress(staende)
        self.count_label.setText(f"Atlas {fertig}/{alle}"
                                 + (f" · {betreten} entered without a point" if betreten else ""))
        self.view.character_level = self._character_level() if wahl == self.league_combo.itemData(0) else 0
        self.view.image_parts = ("atlas", liga, lage.version)
        self.view.set_states(lage, staende)
        self.view.set_current(self._current_map(self._records or [])
                              if wahl == self.league_combo.itemData(0) else "")
        self._suchen()


def legend_html() -> str:
    def punkt(farbe: QColor, text: str) -> str:
        return f"<span style='color:{farbe.name()}'>●</span> {text}"
    def raute(farbe: QColor, text: str) -> str:
        return f"<span style='color:{farbe.name()}'>◆</span> {text}"
    return " &nbsp; ".join([
        punkt(FERTIG, "done, bonus unlocked (golden rim)"), punkt(BETRETEN, "entered, no point"),
        f"<span style='color:{OFFEN.name()}'>○</span> open",
        raute(ART_FARBE[UNIQUE], "unique"), raute(SONDER, "special"),
        raute(ART_FARBE[ENCOUNTER], "boss"), raute(ART_FARBE[LEAGUE], "league area"),
        "(filled: entered)", f"<span style='color:{LAUFEND.name()}'>◯</span> current map"]) + (
        "<br>In the map: &nbsp;" + " &nbsp; ".join(
            f"<span style='color:{INHALT_FARBE[art].name()}'>{INHALT_FORM[art]}</span> {text}"
            for art, text in ((SULPHITE, "Sulphite"), (CACHE, "Smuggler's Cache"),
                              (TOME, "maybe a Forbidden Tome"),
                              (PANTHEON, "boss for the Pantheon (Divine Vessel)"))))
